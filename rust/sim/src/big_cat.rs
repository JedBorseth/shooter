//! The Big Cat: a giant boss that turns up in the middle of a Zombies round.
//!
//! A long-haired cat (the owner's, scaled up to about 3.8 m at the shoulder)
//! with glowing icy-blue eyes and matted, bloodied fur. It comes partway into
//! a round, not as a round of its own, smashes boards, swipes, pounces, roars,
//! and spits hairballs, and pays the whole team when it dies. The name and the
//! key (`big_cat`) are working names the owner may change.
//!
//! It follows Black Ops' mid-round bosses: the Panzer Soldat (Origins,
//! `_zm_ai_mechz.gsc`), Brutus (Mob of the Dead, `_zm_ai_brutus.gsc`), and
//! the Margwa (Shadows of Evil, `zm_zod_margwa.gsc`). Each constant names the
//! script variable it follows. Their rules, adapted:
//!
//! - **When.** The first comes in round 8 (`mech_start_round_num`), 10 to
//!   15 s after the round starts (`randomfloatrange(10.0, 15.0)`), then every
//!   3 rounds with company or every 4 or 5 alone (`randomintrange(3, 4)`,
//!   `randomintrange(4, 6)` solo; the upper bound is exclusive). If one is
//!   still alive when the next is due, the next waits a round. The round's
//!   zombies keep coming.
//! - **Health.** 5000, plus 1000 for each earlier appearance, times 0.75 a
//!   player when there is more than one, capped at 22,500 times the same
//!   (`mechz_health_increases`). A round-20 zombie has about 2,450.
//! - **Armour and weak spot.** Shots to the body do a tenth of their damage
//!   (`mechz_damage_percent`), shotguns half as much again
//!   (`mechz_shotgun_damage_mod`), explosives at least half
//!   (`is_explosive_damage`), and hits of 10 or less in full. The head wears
//!   a mask of matted fur: it takes a tenth too, until a tenth of the cat's
//!   health has gone into it (`mechz_helmet_health_percentage`), when it
//!   tears away, the cat staggers, and the head (the eyes) takes full
//!   damage from then on, as the Panzer's head does once its helmet is off.
//!   Losing each seventh of its health sheds a clump of matted fur, as the
//!   Panzer sheds an armour plate (`mechz_damage_override`, `num_tiers`).
//! - **Attacks**, each telegraphed and each with its own cooldown: a paw
//!   swipe for 75 of a player's 100 health (`meleedamage` 75) that knocks
//!   them back; a pounce onto a player at range, the Panzer's jump made an
//!   attack, on the claw's 7 s cooldown (`mechz_claw_cooldown_time`); a
//!   yowl that slows everyone near for 2 s (Brutus's tear gas,
//!   `player_teargas_duration`); and a hairball spat on the flamethrower's
//!   5 s cooldown (`mechz_flamethrower_cooldown_time`). It runs when its
//!   target is more than 9.1 m away and walks again inside 6.1 m
//!   (`mechz_dist_for_sprint`, `mechz_dist_for_stop_sprint`), and only
//!   attacks what is within 45 degrees of its nose (`mechz_half_front_arc`).
//! - **Reward.** 250 points to the killer and 500 to every player
//!   (`mechz_points_for_killer`, `mechz_points_for_team`; Brutus's are the
//!   same), 100 for tearing the mask (`mechz_points_for_helmet`), and a Max
//!   Ammo where it falls (both drop a power-up on death).
//!
//! Engine-free and deterministic, like the rest of the crate. The server
//! moves the body, runs the hit tests, and asks this module what happens.

use glam::Vec3;

use crate::rng;

/// The working name and key; the owner may rename it.
pub const NAME: &str = "The Big Cat";
pub const KEY: &str = "big_cat";

// ---------------------------------------------------------------------------
// When it comes.

/// The round of the first appearance (`mech_start_round_num`).
pub const FIRST_ROUND: u32 = 8;
/// Seconds into the round before it arrives (`randomfloatrange(10.0, 15.0)`).
pub const ARRIVAL_DELAY_MIN: f32 = 10.0;
pub const ARRIVAL_DELAY_MAX: f32 = 15.0;
/// Rounds between appearances with two or more players
/// (`randomintrange(mechz_min_round_fq, mechz_max_round_fq)` = 3).
pub const ROUND_GAP: u32 = 3;
/// Rounds between appearances alone: 4 or 5 (`mechz_min_round_fq_solo`,
/// `mechz_max_round_fq_solo`, exclusive upper bound).
pub const SOLO_ROUND_GAP_MIN: u32 = 4;
pub const SOLO_ROUND_GAP_MAX: u32 = 5;
/// Seconds from the lightning strike that announces it to the cat landing
/// (the hounds' 1.5 s strike), then the arrival roar.
pub const STRIKE_SECONDS: f32 = 1.5;
pub const ARRIVAL_ROAR_SECONDS: f32 = 2.0;

/// An appearance the schedule has decided on.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Arrival {
    /// Seconds after the round's start.
    pub delay: f32,
    /// Its full health.
    pub health: f32,
    /// Its appearance in this game, from 1.
    pub nth: u32,
}

/// Which rounds bring the Big Cat (`mechz_round_tracker`).
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Schedule {
    seed: u32,
    next_round: u32,
    appearances: u32,
}

impl Schedule {
    pub fn new(seed: u32) -> Self {
        Self {
            seed,
            next_round: FIRST_ROUND,
            appearances: 0,
        }
    }

    /// The round of the next appearance.
    pub fn next_round(&self) -> u32 {
        self.next_round
    }

    /// Appearances so far.
    pub fn appearances(&self) -> u32 {
        self.appearances
    }

    /// Call as `round` starts, with `players` in the game and whether a Big
    /// Cat from an earlier round is still `alive`. Returns the appearance this
    /// round brings, if any.
    pub fn round_started(&mut self, round: u32, players: u32, alive: bool) -> Option<Arrival> {
        if self.next_round > round {
            return None;
        }
        if alive {
            // One at a time: the next waits a round (`level.next_mechz_round++`).
            self.next_round = round + 1;
            return None;
        }
        let arrival = Arrival {
            delay: arrival_delay(self.seed, round),
            health: max_health(self.appearances, players),
            nth: self.appearances + 1,
        };
        self.appearances += 1;
        self.next_round = round + round_gap(self.seed, round, players);
        Some(arrival)
    }
}

/// Seconds into `round` before the Big Cat arrives: 10 to 15.
pub fn arrival_delay(seed: u32, round: u32) -> f32 {
    ARRIVAL_DELAY_MIN
        + (ARRIVAL_DELAY_MAX - ARRIVAL_DELAY_MIN) * rng::unit(seed ^ 0x6361_7421, round)
}

/// Rounds from an appearance in `round` to the next.
pub fn round_gap(seed: u32, round: u32, players: u32) -> u32 {
    if players > 1 {
        ROUND_GAP
    } else {
        SOLO_ROUND_GAP_MIN
            + rng::hash(seed ^ 0x6761_7073, round) % (SOLO_ROUND_GAP_MAX - SOLO_ROUND_GAP_MIN + 1)
    }
}

// ---------------------------------------------------------------------------
// Health and damage.

/// Health at the first appearance, and how much each later one adds
/// (`mechz_base_health`, `mechz_health_increase`).
pub const BASE_HEALTH: f32 = 5000.0;
pub const HEALTH_PER_APPEARANCE: f32 = 1000.0;
/// The cap, before the player scale (22,500 in `mechz_health_increases`).
pub const MAX_HEALTH_CAP: f32 = 22_500.0;
/// Each player's share of the scale when more than one plays.
pub const HEALTH_PER_PLAYER: f32 = 0.75;

/// The scale on its health for `players`: 1 alone, 0.75 a player otherwise.
pub fn player_scale(players: u32) -> f32 {
    if players > 1 {
        HEALTH_PER_PLAYER * players as f32
    } else {
        1.0
    }
}

/// Full health of the appearance after `earlier` ones, for `players`.
pub fn max_health(earlier: u32, players: u32) -> f32 {
    let scale = player_scale(players);
    (scale * (BASE_HEALTH + HEALTH_PER_APPEARANCE * earlier as f32)).min(MAX_HEALTH_CAP * scale)
}

/// Share of a hit's damage the body takes (`mechz_damage_percent`).
pub const ARMOUR_SHARE: f32 = 0.1;
/// Shotguns do this much more to it (`mechz_shotgun_damage_mod`).
pub const SHOTGUN_FACTOR: f32 = 1.5;
/// Explosives do at least this share.
pub const EXPLOSIVE_MIN_SHARE: f32 = 0.5;
/// Hits of this much or less go through in full.
pub const FULL_DAMAGE_AT_MOST: f32 = 10.0;
/// Share of its health that must go into the fur mask to tear it away
/// (`mechz_helmet_health_percentage`).
pub const MASK_SHARE: f32 = 0.1;
/// Head damage with Insta-Kill on (`n_mechz_headshot_modifier`).
pub const INSTA_KILL_HEAD_FACTOR: f32 = 2.0;
/// Its health falls through this many tiers; leaving each one but the last
/// sheds a clump of matted fur (`num_tiers`: six armour pieces plus one), at
/// six sevenths of its health, five sevenths, and so on.
pub const FUR_TIERS: u32 = 7;

/// Where a shot struck it.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Zone {
    Body,
    /// The head and eyes: the weak spot, behind the fur mask until it tears.
    Head,
}

/// What did the damage.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Source {
    Bullet,
    Shotgun,
    Explosive,
    Melee,
}

/// One hit on the Big Cat.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Hit {
    pub damage: f32,
    pub zone: Zone,
    pub source: Source,
    /// Insta-Kill is on for the attacker.
    pub insta_kill: bool,
}

/// What a hit did.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Wound {
    /// Health taken.
    pub dealt: f32,
    /// The hit struck the bare head (draw the weak-spot spark).
    pub weak_spot: bool,
    /// The hit tore the fur mask away (pay [`MASK_POINTS`], stagger).
    pub mask_torn: bool,
    /// Clumps of fur shed by this hit, from 0.
    pub shed: u32,
    /// The hit killed it.
    pub killed: bool,
}

/// The Big Cat's health and fur mask.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Health {
    pub health: f32,
    pub max: f32,
    /// Damage gone into the mask so far.
    mask_damage: f32,
    masked: bool,
}

impl Health {
    pub fn new(max: f32) -> Self {
        Self {
            health: max,
            max,
            mask_damage: 0.0,
            masked: true,
        }
    }

    /// The fur mask still covers the eyes.
    pub fn masked(&self) -> bool {
        self.masked
    }

    pub fn alive(&self) -> bool {
        self.health > 0.0
    }

    /// Share of health left, for the HUD's bar.
    pub fn fraction(&self) -> f32 {
        if self.max <= 0.0 {
            0.0
        } else {
            (self.health / self.max).clamp(0.0, 1.0)
        }
    }

    /// Clumps of matted fur still on it.
    pub fn fur_left(&self) -> u32 {
        tier(self.health, self.max).saturating_sub(1)
    }

    /// Applies `hit` (`mechz_damage_override`).
    pub fn take(&mut self, hit: Hit) -> Wound {
        if !self.alive() {
            return Wound::default();
        }
        let (mut share, mut head_factor) = if hit.insta_kill {
            (1.0, INSTA_KILL_HEAD_FACTOR)
        } else {
            (ARMOUR_SHARE, 1.0)
        };
        if hit.source == Source::Shotgun {
            share *= SHOTGUN_FACTOR;
            head_factor *= SHOTGUN_FACTOR;
        }
        if hit.damage <= FULL_DAMAGE_AT_MOST {
            share = 1.0;
        }
        let mut wound = Wound::default();
        let dealt = match (hit.source, hit.zone) {
            (Source::Explosive, _) => {
                let d = hit.damage * share.max(EXPLOSIVE_MIN_SHARE);
                if self.masked {
                    self.mask_damage += d;
                }
                d
            }
            (_, Zone::Head) if !self.masked => {
                wound.weak_spot = true;
                hit.damage * head_factor
            }
            (_, Zone::Head) => {
                let d = hit.damage * share;
                self.mask_damage += d;
                d
            }
            (_, Zone::Body) => hit.damage * share,
        };
        if self.masked && self.mask_damage >= self.max * MASK_SHARE {
            self.masked = false;
            wound.mask_torn = true;
        }
        let before = tier(self.health, self.max);
        let dealt = dealt.min(self.health);
        self.health -= dealt;
        if self.health <= 0.0 {
            self.health = 0.0;
            wound.killed = true;
        }
        let after = tier(self.health, self.max);
        // Dying sheds nothing more than what was left on it.
        wound.shed = before.saturating_sub(after.max(1));
        wound.dealt = dealt;
        wound
    }
}

/// The health tier of `health` of `max`: [`FUR_TIERS`] at full, 0 dead.
fn tier(health: f32, max: f32) -> u32 {
    if max <= 0.0 || health <= 0.0 {
        return 0;
    }
    // `int(num_tiers * health / maxhealth)` rounded up, so the first clump
    // goes at six sevenths, not on the first hit, and the last at one
    // seventh.
    let t = (FUR_TIERS as f32 * health / max).ceil() as u32;
    t.clamp(1, FUR_TIERS)
}

// ---------------------------------------------------------------------------
// Rewards.

/// Points to the player who kills it (`mechz_points_for_killer`).
pub const KILLER_POINTS: u32 = 250;
/// Points to every player, the killer too (`mechz_points_for_team`).
pub const TEAM_POINTS: u32 = 500;
/// Points for tearing the mask away (`mechz_points_for_helmet`).
pub const MASK_POINTS: u32 = 100;
/// The power-up it drops where it dies (the Zombies `PowerUp` key).
pub const DROP: &str = "max_ammo";

/// Points a player earns from the kill.
pub fn kill_points(killer: bool) -> u32 {
    TEAM_POINTS + if killer { KILLER_POINTS } else { 0 }
}

// ---------------------------------------------------------------------------
// Size and movement.

/// Height at the shoulder and length nose to rump (metres).
pub const SHOULDER_HEIGHT: f32 = 3.8;
pub const BODY_LENGTH: f32 = 7.0;
/// The radius it occupies on the ground: too wide for a door.
pub const BODY_RADIUS: f32 = 1.6;
/// Ground speeds (m/s): a walk under a player's 5 m/s walk, a run under
/// their 7.4 m/s sprint, so a sprinting player can always get away.
pub const WALK_SPEED: f32 = 3.2;
pub const RUN_SPEED: f32 = 6.6;
/// It breaks into a run past this distance from its target, and walks again
/// inside the second (`mechz_dist_for_sprint` 360 units,
/// `mechz_dist_for_stop_sprint` 240).
pub const RUN_FROM: f32 = 9.1;
pub const WALK_WITHIN: f32 = 6.1;
/// How fast it turns (radians a second): slowly, so a player can circle it.
pub const TURN_RATE: f32 = 2.2;
/// It only attacks what is within this angle of its nose (cos 45 degrees,
/// `mechz_half_front_arc`).
pub const FRONT_ARC_COS: f32 = core::f32::consts::FRAC_1_SQRT_2;
/// Seconds to smash every board from a window in one blow, as Brutus
/// smashes a barrier.
pub const SMASH_SECONDS: f32 = 0.9;

/// Its ground speed after `running`, with its target `distance` away.
pub fn gait(running: bool, distance: f32) -> (bool, f32) {
    let running = if running {
        distance > WALK_WITHIN
    } else {
        distance > RUN_FROM
    };
    (running, if running { RUN_SPEED } else { WALK_SPEED })
}

/// True if `to_target` (from the cat) lies within its front arc when it
/// faces `facing` (both flat).
pub fn in_front(facing: Vec3, to_target: Vec3) -> bool {
    let f = Vec3::new(facing.x, 0.0, facing.z).normalize_or_zero();
    let t = Vec3::new(to_target.x, 0.0, to_target.z).normalize_or_zero();
    f.dot(t) >= FRONT_ARC_COS
}

// ---------------------------------------------------------------------------
// Attacks.

/// One of its attacks.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum Move {
    /// A heavy forepaw swipe across its front.
    Swipe,
    /// A leap onto a player at range.
    Pounce,
    /// A hissing yowl that slows everyone near.
    Roar,
    /// A hairball spat at a player at range.
    Hairball,
}

/// Timings of a move (seconds): the telegraph a player can read and dodge,
/// the act, the recovery, and the cooldown from the act's start to the
/// next of the same move.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Timing {
    pub windup: f32,
    pub act: f32,
    pub recover: f32,
    pub cooldown: f32,
}

impl Move {
    pub const ALL: [Move; 4] = [Move::Swipe, Move::Pounce, Move::Roar, Move::Hairball];

    pub fn index(self) -> usize {
        self as usize
    }

    pub fn key(self) -> &'static str {
        match self {
            Move::Swipe => "swipe",
            Move::Pounce => "pounce",
            Move::Roar => "roar",
            Move::Hairball => "hairball",
        }
    }

    pub fn timing(self) -> Timing {
        match self {
            // The paw rises and draws back over 0.7 s: step out of its reach.
            Move::Swipe => Timing {
                windup: 0.7,
                act: 0.25,
                recover: 0.6,
                cooldown: 2.0,
            },
            // A long, low wiggle of the rump before it leaps: a cat's tell.
            Move::Pounce => Timing {
                windup: 1.1,
                act: POUNCE_FLIGHT,
                recover: 1.0,
                cooldown: 7.0,
            },
            // It rears and draws breath, then yowls.
            Move::Roar => Timing {
                windup: 0.8,
                act: 1.4,
                recover: 0.4,
                cooldown: 14.0,
            },
            // Hunched hacking, then the spit.
            Move::Hairball => Timing {
                windup: 1.2,
                act: 0.2,
                recover: 0.6,
                cooldown: 5.0,
            },
        }
    }
}

/// The swipe's reach from its centre (metres), and the arc it sweeps
/// (cos of the half angle: 60 degrees each side of the nose).
pub const SWIPE_REACH: f32 = 5.0;
pub const SWIPE_ARC_COS: f32 = 0.5;
/// Share of a player's full health the swipe takes (`meleedamage` 75 of 100).
pub const SWIPE_SHARE: f32 = 0.75;
/// Speed it throws a player it swipes (m/s, away and a little up).
pub const SWIPE_KNOCKBACK: f32 = 9.0;
pub const SWIPE_KNOCKUP: f32 = 3.5;

/// The pounce's range: from just past its swipe to the length of a room.
pub const POUNCE_MIN: f32 = 8.0;
pub const POUNCE_MAX: f32 = 18.0;
/// Seconds in the air and the arc's height (metres).
pub const POUNCE_FLIGHT: f32 = 0.8;
pub const POUNCE_APEX: f32 = 4.0;
/// Players within this of where it lands are struck (metres).
pub const POUNCE_RADIUS: f32 = 3.5;
/// Share of a player's health the landing takes, and its throw (m/s).
pub const POUNCE_SHARE: f32 = 0.5;
pub const POUNCE_KNOCKBACK: f32 = 7.0;

/// The roar reaches players within this (metres), and slows them to this
/// share of their speed for [`ROAR_SLOW_SECONDS`].
pub const ROAR_RADIUS: f32 = 9.0;
pub const ROAR_SLOW: f32 = 0.5;
pub const ROAR_SLOW_SECONDS: f32 = 2.0;

/// The hairball's range, speed (m/s), splash radius, and damage share.
pub const HAIRBALL_MIN: f32 = 10.0;
pub const HAIRBALL_MAX: f32 = 30.0;
pub const HAIRBALL_SPEED: f32 = 16.0;
pub const HAIRBALL_RADIUS: f32 = 1.5;
pub const HAIRBALL_SHARE: f32 = 0.4;

/// Seconds it staggers when the mask tears, and flinches when a clump of fur
/// sheds (the hit reaction). A flinch during a telegraph cancels the attack.
pub const STAGGER_SECONDS: f32 = 1.6;
pub const FLINCH_SECONDS: f32 = 0.5;
/// Seconds its death collapse takes before the body goes.
pub const DEATH_SECONDS: f32 = 4.0;

/// Damage `share` of a player's full health, Bulwark-adjusted as the hounds'
/// bite is (a Bulwark player has 2.5 times the health; the hit's size in
/// points stays the same).
pub fn player_damage(share: f32, max_health: f32, bulwark: bool) -> f32 {
    if bulwark {
        max_health * share / 2.5
    } else {
        max_health * share
    }
}

/// Where the pounce has it `t` (0..1) of the way from `from` to `to`: a
/// parabola [`POUNCE_APEX`] over the higher end.
pub fn pounce_position(from: Vec3, to: Vec3, t: f32) -> Vec3 {
    let t = t.clamp(0.0, 1.0);
    let flat = from + (to - from) * t;
    flat + Vec3::Y * (4.0 * POUNCE_APEX * t * (1.0 - t))
}

/// Where the pounce lands, aimed at `target` from `from`: short of the
/// target by a body's half-length so the paws come down on them, and never
/// beyond [`POUNCE_MAX`].
pub fn pounce_landing(from: Vec3, target: Vec3) -> Vec3 {
    let d = Vec3::new(target.x - from.x, 0.0, target.z - from.z);
    let len = d.length();
    if len < 1e-3 {
        return from;
    }
    let reach = (len - BODY_RADIUS).clamp(0.0, POUNCE_MAX);
    Vec3::new(
        from.x + d.x / len * reach,
        target.y,
        from.z + d.z / len * reach,
    )
}

/// What it knows about its target this tick.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Senses {
    /// Flat distance to its target, or None when it has none.
    pub distance: Option<f32>,
    /// The target is within its front arc.
    pub in_front: bool,
    /// It can see the target (for the pounce and the hairball).
    pub line_of_sight: bool,
    /// Players standing within [`ROAR_RADIUS`].
    pub near: u32,
}

/// Where it is in its life.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum State {
    /// Coming in: the strike, then the arrival roar. `t` seconds in.
    Arriving { t: f32 },
    /// Following its target.
    Chase,
    /// Telegraphing `mv`.
    Windup { mv: Move, t: f32 },
    /// Doing `mv`.
    Acting { mv: Move, t: f32 },
    /// Recovering from `mv`.
    Recover { mv: Move, t: f32 },
    /// Reeling from a hit for `left` seconds.
    Reeling { left: f32 },
    /// Collapsing.
    Dying { t: f32 },
    /// Gone.
    Dead,
}

/// What its brain did this tick.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Event {
    /// It touched down after the strike (dust, shake).
    Landed,
    /// The arrival roar began (announcement sting, flicker).
    Announced,
    /// It began telegraphing `Move` (play its windup).
    Telegraph(Move),
    /// The telegraph ended: the move happens now. For the swipe, the server
    /// strikes players in its arc; the pounce leaves the ground toward the
    /// target; the roar slows the players near; the hairball flies.
    Strike(Move),
    /// The pounce came down (damage around it, dust burst).
    PounceLanded,
    /// A flinch cancelled a telegraphed move.
    Interrupted(Move),
    /// It is free to chase again.
    Ready,
    /// The death collapse finished; remove the body.
    Gone,
}

/// The Big Cat's behaviour: arrival, chase, attacks, reactions, death.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Brain {
    pub state: State,
    /// Seconds until each move may start again, by [`Move::index`].
    cooldowns: [f32; 4],
    /// Seconds since the last roar, to roar at a lone player now and then.
    since_roar: f32,
    running: bool,
}

/// Seconds a lone player can stay near it before it roars at them anyway.
pub const LONE_ROAR_SECONDS: f32 = 18.0;

impl Default for Brain {
    fn default() -> Self {
        Self::new()
    }
}

impl Brain {
    pub fn new() -> Self {
        Self {
            state: State::Arriving { t: 0.0 },
            // No pounce straight off the arrival.
            cooldowns: [0.0, 3.0, Move::Roar.timing().cooldown, 2.0],
            since_roar: 0.0,
            running: false,
        }
    }

    /// True while it should hold still (anything but the chase; a pounce
    /// moves it along [`pounce_position`] instead).
    pub fn rooted(&self) -> bool {
        !matches!(self.state, State::Chase)
    }

    /// Its ground speed in the chase, else 0.
    pub fn speed(&self) -> f32 {
        match self.state {
            State::Chase => {
                if self.running {
                    RUN_SPEED
                } else {
                    WALK_SPEED
                }
            }
            _ => 0.0,
        }
    }

    pub fn alive(&self) -> bool {
        !matches!(self.state, State::Dying { .. } | State::Dead)
    }

    /// The move under way, if any, and seconds into its current phase.
    pub fn current(&self) -> Option<Move> {
        match self.state {
            State::Windup { mv, .. } | State::Acting { mv, .. } | State::Recover { mv, .. } => {
                Some(mv)
            }
            _ => None,
        }
    }

    /// Reacts to a [`Wound`]: a torn mask staggers it, a shed clump makes it
    /// flinch, and death starts the collapse. Returns the move a flinch
    /// cancelled, if any.
    pub fn wounded(&mut self, wound: &Wound) -> Option<Move> {
        if !self.alive() {
            return None;
        }
        if wound.killed {
            self.state = State::Dying { t: 0.0 };
            return None;
        }
        let reel = if wound.mask_torn {
            STAGGER_SECONDS
        } else if wound.shed > 0 {
            FLINCH_SECONDS
        } else {
            return None;
        };
        match self.state {
            // A telegraph is cut short; an attack already under way is not.
            State::Windup { mv, .. } => {
                self.state = State::Reeling { left: reel };
                Some(mv)
            }
            State::Chase | State::Recover { .. } => {
                self.state = State::Reeling { left: reel };
                None
            }
            State::Reeling { left } => {
                self.state = State::Reeling {
                    left: left.max(reel),
                };
                None
            }
            _ => None,
        }
    }

    /// The move it would start now, given `senses`, if any.
    fn choose(&self, s: &Senses) -> Option<Move> {
        let d = s.distance?;
        let ready = |m: Move| self.cooldowns[m.index()] <= 0.0;
        if !s.in_front {
            // It still yowls at a crowd behind it.
            return (ready(Move::Roar) && s.near >= 2).then_some(Move::Roar);
        }
        if d <= SWIPE_REACH && ready(Move::Swipe) {
            return Some(Move::Swipe);
        }
        if ready(Move::Roar)
            && (s.near >= 2 || (s.near >= 1 && self.since_roar >= LONE_ROAR_SECONDS))
        {
            return Some(Move::Roar);
        }
        if s.line_of_sight && (POUNCE_MIN..=POUNCE_MAX).contains(&d) && ready(Move::Pounce) {
            return Some(Move::Pounce);
        }
        if s.line_of_sight && (HAIRBALL_MIN..=HAIRBALL_MAX).contains(&d) && ready(Move::Hairball) {
            return Some(Move::Hairball);
        }
        None
    }

    /// Advances it by `dt` seconds.
    pub fn step(&mut self, senses: &Senses, dt: f32, events: &mut Vec<Event>) {
        for c in &mut self.cooldowns {
            *c = (*c - dt).max(0.0);
        }
        self.since_roar += dt;
        self.state = match self.state {
            State::Arriving { t } => {
                let next = t + dt;
                if t < STRIKE_SECONDS && next >= STRIKE_SECONDS {
                    events.push(Event::Landed);
                    events.push(Event::Announced);
                }
                if next >= STRIKE_SECONDS + ARRIVAL_ROAR_SECONDS {
                    events.push(Event::Ready);
                    self.since_roar = 0.0;
                    State::Chase
                } else {
                    State::Arriving { t: next }
                }
            }
            State::Chase => {
                if let Some(d) = senses.distance {
                    self.running = gait(self.running, d).0;
                }
                match self.choose(senses) {
                    Some(mv) => {
                        events.push(Event::Telegraph(mv));
                        State::Windup { mv, t: 0.0 }
                    }
                    None => State::Chase,
                }
            }
            State::Windup { mv, t } => {
                let t = t + dt;
                if t >= mv.timing().windup {
                    events.push(Event::Strike(mv));
                    self.cooldowns[mv.index()] = mv.timing().cooldown;
                    if mv == Move::Roar {
                        self.since_roar = 0.0;
                    }
                    State::Acting { mv, t: 0.0 }
                } else {
                    State::Windup { mv, t }
                }
            }
            State::Acting { mv, t } => {
                let t = t + dt;
                if t >= mv.timing().act {
                    if mv == Move::Pounce {
                        events.push(Event::PounceLanded);
                    }
                    State::Recover { mv, t: 0.0 }
                } else {
                    State::Acting { mv, t }
                }
            }
            State::Recover { mv, t } => {
                let t = t + dt;
                if t >= mv.timing().recover {
                    events.push(Event::Ready);
                    State::Chase
                } else {
                    State::Recover { mv, t }
                }
            }
            State::Reeling { left } => {
                let left = left - dt;
                if left <= 0.0 {
                    events.push(Event::Ready);
                    State::Chase
                } else {
                    State::Reeling { left }
                }
            }
            State::Dying { t } => {
                let t = t + dt;
                if t >= DEATH_SECONDS {
                    events.push(Event::Gone);
                    State::Dead
                } else {
                    State::Dying { t }
                }
            }
            State::Dead => State::Dead,
        };
    }

    /// Records that a flinch cancelled `mv` (call with what [`Self::wounded`]
    /// returned) so the move's cooldown starts, and reports it.
    pub fn interrupted(&mut self, mv: Move, events: &mut Vec<Event>) {
        self.cooldowns[mv.index()] = self.cooldowns[mv.index()].max(mv.timing().cooldown * 0.5);
        events.push(Event::Interrupted(mv));
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const DT: f32 = 1.0 / 60.0;

    fn hit(damage: f32, zone: Zone, source: Source) -> Hit {
        Hit {
            damage,
            zone,
            source,
            insta_kill: false,
        }
    }

    #[test]
    fn it_first_comes_in_round_eight_then_every_three_rounds_in_company() {
        let mut s = Schedule::new(11);
        for round in 1..8 {
            assert_eq!(s.round_started(round, 4, false), None, "round {round}");
        }
        let a = s.round_started(8, 4, false).expect("round 8");
        assert_eq!(a.nth, 1);
        assert!((ARRIVAL_DELAY_MIN..=ARRIVAL_DELAY_MAX).contains(&a.delay));
        assert_eq!(s.next_round(), 11);
        assert_eq!(s.round_started(9, 4, false), None);
        assert_eq!(s.round_started(10, 4, false), None);
        assert_eq!(s.round_started(11, 4, false).map(|a| a.nth), Some(2));
        assert_eq!(s.next_round(), 14);
    }

    #[test]
    fn alone_the_gap_is_four_or_five_rounds() {
        let mut seen = std::collections::HashSet::new();
        for seed in 0..200 {
            let gap = round_gap(seed, 8, 1);
            assert!((4..=5).contains(&gap));
            seen.insert(gap);
            let delay = arrival_delay(seed, 8);
            assert!((10.0..15.0).contains(&delay));
        }
        assert_eq!(seen.len(), 2);
    }

    #[test]
    fn a_living_cat_holds_the_next_back_a_round() {
        let mut s = Schedule::new(3);
        assert!(s.round_started(8, 2, false).is_some());
        assert_eq!(s.round_started(11, 2, true), None);
        assert_eq!(s.next_round(), 12);
        assert!(s.round_started(12, 2, false).is_some());
    }

    #[test]
    fn health_follows_the_panzer() {
        assert_eq!(max_health(0, 1), 5000.0);
        assert_eq!(max_health(2, 1), 7000.0);
        assert_eq!(max_health(0, 4), 15_000.0);
        assert_eq!(max_health(3, 2), 12_000.0);
        // Capped at 22,500 a scale.
        assert_eq!(max_health(40, 1), 22_500.0);
        assert_eq!(max_health(40, 4), 67_500.0);
        let mut s = Schedule::new(0);
        let first = s.round_started(8, 1, false).unwrap();
        let next = s.round_started(s.next_round(), 1, false).unwrap();
        assert_eq!(first.health, 5000.0);
        assert_eq!(next.health, 6000.0);
    }

    #[test]
    fn the_body_takes_a_tenth_and_the_bare_head_takes_everything() {
        let mut h = Health::new(5000.0);
        let w = h.take(hit(100.0, Zone::Body, Source::Bullet));
        assert!((w.dealt - 10.0).abs() < 1e-4);
        assert!(!w.weak_spot);
        // Masked head: a tenth, into the mask.
        let w = h.take(hit(100.0, Zone::Head, Source::Bullet));
        assert!((w.dealt - 10.0).abs() < 1e-4);
        assert!(h.masked());
        // 500 into the mask (a tenth of 5000) tears it: 48 more 100s.
        let mut torn = 0;
        for _ in 0..60 {
            if h.take(hit(100.0, Zone::Head, Source::Bullet)).mask_torn {
                torn += 1;
                break;
            }
        }
        assert_eq!(torn, 1);
        assert!(!h.masked());
        let before = h.health;
        let w = h.take(hit(100.0, Zone::Head, Source::Bullet));
        assert!(w.weak_spot);
        assert!((before - h.health - 100.0).abs() < 1e-3);
    }

    #[test]
    fn shotguns_explosives_and_small_hits() {
        let mut h = Health::new(5000.0);
        assert!((h.take(hit(100.0, Zone::Body, Source::Shotgun)).dealt - 15.0).abs() < 1e-4);
        assert!((h.take(hit(100.0, Zone::Body, Source::Explosive)).dealt - 50.0).abs() < 1e-4);
        assert!((h.take(hit(8.0, Zone::Body, Source::Bullet)).dealt - 8.0).abs() < 1e-4);
        let insta = Hit {
            insta_kill: true,
            ..hit(100.0, Zone::Body, Source::Bullet)
        };
        assert!((h.take(insta).dealt - 100.0).abs() < 1e-4);
    }

    #[test]
    fn it_sheds_six_clumps_of_fur_on_the_way_down_and_then_dies() {
        let mut h = Health::new(7000.0);
        assert_eq!(h.fur_left(), 6);
        let mut shed = 0;
        let mut killed = 0;
        while h.alive() {
            let w = h.take(hit(1000.0, Zone::Body, Source::Bullet));
            shed += w.shed;
            killed += w.killed as u32;
        }
        assert_eq!(shed, 6);
        assert_eq!(killed, 1);
        assert_eq!(h.fur_left(), 0);
        assert_eq!(
            h.take(hit(100.0, Zone::Body, Source::Bullet)),
            Wound::default()
        );
    }

    #[test]
    fn the_kill_pays_everyone() {
        assert_eq!(kill_points(true), 750);
        assert_eq!(kill_points(false), 500);
        assert_eq!(MASK_POINTS, 100);
        assert_eq!(DROP, "max_ammo");
    }

    fn run(brain: &mut Brain, senses: &Senses, seconds: f32) -> Vec<Event> {
        let mut events = Vec::new();
        let mut t = 0.0;
        while t < seconds {
            brain.step(senses, DT, &mut events);
            t += DT;
        }
        events
    }

    fn close(distance: f32) -> Senses {
        Senses {
            distance: Some(distance),
            in_front: true,
            line_of_sight: true,
            near: 1,
        }
    }

    #[test]
    fn it_lands_announces_itself_then_hunts() {
        let mut b = Brain::new();
        let e = run(
            &mut b,
            &Senses::default(),
            STRIKE_SECONDS + ARRIVAL_ROAR_SECONDS + 0.1,
        );
        assert_eq!(&e[..3], &[Event::Landed, Event::Announced, Event::Ready]);
        assert_eq!(b.state, State::Chase);
        assert!(!b.rooted());
    }

    #[test]
    fn a_swipe_is_telegraphed_before_it_lands() {
        let mut b = Brain {
            state: State::Chase,
            ..Brain::new()
        };
        let mut e = Vec::new();
        b.step(&close(3.0), DT, &mut e);
        assert_eq!(e, vec![Event::Telegraph(Move::Swipe)]);
        let e = run(&mut b, &close(3.0), 0.6);
        assert!(!e.contains(&Event::Strike(Move::Swipe)), "0.7 s to dodge");
        let e = run(&mut b, &close(3.0), 0.15);
        assert!(e.contains(&Event::Strike(Move::Swipe)));
        assert!(b.rooted());
    }

    #[test]
    fn it_pounces_at_range_and_lands() {
        let mut b = Brain {
            state: State::Chase,
            cooldowns: [0.0; 4],
            ..Brain::new()
        };
        let e = run(&mut b, &close(12.0), 3.5);
        assert_eq!(e[0], Event::Telegraph(Move::Pounce));
        assert!(e.contains(&Event::Strike(Move::Pounce)));
        assert!(e.contains(&Event::PounceLanded));
        // Not again for 7 s.
        let mut b2 = b;
        let e = run(&mut b2, &close(12.0), 2.0);
        assert!(!e.contains(&Event::Telegraph(Move::Pounce)));
    }

    #[test]
    fn it_roars_at_a_crowd_and_spits_at_a_runner() {
        let mut b = Brain {
            state: State::Chase,
            cooldowns: [0.0; 4],
            ..Brain::new()
        };
        let crowd = Senses {
            near: 3,
            ..close(7.0)
        };
        let mut e = Vec::new();
        b.step(&crowd, DT, &mut e);
        assert_eq!(e, vec![Event::Telegraph(Move::Roar)]);
        let mut b = Brain {
            state: State::Chase,
            cooldowns: [0.0, 7.0, 14.0, 0.0],
            ..Brain::new()
        };
        let mut e = Vec::new();
        b.step(
            &Senses {
                near: 0,
                ..close(22.0)
            },
            DT,
            &mut e,
        );
        assert_eq!(e, vec![Event::Telegraph(Move::Hairball)]);
        // Nothing at range without line of sight.
        let mut b = Brain {
            state: State::Chase,
            cooldowns: [0.0; 4],
            ..Brain::new()
        };
        let mut e = Vec::new();
        b.step(
            &Senses {
                line_of_sight: false,
                near: 0,
                ..close(12.0)
            },
            DT,
            &mut e,
        );
        assert!(e.is_empty());
        // Nor at a player behind it.
        b.step(
            &Senses {
                in_front: false,
                ..close(3.0)
            },
            DT,
            &mut e,
        );
        assert!(e.is_empty());
    }

    #[test]
    fn tearing_the_mask_staggers_it_and_cancels_a_telegraph() {
        let mut b = Brain {
            state: State::Windup {
                mv: Move::Pounce,
                t: 0.3,
            },
            ..Brain::new()
        };
        let w = Wound {
            mask_torn: true,
            ..Wound::default()
        };
        let cancelled = b.wounded(&w);
        assert_eq!(cancelled, Some(Move::Pounce));
        let mut e = Vec::new();
        b.interrupted(Move::Pounce, &mut e);
        assert_eq!(
            b.state,
            State::Reeling {
                left: STAGGER_SECONDS
            }
        );
        let e = run(&mut b, &close(12.0), STAGGER_SECONDS + 0.05);
        assert!(e.contains(&Event::Ready));
        // An attack in the air carries on.
        let mut b = Brain {
            state: State::Acting {
                mv: Move::Pounce,
                t: 0.1,
            },
            ..Brain::new()
        };
        assert_eq!(b.wounded(&w), None);
        assert!(matches!(b.state, State::Acting { .. }));
    }

    #[test]
    fn it_collapses_and_goes() {
        let mut b = Brain {
            state: State::Chase,
            ..Brain::new()
        };
        b.wounded(&Wound {
            killed: true,
            ..Wound::default()
        });
        assert!(!b.alive());
        let e = run(&mut b, &close(3.0), DEATH_SECONDS + 0.05);
        assert_eq!(e, vec![Event::Gone]);
        assert_eq!(b.state, State::Dead);
    }

    #[test]
    fn it_runs_far_and_walks_near_but_a_sprinter_outruns_it() {
        assert_eq!(gait(false, 12.0), (true, RUN_SPEED));
        assert_eq!(gait(true, 8.0), (true, RUN_SPEED));
        assert_eq!(gait(true, 5.0), (false, WALK_SPEED));
        assert_eq!(gait(false, 8.0), (false, WALK_SPEED));
        const { assert!(RUN_SPEED < 7.4 && WALK_SPEED < 5.0) };
    }

    #[test]
    fn the_pounce_arcs_and_lands_short_of_its_target() {
        let from = Vec3::ZERO;
        let target = Vec3::new(0.0, 0.0, -12.0);
        let land = pounce_landing(from, target);
        assert!((land.z + 12.0 - BODY_RADIUS).abs() < 1e-4);
        let top = pounce_position(from, land, 0.5);
        assert!((top.y - POUNCE_APEX).abs() < 1e-4);
        assert_eq!(pounce_position(from, land, 1.0), land);
        let far = pounce_landing(from, Vec3::new(40.0, 0.0, 0.0));
        assert!((far.x - POUNCE_MAX).abs() < 1e-4);
        assert!(in_front(Vec3::NEG_Z, Vec3::new(0.5, 0.0, -1.0)));
        assert!(!in_front(Vec3::NEG_Z, Vec3::new(1.0, 0.0, -0.5)));
    }

    #[test]
    fn its_hits_down_a_player_in_two_swipes() {
        let max = 100.0;
        assert_eq!(player_damage(SWIPE_SHARE, max, false), 75.0);
        assert_eq!(player_damage(SWIPE_SHARE, 250.0, true), 75.0);
        assert!(player_damage(SWIPE_SHARE, max, false) * 2.0 >= max);
    }
}
