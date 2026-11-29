//! The one entry point a body that walks the mesh needs: [`Pathing`], what
//! the horde shares this tick (the mesh, its open links, the search
//! allowance), and [`Walker`], one body's follower with its own speed and
//! size. The zombies' and hounds' chase steers through it
//! (`zombies::chase`), and so can any other creature that hunts players
//! through the map: give it a [`Walker`] with its own [`FollowRules`],
//! speed, and radius, and call [`Walker::velocity`] each tick and
//! [`Walker::moved`] after its body moved.

use glam::Vec3;

use super::follow::{self, Context, FollowRules, Follower, Steer};
use super::mesh::{Gates, NavMesh};
use super::search::Searcher;
use super::{Budget, mesh::flat};

/// How hard a walker leans away from the bodies round it, against its
/// heading (1 is as hard as it walks on).
pub const SPREAD: f32 = 0.6;
/// Walkers feel each other within this many of their radii.
pub const SPREAD_RADII: f32 = 3.0;

/// What every walker shares this tick.
pub struct Pathing<'a> {
    pub mesh: &'a NavMesh,
    pub gates: &'a Gates,
    /// Zigzag points walkers are heading for (others keep off them).
    pub claimed: &'a [Vec3],
    /// Every walker's feet, its own included, for spreading out.
    pub crowd: &'a [Vec3],
    pub searcher: &'a mut Searcher,
    /// What is left of this tick's searches.
    pub budget: &'a mut Budget,
    /// Seconds into the game.
    pub clock: f32,
}

impl Pathing<'_> {
    /// [`Follower::steer`] with this tick's mesh, gates, and allowance.
    pub fn steer(
        &mut self,
        follower: &mut Follower,
        rules: &FollowRules,
        at: Vec3,
        target: Vec3,
    ) -> Steer {
        let context = Context {
            mesh: self.mesh,
            gates: self.gates,
            claimed: self.claimed,
        };
        follower.steer(
            &context,
            self.searcher,
            self.budget,
            rules,
            at,
            target,
            self.clock,
        )
    }
}

/// One body walking the mesh: its path, how it follows paths, how fast it
/// goes (m/s), and how wide it is (its radius, metres).
#[derive(Clone, Debug, PartialEq)]
pub struct Walker {
    pub follower: Follower,
    pub rules: FollowRules,
    pub speed: f32,
    pub radius: f32,
}

impl Walker {
    /// A walker whose random draws hash from `seed`.
    pub fn new(seed: u32, rules: FollowRules, speed: f32, radius: f32) -> Self {
        Self {
            follower: Follower::new(seed),
            rules,
            speed,
            radius,
        }
    }

    /// The way to walk this tick toward `target` (a horizontal unit
    /// vector, or zero when there), and what the follower decided. Off a
    /// link it leans away from the crowd, so a horde spreads round its
    /// target instead of stacking in one file (Black Ops' bodies push each
    /// other, `pushactors`); on a link it keeps to it.
    pub fn heading(&mut self, pathing: &mut Pathing, at: Vec3, target: Vec3) -> (Vec3, Steer) {
        let steer = pathing.steer(&mut self.follower, &self.rules, at, target);
        let to = flat(steer.toward) - flat(at);
        let Some(mut way) = to.try_normalize() else {
            return (Vec3::ZERO, steer);
        };
        if steer.link.is_none() && self.follower.crossing().is_none() {
            let push = follow::separation(
                at,
                pathing.crowd.iter().copied(),
                self.radius * SPREAD_RADII,
            );
            // Only sideways: a push never turns it back from where it goes.
            let push = flat(push);
            let side = push - way * push.dot(way);
            way = (way + side * SPREAD).try_normalize().unwrap_or(way);
        }
        (Vec3::new(way.x, 0.0, way.y), steer)
    }

    /// The velocity to walk at this tick toward `target`, at its speed.
    pub fn velocity(&mut self, pathing: &mut Pathing, at: Vec3, target: Vec3) -> (Vec3, Steer) {
        let (way, steer) = self.heading(pathing, at, target);
        (way * self.speed, steer)
    }

    /// After the body moved: it wanted `wanted` and made `moved` (m/s,
    /// horizontal parts count). Stuck long enough, it re-paths.
    pub fn moved(&mut self, wanted: Vec3, moved: Vec3, dt: f32) {
        let want = flat(wanted).length();
        let got = flat(moved).length();
        self.follower.moved(&self.rules, want, got, dt);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::TICK_DT;
    use crate::nav::mesh::tests::grid;

    #[test]
    fn a_walker_with_its_own_speed_walks_the_mesh_round_a_wall() {
        // A wall across x = 4..6 for z = 0..6, open beyond.
        let holes: Vec<(u32, u32)> = (0..6).flat_map(|z| [(4, z), (5, z)]).collect();
        let mesh = NavMesh::build(&grid(10, 10, &holes));
        let gates = Gates::default();
        let mut searcher = Searcher::new();
        let mut walker = Walker::new(3, follow::HOUND, 3.0, 0.6);
        let mut at = Vec3::new(1.0, 0.0, 1.0);
        let target = Vec3::new(9.0, 0.0, 1.0);
        let mut ticks = 0;
        while flat(at).distance(flat(target)) > 0.5 && ticks < 2000 {
            let mut budget = Budget::per_tick();
            let mut pathing = Pathing {
                mesh: &mesh,
                gates: &gates,
                claimed: &[],
                crowd: &[at],
                searcher: &mut searcher,
                budget: &mut budget,
                clock: ticks as f32 * TICK_DT,
            };
            let (velocity, _) = walker.velocity(&mut pathing, at, target);
            assert!((velocity.length() - 3.0).abs() < 1e-3 || velocity == Vec3::ZERO);
            at += velocity * TICK_DT;
            assert!(mesh.snap(at, 0.2).is_some(), "left the mesh at {at}");
            ticks += 1;
        }
        assert!(ticks < 2000, "stuck at {at}");
        // Round the wall's end at z = 6, not through it: about 18 m at 3 m/s.
        assert!(ticks as f32 * TICK_DT > 4.0, "{} s", ticks as f32 * TICK_DT);
    }

    #[test]
    fn a_crowd_spreads_sideways_but_never_turns_back() {
        let mesh = NavMesh::build(&grid(10, 10, &[]));
        let gates = Gates::default();
        let mut searcher = Searcher::new();
        let mut budget = Budget::per_tick();
        let at = Vec3::new(5.0, 0.0, 5.0);
        let crowd = [at, Vec3::new(5.0, 0.0, 5.4), Vec3::new(5.3, 0.0, 5.0)];
        let mut pathing = Pathing {
            mesh: &mesh,
            gates: &gates,
            claimed: &[],
            crowd: &crowd,
            searcher: &mut searcher,
            budget: &mut budget,
            clock: 0.0,
        };
        let mut walker = Walker::new(1, follow::ZOMBIE, 1.4, 0.3);
        let (way, _) = walker.heading(&mut pathing, at, Vec3::new(9.0, 0.0, 5.0));
        assert!(way.x > 0.5, "still heads on: {way}");
        assert!(way.z < -0.05, "leans away from the body beside it: {way}");
    }
}
