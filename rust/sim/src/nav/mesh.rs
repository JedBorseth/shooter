//! The navigation mesh: convex polygons that share edges, plus links.
//!
//! The server bakes the map's collision with Godot's `NavigationServer3D`
//! and hands the polygons over as a [`NavSoup`] (vertices and index lists).
//! [`NavMesh::build`] welds vertices the bake duplicated (its detail mesh
//! gives every polygon its own copy of a shared edge), winds every polygon
//! the same way, joins polygons that share an edge, and files them in a
//! grid so finding the polygon under a point looks at a handful.
//!
//! Plane coordinates are (x, z): `flat` maps a point to them. A polygon's
//! vertices run counter-clockwise in that plane (positive [`cross`]), so
//! the inside of every edge is on its left.

use std::collections::HashMap;

use glam::{Vec2, Vec3};

/// No neighbour across an edge.
pub const NONE: u32 = u32::MAX;

/// Vertices closer than this across the ground (metres) are welded...
const WELD_FLAT: f32 = 0.02;
/// ...when they are also within this of each other in height.
const WELD_HEIGHT: f32 = 0.15;
/// Side of a grid cell (metres).
const CELL: f32 = 2.0;
/// A point stands on a polygon whose surface is at most this far above
/// its feet...
const LOCATE_ABOVE: f32 = 0.6;
/// ...or this far below (a jumping player, a body still settling).
const LOCATE_BELOW: f32 = 2.0;
/// Snapping to the mesh weighs height this much more than ground distance,
/// so a point by a balcony snaps to the floor it stands on.
const HEIGHT_WEIGHT: f32 = 3.0;
/// And never snaps to a surface farther above or below than this (a
/// roof over a window, a floor under a catwalk), however near it lies.
const SNAP_HEIGHT: f32 = 2.5;

/// A point in the ground plane.
pub fn flat(p: Vec3) -> Vec2 {
    Vec2::new(p.x, p.z)
}

/// The 2D cross product: positive when `b` turns left (counter-clockwise)
/// from `a`.
pub fn cross(a: Vec2, b: Vec2) -> f32 {
    a.x * b.y - a.y * b.x
}

/// What a link waits on.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum Gate {
    /// Always open.
    Open,
    /// A debris pile or door: open once bought.
    Door(u16),
    /// A boarded window: open once every board is off.
    Window(u16),
}

/// Which doors and windows are open now. Anything not listed is shut.
#[derive(Clone, Debug, Default, PartialEq, Eq)]
pub struct Gates {
    pub doors: Vec<bool>,
    pub windows: Vec<bool>,
}

impl Gates {
    pub fn passable(&self, gate: Gate) -> bool {
        match gate {
            Gate::Open => true,
            Gate::Door(i) => self.doors.get(i as usize).copied().unwrap_or(false),
            Gate::Window(i) => self.windows.get(i as usize).copied().unwrap_or(false),
        }
    }

    pub fn set_door(&mut self, index: usize, open: bool) {
        set(&mut self.doors, index, open);
    }

    pub fn set_window(&mut self, index: usize, bare: bool) {
        set(&mut self.windows, index, bare);
    }
}

fn set(flags: &mut Vec<bool>, index: usize, value: bool) {
    if flags.len() <= index {
        flags.resize(index + 1, false);
    }
    flags[index] = value;
}

/// A jump between two polygons the mesh does not join: through a window,
/// or across a debris pile.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Link {
    pub from: u32,
    pub to: u32,
    /// Where it leaves `from` and lands in `to`, on the mesh.
    pub start: Vec3,
    pub end: Vec3,
    pub gate: Gate,
    /// Walkable from `to` back to `from` too (debris); windows are one-way.
    pub two_way: bool,
}

impl Link {
    pub fn length(&self) -> f32 {
        self.start.distance(self.end)
    }
}

/// One convex polygon.
#[derive(Clone, Debug, PartialEq)]
pub struct Poly {
    /// Its vertices, counter-clockwise in the ground plane.
    pub verts: Vec<u32>,
    /// The polygon across each edge (`verts[i]` to `verts[i + 1]`), or [`NONE`].
    pub neighbours: Vec<u32>,
    pub centre: Vec3,
    pub min: Vec2,
    pub max: Vec2,
    /// The piece of the mesh it belongs to (polygons joined by edges, not links).
    pub island: u32,
}

/// The vertices and polygons a bake produced, before welding: what the
/// server converts from Godot's `NavigationMesh` and what the bake tool
/// writes to a file.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct NavSoup {
    pub vertices: Vec<Vec3>,
    pub polygons: Vec<Vec<u32>>,
}

impl NavSoup {
    /// A plain text form: `v x y z` and `p i j k ...` lines.
    pub fn to_text(&self) -> String {
        use std::fmt::Write;
        let mut out = String::from("navsoup 1\n");
        // Millimetres are plenty, and keep the files small.
        let mm = |x: f32| (x * 1000.0).round() / 1000.0;
        for v in &self.vertices {
            let _ = writeln!(out, "v {} {} {}", mm(v.x), mm(v.y), mm(v.z));
        }
        for p in &self.polygons {
            out.push('p');
            for i in p {
                let _ = write!(out, " {i}");
            }
            out.push('\n');
        }
        out
    }

    pub fn parse(text: &str) -> Result<Self, String> {
        let mut soup = Self::default();
        for (n, line) in text.lines().enumerate() {
            let mut words = line.split_whitespace();
            let bad = |what: &str| format!("line {}: {what}", n + 1);
            match words.next() {
                Some("v") => {
                    let mut c = [0.0f32; 3];
                    for x in &mut c {
                        *x = words
                            .next()
                            .and_then(|w| w.parse().ok())
                            .ok_or_else(|| bad("bad vertex"))?;
                    }
                    soup.vertices.push(Vec3::from_array(c));
                }
                Some("p") => {
                    let indices: Result<Vec<u32>, _> = words.map(str::parse).collect();
                    soup.polygons.push(indices.map_err(|_| bad("bad polygon"))?);
                }
                Some("navsoup") | Some("#") | None => {}
                Some(_) => return Err(bad("unknown line")),
            }
        }
        Ok(soup)
    }
}

/// The navigation mesh.
#[derive(Clone, Debug, Default)]
pub struct NavMesh {
    pub verts: Vec<Vec3>,
    pub polys: Vec<Poly>,
    pub links: Vec<Link>,
    /// Links leaving each polygon: (link, walked backwards).
    out_links: Vec<Vec<(u32, bool)>>,
    origin: Vec2,
    columns: usize,
    rows: usize,
    cells: Vec<Vec<u32>>,
}

/// What [`NavMesh::raycast`] found.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct RayHit {
    /// Whether the segment stays on the mesh all the way.
    pub clear: bool,
    /// How far along it got (0 to 1).
    pub t: f32,
    /// The polygon it ended in.
    pub poly: u32,
}

impl NavMesh {
    /// Builds a mesh from a bake's polygons.
    pub fn build(soup: &NavSoup) -> Self {
        let (verts, remap) = weld(&soup.vertices);
        let mut polys = Vec::with_capacity(soup.polygons.len());
        for polygon in &soup.polygons {
            let mut indices: Vec<u32> = Vec::with_capacity(polygon.len());
            for &i in polygon {
                let Some(&v) = remap.get(i as usize) else {
                    continue;
                };
                if indices.last() != Some(&v) && !indices.contains(&v) {
                    indices.push(v);
                }
            }
            if indices.len() < 3 {
                continue;
            }
            let area = signed_area(&verts, &indices);
            if area.abs() < 1e-5 {
                continue;
            }
            if area < 0.0 {
                indices.reverse();
            }
            polys.push(new_poly(&verts, indices));
        }
        let mut mesh = Self {
            verts,
            out_links: vec![Vec::new(); polys.len()],
            polys,
            ..Self::default()
        };
        mesh.join_edges();
        mesh.find_islands();
        mesh.file_in_grid();
        mesh
    }

    fn join_edges(&mut self) {
        // Directed edge (a, b) -> (polygon, edge). A neighbour runs it b -> a.
        let mut edges: HashMap<(u32, u32), (u32, usize)> = HashMap::new();
        for (p, poly) in self.polys.iter().enumerate() {
            let n = poly.verts.len();
            for e in 0..n {
                let a = poly.verts[e];
                let b = poly.verts[(e + 1) % n];
                edges.entry((a, b)).or_insert((p as u32, e));
            }
        }
        for p in 0..self.polys.len() {
            let n = self.polys[p].verts.len();
            for e in 0..n {
                let a = self.polys[p].verts[e];
                let b = self.polys[p].verts[(e + 1) % n];
                if let Some(&(q, _)) = edges.get(&(b, a))
                    && q as usize != p
                {
                    self.polys[p].neighbours[e] = q;
                }
            }
        }
    }

    fn find_islands(&mut self) {
        for poly in &mut self.polys {
            poly.island = NONE;
        }
        let mut island = 0;
        let mut stack = Vec::new();
        for start in 0..self.polys.len() {
            if self.polys[start].island != NONE {
                continue;
            }
            self.polys[start].island = island;
            stack.push(start as u32);
            while let Some(p) = stack.pop() {
                for i in 0..self.polys[p as usize].neighbours.len() {
                    let q = self.polys[p as usize].neighbours[i];
                    if q != NONE && self.polys[q as usize].island == NONE {
                        self.polys[q as usize].island = island;
                        stack.push(q);
                    }
                }
            }
            island += 1;
        }
    }

    fn file_in_grid(&mut self) {
        if self.polys.is_empty() {
            return;
        }
        let mut min = Vec2::splat(f32::MAX);
        let mut max = Vec2::splat(f32::MIN);
        for poly in &self.polys {
            min = min.min(poly.min);
            max = max.max(poly.max);
        }
        self.origin = min;
        self.columns = (((max.x - min.x) / CELL) as usize + 1).max(1);
        self.rows = (((max.y - min.y) / CELL) as usize + 1).max(1);
        self.cells = vec![Vec::new(); self.columns * self.rows];
        for (p, poly) in self.polys.iter().enumerate() {
            let (c0, r0) = self.cell_of(poly.min);
            let (c1, r1) = self.cell_of(poly.max);
            for r in r0..=r1 {
                for c in c0..=c1 {
                    self.cells[r * self.columns + c].push(p as u32);
                }
            }
        }
    }

    fn cell_of(&self, p: Vec2) -> (usize, usize) {
        let c = ((p.x - self.origin.x) / CELL).floor();
        let r = ((p.y - self.origin.y) / CELL).floor();
        (
            (c.max(0.0) as usize).min(self.columns - 1),
            (r.max(0.0) as usize).min(self.rows - 1),
        )
    }

    pub fn is_empty(&self) -> bool {
        self.polys.is_empty()
    }

    /// Number of separate pieces the edges join.
    pub fn islands(&self) -> u32 {
        self.polys.iter().map(|p| p.island + 1).max().unwrap_or(0)
    }

    /// The links leaving polygon `p`: (link, walked from `to` to `from`).
    pub fn links_from(&self, p: u32) -> &[(u32, bool)] {
        &self.out_links[p as usize]
    }

    /// The point `vertex` of polygon `p`.
    pub fn vert(&self, p: u32, vertex: usize) -> Vec3 {
        let poly = &self.polys[p as usize];
        self.verts[poly.verts[vertex % poly.verts.len()] as usize]
    }

    /// The ends of polygon `p`'s edge `e`.
    pub fn edge(&self, p: u32, e: usize) -> (Vec3, Vec3) {
        (self.vert(p, e), self.vert(p, e + 1))
    }

    /// Whether `point` lies inside polygon `p` in the ground plane.
    pub fn contains_flat(&self, p: u32, point: Vec2) -> bool {
        let poly = &self.polys[p as usize];
        if point.x < poly.min.x - 1e-4
            || point.y < poly.min.y - 1e-4
            || point.x > poly.max.x + 1e-4
            || point.y > poly.max.y + 1e-4
        {
            return false;
        }
        let n = poly.verts.len();
        (0..n).all(|e| {
            let a = flat(self.verts[poly.verts[e] as usize]);
            let b = flat(self.verts[poly.verts[(e + 1) % n] as usize]);
            cross(b - a, point - a) >= -1e-5
        })
    }

    /// The height of polygon `p`'s surface over `point` (inside or near it).
    pub fn height(&self, p: u32, point: Vec2) -> f32 {
        let poly = &self.polys[p as usize];
        let v0 = self.verts[poly.verts[0] as usize];
        for i in 1..poly.verts.len() - 1 {
            let v1 = self.verts[poly.verts[i] as usize];
            let v2 = self.verts[poly.verts[i + 1] as usize];
            if let Some(y) = triangle_height(v0, v1, v2, point) {
                return y;
            }
        }
        poly.centre.y
    }

    /// The polygon under `point`, if it stands on the mesh.
    pub fn locate(&self, point: Vec3) -> Option<u32> {
        if self.polys.is_empty() {
            return None;
        }
        let at = flat(point);
        let (c, r) = self.cell_of(at);
        let mut best: Option<(f32, u32)> = None;
        for &p in &self.cells[r * self.columns + c] {
            if !self.contains_flat(p, at) {
                continue;
            }
            let dy = point.y - self.height(p, at);
            if !(-LOCATE_ABOVE..=LOCATE_BELOW).contains(&dy) {
                continue;
            }
            if best.is_none_or(|(d, _)| dy.abs() < d) {
                best = Some((dy.abs(), p));
            }
        }
        best.map(|(_, p)| p)
    }

    /// The nearest point on the mesh to `point` within `reach` metres, and
    /// its polygon: the point itself (on the surface) when it stands on the
    /// mesh.
    pub fn snap(&self, point: Vec3, reach: f32) -> Option<(u32, Vec3)> {
        if let Some(p) = self.locate(point) {
            let at = flat(point);
            return Some((p, Vec3::new(point.x, self.height(p, at), point.z)));
        }
        if self.polys.is_empty() {
            return None;
        }
        let at = flat(point);
        let (c0, r0) = self.cell_of(at - Vec2::splat(reach));
        let (c1, r1) = self.cell_of(at + Vec2::splat(reach));
        let mut best: Option<(f32, u32, Vec3)> = None;
        for r in r0..=r1 {
            for c in c0..=c1 {
                for &p in &self.cells[r * self.columns + c] {
                    let poly = &self.polys[p as usize];
                    let near = at.clamp(poly.min, poly.max);
                    if near.distance(at) > reach {
                        continue;
                    }
                    let q = self.closest_on_poly(p, at);
                    let y = self.height(p, q);
                    if (point.y - y).abs() > SNAP_HEIGHT {
                        continue;
                    }
                    let score = q.distance(at) + (point.y - y).abs() * HEIGHT_WEIGHT;
                    if best.is_none_or(|(s, bp, _)| score < s || (score == s && p < bp)) {
                        best = Some((score, p, Vec3::new(q.x, y, q.y)));
                    }
                }
            }
        }
        best.filter(|(_, _, q)| flat(*q).distance(at) <= reach)
            .map(|(_, p, q)| (p, q))
    }

    /// The point of polygon `p` nearest `at` in the ground plane.
    pub fn closest_on_poly(&self, p: u32, at: Vec2) -> Vec2 {
        if self.contains_flat(p, at) {
            return at;
        }
        let n = self.polys[p as usize].verts.len();
        let mut best = (f32::MAX, at);
        for e in 0..n {
            let (a, b) = self.edge(p, e);
            let q = closest_on_segment(flat(a), flat(b), at);
            let d = q.distance_squared(at);
            if d < best.0 {
                best = (d, q);
            }
        }
        best.1
    }

    /// Walks the straight line from `from` (in polygon `start`) to `to`
    /// across the ground plane, polygon by polygon, through edges only.
    pub fn raycast(&self, start: u32, from: Vec3, to: Vec3) -> RayHit {
        let a = flat(from);
        let b = flat(to);
        let d = b - a;
        let mut poly = start;
        let mut t = 0.0f32;
        let mut previous = NONE;
        for _ in 0..512 {
            if self.contains_flat(poly, b) {
                return RayHit {
                    clear: true,
                    t: 1.0,
                    poly,
                };
            }
            // The edge the segment leaves through: the farthest crossing.
            let n = self.polys[poly as usize].verts.len();
            let mut exit: Option<(f32, usize)> = None;
            for e in 0..n {
                let (p0, p1) = self.edge(poly, e);
                let (p0, p1) = (flat(p0), flat(p1));
                let edge = p1 - p0;
                let denom = cross(d, edge);
                // Leaving means heading to the edge's right (outside).
                if denom <= 1e-9 {
                    continue;
                }
                let s = cross(p0 - a, edge) / denom;
                if s >= t - 1e-5 && exit.is_none_or(|(best, _)| s < best) {
                    exit = Some((s, e));
                }
            }
            let Some((s, e)) = exit else {
                return RayHit {
                    clear: false,
                    t,
                    poly,
                };
            };
            let next = self.polys[poly as usize].neighbours[e];
            if next == NONE || next == previous {
                return RayHit {
                    clear: false,
                    t: s.clamp(0.0, 1.0),
                    poly,
                };
            }
            t = s;
            previous = poly;
            poly = next;
        }
        RayHit {
            clear: false,
            t,
            poly,
        }
    }

    /// Distance from `point` (in the ground plane) to the nearest border edge
    /// (`neighbour == NONE`) within `reach` metres, and the horizontal unit
    /// vector pointing away from that edge into the mesh. `None` when no
    /// border edge lies within `reach`.
    pub fn nearest_border(&self, point: Vec3, reach: f32) -> Option<(f32, Vec2)> {
        if self.polys.is_empty() || reach <= 0.0 {
            return None;
        }
        let at = flat(point);
        let reach_sq = reach * reach;
        let (c0, r0) = self.cell_of(at - Vec2::splat(reach));
        let (c1, r1) = self.cell_of(at + Vec2::splat(reach));
        let mut best: Option<(f32, Vec2)> = None;
        for r in r0..=r1 {
            for c in c0..=c1 {
                for &p in &self.cells[r * self.columns + c] {
                    let poly = &self.polys[p as usize];
                    if (poly.centre.y - point.y).abs() > SNAP_HEIGHT {
                        continue;
                    }
                    if at.clamp(poly.min, poly.max).distance_squared(at) > reach_sq {
                        continue;
                    }
                    for (e, &n) in poly.neighbours.iter().enumerate() {
                        if n != NONE {
                            continue;
                        }
                        let (a, b) = self.edge(p, e);
                        let (fa, fb) = (flat(a), flat(b));
                        let q = closest_on_segment(fa, fb, at);
                        let d = q.distance(at);
                        if d < reach && best.is_none_or(|(bd, _)| d < bd) {
                            let away = if d > 1e-5 {
                                (at - q) / d
                            } else {
                                let edge = fb - fa;
                                Vec2::new(-edge.y, edge.x).normalize_or_zero()
                            };
                            best = Some((d, away));
                        }
                    }
                }
            }
        }
        best
    }

    /// Whether `point` is pinched between two opposing border edges whose
    /// gap is narrower than `2 * clearance` metres (too narrow for a body
    /// needing `clearance` metres beyond the bake's agent radius). A point
    /// next to a single wall in an open room is not pinched.
    pub fn pinched(&self, point: Vec3, clearance: f32) -> bool {
        if self.polys.is_empty() || clearance <= 0.0 {
            return false;
        }
        let width = 2.0 * clearance;
        let width_sq = width * width;
        let at = flat(point);
        let (c0, r0) = self.cell_of(at - Vec2::splat(width));
        let (c1, r1) = self.cell_of(at + Vec2::splat(width));
        let mut borders: Vec<(f32, Vec2)> = Vec::new();
        for r in r0..=r1 {
            for c in c0..=c1 {
                for &p in &self.cells[r * self.columns + c] {
                    let poly = &self.polys[p as usize];
                    if (poly.centre.y - point.y).abs() > SNAP_HEIGHT {
                        continue;
                    }
                    if at.clamp(poly.min, poly.max).distance_squared(at) > width_sq {
                        continue;
                    }
                    for (e, &n) in poly.neighbours.iter().enumerate() {
                        if n != NONE {
                            continue;
                        }
                        let (a, b) = self.edge(p, e);
                        let (fa, fb) = (flat(a), flat(b));
                        let q = closest_on_segment(fa, fb, at);
                        let d = q.distance(at);
                        if d >= width {
                            continue;
                        }
                        let away = if d > 1e-5 {
                            (at - q) / d
                        } else {
                            let edge = fb - fa;
                            Vec2::new(-edge.y, edge.x).normalize_or_zero()
                        };
                        if borders
                            .iter()
                            .any(|&(od, oaway)| d + od < width && away.dot(oaway) < -0.2)
                        {
                            return true;
                        }
                        borders.push((d, away));
                    }
                }
            }
        }
        false
    }

    /// Whether a body needing `clearance` metres of extra room beyond the
    /// mesh's border edges can cross the shared edge `a`-`b`: true when any
    /// sample point along the edge is not pinched between opposing borders.
    pub fn edge_clear(&self, a: Vec3, b: Vec3, clearance: f32) -> bool {
        if clearance <= 0.0 {
            return true;
        }
        for t in [0.5, 0.25, 0.75] {
            if !self.pinched(a.lerp(b, t), clearance) {
                return true;
            }
        }
        false
    }

    /// Nudges `point` (on `poly`) inward by up to `margin` metres away from
    /// any nearby border edges, keeping it on the mesh. Used by wide walkers
    /// (The Big Cat) so they swing wide of wall corners instead of scraping
    /// them.
    pub fn push_from_border(&self, poly: u32, point: Vec3, margin: f32) -> Vec3 {
        if self.polys.is_empty() || margin <= 0.0 {
            return point;
        }
        let at = flat(point);
        let margin_sq = margin * margin;
        let (c0, r0) = self.cell_of(at - Vec2::splat(margin));
        let (c1, r1) = self.cell_of(at + Vec2::splat(margin));
        let mut seen = Vec::new();
        let mut push = Vec2::ZERO;
        for r in r0..=r1 {
            for c in c0..=c1 {
                for &p in &self.cells[r * self.columns + c] {
                    if seen.contains(&p) {
                        continue;
                    }
                    seen.push(p);
                    let pl = &self.polys[p as usize];
                    if (pl.centre.y - point.y).abs() > SNAP_HEIGHT {
                        continue;
                    }
                    if at.clamp(pl.min, pl.max).distance_squared(at) > margin_sq {
                        continue;
                    }
                    for (e, &n) in pl.neighbours.iter().enumerate() {
                        if n != NONE {
                            continue;
                        }
                        let (a, b) = self.edge(p, e);
                        let (fa, fb) = (flat(a), flat(b));
                        let q = closest_on_segment(fa, fb, at);
                        let d = q.distance(at);
                        if d < margin {
                            let away = if d > 1e-5 {
                                (at - q) / d
                            } else {
                                let edge = fb - fa;
                                Vec2::new(-edge.y, edge.x).normalize_or_zero()
                            };
                            push += away * (margin - d);
                        }
                    }
                }
            }
        }
        let len = push.length();
        if len < 1e-5 {
            return point;
        }
        let offset = push / len * len.min(margin);
        let want = point + Vec3::new(offset.x, 0.0, offset.y);
        let hit = self.raycast(poly, point, want);
        let reach = if hit.clear {
            1.0
        } else {
            (hit.t - 0.1).max(0.0)
        };
        let moved = at.lerp(flat(want), reach);
        Vec3::new(moved.x, self.height(hit.poly, moved), moved.y)
    }

    /// Adds a link from near `start` to near `end` (each snapped to the mesh
    /// within `reach`), or `None` if either end is off the mesh.
    pub fn add_link(
        &mut self,
        start: Vec3,
        end: Vec3,
        reach: f32,
        gate: Gate,
        two_way: bool,
    ) -> Option<u32> {
        let (from, start) = self.snap(start, reach)?;
        let (to, end) = self.snap(end, reach)?;
        let id = self.links.len() as u32;
        self.links.push(Link {
            from,
            to,
            start,
            end,
            gate,
            two_way,
        });
        self.out_links[from as usize].push((id, false));
        if two_way {
            self.out_links[to as usize].push((id, true));
        }
        Some(id)
    }
}

fn new_poly(verts: &[Vec3], indices: Vec<u32>) -> Poly {
    let mut min = Vec2::splat(f32::MAX);
    let mut max = Vec2::splat(f32::MIN);
    let mut sum = Vec3::ZERO;
    for &i in &indices {
        let v = verts[i as usize];
        min = min.min(flat(v));
        max = max.max(flat(v));
        sum += v;
    }
    Poly {
        neighbours: vec![NONE; indices.len()],
        centre: sum / indices.len() as f32,
        verts: indices,
        min,
        max,
        island: NONE,
    }
}

fn signed_area(verts: &[Vec3], indices: &[u32]) -> f32 {
    let n = indices.len();
    let mut area = 0.0;
    for i in 0..n {
        let a = flat(verts[indices[i] as usize]);
        let b = flat(verts[indices[(i + 1) % n] as usize]);
        area += cross(a, b);
    }
    area * 0.5
}

/// Welds vertices within [`WELD_FLAT`] across and [`WELD_HEIGHT`] up of
/// one already kept, in input order. Returns the kept vertices and where
/// each input vertex went.
fn weld(input: &[Vec3]) -> (Vec<Vec3>, Vec<u32>) {
    let key = |v: Vec3| {
        (
            (v.x / WELD_FLAT).floor() as i64,
            (v.z / WELD_FLAT).floor() as i64,
        )
    };
    let mut buckets: HashMap<(i64, i64), Vec<u32>> = HashMap::new();
    let mut kept: Vec<Vec3> = Vec::new();
    let mut remap = Vec::with_capacity(input.len());
    for &v in input {
        let (kx, kz) = key(v);
        let mut found = None;
        for dx in -1..=1 {
            for dz in -1..=1 {
                if let Some(list) = buckets.get(&(kx + dx, kz + dz)) {
                    for &k in list {
                        let w = kept[k as usize];
                        if flat(w).distance(flat(v)) <= WELD_FLAT
                            && (w.y - v.y).abs() <= WELD_HEIGHT
                            && found.is_none_or(|f: u32| k < f)
                        {
                            found = Some(k);
                        }
                    }
                }
            }
        }
        let index = found.unwrap_or_else(|| {
            let k = kept.len() as u32;
            kept.push(v);
            buckets.entry((kx, kz)).or_default().push(k);
            k
        });
        remap.push(index);
    }
    (kept, remap)
}

fn triangle_height(a: Vec3, b: Vec3, c: Vec3, p: Vec2) -> Option<f32> {
    let (fa, fb, fc) = (flat(a), flat(b), flat(c));
    let det = cross(fb - fa, fc - fa);
    if det.abs() < 1e-9 {
        return None;
    }
    let u = cross(p - fa, fc - fa) / det;
    let v = cross(fb - fa, p - fa) / det;
    let eps = 1e-4;
    if u < -eps || v < -eps || u + v > 1.0 + eps {
        return None;
    }
    Some(a.y + u * (b.y - a.y) + v * (c.y - a.y))
}

/// The point of segment `a`-`b` nearest `p`.
pub fn closest_on_segment(a: Vec2, b: Vec2, p: Vec2) -> Vec2 {
    let ab = b - a;
    let len = ab.length_squared();
    if len < 1e-12 {
        return a;
    }
    a + ab * ((p - a).dot(ab) / len).clamp(0.0, 1.0)
}

#[cfg(test)]
pub(crate) mod tests {
    use super::*;

    /// A grid of `w` by `h` one-metre squares from the origin, each split
    /// into two triangles with its own copy of every vertex (as Godot's
    /// bake does across polygons), with the squares in `holes` left out.
    pub fn grid(w: u32, h: u32, holes: &[(u32, u32)]) -> NavSoup {
        let mut soup = NavSoup::default();
        for z in 0..h {
            for x in 0..w {
                if holes.contains(&(x, z)) {
                    continue;
                }
                let base = soup.vertices.len() as u32;
                let (fx, fz) = (x as f32, z as f32);
                soup.vertices.extend([
                    Vec3::new(fx, 0.0, fz),
                    Vec3::new(fx + 1.0, 0.0, fz),
                    Vec3::new(fx + 1.0, 0.0, fz + 1.0),
                    Vec3::new(fx, 0.0, fz + 1.0),
                ]);
                // Clockwise, as Godot winds them: the build rewinds.
                soup.polygons.push(vec![base, base + 2, base + 1]);
                soup.polygons.push(vec![base, base + 3, base + 2]);
            }
        }
        soup
    }

    #[test]
    fn never_snaps_to_a_surface_far_overhead() {
        // A floor (x 0..2) and, past a gap, a roof 9 m up (x 3..5).
        let mut soup = grid(2, 2, &[]);
        let base = soup.vertices.len() as u32;
        soup.vertices.extend([
            Vec3::new(3.0, 9.0, 0.0),
            Vec3::new(5.0, 9.0, 0.0),
            Vec3::new(5.0, 9.0, 2.0),
            Vec3::new(3.0, 9.0, 2.0),
        ]);
        soup.polygons.push(vec![base, base + 2, base + 1]);
        soup.polygons.push(vec![base, base + 3, base + 2]);
        let mesh = NavMesh::build(&soup);
        let (_, on) = mesh.snap(Vec3::new(2.9, 0.0, 1.0), 1.0).unwrap();
        assert!(on.y.abs() < 1e-5 && on.x <= 2.0, "{on}");
        assert!(mesh.snap(Vec3::new(3.05, 0.0, 1.0), 0.1).is_none());
        assert!(mesh.snap(Vec3::new(3.05, 8.8, 1.0), 0.1).is_some());
    }

    #[test]
    fn welds_shared_vertices_and_joins_edges() {
        let mesh = NavMesh::build(&grid(3, 2, &[]));
        assert_eq!(mesh.verts.len(), 12, "a 4 by 3 lattice");
        assert_eq!(mesh.polys.len(), 12);
        assert_eq!(mesh.islands(), 1);
        for poly in &mesh.polys {
            assert!(signed_area(&mesh.verts, &poly.verts) > 0.0, "rewound");
        }
        let joined: usize = mesh
            .polys
            .iter()
            .map(|p| p.neighbours.iter().filter(|&&n| n != NONE).count())
            .sum();
        // Interior edges: 6 diagonals, 7 between squares; each counted twice.
        assert_eq!(joined, 2 * (6 + 7));
    }

    #[test]
    fn a_wall_of_holes_splits_the_mesh_into_islands() {
        let mesh = NavMesh::build(&grid(5, 3, &[(2, 0), (2, 1), (2, 2)]));
        assert_eq!(mesh.islands(), 2);
    }

    #[test]
    fn locates_and_snaps_points() {
        let mesh = NavMesh::build(&grid(4, 4, &[]));
        let p = mesh.locate(Vec3::new(1.3, 0.1, 2.7)).unwrap();
        assert!(mesh.contains_flat(p, Vec2::new(1.3, 2.7)));
        assert!(mesh.locate(Vec3::new(1.3, 5.0, 2.7)).is_none(), "too high");
        assert!(mesh.locate(Vec3::new(-1.0, 0.0, 1.0)).is_none());
        let (_, snapped) = mesh.snap(Vec3::new(-1.0, 0.0, 1.5), 2.0).unwrap();
        assert!(
            snapped.distance(Vec3::new(0.0, 0.0, 1.5)) < 1e-4,
            "{snapped}"
        );
        assert!(mesh.snap(Vec3::new(-5.0, 0.0, 1.5), 2.0).is_none());
    }

    #[test]
    fn raycasts_stop_at_the_edge_of_the_mesh() {
        let mesh = NavMesh::build(&grid(5, 3, &[(2, 1)]));
        let from = Vec3::new(0.5, 0.0, 1.5);
        let start = mesh.locate(from).unwrap();
        let blocked = mesh.raycast(start, from, Vec3::new(4.5, 0.0, 1.5));
        assert!(!blocked.clear);
        assert!((blocked.t - 0.375).abs() < 0.01, "{}", blocked.t);
        let clear = mesh.raycast(start, from, Vec3::new(4.5, 0.0, 0.5));
        assert!(!clear.clear, "clips the hole's corner");
        let clear = mesh.raycast(start, from, Vec3::new(4.5, 0.0, 2.6));
        assert!(!clear.clear);
        let low = Vec3::new(0.5, 0.0, 0.5);
        let clear = mesh.raycast(mesh.locate(low).unwrap(), low, Vec3::new(4.5, 0.0, 0.5));
        assert!(clear.clear);
    }

    #[test]
    fn the_soup_survives_its_text_form() {
        let soup = grid(2, 2, &[(1, 1)]);
        assert_eq!(
            NavSoup::parse(&soup.to_text()).unwrap(),
            soup,
            "whole metres survive"
        );
        assert!(NavSoup::parse("q 1").is_err());
    }

    #[test]
    fn gates_are_shut_until_opened() {
        let mut gates = Gates::default();
        assert!(gates.passable(Gate::Open));
        assert!(!gates.passable(Gate::Door(3)));
        gates.set_door(3, true);
        assert!(gates.passable(Gate::Door(3)));
        assert!(!gates.passable(Gate::Window(0)));
        gates.set_window(0, true);
        assert!(gates.passable(Gate::Window(0)));
    }

    #[test]
    fn border_clearance_detects_narrow_gaps_and_pushes_corners_inward() {
        // 5x5 mesh: a 1 m gap along (2, 2) between holes (2, 1) and (2, 3).
        let mesh = NavMesh::build(&grid(5, 5, &[(2, 1), (2, 3)]));
        // Middle of the 1 m gap: 0.5 m from the borders on either side.
        let gap = Vec3::new(2.5, 0.0, 2.5);
        assert!(mesh.nearest_border(gap, 0.4).is_none());
        let (d, _) = mesh.nearest_border(gap, 0.6).expect("within 0.6 m");
        assert!((d - 0.5).abs() < 1e-4, "{d}");
        assert!(!mesh.edge_clear(Vec3::new(2.0, 0.0, 2.0), Vec3::new(2.0, 0.0, 3.0), 0.55));
        assert!(mesh.edge_clear(Vec3::new(2.0, 0.0, 2.0), Vec3::new(2.0, 0.0, 3.0), 0.4));
        // Point on the mesh's outer corner at (0.05, 0, 0.05) gets pushed
        // inward toward the room while staying on the mesh.
        let corner = Vec3::new(0.05, 0.0, 0.05);
        let poly = mesh.locate(corner).unwrap();
        let nudged = mesh.push_from_border(poly, corner, 0.35);
        assert!(nudged.x > 0.25 && nudged.z > 0.25, "{nudged}");
        assert!(mesh.locate(nudged).is_some());
    }
}
