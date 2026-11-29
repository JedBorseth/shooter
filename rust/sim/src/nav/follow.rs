//! One walker's path: when it re-paths, where it zigzags, and which point
//! it walks at this tick.
//!
//! The cadence is Black Ops III's `zombieUpdateGoal` (`zm_behavior.gsc` in
//! the community's t7-source dump):
//!
//! - A zombie re-paths to its enemy every 500 to 1000 ms, a fresh random
//!   wait each time (`nextgoalupdate = gettime() + randomintrange(500,
//!   1000)`), and sooner when it gets within 72 units (1.83 m) of the end of
//!   the path it is on.
//! - Within 240 units (6.1 m, `zigzag_activation_distance`) it re-paths
//!   every think. Here that is a straight walk at the player whenever the
//!   mesh between them is clear, and a search otherwise.
//! - Farther out, it zigzags (`do_randomized_zigzag_path`): it finds the
//!   path to the player, picks the point 240 to 480 units (6.1 to 12.2 m)
//!   along it (`zigzag_distance_min`, `_max`), and walks to a random point
//!   on the mesh up to 96 units (2.4 m, `outer_zigzag_radius`) round that,
//!   skipping points another zombie has claimed
//!   (`positionquery_filter_inclaimedlocation`). That is why a horde comes
//!   on in a loose spread, not one file, and arrives from several sides.
//! - Hounds (`_zm_ai_dogs.gsc`) re-check their enemy every 0.2 s and run
//!   straight down the path, with no zigzag.
//!
//! On top of that, a walker that wants to move but barely does for a
//! second re-paths at once from where it stands, so a body caught on a
//! prop or a crowd finds another way. Searches are rationed across the
//! horde by [`Budget`]: a walker that wants a new path on a tick with none
//! left keeps walking its old one and gets the next.

use glam::{Vec2, Vec3};

use super::UNIT;
use super::mesh::{Gates, NavMesh, flat};
use super::search::{Corner, MAX_EXPANSIONS, Searcher, along};
use crate::{fmath, rng};

/// Searches the whole horde may start in one server tick. At 120 Hz this
/// is 480 a second, against the horde's need of about 1.5 a second for
/// each of 24 zombies and a pack of hounds at 5 a second each.
pub const MAX_SEARCHES_PER_TICK: u32 = 4;
/// Polygon expansions the horde may spend in one tick.
pub const MAX_EXPANSIONS_PER_TICK: u32 = 6000;
/// A search is not started with fewer expansions than this left.
const MIN_EXPANSIONS: u32 = 256;
/// How far off the mesh a walker or its target may be and still snap on.
pub const SNAP_REACH: f32 = 1.5;
/// Close to its target, a walker with the way blocked re-paths at most
/// this often: Black Ops thinks at its 20 Hz server frame.
pub const CLOSE_REPATH: f32 = 0.05;
/// ...or a share of the way to it, whichever is more: a far target's move
/// changes little of the path.
const MOVED_SHARE: f32 = 0.25;
/// A walker this close to a corner (metres) has rounded it.
const ON_CORNER: f32 = 0.08;
/// ...when the target has moved this far (metres) since the last path.
const CLOSE_MOVED: f32 = 0.25;
/// A walker crossing a link keeps within this of its line (metres)...
const LINK_LANE: f32 = 0.2;
/// ...steering back onto it this far ahead.
const LINK_LEAD: f32 = 0.5;
/// A walker crossing a link finishes once within this of the landing
/// (metres), so wide walkers still step all the way across the door gap.
const LINK_ARRIVE: f32 = 0.35;
/// Two zigzag points closer than this (metres) are one claim.
pub const CLAIM_RADIUS: f32 = 1.0;

/// The horde's search allowance for one tick.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Budget {
    pub searches: u32,
    pub expansions: u32,
}

impl Budget {
    pub fn per_tick() -> Self {
        Self {
            searches: MAX_SEARCHES_PER_TICK,
            expansions: MAX_EXPANSIONS_PER_TICK,
        }
    }

    pub fn unlimited() -> Self {
        Self {
            searches: u32::MAX,
            expansions: u32::MAX,
        }
    }

    /// Takes one search, returning how many expansions it may make.
    fn take(&mut self) -> Option<u32> {
        if self.searches == 0 || self.expansions < MIN_EXPANSIONS {
            return None;
        }
        self.searches -= 1;
        Some(self.expansions.min(MAX_EXPANSIONS))
    }

    fn spend(&mut self, expanded: u32) {
        self.expansions = self.expansions.saturating_sub(expanded);
    }
}

/// How a kind of walker follows paths.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct FollowRules {
    /// Seconds between re-paths, drawn evenly from this range each time.
    pub repath_min: f32,
    pub repath_max: f32,
    /// Zigzag when far from the target.
    pub zigzag: bool,
    /// Within this of the target (metres), walk straight at it when the
    /// mesh between is clear, and re-path whenever it is not.
    pub close: f32,
    /// The zigzag point lies this far along the path...
    pub zigzag_min: f32,
    pub zigzag_max: f32,
    /// ...and up to this far round it.
    pub zigzag_radius: f32,
    /// Re-path when this close to the end of the current path.
    pub near_goal: f32,
    /// Re-path when the target has moved this far since the last one
    /// ([`MOVED_SHARE`] of the way to it when that is more).
    pub target_moved: f32,
    /// A corner counts as reached within this (metres).
    pub corner_reach: f32,
    /// Seconds of moving under a quarter of the wanted speed before a
    /// re-path from where it stands.
    pub stuck_seconds: f32,
    /// Extra clearance (metres) beyond the mesh's 0.375 m bake radius:
    /// skips passages narrower than this and nudges corners inward so a
    /// wider body (The Big Cat) swings clear of walls.
    pub clearance: f32,
}

/// Black Ops III's zombies (`zm_behavior.gsc`).
pub const ZOMBIE: FollowRules = FollowRules {
    repath_min: 0.5,
    repath_max: 1.0,
    zigzag: true,
    close: 240.0 * UNIT,
    zigzag_min: 240.0 * UNIT,
    zigzag_max: 480.0 * UNIT,
    zigzag_radius: 96.0 * UNIT,
    near_goal: 72.0 * UNIT,
    target_moved: 2.0,
    corner_reach: 0.35,
    stuck_seconds: 1.0,
    clearance: 0.0,
};

/// Black Ops III's hounds (`_zm_ai_dogs.gsc`): a new look at the enemy
/// every 0.2 s, no zigzag.
pub const HOUND: FollowRules = FollowRules {
    repath_min: 0.2,
    repath_max: 0.2,
    zigzag: false,
    close: 240.0 * UNIT,
    zigzag_min: 0.0,
    zigzag_max: 0.0,
    zigzag_radius: 0.0,
    near_goal: 72.0 * UNIT,
    target_moved: 1.0,
    corner_reach: 0.45,
    stuck_seconds: 0.6,
    clearance: 0.0,
};

/// The Big Cat boss: steady re-pathing with no zigzag (like Origins'
/// Panzer Soldat), wider corner reach for its 0.7 m walking body, and
/// 0.325 m extra border clearance (0.7 m - 0.375 m bake radius) so it
/// avoids narrow gaps and swings clear of wall corners.
pub const BIG_CAT: FollowRules = FollowRules {
    repath_min: 0.35,
    repath_max: 0.5,
    zigzag: false,
    close: 240.0 * UNIT,
    zigzag_min: 0.0,
    zigzag_max: 0.0,
    zigzag_radius: 0.0,
    near_goal: 72.0 * UNIT,
    target_moved: 1.5,
    corner_reach: 0.65,
    stuck_seconds: 1.0,
    clearance: 0.325,
};

/// What [`Follower::steer`] decided.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Steer {
    /// Walk straight at this point.
    pub toward: Vec3,
    /// Crossing this link now (through a window, over cleared debris).
    pub link: Option<u32>,
    /// Whether the way leads all the way to the target (false: a shut
    /// door or a boarded window is in the way, or the target is off the
    /// mesh, and it goes as near as it can).
    pub reachable: bool,
}

/// What the walker shares the mesh with this tick.
#[derive(Clone, Copy, Debug)]
pub struct Context<'a> {
    pub mesh: &'a NavMesh,
    pub gates: &'a Gates,
    /// Zigzag points other walkers are heading for.
    pub claimed: &'a [Vec3],
}

/// A link the walker is crossing right now, in the direction it walks it.
#[derive(Clone, Copy, Debug, PartialEq)]
struct Crossing {
    link: u32,
    from: Vec3,
    to: Vec3,
}

/// One walker's cached path and timers.
#[derive(Clone, Debug, PartialEq)]
pub struct Follower {
    seed: u32,
    corners: Vec<Corner>,
    next: usize,
    partial: bool,
    planned: bool,
    /// The target when this path was found.
    target: Vec3,
    /// The path ends at a zigzag point, not at the target.
    zigzag: Option<Vec3>,
    next_update: f32,
    repaths: u32,
    crossing: Option<Crossing>,
    stuck_for: f32,
    force: bool,
    planned_at: f32,
}

impl Follower {
    /// A walker whose random draws (re-path waits, zigzag points) hash
    /// from `seed`.
    pub fn new(seed: u32) -> Self {
        Self {
            seed,
            corners: Vec::new(),
            next: 0,
            partial: false,
            planned: false,
            target: Vec3::ZERO,
            zigzag: None,
            next_update: 0.0,
            repaths: 0,
            crossing: None,
            stuck_for: 0.0,
            force: false,
            planned_at: f32::MIN,
        }
    }

    /// The corners still to walk, for the debug draw.
    pub fn corners(&self) -> &[Corner] {
        &self.corners[self.next.min(self.corners.len())..]
    }

    /// The zigzag point it is heading for, if any (other walkers avoid it).
    pub fn claim(&self) -> Option<Vec3> {
        self.zigzag
    }

    /// Searches it has run.
    pub fn repaths(&self) -> u32 {
        self.repaths
    }

    /// Whether it is crossing a link.
    pub fn crossing(&self) -> Option<u32> {
        self.crossing.map(|c| c.link)
    }

    /// Drops the path, so the next tick finds a new one (a door opened,
    /// a window lost its last board, it went through a window, it got
    /// stuck). A walker part way across a link stops crossing and looks
    /// again from where it stands.
    pub fn invalidate(&mut self) {
        self.planned = false;
        self.force = true;
        self.crossing = None;
    }

    /// Where to walk this tick, from `at` toward `target`, `clock` seconds
    /// into the game.
    #[allow(clippy::too_many_arguments)]
    pub fn steer(
        &mut self,
        context: &Context,
        searcher: &mut Searcher,
        budget: &mut Budget,
        rules: &FollowRules,
        at: Vec3,
        target: Vec3,
        clock: f32,
    ) -> Steer {
        let mesh = context.mesh;
        if let Some(c) = self.crossing {
            if flat(at).distance(flat(c.to)) > rules.corner_reach.min(LINK_ARRIVE) {
                return Steer {
                    toward: on_line(c.from, c.to, at),
                    link: Some(c.link),
                    reachable: !self.partial,
                };
            }
            self.crossing = None;
            self.next += 1;
            // Through: look again from this side.
            self.force = true;
        }
        let Some((start, on)) = mesh.snap(at, SNAP_REACH) else {
            // Off the mesh: head straight for it, as the old chase did.
            return Steer {
                toward: target,
                link: None,
                reachable: false,
            };
        };
        if flat(on).distance(flat(at)) > rules.corner_reach {
            // Pushed off the mesh: back onto it first.
            return Steer {
                toward: on,
                link: None,
                reachable: false,
            };
        }
        let goal = mesh.snap(target, SNAP_REACH);
        let close = flat(at).distance(flat(target)) <= rules.close;
        if close
            && let Some((goal_poly, _)) = goal
            && mesh.polys[start as usize].island == mesh.polys[goal_poly as usize].island
            && mesh.raycast(start, on, target).clear
            && (rules.clearance <= 0.0
                || mesh
                    .nearest_border(on.lerp(target, 0.5), rules.clearance)
                    .is_none())
        {
            // Close and nothing in the way: straight at it, as Black Ops
            // re-paths every think this near.
            self.planned = false;
            self.zigzag = None;
            return Steer {
                toward: target,
                link: None,
                reachable: true,
            };
        }
        // Besides the cadence, re-path early (at most every
        // CLOSE_REPATH) when close, when the target has moved, or at the
        // end of the path, unless the path already ends as near as it gets.
        let end_near = self.next >= self.corners.len()
            || self
                .corners
                .last()
                .is_some_and(|end| flat(at).distance(flat(end.at)) < rules.near_goal);
        let moved = target.distance(self.target);
        let early = (close && moved > CLOSE_MOVED)
            || moved > rules.target_moved.max(MOVED_SHARE * at.distance(target))
            || (end_near && (!self.partial || self.zigzag.is_some()));
        let due = !self.planned
            || self.force
            || clock >= self.next_update
            || (early && clock >= self.planned_at + CLOSE_REPATH);
        if due && let Some(limit) = budget.take() {
            self.plan(
                context, searcher, budget, rules, on, start, target, goal, limit, clock,
            );
        }
        if !self.planned {
            // Waiting for a search: straight at it meanwhile.
            return Steer {
                toward: target,
                link: None,
                reachable: false,
            };
        }
        self.advance(mesh, rules, at, on, start);
        match self.corners.get(self.next) {
            Some(corner) => {
                if let Some(link) = corner.link
                    && flat(at).distance(flat(corner.at)) <= rules.corner_reach
                {
                    let from = corner.at;
                    self.next += 1;
                    let l = mesh.links[link as usize];
                    let to = self.corners.get(self.next).map_or(l.end, |c| c.at);
                    self.crossing = Some(Crossing { link, from, to });
                    return Steer {
                        toward: on_line(from, to, at),
                        link: Some(link),
                        reachable: !self.partial,
                    };
                }
                let toward = if rules.clearance > 0.0
                    && corner.link.is_none()
                    && self.next + 1 < self.corners.len()
                    && let Some((poly, on_corner)) = mesh.snap(corner.at, SNAP_REACH)
                {
                    mesh.push_from_border(poly, on_corner, rules.clearance)
                } else {
                    corner.at
                };
                Steer {
                    toward,
                    link: None,
                    reachable: !self.partial,
                }
            }
            None => Steer {
                toward: self.corners.last().map_or(target, |c| c.at),
                link: None,
                reachable: !self.partial,
            },
        }
    }

    /// Skips corners already reached, and the next one too when the mesh
    /// is clear straight to the one after (a walker pushed off its line).
    fn advance(&mut self, mesh: &NavMesh, rules: &FollowRules, at: Vec3, on: Vec3, start: u32) {
        while let Some(corner) = self.corners.get(self.next) {
            if corner.link.is_some() {
                break;
            }
            let distance = flat(at).distance(flat(corner.at));
            let near = distance <= rules.corner_reach && (at.y - corner.at.y).abs() <= 1.5;
            let Some(after) = self.corners.get(self.next + 1) else {
                // The last corner: there.
                if near {
                    self.next += 1;
                }
                break;
            };
            // Cut to the next corner only once it is in sight across the
            // mesh, so a walker never leaves the mesh rounding a corner;
            // right on top of the corner, go on regardless.
            let seen = (after.at.y - on.y).abs() < 1.0 && mesh.raycast(start, on, after.at).clear;
            if seen || (near && distance < ON_CORNER) {
                self.next += 1;
                continue;
            }
            break;
        }
    }

    #[allow(clippy::too_many_arguments)]
    fn plan(
        &mut self,
        context: &Context,
        searcher: &mut Searcher,
        budget: &mut Budget,
        rules: &FollowRules,
        at: Vec3,
        start: u32,
        target: Vec3,
        goal: Option<(u32, Vec3)>,
        limit: u32,
        clock: f32,
    ) {
        let mesh = context.mesh;
        let (goal_poly, goal_at) = match goal {
            Some((p, q)) => (Some(p), q),
            None => (None, target),
        };
        let draw = self.repaths.wrapping_mul(8);
        let mut route = searcher.find_with_clearance(
            mesh,
            context.gates,
            at,
            start,
            goal_at,
            goal_poly,
            limit,
            rules.clearance,
        );
        budget.spend(route.expanded);
        self.zigzag = None;
        if rules.zigzag && !route.partial && !self.force {
            let length = route.length_from(at);
            if length > rules.close {
                let t = rng::unit(self.seed, draw + 1);
                let distance = rules.zigzag_min + (rules.zigzag_max - rules.zigzag_min) * t;
                // Never zigzag past a window or a door: go through it first.
                let before_link =
                    first_link_distance(at, &route.corners).is_none_or(|d| d > distance);
                if before_link
                    && distance < length
                    && let Some(point) = self.zigzag_point(
                        mesh,
                        context.claimed,
                        rules,
                        along(at, &route.corners, distance),
                        draw,
                    )
                    && let Some(poly) = mesh.locate(point)
                    && let Some(limit) = budget.take()
                {
                    let detour =
                        searcher.find(mesh, context.gates, at, start, point, Some(poly), limit);
                    budget.spend(detour.expanded);
                    if !detour.partial {
                        route = detour;
                        self.zigzag = Some(point);
                    }
                }
            }
        }
        self.corners = route.corners;
        self.partial = route.partial;
        self.next = 0;
        self.planned = true;
        self.force = false;
        self.planned_at = clock;
        self.target = target;
        self.stuck_for = 0.0;
        let wait = rng::unit(self.seed, draw);
        self.next_update = clock + rules.repath_min + (rules.repath_max - rules.repath_min) * wait;
        self.repaths = self.repaths.wrapping_add(1);
    }

    /// A random point on the mesh within the zigzag radius of `seed_point`,
    /// away from points others have claimed (the seed itself if every try
    /// is claimed).
    fn zigzag_point(
        &self,
        mesh: &NavMesh,
        claimed: &[Vec3],
        rules: &FollowRules,
        seed_point: Vec3,
        draw: u32,
    ) -> Option<Vec3> {
        let (poly, seed_point) = mesh.snap(seed_point, SNAP_REACH)?;
        for attempt in 0..3 {
            let k = draw + 2 + attempt * 2;
            let angle = rng::unit(self.seed, k) * std::f32::consts::TAU;
            let radius = rules.zigzag_radius * rng::unit(self.seed, k + 1);
            let (s, c) = fmath::sin_cos(angle);
            let want = seed_point + Vec3::new(c, 0.0, s) * radius;
            let hit = mesh.raycast(poly, seed_point, want);
            let reach = if hit.clear {
                1.0
            } else {
                (hit.t - 0.1).max(0.0)
            };
            let flat_point = flat(seed_point).lerp(flat(want), reach);
            let point = Vec3::new(
                flat_point.x,
                mesh.height(hit.poly, flat_point),
                flat_point.y,
            );
            if claimed.iter().all(|c| c.distance(point) > CLAIM_RADIUS) {
                return Some(point);
            }
        }
        Some(seed_point)
    }

    /// After the body moved: wanting `wanted` m/s but making `moved` for
    /// [`FollowRules::stuck_seconds`] means stuck, and it re-paths at once
    /// from where it stands, with no zigzag.
    pub fn moved(&mut self, rules: &FollowRules, wanted: f32, moved: f32, dt: f32) {
        if wanted < 0.1 || moved > wanted * 0.25 {
            self.stuck_for = 0.0;
            return;
        }
        self.stuck_for += dt;
        if self.stuck_for >= rules.stuck_seconds {
            self.stuck_for = 0.0;
            self.invalidate();
        }
    }
}

/// Where a walker at `at` crossing the link from `start` to `end` heads:
/// straight to `end` while it is on the link's line, else back onto the
/// line a little ahead, so a body shoved aside in a window or a door comes
/// through the middle instead of scraping the frame.
fn on_line(start: Vec3, end: Vec3, at: Vec3) -> Vec3 {
    let (a, b, p) = (flat(start), flat(end), flat(at));
    let ab = b - a;
    let length = ab.length();
    if length < 1e-4 {
        return end;
    }
    let along = ab / length;
    let t = (p - a).dot(along).clamp(0.0, length);
    let nearest = a + along * t;
    if nearest.distance(p) <= LINK_LANE {
        return end;
    }
    let ahead = a + along * (t + LINK_LEAD).min(length);
    Vec3::new(ahead.x, start.y + (end.y - start.y) * (t / length), ahead.y)
}

fn first_link_distance(from: Vec3, corners: &[Corner]) -> Option<f32> {
    let mut at = from;
    let mut total = 0.0;
    for c in corners {
        total += at.distance(c.at);
        if c.link.is_some() {
            return Some(total);
        }
        at = c.at;
    }
    None
}

/// A push away from the walkers in `others` closer than `radius`, growing
/// to 1 at contact: added to a zombie's heading, it spreads a crowd round
/// its target instead of stacking it in one file (Black Ops lets the bodies
/// push each other, `pushactors`).
pub fn separation(at: Vec3, others: impl IntoIterator<Item = Vec3>, radius: f32) -> Vec3 {
    let mut push = Vec2::ZERO;
    let here = flat(at);
    for other in others {
        let away = here - flat(other);
        let d = away.length();
        if d >= radius || d < 1e-4 {
            continue;
        }
        push += away / d * (1.0 - d / radius);
    }
    Vec3::new(push.x, 0.0, push.y)
}

/// Where zombies stand to tear at a window `centre` wide across `right`
/// (a unit vector along it): `count` spots, the middle one first when the
/// count is odd, then pairs `spacing` apart either side. Black Ops III's
/// `blocker_attack_spots` (`_zm_blockers.gsc`).
pub fn attack_spots(centre: Vec3, right: Vec3, count: usize, spacing: f32) -> Vec<Vec3> {
    let count = count.max(1);
    let mut spots = Vec::with_capacity(count);
    if count % 2 == 1 {
        spots.push(centre);
    }
    let mut k = 1.0;
    while spots.len() < count {
        let offset = right * spacing * if count % 2 == 1 { k } else { k - 0.5 };
        spots.push(centre + offset);
        if spots.len() < count {
            spots.push(centre - offset);
        }
        k += 1.0;
    }
    spots
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::TICK_DT;
    use crate::nav::mesh::tests::grid;
    use crate::nav::mesh::{Gate, Gates, NavMesh};

    /// Walks a follower from `from` toward `target` (moved by `target_at`
    /// each tick) at `speed`, with no physics: returns where it ended and
    /// how many ticks it took to come within `reach`.
    #[allow(clippy::too_many_arguments)]
    fn walk(
        mesh: &NavMesh,
        gates: &Gates,
        rules: &FollowRules,
        from: Vec3,
        mut target_at: impl FnMut(u32) -> Vec3,
        speed: f32,
        reach: f32,
        ticks: u32,
    ) -> (Vec3, Option<u32>, Follower) {
        let mut follower = Follower::new(7);
        let mut searcher = Searcher::new();
        let mut at = from;
        for tick in 0..ticks {
            let target = target_at(tick);
            if flat(at).distance(flat(target)) <= reach {
                return (at, Some(tick), follower);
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
                tick as f32 * TICK_DT,
            );
            let to = steer.toward - at;
            let step = Vec3::new(to.x, 0.0, to.z);
            let len = step.length();
            if len > 1e-6 {
                at += step / len * (speed * TICK_DT).min(len);
            }
            if let Some(poly) = mesh.locate(at) {
                at.y = mesh.height(poly, flat(at));
            }
        }
        (at, None, follower)
    }

    /// A 20 by 20 m floor with a U-shaped pocket open to the south: walls
    /// x = 8..12 at z = 8, and down both sides to z = 14.
    fn pocket() -> NavMesh {
        let mut holes = Vec::new();
        for x in 7..13 {
            holes.push((x, 7));
        }
        for z in 7..14 {
            holes.push((7, z));
            holes.push((12, z));
        }
        NavMesh::build(&grid(20, 20, &holes))
    }

    #[test]
    fn walks_out_of_a_dead_end_pocket_and_round_to_the_player() {
        let mesh = pocket();
        let from = Vec3::new(10.0, 0.0, 9.0);
        let target = Vec3::new(10.0, 0.0, 3.0);
        for rules in [ZOMBIE, HOUND] {
            let (at, reached, _) = walk(
                &mesh,
                &Gates::default(),
                &rules,
                from,
                |_| target,
                2.8,
                0.8,
                60 * 120,
            );
            assert!(reached.is_some(), "stuck at {at}");
        }
    }

    #[test]
    fn walks_through_a_door_only_once_it_is_open() {
        let holes: Vec<(u32, u32)> = (0..6).flat_map(|z| [(6, z), (7, z)]).collect();
        let mut mesh = NavMesh::build(&grid(14, 6, &holes));
        mesh.add_link(
            Vec3::new(5.9, 0.0, 3.0),
            Vec3::new(8.1, 0.0, 3.0),
            0.5,
            Gate::Door(0),
            true,
        )
        .unwrap();
        let from = Vec3::new(1.0, 0.0, 1.0);
        let target = Vec3::new(12.0, 0.0, 5.0);
        let mut gates = Gates::default();
        let (at, reached, follower) =
            walk(&mesh, &gates, &ZOMBIE, from, |_| target, 2.8, 0.8, 20 * 120);
        assert!(reached.is_none());
        assert!(at.x <= 6.0 + 1e-3, "waits at the debris: {at}");
        assert!(follower.corners().iter().all(|c| c.link.is_none()));
        gates.set_door(0, true);
        let (_, reached, _) = walk(&mesh, &gates, &ZOMBIE, from, |_| target, 2.8, 0.8, 20 * 120);
        assert!(reached.is_some());
    }

    #[test]
    fn re_paths_as_the_target_moves() {
        let holes: Vec<(u32, u32)> = (2..18).map(|z| (10, z)).collect();
        let mesh = NavMesh::build(&grid(20, 20, &holes));
        // The player runs from the wall's north end to its south end: the
        // zombie must turn and go round the other way.
        let from = Vec3::new(3.0, 0.0, 10.0);
        let target = |tick: u32| {
            let t = (tick as f32 * TICK_DT / 4.0).min(1.0);
            Vec3::new(16.0, 0.0, 1.0).lerp(Vec3::new(16.0, 0.0, 19.0), t)
        };
        let (at, reached, follower) = walk(
            &mesh,
            &Gates::default(),
            &ZOMBIE,
            from,
            target,
            2.8,
            0.8,
            60 * 120,
        );
        assert!(reached.is_some(), "stuck at {at}");
        assert!(follower.repaths() >= 4, "{}", follower.repaths());
        assert!(at.z > 10.0, "came round the south end: {at}");
    }

    #[test]
    fn re_paths_every_half_to_whole_second() {
        let mesh = NavMesh::build(&grid(60, 4, &[]));
        let mut follower = Follower::new(3);
        let mut searcher = Searcher::new();
        let gates = Gates::default();
        let context = Context {
            mesh: &mesh,
            gates: &gates,
            claimed: &[],
        };
        let target = Vec3::new(59.0, 0.0, 2.0);
        let mut times = Vec::new();
        let mut last = 0;
        for tick in 0..(10.0 / TICK_DT) as u32 {
            let mut budget = Budget::per_tick();
            follower.steer(
                &context,
                &mut searcher,
                &mut budget,
                &ZOMBIE,
                Vec3::new(1.0, 0.0, 2.0),
                target,
                tick as f32 * TICK_DT,
            );
            if follower.repaths() != last {
                last = follower.repaths();
                times.push(tick as f32 * TICK_DT);
            }
        }
        for pair in times.windows(2) {
            let gap = pair[1] - pair[0];
            assert!((0.5 - 0.01..=1.0 + 0.01).contains(&gap), "{gap}");
        }
        assert!(times.len() >= 10, "{times:?}");
    }

    #[test]
    fn far_zombies_zigzag_to_different_points() {
        let mesh = NavMesh::build(&grid(40, 20, &[]));
        let gates = Gates::default();
        let mut searcher = Searcher::new();
        let mut claims = Vec::new();
        for seed in 0..6 {
            let mut follower = Follower::new(seed);
            let context = Context {
                mesh: &mesh,
                gates: &gates,
                claimed: &claims,
            };
            let mut budget = Budget::unlimited();
            follower.steer(
                &context,
                &mut searcher,
                &mut budget,
                &ZOMBIE,
                Vec3::new(1.0, 0.0, 10.0),
                Vec3::new(38.0, 0.0, 10.0),
                0.0,
            );
            let claim = follower.claim().expect("zigzags this far out");
            let along = claim.x - 1.0;
            assert!(
                (ZOMBIE.zigzag_min - ZOMBIE.zigzag_radius
                    ..=ZOMBIE.zigzag_max + ZOMBIE.zigzag_radius)
                    .contains(&along)
            );
            assert!(
                claims
                    .iter()
                    .all(|c: &Vec3| c.distance(claim) > CLAIM_RADIUS || c == &claim)
            );
            claims.push(claim);
        }
        let spread = claims.iter().map(|c| c.z).fold(f32::MIN, f32::max)
            - claims.iter().map(|c| c.z).fold(f32::MAX, f32::min);
        assert!(spread > 1.0, "{claims:?}");
    }

    #[test]
    fn a_stuck_walker_re_paths_from_where_it_stands() {
        let mut follower = Follower::new(1);
        follower.planned = true;
        for _ in 0..(ZOMBIE.stuck_seconds / TICK_DT) as usize + 2 {
            follower.moved(&ZOMBIE, 2.8, 0.1, TICK_DT);
        }
        assert!(!follower.planned && follower.force);
    }

    #[test]
    fn the_budget_rations_searches() {
        let mut budget = Budget::per_tick();
        for _ in 0..MAX_SEARCHES_PER_TICK {
            assert!(budget.take().is_some());
        }
        assert!(budget.take().is_none());
        let mut budget = Budget::per_tick();
        budget.spend(MAX_EXPANSIONS_PER_TICK - 10);
        assert!(budget.take().is_none());
    }

    #[test]
    fn separation_pushes_apart_only_when_close() {
        let push = separation(
            Vec3::ZERO,
            [Vec3::new(0.5, 0.0, 0.0), Vec3::new(5.0, 0.0, 0.0)],
            1.0,
        );
        assert!(push.x < -0.4 && push.z == 0.0, "{push}");
        assert_eq!(
            separation(Vec3::ZERO, [Vec3::new(2.0, 0.0, 0.0)], 1.0),
            Vec3::ZERO
        );
    }

    #[test]
    fn attack_spots_spread_along_the_window() {
        let spots = attack_spots(Vec3::ZERO, Vec3::X, 3, 0.6);
        assert_eq!(
            spots,
            vec![
                Vec3::ZERO,
                Vec3::new(0.6, 0.0, 0.0),
                Vec3::new(-0.6, 0.0, 0.0)
            ]
        );
        let spots = attack_spots(Vec3::ZERO, Vec3::X, 2, 0.6);
        assert_eq!(
            spots,
            vec![Vec3::new(0.3, 0.0, 0.0), Vec3::new(-0.3, 0.0, 0.0)]
        );
    }

    #[test]
    fn a_walker_shoved_aside_on_a_link_steers_back_to_its_line() {
        let start = Vec3::new(0.0, 0.0, 0.0);
        let end = Vec3::new(4.0, 0.0, 0.0);
        assert_eq!(on_line(start, end, Vec3::new(1.0, 0.0, 0.1)), end);
        let back = on_line(start, end, Vec3::new(1.0, 0.0, 0.8));
        assert!((back - Vec3::new(1.5, 0.0, 0.0)).length() < 1e-5, "{back}");
        // Crossing the same link backwards steers back toward `start`.
        let rev = on_line(end, start, Vec3::new(3.0, 0.0, 0.8));
        assert!((rev - Vec3::new(2.5, 0.0, 0.0)).length() < 1e-5, "{rev}");
    }
}
