//! Bots on the dedicated server, for every mode.
//!
//! A bot plays through the same `PlayerInput` a client sends, so it moves and
//! shoots by the players' rules. Each tick its [`BotBrain`] decides that input:
//!
//! - **Perception**, a few times a second: enemies inside its field of view (or
//!   very close, or the one that just shot it) with a clear line from its eye.
//! - **Fighting**: it turns toward the target no faster than its skill allows,
//!   with an aim error that shrinks the longer it watches, waits out a reaction
//!   time, then fires in bursts (single taps for semi-automatics), aims down
//!   sights at range, and strafes.
//! - **Moving**: it walks a path on the navigation mesh toward a goal: where an
//!   enemy was last seen, a spot on the enemy's side, or anywhere on the map.
//!   It sprints when nothing is happening, and jumps or picks a new goal when
//!   stuck.
//! - **Equipment**: it throws a frag at enemies bunched together or at one
//!   hiding where it was just seen, cooking it on the harder skills so it
//!   bursts on time ([`bot::plan_throw`], checked against the map with a
//!   bounded number of rays, and only one bot checks a throw each tick). A
//!   bot carrying a flashbang throws it at a hidden enemy; one carrying smoke
//!   pops it between itself and the threat as it breaks for cover. It runs
//!   from a live frag that can reach it, is blinded by a flashbang it sees
//!   (sweeping and firing wildly where its target was), and cannot see
//!   through smoke.
//! - **Objectives**: the server hands each bot a [`BotObjective`] every tick:
//!   run somewhere, hunt toward a spot, hold one, or plant or defuse. A bot on
//!   the run keeps moving while it fights; the others stop to fight as usual.
//!
//! The aim model and skill levels are engine-free (`shooter_sim::bot`). The
//! navigation mesh is baked when the server loads its map, from the map's
//! collision ([`BotNavigation`]).

use godot::classes::{ClassDb, Engine, Node, Node3D, Object, PhysicsDirectSpaceState3D, Resource};
use godot::prelude::*;
use shooter_sim::bot::{self, EmptyGun, Engagement, Skill, SkillParams};
use shooter_sim::equipment::{self, Collide, Grenade, Kind, SmokeCloud};
use shooter_sim::fmath;
use shooter_sim::look;
use shooter_sim::melee;
use shooter_sim::movement::{self, Stance};
use shooter_sim::net::Tick;
use shooter_sim::net::protocol::Predicted;
use shooter_sim::perk::{self, Perks};
use shooter_sim::player::{PlayerInput, PlayerParams};
use shooter_sim::tdm::{TEAM_COUNT, Team};
use shooter_sim::weapon::{FireMode, WeaponState};
use shooter_sim::{TICK_DT, TICK_RATE, Vec2, Vec3, rng};

use crate::convert::{to_godot, to_sim};
use crate::grenades::{self, SpaceCollide};
use crate::target::{BODY_LAYER, WORLD_LAYER};

/// Bots look for enemies every this many ticks (spread over the bots).
const PERCEPTION_INTERVAL: Tick = 6;
/// A line of fire counts a teammate up to 3 m past the target; a knife stops
/// in the target, so this much less, in metres.
const KNIFE_PAST: f32 = 2.0;
/// Enemies this close are noticed whichever way the bot faces (footsteps).
const HEARING_RANGE: f32 = 7.0;
/// A waypoint counts as reached within this many metres (horizontally).
const WAYPOINT_RADIUS: f32 = 0.8;
/// Seconds between path updates.
const REPATH_SECONDS: f32 = 2.0;
/// An enemy on the minimap this close (metres) draws a patrol at once;
/// farther ones (up to [`RADAR_PATROL_RANGE`]) every 5 to 10 seconds (Black
/// Ops 2: 512 units, and 5 to 10 s, `bot_update_patrol`).
const RADAR_RUSH: f32 = 13.0;
const RADAR_PATROL: (f32, f32) = (5.0, 10.0);
const RADAR_PATROL_RANGE: f32 = 60.0;
/// Seconds a bot patrols toward a minimap dot before it gives up.
const INVESTIGATE_SECONDS: f32 = 6.0;
/// Seconds steps a bot heard keep its eyes that way.
const HEARD_SECONDS: f32 = 2.0;
/// How near (metres) something heard or on the minimap turns a bot's eyes
/// while it walks, and while it guards a spot.
const ALERT_WALKING: f32 = 20.0;
const ALERT_GUARDING: f32 = 40.0;
/// A path turning more than this (radians) within this many metres ahead
/// is a corner the bot aims round before it steps out.
const CORNER_ANGLE: f32 = 0.6;
const CORNER_LOOK: f32 = 4.0;
/// Health a bot in cover needs before it peeks out; seconds of each peek and
/// of the cycle it repeats in.
const PEEK_HEALTH: f32 = 60.0;
const PEEK_SECONDS: f32 = 0.7;
const PEEK_CYCLE: f32 = 2.0;
/// Hard bots: enemies this close crouch them now and then mid-fight.
const CROUCH_SHOT_RANGE: f32 = 15.0;
/// Hard bots: in the first this many seconds of a fight with an enemy within
/// `CROUCH_SHOT_RANGE`, each strafe change may drop-shot (go prone) with
/// this chance; down, they fight on prone.
const DROP_SHOT_WINDOW: f32 = 1.0;
const DROP_SHOT_CHANCE: f32 = 0.3;
/// Hard bots sprinting into an enemy this far away (metres), within this
/// many seconds of seeing it, slide.
const SLIDE_RANGE: (f32, f32) = (5.0, 14.0);
const SLIDE_WINDOW: f32 = 0.35;
/// Hard bots' fake plant or defuse, when an enemy was seen in the last few
/// seconds or is heard or on the minimap within the range: seconds of the
/// tap, then of watching for whoever comes to stop it.
const FAKE_THREAT_SECONDS: f32 = 5.0;
const FAKE_THREAT_RANGE: f32 = 25.0;
const FAKE_TAP: f32 = 0.8;
const FAKE_WATCH: f32 = 1.6;
/// Seconds a bot keeps hunting the spot where it last saw an enemy.
const MEMORY_SECONDS: f32 = 4.0;
/// Seconds of not getting anywhere before a bot jumps, and picks a new goal.
const STUCK_SECONDS: f32 = 1.2;
/// Path updates in a row that find no way to the goal before a bot gives it
/// up; meanwhile it walks straight at it.
const STRANDED_TRIES: u32 = 4;
/// Seconds a stuck bot backs out before it plans again.
const ESCAPE_SECONDS: f32 = 0.8;
/// Within this many metres of an objective, a bot walks straight at it
/// instead of following the path (flags are touched, not just reached).
const OBJECTIVE_APPROACH: f32 = 2.5;
/// A held spot counts as reached within this many metres.
const HOLD_RADIUS: f32 = 1.5;
/// An attacker this close to its objective rushes it like a runner, shooting
/// on the move instead of stopping to fight.
const RUSH_RADIUS: f32 = 12.0;
/// A defender chases an enemy it lost sight of only this close to its spot.
const DEFEND_CHASE: f32 = 18.0;
/// Firing into smoke over a charge ([`BotObjective::suppress`]): how high
/// above the floor, in metres, and seconds of each burst and of the pause
/// after it.
const SUPPRESS_HEIGHT: f32 = 1.0;
const SUPPRESS_BURST: (f32, f32) = (0.7, 0.4);
/// An attacker chases an enemy it lost sight of only this close to itself.
const ATTACK_CHASE: f32 = 12.0;
/// Objectives farther than this get a detour through the middle of the map,
/// so attackers spread over the lanes instead of all taking the shortest.
const DETOUR_BEYOND: f32 = 35.0;
/// A detour point counts as reached within this many metres.
const DETOUR_RADIUS: f32 = 4.0;
/// Health below which a bot under fire breaks off to find cover.
const COVER_HEALTH: f32 = 45.0;
/// Longest a bot stays in cover, in seconds (it leaves once healed).
const COVER_SECONDS: f32 = 4.0;
/// How far a bot looks for cover, in metres.
const COVER_RANGE: (f32, f32) = (3.5, 9.0);
/// Chance a bot with no objective follows one of the map's lanes rather
/// than roaming.
const LANE_CHANCE: f32 = 0.75;
/// A teammate this close to a lane's points counts as on that lane, metres.
const LANE_RADIUS: f32 = 9.0;
/// Range of a frag throw at enemies, in metres: past the blast's reach of
/// the thrower, and short enough to land it.
const FRAG_RANGE: (f32, f32) = (10.0, 28.0);
/// Range of a flashbang throw at a hidden enemy, in metres.
const FLASH_THROW_RANGE: (f32, f32) = (7.0, 18.0);
/// A hiding enemy counts for a grenade this long after it was last seen,
/// in seconds (and only once out of sight).
const HIDDEN_FOR: (f32, f32) = (0.3, 3.0);
/// Enemies seen within this many seconds count toward a group.
const GROUP_MEMORY: f32 = 1.0;
/// Seconds between a bot's looks for a grenade chance, and after one it let
/// pass (its skill's `grenade_chance`).
const THROW_CHECK_SECONDS: f32 = 1.0;
const THROW_PASS_SECONDS: f32 = 2.5;
/// A bot gives up on a throw it has not started within this many seconds
/// (it could not turn or get its hands free).
const THROW_GIVE_UP: f32 = 1.2;
/// The view must be within this many radians of the throw's to pull the pin.
const THROW_AIM: f32 = 0.03;
/// How far ahead of the thrower a smoke goes, in metres (between it and the
/// threat).
const SMOKE_THROW: (f32, f32) = (4.0, 9.0);
/// Seconds after a bot starts to throw smoke before another of its team may:
/// longer than a cloud hangs ([`equipment::SMOKE_SECONDS`]), so a team has one
/// up at a time and a while without any.
pub const TEAM_SMOKE_GAP: f32 = 25.0;
/// An enemy known this close to where an objective wants smoke, in metres and
/// seen within this many seconds, is a reason to throw it
/// ([`BotObjective::with_smoke_against`]).
const SMOKE_THREAT: (f32, f32) = (22.0, 6.0);
/// A bot breaking for cover smokes a threat at least this far off, in metres:
/// closer, the cloud only hides the fight from both.
const COVER_SMOKE_THREAT: f32 = 14.0;
/// How far from an objective's smoke spot a bot throws it, in metres.
const OBJECTIVE_SMOKE_RANGE: (f32, f32) = (3.0, 25.0);
/// A cloud this close to the spot, this young (seconds), already covers it.
const SMOKE_REUSE_RADIUS: f32 = 6.5;
const SMOKE_REUSE_SECONDS: f32 = 12.0;
/// Throw checks the server allows each tick, for all bots together. Each
/// costs at most [`THROW_CHECK_RAYS`] rays.
pub const THROW_CHECKS_PER_TICK: u32 = 1;
/// Most rays one throw check casts: a coarse flight per candidate (two at
/// most), plus the blast's line to the target.
const THROW_CHECK_RAYS: usize = 200;

/// The navigation mesh's agent radius (the player capsule's 0.35 m, rounded
/// up to whole voxels), and its voxel size across and up, in metres.
const AGENT_RADIUS: f32 = 0.375;
const CELL_SIZE: f32 = 0.125;
const CELL_HEIGHT: f32 = 0.1;

/// Spacing of the places looked for inside a zone, and how far in from its
/// edge they are, in metres.
const SPOT_STEP: f32 = 1.5;
const SPOT_EDGE: f32 = 0.6;

/// How much cover a spot has ([`BotNavigation::watching_spots`]): the ways out
/// looked along, and how near something in the way counts, in metres.
const COVER_WAYS: usize = 8;
const COVER_NEAR: f32 = 2.5;
/// How far from a watched point someone at it may stand, in metres (the
/// charge's defuser).
const AROUND_REACH: f32 = 1.3;

/// Overlooks ([`BotNavigation::overlooks`]): how far out they are looked for
/// and on what grid, how high over the ground watched to probe and at least to
/// be, the least share of it to see, how far apart, and how many, in metres.
const OVERLOOK_REACH: f32 = 34.0;
const OVERLOOK_STEP: f32 = 3.0;
const OVERLOOK_PROBE: f32 = 4.0;
const OVERLOOK_RISE: f32 = 2.0;
const OVERLOOK_VIEW: f32 = 0.2;
const OVERLOOK_APART: f32 = 3.0;
const OVERLOOKS: usize = 4;

/// The points `reach` metres from `from` in [`COVER_WAYS`] level directions.
fn ways_out(from: Vector3, reach: f32) -> impl Iterator<Item = Vector3> {
    (0..COVER_WAYS).map(move |i| {
        let (sin, cos) = fmath::sin_cos(i as f32 / COVER_WAYS as f32 * std::f32::consts::TAU);
        from + Vector3::new(cos, 0.0, sin) * reach
    })
}

/// What the server wants a bot to go for (Hardpoint, Domination, and
/// Search and Destroy).
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct BotObjective {
    pub goal: Vector3,
    pub kind: ObjectiveKind,
    /// The ground the objective is about (a site, a flag, a zone): its
    /// middle and reach. An enemy seen there is worth a frag on its own,
    /// not only in a group (Black Ops 2's bots grenade enemies at a site, a
    /// contested flag, or the hill).
    pub area: Option<(Vector3, f32)>,
    /// Where to pop smoke on the way, once (an enemy flag being attacked, a
    /// plant or defuse to cover).
    pub smoke: Option<Vector3>,
    /// Only with an enemy known near it.
    pub smoke_against: bool,
    /// Chance a Hard bot fakes the plant or defuse here first
    /// ([`BotBrain::fake_use`]); zero never.
    pub bait: f32,
    /// Holding: how far from the spot the bot chases an enemy it lost sight
    /// of, in metres.
    pub leash: f32,
    /// Hunting: take the shortest way, with no detour through the middle.
    pub direct: bool,
    /// Holding: what to keep an eye on, and the way in to look at in turn
    /// with it.
    pub watch: Option<Vector3>,
    pub approach: Option<Vector3>,
    /// Holding: fire into the smoke here in bursts (a charge someone may be
    /// defusing inside a cloud).
    pub suppress: Option<Vector3>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ObjectiveKind {
    /// Get there whatever happens: keep moving while fighting (a bot
    /// taking a flag or the hill, or going for the dropped charge).
    Run,
    /// Head there, but stop to fight and chase what it sees on the way.
    Hunt,
    /// Stand guard there.
    Hold,
    /// Hold interact where it stands: it is where it plants or defuses the
    /// charge (Search and Destroy). It looks about meanwhile, and fights
    /// first when an enemy is in sight.
    Use,
}

impl BotObjective {
    fn new(goal: Vector3, kind: ObjectiveKind) -> Self {
        Self {
            goal,
            kind,
            area: None,
            smoke: None,
            smoke_against: false,
            bait: 0.0,
            leash: DEFEND_CHASE,
            direct: false,
            watch: None,
            approach: None,
            suppress: None,
        }
    }

    pub fn run(goal: Vector3) -> Self {
        Self::new(goal, ObjectiveKind::Run)
    }

    pub fn hunt(goal: Vector3) -> Self {
        Self::new(goal, ObjectiveKind::Hunt)
    }

    pub fn hold(goal: Vector3) -> Self {
        Self::new(goal, ObjectiveKind::Hold)
    }

    pub fn use_here(goal: Vector3) -> Self {
        Self::new(goal, ObjectiveKind::Use)
    }

    /// While holding, chase nobody farther than `leash` metres from the spot.
    pub fn with_leash(mut self, leash: f32) -> Self {
        self.leash = leash;
        self
    }

    /// Hunt there by the shortest way.
    pub fn direct(mut self) -> Self {
        self.direct = true;
        self
    }

    /// While holding, keep an eye on `at`.
    pub fn watching(mut self, at: Vector3) -> Self {
        self.watch = Some(at);
        self
    }

    /// While holding, look at the way in from `at` between looks at the rest.
    pub fn facing(mut self, at: Vector3) -> Self {
        self.approach = Some(at);
        self
    }

    /// While holding, fire into the smoke at `at`, if there is any.
    pub fn suppressing(mut self, at: Option<Vector3>) -> Self {
        self.suppress = at;
        self
    }

    /// Enemies seen within `radius` of `center` are worth a grenade.
    pub fn with_area(mut self, center: Vector3, radius: f32) -> Self {
        self.area = Some((center, radius));
        self
    }

    /// A Hard bot fakes the plant or defuse here first with chance `bait`.
    pub fn with_bait(mut self, bait: f32) -> Self {
        self.bait = bait;
        self
    }

    /// Pop smoke at `at` on the way, if the bot carries it.
    pub fn with_smoke(mut self, at: Vector3) -> Self {
        self.smoke = Some(at);
        self
    }

    /// Pop smoke at `at` on the way if an enemy is known to be near it.
    pub fn with_smoke_against(mut self, at: Vector3) -> Self {
        self.smoke_against = true;
        self.with_smoke(at)
    }

    /// Whether a bot at `feet` keeps moving to this objective through a
    /// fight: always when running, and when hunting once it is close.
    fn rushes(&self, feet: Vector3) -> bool {
        match self.kind {
            ObjectiveKind::Run => true,
            ObjectiveKind::Hunt => horizontal_distance(self.goal, feet) < RUSH_RADIUS,
            ObjectiveKind::Hold | ObjectiveKind::Use => false,
        }
    }
}

/// The navigation mesh bots walk on, baked from the map's collision.
pub struct BotNavigation {
    server: Gd<Object>,
    map: Rid,
    region: Rid,
    /// A corner of the mesh, to ask the map whether it has the mesh yet.
    corner: Vector3,
}

impl BotNavigation {
    /// Bakes a navigation mesh from `map`'s static colliders on the world
    /// layer and adds its region under `parent`. Both must be in the tree.
    ///
    /// `area` limits the bake to the part of the map players use (see
    /// [`bake_area`]). Without it, a backdrop with collision kilometres away
    /// (mountains round a map) makes the voxel grid so large that Godot's
    /// crash check stops the bake ("Baking interrupted") and the bots get
    /// no mesh at all.
    pub fn bake(parent: &mut Gd<Node>, map: &Gd<Node>, area: Option<Aabb>) -> Option<Self> {
        let mut server = Engine::singleton().get_singleton("NavigationServer3D")?;
        let db = ClassDb::singleton();
        let mut mesh = db
            .instantiate("NavigationMesh")
            .try_to::<Gd<Resource>>()
            .ok()?;
        let settings: [(&str, Variant); 8] = [
            // About the player capsule's radius, and voxels fine enough that a
            // 1.4 m doorway stays open whatever the grid's alignment: at
            // 0.25 m with a 0.4 m radius, one of two mirrored doorways on a
            // half-turn map baked shut and the other open, so bots that
            // wandered into the shut room never found the way out.
            ("agent_radius", AGENT_RADIUS.to_variant()),
            ("cell_size", CELL_SIZE.to_variant()),
            ("cell_height", CELL_HEIGHT.to_variant()),
            ("agent_height", 1.8.to_variant()),
            ("agent_max_climb", 0.4.to_variant()),
            ("agent_max_slope", 40.0.to_variant()),
            // Static colliders only: hidden blockers count, visual trim does
            // not. What stops a player but not a bullet stops a bot too.
            ("geometry_parsed_geometry_type", 1.to_variant()),
            (
                "geometry_collision_mask",
                i64::from(WORLD_LAYER | BODY_LAYER).to_variant(),
            ),
        ];
        for (key, value) in settings {
            mesh.set(key, &value);
        }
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
        server.call(
            "bake_from_source_geometry_data",
            &[mesh.to_variant(), source.to_variant()],
        );
        let polygons = mesh
            .call("get_polygon_count", &[])
            .try_to::<i64>()
            .unwrap_or(0);
        if polygons == 0 {
            godot_warn!("server: the bots' navigation mesh is empty");
            return None;
        }
        let corner = mesh
            .call("get_vertices", &[])
            .try_to::<PackedVector3Array>()
            .ok()?
            .get(0)?;
        let mut region = db
            .instantiate("NavigationRegion3D")
            .try_to::<Gd<Node3D>>()
            .ok()?;
        region.set_name("BotNavigation");
        region.set("navigation_mesh", &mesh.to_variant());
        // The map merges the mesh's edges by its own cell size, which must
        // match the mesh's before the region joins it.
        let map_rid = parent.get_viewport()?.get_world_3d()?.get_navigation_map();
        server.call(
            "map_set_cell_size",
            &[map_rid.to_variant(), CELL_SIZE.to_variant()],
        );
        server.call(
            "map_set_cell_height",
            &[map_rid.to_variant(), CELL_HEIGHT.to_variant()],
        );
        parent.add_child(&region);
        godot_print!("server: baked the bots' navigation mesh ({polygons} polygons)");
        let region_rid = region.call("get_rid", &[]).try_to::<Rid>().ok()?;
        Some(Self {
            server,
            map: map_rid,
            region: region_rid,
            corner,
        })
    }

    /// Whether the engine has put the mesh on its map. It does so on its own
    /// threads some physics frames after the bake, later on a busy machine;
    /// until then no path or spot can be found.
    pub fn joined(&mut self) -> bool {
        let map = self.map.to_variant();
        // A map that has never synced answers questions with an error.
        let synced = self
            .server
            .call("map_get_iteration_id", std::slice::from_ref(&map))
            .try_to::<i64>()
            .is_ok_and(|id| id > 0);
        synced
            && self
                .server
                .call(
                    "map_get_closest_point_owner",
                    &[map, self.corner.to_variant()],
                )
                .try_to::<Rid>()
                .is_ok_and(|owner| owner == self.region)
    }

    /// The path from `from` to `to`, or empty if there is none.
    pub fn path(&mut self, from: Vector3, to: Vector3) -> Vec<Vector3> {
        let _profile = crate::profile::scope("bots/navigation path");
        let args = [
            self.map.to_variant(),
            from.to_variant(),
            to.to_variant(),
            true.to_variant(),
        ];
        self.server
            .call("map_get_path", &args)
            .try_to::<PackedVector3Array>()
            .map(|p| p.to_vec())
            .unwrap_or_default()
    }

    /// The point on the mesh nearest `to`.
    pub fn closest_point(&mut self, to: Vector3) -> Vector3 {
        let args = [self.map.to_variant(), to.to_variant()];
        self.server
            .call("map_get_closest_point", &args)
            .try_to::<Vector3>()
            .unwrap_or(to)
    }

    /// Places inside the box round `center` that a player walking from
    /// `from` can stand on, a grid of them [`SPOT_STEP`] metres apart.
    pub fn spots_in(&mut self, center: Vec3, half: Vec3, from: Vec3) -> Vec<Vec3> {
        let floor = center.y - half.y;
        let steps = |half: f32| (half * 2.0 / SPOT_STEP).floor().max(1.0) as i32;
        let (nx, nz) = (steps(half.x), steps(half.z));
        let mut out: Vec<Vec3> = Vec::new();
        for ix in 0..=nx {
            for iz in 0..=nz {
                let across = |i: i32, n: i32, half: f32| (i as f32 / n as f32 * 2.0 - 1.0) * half;
                let probe = Vec3::new(
                    center.x + across(ix, nx, half.x - SPOT_EDGE),
                    floor + 0.3,
                    center.z + across(iz, nz, half.z - SPOT_EDGE),
                );
                let spot = to_sim(self.closest_point(to_godot(probe)));
                let inside = (spot.x - center.x).abs() <= half.x - SPOT_EDGE * 0.5
                    && (spot.z - center.z).abs() <= half.z - SPOT_EDGE * 0.5
                    && (floor - 0.3..=center.y + half.y).contains(&spot.y);
                if !inside || out.iter().any(|s| s.distance(spot) < SPOT_STEP * 0.5) {
                    continue;
                }
                // The mesh gives the way to the nearest place it can reach.
                let arrives = self
                    .path(to_godot(from), to_godot(spot))
                    .last()
                    .is_some_and(|end| end.distance_to(to_godot(spot)) < 0.6);
                if arrives {
                    out.push(spot);
                }
            }
        }
        out
    }

    /// Which of `points` a player walking from `at` can get to and see a
    /// chest-high mark at `at` from, moved onto the mesh, and how much cover
    /// each has (the share of the ways out from it that something chest high
    /// blocks within [`COVER_NEAR`] metres) and how much it sees of the places
    /// round `at` someone could stand at it, [`AROUND_REACH`] metres out.
    pub fn watching_spots(
        &mut self,
        points: &[Vec3],
        at: Vec3,
        space: &mut Gd<PhysicsDirectSpaceState3D>,
    ) -> Vec<(Vec3, f32, f32)> {
        let mark = to_godot(at + Vec3::Y);
        let around: Vec<Vector3> = ways_out(mark, AROUND_REACH)
            .filter(|p| clear_line(space, mark, *p))
            .collect();
        points
            .iter()
            .map(|p| self.closest_point(to_godot(*p)))
            .filter(|spot| (spot.y - at.y).abs() < 2.0)
            .filter(|spot| clear_line(space, *spot + Vector3::UP * 1.5, mark))
            .collect::<Vec<_>>()
            .into_iter()
            .filter(|spot| {
                self.path(to_godot(at), *spot)
                    .last()
                    .is_some_and(|end| end.distance_to(*spot) < 0.6)
            })
            .map(|spot| {
                let eye = spot + Vector3::UP * 1.5;
                let chest = spot + Vector3::UP * 1.1;
                let blocked = ways_out(chest, COVER_NEAR)
                    .filter(|out| !clear_line(space, chest, *out))
                    .count();
                let seen = around.iter().filter(|p| clear_line(space, eye, **p));
                let seen = seen.count() as f32 / around.len().max(1) as f32;
                (to_sim(spot), blocked as f32 / COVER_WAYS as f32, seen)
            })
            .collect()
    }

    /// The best places to watch some ground from above: raised spots within
    /// [`OVERLOOK_REACH`] metres of `center` that a player walking from
    /// `from` can stand on and see a good share of `marks` from (places on the
    /// ground watched), best first and [`OVERLOOK_APART`] metres apart.
    pub fn overlooks(
        &mut self,
        center: Vec3,
        marks: &[Vec3],
        from: Vec3,
        space: &mut Gd<PhysicsDirectSpaceState3D>,
    ) -> Vec<Vec3> {
        let steps = (OVERLOOK_REACH / OVERLOOK_STEP) as i32;
        let mut spots: Vec<(Vec3, f32)> = Vec::new();
        for (ix, iz) in (-steps..=steps).flat_map(|x| (-steps..=steps).map(move |z| (x, z))) {
            let off = Vec3::new(ix as f32, 0.0, iz as f32) * OVERLOOK_STEP;
            if off.length() > OVERLOOK_REACH {
                continue;
            }
            let probe = center + off + Vec3::Y * OVERLOOK_PROBE;
            let spot = to_sim(self.closest_point(to_godot(probe)));
            if spot.y - center.y < OVERLOOK_RISE
                || spots.iter().any(|(s, _)| s.distance(spot) < 1.0)
            {
                continue;
            }
            let eye = to_godot(spot + Vec3::Y * 1.6);
            let seen = marks
                .iter()
                .filter(|m| clear_line(space, eye, to_godot(**m + Vec3::Y)))
                .count() as f32
                / marks.len().max(1) as f32;
            if seen < OVERLOOK_VIEW {
                continue;
            }
            let chest = to_godot(spot + Vec3::Y * 1.1);
            let covered = ways_out(chest, COVER_NEAR)
                .filter(|out| !clear_line(space, chest, *out))
                .count() as f32
                / COVER_WAYS as f32;
            spots.push((spot, seen + covered));
        }
        spots.sort_by(|a, b| b.1.total_cmp(&a.1));
        let mut out: Vec<Vec3> = Vec::new();
        for (spot, _) in spots {
            if out.len() >= OVERLOOKS {
                break;
            }
            if out.iter().all(|o| o.distance(spot) >= OVERLOOK_APART)
                && self.reaches(to_godot(from), to_godot(spot))
            {
                out.push(spot);
            }
        }
        out
    }

    /// Whether a player at `from` can walk to `to`. The mesh also covers roofs
    /// and other ground nobody can get to.
    fn reaches(&mut self, from: Vector3, to: Vector3) -> bool {
        self.path(from, to)
            .last()
            .is_some_and(|end| end.distance_to(to) < 0.6)
    }

    /// A random point on the mesh that a player at `from` can walk to, or
    /// `from` when none of a few tries is one.
    pub fn random_reachable_point(&mut self, from: Vector3) -> Vector3 {
        (0..8)
            .find_map(|_| {
                let point = self.random_point();
                self.reaches(from, point).then_some(point)
            })
            .unwrap_or(from)
    }

    /// A random point on the mesh, which may be one nobody can walk to.
    fn random_point(&mut self) -> Vector3 {
        let args = [self.map.to_variant(), 1.to_variant(), false.to_variant()];
        self.server
            .call("map_get_random_point", &args)
            .try_to::<Vector3>()
            .unwrap_or(Vector3::ZERO)
    }
}

/// How far past the outermost spawn or lane point the navigation mesh
/// reaches, sideways, below, and above. Generous: spawns sit inside the
/// map, and the mesh is only clipped to keep out far-off scenery.
const BAKE_MARGIN: f32 = 40.0;
const BAKE_BELOW: f32 = 20.0;
const BAKE_ABOVE: f32 = 40.0;

/// The box the navigation mesh bakes in: every point players or bots are
/// placed at or walk through (spawns, lanes, objectives), widened by
/// [`BAKE_MARGIN`]. `None` when there are no points.
pub fn bake_area(points: impl IntoIterator<Item = Vector3>) -> Option<Aabb> {
    let mut points = points.into_iter();
    let first = points.next()?;
    let (min, max) = points.fold((first, first), |(min, max), p| {
        (min.coord_min(p), max.coord_max(p))
    });
    let min = min - Vector3::new(BAKE_MARGIN, BAKE_BELOW, BAKE_MARGIN);
    let max = max + Vector3::new(BAKE_MARGIN, BAKE_ABOVE, BAKE_MARGIN);
    Some(Aabb::new(min, max - min))
}

/// What a bot knows about every player this tick.
#[derive(Clone, Copy, Debug)]
pub struct BotPlayer {
    pub id: u8,
    pub team: Team,
    pub alive: bool,
    pub feet: Vector3,
    pub velocity: Vec3,
    /// Which way they face, in radians: a prone body lies back from the eyes.
    pub yaw: f32,
    /// The crouch blend (`MoveState::crouch`), which sets the eye height.
    pub crouch: f32,
    /// The lane a bot is following (`BotWorld::lanes`), if any. Humans have
    /// none.
    pub lane: Option<usize>,
    /// Their perks: Dead Silence shrinks how close a bot hears them, a
    /// bot's own Awareness stretches it.
    pub perks: Perks,
}

impl BotPlayer {
    fn eye(&self, params: &PlayerParams) -> Vector3 {
        self.feet + Vector3::UP * params.movement.eye_height_at(self.crouch)
    }

    /// Where a bot aims on this player: the head, or the middle of the body
    /// ([`bot::torso`]).
    fn aim_point(&self, params: &PlayerParams, head: bool) -> Vector3 {
        let eye = self.eye(params);
        if head {
            return eye + Vector3::UP * 0.05;
        }
        let prone = movement::prone_ease(self.crouch.max(1.0));
        to_godot(bot::torso(
            to_sim(self.feet),
            eye.y - self.feet.y,
            self.yaw,
            prone,
        ))
    }
}

/// The world a bot thinks in.
pub struct BotWorld<'a> {
    pub tick: Tick,
    pub players: &'a [BotPlayer],
    pub params: &'a PlayerParams,
    pub navigation: &'a mut BotNavigation,
    pub space: &'a mut Gd<PhysicsDirectSpaceState3D>,
    /// Spawn points on each team's own side, by team, for goals on the
    /// enemy's side. Teams can change sides (Search and Destroy's halftime).
    pub team_spawns: &'a [Vec<Vector3>; 2],
    /// The map's lanes (`BotLanes`), each a line of points from one team's
    /// side of the map to the other's.
    pub lanes: &'a [Vec<Vector3>],
    /// Every live grenade.
    pub grenades: &'a [BotGrenade],
    /// From when each team's bots may throw smoke again
    /// ([`TEAM_SMOKE_GAP`]).
    pub smoke_from: &'a mut [Tick; TEAM_COUNT],
    /// The frags bots are throwing or have thrown, for their teammates to
    /// keep clear of.
    pub frags_out: &'a mut Vec<FragOut>,
    /// Every smoke cloud.
    pub smokes: &'a [SmokeCloud],
    /// Throw checks left this tick ([`THROW_CHECKS_PER_TICK`]), shared by
    /// every bot.
    pub throw_checks: &'a mut u32,
    /// The enemies on this bot's side's minimap (`shooter_sim::radar`): who,
    /// where, and since when. Firing without a suppressor puts a player
    /// there for a few seconds.
    pub radar: &'a [RadarDot],
}

/// An enemy on a bot's minimap: who, where, and since which tick.
pub type RadarDot = (u8, Vector3, Tick);

/// Where a Hard bot's fake plant or defuse is ([`BotBrain::fake_use`]).
#[derive(Clone, Copy, Debug, PartialEq)]
enum FakeUse {
    /// Tapping interact, as if to plant or defuse.
    Tap,
    /// Let go, watching where the enemy was for whoever comes to stop it.
    Watch(Vector3),
}

/// A live grenade, as bots know it.
#[derive(Clone, Copy, Debug)]
pub struct BotGrenade {
    pub kind: Kind,
    pub position: Vector3,
}

/// A frag a bot is throwing: where it means it to go off, and by when. Its
/// team's bots know at once, as a called "frag out": a cooked one goes off as
/// it lands, too late to run from.
#[derive(Clone, Copy)]
pub struct FragOut {
    pub team: Team,
    pub by: u8,
    pub at: Vector3,
    pub until: Tick,
}

/// Seconds a called frag stays called past its fuse: the turn to the throw,
/// and the wind-up.
const FRAG_OUT_SPARE: f32 = 0.8;
/// How far outside a teammate's coming blast bots stop, in metres.
const FRAG_OUT_EDGE: f32 = 2.5;

impl BotWorld<'_> {
    /// The frags `me`'s teammates have out on its floor, and how far off each
    /// goes off.
    fn mates_frags(&self, me: &BotPlayer) -> impl Iterator<Item = (Vector3, f32)> {
        let (team, id, feet, tick) = (me.team, me.id, me.feet, self.tick);
        self.frags_out
            .iter()
            .filter(move |f| f.team == team && f.by != id && tick < f.until)
            .map(move |f| (f.at, f.at.distance_to(feet)))
    }

    /// Whether a bot of `team` may throw smoke now: one cloud a team at a
    /// time.
    fn may_smoke(&self, team: Team) -> bool {
        self.tick >= self.smoke_from[usize::from(team.min(1))]
    }

    /// Whether smoke hides `to` from `from`, by the rule for everyone.
    fn smoke_between(&self, from: Vector3, to: Vector3) -> bool {
        let (from, to) = (to_sim(from), to_sim(to));
        equipment::smoke_hides(self.smokes.iter().copied(), from, to)
    }
}

/// A throw under way: turning to it, then holding the button.
#[derive(Clone, Copy, Debug)]
struct Throwing {
    kind: Kind,
    view: Vec2,
    /// Ticks to hold the button from the pin.
    hold: Tick,
    started: Tick,
    /// The tick the button went down, once it has, and how many of the
    /// kind were carried before it.
    pressed: Option<Tick>,
    carried: u8,
}

/// A flashbang's hold on a bot.
#[derive(Clone, Copy, Debug)]
struct Blind {
    from: Tick,
    until: Tick,
    /// Where the target was when it went white, to spray at.
    toward: Option<Vec2>,
}

pub struct BotBrain {
    pub skill: Skill,
    seed: u32,
    /// View yaw and pitch.
    look: Vec2,
    engagement: Option<Engagement>,
    /// Whether the engaged target was in sight at the last check.
    in_sight: bool,
    /// Whether only its head was: the body is behind cover.
    head_only: bool,
    /// An enemy's position when last seen, and the tick.
    last_seen: Option<(Vector3, Tick)>,
    /// Where the last shot that hurt this bot came from, and the tick.
    hurt_from: Option<(u8, Vector3, Tick)>,
    goal: Option<Vector3>,
    /// Lane points still to visit, in order, before the enemy's side.
    route: Vec<Vector3>,
    /// The lane `route` follows, so teammates spread over the lanes.
    lane: Option<usize>,
    /// A spot out of the enemy's sight, and the tick to leave it by.
    cover: Option<(Vector3, Tick)>,
    /// After a goal turned out unreachable: no new goal before this tick.
    replan_at: Tick,
    path: Vec<Vector3>,
    next_waypoint: usize,
    repath_at: Tick,
    /// Path updates in a row that found no way to the goal.
    unreachable: u32,
    stuck_since: (Vector3, Tick),
    stuck_strikes: u32,
    /// Backing out of a spot it got stuck in: the way, and until when; and
    /// how many times in a row it has had to.
    escape: Option<(Vec3, Tick)>,
    escapes: u32,
    strafe: f32,
    strafe_until: Tick,
    burst_until: Tick,
    pause_until: Tick,
    /// Toggles and taps need a release between presses.
    held: Held,
    counter: u32,
    /// The detour on the way to a far objective, picked once a life, and
    /// whether this life already picked (or finished) one.
    detour: Option<Vector3>,
    detour_picked: bool,
    /// A grenade throw under way.
    throwing: Option<Throwing>,
    /// No looking for a grenade chance before this tick.
    next_throw_check: Tick,
    /// Enemies seen at the last perception, with where and when.
    seen: Vec<(u8, Vector3, Tick)>,
    /// Blinded by a flashbang.
    blind: Option<Blind>,
    /// Already popped an objective's smoke this life.
    smoked: bool,
    /// Enemy steps heard out of sight: where, and when.
    heard: Option<(Vector3, Tick)>,
    /// A fake plant or defuse under way: where, since when, and where to
    /// watch; and the last spot one was considered, once a life per spot.
    fake: Option<(Vector3, Tick, Vector3)>,
    faked_at: Option<Vector3>,
    /// Fake plants and defuses, over the bot's life on the server (tests).
    pub fakes: u32,
    /// A minimap dot the bot is patrolling toward, since when; and no new
    /// patrol to a far dot before `next_patrol`.
    investigate: Option<(Vector3, Tick)>,
    next_patrol: Tick,
    /// A frag that can reach the bot: when the bot noticed it, and the spot
    /// on the navigation mesh to run to.
    danger: Option<(Tick, Vector3)>,
    /// Lanes taken and times in cover, over the bot's life on the server
    /// (tests).
    pub lanes_taken: u32,
    pub covers_taken: u32,
    /// Grenades thrown (frags, tacticals), times run from a frag, and
    /// times blinded (tests).
    pub frags_thrown: u32,
    pub tacticals_thrown: u32,
    pub flights: u32,
    pub flashed: u32,
    /// Takes every grenade chance, whatever its skill (tests).
    pub always_throw: bool,
    /// Stands where it is and presses nothing: no moving, shooting, or
    /// throwing (tests that need a bot only as a target).
    pub passive: bool,
}

#[derive(Default)]
struct Held {
    sprint: bool,
    crouch: bool,
    prone: bool,
    jump: bool,
    fire: bool,
    reload: bool,
    melee: bool,
}

impl BotBrain {
    pub fn new(skill: Skill, seed: u32) -> Self {
        Self {
            skill,
            seed,
            look: Vec2::ZERO,
            engagement: None,
            in_sight: false,
            head_only: false,
            last_seen: None,
            hurt_from: None,
            goal: None,
            route: Vec::new(),
            cover: None,
            replan_at: 0,
            path: Vec::new(),
            next_waypoint: 0,
            repath_at: 0,
            unreachable: 0,
            stuck_since: (Vector3::ZERO, 0),
            stuck_strikes: 0,
            escape: None,
            escapes: 0,
            strafe: 1.0,
            strafe_until: 0,
            burst_until: 0,
            pause_until: 0,
            held: Held::default(),
            counter: 0,
            detour: None,
            detour_picked: false,
            lanes_taken: 0,
            lane: None,
            covers_taken: 0,
            throwing: None,
            next_throw_check: 0,
            seen: Vec::new(),
            blind: None,
            smoked: false,
            heard: None,
            fake: None,
            faked_at: None,
            fakes: 0,
            investigate: None,
            next_patrol: 0,
            danger: None,
            frags_thrown: 0,
            tacticals_thrown: 0,
            flights: 0,
            flashed: 0,
            always_throw: false,
            passive: false,
        }
    }

    /// The bot's view (yaw, pitch).
    pub fn view(&self) -> Vec2 {
        self.look
    }

    /// Turns the bot to look at `view` at once (tests).
    pub fn face(&mut self, view: Vec2) {
        self.look = view;
    }

    /// Whether a flashbang still blinds the bot at `tick` (tests).
    pub fn blind_at(&self, tick: Tick) -> bool {
        self.blind.is_some_and(|b| tick < b.until)
    }

    /// Whether it is lining up or making a throw.
    pub fn throwing(&self) -> bool {
        self.throwing.is_some()
    }

    /// Whether the bot is running from a frag (tests).
    pub fn fleeing(&self) -> bool {
        self.danger.is_some()
    }

    /// The enemy the bot is fighting and can see, if any (tests).
    pub fn target_in_sight(&self) -> Option<u8> {
        self.engagement.filter(|_| self.in_sight).map(|e| e.target)
    }

    /// A flashbang landed `amount` (0 to 1, `equipment::flash_amount`) on
    /// the bot at `tick`: it sees nothing for a while, and sprays where its
    /// target was.
    /// Blinded by a flash of `amount`, for `scale` of the usual time
    /// (Tactical Mask).
    pub fn on_flashed(&mut self, amount: f32, scale: f32, tick: Tick) {
        let seconds = bot::blinded_for(amount) * scale;
        if seconds <= 0.0 {
            return;
        }
        let until = tick + (seconds * TICK_RATE as f32) as Tick;
        let toward = self.target_in_sight().map(|_| self.look);
        if self.blind.is_none_or(|b| b.until < until) {
            self.blind = Some(Blind {
                from: tick,
                until,
                toward: toward.or(self.blind.and_then(|b| b.toward)),
            });
        }
        self.flashed += 1;
        self.engagement = None;
        self.in_sight = false;
        self.danger = None;
    }

    /// Where the bot is headed and how many waypoints its path has (tests
    /// and the bench).
    pub fn route(&self) -> (Option<Vector3>, usize) {
        (self.goal, self.path.len())
    }

    /// The enemies the bot saw in the last few seconds: who, where their
    /// feet were, and the tick.
    pub fn sightings(&self) -> &[(u8, Vector3, Tick)] {
        &self.seen
    }

    /// The lane the bot is following, if any.
    pub fn lane(&self) -> Option<usize> {
        self.lane
    }

    /// The bot respawned facing `yaw`: forget the last life.
    pub fn on_spawn(&mut self, yaw: f32, tick: Tick) {
        self.look = Vec2::new(yaw, 0.0);
        self.engagement = None;
        self.in_sight = false;
        self.last_seen = None;
        self.hurt_from = None;
        self.goal = None;
        self.route.clear();
        self.lane = None;
        self.cover = None;
        self.path.clear();
        self.unreachable = 0;
        self.escape = None;
        self.escapes = 0;
        self.stuck_since = (Vector3::ZERO, tick);
        self.held = Held::default();
        self.detour = None;
        self.detour_picked = false;
        self.throwing = None;
        self.seen.clear();
        self.blind = None;
        self.smoked = false;
        self.heard = None;
        self.fake = None;
        self.faked_at = None;
        self.investigate = None;
        self.danger = None;
        self.next_throw_check = tick + TICK_RATE;
    }

    /// Someone shot this bot from `from`.
    pub fn on_hurt(&mut self, attacker: u8, from: Vector3, tick: Tick) {
        self.hurt_from = Some((attacker, from, tick));
    }

    /// An enemy at `killer` just killed a teammate close by: go for the trade,
    /// unless already in a fight.
    pub fn on_teammate_killed(&mut self, killer: Vector3, tick: Tick) {
        if !self.in_sight {
            self.last_seen = Some((killer, tick));
        }
    }

    fn random(&mut self) -> f32 {
        self.counter = self.counter.wrapping_add(1);
        rng::unit(self.seed, self.counter)
    }

    /// Decides this tick's input for the bot `me`, whose state is `state`,
    /// going for `objective` if the server gave one.
    pub fn think(
        &mut self,
        me: &BotPlayer,
        state: &Predicted,
        world: &mut BotWorld,
        objective: Option<BotObjective>,
    ) -> PlayerInput {
        let skill = self.skill.params();
        let tick = world.tick;
        if !me.alive || self.passive {
            self.engagement = None;
            self.throwing = None;
            self.blind = None;
            self.danger = None;
            return PlayerInput {
                yaw: self.look.x,
                pitch: self.look.y,
                ..Default::default()
            }
            .quantized();
        }
        if self.blind.is_some_and(|b| tick >= b.until) {
            self.blind = None;
        }
        let blind = self.blind.is_some();
        if !blind && (tick + u32::from(me.id)).is_multiple_of(PERCEPTION_INTERVAL) {
            let _profile = crate::profile::scope("bots/perceive");
            self.perceive(me, world, &skill);
            self.sense_grenades(me, world);
        }
        let look_before = self.look;
        if blind {
            let mut want = Want::default();
            self.stagger(state, tick, &skill, &mut want);
            self.keep_throwing(state, look_before, tick, &skill, &mut want);
            self.unstick(me, world, &mut want);
            return self.press(want, state);
        }
        let eye = me.eye(world.params);
        let target = self.engagement.and_then(|e| {
            world
                .players
                .iter()
                .find(|p| p.id == e.target && p.alive)
                .copied()
        });
        let mut want = Want::default();
        // Hurt and under fire: break off and get out of sight to heal. A
        // runner keeps running.
        let running =
            objective.is_some_and(|o| matches!(o.kind, ObjectiveKind::Run | ObjectiveKind::Use));
        if self.cover.is_none() && self.skill != Skill::Easy && !running {
            self.consider_cover(
                me,
                state,
                target.as_ref(),
                world,
                objective.and_then(|o| o.area),
            );
        }
        if let Some((spot, until)) = self.cover {
            // Reloaded and healed enough, with the enemy in sight from the
            // spot (a peek shows it): come out and fight from cover.
            let weapon = state.state.combat.weapon();
            let ready = u32::from(weapon.magazine) * 2 >= u32::from(weapon.id.def().magazine)
                && state.state.health >= PEEK_HEALTH;
            let peeked = ready && self.in_sight && target.is_some();
            if tick >= until || state.state.health >= 90.0 || running || peeked {
                self.cover = None;
                self.goal = None;
            } else {
                self.hide(me, spot, target.as_ref(), state, world, &skill, &mut want);
                self.flee(me, world, &skill, &mut want);
                self.keep_throwing(state, look_before, tick, &skill, &mut want);
                self.unstick(me, world, &mut want);
                return self.press(want, state);
            }
        }
        // Planting or defusing: hold interact and keep still, unless an enemy
        // is in sight, who is fought first.
        if objective.is_some_and(|o| o.kind == ObjectiveKind::Use)
            && !(self.in_sight && target.is_some())
        {
            if target.is_none() {
                self.engagement = None;
            }
            self.guard(me, state, world, &skill, None, &mut want);
            want.crouch = false;
            want.reload = false;
            // Smoke first, if the objective asks for it, then plant or defuse.
            if self.throwing.is_none() {
                self.consider_smoke(me, state, world, objective);
            }
            want.interact = self.throwing.is_none();
            // Hard bots with an enemy about bait it first: a tap of the
            // plant or defuse, then a look for whoever comes to stop it.
            if want.interact
                && let Some(FakeUse::Watch(at)) =
                    self.fake_use(me, world, objective.map_or(0.0, |o| o.bait))
            {
                want.interact = false;
                let eye = to_sim(me.eye(world.params));
                let mut view = look::bearing(eye, to_sim(at + Vector3::UP * 1.4));
                view.y = view.y.clamp(-0.3, 0.3);
                self.look = bot::turn_toward(look_before, view, skill.turn_rate, TICK_DT);
            }
            self.keep_throwing(state, look_before, tick, &skill, &mut want);
            return self.press(want, state);
        }
        match (self.engagement, target) {
            (Some(mut engagement), Some(target)) if self.in_sight => {
                engagement.update(&skill, TICK_DT);
                self.engagement = Some(engagement);
                self.fight(
                    &engagement,
                    me,
                    &target,
                    eye,
                    state,
                    world,
                    &skill,
                    &mut want,
                );
                // A runner shoots on the move instead of strafing in place.
                if let Some(objective) = objective
                    && objective.rushes(me.feet)
                    && let Some(direction) = self.toward(me, world, objective.goal)
                {
                    want.wish = bot::wish_toward(self.look.x, direction);
                    want.crouch = false;
                    want.aim = false;
                }
            }
            _ => {
                if target.is_none() {
                    self.engagement = None;
                }
                self.roam(me, state, world, &skill, objective, &mut want);
                if let Some(at) = objective.and_then(|o| o.suppress) {
                    self.suppress(me, state, world, &skill, look_before, at, &mut want);
                }
            }
        }
        if self.throwing.is_none()
            && self.danger.is_none()
            && (tick + u32::from(me.id)).is_multiple_of(PERCEPTION_INTERVAL)
        {
            self.consider_smoke(me, state, world, objective);
            if self.throwing.is_none() && !running {
                self.consider_throw(me, state, world, &skill, objective);
            }
        }
        self.flee(me, world, &skill, &mut want);
        self.mind_teammates(me, world, &mut want);
        self.keep_throwing(state, look_before, tick, &skill, &mut want);
        self.unstick(me, world, &mut want);
        self.press(want, state)
    }

    /// Looks for a grenade chance: enemies bunched together (a frag), or one
    /// hiding where it was just seen (a frag, or a flashbang). A chance the
    /// bot's skill takes is planned over flat ground first, then checked
    /// against the map: the flight must end near the target and the blast
    /// must reach it.
    fn consider_throw(
        &mut self,
        me: &BotPlayer,
        state: &Predicted,
        world: &mut BotWorld,
        skill: &SkillParams,
        objective: Option<BotObjective>,
    ) {
        let tick = world.tick;
        if tick < self.next_throw_check || *world.throw_checks == 0 {
            return;
        }
        let combat = &state.state.combat;
        let frag = combat.can_throw(Kind::Frag);
        let flash = combat.tactical == Kind::Flash && combat.can_throw(Kind::Flash);
        if !frag && !flash {
            return;
        }
        let feet = me.feet;
        let in_range = |p: Vector3, (near, far): (f32, f32)| {
            let d = horizontal_distance(p, feet);
            d >= near && d <= far
        };
        let recent = (GROUP_MEMORY * TICK_RATE as f32) as Tick;
        let group: Vec<Vec3> = self
            .seen
            .iter()
            .filter(|(_, p, t)| tick.saturating_sub(*t) <= recent && in_range(*p, FRAG_RANGE))
            .map(|(_, p, _)| to_sim(*p))
            .collect();
        let hidden = self.last_seen.filter(|(_, t)| {
            let age = tick.saturating_sub(*t) as f32 * TICK_DT;
            !self.in_sight && (HIDDEN_FOR.0..=HIDDEN_FOR.1).contains(&age)
        });
        // The nearest enemy seen lately on the objective's ground.
        let on_objective = |range: (f32, f32)| {
            let (center, radius) = objective?.area?;
            self.seen
                .iter()
                .filter(|(_, p, t)| {
                    tick.saturating_sub(*t) <= recent
                        && horizontal_distance(*p, center) <= radius
                        && in_range(*p, range)
                })
                .min_by(|a, b| {
                    horizontal_distance(a.1, feet).total_cmp(&horizontal_distance(b.1, feet))
                })
                .map(|(_, p, _)| *p)
        };
        let chance = if frag {
            bot::cluster(&group)
                .map(|(center, _)| (Kind::Frag, to_godot(center)))
                .or(on_objective(FRAG_RANGE).map(|p| (Kind::Frag, p)))
                .or(hidden
                    .filter(|(p, _)| in_range(*p, FRAG_RANGE))
                    .map(|(p, _)| (Kind::Frag, p)))
        } else {
            None
        }
        .or(on_objective(FLASH_THROW_RANGE)
            .filter(|_| flash)
            .map(|p| (Kind::Flash, p)))
        .or(hidden
            .filter(|(p, _)| flash && in_range(*p, FLASH_THROW_RANGE))
            .map(|(p, _)| (Kind::Flash, p)));
        let Some((kind, target)) = chance else {
            return;
        };
        if !self.always_throw && self.random() >= skill.grenade_chance {
            self.next_throw_check = tick + (THROW_PASS_SECONDS * TICK_RATE as f32) as Tick;
            return;
        }
        self.next_throw_check = tick + (THROW_CHECK_SECONDS * TICK_RATE as f32) as Tick;
        *world.throw_checks -= 1;
        let eye = state_feet(state)
            + Vector3::UP * state.state.movement.eye_height(&world.params.movement);
        let yaw = look::bearing(to_sim(eye), to_sim(target)).x;
        let hand = grenades::hand_point(world.space, eye, yaw);
        // Not cooked beside a teammate: shot with a short fuse in hand, the bot
        // would drop it on them.
        let margin = skill.cook_margin.filter(|_| {
            teammates(world.players, me).all(|p| p.feet.distance_to(feet) > equipment::FRAG_RADIUS)
        });
        let plans = bot::plan_throw(kind, to_sim(hand), to_sim(target), margin);
        let mut rays = CountingCollide {
            inner: SpaceCollide {
                space: &mut *world.space,
            },
            left: THROW_CHECK_RAYS,
        };
        for plan in plans.iter().filter(|p| p.miss < bot::MAX_MISS).take(2) {
            let grenade = Grenade::thrown(
                kind,
                to_sim(hand),
                plan.yaw,
                plan.pitch,
                Vec3::ZERO,
                plan.fuse,
            );
            let trace = bot::trace_flight(grenade, &mut rays, plan.fuse);
            if rays.left == 0 {
                break;
            }
            let blast = to_godot(bot::at_time(&trace, plan.fuse));
            if blast.distance_to(target) > bot::MAX_MISS {
                continue;
            }
            let lands = match kind {
                // Out of the thrower's own blast, and the blast reaches.
                Kind::Frag => {
                    blast.distance_to(feet) > equipment::FRAG_RADIUS
                        && grenades::blast_reaches(rays.inner.space, blast, target)
                }
                _ => grenades::clear_line(
                    rays.inner.space,
                    blast + Vector3::UP * equipment::BLAST_LIFT,
                    target + Vector3::UP * 1.5,
                ),
            };
            // And no teammate near it, or running there: their own frag would
            // kill them.
            let mates: Vec<(Vec3, Vec3)> = teammates(world.players, me)
                .map(|p| (to_sim(p.feet), p.velocity))
                .collect();
            if lands && (kind != Kind::Frag || bot::blast_spares(to_sim(blast), plan.fuse, &mates))
            {
                self.start_throw(kind, plan, tick);
                if kind == Kind::Frag {
                    let left = plan.hold + plan.fuse + FRAG_OUT_SPARE;
                    world.frags_out.retain(|f| tick < f.until);
                    world.frags_out.push(FragOut {
                        team: me.team,
                        by: me.id,
                        at: blast,
                        until: tick + (left * TICK_RATE as f32) as Tick,
                    });
                }
                return;
            }
        }
    }

    fn start_throw(&mut self, kind: Kind, plan: &bot::ThrowPlan, tick: Tick) {
        self.throwing = Some(Throwing {
            kind,
            view: Vec2::new(plan.yaw, plan.pitch),
            hold: (plan.hold * TICK_RATE as f32).ceil() as Tick,
            started: tick,
            pressed: None,
            carried: 0,
        });
    }

    /// Whether an enemy was seen, heard, or shown on the minimap lately within
    /// [`SMOKE_THREAT`] of `at`.
    fn enemy_known_near(&self, me: &BotPlayer, world: &BotWorld, at: Vector3) -> bool {
        let (reach, seconds) = SMOKE_THREAT;
        let recent = (seconds * TICK_RATE as f32) as Tick;
        let near = |p: Vector3| horizontal_distance(p, at) < reach;
        self.last_seen
            .is_some_and(|(p, t)| near(p) && world.tick.saturating_sub(t) < recent)
            || self.alert(me, world, f32::INFINITY).is_some_and(near)
    }

    /// Pops the smoke an objective asks for ([`BotObjective::smoke`]), once a
    /// life and one cloud a team at a time ([`TEAM_SMOKE_GAP`]): from [`OBJECTIVE_SMOKE_RANGE`], not on Easy (Black Ops 2's
    /// Recruits throw nothing), and not where a cloud already hangs (Black
    /// Ops 2: none within 6.5 m in the last 12 s, `bot_combat_throw_smoke`).
    fn consider_smoke(
        &mut self,
        me: &BotPlayer,
        state: &Predicted,
        world: &mut BotWorld,
        objective: Option<BotObjective>,
    ) {
        let Some((at, against)) = objective.and_then(|o| Some((o.smoke?, o.smoke_against))) else {
            return;
        };
        let combat = &state.state.combat;
        if self.skill == Skill::Easy
            || self.smoked
            || !world.may_smoke(me.team)
            || combat.tactical != Kind::Smoke
            || !combat.can_throw(Kind::Smoke)
        {
            return;
        }
        let distance = horizontal_distance(at, me.feet);
        if !(OBJECTIVE_SMOKE_RANGE.0..=OBJECTIVE_SMOKE_RANGE.1).contains(&distance)
            || (against && !self.enemy_known_near(me, world, at))
        {
            return;
        }
        let covered = world.smokes.iter().any(|cloud| {
            cloud.age < SMOKE_REUSE_SECONDS
                && horizontal_distance(to_godot(cloud.center), at) < SMOKE_REUSE_RADIUS
        });
        if covered {
            return;
        }
        let eye = me.eye(world.params);
        let plans = bot::plan_throw(Kind::Smoke, to_sim(eye), to_sim(at), None);
        if let Some(plan) = plans.first() {
            self.start_smoke(me, plan, world);
        }
    }

    fn start_smoke(&mut self, me: &BotPlayer, plan: &bot::ThrowPlan, world: &mut BotWorld) {
        self.start_throw(Kind::Smoke, plan, world.tick);
        self.smoked = true;
        world.smoke_from[usize::from(me.team.min(1))] =
            world.tick + (TEAM_SMOKE_GAP * TICK_RATE as f32) as Tick;
    }

    /// Pops smoke between the bot and `threat` as it breaks for cover across a
    /// lane: from a threat at range ([`COVER_SMOKE_THREAT`]), by the same
    /// limits as an objective's, and never on the objective's own ground.
    fn cover_with_smoke(
        &mut self,
        me: &BotPlayer,
        threat: Vector3,
        world: &mut BotWorld,
        state: &Predicted,
        area: Option<(Vector3, f32)>,
    ) {
        let combat = &state.state.combat;
        if self.smoked
            || !world.may_smoke(me.team)
            || combat.tactical != Kind::Smoke
            || !combat.can_throw(Kind::Smoke)
        {
            return;
        }
        let distance = horizontal_distance(threat, me.feet);
        if distance < COVER_SMOKE_THREAT {
            return;
        }
        let along = (distance * 0.5).clamp(SMOKE_THROW.0, SMOKE_THROW.1);
        let flat = Vector3::new(threat.x - me.feet.x, 0.0, threat.z - me.feet.z) / distance;
        let spot = world.navigation.closest_point(me.feet + flat * along);
        if area.is_some_and(|(center, reach)| horizontal_distance(spot, center) < reach) {
            return;
        }
        let eye = me.eye(world.params);
        let plans = bot::plan_throw(Kind::Smoke, to_sim(eye), to_sim(spot), None);
        if let Some(plan) = plans.first() {
            self.start_smoke(me, plan, world);
        }
    }

    /// Turns to a planned throw and works its button: down once the view is
    /// on it, held for the cook, then let go. Nothing else is fired, aimed,
    /// or reloaded meanwhile, and the bot stands to throw (it still runs
    /// from a frag).
    fn keep_throwing(
        &mut self,
        state: &Predicted,
        look_before: Vec2,
        tick: Tick,
        skill: &SkillParams,
        want: &mut Want,
    ) {
        let Some(mut plan) = self.throwing else {
            return;
        };
        let combat = &state.state.combat;
        let blind = self.blind.is_some();
        if !blind {
            self.look = bot::turn_toward(look_before, plan.view, skill.turn_rate, TICK_DT);
        }
        match plan.pressed {
            None => {
                if tick.saturating_sub(plan.started) > (THROW_GIVE_UP * TICK_RATE as f32) as Tick
                    || blind
                    || self.danger.is_some()
                {
                    self.throwing = None;
                    return;
                }
                if bot::view_gap(self.look, plan.view) > THROW_AIM || !combat.can_throw(plan.kind) {
                    want.fire = false;
                    return;
                }
                plan.pressed = Some(tick);
                plan.carried = combat.carried(plan.kind);
            }
            Some(pressed) => {
                // Started, and the hands are back: done.
                if !combat.throwing() && tick > pressed + 1 {
                    if combat.carried(plan.kind) >= plan.carried {
                        // It never came out.
                    } else if plan.kind.lethal() {
                        self.frags_thrown += 1;
                    } else {
                        self.tacticals_thrown += 1;
                    }
                    self.throwing = None;
                    return;
                }
            }
        }
        let held = plan.pressed.is_some_and(|p| tick < p + plan.hold);
        if plan.kind.lethal() {
            want.lethal = held;
        } else {
            want.tactical = held;
        }
        want.fire = false;
        want.aim = false;
        want.reload = false;
        want.melee = false;
        want.lunge = None;
        if self.danger.is_none() {
            want.wish = Vec2::ZERO;
            want.sprint = false;
        }
        self.throwing = Some(plan);
    }

    /// Notices frags that can reach the bot, whoever threw them (friendly fire
    /// is on), within [`bot::DANGER_RADIUS`], with the blast's line to
    /// its body clear. A few rays at most, and only for frags that close.
    fn sense_grenades(&mut self, me: &BotPlayer, world: &mut BotWorld) {
        let chest = me.feet + Vector3::UP * 1.1;
        let mut nearest: Option<(Vector3, f32)> = None;
        let world_tick = world.tick;
        for g in world.grenades.iter().filter(|g| g.kind == Kind::Frag) {
            let distance = g.position.distance_to(chest);
            if distance > bot::DANGER_RADIUS || nearest.is_some_and(|(_, d)| d <= distance) {
                continue;
            }
            if grenades::blast_reaches(world.space, g.position, me.feet) {
                nearest = Some((g.position, distance));
            }
        }
        // A teammate's, on its way to where the bot is.
        if nearest.is_none() {
            nearest = world
                .mates_frags(me)
                .filter(|(_, d)| *d <= equipment::FRAG_RADIUS)
                .min_by(|a, b| a.1.total_cmp(&b.1))
                .filter(|(at, _)| grenades::blast_reaches(world.space, *at, me.feet));
        }
        let run_to = |world: &mut BotWorld, at: Vector3, seed: u32| {
            let away = bot::flee_point(to_sim(me.feet), to_sim(at), seed);
            world.navigation.closest_point(to_godot(away))
        };
        self.danger = match (nearest, self.danger) {
            (Some((at, _)), Some((since, _))) => Some((since, run_to(world, at, self.seed))),
            (Some((at, _)), None) => {
                self.flights += 1;
                Some((world_tick, run_to(world, at, self.seed)))
            }
            (None, Some(_)) => {
                // Clear of it: plan the way on afresh.
                self.goal = None;
                self.path.clear();
                None
            }
            (None, None) => None,
        };
    }

    /// Runs from a frag that can reach the bot, once it has had time to
    /// react: sprinting away, still shooting if it has a target.
    fn flee(&mut self, me: &BotPlayer, world: &mut BotWorld, skill: &SkillParams, want: &mut Want) {
        let Some((since, spot)) = self.danger else {
            return;
        };
        let react = (skill.reaction * 0.6 * TICK_RATE as f32) as Tick;
        if world.tick.saturating_sub(since) < react {
            return;
        }
        let Some(direction) = self.toward(me, world, spot) else {
            return;
        };
        if self.engagement.is_none() || !self.in_sight {
            let mut view = look::bearing(Vec3::ZERO, Vec3::new(direction.x, 0.0, direction.z));
            view.y = 0.0;
            self.look = bot::turn_toward(self.look, view, skill.turn_rate, TICK_DT);
        }
        want.wish = bot::wish_toward(self.look.x, direction);
        want.sprint = want.wish.y > 0.8;
        want.crouch = false;
        want.aim = false;
        want.melee = false;
        want.lunge = None;
    }

    /// Keeps out of a teammate's coming blast, stopping short of it, and steps
    /// apart from teammates it stands in ([`bot::make_room`]).
    fn mind_teammates(&self, me: &BotPlayer, world: &BotWorld, want: &mut Want) {
        let (forward, right) = shooter_sim::movement::basis_from_yaw(self.look.x);
        let going = forward * want.wish.y + right * want.wish.x;
        let into = world.mates_frags(me).any(|(at, d)| {
            d < equipment::FRAG_RADIUS + FRAG_OUT_EDGE && to_sim(at - me.feet).dot(going) > 0.0
        });
        if into && self.danger.is_none() {
            want.wish = Vec2::ZERO;
            want.sprint = false;
        }
        let side = if me.id.is_multiple_of(2) { 1.0 } else { -1.0 };
        let room = bot::make_room(to_sim(me.feet), side, &teammate_feet(world.players, me));
        if room != Vec3::ZERO {
            let step = bot::wish_toward(self.look.x, room) * room.length();
            want.wish = (want.wish + step).clamp_length_max(1.0);
        }
    }

    /// Blinded: the view sweeps around where the target was (or wherever it
    /// faced), and with a target it sprays there in bursts; it backs off
    /// and sidesteps.
    fn stagger(&mut self, state: &Predicted, tick: Tick, skill: &SkillParams, want: &mut Want) {
        let Some(blind) = self.blind else {
            return;
        };
        let t = tick.saturating_sub(blind.from) as f32 * TICK_DT;
        let center = blind.toward.unwrap_or(self.look);
        let goal = center + bot::blind_wander(rng::hash(self.seed, blind.from), t);
        self.look = bot::turn_toward(self.look, goal, skill.turn_rate * 0.5, TICK_DT);
        if tick >= self.strafe_until {
            self.strafe = if self.random() < 0.5 { -1.0 } else { 1.0 };
            self.strafe_until = tick + TICK_RATE / 2;
        }
        want.wish = Vec2::new(self.strafe * 0.6, -0.5);
        want.crouch = state.state.movement.stance == Stance::Crouching;
        let weapon = state.state.combat.weapon();
        if blind.toward.is_none() || weapon.magazine == 0 {
            return;
        }
        if tick >= self.pause_until && tick >= self.burst_until {
            let burst = skill.burst * (0.8 + self.random() * 0.8);
            self.burst_until = tick + (burst * TICK_RATE as f32) as Tick;
            self.pause_until =
                self.burst_until + (skill.burst_pause * 1.5 * TICK_RATE as f32) as Tick;
        }
        want.fire = tick < self.burst_until;
    }

    /// Looks for enemies and picks the one to fight.
    fn perceive(&mut self, me: &BotPlayer, world: &mut BotWorld, skill: &SkillParams) {
        let eye = me.eye(world.params);
        let facing = to_godot(look::view_direction(self.look.x, 0.0));
        let tick = world.tick;
        let attacker = self
            .hurt_from
            .filter(|(_, _, t)| tick.saturating_sub(*t) < TICK_RATE)
            .map(|(id, _, _)| id);
        let current = self.engagement.map(|e| e.target);
        let mut best: Option<(u8, f32, Vector3, bool)> = None;
        let mut current_visible = false;
        self.seen
            .retain(|(_, _, t)| tick.saturating_sub(*t) < TICK_RATE * 4);
        for enemy in world
            .players
            .iter()
            .filter(|p| p.alive && p.team != me.team)
        {
            let body = enemy.aim_point(world.params, false);
            let to = body - eye;
            let distance = to.length();
            if distance > skill.sight_range {
                continue;
            }
            let flat = Vector3::new(to.x, 0.0, to.z).normalized_or_zero();
            let in_view = flat.dot(facing) >= (skill.fov * 0.5).cos();
            let hearing = perk::heard(enemy.perks, me.perks, true).range;
            let heard = distance < HEARING_RANGE * hearing;
            let noticed =
                in_view || heard || Some(enemy.id) == attacker || Some(enemy.id) == current;
            let head = enemy.eye(world.params);
            let mut clear =
                |at: Vector3| !world.smoke_between(eye, at) && clear_line(world.space, eye, at);
            // The body, or failing that the head: one looking over cover, or
            // lying behind rubble that hides all but the eyes.
            let seen = noticed && clear(body);
            let head_only = noticed && !seen && clear(head);
            if !seen && !head_only {
                // Steps heard through a wall or round a corner: turn to
                // where they come from. Crouched steps are too quiet.
                if heard && enemy.crouch < 0.5 {
                    self.heard = Some((enemy.feet, tick));
                }
                continue;
            }
            match self.seen.iter_mut().find(|(id, _, _)| *id == enemy.id) {
                Some(entry) => *entry = (enemy.id, enemy.feet, tick),
                None => self.seen.push((enemy.id, enemy.feet, tick)),
            }
            if Some(enemy.id) == current {
                current_visible = true;
            }
            // The current target wins ties, so bots do not flick between targets.
            let score = distance - if Some(enemy.id) == current { 8.0 } else { 0.0 };
            if best.is_none_or(|(_, b, _, _)| score < b) {
                best = Some((enemy.id, score, enemy.feet, head_only));
            }
        }
        self.in_sight = best.is_some();
        match best {
            Some((id, _, feet, head_only)) => {
                self.head_only = head_only;
                self.last_seen = Some((feet, tick));
                if current != Some(id) || !current_visible {
                    let seed = rng::hash(self.seed, tick);
                    self.engagement = Some(Engagement::new(id, skill, seed));
                    // A fresh target: pick a new strafe (and maybe crouch).
                    self.strafe_until = 0;
                }
            }
            None => {
                self.engagement = None;
            }
        }
    }

    #[allow(clippy::too_many_arguments)]
    fn fight(
        &mut self,
        engagement: &Engagement,
        me: &BotPlayer,
        target: &BotPlayer,
        eye: Vector3,
        state: &Predicted,
        world: &BotWorld,
        skill: &SkillParams,
        want: &mut Want,
    ) {
        let point = target.aim_point(world.params, engagement.at_head() || self.head_only);
        let bearing = look::bearing(to_sim(eye), to_sim(point));
        let distance = eye.distance_to(point);
        let (_, right) = movement::basis_from_yaw(bearing.x);
        let across = target.velocity.dot(right);
        let goal = bearing + engagement.aim_off(skill, distance, across);
        self.look = bot::turn_toward(self.look, goal, skill.turn_rate, TICK_DT);
        let tick = world.tick;
        let weapon = state.state.combat.weapon();
        let def = weapon.id.def();

        // Strafe, changing direction now and then.
        if tick >= self.strafe_until {
            self.strafe = if self.random() < 0.5 { -1.0 } else { 1.0 };
            let seconds = 0.6 + self.random() * 0.9;
            self.strafe_until = tick + (seconds * TICK_RATE as f32) as Tick;
            want.crouch = distance > 18.0 && self.random() < 0.25;
            // Hard bots up close drop-shot early in a fight, going prone as
            // they fire, or crouch mid-gunfight, dropping their head out of
            // the line of fire. Down, they stay down.
            let prone = state.state.movement.stance == Stance::Prone;
            if self.skill == Skill::Hard
                && distance < CROUCH_SHOT_RANGE
                && engagement.reacted(skill)
            {
                if prone
                    || (engagement.seen_for < DROP_SHOT_WINDOW && self.random() < DROP_SHOT_CHANCE)
                {
                    want.prone = true;
                } else if self.random() < 0.5 {
                    want.crouch = true;
                }
            }
        } else {
            want.crouch = state.state.movement.stance == Stance::Crouching;
            want.prone = state.state.movement.stance == Stance::Prone;
        }
        want.prone &= engagement.stays_prone();
        // Hard bots that run into a fight at a sprint slide into it.
        if self.skill == Skill::Hard
            && state.state.movement.sprinting
            && engagement.seen_for < SLIDE_WINDOW
            && (SLIDE_RANGE.0..SLIDE_RANGE.1).contains(&distance)
        {
            want.slide = true;
            want.crouch = true;
            want.wish = Vec2::new(self.strafe * 0.4, 1.0);
            return;
        }
        let prone = state.state.movement.stance == Stance::Prone;
        (want.wish, want.aim) = bot::fight_step(self.strafe, distance, def.pellets > 1, prone);

        // In arm's reach, or with nothing left in the gun, facing them, and no
        // teammate in the blade's way: knife (`bot::knifes`), lunging in as
        // players do.
        let reach = horizontal_distance(state_feet(state), target.feet);
        let facing = bot::view_gap(self.look, bearing) <= 25f32.to_radians();
        if self.skill != Skill::Easy
            && engagement.reacted(skill)
            && facing
            && bot::knifes(reach, weapon.magazine, engagement.roll)
            && state.state.combat.can_melee()
            && bot::line_of_fire_clear(
                to_sim(eye),
                self.look,
                (reach - KNIFE_PAST).max(0.0),
                &teammate_feet(world.players, me),
            )
        {
            want.melee = true;
            want.lunge = Some(melee::lunge_offset(state.position, to_sim(target.feet)));
            return;
        }
        if weapon.magazine == 0 {
            let (hand, other) = guns(state);
            match bot::empty_gun(hand, other, distance) {
                EmptyGun::Reload => want.reload = true,
                EmptyGun::Swap => want.swap = true,
                EmptyGun::Rush => {
                    want.wish.y = 1.0;
                    want.sprint = reach > melee::LUNGE_RANGE;
                    want.aim = false;
                }
            }
            return;
        }

        let on_target =
            bot::view_gap(self.look, bearing) <= skill.fire_cone + 0.6 / distance.max(1.0);
        if !engagement.reacted(skill) || !on_target {
            return;
        }
        // Friendly fire is on: never through a teammate. Step aside instead.
        let mates = teammate_feet(world.players, me);
        if !bot::line_of_fire_clear(to_sim(eye), self.look, distance, &mates) {
            return;
        }
        match def.fire_mode {
            FireMode::Auto => {
                if tick >= self.pause_until && tick >= self.burst_until {
                    let burst = skill.burst * (0.7 + self.random() * 0.6);
                    self.burst_until = tick + (burst * TICK_RATE as f32) as Tick;
                    self.pause_until =
                        self.burst_until + (skill.burst_pause * TICK_RATE as f32) as Tick;
                }
                want.fire = tick < self.burst_until;
            }
            FireMode::Semi | FireMode::Burst { .. } => {
                // Taps (one per burst), no faster than a person pulls a trigger.
                let between = match def.fire_mode {
                    FireMode::Burst { rounds, delay } => {
                        60.0 / def.rounds_per_minute * f32::from(rounds) + delay
                    }
                    _ => 60.0 / def.rounds_per_minute,
                };
                let gap = between.max(def.cycle_time).max(0.15)
                    * if self.skill == Skill::Easy { 1.6 } else { 1.15 };
                if tick >= self.pause_until {
                    want.fire = true;
                    self.pause_until = tick + (gap * TICK_RATE as f32) as Tick;
                }
            }
        }
    }

    /// Starts taking cover when hurt badly and recently shot, picking a spot
    /// nearby that the threat (the target, or whoever shot us) cannot see.
    fn consider_cover(
        &mut self,
        me: &BotPlayer,
        state: &Predicted,
        target: Option<&BotPlayer>,
        world: &mut BotWorld,
        area: Option<(Vector3, f32)>,
    ) {
        let tick = world.tick;
        let shot_at = self
            .hurt_from
            .filter(|(_, _, t)| tick.saturating_sub(*t) < TICK_RATE * 3 / 2);
        if state.state.health >= COVER_HEALTH || shot_at.is_none() {
            return;
        }
        let threat = match (target, shot_at) {
            (Some(target), _) => target.eye(world.params),
            (None, Some((_, from, _))) => from,
            (None, None) => return,
        };
        if let Some(spot) = self.find_cover(me, threat, world) {
            let until = tick + (COVER_SECONDS * TICK_RATE as f32) as Tick;
            self.cover = Some((spot, until));
            self.covers_taken += 1;
            self.set_goal(spot, tick);
            if self.throwing.is_none() {
                self.cover_with_smoke(me, threat, world, state, area);
            }
        }
    }

    /// The nearest reachable spot within [`COVER_RANGE`] where a standing
    /// player's chest is hidden from `threat`, not toward it.
    fn find_cover(
        &mut self,
        me: &BotPlayer,
        threat: Vector3,
        world: &mut BotWorld,
    ) -> Option<Vector3> {
        let start = self.random() * std::f32::consts::TAU;
        let mut best: Option<(Vector3, f32)> = None;
        for k in 0..12 {
            let angle = start + k as f32 * std::f32::consts::TAU / 12.0;
            let reach = COVER_RANGE.0 + self.random() * (COVER_RANGE.1 - COVER_RANGE.0);
            let probe = me.feet + Vector3::new(angle.cos(), 0.0, angle.sin()) * reach;
            let spot = world.navigation.closest_point(probe);
            let distance = horizontal_distance(spot, me.feet);
            if distance < 2.0 || (spot.y - me.feet.y).abs() > 1.5 {
                continue;
            }
            // Not closer to the threat than we are now.
            if horizontal_distance(spot, threat) < horizontal_distance(me.feet, threat) - 1.0 {
                continue;
            }
            if best.is_some_and(|(_, d)| d <= distance) {
                continue;
            }
            if clear_line(world.space, threat, spot + Vector3::UP * 1.2) {
                continue;
            }
            best = Some((spot, distance));
        }
        best.map(|(spot, _)| spot)
    }

    /// Runs to the cover spot, then crouches there, reloads, and watches for
    /// the threat.
    #[allow(clippy::too_many_arguments)]
    fn hide(
        &mut self,
        me: &BotPlayer,
        spot: Vector3,
        target: Option<&BotPlayer>,
        state: &Predicted,
        world: &mut BotWorld,
        skill: &SkillParams,
        want: &mut Want,
    ) {
        let weapon = state.state.combat.weapon();
        let def = weapon.id.def();
        let direction = (horizontal_distance(spot, me.feet) > 1.2)
            .then(|| self.toward(me, world, spot))
            .flatten();
        if let Some(direction) = direction {
            let mut view = look::bearing(Vec3::ZERO, Vec3::new(direction.x, 0.0, direction.z));
            view.y = 0.0;
            self.look = bot::turn_toward(self.look, view, skill.turn_rate * 0.7, TICK_DT);
            want.wish = bot::wish_toward(self.look.x, direction);
            want.sprint = want.wish.y > 0.8;
        } else {
            want.wish = Vec2::ZERO;
            // Crouched behind cover; once reloaded and patched up, stand
            // and look over it now and then (above Easy), so a threat still
            // there is seen and fought from cover.
            let ready = u32::from(weapon.magazine) * 2 >= u32::from(def.magazine)
                && state.state.health >= PEEK_HEALTH;
            let cycle = (PEEK_CYCLE * TICK_RATE as f32) as Tick;
            let peeking = self.skill != Skill::Easy
                && ready
                && (world.tick + u32::from(me.id) * 7) % cycle
                    >= cycle - (PEEK_SECONDS * TICK_RATE as f32) as Tick;
            want.crouch = !peeking;
            // Face where the threat would come from.
            let from = target.map(|t| t.feet).or(self.hurt_from.map(|(_, f, _)| f));
            if let Some(from) = from {
                let mut view = look::bearing(to_sim(me.eye(world.params)), to_sim(from));
                view.y = 0.0;
                self.look = bot::turn_toward(self.look, view, skill.turn_rate * 0.6, TICK_DT);
            }
        }
        want.reload = weapon.reserve > 0 && weapon.magazine < def.magazine;
        want.fire = false;
    }

    /// No enemy in sight: go for the objective, hunt the last enemy seen,
    /// face whoever shot us, or walk toward a goal.
    fn roam(
        &mut self,
        me: &BotPlayer,
        state: &Predicted,
        world: &mut BotWorld,
        skill: &SkillParams,
        objective: Option<BotObjective>,
        want: &mut Want,
    ) {
        let tick = world.tick;
        let memory = (MEMORY_SECONDS * TICK_RATE as f32) as Tick;
        // Searched where the enemy was last seen, and they are gone: stop
        // going back there.
        if self
            .last_seen
            .is_some_and(|(spot, _)| horizontal_distance(spot, me.feet) < 2.0)
        {
            self.last_seen = None;
        }
        // Without an objective, chase the last enemy seen. Defenders chase
        // only near their spot, attackers only near themselves, and runners
        // never: the objective comes first.
        let chase = |spot: Vector3| match objective {
            None => true,
            Some(o) => match o.kind {
                ObjectiveKind::Run | ObjectiveKind::Use => false,
                ObjectiveKind::Hold => o.goal.distance_to(spot) < o.leash,
                ObjectiveKind::Hunt => me.feet.distance_to(spot) < ATTACK_CHASE,
            },
        };
        // Otherwise, above Easy, patrol toward an enemy on the minimap: at
        // once when one is close, else every 5 to 10 seconds (Black Ops 2's
        // `bot_update_patrol`).
        if self.skill != Skill::Easy
            && self.investigate.is_none()
            && let Some((spot, distance)) = self.nearest_blip(me, world)
            && (distance < RADAR_RUSH || tick >= self.next_patrol)
            && chase(spot)
        {
            self.investigate = Some((spot, tick));
            let wait = RADAR_PATROL.0 + self.random() * (RADAR_PATROL.1 - RADAR_PATROL.0);
            self.next_patrol = tick + (wait * TICK_RATE as f32) as Tick;
        }
        let investigating = (INVESTIGATE_SECONDS * TICK_RATE as f32) as Tick;
        if self.investigate.is_some_and(|(spot, since)| {
            tick.saturating_sub(since) > investigating || horizontal_distance(spot, me.feet) < 2.0
        }) {
            self.investigate = None;
        }
        let lead = match self.last_seen {
            Some((spot, seen)) if tick.saturating_sub(seen) < memory && chase(spot) => Some(spot),
            _ => self.investigate.map(|(spot, _)| spot),
        };
        let hunting = if let Some(spot) = lead {
            if self.goal.is_none_or(|g| g.distance_to(spot) > 3.0) {
                self.set_goal(spot, tick);
            }
            true
        } else {
            false
        };
        let direction = match objective {
            Some(objective) if !hunting => {
                if objective.kind == ObjectiveKind::Hold
                    && horizontal_distance(objective.goal, me.feet) < HOLD_RADIUS
                {
                    // Arrived: nowhere to go until the spot changes.
                    self.goal = None;
                    self.path.clear();
                    self.guard(me, state, world, skill, Some(objective), want);
                    return;
                }
                let goal = match objective.kind {
                    ObjectiveKind::Hunt if !objective.direct => {
                        self.detour_to(me, world, objective.goal)
                    }
                    _ => objective.goal,
                };
                self.toward(me, world, goal)
            }
            _ => {
                if tick >= self.replan_at
                    && self
                        .goal
                        .is_none_or(|g| horizontal_distance(g, me.feet) < 2.0)
                {
                    let goal = self.pick_goal(me, world);
                    self.set_goal(goal, tick);
                }
                let direction = self.follow_path(me, world);
                if direction.is_none()
                    && self.goal.is_some()
                    && self.next_waypoint >= self.path.len()
                {
                    // As near as the way there gets (the spot is over a fence
                    // or up a wall): look somewhere else rather than stand
                    // here for good.
                    self.goal = None;
                    self.last_seen = None;
                    self.investigate = None;
                    self.replan_at = self.replan_at.max(tick + TICK_RATE / 2);
                }
                direction
            }
        };
        let Some(direction) = direction else {
            return;
        };
        // Look where we are going; turn toward a shot from behind first.
        let mut goal_view = look::bearing(Vec3::ZERO, Vec3::new(direction.x, 0.0, direction.z));
        goal_view.y = 0.0;
        let recently_hurt = self
            .hurt_from
            .filter(|(_, _, t)| tick.saturating_sub(*t) < TICK_RATE * 2);
        if let Some((_, from, _)) = recently_hurt {
            goal_view = look::bearing(to_sim(me.eye(world.params)), to_sim(from));
        } else if let Some(at) = self.alert(me, world, ALERT_WALKING) {
            // Something heard or on the minimap close by: watch that way.
            goal_view = look::bearing(to_sim(me.eye(world.params)), to_sim(at + Vector3::UP * 1.4));
        } else if self.skill != Skill::Easy
            && let Some(round) = self.corner_ahead(me)
        {
            // A turn just ahead: aim round it before stepping out.
            goal_view = look::bearing(Vec3::ZERO, Vec3::new(round.x, 0.0, round.z));
            goal_view.y = 0.0;
        }
        self.look = bot::turn_toward(self.look, goal_view, skill.turn_rate * 0.7, TICK_DT);
        want.wish = bot::wish_toward(self.look.x, direction);
        let calm = self
            .last_seen
            .is_none_or(|(_, t)| tick.saturating_sub(t) > TICK_RATE * 3)
            && recently_hurt.is_none();
        want.sprint = calm && want.wish.y > 0.8;
        // Stand up to move.
        want.crouch = false;
        let combat = &state.state.combat;
        let (hand, other) = guns(state);
        want.swap = calm && bot::changes_gun(combat.active == 0, hand, other);
        let weapon = combat.weapon();
        let def = weapon.id.def();
        want.reload =
            calm && weapon.reserve > 0 && u32::from(weapon.magazine) * 2 < u32::from(def.magazine);
    }

    fn set_goal(&mut self, goal: Vector3, tick: Tick) {
        self.goal = Some(goal);
        self.repath_at = tick;
        self.unreachable = 0;
    }

    /// The direction to walk toward `goal`: along the navigation mesh, and
    /// straight at it for the last couple of metres. `None` when there is
    /// nowhere to go (no path yet, or already there).
    fn toward(&mut self, me: &BotPlayer, world: &mut BotWorld, goal: Vector3) -> Option<Vec3> {
        if horizontal_distance(goal, me.feet) < OBJECTIVE_APPROACH
            && (goal.y - me.feet.y).abs() < 1.5
        {
            let direction = to_sim(goal - me.feet);
            return (Vec3::new(direction.x, 0.0, direction.z).length() > 0.2).then_some(direction);
        }
        // A goal that moved (a carrier on the run) needs a fresh path.
        if self.goal.is_none_or(|g| g.distance_to(goal) > 2.0) {
            self.set_goal(goal, world.tick);
        }
        self.follow_path(me, world)
    }

    /// Where to head for `goal`: the first time this life that a far goal
    /// comes up, a random point in the middle third of the way there (on the
    /// navigation mesh) to pass through first; then the goal itself.
    fn detour_to(&mut self, me: &BotPlayer, world: &mut BotWorld, goal: Vector3) -> Vector3 {
        if !self.detour_picked {
            self.detour_picked = true;
            let span = goal - me.feet;
            let length = horizontal_distance(goal, me.feet);
            if length > DETOUR_BEYOND {
                let axis = Vector3::new(span.x, 0.0, span.z) / length;
                self.detour = (0..12).find_map(|_| {
                    let point = world.navigation.random_point();
                    let along = (point - me.feet).dot(axis) / length;
                    ((0.3..0.7).contains(&along) && world.navigation.reaches(me.feet, point))
                        .then_some(point)
                });
            }
        }
        match self.detour {
            Some(detour) if horizontal_distance(detour, me.feet) > DETOUR_RADIUS => detour,
            _ => {
                self.detour = None;
                goal
            }
        }
    }

    /// The direction to the next waypoint on the path to `self.goal`,
    /// repathing every couple of seconds.
    fn follow_path(&mut self, me: &BotPlayer, world: &mut BotWorld) -> Option<Vec3> {
        let tick = world.tick;
        if tick >= self.repath_at || (self.path.is_empty() && self.unreachable == 0) {
            let goal = self.goal?;
            self.path = world.navigation.path(me.feet, goal);
            self.next_waypoint = 1.min(self.path.len());
            self.repath_at = tick + (REPATH_SECONDS * TICK_RATE as f32) as Tick;
            if self.path.len() < 2 {
                self.unreachable += 1;
                // The bot may stand on a scrap of mesh cut off from the rest
                // (a kerb or a ledge the bake left apart): walk straight at
                // the goal for a moment, jumping when blocked
                // ([`Self::unstick`]), to get back onto the mesh.
                if self.unreachable <= STRANDED_TRIES {
                    self.repath_at = tick + TICK_RATE / 2;
                    let straight = to_sim(goal - me.feet);
                    let flat = Vec3::new(straight.x, 0.0, straight.z);
                    return (flat.length() > WAYPOINT_RADIUS).then_some(flat);
                }
                // Unreachable: drop the route and plan again in a moment.
                self.unreachable = 0;
                self.goal = None;
                self.route.clear();
                self.lane = None;
                self.replan_at = tick + TICK_RATE / 2;
            } else {
                self.unreachable = 0;
            }
        }
        if self.path.len() < 2
            && let Some(goal) = self.goal
        {
            let straight = to_sim(goal - me.feet);
            let flat = Vec3::new(straight.x, 0.0, straight.z);
            return (flat.length() > WAYPOINT_RADIUS).then_some(flat);
        }
        while self.next_waypoint < self.path.len()
            && horizontal_distance(self.path[self.next_waypoint], me.feet) < WAYPOINT_RADIUS
        {
            self.next_waypoint += 1;
        }
        let waypoint = self.path.get(self.next_waypoint).copied()?;
        Some(to_sim(waypoint - me.feet))
    }

    /// The way round a corner the bot's path turns just ahead, if it does:
    /// the direction of the leg after the next waypoint, when that waypoint
    /// is within [`CORNER_LOOK`] metres and the path bends more than
    /// [`CORNER_ANGLE`] there.
    fn corner_ahead(&self, me: &BotPlayer) -> Option<Vec3> {
        let next = *self.path.get(self.next_waypoint)?;
        let after = *self.path.get(self.next_waypoint + 1)?;
        if horizontal_distance(next, me.feet) > CORNER_LOOK {
            return None;
        }
        let flat = |v: Vector3| Vec3::new(v.x, 0.0, v.z).normalize_or_zero();
        let leg = flat(next - me.feet);
        let round = flat(after - next);
        (leg.length() > 0.0 && round.length() > 0.0 && leg.dot(round) < CORNER_ANGLE.cos())
            .then_some(round)
    }

    /// A Hard bot's fake plant or defuse at `me.feet`: once a life per spot,
    /// with `chance` ([`BotObjective::bait`]), when an enemy is about (seen in the last few seconds,
    /// heard, or on the minimap close by). `None` once it is over or not
    /// done: hold interact for real.
    fn fake_use(&mut self, me: &BotPlayer, world: &BotWorld, chance: f32) -> Option<FakeUse> {
        let tick = world.tick;
        let ticks = |seconds: f32| (seconds * TICK_RATE as f32) as Tick;
        if let Some((spot, started, watch)) = self.fake {
            if horizontal_distance(spot, me.feet) > 1.0 {
                self.fake = None;
                return None;
            }
            let age = tick.saturating_sub(started);
            return if age < ticks(FAKE_TAP) {
                Some(FakeUse::Tap)
            } else if age < ticks(FAKE_TAP + FAKE_WATCH) {
                Some(FakeUse::Watch(watch))
            } else {
                None
            };
        }
        if self.skill != Skill::Hard
            || self
                .faked_at
                .is_some_and(|at| horizontal_distance(at, me.feet) < 3.0)
        {
            return None;
        }
        let seen = self
            .last_seen
            .filter(|(_, t)| tick.saturating_sub(*t) < ticks(FAKE_THREAT_SECONDS))
            .map(|(at, _)| at);
        let threat = seen.or(self.alert(me, world, FAKE_THREAT_RANGE));
        self.faked_at = Some(me.feet);
        let at = threat?;
        if self.random() >= chance {
            return None;
        }
        self.fakes += 1;
        self.fake = Some((me.feet, tick, at));
        Some(FakeUse::Tap)
    }

    /// Where the bot should watch, if anywhere: steps it heard in the last
    /// couple of seconds, or the nearest enemy on its minimap within
    /// `reach` metres.
    fn alert(&self, me: &BotPlayer, world: &BotWorld, reach: f32) -> Option<Vector3> {
        let recent = (HEARD_SECONDS * TICK_RATE as f32) as Tick;
        if let Some((at, t)) = self.heard
            && world.tick.saturating_sub(t) < recent
        {
            return Some(at);
        }
        self.nearest_blip(me, world)
            .filter(|(_, d)| *d < reach)
            .map(|(at, _)| at)
    }

    /// The nearest enemy on the bot's minimap, and how far it is.
    fn nearest_blip(&self, me: &BotPlayer, world: &BotWorld) -> Option<(Vector3, f32)> {
        world
            .radar
            .iter()
            .map(|(_, at, _)| (*at, horizontal_distance(*at, me.feet)))
            .filter(|(_, d)| *d < RADAR_PATROL_RANGE)
            .min_by(|a, b| a.1.total_cmp(&b.1))
    }

    /// Fires bursts into the smoke at `at` from a held spot, over the
    /// charge's height: nobody sees who is defusing in there, and they have to
    /// keep still. Not through a wall or a teammate.
    #[allow(clippy::too_many_arguments)]
    fn suppress(
        &mut self,
        me: &BotPlayer,
        state: &Predicted,
        world: &mut BotWorld,
        skill: &SkillParams,
        look_before: Vec2,
        at: Vector3,
        want: &mut Want,
    ) {
        let eye = me.eye(world.params);
        let mark = at + Vector3::UP * SUPPRESS_HEIGHT;
        let weapon = state.state.combat.weapon();
        if want.wish.length() > 0.1
            || weapon.magazine == 0
            || !world.smoke_between(eye, mark)
            || !clear_line(world.space, eye, mark)
        {
            return;
        }
        // A sweep across the charge and whoever stands at either side of it.
        let sway = fmath::sin_cos(world.tick as f32 * TICK_DT * 4.0).0 * AROUND_REACH;
        let distance = eye.distance_to(mark).max(1.0);
        let view = look::bearing(to_sim(eye), to_sim(mark)) + Vec2::new(sway / distance, 0.0);
        self.look = bot::turn_toward(look_before, view, skill.turn_rate, TICK_DT);
        want.reload = false;
        want.aim = distance > 8.0;
        let mates = teammate_feet(world.players, me);
        if bot::view_gap(self.look, view) > 0.06
            || !bot::line_of_fire_clear(to_sim(eye), self.look, distance, &mates)
        {
            return;
        }
        let tick = world.tick;
        if tick >= self.pause_until && tick >= self.burst_until {
            self.burst_until = tick + (SUPPRESS_BURST.0 * TICK_RATE as f32) as Tick;
            self.pause_until = self.burst_until + (SUPPRESS_BURST.1 * TICK_RATE as f32) as Tick;
        }
        want.fire = tick < self.burst_until;
    }

    /// Stands guard at a held spot: crouched now and then (never while it has
    /// something to watch, which it might not see from there), turning toward a
    /// shot, a teammate's killer, or something heard, and otherwise looking
    /// around slowly: at what the spot is there to watch and the way in to it,
    /// if the objective says. Reloads while nothing happens.
    fn guard(
        &mut self,
        me: &BotPlayer,
        state: &Predicted,
        world: &BotWorld,
        skill: &SkillParams,
        objective: Option<BotObjective>,
        want: &mut Want,
    ) {
        let tick = world.tick;
        let watch = objective.and_then(|o| o.watch);
        let approach = objective.and_then(|o| o.approach);
        let toward = |at: Vector3| look::bearing(to_sim(me.eye(world.params)), to_sim(at));
        if tick >= self.strafe_until {
            // A new direction to watch every couple of seconds: what the spot
            // is there to watch, two times in three.
            let seconds = 1.5 + self.random() * 2.0;
            self.strafe_until = tick + (seconds * TICK_RATE as f32) as Tick;
            self.strafe = match (watch, approach) {
                (Some(at), _) if self.random() < 0.67 => toward(at).x,
                (_, Some(at)) => toward(at).x,
                _ => (self.random() - 0.5) * std::f32::consts::TAU,
            };
        }
        let mut goal_view = Vec2::new(self.strafe, 0.0);
        let seen = self
            .last_seen
            .filter(|(_, t)| tick.saturating_sub(*t) < (MEMORY_SECONDS * TICK_RATE as f32) as Tick)
            .map(|(at, _)| at);
        if let Some((_, from, t)) = self.hurt_from
            && tick.saturating_sub(t) < TICK_RATE * 2
        {
            goal_view = look::bearing(to_sim(me.eye(world.params)), to_sim(from));
        } else if let Some(at) = self.alert(me, world, ALERT_GUARDING) {
            // Watch where the enemy was heard or shows on the minimap.
            goal_view = toward(at + Vector3::UP * 1.4);
            goal_view.y = goal_view.y.clamp(-0.3, 0.3);
        } else if let Some(at) = seen {
            // Where one just went out of sight, or killed a teammate from.
            goal_view = toward(at + Vector3::UP * 1.4);
            goal_view.y = goal_view.y.clamp(-0.3, 0.3);
        } else {
            let weapon = state.state.combat.weapon();
            want.reload = weapon.reserve > 0
                && u32::from(weapon.magazine) * 2 < u32::from(weapon.id.def().magazine);
        }
        self.look = bot::turn_toward(self.look, goal_view, skill.turn_rate * 0.4, TICK_DT);
        // Not where crouching would lose sight of what it is there to watch.
        want.crouch = watch.is_none() && rng::unit(self.seed, tick / (TICK_RATE * 6)) < 0.4;
    }

    /// Somewhere to go: the enemy's side half the time, anywhere otherwise.
    fn pick_goal(&mut self, me: &BotPlayer, world: &mut BotWorld) -> Vector3 {
        // The next point of the lane being followed, or a new lane: the one
        // with the fewest teammates on it.
        if !self.route.is_empty() {
            return self.route.remove(0);
        }
        self.lane = None;
        if !world.lanes.is_empty() && self.random() < LANE_CHANCE {
            self.route = self.lane_route(me, world);
            if !self.route.is_empty() {
                self.lanes_taken += 1;
                return self.route.remove(0);
            }
        }
        let enemy_side = &world.team_spawns[usize::from(1 - me.team.min(1))];
        if !enemy_side.is_empty() && self.random() < 0.45 {
            let i = (self.random() * enemy_side.len() as f32) as usize;
            return enemy_side[i.min(enemy_side.len() - 1)];
        }
        world.navigation.random_reachable_point(me.feet)
    }

    /// The rest of the least crowded lane, from where the bot is toward the
    /// enemy's side, then a spawn there. Empty at the far end already.
    /// Teammates count by the lane they follow: bots leave the spawn
    /// together, where every lane starts, so where they stand says nothing.
    fn lane_route(&mut self, me: &BotPlayer, world: &mut BotWorld) -> Vec<Vector3> {
        let mut best: Option<(usize, f32)> = None;
        for (i, lane) in world.lanes.iter().enumerate() {
            let crowd = world
                .players
                .iter()
                .filter(|p| p.alive && p.id != me.id && p.team == me.team)
                .filter(|p| match p.lane {
                    Some(followed) => followed == i,
                    None => lane
                        .iter()
                        .any(|q| horizontal_distance(*q, p.feet) < LANE_RADIUS),
                })
                .count() as f32;
            let score = crowd + self.random() * 0.9;
            if best.is_none_or(|(_, b)| score < b) {
                best = Some((i, score));
            }
        }
        let Some((lane, _)) = best else {
            return Vec::new();
        };
        // A team heads away from its own spawns toward the enemy's, wherever
        // they are this round: along X on maps whose teams start west and
        // east, along Z on maps whose teams start north and south.
        let team = usize::from(me.team.min(1));
        let centroid = |points: &[Vector3]| {
            (!points.is_empty()).then(|| {
                let sum = points.iter().fold(Vector3::ZERO, |a, p| a + *p);
                sum / points.len() as f32
            })
        };
        let between = match (
            centroid(&world.team_spawns[team]),
            centroid(&world.team_spawns[1 - team]),
        ) {
            (Some(own), Some(enemy)) => Some(Vector3::new(enemy.x - own.x, 0.0, enemy.z - own.z)),
            _ => None,
        };
        let toward = match between {
            Some(d) if d.length() > 1.0 => d.normalized(),
            _ => {
                let east = match me.team {
                    0 => true,
                    1 => false,
                    _ => me.feet.x < 0.0,
                };
                Vector3::new(if east { 1.0 } else { -1.0 }, 0.0, 0.0)
            }
        };
        let along = |p: &Vector3| p.x * toward.x + p.z * toward.z;
        let mut points = world.lanes[lane].clone();
        if let (Some(first), Some(last)) = (points.first(), points.last())
            && along(last) < along(first)
        {
            points.reverse();
        }
        let ahead = |p: &Vector3| along(p) > along(&me.feet) + 3.0;
        let mut route: Vec<Vector3> = points.into_iter().filter(ahead).collect();
        if route.is_empty() {
            return route;
        }
        self.lane = Some(lane);
        let enemy_side = &world.team_spawns[1 - team];
        if !enemy_side.is_empty() {
            let i = (self.random() * enemy_side.len() as f32) as usize;
            route.push(enemy_side[i.min(enemy_side.len() - 1)]);
        }
        route
    }

    /// Jumps when the bot stops getting anywhere. If that does not free it,
    /// it backs out for a moment toward the nearest point on the navigation
    /// mesh (a bot cutting a corner can wedge itself into a nook the mesh
    /// leaves out), or, when it is already on the mesh or that failed too,
    /// any way but the one it was going; then it plans its way afresh.
    fn unstick(&mut self, me: &BotPlayer, world: &mut BotWorld, want: &mut Want) {
        let tick = world.tick;
        if let Some((direction, until)) = self.escape {
            if tick < until {
                want.wish = bot::wish_toward(self.look.x, direction);
                want.sprint = false;
                want.crouch = false;
                return;
            }
            self.escape = None;
            self.path.clear();
            self.repath_at = tick;
        }
        let moving = want.wish.length() > 0.5 && self.engagement.is_none();
        let (since_pos, since_tick) = self.stuck_since;
        if !moving || horizontal_distance(since_pos, me.feet) > 0.6 {
            self.stuck_since = (me.feet, tick);
            self.stuck_strikes = 0;
            if horizontal_distance(since_pos, me.feet) > 2.0 {
                self.escapes = 0;
            }
            return;
        }
        if tick.saturating_sub(since_tick) > (STUCK_SECONDS * TICK_RATE as f32) as Tick {
            want.jump = true;
            self.stuck_strikes += 1;
            self.stuck_since = (me.feet, tick);
            if self.stuck_strikes >= 2 {
                let mesh = world.navigation.closest_point(me.feet);
                let to_mesh = to_sim(mesh - me.feet);
                let to_mesh = Vec3::new(to_mesh.x, 0.0, to_mesh.z);
                let direction = if self.escapes == 0 && to_mesh.length() > 0.25 {
                    to_mesh
                } else {
                    // Away from where it was trying to go, give or take.
                    let (forward, right) = shooter_sim::movement::basis_from_yaw(self.look.x);
                    let going = forward * want.wish.y + right * want.wish.x;
                    let turn = std::f32::consts::PI + (self.random() - 0.5) * 2.4;
                    let (sin, cos) = turn.sin_cos();
                    Vec3::new(
                        going.x * cos - going.z * sin,
                        0.0,
                        going.x * sin + going.z * cos,
                    )
                };
                self.escapes += 1;
                self.escape = Some((
                    direction,
                    tick + (ESCAPE_SECONDS * TICK_RATE as f32) as Tick,
                ));
                self.goal = None;
                self.path.clear();
                self.stuck_strikes = 0;
            }
        }
    }

    /// Turns what the bot wants into an input, releasing toggles and taps
    /// between presses.
    fn press(&mut self, mut want: Want, state: &Predicted) -> PlayerInput {
        let movement = &state.state.movement;
        // A bot slides only when it means to (Hard). A slide counts as down,
        // so a bot that wants to crouch doesn't press again and cancel it.
        let crouched = movement.stance != Stance::Standing;
        // Otherwise crouching while sprinting would slide. Let go of the
        // stick for a tick instead, which ends the sprint, and crouch on the
        // next one.
        let ends_sprint = want.crouch && !crouched && movement.sprinting && !want.slide;
        if ends_sprint {
            want.wish = Vec2::ZERO;
            want.sprint = false;
        }
        // Prone has its own button: down when wanted, and up (standing)
        // before any crouch is pressed.
        let prone_now = movement.stance == Stance::Prone;
        let prone = want.prone != prone_now && !self.held.prone;
        let crouch = want.crouch != crouched
            && !self.held.crouch
            && !ends_sprint
            && !want.prone
            && !prone_now;
        let sprint = want.sprint && !movement.sprinting && !self.held.sprint;
        let jump = want.jump && !self.held.jump;
        let fire = want.fire && !(self.held.fire && is_semi(state));
        let reload = want.reload && !self.held.reload;
        let melee = want.melee && !self.held.melee;
        self.held = Held {
            sprint,
            crouch,
            prone,
            jump,
            fire,
            reload,
            melee,
        };
        PlayerInput {
            wish: want.wish,
            yaw: self.look.x,
            pitch: self.look.y,
            jump,
            sprint,
            crouch,
            prone,
            fire,
            aim: want.aim,
            reload,
            melee,
            lunge: want.lunge.filter(|_| melee),
            // Held, not tapped: holding cooks, letting go throws.
            lethal: want.lethal,
            tactical: want.tactical,
            interact: want.interact,
            switch_to: want.swap.then(|| 1 - state.state.combat.active),
            ..Default::default()
        }
        .quantized()
    }
}

/// The living teammates of `me`.
fn teammates<'a>(
    players: &'a [BotPlayer],
    me: &'a BotPlayer,
) -> impl Iterator<Item = &'a BotPlayer> {
    players
        .iter()
        .filter(|p| p.alive && p.team == me.team && p.id != me.id)
}

/// Where the living teammates of `me` stand.
fn teammate_feet(players: &[BotPlayer], me: &BotPlayer) -> Vec<Vec3> {
    teammates(players, me).map(|p| to_sim(p.feet)).collect()
}

/// The rounds in the gun in a bot's hands and in its other gun, if it
/// carries one.
fn guns(state: &Predicted) -> (bot::Rounds, Option<bot::Rounds>) {
    let combat = &state.state.combat;
    let rounds = |weapon: &WeaponState| bot::Rounds {
        magazine: weapon.magazine.into(),
        reserve: weapon.reserve.into(),
    };
    let other = combat.slots.get(usize::from(1 - combat.active));
    (
        rounds(combat.weapon()),
        other.filter(|slot| slot.carried).map(rounds),
    )
}

/// A bot's feet, from its own simulation.
fn state_feet(state: &Predicted) -> Vector3 {
    to_godot(state.position)
}

#[derive(Default)]
struct Want {
    wish: Vec2,
    sprint: bool,
    crouch: bool,
    jump: bool,
    fire: bool,
    aim: bool,
    reload: bool,
    melee: bool,
    lunge: Option<Vec2>,
    lethal: bool,
    tactical: bool,
    /// Hold interact (plant or defuse the charge).
    interact: bool,
    /// Crouch at a sprint on purpose: slide.
    slide: bool,
    /// Lie prone (Hard bots' drop shot).
    prone: bool,
    /// Draw the other gun.
    swap: bool,
}

/// The map as a grenade's world, casting no more than `left` rays: a throw
/// check stops when its budget runs out.
struct CountingCollide<'a> {
    inner: SpaceCollide<'a>,
    left: usize,
}

impl Collide for CountingCollide<'_> {
    fn sweep(&mut self, from: Vec3, to: Vec3) -> Option<equipment::Contact> {
        if self.left == 0 {
            return None;
        }
        self.left -= 1;
        self.inner.sweep(from, to)
    }
}

/// Whether the trigger must be let go between shots (semi-automatics and bursts).
fn is_semi(state: &Predicted) -> bool {
    !matches!(
        state.state.combat.weapon().id.def().fire_mode,
        FireMode::Auto
    )
}

fn horizontal_distance(a: Vector3, b: Vector3) -> f32 {
    Vector2::new(a.x - b.x, a.z - b.z).length()
}

/// The most glass panes a bot sees through on one line.
const SEE_THROUGH_GLASS: usize = 3;

/// Whether nothing on the map that blocks sight lies between `from` and `to`.
/// Glass (colliders tagged `surface = "glass"`, such as an office partition)
/// stops players but not eyes or rounds, so a bot sees, and is seen, through
/// it; it is no cover either.
fn clear_line(space: &mut Gd<PhysicsDirectSpaceState3D>, from: Vector3, to: Vector3) -> bool {
    let mut exclude: Array<Rid> = Array::new();
    for _ in 0..=SEE_THROUGH_GLASS {
        let Some(mut query) = godot::classes::PhysicsRayQueryParameters3D::create_ex(from, to)
            .collision_mask(WORLD_LAYER)
            .done()
        else {
            return false;
        };
        query.set_exclude(&exclude);
        let hit = space.intersect_ray(&query);
        if hit.is_empty() {
            return true;
        }
        let collider = hit
            .get("collider")
            .and_then(|c| c.try_to::<Gd<Node>>().ok());
        if crate::player::surface_of(collider.as_ref()) != "glass" {
            return false;
        }
        let Some(rid) = hit.get("rid").and_then(|r| r.try_to::<Rid>().ok()) else {
            return false;
        };
        exclude.push(rid);
    }
    false
}

#[cfg(test)]
mod tests {
    use super::*;
    use shooter_sim::movement::MoveEnv;
    use shooter_sim::player::{self, PlayerState};

    #[test]
    fn bake_area_wraps_the_points_with_a_margin() {
        assert!(bake_area(std::iter::empty()).is_none());
        let area = bake_area([
            Vector3::new(-10.0, 0.0, 5.0),
            Vector3::new(20.0, 3.0, -15.0),
        ])
        .expect("an area");
        assert_eq!(area.position, Vector3::new(-50.0, -20.0, -55.0));
        assert_eq!(area.end(), Vector3::new(60.0, 43.0, 45.0));
    }

    /// Steps a bot that holds `want` through the players' rules on open, flat
    /// ground, and returns every stance it passed through.
    fn run(
        brain: &mut BotBrain,
        p: &mut Predicted,
        want: impl Fn() -> Want,
        ticks: u32,
    ) -> Vec<Stance> {
        let params = PlayerParams::default();
        let env = MoveEnv {
            on_floor: true,
            can_stand: true,
            can_crouch: true,
            can_prone: true,
            ledge: None,
            ledge_low: false,
            vault: None,
            ladder: None,
            floor_normal: shooter_sim::Vec3::Y,
        };
        let mut stances = Vec::new();
        for _ in 0..ticks {
            let input = brain.press(want(), p);
            player::step(&mut p.state, &input, env, &params, TICK_DT, &mut Vec::new());
            stances.push(p.state.movement.stance);
        }
        stances
    }

    fn sprinting_bot() -> (BotBrain, Predicted) {
        let mut brain = BotBrain::new(Skill::Normal, 7);
        let mut p = Predicted {
            state: PlayerState::spawned(&PlayerParams::default()),
            position: Vec3::ZERO,
            on_floor: true,
        };
        let run_in = || Want {
            wish: Vec2::new(0.0, 1.0),
            sprint: true,
            ..Default::default()
        };
        run(&mut brain, &mut p, run_in, 120);
        assert!(p.state.movement.sprinting, "the bot sprints first");
        (brain, p)
    }

    #[test]
    fn a_bot_reaching_cover_at_a_sprint_crouches_without_sliding() {
        let (mut brain, mut p) = sprinting_bot();
        let take_cover = || Want {
            crouch: true,
            ..Default::default()
        };
        let stances = run(&mut brain, &mut p, take_cover, 120);
        assert!(!stances.contains(&Stance::Sliding), "{stances:?}");
        assert_eq!(p.state.movement.stance, Stance::Crouching);
    }

    #[test]
    fn a_bot_crouching_mid_sprint_crouches_without_sliding() {
        let (mut brain, mut p) = sprinting_bot();
        let crouch_running = || Want {
            wish: Vec2::new(0.0, 1.0),
            crouch: true,
            ..Default::default()
        };
        let stances = run(&mut brain, &mut p, crouch_running, 120);
        assert!(!stances.contains(&Stance::Sliding), "{stances:?}");
        assert_eq!(p.state.movement.stance, Stance::Crouching);
    }

    #[test]
    fn a_hard_bot_meaning_to_slide_slides() {
        let (mut brain, mut p) = sprinting_bot();
        let slide_in = || Want {
            wish: Vec2::new(0.0, 1.0),
            crouch: true,
            slide: true,
            ..Default::default()
        };
        let stances = run(&mut brain, &mut p, slide_in, 10);
        assert!(stances.contains(&Stance::Sliding), "{stances:?}");
    }

    #[test]
    fn a_bot_drop_shots_prone_and_gets_back_up() {
        let mut brain = BotBrain::new(Skill::Hard, 7);
        let mut p = Predicted {
            state: PlayerState::spawned(&PlayerParams::default()),
            position: Vec3::ZERO,
            on_floor: true,
        };
        let drop = || Want {
            prone: true,
            fire: true,
            ..Default::default()
        };
        run(&mut brain, &mut p, drop, 120);
        assert_eq!(p.state.movement.stance, Stance::Prone);
        let stances = run(&mut brain, &mut p, Want::default, 240);
        assert_eq!(p.state.movement.stance, Stance::Standing, "{stances:?}");
        assert!(
            !stances.contains(&Stance::Crouching),
            "straight up: {stances:?}"
        );
    }
}
