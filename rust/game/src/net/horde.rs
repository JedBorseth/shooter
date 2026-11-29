//! The dedicated server's Zombies horde: the rounds, every zombie's body and
//! mind, the map's boarded windows, and what clients are sent of them.
//!
//! Rules are in `shooter_sim::zombies` (rounds, gaits, the two-hit rule,
//! points) and `shooter_sim::zombies::chase` (one zombie's mind). This module
//! gives each zombie a capsule body that `move_and_slide`s through the map,
//! picks spawn points, tears boards off windows, and applies the damage the
//! server's shots, knives, and grenades decide. `NetServer` owns one while
//! it runs Zombies, and hands it the players each tick.
//!
//! The map marks its zombie spawns as `Node3D` children of `Spawns`, with
//! optional metadata: `zone` (spawn only once that zone is open), `via` (a
//! point to walk to first, such as the window's far side), and `barrier`
//! (the path to the window's barrier, `scripts/zombies_barrier.gd`, which
//! the zombie tears down first).
//!
//! Doors are `Doors`' children with a `zone` and a `price`
//! (`scripts/zombies_door.gd`): opening one (the server decides when a
//! player buys it) adds its zone's spawn points, and its position becomes a
//! gate stuck zombies head for. A door between two closed zones names both,
//! comma-separated ("production,hall"), and opens both, as a Black Ops door
//! activates the zones on either side. Hound spots (`HoundSpawns`) take an
//! optional `zone` metadata too, so a strike never lands behind a closed
//! door. Kills drop power-ups (`zombies::PowerUp`)
//! that any standing player picks up for the whole team.
//!
//! The Big Cat ([`shooter_sim::big_cat`]) comes partway into a round as
//! Black Ops' Panzer Soldat does: first in round 8, 10 to 15 s in, struck
//! down by lightning at a hound spot in an open zone. It has a body of its
//! own beside the zombies', goes out in the same snapshots (flagged with
//! [`BigCatView`]) so lag compensation rewinds it with them, and is not
//! one of the round's zombies: the round keeps spawning while it lives, a
//! Nuke and the traps leave it be (the Panzer's and Brutus's
//! `ignore_nuke`), and it can outlive the round.
//!
//! Zombie bodies collide with the map, each other, players, and window
//! boards; player bodies do not collide with zombies, so a player's
//! prediction never runs into a zombie drawn where the server no longer has
//! it.
//!
//! When the map loads, the horde bakes its navigation mesh
//! (`net/zombie_nav.rs`) and links its pieces: each window one way from
//! outside to in, open once bare, and each door both ways, open once
//! bought. Zombies and hounds walk it (`shooter_sim::nav`), and an outside
//! zombie walks to one of its window's three attack spots to tear the boards.
//! A map that bakes no mesh keeps the straight chase.

use std::time::Instant;

use godot::classes::{
    CapsuleShape3D, CharacterBody3D, CollisionShape3D, Node3D, PhysicsRayQueryParameters3D,
};
use godot::prelude::*;
use shooter_sim::big_cat::{self, Fight, Outcome, Surroundings};
use shooter_sim::nav::links::thin_axis;
use shooter_sim::nav::{
    Budget, DoorSite, Gates, Layout, LinkIds, NavMesh, Pathing, Searcher, Walker, WindowSite,
    follow,
};
use shooter_sim::net::Tick;
use shooter_sim::net::horde::HordeHistory;
use shooter_sim::net::lag::Target;
use shooter_sim::net::protocol::{
    self, BigCatCue, BigCatView, MAX_ZOMBIES, ZOMBIE_SEND_TICKS, ZombieView, ZombiesEvent,
    ZombiesPhase,
};
use shooter_sim::rng;
use shooter_sim::zombies::alt_ammo::{self, AltAmmo, Burn, Cooldowns};
use shooter_sim::zombies::chase::{self, ChaseEvent, Chaser, Prey, Spots, Window, World};
use shooter_sim::zombies::hounds;
use shooter_sim::zombies::powerups::{self, DropContext, DropCycle};
use shooter_sim::zombies::traps::{self, TrapState};
use shooter_sim::zombies::{self, Phase, PowerUp, RoundEvent, Rounds, ZombieRules};
use shooter_sim::{TICK_DT, Vec3};

use super::machines::Machines;
use super::zombie_nav::{self, ZombieNavDebug};
use crate::convert::{to_godot, to_sim};
use crate::target::WORLD_LAYER;
use crate::zombie::BARRIER_LAYER;

/// Collision layer 10 ("zombies"): the server's zombie bodies.
pub const ZOMBIE_LAYER: u32 = 1 << 9;
const PLAYER_LAYER: u32 = crate::body::PLAYER_LAYER;
/// Seconds before round 1, after the match starts.
const FIRST_BREAK: f32 = 4.0;
/// Spawn points closer than this to a player (metres) are skipped while any
/// other is free.
const SPAWN_MIN_DISTANCE: f32 = 8.0;
/// Seconds a dead zombie stays in snapshots, so every client sees it fall.
const DEAD_LINGER: f32 = 0.6;
const GRAVITY: f32 = 20.0;
const CAPSULE_RADIUS: f32 = 0.3;
const CAPSULE_HEIGHT: f32 = 1.75;
/// A hound's body: low and long enough to stand on its four feet.
const HOUND_CAPSULE_HEIGHT: f32 = 0.85;
/// Where a hound's bite comes from, above its feet.
const BITE_HEIGHT: f32 = 0.6;
/// Boards on a full window (`zombies_barrier.gd`'s `BOARDS`).
pub const WINDOW_BOARDS: u8 = 6;
/// Where a zombie's swing comes from, above its feet, for the damage
/// direction.
const STRIKE_HEIGHT: f32 = 1.3;
/// The Big Cat's body for walking the map: narrower than the drawn cat
/// (3.4 m across its fur), so it fits through the doors zombies use, as
/// the Panzer's pathing does.
const BIG_CAT_RADIUS: f32 = 0.7;
const BIG_CAT_HEIGHT: f32 = 2.6;
/// Where its paws strike from, above its feet, for the damage direction.
const BIG_CAT_STRIKE_HEIGHT: f32 = 2.5;
/// The spine the body's blast reach is measured to: from the rump to the
/// face (metres forward of the feet), at its height and girth.
const BIG_CAT_SPINE: (f32, f32) = (-2.6, 3.5);
const BIG_CAT_SPINE_HEIGHT: f32 = 2.9;
const BIG_CAT_GIRTH: f32 = 1.0;
/// It is past a gate it walked to within this (it is bigger than a zombie).
const BIG_CAT_WAYPOINT_REACH: f32 = 2.5;

/// A player as the horde sees them this tick.
#[derive(Clone, Copy, Debug)]
pub struct HordePlayer {
    pub id: u8,
    pub feet: Vec3,
    /// Standing: alive and not downed. Zombies go only for standing players.
    pub standing: bool,
}

/// What the horde did this tick that the server must act on.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum HordeEvent {
    /// Round `round` began.
    RoundStarted(u32),
    /// A zombie's swing landed on player `player`, from `from`.
    Struck { player: u8, from: Vec3 },
    /// A hound's bite landed on player `player`, from `from`.
    Bitten { player: u8, from: Vec3 },
    /// A strike landed at `at`: a hound stands there shortly.
    HoundStrike { at: Vec3 },
    /// A burn from `shooter`'s Cinder killed a zombie.
    BurnedToDeath { shooter: u8 },
    /// Player `player` walked into a live trap.
    Shocked { player: u8 },
    /// Trap `trap` changed phase.
    TrapChanged { trap: usize },
    /// A window's boards changed (torn off or put back).
    Boards { window: u8, boards: u8 },
    /// A kill dropped a power-up.
    PowerUpDropped { id: u8, kind: PowerUp, at: Vec3 },
    /// Player `by` picked up power-up `id` (a Nuke has already killed
    /// everything, `nuked` zombies).
    PowerUpTaken {
        id: u8,
        kind: PowerUp,
        by: u8,
        nuked: u32,
    },
    /// Power-up `id` ran out on the ground.
    PowerUpExpired { id: u8 },
    /// Insta-Kill or Double Points started or ran out.
    TimersChanged,
    /// The Carpenter put the last board back: every player is paid.
    CarpenterDone,
    /// A Fire Sale started or ended: the mystery crate's spots changed.
    CrateChanged,
    /// The Big Cat's lightning strikes at `at`: it lands there shortly.
    BigCatArrival { at: Vec3 },
    /// The Big Cat's swipe or pounce landed on player `player`: `share` of
    /// full health ([`big_cat::player_damage`]), thrown at `knockback`, from
    /// `from`.
    BigCatMauled {
        player: u8,
        share: f32,
        knockback: Vec3,
        from: Vec3,
    },
    /// The Big Cat's yowl caught player `player`.
    BigCatSlowed { player: u8 },
    /// Another moment of The Big Cat's that clients mark.
    BigCatCue { cue: BigCatCue, at: Vec3 },
}

/// What a hit did to a zombie.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct ZombieHurt {
    pub killed: bool,
    pub position: Vec3,
    /// What the hit did to The Big Cat, when it struck it.
    pub big_cat: Option<big_cat::Wound>,
}

/// The Big Cat in play: its body and its fight.
struct BigCatBody {
    id: u8,
    body: Gd<CharacterBody3D>,
    fight: Fight,
    /// Walks the map's navigation mesh with its own speed, radius, and
    /// border clearance (`follow::BIG_CAT`).
    walker: Walker,
    /// Fallback straight chase (gates when stuck) on a map with no mesh.
    chaser: Chaser,
    fall_speed: f32,
    /// Its body moved last tick, for the walk.
    moving: bool,
    hits: u8,
    hit_heading: u8,
    hit_part: u8,
}

impl BigCatBody {
    fn feet(&self) -> Vec3 {
        to_sim(self.body.get_global_position())
    }
}

/// A hound spot and the zone it stands in.
struct HoundSpot {
    position: Vec3,
    zone: String,
}

#[derive(Clone)]
struct SpawnPoint {
    position: Vec3,
    zone: String,
    via: Option<Vec3>,
    window: Option<usize>,
}

struct MapDoor {
    node: Gd<Node3D>,
    /// Every zone it opens.
    zones: Vec<String>,
    price: u32,
    /// Where the zone meets the rest of the map.
    gate: Vec3,
    open: bool,
}

struct PowerUpDrop {
    id: u8,
    kind: PowerUp,
    at: Vec3,
    left: f32,
}

struct MapWindow {
    node: Gd<Node3D>,
    position: Vec3,
    boards: u8,
    /// Its barrier, the side its zombies come from, and its far side.
    site: WindowSite,
}

/// The horde's navigation mesh, its links, which are open, and the
/// wider/taller boss mesh for The Big Cat.
struct HordeNav {
    mesh: NavMesh,
    boss_mesh: Option<NavMesh>,
    gates: Gates,
    links: LinkIds,
    searcher: Searcher,
}

/// Server ticks between redraws of `--zombie-nav-debug`'s drawing.
const DEBUG_DRAW_TICKS: u32 = 6;
/// Ticks the horde's cost is averaged over.
const COST_WINDOW: usize = 600;

struct Zombie {
    id: u8,
    /// A hound, not a zombie.
    hound: bool,
    body: Gd<CharacterBody3D>,
    chaser: Chaser,
    health: f32,
    alive: bool,
    dead_for: f32,
    fall_speed: f32,
    swings: u8,
    hits: u8,
    hit_heading: u8,
    hit_part: u8,
}

impl Zombie {
    fn feet(&self) -> Vec3 {
        to_sim(self.body.get_global_position())
    }
}

pub struct Horde {
    rules: ZombieRules,
    rounds: Rounds,
    parent: Gd<Node3D>,
    spawns: Vec<SpawnPoint>,
    windows: Vec<MapWindow>,
    zombies: Vec<Zombie>,
    next_id: u8,
    /// Zones whose spawn points are in use ("" is the starting area).
    open_zones: Vec<String>,
    /// Gates between open zones, for zombies that walk into walls.
    gates: Vec<Vec3>,
    /// What clients were sent, for lag compensation.
    history: HordeHistory,
    last_send: Option<Tick>,
    events: Vec<RoundEvent>,
    /// When kills drop power-ups, and which (Black Ops' cycle).
    drop_cycle: DropCycle,
    /// Points every player has earned this game, together.
    earned: u32,
    /// Games played, to vary the drop cycle.
    games: u32,
    /// The Carpenter at work: where it was picked up, and seconds to the
    /// next board.
    carpenter: Option<(Vec3, f32)>,
    /// Where hounds can be struck down (`HoundSpawns`), the last one used,
    /// and the strikes whose hound has yet to stand there (where, seconds
    /// left, its health).
    hound_spawns: Vec<HoundSpot>,
    last_hound_spawn: Option<usize>,
    strikes: Vec<(Vec3, f32, f32)>,
    hound_rules: ZombieRules,
    /// Seconds into the game, for alternate ammo's cooldowns.
    clock: f32,
    alt_cooldowns: Cooldowns,
    burns: Vec<Burn>,
    /// Zombies a live trap caught, and seconds until each dies.
    caught: Vec<(u8, f32)>,
    /// Players a live trap shocked, and seconds until it can again.
    shocked: Vec<(u8, f32)>,
    doors: Vec<MapDoor>,
    drops: Vec<PowerUpDrop>,
    next_drop_id: u8,
    insta_kill_left: f32,
    double_points_left: f32,
    fire_sale_left: f32,
    /// What happened since the server last asked.
    pending: Vec<HordeEvent>,
    /// The power switch and the drink machines.
    pub machines: Machines,
    /// The Big Cat in play, which rounds bring it, and one due this round
    /// (seconds until it comes).
    big_cat: Option<BigCatBody>,
    big_cat_schedule: big_cat::Schedule,
    big_cat_due: Option<(f32, big_cat::Arrival)>,
    /// The round each game opens on (1 but for tests and playtests).
    start_round: u32,
    /// The map's navigation mesh; `None` keeps the straight chase.
    nav: Option<HordeNav>,
    /// `--zombie-nav-debug`'s drawing, and ticks since it was redrawn.
    debug: Option<Gd<ZombieNavDebug>>,
    debug_ticks: u32,
    /// The last [`COST_WINDOW`] ticks' cost of [`Self::step`] (µs), and
    /// of the zombies', hounds', and the Big Cat's minds in it (choosing where to walk,
    /// paths included).
    costs: Vec<(u32, u32)>,
    thinking: std::time::Duration,
    /// Holds the rounds where they are: no spawns, no round end (tests).
    pub hold_rounds: bool,
}

impl Horde {
    /// A horde for `map` (already in the tree), whose bodies go under
    /// `parent`. `None` if the map marks no zombie spawns.
    pub fn new(map: &Gd<Node>, parent: Gd<Node3D>) -> Option<Self> {
        let (spawns, windows) = map_spawns(map);
        if spawns.is_empty() {
            godot_error!("server: Zombies needs zombie spawn points under the map's `Spawns`");
            return None;
        }
        godot_print!(
            "server: Zombies with {} zombie spawns and {} windows",
            spawns.len(),
            windows.len()
        );
        let doors = map_doors(map);
        let layout = Layout {
            windows: windows.iter().map(|w| w.site).collect(),
            doors: doors.iter().map(|d| door_site(&d.node)).collect(),
        };
        let nav = zombie_nav::bake_horde(map, &layout).map(|baked| HordeNav {
            mesh: baked.mesh,
            boss_mesh: baked.boss_mesh,
            gates: Gates::default(),
            links: baked.links,
            searcher: Searcher::new(),
        });
        let mut horde = Self {
            rules: ZombieRules::default(),
            rounds: Rounds::new(FIRST_BREAK),
            parent,
            spawns,
            windows,
            zombies: Vec::new(),
            next_id: 0,
            open_zones: vec![String::new()],
            gates: Vec::new(),
            history: HordeHistory::default(),
            last_send: None,
            events: Vec::new(),
            drop_cycle: DropCycle::new(0),
            earned: 0,
            games: 0,
            carpenter: None,
            hound_spawns: map_hound_spawns(map),
            last_hound_spawn: None,
            strikes: Vec::new(),
            hound_rules: hounds::rules(),
            clock: 0.0,
            alt_cooldowns: Cooldowns::default(),
            burns: Vec::new(),
            caught: Vec::new(),
            shocked: Vec::new(),
            doors,
            drops: Vec::new(),
            next_drop_id: 0,
            insta_kill_left: 0.0,
            double_points_left: 0.0,
            fire_sale_left: 0.0,
            pending: Vec::new(),
            machines: Machines::new(map),
            big_cat: None,
            big_cat_schedule: big_cat::Schedule::new(0),
            big_cat_due: None,
            start_round: 1,
            nav,
            debug: None,
            debug_ticks: 0,
            costs: Vec::new(),
            thinking: std::time::Duration::ZERO,
            hold_rounds: false,
        };
        horde.reset();
        Some(horde)
    }

    /// Draws the mesh, its links, and every walker's path in the world
    /// (`--zombie-nav-debug`). Returns whether there is a mesh to draw.
    pub fn show_nav(&mut self) -> bool {
        let Some(nav) = &self.nav else {
            return false;
        };
        let mut debug = ZombieNavDebug::new_alloc();
        debug.set_name("ZombieNavDebug");
        self.parent.add_child(&debug);
        debug.bind_mut().set_nav(&nav.mesh, &nav.gates);
        self.debug = Some(debug);
        true
    }

    /// Whether the map baked a navigation mesh.
    pub fn has_nav(&self) -> bool {
        self.nav.is_some()
    }

    /// The navigation mesh's polygons and links, and how many links are
    /// open (0s when there is none).
    pub fn nav_stats(&self) -> (usize, usize, usize) {
        self.nav.as_ref().map_or((0, 0, 0), |n| {
            let open = n
                .mesh
                .links
                .iter()
                .filter(|l| n.gates.passable(l.gate))
                .count();
            (n.mesh.polys.len(), n.mesh.links.len(), open)
        })
    }

    /// Whether window `index` and door `index` got their links.
    pub fn nav_links(&self) -> (Vec<bool>, Vec<bool>) {
        self.nav.as_ref().map_or_else(Default::default, |n| {
            (
                n.links.windows.iter().map(Option::is_some).collect(),
                n.links.doors.iter().map(Option::is_some).collect(),
            )
        })
    }

    /// The average and worst cost of a tick of the horde (µs) over the
    /// last [`COST_WINDOW`] ticks, all of it and the zombies' and hounds'
    /// minds alone (paths included): `[mean, worst, minds' mean, minds'
    /// worst]`.
    pub fn cost(&self) -> [f32; 4] {
        let n = self.costs.len().max(1) as f32;
        let mean =
            |f: fn(&(u32, u32)) -> u32| self.costs.iter().map(|c| f(c) as f32).sum::<f32>() / n;
        let worst = |f: fn(&(u32, u32)) -> u32| self.costs.iter().map(f).max().unwrap_or(0) as f32;
        [mean(|c| c.0), worst(|c| c.0), mean(|c| c.1), worst(|c| c.1)]
    }

    /// Opens or shuts each link to match the windows' boards and the
    /// doors; when any changes, every walker re-paths.
    fn sync_gates(&mut self) {
        let Some(nav) = &mut self.nav else {
            return;
        };
        let mut gates = Gates::default();
        for (i, w) in self.windows.iter().enumerate() {
            gates.set_window(i, w.boards == 0);
        }
        for (i, d) in self.doors.iter().enumerate() {
            gates.set_door(i, d.open);
        }
        if gates != nav.gates {
            nav.gates = gates;
            for zombie in &mut self.zombies {
                zombie.chaser.walker.follower.invalidate();
            }
            if let Some(cat) = &mut self.big_cat {
                cat.walker.follower.invalidate();
            }
        }
    }

    /// Redraws `--zombie-nav-debug`'s drawing every few ticks.
    fn draw_nav(&mut self) {
        let (Some(debug), Some(nav)) = (&mut self.debug, &self.nav) else {
            return;
        };
        self.debug_ticks += 1;
        if self.debug_ticks < DEBUG_DRAW_TICKS {
            return;
        }
        self.debug_ticks = 0;
        let mut paths: Vec<_> = self
            .zombies
            .iter()
            .filter(|z| z.alive)
            .map(|z| (z.feet(), z.chaser.path().to_vec()))
            .collect();
        if let Some(cat) = self.big_cat.as_ref().filter(|c| c.fight.brain.alive()) {
            paths.push((cat.feet(), cat.walker.follower.corners().to_vec()));
        }
        debug.bind_mut().update(&nav.gates, &paths);
    }

    /// A fresh game: no zombies, every window boarded, only the starting
    /// area open, and a short break before round 1.
    pub fn reset(&mut self) {
        for zombie in self.zombies.drain(..) {
            let mut body = zombie.body;
            body.queue_free();
        }
        if let Some(cat) = self.big_cat.take() {
            let mut body = cat.body;
            body.queue_free();
        }
        self.games = self.games.wrapping_add(1);
        self.big_cat_schedule = big_cat::Schedule::new(rng::hash(self.games, 0x4249_4743));
        self.big_cat_due = None;
        self.rounds = Rounds::new(FIRST_BREAK).with_hounds(rng::hash(self.games, 0x484f_554e));
        self.open_on(self.start_round);
        self.strikes.clear();
        self.last_hound_spawn = None;
        self.clock = 0.0;
        self.alt_cooldowns = Cooldowns::default();
        self.burns.clear();
        self.caught.clear();
        self.shocked.clear();
        self.open_zones = vec![String::new()];
        self.gates.clear();
        if let Some(nav) = &mut self.nav {
            nav.gates = Gates::default();
        }
        self.history.clear();
        self.drop_cycle = DropCycle::new(rng::hash(self.games, 0x504f_5745));
        self.earned = 0;
        self.carpenter = None;
        self.drops.clear();
        self.insta_kill_left = 0.0;
        self.double_points_left = 0.0;
        self.fire_sale_left = 0.0;
        self.pending.clear();
        self.machines.reset();
        for door in &mut self.doors {
            door.open = false;
            door.node
                .call("set_open", &[false.to_variant(), false.to_variant()]);
        }
        for window in &mut self.windows {
            window.boards = WINDOW_BOARDS;
            window
                .node
                .call("set_boards", &[i64::from(WINDOW_BOARDS).to_variant()]);
        }
    }

    /// Every game opens on round `round` (tests and playtests: 8 meets
    /// The Big Cat), after the usual break; this one too if it has not
    /// begun.
    pub fn set_start_round(&mut self, round: u32) {
        self.start_round = round.max(1);
        if self.rounds.phase == Phase::Break && self.rounds.round <= 1 {
            self.open_on(self.start_round);
        }
    }

    /// The coming break leads into round `round`; hound rounds skipped
    /// past come after it.
    fn open_on(&mut self, round: u32) {
        if round <= 1 {
            return;
        }
        let next = self.rounds.next_hound_round().unwrap_or(0);
        self.rounds.round = round;
        self.rounds
            .set_next_hound_round(if next < round { round + 1 } else { next });
    }

    /// Ends the game: everyone is down.
    pub fn end(&mut self) {
        self.rounds.end();
    }

    pub fn over(&self) -> bool {
        self.rounds.phase == Phase::Over
    }

    pub fn round(&self) -> u32 {
        self.rounds.round
    }

    pub fn fighting(&self) -> bool {
        self.rounds.phase == Phase::Fighting
    }

    /// Zombies alive now.
    pub fn alive(&self) -> usize {
        self.zombies.iter().filter(|z| z.alive).count()
    }

    pub fn window_count(&self) -> usize {
        self.windows.len()
    }

    pub fn window_boards(&self, index: usize) -> Option<u8> {
        self.windows.get(index).map(|w| w.boards)
    }

    /// The round as everyone is told it; `now` is the server tick.
    pub fn round_event(&self, now: Tick) -> ZombiesEvent {
        let phase = match self.rounds.phase {
            Phase::Break => ZombiesPhase::Break,
            Phase::Fighting => ZombiesPhase::Fighting,
            Phase::Over => ZombiesPhase::Over,
        };
        let starts_at = (self.rounds.phase == Phase::Break).then(|| {
            now + (self.rounds.break_left() * shooter_sim::TICK_RATE as f32).ceil() as Tick
        });
        ZombiesEvent::Round {
            round: self.rounds.round,
            phase,
            starts_at,
            remaining: self.rounds.remaining(),
            hounds: self.rounds.hound_round() && self.rounds.phase == Phase::Fighting,
        }
    }

    /// Every window's boards, for a player joining.
    pub fn window_events(&self) -> Vec<ZombiesEvent> {
        self.windows
            .iter()
            .enumerate()
            .map(|(i, w)| ZombiesEvent::Boards {
                window: i as u8,
                boards: w.boards,
            })
            .collect()
    }

    /// Ends the current break now (tests).
    pub fn skip_break(&mut self) {
        self.skip_break_to(self.rounds.round);
    }

    /// Ends the break now and starts round `round` (tests and benches).
    pub fn skip_break_to(&mut self, round: u32) {
        if self.rounds.phase == Phase::Break {
            let next_hounds = self.rounds.next_hound_round();
            let mut fresh = Rounds::new(0.0).with_hounds(rng::hash(self.games, 0x484f_554e));
            fresh.round = round.max(1);
            // Hound rounds skipped past come after the round skipped to.
            let next = next_hounds.unwrap_or(0);
            fresh.set_next_hound_round(if next < fresh.round {
                fresh.round + 1
            } else {
                next
            });
            self.rounds = fresh;
        }
    }

    /// Makes `round` the next hound round (tests and benches).
    pub fn set_next_hound_round(&mut self, round: u32) {
        self.rounds.set_next_hound_round(round);
    }

    /// Whether this round is a hound round.
    pub fn hound_round(&self) -> bool {
        self.rounds.hound_round()
    }

    /// Runs one tick: the round, spawns, and every zombie.
    pub fn step(&mut self, players: &[HordePlayer]) {
        let started = Instant::now();
        self.thinking = std::time::Duration::ZERO;
        self.step_inner(players);
        let micros = |d: std::time::Duration| d.as_micros().min(u128::from(u32::MAX)) as u32;
        if self.costs.len() >= COST_WINDOW {
            self.costs.remove(0);
        }
        self.costs
            .push((micros(started.elapsed()), micros(self.thinking)));
        self.draw_nav();
    }

    fn step_inner(&mut self, players: &[HordePlayer]) {
        let dt = TICK_DT;
        let mut out = std::mem::take(&mut self.pending);
        let mut events = std::mem::take(&mut self.events);
        events.clear();
        self.rounds.players = players.len().max(1) as u32;
        if !self.hold_rounds {
            self.rounds.step(&self.rules, dt, &mut events);
        }
        for event in &events {
            match *event {
                RoundEvent::RoundStarted { round, .. } => {
                    self.drop_cycle.round_started();
                    out.push(HordeEvent::RoundStarted(round));
                    // Not on a hound round: it waits for the next.
                    if !self.rounds.hound_round() {
                        let alive = self
                            .big_cat
                            .as_ref()
                            .is_some_and(|c| c.fight.health.alive());
                        if let Some(arrival) =
                            self.big_cat_schedule
                                .round_started(round, self.rounds.players, alive)
                        {
                            self.big_cat_due = Some((arrival.delay, arrival));
                        }
                    }
                }
                RoundEvent::RoundCleared { .. } => {}
                RoundEvent::Spawn {
                    index,
                    health,
                    gait,
                } => {
                    let round = self.rounds.round;
                    self.spawn(round, index, health, gait.speed(&self.rules), players);
                }
                RoundEvent::SpawnHound { index, health } => {
                    let at = self.hound_spot(index, players);
                    self.strikes.push((at, hounds::STRIKE_SECONDS, health));
                    out.push(HordeEvent::HoundStrike { at });
                }
            }
        }
        self.events = events;
        let mut landed = Vec::new();
        self.strikes.retain_mut(|(at, left, health)| {
            *left -= dt;
            let ready = *left <= 0.0;
            if ready {
                landed.push((*at, *health));
            }
            !ready
        });
        for (at, health) in landed {
            self.spawn_hound(at, health, players);
        }

        let prey: Vec<Prey> = players
            .iter()
            .filter(|p| p.standing)
            .map(|p| Prey {
                id: p.id,
                position: p.feet,
            })
            .collect();
        self.sync_gates();
        let pathed = self.nav.is_some();
        let mut windows: Vec<Window> = self
            .windows
            .iter()
            .map(|w| Window {
                position: w.position,
                boards: w.boards,
                spots: pathed.then(|| Spots {
                    spots: w.site.attack_spots(),
                    wait: w.site.wait_spot(),
                }),
            })
            .collect();
        let over = self.over();
        // What every walker shares this tick: where the bodies stand, the
        // zigzag points they head for, the spots they hold, and the
        // searches left.
        let living: Vec<&Zombie> = self.zombies.iter().filter(|z| z.alive).collect();
        let crowd: Vec<Vec3> = living.iter().map(|z| z.feet()).collect();
        let claimed: Vec<Vec3> = living
            .iter()
            .filter_map(|z| z.chaser.walker.follower.claim())
            .collect();
        let mut held: Vec<(usize, u8)> = living
            .iter()
            .filter_map(|z| z.chaser.window.zip(z.chaser.spot))
            .collect();
        drop(living);
        let mut budget = Budget::per_tick();
        let clock = self.clock;
        let mut pathing = self.nav.as_mut().map(|n| Pathing {
            mesh: &n.mesh,
            gates: &n.gates,
            claimed: &claimed,
            crowd: &crowd,
            searcher: &mut n.searcher,
            budget: &mut budget,
            clock,
        });
        for zombie in &mut self.zombies {
            if !zombie.alive {
                zombie.dead_for += dt;
                continue;
            }
            let at = zombie.feet();
            if pathed {
                zombie.chaser.claim_spot(at, &windows, &mut held);
            }
            let world = World {
                prey: if over { &[] } else { &prey },
                gates: &self.gates,
                windows: &windows,
            };
            let rules = if zombie.hound {
                &self.hound_rules
            } else {
                &self.rules
            };
            let thought = Instant::now();
            let plan = zombie.chaser.plan(rules, at, &world, pathing.as_mut(), dt);
            self.thinking += thought.elapsed();
            match plan.event {
                Some(ChaseEvent::Swung) => zombie.swings = zombie.swings.wrapping_add(1),
                Some(ChaseEvent::Struck(player)) if zombie.hound => out.push(HordeEvent::Bitten {
                    player,
                    from: at + Vec3::Y * BITE_HEIGHT,
                }),
                Some(ChaseEvent::Struck(player)) => out.push(HordeEvent::Struck {
                    player,
                    from: at + Vec3::Y * STRIKE_HEIGHT,
                }),
                Some(ChaseEvent::Tore(index)) => {
                    zombie.swings = zombie.swings.wrapping_add(1);
                    if let Some(window) = windows.get_mut(index)
                        && window.boards > 0
                    {
                        window.boards -= 1;
                        out.push(HordeEvent::Boards {
                            window: index as u8,
                            boards: window.boards,
                        });
                    }
                }
                None => {}
            }
            let goal = plan
                .target
                .and_then(|(id, _)| prey.iter().find(|p| p.id == id))
                .map(|p| p.position);
            let body = &mut zombie.body;
            let start = body.get_global_transform();
            let grounded = body.is_on_floor();
            if grounded {
                zombie.fall_speed = 0.0;
            } else {
                zombie.fall_speed += GRAVITY * dt;
            }
            let velocity = to_godot(plan.velocity) + Vector3::DOWN * zombie.fall_speed;
            body.set_velocity(velocity);
            body.move_and_slide();
            if grounded {
                crate::body::step_up(body, start, velocity);
            }
            let moved = to_sim(body.get_velocity());
            zombie
                .chaser
                .moved(zombie.feet(), plan.velocity, moved, goal, &self.gates, dt);
        }
        if self.rounds.phase == Phase::Fighting
            && let Some((left, arrival)) = &mut self.big_cat_due
        {
            *left -= dt;
            if *left <= 0.0 {
                let arrival = *arrival;
                self.big_cat_due = None;
                self.spawn_big_cat(arrival, players, &mut out);
            }
        }
        // The boss's mind and path count with the horde's.
        let thought = Instant::now();
        self.step_big_cat(
            if over { &[] } else { &prey },
            &mut windows,
            &claimed,
            &crowd,
            &mut budget,
            clock,
            &mut out,
            dt,
        );
        self.thinking += thought.elapsed();
        for (index, window) in windows.iter().enumerate() {
            if self.windows[index].boards != window.boards {
                self.set_boards(index, window.boards);
            }
        }
        self.zombies.retain_mut(|zombie| {
            let keep = zombie.alive || zombie.dead_for < DEAD_LINGER;
            if !keep {
                zombie.body.queue_free();
            }
            keep
        });
        self.pending = out;
        if !over {
            self.update_power_ups(players, dt);
            self.step_carpenter(dt);
            self.step_burns(dt);
            self.step_traps(players, dt);
        }
        self.clock += dt;
    }

    /// Runs the traps: their timers, the zombies in a live one (each dies
    /// within 1.25 s, paying nobody), and the standing players who walk in.
    fn step_traps(&mut self, players: &[HordePlayer], dt: f32) {
        for (index, trap) in self.machines.traps.iter_mut().enumerate() {
            if trap.state.step(dt) {
                trap.show(trap.state.left());
                self.pending.push(HordeEvent::TrapChanged { trap: index });
            }
        }
        let live: Vec<usize> = (0..self.machines.traps.len())
            .filter(|i| self.machines.traps[*i].state.active())
            .collect();
        if !live.is_empty() {
            let clock_ms = (self.clock * 1000.0) as u32;
            for zombie in self.zombies.iter().filter(|z| z.alive) {
                let feet = zombie.feet();
                let mid = feet + Vec3::Y * 0.8;
                let inside = live.iter().any(|i| self.machines.traps[*i].covers(mid));
                if inside && !self.caught.iter().any(|(id, _)| *id == zombie.id) {
                    let delay =
                        traps::zombie_death_delay(rng::hash(u32::from(zombie.id), clock_ms));
                    self.caught.push((zombie.id, delay));
                }
            }
            for player in players.iter().filter(|p| p.standing) {
                let mid = player.feet + Vec3::Y * 0.9;
                if self.shocked.iter().any(|(id, _)| *id == player.id) {
                    continue;
                }
                if live.iter().any(|i| self.machines.traps[*i].covers(mid)) {
                    self.shocked.push((player.id, traps::SHOCK_SECONDS));
                    self.pending.push(HordeEvent::Shocked { player: player.id });
                }
            }
        }
        self.shocked.retain_mut(|(_, left)| {
            *left -= dt;
            *left > 0.0
        });
        let mut dying = Vec::new();
        self.caught.retain_mut(|(id, left)| {
            *left -= dt;
            if *left <= 0.0 {
                dying.push(*id);
                return false;
            }
            true
        });
        for id in dying {
            if let Some(health) = self.health(id) {
                self.hurt_ex(id, health + 1.0, Vec3::Y, None, false, false);
            }
        }
    }

    /// Player `id` with `points` and the power `powered` switches trap
    /// `trap` on: the price, if they may.
    pub fn buy_trap(&mut self, trap: usize, id: u8, points: u32, powered: bool) -> Option<u32> {
        let trap_ = self.machines.traps.get_mut(trap)?;
        trap_.state.can_buy(points, powered).ok()?;
        trap_.state = TrapState::Active {
            by: id,
            left: traps::ACTIVE_SECONDS,
        };
        trap_.show(Some(traps::ACTIVE_SECONDS));
        Some(traps::PRICE)
    }

    /// Whether a hit by `shooter` with alternate ammo `kind`, rolling `roll`
    /// (0..1), sets it off (its chance and cooldowns).
    pub fn try_alt_ammo(&mut self, shooter: u8, kind: AltAmmo, roll: f32) -> bool {
        self.alt_cooldowns.try_fire(shooter, kind, self.clock, roll)
    }

    /// Sets `zombies` on fire from `shooter`'s Cinder.
    pub fn ignite(&mut self, zombies: &[u8], shooter: u8) {
        for &id in zombies {
            let Some(health) = self.health(id) else {
                continue;
            };
            self.burns.retain(|b| b.zombie != id);
            self.burns.push(Burn::new(id, shooter, health));
        }
    }

    /// Burns the zombies on fire.
    fn step_burns(&mut self, dt: f32) {
        let mut due = Vec::new();
        self.burns.retain_mut(|burn| {
            if let Some(damage) = burn.step(dt) {
                due.push((burn.zombie, burn.shooter, damage));
            }
            burn.left > 0
        });
        for (zombie, shooter, damage) in due {
            if let Some(hurt) = self.hurt(zombie, damage, Vec3::Y, None, false)
                && hurt.killed
            {
                self.pending.push(HordeEvent::BurnedToDeath { shooter });
                self.burns.retain(|b| b.zombie != zombie);
            }
        }
    }

    /// The Arc's path from zombie `start`, which stood at `at` (struck
    /// though it may have just died), through the living.
    pub fn arc_path(&self, start: u8, at: Vec3) -> Vec<u8> {
        let mut zombies = self.living();
        if !zombies.iter().any(|(id, _)| *id == start) {
            zombies.push((start, at));
        }
        alt_ammo::arc_path(start, &zombies)
    }

    /// Living zombies Cinder sets on fire round `start`, at `at`.
    pub fn cinder_targets(&self, start: u8, at: Vec3) -> Vec<u8> {
        alt_ammo::cinder_targets(start, at, &self.living())
    }

    /// Players earned `points` (after Double Points): the drop cycle counts
    /// them towards the next power-up.
    pub fn earned(&mut self, points: u32) {
        self.earned = self.earned.saturating_add(points);
        self.drop_cycle.earned(self.earned);
    }

    /// The Carpenter puts a board back every so often, on the window
    /// nearest where it was picked up that still lacks one, until every
    /// window is whole.
    fn step_carpenter(&mut self, dt: f32) {
        let Some((from, mut wait)) = self.carpenter else {
            return;
        };
        wait -= dt;
        while wait <= 0.0 {
            let nearest = self
                .windows
                .iter()
                .enumerate()
                .filter(|(_, w)| w.boards < WINDOW_BOARDS)
                .min_by(|(_, a), (_, b)| {
                    a.position
                        .distance(from)
                        .total_cmp(&b.position.distance(from))
                })
                .map(|(i, w)| (i, w.boards));
            let Some((index, boards)) = nearest else {
                self.carpenter = None;
                self.pending.push(HordeEvent::CarpenterDone);
                return;
            };
            self.set_boards(index, boards + 1);
            self.pending.push(HordeEvent::Boards {
                window: index as u8,
                boards: boards + 1,
            });
            wait += powerups::CARPENTER_BOARD_SECONDS;
        }
        self.carpenter = Some((from, wait));
    }

    /// What decides which power-ups can drop now.
    fn drop_context(&self) -> DropContext {
        DropContext {
            bare_windows: self.windows.iter().filter(|w| w.boards == 0).count(),
            crate_moves: self.machines.mystery.as_ref().map_or(0, |c| c.moves()),
            fire_sale: self.fire_sale_left > 0.0,
        }
    }

    /// What happened since the last call, oldest first.
    pub fn take_events(&mut self) -> Vec<HordeEvent> {
        std::mem::take(&mut self.pending)
    }

    /// Ages the drops and the timed power-ups, and hands drops to the
    /// standing players who walk over them.
    fn update_power_ups(&mut self, players: &[HordePlayer], dt: f32) {
        let was = (self.insta_kill_left > 0.0, self.double_points_left > 0.0);
        self.insta_kill_left = (self.insta_kill_left - dt).max(0.0);
        self.double_points_left = (self.double_points_left - dt).max(0.0);
        if (self.insta_kill_left > 0.0, self.double_points_left > 0.0) != was {
            self.pending.push(HordeEvent::TimersChanged);
        }
        if self.fire_sale_left > 0.0 {
            self.fire_sale_left = (self.fire_sale_left - dt).max(0.0);
            if self.fire_sale_left <= 0.0 {
                self.set_fire_sale(false);
            }
        }
        let mut taken = Vec::new();
        self.drops.retain_mut(|drop| {
            drop.left -= dt;
            let by = players.iter().find(|p| {
                p.standing
                    && zombies::flat_distance(p.feet, drop.at) < zombies::PICKUP_RADIUS
                    && (p.feet.y - drop.at.y).abs() < 2.5
            });
            if let Some(by) = by {
                taken.push((drop.id, drop.kind, by.id, drop.at));
                return false;
            }
            if drop.left <= 0.0 {
                self.pending
                    .push(HordeEvent::PowerUpExpired { id: drop.id });
                return false;
            }
            true
        });
        for (id, kind, by, at) in taken {
            self.collect(id, kind, by, at);
        }
    }

    fn collect(&mut self, id: u8, kind: PowerUp, by: u8, at: Vec3) {
        let mut nuked = 0;
        match kind {
            PowerUp::MaxAmmo => {}
            // A second one while the first works restarts it from here.
            PowerUp::Carpenter => self.carpenter = Some((at, 0.0)),
            // A second one while one is on adds its time to it.
            PowerUp::FireSale => {
                self.fire_sale_left += powerups::FIRE_SALE_SECONDS;
                self.set_fire_sale(true);
            }
            PowerUp::InstaKill => {
                self.insta_kill_left = zombies::POWER_UP_SECONDS;
                self.pending.push(HordeEvent::TimersChanged);
            }
            PowerUp::DoublePoints => {
                self.double_points_left = zombies::POWER_UP_SECONDS;
                self.pending.push(HordeEvent::TimersChanged);
            }
            PowerUp::Nuke => {
                // Its kills pay nothing on their own and drop nothing.
                let ids: Vec<u8> = self
                    .zombies
                    .iter()
                    .filter(|z| z.alive)
                    .map(|z| z.id)
                    .collect();
                for zombie in ids {
                    if self.kill(zombie, Vec3::Y).is_some() {
                        nuked += 1;
                    }
                }
            }
        }
        self.pending.push(HordeEvent::PowerUpTaken {
            id,
            kind,
            by,
            nuked,
        });
    }

    /// Kills zombie `id` outright, paying nobody and dropping nothing
    /// (tests).
    pub fn remove(&mut self, id: u8) -> bool {
        if self.big_cat.as_ref().is_some_and(|c| c.id == id) {
            if let Some(mut cat) = self.big_cat.take() {
                cat.body.queue_free();
            }
            return true;
        }
        self.kill(id, Vec3::Y).is_some()
    }

    /// Kills zombie `id` outright, as a Nuke does: no drop.
    fn kill(&mut self, id: u8, direction: Vec3) -> Option<()> {
        let zombie = self.zombies.iter_mut().find(|z| z.id == id && z.alive)?;
        let damage = zombie.health + 1.0;
        self.hurt_ex(id, damage, direction, None, false, false);
        Some(())
    }

    /// Seconds of Insta-Kill and Double Points left.
    pub fn timers(&self) -> (f32, f32) {
        (self.insta_kill_left, self.double_points_left)
    }

    /// Seconds of Fire Sale left.
    pub fn fire_sale_left(&self) -> f32 {
        self.fire_sale_left
    }

    /// Starts or ends a Fire Sale on the mystery crate.
    fn set_fire_sale(&mut self, on: bool) {
        self.pending.push(HordeEvent::TimersChanged);
        if self
            .machines
            .mystery
            .as_mut()
            .is_some_and(|c| c.set_sale(on))
        {
            self.pending.push(HordeEvent::CrateChanged);
        }
    }

    /// Whether points are doubled now.
    pub fn double_points(&self) -> bool {
        self.double_points_left > 0.0
    }

    /// The timers as everyone is told them; `now` is the server tick.
    pub fn timers_event(&self, now: Tick) -> ZombiesEvent {
        let until = |left: f32| {
            (left > 0.0).then(|| now + (left * shooter_sim::TICK_RATE as f32).ceil() as Tick)
        };
        ZombiesEvent::PowerUpTimers {
            insta_kill_until: until(self.insta_kill_left),
            double_points_until: until(self.double_points_left),
            fire_sale_until: until(self.fire_sale_left),
        }
    }

    /// Every power-up lying on the ground, for a player joining.
    pub fn drop_events(&self) -> Vec<ZombiesEvent> {
        self.drops
            .iter()
            .map(|d| ZombiesEvent::PowerUpDropped {
                id: d.id,
                kind: d.kind,
                at: d.at,
                remaining_ticks: (d.left * shooter_sim::TICK_RATE as f32).ceil() as u16,
            })
            .collect()
    }

    /// Drops a power-up at `at` (tests).
    pub fn drop_power_up(&mut self, kind: PowerUp, at: Vec3) {
        let id = self.next_drop_id;
        self.next_drop_id = self.next_drop_id.wrapping_add(1);
        self.drops.push(PowerUpDrop {
            id,
            kind,
            at,
            left: zombies::POWER_UP_LIFETIME,
        });
        self.pending
            .push(HordeEvent::PowerUpDropped { id, kind, at });
    }

    /// Power-ups lying on the ground.
    pub fn drops_on_ground(&self) -> usize {
        self.drops.len()
    }

    /// The kinds of the power-ups lying on the ground, oldest first (tests).
    pub fn drop_kinds(&self) -> Vec<&'static str> {
        self.drops.iter().map(|d| d.kind.key()).collect()
    }

    /// The door whose collider is `node`, if it is one.
    pub fn door_of(&self, node: &Gd<Node>) -> Option<usize> {
        self.doors
            .iter()
            .position(|d| d.node.instance_id() == node.instance_id())
    }

    /// The window whose barrier is `node`, if it is one.
    pub fn window_of(&self, node: &Gd<Node>) -> Option<usize> {
        self.windows
            .iter()
            .position(|w| w.node.instance_id() == node.instance_id())
    }

    /// Door `index`'s node (tests).
    pub fn door_node(&self, index: usize) -> Option<Gd<Node>> {
        self.doors.get(index).map(|d| d.node.clone().upcast())
    }

    /// Window `index`'s barrier (tests).
    pub fn window_node(&self, index: usize) -> Option<Gd<Node>> {
        self.windows.get(index).map(|w| w.node.clone().upcast())
    }

    /// Door `index`'s price, if it is still closed.
    pub fn door_price(&self, index: usize) -> Option<u32> {
        self.doors.get(index).filter(|d| !d.open).map(|d| d.price)
    }

    pub fn door_count(&self) -> usize {
        self.doors.len()
    }

    pub fn door_open(&self, index: usize) -> bool {
        self.doors.get(index).is_some_and(|d| d.open)
    }

    /// Opens door `index`: its zone's spawns join the rotation and its gate
    /// guides stuck zombies.
    pub fn open_door(&mut self, index: usize) -> bool {
        let Some(door) = self.doors.get_mut(index).filter(|d| !d.open) else {
            return false;
        };
        door.open = true;
        door.node
            .call("set_open", &[true.to_variant(), false.to_variant()]);
        for zone in &door.zones {
            if !self.open_zones.contains(zone) {
                self.open_zones.push(zone.clone());
            }
        }
        self.gates.push(door.gate);
        true
    }

    /// Every door's state, for a player joining or a new game.
    pub fn door_events(&self) -> Vec<ZombiesEvent> {
        self.doors
            .iter()
            .enumerate()
            .map(|(i, d)| ZombiesEvent::Door {
                door: i as u8,
                open: d.open,
            })
            .collect()
    }

    /// Puts boards back on (or takes them off) window `index`.
    pub fn set_boards(&mut self, index: usize, boards: u8) {
        let Some(window) = self.windows.get_mut(index) else {
            return;
        };
        window.boards = boards.min(WINDOW_BOARDS);
        window
            .node
            .call("set_boards", &[i64::from(window.boards).to_variant()]);
    }

    /// The horde to send, if a send is due at `tick`. Records what was sent
    /// for lag compensation.
    pub fn views_for(&mut self, tick: Tick) -> Option<Vec<ZombieView>> {
        if self
            .last_send
            .is_some_and(|last| tick.saturating_sub(last) < ZOMBIE_SEND_TICKS)
        {
            return None;
        }
        self.last_send = Some(tick);
        let cat = self.big_cat.as_ref().map(|c| ZombieView {
            hits: c.hits,
            hit_heading: c.hit_heading,
            hit_part: c.hit_part,
            big_cat: Some(BigCatView {
                action: c.fight.action(c.moving) as u8,
                health: big_cat::health_to_u8(&c.fight.health),
                mask: big_cat::mask_to_u8(&c.fight.health),
            }),
            ..ZombieView::new(c.id, c.feet(), c.fight.yaw, c.fight.health.alive())
        });
        let views: Vec<ZombieView> = cat
            .into_iter()
            .chain(self.zombies.iter().map(|z| ZombieView {
                swings: z.swings,
                hits: z.hits,
                hit_heading: z.hit_heading,
                hit_part: z.hit_part,
                hound: z.hound,
                ..ZombieView::new(z.id, z.feet(), z.chaser.yaw, z.alive)
            }))
            .take(MAX_ZOMBIES)
            .collect();
        self.history.record(tick, views.clone());
        Some(views)
    }

    /// Every living zombie's hit zones as clients drew them at `tick` (a
    /// shot's view tick less the zombie lag).
    pub fn targets(&self, tick: f64) -> Vec<Target> {
        self.history
            .sample_all(tick)
            .into_iter()
            .filter(|s| {
                self.zombies.iter().any(|z| z.id == s.id && z.alive) || self.cat_hittable(s.id)
            })
            .filter_map(|s| {
                Some(Target {
                    id: s.id,
                    pose: s.hitbox_pose()?,
                })
            })
            .collect()
    }

    /// Living zombies' feet as clients drew them at `tick`, for knives.
    pub fn melee_candidates(&self, tick: f64) -> Vec<(u8, Vec3)> {
        self.history
            .sample_all(tick)
            .into_iter()
            .filter(|s| {
                s.alive
                    && (self.zombies.iter().any(|z| z.id == s.id && z.alive)
                        || self.cat_hittable(s.id))
            })
            .map(|s| (s.id, s.position))
            .collect()
    }

    /// Living zombies within `radius` of `center`, with their feet now.
    pub fn near(&self, center: Vec3, radius: f32) -> Vec<(u8, Vec3)> {
        let mut near: Vec<(u8, Vec3)> = self
            .zombies
            .iter()
            .filter(|z| z.alive)
            .map(|z| (z.id, z.feet()))
            .filter(|(_, feet)| (*feet + Vec3::Y).distance(center) <= radius)
            .collect();
        if let Some(cat) = self.big_cat.as_ref().filter(|c| c.fight.targetable())
            && self.big_cat_distance(center).is_some_and(|d| d <= radius)
        {
            near.push((cat.id, cat.feet()));
        }
        near
    }

    /// How far `from` is from The Big Cat's body (its spine, less its
    /// girth), for blasts, if it is in play.
    pub fn big_cat_distance(&self, from: Vec3) -> Option<f32> {
        let cat = self.big_cat.as_ref()?;
        let feet = cat.feet();
        let forward = big_cat::forward_from_yaw(cat.fight.yaw);
        let up = Vec3::Y * BIG_CAT_SPINE_HEIGHT;
        let a = feet + up + forward * BIG_CAT_SPINE.0;
        let b = feet + up + forward * BIG_CAT_SPINE.1;
        let ab = b - a;
        let t = ((from - a).dot(ab) / ab.length_squared()).clamp(0.0, 1.0);
        Some(((a + ab * t).distance(from) - BIG_CAT_GIRTH).max(0.0))
    }

    /// Whether `id` is The Big Cat and shots can hit it now.
    fn cat_hittable(&self, id: u8) -> bool {
        self.big_cat
            .as_ref()
            .is_some_and(|c| c.id == id && c.fight.targetable())
    }

    /// Whether zombie `id` is The Big Cat.
    pub fn is_big_cat(&self, id: u8) -> bool {
        self.big_cat.as_ref().is_some_and(|c| c.id == id)
    }

    /// The Big Cat comes now, at full health for this game's next
    /// appearance (tests and benches; it lands once the round is on).
    pub fn force_big_cat(&mut self) {
        let nth = self.big_cat_schedule.appearances();
        self.big_cat_due = Some((
            0.0,
            big_cat::Arrival {
                delay: 0.0,
                health: big_cat::max_health(nth, self.rounds.players),
                nth: nth + 1,
            },
        ));
    }

    /// The round of The Big Cat's next scheduled appearance.
    pub fn big_cat_next_round(&self) -> u32 {
        self.big_cat_schedule.next_round()
    }

    /// Seconds until The Big Cat due this round comes, if one is.
    pub fn big_cat_due_in(&self) -> Option<f32> {
        self.big_cat_due.map(|(left, _)| left)
    }

    /// The Big Cat in play, for tests and the debug overlay: its id, feet,
    /// facing, health, full health, whether its mask is on, its action,
    /// whether shots can hit it, and its appearance.
    pub fn big_cat_state(&self) -> Option<BigCatState> {
        let cat = self.big_cat.as_ref()?;
        Some(BigCatState {
            id: cat.id,
            feet: cat.feet(),
            yaw: cat.fight.yaw,
            health: cat.fight.health.health,
            max: cat.fight.health.max,
            masked: cat.fight.health.masked(),
            action: cat.fight.action(cat.moving),
            targetable: cat.fight.targetable(),
            nth: cat.fight.nth,
            target: cat.fight.target,
        })
    }

    /// Spawns The Big Cat at `at` now (tests and benches), returning its id.
    pub fn spawn_big_cat_at(&mut self, at: Vec3, players: &[HordePlayer]) -> Option<u8> {
        let arrival = big_cat::Arrival {
            delay: 0.0,
            health: big_cat::max_health(0, players.len().max(1) as u32),
            nth: 1,
        };
        let mut out = Vec::new();
        self.spawn_big_cat_ex(arrival, at, players, &mut out);
        self.pending.extend(out);
        self.big_cat.as_ref().map(|c| c.id)
    }

    /// The corners still ahead on The Big Cat's path (tests).
    pub fn big_cat_path(&self) -> Vec<Vec3> {
        self.big_cat.as_ref().map_or_else(Vec::new, |c| {
            c.walker.follower.corners().iter().map(|c| c.at).collect()
        })
    }

    /// Lightning strikes at a hound spot in an open zone 10 to 25 m from a
    /// standing player (the hound's rule), and The Big Cat lands there.
    fn spawn_big_cat(
        &mut self,
        arrival: big_cat::Arrival,
        players: &[HordePlayer],
        out: &mut Vec<HordeEvent>,
    ) {
        let at = self.hound_spot(1000 + arrival.nth, players);
        self.spawn_big_cat_ex(arrival, at, players, out);
    }

    fn spawn_big_cat_ex(
        &mut self,
        arrival: big_cat::Arrival,
        at: Vec3,
        players: &[HordePlayer],
        out: &mut Vec<HordeEvent>,
    ) {
        if self.big_cat.is_some() {
            return;
        }
        let Some(id) = self.free_id() else {
            return;
        };
        let face = players
            .iter()
            .filter(|p| p.standing)
            .map(|p| p.feet)
            .min_by(|a, b| a.distance(at).total_cmp(&b.distance(at)))
            .map_or(0.0, |target| chase::yaw_of(target - at));
        let mut body = build_body_sized(id, BIG_CAT_RADIUS, BIG_CAT_HEIGHT);
        body.set_name(&format!("BigCat{id}"));
        // Nothing to bump into until it has landed.
        body.set_collision_layer(0);
        body.set_collision_mask(WORLD_LAYER);
        self.parent.add_child(&body);
        body.set_global_position(to_godot(at));
        godot_print!(
            "server: The Big Cat (appearance {}, {} health) strikes at {at}",
            arrival.nth,
            arrival.health
        );
        let seed = rng::hash(u32::from(id), arrival.nth);
        self.big_cat = Some(BigCatBody {
            id,
            body,
            fight: Fight::new(arrival, face),
            walker: Walker::new(seed, follow::BIG_CAT, big_cat::WALK_SPEED, BIG_CAT_RADIUS),
            chaser: Chaser::new(big_cat::WALK_SPEED, face),
            fall_speed: 0.0,
            moving: false,
            hits: 0,
            hit_heading: 0,
            hit_part: 0,
        });
        out.push(HordeEvent::BigCatArrival { at });
    }

    /// Runs The Big Cat one tick: its fight, its body, and what its
    /// attacks did (boards go into `windows`).
    #[allow(clippy::too_many_arguments)]
    fn step_big_cat(
        &mut self,
        prey: &[Prey],
        windows: &mut [Window],
        claimed: &[Vec3],
        crowd: &[Vec3],
        budget: &mut Budget,
        clock: f32,
        out: &mut Vec<HordeEvent>,
        dt: f32,
    ) {
        let Some(cat) = &mut self.big_cat else {
            return;
        };
        let at = cat.feet();
        let was_landed = cat.fight.brain.landed();
        let space = self
            .parent
            .get_world_3d()
            .and_then(|w| w.get_direct_space_state());
        let line_of_sight = |a: Vec3, b: Vec3| {
            let Some(mut space) = space.clone() else {
                return true;
            };
            let Some(mut query) = PhysicsRayQueryParameters3D::create(to_godot(a), to_godot(b))
            else {
                return true;
            };
            query.set_collision_mask(WORLD_LAYER);
            space.intersect_ray(&query).is_empty()
        };
        if cat
            .chaser
            .waypoint
            .is_some_and(|w| zombies::flat_distance(at, w) < BIG_CAT_WAYPOINT_REACH)
        {
            cat.chaser.waypoint = None;
        }
        let pathed = self.nav.is_some();
        let has_boss_mesh = self.nav.as_ref().is_some_and(|n| n.boss_mesh.is_some());
        let mut pathing = self.nav.as_mut().map(|n| Pathing {
            mesh: n.boss_mesh.as_ref().unwrap_or(&n.mesh),
            gates: &n.gates,
            claimed,
            crowd,
            searcher: &mut n.searcher,
            budget,
            clock,
        });
        cat.walker.speed = cat.fight.brain.speed();
        // When walking its own wider/taller boss mesh, clearance is already
        // baked into the mesh; on a shared mesh, apply extra border clearance.
        cat.walker.rules.clearance = if has_boss_mesh {
            0.0
        } else {
            follow::BIG_CAT.clearance
        };
        let fallback_waypoint = cat.chaser.waypoint;
        let step = cat.fight.step(
            at,
            &Surroundings {
                prey,
                windows: &*windows,
            },
            |target| match pathing.as_mut() {
                Some(nav) => {
                    nav.steer(&mut cat.walker.follower, &cat.walker.rules, at, target)
                        .toward
                }
                None => fallback_waypoint.unwrap_or(target),
            },
            line_of_sight,
            dt,
        );
        for outcome in &step.outcomes {
            match *outcome {
                Outcome::Mauled {
                    player,
                    share,
                    knockback,
                    ..
                } => out.push(HordeEvent::BigCatMauled {
                    player,
                    share,
                    knockback,
                    from: at + Vec3::Y * BIG_CAT_STRIKE_HEIGHT,
                }),
                Outcome::Slowed { player } => out.push(HordeEvent::BigCatSlowed { player }),
                Outcome::Smashed { window } => {
                    if let Some(w) = windows.get_mut(window)
                        && w.boards > 0
                    {
                        w.boards = 0;
                        out.push(HordeEvent::Boards {
                            window: window as u8,
                            boards: 0,
                        });
                    }
                }
                Outcome::Cue(big_cat::Event::PounceLanded) => {
                    cat.walker.follower.invalidate();
                    out.push(HordeEvent::BigCatCue {
                        cue: BigCatCue::PounceLanded,
                        at: step.leap.unwrap_or(at),
                    });
                }
                Outcome::Cue(_) => {}
            }
        }
        if !was_landed && cat.fight.brain.landed() {
            cat.body.set_collision_layer(ZOMBIE_LAYER);
            cat.body
                .set_collision_mask(WORLD_LAYER | PLAYER_LAYER | BARRIER_LAYER);
        }
        let body = &mut cat.body;
        if let Some(leap) = step.leap {
            body.set_global_position(to_godot(leap));
            cat.fall_speed = 0.0;
            cat.moving = true;
        } else {
            let start = body.get_global_transform();
            let grounded = body.is_on_floor();
            if grounded {
                cat.fall_speed = 0.0;
            } else {
                cat.fall_speed += GRAVITY * dt;
            }
            let velocity = to_godot(step.velocity) + Vector3::DOWN * cat.fall_speed;
            body.set_velocity(velocity);
            body.move_and_slide();
            if grounded {
                crate::body::step_up_radius(body, start, velocity, BIG_CAT_RADIUS);
            }
            let moved = to_sim(body.get_velocity());
            cat.moving = Vec3::new(moved.x, 0.0, moved.z).length() > chase::WALKING_SPEED;
            let goal = cat
                .fight
                .target
                .and_then(|id| prey.iter().find(|p| p.id == id))
                .map(|p| p.position);
            let feet = cat.feet();
            if pathed {
                cat.walker.moved(step.velocity, moved, dt);
            } else {
                cat.chaser
                    .moved(feet, step.velocity, moved, goal, &self.gates, dt);
            }
        }
        if cat.fight.gone() {
            let mut body = cat.body.clone();
            body.queue_free();
            self.big_cat = None;
        }
    }

    /// Applies a hit to The Big Cat: its fur and mask decide the damage,
    /// tearing the mask and shedding fur are cues, and the kill drops a
    /// Max Ammo where it falls.
    fn hurt_big_cat(
        &mut self,
        damage: f32,
        direction: Vec3,
        part: Option<u8>,
        source: big_cat::Source,
    ) -> Option<ZombieHurt> {
        let insta_kill = self.insta_kill_left > 0.0;
        let cat = self.big_cat.as_mut()?;
        if !cat.fight.targetable() {
            return None;
        }
        let feet = cat.feet();
        let zone = part
            .and_then(|p| {
                shooter_sim::hitbox::big_cat_hitboxes(feet, cat.fight.yaw)
                    .get(usize::from(p))
                    .map(|h| h.zone)
            })
            .map_or(big_cat::Zone::Body, big_cat::Zone::from_hitbox);
        let mut outcomes = Vec::new();
        let wound = cat.fight.hurt(
            big_cat::Hit {
                damage,
                zone,
                source,
                insta_kill,
            },
            &mut outcomes,
        );
        let melee = source == big_cat::Source::Melee;
        let hit = protocol::HitPart::new(part, wound.dealt.max(damage), melee);
        cat.hits = cat.hits.wrapping_add(1);
        cat.hit_heading = protocol::heading_to_u8(direction.x, direction.z);
        cat.hit_part = hit.to_u8();
        let head = feet + Vec3::Y * 3.5 + big_cat::forward_from_yaw(cat.fight.yaw) * 3.5;
        if wound.killed {
            cat.body.set_collision_layer(0);
            cat.body.set_collision_mask(WORLD_LAYER);
            godot_print!("server: The Big Cat is dead");
        }
        if wound.mask_torn {
            self.pending.push(HordeEvent::BigCatCue {
                cue: BigCatCue::MaskTorn,
                at: head,
            });
        }
        if wound.shed > 0 {
            self.pending.push(HordeEvent::BigCatCue {
                cue: BigCatCue::FurShed,
                at: feet + Vec3::Y * BIG_CAT_SPINE_HEIGHT,
            });
        }
        if wound.killed {
            self.pending.push(HordeEvent::BigCatCue {
                cue: BigCatCue::Killed,
                at: feet,
            });
            // Keep the reward within reach when a shot kills it mid-pounce.
            let ground = self
                .parent
                .get_world_3d()
                .and_then(|world| world.get_direct_space_state())
                .and_then(|mut space| {
                    let ray = PhysicsRayQueryParameters3D::create_ex(
                        to_godot(feet + Vec3::Y * 0.2),
                        to_godot(feet - Vec3::Y * big_cat::POUNCE_APEX * 2.0),
                    )
                    .collision_mask(WORLD_LAYER)
                    .done()?;
                    let hit = space.intersect_ray(&ray).get("position")?;
                    hit.try_to::<Vector3>().ok().map(to_sim)
                })
                .unwrap_or(feet);
            // Its Max Ammo (`mechz_powerup_drop`), outside the drop cycle.
            self.drop_power_up(PowerUp::MaxAmmo, ground);
        }
        Some(ZombieHurt {
            killed: wound.killed,
            position: feet,
            big_cat: Some(wound),
        })
    }

    /// Applies `damage` to zombie `id`: a hit travelling along `direction`
    /// that landed on hit shape `part`. `None` if it is not alive.
    pub fn hurt(
        &mut self,
        id: u8,
        damage: f32,
        direction: Vec3,
        part: Option<u8>,
        melee: bool,
    ) -> Option<ZombieHurt> {
        let source = if melee {
            big_cat::Source::Melee
        } else {
            big_cat::Source::Bullet
        };
        self.hurt_by(id, damage, direction, part, source)
    }

    /// [`Self::hurt`] by a `source` (a shotgun, a blast): The Big Cat's fur
    /// takes each differently.
    pub fn hurt_by(
        &mut self,
        id: u8,
        damage: f32,
        direction: Vec3,
        part: Option<u8>,
        source: big_cat::Source,
    ) -> Option<ZombieHurt> {
        if self.big_cat.as_ref().is_some_and(|c| c.id == id) {
            return self.hurt_big_cat(damage, direction, part, source);
        }
        self.hurt_ex(
            id,
            damage,
            direction,
            part,
            source == big_cat::Source::Melee,
            true,
        )
    }

    /// [`Self::hurt`], with whether a kill may drop a power-up.
    fn hurt_ex(
        &mut self,
        id: u8,
        damage: f32,
        direction: Vec3,
        part: Option<u8>,
        melee: bool,
        may_drop: bool,
    ) -> Option<ZombieHurt> {
        let context = self.drop_context();
        let insta_kill = self.insta_kill_left > 0.0;
        let zombie = self.zombies.iter_mut().find(|z| z.id == id && z.alive)?;
        let hound = zombie.hound;
        // Insta-Kill: any hit kills.
        let damage = if insta_kill { zombie.health } else { damage };
        zombie.health -= damage;
        let killed = zombie.health <= 0.0;
        let hit = protocol::HitPart::new(part, damage, melee);
        zombie.hits = zombie.hits.wrapping_add(1);
        zombie.hit_heading = protocol::heading_to_u8(direction.x, direction.z);
        zombie.hit_part = hit.to_u8();
        let position = zombie.feet();
        if killed {
            zombie.health = 0.0;
            zombie.alive = false;
            zombie.body.set_collision_layer(0);
            zombie.body.set_collision_mask(0);
            self.rounds.on_killed();
            // The last hound of a hound round leaves a Max Ammo
            // (`dog_round_aftermath`).
            let last_hound = hound
                && self.rounds.hound_round()
                && self.rounds.remaining() == 0
                && self.strikes.is_empty();
            if last_hound {
                self.drop_power_up(PowerUp::MaxAmmo, position);
            } else if may_drop && let Some(kind) = self.drop_cycle.on_kill(&context) {
                self.drop_power_up(kind, position);
            }
        } else if !hound && !melee && hit.force >= chase::STAGGER_FORCE {
            zombie.chaser.stagger();
        }
        Some(ZombieHurt {
            killed,
            position,
            big_cat: None,
        })
    }

    /// A zombie's health, if it is alive (tests).
    pub fn health(&self, id: u8) -> Option<f32> {
        self.zombies
            .iter()
            .find(|z| z.id == id && z.alive)
            .map(|z| z.health)
    }

    /// Every living zombie's id and feet (tests).
    pub fn living(&self) -> Vec<(u8, Vec3)> {
        self.zombies
            .iter()
            .filter(|z| z.alive)
            .map(|z| (z.id, z.feet()))
            .collect()
    }

    /// The corners still ahead on zombie `id`'s path (tests).
    pub fn path_of(&self, id: u8) -> Vec<Vec3> {
        self.zombies
            .iter()
            .find(|z| z.id == id)
            .map_or_else(Vec::new, |z| z.chaser.path().iter().map(|c| c.at).collect())
    }

    /// Moves zombie `id` to `at` (tests).
    pub fn place(&mut self, id: u8, at: Vec3) {
        if let Some(zombie) = self.zombies.iter_mut().find(|z| z.id == id) {
            zombie.body.set_global_position(to_godot(at));
        }
        if let Some(cat) = self.big_cat.as_mut().filter(|c| c.id == id) {
            cat.body.set_global_position(to_godot(at));
        }
    }

    /// Trap `index`'s phase as scripts and tests name it, or "".
    pub fn trap_phase(&self, index: usize) -> &'static str {
        self.machines
            .traps
            .get(index)
            .map_or("", |t| t.phase().name())
    }

    /// Whether zombie `id` is a hound (tests).
    pub fn is_hound(&self, id: u8) -> bool {
        self.zombies.iter().any(|z| z.id == id && z.hound)
    }

    /// Strikes whose hound is yet to stand there (tests).
    pub fn strikes_pending(&self) -> usize {
        self.strikes.len()
    }

    fn spawn(&mut self, round: u32, index: u32, health: f32, speed: f32, players: &[HordePlayer]) {
        let open: Vec<&SpawnPoint> = self
            .spawns
            .iter()
            .filter(|s| self.open_zones.contains(&s.zone))
            .collect();
        if open.is_empty() {
            return;
        }
        let far: Vec<&SpawnPoint> = open
            .iter()
            .copied()
            .filter(|s| {
                players
                    .iter()
                    .filter(|p| p.standing)
                    .all(|p| p.feet.distance(s.position) >= SPAWN_MIN_DISTANCE)
            })
            .collect();
        let pool = if far.is_empty() { open } else { far };
        let point = pool[rng::hash(round, index) as usize % pool.len()].clone();
        let seed = rng::hash(round.wrapping_mul(31), index);
        self.spawn_from(point, seed, health, speed, players);
    }

    /// Spawns a zombie at spawn point `spawn` walking at `speed` (tests and
    /// benches), whatever its zone. Returns its id.
    pub fn spawn_at(&mut self, spawn: usize, speed: f32, players: &[HordePlayer]) -> Option<u8> {
        let point = self.spawns.get(spawn)?.clone();
        let seed = rng::hash(0x7465_7374, self.next_id.into());
        let health = zombies::zombie_health(self.rounds.round.max(1));
        self.spawn_from(point, seed, health, speed, players)
    }

    /// Strikes a hound down at `at` now (tests and benches). Returns its id.
    pub fn spawn_hound_at(&mut self, at: Vec3, players: &[HordePlayer]) -> Option<u8> {
        self.spawn_hound(at, hounds::hound_health(1), players);
        self.zombies.last().filter(|z| z.hound).map(|z| z.id)
    }

    /// Every zombie spawn point: feet, zone, and window (tests).
    pub fn spawn_points(&self) -> Vec<(Vec3, String, Option<usize>)> {
        self.spawns
            .iter()
            .map(|s| (s.position, s.zone.clone(), s.window))
            .collect()
    }

    /// Every hound spot: feet and zone (tests).
    pub fn hound_points(&self) -> Vec<(Vec3, String)> {
        self.hound_spawns
            .iter()
            .map(|h| (h.position, h.zone.clone()))
            .collect()
    }

    fn spawn_from(
        &mut self,
        point: SpawnPoint,
        seed: u32,
        health: f32,
        speed: f32,
        players: &[HordePlayer],
    ) -> Option<u8> {
        let id = self.free_id()?;
        let face = players
            .iter()
            .filter(|p| p.standing)
            .map(|p| p.feet)
            .min_by(|a, b| {
                a.distance(point.position)
                    .total_cmp(&b.distance(point.position))
            })
            .map_or(0.0, |target| chase::yaw_of(target - point.position));
        let mut chaser = Chaser::new(speed * chase::speed_factor(seed), face)
            .walking(rng::hash(seed, 0x5041_5448), follow::ZOMBIE);
        chaser.waypoint = point.via;
        chaser.window = point.window;
        let mut body = build_body(id, CAPSULE_HEIGHT);
        self.parent.add_child(&body);
        body.set_global_position(to_godot(point.position));
        self.zombies.push(Zombie {
            id,
            hound: false,
            body,
            chaser,
            health,
            alive: true,
            dead_for: 0.0,
            fall_speed: 0.0,
            swings: 0,
            hits: 0,
            hit_heading: 0,
            hit_part: 0,
        });
        Some(id)
    }

    /// Where the `index`th hound of the round is struck down: a hound spot
    /// 10 to 25 m from the standing player nearest it, not the last one
    /// used, as Black Ops' `dog_spawn_factory_logic` picks; any other spot
    /// when none is in that ring.
    fn hound_spot(&mut self, index: u32, players: &[HordePlayer]) -> Vec3 {
        // Only spots in open zones: a strike behind a closed door would
        // leave its hound with no way in.
        let open: Vec<usize> = (0..self.hound_spawns.len())
            .filter(|&i| self.open_zones.contains(&self.hound_spawns[i].zone))
            .collect();
        if open.is_empty() {
            // No hound spots: through a window's far side, or a spawn.
            return self
                .spawns
                .iter()
                .map(|s| s.via.unwrap_or(s.position))
                .nth(index as usize % self.spawns.len().max(1))
                .unwrap_or(Vec3::ZERO);
        }
        let standing: Vec<Vec3> = players
            .iter()
            .filter(|p| p.standing)
            .map(|p| p.feet)
            .collect();
        // The player it hunts: each in turn.
        let hunted = (!standing.is_empty()).then(|| standing[index as usize % standing.len()]);
        let count = open.len();
        let start = rng::hash(self.rounds.round, index) as usize % count;
        let mut pick = None;
        for k in 0..count {
            let i = open[(start + k) % count];
            if Some(i) == self.last_hound_spawn && count > 1 {
                continue;
            }
            let spot = self.hound_spawns[i].position;
            let fits = hunted.is_none_or(|p| {
                let d = zombies::flat_distance(spot, p);
                (hounds::SPAWN_MIN_DISTANCE..=hounds::SPAWN_MAX_DISTANCE).contains(&d)
            });
            if fits {
                pick = Some(i);
                break;
            }
        }
        let i = pick.unwrap_or(open[start]);
        self.last_hound_spawn = Some(i);
        self.hound_spawns[i].position
    }

    /// A hound stands at `at`, facing the nearest standing player.
    fn spawn_hound(&mut self, at: Vec3, health: f32, players: &[HordePlayer]) {
        let Some(id) = self.free_id() else {
            return;
        };
        let face = players
            .iter()
            .filter(|p| p.standing)
            .map(|p| p.feet)
            .min_by(|a, b| a.distance(at).total_cmp(&b.distance(at)))
            .map_or(0.0, |target| chase::yaw_of(target - at));
        let seed = rng::hash(u32::from(id), self.clock.to_bits());
        let chaser = Chaser::new(self.hound_rules.run_speed, face).walking(seed, follow::HOUND);
        let mut body = build_body(id, HOUND_CAPSULE_HEIGHT);
        body.set_name(&format!("Hound{id}"));
        self.parent.add_child(&body);
        body.set_global_position(to_godot(at));
        self.zombies.push(Zombie {
            id,
            hound: true,
            body,
            chaser,
            health,
            alive: true,
            dead_for: 0.0,
            fall_speed: 0.0,
            swings: 0,
            hits: 0,
            hit_heading: 0,
            hit_part: 0,
        });
    }

    /// An id no zombie in play has.
    fn free_id(&mut self) -> Option<u8> {
        for _ in 0..=u8::MAX {
            let id = self.next_id;
            self.next_id = self.next_id.wrapping_add(1);
            if !self.zombies.iter().any(|z| z.id == id) && !self.is_big_cat(id) {
                return Some(id);
            }
        }
        None
    }
}

impl Drop for Horde {
    fn drop(&mut self) {
        for zombie in &mut self.zombies {
            if zombie.body.is_instance_valid() {
                zombie.body.queue_free();
            }
        }
        if let Some(cat) = &mut self.big_cat
            && cat.body.is_instance_valid()
        {
            cat.body.queue_free();
        }
    }
}

/// The Big Cat as tests and the debug overlay see it.
#[derive(Clone, Copy, Debug)]
pub struct BigCatState {
    pub id: u8,
    pub feet: Vec3,
    pub yaw: f32,
    pub health: f32,
    pub max: f32,
    pub masked: bool,
    pub action: big_cat::Action,
    pub targetable: bool,
    pub nth: u32,
    pub target: Option<u8>,
}

fn build_body(id: u8, height: f32) -> Gd<CharacterBody3D> {
    build_body_sized(id, CAPSULE_RADIUS, height)
}

fn build_body_sized(id: u8, radius: f32, height: f32) -> Gd<CharacterBody3D> {
    let mut body = CharacterBody3D::new_alloc();
    body.set_name(&format!("Zombie{id}"));
    body.set_collision_layer(ZOMBIE_LAYER);
    body.set_collision_mask(WORLD_LAYER | ZOMBIE_LAYER | PLAYER_LAYER | BARRIER_LAYER);
    body.set_floor_snap_length(0.3);
    let mut capsule = CapsuleShape3D::new_gd();
    capsule.set_radius(radius);
    capsule.set_height(height);
    let mut shape = CollisionShape3D::new_alloc();
    shape.set_shape(&capsule);
    shape.set_position(Vector3::UP * (height * 0.5));
    body.add_child(&shape);
    body
}

/// The map's doors in the order the server numbers them
/// (`ZombiesEvent::Door`): `Doors`' children with a `zone`.
pub fn map_door_nodes(map: &Gd<Node>) -> Vec<Gd<Node3D>> {
    map_doors(map).into_iter().map(|d| d.node).collect()
}

fn map_doors(map: &Gd<Node>) -> Vec<MapDoor> {
    let Some(parent) = map.get_node_or_null("Doors") else {
        return Vec::new();
    };
    parent
        .get_children()
        .iter_shared()
        .filter_map(|child| child.try_cast::<Node3D>().ok())
        .filter_map(|node| {
            let zone = node.get("zone");
            if zone.is_nil() {
                return None;
            }
            let price = node.get("price").try_to::<i64>().unwrap_or(0).max(0) as u32;
            Some(MapDoor {
                zones: door_zones(&zone.to_string()),
                price,
                gate: to_sim(node.get_global_position()),
                node,
                open: false,
            })
        })
        .collect()
}

/// Where a door's link crosses it: through its collider's thinner side,
/// from its centre at the floor; across its facing when it has no box.
fn door_site(node: &Gd<Node3D>) -> DoorSite {
    let floor = to_sim(node.get_global_position());
    match zombie_nav::shapes_box(&node.clone().upcast()) {
        Some((lo, hi)) => {
            let (across, depth) = thin_axis(hi - lo);
            let mid = (lo + hi) * 0.5;
            DoorSite {
                centre: Vec3::new(mid.x, floor.y, mid.z),
                across,
                depth,
            }
        }
        None => DoorSite {
            centre: floor,
            across: to_sim(node.get_global_basis().col_c()),
            depth: 0.5,
        },
    }
}

/// The map's windows and doors as the navigation mesh links them, in the
/// order the server numbers them.
pub fn map_layout(map: &Gd<Node>) -> Layout {
    Layout {
        windows: map_spawns(map).1.iter().map(|w| w.site).collect(),
        doors: map_doors(map).iter().map(|d| door_site(&d.node)).collect(),
    }
}

/// A zombie spawn's feet, zone, and the window it comes through.
pub type FixtureSpawn = (Vec3, String, Option<usize>);

/// The map's zombie spawns and hound spots (feet, zone), for the navigation tests'
/// fixture.
pub fn map_spawn_points(map: &Gd<Node>) -> (Vec<FixtureSpawn>, Vec<(Vec3, String)>) {
    let spawns = map_spawns(map)
        .0
        .into_iter()
        .map(|s| (s.position, s.zone, s.window))
        .collect();
    let hounds = map_hound_spawns(map)
        .into_iter()
        .map(|h| (h.position, h.zone))
        .collect();
    (spawns, hounds)
}

/// The map's boarded windows, in the order the server numbers them
/// (`ZombiesEvent::Boards`).
pub fn map_windows(map: &Gd<Node>) -> Vec<Gd<Node3D>> {
    map_spawns(map).1.into_iter().map(|w| w.node).collect()
}

/// The zones a door's `zone` names: one, or several comma-separated.
fn door_zones(zone: &str) -> Vec<String> {
    zone.split(',').map(|z| z.trim().to_owned()).collect()
}

/// The map's hound spots: `HoundSpawns`' children, inside the play area,
/// each with the zone it stands in (`zone` metadata, empty for the start).
fn map_hound_spawns(map: &Gd<Node>) -> Vec<HoundSpot> {
    let Some(parent) = map.get_node_or_null("HoundSpawns") else {
        return Vec::new();
    };
    parent
        .get_children()
        .iter_shared()
        .filter_map(|child| child.try_cast::<Node3D>().ok())
        .map(|node| HoundSpot {
            position: to_sim(node.get_global_position()),
            zone: node
                .get_meta_ex("zone")
                .default(&"".to_variant())
                .done()
                .to_string(),
        })
        .collect()
}

/// The map's zombie spawn points and the windows they come through.
fn map_spawns(map: &Gd<Node>) -> (Vec<SpawnPoint>, Vec<MapWindow>) {
    let mut spawns = Vec::new();
    let mut windows: Vec<MapWindow> = Vec::new();
    let Some(parent) = map.get_node_or_null("Spawns") else {
        return (spawns, windows);
    };
    for child in parent.get_children().iter_shared() {
        let Ok(node) = child.try_cast::<Node3D>() else {
            continue;
        };
        let zone = node
            .get_meta_ex("zone")
            .default(&"".to_variant())
            .done()
            .to_string();
        let via = node
            .has_meta("via")
            .then(|| node.get_meta("via").try_to::<Vector3>().ok())
            .flatten()
            .map(to_sim);
        let barrier = node
            .has_meta("barrier")
            .then(|| node.get_meta("barrier").try_to::<NodePath>().ok())
            .flatten()
            .and_then(|path| node.try_get_node_as::<Node3D>(&path));
        let window = barrier.map(|barrier| {
            match windows
                .iter()
                .position(|w| w.node.instance_id() == barrier.instance_id())
            {
                Some(index) => index,
                None => {
                    let position = to_sim(barrier.get_global_position());
                    windows.push(MapWindow {
                        position,
                        node: barrier,
                        boards: WINDOW_BOARDS,
                        site: WindowSite {
                            barrier: position,
                            outside: to_sim(node.get_global_position()),
                            inside: via,
                        },
                    });
                    windows.len() - 1
                }
            }
        });
        spawns.push(SpawnPoint {
            position: to_sim(node.get_global_position()),
            zone,
            via,
            window,
        });
    }
    (spawns, windows)
}

#[cfg(test)]
mod tests {
    use super::door_zones;

    #[test]
    fn a_door_opens_every_zone_it_names() {
        assert_eq!(door_zones("docks"), vec!["docks"]);
        assert_eq!(door_zones("production, hall"), vec!["production", "hall"]);
    }
}
