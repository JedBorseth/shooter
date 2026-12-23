//! Which part of the map a team respawns in.
//!
//! A map groups its spawn points into named areas (Breakwater has three on
//! each side). Each team holds one area at a time and spawns only there, so a
//! player can learn where both teams come from. A team moves for one of two
//! reasons:
//!
//! 1. **The objective moves** (a new hill goes live, or a Domination flag
//!    changes hands). Both teams are given the areas nearest their goal, each
//!    on its own side of the map unless it has lost it. Two players waiting in
//!    an area beside the new hill, with no enemy there, take it for their team
//!    ([`ANCHORS`]): that is what rotating early earns.
//! 2. **An enemy pushes in**: one comes within [`CONTEST_DISTANCE`] of the
//!    area's points, or can see all of them. The team moves to the next
//!    nearest area and stays there, as Call of Duty's spawns do; they do not
//!    flip back when the enemy leaves.
//!
//! The two teams' areas are always at least [`SEPARATION`] apart. Within the
//! area, [`choose_spawn`] picks the point, out of every enemy's sight.

use glam::Vec3;

use crate::tdm::{SpawnPoint, SpawnRules, TEAM_COUNT, Team, Threat, choose_spawn};

/// An enemy this close to any of an area's points has pushed into it, in metres.
pub const CONTEST_DISTANCE: f32 = 10.0;
/// And on the same floor: someone on a roof beside it only watches it.
pub const CONTEST_HEIGHT: f32 = 2.5;
/// The teams' areas are at least this far apart while any other choice exists.
pub const SEPARATION: f32 = 40.0;
/// Players of one team who must be in an area beside the new hill, when it
/// goes live, to take it from the team whose side it is on.
pub const ANCHORS: usize = 2;
/// Which counts only in an area at most this far from the hill.
const ANCHOR_REACH: f32 = 42.0;
/// Areas nearer the goal than this are as good as each other, so the first
/// named (the main one) wins.
const NEAR_ENOUGH: f32 = 30.0;
/// Metres an area on the enemy's side of the map counts as further away.
const FAR_SIDE: f32 = 10.0;
/// Metres an area counts as nearer to the team anchored in it.
const ANCHOR_PULL: f32 = 25.0;
/// Metres an area behind an enemy flag counts as further away.
const ENEMY_FLAG: f32 = 20.0;
/// The distance to a team's nearest flag when it owns none.
const NO_FLAG: f32 = 60.0;

/// What the teams fight over, which their areas follow.
#[derive(Clone, Debug, PartialEq)]
pub enum Goal {
    /// Hardpoint: the live hill's centre.
    Hill(Vec3),
    /// Domination: each flag and who owns it.
    Flags(Vec<(Vec3, Option<Team>)>),
}

/// A living player.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Man {
    pub position: Vec3,
    pub team: Team,
}

#[derive(Clone, Debug)]
struct Area {
    points: Vec<usize>,
    center: Vec3,
    /// The side of the map it is on.
    side: Option<Team>,
}

/// Which area each team spawns in.
#[derive(Clone, Debug, Default)]
pub struct Director {
    areas: Vec<Area>,
    held: [Option<usize>; TEAM_COUNT],
    goal: Option<Goal>,
}

impl Director {
    /// Groups `points` by their area. A map whose points name fewer than two
    /// areas a side has none, and [`Director::pick`] always returns `None`.
    pub fn new(points: &[SpawnPoint]) -> Self {
        let mut areas: Vec<Area> = Vec::new();
        let count = points
            .iter()
            .filter_map(|p| p.area)
            .max()
            .map_or(0, |a| a + 1);
        for area in 0..count {
            let own: Vec<usize> = (0..points.len())
                .filter(|i| points[*i].area == Some(area))
                .collect();
            let Some(first) = own.first() else { continue };
            let sum: Vec3 = own.iter().map(|i| points[*i].position).sum();
            areas.push(Area {
                center: sum / own.len() as f32,
                side: points[*first].team,
                points: own,
            });
        }
        if areas.len() < 2 * TEAM_COUNT {
            areas.clear();
        }
        Self {
            areas,
            ..Self::default()
        }
    }

    /// Forgets who holds what: a new match, round, or half.
    pub fn reset(&mut self) {
        self.held = [None; TEAM_COUNT];
        self.goal = None;
    }

    /// The area `team` spawns in.
    pub fn held(&self, team: Team) -> Option<usize> {
        self.held[usize::from(team.min(1))]
    }

    /// Tells the director what the teams fight over. When it has changed,
    /// both teams are given their areas for it at once, so neither gains by
    /// respawning first. `side_of` gives the side of the map a team plays from.
    pub fn set_goal(
        &mut self,
        points: &[SpawnPoint],
        goal: Goal,
        men: &[Man],
        side_of: impl Fn(Team) -> Team,
    ) {
        if self.goal.as_ref() == Some(&goal) {
            return;
        }
        let mut best: Option<(f32, usize, usize)> = None;
        for a in 0..self.areas.len() {
            for b in 0..self.areas.len() {
                if self.areas[a].center.distance(self.areas[b].center) < SEPARATION {
                    continue;
                }
                let mut cost = 0.0;
                for (team, area) in [(0, a), (1, b)] {
                    cost += self.cost(points, area, team, side_of(team), &goal, men);
                    if self.pushed(points, area, team, men) {
                        // Better than nothing only when every pair is pushed.
                        cost += 1000.0;
                    }
                }
                if best.is_none_or(|(c, ..)| cost < c) {
                    best = Some((cost, a, b));
                }
            }
        }
        if let Some((_, a, b)) = best {
            self.held = [Some(a), Some(b)];
        }
        self.goal = Some(goal);
    }

    /// Where [`ANCHORS`] players of `team` (playing from `side`) could wait to
    /// take the other side's spawn by `hill` when it goes live: the nearest
    /// area there that counts, unless the enemy spawns in it now.
    pub fn to_take(
        &self,
        points: &[SpawnPoint],
        team: Team,
        side: Team,
        hill: Vec3,
    ) -> Option<Vec3> {
        let theirs = self.held(1 - team.min(1));
        let near = |a: &Area| a.center.distance(hill);
        let (_, area) = self
            .areas
            .iter()
            .enumerate()
            .filter(|(i, a)| {
                a.side.is_some_and(|s| s != side) && theirs != Some(*i) && near(a) <= ANCHOR_REACH
            })
            .min_by(|(_, a), (_, b)| near(a).total_cmp(&near(b)))?;
        area.points
            .iter()
            .map(|i| points[*i].position)
            .min_by(|a, b| {
                let off = |p: &Vec3| p.distance_squared(area.center);
                off(a).total_cmp(&off(b))
            })
    }

    /// A point for a player of `team` to respawn at. `seen_by_enemies(i)`
    /// counts the enemies who can see point `i`. The team keeps its area while
    /// it has a safe point there; otherwise it moves to the next best one.
    /// `None` when the map has no areas, there is no goal yet, or no area has
    /// a safe point: then any point goes ([`choose_spawn`]).
    #[allow(clippy::too_many_arguments)]
    pub fn pick(
        &mut self,
        points: &[SpawnPoint],
        team: Team,
        side: Team,
        men: &[Man],
        recent_deaths: &[Vec3],
        rules: &SpawnRules,
        mut seen_by_enemies: impl FnMut(usize) -> u32,
        seed: u32,
    ) -> Option<usize> {
        let goal = self.goal.clone()?;
        let mine = usize::from(team.min(1));
        let held = self.held[mine];
        let away = |area: usize| {
            self.held[1 - mine].is_none_or(|theirs| {
                self.areas[area].center.distance(self.areas[theirs].center) >= SEPARATION
            })
        };
        let mut order: Vec<(bool, bool, f32, usize)> = (0..self.areas.len())
            .map(|a| {
                let cost = self.cost(points, a, team, side, &goal, men);
                (held != Some(a), !away(a), cost, a)
            })
            .collect();
        order.sort_by(|x, y| (x.0, x.1).cmp(&(y.0, y.1)).then(x.2.total_cmp(&y.2)));
        let threats: Vec<Threat> = men
            .iter()
            .map(|m| Threat {
                position: m.position,
                enemy: m.team != team,
            })
            .collect();
        for (.., area) in order {
            if self.pushed(points, area, team, men) {
                continue;
            }
            let own = &self.areas[area].points;
            // Only points nobody sees, stands on, or is near.
            let safe: Vec<usize> = own
                .iter()
                .copied()
                .filter(|i| seen_by_enemies(*i) == 0)
                .filter(|i| {
                    threats
                        .iter()
                        .all(|t| t.position.distance(points[*i].position) >= rules.occupied_radius)
                })
                .collect();
            let candidates: Vec<SpawnPoint> = safe.iter().map(|i| points[*i]).collect();
            let Some(pick) = choose_spawn(
                &candidates,
                side,
                &threats,
                recent_deaths,
                rules,
                |_| 0,
                seed,
            ) else {
                continue;
            };
            self.held[mine] = Some(area);
            return Some(safe[pick]);
        }
        None
    }

    /// Whether an enemy of `team` has pushed into an area.
    fn pushed(&self, points: &[SpawnPoint], area: usize, team: Team, men: &[Man]) -> bool {
        men.iter()
            .any(|m| m.team != team && self.inside(points, area, m.position))
    }

    fn inside(&self, points: &[SpawnPoint], area: usize, position: Vec3) -> bool {
        self.areas[area].points.iter().any(|i| {
            let to = position - points[*i].position;
            to.length() < CONTEST_DISTANCE && to.y.abs() < CONTEST_HEIGHT
        })
    }

    /// How far an area counts as being from the goal for `team`, in metres:
    /// lower is better.
    fn cost(
        &self,
        points: &[SpawnPoint],
        area: usize,
        team: Team,
        side: Team,
        goal: &Goal,
        men: &[Man],
    ) -> f32 {
        let Area {
            center, side: own, ..
        } = &self.areas[area];
        let mut cost = if own.is_some_and(|s| s != side) {
            FAR_SIDE
        } else {
            0.0
        };
        match goal {
            Goal::Hill(hill) => {
                let distance = center.distance(*hill);
                cost += distance.max(NEAR_ENOUGH);
                let anchors = men
                    .iter()
                    .filter(|m| m.team == team && self.inside(points, area, m.position))
                    .count();
                if distance <= ANCHOR_REACH && anchors >= ANCHORS {
                    cost -= ANCHOR_PULL;
                }
            }
            Goal::Flags(flags) => {
                let near = |flags: &mut dyn Iterator<Item = &(Vec3, Option<Team>)>| {
                    flags
                        .map(|(at, owner)| (center.distance(*at), *owner))
                        .min_by(|a, b| a.0.total_cmp(&b.0))
                };
                let own = near(&mut flags.iter().filter(|(_, owner)| *owner == Some(team)));
                cost += own.map_or(NO_FLAG, |(d, _)| d).max(NEAR_ENOUGH);
                if let Some((_, Some(owner))) = near(&mut flags.iter())
                    && owner != team
                {
                    cost += ENEMY_FLAG;
                }
            }
        }
        cost
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const WEST_GATE: usize = 0;
    const WEST_NORTH: usize = 1;
    const WEST_SOUTH: usize = 2;
    const EAST_GATE: usize = 3;
    const EAST_SOUTH: usize = 4;
    const EAST_NORTH: usize = 5;
    /// Breakwater's areas, roughly: (x, z), the west's then the east's twins.
    const AREAS: [(f32, f32); 6] = [
        (-36.0, 3.0),
        (-37.0, -30.0),
        (-38.0, 25.0),
        (36.0, -3.0),
        (37.0, 30.0),
        (38.0, -25.0),
    ];
    const RACK: Vec3 = Vec3::ZERO;
    const PUMP_HOUSE: Vec3 = Vec3::new(1.5, 0.0, -31.6);
    const BLEND_SHED: Vec3 = Vec3::new(-15.0, 0.0, 17.5);

    fn points() -> Vec<SpawnPoint> {
        AREAS
            .iter()
            .enumerate()
            .flat_map(|(area, (x, z))| {
                [-2.0, 0.0, 2.0].map(|dz| SpawnPoint {
                    position: Vec3::new(*x, 0.0, z + dz),
                    yaw: 0.0,
                    team: Some((area / 3) as Team),
                    area: Some(area),
                })
            })
            .collect()
    }

    fn at(team: Team, x: f32, z: f32) -> Man {
        Man {
            position: Vec3::new(x, 0.0, z),
            team,
        }
    }

    fn in_area(team: Team, area: usize) -> Man {
        at(team, AREAS[area].0 + 1.0, AREAS[area].1 + 1.0)
    }

    struct Match {
        points: Vec<SpawnPoint>,
        director: Director,
    }

    impl Match {
        fn new() -> Self {
            let points = points();
            let director = Director::new(&points);
            Self { points, director }
        }

        fn hill(&mut self, hill: Vec3, men: &[Man]) -> [Option<usize>; 2] {
            self.director
                .set_goal(&self.points, Goal::Hill(hill), men, |t| t);
            [self.director.held(0), self.director.held(1)]
        }

        fn flags(&mut self, owners: [Option<Team>; 3]) -> [Option<usize>; 2] {
            let at = [Vec3::new(-21.0, 0.0, 3.0), RACK, Vec3::new(21.0, 0.0, -3.0)];
            let flags = at.into_iter().zip(owners).collect();
            self.director
                .set_goal(&self.points, Goal::Flags(flags), &[], |t| t);
            [self.director.held(0), self.director.held(1)]
        }

        fn respawn(&mut self, team: Team, men: &[Man], seen: impl Fn(usize) -> u32) -> usize {
            let rules = SpawnRules::default();
            let point = self
                .director
                .pick(&self.points, team, team, men, &[], &rules, &seen, 7)
                .expect("a safe area");
            assert_eq!(seen(point), 0, "a point an enemy can see");
            let area = self.points[point].area.unwrap();
            assert_eq!(self.director.held(team), Some(area));
            area
        }
    }

    #[test]
    fn both_teams_spawns_follow_the_hill_on_their_own_side() {
        let mut game = Match::new();
        assert_eq!(game.hill(RACK, &[]), [Some(WEST_GATE), Some(EAST_GATE)]);
        assert_eq!(
            game.hill(PUMP_HOUSE, &[]),
            [Some(WEST_NORTH), Some(EAST_NORTH)]
        );
        // The Blend Shed is on the west side: its gate for team 0, and the
        // nearest of the east's areas for team 1.
        assert_eq!(
            game.hill(BLEND_SHED, &[]),
            [Some(WEST_GATE), Some(EAST_SOUTH)]
        );
    }

    #[test]
    fn spawns_hold_while_nobody_pushes_them() {
        let mut game = Match::new();
        // A fight all over the middle, and players from both teams about.
        let men = [
            at(0, 0.0, 0.0),
            at(1, 3.0, 0.0),
            at(1, -20.0, 10.0),
            at(0, 20.0, -8.0),
        ];
        game.hill(RACK, &men);
        for _ in 0..50 {
            assert_eq!(game.respawn(0, &men, |_| 0), WEST_GATE);
            assert_eq!(game.respawn(1, &men, |_| 0), EAST_GATE);
        }
    }

    #[test]
    fn an_enemy_in_the_area_flips_it_and_it_stays_flipped() {
        let mut game = Match::new();
        game.hill(RACK, &[]);
        let pushed = [in_area(1, WEST_GATE)];
        let next = game.respawn(0, &pushed, |_| 0);
        assert!(next == WEST_NORTH || next == WEST_SOUTH, "{next}");
        // The other team keeps its own.
        assert_eq!(game.respawn(1, &pushed, |_| 0), EAST_GATE);
        // On the roof over the gate, he has not pushed into it.
        let mut above = Match::new();
        above.hill(RACK, &[]);
        let mut man = in_area(1, WEST_GATE);
        man.position.y = 4.4;
        assert_eq!(above.respawn(0, &[man], |_| 0), WEST_GATE);
        // The enemy is gone: no reason to move back.
        assert_eq!(game.respawn(0, &[], |_| 0), next);
        // The hill moves: the spawns follow it.
        assert_eq!(
            game.hill(PUMP_HOUSE, &[]),
            [Some(WEST_NORTH), Some(EAST_NORTH)]
        );
    }

    #[test]
    fn a_watched_area_flips_and_a_watched_point_is_skipped() {
        let mut game = Match::new();
        game.hill(RACK, &[]);
        // Two of the gate's three points are watched: the third is used.
        assert_eq!(game.respawn(0, &[], |i| u32::from(i < 2)), WEST_GATE);
        assert_ne!(game.respawn(0, &[], |i| u32::from(i < 3)), WEST_GATE);
    }

    #[test]
    fn two_players_waiting_by_the_next_hill_take_its_spawn() {
        let mut game = Match::new();
        game.hill(PUMP_HOUSE, &[]);
        let one = [in_area(1, WEST_GATE)];
        // One is not enough, but he keeps the other team out of it.
        assert_eq!(
            game.hill(BLEND_SHED, &one),
            [Some(WEST_SOUTH), Some(EAST_SOUTH)]
        );
        game.hill(PUMP_HOUSE, &[]);
        let two = [in_area(1, WEST_GATE), at(1, -35.0, 5.0)];
        let [blue, red] = game.hill(BLEND_SHED, &two);
        assert_eq!(red, Some(WEST_GATE));
        assert!(blue.unwrap() >= EAST_GATE, "{blue:?}");
        // With a defender there, nobody has taken anything.
        game.hill(PUMP_HOUSE, &[]);
        let fought = [two[0], two[1], in_area(0, WEST_GATE)];
        let [blue, red] = game.hill(BLEND_SHED, &fought);
        assert_eq!([blue, red], [Some(WEST_SOUTH), Some(EAST_SOUTH)]);
    }

    #[test]
    fn a_team_is_told_which_spawn_it_could_take() {
        let mut game = Match::new();
        game.hill(PUMP_HOUSE, &[]);
        let take = |game: &Match, team, hill| game.director.to_take(&game.points, team, team, hill);
        let gap = |at: Vec3, area: usize| at.distance(Vec3::new(AREAS[area].0, 0.0, AREAS[area].1));
        // The Blend Shed next, on the west side: the east team can wait in the
        // west's south corner. Nothing of the east's is near enough for the
        // west team.
        assert!(gap(take(&game, 1, BLEND_SHED).unwrap(), WEST_SOUTH) < 1.0);
        assert_eq!(take(&game, 0, BLEND_SHED), None);
        // Not where the enemy is spawning: the gate then.
        game.hill(-PUMP_HOUSE, &[]);
        assert_eq!(game.director.held(0), Some(WEST_SOUTH));
        assert!(gap(take(&game, 1, BLEND_SHED).unwrap(), WEST_GATE) < 1.0);
    }

    #[test]
    fn the_teams_never_share_an_end_of_the_map() {
        let mut game = Match::new();
        for hill in [RACK, PUMP_HOUSE, BLEND_SHED] {
            for area in 0..AREAS.len() {
                for team in [0, 1] {
                    let men = [in_area(team, area), in_area(team, area)];
                    game.director.reset();
                    game.hill(hill, &men);
                    let a = game.respawn(0, &men, |_| 0);
                    let b = game.respawn(1, &men, |_| 0);
                    let apart = game.director.areas[a]
                        .center
                        .distance(game.director.areas[b].center);
                    assert!(apart >= SEPARATION, "{a} and {b} are {apart} m apart");
                }
            }
        }
    }

    #[test]
    fn domination_spawns_sit_behind_the_flags_a_team_owns() {
        const HOME: [Option<usize>; 2] = [Some(WEST_GATE), Some(EAST_GATE)];
        const FLIPPED: [Option<usize>; 2] = [Some(EAST_GATE), Some(WEST_GATE)];
        let (b, r) = (Some(0), Some(1));
        let mut game = Match::new();
        assert_eq!(game.flags([None; 3]), HOME);
        assert_eq!(game.flags([b, None, r]), HOME);
        assert_eq!(game.flags([b, b, r]), HOME);
        assert_eq!(game.flags([b, r, r]), HOME);
        // Only the middle: still at home.
        assert_eq!(game.flags([r, b, r]), HOME);
        // The teams have traded home flags, whoever holds the middle.
        assert_eq!(game.flags([r, b, b]), FLIPPED);
        assert_eq!(game.flags([r, r, b]), FLIPPED);
        // Held everywhere: the other team keeps its own side.
        assert_eq!(game.flags([b, b, b]), HOME);
    }

    #[test]
    fn after_the_sides_swap_each_team_has_the_others_areas() {
        let mut game = Match::new();
        game.director
            .set_goal(&game.points, Goal::Hill(RACK), &[], |t| 1 - t);
        assert_eq!(game.director.held(0), Some(EAST_GATE));
        assert_eq!(game.director.held(1), Some(WEST_GATE));
    }

    #[test]
    fn no_safe_area_and_no_areas_leave_the_choice_to_any_point() {
        let mut game = Match::new();
        let rules = SpawnRules::default();
        let pick = |game: &mut Match, seen: u32| {
            let Match { points, director } = game;
            director.pick(points, 0, 0, &[], &[], &rules, |_| seen, 1)
        };
        // No goal yet.
        assert_eq!(pick(&mut game, 0), None);
        game.hill(RACK, &[]);
        assert!(pick(&mut game, 0).is_some());
        assert_eq!(pick(&mut game, 1), None);
        let mut plain = points();
        for point in &mut plain {
            point.area = None;
        }
        let mut game = Match {
            director: Director::new(&plain),
            points: plain,
        };
        game.hill(RACK, &[]);
        assert_eq!(pick(&mut game, 0), None);
    }
}
