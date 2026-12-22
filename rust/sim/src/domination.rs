//! Domination: two teams fight over three flags, A, B, and C.
//!
//! Played by the league's Domination rules (Modern Warfare competitive rules
//! v1.6; docs/domination.md):
//!
//! - A flag is captured by standing in its circle for
//!   [`DominationRules::capture_seconds`] (10 s). Every extra teammate in the
//!   circle adds one more person's worth of speed, so two take 5 s and four
//!   2.5 s (the rules' "Objective Scaler x4").
//! - An enemy flag is neutralised first
//!   ([`DominationRules::neutralize_seconds`]): it stops scoring for its
//!   owner, belongs to nobody, and then takes a whole capture. A team that
//!   leaves after the first step leaves it neutral.
//! - With both teams in the circle the flag is contested: the capture stalls
//!   and keeps its progress until one side is left. If the capturing team
//!   walks away, or the owners step back on, the step under way starts over.
//! - Every [`DominationRules::point_seconds`] (5 s) each team scores a point
//!   for every flag it owns. There is no score limit: the match runs on
//!   [`crate::tdm::MatchState`] for two halves, and the higher score wins.
//! - Between the halves the teams swap sides, every flag goes back to
//!   neutral, and everyone respawns at their new side; the score carries
//!   over.
//!
//! Players earn points for each capture they stood in for
//! ([`Award::DominationCapture`]), and for kills on or near a flag
//! ([`Award::DominationDefend`] when their team owns it,
//! [`Award::DominationAssault`] otherwise).
//!
//! The server runs this; clients only draw what it sends
//! (`net::protocol::GameEvent::Domination`).

use glam::Vec3;

use crate::score::Award;
use crate::tdm::{TEAM_COUNT, Team, Threat};

/// Most flags a map may have. Domination uses three; the cap only bounds
/// what the wire carries.
pub const MAX_FLAGS: usize = 5;

/// One flag: a circle on the ground that players capture by standing in it.
#[derive(Clone, Debug, PartialEq)]
pub struct FlagPoint {
    /// Its letter ("A").
    pub name: String,
    /// The middle of the circle, `half_height` above its floor.
    pub center: Vec3,
    pub radius: f32,
    pub half_height: f32,
}

impl FlagPoint {
    /// A flag of the usual size with its floor at `floor`.
    pub fn new(name: &str, floor: Vec3) -> Self {
        Self {
            name: name.to_owned(),
            center: floor + Vec3::Y * DEFAULT_HALF_HEIGHT,
            radius: DEFAULT_RADIUS,
            half_height: DEFAULT_HALF_HEIGHT,
        }
    }

    /// Whether feet at `feet` stand in the circle: on its floor (or a
    /// little below, for uneven ground) up to its top.
    pub fn contains(&self, feet: Vec3) -> bool {
        let d = feet - self.center;
        let height = feet.y - self.floor();
        (-FLOOR_SLACK..=self.half_height * 2.0).contains(&height)
            && d.x * d.x + d.z * d.z <= self.radius * self.radius
    }

    /// Whether `feet` are within `margin` metres of the circle across the
    /// ground, at a height that could be in it.
    pub fn near(&self, feet: Vec3, margin: f32) -> bool {
        let d = feet - self.center;
        let reach = self.radius + margin;
        d.y.abs() <= self.half_height + margin.min(2.0) && d.x * d.x + d.z * d.z <= reach * reach
    }

    /// Height of the circle's floor.
    pub fn floor(&self) -> f32 {
        self.center.y - self.half_height
    }
}

/// Radius of a flag's circle, in metres: Black Ops 2's flag triggers are
/// about 120 to 160 units (3 to 4 m) across the ground; this sits in the
/// middle.
pub const DEFAULT_RADIUS: f32 = 3.5;
/// Half the height of a flag's capture volume, in metres.
pub const DEFAULT_HALF_HEIGHT: f32 = 2.0;
/// How far below a flag's floor feet still count as on it, in metres.
const FLOOR_SLACK: f32 = 0.5;

/// Tunable Domination rules.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct DominationRules {
    /// Seconds one player takes to capture a neutral flag (10).
    pub capture_seconds: f32,
    /// Seconds one player takes to neutralise an enemy flag before it can be
    /// captured. The rules only say the step is on and give one capture
    /// time, so it is the same.
    pub neutralize_seconds: f32,
    /// Seconds between team points: each owned flag scores one (5).
    pub point_seconds: f32,
    /// Points for each player in the circle when their team takes a flag.
    pub capture_points: u32,
    /// Bonus for a kill with the killer or the victim on or near a flag.
    pub objective_kill_points: u32,
    /// How far outside a flag's circle, in metres, a kill still counts as
    /// on it.
    pub objective_kill_margin: f32,
}

impl Default for DominationRules {
    fn default() -> Self {
        Self {
            capture_seconds: 10.0,
            neutralize_seconds: 10.0,
            point_seconds: 5.0,
            capture_points: 150,
            objective_kill_points: 50,
            objective_kill_margin: 5.0,
        }
    }
}

/// One flag's owner and the capture under way on it.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct FlagState {
    /// The team that owns it, or `None` while neutral.
    pub owner: Option<Team>,
    /// The team capturing it, if any. It stays through a contest.
    pub claim: Option<Team>,
    /// Seconds the claiming team has banked toward this step, out of
    /// [`FlagState::step_seconds`] (one player's worth a second).
    pub progress: f32,
    /// Both teams are in the circle.
    pub contested: bool,
    /// The claiming team's players in the circle while it is not contested:
    /// how fast the capture runs. 0 when stalled.
    pub capturers: u32,
}

impl FlagState {
    /// Seconds one player needs for the step under way: neutralising an
    /// owned flag, or capturing a neutral one.
    pub fn step_seconds(&self, rules: &DominationRules) -> f32 {
        if self.owner.is_some() {
            rules.neutralize_seconds
        } else {
            rules.capture_seconds
        }
    }

    /// How far along the step is, from 0 to 1.
    pub fn fraction(&self, rules: &DominationRules) -> f32 {
        (self.progress / self.step_seconds(rules).max(0.01)).clamp(0.0, 1.0)
    }

    /// Advances by `dt` with `presence[t]` living players of team `t` in the
    /// circle. Returns the team that captured it this tick, if any.
    fn tick(
        &mut self,
        rules: &DominationRules,
        dt: f32,
        presence: [u32; TEAM_COUNT],
    ) -> Option<Team> {
        let here = |t: usize| presence[t] > 0;
        self.contested = here(0) && here(1);
        if self.contested {
            // A contest freezes the capture where it is.
            self.capturers = 0;
            return None;
        }
        let Some(team) = (0..TEAM_COUNT).find(|t| here(*t)).map(|t| t as Team) else {
            // Nobody on it: any capture starts over.
            self.claim = None;
            self.progress = 0.0;
            self.capturers = 0;
            return None;
        };
        if self.owner == Some(team) {
            // The owners stepping on clear the enemy's capture.
            self.claim = None;
            self.progress = 0.0;
            self.capturers = 0;
            return None;
        }
        if self.claim != Some(team) {
            self.claim = Some(team);
            self.progress = 0.0;
        }
        self.capturers = presence[usize::from(team)];
        self.progress += dt * self.capturers as f32;
        if self.progress < self.step_seconds(rules) {
            return None;
        }
        if self.owner.is_some() {
            // Neutralised: the capture starts from nothing.
            self.owner = None;
            self.progress = 0.0;
            return None;
        }
        self.owner = Some(team);
        self.claim = None;
        self.progress = 0.0;
        self.capturers = 0;
        Some(team)
    }

    /// What clients must hear about: anything but the progress ticking up
    /// at the rate they already know.
    fn key(&self) -> (Option<Team>, Option<Team>, bool, u32) {
        (self.owner, self.claim, self.contested, self.capturers)
    }
}

/// A capture in one [`DominationState::tick`].
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Capture {
    /// Index of the flag.
    pub flag: usize,
    pub team: Team,
}

/// What changed in one [`DominationState::tick`].
#[derive(Clone, Debug, Default, PartialEq, Eq)]
pub struct Step {
    /// Points each team scored.
    pub points: [u32; TEAM_COUNT],
    pub captures: Vec<Capture>,
    /// A flag's owner, claim, contest, or capture speed changed, so clients
    /// need the new state.
    pub changed: bool,
}

/// Every flag, and the clock to the next team points.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct DominationState {
    pub flags: Vec<FlagState>,
    /// Seconds banked toward the next team points.
    score_clock: f32,
    /// Halftime has passed: the teams play from each other's sides.
    pub swapped: bool,
}

impl DominationState {
    /// `count` neutral flags, at the start of a match.
    pub fn new(count: usize) -> Self {
        Self {
            flags: vec![FlagState::default(); count.min(MAX_FLAGS)],
            score_clock: 0.0,
            swapped: false,
        }
    }

    /// Back to neutral flags for the second half, sides swapped. The score
    /// clock starts over too.
    pub fn halftime(&mut self) {
        let count = self.flags.len();
        *self = Self::new(count);
        self.swapped = true;
    }

    /// The flags team `team` owns.
    pub fn owned_by(&self, team: Team) -> usize {
        self.flags.iter().filter(|f| f.owner == Some(team)).count()
    }

    /// Advances by `dt`. `presence[i][t]` counts team `t`'s living players
    /// in flag `i`'s circle. `scoring`: team points are paid (not in the
    /// lobby's warm-up, where flags still change hands for practice).
    pub fn tick(
        &mut self,
        rules: &DominationRules,
        dt: f32,
        presence: &[[u32; TEAM_COUNT]],
        scoring: bool,
    ) -> Step {
        let mut step = Step::default();
        for (i, flag) in self.flags.iter_mut().enumerate() {
            let before = *flag;
            let presence = presence.get(i).copied().unwrap_or_default();
            if let Some(team) = flag.tick(rules, dt, presence) {
                step.captures.push(Capture { flag: i, team });
            }
            step.changed |= flag.key() != before.key();
        }
        if !scoring {
            self.score_clock = 0.0;
            return step;
        }
        self.score_clock += dt;
        let interval = rules.point_seconds.max(0.01);
        while self.score_clock >= interval {
            self.score_clock -= interval;
            for flag in &self.flags {
                if let Some(team) = flag.owner {
                    step.points[usize::from(team.min(1))] += 1;
                }
            }
        }
        step
    }

    /// Seconds until the next team points.
    pub fn seconds_to_points(&self, rules: &DominationRules) -> f32 {
        (rules.point_seconds - self.score_clock).max(0.0)
    }

    /// The objective bonus for a kill by `killer_team` with the killer at
    /// `killer` and the victim at `victim`: defence if the nearest flag
    /// either stood on or near is the killer's team's, assault otherwise.
    pub fn objective_kill(
        &self,
        rules: &DominationRules,
        points: &[FlagPoint],
        killer_team: Team,
        killer: Vec3,
        victim: Vec3,
    ) -> Option<Award> {
        let margin = rules.objective_kill_margin;
        let (index, _) = points
            .iter()
            .enumerate()
            .filter(|(_, p)| p.near(killer, margin) || p.near(victim, margin))
            .map(|(i, p)| {
                let d = p.center.distance(killer).min(p.center.distance(victim));
                (i, d)
            })
            .min_by(|a, b| a.1.total_cmp(&b.1))?;
        let owner = self.flags.get(index).and_then(|f| f.owner);
        Some(if owner == Some(killer_team) {
            Award::DominationDefend
        } else {
            Award::DominationAssault
        })
    }

    /// What a spawn for `team` should weigh besides the players: each flag
    /// the team owns stands in for [`OWNED_FLAG_PULL`] teammates at its
    /// circle and each enemy flag for [`ENEMY_FLAG_PUSH`] enemies, so players
    /// spawn behind their own flags and away from the enemy's. Taking the
    /// enemy's home flag flips the spawns, as in Call of Duty.
    pub fn spawn_threats(&self, points: &[FlagPoint], team: Team) -> Vec<Threat> {
        let mut threats = Vec::new();
        for (flag, point) in self.flags.iter().zip(points) {
            let (enemy, count) = match flag.owner {
                Some(owner) if owner == team => (false, OWNED_FLAG_PULL),
                Some(_) => (true, ENEMY_FLAG_PUSH),
                None => continue,
            };
            threats.extend((0..count).map(|_| Threat {
                position: point.center,
                enemy,
            }));
        }
        threats
    }
}

/// What a bot should do in Domination ([`bot_goals`]).
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum BotGoal {
    /// Go and stand in flag `i` until the team owns it.
    Capture(usize),
    /// Guard flag `i`, which the team owns, standing in its circle so an
    /// enemy capture is contested.
    Defend(usize),
}

/// Bots this many or fewer answer an enemy capture of one of the team's flags.
const RESPONDERS: usize = 2;
/// This many more alive than the enemy, and a team holding two flags goes for
/// the third.
pub const PUSH_AHEAD: i32 = 2;
/// A bot this close to the edge of a flag its team does not own goes and
/// takes it, whatever else it was doing, in metres (Black Ops 2: within 384
/// units of the flag).
const TAKE_NEAR: f32 = 6.0;

/// Where each of team `team`'s bots (`(id, feet)`) should go. The nearest
/// bots run back to stop an enemy capture of a flag the team owns, and a bot
/// at a flag the team does not own takes it. The rest follow the flags:
///
/// - none owned (a half's start): one takes the nearest flag, everyone else
///   goes on to the next, the middle one;
/// - one owned: three in four go for the nearest flag the team does not own,
///   and one goes behind the enemy for the next;
/// - two owned: half guard them, and half push the enemy's last flag, so it
///   has to be defended; with [`PUSH_AHEAD`] more alive than the enemy
///   (`ahead`), all but one push, since that is when the last flag falls;
/// - all owned: everyone guards.
pub fn bot_goals(
    points: &[FlagPoint],
    state: &DominationState,
    team: Team,
    bots: &[(u8, Vec3)],
    ahead: i32,
) -> Vec<(u8, BotGoal)> {
    let mut bots: Vec<(u8, Vec3)> = bots.to_vec();
    bots.sort_unstable_by_key(|(id, _)| *id);
    let count = points.len().min(state.flags.len());
    let owned: Vec<usize> = (0..count)
        .filter(|i| state.flags[*i].owner == Some(team))
        .collect();
    let targets: Vec<usize> = (0..count)
        .filter(|i| state.flags[*i].owner != Some(team))
        .collect();
    let mut out: Vec<(u8, BotGoal)> = Vec::new();
    // The nearest bots answer an enemy capture of a flag we own.
    for &flag in &owned {
        if state.flags[flag].claim.is_none_or(|t| t == team) {
            continue;
        }
        let mut by_distance: Vec<(f32, u8)> = bots
            .iter()
            .filter(|(id, _)| !out.iter().any(|(o, _)| o == id))
            .map(|(id, feet)| (feet.distance(points[flag].center), *id))
            .collect();
        by_distance.sort_unstable_by(|a, b| a.0.total_cmp(&b.0));
        for (_, id) in by_distance.into_iter().take(RESPONDERS) {
            out.push((id, BotGoal::Defend(flag)));
        }
    }
    // A bot already at a flag the team does not own takes it (Black Ops 2's
    // first rule, `bot_dom_think`).
    for (id, feet) in &bots {
        if out.iter().any(|(o, _)| o == id) {
            continue;
        }
        let near = targets.iter().copied().find(|t| {
            let c = points[*t].center;
            Vec3::new(feet.x - c.x, 0.0, feet.z - c.z).length() <= points[*t].radius + TAKE_NEAR
        });
        if let Some(flag) = near {
            out.push((*id, BotGoal::Capture(flag)));
        }
    }
    let mut guards = 0;
    let mut attackers = 0;
    for (i, (id, feet)) in bots.iter().enumerate() {
        if out.iter().any(|(o, _)| o == id) {
            continue;
        }
        let stays = if ahead >= PUSH_AHEAD {
            i == 0
        } else {
            i % 2 == 0
        };
        if targets.is_empty() || (owned.len() >= 2 && stays) {
            // The flag taken last is the front line: guard it first.
            if let Some(flag) = owned.get(owned.len() - 1 - guards % owned.len()) {
                out.push((*id, BotGoal::Defend(*flag)));
            }
            guards += 1;
            continue;
        }
        let mut nearest = targets.clone();
        nearest.sort_unstable_by(|a, b| {
            feet.distance(points[*a].center)
                .total_cmp(&feet.distance(points[*b].center))
        });
        let further = if owned.is_empty() {
            attackers > 0
        } else {
            attackers % 4 == 3
        };
        attackers += 1;
        out.push((
            *id,
            BotGoal::Capture(nearest[usize::from(further && nearest.len() > 1)]),
        ));
    }
    out
}

/// Teammates an owned flag counts as when choosing a spawn.
pub const OWNED_FLAG_PULL: usize = 3;
/// Enemies an enemy flag counts as when choosing a spawn.
pub const ENEMY_FLAG_PUSH: usize = 1;

/// Three flags for maps without their own, between the teams' sides
/// (`side0` and `side1`, at floor height). With room, they lie on the line
/// between the sides: A near team 0's spawn, B in the middle, and C near
/// team 1's, as Domination maps lay them out. With the sides closer than
/// [`FALLBACK_LINE_LENGTH`] (the testing arena's are 14 m apart) the circles
/// would overlap, so they lie across the middle instead, [`FALLBACK_SPACING`]
/// apart, the same distance from both sides.
pub fn fallback_points(side0: Vec3, side1: Vec3) -> Vec<FlagPoint> {
    let along = Vec3::new(side1.x - side0.x, 0.0, side1.z - side0.z);
    let length = along.length();
    if length >= FALLBACK_LINE_LENGTH {
        return [("A", 0.22), ("B", 0.5), ("C", 0.78)]
            .into_iter()
            .map(|(name, t)| FlagPoint::new(name, side0.lerp(side1, t)))
            .collect();
    }
    let middle = side0.lerp(side1, 0.5);
    let across = if length > 0.01 {
        Vec3::new(-along.z, 0.0, along.x) / length
    } else {
        Vec3::X
    };
    [("A", -1.0), ("B", 0.0), ("C", 1.0)]
        .into_iter()
        .map(|(name, side)| FlagPoint::new(name, middle + across * side * FALLBACK_SPACING))
        .collect()
}

/// Shortest distance between the sides for fallback flags on the line
/// between them: their circles then stand at least 2 m apart.
pub const FALLBACK_LINE_LENGTH: f32 = 40.0;
/// Metres between fallback flags laid across the middle.
pub const FALLBACK_SPACING: f32 = 13.0;

#[cfg(test)]
mod tests {
    use super::*;

    fn rules() -> DominationRules {
        DominationRules::default()
    }

    /// Runs `seconds` in steps of 0.1 s with the same presence on every flag.
    fn run(
        state: &mut DominationState,
        seconds: f32,
        presence: &[[u32; TEAM_COUNT]],
        scoring: bool,
    ) -> Vec<Step> {
        (0..(seconds * 10.0).round() as u32)
            .map(|_| state.tick(&rules(), 0.1, presence, scoring))
            .collect()
    }

    fn points(steps: &[Step]) -> [u32; TEAM_COUNT] {
        steps.iter().fold([0, 0], |acc, s| {
            [acc[0] + s.points[0], acc[1] + s.points[1]]
        })
    }

    fn captures(steps: &[Step]) -> Vec<Capture> {
        steps.iter().flat_map(|s| s.captures.clone()).collect()
    }

    #[test]
    fn flags_are_circles_on_the_ground() {
        let flag = FlagPoint::new("A", Vec3::ZERO);
        assert!(flag.contains(Vec3::new(3.4, 0.0, 0.0)));
        assert!(flag.contains(Vec3::new(2.4, 0.5, 2.4)));
        // The box's corner is outside the circle.
        assert!(!flag.contains(Vec3::new(3.0, 0.0, 3.0)));
        assert!(!flag.contains(Vec3::new(0.0, 4.5, 0.0)));
        // Feet resting on the floor, or just below it on uneven ground.
        assert!(flag.contains(Vec3::new(0.0, -0.0004, 0.0)));
        assert!(flag.contains(Vec3::new(0.0, -0.4, 0.0)));
        assert!(!flag.contains(Vec3::new(0.0, -0.6, 0.0)));
        assert!(flag.near(Vec3::new(8.0, 0.0, 0.0), 5.0));
        assert!(!flag.near(Vec3::new(9.0, 0.0, 0.0), 5.0));
        assert_eq!(flag.floor(), 0.0);
    }

    #[test]
    fn one_player_captures_in_ten_seconds() {
        let mut state = DominationState::new(3);
        let presence = [[1, 0], [0, 0], [0, 0]];
        assert!(captures(&run(&mut state, 9.9, &presence, true)).is_empty());
        assert!((state.flags[0].fraction(&rules()) - 0.99).abs() < 0.01);
        let steps = run(&mut state, 0.15, &presence, true);
        assert_eq!(captures(&steps), [Capture { flag: 0, team: 0 }]);
        assert_eq!(state.flags[0].owner, Some(0));
        assert_eq!(state.flags[0].claim, None);
    }

    #[test]
    fn more_capturers_capture_faster() {
        for (count, seconds) in [(2u32, 5.0f32), (3, 10.0 / 3.0), (4, 2.5)] {
            let mut state = DominationState::new(1);
            let presence = [[0, count]];
            assert!(captures(&run(&mut state, seconds - 0.2, &presence, true)).is_empty());
            assert_eq!(state.flags[0].capturers, count);
            assert_eq!(captures(&run(&mut state, 0.3, &presence, true)).len(), 1);
            assert_eq!(state.flags[0].owner, Some(1));
        }
    }

    #[test]
    fn a_contest_stalls_the_capture_and_keeps_its_progress() {
        let mut state = DominationState::new(1);
        run(&mut state, 4.0, &[[1, 0]], true);
        let banked = state.flags[0].progress;
        let steps = run(&mut state, 20.0, &[[2, 1]], true);
        assert!(captures(&steps).is_empty());
        assert!(state.flags[0].contested);
        assert_eq!(state.flags[0].capturers, 0);
        assert_eq!(state.flags[0].progress, banked);
        // The defender dies: the capture picks up where it stopped.
        assert_eq!(captures(&run(&mut state, 3.1, &[[2, 0]], true)).len(), 1);
    }

    #[test]
    fn walking_away_or_a_new_claim_starts_the_capture_over() {
        let mut state = DominationState::new(1);
        run(&mut state, 6.0, &[[1, 0]], true);
        run(&mut state, 0.1, &[[0, 0]], true);
        assert_eq!(state.flags[0].progress, 0.0);
        assert_eq!(state.flags[0].claim, None);
        run(&mut state, 6.0, &[[1, 0]], true);
        // The other team alone on it now: their own capture, from nothing.
        run(&mut state, 0.1, &[[0, 1]], true);
        assert_eq!(state.flags[0].claim, Some(1));
        assert!(state.flags[0].progress < 0.2);
    }

    #[test]
    fn an_enemy_flag_is_neutralised_and_then_captured() {
        let mut state = DominationState::new(1);
        run(&mut state, 10.05, &[[1, 0]], true);
        assert_eq!(state.flags[0].owner, Some(0));
        run(&mut state, 5.0, &[[0, 1]], true);
        assert!((state.flags[0].fraction(&rules()) - 0.5).abs() < 0.02);
        // An owner stepping on alone wipes the enemy's progress.
        run(&mut state, 0.1, &[[1, 0]], true);
        assert_eq!((state.flags[0].claim, state.flags[0].progress), (None, 0.0));
        // The first step takes it off its owner, and is no capture.
        let steps = run(&mut state, 10.05, &[[0, 1]], true);
        assert!(captures(&steps).is_empty());
        assert!(steps.iter().any(|s| s.changed), "clients hear of it");
        assert_eq!(
            (state.flags[0].owner, state.flags[0].claim),
            (None, Some(1))
        );
        assert!(
            state.flags[0].fraction(&rules()) < 0.02,
            "from nothing again"
        );
        let steps = run(&mut state, 10.05, &[[0, 1]], true);
        assert_eq!(captures(&steps), [Capture { flag: 0, team: 1 }]);
    }

    #[test]
    fn a_neutralised_flag_scores_for_nobody_and_stays_neutral() {
        let mut state = DominationState::new(1);
        state.flags[0].owner = Some(0);
        assert_eq!(points(&run(&mut state, 5.05, &[[0, 0]], true)), [1, 0]);
        // Four of them: 2.5 s to neutralise it.
        run(&mut state, 2.6, &[[0, 4]], true);
        assert_eq!(state.flags[0].owner, None);
        // They leave, and nobody owns it: no more points.
        assert_eq!(points(&run(&mut state, 20.0, &[[0, 0]], true)), [0, 0]);
        // Its old owners need a whole capture to have it back.
        assert!(captures(&run(&mut state, 9.8, &[[1, 0]], true)).is_empty());
        assert_eq!(captures(&run(&mut state, 0.3, &[[1, 0]], true)).len(), 1);
    }

    #[test]
    fn a_contest_holds_a_neutralise_where_it_is() {
        let mut state = DominationState::new(1);
        state.flags[0].owner = Some(0);
        run(&mut state, 9.0, &[[0, 1]], true);
        run(&mut state, 30.0, &[[1, 1]], true);
        assert_eq!(state.flags[0].owner, Some(0));
        run(&mut state, 1.1, &[[0, 1]], true);
        assert_eq!(state.flags[0].owner, None);
    }

    #[test]
    fn each_owned_flag_scores_a_point_every_five_seconds() {
        let mut state = DominationState::new(3);
        state.flags[0].owner = Some(0);
        state.flags[1].owner = Some(0);
        state.flags[2].owner = Some(1);
        assert_eq!(points(&run(&mut state, 20.05, &[], true)), [8, 4]);
        assert!(state.seconds_to_points(&rules()) > 4.8);
        // No points in the lobby's warm-up.
        assert_eq!(points(&run(&mut state, 20.0, &[], false)), [0, 0]);
    }

    #[test]
    fn steps_report_changes_clients_must_hear_about() {
        let mut state = DominationState::new(1);
        assert!(state.tick(&rules(), 0.1, &[[1, 0]], true).changed);
        // Progress alone is not news: clients run it at the known rate.
        assert!(!state.tick(&rules(), 0.1, &[[1, 0]], true).changed);
        assert!(state.tick(&rules(), 0.1, &[[2, 0]], true).changed);
        assert!(state.tick(&rules(), 0.1, &[[2, 1]], true).changed);
    }

    #[test]
    fn halftime_swaps_sides_and_clears_the_flags() {
        let mut state = DominationState::new(3);
        state.flags[1].owner = Some(1);
        state.halftime();
        assert!(state.swapped);
        assert!(state.flags.iter().all(|f| *f == FlagState::default()));
    }

    #[test]
    fn kills_near_a_flag_are_defence_or_assault() {
        let points = fallback_points(Vec3::ZERO, Vec3::new(0.0, 0.0, 100.0));
        let mut state = DominationState::new(3);
        state.flags[0].owner = Some(0);
        let at = |i: usize| points[i].center - Vec3::Y * DEFAULT_HALF_HEIGHT;
        let far = Vec3::new(500.0, 0.0, 0.0);
        assert_eq!(state.objective_kill(&rules(), &points, 0, far, far), None);
        assert_eq!(
            state.objective_kill(&rules(), &points, 0, far, at(0)),
            Some(Award::DominationDefend)
        );
        assert_eq!(
            state.objective_kill(&rules(), &points, 1, at(0), far),
            Some(Award::DominationAssault)
        );
        // A neutral flag is always an assault.
        assert_eq!(
            state.objective_kill(&rules(), &points, 0, at(1), far),
            Some(Award::DominationAssault)
        );
    }

    #[test]
    fn spawns_lean_toward_owned_flags_and_away_from_enemy_flags() {
        use crate::tdm::{SpawnPoint, SpawnRules, choose_spawn};
        let side0 = Vec3::ZERO;
        let side1 = Vec3::new(0.0, 0.0, 80.0);
        let points = fallback_points(side0, side1);
        let spawns: Vec<SpawnPoint> = [0.1, 0.9]
            .iter()
            .map(|t| SpawnPoint {
                position: side0.lerp(side1, *t),
                yaw: 0.0,
                team: None,
                area: None,
            })
            .collect();
        let spawn_rules = SpawnRules::default();
        let pick = |state: &DominationState| {
            let threats = state.spawn_threats(&points, 0);
            choose_spawn(&spawns, 0, &threats, &[], &spawn_rules, |_| 0, 1)
        };
        let mut state = DominationState::new(3);
        state.flags[0].owner = Some(0);
        state.flags[2].owner = Some(1);
        assert_eq!(pick(&state), Some(0));
        // Team 0 takes C and loses A: its spawns flip to C's end.
        state.flags[0].owner = Some(1);
        state.flags[2].owner = Some(0);
        assert_eq!(pick(&state), Some(1));
        assert!(state.spawn_threats(&points, 0).iter().any(|t| t.enemy));
    }

    fn bots_at(feet: &[Vec3]) -> Vec<(u8, Vec3)> {
        feet.iter()
            .enumerate()
            .map(|(i, f)| (200 + i as u8, *f))
            .collect()
    }

    #[test]
    fn bots_split_over_the_nearest_flags_at_the_start() {
        let points = fallback_points(Vec3::ZERO, Vec3::new(0.0, 0.0, 100.0));
        let state = DominationState::new(3);
        let bots = bots_at(&[Vec3::ZERO; 4]);
        let goals = bot_goals(&points, &state, 0, &bots, 0);
        assert_eq!(goals.len(), 4);
        let on = |g: BotGoal| goals.iter().filter(|(_, x)| *x == g).count();
        // Nobody owns anything yet: one takes A, the rest race for B.
        assert_eq!(on(BotGoal::Capture(0)), 1);
        assert_eq!(on(BotGoal::Capture(1)), 3);
    }

    #[test]
    fn bots_go_for_the_enemys_home_flag() {
        let points = fallback_points(Vec3::ZERO, Vec3::new(0.0, 0.0, 100.0));
        let mut state = DominationState::new(3);
        let bots = bots_at(&[Vec3::new(0.0, 0.0, 30.0); 4]);
        let at_home = |state: &DominationState| {
            bot_goals(&points, state, 0, &bots, 0)
                .iter()
                .filter(|(_, g)| *g == BotGoal::Capture(2))
                .count()
        };
        state.flags[0].owner = Some(0);
        state.flags[1].owner = Some(1);
        state.flags[2].owner = Some(1);
        assert_eq!(at_home(&state), 1, "one flag: one goes behind them");
        state.flags[1].owner = Some(0);
        assert_eq!(at_home(&state), 2, "two flags: half push the third");
    }

    #[test]
    fn bots_guard_what_they_own_and_answer_a_capture() {
        let points = fallback_points(Vec3::ZERO, Vec3::new(0.0, 0.0, 100.0));
        let mut state = DominationState::new(3);
        state.flags[0].owner = Some(0);
        state.flags[1].owner = Some(0);
        let bots = bots_at(&[Vec3::new(0.0, 0.0, 60.0); 8]);
        let goals = bot_goals(&points, &state, 0, &bots, 0);
        let defending = goals
            .iter()
            .filter(|(_, g)| matches!(g, BotGoal::Defend(_)))
            .count();
        assert_eq!(defending, 4, "half guard: {goals:?}");
        assert!(goals.iter().any(|(_, g)| *g == BotGoal::Capture(2)));
        // Two more alive than the enemy: all but one push the last flag.
        let goals = bot_goals(&points, &state, 0, &bots, PUSH_AHEAD);
        let pushing = goals
            .iter()
            .filter(|(_, g)| *g == BotGoal::Capture(2))
            .count();
        assert_eq!(pushing, 7, "{goals:?}");
        // The enemy starts taking A: the two nearest bots go back for it.
        state.flags[0].claim = Some(1);
        let mut bots = bots;
        bots[5].1 = Vec3::new(0.0, 0.0, 25.0);
        bots[6].1 = Vec3::new(0.0, 0.0, 30.0);
        let goals = bot_goals(&points, &state, 0, &bots, 0);
        let answering: Vec<u8> = goals
            .iter()
            .filter(|(_, g)| *g == BotGoal::Defend(0))
            .map(|(id, _)| *id)
            .collect();
        assert!(
            answering.contains(&205) && answering.contains(&206),
            "{goals:?}"
        );
        // A guard passing by a flag the team does not own takes it.
        state.flags[0].claim = None;
        let mut passing = bots.clone();
        passing[4].1 = points[2].center + Vec3::new(points[2].radius + 2.0, 0.0, 0.0);
        let goals = bot_goals(&points, &state, 0, &passing, 0);
        assert!(goals.contains(&(204, BotGoal::Capture(2))), "{goals:?}");
        // Holding all three, everyone guards.
        state.flags[0].claim = None;
        state.flags[2].owner = Some(0);
        let goals = bot_goals(&points, &state, 0, &bots, 0);
        assert!(goals.iter().all(|(_, g)| matches!(g, BotGoal::Defend(_))));
    }

    #[test]
    fn close_sides_get_their_flags_across_the_middle() {
        let points = fallback_points(Vec3::new(0.0, 0.0, 20.0), Vec3::new(0.0, 0.0, 6.0));
        let centres: Vec<Vec3> = points.iter().map(|p| p.center).collect();
        for c in &centres {
            assert!((c.z - 13.0).abs() < 0.01, "{centres:?}");
        }
        assert!((centres[0].x.abs() - FALLBACK_SPACING).abs() < 0.01);
        assert!(centres[1].x.abs() < 0.01);
        assert!(centres[0].x * centres[2].x < 0.0);
    }

    #[test]
    fn maps_without_flags_get_three_between_the_sides() {
        let points = fallback_points(Vec3::ZERO, Vec3::new(0.0, 0.0, 100.0));
        let names: Vec<&str> = points.iter().map(|p| p.name.as_str()).collect();
        assert_eq!(names, ["A", "B", "C"]);
        assert!((points[1].center.z - 50.0).abs() < 0.01);
        assert!(points[0].center.z < points[1].center.z && points[1].center.z < points[2].center.z);
        assert_eq!(points[0].floor(), 0.0);
    }
}
