//! Dedicated server: the authority for every player.
//!
//! Each physics tick (`TICK_RATE`) it reads client packets, applies each player's
//! queued inputs to that player's body (the same `body::tick` the client
//! predicts with), resolves the shots those inputs fired, then sends every
//! client a snapshot: their own state at full precision plus everyone else,
//! delta-compressed against the snapshot that client last acknowledged.
//!
//! Shots are checked with lag compensation (`shooter_sim::net::lag`): against
//! every other player's hitboxes as the shooter saw them, rebuilt from the
//! snapshots already sent, and against the map's walls in the present. The
//! server applies the damage, keeps score, and tells the players involved
//! through reliable [`GameEvent`]s.
//!
//! It runs the match (`shooter_sim::tdm`): it puts each player on a team,
//! keeps the match clock and the team scores, picks spawn points away from
//! enemies, spawns players with the loadout they chose, and sends the roster,
//! the match state, and the scoreboard as game events.
//! In Hardpoint (`shooter_sim::hardpoint`) kills do not score; instead it
//! rotates the live zone through the map's `Hardpoints`, scores the team that
//! holds it, pays objective awards, and tells everyone which zone is live and
//! who has it.
//! In Domination (`shooter_sim::domination`) kills do not score either: it
//! runs the captures on the map's `DominationFlags` (A, B, C), scores each
//! team a point per owned flag every few seconds, pays objective awards,
//! spawns players near their team's flags, and swaps sides at halftime.
//!
//! Or it runs Search and Destroy (`shooter_sim::snd`, `--mode snd`): the
//! match is played in rounds with one life each. Every round starts with
//! everyone back at their side of the map (attackers on side 0, defenders on
//! side 1) and a freeze, when inputs are held still; the dead stay dead until
//! the next round, and joiners wait for it too. The attackers carry the
//! charge (`shooter_sim::snd::Charge`) to one of the map's `ChargeSites`: the
//! server hands it to a random attacker each round, drops it where its
//! carrier dies, holds still whoever is planting or defusing, turns the round
//! clock into the fuse once it is planted, and ends the round when it goes
//! off or is defused.
//!
//! With a bot skill set, its bots play the match (`super::bots`): they walk
//! a navigation mesh baked from the map, look for enemies, and aim and shoot
//! through the same inputs players send. Without one, bots are scripted
//! targets for tests.
//!
//! It also answers queries on its query port (the game port plus one), so a
//! game joining by address can learn its map and version first
//! (`super::query`).
//!
//! Started by `scripts/net/bootstrap.gd` with `-- --server`, or automatically
//! in a dedicated server export.

use std::collections::{HashMap, VecDeque};
use std::f32::consts::PI;

use godot::classes::{
    ENetConnection, ENetPacketPeer, Engine, INode3D, Node3D, PackedScene,
    PhysicsDirectSpaceState3D, PhysicsRayQueryParameters3D,
};
use godot::global::Error;
use godot::prelude::*;
use shooter_sim::bot::Skill;
use shooter_sim::chat::{self, ChatLimiter};
use shooter_sim::chatter::{self, Chatter, Line};
use shooter_sim::class::{self, Class};
use shooter_sim::domination::{self, BotGoal, DominationRules, DominationState, FlagPoint};
use shooter_sim::equipment::{self, SmokeCloud};
use shooter_sim::hardpoint::{
    self, HardpointRules, HardpointState, HillGoal, HillTime, Holder, Zone,
};
use shooter_sim::hitbox::clock::{BodyClock, BodyState};
use shooter_sim::killcam::{self, KillRecord};
use shooter_sim::melee;
use shooter_sim::net::bandwidth::Probe;
use shooter_sim::net::input_queue::{InputQueue, StallMeter};
use shooter_sim::net::integrity::{self, Flag, PacketLimit, Verdict, Watch};
use shooter_sim::net::lag::{self, LagHistory, Link, Pellet, Target, TargetHit};
use shooter_sim::net::protocol::{
    self, Baseline, BlipView, ChargeStatus, ChargeView, ClientMessage, DominationView,
    FlagPointStatus, FlagPointView, GameEvent, MAX_CHARGE_SITES, MAX_DOMINATION_FLAGS,
    MAX_EVENTS_PER_MESSAGE, MAX_HARDPOINT_ZONES, MatchClock, OwnState, PROTOCOL_VERSION,
    PlayerView, Predicted, ScavengerEvent, ScoreRow, ServerMessage, Snapshot, UseView, ZoneView,
};
use shooter_sim::net::query::{ServerInfo, query_port_for};
use shooter_sim::net::snapshot_history::SnapshotHistory;
use shooter_sim::net::subtick;
use shooter_sim::net::{CHANNEL_COUNT, DEFAULT_PORT, MAX_PLAYERS, TICK_DT, TICK_RATE, Tick};
use shooter_sim::perk::{Perk, Perks};
use shooter_sim::player::{self, PlayerEvent, PlayerInput, PlayerParams, PlayerState};
use shooter_sim::radar::Radar;
use shooter_sim::scavenger;
use shooter_sim::score::{Award, Kill, ScoreRules, ScoreState, ScoreTotals, Scored};
use shooter_sim::snd::bots::{self as snd_bots, AttackRole};
use shooter_sim::snd::{
    Charge, ChargeContext, ChargeEvent, ChargePlayer, ChargeState, Headcount, RoundEnd, RoundPhase,
    RoundRecord, RoundState, RoundTransition, Site, SndRules, UseKind,
};
use shooter_sim::spawn_area;
use shooter_sim::tdm::{
    self, BotChange, MatchRules, MatchState, Mode, Period, Phase, SpawnPoint, SpawnRules, Team,
    TeamCount, Threat, Transition,
};
use shooter_sim::weapon::{self, CombatEvent, CombatState, WeaponId};
use shooter_sim::{Vec2, Vec3, rng};

use super::bots::{
    BotBrain, BotGrenade, BotNavigation, BotObjective, BotPlayer, BotWorld, FragOut, ObjectiveKind,
    RadarDot, THROW_CHECKS_PER_TICK, bake_area,
};
use super::match_log::{MatchLog, RoundLog};
use super::query::QueryResponder;
use super::snd_plan::{Intel, SndPlan};
use super::transport::{self, NetEvent};
use crate::body::{self, BodyParts};
use crate::convert::{to_godot, to_sim};
use crate::grenades::{self, GrenadeSim, LiveGrenade};
use crate::penetration;
use crate::pickup::{INTERACT_LAYER, WeaponPickup};
use crate::profile;
use crate::target::WORLD_LAYER;

/// Map nodes that only make sense on a client, or only offline: the local
/// player and its UI, practice targets, and the sentry turret (it would damage
/// players without the server knowing). Weapon racks stay: they are solid, and
/// players take weapons from them through their input.
const CLIENT_ONLY_NODES: [&str; 5] = ["Player", "HUD", "PauseMenu", "Targets", "Sentry"];

/// Seconds a new connection has to say hello.
const HELLO_TIMEOUT_TICKS: Tick = 5 * TICK_RATE;
/// A little more than the client's weapon rack reach (`FpsPlayer::interact_distance`).
const PICKUP_REACH: f32 = 3.0;
/// Bots get ids from here up, so they never collide with client ids.
const FIRST_BOT_ID: u8 = 200;
/// Seconds a death keeps nearby spawn points unattractive.
const RECENT_DEATH_SECONDS: u32 = 5;
/// Ticks between scoreboard updates when nothing scored.
const SCOREBOARD_INTERVAL: Tick = TICK_RATE;
/// Heights over a spawn's floor (chest and head) that count as watched when
/// an enemy can see either.
const SPAWN_CHECK_HEIGHTS: [f32; 2] = [1.0, 1.6];
/// Farthest below a carrier's feet a dropped charge looks for the floor.
const CHARGE_DROP_FALL: f32 = 12.0;
/// In Hardpoint, the live zone counts as this many enemies standing at its
/// centre when choosing a spawn, so nobody spawns on the hill.
const ZONE_SPAWN_THREATS: usize = 2;
/// Metres outside a Domination flag's circle from which a bot stops
/// hunting toward it and holds a spot inside.
const DOM_HOLD_REACH: f32 = 8.0;
/// Bots this close to a teammate who is killed go for the killer, in metres.
const TRADE_RANGE: f32 = 18.0;
/// Metres outside the hill from which a bot runs straight in, shooting as it
/// goes; farther off it stops to fight what it meets.
const HILL_RUSH: f32 = 14.0;
/// How far from its overlook a bot chases an enemy it lost sight of, in metres.
const OVERLOOK_LEASH: f32 = 6.0;
/// Seconds a Hardpoint bot holds one spot in the zone.
const ZONE_SPOT_SECONDS: u32 = 4;
/// And while both teams are in it: it sweeps the zone for them instead.
const CONTESTED_SPOT_SECONDS: u32 = 2;
/// How far out from a charge being planted or defused a bot pops its smoke,
/// toward the other side, in metres.
const COVER_SMOKE_OUT: f32 = 5.0;
/// How far beyond a hill's or a flag's edge a bot's smoke goes, in metres:
/// the cloud screens it and leaves most of its ground clear.
const SCREEN_OUT: f32 = 5.0;
/// Chance a Hard bot fakes a plant, and a defuse, before the real one when
/// an enemy is about. The fake defuse is the classic bait; a fake plant
/// costs the attackers time at the site, and on the bench halved their
/// plants at one in two.
const FAKE_PLANT: f32 = 0.2;
const FAKE_DEFUSE: f32 = 0.5;
/// Enemies this far past an objective's edge (a flag's circle, a zone's
/// box) are worth a grenade, in metres (Black Ops 2: 384 units).
const OBJECTIVE_GRENADE_REACH: f32 = 9.75;
/// Height above a player's feet that an explosion is checked against.
const EXPLOSION_TARGET_HEIGHT: f32 = 1.0;
/// How far short of a player a wall or prop must be to absorb an explosion.
/// Keeps the exploding prop's own surface from blocking the blast.
const BLAST_CLEARANCE: f32 = 0.15;
/// Search and Destroy's charge going off: Call of Duty 4's `radiusDamage`
/// of 512 units (about 13 m), 200 damage at its heart falling to 20 at the
/// edge, credited to the planter.
const CHARGE_BLAST_RADIUS: f32 = 13.0;
const CHARGE_BLAST_DAMAGE: f32 = 200.0;
const CHARGE_BLAST_EDGE_DAMAGE: f32 = 20.0;

#[derive(GodotClass)]
#[class(init, base = Node3D)]
pub struct NetServer {
    base: Base<Node3D>,

    /// UDP port to listen on.
    #[export]
    #[init(val = i32::from(DEFAULT_PORT))]
    port: i32,
    /// Scripted players to spawn, for testing with one client.
    #[export]
    bots: i32,
    /// Send a snapshot every this many ticks (2 = 60 Hz at the 120 Hz tick).
    #[export(range = (1.0, 8.0))]
    #[init(val = 2)]
    snapshot_interval: i32,
    /// The map to load. Client-only nodes (see `CLIENT_ONLY_NODES`) are removed.
    #[export]
    map_scene: Option<Gd<PackedScene>>,
    /// Seconds a dead player waits before respawning. 0 uses the mode's own.
    #[export]
    respawn_delay: f32,
    /// Private local-match control file; empty on public dedicated servers.
    #[export]
    pause_file: GString,
    /// File the per-system CPU profile is written to every few seconds
    /// (`SHOOTER_CPU_PROFILE`, for `tests/cpu_bench.gd`); empty when off.
    profile_out: GString,
    /// Whether scripted bots' bursts can hurt players. Off by default, so a
    /// test client is not shot at random. Bots with a skill always can.
    #[export]
    bots_deal_damage: bool,
    /// "easy", "normal", or "hard" for bots that play the match; empty for
    /// scripted bots that strafe and fire bursts (tests).
    #[export]
    bot_skill: GString,
    /// Mixed into every bot's random seed, so bot matches can be run again
    /// differently (the bot bench). 0 keeps the usual seeds.
    #[export]
    bot_seed: i32,
    /// Name a game joining this server shows.
    #[export]
    #[init(val = GString::from("Shooter server"))]
    server_name: GString,
    /// Map name queries answer with; a joining game loads this map.
    #[export]
    #[init(val = GString::from("Arena"))]
    map_name: GString,
    /// UDP port that answers queries; 0 means `port + 1`, and -1 turns
    /// queries off.
    #[export]
    query_port: i32,
    /// Points a team needs to win. 0 uses the mode's usual limit.
    #[export]
    score_limit: i32,
    /// Minutes of play (in each half) before the team ahead wins. 0 uses the
    /// mode's usual time.
    #[export]
    time_limit_minutes: f32,
    /// Start matches without waiting for players to ready up (tests, and
    /// servers that should just run).
    #[export]
    auto_start: bool,
    /// The game: "hardpoint", "snd" (Search and Destroy), "dom"
    /// (Domination), or "tdm" (Team Deathmatch, for tests).
    #[export]
    #[init(val = GString::from("tdm"))]
    mode: GString,
    /// Search and Destroy: rounds a team needs to win the match.
    #[export]
    #[init(val = 6)]
    rounds_to_win: i32,
    /// Search and Destroy: seconds of play in a round (tests shorten it).
    #[export]
    #[init(val = 90.0)]
    round_seconds: f32,
    /// Search and Destroy: seconds from the plant until the charge goes off
    /// (tests shorten it).
    #[export]
    #[init(val = 45.0)]
    fuse_seconds: f32,
    /// Bandwidth bench: above 0, every bot's snapshots and inputs are
    /// encoded as if it were a client this many milliseconds of round trip
    /// away, and counted (`bandwidth_report`).
    #[export]
    bandwidth_probe_rtt_ms: f32,

    host: Option<Gd<ENetConnection>>,
    clients: Vec<ClientSlot>,
    avatars: Vec<Avatar>,
    tick: Tick,
    history: SnapshotHistory,
    /// The bandwidth bench, when `bandwidth_probe_rtt_ms` is set.
    probe: Option<Probe>,
    /// Every snapshot's players for the last second, for lag compensation.
    lag: LagHistory,
    /// Ticks this server lost to its own stalls, owed to every client.
    stalls: StallMeter,
    /// People who have joined since the server started.
    joined: u32,
    params: PlayerParams,
    score_rules: ScoreRules,
    net_events: Vec<NetEvent>,
    /// The map's player start, the fallback for maps without spawn points.
    spawn: Vector3,
    responder: Option<QueryResponder>,
    rules: MatchRules,
    /// The game, parsed from `mode` when the server starts.
    game: Mode,
    match_state: MatchState,
    snd_rules: SndRules,
    /// The current round, while a Search and Destroy match is on.
    round: Option<RoundState>,
    /// Search and Destroy: the map's charge sites and their names (A, B).
    charge_sites: Vec<Site>,
    charge_site_names: Vec<String>,
    /// The round's charge, while a round is on.
    charge: Option<Charge>,
    /// The server tick the plant or defuse under way started.
    charge_use_started: Tick,
    /// The site the attacking bots go for this round (an index into
    /// `charge_sites`).
    charge_target: usize,
    /// The site the attacking bots were first sent to this round, and
    /// whether they switched since (the bot bench's log).
    charge_first_target: usize,
    charge_switched: bool,
    /// Round results and zone arrivals, for the bot bench.
    match_log: MatchLog,
    /// The Search and Destroy bots' plan for the round.
    snd_plan: SndPlan,
    /// Who planted the charge this round (the explosion's kills are theirs).
    charge_planter: Option<u8>,
    /// The round's kills and last ones standing, for its medals.
    round_record: RoundRecord,
    /// Players whose inputs hold interact whatever they send (tests).
    forced_interact: Vec<u8>,
    /// Players whose inputs hold the trigger whatever they send (tests).
    forced_fire: Vec<u8>,
    /// Players who lie prone whatever they send ([`Self::debug_prone`]).
    forced_prone: Vec<u8>,
    spawn_points: Vec<SpawnPoint>,
    spawn_rules: SpawnRules,
    /// Which part of the map each team respawns in (Hardpoint, Domination).
    spawn_areas: spawn_area::Director,
    /// Where players died recently, and when.
    recent_deaths: VecDeque<(Tick, Vec3)>,
    /// Scavenger's packs on the ground (`shooter_sim::scavenger`).
    scavenger: scavenger::Packs,
    /// Who shows on whose minimap (`shooter_sim::radar`).
    radar: Radar,
    /// The map's lanes for bots to follow (`BotLanes`), from one side to the other.
    bot_lanes: Vec<Vec<Vector3>>,
    /// Tick of the next scoreboard update.
    next_scoreboard: Tick,
    /// The navigation mesh bots walk, when they play.
    navigation: Option<BotNavigation>,
    navigation_pending: bool,
    /// Whether the bots' standing spots wait for the mesh to join the map.
    spots_pending: bool,
    /// Hardpoint: the map's zones in rotation order, the live one, and who
    /// holds it.
    zones: Vec<Zone>,
    hardpoint_rules: HardpointRules,
    hardpoint: HardpointState,
    /// Domination: the map's flags (A, B, C), and who owns each.
    dom_points: Vec<FlagPoint>,
    dom_rules: DominationRules,
    dom: DominationState,
    /// Places inside each Hardpoint zone, and each charge site, that bots can
    /// walk to and stand on (`find_standing_spots`).
    zone_spots: Vec<Vec<Vec3>>,
    site_spots: Vec<Vec<Vec3>>,
    /// Raised places that look onto each Hardpoint zone, or each Domination
    /// flag (`find_overlooks`).
    overlooks: Vec<Vec<Vec3>>,
    /// The attackers' posts round the planted charge, and who holds each
    /// (`post_guards`).
    guard_posts: Vec<(u8, Vec3)>,
    /// Every live grenade.
    grenades: GrenadeSim,
    /// Smoke clouds still hanging, oldest first: bots see through them
    /// only as far as they allow, and snapshots carry them so players who
    /// join after one popped still see it.
    smokes: Vec<HangingSmoke>,
    /// From when each team's bots may throw smoke again.
    smoke_from: [Tick; tdm::TEAM_COUNT],
    /// The frags bots have out, for their teammates to keep clear of.
    frags_out: Vec<FragOut>,
    /// The latest kill of the match (or the Search and Destroy round), for
    /// the killcam that ends it.
    last_kill: Option<KillRecord>,
    /// Battle chatter lines said this game, by line (tests).
    lines_said: HashMap<&'static str, u32>,
}

/// A smoke cloud still hanging.
struct HangingSmoke {
    /// The thrower and their shot number for the throw (the `Blast`'s key).
    owner: Option<u8>,
    shot: u32,
    /// Where the grenade popped.
    at: Vec3,
    popped: Tick,
}

struct ClientSlot {
    peer: Gd<ENetPacketPeer>,
    /// Set once the hello is accepted.
    player: Option<u8>,
    inputs: InputQueue,
    /// Newest snapshot the client has acknowledged.
    ack: Option<Tick>,
    connected_at: Tick,
    /// The newest view tick the client sent, for shots fired by inputs
    /// without one.
    view_tick: Option<f64>,
    /// The client asked for the rewound hitboxes of its shots (F4 overlay).
    debug_rewound: bool,
    /// Game events to send reliably at the end of the tick.
    outbox: Vec<GameEvent>,
    /// Ready to start the match (lobby).
    ready: bool,
    /// The class for the next spawn, checked when it arrived.
    class: Class,
    /// Chat rate limit.
    chat: ChatLimiter,
    /// Packet rate and garbage limits (`integrity`).
    limit: PacketLimit,
    /// Disconnected for abuse: whatever it still sends is ignored.
    kicked: bool,
}

struct Avatar {
    id: u8,
    parts: BodyParts,
    predicted: Predicted,
    /// View angles from the last applied input.
    yaw: f32,
    pitch: f32,
    bot: bool,
    name: String,
    team: Team,
    /// The class this player spawns with.
    class: Class,
    /// A bot that plays the match decides its inputs here.
    brain: Option<BotBrain>,
    respawn_in: f32,
    /// Tick of the latest spawn: shots rewound to before it cannot hit this life.
    spawned_at: Tick,
    score: ScoreState,
    /// Hits taken (wrapping) and the latest one's heading, for everyone's
    /// flinch (see `PlayerView::hits`).
    hits: u8,
    hit_heading: u8,
    /// Where the latest hit landed and how hard (`protocol::HitPart`).
    hit_part: u8,
    /// Stride phase and reload and mantle progress, sent in snapshots.
    clock: BodyClock,
    /// Hardpoint: time in the live zone this match.
    hill: HillTime,
    /// Holding interact, as of the last input applied.
    interact: bool,
    /// Aim, view tick, and input flow heuristics (`integrity`).
    watch: Watch,
    /// What they say in a fight, and when (`chatter`).
    chatter: Chatter,
}

/// A shot fired this tick, waiting to be checked.
struct Shot {
    shooter: u8,
    /// Eye position after the input that fired, as the client computes it.
    eye: Vector3,
    /// View angles the shot leaves from (`CombatEvent::Fired`): the click's
    /// for a press between ticks.
    yaw: f32,
    pitch: f32,
    weapon: WeaponId,
    aim_offset: Vec2,
    shot: u32,
    view_tick: Option<f64>,
    /// The shooter's connection, which bounds how far back their view tick
    /// may be.
    link: Link,
}

/// A knife strike that landed this tick, waiting to be checked.
struct Melee {
    attacker: u8,
    /// Feet and eye after the input that struck.
    feet: Vec3,
    eye: Vector3,
    yaw: f32,
    weapon: WeaponId,
    shot: u32,
    view_tick: Option<f64>,
    link: Link,
}

/// Who attacked with what, for applying the hits a shot or strike made.
struct Attack {
    attacker: u8,
    eye: Vector3,
    /// The weapon in the attacker's hands.
    weapon: WeaponId,
    /// The attacker's shot number, which the hit events echo.
    shot: u32,
    melee: bool,
    /// Ticks the targets were rewound for it (lag compensation), which the
    /// killcam replays them behind the attacker by.
    rewind: u8,
}

/// A grenade that left a hand (or fell from a dead one) this tick.
struct Throw {
    owner: u8,
    shot: u32,
    kind: equipment::Kind,
    eye: Vector3,
    yaw: f32,
    pitch: f32,
    /// The thrower's velocity, which the grenade carries.
    carrier: Vec3,
    fuse: f32,
    /// Fell from a dead player's hand rather than thrown.
    dropped: bool,
    /// A launcher's rocket: the launcher that fired it.
    launcher: Option<WeaponId>,
}

/// What lunge checks need to know about each player this tick.
#[derive(Clone, Copy)]
struct Fighter {
    id: u8,
    side: u8,
    alive: bool,
    spawned_at: Tick,
}

/// An explosion the server applies to players (a planted charge).
#[derive(Clone, Copy, Debug, PartialEq)]
struct Blast {
    position: Vec3,
    radius: f32,
    damage: f32,
    outer_damage: f32,
    /// The player credited with the explosion, if any.
    attacker: Option<u8>,
}

#[godot_api]
impl INode3D for NetServer {
    fn ready(&mut self) {
        if Engine::singleton().is_editor_hint() {
            return;
        }
        body::check_tick_rate();
        self.profile_out = GString::from(
            std::env::var("SHOOTER_CPU_PROFILE")
                .unwrap_or_default()
                .as_str(),
        );
        if !self.profile_out.is_empty() {
            profile::set_enabled(true);
        }
        // Headless, nothing paces the main loop; don't spin a core.
        Engine::singleton().set_max_fps(TICK_RATE as i32 * 2);
        self.spawn = Vector3::new(0.0, 0.05, 20.0);
        if self.bandwidth_probe_rtt_ms > 0.0 {
            self.probe = Some(Probe::new(f64::from(self.bandwidth_probe_rtt_ms)));
        }
        self.game = match Mode::parse(&self.mode.to_string()) {
            Some(mode) => mode,
            None => {
                godot_warn!(
                    "server: unknown mode \"{}\", running Team Deathmatch",
                    self.mode
                );
                Mode::TeamDeathmatch
            }
        };
        self.rules = MatchRules::for_mode(self.game);
        if self.score_limit > 0 {
            self.rules.score_limit = self.score_limit as u32;
        }
        if self.time_limit_minutes > 0.0 {
            self.rules.time_limit = Some(self.time_limit_minutes * 60.0);
        }
        if self.respawn_delay <= 0.0 {
            self.respawn_delay = self.game.respawn_seconds();
        }
        // A server holds four against four, bots included.
        self.bots = self.bots.clamp(0, MAX_PLAYERS as i32);
        if self.game == Mode::SearchAndDestroy {
            // Rounds won are the score, and there is no match clock.
            self.snd_rules = SndRules {
                rounds_to_win: self.rounds_to_win.max(1) as u32,
                round_time: self.round_seconds.max(5.0),
                fuse: self.fuse_seconds.max(1.0),
                ..SndRules::default()
            };
            self.rules.score_limit = self.snd_rules.rounds_to_win;
            self.rules.time_limit = None;
        }
        godot_print!(
            "server: build {}, protocol {PROTOCOL_VERSION}, running {}",
            crate::build_info::label(),
            self.game.label()
        );
        self.spawn_rules = SpawnRules::for_mode(&self.game);
        self.load_map();
        if self.spawn_points.is_empty() {
            self.spawn_points = fallback_spawns(self.spawn);
        }
        self.hardpoint_rules = HardpointRules::default();
        self.hardpoint = HardpointState::new(&self.hardpoint_rules);
        if self.game == Mode::Hardpoint && self.zones.is_empty() {
            self.zones = fallback_zones(&self.spawn_points);
        }
        if self.game != Mode::Hardpoint {
            self.zones.clear();
        }
        if self.game == Mode::Domination && self.dom_points.is_empty() {
            self.dom_points = fallback_dom_points(&self.spawn_points);
        }
        if self.game != Mode::Domination {
            self.dom_points.clear();
        }
        self.dom_rules = DominationRules::default();
        self.dom = DominationState::new(self.dom_points.len());
        if self.game == Mode::SearchAndDestroy && self.charge_sites.is_empty() {
            (self.charge_site_names, self.charge_sites) = fallback_charge_sites(&self.spawn_points)
                .into_iter()
                .unzip();
        }
        if self.game != Mode::SearchAndDestroy {
            self.charge_sites.clear();
            self.charge_site_names.clear();
        }
        godot_print!(
            "server: {}{}{}",
            self.game.label(),
            match self.rules.score_limit {
                0 => String::new(),
                limit => format!(" to {limit}"),
            },
            if !self.zones.is_empty() {
                format!(", {} zones", self.zones.len())
            } else if !self.dom_points.is_empty() {
                format!(", {} flags", self.dom_points.len())
            } else {
                String::new()
            }
        );

        let mut host = ENetConnection::new_gd();
        let error = host
            .create_host_bound_ex("*", self.port)
            .max_peers(MAX_PLAYERS as i32)
            .max_channels(CHANNEL_COUNT)
            .done();
        if error != Error::OK {
            godot_error!("server: cannot listen on UDP port {}: {error:?}", self.port);
            self.base().get_tree().quit_ex().exit_code(1).done();
            return;
        }
        godot_print!("server: listening on UDP port {}", self.port);
        self.host = Some(host);

        let skill = Skill::parse(&self.bot_skill.to_string());
        // CSG builds its collision a frame after entering the tree, so the
        // navigation mesh bakes on an early tick (`physics_process`).
        self.navigation_pending = skill.is_some() && self.bots > 0;
        for i in 0..self.bots {
            let id = FIRST_BOT_ID + i as u8;
            let brain = skill.map(|skill| {
                BotBrain::new(
                    skill,
                    rng::hash(u32::from(id), 77u32.wrapping_add(self.bot_seed as u32)),
                )
            });
            self.spawn_avatar(id, true, &format!("Bot {}", i + 1), Class::default(), brain);
        }
        self.start_query_responder();
    }

    fn physics_process(&mut self, _delta: f64) {
        let Some(mut host) = self.host.clone() else {
            return;
        };
        let tick_scope = profile::scope("server");
        let net_in = profile::scope("server/net in");
        let mut events = std::mem::take(&mut self.net_events);
        events.clear();
        transport::service(&mut host, &mut events);
        for event in events.drain(..) {
            self.handle_event(event);
        }
        self.net_events = events;
        drop(net_in);
        if !self.pause_file.is_empty() {
            let paused = godot::classes::FileAccess::file_exists(&self.pause_file);
            self.base().get_tree().set_pause(paused);
            if paused {
                // Keep ENet heartbeats alive even during a long local pause.
                self.send_events();
                host.flush();
                self.stalls.reset();
                return;
            }
        }
        self.drop_silent_peers();
        let now = godot::classes::Time::singleton().get_ticks_usec() as f64 / 1e6;
        let lost = self.stalls.on_tick(now);
        for client in &mut self.clients {
            client.inputs.owe(lost);
            client.chat.tick(TICK_DT);
        }

        if self.navigation_pending && self.tick >= 2 {
            self.navigation_pending = false;
            let mut parent = self.base().clone().upcast::<Node>();
            let map = self.base().get_child(0);
            let area = self.bot_bake_area();
            let _bake = profile::scope("server/navigation bake");
            self.navigation = map.and_then(|map| BotNavigation::bake(&mut parent, &map, area));
            self.spots_pending = true;
        }
        if self.spots_pending && self.navigation.as_mut().is_some_and(|n| n.joined()) {
            self.spots_pending = false;
            self.find_standing_spots();
        } else if self.navigation.is_some() && !self.spots_pending {
            self.find_overlooks();
        }
        {
            let _simulate = profile::scope("server/simulate");
            self.simulate();
        }
        if let Some(probe) = &mut self.probe {
            probe.on_tick(self.avatars.iter().filter(|a| a.bot).count());
        }
        let modes = profile::scope("server/modes");
        self.update_charge();
        self.update_hardpoint();
        self.update_domination();
        self.update_spawn_areas();
        self.update_scavenger();
        self.update_match();
        drop(modes);
        self.tick += 1;
        if self
            .tick
            .is_multiple_of(self.snapshot_interval.max(1) as u32)
        {
            let _snapshots = profile::scope("server/snapshots");
            self.broadcast();
        }
        let net_out = profile::scope("server/net out");
        if self.tick >= self.next_scoreboard {
            self.broadcast_scoreboard();
        }
        self.send_events();
        host.flush();
        drop(net_out);
        if !self.profile_out.is_empty() {
            drop(tick_scope);
            profile::end_frame();
            if self.tick.is_multiple_of(2 * TICK_RATE) {
                self.write_profile();
            }
        }

        let players = self.clients.iter().filter(|c| c.player.is_some()).count();
        if let Some(responder) = &mut self.responder {
            responder.info.players = players.min(255) as u8;
            responder.poll();
        }
    }
}

impl NetServer {
    /// A player asks to change teams in the lobby: they take a bot's place on
    /// the other team, respawn there, and the bots even out, so it stays four
    /// against four. Refused once the match counts down, and when the other
    /// team is all human.
    fn switch_team(&mut self, index: usize) {
        let client = &self.clients[index];
        if self.match_state.phase != Phase::Lobby {
            return;
        }
        let Some(id) = client.player else { return };
        let teams = self.team_counts();
        let Some(avatar) = self.avatars.iter_mut().find(|a| a.id == id) else {
            return;
        };
        let to = 1 - avatar.team.min(1);
        if !teams[usize::from(to)].has_room() {
            return;
        }
        avatar.team = to;
        let joined = joined_event(avatar);
        godot_print!("server: player {id} switched to team {}", to + 1);
        self.broadcast_event(&joined);
        self.respawn(id, None, false);
        self.balance_bots();
        self.next_scoreboard = self.tick;
    }

    /// The humans and bots on each team.
    fn team_counts(&self) -> [TeamCount; tdm::TEAM_COUNT] {
        let mut teams = [TeamCount::default(); tdm::TEAM_COUNT];
        for avatar in &self.avatars {
            let team = &mut teams[usize::from(avatar.team.min(1))];
            if avatar.bot {
                team.bots += 1;
            } else {
                team.humans += 1;
            }
        }
        teams
    }

    /// Writes the CPU profile (see `profile_out`) with the tick count and
    /// how many players and bots are in, so a bench can turn totals into
    /// per-tick costs.
    fn write_profile(&self) {
        let mut d = VarDictionary::new();
        d.set("ticks", i64::from(self.tick));
        d.set("tick_rate", i64::from(TICK_RATE));
        d.set("players", self.avatars.len() as i64);
        d.set("bots", self.avatars.iter().filter(|a| a.bot).count() as i64);
        d.set("systems", &profile::report());
        let text = godot::classes::Json::stringify(&d.to_variant());
        if let Some(mut file) = godot::classes::FileAccess::open(
            &self.profile_out,
            godot::classes::file_access::ModeFlags::WRITE,
        ) {
            file.store_string(&text);
        }
    }
}

#[godot_api]
impl NetServer {
    /// Bandwidth bench: starts counting from zero (after a warm-up).
    #[func]
    fn start_bandwidth_probe(&mut self) {
        if let Some(probe) = &mut self.probe {
            probe.start();
        }
    }

    /// Bandwidth bench: kilobits per second per client, payload alone
    /// (`down_kbps`, `up_kbps`, `own_kbps` of it the receiver's own state)
    /// and with IP, UDP, and ENet headers (`down_wire_kbps`,
    /// `up_wire_kbps`), and packets per second. Empty when the bench is off.
    #[func]
    fn bandwidth_report(&self) -> VarDictionary {
        let mut d = VarDictionary::new();
        let Some(probe) = &self.probe else {
            return d;
        };
        let r = probe.totals.rates();
        d.set("down_kbps", r.down_kbps);
        d.set("own_kbps", r.own_kbps);
        d.set("up_kbps", r.up_kbps);
        d.set("down_wire_kbps", r.down_wire_kbps);
        d.set("up_wire_kbps", r.up_wire_kbps);
        d.set("down_pps", r.down_pps);
        d.set("up_pps", r.up_pps);
        d.set(
            "seconds",
            probe.totals.client_ticks as f64 / f64::from(TICK_RATE),
        );
        d
    }

    /// What the integrity heuristics saw of player `id` (tests and
    /// operators): `snap_hits` of `hits`, `stretched` view ticks,
    /// `stall_bursts`, and whether a flag was raised (`flagged`). Empty if
    /// the player is absent.
    #[func]
    fn integrity_report(&self, id: i32) -> VarDictionary {
        let mut d = VarDictionary::new();
        let Some(avatar) = self.avatars.iter().find(|a| i32::from(a.id) == id) else {
            return d;
        };
        let w = &avatar.watch;
        d.set("snap_hits", w.snap_hits);
        d.set("hits", w.hits_total);
        d.set("stretched", w.stretched);
        d.set("stall_bursts", w.stall_bursts);
        d.set("flagged", !w.is_clear());
        d
    }

    /// Seconds a dead player waits to respawn.
    #[func]
    fn respawn_seconds(&self) -> f32 {
        self.respawn_delay
    }

    #[func]
    fn player_count(&self) -> i32 {
        self.avatars.len() as i32
    }

    /// People connected and playing (bots not counted).
    #[func]
    fn client_count(&self) -> i32 {
        self.clients.iter().filter(|c| c.player.is_some()).count() as i32
    }

    /// People who have joined since the server started, gone or not.
    #[func]
    fn joined_count(&self) -> i32 {
        self.joined as i32
    }

    #[func]
    fn server_tick(&self) -> i64 {
        i64::from(self.tick)
    }

    /// Match score of a player (tests and debugging), or -1 if absent.
    #[func]
    fn player_score(&self, id: i32) -> i64 {
        self.avatars
            .iter()
            .find(|a| i32::from(a.id) == id)
            .map_or(-1, |a| i64::from(a.score.score))
    }

    /// A player's team (tests and debugging), or -1 if absent.
    #[func]
    fn player_team(&self, id: i32) -> i32 {
        self.avatars
            .iter()
            .find(|a| i32::from(a.id) == id)
            .map_or(-1, |a| i32::from(a.team))
    }

    /// "lobby", "countdown", "playing", or "ended".
    #[func]
    fn match_phase(&self) -> GString {
        GString::from(phase_name(self.match_state.phase))
    }

    /// Whether the bots have a navigation mesh to walk.
    #[func]
    fn has_bot_navigation(&self) -> bool {
        self.navigation.is_some()
    }

    /// How many places the bots found to stand in each Hardpoint zone (tests);
    /// empty until they have looked.
    #[func]
    fn bot_zone_spots(&self) -> PackedInt32Array {
        self.zone_spots.iter().map(|s| s.len() as i32).collect()
    }

    /// How many raised places the bots found to watch each Hardpoint zone or
    /// Domination flag from (tests); short until they have looked at them all.
    #[func]
    fn bot_overlooks(&self) -> PackedInt32Array {
        self.overlooks.iter().map(|s| s.len() as i32).collect()
    }

    /// Kills a player has scored this match (tests), or -1 if absent.
    #[func]
    fn player_kills(&self, id: i32) -> i64 {
        self.avatars
            .iter()
            .find(|a| i32::from(a.id) == id)
            .map_or(-1, |a| i64::from(a.score.kills))
    }

    /// The weapon key a player holds (tests), or "" if absent.
    #[func]
    fn player_weapon(&self, id: i32) -> GString {
        self.avatars
            .iter()
            .find(|a| i32::from(a.id) == id)
            .map_or_else(GString::new, |a| {
                GString::from(a.predicted.state.combat.weapon().id.def().key.as_str())
            })
    }

    /// The winning team of the match that just ended; -1 for a draw or no
    /// result yet.
    #[func]
    fn match_winner(&self) -> i32 {
        match self.match_state.phase {
            Phase::Ended { winner } => winner.map_or(-1, i32::from),
            _ => -1,
        }
    }

    /// "hardpoint", "snd", "dom", or "tdm".
    #[func]
    fn game_mode(&self) -> GString {
        GString::from(self.game.key())
    }

    /// Hardpoint: how many zones the map has (0 in other modes).
    #[func]
    fn zone_count(&self) -> i32 {
        self.zones.len() as i32
    }

    /// Hardpoint: the index of the live zone.
    #[func]
    fn active_zone(&self) -> i32 {
        self.hardpoint.active as i32
    }

    /// Hardpoint (tests): the floor centre of each zone, in rotation order.
    #[func]
    fn zone_floors(&self) -> Array<Vector3> {
        self.zones
            .iter()
            .map(|zone| to_godot(Vec3::new(zone.center.x, zone.floor(), zone.center.z)))
            .collect()
    }

    /// "regulation" or "second_half" (tests and debugging).
    #[func]
    fn match_period(&self) -> GString {
        GString::from(match self.match_state.period {
            Period::Regulation => "regulation",
            Period::SecondHalf => "second_half",
        })
    }

    /// Hardpoint: seconds a player has spent in the live zone this match
    /// (tests), or -1 if absent.
    #[func]
    fn player_hill_seconds(&self, id: i32) -> f64 {
        self.avatars
            .iter()
            .find(|a| i32::from(a.id) == id)
            .map_or(-1.0, |a| f64::from(a.hill.seconds))
    }

    /// Domination (tests): how many flags the map has (0 in other modes).
    #[func]
    fn dom_flag_count(&self) -> i32 {
        self.dom_points.len() as i32
    }

    /// Battle chatter said so far, as line name to times (tests).
    #[func]
    fn lines_said(&self) -> VarDictionary {
        let mut d = VarDictionary::new();
        for (line, count) in &self.lines_said {
            d.set(*line, *count);
        }
        d
    }

    /// Domination (tests): the team that owns flag `index`, or -1.
    #[func]
    fn dom_flag_owner(&self, index: i32) -> i32 {
        usize::try_from(index)
            .ok()
            .and_then(|i| self.dom.flags.get(i))
            .and_then(|f| f.owner)
            .map_or(-1, i32::from)
    }

    /// Domination (tests): each flag's centre at floor height, in order.
    #[func]
    fn dom_flag_floors(&self) -> Array<Vector3> {
        self.dom_points
            .iter()
            .map(|p| to_godot(p.center - Vec3::Y * p.half_height))
            .collect()
    }

    /// Domination (tests): whether halftime has swapped the sides.
    #[func]
    fn dom_swapped(&self) -> bool {
        self.dom.swapped
    }

    /// Seconds left on the match (or half) clock, 0 without one (tests).
    #[func]
    fn match_time_left(&self) -> f32 {
        self.match_state.time_left
    }

    /// Whether the match clock stands still (tests).
    #[func]
    fn match_paused(&self) -> bool {
        self.match_state.paused
    }

    /// Debug: jumps the match clock to `seconds` left (tests).
    #[func]
    fn debug_match_time_left(&mut self, seconds: f32) {
        if self.match_state.phase == Phase::Playing {
            self.match_state.time_left = seconds.max(0.0);
            self.broadcast_match();
        }
    }

    /// Captures a player has made this match (tests), or -1 if absent.
    #[func]
    fn player_captures(&self, id: i32) -> i64 {
        self.avatars
            .iter()
            .find(|a| i32::from(a.id) == id)
            .map_or(-1, |a| i64::from(a.score.captures))
    }

    /// A player's match so far (the bot bench): `team`, `bot`, `score`,
    /// `kills`, `deaths`, `captures`, `defuses`, and `defends`. Empty if
    /// absent.
    #[func]
    fn player_stats(&self, id: i32) -> VarDictionary {
        let Some(a) = self.avatars.iter().find(|a| i32::from(a.id) == id) else {
            return VarDictionary::new();
        };
        vdict! {
            "team" => i32::from(a.team),
            "bot" => a.bot,
            "score" => i64::from(a.score.score),
            "kills" => i64::from(a.score.kills),
            "deaths" => i64::from(a.score.deaths),
            "captures" => i64::from(a.score.captures),
            "defuses" => i64::from(a.score.defuses),
            "defends" => i64::from(a.score.defends),
            "shots" => i64::from(a.score.shots),
            "hits" => i64::from(a.score.hits),
            "headshots" => i64::from(a.score.headshots),
        }
    }

    /// Every player's id (the bot bench).
    #[func]
    fn player_ids(&self) -> PackedInt32Array {
        self.avatars.iter().map(|a| i32::from(a.id)).collect()
    }

    /// The match's objective log so far (the bot bench): Search and
    /// Destroy `rounds` and Hardpoint `zones` (`match_log::MatchLog`).
    #[func]
    fn match_log(&self) -> VarDictionary {
        self.match_log.to_dictionary(TICK_RATE as f32)
    }

    /// The latest kill of the match by one player of another (tests):
    /// `killer`, `victim`, the `weapon` key, and whether it was the weapon in
    /// hand (`by_weapon`, false for equipment, the knife, and the charge).
    /// Empty before any.
    #[func]
    fn last_kill(&self) -> VarDictionary {
        let mut d = VarDictionary::new();
        if let Some(kill) = &self.last_kill {
            d.set("killer", i64::from(kill.killer));
            d.set("victim", i64::from(kill.victim));
            d.set("weapon", &GString::from(kill.weapon.def().key.as_str()));
            d.set("by_weapon", kill.cause == protocol::KillCause::Weapon);
            d.set(
                "cause",
                match kill.cause {
                    protocol::KillCause::Weapon => "weapon",
                    protocol::KillCause::Knife => "knife",
                    protocol::KillCause::Equipment(kind) => kind.key(),
                    protocol::KillCause::Charge => "charge",
                },
            );
        }
        d
    }

    /// Where smoke hangs now, oldest first (tests, the bot bench).
    #[func]
    fn smoke_positions(&self) -> PackedVector3Array {
        self.smokes.iter().map(|s| to_godot(s.at)).collect()
    }

    /// Debug: moves a player's feet to `position` (tests).
    #[func]
    fn debug_teleport(&mut self, id: i32, position: Vector3) {
        let params = self.params;
        if let Some(avatar) = self.avatars.iter_mut().find(|a| i32::from(a.id) == id) {
            avatar.predicted.position = to_sim(position);
            body::place(&mut avatar.parts, &params.movement, &avatar.predicted);
        }
    }

    /// Debug: player `id` holds only weapon `key` (tests).
    #[func]
    fn debug_arm(&mut self, id: i32, key: GString) {
        let Some(weapon) = WeaponId::by_key(&key.to_string()) else {
            return;
        };
        if let Some(avatar) = self.avatars.iter_mut().find(|a| i32::from(a.id) == id) {
            avatar.predicted.state.combat = CombatState::only(weapon);
        }
    }

    /// Debug: pays `points` of score to player `id`, as an objective would
    /// (tests).
    #[func]
    fn debug_score(&mut self, id: i32, points: i32) {
        if let Some(avatar) = self.avatars.iter_mut().find(|a| i32::from(a.id) == id) {
            avatar.score.score += points.max(0) as u32;
        }
    }

    /// Debug: player `id`'s inputs hold the trigger while `held`, whatever
    /// they send (tests).
    #[func]
    fn debug_fire(&mut self, id: i32, held: bool) {
        let Ok(id) = u8::try_from(id) else { return };
        self.forced_fire.retain(|p| *p != id);
        if held {
            self.forced_fire.push(id);
        }
    }

    /// Debug: player `id` lies prone while `held`, whatever they send (tests).
    #[func]
    fn debug_prone(&mut self, id: i32, held: bool) {
        let Ok(id) = u8::try_from(id) else { return };
        self.forced_prone.retain(|p| *p != id);
        if held {
            self.forced_prone.push(id);
        }
    }

    /// The players `viewer`'s minimap shows as red dots (tests).
    #[func]
    fn radar_ids(&self, viewer: i32) -> PackedInt32Array {
        let Some(avatar) = self.avatars.iter().find(|a| i32::from(a.id) == viewer) else {
            return PackedInt32Array::new();
        };
        self.radar_view(avatar)
            .iter()
            .map(|b| i32::from(b.id))
            .collect()
    }

    /// Debug: player `id`'s inputs hold interact while `held`, whatever
    /// they send (tests).
    #[func]
    fn debug_interact(&mut self, id: i32, held: bool) {
        let Ok(id) = u8::try_from(id) else { return };
        self.forced_interact.retain(|p| *p != id);
        if held {
            self.forced_interact.push(id);
        }
    }

    /// Search and Destroy: where the charge is ("carried", "dropped",
    /// "planted", "detonated", "defused", or "" with no round on).
    #[func]
    fn charge_status(&self) -> GString {
        GString::from(match self.charge.map(|c| c.state) {
            None => "",
            Some(ChargeState::Carried { .. }) => "carried",
            Some(ChargeState::Dropped { .. }) => "dropped",
            Some(ChargeState::Planted { .. }) => "planted",
            Some(ChargeState::Detonated { .. }) => "detonated",
            Some(ChargeState::Defused { .. }) => "defused",
        })
    }

    /// Search and Destroy: who carries the charge, or -1.
    #[func]
    fn charge_carrier(&self) -> i32 {
        self.charge.and_then(|c| c.carrier()).map_or(-1, i32::from)
    }

    /// Search and Destroy: who is planting or defusing, or -1.
    #[func]
    fn charge_user(&self) -> i32 {
        self.charge.and_then(|c| c.user()).map_or(-1, i32::from)
    }

    /// Search and Destroy: where the charge is (its carrier's feet, or where
    /// it lies or stands).
    #[func]
    fn charge_position(&self) -> Vector3 {
        self.charge.map_or(Vector3::ZERO, |c| to_godot(c.position))
    }

    /// Search and Destroy: the sites' centres at floor height, in order.
    #[func]
    fn charge_site_floors(&self) -> Array<Vector3> {
        self.charge_sites
            .iter()
            .map(|s| to_godot(s.center - Vec3::new(0.0, s.half_extents.y, 0.0)))
            .collect()
    }

    /// Debug: gives a player these perks (by key) for the rest of this
    /// life (tests).
    #[func]
    fn debug_give_perks(&mut self, id: i32, keys: PackedStringArray) {
        let perks = keys
            .as_slice()
            .iter()
            .filter_map(|k| Perk::by_key(&k.to_string()))
            .fold(Perks::NONE, Perks::with);
        if let Some(avatar) = self.avatars.iter_mut().find(|a| i32::from(a.id) == id) {
            avatar.predicted.state.perks = perks;
        }
    }

    /// Debug: empties a player's reserve ammunition and grenades (tests).
    #[func]
    fn debug_empty_pockets(&mut self, id: i32) {
        if let Some(avatar) = self.avatars.iter_mut().find(|a| i32::from(a.id) == id) {
            let combat = &mut avatar.predicted.state.combat;
            for slot in &mut combat.slots {
                slot.reserve = 0;
            }
            combat.lethals = 0;
            combat.tacticals = 0;
        }
    }

    /// A player's reserve ammunition for the weapon in hand, frags, and
    /// tacticals, as [reserve, lethals, tacticals] (tests).
    #[func]
    fn player_pockets(&self, id: i32) -> PackedInt32Array {
        self.avatars
            .iter()
            .find(|a| i32::from(a.id) == id)
            .map(|a| {
                let combat = &a.predicted.state.combat;
                PackedInt32Array::from(&[
                    i32::from(combat.weapon().reserve),
                    i32::from(combat.lethals),
                    i32::from(combat.tacticals),
                ])
            })
            .unwrap_or_default()
    }

    /// Scavenger packs on the ground (tests).
    #[func]
    fn scavenger_pack_count(&self) -> i32 {
        self.scavenger.all().len() as i32
    }

    /// Debug: kills a player where they stand (tests).
    #[func]
    fn debug_kill(&mut self, id: i32) {
        let Ok(id) = u8::try_from(id) else { return };
        let Some(avatar) = self.avatars.iter_mut().find(|a| a.id == id) else {
            return;
        };
        let health = avatar.predicted.state.health;
        player::apply_damage(
            &mut avatar.predicted.state,
            health + 1.0,
            false,
            &mut Vec::new(),
        );
        self.record_death(id);
    }

    /// How many lanes the map gives the bots (tests).
    #[func]
    fn bot_lane_count(&self) -> i32 {
        self.bot_lanes.len() as i32
    }

    /// Bot tactics so far (tests): `lanes` taken and times in `cover`.
    #[func]
    fn bot_tactics(&self) -> VarDictionary {
        let brains = self.avatars.iter().filter_map(|a| a.brain.as_ref());
        let (lanes, covers) = brains.fold((0u32, 0u32), |(l, c), b| {
            (l + b.lanes_taken, c + b.covers_taken)
        });
        let mut d = VarDictionary::new();
        d.set("lanes", lanes);
        d.set("cover", covers);
        let sum = |f: fn(&BotBrain) -> u32| -> u32 {
            self.avatars
                .iter()
                .filter_map(|a| a.brain.as_ref())
                .map(f)
                .sum()
        };
        d.set("frags", sum(|b| b.frags_thrown));
        d.set("tacticals", sum(|b| b.tacticals_thrown));
        d.set("flights", sum(|b| b.flights));
        d.set("flashed", sum(|b| b.flashed));
        d.set("fakes", sum(|b| b.fakes));
        d
    }

    /// One bot's state (tests): `blind`, `fleeing`, the enemy it has in
    /// `sight` (-1 for none), its view `yaw`, its `frags` thrown, the `goal`
    /// it walks to (NaN for none), how many points its `path` has, the
    /// `weapon` in its hands with its `magazine` and `reserve`, the `action`
    /// they are busy with, its `stance`, and whether it is `throwing`.
    /// Empty for a player or no one.
    #[func]
    fn bot_status(&self, id: i32) -> VarDictionary {
        let mut d = VarDictionary::new();
        let Some((avatar, brain)) = self
            .avatars
            .iter()
            .find(|a| i32::from(a.id) == id)
            .and_then(|a| Some((a, a.brain.as_ref()?)))
        else {
            return d;
        };
        let state = &avatar.predicted.state;
        let weapon = state.combat.weapon();
        d.set("weapon", &GString::from(weapon.id.def().key.as_str()));
        d.set("magazine", i64::from(weapon.magazine));
        d.set("capacity", i64::from(weapon.id.def().magazine));
        d.set("reserve", i64::from(weapon.reserve));
        d.set(
            "action",
            &GString::from(format!("{:?}", state.combat.action).as_str()),
        );
        d.set(
            "stance",
            &GString::from(format!("{:?}", state.movement.stance).as_str()),
        );
        d.set("throwing", brain.throwing());
        d.set("blind", brain.blind_at(self.tick));
        d.set("fleeing", brain.fleeing());
        d.set("sight", brain.target_in_sight().map_or(-1, i32::from));
        d.set("yaw", brain.view().x);
        d.set("frags", brain.frags_thrown);
        let (goal, path) = brain.route();
        d.set(
            "goal",
            goal.unwrap_or(Vector3::new(f32::NAN, f32::NAN, f32::NAN)),
        );
        d.set("path", path as i64);
        d
    }

    /// Debug: a bot takes every grenade chance (tests).
    #[func]
    fn debug_bot_grenades(&mut self, id: i32, always: bool) {
        if let Some(brain) = self
            .avatars
            .iter_mut()
            .find(|a| i32::from(a.id) == id)
            .and_then(|a| a.brain.as_mut())
        {
            brain.always_throw = always;
        }
    }

    /// Debug: a bot plays at `skill` from now on, to set one team against
    /// another (tests).
    #[func]
    fn debug_bot_skill(&mut self, id: i32, skill: GString) {
        if let Some(skill) = Skill::parse(&skill.to_string())
            && let Some(brain) = self
                .avatars
                .iter_mut()
                .find(|a| i32::from(a.id) == id)
                .and_then(|a| a.brain.as_mut())
        {
            brain.skill = skill;
        }
    }

    /// Debug: a bot stands still and presses nothing while `passive`, so a
    /// test can use it as a target that never fights back (tests).
    #[func]
    fn debug_bot_passive(&mut self, id: i32, passive: bool) {
        if let Some(brain) = self
            .avatars
            .iter_mut()
            .find(|a| i32::from(a.id) == id)
            .and_then(|a| a.brain.as_mut())
        {
            brain.passive = passive;
        }
    }

    /// Debug: bot `id` looks at `point`, pitch and all, from standing eye
    /// height (tests).
    #[func]
    fn debug_bot_look(&mut self, id: i32, point: Vector3) {
        let eye_height = self.params.movement.eye_height_at(0.0);
        if let Some(avatar) = self.avatars.iter_mut().find(|a| i32::from(a.id) == id)
            && let Some(brain) = &mut avatar.brain
        {
            let eye = avatar.predicted.position + Vec3::Y * eye_height;
            brain.face(shooter_sim::look::bearing(eye, to_sim(point)));
        }
    }

    /// Debug: turns a bot to face `point` level (tests).
    #[func]
    fn debug_bot_face(&mut self, id: i32, point: Vector3) {
        if let Some(avatar) = self.avatars.iter_mut().find(|a| i32::from(a.id) == id)
            && let Some(brain) = &mut avatar.brain
        {
            let mut view = shooter_sim::look::bearing(avatar.predicted.position, to_sim(point));
            view.y = 0.0;
            brain.face(view);
        }
    }

    /// Debug: lays a live grenade of `kind` ("frag", "flash", "smoke") at
    /// rest at `position`, thrown by player `owner` (-1 for no one), going
    /// off in `fuse` seconds (tests).
    #[func]
    fn debug_grenade(&mut self, owner: i32, kind: GString, position: Vector3, fuse: f32) {
        let Some(kind) = equipment::Kind::by_key(&kind.to_string()) else {
            return;
        };
        let mut grenade = equipment::Grenade::dropped(kind, to_sim(position), Vec3::ZERO, fuse);
        grenade.resting = true;
        self.grenades.add(LiveGrenade {
            owner: u8::try_from(owner).ok(),
            shot: u32::MAX - self.grenades.live.len() as u32,
            grenade,
            weapon: None,
            struck: None,
        });
    }

    /// The Search and Destroy round being played, from 1, or 0 for none.
    #[func]
    fn round_number(&self) -> i32 {
        self.round.map_or(0, |r| r.number as i32)
    }

    /// "freeze", "live", "over", or "" when no round is on.
    #[func]
    fn round_phase(&self) -> GString {
        GString::from(match self.round.map(|r| r.phase) {
            None => "",
            Some(RoundPhase::Freeze) => "freeze",
            Some(RoundPhase::Live) => "live",
            Some(RoundPhase::Over { .. }) => "over",
        })
    }

    /// The team attacking this round, or -1 when no round is on.
    #[func]
    fn attackers(&self) -> i32 {
        self.round.map_or(-1, |r| i32::from(r.attackers))
    }

    /// A player's feet position (tests), or the origin if absent.
    #[func]
    fn player_position(&self, id: i32) -> Vector3 {
        self.avatars
            .iter()
            .find(|a| i32::from(a.id) == id)
            .map_or(Vector3::ZERO, |a| to_godot(a.predicted.position))
    }

    /// Whether a player is alive (tests), false if absent.
    #[func]
    fn player_alive(&self, id: i32) -> bool {
        self.avatars
            .iter()
            .any(|a| i32::from(a.id) == id && a.predicted.state.alive())
    }

    /// A player's health (tests), or -1 if absent.
    #[func]
    fn player_health(&self, id: i32) -> f32 {
        self.avatars
            .iter()
            .find(|a| i32::from(a.id) == id)
            .map_or(-1.0, |a| a.predicted.state.health)
    }

    /// Points a team has this match: kills in Team Deathmatch, rounds won
    /// in Search and Destroy.
    #[func]
    fn team_score(&self, team: i32) -> i64 {
        usize::try_from(team)
            .ok()
            .and_then(|t| self.match_state.scores.get(t))
            .map_or(0, |s| i64::from(*s))
    }
}

impl NetServer {
    fn start_query_responder(&mut self) {
        let Ok(game_port) = u16::try_from(self.port) else {
            return;
        };
        let query_port = match self.query_port {
            0 => query_port_for(game_port),
            port => match u16::try_from(port) {
                Ok(port) => port,
                Err(_) => return,
            },
        };
        let info = ServerInfo {
            protocol: PROTOCOL_VERSION,
            name: self.server_name.to_string(),
            map: self.map_name.to_string(),
            players: 0,
            max_players: MAX_PLAYERS as u8,
            build: crate::build_info::BUILD.to_owned(),
        };
        match QueryResponder::bind(query_port, info) {
            Ok(responder) => {
                godot_print!(
                    "server: \"{}\" answers queries on UDP port {query_port}",
                    responder.info.name
                );
                self.responder = Some(responder);
            }
            // The game still works without it: a joining game cannot learn
            // the map first, and joins on the arena.
            Err(error) => {
                godot_warn!("server: cannot answer queries on UDP port {query_port}: {error}");
            }
        }
    }

    fn load_map(&mut self) {
        let Some(mut map) = self.map_scene.as_ref().and_then(|s| s.instantiate()) else {
            godot_warn!("server: no map scene set");
            return;
        };
        if map.has_method("prepare_server") {
            map.call("prepare_server", &[]);
        }
        if let Some(player) = map.get_node_or_null("Player")
            && let Ok(player) = player.try_cast::<Node3D>()
        {
            self.spawn = player.get_position();
        }
        self.spawn_points = map_spawns(&map);
        self.spawn_areas = spawn_area::Director::new(&self.spawn_points);
        self.bot_lanes = map_lanes(&map);
        self.zones = map_zones(&map);
        self.dom_points = map_dom_points(&map);
        (self.charge_site_names, self.charge_sites) = map_charge_sites(&map).into_iter().unzip();
        for name in CLIENT_ONLY_NODES {
            if let Some(node) = map.get_node_or_null(name) {
                node.free();
            }
        }
        map.set_process_mode(godot::classes::node::ProcessMode::PAUSABLE);
        self.base_mut().add_child(&map);
        // The map is the server's first child (`get_child(0)` finds it for
        // the bots' navigation), even when helpers were added before the
        // server entered the tree.
        self.base_mut().move_child(&map, 0);
    }

    fn handle_event(&mut self, event: NetEvent) {
        match event {
            NetEvent::Connect(peer) => {
                godot_print!(
                    "server: connection from {}:{}",
                    peer.get_remote_address(),
                    peer.get_remote_port()
                );
                self.clients.push(ClientSlot {
                    peer,
                    player: None,
                    inputs: InputQueue::default(),
                    ack: None,
                    connected_at: self.tick,
                    view_tick: None,
                    debug_rewound: false,
                    outbox: Vec::new(),
                    ready: false,
                    class: Class::default(),
                    chat: ChatLimiter::default(),
                    limit: PacketLimit::new(self.tick),
                    kicked: false,
                });
            }
            NetEvent::Disconnect(peer) => {
                let Some(index) = self.clients.iter().position(|c| c.peer == peer) else {
                    return;
                };
                let client = self.clients.swap_remove(index);
                if let Some(id) = client.player {
                    godot_print!("server: player {id} left");
                    self.despawn_avatar(id);
                    self.broadcast_event(&GameEvent::Left { id });
                    self.next_scoreboard = self.tick;
                    self.balance_bots();
                }
            }
            NetEvent::Receive(peer, bytes, _) => {
                let Some(index) = self.clients.iter().position(|c| c.peer == peer) else {
                    return;
                };
                let tick = self.tick;
                if self.clients[index].kicked {
                    return;
                }
                let limit = &mut self.clients[index].limit;
                match limit.on_packet(tick) {
                    Verdict::Accept => {}
                    Verdict::Drop => return,
                    Verdict::Kick(reason) => return self.kick(index, reason),
                }
                match ClientMessage::decode(&bytes) {
                    Ok(message) => self.handle_message(index, message),
                    Err(error) => {
                        let limit = &mut self.clients[index].limit;
                        // An honest client never sends one; say so only for
                        // the first few.
                        if limit.garbage_total < 3 {
                            godot_warn!("server: bad packet: {error}");
                        }
                        if let Verdict::Kick(reason) = limit.on_garbage(tick) {
                            self.kick(index, reason);
                        }
                    }
                }
            }
        }
    }

    /// Disconnects the client at `index` for abusing the protocol.
    fn kick(&mut self, index: usize, reason: integrity::KickReason) {
        let client = &mut self.clients[index];
        let who = client.player.map_or("a client".to_owned(), |id| {
            let name = self
                .avatars
                .iter()
                .find(|a| a.id == id)
                .map_or("", |a| a.name.as_str());
            format!("player {id} \"{name}\"")
        });
        godot_warn!(
            "server: integrity: disconnecting {who} ({}:{}) for {}",
            client.peer.get_remote_address(),
            client.peer.get_remote_port(),
            reason.describe()
        );
        client.kicked = true;
        client.peer.peer_disconnect_later();
    }

    /// Logs a heuristic flag for an operator to look at. Flags never kick.
    fn log_flag(&self, id: u8, flag: Flag) {
        let Some(avatar) = self.avatars.iter().find(|a| a.id == id) else {
            return;
        };
        if avatar.bot {
            godot_warn!(
                "server: integrity: bot {id} flagged for {}",
                flag.describe()
            );
            return;
        }
        let w = &avatar.watch;
        godot_warn!(
            "server: integrity: player {id} \"{}\" flagged for {} (snap hits {} of {}, stretched view ticks {}, stalls {})",
            avatar.name,
            flag.describe(),
            w.snap_hits,
            w.hits_total,
            w.stretched,
            w.stall_bursts
        );
    }

    /// Lets a connection in: a player id, the welcome, the state of the
    /// game, and a spawn. The hello already passed.
    fn admit(&mut self, index: usize, name: &str) {
        let mut peer = self.clients[index].peer.clone();
        let Some(id) =
            (0..MAX_PLAYERS as u8).find(|id| !self.clients.iter().any(|c| c.player == Some(*id)))
        else {
            peer.peer_disconnect_later();
            return;
        };
        self.clients[index].player = Some(id);
        let name = tdm::clean_name(name, &format!("Player {}", id + 1));
        let class = self.clients[index].class;
        // The welcome goes first, so the client knows its id before
        // the roster arrives.
        let welcome = ServerMessage::Welcome {
            player_id: id,
            tick: self.tick,
            snapshot_interval: self.snapshot_interval.clamp(1, 255) as u8,
            mode: self.game,
            server_build: crate::build_info::BUILD.to_owned(),
        };
        transport::send_reliable(&mut peer, &welcome.encode(&[]));
        // Everyone already here, then the newcomer for everyone.
        let roster: Vec<GameEvent> = self.avatars.iter().map(joined_event).collect();
        self.clients[index].outbox.extend(roster);
        self.spawn_avatar(id, false, &name, class, None);
        self.balance_bots();
        let event = self.match_event();
        self.send_event(id, event);
        if !self.zones.is_empty() {
            let zones = self.zones_event();
            self.send_event(id, zones);
            let status = self.hardpoint_event();
            self.send_event(id, status);
        }
        if !self.dom_points.is_empty() {
            let flags = self.dom_flags_event();
            self.send_event(id, flags);
            let status = self.domination_event();
            self.send_event(id, status);
        }
        if let Some(event) = self.round_event() {
            self.send_event(id, event);
        }
        if !self.charge_sites.is_empty() {
            let sites = self.charge_sites_event();
            self.send_event(id, sites);
        }
        if let Some(event) = self.charge_event_for(id) {
            self.send_event(id, event);
        }
        godot_print!("server: player {id} \"{name}\" joined");
        self.joined += 1;
    }

    fn handle_message(&mut self, index: usize, message: ClientMessage) {
        match message {
            ClientMessage::Hello { version, name } => {
                if self.clients[index].player.is_some() {
                    return;
                }
                let mut peer = self.clients[index].peer.clone();
                if version != PROTOCOL_VERSION {
                    let reject = ServerMessage::Reject {
                        server_version: PROTOCOL_VERSION,
                    };
                    transport::send_reliable(&mut peer, &reject.encode(&[]));
                    peer.peer_disconnect_later();
                    return;
                }
                self.admit(index, &name);
            }
            ClientMessage::Input(packet) => {
                let client = &mut self.clients[index];
                if client.player.is_none() {
                    return;
                }
                client.inputs.receive(packet.first_seq, &packet.inputs);
                if let Some(ack) = packet.ack_snapshot
                    && ack <= self.tick
                    && client.ack.is_none_or(|current| ack > current)
                {
                    client.ack = Some(ack);
                }
            }
            ClientMessage::Debug { rewound_hitboxes } => {
                self.clients[index].debug_rewound = rewound_hitboxes;
            }
            ClientMessage::Ready { ready } => {
                self.clients[index].ready = ready;
                self.next_scoreboard = self.tick;
            }
            ClientMessage::Class(class) => {
                // Never trust the client: a class that breaks a rule is
                // ignored, and the player keeps the one they had.
                if let Err(error) = class.validate() {
                    godot_warn!("server: refused a class ({error:?})");
                    return;
                }
                self.apply_class(index, class);
            }
            ClientMessage::Chat { text, team } => self.relay_chat(index, &text, team),
            ClientMessage::SwitchTeam => self.switch_team(index),
        }
    }

    /// Applies the class the client asked for (it passed the class rules)
    /// from the next spawn on.
    fn apply_class(&mut self, index: usize, class: Class) {
        self.clients[index].class = class;
        let freeze = self.match_state.phase == Phase::Countdown
            || self.round.is_some_and(|r| r.phase == RoundPhase::Freeze);
        if let Some(id) = self.clients[index].player
            && let Some(avatar) = self.avatars.iter_mut().find(|a| a.id == id)
        {
            avatar.class = class;
            // During a countdown or a round's freeze a new class applies at
            // once.
            if freeze && avatar.predicted.state.alive() {
                let movement = avatar.predicted.state.movement;
                avatar.predicted.state = PlayerState::new(loadout_for(&class));
                avatar.predicted.state.movement = movement;
                avatar.predicted.state.combat = class.combat().first_draw();
                avatar.predicted.state.perks = class.perks;
            }
        }
    }

    /// Passes a chat message on, cleaned and rate limited: to everyone, or to
    /// the sender's team.
    fn relay_chat(&mut self, index: usize, text: &str, team: bool) {
        let Some(from) = self.clients[index].player else {
            return;
        };
        let Some(text) = chat::clean_message(text) else {
            return;
        };
        if !self.clients[index].chat.allow() {
            return;
        }
        let event = GameEvent::Chat { from, text, team };
        if !team {
            self.broadcast_event(&event);
            return;
        }
        let Some(sender) = self.avatars.iter().find(|a| a.id == from) else {
            return;
        };
        let side = sender.team;
        let recipients: Vec<u8> = self
            .avatars
            .iter()
            .filter(|a| a.team == side)
            .map(|a| a.id)
            .collect();
        for id in recipients {
            self.send_event(id, event.clone());
        }
    }

    /// A connection that never says hello would hold a player slot forever.
    fn drop_silent_peers(&mut self) {
        let tick = self.tick;
        self.clients.retain_mut(|client| {
            let silent = client.player.is_none()
                && !client.kicked
                && tick.saturating_sub(client.connected_at) > HELLO_TIMEOUT_TICKS;
            if silent {
                client.peer.peer_disconnect_now();
            }
            !silent
        });
    }

    fn spawn_avatar(
        &mut self,
        id: u8,
        bot: bool,
        name: &str,
        class: Class,
        brain: Option<BotBrain>,
    ) {
        let teams = self.team_counts();
        let team = tdm::assign_team(teams, u8::from(bot));
        let mut parts = body::build_body(&format!("Player{id}"));
        self.base_mut().add_child(&parts.body);
        let predicted = Predicted {
            state: PlayerState::spawned(&self.params),
            position: Vec3::ZERO,
            on_floor: false,
        };
        body::place(&mut parts, &self.params.movement, &predicted);
        self.avatars.push(Avatar {
            id,
            parts,
            predicted,
            yaw: 0.0,
            pitch: 0.0,
            bot,
            name: name.to_owned(),
            team,
            class,
            brain,
            respawn_in: 0.0,
            spawned_at: self.tick,
            score: ScoreState::default(),
            hits: 0,
            hit_heading: 0,
            hit_part: 0,
            clock: BodyClock::default(),
            hill: HillTime::default(),
            interact: false,
            watch: Watch::default(),
            chatter: Chatter::default(),
        });
        let event = joined_event(self.avatars.last().expect("just pushed"));
        self.broadcast_event(&event);
        // Before a match the team starts together; during one, somewhere safe. In a Search and Destroy round, at their
        // side: joiners in a round's freeze play it, and later ones wait for
        // the next round.
        let start = !self.match_state.scoring() || self.round.is_some();
        let slot = teams[usize::from(team)].players();
        // A joiner's first spawn is their first of the game.
        self.respawn(id, start.then_some(slot), true);
        // Search and Destroy: a player joining a round under way watches
        // until the next round starts.
        let waits = self.round.is_some_and(|r| r.phase != RoundPhase::Freeze);
        if waits && let Some(avatar) = self.avatars.iter_mut().find(|a| a.id == id) {
            avatar.predicted.state.health = 0.0;
        }
        self.next_scoreboard = self.tick;
    }

    /// The side of the map `team` plays from: their own, except in Search
    /// and Destroy, where the attackers take side 0, and in Domination's
    /// second half, when the teams have swapped.
    fn side_of(&self, team: Team) -> Team {
        match self.round {
            Some(round) => round.side_of(team),
            None if self.dom.swapped => 1 - team.min(1),
            None => team,
        }
    }

    /// Where the bots' navigation mesh bakes: around every spawn, lane, and
    /// objective, so far-off scenery stays out of the bake.
    fn bot_bake_area(&self) -> Option<Aabb> {
        bake_area(self.play_points())
    }

    /// Every point players or bots are placed at or walk through: the
    /// spawns, lanes, and objectives.
    fn play_points(&self) -> Vec<Vector3> {
        let spawns = self.spawn_points.iter().map(|s| to_godot(s.position));
        let lanes = self.bot_lanes.iter().flatten().copied();
        let zones = self.zones.iter().map(|z| to_godot(z.center));
        let dom = self.dom_points.iter().map(|f| to_godot(f.center));
        let sites = self.charge_sites.iter().map(|s| to_godot(s.center));
        std::iter::once(self.spawn)
            .chain(spawns)
            .chain(lanes)
            .chain(zones)
            .chain(dom)
            .chain(sites)
            .collect()
    }

    /// Whether the dead come back on their own: always, except once a match is
    /// over, and while a Search and Destroy match is being played.
    fn respawns(&self) -> bool {
        match self.match_state.phase {
            Phase::Lobby | Phase::Countdown => true,
            // Search and Destroy: the dead come back when the next round
            // starts.
            Phase::Playing => !matches!(self.game, Mode::SearchAndDestroy),
            Phase::Ended { .. } => false,
        }
    }

    /// Whether players are held still: a match's countdown and results, and a
    /// round's freeze.
    fn frozen(&self) -> bool {
        self.match_state.held() || self.round.is_some_and(|r| !r.can_move())
    }

    /// Puts the objectives and everyone's score back to nothing, and everyone
    /// at their side's start spawns.
    fn reset_match(&mut self) {
        self.hardpoint = HardpointState::new(&self.hardpoint_rules);
        self.dom = DominationState::new(self.dom_points.len());
        for avatar in &mut self.avatars {
            avatar.score = ScoreState::default();
            avatar.hill = HillTime::default();
        }
        self.respawn_all_at_start();
    }

    /// Brings everyone back at their side's start spawns, in join order, at
    /// the start of a match or a round.
    fn respawn_all_at_start(&mut self) {
        self.recent_deaths.clear();
        self.spawn_areas.reset();
        // And no Scavenger packs.
        for pack in self.scavenger.clear() {
            self.broadcast_event(&GameEvent::Scavenger(ScavengerEvent::Gone { id: pack.id }));
        }
        // A fresh match or round starts with no grenades about.
        self.grenades.clear();
        self.smokes.clear();
        self.smoke_from = [0; tdm::TEAM_COUNT];
        self.frags_out.clear();
        let mut slots = [0; tdm::TEAM_COUNT];
        let mut order: Vec<(Team, u8)> = self.avatars.iter().map(|a| (a.team, a.id)).collect();
        order.sort_unstable();
        for (team, id) in order {
            let slot = &mut slots[usize::from(team)];
            self.respawn(id, Some(*slot), true);
            *slot += 1;
        }
    }

    /// Brings a player back to life at a spawn point with their loadout.
    /// `start_slot` places them among their team's start spawns instead of
    /// at the safest spawn. `first` is the player's first spawn of a game or
    /// round: each weapon's first draw is then a first raise.
    fn respawn(&mut self, id: u8, start_slot: Option<usize>, first: bool) {
        let Some(index) = self.avatars.iter().position(|a| a.id == id) else {
            return;
        };
        let side = self.side_of(self.avatars[index].team);
        let point = match start_slot {
            Some(slot) => tdm::start_spawn(&self.spawn_points, side, slot),
            None => self.safest_spawn(index),
        };
        let Some(point) = point.and_then(|i| self.spawn_points.get(i)).copied() else {
            return;
        };
        let tick = self.tick;
        let avatar = &mut self.avatars[index];
        if let Some(brain) = &mut avatar.brain {
            // Bots pick a default class every life, as Call of Duty's
            // bots do.
            avatar.class = class::bot_class(rng::hash(u32::from(avatar.id), tick));
            // And one perk of each tier.
            let (id, mut roll) = (u32::from(avatar.id), 0);
            avatar.class.perks = Perks::one_per_tier(|n| {
                roll += 1;
                rng::hash(id ^ roll << 8, tick) as usize % n
            });
            brain.on_spawn(point.yaw, tick);
        }
        let mut state = PlayerState::new(loadout_for(&avatar.class));
        state.combat = avatar.class.combat();
        state.perks = avatar.class.perks;
        if first {
            state.combat = state.combat.first_draw();
        }
        avatar.predicted = Predicted {
            state,
            position: point.position,
            on_floor: false,
        };
        avatar.yaw = point.yaw;
        avatar.pitch = 0.0;
        avatar.spawned_at = tick;
        avatar.respawn_in = self.respawn_delay;
        avatar.chatter.respawned();
        body::place(&mut avatar.parts, &self.params.movement, &avatar.predicted);
        self.send_event(id, GameEvent::Spawned { yaw: point.yaw });
    }

    /// The living players, for the spawn areas.
    fn spawn_area_men(&self) -> Vec<spawn_area::Man> {
        self.avatars
            .iter()
            .filter(|a| a.predicted.state.alive())
            .map(|a| spawn_area::Man {
                position: a.predicted.position,
                team: a.team,
            })
            .collect()
    }

    /// Tells the spawn areas what the teams fight over: the live hill or the
    /// flags. When it has just changed, both teams get their areas for it.
    fn update_spawn_areas(&mut self) {
        let goal = match self.game {
            Mode::Hardpoint => match self.zones.get(self.hardpoint.active) {
                Some(zone) => spawn_area::Goal::Hill(zone.center),
                None => return,
            },
            Mode::Domination => spawn_area::Goal::Flags(
                self.dom_points
                    .iter()
                    .zip(&self.dom.flags)
                    .map(|(point, flag)| (point.center, flag.owner))
                    .collect(),
            ),
            _ => return,
        };
        let men = self.spawn_area_men();
        let sides = [self.side_of(0), self.side_of(1)];
        self.spawn_areas
            .set_goal(&self.spawn_points, goal, &men, |team| {
                sides[usize::from(team.min(1))]
            });
    }

    /// The spawn point for the player at `index`: in their team's area where
    /// the map and mode have them, otherwise the one furthest from trouble.
    fn safest_spawn(&mut self, index: usize) -> Option<usize> {
        self.update_spawn_areas();
        let men = self.spawn_area_men();
        let me = &self.avatars[index];
        let mut threats: Vec<Threat> = self
            .avatars
            .iter()
            .filter(|a| a.id != me.id && a.predicted.state.alive())
            .map(|a| Threat {
                position: a.predicted.position,
                enemy: self.hostile(a, me),
            })
            .collect();
        // The fight is on the hill: keep spawns off it.
        if let Some(zone) = self.zones.get(self.hardpoint.active) {
            threats.extend((0..ZONE_SPAWN_THREATS).map(|_| Threat {
                position: zone.center,
                enemy: true,
            }));
        }
        // Domination: spawn behind the team's own flags, away from the enemy's.
        threats.extend(self.dom.spawn_threats(&self.dom_points, me.team));
        let eyes: Vec<Vector3> = self
            .avatars
            .iter()
            .filter(|a| self.hostile(a, me) && a.predicted.state.alive())
            .map(|a| {
                let movement = &a.predicted.state.movement;
                to_godot(a.predicted.position)
                    + Vector3::UP * movement.eye_height(&self.params.movement)
            })
            .collect();
        let deaths: Vec<Vec3> = self.recent_deaths.iter().map(|(_, p)| *p).collect();
        let mut space = self
            .base()
            .get_world_3d()
            .and_then(|world| world.get_direct_space_state());
        let points = &self.spawn_points;
        let mut seen = |i: usize| -> u32 {
            let Some(space) = &mut space else { return 0 };
            let feet = to_godot(points[i].position);
            eyes.iter()
                .filter(|eye| {
                    SPAWN_CHECK_HEIGHTS
                        .iter()
                        .any(|h| world_hit(space, **eye, feet + Vector3::UP * *h).is_none())
                })
                .count() as u32
        };
        let seed = rng::hash(u32::from(me.id), self.tick);
        let side = self.side_of(me.team);
        if let Some(point) = self.spawn_areas.pick(
            points,
            me.team,
            side,
            &men,
            &deaths,
            &self.spawn_rules,
            &mut seen,
            seed,
        ) {
            return Some(point);
        }
        tdm::choose_spawn(
            points,
            side,
            &threats,
            &deaths,
            &self.spawn_rules,
            seen,
            seed,
        )
    }

    /// Brings bots in or sends them off until the teams are full and even
    /// (`tdm::balance_bots`).
    fn balance_bots(&mut self) {
        let Some(skill) = Skill::parse(&self.bot_skill.to_string()) else {
            return;
        };
        if self.bots <= 0 {
            return;
        }
        let total = (self.bots as usize + 1).min(MAX_PLAYERS);
        while let Some(change) = tdm::balance_bots(self.team_counts(), total) {
            match change {
                BotChange::Leave(team) => {
                    let Some(id) = self
                        .avatars
                        .iter()
                        .filter(|a| a.bot && a.team == team)
                        .map(|a| a.id)
                        .max()
                    else {
                        return;
                    };
                    self.despawn_avatar(id);
                    self.broadcast_event(&GameEvent::Left { id });
                }
                BotChange::Join(_) => {
                    let Some(id) = (FIRST_BOT_ID..=u8::MAX)
                        .find(|id| !self.avatars.iter().any(|a| a.id == *id))
                    else {
                        return;
                    };
                    let brain = BotBrain::new(
                        skill,
                        rng::hash(u32::from(id), self.tick.wrapping_add(self.bot_seed as u32)),
                    );
                    let name = format!("Bot {}", id - FIRST_BOT_ID + 1);
                    self.spawn_avatar(id, true, &name, Class::default(), Some(brain));
                }
            }
            self.next_scoreboard = self.tick;
        }
    }

    /// Finds places in each Hardpoint zone and charge site that bots can
    /// stand on, by trying a grid of points on the navigation mesh: a zone's
    /// box also covers crates, machines, and other floors.
    fn find_standing_spots(&mut self) {
        let from = tdm::start_spawn(&self.spawn_points, 0, 0)
            .and_then(|i| self.spawn_points.get(i))
            .map_or(to_sim(self.spawn), |p| p.position);
        let zones: Vec<(Vec3, Vec3)> = self
            .zones
            .iter()
            .map(|z| (z.center, z.half_extents))
            .collect();
        let sites: Vec<(Vec3, Vec3)> = self
            .charge_sites
            .iter()
            .map(|s| (s.center, s.half_extents))
            .collect();
        let Some(navigation) = &mut self.navigation else {
            return;
        };
        let mut find = |boxes: &[(Vec3, Vec3)]| -> Vec<Vec<Vec3>> {
            boxes
                .iter()
                .map(|(center, half)| navigation.spots_in(*center, *half, from))
                .collect()
        };
        self.zone_spots = find(&zones);
        self.site_spots = find(&sites);
        for (zone, spots) in self.zones.iter().zip(&self.zone_spots) {
            if spots.is_empty() {
                godot_warn!("server: bots cannot walk to the zone {}", zone.name);
            }
        }
    }

    /// Finds the raised places that look onto the next zone or flag that has
    /// not been done: one a tick, since each takes thousands of rays.
    fn find_overlooks(&mut self) {
        let done = self.overlooks.len();
        let (center, marks): (Vec3, Vec<Vec3>) = if let Some(zone) = self.zones.get(done) {
            // The ways in: the ground round the zone, since most are indoors.
            let floor = Vec3::new(zone.center.x, zone.floor(), zone.center.z);
            let ring = (0..12).map(|i| {
                let (sin, cos) =
                    shooter_sim::fmath::sin_cos(i as f32 / 12.0 * std::f32::consts::TAU);
                let (x, z) = (zone.half_extents.x + 5.0, zone.half_extents.z + 5.0);
                floor + Vec3::new(cos * x, 0.0, sin * z)
            });
            (floor, ring.collect())
        } else if let Some(flag) = self.dom_points.get(done) {
            let floor = Vec3::new(flag.center.x, flag.floor(), flag.center.z);
            let ring = (0..8).map(|i| {
                let (sin, cos) =
                    shooter_sim::fmath::sin_cos(i as f32 / 8.0 * std::f32::consts::TAU);
                floor + Vec3::new(cos, 0.0, sin) * flag.radius * 0.7
            });
            (floor, std::iter::once(floor).chain(ring).collect())
        } else {
            return;
        };
        let from = tdm::start_spawn(&self.spawn_points, 0, 0)
            .and_then(|i| self.spawn_points.get(i))
            .map_or(to_sim(self.spawn), |p| p.position);
        let space = self
            .base()
            .get_world_3d()
            .and_then(|world| world.get_direct_space_state());
        let (Some(navigation), Some(mut space)) = (&mut self.navigation, space) else {
            return;
        };
        let _scope = profile::scope("server/overlooks");
        let found = navigation.overlooks(center, &marks, from, &mut space);
        self.overlooks.push(found);
    }

    /// The raised place bot `id` watches zone or flag `index` from, if there
    /// is one: the same one for as long as it watches.
    fn overlook(&self, index: usize, id: u8) -> Option<Vec3> {
        let places = self.overlooks.get(index)?;
        let pick = rng::hash(u32::from(id), index as u32) as usize % places.len().max(1);
        places.get(pick).copied()
    }

    fn despawn_avatar(&mut self, id: u8) {
        self.radar.forget(id);
        if let Some(index) = self.avatars.iter().position(|a| a.id == id) {
            let avatar = self.avatars.swap_remove(index);
            avatar.parts.body.upcast::<Node>().queue_free();
        }
    }

    /// Applies each player's inputs for this tick, then resolves the shots
    /// they fired. Shots fired in the same tick all count, so two players who
    /// fire at each other in the same tick can trade kills.
    fn simulate(&mut self) {
        let bot_world = profile::scope("server/simulate/bot world");
        let mut flags: Vec<(u8, Flag)> = Vec::new();
        let mut events = Vec::new();
        let mut shots = Vec::new();
        let mut strikes = Vec::new();
        let mut throws: Vec<Throw> = Vec::new();
        // Battle chatter from what players did this tick.
        let mut lines: Vec<(u8, Line)> = Vec::new();
        let mut fall_deaths = Vec::new();
        let mut respawns = Vec::new();
        let tick = self.tick;
        // What bots know about everyone this tick.
        let mut players: Vec<BotPlayer> = self
            .avatars
            .iter()
            .map(|a| BotPlayer {
                id: a.id,
                team: a.team,
                alive: a.predicted.state.alive(),
                feet: to_godot(a.predicted.position),
                velocity: a.predicted.state.movement.velocity,
                yaw: a.yaw,
                crouch: a.predicted.state.movement.crouch,
                lane: a.brain.as_ref().and_then(|b| b.lane()),
                perks: a.predicted.state.perks,
            })
            .collect();
        // Each team's own side, for bots' goals on the enemy's side.
        let mut team_spawns: [Vec<Vector3>; 2] = [Vec::new(), Vec::new()];
        for point in &self.spawn_points {
            if let Some(side) = point.team {
                for team in 0..tdm::TEAM_COUNT as Team {
                    if self.side_of(team) == side.min(1) {
                        team_spawns[usize::from(team)].push(to_godot(point.position));
                    }
                }
            }
        }
        let fighters: Vec<Fighter> = self
            .avatars
            .iter()
            .map(|a| Fighter {
                id: a.id,
                side: a.team,
                alive: a.predicted.state.alive(),
                spawned_at: a.spawned_at,
            })
            .collect();
        // Live grenades and smoke, for bots.
        let smoke_ticks = (equipment::SMOKE_SECONDS * TICK_RATE as f32) as Tick;
        self.smokes
            .retain(|smoke| tick.saturating_sub(smoke.popped) < smoke_ticks);
        let smokes: Vec<SmokeCloud> = self
            .smokes
            .iter()
            .map(|smoke| {
                let age = tick.saturating_sub(smoke.popped) as f32 * TICK_DT;
                SmokeCloud::popped(smoke.at, age)
            })
            .collect();
        let bot_grenades: Vec<BotGrenade> = self
            .grenades
            .live
            .iter()
            .map(|g| BotGrenade {
                kind: g.grenade.kind,
                position: to_godot(g.grenade.position),
            })
            .collect();
        let mut throw_checks = THROW_CHECKS_PER_TICK;
        // What each bot's minimap shows, as a player's would.
        let bot_radar: Vec<(u8, Vec<RadarDot>)> = self
            .avatars
            .iter()
            .filter(|a| a.brain.is_some() && a.predicted.state.alive())
            .map(|a| {
                let floor = a.predicted.position.y;
                let dots = self
                    .radar_view(a)
                    .iter()
                    .map(|b| {
                        let at = b.position();
                        (
                            b.id,
                            Vector3::new(at.x, floor, at.y),
                            tick.saturating_sub(b.age),
                        )
                    })
                    .collect();
                (a.id, dots)
            })
            .collect();
        self.update_snd_plan();
        let mut objectives = self.bot_objectives();
        self.scavenger_objectives(&mut objectives);
        let frozen = self.frozen();
        // Bots stop with the match: they stand as it ended.
        let over = matches!(self.match_state.phase, Phase::Ended { .. });
        // Planting and defusing hold the player still with the weapon away.
        let charge = self.charge;
        let charge_cx = ChargeContext {
            rules: &self.snd_rules,
            sites: &self.charge_sites,
            attackers: self.round.map_or(0, |r| r.attackers),
            live: self.round.is_some_and(|r| r.live()),
        };
        let respawning = self.respawns();
        let mut space = self
            .base()
            .get_world_3d()
            .and_then(|world| world.get_direct_space_state());
        drop(bot_world);
        let avatars = profile::scope("server/simulate/avatars");
        for avatar in &mut self.avatars {
            let inputs: Vec<(PlayerInput, Option<f64>, Link)> = if avatar.bot {
                let input = match (&mut avatar.brain, &mut self.navigation, &mut space) {
                    _ if over => PlayerInput {
                        yaw: avatar.yaw,
                        pitch: avatar.pitch,
                        ..Default::default()
                    }
                    .quantized(),
                    (Some(brain), Some(navigation), Some(space)) => {
                        let me = players
                            .iter()
                            .find(|p| p.id == avatar.id)
                            .copied()
                            .expect("every avatar is listed");
                        let mut world = BotWorld {
                            tick,
                            players: &players,
                            params: &self.params,
                            navigation,
                            space,
                            team_spawns: &team_spawns,
                            lanes: &self.bot_lanes,
                            grenades: &bot_grenades,
                            smoke_from: &mut self.smoke_from,
                            frags_out: &mut self.frags_out,
                            smokes: &smokes,
                            throw_checks: &mut throw_checks,
                            radar: bot_radar
                                .iter()
                                .find(|(id, _)| *id == avatar.id)
                                .map_or(&[], |(_, dots)| dots.as_slice()),
                        };
                        let objective = objectives
                            .iter()
                            .find(|(id, _)| *id == avatar.id)
                            .and_then(|(_, o)| *o);
                        let _think = profile::scope("server/simulate/avatars/bots think");
                        let input = brain.think(&me, &avatar.predicted, &mut world, objective);
                        // Bots that think later this tick see the lane this
                        // one just took.
                        if let Some(p) = players.iter_mut().find(|p| p.id == avatar.id) {
                            p.lane = brain.lane();
                        }
                        input
                    }
                    _ => bot_input(avatar, tick),
                };
                if let Some(probe) = &mut self.probe {
                    probe.on_input(avatar.id, tick, input);
                }
                vec![(input, None, Link::default())]
            } else {
                let Some(client) = self
                    .clients
                    .iter_mut()
                    .find(|c| c.player == Some(avatar.id))
                else {
                    continue;
                };
                flags.extend(
                    avatar
                        .watch
                        .on_tick(client.inputs.len(), tick)
                        .map(|f| (avatar.id, f)),
                );
                let link = Link {
                    rtt: Some((transport::round_trip_ms(&client.peer) / 1000.0) as f32),
                    stall: client.inputs.stall(),
                };
                let inputs: Vec<PlayerInput> = client.inputs.take().map(|(_, i)| i).collect();
                inputs
                    .into_iter()
                    .map(|input| {
                        if input.view_tick.is_some() {
                            client.view_tick = input.view_tick;
                        }
                        (input, client.view_tick, link)
                    })
                    .collect()
            };
            for (input, view_tick, link) in &inputs {
                let mut input = *input;
                if frozen {
                    input = input.held_still();
                }
                if self.forced_interact.contains(&avatar.id) {
                    input.interact = true;
                }
                if self.forced_fire.contains(&avatar.id) {
                    input.fire = true;
                }
                if self.forced_prone.contains(&avatar.id) {
                    // The button is a toggle: pressed every other tick until down.
                    let down = avatar.predicted.state.movement.stance
                        == shooter_sim::movement::Stance::Prone;
                    input.prone = !down && tick.is_multiple_of(2);
                }
                if let Some(charge) = &charge
                    && input.interact
                    && charge
                        .spot(&charge_cx, &charge_player(avatar, input.interact))
                        .is_some()
                {
                    input = input.using_charge();
                }
                avatar.interact = input.interact;
                // A pickup counts only from a rack in reach.
                if let Some(weapon) = input.pickup
                    && !(pickup_in_reach(avatar, &input, weapon, &self.params))
                {
                    input.pickup = None;
                }
                // A click between ticks may only aim somewhere the view
                // passed through since the last input; the client checked the
                // same way before predicting the shot.
                input.fire_aim = subtick::check(Some((avatar.yaw, avatar.pitch)), &input);
                // A player's lunge must point at an enemy they could see;
                // otherwise it would be a free dash. Bots aim theirs here.
                if let Some(offset) = input.lunge
                    && !avatar.bot
                    && !lunge_backed(
                        &self.lag,
                        tick,
                        (*view_tick, *link),
                        avatar,
                        offset,
                        &fighters,
                    )
                {
                    input.lunge = None;
                }
                let input = &input;
                events.clear();
                let movement = profile::scope("server/simulate/avatars/movement");
                body::tick(
                    &mut avatar.parts,
                    &self.params,
                    &mut avatar.predicted,
                    input,
                    &mut events,
                );
                drop(movement);
                avatar.yaw = input.yaw;
                avatar.watch.on_input(input.yaw, input.pitch);
                avatar.pitch = input.pitch;
                for event in &events {
                    match *event {
                        PlayerEvent::Combat(CombatEvent::Fired {
                            weapon,
                            yaw,
                            pitch,
                            shot,
                            ..
                        }) if weapon.def().rocket => {
                            // A rocket flies; it is no hitscan shot.
                            let p = &avatar.predicted;
                            let eye = to_godot(p.position)
                                + Vector3::UP * p.state.movement.eye_height(&self.params.movement);
                            throws.push(Throw {
                                owner: avatar.id,
                                shot,
                                kind: equipment::Kind::Rocket,
                                eye,
                                yaw,
                                pitch,
                                carrier: Vec3::ZERO,
                                fuse: equipment::ROCKET_FLIGHT,
                                dropped: false,
                                launcher: Some(weapon),
                            });
                        }
                        PlayerEvent::Combat(CombatEvent::Fired {
                            weapon,
                            yaw,
                            pitch,
                            aim_offset,
                            shot,
                            ..
                        }) => {
                            let p = &avatar.predicted;
                            let eye = to_godot(p.position)
                                + Vector3::UP * p.state.movement.eye_height(&self.params.movement);
                            shots.push(Shot {
                                shooter: avatar.id,
                                eye,
                                yaw,
                                pitch,
                                weapon,
                                aim_offset,
                                shot,
                                view_tick: *view_tick,
                                link: *link,
                            });
                        }
                        PlayerEvent::Combat(CombatEvent::MeleeStruck { weapon, shot, .. }) => {
                            let p = &avatar.predicted;
                            let eye = to_godot(p.position)
                                + Vector3::UP * p.state.movement.eye_height(&self.params.movement);
                            strikes.push(Melee {
                                attacker: avatar.id,
                                feet: p.position,
                                eye,
                                yaw: input.yaw,
                                weapon,
                                shot,
                                view_tick: *view_tick,
                                link: *link,
                            });
                        }
                        PlayerEvent::Combat(CombatEvent::Thrown {
                            kind,
                            yaw,
                            pitch,
                            fuse,
                            shot,
                        }) => {
                            match kind {
                                equipment::Kind::Frag => lines.push((avatar.id, Line::FragOut)),
                                equipment::Kind::Flash => {
                                    lines.push((avatar.id, Line::FlashbangOut))
                                }
                                _ => {}
                            }
                            let p = &avatar.predicted;
                            let eye = to_godot(p.position)
                                + Vector3::UP * p.state.movement.eye_height(&self.params.movement);
                            throws.push(Throw {
                                owner: avatar.id,
                                shot,
                                kind,
                                eye,
                                yaw,
                                pitch,
                                carrier: p.state.movement.velocity,
                                fuse,
                                dropped: false,
                                launcher: None,
                            });
                        }
                        PlayerEvent::GrenadeDropped { kind, fuse, shot } => {
                            let p = &avatar.predicted;
                            throws.push(Throw {
                                owner: avatar.id,
                                shot,
                                kind,
                                eye: to_godot(p.position) + Vector3::UP * 0.4,
                                yaw: input.yaw,
                                pitch: 0.0,
                                carrier: p.state.movement.velocity * 0.5,
                                fuse,
                                dropped: true,
                                launcher: None,
                            });
                        }
                        PlayerEvent::Combat(CombatEvent::ReloadStarted { .. }) => {
                            lines.push((avatar.id, Line::Reloading));
                        }
                        // Only falls kill inside the step; shots are resolved below.
                        PlayerEvent::Died => fall_deaths.push(avatar.id),
                        _ => {}
                    }
                }
            }
            avatar.score.tick(TICK_DT);
            let clock = profile::scope("server/simulate/avatars/body clock");
            avatar.clock.tick(&body_state(avatar), TICK_DT);
            drop(clock);
            if avatar.bot {
                let combat = &mut avatar.predicted.state.combat;
                if combat.weapon().magazine == 0 && combat.weapon().reserve == 0 {
                    combat.refill_ammo(&mut Vec::new());
                }
            }
            if avatar.predicted.state.alive() || !respawning {
                avatar.respawn_in = self.respawn_delay;
            } else {
                avatar.respawn_in -= TICK_DT;
                if avatar.respawn_in <= 0.0 {
                    respawns.push(avatar.id);
                }
            }
        }
        drop(avatars);
        let deaths = profile::scope("server/simulate/deaths and respawns");
        for id in fall_deaths {
            self.record_death(id);
        }
        for id in respawns {
            self.respawn(id, None, false);
        }
        drop(deaths);
        let rest = profile::scope("server/simulate/shots and grenades");
        for shot in &shots {
            // Unsuppressed fire shows on enemy minimaps where it was fired.
            self.radar
                .fired(shot.shooter, to_sim(shot.eye), shot.weapon, self.tick);
        }
        for shot in shots {
            self.resolve_shot(&shot);
        }
        for strike in strikes {
            self.resolve_melee(&strike);
        }
        self.update_grenades(throws);
        drop(rest);
        for (id, line) in lines {
            self.say(id, line);
        }
        self.warn_of_grenades();
        for (id, flag) in flags {
            self.log_flag(id, flag);
        }
    }

    /// Adds this tick's throws, flies every grenade, and sets off the ones
    /// whose fuse ran out.
    fn update_grenades(&mut self, throws: Vec<Throw>) {
        if throws.is_empty() && self.grenades.live.is_empty() {
            return;
        }
        let Some(mut space) = self
            .base()
            .get_world_3d()
            .and_then(|world| world.get_direct_space_state())
        else {
            return;
        };
        for throw in throws {
            if let Some(launcher) = throw.launcher {
                self.grenades.launch(
                    &mut space,
                    Some(throw.owner),
                    throw.shot,
                    launcher,
                    throw.eye,
                    (throw.yaw, throw.pitch),
                );
            } else if throw.dropped {
                self.grenades.add(LiveGrenade {
                    owner: Some(throw.owner),
                    shot: throw.shot,
                    grenade: equipment::Grenade::dropped(
                        throw.kind,
                        to_sim(throw.eye),
                        throw.carrier,
                        throw.fuse,
                    ),
                    weapon: None,
                    struck: None,
                });
            } else {
                self.grenades.throw(
                    &mut space,
                    Some(throw.owner),
                    throw.shot,
                    throw.kind,
                    throw.eye,
                    (throw.yaw, throw.pitch),
                    throw.carrier,
                    throw.fuse,
                );
            }
        }
        // Rockets go off on the players they meet (the map stops them in
        // the step).
        let bodies: Vec<(u8, Vec3)> = self
            .avatars
            .iter()
            .filter(|a| a.predicted.state.alive())
            .map(|a| (a.id, a.predicted.position))
            .collect();
        self.grenades.strike_bodies(&bodies, TICK_DT);
        let outcome = self.grenades.step(&mut space, TICK_DT);
        for blast in outcome.blasts {
            self.resolve_grenade(&mut space, &blast);
        }
    }

    /// A grenade goes off: everyone sees it, and every body the blast can
    /// see within its radius takes damage by distance. No friendly fire, but
    /// a thrower's own grenade hurts them. Kills count as the thrower's.
    fn resolve_grenade(&mut self, space: &mut Gd<PhysicsDirectSpaceState3D>, blast: &LiveGrenade) {
        let kind = blast.grenade.kind;
        let at = blast.grenade.position;
        self.broadcast_event(&GameEvent::Blast {
            owner: blast.owner,
            shot: blast.shot,
            kind,
            at,
        });
        match kind {
            equipment::Kind::Flash => self.flash_bots(space, at),
            equipment::Kind::Smoke => self.smokes.push(HangingSmoke {
                owner: blast.owner,
                shot: blast.shot,
                at,
                popped: self.tick,
            }),
            equipment::Kind::Frag | equipment::Kind::Rocket => {}
        }
        if !self.attacks_hurt() {
            return;
        }
        let attacker = blast
            .owner
            .filter(|id| self.avatars.iter().any(|a| a.id == *id));
        let attacker_side =
            attacker.and_then(|id| self.avatars.iter().find(|a| a.id == id).map(|a| a.team));
        let center = to_godot(at);
        let radius = equipment::blast_radius(kind);
        let mut victims: Vec<(u8, f32, f32)> = Vec::new();
        for avatar in &self.avatars {
            if !avatar.predicted.state.alive() {
                continue;
            }
            let own = Some(avatar.id) == attacker;
            if !own
                && attacker_side.is_some_and(|side| side == avatar.team)
                && !self.rules.friendly_fire
            {
                continue;
            }
            let feet = to_godot(avatar.predicted.position);
            let chest = feet + Vector3::UP * EXPLOSION_TARGET_HEIGHT;
            let distance = center.distance_to(chest);
            if distance > radius || !grenades::blast_reaches(space, center, feet) {
                continue;
            }
            // Flak Jacket lets through a share of explosive damage.
            // A rocket's direct hit is an impact: Flak Jacket does not save
            // its target (Black Ops 2: only a direct impact kills through it).
            let scale = if blast.struck == Some(avatar.id) {
                1.0
            } else {
                avatar.predicted.state.perks.explosive_scale()
            };
            let damage = equipment::blast_damage(kind, distance) * scale;
            if damage > 0.0 {
                victims.push((avatar.id, distance, damage));
            }
        }
        // The weapon the thrower holds names nothing in the feed; the grenade
        // does. A rocket's kill is its launcher's, as Black Ops 2's feed
        // shows the launcher.
        let weapon = blast.weapon.unwrap_or_else(|| {
            attacker
                .and_then(|id| self.avatars.iter().find(|a| a.id == id))
                .map_or_else(default_primary, |a| a.predicted.state.combat.weapon().id)
        });
        let cause = if blast.weapon.is_some() {
            protocol::KillCause::Weapon
        } else {
            protocol::KillCause::Equipment(kind)
        };
        let attacker_team =
            attacker.and_then(|id| self.avatars.iter().find(|a| a.id == id).map(|a| a.team));
        let scoring = self.match_state.scoring();
        let mut kills = Vec::new();
        for (id, distance, damage) in victims {
            // Hurt by a teammate: nothing is earned, and a bot does not turn
            // on them.
            let teamkill = attacker.is_some_and(|attacker| self.teammates(attacker, id));
            let Some(victim) = self.avatars.iter_mut().find(|a| a.id == id) else {
                continue;
            };
            let health = victim.predicted.state.health;
            let killed =
                player::apply_damage(&mut victim.predicted.state, damage, false, &mut Vec::new());
            let travel = victim.predicted.position - at;
            victim.hits = victim.hits.wrapping_add(1);
            victim.hit_heading = protocol::heading_to_u8(travel.x, travel.z);
            victim.hit_part =
                protocol::HitPart::new(Some(shooter_sim::hitbox::CHEST_SHAPE as u8), damage, false)
                    .to_u8();
            if let Some(attacker) = attacker.filter(|_| !teamkill)
                && let Some(brain) = &mut victim.brain
            {
                brain.on_hurt(attacker, center, self.tick);
            }
            self.credit_damage(attacker, id, damage, health);
            let attacker_health = self.health_of(attacker);
            self.send_event(
                id,
                GameEvent::Hurt {
                    attacker: attacker.unwrap_or(u8::MAX),
                    from: at,
                    damage,
                    killed,
                    attacker_health,
                },
            );
            if let Some(attacker) = attacker.filter(|a| *a != id) {
                self.send_event(
                    attacker,
                    GameEvent::Hit {
                        victim: id,
                        shot: blast.shot,
                        damage,
                        headshot: false,
                        killed,
                    },
                );
            }
            if !killed {
                continue;
            }
            let credited = attacker.filter(|attacker| *attacker != id);
            self.broadcast_event(&GameEvent::Kill {
                killer: credited.unwrap_or(id),
                victim: id,
                weapon,
                headshot: false,
                cause,
            });
            self.note_kill(KillRecord {
                killer: credited.unwrap_or(id),
                victim: id,
                tick: self.tick,
                rewind: 0,
                weapon,
                cause,
                headshot: false,
            });
            self.record_death(id);
            if credited.is_some() && !teamkill {
                kills.push(Kill {
                    distance,
                    headshot: false,
                });
            }
            let victim_team = self.avatars.iter().find(|a| a.id == id).map(|a| a.team);
            let end = match self.game {
                Mode::TeamDeathmatch => victim_team.and_then(|victim_team| {
                    self.match_state
                        .on_kill(&self.rules, credited.and(attacker_team), victim_team)
                }),
                _ => None,
            };
            if let Some(end) = end {
                self.on_transition(end);
            } else {
                self.broadcast_match();
            }
        }
        if !kills.is_empty() && scoring {
            let rules = self.score_rules;
            if let Some(attacker) = attacker
                && let Some(thrower) = self.avatars.iter_mut().find(|a| a.id == attacker)
            {
                let awards = thrower.score.on_shot_kills(&rules, &kills);
                let totals = thrower.score.totals();
                self.send_event(attacker, GameEvent::Score { awards, totals });
            }
        }
    }

    /// A flashbang at `at` blinds every bot whose eyes can see it, by
    /// distance and how squarely it faces it, as it does players
    /// (`FpsPlayer::flash_me`). One ray per bot in range.
    fn flash_bots(&mut self, space: &mut Gd<PhysicsDirectSpaceState3D>, at: Vec3) {
        let flash = to_godot(at) + Vector3::UP * equipment::BLAST_LIFT;
        let movement = self.params.movement;
        let tick = self.tick;
        for avatar in &mut self.avatars {
            let Some(brain) = &mut avatar.brain else {
                continue;
            };
            if !avatar.predicted.state.alive() {
                continue;
            }
            let eye = to_godot(avatar.predicted.position)
                + Vector3::UP * avatar.predicted.state.movement.eye_height(&movement);
            let to = flash - eye;
            if to.length() >= equipment::FLASH_RANGE || !grenades::clear_line(space, eye, flash) {
                continue;
            }
            let view = brain.view();
            let forward = to_godot(shooter_sim::look::view_direction(view.x, view.y));
            let amount = equipment::flash_amount(to.length(), forward.dot(to.normalized_or_zero()));
            if amount > 0.02 {
                // Tactical Mask halves how long it lasts.
                brain.on_flashed(amount, avatar.predicted.state.perks.flash_scale(), tick);
            }
        }
    }

    /// Whether attacks hurt anyone right now: not while a match counts down
    /// or shows its results, nor outside a round's live play.
    fn attacks_hurt(&self) -> bool {
        !matches!(
            self.match_state.phase,
            Phase::Countdown | Phase::Ended { .. }
        ) && !self.round.is_some_and(|r| !r.live())
    }

    /// Checks one knife strike against the other players as the attacker
    /// saw them: the nearest enemy in reach in front of them, with no wall
    /// between. A strike that connects kills.
    fn resolve_melee(&mut self, strike: &Melee) {
        let Some(attacker) = self.avatars.iter().find(|a| a.id == strike.attacker) else {
            return;
        };
        if attacker.bot && attacker.brain.is_none() && !self.bots_deal_damage {
            return;
        }
        if !self.attacks_hurt() {
            return;
        }
        let side = attacker.team;
        let Some(mut space) = attacker
            .parts
            .body
            .get_world_3d()
            .and_then(|world| world.get_direct_space_state())
        else {
            return;
        };
        let rewind = self
            .lag
            .rewind_target_for(self.tick, strike.view_tick, strike.link);
        let candidates: Vec<(u8, Vec3)> = self
            .avatars
            .iter()
            .filter(|a| {
                a.id != strike.attacker
                    && self.can_hurt(side, a)
                    && a.predicted.state.alive()
                    && f64::from(a.spawned_at) <= rewind
            })
            .filter_map(|a| {
                let sample = self.lag.sample(a.id, rewind)?;
                sample.alive.then_some((a.id, sample.position))
            })
            .collect();
        let Some((victim, feet)) = melee::pick(
            strike.feet,
            strike.yaw,
            melee::REACH + melee::SERVER_SLACK,
            melee::STRIKE_CONE_DEGREES,
            candidates,
        ) else {
            return;
        };
        // No knifing through walls: the eye must see the victim's chest.
        let chest = to_godot(feet) + Vector3::UP * melee::CHEST_HEIGHT;
        if world_hit(&mut space, strike.eye, chest).is_some() {
            return;
        }
        let hit = TargetHit {
            id: victim,
            damage: melee::DAMAGE,
            headshot: false,
            distance: strike.eye.distance_to(chest),
            direction: (feet - strike.feet).normalize_or_zero(),
            part: shooter_sim::hitbox::CHEST_SHAPE as u8,
        };
        let attack = Attack {
            attacker: strike.attacker,
            eye: strike.eye,
            weapon: strike.weapon,
            shot: strike.shot,
            melee: true,
            rewind: rewind_ticks(self.tick, rewind),
        };
        self.apply_hits(&attack, &[hit]);
    }

    /// Checks one shot against the map now and the other players as the
    /// shooter saw them, then applies its damage.
    fn resolve_shot(&mut self, shot: &Shot) {
        let Some(shooter) = self.avatars.iter().find(|a| a.id == shot.shooter) else {
            return;
        };
        if shooter.bot && shooter.brain.is_none() && !self.bots_deal_damage {
            return;
        }
        // Nobody gets hurt while a match counts down or shows its results,
        // or outside a round's live play.
        if matches!(
            self.match_state.phase,
            Phase::Countdown | Phase::Ended { .. }
        ) || self.round.is_some_and(|r| !r.live())
        {
            return;
        }
        let shooter_side = shooter.team;
        let Some(shooter) = self.avatars.iter().find(|a| a.id == shot.shooter) else {
            return;
        };
        let Some(mut space) = shooter
            .parts
            .body
            .get_world_3d()
            .and_then(|world| world.get_direct_space_state())
        else {
            return;
        };
        let def = shot.weapon.def();
        let origin = to_sim(shot.eye);
        let pellets: Vec<Pellet> = (0..def.pellets)
            .map(|pellet| {
                let offset =
                    shot.aim_offset + weapon::pellet_offset(shot.weapon, shot.shot, pellet);
                let direction = player::aim_direction(shot.yaw, shot.pitch, offset).normalize();
                // Walls do not move, so they are tested in the present. The
                // pellet may go on through thin ones, weaker.
                let path = penetration::trace(
                    &mut space,
                    shot.eye,
                    to_godot(direction),
                    def.range,
                    WORLD_LAYER,
                    &Array::new(),
                    def.penetration,
                );
                let mut pellet = Pellet::new(origin, direction, shot.eye.distance_to(path.end));
                let mut scale = 1.0;
                let mut walls = pellet.walls.iter_mut();
                for hit in &path.hits {
                    if hit.damage_scale < scale
                        && let Some(wall) = walls.next()
                    {
                        scale = hit.damage_scale;
                        *wall = (shot.eye.distance_to(hit.position), scale);
                    }
                }
                pellet
            })
            .collect();
        let rewind = self
            .lag
            .rewind_target_for(self.tick, shot.view_tick, shot.link);
        let tick = self.tick;
        let stretched = self
            .lag
            .view_tick_unexplained(tick, shot.view_tick, shot.link);
        let flag = self
            .avatars
            .iter_mut()
            .find(|a| a.id == shot.shooter)
            .and_then(|a| a.watch.on_shot(stretched, tick));
        if let Some(flag) = flag {
            self.log_flag(shot.shooter, flag);
        }
        let targets: Vec<Target> = self
            .avatars
            .iter()
            // Without friendly fire, bullets pass through teammates.
            .filter(|a| {
                a.id != shot.shooter
                    && self.can_hurt(shooter_side, a)
                    && a.predicted.state.alive()
                    && f64::from(a.spawned_at) <= rewind
            })
            .filter_map(|a| {
                let pose = self.lag.sample(a.id, rewind)?.hitbox_pose()?;
                Some(Target { id: a.id, pose })
            })
            .collect();
        if self
            .client_of(shot.shooter)
            .is_some_and(|c| c.debug_rewound)
        {
            let poses = targets.iter().map(|t| (t.id, t.pose)).collect();
            self.send_event(
                shot.shooter,
                GameEvent::Rewound {
                    shot: shot.shot,
                    tick: rewind,
                    poses,
                },
            );
        }

        let hits = lag::resolve_shot(def, &pellets, &targets);
        let attack = Attack {
            attacker: shot.shooter,
            eye: shot.eye,
            weapon: shot.weapon,
            shot: shot.shot,
            melee: false,
            rewind: rewind_ticks(self.tick, rewind),
        };
        if !hits.is_empty() {
            let tick = self.tick;
            let flag = self
                .avatars
                .iter_mut()
                .find(|a| a.id == shot.shooter)
                .and_then(|a| a.watch.on_hit(tick));
            if let Some(flag) = flag {
                self.log_flag(shot.shooter, flag);
            }
        }
        // The match report's accuracy: a trigger pull that touched an enemy.
        let hit = hits.iter().any(|h| !self.teammates(shot.shooter, h.id));
        if self.match_state.scoring()
            && let Some(shooter) = self.avatars.iter_mut().find(|a| a.id == shot.shooter)
        {
            shooter.score.on_shot(hit);
        }
        self.apply_hits(&attack, &hits);
    }

    /// Counts a hit's damage for the match report: what it took off an enemy
    /// who had `health` left, in a match.
    fn credit_damage(&mut self, attacker: Option<u8>, victim: u8, damage: f32, health: f32) {
        let Some(attacker) = attacker.filter(|a| *a != victim) else {
            return;
        };
        if !self.match_state.scoring() || self.teammates(attacker, victim) {
            return;
        }
        if let Some(avatar) = self.avatars.iter_mut().find(|a| a.id == attacker) {
            avatar.score.on_damage(damage, health);
        }
    }

    /// A player's health for the death card (0 for nobody, or the dead).
    fn health_of(&self, id: Option<u8>) -> u8 {
        self.avatars
            .iter()
            .find(|a| Some(a.id) == id)
            .map_or(0, |a| {
                a.predicted.state.health.clamp(0.0, 255.0).ceil() as u8
            })
    }

    /// Applies the hits decided for one attack (a shot's pellets or a knife
    /// strike): damage, hit and kill events, the mode's rules, and score.
    fn apply_hits(&mut self, attack: &Attack, hits: &[TargetHit]) {
        let Some(attacker) = self.avatars.iter().find(|a| a.id == attack.attacker) else {
            return;
        };
        let shooter_team = attacker.team;
        let origin = to_sim(attack.eye);
        // Whether this attack scores, decided before its kills can end the match.
        let scoring = self.match_state.scoring();
        let mut kills = Vec::new();
        let mut objective_kills = Vec::new();
        for hit in hits {
            let Some(victim) = self.avatars.iter_mut().find(|a| a.id == hit.id) else {
                continue;
            };
            let health = victim.predicted.state.health;
            let killed = player::apply_damage(
                &mut victim.predicted.state,
                hit.damage,
                false,
                &mut Vec::new(),
            );
            if let Some(brain) = &mut victim.brain
                && victim.team != shooter_team
            {
                brain.on_hurt(attack.attacker, attack.eye, self.tick);
            }
            let travel = victim.predicted.position - origin;
            victim.hits = victim.hits.wrapping_add(1);
            victim.hit_heading = protocol::heading_to_u8(travel.x, travel.z);
            victim.hit_part =
                protocol::HitPart::new(Some(hit.part), hit.damage, attack.melee).to_u8();
            self.credit_damage(Some(attack.attacker), hit.id, hit.damage, health);
            let attacker_health = self.health_of(Some(attack.attacker));
            self.send_event(
                attack.attacker,
                GameEvent::Hit {
                    victim: hit.id,
                    shot: attack.shot,
                    damage: hit.damage,
                    headshot: hit.headshot,
                    killed,
                },
            );
            self.send_event(
                hit.id,
                GameEvent::Hurt {
                    attacker: attack.attacker,
                    from: origin,
                    damage: hit.damage,
                    killed,
                    attacker_health,
                },
            );
            let teamkill = self.teammates(attack.attacker, hit.id);
            if killed && !teamkill {
                kills.push(Kill {
                    distance: hit.distance,
                    headshot: hit.headshot,
                });
            }
            if killed {
                let cause = if attack.melee {
                    protocol::KillCause::Knife
                } else {
                    protocol::KillCause::Weapon
                };
                self.broadcast_event(&GameEvent::Kill {
                    killer: attack.attacker,
                    victim: hit.id,
                    weapon: attack.weapon,
                    headshot: hit.headshot,
                    cause,
                });
                self.note_kill(KillRecord {
                    killer: attack.attacker,
                    victim: hit.id,
                    tick: self.tick,
                    rewind: attack.rewind,
                    weapon: attack.weapon,
                    cause,
                    headshot: hit.headshot,
                });
                self.record_death(hit.id);
                let victim = self
                    .avatars
                    .iter()
                    .find(|a| a.id == hit.id)
                    .map(|a| (a.team, a.predicted.position));
                if let Some((_, victim_feet)) = victim.filter(|_| !teamkill)
                    && let Some(zone) = self.zones.get(self.hardpoint.active)
                    && let Some(shooter_feet) = self
                        .avatars
                        .iter()
                        .find(|a| a.id == attack.attacker)
                        .map(|a| a.predicted.position)
                    && let Some(award) = self.hardpoint.objective_kill(
                        &self.hardpoint_rules,
                        zone,
                        shooter_team,
                        shooter_feet,
                        victim_feet,
                    )
                {
                    objective_kills.push(award);
                }
                if let Some((_, victim_feet)) = victim.filter(|_| !teamkill)
                    && !self.dom_points.is_empty()
                    && let Some(shooter_feet) = self
                        .avatars
                        .iter()
                        .find(|a| a.id == attack.attacker)
                        .map(|a| a.predicted.position)
                    && let Some(award) = self.dom.objective_kill(
                        &self.dom_rules,
                        &self.dom_points,
                        shooter_team,
                        shooter_feet,
                        victim_feet,
                    )
                {
                    objective_kills.push(award);
                }
                let victim_team = victim.map(|(team, _)| team);
                let end = match self.game {
                    // Search and Destroy scores rounds, not kills (`update_round`).
                    Mode::SearchAndDestroy => None,
                    Mode::TeamDeathmatch => victim_team.and_then(|victim_team| {
                        self.match_state
                            .on_kill(&self.rules, Some(shooter_team), victim_team)
                    }),
                    // Only holding the zone (or the flags) scores for the team.
                    Mode::Hardpoint | Mode::Domination => None,
                };
                if let Some(end) = end {
                    self.on_transition(end);
                } else {
                    self.broadcast_match();
                }
            }
        }
        // Points only count in a match, not in the lobby's warm-up. The kill
        // that ends a match still counts.
        if !kills.is_empty() && scoring {
            let rules = self.score_rules;
            let Some(shooter) = self.avatars.iter_mut().find(|a| a.id == attack.attacker) else {
                return;
            };
            let mut awards = shooter.score.on_shot_kills(&rules, &kills);
            let (zone_points, flag_points) = (
                self.hardpoint_rules.objective_kill_points,
                self.dom_rules.objective_kill_points,
            );
            awards.extend(objective_kills.into_iter().map(|award| {
                let points = match award {
                    Award::DominationDefend | Award::DominationAssault => flag_points,
                    _ => zone_points,
                };
                shooter.score.award(award, points)
            }));
            let totals = shooter.score.totals();
            self.send_event(attack.attacker, GameEvent::Score { awards, totals });
        }
    }

    /// Applies one explosion on the server: distance falloff, obstruction by
    /// the map, teammates only with friendly fire on (self-damage always counts), kill credit, and
    /// the same scoring paths as gunfire.
    fn resolve_explosion(&mut self, blast: &Blast, cause: protocol::KillCause) {
        if matches!(
            self.match_state.phase,
            Phase::Countdown | Phase::Ended { .. }
        ) {
            return;
        }
        if !(blast.radius.is_finite() && blast.radius > 0.0)
            || !(blast.damage.is_finite() && blast.damage > 0.0)
            || !blast.position.is_finite()
        {
            return;
        }
        let attacker = blast
            .attacker
            .filter(|id| self.avatars.iter().any(|a| a.id == *id));
        let attacker_team =
            attacker.and_then(|id| self.avatars.iter().find(|a| a.id == id).map(|a| a.team));
        let Some(mut space) = self
            .base()
            .get_world_3d()
            .and_then(|world| world.get_direct_space_state())
        else {
            return;
        };
        let origin = to_godot(blast.position);
        let mut victims: Vec<(u8, f32, f32)> = Vec::new();
        for avatar in &self.avatars {
            if !avatar.predicted.state.alive() {
                continue;
            }
            let self_hit = Some(avatar.id) == attacker;
            // Without friendly fire teammates are spared, but the player who
            // set it off can hurt themselves.
            if !self_hit
                && attacker_team.is_some_and(|team| team == avatar.team)
                && !self.rules.friendly_fire
            {
                continue;
            }
            let chest = to_godot(avatar.predicted.position) + Vector3::UP * EXPLOSION_TARGET_HEIGHT;
            let distance = origin.distance_to(chest);
            if distance > blast.radius {
                continue;
            }
            let blocked = world_hit(&mut space, origin, chest)
                .is_some_and(|hit| origin.distance_to(hit) + BLAST_CLEARANCE < distance);
            if blocked {
                continue;
            }
            let damage =
                blast.damage + (blast.outer_damage - blast.damage) * (distance / blast.radius);
            if damage > 0.0 {
                victims.push((avatar.id, distance, damage));
            }
        }

        let weapon = default_primary();
        self.hurt_players(
            attacker,
            attacker_team,
            blast.position,
            victims,
            weapon,
            cause,
        );
    }

    /// Applies one blast's damage to `victims` (each
    /// player's id, distance, and damage): hurt events, kills credited to
    /// `attacker` (on `attacker_team`) with `weapon` and `cause`, the
    /// mode's rules, and the attacker's points.
    fn hurt_players(
        &mut self,
        attacker: Option<u8>,
        attacker_team: Option<Team>,
        from: Vec3,
        victims: Vec<(u8, f32, f32)>,
        weapon: WeaponId,
        cause: protocol::KillCause,
    ) {
        let scoring = self.match_state.scoring();
        let mut kills = Vec::new();
        for (id, distance, damage) in victims {
            let Some(victim) = self.avatars.iter_mut().find(|a| a.id == id) else {
                continue;
            };
            let health = victim.predicted.state.health;
            let killed =
                player::apply_damage(&mut victim.predicted.state, damage, false, &mut Vec::new());
            if let Some(attacker) = attacker
                && attacker_team != Some(victim.team)
                && let Some(brain) = &mut victim.brain
            {
                brain.on_hurt(attacker, to_godot(from), self.tick);
            }
            self.credit_damage(attacker, id, damage, health);
            let attacker_health = self.health_of(attacker);
            self.send_event(
                id,
                GameEvent::Hurt {
                    // Blasts with no player behind them use an id no roster
                    // has; the HUD only uses the damage and direction.
                    attacker: attacker.unwrap_or(u8::MAX),
                    from: from,
                    damage,
                    killed,
                    attacker_health,
                },
            );
            if killed {
                let teamkill = attacker.is_some_and(|attacker| self.teammates(attacker, id));
                let credited = attacker.filter(|attacker| *attacker != id);
                self.broadcast_event(&GameEvent::Kill {
                    killer: credited.unwrap_or(id),
                    victim: id,
                    weapon,
                    headshot: false,
                    cause,
                });
                self.note_kill(KillRecord {
                    killer: credited.unwrap_or(id),
                    victim: id,
                    tick: self.tick,
                    rewind: 0,
                    weapon,
                    cause,
                    headshot: false,
                });
                self.record_death(id);
                if credited.is_some() && !teamkill {
                    kills.push(Kill {
                        distance,
                        headshot: false,
                    });
                }
                let victim_team = self.avatars.iter().find(|a| a.id == id).map(|a| a.team);
                let killer_team = credited.and(attacker_team);
                // Only Team Deathmatch scores kills for the team, as with
                // shots and grenades: Search and Destroy scores rounds,
                // Hardpoint the zone, Domination the flags.
                let end = match self.game {
                    Mode::TeamDeathmatch => victim_team.and_then(|victim_team| {
                        self.match_state
                            .on_kill(&self.rules, killer_team, victim_team)
                    }),
                    _ => None,
                };
                if let Some(end) = end {
                    self.on_transition(end);
                } else {
                    self.broadcast_match();
                }
            }
        }
        // Points only count in a match, and only for a credited attacker. The
        // kill that ends a match still counts.
        if !kills.is_empty() && scoring {
            let rules = self.score_rules;
            if let Some(attacker) = attacker
                && let Some(shooter) = self.avatars.iter_mut().find(|a| a.id == attacker)
            {
                let awards = shooter.score.on_shot_kills(&rules, &kills);
                let totals = shooter.score.totals();
                self.send_event(attacker, GameEvent::Score { awards, totals });
            }
        }
    }

    /// A kill happened: remembers it for the killcam that ends a round or
    /// the match, and calls the victim's bot teammates to trade it.
    fn note_kill(&mut self, record: KillRecord) {
        let teamkill = self.teammates(record.killer, record.victim);
        if self.round.is_some_and(|r| r.live()) && !teamkill {
            self.round_record.on_kill(record.killer, record.victim);
        }
        if self.match_state.phase == Phase::Playing && record.killer != record.victim {
            self.last_kill = Some(record);
        }
        if teamkill || record.killer == record.victim {
            return;
        }
        let place = |id: u8| {
            self.avatars
                .iter()
                .find(|a| a.id == id)
                .map(|a| (a.team, to_godot(a.predicted.position)))
        };
        let (Some((_, killer)), Some((team, fell))) = (place(record.killer), place(record.victim))
        else {
            return;
        };
        let tick = self.tick;
        for mate in self.avatars.iter_mut().filter(|a| a.team == team) {
            let near = to_godot(mate.predicted.position).distance_to(fell) < TRADE_RANGE;
            if near && let Some(brain) = &mut mate.brain {
                brain.on_teammate_killed(killer, tick);
            }
        }
    }

    /// Sends everyone the killcam of the latest kill to end a round or the
    /// match, if it is recent enough to replay, and keeps the round's end
    /// (or the results) up until it has played.
    fn play_ending_killcam(&mut self, kind: killcam::Kind) {
        let Some(killcam) = killcam::ending_killcam(self.last_kill.take(), kind, self.tick) else {
            return;
        };
        let seconds = killcam::ending_seconds(&killcam);
        if let Some(round) = &mut self.round
            && matches!(round.phase, RoundPhase::Over { .. })
            && kind == killcam::Kind::Round
        {
            round.time_left = round.time_left.max(seconds);
        }
        if kind == killcam::Kind::Final {
            // The results stay up as long as usual once it has played.
            self.match_state.time_left += seconds;
        }
        self.broadcast_event(&GameEvent::Killcam(killcam));
    }

    /// Scavenger: packs that lay too long go, and an enemy with the perk who
    /// walks over one takes it and is resupplied (`scavenger::resupply`, up
    /// to what their class started with).
    fn update_scavenger(&mut self) {
        for pack in self.scavenger.expire(self.tick) {
            self.broadcast_event(&GameEvent::Scavenger(ScavengerEvent::Gone { id: pack.id }));
        }
        if self.scavenger.all().is_empty() {
            return;
        }
        let takers: Vec<scavenger::Taker> = self
            .avatars
            .iter()
            .map(|a| scavenger::Taker {
                id: a.id,
                side: a.team,
                feet: a.predicted.position,
                perks: a.predicted.state.perks,
                alive: a.predicted.state.alive(),
            })
            .collect();
        for (pack, by) in self.scavenger.take(&takers) {
            if let Some(avatar) = self.avatars.iter_mut().find(|a| a.id == by) {
                let class = avatar.class;
                scavenger::resupply(
                    &mut avatar.predicted.state.combat,
                    class.lethals,
                    class.tacticals,
                );
            }
            self.broadcast_event(&GameEvent::Scavenger(ScavengerEvent::Taken {
                id: pack.id,
                by,
            }));
        }
    }

    /// Counts a death and tells the player their new totals.
    fn record_death(&mut self, id: u8) {
        let tick = self.tick;
        let scoring = self.match_state.scoring();
        let Some(avatar) = self.avatars.iter().find(|a| a.id == id) else {
            return;
        };
        let (at, side) = (avatar.predicted.position, avatar.team);
        let team = avatar.team;
        self.recent_deaths.push_back((tick, at));
        self.radar.forget(id);
        if self.round.is_some() {
            self.snd_plan.on_death(team, at, tick);
        }
        self.next_scoreboard = tick;
        // Everyone leaves a Scavenger pack, for their enemies with the perk.
        let (pack, pushed_out) = self.scavenger.drop_pack(at, id, side, tick);
        if let Some(old) = pushed_out {
            self.broadcast_event(&GameEvent::Scavenger(ScavengerEvent::Gone { id: old.id }));
        }
        self.broadcast_event(&GameEvent::Scavenger(ScavengerEvent::Dropped {
            id: pack.id,
            at: pack.at,
            dropped_by: id,
        }));
        let Some(avatar) = self.avatars.iter_mut().find(|a| a.id == id) else {
            return;
        };
        if !scoring {
            return;
        }
        avatar.score.on_death();
        let totals = avatar.score.totals();
        self.send_event(
            id,
            GameEvent::Score {
                awards: Vec::new(),
                totals,
            },
        );
    }

    /// Runs the match clock and starts, ends, and restarts matches.
    fn update_match(&mut self) {
        let horizon = RECENT_DEATH_SECONDS * TICK_RATE;
        while self
            .recent_deaths
            .front()
            .is_some_and(|(t, _)| self.tick.saturating_sub(*t) > horizon)
        {
            self.recent_deaths.pop_front();
        }
        let humans: Vec<&ClientSlot> = self.clients.iter().filter(|c| c.player.is_some()).collect();
        if humans.is_empty() && !self.auto_start {
            if self.match_state.phase != Phase::Lobby {
                self.match_state.reset();
                self.round = None;
                self.charge = None;
                self.reset_match();
            }
            return;
        }
        let all_ready = self.auto_start || humans.iter().all(|c| c.ready);
        let asked = humans.iter().filter(|c| c.ready).count();
        if tdm::enough_ask(asked, humans.len()) {
            self.match_state.skip_results(&self.rules);
        }
        let phase = self.match_state.phase;
        let leader = self.match_state.team_leader();
        // Hardpoint's clock stands still while a team holds the hill.
        if self.game == Mode::Hardpoint && self.match_state.pause(self.hardpoint.stops_clock()) {
            self.broadcast_match();
        }
        let transition = self
            .match_state
            .tick(&self.rules, TICK_DT, all_ready, leader);
        if let Some(transition) = transition {
            self.on_transition(transition);
        } else if self.match_state.phase != phase {
            self.broadcast_match();
        }
        self.update_round();
    }

    /// Runs a Search and Destroy round: its clock, wipe-outs, the round's
    /// point, and the next round's start.
    fn update_round(&mut self) {
        if self.match_state.phase != Phase::Playing {
            return;
        }
        let Some(mut round) = self.round else {
            return;
        };
        let mut teams = [Headcount::default(); tdm::TEAM_COUNT];
        for avatar in &self.avatars {
            let count = &mut teams[usize::from(avatar.team)];
            count.players += 1;
            count.alive += u32::from(avatar.predicted.state.alive());
        }
        if round.live() {
            let alive: Vec<(u8, Team, bool)> = self
                .avatars
                .iter()
                .map(|a| (a.id, a.team, a.predicted.state.alive()))
                .collect();
            self.round_record.on_headcount(&alive);
        }
        let transition = round.tick(&self.snd_rules, TICK_DT, teams);
        self.round = Some(round);
        let Some(transition) = transition else {
            return;
        };
        match transition {
            RoundTransition::Live => {
                let roster = self
                    .avatars
                    .iter()
                    .filter(|a| a.predicted.state.alive())
                    .map(|a| (a.id, a.team))
                    .collect();
                self.round_record = RoundRecord::start(roster);
            }
            RoundTransition::Over { winner, reason } => {
                self.round_over(round.number, winner, reason);
                return;
            }
            RoundTransition::Next => {
                self.last_kill = None;
                self.respawn_all_at_start();
                self.new_charge();
                self.next_scoreboard = self.tick;
            }
        }
        self.broadcast_round();
    }

    /// Scores a decided round for `winner` and tells everyone.
    fn round_over(&mut self, number: u32, winner: Team, reason: RoundEnd) {
        godot_print!("server: round {number} to team {} ({reason:?})", winner + 1);
        if let Some(round) = self.round {
            let planted = match self.charge.map(|c| c.state) {
                Some(
                    ChargeState::Planted { site, .. }
                    | ChargeState::Detonated { site, .. }
                    | ChargeState::Defused { site, .. },
                ) => Some(site),
                _ => None,
            };
            self.match_log.rounds.push(RoundLog {
                number,
                winner,
                attackers: round.attackers,
                reason,
                planted,
                target: u8::try_from(self.charge_first_target).ok(),
                switched: self.charge_switched,
            });
        }
        if reason == RoundEnd::Detonated
            && let Some(charge) = &mut self.charge
        {
            charge.detonate();
            let at = charge.position;
            self.broadcast_charge();
            self.detonate_charge(at);
        }
        for (id, award) in self.round_record.medals(winner) {
            godot_print!("server: player {id} earned {}", award.label());
            self.pay_charge_play(id, award);
        }
        let end = self.match_state.add_points(&self.rules, winner, 1);
        // A round won by wiping the other team out replays its last kill for
        // everyone: the round winning kill, or the final killcam when it
        // also wins the match.
        if reason == RoundEnd::Eliminated {
            let kind = if end.is_some() {
                killcam::Kind::Final
            } else {
                killcam::Kind::Round
            };
            self.play_ending_killcam(kind);
        }
        self.broadcast_round();
        match end {
            Some(end) => self.on_transition(end),
            None => self.broadcast_match(),
        }
    }

    /// Hands the round's charge to a random living attacker (or leaves it
    /// at the attackers' side when there is none), and tells everyone.
    fn new_charge(&mut self) {
        let Some(round) = self.round else {
            self.charge = None;
            return;
        };
        let mut attackers: Vec<(u8, Vec3)> = self
            .avatars
            .iter()
            .filter(|a| a.team == round.attackers && a.predicted.state.alive())
            .map(|a| (a.id, a.predicted.position))
            .collect();
        attackers.sort_unstable_by_key(|(id, _)| *id);
        let carrier = (!attackers.is_empty()).then(|| {
            let pick = rng::hash(round.number, self.tick) as usize % attackers.len();
            attackers[pick]
        });
        let fallback = tdm::start_spawn(&self.spawn_points, 0, 0)
            .and_then(|i| self.spawn_points.get(i))
            .map_or(to_sim(self.spawn), |p| p.position);
        self.charge = Some(Charge::new(carrier, fallback));
        self.charge_planter = None;
        self.round_record = RoundRecord::default();
        self.charge_target = rng::hash(round.number, self.tick.wrapping_add(7)) as usize
            % self.charge_sites.len().max(1);
        self.charge_first_target = self.charge_target;
        self.charge_switched = false;
        self.snd_plan.start_round(round.number, self.tick);
        if let Some((id, _)) = carrier {
            godot_print!(
                "server: player {id} carries the charge in round {}",
                round.number
            );
        }
        self.broadcast_charge();
    }

    /// Search and Destroy: drops, pickups, plants, and defuses, from what
    /// each player holds this tick.
    fn update_charge(&mut self) {
        let Some(mut charge) = self.charge else {
            return;
        };
        let Some(round) = self.round else {
            return;
        };
        let players: Vec<ChargePlayer> = self
            .avatars
            .iter()
            .map(|a| charge_player(a, a.interact))
            .collect();
        let cx = ChargeContext {
            rules: &self.snd_rules,
            sites: &self.charge_sites,
            attackers: round.attackers,
            live: self.match_state.phase == Phase::Playing && round.live(),
        };
        let before = charge_key(&charge);
        let mut events = Vec::new();
        charge.tick(&cx, TICK_DT, &players, &mut events);
        self.charge = Some(charge);
        for event in events {
            match event {
                ChargeEvent::Dropped { by, at } => {
                    let floor = self.floor_below(to_godot(at) + Vector3::UP * 0.5);
                    if let Some(charge) = &mut self.charge {
                        charge.settle(to_sim(floor));
                    }
                    godot_print!("server: player {by} dropped the charge");
                }
                ChargeEvent::PickedUp { by } => {
                    godot_print!("server: player {by} picked up the charge");
                }
                ChargeEvent::Started { .. } => self.charge_use_started = self.tick,
                ChargeEvent::Stopped { .. } => {}
                ChargeEvent::Planted { by, site, at } => {
                    self.charge_planter = Some(by);
                    self.post_guards(round, at);
                    self.pay_charge_play(by, Award::ChargePlanted);
                    godot_print!(
                        "server: player {by} planted the charge at site {}",
                        self.charge_site_names
                            .get(usize::from(site))
                            .map_or("?", String::as_str)
                    );
                    if let Some(round) = &mut self.round {
                        round.plant(&self.snd_rules);
                    }
                    self.broadcast_round();
                }
                ChargeEvent::Defused { by, .. } => {
                    godot_print!("server: player {by} defused the charge");
                    self.pay_charge_play(by, Award::ChargeDefused);
                    // A defuse with an attacker still alive to stop it.
                    if self
                        .avatars
                        .iter()
                        .any(|a| a.team == round.attackers && a.predicted.state.alive())
                    {
                        self.pay_charge_play(by, Award::WireCutter);
                    }
                    let decided = self
                        .round
                        .as_mut()
                        .and_then(|round| round.defuse(&self.snd_rules));
                    if let (Some(RoundTransition::Over { winner, reason }), Some(round)) =
                        (decided, self.round)
                    {
                        self.round_over(round.number, winner, reason);
                    }
                }
            }
        }
        if self.charge.is_some_and(|c| charge_key(&c) != before) {
            self.broadcast_charge();
        }
    }

    /// The charge was planted at `at`: gives each living attacker a post to
    /// hold it from (`snd_bots::guard_posts`), the nearest one left to it.
    fn post_guards(&mut self, round: RoundState, at: Vec3) {
        self.guard_posts.clear();
        let space = self
            .base()
            .get_world_3d()
            .and_then(|world| world.get_direct_space_state());
        let (Some(navigation), Some(mut space)) = (&mut self.navigation, space) else {
            return;
        };
        let spots = navigation.watching_spots(&snd_bots::guard_ring(at), at, &mut space);
        let mut guards: Vec<(u8, Vec3)> = self
            .avatars
            .iter()
            .filter(|a| a.team == round.attackers && a.predicted.state.alive())
            .map(|a| (a.id, a.predicted.position))
            .collect();
        for post in snd_bots::guard_posts(at, &spots, guards.len(), round.number) {
            let nearest = (0..guards.len()).min_by(|a, b| {
                let to = |i: usize| guards[i].1.distance_squared(post);
                to(*a).total_cmp(&to(*b))
            });
            if let Some(i) = nearest {
                self.guard_posts.push((guards.swap_remove(i).0, post));
            }
        }
    }

    /// The charge as player `id` may know it: defenders are not told who
    /// carries it, and only a player's own team hears of a plant or defuse
    /// under way.
    fn charge_event_for(&self, id: u8) -> Option<GameEvent> {
        let charge = self.charge?;
        let round = self.round?;
        let team = self.avatars.iter().find(|a| a.id == id)?.team;
        let attacking = team == round.attackers;
        let status = match charge.state {
            ChargeState::Carried { by } => ChargeStatus::Carried {
                by: attacking.then_some(by),
            },
            ChargeState::Dropped { at } => ChargeStatus::Dropped { at },
            ChargeState::Planted { site, at } => ChargeStatus::Planted { site, at },
            ChargeState::Detonated { site, at } => ChargeStatus::Detonated { site, at },
            ChargeState::Defused { site, at } => ChargeStatus::Defused { site, at },
        };
        let using = charge.using.and_then(|u| {
            let user_team = self.avatars.iter().find(|a| a.id == u.by)?.team;
            (user_team == team).then(|| UseView {
                by: u.by,
                kind: u.kind,
                started_at: self.charge_use_started,
                done_at: self.charge_use_started
                    + (u.kind.duration(&self.snd_rules) * TICK_RATE as f32).round() as Tick,
            })
        });
        Some(GameEvent::Charge(ChargeView { status, using }))
    }

    fn broadcast_charge(&mut self) {
        let ids: Vec<u8> = self.clients.iter().filter_map(|c| c.player).collect();
        for id in ids {
            if let Some(event) = self.charge_event_for(id) {
                self.send_event(id, event);
            }
        }
    }

    /// Search and Destroy: the map's charge sites, for a client that just
    /// joined.
    fn charge_sites_event(&self) -> GameEvent {
        GameEvent::ChargeSites {
            sites: self
                .charge_sites
                .iter()
                .zip(&self.charge_site_names)
                .map(|(site, name)| ZoneView {
                    name: name.clone(),
                    center: site.center,
                    half_extents: site.half_extents,
                })
                .collect(),
        }
    }

    fn on_transition(&mut self, transition: Transition) {
        match transition {
            Transition::Started => {
                godot_print!("server: match started");
                self.last_kill = None;
                if self.game == Mode::SearchAndDestroy {
                    self.round = Some(RoundState::first(&self.snd_rules));
                    let sites = self.charge_sites_event();
                    self.broadcast_event(&sites);
                }
                // Everyone starts fresh on their own side, in join order.
                self.reset_match();
                self.new_charge();
                self.broadcast_round();
                let ids: Vec<u8> = self.avatars.iter().map(|a| a.id).collect();
                for id in ids {
                    self.send_event(
                        id,
                        GameEvent::Score {
                            awards: Vec::new(),
                            totals: ScoreState::default().totals(),
                        },
                    );
                }
            }
            Transition::Halftime => {
                godot_print!(
                    "server: halftime ({} to {}), the teams swap sides",
                    self.match_state.scores[0],
                    self.match_state.scores[1]
                );
                self.dom.halftime();
                self.respawn_all_at_start();
            }
            Transition::Ended { winner } => {
                godot_print!(
                    "server: match over, {} ({} to {})",
                    winner.map_or("a draw".to_owned(), |t| format!("team {} won", t + 1)),
                    self.match_state.scores[0],
                    self.match_state.scores[1]
                );
                // Ready now asks for the next match without waiting out the
                // results.
                for client in &mut self.clients {
                    client.ready = false;
                }
                // The kill that ended the match, for everyone (Search and
                // Destroy plays its own when the last round is won).
                if self.game != Mode::SearchAndDestroy {
                    self.play_ending_killcam(killcam::Kind::Final);
                }
            }
            // Nothing of the last match, or of the warm-up, shows behind the
            // countdown.
            Transition::CountingDown => {
                // Ready-up again only before the first match of a session.
                for client in &mut self.clients {
                    client.ready = true;
                }
                self.round = None;
                self.charge = None;
                self.last_kill = None;
                self.reset_match();
            }
        }
        self.broadcast_match();
        if !self.zones.is_empty() {
            let event = self.hardpoint_event();
            self.broadcast_event(&event);
        }
        if !self.dom_points.is_empty() {
            let event = self.domination_event();
            self.broadcast_event(&event);
        }
        self.next_scoreboard = self.tick;
    }

    /// Domination: counts who stands on each flag, runs the captures, pays
    /// capture awards, scores each team a point per owned flag every few
    /// seconds. Flags change hands in the lobby
    /// too, for practice, but nothing scores there; they stop through the
    /// countdown and the results.
    fn update_domination(&mut self) {
        if self.dom_points.is_empty() {
            return;
        }
        let phase = self.match_state.phase;
        if !matches!(phase, Phase::Lobby | Phase::Playing) {
            return;
        }
        let scoring = self.match_state.scoring();
        // Which flag each living player stands on, if any.
        let on_flag: Vec<Option<usize>> = self
            .avatars
            .iter()
            .map(|a| {
                let feet = a.predicted.position;
                a.predicted
                    .state
                    .alive()
                    .then(|| self.dom_points.iter().position(|p| p.contains(feet)))
                    .flatten()
            })
            .collect();
        let mut presence = vec![[0u32; tdm::TEAM_COUNT]; self.dom_points.len()];
        for (avatar, flag) in self.avatars.iter().zip(&on_flag) {
            if let Some(flag) = flag {
                presence[*flag][usize::from(avatar.team.min(1))] += 1;
            }
        }
        // "On me!" from the first of a team onto a flag it does not own.
        let first: Vec<bool> = self
            .avatars
            .iter()
            .zip(&on_flag)
            .map(|(a, f)| f.is_some_and(|f| presence[f][usize::from(a.team.min(1))] == 1))
            .collect();
        let held: Vec<bool> = self
            .avatars
            .iter()
            .zip(&on_flag)
            .map(|(a, f)| f.is_some_and(|f| self.dom.flags[f].owner == Some(a.team)))
            .collect();
        self.call_objective(&on_flag, &first, &held);
        let step = self.dom.tick(&self.dom_rules, TICK_DT, &presence, scoring);
        for capture in &step.captures {
            godot_print!(
                "server: team {} captured {}",
                capture.team + 1,
                self.dom_points[capture.flag].name
            );
        }
        if scoring && !step.captures.is_empty() {
            let points = self.dom_rules.capture_points;
            let mut payouts: Vec<(u8, Vec<Scored>, ScoreTotals)> = Vec::new();
            for (avatar, flag) in self.avatars.iter_mut().zip(&on_flag) {
                let took = step
                    .captures
                    .iter()
                    .any(|c| Some(c.flag) == *flag && c.team == avatar.team);
                if took {
                    let award = avatar.score.award(Award::DominationCapture, points);
                    payouts.push((avatar.id, vec![award], avatar.score.totals()));
                }
            }
            for (id, awards, totals) in payouts {
                self.send_event(id, GameEvent::Score { awards, totals });
            }
            self.next_scoreboard = self.tick;
        }
        if step.changed {
            let event = self.domination_event();
            self.broadcast_event(&event);
        }
        let mut ended = None;
        for (team, points) in step.points.iter().enumerate() {
            let end = self
                .match_state
                .add_points(&self.rules, team as Team, *points);
            ended = ended.or(end);
        }
        if let Some(end) = ended {
            self.on_transition(end);
        } else if step.points.iter().any(|p| *p > 0) {
            self.broadcast_match();
        }
    }

    /// Domination: the map's flags, for a client that just joined.
    fn dom_flags_event(&self) -> GameEvent {
        GameEvent::DominationFlags {
            flags: self
                .dom_points
                .iter()
                .map(|p| FlagPointView {
                    name: p.name.clone(),
                    center: p.center,
                    radius: p.radius,
                    half_height: p.half_height,
                })
                .collect(),
        }
    }

    /// Domination: who owns each flag and the captures under way.
    fn domination_event(&self) -> GameEvent {
        let running = matches!(self.match_state.phase, Phase::Lobby | Phase::Playing);
        GameEvent::Domination(DominationView {
            tick: self.tick,
            swapped: self.dom.swapped,
            flags: self
                .dom
                .flags
                .iter()
                .map(|f| FlagPointStatus {
                    owner: f.owner,
                    claim: f.claim,
                    progress: (f.fraction(&self.dom_rules) * 255.0).round() as u8,
                    contested: f.contested,
                    // Captures stand still while the clock is stopped.
                    capturers: if running {
                        f.capturers.min(255) as u8
                    } else {
                        0
                    },
                })
                .collect(),
        })
    }

    /// Hardpoint: counts who is in the live zone, scores the team holding
    /// it, pays capture and secure awards, and moves the zone on time. The
    /// zone rotates in the lobby too, for practice, but nothing scores
    /// there; it stops through the countdown and the results.
    fn update_hardpoint(&mut self) {
        let Some(zone) = self.zones.get(self.hardpoint.active).cloned() else {
            return;
        };
        let phase = self.match_state.phase;
        if !matches!(phase, Phase::Lobby | Phase::Playing) {
            return;
        }
        let scoring = self.match_state.scoring();
        // Nobody holds the first zone before it goes live.
        let live = self.hardpoint.live;
        let mut presence = [0u32; tdm::TEAM_COUNT];
        let inside: Vec<bool> = self
            .avatars
            .iter()
            .map(|a| live && a.predicted.state.alive() && zone.contains(a.predicted.position))
            .collect();
        for (avatar, inside) in self.avatars.iter().zip(&inside) {
            if *inside {
                presence[usize::from(avatar.team.min(1))] += 1;
            }
        }
        // "On me!" from the first of a team into a hill it does not hold.
        let on: Vec<Option<usize>> = inside.iter().map(|i| i.then_some(usize::MAX)).collect();
        let first: Vec<bool> = self
            .avatars
            .iter()
            .zip(&inside)
            .map(|(a, i)| *i && presence[usize::from(a.team.min(1))] == 1)
            .collect();
        let holder = self.hardpoint.holder.team();
        let held: Vec<bool> = self
            .avatars
            .iter()
            .map(|a| holder == Some(a.team))
            .collect();
        self.call_objective(&on, &first, &held);
        let step = self
            .hardpoint
            .tick(&self.hardpoint_rules, self.zones.len(), TICK_DT, presence);
        if self.match_state.scoring() && self.hardpoint.live {
            let alone = match presence {
                [a, 0] if a > 0 => Some(0),
                [0, b] if b > 0 => Some(1),
                _ => None,
            };
            self.match_log
                .zone_tick(self.tick, self.hardpoint.active, presence, alone);
        }

        if scoring {
            let holder = step.captured.or(self.hardpoint.holder.team());
            let rules = self.hardpoint_rules;
            let mut payouts: Vec<(u8, Vec<Scored>)> = Vec::new();
            for (avatar, inside) in self.avatars.iter_mut().zip(&inside) {
                let holding = *inside && holder == Some(avatar.team);
                let mut awards = Vec::new();
                if holding && step.captured == Some(avatar.team) {
                    awards.push(
                        avatar
                            .score
                            .award(Award::HardpointCapture, rules.capture_points),
                    );
                }
                if let Some(points) = avatar.hill.tick(&rules, TICK_DT, *inside, holding) {
                    awards.push(avatar.score.award(Award::HardpointSecure, points));
                }
                if !awards.is_empty() {
                    payouts.push((avatar.id, awards));
                }
            }
            for (id, awards) in payouts {
                let Some(totals) = self
                    .avatars
                    .iter()
                    .find(|a| a.id == id)
                    .map(|a| a.score.totals())
                else {
                    continue;
                };
                self.send_event(id, GameEvent::Score { awards, totals });
            }
            let mut ended = None;
            for (team, points) in step.points.iter().enumerate() {
                if *points == 0 {
                    continue;
                }
                let end = self
                    .match_state
                    .add_points(&self.rules, team as Team, *points);
                ended = ended.or(end);
            }
            if step.points.iter().any(|p| *p > 0) && ended.is_none() {
                self.broadcast_match();
            }
            if step.holder_changed || step.moved {
                let event = self.hardpoint_event();
                self.broadcast_event(&event);
            }
            if let Some(end) = ended {
                self.on_transition(end);
            }
            return;
        }
        if step.holder_changed || step.moved {
            let event = self.hardpoint_event();
            self.broadcast_event(&event);
        }
    }

    /// Hardpoint: the map's zones, for a client that just joined.
    fn zones_event(&self) -> GameEvent {
        GameEvent::HardpointZones {
            zones: self
                .zones
                .iter()
                .map(|zone| ZoneView {
                    name: zone.name.clone(),
                    center: zone.center,
                    half_extents: zone.half_extents,
                })
                .collect(),
        }
    }

    /// Hardpoint: the live zone, who has it, and when it moves.
    fn hardpoint_event(&self) -> GameEvent {
        let running = matches!(self.match_state.phase, Phase::Lobby | Phase::Playing);
        let moves_at = running.then(|| {
            self.tick + (self.hardpoint.time_left.max(0.0) * TICK_RATE as f32).round() as Tick
        });
        GameEvent::Hardpoint {
            active: self.hardpoint.active.min(usize::from(u8::MAX)) as u8,
            live: self.hardpoint.live,
            holder: if running {
                self.hardpoint.holder
            } else {
                Holder::Neutral
            },
            moves_at,
        }
    }

    fn match_event(&self) -> GameEvent {
        let state = &self.match_state;
        GameEvent::Match {
            phase: state.phase,
            clock: MatchClock::new(state.clock(&self.rules), self.tick),
            scores: state.scores,
            period: state.period,
            score_limit: self.rules.score_limit,
        }
    }

    fn broadcast_match(&mut self) {
        let event = self.match_event();
        self.broadcast_event(&event);
    }

    /// The server tick `seconds` from now.
    fn ticks_from_now(&self, seconds: f32) -> Tick {
        self.tick + (seconds.max(0.0) * TICK_RATE as f32).round() as Tick
    }

    fn round_event(&self) -> Option<GameEvent> {
        let round = self.round?;
        Some(GameEvent::Round {
            number: round.number,
            phase: round.phase,
            ends_at: self.ticks_from_now(round.time_left),
            attackers: round.attackers,
        })
    }

    fn broadcast_round(&mut self) {
        if let Some(event) = self.round_event() {
            self.broadcast_event(&event);
        }
    }

    /// Sends everyone every player's score, kills, deaths, ping, and readiness.
    fn broadcast_scoreboard(&mut self) {
        self.next_scoreboard = self.tick + SCOREBOARD_INTERVAL;
        let rows: Vec<ScoreRow> = self
            .avatars
            .iter()
            .map(|a| {
                let client = self.client_of(a.id);
                ScoreRow {
                    id: a.id,
                    score: a.score.score,
                    kills: a.score.kills,
                    deaths: a.score.deaths,
                    ping_ms: client.map_or(0, |c| {
                        transport::round_trip_ms(&c.peer).clamp(0.0, 9999.0) as u16
                    }),
                    ready: client.is_none_or(|c| c.ready),
                    captures: a.score.captures,
                    defuses: a.score.defuses,
                    hill_seconds: a.hill.whole_seconds(),
                    defends: a.score.defends,
                    alive: a.predicted.state.alive(),
                    damage: a.score.damage,
                    best_streak: a.score.best_streak,
                    shots: a.score.shots,
                    hits: a.score.hits,
                    headshots: a.score.headshots,
                }
            })
            .collect();
        self.broadcast_event(&GameEvent::Scoreboard { rows });
    }

    /// Whether an attack from `side` can hurt `avatar`: an enemy, or a
    /// teammate with friendly fire on.
    fn can_hurt(&self, side: u8, avatar: &Avatar) -> bool {
        avatar.team != side || self.rules.friendly_fire
    }

    /// Whether players `a` and `b` are different players on one team.
    fn teammates(&self, a: u8, b: u8) -> bool {
        if a == b {
            return false;
        }
        let team = |id: u8| self.avatars.iter().find(|p| p.id == id).map(|p| p.team);
        matches!((team(a), team(b)), (Some(x), Some(y)) if x == y)
    }

    /// What `viewer`'s minimap shows of the enemy: only the dots their radar
    /// has, so a client learns nothing more (`shooter_sim::radar`).
    fn radar_view(&self, viewer: &Avatar) -> Vec<BlipView> {
        let hostile = |id: u8| {
            self.avatars
                .iter()
                .find(|a| a.id == id)
                .is_some_and(|other| self.hostile(viewer, other))
        };
        self.radar
            .blips_for(self.tick, hostile)
            .iter()
            .map(|blip| BlipView::new(blip, self.tick))
            .collect()
    }

    /// Whether `a` and `b` are enemies.
    fn hostile(&self, a: &Avatar, b: &Avatar) -> bool {
        a.team != b.team
    }

    /// Search and Destroy: scores a plant, defuse, or round medal for a
    /// player and tells them.
    fn pay_charge_play(&mut self, id: u8, award: Award) {
        let rules = self.score_rules;
        let Some(avatar) = self.avatars.iter_mut().find(|a| a.id == id) else {
            return;
        };
        let Some(scored) = avatar.score.on_charge_play(&rules, award) else {
            return;
        };
        let totals = avatar.score.totals();
        self.send_event(
            id,
            GameEvent::Score {
                awards: vec![scored],
                totals,
            },
        );
        self.next_scoreboard = self.tick;
    }

    /// The charge goes off at `at`: it hurts everyone in reach as Call of
    /// Duty's does, credited to the planter. Clients draw its own blast when
    /// the charge's status turns detonated (`GameEvent::Charge`).
    fn detonate_charge(&mut self, at: Vec3) {
        let planter = self
            .charge_planter
            .filter(|id| self.avatars.iter().any(|a| a.id == *id));
        let blast = Blast {
            position: at + Vec3::Y * 0.3,
            radius: CHARGE_BLAST_RADIUS,
            damage: CHARGE_BLAST_DAMAGE,
            outer_damage: CHARGE_BLAST_EDGE_DAMAGE,
            attacker: planter,
        };
        self.resolve_explosion(&blast, protocol::KillCause::Charge);
    }

    /// Where something dropped at `at` lands: the floor under it, or `at`.
    fn floor_below(&self, at: Vector3) -> Vector3 {
        let Some(mut space) = self
            .base()
            .get_world_3d()
            .and_then(|world| world.get_direct_space_state())
        else {
            return at;
        };
        let from = at + Vector3::UP * 0.5;
        world_hit(&mut space, from, at - Vector3::UP * CHARGE_DROP_FALL).unwrap_or(at)
    }

    /// Bots with Scavenger low on ammunition go for a pack they may take
    /// within `scavenger::BOT_DETOUR`, unless the mode has them running
    /// somewhere or using something.
    fn scavenger_objectives(&self, objectives: &mut Vec<(u8, Option<BotObjective>)>) {
        if self.scavenger.all().is_empty() {
            return;
        }
        for avatar in self.avatars.iter().filter(|a| a.brain.is_some()) {
            let state = &avatar.predicted.state;
            if !state.alive() || !scavenger::low_on_ammo(&state.combat) {
                continue;
            }
            let current = objectives.iter().position(|(id, _)| *id == avatar.id);
            let busy = current
                .and_then(|i| objectives[i].1)
                .is_some_and(|o| matches!(o.kind, ObjectiveKind::Run | ObjectiveKind::Use));
            if busy {
                continue;
            }
            let taker = scavenger::Taker {
                id: avatar.id,
                side: avatar.team,
                feet: avatar.predicted.position,
                perks: state.perks,
                alive: true,
            };
            let Some(at) =
                scavenger::nearest_for(&taker, self.scavenger.all(), scavenger::BOT_DETOUR)
            else {
                continue;
            };
            let objective = Some(BotObjective::hunt(to_godot(at)));
            match current {
                Some(i) => objectives[i].1 = objective,
                None => objectives.push((avatar.id, objective)),
            }
        }
    }

    /// What each playing bot should go for, by the mode (nothing in Team
    /// Deathmatch, where bots roam and hunt).
    fn bot_objectives(&self) -> Vec<(u8, Option<BotObjective>)> {
        if let (Some(round), Some(charge)) = (self.round, self.charge) {
            return self.charge_objectives(round, &charge);
        }
        if !self.zones.is_empty() {
            return self.zone_objectives();
        }
        if !self.dom_points.is_empty() {
            return self.dom_objectives();
        }
        Vec::new()
    }

    /// The middle of `team`'s side's spawns this round, if it has any.
    fn side_centroid(&self, team: Team) -> Option<Vec3> {
        let side = self.side_of(team);
        let points: Vec<Vec3> = self
            .spawn_points
            .iter()
            .filter(|p| p.team.is_some_and(|t| t.min(1) == side))
            .map(|p| p.position)
            .collect();
        (!points.is_empty()).then(|| points.iter().copied().sum::<Vec3>() / points.len() as f32)
    }

    /// Search and Destroy: brings the bots' round plan up to date with what
    /// they have seen (`SndPlan`), and switches the attackers' target site
    /// when they see it held.
    fn update_snd_plan(&mut self) {
        let (Some(round), Some(charge)) = (self.round, self.charge) else {
            return;
        };
        let recent = (snd_bots::SIGHTING_SECONDS * TICK_RATE as f32) as Tick;
        // The latest sighting of each enemy, by each side's bots.
        let mut seen: [Vec<(u8, Vec3, Tick)>; 2] = [Vec::new(), Vec::new()];
        for avatar in self.avatars.iter().filter(|a| a.predicted.state.alive()) {
            let Some(brain) = &avatar.brain else {
                continue;
            };
            let side = usize::from(avatar.team != round.attackers);
            for (id, at, t) in brain.sightings() {
                if self.tick.saturating_sub(*t) >= recent {
                    continue;
                }
                match seen[side].iter_mut().find(|(e, _, _)| e == id) {
                    Some(entry) if entry.2 < *t => *entry = (*id, to_sim(*at), *t),
                    Some(_) => {}
                    None => seen[side].push((*id, to_sim(*at), *t)),
                }
            }
        }
        let positions = |v: &[(u8, Vec3, Tick)]| v.iter().map(|(_, p, _)| *p).collect::<Vec<_>>();
        let (by_attackers, by_defenders) = (positions(&seen[0]), positions(&seen[1]));
        let attackers: Vec<u8> = self
            .avatars
            .iter()
            .filter(|a| a.brain.is_some() && a.team == round.attackers && a.predicted.state.alive())
            .map(|a| a.id)
            .collect();
        let carrier = match charge.state {
            ChargeState::Carried { by } => Some(by),
            _ => None,
        };
        let intel = Intel {
            seen_by_attackers: &by_attackers,
            seen_by_defenders: &by_defenders,
        };
        let mut target = self.charge_target;
        let switched = self.snd_plan.update(
            self.tick,
            &round,
            &self.snd_rules,
            &self.charge_sites,
            &attackers,
            carrier,
            &intel,
            &mut target,
        );
        if switched {
            self.charge_target = target;
            self.charge_switched = true;
            godot_print!(
                "server: the attacking bots switch to site {}",
                self.charge_site_names
                    .get(target)
                    .map_or("?", String::as_str)
            );
        }
    }

    /// Search and Destroy: what each bot does about the charge.
    ///
    /// - A bot standing where holding interact would plant or defuse holds
    ///   it (and fights first if an enemy shows).
    /// - Attackers (`shooter_sim::snd::bots`, as Black Ops 2's bots): the
    ///   carrier waits with the team short of the target site until it
    ///   decides to plant (more likely as the clock runs down), then runs to
    ///   the site. Escorts follow it, then guard the plant spot; pushers
    ///   gather with it, then clear the target site as it goes to plant; one
    ///   lurker goes to the other site. The target
    ///   switches when the attackers see it held (`SndPlan`). A dropped
    ///   charge sends the nearest attacker bot to pick it up. Once planted,
    ///   they hold spots around it.
    /// - Defenders: split between the sites, holding spots in them; when one
    ///   site is clearly under attack, all but one defender of each other
    ///   site rotate to it. Once the charge is planted, the nearest runs to
    ///   defuse it and the rest clear the site around it.
    fn charge_objectives(
        &self,
        round: RoundState,
        charge: &Charge,
    ) -> Vec<(u8, Option<BotObjective>)> {
        let Some(target) = self
            .charge_sites
            .get(self.charge_target % self.charge_sites.len().max(1))
        else {
            return Vec::new();
        };
        let cx = ChargeContext {
            rules: &self.snd_rules,
            sites: &self.charge_sites,
            attackers: round.attackers,
            live: round.live(),
        };
        let period = self.tick / (ZONE_SPOT_SECONDS * TICK_RATE);
        // A spot within `reach` of `center` (on the floor), changing every
        // few seconds.
        let spot = |id: u8, center: Vec3, reach: Vec2| {
            let a = rng::unit(u32::from(id), period * 2);
            let b = rng::unit(u32::from(id), period * 2 + 1);
            to_godot(Vec3::new(
                center.x + (a * 2.0 - 1.0) * reach.x,
                center.y + 0.3,
                center.z + (b * 2.0 - 1.0) * reach.y,
            ))
        };
        let floor = |site: &Site| site.center - Vec3::new(0.0, site.half_extents.y, 0.0);
        // A spot in a site that bots can walk to, changing as often.
        let inside = |id: u8, site: &Site| {
            let spots = self
                .charge_sites
                .iter()
                .position(|s| s.center == site.center)
                .and_then(|i| self.site_spots.get(i))
                .map_or(&[][..], Vec::as_slice);
            to_godot(self.spot_in(site.center, site.half_extents, spots, id, ZONE_SPOT_SECONDS))
        };
        let bots: Vec<&Avatar> = self
            .avatars
            .iter()
            .filter(|a| a.brain.is_some() && a.predicted.state.alive())
            .collect();
        // The bot of `team` nearest `at`, sent to it.
        let nearest = |team: Team, at: Vec3| {
            bots.iter()
                .filter(|a| a.team == team)
                .min_by(|a, b| {
                    a.predicted
                        .position
                        .distance_squared(at)
                        .total_cmp(&b.predicted.position.distance_squared(at))
                })
                .map(|a| a.id)
        };
        let defenders: Vec<u8> = {
            let mut ids: Vec<u8> = bots
                .iter()
                .filter(|a| a.team != round.attackers)
                .map(|a| a.id)
                .collect();
            ids.sort_unstable();
            ids
        };
        let fetcher = match charge.state {
            ChargeState::Dropped { at } => nearest(round.attackers, at),
            ChargeState::Planted { at, .. } => nearest(1 - round.attackers, at),
            _ => None,
        };
        // Whether any defender can still reach the planted charge and defuse it.
        let defusable = match charge.state {
            ChargeState::Planted { at, .. } => bots.iter().any(|a| {
                a.team != round.attackers
                    && snd_bots::can_defuse(
                        a.predicted.position.distance(at),
                        round.time_left,
                        self.snd_rules.defuse_time,
                    )
            }),
            _ => true,
        };
        // The defenders go in on a planted charge together
        // (`snd_bots::retake_now`); until then they come up to it.
        let retaking = match charge.state {
            ChargeState::Planted { at, .. } => {
                let distances: Vec<f32> = bots
                    .iter()
                    .filter(|a| a.team != round.attackers)
                    .map(|a| a.predicted.position.distance(at))
                    .collect();
                snd_bots::retake_now(&distances, round.time_left, self.snd_rules.defuse_time)
            }
            _ => false,
        };
        // Too few of them left to win it, they may keep what they have
        // instead (`snd_bots::saves`): settled afresh whenever someone dies.
        // Bots do not leave a player to retake alone.
        let saving = matches!(charge.state, ChargeState::Planted { .. }) && {
            let alive = |attacking: bool| {
                self.avatars
                    .iter()
                    .filter(move |a| (a.team == round.attackers) == attacking)
                    .filter(|a| a.predicted.state.alive())
            };
            let (left, against) = (alive(false).count(), alive(true).count());
            let roll = rng::unit(round.number, (90 + left * 16 + against) as u32);
            alive(false).all(|a| a.brain.is_some()) && snd_bots::saves(left, against, roll)
        };
        let defend_side = self
            .side_centroid(1 - round.attackers)
            .unwrap_or(target.center);
        let site_reach =
            |site: &Site| site.half_extents.x.max(site.half_extents.z) + snd_bots::GRENADE_REACH;
        // The attackers' side, for where the carrier waits; the other site,
        // for the lurker; the carrier, for its escorts.
        let attack_side = self.side_centroid(round.attackers).unwrap_or(target.center);
        let target_index = self.charge_target % self.charge_sites.len().max(1);
        let other = self
            .charge_sites
            .iter()
            .enumerate()
            .find(|(i, _)| *i != target_index)
            .map(|(_, s)| s);
        let carrier_at = match charge.state {
            ChargeState::Carried { by } => self
                .avatars
                .iter()
                .find(|a| a.id == by)
                .map(|a| a.predicted.position),
            _ => None,
        };
        // Each defender's own site, and those rotating to the hot one.
        let rotating: Vec<u8> = match self.snd_plan.hot {
            Some(hot) => {
                let guards: Vec<(u8, usize)> = defenders
                    .iter()
                    .enumerate()
                    .map(|(i, id)| (*id, i % self.charge_sites.len().max(1)))
                    .collect();
                snd_bots::rotating(&guards, hot)
            }
            None => Vec::new(),
        };
        let mut out = Vec::new();
        for bot in &bots {
            let id = bot.id;
            let attacking = bot.team == round.attackers;
            // Smoke between the charge and the other side covers a plant or
            // a defuse.
            let cover = |at: Vec3| {
                let from = if attacking { defend_side } else { attack_side };
                to_godot(screen(at, from, COVER_SMOKE_OUT))
            };
            if charge.spot(&cx, &charge_player(bot, true)).is_some()
                && (attacking || (defusable && !saving))
            {
                let here = bot.predicted.position;
                out.push((
                    id,
                    Some(
                        BotObjective::use_here(to_godot(here))
                            .with_smoke(cover(here))
                            .with_bait(if attacking { FAKE_PLANT } else { FAKE_DEFUSE }),
                    ),
                ));
                continue;
            }
            let objective = if bot.team == round.attackers {
                let plant_spot = target.center - Vec3::Y * (target.half_extents.y - 0.3);
                match charge.state {
                    ChargeState::Carried { by } if by == id => {
                        if self.snd_plan.planting {
                            BotObjective::run(to_godot(plant_spot)).with_smoke(cover(plant_spot))
                        } else {
                            BotObjective::hunt(to_godot(snd_bots::staging_point(
                                target,
                                attack_side,
                            )))
                        }
                    }
                    ChargeState::Dropped { at } if fetcher == Some(id) => {
                        BotObjective::run(to_godot(at))
                    }
                    // Nobody has time left to defuse it: out of the blast.
                    ChargeState::Planted { .. }
                        if charge.using.is_none()
                            && !snd_bots::can_defuse(
                                0.0,
                                round.time_left,
                                self.snd_rules.defuse_time,
                            ) =>
                    {
                        BotObjective::run(to_godot(attack_side))
                    }
                    // After the plant: hold a post off the charge that sees
                    // it, eyes on it and on the way the defenders come, and
                    // fire into smoke thrown to hide a defuse.
                    ChargeState::Planted { at, .. } => {
                        let post = self.guard_posts.iter().find(|(guard, _)| *guard == id);
                        BotObjective::hold(to_godot(post.map_or_else(
                            || snd_bots::guard_point(at, id, round.number) + Vec3::Y * 0.3,
                            |(_, post)| *post,
                        )))
                        .with_leash(snd_bots::GUARD_LEASH)
                        .watching(to_godot(at + Vec3::Y))
                        .facing(to_godot(
                            snd_bots::staging_point(target, defend_side) + Vec3::Y * 1.4,
                        ))
                        .suppressing(Some(to_godot(at)))
                    }
                    _ => {
                        match self.snd_plan.role(id) {
                            AttackRole::Escort if self.snd_plan.planting => BotObjective::hold(
                                spot(id, plant_spot, Vec2::splat(snd_bots::ESCORT_RADIUS)),
                            ),
                            AttackRole::Escort => match carrier_at {
                                Some(at) => BotObjective::hunt(spot(id, at, Vec2::splat(3.0))),
                                None => BotObjective::hunt(inside(id, target)),
                            },
                            AttackRole::Lurk => match other {
                                Some(site) => BotObjective::hunt(inside(id, site)),
                                None => BotObjective::hunt(inside(id, target)),
                            },
                            // Pushers gather with the carrier short of the
                            // site, then go in together once it goes to plant.
                            _ if !self.snd_plan.planting => BotObjective::hunt(spot(
                                id,
                                snd_bots::staging_point(target, attack_side),
                                Vec2::splat(snd_bots::GATHER_RADIUS),
                            )),
                            _ => BotObjective::hunt(inside(id, target)),
                        }
                    }
                }
            } else {
                match charge.state {
                    // Too late for anyone to defuse it, or too few left to
                    // try: out of the blast.
                    ChargeState::Planted { .. } if !defusable || saving => {
                        BotObjective::run(to_godot(defend_side))
                    }
                    ChargeState::Planted { site, .. } if !retaking => {
                        let site = self.charge_sites.get(usize::from(site)).unwrap_or(target);
                        BotObjective::hunt(spot(
                            id,
                            snd_bots::staging_point(site, defend_side),
                            Vec2::splat(snd_bots::GATHER_RADIUS),
                        ))
                    }
                    ChargeState::Planted { at, .. } if fetcher == Some(id) => {
                        BotObjective::run(to_godot(at)).with_smoke(cover(at))
                    }
                    ChargeState::Planted { at, .. } => {
                        BotObjective::hunt(spot(id, at, Vec2::splat(4.0)))
                    }
                    _ => {
                        let site = match self.snd_plan.hot {
                            Some(hot) if rotating.contains(&id) => &self.charge_sites[hot],
                            _ => {
                                let i = defenders.iter().position(|d| *d == id).unwrap_or(0);
                                &self.charge_sites[i % self.charge_sites.len()]
                            }
                        };
                        let guard = if rotating.contains(&id) {
                            BotObjective::hunt(inside(id, site))
                        } else {
                            BotObjective::hold(inside(id, site))
                        };
                        // Black Ops 2's defenders frag (or flash) enemies
                        // within about 10 m of their site (`bot_sd_grenade`).
                        guard.with_area(to_godot(floor(site)), site_reach(site))
                    }
                }
            };
            // Whoever holds the charge's ground is worth a grenade: the
            // planted charge, or the attackers' target site.
            let objective = match (objective.area, charge.state) {
                (Some(_), _) => objective,
                (None, ChargeState::Planted { at, .. }) => {
                    objective.with_area(to_godot(at), snd_bots::GRENADE_REACH)
                }
                (None, _) if attacking => {
                    objective.with_area(to_godot(floor(target)), site_reach(target))
                }
                (None, _) => objective,
            };
            out.push((id, Some(objective)));
        }
        out
    }

    /// Hardpoint: the whole team goes for a zone it does not hold, holds spots
    /// inside one it does (one watching the ways in), and rotates early to the
    /// next (`hardpoint::bot_goals`).
    fn zone_objectives(&self) -> Vec<(u8, Option<BotObjective>)> {
        let period = self.tick / (ZONE_SPOT_SECONDS * TICK_RATE);
        let live = self.hardpoint.active;
        let next = self.hardpoint.next(self.zones.len());
        let mut out = Vec::new();
        for team in 0..tdm::TEAM_COUNT as Team {
            let bots: Vec<(&Avatar, f32)> = self
                .avatars
                .iter()
                .filter(|a| a.team == team && a.brain.is_some() && a.predicted.state.alive())
                .map(|a| {
                    let to = self
                        .zones
                        .get(next)
                        .map_or(0.0, |z| z.center.distance(a.predicted.position));
                    (a, to)
                })
                .collect();
            let ids: Vec<(u8, f32)> = bots.iter().map(|(a, d)| (a.id, *d)).collect();
            // Nobody of ours on the hill: the nearest runs straight on, so
            // it is never left to the other team over a fight on the way.
            let first_in = self.zones.get(live).and_then(|zone| {
                let on = |a: &Avatar| {
                    a.team == team
                        && a.predicted.state.alive()
                        && zone.contains(a.predicted.position)
                };
                let near = |a: &Avatar| zone.center.distance(a.predicted.position);
                if self.avatars.iter().any(on) {
                    return None;
                }
                bots.iter()
                    .min_by(|(a, _), (b, _)| near(a).total_cmp(&near(b)))
                    .map(|(a, _)| a.id)
            });
            let goals = hardpoint::bot_goals(&self.hardpoint, self.zones.len(), team, &ids);
            // Of those going ahead, two wait in the enemy's spawn by the next
            // zone if they can, which takes it when the zone goes live, then
            // walk in.
            let ahead: Vec<u8> = goals
                .iter()
                .filter(|(_, g)| *g == HillGoal::Next)
                .map(|(id, _)| *id)
                .take(spawn_area::ANCHORS)
                .collect();
            let take = self
                .zones
                .get(next)
                .filter(|_| ahead.len() == spawn_area::ANCHORS)
                .and_then(|zone| {
                    self.spawn_areas.to_take(
                        &self.spawn_points,
                        team,
                        self.side_of(team),
                        zone.center,
                    )
                });
            for (id, goal) in goals {
                if let Some(spawn) = take
                    && ahead.contains(&id)
                {
                    out.push((
                        id,
                        Some(BotObjective::hold(to_godot(spawn)).with_leash(8.0)),
                    ));
                    continue;
                }
                let index = if goal == HillGoal::Next { next } else { live };
                let (Some(zone), Some(feet)) = (
                    self.zones.get(index),
                    bots.iter()
                        .find(|(a, _)| a.id == id)
                        .map(|(a, _)| a.predicted.position),
                ) else {
                    continue;
                };
                let reach = zone.half_extents.x.max(zone.half_extents.z);
                let floor = zone.floor() + 0.3;
                let center = to_godot(Vec3::new(zone.center.x, floor, zone.center.z));
                let objective = if goal == HillGoal::Watch
                    && let Some(spot) = self.overlook(index, id)
                {
                    // From above, where the map has such a place.
                    BotObjective::hold(to_godot(spot))
                        .watching(center + Vector3::UP)
                        .with_leash(OVERLOOK_LEASH)
                } else if goal == HillGoal::Watch {
                    // A spot just outside the zone, on a random side.
                    let angle = rng::unit(u32::from(id), period / 2) * std::f32::consts::TAU;
                    let out = reach + 5.0;
                    BotObjective::hold(to_godot(Vec3::new(
                        zone.center.x + angle.cos() * out,
                        floor,
                        zone.center.z + angle.sin() * out,
                    )))
                    .with_leash(reach + 8.0)
                } else {
                    let spots = self.zone_spots.get(index).map_or(&[][..], Vec::as_slice);
                    let contested = index == live && self.hardpoint.holder == Holder::Contested;
                    let seconds = if contested {
                        CONTESTED_SPOT_SECONDS
                    } else {
                        ZONE_SPOT_SECONDS
                    };
                    let spot = self.spot_in(zone.center, zone.half_extents, spots, id, seconds);
                    let spot = to_godot(spot);
                    if zone.contains(feet) {
                        // On the hill: stay on it, whoever runs past.
                        BotObjective::hold(spot).with_leash(reach)
                    } else if zone.near(feet, HILL_RUSH)
                        || (goal == HillGoal::Zone && first_in == Some(id))
                    {
                        BotObjective::run(spot)
                    } else {
                        BotObjective::hunt(spot).direct()
                    }
                };
                // Black Ops 2's bots frag the enemy nearest a contested hill
                // (`bot_hill_grenade`).
                let objective = objective.with_area(center, reach + OBJECTIVE_GRENADE_REACH);
                // Smoke at the edge of a hill the enemy holds, on the side we
                // come from, to get across the ground they watch.
                let objective = if goal == HillGoal::Zone
                    && index == live
                    && self.hardpoint.holder == Holder::Held(1 - team)
                {
                    objective.with_smoke_against(to_godot(screen(
                        to_sim(center),
                        feet,
                        reach + SCREEN_OUT,
                    )))
                } else {
                    objective
                };
                out.push((id, Some(objective)));
            }
        }
        out
    }

    /// Where in a box (a zone or a charge site) bot `id` should stand, changing
    /// every `seconds`: one of the places known to be good, or any
    /// point of it when none are known.
    fn spot_in(&self, center: Vec3, half: Vec3, spots: &[Vec3], id: u8, seconds: u32) -> Vec3 {
        let period = self.tick / (seconds * TICK_RATE);
        let (a, b) = (
            rng::unit(u32::from(id), period * 2),
            rng::unit(u32::from(id), period * 2 + 1),
        );
        if !spots.is_empty() {
            return spots[((a * spots.len() as f32) as usize).min(spots.len() - 1)];
        }
        Vec3::new(
            center.x + (a * 2.0 - 1.0) * (half.x - 1.0).max(0.3),
            center.y - half.y + 0.3,
            center.z + (b * 2.0 - 1.0) * (half.z - 1.0).max(0.3),
        )
    }

    /// Domination: each team's bots take the flags they do not own, guard
    /// the ones they do, and run back to stop an enemy capture
    /// (`domination::bot_goals`). Near its flag a bot holds a spot inside the
    /// circle, moving to a new one every few seconds, so it captures or
    /// contests; further off it hunts its way there.
    fn dom_objectives(&self) -> Vec<(u8, Option<BotObjective>)> {
        let period = self.tick / (ZONE_SPOT_SECONDS * TICK_RATE);
        let mut out = Vec::new();
        for team in 0..tdm::TEAM_COUNT as Team {
            let bots: Vec<(u8, Vec3)> = self
                .avatars
                .iter()
                .filter(|a| a.team == team && a.brain.is_some())
                .map(|a| (a.id, a.predicted.position))
                .collect();
            let alive = |mine: bool| {
                self.avatars
                    .iter()
                    .filter(|a| (a.team == team) == mine && a.predicted.state.alive())
                    .count() as i32
            };
            let ahead = alive(true) - alive(false);
            for (id, goal) in domination::bot_goals(&self.dom_points, &self.dom, team, &bots, ahead)
            {
                let flag = match goal {
                    BotGoal::Capture(i) | BotGoal::Defend(i) => i,
                };
                let Some(point) = self.dom_points.get(flag) else {
                    continue;
                };
                let feet = bots
                    .iter()
                    .find(|(b, _)| *b == id)
                    .map_or(point.center, |(_, f)| *f);
                let across = Vec2::new(feet.x - point.center.x, feet.z - point.center.z).length();
                let floor = point.floor() + 0.3;
                // A flag nobody is taking is guarded from above, where the
                // map has such a place.
                let quiet = goal == BotGoal::Defend(flag) && self.dom.flags[flag].claim.is_none();
                let objective = if quiet && let Some(spot) = self.overlook(flag, id) {
                    BotObjective::hold(to_godot(spot))
                        .watching(to_godot(Vec3::new(
                            point.center.x,
                            floor + 1.0,
                            point.center.z,
                        )))
                        .with_leash(OVERLOOK_LEASH)
                } else if across <= point.radius + DOM_HOLD_REACH {
                    let angle = rng::unit(u32::from(id), period * 2) * std::f32::consts::TAU;
                    let reach = rng::unit(u32::from(id), period * 2 + 1).sqrt()
                        * (point.radius - 0.8).max(0.3);
                    BotObjective::hold(to_godot(Vec3::new(
                        point.center.x + angle.cos() * reach,
                        floor,
                        point.center.z + angle.sin() * reach,
                    )))
                } else {
                    BotObjective::hunt(to_godot(Vec3::new(point.center.x, floor, point.center.z)))
                };
                // Black Ops 2's bots smoke a flag they go to take and frag a
                // contested one (`bot_flag_grenade`). Ours put the cloud
                // between the flag and the enemy's side, not on the flag, and
                // only with an enemy known about.
                let center = to_godot(Vec3::new(point.center.x, floor, point.center.z));
                let objective = objective.with_area(center, point.radius + OBJECTIVE_GRENADE_REACH);
                let objective = match goal {
                    BotGoal::Capture(_) if self.dom.flags[flag].owner.is_some() => {
                        let side = self.side_centroid(1 - team).unwrap_or(point.center);
                        objective.with_smoke_against(to_godot(screen(
                            to_sim(center),
                            side,
                            point.radius + SCREEN_OUT,
                        )))
                    }
                    _ => objective,
                };
                out.push((id, Some(objective)));
            }
        }
        out
    }

    fn client_of(&self, id: u8) -> Option<&ClientSlot> {
        self.clients.iter().find(|c| c.player == Some(id))
    }

    /// Queues an event for one player's client (bots have none).
    fn send_event(&mut self, id: u8, event: GameEvent) {
        self.chatter_after(id, &event);
        if let Some(client) = self.clients.iter_mut().find(|c| c.player == Some(id)) {
            client.outbox.push(event);
        }
    }

    fn broadcast_event(&mut self, event: &GameEvent) {
        for client in &mut self.clients {
            if client.player.is_some() {
                client.outbox.push(event.clone());
            }
        }
        if let GameEvent::Kill { killer, victim, .. } = *event
            && killer != victim
            && !self.teammates(killer, victim)
        {
            self.say(killer, Line::EnemyDown);
        }
    }

    /// Battle chatter that follows from what player `id` is told: a hit
    /// they took. Every hit reaches its victim as `Hurt`, so this hears all
    /// of them, bots' included.
    fn chatter_after(&mut self, id: u8, event: &GameEvent) {
        let GameEvent::Hurt {
            attacker, killed, ..
        } = *event
        else {
            return;
        };
        // A blast with no thrower behind it is nobody to call out.
        if attacker == u8::MAX {
            return;
        }
        let Some(victim) = self.avatars.iter().find(|a| a.id == id) else {
            return;
        };
        let health = victim.predicted.state.health / self.params.health.max_health;
        let line =
            chatter::line_for_hurt(attacker == id, self.teammates(attacker, id), killed, health);
        if let Some(line) = line {
            self.say(id, line);
        }
    }

    /// Player `id` says `line`, if they are alive and it is not too soon
    /// (`Chatter::say`). Their team hears it wherever they are; an enemy only
    /// within `chatter::HEARD_BY_ENEMIES`.
    fn say(&mut self, id: u8, line: Line) {
        let tick = self.tick;
        let Some(speaker) = self.avatars.iter_mut().find(|a| a.id == id) else {
            return;
        };
        if !speaker.predicted.state.alive() || !speaker.chatter.say(line, tick) {
            return;
        }
        *self.lines_said.entry(line.key()).or_default() += 1;
        let (team, at) = (speaker.team, speaker.predicted.position);
        let reach = chatter::HEARD_BY_ENEMIES * chatter::HEARD_BY_ENEMIES;
        let event = GameEvent::Said { by: id, line };
        for client in &mut self.clients {
            let Some(listener) = client.player else {
                continue;
            };
            let hears = self
                .avatars
                .iter()
                .find(|a| a.id == listener)
                .is_some_and(|a| {
                    a.id == id
                        || a.team == team
                        || a.predicted.position.distance_squared(at) <= reach
                });
            if hears {
                client.outbox.push(event.clone());
            }
        }
    }

    /// "Grenade!": a living player near an enemy's live frag calls it out.
    /// Once per grenade, by the line's cooldown, which outlasts a fuse.
    fn warn_of_grenades(&mut self) {
        let reach = chatter::GRENADE_WARNING_RANGE * chatter::GRENADE_WARNING_RANGE;
        let mut warned = Vec::new();
        for live in &self.grenades.live {
            if live.grenade.kind != equipment::Kind::Frag {
                continue;
            }
            let owner_team = live
                .owner
                .and_then(|o| self.avatars.iter().find(|a| a.id == o))
                .map(|a| a.team);
            for avatar in &self.avatars {
                let enemy = owner_team.is_some_and(|t| t != avatar.team);
                if enemy
                    && avatar.predicted.state.alive()
                    && avatar
                        .predicted
                        .position
                        .distance_squared(live.grenade.position)
                        <= reach
                {
                    warned.push(avatar.id);
                }
            }
        }
        for id in warned {
            self.say(id, Line::GrenadeWarning);
        }
    }

    /// "On me!": a player who steps onto `objective` (a flag's index, or the
    /// hardpoint's `usize::MAX`) their team does not hold, first of their team
    /// there. `on` is where each avatar stands, `first` whether they are
    /// their team's only one on it.
    fn call_objective(&mut self, on: &[Option<usize>], first: &[bool], held: &[bool]) {
        if self.match_state.phase != Phase::Playing {
            return;
        }
        let mut calls = Vec::new();
        for (i, avatar) in self.avatars.iter_mut().enumerate() {
            let now = on.get(i).copied().flatten();
            let was = std::mem::replace(&mut avatar.chatter.objective, now);
            if now.is_some() && now != was && first[i] && !held[i] {
                calls.push(avatar.id);
            }
        }
        for id in calls {
            self.say(id, Line::OnMe);
        }
    }

    /// Sends each client the events queued this tick, reliably and in order.
    fn send_events(&mut self) {
        for client in &mut self.clients {
            if client.outbox.is_empty() {
                continue;
            }
            for chunk in client.outbox.chunks(MAX_EVENTS_PER_MESSAGE) {
                let message = ServerMessage::Events(chunk.to_vec());
                transport::send_reliable(&mut client.peer, &message.encode(&[]));
            }
            client.outbox.clear();
        }
    }

    /// Sends every joined client its snapshot for this tick.
    fn broadcast(&mut self) {
        let using = self.charge.and_then(|c| c.using);
        let mut space = self
            .base()
            .get_world_3d()
            .and_then(|world| world.get_direct_space_state());
        let mut views: Vec<PlayerView> = self
            .avatars
            .iter()
            .map(|a| {
                let charge_use = using.filter(|u| u.by == a.id);
                // A body down from a crouch toward prone lies along the
                // ground under it.
                let movement = &a.predicted.state.movement;
                let prone_slope = match &mut space {
                    Some(space) if movement.crouch > 1.0 && a.predicted.on_floor => {
                        PlayerView::slope_to_i8(crate::body::prone_slope(
                            space,
                            to_godot(a.predicted.position),
                            a.yaw,
                            a.parts.body.get_rid(),
                        ))
                    }
                    _ => 0,
                };
                PlayerView {
                    prone_slope,
                    hits: a.hits,
                    hit_heading: a.hit_heading,
                    hit_part: a.hit_part,
                    charge_use: protocol::throw_to_u8(
                        charge_use.map(|u| u.held / u.kind.duration(&self.snd_rules)),
                    ),
                    defusing: charge_use.is_some_and(|u| u.kind == UseKind::Defuse),
                    ..PlayerView::from_state(a.id, &a.predicted, a.yaw, a.pitch)
                }
                .with_progress(a.clock.progress())
            })
            .collect();
        views.sort_by_key(|v| v.id);
        let grenade_views: Vec<protocol::GrenadeView> = self
            .grenades
            .live
            .iter()
            .filter_map(|g| {
                Some(protocol::GrenadeView::new(
                    g.owner?,
                    g.shot,
                    g.grenade.kind,
                    g.grenade.position,
                    g.grenade.resting,
                ))
            })
            .collect();
        // The newest clouds, if there are ever more than a snapshot holds.
        let skip = self.smokes.len().saturating_sub(protocol::MAX_SMOKES);
        let smoke_views: Vec<protocol::SmokeView> = self.smokes[skip..]
            .iter()
            .map(|smoke| {
                protocol::SmokeView::new(
                    smoke.owner,
                    smoke.shot,
                    smoke.at,
                    self.tick.saturating_sub(smoke.popped),
                )
            })
            .collect();
        let owns = self.avatars.iter().map(|a| (a.id, a.predicted)).collect();
        self.history.insert_with_own(self.tick, views.clone(), owns);
        self.lag.record(self.tick, views.clone());
        let tick = self.tick;
        self.radar.expire(tick);
        let radars: Vec<(u8, Vec<BlipView>)> = self
            .avatars
            .iter()
            .map(|viewer| (viewer.id, self.radar_view(viewer)))
            .collect();

        let parts = SnapshotParts {
            tick,
            views: &views,
            grenades: &grenade_views,
            smokes: &smoke_views,
            radars: &radars,
        };
        for client in &mut self.clients {
            let Some(id) = client.player else { continue };
            let Some(avatar) = self.avatars.iter().find(|a| a.id == id) else {
                continue;
            };
            let outgoing = parts.for_player(
                &self.history,
                avatar,
                client.ack,
                client.inputs.last_applied(),
            );
            transport::send_unreliable(&mut client.peer, &outgoing.encode());
        }
        if let Some(probe) = &mut self.probe {
            probe.on_snapshot(tick);
            let ack = probe.ack(tick);
            for avatar in self.avatars.iter().filter(|a| a.bot) {
                let last_input = probe.last_input(avatar.id, tick);
                // The probe's client receives every snapshot.
                let mut outgoing = parts.for_player(&self.history, avatar, ack, last_input);
                let bytes = outgoing.encode().len();
                let own = outgoing.snapshot.own.take();
                let without_own = outgoing.encode().len();
                outgoing.snapshot.own = own;
                probe.count_snapshot(bytes, bytes - without_own);
            }
        }
    }
}

/// What every snapshot of a tick shares; each receiver gets its own copy
/// without itself in the players, and its own state.
struct SnapshotParts<'a> {
    tick: Tick,
    views: &'a [PlayerView],
    grenades: &'a [protocol::GrenadeView],
    smokes: &'a [protocol::SmokeView],
    /// Each player's minimap of the enemy, by player id.
    radars: &'a [(u8, Vec<BlipView>)],
}

impl SnapshotParts<'_> {
    /// The snapshot for `avatar`'s client, delta-encoded against what it
    /// acknowledged (`ack`) if the server still has it.
    fn for_player(
        &self,
        history: &SnapshotHistory,
        avatar: &Avatar,
        ack: Option<Tick>,
        last_input: u32,
    ) -> Outgoing {
        let id = avatar.id;
        let others: Vec<PlayerView> = self.views.iter().filter(|v| v.id != id).copied().collect();
        let baseline: Option<(Tick, Vec<PlayerView>)> = ack.and_then(|tick| {
            let views = history.get(tick)?;
            Some((tick, views.iter().filter(|v| v.id != id).copied().collect()))
        });
        let base_own = baseline
            .as_ref()
            .and_then(|(tick, _)| history.own(*tick, id))
            .copied();
        Outgoing {
            snapshot: Snapshot {
                tick: self.tick,
                baseline: baseline.as_ref().map(|(tick, _)| *tick),
                own: Some(Box::new(OwnState {
                    last_input,
                    predicted: avatar.predicted,
                })),
                players: others,
                grenades: self.grenades.to_vec(),
                smokes: self.smokes.to_vec(),
                blips: self
                    .radars
                    .iter()
                    .find(|(viewer, _)| *viewer == id)
                    .map(|(_, view)| view.clone())
                    .unwrap_or_default(),
            },
            base_players: baseline.map(|(_, views)| views).unwrap_or_default(),
            base_own,
        }
    }
}

/// One client's snapshot and the baseline it is encoded against.
struct Outgoing {
    snapshot: Snapshot,
    base_players: Vec<PlayerView>,
    base_own: Option<Predicted>,
}

impl Outgoing {
    fn encode(&self) -> Vec<u8> {
        // Cloned to wrap it as a message; a snapshot is small next to encoding it.
        ServerMessage::Snapshot(self.snapshot.clone()).encode_with(Baseline {
            players: &self.base_players,
            own: self.base_own.as_ref(),
        })
    }
}

/// A scripted player: strafes back and forth, crouches and jumps now and
/// then, and fires bursts toward the spawn, so a single client has something
/// to watch and shoot at.
/// What an avatar's animation clocks need of it this tick.
fn body_state(avatar: &Avatar) -> BodyState {
    let p = &avatar.predicted;
    BodyState {
        velocity: p.state.movement.velocity,
        yaw: avatar.yaw,
        stance: p.state.movement.stance,
        sprinting: p.state.movement.sprinting,
        on_floor: p.on_floor,
        alive: p.state.alive(),
        reloading: p.state.combat.is_reloading(),
        reload_rate: p.state.perks.handling().reload,
        weapon: p.state.combat.weapon().id,
        mantle_left: p.state.movement.mantle_time,
        ladder: p
            .state
            .movement
            .on_ladder()
            .then(|| shooter_sim::hitbox::gait::yaw_of(p.state.movement.ladder_facing)),
    }
}

fn bot_input(avatar: &Avatar, tick: Tick) -> PlayerInput {
    let seconds = tick as f32 / TICK_RATE as f32 + f32::from(avatar.id) * 1.7;
    let period = (seconds / 2.5) as u32;
    let sway = rng::signed(u32::from(avatar.id), period) * 0.4;
    PlayerInput {
        wish: Vec2::new((seconds * 1.3).sin().signum(), 0.0),
        yaw: PI + sway,
        pitch: -0.05,
        jump: tick % 240 == 120 + u32::from(avatar.id % 7) * 10,
        crouch: tick % 480 < 2 || tick % 480 == 240,
        fire: seconds % 4.0 < 0.5,
        ..Default::default()
    }
    .quantized()
}

/// Where a ray from `from` to `to` first meets the map, if it does. Players
/// are on their own layer, so only walls, floors, and props count.
fn world_hit(
    space: &mut Gd<PhysicsDirectSpaceState3D>,
    from: Vector3,
    to: Vector3,
) -> Option<Vector3> {
    let query = PhysicsRayQueryParameters3D::create_ex(from, to)
        .collision_mask(WORLD_LAYER)
        .done()?;
    let hit = space.intersect_ray(&query);
    hit.get_or_nil("position").try_to::<Vector3>().ok()
}

/// How far from where a lunge points an enemy may stand, as the attacker
/// saw them, for the lunge to count.
const LUNGE_CHECK_SLACK: f32 = 1.0;

/// True if an enemy stood where `offset` points from `avatar`'s feet, as the
/// attacker drew them at their view tick (`view`: view tick and round trip).
/// A lunge with no enemy at its end would be a free dash, so the server drops
/// it from the input.
fn lunge_backed(
    lag: &LagHistory,
    now: Tick,
    view: (Option<f64>, Link),
    avatar: &Avatar,
    offset: Vec2,
    fighters: &[Fighter],
) -> bool {
    let rewind = lag.rewind_target_for(now, view.0, view.1);
    let Some(me) = fighters.iter().find(|f| f.id == avatar.id) else {
        return false;
    };
    let aim = avatar.predicted.position + Vec3::new(offset.x, 0.0, offset.y);
    fighters
        .iter()
        .filter(|f| f.id != me.id && f.side != me.side && f.alive)
        .filter(|f| f64::from(f.spawned_at) <= rewind)
        .filter_map(|f| lag.sample(f.id, rewind))
        .filter(|sample| sample.alive)
        .any(|sample| {
            let d = sample.position - aim;
            Vec2::new(d.x, d.z).length() <= LUNGE_CHECK_SLACK && d.y.abs() <= melee::MAX_RISE
        })
}

/// The collider the player is looking at within reach (a rack), if any.
fn looked_at(avatar: &Avatar, input: &PlayerInput, params: &PlayerParams) -> Option<Gd<Node>> {
    let p = &avatar.predicted;
    if !p.state.alive() {
        return None;
    }
    let eye = to_godot(p.position) + Vector3::UP * p.state.movement.eye_height(&params.movement);
    let direction = to_godot(player::aim_direction(input.yaw, input.pitch, Vec2::ZERO));
    let mut space = avatar
        .parts
        .body
        .get_world_3d()
        .and_then(|world| world.get_direct_space_state())?;
    let exclude: Array<Rid> = array![avatar.parts.body.get_rid()];
    let query = PhysicsRayQueryParameters3D::create_ex(eye, eye + direction * PICKUP_REACH)
        .collision_mask(WORLD_LAYER | INTERACT_LAYER)
        .exclude(&exclude)
        .done()?;
    space
        .intersect_ray(&query)
        .get_or_nil("collider")
        .try_to::<Gd<Node>>()
        .ok()
}

/// Whether the player is looking at the rack holding `weapon`, within reach.
fn pickup_in_reach(
    avatar: &Avatar,
    input: &PlayerInput,
    weapon: WeaponId,
    params: &PlayerParams,
) -> bool {
    looked_at(avatar, input, params)
        .and_then(|node| node.try_cast::<WeaponPickup>().ok())
        .is_some_and(|pickup| pickup.bind().weapon_id() == Some(weapon))
}

fn joined_event(avatar: &Avatar) -> GameEvent {
    GameEvent::Joined {
        id: avatar.id,
        name: avatar.name.clone(),
        team: avatar.team,
        bot: avatar.bot,
    }
}

fn phase_name(phase: Phase) -> &'static str {
    match phase {
        Phase::Lobby => "lobby",
        Phase::Countdown => "countdown",
        Phase::Playing => "playing",
        Phase::Ended { .. } => "ended",
    }
}

/// Ticks between `now` and a shot's rewound tick, for its killcam.
fn rewind_ticks(now: Tick, rewound: f64) -> u8 {
    (f64::from(now) - rewound)
        .round()
        .clamp(0.0, f64::from(u8::MAX)) as u8
}

fn default_primary() -> WeaponId {
    WeaponId::expect("m4")
}

/// The two weapon slots a class fills, for `PlayerState::new` (whose
/// combat state is then replaced by the class's own).
fn loadout_for(class: &Class) -> [WeaponId; 2] {
    let [primary, secondary] = class.weapons();
    let fallback = primary.or(secondary).unwrap_or_else(default_primary);
    [primary.unwrap_or(fallback), secondary.unwrap_or(fallback)]
}

/// The lanes under the map's `BotLanes` node: each child is a lane, and its
/// children are points (in map space) from one team's side to the other's.
fn map_lanes(map: &Gd<Node>) -> Vec<Vec<Vector3>> {
    let Some(parent) = map
        .get_node_or_null("BotLanes")
        .and_then(|n| n.try_cast::<Node3D>().ok())
    else {
        return Vec::new();
    };
    let base = parent.get_transform();
    parent
        .get_children()
        .iter_shared()
        .filter_map(|lane| lane.try_cast::<Node3D>().ok())
        .map(|lane| {
            let lane_base = base * lane.get_transform();
            lane.get_children()
                .iter_shared()
                .filter_map(|point| point.try_cast::<Node3D>().ok())
                .map(|point| (lane_base * point.get_transform()).origin)
                .collect::<Vec<_>>()
        })
        .filter(|points| points.len() >= 2)
        .collect()
}

/// The map's spawn points: `Node3D` children of a `SpawnPoints` node, each
/// facing the way players should, with an optional `team` metadata (0 or 1;
/// none or -1 for either team) and an optional `area`, the name of the part of
/// the map it belongs to ([`shooter_sim::spawn_area`]).
fn map_spawns(map: &Gd<Node>) -> Vec<SpawnPoint> {
    let Some(parent) = map
        .get_node_or_null("SpawnPoints")
        .and_then(|n| n.try_cast::<Node3D>().ok())
    else {
        return Vec::new();
    };
    let base = parent.get_transform();
    let mut areas: Vec<String> = Vec::new();
    parent
        .get_children()
        .iter_shared()
        .filter_map(|child| child.try_cast::<Node3D>().ok())
        .map(|point| {
            let transform = base * point.get_transform();
            let team = point
                .get_meta_ex("team")
                .default(&(-1).to_variant())
                .done()
                .try_to::<i32>()
                .ok()
                .and_then(|t| Team::try_from(t).ok())
                .filter(|t| usize::from(*t) < tdm::TEAM_COUNT);
            let area = point.get_meta_ex("area").default(&"".to_variant()).done();
            let area = area.to_string();
            let area = (!area.is_empty()).then(|| {
                areas.iter().position(|a| *a == area).unwrap_or_else(|| {
                    areas.push(area);
                    areas.len() - 1
                })
            });
            SpawnPoint {
                position: to_sim(transform.origin),
                yaw: transform.basis.get_euler().y,
                team,
                area,
            }
        })
        .collect()
}

/// Spawn points for maps that have none: team 1 in a line through the player
/// start, facing down the map (-Z), and team 2 14 metres further on, facing
/// back. The first slots are nearest the middle.
fn fallback_spawns(start: Vector3) -> Vec<SpawnPoint> {
    [0.0, 1.0, -1.0, 2.0, -2.0, 3.0]
        .into_iter()
        .flat_map(|offset: f32| {
            let x = offset * 2.0;
            [
                SpawnPoint {
                    position: to_sim(start + Vector3::new(x, 0.0, 0.0)),
                    yaw: 0.0,
                    team: Some(0),
                    area: None,
                },
                SpawnPoint {
                    position: to_sim(start + Vector3::new(x * 1.5, 0.0, -14.0)),
                    yaw: PI,
                    team: Some(1),
                    area: None,
                },
            ]
        })
        .collect()
}

/// The map's Hardpoint zones, in rotation order: `Node3D` children of a
/// `Hardpoints` node, each a box centred on the node with its full size in a
/// `size` metadata (a `Vector3`, default 10 x 4 x 10 m) and its HUD name in a
/// `label` metadata (default: the node's name).
fn map_zones(map: &Gd<Node>) -> Vec<Zone> {
    let Some(parent) = map
        .get_node_or_null("Hardpoints")
        .and_then(|n| n.try_cast::<Node3D>().ok())
    else {
        return Vec::new();
    };
    let base = parent.get_transform();
    parent
        .get_children()
        .iter_shared()
        .filter_map(|child| child.try_cast::<Node3D>().ok())
        .take(MAX_HARDPOINT_ZONES)
        .map(|point| {
            let transform = base * point.get_transform();
            let size = point
                .get_meta_ex("size")
                .default(&Vector3::new(10.0, 4.0, 10.0).to_variant())
                .done()
                .try_to::<Vector3>()
                .unwrap_or(Vector3::new(10.0, 4.0, 10.0));
            let name = point
                .get_meta_ex("label")
                .default(&point.get_name().to_variant())
                .done()
                .try_to::<GString>()
                .map(|label| label.to_string())
                .unwrap_or_else(|_| point.get_name().to_string());
            Zone {
                name,
                center: to_sim(transform.origin),
                half_extents: to_sim(size.abs() * 0.5),
            }
        })
        .collect()
}

/// The map's Domination flags: `Node3D` children of a `DominationFlags`
/// node, each a circle centred on the node's floor position, with its radius
/// in a `radius` metadata (default `domination::DEFAULT_RADIUS`) and its
/// letter in a `label` metadata (default: A, B, C in order).
fn map_dom_points(map: &Gd<Node>) -> Vec<FlagPoint> {
    let Some(parent) = map
        .get_node_or_null("DominationFlags")
        .and_then(|n| n.try_cast::<Node3D>().ok())
    else {
        return Vec::new();
    };
    let base = parent.get_transform();
    parent
        .get_children()
        .iter_shared()
        .filter_map(|child| child.try_cast::<Node3D>().ok())
        .take(MAX_DOMINATION_FLAGS)
        .enumerate()
        .map(|(i, point)| {
            let transform = base * point.get_transform();
            let radius = point
                .get_meta_ex("radius")
                .default(&domination::DEFAULT_RADIUS.to_variant())
                .done()
                .try_to::<f32>()
                .unwrap_or(domination::DEFAULT_RADIUS);
            let name = point
                .get_meta_ex("label")
                .default(&GString::from(site_letter(i).as_str()).to_variant())
                .done()
                .try_to::<GString>()
                .map_or_else(|_| site_letter(i), |label| label.to_string());
            FlagPoint {
                radius: radius.clamp(1.0, 12.0),
                ..FlagPoint::new(&name, to_sim(transform.origin))
            }
        })
        .collect()
}

/// Three flags for maps without `DominationFlags`: A by side 0's spawns, B
/// in the middle, C by side 1's (`domination::fallback_points`).
fn fallback_dom_points(spawns: &[SpawnPoint]) -> Vec<FlagPoint> {
    let side = |team: Team| {
        let points: Vec<Vec3> = spawns
            .iter()
            .filter(|p| p.team == Some(team))
            .map(|p| p.position)
            .collect();
        (!points.is_empty()).then(|| points.iter().sum::<Vec3>() / points.len() as f32)
    };
    match side(0).zip(side(1)) {
        Some((a, b)) => domination::fallback_points(a, b),
        None => Vec::new(),
    }
}

/// The point `out` metres from `at` toward `from`, level with it: where smoke
/// screens `at` from there.
fn screen(at: Vec3, from: Vec3, out: f32) -> Vec3 {
    at + Vec3::new(from.x - at.x, 0.0, from.z - at.z).normalize_or_zero() * out
}

/// What the charge needs to know about a player.
fn charge_player(avatar: &Avatar, interact: bool) -> ChargePlayer {
    ChargePlayer {
        id: avatar.id,
        team: avatar.team,
        alive: avatar.predicted.state.alive(),
        position: avatar.predicted.position,
        interact,
    }
}

/// What clients are told about the charge, to send them news only when it
/// changes: where it is, and who is planting or defusing.
fn charge_key(charge: &Charge) -> (ChargeState, Option<(u8, UseKind)>) {
    (charge.state, charge.using.map(|u| (u.by, u.kind)))
}

/// The map's charge sites: `Node3D` children of a `ChargeSites` node, each a
/// box centred on the node with its full size in a `size` metadata (default
/// 5 x 3.6 x 5 m) and its name in a `label` metadata (default: A, B, ... in
/// order).
fn map_charge_sites(map: &Gd<Node>) -> Vec<(String, Site)> {
    let Some(parent) = map
        .get_node_or_null("ChargeSites")
        .and_then(|n| n.try_cast::<Node3D>().ok())
    else {
        return Vec::new();
    };
    let base = parent.get_transform();
    parent
        .get_children()
        .iter_shared()
        .filter_map(|child| child.try_cast::<Node3D>().ok())
        .take(MAX_CHARGE_SITES)
        .enumerate()
        .map(|(i, point)| {
            let transform = base * point.get_transform();
            let default_size = Vector3::new(5.0, 3.6, 5.0);
            let size = point
                .get_meta_ex("size")
                .default(&default_size.to_variant())
                .done()
                .try_to::<Vector3>()
                .unwrap_or(default_size);
            let name = point
                .get_meta_ex("label")
                .default(&GString::from(site_letter(i).as_str()).to_variant())
                .done()
                .try_to::<GString>()
                .map_or_else(|_| site_letter(i), |label| label.to_string());
            (
                name,
                Site {
                    center: to_sim(transform.origin),
                    half_extents: to_sim(size.abs() * 0.5),
                },
            )
        })
        .collect()
}

/// A, B, C, ...
fn site_letter(index: usize) -> String {
    char::from(b'A' + (index % 26) as u8).to_string()
}

/// Two sites for maps without `ChargeSites`: on the defenders' side (side 1)
/// of the middle, one to each flank, so the testing area plays.
fn fallback_charge_sites(spawns: &[SpawnPoint]) -> Vec<(String, Site)> {
    let side = |team: Team| {
        let points: Vec<Vec3> = spawns
            .iter()
            .filter(|p| p.team == Some(team))
            .map(|p| p.position)
            .collect();
        (!points.is_empty()).then(|| points.iter().sum::<Vec3>() / points.len() as f32)
    };
    let Some((attack, defend)) = side(0).zip(side(1)) else {
        return Vec::new();
    };
    let across = Vec3::new(defend.x - attack.x, 0.0, defend.z - attack.z);
    let length = across.length();
    if length < 1.0 {
        return Vec::new();
    }
    let flank = Vec3::new(-across.z, 0.0, across.x) / length * (length * 0.3).min(14.0);
    let middle = attack.lerp(defend, 0.65);
    [("A", middle + flank), ("B", middle - flank)]
        .into_iter()
        .map(|(name, at)| {
            (
                name.to_owned(),
                Site {
                    center: at + Vec3::new(0.0, 1.5, 0.0),
                    half_extents: Vec3::new(2.5, 1.8, 2.5),
                },
            )
        })
        .collect()
}

/// One zone for maps without `Hardpoints`: halfway between the teams' spawns.
fn fallback_zones(spawns: &[SpawnPoint]) -> Vec<Zone> {
    let side = |team: Team| {
        let points: Vec<Vec3> = spawns
            .iter()
            .filter(|p| p.team == Some(team))
            .map(|p| p.position)
            .collect();
        (!points.is_empty()).then(|| points.iter().sum::<Vec3>() / points.len() as f32)
    };
    let Some(center) = side(0)
        .zip(side(1))
        .map(|(a, b)| (a + b) * 0.5)
        .or_else(|| spawns.first().map(|p| p.position))
    else {
        return Vec::new();
    };
    vec![Zone {
        name: "Midfield".to_owned(),
        center: center + Vec3::new(0.0, 1.5, 0.0),
        half_extents: Vec3::new(5.0, 2.0, 5.0),
    }]
}
