//! The engine-free half of the Team Deathmatch bots: skill levels, how a bot's
//! aim tracks a target (a reaction delay, a turn-rate limit, and an aim error
//! that shrinks the longer it watches), and how it steers along a path.
//!
//! Bots play through the same `PlayerInput` a human client sends, so they move
//! and shoot with exactly the rules players do. The server's bot brain
//! (`rust/game/src/net/bots.rs`) adds navigation and line-of-sight checks.

use glam::{Vec2, Vec3};

use crate::equipment::{self, Collide, Floor, Grenade, Kind};
use crate::{fmath, look, melee, rng};

/// How well a bot plays.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Skill {
    Easy,
    Normal,
    Hard,
}

/// What a skill level means.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct SkillParams {
    /// Seconds from first sight to the first shot.
    pub reaction: f32,
    /// Fastest the view turns, in radians per second.
    pub turn_rate: f32,
    /// Aim error when a target first appears, in radians.
    pub aim_error: f32,
    /// How fast that error shrinks while the bot keeps watching (per second).
    pub error_decay: f32,
    /// How far a settled aim still wanders off a target standing still, in
    /// metres at the target, whatever the range ([`Engagement::aim_off`]).
    pub wander: f32,
    /// The same, as an angle (radians): what makes far targets hard to hit.
    pub sway: f32,
    /// How much further it wanders for each m/s the target moves across the
    /// line of fire, in metres.
    pub tracking: f32,
    /// How far off the bot makes out an enemy, in metres.
    pub sight_range: f32,
    /// Chance of aiming at the head instead of the chest, per engagement.
    pub head_chance: f32,
    /// Fire only when the aim is within this many radians of the target.
    pub fire_cone: f32,
    /// Seconds of each burst from an automatic weapon, and of the pause after.
    pub burst: f32,
    pub burst_pause: f32,
    /// Field of view, in radians, inside which the bot notices enemies.
    pub fov: f32,
    /// Chance a bot takes a grenade opportunity (enemies bunched up, one
    /// hiding where it was just seen, or one on the objective) when it comes
    /// up. Zero never throws.
    pub grenade_chance: f32,
    /// How long a frag is left to burn after it should have reached the
    /// target, in seconds: the bot cooks it for the rest. `None` never cooks.
    pub cook_margin: Option<f32>,
}

impl Skill {
    /// The name [`Skill::parse`] takes.
    pub fn key(self) -> &'static str {
        match self {
            Skill::Easy => "easy",
            Skill::Normal => "normal",
            Skill::Hard => "hard",
        }
    }

    pub fn parse(name: &str) -> Option<Skill> {
        match name.to_ascii_lowercase().as_str() {
            "easy" => Some(Skill::Easy),
            "normal" => Some(Skill::Normal),
            "hard" => Some(Skill::Hard),
            _ => None,
        }
    }

    pub fn params(self) -> SkillParams {
        let deg = f32::to_radians;
        match self {
            // Black Ops 2's Recruit reacts in 1.2 to 1.6 s.
            Skill::Easy => SkillParams {
                reaction: 1.2,
                turn_rate: deg(110.0),
                aim_error: deg(10.0),
                error_decay: 0.9,
                wander: 0.7,
                sway: deg(1.6),
                tracking: 0.14,
                sight_range: 25.0,
                head_chance: 0.0,
                fire_cone: deg(5.0),
                burst: 0.3,
                burst_pause: 0.8,
                fov: deg(70.0),
                // Black Ops 2's Recruits throw nothing (`bot_AllowGrenades 0`).
                grenade_chance: 0.0,
                cook_margin: None,
            },
            // Its Regular, in 0.6 to 0.8 s.
            Skill::Normal => SkillParams {
                reaction: 0.8,
                turn_rate: deg(140.0),
                aim_error: deg(8.5),
                error_decay: 1.1,
                wander: 0.55,
                sway: deg(1.2),
                tracking: 0.11,
                sight_range: 32.0,
                head_chance: 0.0,
                fire_cone: deg(4.0),
                burst: 0.35,
                burst_pause: 0.6,
                fov: deg(85.0),
                grenade_chance: 0.2,
                cook_margin: Some(0.2),
            },
            // Its Hardened, in 0.4 to 0.7 s.
            Skill::Hard => SkillParams {
                reaction: 0.6,
                turn_rate: deg(180.0),
                aim_error: deg(7.0),
                error_decay: 1.4,
                wander: 0.5,
                sway: deg(0.9),
                tracking: 0.08,
                sight_range: 40.0,
                head_chance: 0.1,
                fire_cone: deg(3.5),
                burst: 0.45,
                burst_pause: 0.45,
                fov: deg(100.0),
                grenade_chance: 0.3,
                cook_margin: Some(0.05),
            },
        }
    }
}

/// An angle in `[-PI, PI)`.
pub fn wrap_angle(a: f32) -> f32 {
    let tau = std::f32::consts::TAU;
    let wrapped = (a + std::f32::consts::PI).rem_euclid(tau) - std::f32::consts::PI;
    if wrapped >= std::f32::consts::PI {
        wrapped - tau
    } else {
        wrapped
    }
}

/// Turns a view (yaw, pitch) toward `goal`, by at most `max_rate * dt` radians
/// on each axis, the short way round.
pub fn turn_toward(view: Vec2, goal: Vec2, max_rate: f32, dt: f32) -> Vec2 {
    let step = max_rate * dt;
    let yaw = wrap_angle(goal.x - view.x).clamp(-step, step);
    let pitch = (goal.y - view.y).clamp(-step, step);
    Vec2::new(wrap_angle(view.x + yaw), view.y + pitch)
}

/// The angle between two views, in radians.
pub fn view_gap(a: Vec2, b: Vec2) -> f32 {
    Vec2::new(wrap_angle(a.x - b.x), a.y - b.y).length()
}

/// The wish vector (x: strafe right, y: forward) that moves a player looking
/// along `yaw` toward horizontal `direction` (any length; zero stands still).
pub fn wish_toward(yaw: f32, direction: Vec3) -> Vec2 {
    let flat = Vec3::new(direction.x, 0.0, direction.z).normalize_or_zero();
    let (forward, right) = crate::movement::basis_from_yaw(yaw);
    Vec2::new(flat.dot(right), flat.dot(forward))
}

/// Seconds a bot goes for the head before it settles on the chest.
const HEAD_SECONDS: f32 = 1.5;
/// Targets crossing faster than this (m/s) are no harder to track: about a
/// sprint.
const MOST_ACROSS: f32 = 7.0;
/// Inside this distance (metres) the aim wanders no wider: at arm's length
/// nobody swings off a target by half a turn.
const NEAREST_AIM: f32 = 3.0;
/// Seconds into a fight a drop-shotting bot gets back up.
const PRONE_SECONDS: f32 = 3.0;

/// One bot watching one target.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Engagement {
    pub target: u8,
    /// Seconds the target has been in sight.
    pub seen_for: f32,
    /// Where the aim is off by, in radians (yaw, pitch); shrinks over time.
    /// The aim still wanders once it is gone ([`Engagement::aim_off`]).
    pub error: Vec2,
    pub aim_head: bool,
    /// A uniform random number for this fight's other choices ([`knifes`]).
    pub roll: f32,
    /// Picks the way this fight's aim wanders.
    seed: u32,
}

impl Engagement {
    /// Starts watching `target`. `seed` picks the error's direction and
    /// whether to go for the head.
    pub fn new(target: u8, skill: &SkillParams, seed: u32) -> Self {
        let angle = rng::unit(seed, 1) * std::f32::consts::TAU;
        let (s, c) = fmath::sin_cos(angle);
        // Errors run wider sideways than up and down, as people miss.
        let error = Vec2::new(c, s * 0.5) * skill.aim_error;
        Self {
            target,
            seen_for: 0.0,
            error,
            aim_head: rng::unit(seed, 2) < skill.head_chance,
            roll: rng::unit(seed, 3),
            seed,
        }
    }

    pub fn update(&mut self, skill: &SkillParams, dt: f32) {
        self.seen_for += dt;
        self.error *= fmath::exp(-skill.error_decay * dt);
    }

    /// How far off the target the aim is now, in radians (yaw, pitch), at a
    /// target `distance` metres away moving at `across` m/s across the line
    /// of fire: the first sight's error, and a wander that never settles. A
    /// person's aim hunts round a target and trails one that moves; without
    /// this a bot that had watched for a second or two never missed. Black
    /// Ops 2's bots do it by starting their aim over whenever the target has
    /// moved 15 units (`bot_update_aim`'s caller in `_bot_combat.gsc`).
    pub fn aim_off(&self, skill: &SkillParams, distance: f32, across: f32) -> Vec2 {
        let phase = |k: u32| rng::unit(self.seed, k) * std::f32::consts::TAU;
        let t = self.seen_for;
        // Two slow swings each way, about 0.4 and 1 a second, that never line
        // up: from -1 to 1, wider sideways than up and down.
        let yaw = 0.6 * fmath::sin(t * 2.7 + phase(20)) + 0.4 * fmath::sin(t * 6.1 + phase(21));
        let pitch = 0.6 * fmath::sin(t * 2.2 + phase(22)) + 0.4 * fmath::sin(t * 5.3 + phase(23));
        let metres = skill.wander + skill.tracking * across.abs().min(MOST_ACROSS);
        let reach = metres / distance.max(NEAREST_AIM) + skill.sway;
        self.error + Vec2::new(yaw, pitch * 0.5) * reach
    }

    /// Whether it aims at the head now. A head shot that has not come off in
    /// [`HEAD_SECONDS`] gives way to the chest: the head sways off the line
    /// over the feet that bots aim along, so a bot holding still on it could
    /// miss by the same few centimetres for good.
    pub fn at_head(&self) -> bool {
        self.aim_head && self.seen_for < HEAD_SECONDS
    }

    /// Whether a bot that went prone in this fight is still down. Then it
    /// gets up and moves.
    pub fn stays_prone(&self) -> bool {
        self.seen_for < PRONE_SECONDS
    }

    /// Whether the bot has had time to react.
    pub fn reacted(&self, skill: &SkillParams) -> bool {
        self.seen_for >= skill.reaction
    }
}

/// Time step of a bot's throw planning, in seconds: coarser than the tick,
/// since a plan only has to land near the target.
pub const PLAN_DT: f32 = 1.0 / 30.0;
/// The lowest and highest view pitch a bot tries for a throw, and the step.
const PLAN_PITCH: (f32, f32, f32) = (-0.4, 1.2, 0.05);
/// Pitches above this lob the grenade high (over cover) rather than flat.
pub const HIGH_ARC: f32 = 0.6;
/// The shortest fuse a bot leaves on a cooked frag, in seconds: enough to
/// reach a target at about 8 m and burst over it.
pub const MIN_COOKED_FUSE: f32 = 0.4;
/// A frag that would go off within this many metres of its target is worth
/// throwing: inside the blast's lethal reach (about 5 m).
pub const MAX_MISS: f32 = 3.5;

/// A throw a bot has worked out.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct ThrowPlan {
    /// The view to throw along.
    pub yaw: f32,
    pub pitch: f32,
    /// Seconds to hold the button from the pin (a frag cooks for that long).
    pub hold: f32,
    /// Seconds left on the fuse as it leaves the hand.
    pub fuse: f32,
    /// Where it should go off, and how far that is from the target.
    pub blast: Vec3,
    pub miss: f32,
}

/// Seconds left on `kind`'s fuse as it leaves a hand that let go of the
/// button `hold` seconds after the pin (the wind-up still burns a frag).
pub fn release_fuse(kind: Kind, hold: f32) -> f32 {
    if kind.cooks() {
        kind.fuse() - hold.max(equipment::PIN_TIME) - equipment::WIND_UP
    } else {
        kind.fuse()
    }
}

/// How long to hold the button for a frag to leave with `fuse` seconds left
/// (no less than the pin pull).
pub fn hold_for_fuse(fuse: f32) -> f32 {
    (equipment::FRAG_FUSE - equipment::WIND_UP - fuse).max(equipment::PIN_TIME)
}

/// Flies `grenade` through `world` at [`PLAN_DT`] for `seconds` and returns
/// where it is at each step (the first is where it starts).
pub fn trace_flight(grenade: Grenade, world: &mut impl Collide, seconds: f32) -> Vec<Vec3> {
    let steps = (seconds / PLAN_DT).ceil().max(0.0) as usize;
    let mut g = grenade;
    // The fuse must not end the trace early.
    g.fuse = f32::MAX;
    let mut out = Vec::with_capacity(steps + 1);
    out.push(g.position);
    for _ in 0..steps {
        g.step(world, PLAN_DT);
        out.push(g.position);
    }
    out
}

/// Where a traced flight is after `seconds`.
pub fn at_time(trace: &[Vec3], seconds: f32) -> Vec3 {
    let i = (seconds / PLAN_DT).round().max(0.0) as usize;
    trace[i.min(trace.len().saturating_sub(1))]
}

/// The fuse a throw leaves with, for a flight that comes closest to the
/// target `reach` seconds out: the whole fuse without cooking, otherwise
/// the reach plus `cook_margin` (a frag only).
fn planned_fuse(kind: Kind, reach: f32, cook_margin: Option<f32>) -> f32 {
    let longest = release_fuse(kind, 0.0);
    match cook_margin {
        Some(margin) if kind.cooks() => (reach + margin).clamp(MIN_COOKED_FUSE, longest),
        _ => longest,
    }
}

/// The best throws of `kind` from `hand` (where it leaves the hand) at
/// `target` (a point on the ground), over a flat floor at the target's
/// height: the best flat throw and the best lob, nearest first. Engine
/// free and cheap (no rays); the caller checks the one it picks against the
/// real map. A frag is cooked by `cook_margin` (see
/// [`SkillParams::cook_margin`]).
pub fn plan_throw(
    kind: Kind,
    hand: Vec3,
    target: Vec3,
    cook_margin: Option<f32>,
) -> Vec<ThrowPlan> {
    let yaw = look::bearing(hand, target).x;
    let longest = release_fuse(kind, 0.0);
    let (low, high, step) = PLAN_PITCH;
    let mut best: [Option<ThrowPlan>; 2] = [None, None];
    let count = ((high - low) / step).round() as usize;
    for k in 0..=count {
        let pitch = low + k as f32 * step;
        let grenade = Grenade::thrown(kind, hand, yaw, pitch, Vec3::ZERO, longest);
        let trace = trace_flight(grenade, &mut Floor(target.y), longest);
        let reach = trace
            .iter()
            .enumerate()
            .min_by(|a, b| a.1.distance(target).total_cmp(&b.1.distance(target)))
            .map_or(0.0, |(i, _)| i as f32 * PLAN_DT);
        let fuse = planned_fuse(kind, reach, cook_margin);
        let blast = at_time(&trace, fuse);
        let plan = ThrowPlan {
            yaw,
            pitch,
            hold: if kind.cooks() {
                hold_for_fuse(fuse)
            } else {
                equipment::PIN_TIME
            },
            fuse,
            blast,
            miss: blast.distance(target),
        };
        let slot = usize::from(pitch > HIGH_ARC);
        if best[slot].is_none_or(|b| plan.miss < b.miss) {
            best[slot] = Some(plan);
        }
    }
    let mut out: Vec<ThrowPlan> = best.into_iter().flatten().collect();
    out.sort_by(|a, b| a.miss.total_cmp(&b.miss));
    out
}

/// A frag this close (metres) that can reach a bot sends it running.
/// Kills land out to about 5 m ([`equipment::frag_damage`]).
pub const DANGER_RADIUS: f32 = 6.5;

/// Where a bot standing at `feet` runs to from a frag at `grenade`: straight
/// away, far enough to clear the lethal part of the blast. A grenade right
/// at its feet sends it the way `seed` picks.
pub fn flee_point(feet: Vec3, grenade: Vec3, seed: u32) -> Vec3 {
    let away = Vec3::new(feet.x - grenade.x, 0.0, feet.z - grenade.z);
    let distance = away.length();
    let direction = if distance > 0.2 {
        away / distance
    } else {
        let (s, c) = fmath::sin_cos(rng::unit(seed, 3) * std::f32::consts::TAU);
        Vec3::new(c, 0.0, s)
    };
    feet + direction * (DANGER_RADIUS + 1.5 - distance).max(2.0)
}

/// How wide a teammate counts as being in a bot's line of fire, in metres:
/// the body's half width and a little to spare, plus this much more for each
/// metre of range (spread, recoil, and both of them moving).
const LINE_OF_FIRE: (f32, f32) = (0.55, 0.015);
/// A teammate this far past the target still stops the shot, in metres.
const PAST_TARGET: f32 = 3.0;
/// How far behind the eye a teammate's body can still catch the shot, in metres.
const OVERLAP: f32 = 0.35;
/// Height of the body a line of fire is checked against, in metres.
const BODY_HEIGHT: f32 = 1.9;

/// Whether a bot looking along `view` (yaw, pitch) from `eye` at a target
/// `range` metres off may fire with friendly fire on: no teammate (their
/// feet) stands in the way, or just behind the target.
pub fn line_of_fire_clear(eye: Vec3, view: Vec2, range: f32, teammates: &[Vec3]) -> bool {
    let along = look::view_direction(view.x, view.y);
    teammates.iter().all(|feet| {
        let body = *feet + Vec3::Y * (BODY_HEIGHT * 0.5);
        let reach = (body - eye).dot(along);
        // One a step behind still counts: teammates can overlap, and the shot
        // starts inside them.
        if reach < -OVERLAP || reach > range + PAST_TARGET {
            return true;
        }
        let off = eye + along * reach - body;
        let wide = LINE_OF_FIRE.0 + LINE_OF_FIRE.1 * reach;
        Vec2::new(off.x, off.z).length() > wide || off.y.abs() > BODY_HEIGHT * 0.5 + wide
    })
}

/// Teammates closer than this step apart, in metres.
pub const ELBOW_ROOM: f32 = 1.0;

/// The way (horizontal, at most 1 long) a bot standing at `feet` steps to give
/// the teammates within [`ELBOW_ROOM`] of it room, zero with none that close.
/// Players do not stop each other, so bots with one place to go end up
/// standing in one another. `side` (-1 or 1) parts two in the same spot.
pub fn make_room(feet: Vec3, side: f32, teammates: &[Vec3]) -> Vec3 {
    let mut push = Vec3::ZERO;
    for mate in teammates {
        let off = feet - *mate;
        let flat = Vec3::new(off.x, 0.0, off.z);
        let distance = flat.length();
        if distance >= ELBOW_ROOM || off.y.abs() > BODY_HEIGHT {
            continue;
        }
        let away = if distance > 0.05 {
            flat / distance
        } else {
            Vec3::X * side
        };
        push += away * (1.0 - distance / ELBOW_ROOM);
    }
    push.clamp_length_max(1.0)
}

/// How long a teammate is taken to keep running the way they are going when a
/// bot judges whether its frag would catch them, in seconds: longer than that
/// and they have turned or seen it.
const MATE_AHEAD: f32 = 1.5;

/// Whether a frag going off at `at` in `seconds` spares every teammate (their
/// feet and velocity): none within its blast now, nor anywhere on the way
/// they are running by then. The thrower is the caller's business.
pub fn blast_spares(at: Vec3, seconds: f32, teammates: &[(Vec3, Vec3)]) -> bool {
    teammates.iter().all(|(feet, velocity)| {
        let from = *feet + Vec3::Y;
        let way = Vec3::new(velocity.x, 0.0, velocity.z) * seconds.min(MATE_AHEAD);
        let along = if way.length_squared() > 1e-4 {
            ((at - from).dot(way) / way.length_squared()).clamp(0.0, 1.0)
        } else {
            0.0
        };
        at.distance(from + way * along) > equipment::FRAG_RADIUS
    })
}

/// Chance a bot in arm's reach of an enemy goes for the knife rather than
/// the trigger, decided once a fight.
pub const KNIFE_CHANCE: f32 = 0.2;

/// Whether a bot `reach` metres from its target knifes it. Ranked fights are
/// gunfights: only in arm's reach and only some of the time (`roll`, uniform),
/// or lunging with an empty magazine.
pub fn knifes(reach: f32, magazine: u16, roll: f32) -> bool {
    if magazine == 0 {
        reach <= melee::LUNGE_RANGE * 0.8
    } else {
        reach <= melee::REACH && roll < KNIFE_CHANCE
    }
}

/// Beyond this distance (metres) bots aim down sights in a fight; nearer they
/// fire from the hip.
const ADS_RANGE: f32 = 12.0;

/// Beyond this distance (metres) bots walk in on a target as they fight; every
/// skill sees farther than this.
const CLOSE_IN_RANGE: f32 = 22.0;

/// How a bot moves in a gunfight `distance` metres from its target, and
/// whether it aims: strafing to one side (`strafe`, -1 or 1), closing in on
/// far targets, and backing off from very near ones unless it holds a shotgun
/// (`spreads`).
///
/// Lying prone it keeps still and aims: crawling at the hip puts the gun away
/// (`MoveState::crawling`), so a bot that strafed there never fired.
pub fn fight_step(strafe: f32, distance: f32, spreads: bool, prone: bool) -> (Vec2, bool) {
    if prone {
        return (Vec2::ZERO, true);
    }
    let forward = if distance > CLOSE_IN_RANGE {
        0.6
    } else if distance < 4.0 && !spreads {
        -0.4
    } else {
        0.0
    };
    (
        Vec2::new(strafe * 0.8, forward),
        distance > ADS_RANGE && !spreads,
    )
}

/// Rounds in a gun: in the magazine and in reserve.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Rounds {
    pub magazine: u32,
    pub reserve: u32,
}

impl Rounds {
    fn any(self) -> bool {
        self.magazine + self.reserve > 0
    }
}

/// What a bot in a fight does about an empty magazine.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum EmptyGun {
    Reload,
    /// Draw the other gun.
    Swap,
    /// Neither gun has a round left: run in with the knife.
    Rush,
}

/// Inside this distance (metres) the other gun comes up before a reload is
/// done, as players draw the pistol up close.
pub const SWAP_RANGE: f32 = 15.0;

/// What a bot does with an empty magazine `distance` metres from its target.
/// `hand` is the gun it holds, `other` the one it carries, if any.
pub fn empty_gun(hand: Rounds, other: Option<Rounds>, distance: f32) -> EmptyGun {
    match other {
        Some(other) if other.magazine > 0 && distance < SWAP_RANGE => EmptyGun::Swap,
        _ if hand.reserve > 0 => EmptyGun::Reload,
        Some(other) if other.any() => EmptyGun::Swap,
        _ => EmptyGun::Rush,
    }
}

/// Whether a bot out of a fight should change guns: back to its primary when
/// that has rounds, or away from a gun with none.
pub fn changes_gun(holds_primary: bool, hand: Rounds, other: Option<Rounds>) -> bool {
    other.is_some_and(|other| other.any() && (!holds_primary || !hand.any()))
}

/// Share of a flash's length ([`equipment::flash_seconds`]) a bot sees
/// nothing for. Players' screens hold white for about a third of it, then
/// fade; a bot gets its sight back about where a player could pick out a
/// target through the fade.
pub const FLASH_BLIND_SHARE: f32 = 0.75;

/// Seconds a flash of `amount` (0 to 1) leaves a bot blind.
pub fn blinded_for(amount: f32) -> f32 {
    equipment::flash_seconds(amount) * FLASH_BLIND_SHARE
}

/// Where a bot aims on a body and looks for it, as a share of the way up to
/// its eyes: Black Ops 2's `bot_update_aim` (the view height over 1.6). A
/// share, not a drop from the eyes, so the point is on the body whatever the
/// stance: 0.4 m under a prone player's eyes is under the floor.
pub const TORSO_SHARE: f32 = 1.0 / 1.6;
/// How far behind the eyes a prone body's chest lies, in metres.
pub const PRONE_CHEST_BACK: f32 = 0.35;

/// The middle of the body of a player whose eyes are `eye_height` over
/// their `feet`, facing `yaw`, and `prone` (0 to 1) of the way down to lying.
pub fn torso(feet: Vec3, eye_height: f32, yaw: f32, prone: f32) -> Vec3 {
    let (forward, _) = crate::movement::basis_from_yaw(yaw);
    feet + Vec3::Y * (eye_height * TORSO_SHARE) - forward * (PRONE_CHEST_BACK * prone)
}

/// How far a blinded bot's aim has wandered `t` seconds into the flash, in
/// radians (yaw, pitch): a slow, seeded drift, wider sideways, as a player
/// sweeping blind.
pub fn blind_wander(seed: u32, t: f32) -> Vec2 {
    let phase = |k: u32| rng::unit(seed, k) * std::f32::consts::TAU;
    let yaw = 0.3 * fmath::sin(t * 2.1 + phase(10)) + 0.12 * fmath::sin(t * 5.3 + phase(11));
    let pitch = 0.08 * fmath::sin(t * 1.7 + phase(12)) + 0.04 * fmath::sin(t * 4.1 + phase(13));
    Vec2::new(yaw, pitch)
}

/// Enemies at least this close together count as a group worth a frag.
pub const CLUSTER_RADIUS: f32 = 4.5;

/// The middle of the biggest group of `points` within [`CLUSTER_RADIUS`] of
/// one of them, and how many are in it, if any two are.
pub fn cluster(points: &[Vec3]) -> Option<(Vec3, usize)> {
    let mut best: Option<(Vec3, usize)> = None;
    for p in points {
        let near: Vec<Vec3> = points
            .iter()
            .copied()
            .filter(|q| q.distance(*p) <= CLUSTER_RADIUS)
            .collect();
        if near.len() >= 2 && best.is_none_or(|(_, n)| near.len() > n) {
            let center = near.iter().copied().sum::<Vec3>() / near.len() as f32;
            best = Some((center, near.len()));
        }
    }
    best
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::f32::consts::PI;

    #[test]
    fn angles_wrap_the_short_way() {
        assert!((wrap_angle(3.0 * PI / 2.0) + PI / 2.0).abs() < 1e-5);
        let v = turn_toward(
            Vec2::new(PI - 0.1, 0.0),
            Vec2::new(-PI + 0.1, 0.0),
            10.0,
            1.0,
        );
        assert!((wrap_angle(v.x - (-PI + 0.1))).abs() < 1e-5, "{v}");
        let slow = turn_toward(Vec2::ZERO, Vec2::new(1.0, -1.0), 0.5, 1.0);
        assert_eq!(slow, Vec2::new(0.5, -0.5));
        assert!((view_gap(Vec2::new(PI - 0.1, 0.0), Vec2::new(-PI + 0.1, 0.0)) - 0.2).abs() < 1e-5);
    }

    #[test]
    fn wish_moves_toward_the_direction() {
        // Looking down -Z (yaw 0): moving toward -Z is forward, +X is right.
        assert!(
            (wish_toward(0.0, Vec3::new(0.0, 0.0, -3.0)) - Vec2::new(0.0, 1.0)).length() < 1e-5
        );
        assert!((wish_toward(0.0, Vec3::new(2.0, 5.0, 0.0)) - Vec2::new(1.0, 0.0)).length() < 1e-5);
        // Looking toward +X (yaw -PI/2): +X is forward.
        let wish = wish_toward(-PI / 2.0, Vec3::X);
        assert!((wish - Vec2::new(0.0, 1.0)).length() < 1e-5, "{wish}");
        assert_eq!(wish_toward(1.0, Vec3::ZERO), Vec2::ZERO);
    }

    #[test]
    fn a_teammate_in_the_line_of_fire_holds_the_trigger() {
        let eye = Vec3::new(0.0, 1.6, 0.0);
        let view = Vec2::ZERO; // Down -Z.
        let clear = |feet: Vec3| line_of_fire_clear(eye, view, 20.0, &[feet]);
        assert!(!clear(Vec3::new(0.0, 0.0, -10.0)), "right in the way");
        assert!(!clear(Vec3::new(0.6, 0.0, -10.0)), "brushing it");
        assert!(!clear(Vec3::new(0.0, 0.0, -22.0)), "just behind the target");
        assert!(clear(Vec3::new(2.0, 0.0, -10.0)), "beside it");
        assert!(clear(Vec3::new(0.0, 0.0, 5.0)), "behind the shooter");
        assert!(clear(Vec3::new(0.0, 0.0, -40.0)), "far past the target");
        assert!(clear(Vec3::new(0.0, -4.0, -10.0)), "a floor below");
        assert!(line_of_fire_clear(eye, view, 20.0, &[]));
    }

    #[test]
    fn a_frag_near_a_teammate_is_not_thrown() {
        let at = Vec3::new(10.0, 0.0, 0.0);
        let still = |x: f32| [(Vec3::new(x, 0.0, 0.0), Vec3::ZERO)];
        assert!(!blast_spares(at, 3.0, &still(14.0)));
        assert!(blast_spares(at, 3.0, &still(20.0)));
        assert!(blast_spares(at, 3.0, &[]));
        // Clear of it now, but running into it; and running away.
        let running = |x: f32| [(Vec3::new(20.0, 0.0, 0.0), Vec3::new(x, 0.0, 0.0))];
        assert!(!blast_spares(at, 3.0, &running(-5.0)));
        assert!(blast_spares(at, 0.1, &running(-5.0)));
        assert!(blast_spares(at, 3.0, &running(5.0)));
    }

    #[test]
    fn bots_make_room_for_each_other() {
        let feet = Vec3::new(3.0, 0.0, 3.0);
        assert_eq!(make_room(feet, 1.0, &[]), Vec3::ZERO);
        assert_eq!(make_room(feet, 1.0, &[feet + Vec3::X * 1.2]), Vec3::ZERO);
        // Another floor.
        assert_eq!(make_room(feet, 1.0, &[feet + Vec3::Y * 3.5]), Vec3::ZERO);
        let close = make_room(feet, 1.0, &[feet + Vec3::X * 0.3]);
        assert!(close.x < -0.5 && close.z.abs() < 1e-6, "{close}");
        // In the same spot they part to either side.
        assert!(make_room(feet, 1.0, &[feet]).x > 0.9);
        assert!(make_room(feet, -1.0, &[feet]).x < -0.9);
    }

    #[test]
    fn bots_knife_only_up_close_or_with_an_empty_gun() {
        assert!(knifes(1.2, 30, 0.1));
        assert!(!knifes(1.2, 30, 0.9), "most of the time they shoot");
        assert!(!knifes(2.4, 30, 0.1), "no lunging with rounds left");
        assert!(knifes(2.4, 0, 0.9), "empty: lunge");
        assert!(!knifes(5.0, 0, 0.0));
    }

    #[test]
    fn a_long_fight_goes_to_the_chest_and_back_on_its_feet() {
        let skill = Skill::Hard.params();
        let mut fight = Engagement {
            aim_head: true,
            ..Engagement::new(1, &skill, 7)
        };
        assert!(fight.at_head() && fight.stays_prone());
        fight.seen_for = 2.0;
        assert!(!fight.at_head() && fight.stays_prone());
        fight.seen_for = 3.0;
        assert!(!fight.stays_prone());
        // One that started on the chest stays there.
        fight.aim_head = false;
        fight.seen_for = 0.0;
        assert!(!fight.at_head());
    }

    #[test]
    fn a_prone_bot_lies_still_with_its_gun_up() {
        // Strafing about, on its feet.
        let (wish, _) = fight_step(1.0, 10.0, false, false);
        assert!(wish.x > 0.5);
        // Prone at any range, with any gun: still and aiming, so the crawl
        // never puts the gun away.
        for (distance, spreads) in [(3.0, false), (10.0, false), (50.0, false), (5.0, true)] {
            assert_eq!(
                fight_step(-1.0, distance, spreads, true),
                (Vec2::ZERO, true)
            );
        }
    }

    #[test]
    fn an_empty_gun_never_leaves_a_bot_standing_there() {
        let rounds = |magazine, reserve| Rounds { magazine, reserve };
        let (full, dry) = (rounds(12, 24), rounds(0, 0));
        // Up close the sidearm beats a reload; far off, reload.
        assert_eq!(empty_gun(rounds(0, 90), Some(full), 8.0), EmptyGun::Swap);
        assert_eq!(empty_gun(rounds(0, 90), Some(full), 30.0), EmptyGun::Reload);
        assert_eq!(empty_gun(rounds(0, 90), None, 8.0), EmptyGun::Reload);
        assert_eq!(
            empty_gun(rounds(0, 90), Some(rounds(0, 24)), 8.0),
            EmptyGun::Reload
        );
        // Out of reserve too: the other gun at any distance, loaded or not.
        assert_eq!(empty_gun(dry, Some(full), 30.0), EmptyGun::Swap);
        assert_eq!(empty_gun(dry, Some(rounds(0, 24)), 8.0), EmptyGun::Swap);
        // Nothing left at all.
        assert_eq!(empty_gun(dry, Some(dry), 30.0), EmptyGun::Rush);
        assert_eq!(empty_gun(dry, None, 8.0), EmptyGun::Rush);
    }

    #[test]
    fn out_of_a_fight_a_bot_goes_back_to_its_primary() {
        let rounds = |magazine, reserve| Rounds { magazine, reserve };
        assert!(changes_gun(false, rounds(12, 24), Some(rounds(0, 90))));
        assert!(!changes_gun(true, rounds(30, 90), Some(rounds(12, 24))));
        assert!(changes_gun(true, rounds(0, 0), Some(rounds(12, 24))));
        assert!(!changes_gun(false, rounds(12, 24), Some(rounds(0, 0))));
        assert!(!changes_gun(false, rounds(12, 24), None));
    }

    /// The share of a fight's time, after the reaction, the aim is on a
    /// body 0.45 m wide, over many fights.
    fn on_body(skill: Skill, distance: f32, across: f32) -> f32 {
        let p = skill.params();
        let (mut on, mut all) = (0, 0);
        for seed in 0..200 {
            let mut e = Engagement::new(1, &p, seed);
            for _ in 0..360 {
                e.update(&p, 1.0 / 120.0);
                if e.reacted(&p) {
                    all += 1;
                    let off = e.aim_off(&p, distance, across) * distance;
                    on += i32::from(off.x.abs() < 0.225 && off.y.abs() < 0.5);
                }
            }
        }
        on as f32 / all as f32
    }

    #[test]
    fn a_settled_aim_still_misses_more_than_it_hits() {
        for skill in [Skill::Easy, Skill::Normal, Skill::Hard] {
            for distance in [8.0, 15.0, 25.0] {
                let still = on_body(skill, distance, 0.0);
                let moving = on_body(skill, distance, 5.0);
                assert!(still < 0.5, "{skill:?} at {distance} m: {still}");
                assert!(still > 0.02, "{skill:?} at {distance} m: {still}");
                assert!(moving < still, "{skill:?} at {distance} m: {moving}");
            }
            assert!(on_body(skill, 25.0, 0.0) < on_body(skill, 8.0, 0.0));
        }
        let at = |skill| on_body(skill, 15.0, 0.0);
        assert!(at(Skill::Easy) < at(Skill::Normal) && at(Skill::Normal) < at(Skill::Hard));
    }

    #[test]
    fn a_bot_aims_at_the_body_in_every_stance() {
        let params = crate::movement::MoveParams::default();
        let feet = Vec3::new(4.0, 2.0, -3.0);
        for (crouch, prone) in [(0.0, 0.0), (1.0, 0.0), (1.5, 0.5), (2.0, 1.0)] {
            let eyes = params.eye_height_at(crouch);
            let at = torso(feet, eyes, 0.0, prone);
            assert!(at.y > feet.y + 0.15, "over the floor: {at}");
            assert!(at.y < feet.y + eyes, "under the eyes: {at}");
            // Facing -Z, the body lies behind (+Z).
            assert!((at.z - feet.z - PRONE_CHEST_BACK * prone).abs() < 1e-5);
        }
    }

    #[test]
    fn aim_error_shrinks_and_reactions_take_time() {
        for skill in [Skill::Easy, Skill::Normal, Skill::Hard] {
            let p = skill.params();
            let mut e = Engagement::new(3, &p, 42);
            let start = e.error.length();
            assert!(start > 0.0 && start <= p.aim_error + 1e-6);
            assert!(!e.reacted(&p));
            for _ in 0..240 {
                e.update(&p, 1.0 / 120.0);
            }
            assert!(e.reacted(&p));
            assert!(e.error.length() < start * 0.35, "{skill:?}");
        }
    }

    #[test]
    fn harder_bots_react_faster_and_turn_quicker() {
        let (e, n, h) = (
            Skill::Easy.params(),
            Skill::Normal.params(),
            Skill::Hard.params(),
        );
        assert!(e.reaction > n.reaction && n.reaction > h.reaction);
        assert_eq!(e.grenade_chance, 0.0, "Easy throws nothing, as Recruits");
        assert!(n.grenade_chance < h.grenade_chance);
        assert!(e.turn_rate < n.turn_rate && n.turn_rate < h.turn_rate);
        assert!(e.sight_range < n.sight_range && n.sight_range < h.sight_range);
        assert_eq!(Skill::parse("HARD"), Some(Skill::Hard));
        assert_eq!(Skill::parse("insane"), None);
    }

    #[test]
    fn a_planned_throw_lands_on_the_target_over_flat_ground() {
        let hand = Vec3::new(0.0, 1.55, 0.0);
        for distance in [8.0f32, 11.0, 14.0, 18.0, 22.0, 27.0] {
            let target = Vec3::new(distance * 0.6, 0.0, -distance * 0.8);
            for margin in [None, Some(0.05), Some(0.2)] {
                let plans = plan_throw(Kind::Frag, hand, target, margin);
                let plan = plans.first().expect("a plan");
                // Thrown at once, a frag runs on past all but a far target,
                // and a late cook (normal bots) overshoots a near one.
                if (margin.is_none() && distance < 20.0) || (margin == Some(0.2) && distance < 10.0)
                {
                    continue;
                }
                assert!(
                    plan.miss < MAX_MISS,
                    "{distance} m {margin:?}: missed by {}",
                    plan.miss
                );
                // The real tick-rate flight agrees with the plan.
                let g = Grenade::thrown(
                    Kind::Frag,
                    hand,
                    plan.yaw,
                    plan.pitch,
                    Vec3::ZERO,
                    plan.fuse,
                );
                let mut real = g;
                let mut floor = Floor(0.0);
                while real.fuse > 0.0 {
                    if real.step(&mut floor, crate::TICK_DT).exploded {
                        break;
                    }
                }
                assert!(
                    real.position.distance(target) < MAX_MISS + 0.5,
                    "{distance} m: real flight ends {}",
                    real.position
                );
            }
        }
    }

    #[test]
    fn cooking_shortens_the_fuse_for_short_throws_only_so_far() {
        let hand = Vec3::new(0.0, 1.55, 0.0);
        let near = plan_throw(Kind::Frag, hand, Vec3::new(0.0, 0.0, -10.0), Some(0.05))[0];
        let raw = plan_throw(Kind::Frag, hand, Vec3::new(0.0, 0.0, -10.0), None)[0];
        assert!(
            near.fuse < raw.fuse - 0.5,
            "cooked {} vs {}",
            near.fuse,
            raw.fuse
        );
        assert!(near.fuse >= MIN_COOKED_FUSE);
        assert!((raw.fuse - release_fuse(Kind::Frag, 0.0)).abs() < 1e-6);
        // Holding for the plan leaves the planned fuse.
        assert!((release_fuse(Kind::Frag, near.hold) - near.fuse).abs() < 1e-4);
        // Tacticals do not cook.
        let smoke = plan_throw(Kind::Smoke, hand, Vec3::new(0.0, 0.0, -8.0), Some(0.35))[0];
        assert_eq!(smoke.fuse, equipment::SMOKE_FUSE);
        assert_eq!(smoke.hold, equipment::PIN_TIME);
    }

    #[test]
    fn bots_run_clear_of_a_frag() {
        let feet = Vec3::new(2.0, 0.0, 0.0);
        let to = flee_point(feet, Vec3::ZERO, 1);
        assert!(to.x > feet.x, "away from it");
        assert!(to.distance(Vec3::ZERO) >= DANGER_RADIUS + 1.0);
        // At its feet: somewhere, the same way every time.
        let a = flee_point(Vec3::ZERO, Vec3::ZERO, 5);
        assert_eq!(a, flee_point(Vec3::ZERO, Vec3::ZERO, 5));
        assert!(a.length() >= 2.0);
    }

    #[test]
    fn flashes_blind_bots_longer_the_harder_they_land() {
        assert_eq!(blinded_for(0.0), 0.0);
        assert!(blinded_for(1.0) > blinded_for(0.3));
        assert!(blinded_for(1.0) <= equipment::FLASH_MAX_SECONDS);
        let w = blind_wander(9, 1.3);
        assert!(w.x.abs() < 0.45 && w.y.abs() < 0.15);
        assert_eq!(w, blind_wander(9, 1.3));
    }

    #[test]
    fn groups_of_enemies_are_found() {
        let lone = [Vec3::ZERO, Vec3::new(10.0, 0.0, 0.0)];
        assert_eq!(cluster(&lone), None);
        let group = [
            Vec3::ZERO,
            Vec3::new(2.0, 0.0, 0.0),
            Vec3::new(1.0, 0.0, 2.0),
            Vec3::new(20.0, 0.0, 0.0),
        ];
        let (center, n) = cluster(&group).expect("a group");
        assert_eq!(n, 3);
        assert!(center.distance(Vec3::new(1.0, 0.0, 2.0 / 3.0)) < 1e-4);
    }
}
