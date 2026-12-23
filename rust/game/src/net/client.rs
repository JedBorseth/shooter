//! Connection to a dedicated server.
//!
//! Each physics tick, after the local `FpsPlayer` has predicted its move, the
//! client reads server packets, reconciles the player against the newest
//! snapshot, feeds remote players' states into their interpolation buffers,
//! and sends every unacknowledged input. Each rendered frame it draws remote
//! players as little in the past as the connection allows (about 35 to 50 ms
//! on a clean link; see `SnapshotClock`).
//!
//! The server decides hits and kills and sends them as reliable game events:
//! the client passes them to the local player (kill confirmations, score,
//! damage taken) and emits `kill_reported` for every kill, for a kill feed.
//! It also keeps the match state the HUD shows: the mode, who is playing on
//! which team (`roster`), the match phase, clock, and team scores
//! (`match_info`), and the scoreboard.
//! In Hardpoint it also keeps the map's zones, the live one, and who holds it
//! (`hardpoint_info`), and in Domination the flags and their captures
//! (`domination_info`).
//! In Search and Destroy it also keeps the round (`round_info`), and holds
//! the local player still during a round's freeze, as the server does, and
//! the charge (`charge_info`): its sites, where it is, and who is planting or
//! defusing. It works out each tick whether holding interact would plant or
//! defuse where the local player stands, which holds them still as the server
//! does (`FpsPlayer::set_charge_spot`).
//! With the F4 hitbox overlay on, it also draws, in white, the hitboxes the
//! server rewound for each of our shots, next to the ones drawn here.
//!
//! An optional link conditioner adds latency, jitter, and loss in both
//! directions, to try the netcode at realistic pings against a local server.

use std::collections::VecDeque;

use godot::classes::{
    ENetConnection, ENetPacketPeer, INode, PackedScene, PhysicsRayQueryParameters3D, Time,
};
use godot::global::Error;
use godot::prelude::*;
use shooter_sim::class::{self, Class, DefaultClass, Gun, Wildcard};
use shooter_sim::domination::DominationRules;
use shooter_sim::equipment::Kind;
use shooter_sim::hardpoint::Holder;
use shooter_sim::hitbox::HitboxPose;
use shooter_sim::killcam::{self, Killcam, OwnRecorder, Tape};
use shooter_sim::net::bits::DecodeError;
use shooter_sim::net::conditioner::{LinkConditioner, LinkSettings};
use shooter_sim::net::interpolation::{InterpolationBuffer, SnapshotClock};
use shooter_sim::net::prediction::Reconciled;
use shooter_sim::net::protocol::{
    self as protocol, Baseline, BlipView, ChargeStatus, ChargeView, ClientMessage, DominationView,
    FlagPointView, GameEvent, InputPacket, KillCause, MAX_BUILD_BYTES, MatchClock,
    PROTOCOL_VERSION, ScavengerEvent, ScoreRow, ServerMessage, Snapshot, ZoneView,
};
use shooter_sim::net::query::clean_text;
use shooter_sim::net::snapshot_history::SnapshotHistory;
use shooter_sim::net::{CHANNEL_COUNT, CHANNEL_RELIABLE, DEFAULT_PORT, TICK_RATE, Tick};
use shooter_sim::perk::{Perk, Perks};
use shooter_sim::ruleset;
use shooter_sim::snd::{
    Charge, ChargeContext, ChargePlayer, ChargeState, ChargeUse, RoundEnd, RoundPhase, Site,
    SndRules, UseKind,
};
use shooter_sim::tdm::{MatchRules, Mode, Period, Phase, TEAM_COUNT, Team};
use shooter_sim::weapon::{Slot, WeaponId};

use super::class_dict::{class_from_dict, class_to_dict, error_text};
use super::killcam::{Cast, KillcamView, Playing, ViewDriver, WeaponCue, eye};
use super::remote::{RemotePlayer, RemoteSample};
use super::transport::{self, NetEvent};
use crate::character::corpses::CorpseYard;
use crate::character::magazines::MagazineDrops;
use crate::convert::{to_godot, to_sim};
use crate::effects::CombatEffects;
use crate::hitbox_rig::{self, HitboxRig};
use crate::player::FpsPlayer;

/// What the kill feed calls a knife kill.
const KNIFE_NAME: &str = "Knife";
/// What the kill feed calls a kill by Search and Destroy's charge going off.
const CHARGE_NAME: &str = "Charge";

/// Seconds the server's rewound hitboxes stay drawn after a shot.
const GHOST_SECONDS: f32 = 1.5;
/// Most rewound hitbox sets drawn at once (an automatic weapon fires many).
const MAX_GHOSTS: usize = 24;
/// Ticks past the newest snapshot by which the server has surely put everyone
/// back for a fresh start it told us of (it sends one every other tick).
const CLEAN_AGAIN_TICKS: Tick = 4;

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
enum Status {
    #[default]
    Connecting,
    Joined,
    Rejected,
    Disconnected,
}

#[derive(GodotClass)]
#[class(init, base = Node)]
pub struct NetClient {
    base: Base<Node>,

    #[export]
    #[init(val = GString::from("127.0.0.1"))]
    address: GString,
    #[export]
    #[init(val = i32::from(DEFAULT_PORT))]
    port: i32,
    /// The name other players see.
    #[export]
    player_name: GString,
    /// Primary weapon to ask for when joining (a weapon key, attachment
    /// variants included), or empty for the default class's. Ignored once a
    /// whole class is set (`set_class`).
    #[export]
    primary: GString,
    /// The tactical to ask for ("flash" or "smoke"); anything else is a
    /// flashbang.
    #[export]
    #[init(val = GString::from("flash"))]
    tactical: GString,
    /// The class asked for with `set_class`; until then one is built from
    /// `primary` and `tactical`.
    class: Option<Class>,
    /// The local `FpsPlayer` to predict.
    #[export]
    player_path: NodePath,
    /// Instanced for every other player.
    #[export]
    remote_player_scene: Option<Gd<PackedScene>>,
    /// A floor on how far in the past remote players are drawn, in
    /// milliseconds. Zero lets the delay follow the connection alone (snapshot
    /// rate, lost snapshots, and jitter); raise it only to try a longer delay.
    #[export]
    #[init(val = 0.0)]
    interpolation_ms: f32,
    /// Simulated one-way latency, added in each direction (testing only).
    #[export]
    latency_ms: f32,
    /// Simulated extra random one-way delay (testing only).
    #[export]
    jitter_ms: f32,
    /// Simulated packet loss in each direction, in percent (testing only).
    /// On a simulated link it can change at any time: 100 is an outage.
    #[export]
    loss_percent: f32,

    host: Option<Gd<ENetConnection>>,
    server: Option<Gd<ENetPacketPeer>>,
    player: Option<Gd<FpsPlayer>>,
    status: Status,
    player_id: Option<u8>,
    history: SnapshotHistory,
    newest: Option<Tick>,
    clock: Option<SnapshotClock>,
    remotes: Vec<Remote>,
    outgoing: Option<LinkConditioner>,
    incoming: Option<LinkConditioner>,
    net_events: Vec<NetEvent>,
    /// Reliable gameplay events wait until a local pause ends.
    paused_packets: Vec<Vec<u8>>,
    stats: Stats,
    /// Whether the server was last told to send rewound hitboxes.
    debug_requested: bool,
    /// The server's rewound hitboxes for recent shots, with seconds left.
    ghosts: VecDeque<(Gd<HitboxRig>, f32)>,
    /// Everyone in the game, ourselves included.
    roster: Vec<RosterEntry>,
    match_phase: Option<Phase>,
    match_clock: MatchClock,
    /// Regulation, or the second half.
    match_period: Period,
    team_scores: [u32; TEAM_COUNT],
    score_limit: u32,
    /// The server's game, from its welcome.
    mode: Mode,
    /// The server's build, from its welcome.
    server_build: String,
    /// Hardpoint: the map's zones, the live one (or, not `zone_live`, the
    /// first one to come), who holds it, and the server tick it moves on.
    zones: Vec<ZoneView>,
    active_zone: u8,
    zone_live: bool,
    holder: Holder,
    zone_moves_at: Option<Tick>,
    /// Domination: the map's flags, and who owns each as the server last
    /// said.
    dom_points: Vec<FlagPointView>,
    dom: Option<DominationView>,
    /// The current Search and Destroy round, while a match is being played.
    round: Option<Round>,
    /// The last few seconds of snapshots, ourselves included, for killcams.
    tape: Tape,
    own_recorder: OwnRecorder,
    /// Who killed us last, for the death card.
    last_death: Option<LastDeath>,
    /// Our view angles in the latest snapshot, for one whose input is gone.
    own_angles: (f32, f32),
    /// The killcam the server sent last, with the time it arrived, until
    /// it starts playing.
    killcam: Option<(Killcam, f64)>,
    /// The players killcams are drawn with, while none plays.
    killcam_cast: Option<Cast>,
    /// The killcam playing.
    playing: Option<Playing>,
    /// The teammate we watch through the eyes of ([`Self::spectate`]).
    spectating: Option<(u8, ViewDriver)>,
    /// The kind of the killcam playing, for the HUD.
    playing_kind: Option<killcam::Kind>,
    /// Search and Destroy: the map's charge sites, and the charge as the
    /// server last told us.
    charge_sites: Vec<ZoneView>,
    charge: Option<ChargeView>,
    /// Scavenger's packs on the ground: id, where, and who dropped it.
    scavenger_packs: Vec<(u16, shooter_sim::Vec3, u8)>,
    /// The minimap's enemies from the newest snapshot, and when (seconds,
    /// engine clock) it came.
    blips: Vec<BlipView>,
    blips_at: f64,
    /// The enemy under our crosshair, shown by name in red (`update_aimed`).
    aimed: Option<u8>,
    /// The server tick a fresh start is drawn at, until it is: other players
    /// are drawn in the past, so what they do in their last moments before it
    /// still lands on the map, and goes then ([`Self::clean_map`]).
    clean_again: Option<Tick>,
}

#[derive(Clone, Copy)]
struct Round {
    number: u32,
    phase: RoundPhase,
    ends_at: Tick,
    attackers: Team,
}

/// How we last died ([`NetClient::last_death`]).
#[derive(Clone, Copy)]
struct LastDeath {
    killer: u8,
    health: u8,
    /// Metres from the killer's eye.
    distance: f32,
}

struct RosterEntry {
    id: u8,
    name: String,
    team: Team,
    bot: bool,
    row: ScoreRow,
}

struct Remote {
    id: u8,
    node: Gd<RemotePlayer>,
    buffer: InterpolationBuffer<RemoteSample>,
}

#[derive(Default)]
struct Stats {
    snapshots: u32,
    decode_errors: u32,
    /// Snapshots that came so late that the one they build on was gone.
    late_snapshots: u32,
    bytes_in: u64,
    bytes_out: u64,
    window_start: f64,
    window_in: u64,
    window_out: u64,
    kbps_in: f64,
    kbps_out: f64,
    server_position: Vector3,
    /// Our shots the server counted as hits, and as kills.
    hits_confirmed: u32,
    kills_confirmed: u32,
    /// Times another player hit us, and killed us.
    times_hurt: u32,
    deaths: u32,
    /// Players' hitboxes the server sent back as it rewound them (debug).
    rewound_received: u32,
}

#[godot_api]
impl INode for NetClient {
    fn ready(&mut self) {
        // Run after the player's tick, so this tick's input goes out right away.
        self.base_mut().set_physics_process_priority(1);
        crate::body::check_tick_rate();
        self.clock = Some(SnapshotClock::new(self.interpolation_ms / 1000.0));
        let path = self.player_path.clone();
        self.player = self.base().try_get_node_as::<FpsPlayer>(&path);
        if self.player.is_none() {
            godot_error!("net client: player_path does not point to an FpsPlayer");
        }

        let link = LinkSettings {
            latency: self.latency_ms / 1000.0,
            jitter: self.jitter_ms / 1000.0,
            loss: self.loss_percent / 100.0,
        };
        if !link.is_perfect() {
            self.outgoing = Some(LinkConditioner::new(link, 1));
            self.incoming = Some(LinkConditioner::new(link, 2));
            godot_print!(
                "net client: simulating {} ms latency, {} ms jitter, {}% loss each way",
                self.latency_ms,
                self.jitter_ms,
                self.loss_percent
            );
        }

        let mut host = ENetConnection::new_gd();
        if host
            .create_host_ex()
            .max_peers(1)
            .max_channels(CHANNEL_COUNT)
            .done()
            != Error::OK
        {
            godot_error!("net client: cannot create an ENet host");
            self.status = Status::Disconnected;
            return;
        }
        self.server = host
            .connect_to_host_ex(&self.address, self.port)
            .channels(CHANNEL_COUNT)
            .done();
        if self.server.is_none() {
            godot_error!(
                "net client: cannot connect to {}:{}",
                self.address,
                self.port
            );
            self.status = Status::Disconnected;
            return;
        }
        godot_print!("net client: connecting to {}:{}", self.address, self.port);
        self.host = Some(host);
    }

    fn physics_process(&mut self, _delta: f64) {
        let _profile = crate::profile::scope("client/net");
        let Some(mut host) = self.host.clone() else {
            return;
        };
        let paused = self.base().get_tree().is_paused();
        let now = Time::singleton().get_ticks_usec() as f64 / 1e6;
        if !paused {
            for bytes in std::mem::take(&mut self.paused_packets) {
                self.handle_packet(&bytes);
            }
        }
        let mut events = std::mem::take(&mut self.net_events);
        events.clear();
        transport::service(&mut host, &mut events);
        for event in events.drain(..) {
            match event {
                NetEvent::Connect(mut peer) => {
                    let hello = ClientMessage::Hello {
                        version: PROTOCOL_VERSION,
                        name: self.player_name.to_string(),
                    };
                    transport::send_reliable(&mut peer, &hello.encode());
                    let class = ClientMessage::Class(self.current_class());
                    transport::send_reliable(&mut peer, &class.encode());
                }
                NetEvent::Disconnect(_) => self.on_disconnected(),
                NetEvent::Receive(_, bytes, channel) => {
                    if paused {
                        if channel == CHANNEL_RELIABLE {
                            self.paused_packets.push(bytes);
                        }
                        continue;
                    }
                    self.count_in(bytes.len());
                    // The handshake is reliable: ENet already resends it, so the
                    // simulated loss only applies to unreliable traffic.
                    match &mut self.incoming {
                        Some(link) if channel != CHANNEL_RELIABLE => link.send(now, bytes),
                        _ => self.handle_packet(&bytes),
                    }
                }
            }
        }
        self.net_events = events;
        for link in [&mut self.incoming, &mut self.outgoing]
            .into_iter()
            .flatten()
        {
            link.settings.loss = self.loss_percent / 100.0;
        }
        if let Some(link) = &mut self.incoming {
            for bytes in link.receive(now) {
                if !paused {
                    self.handle_packet(&bytes);
                }
            }
        }

        if self.status == Status::Joined && !paused {
            let charge = self.charge_spot();
            if let Some(player) = &mut self.player {
                player.bind_mut().set_charge_spot(charge.is_some());
                player
                    .bind_mut()
                    .set_defuse_spot(charge == Some(UseKind::Defuse));
            }
            self.send_inputs(now);
            self.send_debug_request();
        }
        if let (Some(link), Some(server)) = (&mut self.outgoing, &mut self.server) {
            for bytes in link.receive(now) {
                transport::send_unreliable(server, &bytes);
            }
        }
        host.flush();
        self.update_bandwidth(now);
    }

    fn process(&mut self, delta: f64) {
        let _profile = crate::profile::scope("client/remotes");
        if self.base().get_tree().is_paused()
            || self.status != Status::Joined
            || self.newest.is_none()
        {
            return;
        }
        let round_trip = (self.ping_ms() / 1000.0) as f32;
        let Some(clock) = &mut self.clock else {
            return;
        };
        clock.set_round_trip(round_trip);
        let render_tick = clock.advance(delta as f32);
        // A fire press that no tick has acted on yet aims at the frame it was
        // clicked on, and the server rewinds hitboxes to that frame's tick.
        // Until the tick fires it, hitboxes stay posed there (bodies still
        // move on), so the local hit test agrees with the server's.
        let pressed_at = self
            .player
            .as_ref()
            .and_then(|player| player.bind().pending_press_view_tick())
            .filter(|tick| *tick < render_tick);
        let mut watched = None;
        for remote in &mut self.remotes {
            // Sampled first: the buffer drops snapshots older than a sample.
            let held = pressed_at.and_then(|tick| remote.buffer.sample(tick));
            if let Some(sample) = remote.buffer.sample(render_tick) {
                remote.node.bind_mut().apply(&sample, delta as f32);
                if self.spectating.as_ref().is_some_and(|s| s.0 == remote.id) {
                    watched = Some(sample);
                }
            }
            if let Some(held) = held {
                remote.node.bind_mut().hold_hitboxes(&held);
            }
        }
        // Shots fired before the next frame aim at what was just drawn.
        if let Some(player) = &mut self.player {
            player.bind_mut().set_view_tick(render_tick);
        }
        if self
            .clean_again
            .is_some_and(|t| render_tick >= f64::from(t))
        {
            self.clean_map();
            self.clean_again = None;
        }
        self.age_ghosts(delta as f32);
        self.update_spectating(watched, delta as f32);
        self.update_killcam(delta as f32);
        self.update_aimed();
    }

    fn exit_tree(&mut self) {
        // A server that already went away has no peer left to tell.
        if let Some(server) = &mut self.server
            && server.is_active()
        {
            server.peer_disconnect_now();
        }
        // The player may already be gone when the whole scene is torn down.
        if let Some(player) = &mut self.player
            && player.is_instance_valid()
        {
            player.bind_mut().stop_prediction();
        }
    }
}

#[godot_api]
impl NetClient {
    /// A player killed another (both ids as in `player_id`; bots from 200).
    #[signal]
    fn kill_reported(killer: i32, victim: i32, weapon: GString, headshot: bool);

    /// Someone joined, left, or changed team or name.
    #[signal]
    fn roster_changed();

    /// The match phase or the team scores changed.
    #[signal]
    fn match_changed();

    /// New scoreboard figures arrived.
    #[signal]
    fn scoreboard_changed();

    /// A chat message from player `from` (named `name`), to everyone or to
    /// their team.
    #[signal]
    fn chat_received(from: i32, name: GString, text: GString, team: bool);

    /// Hardpoint: the live zone moved, or changed hands.
    #[signal]
    fn hardpoint_changed();

    /// Domination: a flag changed owner, or a capture started, stalled, or
    /// changed speed.
    #[signal]
    fn domination_changed();

    /// A Search and Destroy round changed phase.
    #[signal]
    fn round_changed();

    /// A killcam started playing: `info` as in `killcam_info`.
    #[signal]
    fn killcam_started(info: VarDictionary);

    /// The killcam ended (finished, skipped, or cut short by a respawn).
    #[signal]
    fn killcam_ended();
    /// Search and Destroy: the charge changed hands, was dropped, planted,
    /// defused, or went off, or someone started or stopped planting or
    /// defusing it (`charge_info`).
    #[signal]
    fn charge_changed();

    /// Scavenger: a pack was dropped, taken, or went (`scavenger_packs`).
    /// `taken_by` is who took one (-1 when none was).
    #[signal]
    fn scavenger_changed(taken_by: i32);

    /// Player `by` said battle chatter `line` (`chatter::Line::key`, the
    /// recording's name). `voice_lines.gd` plays it.
    #[signal]
    fn voice_said(by: i32, line: GString);

    /// Every player, ourselves included, as dictionaries with `id`, `name`,
    /// `team`, `bot`, `me`, `score`, `kills`, `deaths`, `ping`, `ready`,
    /// `alive`, `captures` (Domination: flags taken; Search and Destroy:
    /// charges planted), `defuses`, `defends` (Domination), and
    /// `hill_seconds` (Hardpoint), and the match report's `damage`,
    /// `best_streak`, `shots`, `hits`, and `headshots`. Sorted by team and then by score.
    #[func]
    fn roster(&self) -> Array<VarDictionary> {
        let mut entries: Vec<&RosterEntry> = self.roster.iter().collect();
        entries.sort_by_key(|e| (e.team, std::cmp::Reverse(e.row.score), e.id));
        entries
            .into_iter()
            .map(|e| {
                let mut d = VarDictionary::new();
                d.set("id", i32::from(e.id));
                d.set("name", &GString::from(e.name.as_str()));
                d.set("team", i32::from(e.team));
                d.set("bot", e.bot);
                d.set("me", Some(e.id) == self.player_id);
                d.set("score", e.row.score);
                d.set("kills", e.row.kills);
                d.set("deaths", e.row.deaths);
                d.set("captures", e.row.captures);
                d.set("defuses", e.row.defuses);
                d.set("defends", e.row.defends);
                d.set("ping", i32::from(e.row.ping_ms));
                d.set("ready", e.row.ready);
                d.set("hill_seconds", e.row.hill_seconds);
                d.set("alive", e.row.alive);
                d.set("damage", e.row.damage);
                d.set("best_streak", e.row.best_streak);
                d.set("shots", e.row.shots);
                d.set("hits", e.row.hits);
                d.set("headshots", e.row.headshots);
                d
            })
            .collect()
    }

    /// The match as a dictionary: `mode` ("tdm", "hardpoint", "snd", or
    /// "dom"), `mode_name`, `phase` ("lobby", "countdown", "playing",
    /// "ended", or "" before the server said), `seconds_left` (0 without a
    /// clock), `paused` (the clock stands still at `seconds_left`), `scores`
    /// (per team: kills, points, or rounds won), `score_limit` (0 for none),
    /// `winner` (a team; -1 for a draw), `my_team`, `period` ("regulation" or
    /// "second_half"), `half` (1 or 2 in Domination, 0 in a mode without
    /// halves), `side` (ours: "attack" or "defend" in a Search and Destroy
    /// round, the home flag's name in Domination, else ""), and per team like
    /// `scores`, `players` on it and how many are `alive`.
    #[func]
    fn match_info(&self) -> VarDictionary {
        let mut d = VarDictionary::new();
        d.set("mode", self.mode.key());
        d.set("mode_name", self.mode.label());
        let (phase, winner) = match self.match_phase {
            None => ("", -1),
            Some(Phase::Lobby) => ("lobby", -1),
            Some(Phase::Countdown) => ("countdown", -1),
            Some(Phase::Playing) => ("playing", -1),
            Some(Phase::Ended { winner }) => ("ended", winner.map_or(-1, i32::from)),
        };
        d.set("phase", phase);
        d.set("winner", winner);
        let left = self
            .match_clock
            .ticks_left(self.newest.unwrap_or_default())
            .unwrap_or_default();
        d.set("seconds_left", f64::from(left) / f64::from(TICK_RATE));
        // What the clock starts from, by the mode's rules: a half, or a round.
        let length = MatchRules::for_mode(self.mode).time_limit;
        d.set(
            "length",
            f64::from(length.unwrap_or(SndRules::default().round_time)),
        );
        d.set("paused", matches!(self.match_clock, MatchClock::Paused(_)));
        let period = match self.match_period {
            Period::Regulation => "regulation",
            Period::SecondHalf => "second_half",
        };
        d.set("period", period);
        let scores: PackedInt32Array = self.team_scores.iter().map(|s| *s as i32).collect();
        d.set("scores", &scores);
        d.set("score_limit", self.score_limit);
        d.set("my_team", self.local_team().map_or(-1, i32::from));
        let half = match (self.mode, self.match_period) {
            (Mode::Domination, Period::Regulation) => 1,
            (Mode::Domination, Period::SecondHalf) => 2,
            _ => 0,
        };
        d.set("half", half);
        d.set("side", &GString::from(self.side_name()));
        let mut players = [0; TEAM_COUNT];
        let mut alive = [0; TEAM_COUNT];
        for entry in &self.roster {
            let team = usize::from(entry.team);
            if team < TEAM_COUNT {
                players[team] += 1;
                alive[team] += i32::from(entry.row.alive);
            }
        }
        d.set("players", &PackedInt32Array::from(players));
        d.set("alive", &PackedInt32Array::from(alive));
        d
    }

    /// Hardpoint, as a dictionary: `zones` (each with `name`, `center`, and
    /// `size`, in rotation order; empty in other modes), `active` and `next`
    /// (indices into `zones`), `live` (`active` can be held; before the match's
    /// first zone goes live it is the one to come), `holder` ("neutral",
    /// "ally", "enemy", or "contested"), and `seconds_to_move` (until the next
    /// zone, or the first, goes live; -1 outside a match).
    #[func]
    fn hardpoint_info(&self) -> VarDictionary {
        let mut d = VarDictionary::new();
        let zones: Array<VarDictionary> = self
            .zones
            .iter()
            .map(|zone| {
                let mut entry = VarDictionary::new();
                entry.set("name", &GString::from(zone.name.as_str()));
                entry.set("center", to_godot(zone.center));
                entry.set("size", to_godot(zone.half_extents * 2.0));
                entry
            })
            .collect();
        d.set("zones", &zones);
        let active = usize::from(self.active_zone);
        d.set("active", active as i32);
        d.set("live", self.zone_live);
        let next = if self.zones.is_empty() {
            0
        } else {
            (active + 1) % self.zones.len()
        };
        d.set("next", next as i32);
        let holder = match self.holder {
            Holder::Neutral => "neutral",
            Holder::Contested => "contested",
            Holder::Held(team) if Some(team) == self.local_team() => "ally",
            Holder::Held(_) => "enemy",
        };
        d.set("holder", holder);
        let seconds = match (self.zone_moves_at, self.newest) {
            (Some(at), Some(now)) => f64::from(at.saturating_sub(now)) / f64::from(TICK_RATE),
            _ => -1.0,
        };
        d.set("seconds_to_move", seconds);
        d
    }

    /// Domination, as a dictionary: `flags` (empty in other modes), each with
    /// `name`, `center`, `floor` (the circle's floor height), `radius`,
    /// `owner` and `claim` ("ally", "enemy", or "neutral"), `progress` (the
    /// step under way, neutralising an owned flag or capturing a neutral one,
    /// 0 to 1, run on from the server's last word at its speed),
    /// `contested`, and `capturers`; and `swapped` (halftime has passed).
    #[func]
    fn domination_info(&self) -> VarDictionary {
        let mut d = VarDictionary::new();
        let rules = DominationRules::default();
        let local = self.local_team();
        let side = |team: Option<Team>| match team {
            None => "neutral",
            Some(t) if Some(t) == local => "ally",
            Some(_) => "enemy",
        };
        let since = match (&self.dom, self.newest) {
            (Some(view), Some(now)) => {
                f32::from(u16::try_from(now.saturating_sub(view.tick)).unwrap_or(u16::MAX))
                    / TICK_RATE as f32
            }
            _ => 0.0,
        };
        let flags: Array<VarDictionary> = self
            .dom_points
            .iter()
            .enumerate()
            .map(|(i, point)| {
                let status = self
                    .dom
                    .as_ref()
                    .and_then(|v| v.flags.get(i))
                    .copied()
                    .unwrap_or_default();
                // An enemy's flag is neutralised first (`FlagState`).
                let step = match status.owner {
                    Some(_) => rules.neutralize_seconds,
                    None => rules.capture_seconds,
                };
                let progress = (f32::from(status.progress) / 255.0
                    + since * f32::from(status.capturers) / step)
                    .clamp(0.0, 1.0);
                let mut entry = VarDictionary::new();
                entry.set("name", &GString::from(point.name.as_str()));
                entry.set("center", to_godot(point.center));
                entry.set("floor", point.center.y - point.half_height);
                entry.set("radius", point.radius);
                entry.set("owner", side(status.owner));
                entry.set("claim", side(status.claim));
                entry.set("progress", progress);
                entry.set("contested", status.contested);
                entry.set("capturers", i32::from(status.capturers));
                entry
            })
            .collect();
        d.set("flags", &flags);
        d.set("swapped", self.dom.as_ref().is_some_and(|v| v.swapped));
        d
    }

    /// The Search and Destroy round as a dictionary: `number` (0 when no
    /// round is on), `phase` ("freeze", "live", "over", or ""),
    /// `seconds_left` (the fuse, once the charge is planted), `attacking`
    /// (whether our team attacks), `winner` (the team that took the round,
    /// or -1), and `reason` ("eliminated", "time", "detonated", or "defused").
    /// The teams swap sides after every round.
    #[func]
    fn killcam_info(&self) -> VarDictionary {
        let mut info = VarDictionary::new();
        let Some(playing) = &self.playing else {
            return info;
        };
        let playback = &playing.playback;
        let k = playback.killcam();
        let kind = match k.kind {
            killcam::Kind::Round => "round",
            killcam::Kind::Final => "final",
        };
        let def = k.weapon.def();
        let base = crate::viewmodel::base_weapon(k.weapon).def().name.clone();
        let weapon = match k.cause {
            KillCause::Knife => KNIFE_NAME.to_owned(),
            KillCause::Equipment(kind) => kind.name().to_owned(),
            KillCause::Charge => CHARGE_NAME.to_owned(),
            KillCause::Weapon => base,
        };
        let attachment = match k.cause {
            KillCause::Weapon => def
                .fitted
                .iter()
                .map(|a| a.label())
                .collect::<Vec<_>>()
                .join("  ·  "),
            _ => String::new(),
        };
        info.set("kind", kind);
        info.set("killer", i32::from(k.killer));
        info.set("killer_name", &self.name_of(i32::from(k.killer)));
        info.set("killer_team", self.team_of(i32::from(k.killer)));
        info.set("victim", i32::from(k.victim));
        info.set("victim_name", &self.name_of(i32::from(k.victim)));
        info.set("weapon", weapon.as_str());
        info.set("attachment", attachment.as_str());
        info.set("headshot", k.headshot);
        info.set("progress", playback.progress());
        info.set("past_kill", playback.past_kill());
        info.set("me_killer", Some(k.killer) == self.player_id);
        info
    }

    /// Dead in Search and Destroy: watches player `id` through their own eyes,
    /// weapon in hand, until called with another id, or -1 for our own view.
    #[func]
    fn spectate(&mut self, id: i32) {
        let id = u8::try_from(id).ok();
        if id == self.spectating.as_ref().map(|s| s.0) || (id.is_some() && self.playing.is_some()) {
            return;
        }
        self.stop_spectating();
        if let Some(id) = id
            && let Some(remote) = self.remotes.iter_mut().find(|r| r.id == id)
        {
            remote.node.bind_mut().set_first_person(true);
            self.spectating = Some((id, ViewDriver::default()));
        }
    }

    /// The player watched through their own eyes, or -1.
    #[func]
    fn spectated(&self) -> i32 {
        self.spectating.as_ref().map_or(-1, |s| i32::from(s.0))
    }

    /// Whether a killcam is playing.
    #[func]
    fn in_killcam(&self) -> bool {
        self.playing.is_some()
    }

    /// Search and Destroy's round as a dictionary: `number` (from 1; 0 outside
    /// a match), `phase` ("", "freeze", "live", or "over"), `seconds_left` in
    /// it, `attacking` (our side), and once it is over, `winner` (a team, else
    /// -1) and `reason` ("eliminated", "time", "detonated", or "defused").
    #[func]
    fn round_info(&self) -> VarDictionary {
        let mut d = VarDictionary::new();
        let Some(round) = self.round else {
            d.set("number", 0);
            d.set("phase", "");
            d.set("seconds_left", 0.0);
            d.set("attacking", false);
            d.set("winner", -1);
            d.set("reason", "");
            return d;
        };
        let (phase, winner, reason) = match round.phase {
            RoundPhase::Freeze => ("freeze", -1, ""),
            RoundPhase::Live => ("live", -1, ""),
            RoundPhase::Over { winner, reason } => (
                "over",
                i32::from(winner),
                match reason {
                    RoundEnd::Eliminated => "eliminated",
                    RoundEnd::Time => "time",
                    RoundEnd::Detonated => "detonated",
                    RoundEnd::Defused => "defused",
                },
            ),
        };
        d.set("number", round.number);
        d.set("phase", phase);
        d.set("seconds_left", self.seconds_until(Some(round.ends_at)));
        d.set("attacking", self.local_team() == Some(round.attackers));
        d.set("winner", winner);
        d.set("reason", reason);
        d
    }

    /// The enemies our minimap shows, as the server decided
    /// (`shooter_sim::radar`): dictionaries with `id`, `position` (a
    /// `Vector3` on the ground plane, y 0), and `alpha` (1, fading to 0 over the dot's last second).
    #[func]
    fn radar_blips(&self) -> Array<VarDictionary> {
        let now = Time::singleton().get_ticks_usec() as f64 / 1e6;
        let since = (now - self.blips_at).max(0.0) as f32;
        let life = shooter_sim::radar::fire_life() as f32 / TICK_RATE as f32;
        self.blips
            .iter()
            .filter_map(|blip| {
                let age = blip.age as f32 / TICK_RATE as f32 + since;
                let alpha = (life - age).clamp(0.0, 1.0);
                if alpha <= 0.0 {
                    return None;
                }
                let at = blip.position();
                let mut d = VarDictionary::new();
                d.set("id", i32::from(blip.id));
                d.set("position", Vector3::new(at.x, 0.0, at.y));
                d.set("alpha", alpha);
                Some(d)
            })
            .collect()
    }

    /// Whether the crosshair is on an enemy it may show as one: the
    /// crosshair turns red (Black Ops 2; not on a Cold-Blooded enemy).
    #[func]
    fn aiming_at_enemy(&self) -> bool {
        self.aimed.is_some()
    }

    /// Whether our own player carries the perk `key`.
    #[func]
    fn has_perk(&self, key: GString) -> bool {
        let Some(perk) = shooter_sim::perk::Perk::by_key(&key.to_string()) else {
            return false;
        };
        self.player
            .as_ref()
            .is_some_and(|p| p.bind().perks().has(perk))
    }

    /// Scavenger packs this player can see and take: none without the
    /// perk; otherwise every enemy's, as dictionaries with `id` and `position` (the ground under it).
    #[func]
    fn scavenger_packs(&self) -> Array<VarDictionary> {
        let mine = self
            .player
            .as_ref()
            .map_or(Perks::NONE, |p| p.bind().perks());
        if !mine.has(Perk::Scavenger) {
            return Array::new();
        }
        let local = self.local_team();
        self.scavenger_packs
            .iter()
            .filter(|(_, _, by)| {
                let team = self.roster.iter().find(|e| e.id == *by).map(|e| e.team);
                Some(*by) != self.player_id && (team.is_none() || team != local)
            })
            .map(|(id, at, _)| {
                let mut d = VarDictionary::new();
                d.set("id", i64::from(*id));
                d.set("position", to_godot(*at));
                d
            })
            .collect()
    }

    /// Search and Destroy's charge as a dictionary: `sites` (each with
    /// `name`, `center`, and `size`; empty in other modes), `status` ("",
    /// "carried", "dropped", "planted", "detonated", or "defused"),
    /// `carrier` (who carries it, -1 for nobody or someone we are not told
    /// of), `carrying` (we do), `position` (where it lies or stands, or its
    /// carrier's feet when we can see them; `has_position` says whether
    /// there is one), `site` (where it was planted, or -1), `user` (who is
    /// planting or defusing, -1 for nobody we are told of), `use_kind`
    /// ("plant" or "defuse"), `use_progress` (0 to 1), and `spot` ("plant",
    /// "defuse", or "": what holding interact would do where we stand).
    #[func]
    fn charge_info(&self) -> VarDictionary {
        let mut d = VarDictionary::new();
        let sites: Array<VarDictionary> = self
            .charge_sites
            .iter()
            .map(|site| {
                let mut entry = VarDictionary::new();
                entry.set("name", &GString::from(site.name.as_str()));
                entry.set("center", to_godot(site.center));
                entry.set("size", to_godot(site.half_extents * 2.0));
                entry
            })
            .collect();
        d.set("sites", &sites);
        let (status, carrier, at, site) = match self.charge.map(|c| c.status) {
            None => ("", None, None, -1),
            Some(ChargeStatus::Carried { by }) => {
                ("carried", by, by.and_then(|id| self.carrier_feet(id)), -1)
            }
            Some(ChargeStatus::Dropped { at }) => ("dropped", None, Some(to_godot(at)), -1),
            Some(ChargeStatus::Planted { site, at }) => {
                ("planted", None, Some(to_godot(at)), i32::from(site))
            }
            Some(ChargeStatus::Detonated { site, at }) => {
                ("detonated", None, Some(to_godot(at)), i32::from(site))
            }
            Some(ChargeStatus::Defused { site, at }) => {
                ("defused", None, Some(to_godot(at)), i32::from(site))
            }
        };
        d.set("status", status);
        d.set("carrier", carrier.map_or(-1, i32::from));
        d.set("carrying", carrier.is_some() && carrier == self.player_id);
        d.set("has_position", at.is_some());
        d.set("position", at.unwrap_or(Vector3::ZERO));
        d.set("site", site);
        let using = self.charge.and_then(|c| c.using);
        d.set("user", using.map_or(-1, |u| i32::from(u.by)));
        d.set(
            "use_kind",
            match using.map(|u| u.kind) {
                Some(UseKind::Plant) => "plant",
                Some(UseKind::Defuse) => "defuse",
                None => "",
            },
        );
        let progress = match (using, self.newest) {
            (Some(u), Some(now)) if u.done_at > u.started_at => {
                f64::from(now.saturating_sub(u.started_at)) / f64::from(u.done_at - u.started_at)
            }
            _ => 0.0,
        };
        d.set("use_progress", progress.clamp(0.0, 1.0));
        d.set(
            "spot",
            match self.charge_spot() {
                Some(UseKind::Plant) => "plant",
                Some(UseKind::Defuse) => "defuse",
                None => "",
            },
        );
        d
    }

    /// The weapons a class may use as its primary, as dictionaries with
    /// `key`, `name`, and `attachments` (each a dictionary with `key`, the
    /// variant's weapon key such as "m4+grip", and `name`), in table order.
    #[func]
    fn loadout_weapons() -> Array<VarDictionary> {
        class::class_weapons(Slot::Primary)
            .into_iter()
            .map(|id| id.def())
            .map(|def| {
                let mut d = VarDictionary::new();
                d.set("key", &GString::from(def.key.as_str()));
                d.set("name", &GString::from(def.name.as_str()));
                let attachments: Array<VarDictionary> = def
                    .attachments
                    .iter()
                    .filter(|a| ruleset::ranked().attachment(**a))
                    .map(|a| {
                        let mut entry = VarDictionary::new();
                        entry.set("key", &GString::from(&format!("{}+{}", def.key, a.key())));
                        entry.set("name", a.label());
                        entry
                    })
                    .collect();
                d.set("attachments", &attachments);
                d
            })
            .collect()
    }

    /// The primary weapon key we spawn with (an attachment variant's key
    /// for a single attachment), or "" for none.
    #[func]
    fn loadout(&self) -> GString {
        let primary = self.current_class().primary.and_then(Gun::weapon);
        primary.map_or_else(GString::new, |id| GString::from(id.def().key.as_str()))
    }

    /// The class we spawn with, as a dictionary (`class_dict`).
    #[func]
    fn loadout_class(&self) -> VarDictionary {
        class_to_dict(&self.current_class())
    }

    /// Asks for a class (a dictionary, see `class_dict`) from our next
    /// spawn on. Returns "" when sent, or why it breaks a rule (and then
    /// nothing is sent; the server would refuse it too).
    #[func]
    fn set_class(&mut self, class: VarDictionary) -> GString {
        let Some(class) = class_from_dict(&class) else {
            return GString::from("Unknown item");
        };
        if let Err(error) = class.validate() {
            return GString::from(error_text(error));
        }
        self.class = Some(class);
        self.send_reliable(&ClientMessage::Class(class));
        GString::new()
    }

    /// What a class (a dictionary) costs, and whether it is allowed:
    /// `cost` (points), `picks` (the budget), and `error` ("" when valid).
    #[func]
    fn check_class(class: VarDictionary) -> VarDictionary {
        let mut d = VarDictionary::new();
        d.set("picks", i64::from(class::PICKS));
        match class_from_dict(&class) {
            Some(class) => {
                d.set("cost", i64::from(class.cost()));
                let error = class.validate().err().map_or("", error_text);
                d.set("error", error);
            }
            None => {
                d.set("cost", 0);
                d.set("error", "Unknown item");
            }
        }
        d
    }

    /// Everything a class can hold under the ranked rules (restricted items
    /// are left out), for the create-a-class menu:
    /// `primaries` and `secondaries` (each `key`, `name`, `class` and
    /// `class_order` (its Create-a-Class group), and `attachments`, a list of
    /// `key` and `name`), `tacticals` (`key`, `name`), `perks`
    /// (`key`, `name`, `summary`, and `tier`, 1 to 3, in tier order), and
    /// `wildcards` (`key`, `name`, `summary`).
    #[func]
    fn class_items() -> VarDictionary {
        let weapons = |slot: Slot| -> Array<VarDictionary> {
            class::class_weapons(slot)
                .into_iter()
                .map(|id| {
                    let def = id.def();
                    let mut d = VarDictionary::new();
                    d.set("key", &GString::from(def.key.as_str()));
                    d.set("name", &GString::from(def.name.as_str()));
                    d.set("class", def.class.label());
                    d.set("class_order", def.class.order() as i64);
                    let attachments: Array<VarDictionary> = def
                        .attachments
                        .iter()
                        .filter(|a| ruleset::ranked().attachment(**a))
                        .map(|a| {
                            let mut entry = VarDictionary::new();
                            entry.set("key", a.key());
                            entry.set("name", a.label());
                            entry.set("optic", a.optic());
                            entry
                        })
                        .collect();
                    d.set("attachments", &attachments);
                    d
                })
                .collect()
        };
        let mut d = VarDictionary::new();
        d.set("primaries", &weapons(Slot::Primary));
        d.set("secondaries", &weapons(Slot::Secondary));
        d.set("tacticals", &Self::tacticals());
        let rules = ruleset::ranked();
        let wildcards: Array<VarDictionary> = Wildcard::ALL
            .iter()
            .filter(|w| rules.wildcard(**w))
            .map(|w| {
                let mut entry = VarDictionary::new();
                entry.set("key", w.key());
                entry.set("name", w.label());
                entry.set("summary", w.summary());
                entry
            })
            .collect();
        d.set("wildcards", &wildcards);
        let perks: Array<VarDictionary> = shooter_sim::perk::Tier::ALL
            .into_iter()
            .flat_map(shooter_sim::perk::Perk::of_tier)
            .filter(|p| rules.perk(*p))
            .map(|p| {
                let mut entry = VarDictionary::new();
                entry.set("key", p.key());
                entry.set("name", p.label());
                entry.set("summary", p.summary());
                entry.set("tier", i64::from(p.tier().number()));
                entry
            })
            .collect();
        d.set("perks", &perks);
        d
    }

    /// A perk's tier (1 to 3) by key, or 0 for an unknown key.
    #[func]
    fn perk_tier(key: GString) -> i32 {
        shooter_sim::perk::Perk::by_key(&key.to_string())
            .map_or(0, |p| i32::from(p.tier().number()))
    }

    /// The ready-made classes, each a class dictionary with its `name`.
    #[func]
    fn default_classes() -> Array<VarDictionary> {
        DefaultClass::ALL
            .iter()
            .map(|default| {
                let mut d = class_to_dict(&default.class());
                d.set("name", default.name());
                d
            })
            .collect()
    }

    /// A player's name, or "" if unknown.
    #[func]
    fn name_of(&self, id: i32) -> GString {
        self.entry(id)
            .map_or_else(GString::new, |e| GString::from(e.name.as_str()))
    }

    /// A player's team, or -1 if unknown.
    #[func]
    fn team_of(&self, id: i32) -> i32 {
        self.entry(id).map_or(-1, |e| i32::from(e.team))
    }

    /// Sends a chat message to everyone, or with `team` to our team. The
    /// server cleans and rate-limits it, and echoes it back to us.
    #[func]
    fn send_chat(&mut self, text: GString, team: bool) {
        let text = text.to_string();
        if text.trim().is_empty() {
            return;
        }
        self.send_reliable(&ClientMessage::Chat { text, team });
    }

    /// Our last death, for the death card: `killer` (a player id), the
    /// `health` they had left (0 to 100), and the `distance` in metres. Empty
    /// before the first, and for a fall.
    #[func]
    fn last_death(&self) -> VarDictionary {
        let mut d = VarDictionary::new();
        if let Some(death) = self.last_death {
            d.set("killer", i32::from(death.killer));
            d.set("health", i32::from(death.health));
            d.set("distance", death.distance);
        }
        d
    }

    /// Tells the server we are ready (or not) to start the match. On the
    /// results it asks for the next match at once, which starts when more than
    /// half of the people here have asked.
    #[func]
    fn set_ready(&mut self, ready: bool) {
        self.send_reliable(&ClientMessage::Ready { ready });
    }

    /// Picks the primary weapon (a weapon key, attachment variants
    /// included) for our next spawn, keeping the rest of the class. Returns
    /// false for a weapon that cannot be a class's primary.
    #[func]
    fn set_loadout(&mut self, primary: GString) -> bool {
        let Some(gun) = gun_of(&primary.to_string()) else {
            return false;
        };
        let mut class = self.current_class();
        class.primary = Some(gun);
        if class.validate().is_err() {
            return false;
        }
        self.primary = primary;
        self.class = Some(class);
        self.send_reliable(&ClientMessage::Class(class));
        true
    }

    /// Picks the tactical ("smoke", or "flash" where the ranked rules allow
    /// it) for our next spawn. Returns false for anything else.
    #[func]
    fn choose_tactical(&mut self, key: GString) -> bool {
        let Some(kind) = Kind::by_key(&key.to_string())
            .filter(|kind| !kind.lethal() && ruleset::ranked().equipment(*kind))
        else {
            return false;
        };
        self.tactical = key;
        let mut class = self.current_class();
        class.tactical = kind;
        self.class = Some(class);
        self.send_reliable(&ClientMessage::Class(class));
        true
    }

    /// The tactical every menu offers: key and name pairs.
    #[func]
    fn tacticals() -> Array<VarDictionary> {
        Kind::TACTICALS
            .iter()
            .filter(|kind| ruleset::ranked().equipment(**kind))
            .map(|kind| {
                let mut d = VarDictionary::new();
                d.set("key", kind.key());
                d.set("name", kind.name());
                d
            })
            .collect()
    }

    /// Which build the server runs (a tag or short commit hash), or "" before
    /// it welcomes us.
    #[func]
    fn server_build(&self) -> GString {
        self.server_build.as_str().into()
    }

    /// In the lobby: asks to move to the other team. The roster shows the move once the server makes it.
    #[func]
    fn switch_team(&mut self) {
        self.send_reliable(&ClientMessage::SwitchTeam);
    }

    /// True once the server accepted us.
    #[func]
    fn is_joined(&self) -> bool {
        self.status == Status::Joined
    }

    /// Our player id on the server, or -1.
    #[func]
    fn player_id(&self) -> i32 {
        self.player_id.map_or(-1, i32::from)
    }

    /// Ids of the other players currently shown.
    #[func]
    fn remote_ids(&self) -> PackedInt32Array {
        self.remotes.iter().map(|r| i32::from(r.id)).collect()
    }

    #[func]
    fn remote_player(&self, id: i32) -> Option<Gd<RemotePlayer>> {
        self.remotes
            .iter()
            .find(|r| i32::from(r.id) == id)
            .map(|r| r.node.clone())
    }

    /// Connection and netcode figures for the debug overlay and tests.
    #[func]
    fn stats(&self) -> VarDictionary {
        let mut d = VarDictionary::new();
        let status = match self.status {
            Status::Connecting => "connecting",
            Status::Joined => "joined",
            Status::Rejected => "rejected (version mismatch)",
            Status::Disconnected => "disconnected",
        };
        d.set("status", status);
        let loss = self.server.as_ref().map_or(0.0, transport::packet_loss);
        d.set("ping_ms", self.ping_ms());
        d.set(
            "loss_percent",
            (loss * 100.0).max(f64::from(self.loss_percent)),
        );
        d.set("snapshots", self.stats.snapshots);
        d.set("decode_errors", self.stats.decode_errors);
        d.set("late_snapshots", self.stats.late_snapshots);
        d.set("kbps_in", self.stats.kbps_in);
        d.set("kbps_out", self.stats.kbps_out);
        d.set("bytes_in", self.stats.bytes_in as i64);
        d.set("bytes_out", self.stats.bytes_out as i64);
        d.set("server_position", self.stats.server_position);
        d.set("remote_players", self.remotes.len() as i32);
        d.set("hits_confirmed", self.stats.hits_confirmed);
        d.set("kills_confirmed", self.stats.kills_confirmed);
        d.set("times_hurt", self.stats.times_hurt);
        d.set("deaths", self.stats.deaths);
        d.set("rewound_received", self.stats.rewound_received);
        if let Some(clock) = &self.clock {
            let ms = |ticks: f64| ticks * 1000.0 / f64::from(TICK_RATE);
            d.set("interp_delay_ms", ms(clock.delay()));
            d.set("jitter_ms", ms(clock.jitter_ticks()));
            d.set("snapshot_gap_ms", ms(clock.gap_ticks()));
        }
        if let Some(player) = &self.player
            && let Some(prediction) = player.bind().prediction()
        {
            d.set("corrections", prediction.corrections);
            d.set("last_error_cm", prediction.last_error * 100.0);
            d.set("last_mismatch", prediction.last_mismatch);
            d.set("pending_inputs", prediction.pending() as i32);
        }
        d
    }
}

impl NetClient {
    fn handle_packet(&mut self, bytes: &[u8]) {
        let history = &self.history;
        let id = self.player_id.unwrap_or(0);
        let message = match ServerMessage::decode_with(bytes, |tick| {
            Some(Baseline {
                players: history.get(tick)?,
                own: history.own(tick, id),
            })
        }) {
            Ok(message) => message,
            // Overtaken on the way by so many newer snapshots that the one it
            // builds on is gone: what it says is out of date anyway.
            Err(DecodeError::UnknownBaseline(tick)) if self.newest.is_some_and(|n| tick < n) => {
                self.stats.late_snapshots += 1;
                return;
            }
            Err(error) => {
                self.stats.decode_errors += 1;
                godot_warn!("net client: bad packet: {error}");
                return;
            }
        };
        match message {
            ServerMessage::Welcome {
                player_id,
                snapshot_interval,
                mode,
                server_build,
                ..
            } => {
                if self.status != Status::Connecting {
                    return;
                }
                self.server_build = clean_text(&server_build, MAX_BUILD_BYTES);
                godot_print!(
                    "net client: joined as player {player_id} (server build {}, ours {})",
                    self.server_build,
                    crate::build_info::BUILD
                );
                self.status = Status::Joined;
                self.player_id = Some(player_id);
                self.mode = mode;
                crate::viewmodel::precache_weapon_scenes();
                if let Some(clock) = &mut self.clock {
                    clock.set_interval(u32::from(snapshot_interval));
                }
                if let Some(player) = &mut self.player {
                    let mut player = player.bind_mut();
                    // The death card counts down the mode's own delay.
                    player.respawn_delay = mode.respawn_seconds();
                    player.start_prediction();
                }
            }
            ServerMessage::Reject { server_version } => {
                godot_error!(
                    "net client: server speaks protocol {server_version}, this client {PROTOCOL_VERSION}"
                );
                self.status = Status::Rejected;
                if let Some(server) = &mut self.server {
                    server.peer_disconnect();
                }
            }
            ServerMessage::Snapshot(snapshot) => {
                if self.status == Status::Joined {
                    self.apply_snapshot(snapshot);
                }
            }
            ServerMessage::Events(events) => {
                if self.status == Status::Joined {
                    for event in events {
                        self.apply_event(event);
                    }
                }
            }
        }
    }

    fn apply_event(&mut self, event: GameEvent) {
        match event {
            GameEvent::Hit {
                shot,
                headshot,
                killed,
                ..
            } => {
                self.stats.hits_confirmed += 1;
                if killed {
                    self.stats.kills_confirmed += 1;
                }
                let Some(player) = &mut self.player else {
                    return;
                };
                // The body falls with our shot's push once the snapshot that
                // killed it is drawn: it carries where the shot landed.
                player.bind_mut().on_server_hit(shot, headshot, killed);
            }
            GameEvent::Hurt {
                attacker,
                from,
                damage,
                killed,
                attacker_health,
            } => {
                self.stats.times_hurt += 1;
                if killed {
                    self.stats.deaths += 1;
                    self.last_death = Some(LastDeath {
                        killer: attacker,
                        health: attacker_health,
                        distance: self.stats.server_position.distance_to(to_godot(from)),
                    });
                }
                // Recorded on our own body for killcams: the flinch, and the
                // fall's push.
                let recorder = &mut self.own_recorder;
                recorder.hits = recorder.hits.wrapping_add(1);
                let travel = self.stats.server_position - to_godot(from);
                recorder.hit_heading = protocol::heading_to_u8(travel.x, travel.z);
                recorder.hit_part = protocol::HitPart::new(
                    Some(shooter_sim::hitbox::CHEST_SHAPE as u8),
                    damage,
                    false,
                )
                .to_u8();
                if let Some(player) = &mut self.player {
                    player
                        .bind_mut()
                        .on_server_hurt(damage, to_godot(from), killed);
                }
            }
            GameEvent::Kill {
                killer,
                victim,
                weapon,
                headshot,
                cause,
            } => {
                if let Some(remote) = self.remotes.iter().find(|r| r.id == victim) {
                    remote.node.clone().bind_mut().on_reported_dead();
                }
                let name = match cause {
                    KillCause::Knife => GString::from(KNIFE_NAME),
                    KillCause::Equipment(kind) => GString::from(kind.name()),
                    KillCause::Charge => GString::from(CHARGE_NAME),
                    KillCause::Weapon => GString::from(&weapon.def().name),
                };
                self.signals().kill_reported().emit(
                    i32::from(killer),
                    i32::from(victim),
                    &name,
                    headshot,
                );
            }
            GameEvent::Score { awards, totals } => {
                if let Some(player) = &mut self.player {
                    player.bind_mut().on_server_score(&awards, totals);
                }
            }
            GameEvent::Rewound { poses, .. } => {
                self.stats.rewound_received += poses.len() as u32;
                for (_, pose) in poses {
                    self.add_ghost(pose);
                }
            }
            GameEvent::Joined {
                id,
                name,
                team,
                bot,
            } => {
                match self.roster.iter_mut().find(|e| e.id == id) {
                    Some(entry) => {
                        entry.name = name;
                        entry.team = team;
                        entry.bot = bot;
                    }
                    None => self.roster.push(RosterEntry {
                        id,
                        name,
                        team,
                        bot,
                        row: ScoreRow {
                            id,
                            ready: bot,
                            ..ScoreRow::default()
                        },
                    }),
                }
                // Our own team decides everyone's colours.
                if Some(id) == self.player_id {
                    for i in 0..self.remotes.len() {
                        self.dress_remote(i);
                    }
                } else if let Some(i) = self.remotes.iter().position(|r| r.id == id) {
                    self.dress_remote(i);
                }
                self.signals().roster_changed().emit();
            }
            GameEvent::Left { id } => {
                self.roster.retain(|e| e.id != id);
                self.signals().roster_changed().emit();
            }
            GameEvent::Match {
                phase,
                clock,
                scores,
                score_limit,
                period,
            } => {
                if matches!(phase, Phase::Lobby | Phase::Countdown) {
                    // Between matches there is no round, and no killcam.
                    self.set_round(None);
                    self.drop_killcam();
                    self.stop_killcam();
                }
                // A new match, the ready-up before one, or a second half.
                let between = matches!(phase, Phase::Lobby | Phase::Countdown);
                if (between && self.match_phase != Some(phase))
                    || (period != self.match_period && phase == Phase::Playing)
                {
                    self.start_afresh();
                }
                self.match_phase = Some(phase);
                self.match_clock = clock;
                self.team_scores = scores;
                self.score_limit = score_limit;
                self.match_period = period;
                self.hold_player();
                self.signals().match_changed().emit();
            }
            GameEvent::Scoreboard { rows } => {
                for row in rows {
                    if let Some(entry) = self.roster.iter_mut().find(|e| e.id == row.id) {
                        entry.row = row;
                    }
                }
                self.signals().scoreboard_changed().emit();
            }
            GameEvent::Spawned { yaw } => {
                if let Some(player) = &mut self.player {
                    player.bind_mut().set_look(yaw, 0.0);
                }
            }
            GameEvent::HardpointZones { zones } => {
                self.zones = zones;
                self.signals().hardpoint_changed().emit();
            }
            GameEvent::Hardpoint {
                active,
                live,
                holder,
                moves_at,
            } => {
                self.active_zone = active;
                self.zone_live = live;
                self.holder = holder;
                self.zone_moves_at = moves_at;
                self.signals().hardpoint_changed().emit();
            }
            GameEvent::DominationFlags { flags } => {
                self.dom_points = flags;
                self.signals().domination_changed().emit();
            }
            GameEvent::Domination(view) => {
                self.dom = Some(view);
                self.signals().domination_changed().emit();
            }
            GameEvent::Round {
                number,
                phase,
                ends_at,
                attackers,
            } => {
                if phase == RoundPhase::Freeze {
                    // A new round: whatever replay was left is over.
                    self.drop_killcam();
                    self.stop_killcam();
                    if self
                        .round
                        .is_none_or(|r| (r.number, r.phase) != (number, phase))
                    {
                        self.start_afresh();
                    }
                }
                self.set_round(Some(Round {
                    number,
                    phase,
                    ends_at,
                    attackers,
                }));
            }
            GameEvent::Chat { from, text, team } => {
                let name = self.name_of(i32::from(from));
                self.signals().chat_received().emit(
                    i32::from(from),
                    &name,
                    &GString::from(text.as_str()),
                    team,
                );
            }
            GameEvent::Blast {
                owner,
                shot,
                kind,
                at,
            } => {
                if let Some(player) = &mut self.player {
                    player.bind_mut().on_server_blast(owner, shot, kind, at);
                }
            }
            GameEvent::Killcam(killcam) => {
                let covered = self.tape.covers(&killcam);
                godot_print!(
                    "net client: {:?} killcam of player {} by player {}{}",
                    killcam.kind,
                    killcam.victim,
                    killcam.killer,
                    if covered {
                        ""
                    } else {
                        " (too old for the tape, not played)"
                    }
                );
                if covered {
                    let now = Time::singleton().get_ticks_usec() as f64 / 1e6;
                    self.drop_killcam();
                    self.killcam = Some((killcam, now));
                }
            }
            GameEvent::ChargeSites { sites } => {
                self.charge_sites = sites;
                self.signals().charge_changed().emit();
            }
            GameEvent::Scavenger(event) => {
                let taken_by = match event {
                    ScavengerEvent::Dropped { id, at, dropped_by } => {
                        self.scavenger_packs.retain(|(p, _, _)| *p != id);
                        self.scavenger_packs.push((id, at, dropped_by));
                        -1
                    }
                    ScavengerEvent::Taken { id, by } => {
                        self.scavenger_packs.retain(|(p, _, _)| *p != id);
                        i32::from(by)
                    }
                    ScavengerEvent::Gone { id } => {
                        self.scavenger_packs.retain(|(p, _, _)| *p != id);
                        -1
                    }
                };
                self.signals().scavenger_changed().emit(taken_by);
            }
            GameEvent::Said { by, line } => {
                self.signals()
                    .voice_said()
                    .emit(i32::from(by), &GString::from(line.key()));
            }
            GameEvent::Charge(view) => {
                let was_planted = self
                    .charge
                    .is_some_and(|c| matches!(c.status, ChargeStatus::Planted { .. }));
                if let ChargeStatus::Detonated { at, .. } = view.status
                    && was_planted
                {
                    self.charge_blast(to_godot(at));
                }
                self.charge = Some(view);
                self.signals().charge_changed().emit();
            }
        }
    }

    /// The charge went off at `at`: its own big blast, a rattle by distance,
    /// and, close by, the controller's rumble and ringing ears.
    fn charge_blast(&mut self, at: Vector3) {
        let tree = self.base().get_tree();
        if let Some(mut effects) = crate::effects::CombatEffects::find(&tree) {
            effects.bind_mut().charge_explosion(at);
        }
        if let Some(player) = &mut self.player {
            player.bind_mut().feel_charge_blast(at);
        }
    }

    /// What holding interact would do where the local player stands: plant
    /// (carrying the charge, inside a site), defuse (a defender at the
    /// planted charge), or nothing. The same rule the server holds players
    /// still by (`Charge::spot`), from what it last told us.
    fn charge_spot(&self) -> Option<UseKind> {
        let view = self.charge?;
        let round = self.round?;
        let me = self.player_id?;
        let team = self.local_team()?;
        let player = self.player.as_ref()?;
        let state = match view.status {
            // Defenders are not told who carries it; they cannot plant anyway.
            ChargeStatus::Carried { by } => ChargeState::Carried {
                by: by.unwrap_or(u8::MAX),
            },
            ChargeStatus::Dropped { at } => ChargeState::Dropped { at },
            ChargeStatus::Planted { site, at } => ChargeState::Planted { site, at },
            ChargeStatus::Detonated { site, at } => ChargeState::Detonated { site, at },
            ChargeStatus::Defused { site, at } => ChargeState::Defused { site, at },
        };
        let charge = Charge {
            state,
            using: view.using.map(|u| ChargeUse {
                by: u.by,
                kind: u.kind,
                held: 0.0,
            }),
            position: shooter_sim::Vec3::ZERO,
        };
        let sites: Vec<Site> = self
            .charge_sites
            .iter()
            .map(|z| Site {
                center: z.center,
                half_extents: z.half_extents,
            })
            .collect();
        let rules = SndRules::default();
        let cx = ChargeContext {
            rules: &rules,
            sites: &sites,
            attackers: round.attackers,
            live: round.phase == RoundPhase::Live,
        };
        let player = player.bind();
        charge.spot(
            &cx,
            &ChargePlayer {
                id: me,
                team,
                alive: player.is_alive(),
                position: to_sim(player.base().get_global_position()),
                interact: true,
            },
        )
    }

    /// Holds the local player still when the server does: a match's countdown
    /// and results, and a round's freeze. The server lets go before the event
    /// that ends it arrives here, so the first inputs after it are never held
    /// back there.
    fn hold_player(&mut self) {
        let frozen = self.round.is_some_and(|r| r.phase == RoundPhase::Freeze)
            || matches!(
                self.match_phase,
                Some(Phase::Countdown | Phase::Ended { .. })
            );
        if let Some(player) = &mut self.player {
            player.bind_mut().set_movement_locked(frozen);
        }
    }

    /// Keeps the round.
    fn set_round(&mut self, round: Option<Round>) {
        let changed = self.round.map(|r| (r.number, r.phase)) != round.map(|r| (r.number, r.phase));
        self.round = round;
        self.hold_player();
        if changed {
            self.signals().round_changed().emit();
        }
    }

    /// A match, a half, or a round starts with nothing of the last on the
    /// map, as in Call of Duty, whose rounds restart the map.
    fn start_afresh(&mut self) {
        self.clean_map();
        // The snapshot with everyone back at their spawns may be the next.
        self.clean_again = self.newest.map(|newest| newest + CLEAN_AGAIN_TICKS);
    }

    /// Takes everything a fight left off the map at once: marks, blood,
    /// scorches, brass, magazines, bodies, dropped guns, smoke, and any effect
    /// still playing. Nothing is built or thrown away but the marks, so it
    /// fits in a frame.
    fn clean_map(&mut self) {
        if !self.base().is_inside_tree() {
            return;
        }
        let _profile = crate::profile::scope("clean map");
        let tree = self.base().get_tree();
        if let Some(player) = &mut self.player {
            player.bind_mut().clear_own_body();
        }
        CorpseYard::of(&tree).bind_mut().clear();
        MagazineDrops::clear(&tree);
        if let Some(mut effects) = CombatEffects::find(&tree) {
            effects.bind_mut().clear();
        }
    }

    /// Seconds from the newest snapshot to `tick`, or 0.
    fn seconds_until(&self, tick: Option<Tick>) -> f64 {
        match (tick, self.newest) {
            (Some(end), Some(now)) => f64::from(end.saturating_sub(now)) / f64::from(TICK_RATE),
            _ => 0.0,
        }
    }

    /// Where a flag carrier's feet are drawn: our own player, or a remote
    /// player as interpolated.
    fn carrier_feet(&self, id: u8) -> Option<Vector3> {
        if Some(id) == self.player_id {
            return self.player.as_ref().map(|p| p.get_global_position());
        }
        self.remotes
            .iter()
            .find(|r| r.id == id)
            .map(|r| r.node.bind().feet())
    }

    fn entry(&self, id: i32) -> Option<&RosterEntry> {
        self.roster.iter().find(|e| i32::from(e.id) == id)
    }

    fn local_team(&self) -> Option<Team> {
        let me = self.player_id?;
        self.roster.iter().find(|e| e.id == me).map(|e| e.team)
    }

    /// The side we play, for `match_info`: attack or defend in a round, the
    /// home flag (the first for the side team 0 starts on, the last for the
    /// other) in Domination.
    fn side_name(&self) -> &str {
        let (Some(team), Some(Phase::Playing)) = (self.local_team(), self.match_phase) else {
            return "";
        };
        if let Some(round) = self.round {
            return if team == round.attackers {
                "attack"
            } else {
                "defend"
            };
        }
        let first = (team == 0) == (self.match_period == Period::Regulation);
        let home = if first {
            self.dom_points.first()
        } else {
            self.dom_points.last()
        };
        home.map_or("", |flag| flag.name.as_str())
    }

    /// Names a remote player and colours them by whether they are on our team.
    fn dress_remote(&mut self, index: usize) {
        let id = self.remotes[index].id;
        let Some(entry) = self.roster.iter().find(|e| e.id == id) else {
            return;
        };
        let friendly = self.local_team() == Some(entry.team);
        let name = entry.name.clone();
        let mut node = self.remotes[index].node.clone();
        let mut remote = node.bind_mut();
        remote.set_display_name(&name);
        remote.set_friendly(friendly);
    }

    fn send_reliable(&mut self, message: &ClientMessage) {
        if self.status != Status::Joined && self.status != Status::Connecting {
            return;
        }
        if let Some(server) = &mut self.server {
            transport::send_reliable(server, &message.encode());
        }
    }

    /// Asks the server for rewound hitboxes while the F4 overlay is on.
    fn send_debug_request(&mut self) {
        let wanted = hitbox_rig::debug_draw();
        if wanted == self.debug_requested {
            return;
        }
        let Some(server) = &mut self.server else {
            return;
        };
        let message = ClientMessage::Debug {
            rewound_hitboxes: wanted,
        };
        transport::send_reliable(server, &message.encode());
        self.debug_requested = wanted;
    }

    /// Draws one player's hitboxes as the server rewound them for a shot.
    fn add_ghost(&mut self, pose: HitboxPose) {
        if !hitbox_rig::debug_draw() {
            return;
        }
        while self.ghosts.len() >= MAX_GHOSTS {
            if let Some((ghost, _)) = self.ghosts.pop_front() {
                ghost.upcast::<Node>().queue_free();
            }
        }
        let mut ghost = HitboxRig::new_alloc();
        ghost.set_name("ServerHitboxes");
        ghost
            .bind_mut()
            .make_ghost(Color::from_rgba(1.0, 1.0, 1.0, 0.18));
        let Some(mut parent) = self.base().get_parent() else {
            ghost.free();
            return;
        };
        parent.add_child(&ghost);
        ghost.bind_mut().set_pose(Some(pose));
        self.ghosts.push_back((ghost, GHOST_SECONDS));
    }

    fn age_ghosts(&mut self, delta: f32) {
        for (_, left) in &mut self.ghosts {
            *left -= delta;
        }
        while self.ghosts.front().is_some_and(|(_, left)| *left <= 0.0) {
            if let Some((ghost, _)) = self.ghosts.pop_front() {
                ghost.upcast::<Node>().queue_free();
            }
        }
    }

    fn apply_snapshot(&mut self, snapshot: Snapshot) {
        self.stats.snapshots += 1;
        let tick = snapshot.tick;
        let owns = snapshot
            .own
            .as_ref()
            .map(|own| (self.player_id.unwrap_or(0), own.predicted));
        self.history
            .insert_with_own(tick, snapshot.players.clone(), owns.into_iter().collect());
        let newest = self.newest.is_none_or(|n| tick > n);
        if newest {
            self.record_tape(&snapshot);
        }
        if newest {
            self.newest = Some(tick);
            self.blips = snapshot.blips.clone();
            self.blips_at = Time::singleton().get_ticks_usec() as f64 / 1e6;
            if let Some(clock) = &mut self.clock {
                clock.on_snapshot(tick);
            }
        }

        for view in &snapshot.players {
            let index = match self.remotes.iter().position(|r| r.id == view.id) {
                Some(index) => index,
                // An old, reordered snapshot may still list a player who has left.
                None if !newest => continue,
                None => {
                    let Some(node) = self.spawn_remote(view.id) else {
                        continue;
                    };
                    self.remotes.push(Remote {
                        id: view.id,
                        node,
                        buffer: InterpolationBuffer::default(),
                    });
                    self.dress_remote(self.remotes.len() - 1);
                    self.remotes.len() - 1
                }
            };
            self.remotes[index]
                .buffer
                .push(tick, RemoteSample::at(tick, view));
            if newest {
                let listener = self
                    .player
                    .as_ref()
                    .map_or(Perks::NONE, |p| p.bind().perks());
                let mut node = self.remotes[index].node.clone();
                node.bind_mut().set_hearing(view.quiet, listener);
                node.bind_mut().set_unmarked(view.unmarked);
            }
        }
        if !newest {
            return;
        }
        // Players missing from the newest snapshot have left.
        self.remotes.retain_mut(|remote| {
            let present = snapshot.players.iter().any(|v| v.id == remote.id);
            if !present {
                remote.node.clone().upcast::<Node>().queue_free();
            }
            present
        });

        if newest && let (Some(id), Some(player)) = (self.player_id, &mut self.player) {
            let mut player = player.bind_mut();
            player.on_server_grenades(id, &snapshot.grenades);
            player.on_server_smokes(&snapshot.smokes);
        }
        if let Some(own) = snapshot.own {
            self.stats.server_position = to_godot(own.predicted.position);
            if let Some(player) = &mut self.player {
                let result = player.bind_mut().apply_server_state(&own);
                if let Reconciled::Corrected { previous, current } = result {
                    let error = previous.distance(current.position);
                    if error > 0.05 {
                        godot_print!(
                            "net client: corrected prediction by {:.1} cm",
                            error * 100.0
                        );
                    }
                }
            }
        }
    }

    /// Records the snapshot on the killcam tape, with ourselves in it as
    /// everyone else sees us. Called before the snapshot reconciles our
    /// prediction, while the input it acknowledges is still remembered.
    fn record_tape(&mut self, snapshot: &Snapshot) {
        let mut views = snapshot.players.clone();
        if let (Some(id), Some(own)) = (self.player_id, &snapshot.own) {
            let angles = self
                .player
                .as_ref()
                .and_then(|p| p.bind().prediction().and_then(|p| p.input(own.last_input)))
                .map_or(self.own_angles, |input| (input.yaw, input.pitch));
            self.own_angles = angles;
            let view =
                self.own_recorder
                    .view(id, snapshot.tick, &own.predicted, angles.0, angles.1);
            views.push(view);
        }
        self.tape.record(snapshot.tick, views);
        self.tape
            .record_grenades(snapshot.tick, &snapshot.grenades, &snapshot.smokes);
    }

    /// Finds the enemy under the crosshair, as Black Ops 2 shows them: the
    /// nearest living enemy body the view's centre line meets within reach,
    /// with no wall or smoke in front, and not Cold-Blooded. Their name shows over
    /// them in red, and the crosshair turns red (`aiming_at_enemy`).
    fn update_aimed(&mut self) {
        const REACH: f32 = 120.0;
        let camera = self
            .player
            .as_ref()
            .filter(|p| p.bind().is_alive())
            .and_then(|p| p.get_viewport())
            .and_then(|v| v.get_camera_3d());
        let mut aimed = None;
        if let Some(camera) = camera
            && !self.in_killcam()
        {
            let eye = camera.get_global_position();
            let dir = -camera.get_global_basis().col_c();
            let (from, to) = (to_sim(eye), to_sim(eye + dir * REACH));
            let nearest = self
                .remotes
                .iter()
                .filter_map(|r| {
                    let node = r.node.bind();
                    if node.is_friendly() || !node.is_alive() || node.is_unmarked() {
                        return None;
                    }
                    let t = ray_meets_body(from, to - from, to_sim(node.feet()), 1.85, 0.45)?;
                    (t <= 1.0).then_some((r.id, t * REACH))
                })
                .min_by(|a, b| a.1.total_cmp(&b.1));
            if let Some((id, distance)) = nearest
                && let Some(mut space) = camera
                    .get_world_3d()
                    .and_then(|w| w.get_direct_space_state())
            {
                let query = PhysicsRayQueryParameters3D::create_ex(eye, eye + dir * distance)
                    .collision_mask(crate::target::WORLD_LAYER)
                    .done();
                let blocked = query.is_some_and(|q| !space.intersect_ray(&q).is_empty());
                let smoked = self
                    .player
                    .as_ref()
                    .is_some_and(|p| p.bind().smoke_between(eye, eye + dir * distance));
                if !blocked && !smoked {
                    aimed = Some(id);
                }
            }
        }
        if aimed == self.aimed {
            return;
        }
        self.aimed = aimed;
        for remote in &mut self.remotes {
            let marked = Some(remote.id) == aimed;
            remote.node.bind_mut().set_marked(marked);
        }
    }

    /// Starts, plays, and ends the killcam of a round's or match's last kill:
    /// it starts after a short lead, cannot be skipped, and holds its last
    /// frame (Call of Duty's `_killcam.gsc`).
    fn update_killcam(&mut self, dt: f32) {
        let now = Time::singleton().get_ticks_usec() as f64 / 1e6;
        if self.playing.is_none()
            && let Some((pending, arrived)) = self.killcam
        {
            if now >= arrived + f64::from(killcam::FINAL_LEAD) {
                self.killcam = None;
                self.start_killcam(&pending);
            } else if let Some(mut cast) = self.take_cast() {
                cast.prepare(
                    &pending,
                    &self.tape,
                    dt,
                    |parent| self.killcam_copy(parent),
                    |id, copy| self.dress_copy(id, copy),
                );
                self.killcam_cast = Some(cast);
            }
        } else if self.playing.is_none()
            && self.nobody_moves()
            && let Some(mut cast) = self.take_cast()
        {
            cast.stock(dt, |parent| self.killcam_copy(parent));
            self.killcam_cast = Some(cast);
        }
        let Some(playing) = &mut self.playing else {
            return;
        };
        let mut cues = Vec::new();
        let view = playing.update(&self.tape, dt, &mut cues);
        let done = playing.held() >= killcam::FINAL_HOLD;
        self.show_view(view, true, cues);
        // Players who joined while it plays stay hidden under it.
        for remote in &mut self.remotes {
            if remote.node.is_visible() {
                remote.node.set_visible(false);
                remote.node.bind_mut().set_muted(true);
            }
        }
        if view.is_none() || done {
            self.stop_killcam();
        }
    }

    /// Draws `view`, another player's eyes and weapon, instead of ours, with
    /// what their weapon did this frame.
    fn show_view(&mut self, view: Option<KillcamView>, replay: bool, cues: Vec<WeaponCue>) {
        let Some(player) = &mut self.player else {
            return;
        };
        let mut player = player.bind_mut();
        player.set_killcam(view, replay);
        for cue in cues {
            match cue {
                WeaponCue::Fired(weapon) => player.killcam_fired(weapon),
                WeaponCue::Melee => player.killcam_melee(),
            }
        }
    }

    /// Draws the watched teammate's view from the sample they were drawn at
    /// this frame, or ends it once they are gone.
    fn update_spectating(&mut self, sample: Option<RemoteSample>, dt: f32) {
        let Some((_, driver)) = &mut self.spectating else {
            return;
        };
        let Some(sample) = sample.filter(|s| s.alive) else {
            self.stop_spectating();
            return;
        };
        let mut cues = Vec::new();
        let frame = driver.frame(&sample, dt, &mut cues);
        let (camera, zoom) = eye(&sample);
        let view = KillcamView {
            camera,
            zoom,
            frame,
        };
        self.show_view(Some(view), false, cues);
    }

    /// Back to our own view from a teammate's.
    fn stop_spectating(&mut self) {
        let Some((id, _)) = self.spectating.take() else {
            return;
        };
        if let Some(remote) = self.remotes.iter_mut().find(|r| r.id == id) {
            remote.node.bind_mut().set_first_person(false);
        }
        self.show_view(None, false, Vec::new());
    }

    fn start_killcam(&mut self, killcam: &Killcam) {
        self.stop_spectating();
        let Some(cast) = self.take_cast() else {
            return;
        };
        let playing = Playing::start(
            killcam,
            &self.tape,
            cast,
            |parent| self.killcam_copy(parent),
            |id, copy| self.dress_copy(id, copy),
        );
        for remote in &mut self.remotes {
            remote.node.set_visible(false);
            remote.node.bind_mut().set_muted(true);
        }
        self.playing = Some(playing);
        self.playing_kind = Some(killcam.kind);
        let info = self.killcam_info();
        self.signals().killcam_started().emit(&info);
    }

    /// The players killcams are drawn with, or an empty cast.
    fn take_cast(&mut self) -> Option<Cast> {
        self.killcam_cast.take().filter(Cast::is_valid).or_else(|| {
            let mut parent = self.base().get_parent()?;
            Some(Cast::new(&mut parent))
        })
    }

    /// The countdown to a match, or a round's freeze: a longer frame costs
    /// nobody anything.
    fn nobody_moves(&self) -> bool {
        self.match_phase == Some(Phase::Countdown)
            || self.round.is_some_and(|r| r.phase == RoundPhase::Freeze)
    }

    /// Forgets the killcam waiting to start.
    fn drop_killcam(&mut self) {
        self.killcam = None;
        if let Some(cast) = &mut self.killcam_cast
            && cast.is_valid()
        {
            cast.strike();
        }
    }

    fn stop_killcam(&mut self) {
        let Some(playing) = self.playing.take() else {
            return;
        };
        self.killcam_cast = Some(playing.stop());
        self.playing_kind = None;
        if let Some(player) = &mut self.player {
            player.bind_mut().set_killcam(None, true);
        }
        for remote in &mut self.remotes {
            remote.node.set_visible(true);
            remote.node.bind_mut().set_muted(false);
        }
        self.signals().killcam_ended().emit();
    }

    /// A new player for the killcams' cast, under `parent`.
    fn killcam_copy(&self, parent: &mut Gd<Node>) -> Option<Gd<RemotePlayer>> {
        let scene = self.remote_player_scene.as_ref()?;
        let node = scene.instantiate()?.try_cast::<RemotePlayer>().ok()?;
        parent.add_child(&node);
        Some(node)
    }

    /// Names a killcam's copy of player `id` (ourselves included) and gives it
    /// the colours we see them in.
    fn dress_copy(&self, id: u8, copy: &mut Gd<RemotePlayer>) {
        copy.set_name(&format!("KillcamPlayer{id}"));
        let entry = self.roster.iter().find(|e| e.id == id);
        let friendly =
            Some(id) == self.player_id || entry.is_some_and(|e| Some(e.team) == self.local_team());
        let mut copy = copy.bind_mut();
        copy.set_display_name(entry.map_or("", |e| e.name.as_str()));
        copy.set_friendly(friendly);
    }

    fn spawn_remote(&mut self, id: u8) -> Option<Gd<RemotePlayer>> {
        let scene = self.remote_player_scene.as_ref()?;
        let mut node = scene.instantiate()?.try_cast::<RemotePlayer>().ok()?;
        node.set_name(&format!("Remote{id}"));
        let label = if id >= 200 {
            format!("Bot {}", id - 199)
        } else {
            format!("Player {}", id + 1)
        };
        // Remote players live beside the local player, in world space.
        let mut parent = self.base().get_parent()?;
        parent.add_child(&node);
        node.bind_mut().set_display_name(&label);
        Some(node)
    }

    fn send_inputs(&mut self, now: f64) {
        let Some(player) = &self.player else { return };
        let Some((first_seq, inputs)) = player.bind().prediction().map(|p| p.unacked()) else {
            return;
        };
        if inputs.is_empty() {
            return;
        }
        let bytes = ClientMessage::Input(InputPacket {
            ack_snapshot: self.newest,
            first_seq,
            inputs,
        })
        .encode();
        self.count_out(bytes.len());
        match (&mut self.outgoing, &mut self.server) {
            (Some(link), _) => link.send(now, bytes),
            (None, Some(server)) => transport::send_unreliable(server, &bytes),
            (None, None) => {}
        }
    }

    /// The tactical asked for.
    fn tactical_kind(&self) -> Kind {
        Kind::by_key(&self.tactical.to_string())
            .filter(|kind| !kind.lethal())
            .unwrap_or(Kind::Smoke)
    }

    /// The class to spawn with: the one set, or one built from `primary`
    /// and `tactical` (the M1911, a frag, and one tactical).
    fn current_class(&self) -> Class {
        if let Some(class) = self.class {
            return class;
        }
        let mut class = Class::default();
        if let Some(gun) = gun_of(&self.primary.to_string()) {
            class.primary = Some(gun);
            class.secondary = Some(Gun::plain(WeaponId::expect("m1911")));
            class.lethals = 1;
            class.tacticals = 1;
        }
        class.tactical = self.tactical_kind();
        if class.validate().is_ok() {
            class
        } else {
            Class::default()
        }
    }

    fn on_disconnected(&mut self) {
        if self.status != Status::Rejected {
            godot_warn!("net client: disconnected from the server");
            self.status = Status::Disconnected;
        }
        if let Some(player) = &mut self.player {
            player.bind_mut().stop_prediction();
        }
        for remote in self.remotes.drain(..) {
            remote.node.upcast::<Node>().queue_free();
        }
        for (ghost, _) in self.ghosts.drain(..) {
            ghost.upcast::<Node>().queue_free();
        }
        self.stop_killcam();
        self.roster.clear();
        self.tape.clear();
        self.killcam = None;
        if let Some(cast) = self.killcam_cast.take() {
            cast.dismiss();
        }
        self.match_phase = None;
        self.clean_again = None;
        self.match_period = Period::Regulation;
        self.match_clock = MatchClock::None;
        self.zones.clear();
        self.holder = Holder::Neutral;
        self.zone_moves_at = None;
        self.dom_points.clear();
        self.dom = None;
        self.set_round(None);
        self.charge_sites.clear();
        self.charge = None;
        if let Some(player) = &mut self.player {
            player.bind_mut().set_charge_spot(false);
        }
        self.signals().roster_changed().emit();
        self.signals().match_changed().emit();
        self.signals().hardpoint_changed().emit();
        self.signals().domination_changed().emit();
        self.signals().charge_changed().emit();
    }

    fn count_in(&mut self, bytes: usize) {
        self.stats.bytes_in += bytes as u64;
        self.stats.window_in += bytes as u64;
    }

    fn count_out(&mut self, bytes: usize) {
        self.stats.bytes_out += bytes as u64;
        self.stats.window_out += bytes as u64;
    }

    /// Round trip to the server in milliseconds, with the simulated part
    /// ENet does not see.
    fn ping_ms(&self) -> f64 {
        let simulated = 2.0 * f64::from(self.latency_ms + self.jitter_ms / 2.0);
        self.server.as_ref().map_or(0.0, transport::round_trip_ms) + simulated
    }

    fn update_bandwidth(&mut self, now: f64) {
        let elapsed = now - self.stats.window_start;
        if elapsed >= 1.0 {
            self.stats.kbps_in = self.stats.window_in as f64 * 8.0 / 1000.0 / elapsed;
            self.stats.kbps_out = self.stats.window_out as f64 * 8.0 / 1000.0 / elapsed;
            self.stats.window_in = 0;
            self.stats.window_out = 0;
            self.stats.window_start = now;
        }
    }
}

/// A weapon key as a class's primary: the plain weapon, or an attachment
/// variant split into its weapon and attachment. `None` for a weapon a class
/// cannot carry as its primary.
fn gun_of(key: &str) -> Option<Gun> {
    let id = WeaponId::by_key(key)?;
    let def = id.def();
    let base = WeaponId::by_key(if def.fitted.is_empty() {
        &def.key
    } else {
        &def.base_key
    })?;
    class::is_class_weapon(base, Slot::Primary).then_some(Gun {
        base,
        attachments: def.fitted,
    })
}

/// Where along `from + along * t` (t from 0) a ray first enters an upright
/// body: a cylinder of `radius` from `feet` up `height`. None if it misses.
fn ray_meets_body(
    from: shooter_sim::Vec3,
    along: shooter_sim::Vec3,
    feet: shooter_sim::Vec3,
    height: f32,
    radius: f32,
) -> Option<f32> {
    let (dx, dz) = (along.x, along.z);
    let (fx, fz) = (from.x - feet.x, from.z - feet.z);
    let a = dx * dx + dz * dz;
    if a <= f32::EPSILON {
        return None;
    }
    let b = fx * dx + fz * dz;
    let c = fx * fx + fz * fz - radius * radius;
    let disc = b * b - a * c;
    if disc < 0.0 {
        return None;
    }
    let root = disc.sqrt();
    let (t0, t1) = ((-b - root) / a, (-b + root) / a);
    // Inside the circle across [t0, t1]; the body spans feet.y..+height.
    let (lo, hi) = (feet.y - from.y, feet.y + height - from.y);
    let (y0, y1) = if along.y.abs() <= f32::EPSILON {
        if (lo..=hi).contains(&0.0) {
            (f32::NEG_INFINITY, f32::INFINITY)
        } else {
            return None;
        }
    } else {
        let (p, q) = (lo / along.y, hi / along.y);
        (p.min(q), p.max(q))
    };
    let enter = t0.max(y0).max(0.0);
    let leave = t1.min(y1);
    (enter <= leave).then_some(enter)
}

#[cfg(test)]
mod aim_tests {
    use super::ray_meets_body;
    use shooter_sim::Vec3;

    #[test]
    fn a_ray_meets_a_body_it_crosses_and_misses_one_beside_or_over_it() {
        let feet = Vec3::new(0.0, 0.0, -50.0);
        let from = Vec3::new(0.0, 1.6, 0.0);
        let t = ray_meets_body(from, Vec3::new(0.0, 0.0, -100.0), feet, 1.85, 0.45).unwrap();
        assert!((t * 100.0 - 49.55).abs() < 1e-3);
        assert!(ray_meets_body(from, Vec3::new(1.0, 0.0, -100.0), feet, 1.85, 0.45).is_none());
        assert!(ray_meets_body(from, Vec3::new(0.0, 1.0, -100.0), feet, 1.85, 0.45).is_none());
        assert!(ray_meets_body(from, Vec3::new(0.0, 0.0, 100.0), feet, 1.85, 0.45).is_none());
    }
}
