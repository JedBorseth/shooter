//! One zombie's mind: who it chases, where it walks, when it swings, and
//! when it tears at its window. The dedicated server runs it for every
//! zombie and moves the bodies with the engine's physics; it is engine-free
//! so its rules can be tested here.
//!
//! On a map with a navigation mesh, a zombie walks it (`crate::nav`): its
//! [`Walker`] follows a path to the nearest standing player through every
//! open door and bare window, re-pathing on Black Ops III's cadence. A
//! zombie that spawned outside first walks to a free attack spot at its
//! window (up to three a window, the rest wait behind), tears the boards
//! off, and climbs through.
//!
//! On a map with no mesh, the old straight chase stays: each tick the zombie
//! heads straight for the nearest standing player and the physics slides it
//! along whatever is in the way. A zombie spawned in a side yard first walks
//! straight to that yard's gate (its waypoint), and a zombie that stops
//! getting anywhere walks straight to the open gate that best leads to its
//! target.

use glam::Vec3;

use super::{Attack, AttackEvent, ZombieRules, chase_direction, flat_distance};
use crate::nav::links::ATTACK_SPOTS;
use crate::nav::{FollowRules, Pathing, Walker, follow};
use crate::hitbox::{Activity, HitboxPose};
use crate::movement::Stance;
use crate::rng;

/// Radians per second the body turns toward where it walks (the walk itself
/// always follows the straight line).
pub const TURN_RATE: f32 = 10.0;
/// A waypoint counts as reached within this many metres.
pub const WAYPOINT_REACH: f32 = 1.5;
/// Seconds of moving under a quarter of its speed before a zombie heads for
/// a gate.
pub const STUCK_SECONDS: f32 = 1.0;
/// A zombie this close to its window's barrier tears at it.
pub const BARRIER_REACH: f32 = 1.7;
/// Seconds per board torn off.
pub const TEAR_SECONDS: f32 = 1.1;
/// A hit this hard (force level, about a tenth of the damage) staggers a
/// zombie for [`STAGGER_SECONDS`]: it stops, rocks back, then comes on again.
pub const STAGGER_FORCE: u8 = 8;
pub const STAGGER_SECONDS: f32 = 0.5;
/// Each zombie walks up to this share faster or slower than its round's
/// speed (evenly spread, so the horde's average is the round's), and its
/// shamble's cadence follows: a crowd spreads out and falls out of step
/// instead of marching in a block.
pub const SPEED_JITTER: f32 = 0.08;
/// Ground speed above which a zombie counts as walking, for its hit zones.
pub const WALKING_SPEED: f32 = 0.3;
/// A zombie's body radius (metres), as the server's capsule.
pub const BODY_RADIUS: f32 = 0.3;
/// An outside zombie takes a free attack spot once this close (metres) to
/// its window or the point it waits at (Black Ops' `zombie_goto_entrance`
/// goal radius, 128 units, rounded up).
pub const SPOT_CLAIM_REACH: f32 = 4.0;

/// A zombie standing still is drawn lower on bent knees and less far forward
/// than one walking: its hit zones take this much of the walking hunch and
/// this much of a crouch.
const IDLE_HUNCH: f32 = 0.65;
const IDLE_CROUCH: f32 = 0.36;

/// This zombie's share of its round's speed, from its seed: 1 ± [`SPEED_JITTER`].
pub fn speed_factor(seed: u32) -> f32 {
    1.0 + SPEED_JITTER * (rng::unit(seed, 2) * 2.0 - 1.0)
}

/// The yaw (radians, 0 facing -Z) that faces along `direction`.
pub fn yaw_of(direction: Vec3) -> f32 {
    (-direction.x).atan2(-direction.z)
}

fn wrap_angle(angle: f32) -> f32 {
    let tau = std::f32::consts::TAU;
    (angle + std::f32::consts::PI).rem_euclid(tau) - std::f32::consts::PI
}

/// A zombie's hit zones, hunched as its shamble is drawn so a headshot aims
/// at the head: walking, bent forward with the head out; standing, lower on
/// bent knees. The server's rewind and every client pose them alike.
pub fn hitbox_pose(feet: Vec3, yaw: f32, walking: bool) -> HitboxPose {
    let (hunch, crouch) = if walking {
        (1.0, 0.0)
    } else {
        (IDLE_HUNCH, IDLE_CROUCH)
    };
    HitboxPose {
        activity: Activity {
            hunch,
            crouch: Some(crouch),
            ..Default::default()
        },
        ..HitboxPose::new(feet, yaw, 0.0, Stance::Standing)
    }
}

/// A player a zombie may go for.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Prey {
    pub id: u8,
    /// Feet position.
    pub position: Vec3,
}

/// A boarded window, as zombies see it.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Window {
    pub position: Vec3,
    /// Boards still up.
    pub boards: u8,
    /// Where zombies stand to tear at it, when the map has a mesh to walk
    /// them there; `None`, any zombie within reach tears.
    pub spots: Option<Spots>,
}

/// A window's attack spots, and where zombies wait when all are taken.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Spots {
    pub spots: [Vec3; ATTACK_SPOTS],
    pub wait: Vec3,
}

/// What a zombie knows about the world this tick.
#[derive(Clone, Copy, Debug)]
pub struct World<'a> {
    /// Standing players: downed and dead ones are ignored.
    pub prey: &'a [Prey],
    /// The open gates between the map's yards.
    pub gates: &'a [Vec3],
    pub windows: &'a [Window],
}

/// What a zombie did this tick, beyond walking.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ChaseEvent {
    /// A swing began (play the attack).
    Swung,
    /// The swing connected with player `id`, still in reach.
    Struck(u8),
    /// It tore a board off window `index`.
    Tore(usize),
}

/// The result of [`Chaser::plan`].
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Plan {
    /// Horizontal velocity to walk at (m/s).
    pub velocity: Vec3,
    pub event: Option<ChaseEvent>,
    /// Who it is after, and how far away they are (horizontally).
    pub target: Option<(u8, f32)>,
}

/// One zombie's state of mind.
#[derive(Clone, Debug, PartialEq)]
pub struct Chaser {
    /// Its way through the map's mesh, and its ground speed (m/s: the
    /// round's gait times its own [`speed_factor`]).
    pub walker: Walker,
    /// Facing (radians, 0 faces -Z).
    pub yaw: f32,
    pub attack: Attack,
    /// Walk here before chasing (a gate, or the window it came through).
    pub waypoint: Option<Vec3>,
    /// The window it must get through first, until it is through.
    pub window: Option<usize>,
    /// The attack spot it holds at that window.
    pub spot: Option<u8>,
    /// Whether it walked the mesh this tick (else the straight chase).
    pathed: bool,
    stuck_for: f32,
    tear_for: f32,
    stagger_for: f32,
}

impl Chaser {
    /// A zombie walking at `speed`, facing `yaw`, that follows paths as
    /// Black Ops III's zombies do.
    pub fn new(speed: f32, yaw: f32) -> Self {
        Self {
            walker: Walker::new(0, follow::ZOMBIE, speed, BODY_RADIUS),
            yaw,
            attack: Attack::default(),
            waypoint: None,
            window: None,
            spot: None,
            pathed: false,
            stuck_for: 0.0,
            tear_for: 0.0,
            stagger_for: 0.0,
        }
    }

    /// The same, following paths by `rules` (hounds take
    /// [`follow::HOUND`]), its random draws hashed from `seed`.
    pub fn walking(mut self, seed: u32, rules: FollowRules) -> Self {
        self.walker = Walker::new(seed, rules, self.walker.speed, BODY_RADIUS);
        self
    }

    /// Ground speed (m/s).
    pub fn speed(&self) -> f32 {
        self.walker.speed
    }

    /// The corners of its path still to walk (the debug draw).
    pub fn path(&self) -> &[crate::nav::Corner] {
        self.walker.follower.corners()
    }

    /// Takes a free attack spot at its window once close enough, while
    /// boards are up; `held` lists every (window, spot) taken this tick,
    /// and gets its claim. Lets go of it once the window is bare.
    pub fn claim_spot(&mut self, at: Vec3, windows: &[Window], held: &mut Vec<(usize, u8)>) {
        let Some(index) = self.window else {
            self.spot = None;
            return;
        };
        let Some(window) = windows.get(index) else {
            return;
        };
        let Some(spots) = window.spots else {
            return;
        };
        if window.boards == 0 {
            self.spot = None;
            return;
        }
        if self.spot.is_some() {
            return;
        }
        let near = flat_distance(at, spots.wait) <= SPOT_CLAIM_REACH
            || flat_distance(at, window.position) <= SPOT_CLAIM_REACH;
        if !near {
            return;
        }
        let free = (0..ATTACK_SPOTS as u8).find(|k| !held.contains(&(index, *k)));
        if let Some(k) = free {
            self.spot = Some(k);
            held.push((index, k));
        }
    }

    /// Stops it in its tracks for a moment after a heavy hit; a stagger
    /// already under way runs its course.
    pub fn stagger(&mut self) -> bool {
        if self.stagger_for > 0.0 {
            return false;
        }
        self.stagger_for = STAGGER_SECONDS;
        true
    }

    pub fn staggered(&self) -> bool {
        self.stagger_for > 0.0
    }

    /// Whether it is still outside, at or on its way to its window.
    pub fn outside(&self) -> bool {
        self.window.is_some()
    }

    /// Where it is going: its attack spot (or the point behind the spots
    /// it waits at) while its window is boarded, else its waypoint (the
    /// window's far side, or the gate a stuck zombie heads for), else its
    /// prey.
    fn goal(&self, world: &World, prey: Vec3) -> Vec3 {
        if let Some(window) = self.window.and_then(|i| world.windows.get(i))
            && window.boards > 0
            && let Some(spots) = window.spots
        {
            return match self.spot {
                Some(k) => spots.spots[usize::from(k)],
                None => spots.wait,
            };
        }
        self.waypoint.unwrap_or(prey)
    }

    /// The way to walk this tick, toward its [`Self::goal`]: along its path
    /// on the map's mesh when there is one (`nav`), else straight at the
    /// goal. This is the only place the chase decides where to walk.
    fn steering_target(
        &mut self,
        at: Vec3,
        world: &World,
        prey: Vec3,
        nav: Option<&mut Pathing>,
    ) -> Vec3 {
        let goal = self.goal(world, prey);
        self.pathed = nav.is_some();
        match nav {
            Some(nav) => self.walker.heading(nav, at, goal).0,
            None => chase_direction(at, goal),
        }
    }

    /// Decides this tick: where to walk, whether to swing, tear, or strike.
    /// `nav` is the map's mesh, when it has one.
    pub fn plan(
        &mut self,
        rules: &ZombieRules,
        at: Vec3,
        world: &World,
        nav: Option<&mut Pathing>,
        dt: f32,
    ) -> Plan {
        self.pathed = false;
        if self.stagger_for > 0.0 {
            self.stagger_for -= dt;
            return Plan::default();
        }
        if let Some(event) = self.tear(at, world, dt) {
            return Plan {
                event: event.map(ChaseEvent::Tore),
                ..Plan::default()
            };
        }
        let target = nearest(at, world.prey);
        let distance = target.map(|p| flat_distance(at, p.position));
        let event = match self.attack.step(rules, distance, dt) {
            Some(AttackEvent::Swung) => Some(ChaseEvent::Swung),
            Some(AttackEvent::Hit) => target.map(|p| ChaseEvent::Struck(p.id)),
            Some(AttackEvent::Missed) | None => None,
        };
        if self
            .waypoint
            .is_some_and(|w| flat_distance(at, w) < WAYPOINT_REACH)
        {
            self.waypoint = None;
        }
        let mut velocity = Vec3::ZERO;
        if let Some(target) = target {
            let direction = self.steering_target(at, world, target.position, nav);
            if direction != Vec3::ZERO {
                let turn = TURN_RATE * dt;
                self.yaw += wrap_angle(yaw_of(direction) - self.yaw).clamp(-turn, turn);
            }
            // Stand still to swing, and stop just inside reach instead of
            // pushing into the player.
            let close = distance.is_some_and(|d| d <= rules.attack_reach * 0.8);
            if !self.attack.swinging() && !close {
                velocity = direction * self.walker.speed;
            }
        }
        Plan {
            velocity,
            event,
            target: target.zip(distance).map(|(p, d)| (p.id, d)),
        }
    }

    /// After the body moved. On the mesh, a walker that barely moves
    /// re-paths from where it stands ([`Walker::moved`]). Off it, a zombie
    /// that wanted to walk but barely moved for [`STUCK_SECONDS`] heads for
    /// the open gate on the shortest way to its target (`goal`), then
    /// chases again.
    pub fn moved(
        &mut self,
        at: Vec3,
        wanted: Vec3,
        moved: Vec3,
        goal: Option<Vec3>,
        gates: &[Vec3],
        dt: f32,
    ) {
        if self.pathed {
            self.walker.moved(wanted, moved, dt);
            self.stuck_for = 0.0;
            return;
        }
        let want = Vec3::new(wanted.x, 0.0, wanted.z).length();
        let got = Vec3::new(moved.x, 0.0, moved.z).length();
        if want < 0.1 || got > want * 0.25 || self.waypoint.is_some() {
            self.stuck_for = 0.0;
            return;
        }
        self.stuck_for += dt;
        if self.stuck_for < STUCK_SECONDS {
            return;
        }
        self.stuck_for = 0.0;
        let Some(goal) = goal else {
            return;
        };
        self.waypoint = gates
            .iter()
            .copied()
            .filter(|g| g.distance(at) > WAYPOINT_REACH * 2.0)
            .min_by(|a, b| {
                let cost = |g: &Vec3| g.distance(at) + g.distance(goal);
                cost(a).total_cmp(&cost(b))
            });
    }

    /// Tears at its window while next to it and boards remain. `None` when
    /// not busy with it; `Some(event)` while it is (and stands still), with
    /// the window's index on the tick a board comes off.
    fn tear(&mut self, at: Vec3, world: &World, dt: f32) -> Option<Option<usize>> {
        let index = self.window?;
        let Some(window) = world.windows.get(index) else {
            self.window = None;
            return None;
        };
        if window.boards == 0 {
            // Through the window once past it: chase from here on.
            if self.waypoint.is_none() {
                self.window = None;
            }
            return None;
        }
        if flat_distance(at, window.position) >= BARRIER_REACH {
            return None;
        }
        // With attack spots, only the zombies holding one tear.
        if window.spots.is_some() && self.spot.is_none() {
            return None;
        }
        let to = window.position - at;
        self.yaw = yaw_of(Vec3::new(to.x, 0.0, to.z));
        self.tear_for += dt;
        if self.tear_for < TEAR_SECONDS {
            return Some(None);
        }
        self.tear_for = 0.0;
        Some(Some(index))
    }
}

/// The closest standing player, by straight-line distance.
pub fn nearest(at: Vec3, prey: &[Prey]) -> Option<Prey> {
    prey.iter().copied().min_by(|a, b| {
        a.position
            .distance_squared(at)
            .total_cmp(&b.position.distance_squared(at))
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::TICK_DT;

    fn world<'a>(prey: &'a [Prey], windows: &'a [Window]) -> World<'a> {
        World {
            prey,
            gates: &[],
            windows,
        }
    }

    #[test]
    fn speeds_spread_round_the_rounds_speed() {
        let factors: Vec<f32> = (0..400).map(speed_factor).collect();
        let mean = factors.iter().sum::<f32>() / factors.len() as f32;
        assert!((mean - 1.0).abs() < 0.01, "mean {mean}");
        assert!(factors.iter().all(|f| (f - 1.0).abs() <= SPEED_JITTER));
    }

    #[test]
    fn walks_straight_at_the_nearest_standing_player_and_swings_in_reach() {
        let rules = ZombieRules::default();
        let prey = [
            Prey {
                id: 1,
                position: Vec3::new(10.0, 0.0, 0.0),
            },
            Prey {
                id: 2,
                position: Vec3::new(0.0, 0.0, -4.0),
            },
        ];
        let mut zombie = Chaser::new(rules.walk_speed, 0.0);
        let mut at = Vec3::ZERO;
        let mut struck = None;
        for _ in 0..(10.0 / TICK_DT) as usize {
            let plan = zombie.plan(&rules, at, &world(&prey, &[]), None, TICK_DT);
            assert_eq!(plan.target.map(|t| t.0), Some(2));
            if plan.velocity != Vec3::ZERO {
                assert!(plan.velocity.normalize().dot(Vec3::NEG_Z) > 0.999);
            }
            at += plan.velocity * TICK_DT;
            if let Some(ChaseEvent::Struck(id)) = plan.event {
                struck = Some(id);
                break;
            }
        }
        assert_eq!(struck, Some(2));
        assert!(flat_distance(at, prey[1].position) <= rules.attack_reach);
        assert!(zombie.yaw.abs() < 0.01, "faces -Z, got {}", zombie.yaw);
    }

    #[test]
    fn nobody_standing_means_nothing_to_chase() {
        let rules = ZombieRules::default();
        let mut zombie = Chaser::new(rules.walk_speed, 0.0);
        let plan = zombie.plan(&rules, Vec3::ZERO, &world(&[], &[]), None, TICK_DT);
        assert_eq!(plan, Plan::default());
    }

    #[test]
    fn tears_its_window_down_board_by_board_then_climbs_through() {
        let rules = ZombieRules::default();
        let prey = [Prey {
            id: 1,
            position: Vec3::new(0.0, 0.0, -20.0),
        }];
        let mut windows = [Window {
            position: Vec3::new(0.0, 0.0, -1.0),
            boards: 2,
            spots: None,
        }];
        let mut zombie = Chaser::new(rules.walk_speed, 0.0);
        zombie.window = Some(0);
        zombie.waypoint = Some(Vec3::new(0.0, 0.0, -2.0));
        let mut torn = 0;
        let mut seconds = 0.0;
        while windows[0].boards > 0 && seconds < 10.0 {
            let plan = zombie.plan(&rules, Vec3::ZERO, &world(&prey, &windows), None, TICK_DT);
            assert_eq!(plan.velocity, Vec3::ZERO, "stands still to tear");
            if let Some(ChaseEvent::Tore(0)) = plan.event {
                windows[0].boards -= 1;
                torn += 1;
            }
            seconds += TICK_DT;
        }
        assert_eq!(torn, 2);
        assert!((seconds - 2.0 * TEAR_SECONDS).abs() < 0.05, "{seconds}");
        // Bare: it walks on to the window's far side, then chases.
        let plan = zombie.plan(&rules, Vec3::ZERO, &world(&prey, &windows), None, TICK_DT);
        assert!(plan.velocity.z < 0.0);
        assert!(zombie.outside(), "outside until past the window");
        zombie.waypoint = None;
        zombie.plan(
            &rules,
            Vec3::new(0.0, 0.0, -2.0),
            &world(&prey, &windows),
            None,
            TICK_DT,
        );
        assert!(!zombie.outside());
    }

    #[test]
    fn a_stagger_stops_it_for_half_a_second() {
        let rules = ZombieRules::default();
        let prey = [Prey {
            id: 1,
            position: Vec3::new(0.0, 0.0, -20.0),
        }];
        let mut zombie = Chaser::new(rules.walk_speed, 0.0);
        assert!(zombie.stagger());
        assert!(!zombie.stagger(), "one at a time");
        let mut still = 0;
        for _ in 0..(1.0 / TICK_DT) as usize {
            if zombie
                .plan(&rules, Vec3::ZERO, &world(&prey, &[]), None, TICK_DT)
                .velocity
                == Vec3::ZERO
            {
                still += 1;
            }
        }
        assert!((still as f32 * TICK_DT - STAGGER_SECONDS).abs() < 0.02);
    }

    #[test]
    fn a_stuck_zombie_heads_for_the_gate_on_the_way() {
        let mut zombie = Chaser::new(1.4, 0.0);
        let gates = [Vec3::new(5.0, 0.0, 0.0), Vec3::new(-30.0, 0.0, 0.0)];
        let wanted = Vec3::new(0.0, 0.0, -1.4);
        for _ in 0..(STUCK_SECONDS / TICK_DT) as usize + 2 {
            zombie.moved(
                Vec3::ZERO,
                wanted,
                Vec3::ZERO,
                Some(Vec3::new(10.0, 0.0, -5.0)),
                &gates,
                TICK_DT,
            );
        }
        assert_eq!(zombie.waypoint, Some(gates[0]));
    }

    #[test]
    fn standing_zombies_pose_lower_than_walking_ones() {
        let walking = hitbox_pose(Vec3::ZERO, 0.0, true);
        let standing = hitbox_pose(Vec3::ZERO, 0.0, false);
        assert_eq!(walking.activity.hunch, 1.0);
        assert!(standing.activity.crouch.unwrap() > 0.0);
    }

    /// Outside (x 0..4), a wall with a window (x 4..6), inside (x 6..12),
    /// and an inner wall inside (x 8..9, z 0..6) to walk round.
    fn yard() -> (crate::nav::NavMesh, crate::nav::links::WindowSite) {
        use crate::nav::links::{Layout, WindowSite};
        let mut holes: Vec<(u32, u32)> = (0..10).flat_map(|z| [(4, z), (5, z)]).collect();
        holes.extend((0..6).map(|z| (8, z)));
        let mut mesh = crate::nav::NavMesh::build(&crate::nav::mesh::tests::grid(12, 10, &holes));
        let site = WindowSite {
            barrier: Vec3::new(5.0, 0.0, 2.5),
            outside: Vec3::new(1.0, 0.0, 2.5),
            inside: Some(Vec3::new(7.0, 0.0, 2.5)),
        };
        Layout {
            windows: vec![site],
            doors: vec![],
        }
        .link(&mut mesh);
        (mesh, site)
    }

    #[test]
    fn three_hold_the_spots_and_the_rest_wait_behind() {
        let (_, site) = yard();
        let windows = [Window {
            position: site.barrier,
            boards: 6,
            spots: Some(Spots {
                spots: site.attack_spots(),
                wait: site.wait_spot(),
            }),
        }];
        let mut held = Vec::new();
        let mut zombies: Vec<Chaser> = (0..4)
            .map(|_| {
                let mut z = Chaser::new(1.4, 0.0);
                z.window = Some(0);
                z
            })
            .collect();
        let far = Vec3::new(-10.0, 0.0, 2.5);
        zombies[3].claim_spot(far, &windows, &mut held);
        assert_eq!(zombies[3].spot, None, "too far off to claim");
        for z in &mut zombies {
            z.claim_spot(Vec3::new(2.0, 0.0, 2.5), &windows, &mut held);
        }
        let spots: Vec<Option<u8>> = zombies.iter().map(|z| z.spot).collect();
        assert_eq!(spots, vec![Some(0), Some(1), Some(2), None]);
        let world = World {
            prey: &[],
            gates: &[],
            windows: &windows,
        };
        assert_eq!(zombies[0].goal(&world, far), site.attack_spots()[0]);
        assert_eq!(zombies[3].goal(&world, far), site.wait_spot());
    }

    #[test]
    fn walks_to_its_spot_tears_in_climbs_through_and_rounds_the_wall() {
        use crate::nav::{Budget, Gates, Pathing, Searcher};
        let (mesh, site) = yard();
        let rules = ZombieRules::default();
        let prey = [Prey {
            id: 1,
            position: Vec3::new(10.5, 0.0, 1.0),
        }];
        let mut windows = [Window {
            position: site.barrier,
            boards: 2,
            spots: Some(Spots {
                spots: site.attack_spots(),
                wait: site.wait_spot(),
            }),
        }];
        let mut gates = Gates::default();
        let mut searcher = Searcher::new();
        let mut zombie = Chaser::new(2.8, 0.0).walking(5, follow::ZOMBIE);
        zombie.window = Some(0);
        zombie.waypoint = site.inside;
        let mut at = Vec3::new(0.5, 0.0, 8.5);
        let mut held = Vec::new();
        let mut struck = false;
        let mut tore = 0;
        for tick in 0..(40.0 / TICK_DT) as u32 {
            gates.set_window(0, windows[0].boards == 0);
            held.clear();
            zombie.claim_spot(at, &windows, &mut held);
            let mut budget = Budget::per_tick();
            let mut nav = Pathing {
                mesh: &mesh,
                gates: &gates,
                claimed: &[],
                crowd: &[at],
                searcher: &mut searcher,
                budget: &mut budget,
                clock: tick as f32 * TICK_DT,
            };
            let world = World {
                prey: &prey,
                gates: &[],
                windows: &windows,
            };
            let plan = zombie.plan(&rules, at, &world, Some(&mut nav), TICK_DT);
            match plan.event {
                Some(ChaseEvent::Tore(0)) => {
                    assert!(at.x < 4.0, "tears from outside, at {at}");
                    windows[0].boards -= 1;
                    tore += 1;
                }
                Some(ChaseEvent::Struck(1)) => {
                    struck = true;
                    break;
                }
                _ => {}
            }
            at += plan.velocity * TICK_DT;
            // Never through the inner wall (this mesh has no margin round
            // it, so a walker may shave its corner by the corner reach).
            assert!(
                !(at.x > 8.1 && at.x < 8.9 && at.z < 5.6),
                "through the wall at {at}"
            );
        }
        assert_eq!(tore, 2);
        assert!(!zombie.outside(), "through the window");
        assert!(struck, "reached the player, ended at {at}");
    }
}
