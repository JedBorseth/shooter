//! The Big Cat: a giant mid-round Zombies boss.
//!
//! A fluffy lynx-point cat scaled up to about 3.8 m at the shoulder with
//! glowing icy-blue eyes and matted fur armour. It arrives partway into a
//! normal round (never as a separate special round), tears window boards off
//! to break into the play space, chases players, performs telegraphed attacks
//! (heavy paw swipe preceded by a hiss, ranged pounce with a crouch windup,
//! and a crowd-slowing yowl), and rewards the entire team plus drops a Max
//! Ammo on death while the round's zombies keep coming.
//!
//! It follows Black Ops' mid-round bosses from the community T6/T7 script
//! dumps: the Panzer Soldat (Origins, `_zm_ai_mechz.gsc`), Brutus (Mob of the
//! Dead, `_zm_ai_brutus.gsc`), and the Margwa (Shadows of Evil / Revelations,
//! `zm_zod_margwa.gsc`). Each constant cites the script variable it follows:
//!
//! - **Spawning.** First arrives in round 8 (`mech_start_round_num`), 10 to
//!   15 s after the round starts (`randomfloatrange(10.0, 15.0)`), then every
//!   3 rounds with two or more players (`randomintrange(3, 4)`) or every 4 or
//!   5 rounds solo (`randomintrange(4, 6)`, exclusive upper bound). If a Big
//!   Cat is still alive when the next is due, the next waits a round
//!   (`level.next_mechz_round++`). The round's zombies keep coming.
//! - **Health.** 5000 base (`mechz_base_health`), +1000 per earlier appearance
//!   (`mechz_health_increase`), scaled by `0.75 * players` in co-op (1.0
//!   solo), capped at 22,500 times that player scale (`mechz_health_increases`).
//!   For comparison, a round-20 zombie has ~2,450 HP.
//! - **Fur armour and head weak spot.** Body hits deal 10% damage
//!   (`mechz_damage_percent`), shotguns deal 1.5× (`mechz_shotgun_damage_mod`),
//!   explosives deal at least 50% (`is_explosive_damage`), and tiny hits of
//!   10 or less deal full damage. The head/eyes start covered by a matted fur
//!   mask that also takes 10% until 10% of max health has been absorbed into
//!   it (`mechz_helmet_health_percentage`), at which point the mask tears off,
//!   the cat staggers, and the exposed head/eyes weak spot takes full weapon
//!   damage (10× body damage, or 2× under Insta-Kill via
//!   `n_mechz_headshot_modifier`). Crossing each seventh of max health sheds
//!   a clump of matted fur (`num_tiers` = 7, six clumps shed on the way down),
//!   flinching the boss.
//! - **Attacks**, each telegraphed so players can dodge:
//!   - **Paw swipe:** 0.7 s hiss windup, 75 damage (`meleedamage` 75 of 100,
//!     Bulwark-scaled) across a 120° front arc with strong knockback.
//!   - **Pounce:** 1.1 s crouch windup at 8 to 18 m with line of sight, 0.8 s
//!     parabolic leap (4 m apex), 50 landing AoE damage + knockback, 7 s
//!     cooldown (`mechz_claw_cooldown_time`).
//!   - **Yowl (Roar):** 0.8 s windup, slows players within 9 m to 50% speed
//!     for 2 s (Brutus's tear gas, `player_teargas_duration`), 14 s cooldown.
//!   - **Barrier smash:** tears all boards off a window in one 0.9 s blow
//!     (Brutus's barrier smash).
//! - **Movement.** Runs when its target is beyond 9.1 m (`mechz_dist_for_sprint`
//!   360 units) and walks again inside 6.1 m (`mechz_dist_for_stop_sprint`
//!   240 units), slower than a sprinting player (6.6 vs 7.4 m/s). Attacks
//!   targets within 45° of its nose (`mechz_half_front_arc`).
//! - **Reward.** 250 points to the killer (`mechz_points_for_killer`), 500 to
//!   every player (`mechz_points_for_team`; Brutus pays the same), 100 for
//!   tearing the fur mask (`mechz_points_for_helmet`), and a Max Ammo drop
//!   where it falls.
//!
//! Engine-free and deterministic: uses `crate::rng` and `crate::fmath` so
//! Linux servers and Windows/macOS clients agree bit for bit.

use glam::Vec3;

use crate::fmath;
use crate::hitbox::{Activity, HitZone, HitboxPose};
use crate::movement::Stance;
use crate::rng;
use crate::zombies::chase::{Prey, Window};

/// Display name and protocol/asset key.
pub const NAME: &str = "The Big Cat";
pub const KEY: &str = "big_cat";

// ---------------------------------------------------------------------------
// Spawning schedule.

/// The round of the first appearance (`mech_start_round_num` in `_zm_ai_mechz.gsc`).
pub const FIRST_ROUND: u32 = 8;
/// Seconds into the round before it arrives (`randomfloatrange(10.0, 15.0)`).
pub const ARRIVAL_DELAY_MIN: f32 = 10.0;
pub const ARRIVAL_DELAY_MAX: f32 = 15.0;
/// Rounds between appearances with two or more players
/// (`randomintrange(mechz_min_round_fq, mechz_max_round_fq)` = 3).
pub const ROUND_GAP: u32 = 3;
/// Rounds between appearances alone: 4 or 5 (`mechz_min_round_fq_solo` = 4,
/// `mechz_max_round_fq_solo` = 6 exclusive).
pub const SOLO_ROUND_GAP_MIN: u32 = 4;
pub const SOLO_ROUND_GAP_MAX: u32 = 5;
/// Seconds from the lightning/fog strike that announces arrival to touchdown
/// (matching the hounds' 1.5 s strike), followed by the arrival roar.
pub const STRIKE_SECONDS: f32 = 1.5;
pub const ARRIVAL_ROAR_SECONDS: f32 = 2.0;

/// An appearance the schedule has decided on.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Arrival {
    /// Seconds after the round starts.
    pub delay: f32,
    /// Full health for this appearance.
    pub health: f32,
    /// Appearance index in this match, starting at 1.
    pub nth: u32,
}

/// Which rounds bring The Big Cat (`mechz_round_tracker`).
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

    /// The round of the next scheduled appearance.
    pub fn next_round(&self) -> u32 {
        self.next_round
    }

    /// Appearances triggered so far.
    pub fn appearances(&self) -> u32 {
        self.appearances
    }

    /// Call as `round` starts, with `players` in the match and whether a Big
    /// Cat from an earlier round is still `alive`. Returns the arrival this
    /// round brings, if any.
    pub fn round_started(&mut self, round: u32, players: u32, alive: bool) -> Option<Arrival> {
        if self.next_round > round {
            return None;
        }
        if alive {
            // One boss at a time: defer by one round (`level.next_mechz_round++`).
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

/// Seconds into `round` before The Big Cat arrives: 10 to 15.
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
// Health, fur armour, and head/eyes weak spot.

/// Health at the first appearance, and increment per later appearance
/// (`mechz_base_health`, `mechz_health_increase` in `_zm_ai_mechz.gsc`).
pub const BASE_HEALTH: f32 = 5000.0;
pub const HEALTH_PER_APPEARANCE: f32 = 1000.0;
/// Cap before player scaling (22,500 in `mechz_health_increases`).
pub const MAX_HEALTH_CAP: f32 = 22_500.0;
/// Each player's share of the health multiplier when more than one plays.
pub const HEALTH_PER_PLAYER: f32 = 0.75;

/// Player-count multiplier on health: 1.0 solo, 0.75 per player in co-op.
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

/// Share of weapon damage the fur-armoured body takes (`mechz_damage_percent`).
pub const ARMOUR_SHARE: f32 = 0.1;
/// Shotguns deal 1.5× damage (`mechz_shotgun_damage_mod`).
pub const SHOTGUN_FACTOR: f32 = 1.5;
/// Explosives deal at least half damage (`is_explosive_damage`).
pub const EXPLOSIVE_MIN_SHARE: f32 = 0.5;
/// Tiny hits of 10 or less pass through in full (Panzer small-damage floor).
pub const FULL_DAMAGE_AT_MOST: f32 = 10.0;
/// Share of max health that must go into the head's fur mask to tear it away
/// (`mechz_helmet_health_percentage`).
pub const MASK_SHARE: f32 = 0.1;
/// Exposed head multiplier under Insta-Kill (`n_mechz_headshot_modifier`).
pub const INSTA_KILL_HEAD_FACTOR: f32 = 2.0;
/// Health tiers for shedding clumps of matted fur (`num_tiers` = 7 -> 6 clumps).
pub const FUR_TIERS: u32 = 7;

/// Where a shot struck The Big Cat.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Zone {
    Body,
    /// The head/eyes weak spot, shielded by the fur mask until torn away.
    Head,
}

impl Zone {
    /// Maps a simulation [`HitZone`] to the boss's weak-spot or body zone.
    pub fn from_hitbox(zone: HitZone) -> Self {
        match zone {
            HitZone::Head => Zone::Head,
            HitZone::Chest | HitZone::Stomach | HitZone::Arm | HitZone::Leg => Zone::Body,
        }
    }
}

/// Damage class of an incoming hit.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Source {
    Bullet,
    Shotgun,
    Explosive,
    Melee,
}

/// One incoming hit on The Big Cat.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Hit {
    pub damage: f32,
    pub zone: Zone,
    pub source: Source,
    /// Insta-Kill power-up is active for the attacker.
    pub insta_kill: bool,
}

/// Result of applying a [`Hit`].
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Wound {
    /// Actual health removed.
    pub dealt: f32,
    /// Hit landed on the exposed head/eyes weak spot (play spark/crunch VFX & audio).
    pub weak_spot: bool,
    /// Hit tore off the fur mask (award [`MASK_POINTS`], stagger, burst fur).
    pub mask_torn: bool,
    /// Clumps of matted fur shed by this hit.
    pub shed: u32,
    /// Hit killed The Big Cat.
    pub killed: bool,
}

/// The Big Cat's health pool and fur mask armour.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Health {
    pub health: f32,
    pub max: f32,
    /// Damage absorbed into the fur mask so far.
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

    /// True while the matted fur mask still shields the head/eyes weak spot.
    pub fn masked(&self) -> bool {
        self.masked
    }

    /// Remaining share of the fur mask (1.0 intact, 0.0 torn away), for the HUD.
    pub fn mask_fraction(&self) -> f32 {
        if !self.masked || self.max <= 0.0 {
            return 0.0;
        }
        let threshold = self.max * MASK_SHARE;
        if threshold <= 0.0 {
            return 0.0;
        }
        (1.0 - self.mask_damage / threshold).clamp(0.0, 1.0)
    }

    pub fn alive(&self) -> bool {
        self.health > 0.0
    }

    /// Remaining health fraction (0..1), for the HUD boss bar.
    pub fn fraction(&self) -> f32 {
        if self.max <= 0.0 {
            0.0
        } else {
            (self.health / self.max).clamp(0.0, 1.0)
        }
    }

    /// Clumps of matted fur still attached (6 at full health, 0 near death).
    pub fn fur_left(&self) -> u32 {
        tier(self.health, self.max).saturating_sub(1)
    }

    /// Applies `hit` following `mechz_damage_override`.
    pub fn take(&mut self, hit: Hit) -> Wound {
        if !self.alive() || hit.damage <= 0.0 {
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
        // Dying sheds nothing beyond what remained on the body.
        wound.shed = before.saturating_sub(after.max(1));
        wound.dealt = dealt;
        wound
    }
}

/// Health tier of `health` out of `max`: [`FUR_TIERS`] at full, 0 when dead.
fn tier(health: f32, max: f32) -> u32 {
    if max <= 0.0 || health <= 0.0 {
        return 0;
    }
    let t = (FUR_TIERS as f32 * health / max).ceil() as u32;
    t.clamp(1, FUR_TIERS)
}

// ---------------------------------------------------------------------------
// Rewards.

/// Points to the player who delivers the killing blow (`mechz_points_for_killer`).
pub const KILLER_POINTS: u32 = 250;
/// Points to every player on the team, killer included (`mechz_points_for_team`).
pub const TEAM_POINTS: u32 = 500;
/// Points for tearing the fur mask off (`mechz_points_for_helmet`).
pub const MASK_POINTS: u32 = 100;
/// Power-up key dropped where The Big Cat dies.
pub const DROP: &str = "max_ammo";

/// Total points a player earns on the kill (750 for killer, 500 for teammates).
pub fn kill_points(killer: bool) -> u32 {
    TEAM_POINTS + if killer { KILLER_POINTS } else { 0 }
}

// ---------------------------------------------------------------------------
// Dimensions, hitboxes, and locomotion.

/// Shoulder height and nose-to-rump length (metres).
pub const SHOULDER_HEIGHT: f32 = 3.8;
pub const BODY_LENGTH: f32 = 7.0;
/// Ground collision radius (metres).
pub const BODY_RADIUS: f32 = 1.6;
/// Ground speeds (m/s): slower than a player's 5.0 m/s walk and 7.4 m/s sprint
/// so a sprinting player can always create space.
pub const WALK_SPEED: f32 = 3.2;
pub const RUN_SPEED: f32 = 6.6;
/// Sprint hysteresis thresholds (`mechz_dist_for_sprint` 360 units -> 9.1 m,
/// `mechz_dist_for_stop_sprint` 240 units -> 6.1 m).
pub const RUN_FROM: f32 = 9.1;
pub const WALK_WITHIN: f32 = 6.1;
/// Turn rate (radians/second): deliberate so players can flank around it.
pub const TURN_RATE: f32 = 2.2;
/// Front attack cone half-angle cosine (cos 45 deg, `mechz_half_front_arc`).
pub const FRONT_ARC_COS: f32 = core::f32::consts::FRAC_1_SQRT_2;
/// Seconds to smash every board from a window in one heavy blow (Brutus style).
pub const SMASH_SECONDS: f32 = 0.9;
/// Distance from a boarded window at which The Big Cat stops to smash it.
pub const BARRIER_REACH: f32 = 2.8;

/// Hitbox pose for The Big Cat at `feet`, facing `yaw`
/// ([`crate::hitbox::big_cat_hitboxes`]).
pub fn hitbox_pose(feet: Vec3, yaw: f32) -> HitboxPose {
    HitboxPose {
        activity: Activity {
            big_cat: true,
            ..Activity::default()
        },
        ..HitboxPose::new(feet, yaw, 0.0, Stance::Standing)
    }
}

/// Flat unit forward vector (-Z at yaw 0, matching `movement::basis_from_yaw`).
pub fn forward_from_yaw(yaw: f32) -> Vec3 {
    let (s, c) = fmath::sin_cos(yaw);
    Vec3::new(-s, 0.0, -c)
}

/// Yaw (radians, 0 facing -Z) pointing along horizontal `direction`.
pub fn yaw_of(direction: Vec3) -> f32 {
    fmath::atan2(-direction.x, -direction.z)
}

/// Wraps an angle in radians to `[-PI, PI]`.
fn wrap_angle(angle: f32) -> f32 {
    let tau = core::f32::consts::TAU;
    (angle + core::f32::consts::PI).rem_euclid(tau) - core::f32::consts::PI
}

/// Turns `current` yaw toward `target` yaw by at most `TURN_RATE * dt`.
pub fn turn_toward(current: f32, target: f32, dt: f32) -> f32 {
    let delta = wrap_angle(target - current);
    let step = TURN_RATE * dt.max(0.0);
    if delta.abs() <= step {
        wrap_angle(target)
    } else {
        wrap_angle(current + delta.signum() * step)
    }
}

/// Gait state and ground speed after `running`, with target `distance` away.
pub fn gait(running: bool, distance: f32) -> (bool, f32) {
    let running = if running {
        distance > WALK_WITHIN
    } else {
        distance > RUN_FROM
    };
    (running, if running { RUN_SPEED } else { WALK_SPEED })
}

/// True if `to_target` (from the boss) lies within its 45° front arc when
/// facing `facing` (both flattened to XZ).
pub fn in_front(facing: Vec3, to_target: Vec3) -> bool {
    let f = Vec3::new(facing.x, 0.0, facing.z).normalize_or_zero();
    let t = Vec3::new(to_target.x, 0.0, to_target.z).normalize_or_zero();
    f.dot(t) >= FRONT_ARC_COS
}

// ---------------------------------------------------------------------------
// Attacks, telegraphs, and geometry checks.

/// One of The Big Cat's telegraphed attacks.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum Move {
    /// Heavy forepaw swipe across its front, preceded by a hiss.
    Swipe,
    /// Ranged pounce onto a player, preceded by a crouch windup.
    Pounce,
    /// Crowd-control yowl that slows nearby players.
    Roar,
}

/// Phase timings of a [`Move`] (seconds): telegraph windup, active strike,
/// recovery, and per-move cooldown from strike start.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Timing {
    pub windup: f32,
    pub act: f32,
    pub recover: f32,
    pub cooldown: f32,
}

impl Move {
    pub const ALL: [Move; 3] = [Move::Swipe, Move::Pounce, Move::Roar];

    pub fn index(self) -> usize {
        self as usize
    }

    pub fn key(self) -> &'static str {
        match self {
            Move::Swipe => "swipe",
            Move::Pounce => "pounce",
            Move::Roar => "roar",
        }
    }

    pub fn timing(self) -> Timing {
        match self {
            // Forepaw draws back with a hiss over 0.7 s: player can sidestep.
            Move::Swipe => Timing {
                windup: 0.7,
                act: 0.25,
                recover: 0.6,
                cooldown: 2.0,
            },
            // Low crouch telegraph before leaping across the room.
            Move::Pounce => Timing {
                windup: 1.1,
                act: POUNCE_FLIGHT,
                recover: 1.0,
                cooldown: 7.0,
            },
            // Rears up and inhales, then unleashes a slowing yowl.
            Move::Roar => Timing {
                windup: 0.8,
                act: 1.4,
                recover: 0.4,
                cooldown: 14.0,
            },
        }
    }
}

/// Paw swipe reach (metres) and half-angle cosine (60° each side of nose).
pub const SWIPE_REACH: f32 = 5.0;
pub const SWIPE_ARC_COS: f32 = 0.5;
/// Share of a player's full health the swipe takes (`meleedamage` 75 of 100).
pub const SWIPE_SHARE: f32 = 0.75;
/// Knockback impulse from a paw swipe (m/s outward and upward).
pub const SWIPE_KNOCKBACK: f32 = 9.0;
pub const SWIPE_KNOCKUP: f32 = 3.5;

/// Pounce initiation range (metres).
pub const POUNCE_MIN: f32 = 8.0;
pub const POUNCE_MAX: f32 = 18.0;
/// Pounce flight time (seconds) and parabolic apex height (metres).
pub const POUNCE_FLIGHT: f32 = 0.8;
pub const POUNCE_APEX: f32 = 4.0;
/// Pounce landing AoE radius (metres), damage share, and knockback speed.
pub const POUNCE_RADIUS: f32 = 3.5;
pub const POUNCE_SHARE: f32 = 0.5;
pub const POUNCE_KNOCKBACK: f32 = 7.0;
pub const POUNCE_KNOCKUP: f32 = 2.5;

/// Yowl AoE radius (metres), movement speed factor, and duration (seconds,
/// matching Brutus's `player_teargas_duration`).
pub const ROAR_RADIUS: f32 = 9.0;
pub const ROAR_SLOW: f32 = 0.5;
pub const ROAR_SLOW_SECONDS: f32 = 2.0;

/// Stagger duration when the fur mask tears off, and flinch duration when a
/// fur clump sheds. Either cancels an in-progress telegraph windup.
pub const STAGGER_SECONDS: f32 = 1.6;
pub const FLINCH_SECONDS: f32 = 0.5;
/// Duration of the death collapse before removing the corpse.
pub const DEATH_SECONDS: f32 = 4.0;
/// Seconds a lone player can linger nearby before it yowls at them anyway.
pub const LONE_ROAR_SECONDS: f32 = 18.0;

/// Damage `share` of a player's full health, Bulwark-adjusted as hounds' bites
/// are (a Bulwark player has 2.5× health; hit magnitude in points stays equal).
pub fn player_damage(share: f32, max_health: f32, bulwark: bool) -> f32 {
    if bulwark {
        max_health * share / 2.5
    } else {
        max_health * share
    }
}

/// True if a player at `target_pos` is hit by a paw swipe from `boss_pos`
/// facing `boss_yaw`.
pub fn swipe_hits(boss_pos: Vec3, boss_yaw: f32, target_pos: Vec3) -> bool {
    let d = Vec3::new(target_pos.x - boss_pos.x, 0.0, target_pos.z - boss_pos.z);
    let dist = d.length();
    if dist > SWIPE_REACH || (target_pos.y - boss_pos.y).abs() > SHOULDER_HEIGHT {
        return false;
    }
    if dist < 1e-3 {
        return true;
    }
    let forward = forward_from_yaw(boss_yaw);
    forward.dot(d / dist) >= SWIPE_ARC_COS
}

/// Knockback velocity applied to a player struck by a paw swipe.
pub fn swipe_knockback(boss_pos: Vec3, target_pos: Vec3) -> Vec3 {
    let flat = Vec3::new(target_pos.x - boss_pos.x, 0.0, target_pos.z - boss_pos.z);
    let dir = flat.normalize_or_zero();
    let dir = if dir.length_squared() < 1e-4 {
        Vec3::NEG_Z
    } else {
        dir
    };
    dir * SWIPE_KNOCKBACK + Vec3::Y * SWIPE_KNOCKUP
}

/// Parabolic pounce position `t` (0..1) from `from` to `to`, rising
/// [`POUNCE_APEX`] above the linear chord.
pub fn pounce_position(from: Vec3, to: Vec3, t: f32) -> Vec3 {
    let t = t.clamp(0.0, 1.0);
    let flat = from + (to - from) * t;
    flat + Vec3::Y * (4.0 * POUNCE_APEX * t * (1.0 - t))
}

/// Target landing point of a pounce aimed at `target` from `from`: stops
/// [`BODY_RADIUS`] short so the forepaws land on the player, clamped to
/// [`POUNCE_MAX`].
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

/// True if a player at `target_pos` is caught in the pounce landing shock.
pub fn pounce_hits(landing: Vec3, target_pos: Vec3) -> bool {
    let d = Vec3::new(target_pos.x - landing.x, 0.0, target_pos.z - landing.z);
    d.length() <= POUNCE_RADIUS && (target_pos.y - landing.y).abs() <= 2.5
}

/// Knockback velocity applied to a player caught by a pounce landing.
pub fn pounce_knockback(landing: Vec3, target_pos: Vec3) -> Vec3 {
    let flat = Vec3::new(target_pos.x - landing.x, 0.0, target_pos.z - landing.z);
    let dir = flat.normalize_or_zero();
    let dir = if dir.length_squared() < 1e-4 {
        Vec3::NEG_Z
    } else {
        dir
    };
    dir * POUNCE_KNOCKBACK + Vec3::Y * POUNCE_KNOCKUP
}

/// True if a player at `target_pos` is slowed by a yowl from `boss_pos`.
pub fn roar_hits(boss_pos: Vec3, target_pos: Vec3) -> bool {
    let d = Vec3::new(target_pos.x - boss_pos.x, 0.0, target_pos.z - boss_pos.z);
    d.length() <= ROAR_RADIUS && (target_pos.y - boss_pos.y).abs() <= SHOULDER_HEIGHT + 1.0
}

// ---------------------------------------------------------------------------
// State machine.

/// Compact action code carried in snapshots so clients drive the exact
/// animation, telegraph sound, and VFX without guessing.
#[repr(u8)]
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Hash)]
pub enum Action {
    #[default]
    Arriving = 0,
    ArrivalRoar = 1,
    Idle = 2,
    Walk = 3,
    Run = 4,
    SwipeWindup = 5,
    SwipeAct = 6,
    PounceWindup = 7,
    PounceFlight = 8,
    RoarWindup = 9,
    RoarAct = 10,
    Smash = 11,
    Reeling = 12,
    Dying = 13,
    Dead = 14,
}

impl Action {
    pub fn from_u8(v: u8) -> Self {
        match v {
            0 => Action::Arriving,
            1 => Action::ArrivalRoar,
            2 => Action::Idle,
            3 => Action::Walk,
            4 => Action::Run,
            5 => Action::SwipeWindup,
            6 => Action::SwipeAct,
            7 => Action::PounceWindup,
            8 => Action::PounceFlight,
            9 => Action::RoarWindup,
            10 => Action::RoarAct,
            11 => Action::Smash,
            12 => Action::Reeling,
            13 => Action::Dying,
            _ => Action::Dead,
        }
    }
}

/// World observations supplied to [`Brain::step`] each tick.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Senses {
    /// Flat distance to current target, or `None` if no target stands.
    pub distance: Option<f32>,
    /// Target lies within the 45° front arc.
    pub in_front: bool,
    /// Unobstructed line of sight to the target (required for pounce).
    pub line_of_sight: bool,
    /// Standing players within [`ROAR_RADIUS`].
    pub near: u32,
    /// A boarded window barrier is directly blocking its path (within [`BARRIER_REACH`]).
    pub at_barrier: bool,
}

/// Internal boss state.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum State {
    /// Arriving: lightning/fog strike (`t < STRIKE_SECONDS`), then arrival roar.
    Arriving { t: f32 },
    /// Following its target.
    Chase,
    /// Smashing every board off a blocking window barrier.
    Smashing { t: f32 },
    /// Telegraphing `mv`.
    Windup { mv: Move, t: f32 },
    /// Executing `mv`.
    Acting { mv: Move, t: f32 },
    /// Post-attack recovery.
    Recover { mv: Move, t: f32 },
    /// Staggered/flinching for `left` seconds.
    Reeling { left: f32 },
    /// Playing death collapse.
    Dying { t: f32 },
    /// Collapsed and gone.
    Dead,
}

/// Discrete events emitted by [`Brain::step`] and [`Brain::interrupted`].
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Event {
    /// Touched down after the arrival strike (dust burst, camera shake).
    Landed,
    /// Arrival roar started (roar audio, arrival sting, map light flicker).
    Announced,
    /// Started smashing a boarded window barrier.
    BarrierSmashStarted,
    /// Finished smashing the window barrier (tear all boards off, play smash wood).
    BarrierSmashed,
    /// Started telegraphing `Move` (hiss for swipe, crouch/growl for pounce, rear for roar).
    Telegraph(Move),
    /// Telegraph finished: execute `Move` now.
    Strike(Move),
    /// Pounce touched down (AoE damage + knockback + dust burst + camera shake).
    PounceLanded,
    /// A flinch or mask-tear stagger cancelled a telegraphed move.
    Interrupted(Move),
    /// Returned to chasing.
    Ready,
    /// Death collapse finished; despawn body.
    Gone,
}

/// The Big Cat's deterministic behaviour state machine.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Brain {
    pub state: State,
    /// Remaining cooldown seconds per [`Move::index`].
    cooldowns: [f32; 3],
    /// Seconds since last roar, to yowl at a lone player periodically.
    since_roar: f32,
    running: bool,
}

impl Default for Brain {
    fn default() -> Self {
        Self::new()
    }
}

impl Brain {
    pub fn new() -> Self {
        Self {
            state: State::Arriving { t: 0.0 },
            // Brief grace period before first pounce; roar starts on cooldown
            // since arrival already roars.
            cooldowns: [0.0, 3.0, Move::Roar.timing().cooldown],
            since_roar: 0.0,
            running: false,
        }
    }

    /// True once the initial lightning strike has landed and the boss is
    /// physically present on the map.
    pub fn landed(&self) -> bool {
        !matches!(self.state, State::Arriving { t } if t < STRIKE_SECONDS)
    }

    /// True while alive and physically landed (can be hit by weapons).
    pub fn targetable(&self) -> bool {
        self.landed() && self.alive()
    }

    /// True while it should hold position (anything other than chasing; pounce
    /// flight moves along [`pounce_position`]).
    pub fn rooted(&self) -> bool {
        !matches!(self.state, State::Chase)
    }

    /// True while in its running gait.
    pub fn running(&self) -> bool {
        self.running
    }

    /// Ground speed in the chase, else 0.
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

    /// The attack move currently in windup, active, or recovery, if any.
    pub fn current(&self) -> Option<Move> {
        match self.state {
            State::Windup { mv, .. } | State::Acting { mv, .. } | State::Recover { mv, .. } => {
                Some(mv)
            }
            _ => None,
        }
    }

    /// Normalized progress `0..=1` through a pounce flight, if currently airborne.
    pub fn pounce_progress(&self) -> Option<f32> {
        match self.state {
            State::Acting {
                mv: Move::Pounce,
                t,
            } => Some((t / POUNCE_FLIGHT).clamp(0.0, 1.0)),
            _ => None,
        }
    }

    /// Snapshot-ready [`Action`] describing the current pose/phase.
    pub fn action(&self, moving: bool) -> Action {
        match self.state {
            State::Arriving { t } if t < STRIKE_SECONDS => Action::Arriving,
            State::Arriving { .. } => Action::ArrivalRoar,
            State::Chase => {
                if !moving {
                    Action::Idle
                } else if self.running {
                    Action::Run
                } else {
                    Action::Walk
                }
            }
            State::Smashing { .. } => Action::Smash,
            State::Windup { mv, .. } => match mv {
                Move::Swipe => Action::SwipeWindup,
                Move::Pounce => Action::PounceWindup,
                Move::Roar => Action::RoarWindup,
            },
            State::Acting { mv, .. } => match mv {
                Move::Swipe => Action::SwipeAct,
                Move::Pounce => Action::PounceFlight,
                Move::Roar => Action::RoarAct,
            },
            State::Recover { .. } => Action::Idle,
            State::Reeling { .. } => Action::Reeling,
            State::Dying { .. } => Action::Dying,
            State::Dead => Action::Dead,
        }
    }

    /// Reacts to a [`Wound`]: tearing the fur mask staggers it, shedding a fur
    /// clump flinches it, and death triggers collapse. Returns the move whose
    /// telegraph was interrupted, if any.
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
            // A telegraph is cut short; an active strike/leap finishes.
            State::Windup { mv, .. } => {
                self.state = State::Reeling { left: reel };
                Some(mv)
            }
            State::Chase | State::Recover { .. } | State::Smashing { .. } => {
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

    /// Picks the next attack move given `senses`, if ready and in range.
    fn choose(&self, s: &Senses) -> Option<Move> {
        let d = s.distance?;
        let ready = |m: Move| self.cooldowns[m.index()] <= 0.0;
        if !s.in_front {
            // Still yowls at a crowd flanking behind it.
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
        None
    }

    /// Advances the brain by `dt` seconds and appends discrete [`Event`]s.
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
                if senses.at_barrier {
                    events.push(Event::BarrierSmashStarted);
                    State::Smashing { t: 0.0 }
                } else {
                    match self.choose(senses) {
                        Some(mv) => {
                            events.push(Event::Telegraph(mv));
                            State::Windup { mv, t: 0.0 }
                        }
                        None => State::Chase,
                    }
                }
            }
            State::Smashing { t } => {
                let next = t + dt;
                if next >= SMASH_SECONDS {
                    events.push(Event::BarrierSmashed);
                    events.push(Event::Ready);
                    State::Chase
                } else {
                    State::Smashing { t: next }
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

    /// Records that a flinch cancelled `mv` (returned by [`Self::wounded`]),
    /// putting `mv` on half cooldown and emitting [`Event::Interrupted`].
    pub fn interrupted(&mut self, mv: Move, events: &mut Vec<Event>) {
        self.cooldowns[mv.index()] = self.cooldowns[mv.index()].max(mv.timing().cooldown * 0.5);
        events.push(Event::Interrupted(mv));
    }
}

// ---------------------------------------------------------------------------
// The fight: one Big Cat on the server.

/// What the server tells a [`Fight`] about the world each tick.
#[derive(Clone, Copy, Debug)]
pub struct Surroundings<'a> {
    /// Standing players; downed and dead ones are left out.
    pub prey: &'a [Prey],
    /// The map's window barriers, in the server's order.
    pub windows: &'a [Window],
}

/// What a step of the [`Fight`] did that the server acts on.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Outcome {
    /// A [`Brain`] event, for clients' cues.
    Cue(Event),
    /// A paw swipe or a pounce's landing caught `player`: `share` of a
    /// player's full health ([`player_damage`]), thrown at `knockback` (m/s).
    Mauled {
        player: u8,
        mv: Move,
        share: f32,
        knockback: Vec3,
    },
    /// The yowl caught `player`: [`ROAR_SLOW`] speed for [`ROAR_SLOW_SECONDS`].
    Slowed { player: u8 },
    /// Every board came off window `window` in one blow.
    Smashed { window: usize },
}

/// One step of the [`Fight`]: how the body moves and what happened.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Step {
    /// Horizontal velocity to walk at (m/s).
    pub velocity: Vec3,
    /// In the air on a pounce: the body is placed here, not walked.
    pub leap: Option<Vec3>,
    pub outcomes: Vec<Outcome>,
}

/// One Big Cat on the server: its [`Brain`], its [`Health`], where it faces,
/// who it hunts, and its pounce in flight. The server moves the body and
/// acts on the [`Outcome`]s; everything decided here is engine-free.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Fight {
    pub brain: Brain,
    pub health: Health,
    /// Facing (radians, 0 faces -Z).
    pub yaw: f32,
    /// Its appearance in this game, from 1.
    pub nth: u32,
    /// The player it hunts now.
    pub target: Option<u8>,
    /// A pounce in the air: from, to.
    leap: Option<(Vec3, Vec3)>,
    /// The window it is smashing.
    smashing: Option<usize>,
}

impl Fight {
    pub fn new(arrival: Arrival, yaw: f32) -> Self {
        Self {
            brain: Brain::new(),
            health: Health::new(arrival.health),
            yaw,
            nth: arrival.nth,
            target: None,
            leap: None,
            smashing: None,
        }
    }

    /// Whether shots, knives, and blasts can reach it: landed and alive.
    pub fn targetable(&self) -> bool {
        self.brain.targetable() && self.health.alive()
    }

    /// Its action for snapshots; `moving` is whether its body moves.
    pub fn action(&self, moving: bool) -> Action {
        self.brain.action(moving)
    }

    /// Gone: the death collapse has played out.
    pub fn gone(&self) -> bool {
        self.brain.state == State::Dead
    }

    /// Advances the fight by `dt` from feet `at`. `steer` turns the hunted
    /// player's position into the point to walk to (the chase's steering
    /// target: a gate when stuck, or a path planner's next corner);
    /// `line_of_sight` says whether nothing stands between two points, for
    /// the pounce.
    pub fn step(
        &mut self,
        at: Vec3,
        world: &Surroundings,
        mut steer: impl FnMut(Vec3) -> Vec3,
        line_of_sight: impl Fn(Vec3, Vec3) -> bool,
        dt: f32,
    ) -> Step {
        let mut step = Step::default();
        let target = crate::zombies::chase::nearest(at, world.prey);
        self.target = target.map(|p| p.id);
        let forward = forward_from_yaw(self.yaw);
        let distance = target.map(|p| crate::zombies::flat_distance(at, p.position));
        let near = world
            .prey
            .iter()
            .filter(|p| roar_hits(at, p.position))
            .count() as u32;
        let barrier = (self.brain.state == State::Chase)
            .then(|| {
                world
                    .windows
                    .iter()
                    .enumerate()
                    .filter(|(_, w)| w.boards > 0)
                    .map(|(i, w)| (i, crate::zombies::flat_distance(at, w.position)))
                    .filter(|(_, d)| *d <= BARRIER_REACH)
                    .min_by(|a, b| a.1.total_cmp(&b.1))
                    .map(|(i, _)| i)
            })
            .flatten();
        let in_range = distance.is_some_and(|d| (POUNCE_MIN..=POUNCE_MAX).contains(&d));
        let senses = Senses {
            distance,
            in_front: target.is_some_and(|p| in_front(forward, p.position - at)),
            line_of_sight: in_range
                && target
                    .is_some_and(|p| line_of_sight(at + Vec3::Y * 2.5, p.position + Vec3::Y * 1.2)),
            near,
            at_barrier: barrier.is_some(),
        };
        let mut events = Vec::new();
        self.brain.step(&senses, dt, &mut events);
        for event in &events {
            match *event {
                Event::BarrierSmashStarted => self.smashing = barrier,
                Event::BarrierSmashed => {
                    if let Some(window) = self.smashing.take() {
                        step.outcomes.push(Outcome::Smashed { window });
                    }
                }
                Event::Strike(Move::Swipe) => {
                    for p in world.prey {
                        if swipe_hits(at, self.yaw, p.position) {
                            step.outcomes.push(Outcome::Mauled {
                                player: p.id,
                                mv: Move::Swipe,
                                share: SWIPE_SHARE,
                                knockback: swipe_knockback(at, p.position),
                            });
                        }
                    }
                }
                Event::Strike(Move::Pounce) => {
                    let to = target.map_or(at, |p| pounce_landing(at, p.position));
                    self.leap = Some((at, to));
                }
                Event::PounceLanded => {
                    let landing = self.leap.take().map_or(at, |(_, to)| to);
                    for p in world.prey {
                        if pounce_hits(landing, p.position) {
                            step.outcomes.push(Outcome::Mauled {
                                player: p.id,
                                mv: Move::Pounce,
                                share: POUNCE_SHARE,
                                knockback: pounce_knockback(landing, p.position),
                            });
                        }
                    }
                    step.leap = Some(landing);
                }
                Event::Strike(Move::Roar) => {
                    for p in world.prey {
                        if roar_hits(at, p.position) {
                            step.outcomes.push(Outcome::Slowed { player: p.id });
                        }
                    }
                }
                _ => {}
            }
            step.outcomes.push(Outcome::Cue(*event));
        }
        if let (Some((from, to)), Some(t)) = (self.leap, self.brain.pounce_progress()) {
            step.leap = Some(pounce_position(from, to, t));
            return step;
        }
        if !matches!(self.brain.state, State::Smashing { .. }) {
            self.smashing = None;
        }
        let Some(target) = target else {
            return step;
        };
        // It turns to its prey while it hunts and while it telegraphs (slowly
        // enough to sidestep); a strike under way keeps its line.
        let turning = matches!(self.brain.state, State::Chase | State::Windup { .. });
        let goal = if self.brain.state == State::Chase {
            steer(target.position)
        } else {
            target.position
        };
        let to_goal = Vec3::new(goal.x - at.x, 0.0, goal.z - at.z);
        if turning && to_goal.length_squared() > 1e-4 {
            self.yaw = turn_toward(self.yaw, yaw_of(to_goal), dt);
        }
        let speed = self.brain.speed();
        // Stand to swipe rather than push into the player.
        let close = distance.is_some_and(|d| d <= SWIPE_REACH * 0.7);
        if speed > 0.0 && !close && to_goal.length_squared() > 1e-4 {
            // Walk the way it faces, so it swings wide round corners as a
            // big animal does, but never away from its goal.
            let facing = forward_from_yaw(self.yaw);
            let along = facing.dot(to_goal.normalize()).max(0.0);
            step.velocity = facing * speed * along;
        }
        step
    }

    /// Applies `hit`: the fur mask, the fur tiers, a stagger that cuts a
    /// telegraph short, and death. Interruptions are pushed to `outcomes`.
    pub fn hurt(&mut self, hit: Hit, outcomes: &mut Vec<Outcome>) -> Wound {
        if !self.targetable() {
            return Wound::default();
        }
        let wound = self.health.take(hit);
        if let Some(mv) = self.brain.wounded(&wound) {
            let mut events = Vec::new();
            self.brain.interrupted(mv, &mut events);
            outcomes.extend(events.into_iter().map(Outcome::Cue));
        }
        if wound.killed {
            self.leap = None;
        }
        wound
    }
}

/// Health on the wire: a share of full health in 1/255ths, never 0 while
/// alive.
pub fn health_to_u8(health: &Health) -> u8 {
    if !health.alive() {
        return 0;
    }
    ((health.fraction() * 255.0).round() as u8).max(1)
}

/// The fur mask on the wire: what is left of it in 1/255ths, 0 once torn.
pub fn mask_to_u8(health: &Health) -> u8 {
    if !health.masked() {
        return 0;
    }
    ((health.mask_fraction() * 255.0).round() as u8).max(1)
}

/// Clumps of fur still on a cat at `fraction` of its health (6 at full),
/// for clients to shed one as the health bar crosses each seventh.
pub fn fur_left(fraction: f32) -> u32 {
    tier(fraction, 1.0).saturating_sub(1)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::hitbox;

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
        assert!((h.mask_fraction() - 1.0).abs() < 1e-6);
        let w = h.take(hit(100.0, Zone::Body, Source::Bullet));
        assert!((w.dealt - 10.0).abs() < 1e-4);
        assert!(!w.weak_spot);
        assert!((h.mask_fraction() - 1.0).abs() < 1e-6);
        // Masked head: a tenth, into the mask.
        let w = h.take(hit(100.0, Zone::Head, Source::Bullet));
        assert!((w.dealt - 10.0).abs() < 1e-4);
        assert!(h.masked());
        assert!(h.mask_fraction() < 1.0);
        // 500 into the mask (a tenth of 5000) tears it: 49 more 100s.
        let mut torn = 0;
        for _ in 0..60 {
            if h.take(hit(100.0, Zone::Head, Source::Bullet)).mask_torn {
                torn += 1;
                break;
            }
        }
        assert_eq!(torn, 1);
        assert!(!h.masked());
        assert_eq!(h.mask_fraction(), 0.0);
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
        assert_eq!(Zone::from_hitbox(HitZone::Head), Zone::Head);
        assert_eq!(Zone::from_hitbox(HitZone::Chest), Zone::Body);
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
            at_barrier: false,
        }
    }

    #[test]
    fn it_lands_announces_itself_then_hunts() {
        let mut b = Brain::new();
        assert!(!b.landed());
        assert!(!b.targetable());
        assert_eq!(b.action(false), Action::Arriving);
        let _ = run(&mut b, &Senses::default(), STRIKE_SECONDS + 0.1);
        assert!(b.landed());
        assert!(b.targetable());
        assert_eq!(b.action(false), Action::ArrivalRoar);
        let mut b2 = Brain::new();
        let e = run(
            &mut b2,
            &Senses::default(),
            STRIKE_SECONDS + ARRIVAL_ROAR_SECONDS + 0.1,
        );
        assert_eq!(&e[..3], &[Event::Landed, Event::Announced, Event::Ready]);
        assert_eq!(b2.state, State::Chase);
        assert!(!b2.rooted());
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
        assert_eq!(b.action(false), Action::SwipeWindup);
        let e = run(&mut b, &close(3.0), 0.6);
        assert!(!e.contains(&Event::Strike(Move::Swipe)), "0.7 s to dodge");
        let e = run(&mut b, &close(3.0), 0.15);
        assert!(e.contains(&Event::Strike(Move::Swipe)));
        assert_eq!(b.action(false), Action::SwipeAct);
        assert!(b.rooted());
    }

    #[test]
    fn it_pounces_at_range_and_lands() {
        let mut b = Brain {
            state: State::Chase,
            cooldowns: [0.0; 3],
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
    fn it_roars_at_a_crowd_and_smashes_barriers() {
        let mut b = Brain {
            state: State::Chase,
            cooldowns: [0.0; 3],
            ..Brain::new()
        };
        let crowd = Senses {
            near: 3,
            ..close(7.0)
        };
        let mut e = Vec::new();
        b.step(&crowd, DT, &mut e);
        assert_eq!(e, vec![Event::Telegraph(Move::Roar)]);
        assert_eq!(b.action(false), Action::RoarWindup);

        // Smashes a blocking window barrier in SMASH_SECONDS.
        let mut b = Brain {
            state: State::Chase,
            cooldowns: [0.0; 3],
            ..Brain::new()
        };
        let barrier = Senses {
            at_barrier: true,
            ..close(12.0)
        };
        let mut e = Vec::new();
        b.step(&barrier, DT, &mut e);
        assert_eq!(e, vec![Event::BarrierSmashStarted]);
        assert_eq!(b.action(false), Action::Smash);
        let e = run(&mut b, &close(12.0), SMASH_SECONDS + 0.05);
        assert!(e.contains(&Event::BarrierSmashed));
        assert!(e.contains(&Event::Ready));

        // No pounce without line of sight.
        let mut b = Brain {
            state: State::Chase,
            cooldowns: [0.0; 3],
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
        // No swipe at a lone player behind it.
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
        assert_eq!(b.action(false), Action::Reeling);
        let e = run(&mut b, &close(12.0), STAGGER_SECONDS + 0.05);
        assert!(e.contains(&Event::Ready));
        // An attack already in the air carries on.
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
        assert_eq!(b.action(false), Action::Dying);
        let e = run(&mut b, &close(3.0), DEATH_SECONDS + 0.05);
        assert_eq!(e, vec![Event::Gone]);
        assert_eq!(b.state, State::Dead);
        assert_eq!(b.action(false), Action::Dead);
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
    fn geometry_checks_for_swipe_pounce_roar_and_hitboxes() {
        let boss = Vec3::ZERO;
        // Facing -Z (yaw 0).
        assert!(swipe_hits(boss, 0.0, Vec3::new(0.0, 0.0, -4.0)));
        assert!(!swipe_hits(boss, 0.0, Vec3::new(0.0, 0.0, 4.0)));
        assert!(!swipe_hits(boss, 0.0, Vec3::new(0.0, 0.0, -6.0)));
        let kb = swipe_knockback(boss, Vec3::new(0.0, 0.0, -3.0));
        assert!((kb.z + SWIPE_KNOCKBACK).abs() < 1e-4);
        assert!((kb.y - SWIPE_KNOCKUP).abs() < 1e-4);

        let target = Vec3::new(0.0, 0.0, -12.0);
        let land = pounce_landing(boss, target);
        assert!((land.z + 12.0 - BODY_RADIUS).abs() < 1e-4);
        let top = pounce_position(boss, land, 0.5);
        assert!((top.y - POUNCE_APEX).abs() < 1e-4);
        assert_eq!(pounce_position(boss, land, 1.0), land);
        assert!(pounce_hits(land, target));
        assert!(!pounce_hits(land, Vec3::new(0.0, 0.0, -20.0)));
        let far = pounce_landing(boss, Vec3::new(40.0, 0.0, 0.0));
        assert!((far.x - POUNCE_MAX).abs() < 1e-4);

        assert!(roar_hits(boss, Vec3::new(5.0, 0.0, 5.0)));
        assert!(!roar_hits(boss, Vec3::new(10.0, 0.0, 0.0)));
        assert!(in_front(Vec3::NEG_Z, Vec3::new(0.5, 0.0, -1.0)));
        assert!(!in_front(Vec3::NEG_Z, Vec3::new(1.0, 0.0, -0.5)));

        // Hitboxes: the face weak spot is at ~3.5 m high, 3.5 m forward (-Z).
        let boxes = hitbox::hitboxes(&hitbox_pose(Vec3::ZERO, 0.0));
        let head_hit =
            hitbox::raycast(&boxes, Vec3::new(0.0, 3.65, -8.0), Vec3::Z, 20.0).expect("head ray");
        assert_eq!(head_hit.zone, HitZone::Head);
        let body_hit =
            hitbox::raycast(&boxes, Vec3::new(5.0, 3.0, 0.0), Vec3::NEG_X, 20.0).expect("body ray");
        assert_ne!(body_hit.zone, HitZone::Head);
    }

    #[test]
    fn its_hits_down_a_player_in_two_swipes() {
        let max = 100.0;
        assert_eq!(player_damage(SWIPE_SHARE, max, false), 75.0);
        assert_eq!(player_damage(SWIPE_SHARE, 250.0, true), 75.0);
        assert!(player_damage(SWIPE_SHARE, max, false) * 2.0 >= max);
    }

    #[test]
    fn simulation_is_deterministic_across_runs() {
        let simulate = |seed: u32| {
            let mut sched = Schedule::new(seed);
            let mut arrivals = Vec::new();
            for round in 1..=25 {
                if let Some(a) = sched.round_started(round, 1, false) {
                    arrivals.push((round, a));
                }
            }
            let first = arrivals[0].1;
            let mut health = Health::new(first.health);
            let mut brain = Brain::new();
            let mut yaw = 0.0_f32;
            let mut events = Vec::new();
            for tick in 0..400 {
                let d = if tick < 250 { 12.0 } else { 3.5 };
                let target_yaw = yaw_of(Vec3::new(fmath::sin(tick as f32 * 0.02), 0.0, -1.0));
                yaw = turn_toward(yaw, target_yaw, DT);
                let senses = Senses {
                    distance: Some(d),
                    in_front: true,
                    line_of_sight: true,
                    near: u32::from(d <= ROAR_RADIUS),
                    at_barrier: tick == 240,
                };
                brain.step(&senses, DT, &mut events);
                if tick % 15 == 0 && brain.targetable() {
                    let w = health.take(hit(600.0, Zone::Head, Source::Bullet));
                    if let Some(mv) = brain.wounded(&w) {
                        brain.interrupted(mv, &mut events);
                    }
                }
            }
            (arrivals, health, brain, yaw.to_bits(), events)
        };
        assert_eq!(simulate(0xBEEF_1234), simulate(0xBEEF_1234));
        assert_ne!(simulate(0xBEEF_1234).0, simulate(0xCAFE_5678).0);
    }

    fn arrived(players: u32) -> Fight {
        let mut fight = Fight::new(
            Arrival {
                delay: 10.0,
                health: max_health(0, players),
                nth: 1,
            },
            0.0,
        );
        // Through the strike and the arrival roar.
        let world = Surroundings {
            prey: &[],
            windows: &[],
        };
        for _ in 0..((STRIKE_SECONDS + ARRIVAL_ROAR_SECONDS) / DT) as usize + 2 {
            fight.step(Vec3::ZERO, &world, |t| t, |_, _| true, DT);
        }
        assert_eq!(fight.brain.state, State::Chase);
        fight
    }

    /// Steps `fight` standing at `at` for up to `seconds`, gathering outcomes.
    fn fight_for(
        fight: &mut Fight,
        at: Vec3,
        prey: &[Prey],
        windows: &[Window],
        seconds: f32,
    ) -> Vec<Outcome> {
        let world = Surroundings { prey, windows };
        let mut out = Vec::new();
        for _ in 0..(seconds / DT) as usize {
            out.extend(fight.step(at, &world, |t| t, |_, _| true, DT).outcomes);
        }
        out
    }

    #[test]
    fn the_fight_cannot_be_hurt_until_it_has_landed() {
        let mut fight = Fight::new(
            Arrival {
                delay: 10.0,
                health: 5000.0,
                nth: 1,
            },
            0.0,
        );
        let mut out = Vec::new();
        let w = fight.hurt(hit(500.0, Zone::Body, Source::Bullet), &mut out);
        assert_eq!(w, Wound::default());
        assert_eq!(fight.health.health, 5000.0);
        let world = Surroundings {
            prey: &[],
            windows: &[],
        };
        for _ in 0..(STRIKE_SECONDS / DT) as usize + 2 {
            fight.step(Vec3::ZERO, &world, |t| t, |_, _| true, DT);
        }
        assert!(fight.targetable());
        assert!(
            fight
                .hurt(hit(500.0, Zone::Body, Source::Bullet), &mut out)
                .dealt
                > 0.0
        );
    }

    #[test]
    fn a_swipe_mauls_the_player_in_front_and_throws_them_back() {
        let mut fight = arrived(1);
        let prey = [
            Prey {
                id: 3,
                position: Vec3::new(0.0, 0.0, -3.0),
            },
            // Behind it: out of the swipe's arc.
            Prey {
                id: 4,
                position: Vec3::new(0.0, 0.0, 3.0),
            },
        ];
        let out = fight_for(&mut fight, Vec3::ZERO, &prey, &[], 1.2);
        let mauled: Vec<_> = out
            .iter()
            .filter_map(|o| match *o {
                Outcome::Mauled {
                    player,
                    mv,
                    share,
                    knockback,
                } => Some((player, mv, share, knockback)),
                _ => None,
            })
            .collect();
        assert_eq!(mauled.len(), 1, "{out:?}");
        let (player, mv, share, knockback) = mauled[0];
        assert_eq!((player, mv, share), (3, Move::Swipe, SWIPE_SHARE));
        assert!(knockback.z < -SWIPE_KNOCKBACK * 0.9 && knockback.y > 0.0);
        assert!(out.contains(&Outcome::Cue(Event::Telegraph(Move::Swipe))));
        // The telegraph comes first.
        let telegraph = out
            .iter()
            .position(|o| *o == Outcome::Cue(Event::Telegraph(Move::Swipe)))
            .unwrap();
        let strike = out
            .iter()
            .position(|o| matches!(o, Outcome::Mauled { .. }))
            .unwrap();
        assert!(telegraph < strike);
    }

    #[test]
    fn the_yowl_slows_everyone_near() {
        let mut fight = arrived(2);
        // Two players flanking behind it, out of swipe reach: it yowls.
        let prey = [
            Prey {
                id: 1,
                position: Vec3::new(6.0, 0.0, 4.0),
            },
            Prey {
                id: 2,
                position: Vec3::new(-6.0, 0.0, 4.0),
            },
        ];
        // Off cooldown (it roared on arrival).
        let out = fight_for(&mut fight, Vec3::ZERO, &prey, &[], 15.5);
        let slowed: Vec<u8> = out
            .iter()
            .filter_map(|o| match o {
                Outcome::Slowed { player } => Some(*player),
                _ => None,
            })
            .collect();
        assert!(slowed.contains(&1) && slowed.contains(&2), "{out:?}");
    }

    #[test]
    fn it_smashes_every_board_off_a_window_it_passes() {
        let mut fight = arrived(1);
        let windows = [
            Window {
                position: Vec3::new(20.0, 0.0, 0.0),
                boards: 6,
                spots: None,
            },
            Window {
                position: Vec3::new(2.0, 0.0, 0.0),
                boards: 4,
                spots: None,
            },
        ];
        let prey = [Prey {
            id: 1,
            position: Vec3::new(0.0, 0.0, -30.0),
        }];
        let out = fight_for(&mut fight, Vec3::ZERO, &prey, &windows, SMASH_SECONDS + 0.1);
        assert!(out.contains(&Outcome::Smashed { window: 1 }), "{out:?}");
        assert!(!out.contains(&Outcome::Smashed { window: 0 }));
        // A bare window is left alone.
        let mut fight = arrived(1);
        let bare = [Window {
            position: Vec3::new(2.0, 0.0, 0.0),
            boards: 0,
            spots: None,
        }];
        let out = fight_for(&mut fight, Vec3::ZERO, &prey, &bare, 1.0);
        assert!(!out.iter().any(|o| matches!(o, Outcome::Smashed { .. })));
    }

    #[test]
    fn a_pounce_leaps_onto_the_player_and_lands_hard() {
        let mut fight = arrived(1);
        let prey = [Prey {
            id: 5,
            position: Vec3::new(0.0, 0.0, -12.0),
        }];
        let world = Surroundings {
            prey: &prey,
            windows: &[],
        };
        let mut at = Vec3::ZERO;
        let mut peak: f32 = 0.0;
        let mut out = Vec::new();
        for _ in 0..(4.5 / DT) as usize {
            let step = fight.step(at, &world, |t| t, |_, _| true, DT);
            if let Some(leap) = step.leap {
                at = leap;
                peak = peak.max(leap.y);
            }
            out.extend(step.outcomes);
            if out.iter().any(|o| matches!(o, Outcome::Mauled { .. })) {
                break;
            }
        }
        assert!(out.contains(&Outcome::Cue(Event::Telegraph(Move::Pounce))));
        assert!(peak > POUNCE_APEX * 0.9, "peak {peak}");
        assert!(
            out.iter().any(|o| matches!(
                o,
                Outcome::Mauled {
                    player: 5,
                    mv: Move::Pounce,
                    ..
                }
            )),
            "{out:?}"
        );
        assert!((at.z - (-12.0 + BODY_RADIUS)).abs() < 0.1, "{at:?}");
        // No line of sight, no pounce.
        let mut blind = arrived(1);
        let world = Surroundings {
            prey: &prey,
            windows: &[],
        };
        for _ in 0..(3.0 / DT) as usize {
            let step = blind.step(Vec3::ZERO, &world, |t| t, |_, _| false, DT);
            assert!(step.leap.is_none());
            assert!(
                !step
                    .outcomes
                    .contains(&Outcome::Cue(Event::Telegraph(Move::Pounce)))
            );
        }
    }

    #[test]
    fn it_walks_toward_its_steering_target_and_stands_to_swipe() {
        let mut fight = arrived(1);
        let prey = [Prey {
            id: 1,
            position: Vec3::new(0.0, 0.0, -30.0),
        }];
        let world = Surroundings {
            prey: &prey,
            windows: &[],
        };
        let step = fight.step(Vec3::ZERO, &world, |t| t, |_, _| false, DT);
        assert!(step.velocity.z < -WALK_SPEED * 0.9, "{:?}", step.velocity);
        // A gate off to the side: it turns toward it first.
        let gate = Vec3::new(10.0, 0.0, 0.0);
        let mut yaw_before = fight.yaw;
        for _ in 0..30 {
            fight.step(Vec3::ZERO, &world, |_| gate, |_, _| false, DT);
            assert!(fight.yaw <= yaw_before + 1e-6);
            yaw_before = fight.yaw;
        }
        assert!(fight.yaw < -0.5);
        // Close in: it stands.
        let close = [Prey {
            id: 1,
            position: Vec3::new(0.0, 0.0, -2.0),
        }];
        let mut fight = arrived(1);
        let world = Surroundings {
            prey: &close,
            windows: &[],
        };
        let step = fight.step(Vec3::ZERO, &world, |t| t, |_, _| false, DT);
        assert_eq!(step.velocity, Vec3::ZERO);
    }

    #[test]
    fn insta_kill_strips_the_fur_and_a_nuke_style_kill_is_not_possible() {
        let mut fight = arrived(1);
        let mut out = Vec::new();
        let w = fight.hurt(
            Hit {
                damage: 100.0,
                zone: Zone::Body,
                source: Source::Bullet,
                insta_kill: true,
            },
            &mut out,
        );
        // Full damage, not a kill: it is never killed outright.
        assert_eq!(w.dealt, 100.0);
        assert!(!w.killed);
        assert!(fight.health.alive());
    }

    #[test]
    fn health_and_mask_go_on_the_wire_in_255ths() {
        let mut h = Health::new(5000.0);
        assert_eq!(health_to_u8(&h), 255);
        assert_eq!(mask_to_u8(&h), 255);
        h.take(hit(4999.0 * 10.0, Zone::Body, Source::Bullet));
        assert_eq!(health_to_u8(&h), 1);
        assert_eq!(mask_to_u8(&h), 255);
        h.take(hit(5000.0, Zone::Head, Source::Bullet));
        assert_eq!(health_to_u8(&h), 0);
        assert_eq!(fur_left(1.0), 6);
        assert_eq!(fur_left(0.5), 3);
        assert_eq!(fur_left(0.01), 0);
    }
}
