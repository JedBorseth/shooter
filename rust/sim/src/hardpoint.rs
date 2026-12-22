//! Hardpoint: two teams fight over one zone at a time.
//!
//! A map lists its zones in a fixed order. The first goes live
//! [`HardpointRules::first_delay`] after the match starts; then every
//! [`HardpointRules::zone_seconds`] the next one in the list takes over,
//! wrapping around. A team with players in the live zone and no enemy in it
//! holds the zone, at once, and scores a point every
//! [`HardpointRules::point_seconds`]. With both teams inside, the zone is
//! contested and nobody scores; empty, it is neutral.
//!
//! The match runs on [`crate::tdm::MatchState`]: the first team to the score
//! limit wins, or the team ahead when the clock runs out. The match clock
//! stands still while a team holds the zone ([`HardpointState::stops_clock`]),
//! and runs while it is empty, contested, or not live yet. So a match cannot
//! end while a team is scoring, and a contest at 0:00 does not play on.
//!
//! Players earn points too: for taking the zone ([`Award::HardpointCapture`]),
//! for every few seconds spent holding it ([`Award::HardpointSecure`]), and for
//! kills on or near it ([`Award::HardpointDefend`] when their team held it
//! last, [`Award::HardpointAssault`] otherwise).
//!
//! The server runs this; clients only draw what it sends
//! (`net::protocol::GameEvent::Hardpoint`).

use glam::Vec3;

use crate::score::Award;
use crate::tdm::{TEAM_COUNT, Team};

/// One zone: an axis-aligned box. A player is in it when their feet are.
#[derive(Clone, Debug, PartialEq)]
pub struct Zone {
    /// The name the HUD shows ("Skate Bowl").
    pub name: String,
    pub center: Vec3,
    pub half_extents: Vec3,
}

impl Zone {
    /// Whether feet at `feet` stand in the zone.
    pub fn contains(&self, feet: Vec3) -> bool {
        let d = (feet - self.center).abs();
        d.x <= self.half_extents.x && d.y <= self.half_extents.y && d.z <= self.half_extents.z
    }

    /// Whether `feet` are within `margin` metres of the zone across the
    /// ground, at a height that could be in it.
    pub fn near(&self, feet: Vec3, margin: f32) -> bool {
        let d = (feet - self.center).abs();
        d.x <= self.half_extents.x + margin
            && d.z <= self.half_extents.z + margin
            && d.y <= self.half_extents.y + margin.min(2.0)
    }

    /// Height of the zone's floor.
    pub fn floor(&self) -> f32 {
        self.center.y - self.half_extents.y
    }
}

/// Who has the live zone.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum Holder {
    /// Nobody is in it.
    #[default]
    Neutral,
    /// Only this team is in it, and it scores.
    Held(Team),
    /// Both teams are in it.
    Contested,
}

impl Holder {
    /// Who holds a zone with `presence[t]` living players of team `t` in it.
    pub fn from_presence(presence: [u32; TEAM_COUNT]) -> Self {
        match (presence[0] > 0, presence[1] > 0) {
            (false, false) => Holder::Neutral,
            (true, false) => Holder::Held(0),
            (false, true) => Holder::Held(1),
            (true, true) => Holder::Contested,
        }
    }

    pub fn team(self) -> Option<Team> {
        match self {
            Holder::Held(team) => Some(team),
            _ => None,
        }
    }
}

/// Tunable Hardpoint rules.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct HardpointRules {
    /// Seconds from the match's start until the first zone goes live.
    pub first_delay: f32,
    /// Seconds each zone stays live.
    pub zone_seconds: f32,
    /// Seconds before the zone moves that players are shown the next one.
    pub preview_seconds: f32,
    /// Seconds of holding per team point.
    pub point_seconds: f32,
    /// A player earns [`Award::HardpointSecure`] for each this many seconds
    /// in a zone their team holds.
    pub secure_seconds: f32,
    pub secure_points: u32,
    /// Points for each player in the zone when their team takes it.
    pub capture_points: u32,
    /// Bonus for a kill with the killer or the victim on or near the zone.
    pub objective_kill_points: u32,
    /// How far outside the zone, in metres, a kill still counts as on it.
    pub objective_kill_margin: f32,
}

impl Default for HardpointRules {
    fn default() -> Self {
        Self {
            first_delay: 15.0,
            zone_seconds: 60.0,
            preview_seconds: 10.0,
            point_seconds: 1.0,
            secure_seconds: 5.0,
            secure_points: 50,
            capture_points: 100,
            objective_kill_points: 50,
            objective_kill_margin: 5.0,
        }
    }
}

/// What changed in one [`HardpointState::tick`].
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Step {
    /// Points each team scored.
    pub points: [u32; TEAM_COUNT],
    /// The first zone, or the next one, went live.
    pub moved: bool,
    /// The holder changed (including to neutral when the zone moved).
    pub holder_changed: bool,
    /// This team took the zone: it holds it now, and was not the last team
    /// to hold it since it went live.
    pub captured: Option<Team>,
}

/// The live zone and who holds it.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct HardpointState {
    /// Index in the map's list of the live zone, or of the first one before
    /// it goes live.
    pub active: usize,
    /// The zone can be held. Only false before the match's first zone.
    pub live: bool,
    /// Seconds until the next zone goes live (or the first one does).
    pub time_left: f32,
    pub holder: Holder,
    /// The last team to hold this zone alone. It stays through a contest, so
    /// winning a contest back is not a new capture.
    pub owner: Option<Team>,
    /// Seconds the holder has held toward its next point.
    progress: f32,
}

impl Default for HardpointState {
    fn default() -> Self {
        Self::new(&HardpointRules::default())
    }
}

impl HardpointState {
    /// The first zone, waiting to go live.
    pub fn new(rules: &HardpointRules) -> Self {
        Self {
            active: 0,
            live: rules.first_delay <= 0.0,
            time_left: if rules.first_delay > 0.0 {
                rules.first_delay
            } else {
                rules.zone_seconds
            },
            holder: Holder::Neutral,
            owner: None,
            progress: 0.0,
        }
    }

    /// The zone after the live one, out of `zone_count`.
    pub fn next(&self, zone_count: usize) -> usize {
        if zone_count == 0 {
            0
        } else {
            (self.active + 1) % zone_count
        }
    }

    /// Whether the match clock stands still: a team holds the zone.
    pub fn stops_clock(&self) -> bool {
        self.holder.team().is_some()
    }

    /// The zone players are shown as coming up, in the last
    /// [`HardpointRules::preview_seconds`] before it goes live.
    pub fn preview(&self, rules: &HardpointRules, zone_count: usize) -> Option<usize> {
        (zone_count > 1 && self.live && self.time_left <= rules.preview_seconds)
            .then(|| self.next(zone_count))
    }

    /// Advances by `dt` seconds. `presence[t]` counts team `t`'s living
    /// players in the live zone. Returns the points scored and what changed.
    pub fn tick(
        &mut self,
        rules: &HardpointRules,
        zone_count: usize,
        dt: f32,
        presence: [u32; TEAM_COUNT],
    ) -> Step {
        let mut step = Step::default();
        if zone_count == 0 {
            return step;
        }
        if !self.live {
            self.time_left -= dt;
            if self.time_left <= 0.0 {
                self.live = true;
                self.time_left += rules.zone_seconds;
                step.moved = true;
            }
            return step;
        }
        let holder = Holder::from_presence(presence);
        if holder != self.holder {
            step.holder_changed = true;
            self.holder = holder;
            self.progress = 0.0;
            if let Holder::Held(team) = holder
                && self.owner != Some(team)
            {
                self.owner = Some(team);
                step.captured = Some(team);
            }
        }
        if let Holder::Held(team) = self.holder {
            self.progress += dt;
            let per_point = rules.point_seconds.max(0.01);
            while self.progress >= per_point {
                self.progress -= per_point;
                step.points[usize::from(team)] += 1;
            }
        }
        self.time_left -= dt;
        if self.time_left <= 0.0 {
            self.active = self.next(zone_count);
            self.time_left += rules.zone_seconds;
            step.moved = true;
            if self.holder != Holder::Neutral {
                step.holder_changed = true;
            }
            self.holder = Holder::Neutral;
            self.owner = None;
            self.progress = 0.0;
        }
        step
    }

    /// The objective bonus for a kill by `killer_team` with the killer at
    /// `killer` and the victim at `victim`, if either was on or near `zone`.
    pub fn objective_kill(
        &self,
        rules: &HardpointRules,
        zone: &Zone,
        killer_team: Team,
        killer: Vec3,
        victim: Vec3,
    ) -> Option<Award> {
        let margin = rules.objective_kill_margin;
        if !self.live {
            return None;
        }
        if !zone.near(killer, margin) && !zone.near(victim, margin) {
            return None;
        }
        Some(if self.owner == Some(killer_team) {
            Award::HardpointDefend
        } else {
            Award::HardpointAssault
        })
    }
}

/// One player's time on the hill, for [`Award::HardpointSecure`] and the
/// scoreboard.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct HillTime {
    /// Seconds spent in the live zone this match.
    pub seconds: f32,
    /// Seconds held toward the next secure award.
    secure: f32,
}

impl HillTime {
    /// Advances by `dt`. `in_zone`: the player is alive in the live zone;
    /// `holding`: their team holds it. Returns the points of a secure award
    /// earned this tick, if any.
    pub fn tick(
        &mut self,
        rules: &HardpointRules,
        dt: f32,
        in_zone: bool,
        holding: bool,
    ) -> Option<u32> {
        if !in_zone {
            return None;
        }
        self.seconds += dt;
        if !holding {
            return None;
        }
        self.secure += dt;
        if self.secure < rules.secure_seconds {
            return None;
        }
        self.secure -= rules.secure_seconds;
        Some(rules.secure_points)
    }

    /// Whole seconds on the hill, for the scoreboard.
    pub fn whole_seconds(&self) -> u32 {
        self.seconds.max(0.0) as u32
    }
}

/// Seconds before the live zone moves that bots start for the next one. Teams
/// that rotate early hold the next hill first; from this map's far zones the
/// walk takes about this long.
pub const BOT_ROTATE_EARLY: f32 = 15.0;
/// Seconds before the move that a team without the zone gives up on it.
pub const BOT_GIVE_UP: f32 = 5.0;

/// What a bot does about the hill.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum HillGoal {
    /// Get into the live zone (or the first one, before it goes live), and
    /// stay in it.
    Zone,
    /// Watch the ways into a zone the team holds.
    Watch,
    /// Go ahead to the next zone.
    Next,
}

/// How many of a team's `bots` head for the next zone `time_left` seconds
/// before the move: none until [`BOT_ROTATE_EARLY`]; then half while the team
/// holds the live zone (the rest keep scoring), or all but one when it does
/// not, and that one too for the last [`BOT_GIVE_UP`] seconds.
pub fn bots_rotating(bots: usize, time_left: f32, holding: bool) -> usize {
    if time_left > BOT_ROTATE_EARLY {
        0
    } else if holding {
        bots / 2
    } else if time_left > BOT_GIVE_UP {
        bots.saturating_sub(1)
    } else {
        bots
    }
}

/// Every living bot of `team`'s goal: `bots` are each one's id and distance
/// to the next zone. The whole team goes for a zone it is not in. One of
/// three or more watches a zone it holds or contests. Those nearest the next
/// zone rotate.
pub fn bot_goals(
    state: &HardpointState,
    zone_count: usize,
    team: Team,
    bots: &[(u8, f32)],
) -> Vec<(u8, HillGoal)> {
    let holding = state.holder == Holder::Held(team);
    let rotating = if state.live && zone_count > 1 {
        bots_rotating(bots.len(), state.time_left, holding)
    } else {
        0
    };
    let mut order: Vec<(u8, f32)> = bots.to_vec();
    order.sort_by(|a, b| a.1.total_cmp(&b.1).then(a.0.cmp(&b.0)));
    let staying: Vec<u8> = {
        let mut ids: Vec<u8> = order[rotating..].iter().map(|(id, _)| *id).collect();
        ids.sort_unstable();
        ids
    };
    let fought = holding || state.holder == Holder::Contested;
    let watcher = (fought && staying.len() >= 3)
        .then(|| staying.last().copied())
        .flatten();
    order
        .into_iter()
        .enumerate()
        .map(|(i, (id, _))| {
            let goal = if i < rotating {
                HillGoal::Next
            } else if watcher == Some(id) {
                HillGoal::Watch
            } else {
                HillGoal::Zone
            };
            (id, goal)
        })
        .collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    fn zone() -> Zone {
        Zone {
            name: "Bowl".to_owned(),
            center: Vec3::new(0.0, 1.0, 0.0),
            half_extents: Vec3::new(4.0, 2.0, 3.0),
        }
    }

    fn run(
        state: &mut HardpointState,
        seconds: f32,
        presence: [u32; TEAM_COUNT],
        zones: usize,
    ) -> Vec<Step> {
        let rules = HardpointRules::default();
        (0..(seconds * 10.0).round() as u32)
            .map(|_| state.tick(&rules, zones, 0.1, presence))
            .collect()
    }

    fn points(steps: &[Step]) -> [u32; TEAM_COUNT] {
        steps.iter().fold([0, 0], |acc, s| {
            [acc[0] + s.points[0], acc[1] + s.points[1]]
        })
    }

    /// The match under way, with the first zone live.
    fn open() -> HardpointState {
        HardpointState::new(&HardpointRules {
            first_delay: 0.0,
            ..HardpointRules::default()
        })
    }

    #[test]
    fn zones_hold_feet_inside_their_box() {
        let zone = zone();
        assert!(zone.contains(Vec3::new(3.9, -0.9, -2.9)));
        assert!(!zone.contains(Vec3::new(4.1, 0.0, 0.0)));
        assert!(!zone.contains(Vec3::new(0.0, 3.2, 0.0)));
        assert!(zone.near(Vec3::new(8.0, 0.0, 0.0), 5.0));
        assert!(!zone.near(Vec3::new(10.0, 0.0, 0.0), 5.0));
        assert_eq!(zone.floor(), -1.0);
    }

    #[test]
    fn a_team_alone_in_the_zone_scores_a_point_a_second() {
        let mut state = open();
        let steps = run(&mut state, 10.05, [2, 0], 4);
        assert_eq!(points(&steps), [10, 0]);
        assert_eq!(state.holder, Holder::Held(0));
        assert_eq!(steps[0].captured, Some(0));
        assert!(steps[1..].iter().all(|s| s.captured.is_none()));
    }

    #[test]
    fn contested_and_empty_zones_score_nothing() {
        let mut state = open();
        assert_eq!(points(&run(&mut state, 5.0, [1, 3], 4)), [0, 0]);
        assert_eq!(state.holder, Holder::Contested);
        assert_eq!(points(&run(&mut state, 5.0, [0, 0], 4)), [0, 0]);
        assert_eq!(state.holder, Holder::Neutral);
    }

    #[test]
    fn winning_a_contest_back_is_not_a_new_capture() {
        let mut state = open();
        let captured =
            |steps: Vec<Step>| steps.iter().filter_map(|s| s.captured).collect::<Vec<_>>();
        assert_eq!(captured(run(&mut state, 2.0, [1, 0], 4)), [0]);
        assert!(captured(run(&mut state, 2.0, [1, 1], 4)).is_empty());
        assert!(captured(run(&mut state, 2.0, [1, 0], 4)).is_empty());
        // The enemy taking it is a capture, and so is taking it back.
        assert_eq!(captured(run(&mut state, 2.0, [0, 1], 4)), [1]);
        assert_eq!(captured(run(&mut state, 2.0, [1, 0], 4)), [0]);
    }

    #[test]
    fn the_zone_rotates_and_wraps_around() {
        let rules = HardpointRules::default();
        let mut state = open();
        let steps = run(&mut state, rules.zone_seconds + 0.05, [1, 0], 3);
        assert_eq!(steps.iter().filter(|s| s.moved).count(), 1);
        assert_eq!(state.active, 1);
        // Moving drops the hold: the new zone starts neutral and unowned.
        assert_eq!(state.holder, Holder::Neutral);
        assert_eq!(state.owner, None);
        // The team still standing in the old zone scored for the whole minute.
        assert_eq!(points(&steps), [60, 0]);
        run(&mut state, rules.zone_seconds * 2.0, [0, 0], 3);
        assert_eq!(state.active, 0);
        assert_eq!(state.next(3), 1);
    }

    #[test]
    fn no_zones_means_no_hardpoint() {
        let mut state = HardpointState::new(&HardpointRules::default());
        assert_eq!(points(&run(&mut state, 100.0, [1, 0], 0)), [0, 0]);
        assert_eq!(state.next(0), 0);
    }

    #[test]
    fn kills_near_the_zone_are_defense_or_assault() {
        let rules = HardpointRules::default();
        let mut state = open();
        let zone = zone();
        let on = Vec3::new(1.0, 0.0, 0.0);
        let far = Vec3::new(40.0, 0.0, 0.0);
        assert_eq!(state.objective_kill(&rules, &zone, 0, far, far), None);
        assert_eq!(
            state.objective_kill(&rules, &zone, 0, far, on),
            Some(Award::HardpointAssault)
        );
        state.tick(&rules, 4, 0.1, [1, 0]);
        assert_eq!(
            state.objective_kill(&rules, &zone, 0, on, far),
            Some(Award::HardpointDefend)
        );
        assert_eq!(
            state.objective_kill(&rules, &zone, 1, on, on),
            Some(Award::HardpointAssault)
        );
    }

    #[test]
    fn the_first_zone_opens_after_its_delay_and_each_next_one_shows_early() {
        let rules = HardpointRules::default();
        let mut state = HardpointState::new(&rules);
        // Standing on it early earns nothing, and does not stop the clock.
        let steps = run(&mut state, 14.9, [2, 0], 4);
        assert_eq!(points(&steps), [0, 0]);
        assert!(steps.iter().all(|s| !s.moved && s.captured.is_none()));
        assert!(!state.live && !state.stops_clock());
        assert_eq!(state.preview(&rules, 4), None);
        let steps = run(&mut state, 0.2, [2, 0], 4);
        assert_eq!(steps.iter().filter(|s| s.moved).count(), 1);
        assert_eq!(steps.last().unwrap().captured, Some(0), "taken at once");
        assert!(state.live && state.stops_clock());
        // The next zone shows ten seconds before it goes live, not sooner.
        run(&mut state, 49.0, [2, 0], 4);
        assert_eq!(state.preview(&rules, 4), None);
        run(&mut state, 1.2, [2, 0], 4);
        assert_eq!(state.preview(&rules, 4), Some(1));
        assert_eq!(state.preview(&rules, 1), None, "nowhere to move to");
    }

    #[test]
    fn only_a_team_alone_in_the_zone_stops_the_clock() {
        let mut state = open();
        for (presence, stops) in [
            ([0, 0], false),
            ([1, 0], true),
            ([1, 1], false),
            ([0, 3], true),
        ] {
            run(&mut state, 0.1, presence, 4);
            assert_eq!(state.stops_clock(), stops, "{presence:?}");
        }
    }

    #[test]
    fn holding_pays_a_secure_award_every_few_seconds() {
        let rules = HardpointRules::default();
        let mut time = HillTime::default();
        let mut paid = 0;
        for _ in 0..120 {
            paid += time.tick(&rules, 0.1, true, true).unwrap_or(0);
        }
        // Twelve seconds held: two awards, with two seconds toward the third.
        assert_eq!(paid, 2 * rules.secure_points);
        // A contest counts as time on the hill but pays nothing.
        for _ in 0..100 {
            assert_eq!(time.tick(&rules, 0.1, true, false), None);
        }
        assert_eq!(time.tick(&rules, 1.0, false, false), None);
        assert!((time.seconds - 22.0).abs() < 0.01, "{}", time.seconds);
    }

    #[test]
    fn bots_rotate_early_without_leaving_a_held_zone() {
        assert_eq!(bots_rotating(4, 30.0, false), 0);
        assert_eq!(bots_rotating(4, BOT_ROTATE_EARLY, true), 2);
        assert_eq!(bots_rotating(4, 10.0, false), 3);
        assert_eq!(bots_rotating(4, 3.0, false), 4, "it is lost");
        assert_eq!(bots_rotating(1, 5.0, true), 0, "a lone holder stays");
        assert_eq!(bots_rotating(1, 5.0, false), 1);
    }

    #[test]
    fn the_whole_team_goes_for_a_hill_it_does_not_hold() {
        let bots = [(200, 50.0), (201, 20.0), (202, 30.0), (203, 40.0)];
        let goals = |state: &HardpointState| {
            let mut goals = bot_goals(state, 4, 1, &bots);
            goals.sort_by_key(|(id, _)| *id);
            goals.into_iter().map(|(_, g)| g).collect::<Vec<_>>()
        };
        let mut state = HardpointState::default();
        assert_eq!(goals(&state), [HillGoal::Zone; 4], "gather at the first");
        state.live = true;
        state.time_left = 40.0;
        for holder in [Holder::Neutral, Holder::Held(0)] {
            state.holder = holder;
            assert_eq!(goals(&state), [HillGoal::Zone; 4], "{holder:?}");
        }
        // In it, one watches the ways in, and stays put while it is fought over.
        for holder in [Holder::Contested, Holder::Held(1)] {
            state.holder = holder;
            assert_eq!(
                goals(&state),
                [
                    HillGoal::Zone,
                    HillGoal::Zone,
                    HillGoal::Zone,
                    HillGoal::Watch
                ],
                "{holder:?}"
            );
        }
        // The two nearest the next hill go ahead; the others keep scoring.
        state.time_left = 12.0;
        assert_eq!(
            goals(&state),
            [
                HillGoal::Zone,
                HillGoal::Next,
                HillGoal::Next,
                HillGoal::Zone
            ]
        );
        // A map with one zone has nowhere to rotate to.
        assert!(
            bot_goals(&state, 1, 1, &bots)
                .iter()
                .all(|(_, g)| *g != HillGoal::Next)
        );
    }

    /// The hill and the match clock together, as the server runs them each
    /// tick: the zone first, then its points, then the clock.
    fn match_tick(
        hill: &mut HardpointState,
        state: &mut crate::tdm::MatchState,
        rules: &crate::tdm::MatchRules,
        presence: [u32; TEAM_COUNT],
    ) -> Option<crate::tdm::Transition> {
        let dt = 0.1;
        let step = hill.tick(&HardpointRules::default(), 4, dt, presence);
        for (team, points) in step.points.into_iter().enumerate() {
            let end = state.add_points(rules, team as Team, points);
            if end.is_some() {
                return end;
            }
        }
        state.pause(hill.stops_clock());
        let leader = state.team_leader();
        state.tick(rules, dt, true, leader)
    }

    fn match_under_way(time_left: f32, scores: [u32; 2]) -> crate::tdm::MatchState {
        crate::tdm::MatchState {
            phase: crate::tdm::Phase::Playing,
            time_left,
            scores,
            ..Default::default()
        }
    }

    #[test]
    fn a_held_hill_stops_the_match_clock_and_a_contest_lets_it_run() {
        use crate::tdm::{MatchRules, Mode, Transition};
        let rules = MatchRules::for_mode(Mode::Hardpoint);
        let mut hill = open();
        let mut state = match_under_way(5.0, [10, 20]);
        // Team 0 holds for ten seconds with five on the clock.
        for _ in 0..100 {
            assert_eq!(match_tick(&mut hill, &mut state, &rules, [1, 0]), None);
        }
        assert_eq!(state.time_left, 5.0, "the clock stood still");
        assert!((19..=20).contains(&state.scores[0]), "{:?}", state.scores);
        // Contested, it runs, and at zero the team ahead wins at once.
        let end = (0..60).find_map(|_| match_tick(&mut hill, &mut state, &rules, [1, 1]));
        assert!(matches!(end, Some(Transition::Ended { .. })), "{end:?}");
        assert_eq!(state.scores[1], 20, "nobody scored in the contest");
    }

    #[test]
    fn a_contested_hill_at_the_end_of_the_clock_does_not_play_on() {
        use crate::tdm::{MatchRules, Mode, Transition};
        let rules = MatchRules::for_mode(Mode::Hardpoint);
        for (scores, winner) in [([100, 90], Some(0)), ([90, 100], Some(1)), ([90, 90], None)] {
            let mut hill = open();
            let mut state = match_under_way(0.05, scores);
            assert_eq!(
                match_tick(&mut hill, &mut state, &rules, [2, 1]),
                Some(Transition::Ended { winner }),
                "level scores are a draw"
            );
        }
    }
}
