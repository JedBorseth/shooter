//! The Zombies horde's navigation mesh: baked from the map's collision with
//! Godot's `NavigationServer3D` (the bots' settings), converted to the
//! engine-free [`shooter_sim::nav::NavMesh`] the horde paths on, and drawn
//! for debugging by [`ZombieNavDebug`].
//!
//! The bake counts the world layer and the player blockers, so a window's
//! blocker cuts the mesh there, and it bakes with the debris in place
//! (their bodies are on the world layer while shut), so a zone behind
//! debris is its own piece. `shooter_sim::nav::links` joins the pieces
//! with window and debris links the horde opens as boards come off and
//! players buy debris.

use godot::classes::mesh::PrimitiveType;
use std::time::Instant;

use godot::classes::{
    BoxShape3D, ClassDb, CollisionShape3D, Engine, IMeshInstance3D, ImmediateMesh, MeshInstance3D,
    Resource, Shape3D, StandardMaterial3D, base_material_3d,
};
use godot::prelude::*;
use shooter_sim::Vec3;
use shooter_sim::nav::follow::{self, Context, FollowRules};
use shooter_sim::nav::mesh::{NONE, flat};
use shooter_sim::nav::{
    Budget, Corner, Follower, Gates, Layout, LinkIds, NavMesh, NavSoup, Searcher,
};

use super::bots::{AGENT_RADIUS, CELL_HEIGHT, CELL_SIZE, bake_area};
use crate::body::PLAYER_BLOCK_LAYER;
use crate::convert::{to_godot, to_sim};
use crate::target::WORLD_LAYER;

/// The layers the bake counts: walls and floors, and the blockers that keep
/// players in (a window's blocker cuts the mesh at the window).
pub const BAKE_MASK: u32 = WORLD_LAYER | PLAYER_BLOCK_LAYER;
/// Max vertical step a zombie's body can climb (matches [`crate::body::STEP_HEIGHT`]
/// 0.45 m, classic IW 18 inches, and exact multiple of [`CELL_HEIGHT`] = 0.1 m).
pub const MAX_CLIMB: f32 = 0.4;
/// The Big Cat's navigation bake dimensions: its 0.7 m walking capsule plus
/// a small margin, and its 2.6 m capsule height so it routes around low
/// ceilings and stair undersides instead of ducking under them.
pub const BOSS_AGENT_RADIUS: f32 = 0.75;
pub const BOSS_AGENT_HEIGHT: f32 = 2.7;

/// What [`bake_horde`] builds for a map: the horde's mesh (zombies and
/// hounds), its window and door link ids, and a wider/taller boss mesh for
/// The Big Cat baked from the same parsed geometry.
pub struct HordeBake {
    pub mesh: NavMesh,
    pub links: LinkIds,
    pub boss_mesh: Option<NavMesh>,
}

/// Bakes `map`'s static colliders on [`BAKE_MASK`] inside `area` into a
/// [`NavSoup`]. The map must be in the tree.
pub fn bake(map: &Gd<Node>, area: Option<Aabb>) -> Option<NavSoup> {
    let (mut server, source) = parse_source(map, area)?;
    bake_from_source(&mut server, &source, area, AGENT_RADIUS, 1.8)
}

fn parse_source(map: &Gd<Node>, area: Option<Aabb>) -> Option<(Gd<Object>, Gd<Resource>)> {
    // Godot's navigation classes are not in godot-rust's typed API (the
    // bots' bake calls them the same way).
    let mut server = Engine::singleton().get_singleton("NavigationServer3D")?;
    let db = ClassDb::singleton();
    let mut mesh = db
        .instantiate("NavigationMesh")
        .try_to::<Gd<Resource>>()
        .ok()?;
    mesh.set("geometry_parsed_geometry_type", &1.to_variant());
    mesh.set(
        "geometry_collision_mask",
        &i64::from(BAKE_MASK).to_variant(),
    );
    if let Some(area) = area {
        mesh.set("filter_baking_aabb", &area.to_variant());
    }
    let source = db
        .instantiate("NavigationMeshSourceGeometryData3D")
        .try_to::<Gd<Resource>>()
        .ok()?;
    server.call(
        "parse_source_geometry_data",
        &[mesh.to_variant(), source.to_variant(), map.to_variant()],
    );
    Some((server, source))
}

fn bake_from_source(
    server: &mut Gd<Object>,
    source: &Gd<Resource>,
    area: Option<Aabb>,
    radius: f32,
    height: f32,
) -> Option<NavSoup> {
    let db = ClassDb::singleton();
    let mut mesh = db
        .instantiate("NavigationMesh")
        .try_to::<Gd<Resource>>()
        .ok()?;
    let settings: [(&str, Variant); 8] = [
        ("agent_radius", radius.to_variant()),
        ("cell_size", CELL_SIZE.to_variant()),
        ("cell_height", CELL_HEIGHT.to_variant()),
        ("agent_height", height.to_variant()),
        ("agent_max_climb", MAX_CLIMB.to_variant()),
        ("agent_max_slope", 40.0.to_variant()),
        // Static colliders only.
        ("geometry_parsed_geometry_type", 1.to_variant()),
        ("geometry_collision_mask", i64::from(BAKE_MASK).to_variant()),
    ];
    for (key, value) in settings {
        mesh.set(key, &value);
    }
    if let Some(area) = area {
        mesh.set("filter_baking_aabb", &area.to_variant());
    }
    server.call(
        "bake_from_source_geometry_data",
        &[mesh.to_variant(), source.to_variant()],
    );
    let soup = soup_of(&mut mesh);
    if soup.polygons.is_empty() {
        return None;
    }
    Some(soup)
}

/// Bakes a Zombies map for the horde and links its windows and doors
/// (`layout`, numbered as the horde numbers them). Also bakes a wider,
/// taller mesh for The Big Cat from the same parsed colliders. `None` when
/// the horde bake is empty: the horde keeps the straight chase.
pub fn bake_horde(map: &Gd<Node>, layout: &Layout) -> Option<HordeBake> {
    let started = Instant::now();
    let area = zombies_bake_area(map);
    let (mut server, source) = parse_source(map, area)?;
    let Some(soup) = bake_from_source(&mut server, &source, area, AGENT_RADIUS, 1.8) else {
        godot_warn!("zombies: the navigation mesh is empty");
        return None;
    };
    let mut mesh = NavMesh::build(&soup);
    let links = layout.link(&mut mesh);
    let missing = links
        .windows
        .iter()
        .chain(&links.doors)
        .filter(|l| l.is_none())
        .count();
    let boss_mesh = bake_from_source(
        &mut server,
        &source,
        area,
        BOSS_AGENT_RADIUS,
        BOSS_AGENT_HEIGHT,
    )
    .map(|boss_soup| {
        let mut bm = NavMesh::build(&boss_soup);
        layout.link(&mut bm);
        bm
    });
    godot_print!(
        "server: zombie navigation mesh baked in {:.2} s: {} polygons, {} pieces, {} links (boss: {} polygons, {} links)",
        started.elapsed().as_secs_f32(),
        mesh.polys.len(),
        mesh.islands(),
        mesh.links.len(),
        boss_mesh.as_ref().map_or(0, |b| b.polys.len()),
        boss_mesh.as_ref().map_or(0, |b| b.links.len()),
    );
    if missing > 0 {
        godot_warn!("zombies: {missing} windows or doors have an end off the navigation mesh");
    }
    Some(HordeBake {
        mesh,
        links,
        boss_mesh,
    })
}

/// A baked `NavigationMesh`'s vertices and polygons.
pub fn soup_of(mesh: &mut Gd<Resource>) -> NavSoup {
    let vertices = mesh
        .call("get_vertices", &[])
        .try_to::<PackedVector3Array>()
        .unwrap_or_default()
        .as_slice()
        .iter()
        .map(|&v| to_sim(v))
        .collect();
    let count = mesh
        .call("get_polygon_count", &[])
        .try_to::<i64>()
        .unwrap_or(0);
    let polygons = (0..count)
        .map(|i| {
            mesh.call("get_polygon", &[i.to_variant()])
                .try_to::<PackedInt32Array>()
                .unwrap_or_default()
                .as_slice()
                .iter()
                .map(|&k| k.max(0) as u32)
                .collect()
        })
        .collect();
    NavSoup { vertices, polygons }
}

/// The box to bake in round a Zombies map: its zombie spawns, windows,
/// debris, hound spots, and player spawns, with the bots' margins. `None`
/// when the map marks none of them (bake everything).
pub fn zombies_bake_area(map: &Gd<Node>) -> Option<Aabb> {
    let mut points = Vec::new();
    for group in [
        "Spawns",
        "Barriers",
        "Doors",
        "HoundSpawns",
        "SpawnPoints",
        "PlayerSpawns",
    ] {
        let Some(parent) = map.get_node_or_null(group) else {
            continue;
        };
        for child in parent.get_children().iter_shared() {
            if let Ok(node) = child.try_cast::<Node3D>() {
                points.push(node.get_global_position());
            }
        }
    }
    bake_area(points)
}

/// The world box of a body's collision shapes, for a window's or a debris
/// pile's size and the way through it.
pub fn shapes_box(body: &Gd<Node>) -> Option<(Vec3, Vec3)> {
    let mut lo = Vec3::splat(f32::MAX);
    let mut hi = Vec3::splat(f32::MIN);
    let mut any = false;
    for child in body.get_children().iter_shared() {
        let Ok(shape_node) = child.try_cast::<CollisionShape3D>() else {
            continue;
        };
        let Some(shape) = shape_node.get_shape() else {
            continue;
        };
        let local = shape_aabb(&shape);
        let xform = shape_node.get_global_transform();
        for corner in 0..8 {
            let pick =
                |bit: i32, lo: f32, size: f32| if corner & bit != 0 { lo + size } else { lo };
            let p = Vector3::new(
                pick(1, local.position.x, local.size.x),
                pick(2, local.position.y, local.size.y),
                pick(4, local.position.z, local.size.z),
            );
            let w = to_sim(xform * p);
            lo = lo.min(w);
            hi = hi.max(w);
            any = true;
        }
    }
    any.then_some((lo, hi))
}

fn shape_aabb(shape: &Gd<Shape3D>) -> Aabb {
    if let Ok(cube) = shape.clone().try_cast::<BoxShape3D>() {
        let size = cube.get_size();
        return Aabb::new(-size * 0.5, size);
    }
    let debug = shape.get_debug_mesh();
    debug.map_or(Aabb::default(), |m| m.get_aabb())
}

/// The draw's colours.
const MESH_EDGE: Color = Color::from_rgba(0.2, 0.75, 1.0, 0.35);
const MESH_BORDER: Color = Color::from_rgba(0.2, 0.85, 1.0, 1.0);
const LINK_OPEN: Color = Color::from_rgba(0.3, 1.0, 0.3, 1.0);
const LINK_SHUT: Color = Color::from_rgba(1.0, 0.25, 0.2, 1.0);
const PATH: Color = Color::from_rgba(1.0, 0.85, 0.1, 1.0);
const WALKED: Color = Color::from_rgba(1.0, 0.45, 0.1, 1.0);
/// Lines float this far over the mesh.
const LIFT: f32 = 0.06;

/// Draws a Zombies navigation mesh (its edges, the border bright), its
/// links (green open, red shut), and paths. The server adds one when run
/// with `--zombie-nav-debug`; in the editor, add one to the open map and
/// call [`ZombieNavDebug::bake_map`] and [`ZombieNavDebug::preview_paths`]
/// (through `godot_execute_gdscript`), then look with `godot_render_view`.
#[derive(GodotClass)]
#[class(tool, base = MeshInstance3D)]
pub struct ZombieNavDebug {
    mesh: Option<NavMesh>,
    gates: Gates,
    lines: Gd<ImmediateMesh>,
    material: Gd<StandardMaterial3D>,
    base: Base<MeshInstance3D>,
}

#[godot_api]
impl IMeshInstance3D for ZombieNavDebug {
    fn init(base: Base<MeshInstance3D>) -> Self {
        let mut material = StandardMaterial3D::new_gd();
        material.set_shading_mode(base_material_3d::ShadingMode::UNSHADED);
        material.set_flag(base_material_3d::Flags::ALBEDO_FROM_VERTEX_COLOR, true);
        material.set_flag(base_material_3d::Flags::DISABLE_DEPTH_TEST, true);
        material.set_transparency(base_material_3d::Transparency::ALPHA);
        Self {
            mesh: None,
            gates: Gates::default(),
            lines: ImmediateMesh::new_gd(),
            material,
            base,
        }
    }

    fn ready(&mut self) {
        let lines = self.lines.clone();
        self.base_mut().set_mesh(&lines);
        self.base_mut().set_cast_shadows_setting(
            godot::classes::geometry_instance_3d::ShadowCastingSetting::OFF,
        );
    }
}

#[godot_api]
impl ZombieNavDebug {
    /// Bakes `map` as the server does and draws it. Returns the polygon
    /// count (0 when the bake failed).
    #[func]
    pub fn bake_map(&mut self, map: Gd<Node>) -> i64 {
        let Some(baked) = bake_horde(&map, &super::horde::map_layout(&map)) else {
            return 0;
        };
        let count = baked.mesh.polys.len() as i64;
        self.mesh = Some(baked.mesh);
        self.redraw(&[], &[]);
        count
    }

    /// Bakes `map` and writes it as a `NavSoup` text file (the sim tests'
    /// fixture), with its windows and doors (`# window`, `# door`), zombie
    /// spawns (`# spawn x y z zone window`), and hound spots (`# hound x y
    /// z zone`), "-" for none. Returns whether it wrote.
    #[func]
    pub fn save_soup(&mut self, map: Gd<Node>, path: GString) -> bool {
        let Some(soup) = bake(&map, zombies_bake_area(&map)) else {
            return false;
        };
        let mut text = soup.to_text();
        text += &super::horde::map_layout(&map).to_text();
        let (spawns, hounds) = super::horde::map_spawn_points(&map);
        let zone = |z: &str| {
            if z.is_empty() {
                "-".to_owned()
            } else {
                z.to_owned()
            }
        };
        for (at, z, window) in spawns {
            let window = window.map_or("-".to_owned(), |w| w.to_string());
            text += &format!("# spawn {} {} {} {} {window}\n", at.x, at.y, at.z, zone(&z));
        }
        for (at, z) in hounds {
            text += &format!("# hound {} {} {} {}\n", at.x, at.y, at.z, zone(&z));
        }
        std::fs::write(path.to_string(), text).is_ok()
    }

    /// Walks a zombie from each of `starts` to `target` along the mesh as
    /// the horde would (no bodies, no physics), drawing each one's first
    /// path and the way it walked. Returns how many got within reach.
    #[func]
    pub fn preview_paths(&mut self, starts: PackedVector3Array, target: Vector3) -> i64 {
        let Some(mesh) = self.mesh.as_ref() else {
            return 0;
        };
        let target = to_sim(target);
        let mut paths = Vec::new();
        let mut walked = Vec::new();
        let mut reached = 0;
        for (i, &start) in starts.as_slice().iter().enumerate() {
            let (trail, first, got) = walk(
                mesh,
                &self.gates,
                &follow::ZOMBIE,
                to_sim(start),
                target,
                i as u32,
            );
            reached += i64::from(got);
            paths.push((to_sim(start), first));
            walked.push(trail);
        }
        self.redraw(&paths, &walked);
        reached
    }

    /// Opens or shuts door `index` or window `index` in the drawing.
    #[func]
    pub fn set_gate(&mut self, window: bool, index: i64, open: bool) {
        let i = index.max(0) as usize;
        if window {
            self.gates.set_window(i, open);
        } else {
            self.gates.set_door(i, open);
        }
        self.redraw(&[], &[]);
    }
}

impl ZombieNavDebug {
    /// The server's drawing: its mesh, once.
    pub fn set_nav(&mut self, mesh: &NavMesh, gates: &Gates) {
        self.mesh = Some(mesh.clone());
        self.gates = gates.clone();
        self.redraw(&[], &[]);
    }

    /// Redraws with the links open as `gates` says and every walker's
    /// corners still to walk, from its feet.
    pub fn update(&mut self, gates: &Gates, paths: &[(Vec3, Vec<Corner>)]) {
        self.gates.clone_from(gates);
        self.redraw(paths, &[]);
    }

    fn redraw(&mut self, paths: &[(Vec3, Vec<Corner>)], walked: &[Vec<Vec3>]) {
        let mut lines = self.lines.clone();
        lines.clear_surfaces();
        let Some(mesh) = self.mesh.as_ref() else {
            return;
        };
        lines
            .surface_begin_ex(PrimitiveType::LINES)
            .material(&self.material)
            .done();
        let mut line = |a: Vec3, b: Vec3, color: Color| {
            lines.surface_set_color(color);
            lines.surface_add_vertex(to_godot(a + Vec3::Y * LIFT));
            lines.surface_set_color(color);
            lines.surface_add_vertex(to_godot(b + Vec3::Y * LIFT));
        };
        for (p, poly) in mesh.polys.iter().enumerate() {
            for (e, &n) in poly.neighbours.iter().enumerate() {
                // Each shared edge once.
                if n != NONE && (n as usize) < p {
                    continue;
                }
                let (a, b) = mesh.edge(p as u32, e);
                let border = n == NONE;
                line(a, b, if border { MESH_BORDER } else { MESH_EDGE });
            }
        }
        for link in &mesh.links {
            let color = if self.gates.passable(link.gate) {
                LINK_OPEN
            } else {
                LINK_SHUT
            };
            let mid = (link.start + link.end) * 0.5 + Vec3::Y * 0.6;
            line(link.start, mid, color);
            line(mid, link.end, color);
            // An arrowhead at the landing; a two-way link gets one each end.
            for (from, to) in [(mid, link.end)]
                .into_iter()
                .chain(link.two_way.then_some((mid, link.start)))
            {
                let back = (from - to).normalize_or_zero() * 0.3;
                let side = Vec3::new(-back.z, 0.0, back.x);
                line(to, to + back + side, color);
                line(to, to + back - side, color);
            }
        }
        for (start, corners) in paths {
            let mut at = *start;
            for c in corners {
                line(at, c.at, PATH);
                at = c.at;
            }
        }
        for trail in walked {
            for pair in trail.windows(2) {
                line(pair[0], pair[1], WALKED);
            }
        }
        lines.surface_end();
    }
}

/// Walks one zombie from `from` to `target` with the horde's follower and
/// no physics: returns its trail (a point every half second), its first
/// path, and whether it got within reach.
fn walk(
    mesh: &NavMesh,
    gates: &Gates,
    rules: &FollowRules,
    from: Vec3,
    target: Vec3,
    seed: u32,
) -> (Vec<Vec3>, Vec<Corner>, bool) {
    let mut follower = Follower::new(seed);
    let mut searcher = Searcher::new();
    let mut at = from;
    let mut trail = vec![at];
    let mut first = Vec::new();
    let tick = shooter_sim::TICK_DT;
    for step in 0..(60.0 / tick) as u32 {
        if flat(at).distance(flat(target)) < 1.3 {
            trail.push(at);
            return (trail, first, true);
        }
        let mut budget = Budget::per_tick();
        let context = Context {
            mesh,
            gates,
            claimed: &[],
        };
        let steer = follower.steer(
            &context,
            &mut searcher,
            &mut budget,
            rules,
            at,
            target,
            step as f32 * tick,
        );
        if first.is_empty() {
            first = follower.corners().to_vec();
        }
        let to = Vec3::new(steer.toward.x - at.x, 0.0, steer.toward.z - at.z);
        let len = to.length();
        if len > 1e-6 {
            let next = at + to / len * (2.8 * tick).min(len);
            at = match mesh.snap(next, 0.075) {
                Some((_, on)) => Vec3::new(next.x, on.y, next.z),
                None if steer.link.is_some() => next,
                None => mesh.snap(next, 0.3).map_or(at, |(_, on)| on),
            };
        }
        if step % 60 == 0 {
            trail.push(at);
        }
    }
    trail.push(at);
    (trail, first, false)
}
