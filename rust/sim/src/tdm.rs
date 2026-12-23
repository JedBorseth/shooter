//! Team matches: teams, the match clock and score, and where players spawn.
//!
//! Two teams race to a score limit before the clock runs out. Other modes
//! ([`Mode`]) reuse the clock and the phases: Hardpoint is two teams scoring
//! by holding the live zone (`crate::hardpoint`), Domination by owning flags
//! (`crate::domination`), and in Search and Destroy (`crate::snd`) the score
//! counts rounds won and there is no match clock. The numbers each mode is
//! played by are in [`MatchRules::for_mode`]. A match goes through these phases:
//!
//! - [`Phase::Lobby`]: players join, pick a loadout, and can run around and
//!   shoot, but nothing counts. It ends when every human player is ready.
//! - [`Phase::Countdown`]: a few seconds to get ready. Everyone is held still
//!   at their team's side, with nothing left of what came before.
//! - [`Phase::Playing`]: points (or rounds) score for the team, in one or two
//!   halves ([`Period`]).
//! - [`Phase::Ended`]: the result screen, with everyone held still where the
//!   match left them, then the next match counts down.
//!
//! The server runs this; clients only show what it sends
//! (`net::protocol::GameEvent::Match`).

use glam::Vec3;

use crate::rng;

/// A team index: 0 or 1.
pub type Team = u8;
pub const TEAM_COUNT: usize = 2;

/// The game a server runs.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum Mode {
    /// Two teams race to a kill limit.
    #[default]
    TeamDeathmatch,
    /// Two teams score by holding the live zone; kills do not score
    /// ([`crate::hardpoint`]).
    Hardpoint,
    /// Rounds with one life each: attackers against defenders.
    SearchAndDestroy,
    /// Two teams score by owning flags A, B, and C; kills do not score
    /// ([`crate::domination`]).
    Domination,
}

impl Mode {
    /// Parses a mode name as servers take it on the command line ("tdm",
    /// "hardpoint", "snd", or "dom").
    pub fn parse(name: &str) -> Option<Self> {
        match name.trim().to_ascii_lowercase().as_str() {
            "" | "tdm" | "teamdeathmatch" | "team_deathmatch" => Some(Self::TeamDeathmatch),
            "hardpoint" | "hp" => Some(Self::Hardpoint),
            "snd" | "searchanddestroy" | "search_and_destroy" => Some(Self::SearchAndDestroy),
            "dom" | "domination" => Some(Self::Domination),
            _ => None,
        }
    }

    /// The short name [`Mode::parse`] takes.
    pub fn key(&self) -> &'static str {
        match self {
            Self::TeamDeathmatch => "tdm",
            Self::Hardpoint => "hardpoint",
            Self::SearchAndDestroy => "snd",
            Self::Domination => "dom",
        }
    }

    /// The name players see in menus and on the HUD.
    pub fn label(&self) -> &'static str {
        match self {
            Self::TeamDeathmatch => "Team Deathmatch",
            Self::Hardpoint => "Hardpoint",
            Self::SearchAndDestroy => "Search and Destroy",
            Self::Domination => "Domination",
        }
    }

    /// Seconds a dead player waits to respawn: the league's 2.5 s in
    /// Hardpoint and 5 s in Domination. Search and Destroy uses it only
    /// before the match; its rounds are one life.
    pub fn respawn_seconds(&self) -> f32 {
        match self {
            Self::Hardpoint => 2.5,
            Self::Domination => 5.0,
            Self::TeamDeathmatch | Self::SearchAndDestroy => 3.0,
        }
    }

    /// Whether a kill scores a point for the killer's team.
    pub fn kills_score(&self) -> bool {
        matches!(self, Self::TeamDeathmatch)
    }
}

/// Whether `asked` of the `humans` connected are enough to go on to the next
/// match before the results have had their time: more than half, so one player
/// away from the keyboard holds nobody up. Bots have no say.
pub fn enough_ask(asked: usize, humans: usize) -> bool {
    asked * 2 > humans
}

/// Tunable match rules.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct MatchRules {
    /// Points (kills, or rounds) a team needs to win; 0 for no limit.
    pub score_limit: u32,
    /// Seconds of play in each half before the team ahead wins (a draw if
    /// level), or `None` for no clock.
    pub time_limit: Option<f32>,
    /// Halves the match is played in. The teams swap sides between them.
    pub halves: u32,
    /// Seconds between everyone being ready and the start.
    pub countdown: f32,
    /// Seconds the result screen stays up before the next countdown.
    pub results: f32,
    /// Whether teammates hurt each other.
    pub friendly_fire: bool,
}

impl Default for MatchRules {
    fn default() -> Self {
        Self {
            score_limit: 75,
            time_limit: Some(10.0 * 60.0),
            halves: 1,
            countdown: 5.0,
            results: 15.0,
            friendly_fire: false,
        }
    }
}

impl MatchRules {
    /// What a mode is played by: the league's settings (docs/modes.md has
    /// them with their sources). Search and Destroy's round clocks are in
    /// [`crate::snd::SndRules`]. Team Deathmatch is only for tests and keeps
    /// the default rules.
    pub fn for_mode(mode: Mode) -> Self {
        let ranked = Self {
            friendly_fire: true,
            ..Self::default()
        };
        match mode {
            Mode::TeamDeathmatch => Self::default(),
            Mode::Hardpoint => Self {
                score_limit: 250,
                time_limit: Some(5.0 * 60.0),
                ..ranked
            },
            Mode::SearchAndDestroy => Self {
                score_limit: 6,
                time_limit: None,
                ..ranked
            },
            Mode::Domination => Self {
                score_limit: 0,
                time_limit: Some(6.0 * 60.0),
                halves: 2,
                ..ranked
            },
        }
    }

    /// Whether `score` wins the match.
    fn reached(&self, score: u32) -> bool {
        self.score_limit > 0 && score >= self.score_limit
    }
}

/// Where a match is.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Phase {
    Lobby,
    Countdown,
    Playing,
    /// `winner` is a team; `None` is a draw.
    Ended {
        winner: Option<u8>,
    },
}

/// What changed in one [`MatchState::tick`], so the server can respawn
/// everyone or reset the scores.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Transition {
    /// The countdown ended: respawn everyone at their side and reset scores.
    Started,
    /// The first half's clock ran out: the teams swap sides and respawn, the
    /// scores stand, and the second half's clock is already running.
    Halftime,
    /// The clock or the score limit ended the match (`winner` as in
    /// [`Phase::Ended`]).
    Ended { winner: Option<u8> },
    /// A match counts down, from the lobby or after the last one's results:
    /// a clean map, with everyone back at their side.
    CountingDown,
}

/// Which part of the match is being played. Every match starts in
/// [`Period::Regulation`]; a mode with halves moves to
/// [`Period::SecondHalf`].
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum Period {
    /// The whole match, or its first half.
    #[default]
    Regulation,
    /// The second half, with the teams on each other's sides.
    SecondHalf,
}

/// The clock of the current phase, as players read it.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Clock {
    /// No clock: the lobby, or a match only points end.
    None,
    /// Running, with this many seconds left.
    Running(f32),
    /// Standing still with this many seconds left (Hardpoint, while a team
    /// holds the hill).
    Paused(f32),
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct MatchState {
    pub phase: Phase,
    /// Seconds left in the current phase (0 in the lobby, and while playing
    /// without a time limit).
    pub time_left: f32,
    pub scores: [u32; TEAM_COUNT],
    /// Which part of the match is being played (meaningful while playing,
    /// and kept on the results screen).
    pub period: Period,
    /// The match clock stands still ([`MatchState::pause`]).
    pub paused: bool,
}

impl Default for MatchState {
    fn default() -> Self {
        Self {
            phase: Phase::Lobby,
            time_left: 0.0,
            scores: [0; TEAM_COUNT],
            period: Period::Regulation,
            paused: false,
        }
    }
}

impl MatchState {
    /// Players are held still: while a match counts down, and once it is over
    /// (they can look around, but not move or attack).
    pub fn held(&self) -> bool {
        matches!(self.phase, Phase::Countdown | Phase::Ended { .. })
    }

    /// Kills count toward the score only while playing.
    pub fn scoring(&self) -> bool {
        self.phase == Phase::Playing
    }

    /// Advances the clock. `all_ready` is whether every human player is ready
    /// (and there is at least one); it only matters in the lobby. `leader`
    /// wins if the clock runs out: [`MatchState::team_leader`].
    pub fn tick(
        &mut self,
        rules: &MatchRules,
        dt: f32,
        all_ready: bool,
        leader: Option<u8>,
    ) -> Option<Transition> {
        match self.phase {
            Phase::Lobby => all_ready.then(|| {
                self.phase = Phase::Countdown;
                self.time_left = rules.countdown;
                Transition::CountingDown
            }),
            Phase::Countdown => {
                self.time_left -= dt;
                if self.time_left > 0.0 {
                    return None;
                }
                self.phase = Phase::Playing;
                self.time_left = rules.time_limit.unwrap_or(0.0);
                self.new_match();
                Some(Transition::Started)
            }
            Phase::Playing => {
                // Without a clock only the score ends the match.
                let half = rules.time_limit?;
                if self.paused {
                    return None;
                }
                self.time_left -= dt;
                if self.time_left > 0.0 {
                    return None;
                }
                if rules.halves > 1 && self.period == Period::Regulation {
                    self.period = Period::SecondHalf;
                    self.time_left = half;
                    return Some(Transition::Halftime);
                }
                Some(self.finish(rules, leader))
            }
            Phase::Ended { .. } => {
                self.time_left -= dt;
                if self.time_left > 0.0 {
                    return None;
                }
                self.phase = Phase::Countdown;
                self.time_left = rules.countdown;
                self.new_match();
                Some(Transition::CountingDown)
            }
        }
    }

    /// A new match starts level, in its first half.
    fn new_match(&mut self) {
        self.scores = [0; TEAM_COUNT];
        self.period = Period::Regulation;
        self.paused = false;
    }

    /// Stops the match clock or lets it run on. Returns whether that
    /// changed anything. Only a match being played has a clock to stop.
    pub fn pause(&mut self, paused: bool) -> bool {
        let paused = paused && self.phase == Phase::Playing;
        std::mem::replace(&mut self.paused, paused) != paused
    }

    /// Counts a kill of `victim_team` by `killer_team`. Suicides, falls, and
    /// teamkills score nothing. Returns the end of the match if this kill
    /// reached the score limit.
    pub fn on_kill(
        &mut self,
        rules: &MatchRules,
        killer_team: Option<Team>,
        victim_team: Team,
    ) -> Option<Transition> {
        if !self.scoring() {
            return None;
        }
        let killer = killer_team.filter(|t| *t != victim_team && usize::from(*t) < TEAM_COUNT)?;
        self.add_points(rules, killer, 1)
    }

    /// The clock of the current phase.
    pub fn clock(&self, rules: &MatchRules) -> Clock {
        match self.phase {
            Phase::Lobby => Clock::None,
            Phase::Playing if rules.time_limit.is_none() => Clock::None,
            Phase::Playing if self.paused => Clock::Paused(self.time_left),
            _ => Clock::Running(self.time_left),
        }
    }

    /// Adds points (or a kill, or a round won) to `team`'s score. Returns
    /// the end of the match if they reached the score limit.
    pub fn add_points(
        &mut self,
        rules: &MatchRules,
        team: Team,
        points: u32,
    ) -> Option<Transition> {
        if !self.scoring() || points == 0 || usize::from(team) >= TEAM_COUNT {
            return None;
        }
        let score = &mut self.scores[usize::from(team)];
        *score += points;
        if !rules.reached(*score) {
            return None;
        }
        *score = rules.score_limit;
        Some(self.finish(rules, Some(team)))
    }

    /// Returns to the lobby, for when every human has left.
    pub fn reset(&mut self) {
        *self = Self::default();
    }

    /// The team with the higher score, or `None` when level.
    pub fn team_leader(&self) -> Option<Team> {
        match self.scores[0].cmp(&self.scores[1]) {
            std::cmp::Ordering::Greater => Some(0),
            std::cmp::Ordering::Less => Some(1),
            std::cmp::Ordering::Equal => None,
        }
    }

    /// Enough players asked for the next match from the results
    /// ([`enough_ask`]): it counts down at once. Not before the final killcam has played, which the server adds to
    /// the results' own time.
    pub fn skip_results(&mut self, rules: &MatchRules) {
        if matches!(self.phase, Phase::Ended { .. }) && self.time_left <= rules.results {
            self.time_left = 0.0;
        }
    }

    /// Ends the match now with `winner` (as in [`Phase::Ended`]), for modes
    /// whose win the server decides.
    pub fn finish(&mut self, rules: &MatchRules, winner: Option<u8>) -> Transition {
        self.phase = Phase::Ended { winner };
        self.paused = false;
        self.time_left = rules.results;
        Transition::Ended { winner }
    }
}

/// Players on a team: ranked play is always 4 against 4.
pub const TEAM_SIZE: usize = 4;

/// Who is on one team.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct TeamCount {
    pub humans: usize,
    pub bots: usize,
}

impl TeamCount {
    pub fn players(self) -> usize {
        self.humans + self.bots
    }

    /// Whether a human may join: a bot makes way, another human does not.
    pub fn has_room(self) -> bool {
        self.humans < TEAM_SIZE
    }
}

/// The team a new player joins: the smaller one, or `tie` when level. Humans
/// break ties toward team 0 and bots toward team 1, so a server's bots start
/// across from its first human. A team with [`TEAM_SIZE`] humans is full.
pub fn assign_team(teams: [TeamCount; TEAM_COUNT], tie: Team) -> Team {
    let team = match teams[0].players().cmp(&teams[1].players()) {
        std::cmp::Ordering::Less => 0,
        std::cmp::Ordering::Greater => 1,
        std::cmp::Ordering::Equal => tie,
    };
    if teams[usize::from(team)].has_room() {
        team
    } else {
        1 - team
    }
}

/// One change to the bots that brings the teams nearer even.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum BotChange {
    /// A bot joins this team.
    Join(Team),
    /// A bot leaves this team.
    Leave(Team),
}

/// What the bots should do next so that `total` players are in, split evenly;
/// `None` when they are, or no bot can help. Asked again after each change
/// until it says nothing.
pub fn balance_bots(teams: [TeamCount; TEAM_COUNT], total: usize) -> Option<BotChange> {
    let players = teams.map(TeamCount::players);
    let bigger = u8::from(players[1] > players[0]);
    let uneven = players[0].abs_diff(players[1]) > 1;
    if players[0] + players[1] > total || uneven {
        let leaves = [bigger, 1 - bigger]
            .into_iter()
            .take(if uneven { 1 } else { 2 })
            .find(|t| teams[usize::from(*t)].bots > 0);
        if let Some(team) = leaves {
            return Some(BotChange::Leave(team));
        }
    }
    (players[0] + players[1] < total)
        .then(|| BotChange::Join(if players[0] < players[1] { 0 } else { 1 }))
}

/// A place a player can spawn, and the team whose side of the map it is on
/// (`None` for spawns in the middle that either team may use).
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct SpawnPoint {
    pub position: Vec3,
    /// Direction the player faces, in radians (yaw, as in `PlayerInput`).
    pub yaw: f32,
    pub team: Option<Team>,
    /// The part of the map it belongs to, on maps that name them
    /// ([`crate::spawn_area`]).
    pub area: Option<usize>,
}

/// Someone a spawn should keep away from.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Threat {
    pub position: Vec3,
    /// An enemy (true), or a teammate (false), whose presence makes a spawn safer.
    pub enemy: bool,
}

/// How [`choose_spawn`] weighs a spawn point.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct SpawnRules {
    /// Keep enemies outside this distance whenever a safer point exists.
    pub min_enemy_distance: f32,
    /// Keep living players outside this radius to avoid overlapping bodies.
    pub occupied_radius: f32,
    /// Enemies closer than this make a spawn worse, linearly.
    pub enemy_radius: f32,
    /// Penalty for each enemy that can see the spawn.
    pub seen_penalty: f32,
    /// Deaths in the last few seconds within this radius make a spawn worse.
    pub death_radius: f32,
    pub death_penalty: f32,
    /// Bonus for each teammate within `enemy_radius`.
    pub teammate_bonus: f32,
    /// Bonus for a spawn on the player's own side.
    pub side_bonus: f32,
    /// Penalty for a spawn on the enemy's side.
    pub enemy_side_penalty: f32,
}

impl Default for SpawnRules {
    fn default() -> Self {
        Self {
            min_enemy_distance: 8.0,
            occupied_radius: 1.5,
            enemy_radius: 25.0,
            seen_penalty: 60.0,
            death_radius: 8.0,
            death_penalty: 25.0,
            teammate_bonus: 4.0,
            side_bonus: 10.0,
            enemy_side_penalty: 30.0,
        }
    }
}

impl SpawnRules {
    /// The spawn rules for a mode.
    pub fn for_mode(mode: &Mode) -> Self {
        match mode {
            // Domination spawns follow the flags
            // (`domination::DominationState::spawn_threats`): the side of the
            // map only breaks ties, so taking the enemy's home flag flips
            // the spawns.
            Mode::Domination => Self {
                side_bonus: 4.0,
                enemy_side_penalty: 8.0,
                ..Self::default()
            },
            _ => Self::default(),
        }
    }
}

/// Most random score [`choose_spawn`] adds to break ties.
const SPAWN_NOISE: f32 = 2.0;

/// Picks the safest spawn point for a player of `team`. `seen_by_enemies(i)`
/// counts the enemies with a line of sight to spawn `i` (the server raycasts
/// it). `recent_deaths` are where players died in the last few seconds.
/// `seed` breaks ties between equally good spawns, so players don't all
/// stack on one point.
///
/// Clear points always beat watched points, points near enemies, and occupied
/// points (in that order). If every point is dangerous, choose the least bad
/// available tier; team preference never prevents a safe spawn flip.
/// Returns `None` only when there are no spawn points.
pub fn choose_spawn(
    points: &[SpawnPoint],
    team: Team,
    threats: &[Threat],
    recent_deaths: &[Vec3],
    rules: &SpawnRules,
    mut seen_by_enemies: impl FnMut(usize) -> u32,
    seed: u32,
) -> Option<usize> {
    // Safety tiers beat soft bonuses: clear, watched, enemy nearby, occupied.
    let mut best: Option<(usize, u8, f32)> = None;
    for (i, point) in points.iter().enumerate() {
        let mut score = 0.0;
        let mut danger = 0;
        score += match point.team {
            Some(t) if t == team => rules.side_bonus,
            Some(_) => -rules.enemy_side_penalty,
            None => 0.0,
        };
        for threat in threats {
            let distance = threat.position.distance(point.position);
            if distance < rules.occupied_radius {
                danger = 3;
            } else if threat.enemy && distance < rules.min_enemy_distance {
                danger = danger.max(2);
            }
            if distance >= rules.enemy_radius {
                continue;
            }
            if threat.enemy {
                // Up to the full radius' worth of penalty for an enemy on top of it.
                score -= rules.enemy_radius - distance;
            } else {
                score += rules.teammate_bonus;
            }
        }
        for death in recent_deaths {
            if death.distance(point.position) < rules.death_radius {
                score -= rules.death_penalty;
            }
        }
        // Every candidate needs a visibility tier before comparing soft scores.
        let seen = seen_by_enemies(i);
        if seen > 0 {
            danger = danger.max(1);
        }
        score -= rules.seen_penalty * seen as f32;
        score += rng::unit(seed, i as u32) * SPAWN_NOISE;
        if best.is_none_or(|(_, d, b)| danger < d || (danger == d && score > b)) {
            best = Some((i, danger, score));
        }
    }
    best.map(|(i, _, _)| i)
}

/// The spawn points for the start of a match: the team's own side, spread out
/// so teammates don't spawn inside each other. `slot` is the player's place in
/// their team.
pub fn start_spawn(points: &[SpawnPoint], team: Team, slot: usize) -> Option<usize> {
    let own: Vec<usize> = (0..points.len())
        .filter(|i| points[*i].team == Some(team))
        .collect();
    if own.is_empty() {
        return (!points.is_empty()).then(|| slot % points.len());
    }
    Some(own[slot % own.len()])
}

/// A player name as the server keeps it: printable, trimmed, at most
/// [`MAX_NAME_CHARS`] characters, and never empty.
pub fn clean_name(name: &str, fallback: &str) -> String {
    let cleaned: String = name
        .chars()
        .filter(|c| !c.is_control())
        .take(MAX_NAME_CHARS)
        .collect::<String>()
        .trim()
        .to_owned();
    if cleaned.is_empty() {
        fallback.to_owned()
    } else {
        cleaned
    }
}

pub const MAX_NAME_CHARS: usize = 16;

#[cfg(test)]
mod tests {
    use super::*;

    fn rules() -> MatchRules {
        MatchRules {
            score_limit: 3,
            time_limit: Some(10.0),
            halves: 1,
            countdown: 2.0,
            results: 4.0,
            friendly_fire: false,
        }
    }

    fn run(state: &mut MatchState, seconds: f32, all_ready: bool) -> Vec<Transition> {
        let mut out = Vec::new();
        for _ in 0..(seconds * 10.0).round() as u32 {
            let leader = state.team_leader();
            out.extend(state.tick(&rules(), 0.1, all_ready, leader));
        }
        out
    }

    #[test]
    fn the_lobby_waits_for_everyone_to_be_ready() {
        let mut state = MatchState::default();
        assert!(run(&mut state, 30.0, false).is_empty());
        assert_eq!(state.phase, Phase::Lobby);
        state.tick(&rules(), 0.1, true, None);
        assert_eq!(state.phase, Phase::Countdown);
        assert_eq!(run(&mut state, 2.05, false), vec![Transition::Started]);
        assert_eq!(state.phase, Phase::Playing);
    }

    #[test]
    fn kills_only_count_while_playing() {
        let mut state = MatchState::default();
        assert_eq!(state.on_kill(&rules(), Some(0), 1), None);
        assert_eq!(state.scores, [0, 0]);
        state.phase = Phase::Playing;
        state.time_left = 10.0;
        state.on_kill(&rules(), Some(0), 1);
        // Teamkills, suicides, and falls score nothing.
        state.on_kill(&rules(), Some(1), 1);
        state.on_kill(&rules(), None, 1);
        assert_eq!(state.scores, [1, 0]);
    }

    #[test]
    fn the_score_limit_ends_the_match() {
        let mut state = MatchState {
            phase: Phase::Playing,
            time_left: 10.0,
            scores: [0, 2],
            ..MatchState::default()
        };
        assert_eq!(
            state.on_kill(&rules(), Some(1), 0),
            Some(Transition::Ended { winner: Some(1) })
        );
        assert_eq!(state.phase, Phase::Ended { winner: Some(1) });
        // No more scoring on the results screen.
        state.on_kill(&rules(), Some(0), 1);
        assert_eq!(state.scores, [0, 3]);
    }

    #[test]
    fn the_clock_ends_the_match_and_the_next_one_counts_down() {
        let mut state = MatchState {
            phase: Phase::Playing,
            time_left: 1.0,
            scores: [4, 4],
            ..MatchState::default()
        };
        assert_eq!(
            run(&mut state, 1.05, false),
            vec![Transition::Ended { winner: None }]
        );
        assert_eq!(run(&mut state, 4.05, false), vec![Transition::CountingDown]);
        assert_eq!(state.phase, Phase::Countdown);
        // The next match counts down from 0 to 0.
        assert_eq!(state.scores, [0, 0]);
        assert_eq!(run(&mut state, 2.05, false), vec![Transition::Started]);
    }

    #[test]
    fn asking_skips_the_results_but_not_the_killcam() {
        let mut state = MatchState::default();
        state.skip_results(&rules());
        assert_eq!(state.phase, Phase::Lobby);
        state.phase = Phase::Playing;
        state.time_left = 9.0;
        state.skip_results(&rules());
        assert_eq!(state.time_left, 9.0, "a match being played has no results");
        state.finish(&rules(), Some(0));
        // The final killcam still plays.
        state.time_left += 3.0;
        state.skip_results(&rules());
        assert_eq!(state.time_left, rules().results + 3.0);
        assert!(run(&mut state, 3.1, false).is_empty());
        state.skip_results(&rules());
        assert_eq!(run(&mut state, 0.05, false), vec![Transition::CountingDown]);
    }

    #[test]
    fn more_than_half_the_humans_ask_for_the_next_match() {
        assert!(!enough_ask(0, 0), "an empty server never skips");
        assert!(enough_ask(1, 1));
        assert!(!enough_ask(1, 2) && enough_ask(2, 2));
        assert!(enough_ask(2, 3));
        assert!(!enough_ask(4, 8) && enough_ask(5, 8));
        // One of the three who had not asked leaves: the two left are enough.
        assert!(!enough_ask(2, 4) && enough_ask(2, 3));
    }

    #[test]
    fn the_server_can_end_a_match_for_a_player() {
        let mut state = MatchState {
            phase: Phase::Playing,
            time_left: 10.0,
            scores: [0, 0],
            ..MatchState::default()
        };
        assert_eq!(
            state.finish(&rules(), Some(42)),
            Transition::Ended { winner: Some(42) }
        );
        assert_eq!(state.phase, Phase::Ended { winner: Some(42) });
        assert_eq!(state.time_left, rules().results);
        // When the clock runs out, the leader the server names wins.
        let mut state = MatchState {
            phase: Phase::Playing,
            time_left: 0.05,
            scores: [0, 0],
            ..MatchState::default()
        };
        assert_eq!(
            state.tick(&rules(), 0.1, false, Some(7)),
            Some(Transition::Ended { winner: Some(7) })
        );
    }

    #[test]
    fn a_paused_clock_stands_still_and_then_runs_on() {
        let mut state = MatchState {
            phase: Phase::Playing,
            time_left: 0.05,
            scores: [1, 2],
            ..MatchState::default()
        };
        assert!(state.pause(true));
        assert!(!state.pause(true), "already paused");
        assert!(run(&mut state, 30.0, false).is_empty());
        assert_eq!(state.clock(&rules()), Clock::Paused(0.05));
        // Points still score, and the limit still ends it.
        assert_eq!(state.add_points(&rules(), 0, 1), None);
        assert!(state.pause(false));
        assert_eq!(state.clock(&rules()), Clock::Running(0.05));
        // Level at 2 to 2 as the clock runs out: a draw.
        assert_eq!(
            run(&mut state, 0.1, false),
            vec![Transition::Ended { winner: None }]
        );
        // Nothing to pause on the results, or in the lobby.
        assert!(!state.pause(true));
        assert!(!MatchState::default().pause(true));
    }

    #[test]
    fn two_halves_run_their_own_clocks_and_keep_the_score() {
        let rules = MatchRules {
            score_limit: 0,
            halves: 2,
            ..rules()
        };
        let mut state = MatchState {
            phase: Phase::Playing,
            time_left: 10.0,
            ..MatchState::default()
        };
        let run = |state: &mut MatchState, seconds: f32| {
            let mut out = Vec::new();
            for _ in 0..(seconds * 10.0).round() as u32 {
                let leader = state.team_leader();
                out.extend(state.tick(&rules, 0.1, false, leader));
            }
            out
        };
        // No score limit: any score plays on.
        assert_eq!(state.add_points(&rules, 1, 400), None);
        assert_eq!(state.scores, [0, 400]);
        assert_eq!(run(&mut state, 10.05), vec![Transition::Halftime]);
        assert_eq!(state.period, Period::SecondHalf);
        assert_eq!(state.scores, [0, 400]);
        assert!(state.time_left > 9.8);
        assert_eq!(
            run(&mut state, 10.05),
            vec![Transition::Ended { winner: Some(1) }]
        );
        // The half shows on the results, and the next match starts afresh.
        assert_eq!(state.period, Period::SecondHalf);
        assert_eq!(run(&mut state, 4.05), vec![Transition::CountingDown]);
        assert_eq!(state.period, Period::Regulation);
        assert_eq!(state.scores, [0, 0]);
    }

    #[test]
    fn the_modes_are_played_by_the_leagues_numbers() {
        let hardpoint = MatchRules::for_mode(Mode::Hardpoint);
        assert_eq!(hardpoint.score_limit, 250);
        assert_eq!(hardpoint.time_limit, Some(300.0));
        assert_eq!(hardpoint.halves, 1);
        assert_eq!(Mode::Hardpoint.respawn_seconds(), 2.5);
        let snd = MatchRules::for_mode(Mode::SearchAndDestroy);
        assert_eq!((snd.score_limit, snd.time_limit), (6, None));
        let dom = MatchRules::for_mode(Mode::Domination);
        assert_eq!((dom.score_limit, dom.halves), (0, 2));
        assert_eq!(dom.time_limit, Some(360.0));
        assert_eq!(Mode::Domination.respawn_seconds(), 5.0);
        for mode in [Mode::Hardpoint, Mode::SearchAndDestroy, Mode::Domination] {
            assert!(MatchRules::for_mode(mode).friendly_fire, "{mode:?}");
            assert!(!mode.kills_score(), "{mode:?}");
        }
    }

    #[test]
    fn objective_points_score_and_end_the_match() {
        let mut state = MatchState::default();
        assert_eq!(state.add_points(&rules(), 0, 2), None);
        assert_eq!(state.scores, [0, 0]);
        state.phase = Phase::Playing;
        assert_eq!(state.add_points(&rules(), 1, 2), None);
        assert_eq!(
            state.add_points(&rules(), 1, 5),
            Some(Transition::Ended { winner: Some(1) })
        );
        // Capped at the limit.
        assert_eq!(state.scores, [0, 3]);
    }

    #[test]
    fn modes_parse_from_their_keys() {
        assert_eq!(Mode::parse(""), Some(Mode::TeamDeathmatch));
        assert_eq!(Mode::parse("tdm"), Some(Mode::TeamDeathmatch));
        for cut in ["gungame", "ctf", "ffa"] {
            assert_eq!(Mode::parse(cut), None, "{cut}");
        }
        assert_eq!(Mode::parse("domination"), Some(Mode::Domination));
        assert_eq!(Mode::parse("DOM"), Some(Mode::Domination));
        assert_eq!(Mode::Domination.key(), "dom");
        assert_eq!(Mode::Domination.label(), "Domination");
        assert!(!Mode::Domination.kills_score());
        assert_eq!(Mode::parse("hardpoint"), Some(Mode::Hardpoint));
        assert_eq!(Mode::parse("HP"), Some(Mode::Hardpoint));
        assert_eq!(Mode::Hardpoint.key(), "hardpoint");
        assert_eq!(Mode::Hardpoint.label(), "Hardpoint");
        assert!(Mode::TeamDeathmatch.kills_score());
        assert!(!Mode::Hardpoint.kills_score());
    }

    #[test]
    fn without_a_time_limit_only_points_end_the_match() {
        let rules = MatchRules {
            time_limit: None,
            ..rules()
        };
        let mut state = MatchState {
            phase: Phase::Playing,
            time_left: 0.0,
            scores: [0, 0],
            ..MatchState::default()
        };
        assert_eq!(state.clock(&rules), Clock::None);
        for _ in 0..1000 {
            assert_eq!(state.tick(&rules, 0.1, false, Some(0)), None);
        }
        state.add_points(&rules, 1, 2);
        assert_eq!(
            state.add_points(&rules, 1, 1),
            Some(Transition::Ended { winner: Some(1) })
        );
        assert_eq!(state.clock(&rules), Clock::Running(4.0));
    }

    #[test]
    fn search_and_destroy_has_a_key_and_a_name() {
        for mode in [Mode::TeamDeathmatch, Mode::SearchAndDestroy] {
            assert_eq!(Mode::parse(mode.key()), Some(mode));
        }
        assert_eq!(Mode::parse("SND"), Some(Mode::SearchAndDestroy));
        assert_eq!(Mode::parse("demolition"), None);
        assert_eq!(Mode::SearchAndDestroy.label(), "Search and Destroy");
    }

    #[test]
    fn new_players_balance_the_teams() {
        let bots = |a, b| [a, b].map(|bots| TeamCount { humans: 0, bots });
        assert_eq!(assign_team(bots(0, 0), 0), 0);
        assert_eq!(assign_team(bots(0, 0), 1), 1);
        assert_eq!(assign_team(bots(1, 0), 0), 1);
        assert_eq!(assign_team(bots(3, 4), 1), 0);
        // Four humans fill a team, whatever the tie says.
        let full = [
            TeamCount { humans: 4, bots: 0 },
            TeamCount { humans: 0, bots: 4 },
        ];
        assert_eq!(assign_team(full, 0), 1);
    }

    /// Lets the bots settle and returns the teams.
    fn settle(mut teams: [TeamCount; TEAM_COUNT], total: usize) -> [TeamCount; TEAM_COUNT] {
        for _ in 0..32 {
            match balance_bots(teams, total) {
                Some(BotChange::Join(t)) => teams[usize::from(t)].bots += 1,
                Some(BotChange::Leave(t)) => teams[usize::from(t)].bots -= 1,
                None => return teams,
            }
        }
        panic!("the bots never settle: {teams:?}");
    }

    /// However many humans join and wherever they switch to, bots make it
    /// four against four.
    #[test]
    fn bots_always_make_it_four_against_four() {
        for a in 0..=TEAM_SIZE {
            for b in 0..=TEAM_SIZE {
                for bots in 0..=8usize {
                    let teams = [
                        TeamCount { humans: a, bots },
                        TeamCount { humans: b, bots: 0 },
                    ];
                    let after = settle(teams, 2 * TEAM_SIZE);
                    assert_eq!(after.map(TeamCount::players), [4, 4], "{teams:?}");
                    assert_eq!(after.map(|t| t.humans), [a, b]);
                }
            }
        }
        // Humans fill a server one by one, and none is left over.
        let mut teams = [TeamCount::default(); TEAM_COUNT];
        for _ in 0..2 * TEAM_SIZE {
            teams[usize::from(assign_team(teams, 0))].humans += 1;
            teams = settle(teams, 2 * TEAM_SIZE);
            assert_eq!(teams.map(TeamCount::players), [4, 4]);
        }
        // A smaller game for tests: two bots and a human.
        let small = settle([TeamCount { humans: 1, bots: 0 }, TeamCount::default()], 3);
        assert_eq!(small.map(TeamCount::players), [1, 2]);
    }

    fn point(x: f32, team: Option<Team>) -> SpawnPoint {
        SpawnPoint {
            position: Vec3::new(x, 0.0, 0.0),
            yaw: 0.0,
            team,
            area: None,
        }
    }

    #[test]
    fn spawns_avoid_enemies_and_their_sightlines() {
        let points = [point(0.0, None), point(50.0, None), point(100.0, None)];
        let threats = [Threat {
            position: Vec3::new(5.0, 0.0, 0.0),
            enemy: true,
        }];
        let rules = SpawnRules::default();
        let pick = |seen: &dyn Fn(usize) -> u32| {
            choose_spawn(&points, 0, &threats, &[], &rules, seen, 1).unwrap()
        };
        // Far from the enemy, and the far one is seen: the middle one wins.
        assert_eq!(pick(&|i| u32::from(i == 2)), 1);
        // Nobody sees anything: either far spawn, never the one next to the enemy.
        assert_ne!(pick(&|_| 0), 0);
    }

    #[test]
    fn spawns_prefer_the_own_side_and_avoid_recent_deaths() {
        let points = [
            point(0.0, Some(0)),
            point(60.0, None),
            point(120.0, Some(1)),
        ];
        let rules = SpawnRules::default();
        let choose = |team, deaths: &[Vec3]| {
            choose_spawn(&points, team, &[], deaths, &rules, |_| 0, 7).unwrap()
        };
        assert_eq!(choose(0, &[]), 0);
        assert_eq!(choose(1, &[]), 2);
        assert_eq!(choose(0, &[Vec3::ZERO, Vec3::ZERO]), 1);
    }

    #[test]
    fn safety_beats_team_bias_and_teammate_bonuses() {
        let points = [point(0.0, Some(0)), point(60.0, Some(1))];
        let friends = vec![
            Threat {
                position: Vec3::X * 10.0,
                enemy: false
            };
            20
        ];
        for seed in 0..100 {
            assert_eq!(
                choose_spawn(
                    &points,
                    0,
                    &friends,
                    &[],
                    &SpawnRules::default(),
                    |i| u32::from(i == 0),
                    seed
                ),
                Some(1)
            );
        }
    }

    #[test]
    fn enemies_force_a_flip_even_when_the_home_spawn_is_hidden() {
        let points = [point(0.0, Some(0)), point(60.0, Some(1))];
        let enemies = [Threat {
            position: Vec3::X * 4.0,
            enemy: true,
        }];
        assert_eq!(
            choose_spawn(&points, 0, &enemies, &[], &SpawnRules::default(), |_| 0, 1),
            Some(1)
        );
    }

    #[test]
    fn occupied_spawns_lose_even_when_the_other_point_is_watched() {
        let points = [point(0.0, Some(0)), point(60.0, Some(1))];
        for enemy in [false, true] {
            let players = [Threat {
                position: Vec3::ZERO,
                enemy,
            }];
            assert_eq!(
                choose_spawn(&points, 0, &players, &[], &SpawnRules::default(), |_| 1, 1),
                Some(1)
            );
        }
    }

    #[test]
    fn dangerous_maps_still_return_a_spawn_and_empty_maps_return_none() {
        let points = [point(0.0, None), point(60.0, None)];
        let choose = |points: &[SpawnPoint]| {
            choose_spawn(points, 0, &[], &[], &SpawnRules::default(), |_| 1, 1)
        };
        assert!(choose(&points).is_some());
        assert_eq!(choose(&[]), None);
    }

    #[test]
    fn start_spawns_spread_a_team_over_its_side() {
        let points = [
            point(0.0, Some(0)),
            point(1.0, Some(1)),
            point(2.0, Some(0)),
        ];
        assert_eq!(start_spawn(&points, 0, 0), Some(0));
        assert_eq!(start_spawn(&points, 0, 1), Some(2));
        assert_eq!(start_spawn(&points, 0, 2), Some(0));
        assert_eq!(start_spawn(&points, 1, 5), Some(1));
        assert_eq!(start_spawn(&[], 1, 5), None);
    }

    #[test]
    fn names_are_cleaned() {
        assert_eq!(clean_name("  Ace\n ", "Player 1"), "Ace");
        assert_eq!(clean_name("\t", "Player 1"), "Player 1");
        assert_eq!(
            clean_name("abcdefghijklmnopqrstuvwxyz", "x")
                .chars()
                .count(),
            16
        );
    }
}
