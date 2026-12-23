//! Footsteps and movement sounds that tell players where everyone is.
//!
//! The rules are shared by the local player and by everyone else
//! (`RemotePlayer`): a gait (crouched, quiet walk, walk, sprint) sets the
//! stride, how loud a step is, and how far away it can be heard. A quiet walk
//! is a standing walk well under walking speed, such as walking while aiming
//! down sights, so moving carefully is rewarded with quieter steps.
//!
//! Other players' steps do not use Godot's distance attenuation. Each step's
//! volume comes from [`falloff_db`] over its gait's audible range instead, so
//! every gait has a range the player can learn: a sprint is heard across a
//! lane, a crouch only in the same room. Steps through walls are muffled by
//! `AudioEnvironment` like every other positional sound.

use std::collections::HashMap;

use godot::classes::{AudioStreamRandomizer, Node3D, PhysicsRayQueryParameters3D};
use godot::prelude::*;
use shooter_sim::movement::Stance;
use shooter_sim::perk::Hearing;
use shooter_sim::weapon::{Reload, WeaponId};

use crate::acoustics;
use crate::audio::{self, Voices3D};
use crate::player_sounds;
use crate::surfaces::{Surface, surface_at};
use crate::target::WORLD_LAYER;
use crate::weapon_clips::{ClipKind, cycle_beats};
use crate::weapon_foley;

/// How someone is moving on the ground, from quietest to loudest.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Gait {
    Crouch,
    Quiet,
    Walk,
    Sprint,
}

/// How a gait sounds: metres per step, level in dB, and how far away (in
/// metres) another player can hear it.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct GaitSound {
    pub stride: f32,
    pub level_db: f32,
    pub range: f32,
}

/// A standing walk slower than this share of walking speed is a quiet walk.
const QUIET_SPEED_RATIO: f32 = 0.72;
/// Below this speed (m/s) nobody takes a step.
const MIN_STEP_SPEED: f32 = 0.6;

/// The local player hears their own steps this much quieter than someone
/// else's at the same spot, so enemy steps stand out and a player's own
/// steps never nag.
pub const OWN_STEP_DB: f32 = -14.0;
/// Enemies' steps over the levels in [`Gait::sound`]: the sound that matters
/// most in a match.
pub const ENEMY_DB: f32 = 2.0;
/// Teammates' steps are quieter and carry less far than enemies', and their
/// bus takes the weight out of them: light scuffs, where an enemy's step
/// lands heavy. With friendly fire on, telling them apart by ear matters.
pub const TEAMMATE_DB: f32 = -6.0;
pub const TEAMMATE_RANGE: f32 = 0.6;

/// The buses movement plays on. Enemies' steps go straight to Footsteps and
/// nothing ducks them; the local player's own and teammates' go through
/// buses that sink under gunfire and under enemy steps
/// (`acoustics::DUCKS`). All of them follow the Footsteps volume setting.
pub const ENEMY_BUS: &str = "Footsteps";
pub const OWN_BUS: &str = "FootstepsOwn";
pub const TEAM_BUS: &str = "FootstepsTeam";

/// Landing from a jump or a fall: heard further than any step.
pub const LAND_RANGE: f32 = 32.0;
/// The local player's own landings, slides, jumps, and climbs, against
/// someone else's at the same spot (dB).
pub const OWN_BODY_DB: f32 = -8.0;
/// A slide's scrape: long and dirty, so it plays below a step's level or it
/// would bury the steps that follow it.
pub const SLIDE_RANGE: f32 = 28.0;
pub const SLIDE_DB: f32 = -3.0;
/// Climbing over a ledge.
pub const MANTLE_RANGE: f32 = 20.0;
/// A reload, a bolt worked, or a weapon drawn: close enough to push someone
/// whose hands are busy.
pub const RELOAD_RANGE: f32 = 16.0;
/// The level (dB) of another player's reload and bolt, and of their draw
/// (cloth and a sling, a quieter recording). A reload is a set of hard clacks:
/// this keeps it no louder than the same player's steps.
const HANDLING_DB: f32 = -10.0;
const DRAW_DB: f32 = -2.0;
/// Where a player's hands are above their feet.
const HANDS: Vector3 = Vector3::new(0.0, 1.2, 0.0);

impl Gait {
    /// The gait of someone on the ground, or None when they take no steps
    /// (sliding, or standing still).
    pub fn of(stance: Stance, sprinting: bool, speed: f32, walk_speed: f32) -> Option<Self> {
        if speed < MIN_STEP_SPEED {
            return None;
        }
        Some(match stance {
            Stance::Sliding => return None,
            // A crawl rustles no louder than a crouched step.
            Stance::Crouching | Stance::Prone => Self::Crouch,
            Stance::Standing if sprinting => Self::Sprint,
            Stance::Standing if speed < walk_speed * QUIET_SPEED_RATIO => Self::Quiet,
            Stance::Standing => Self::Walk,
        })
    }

    pub fn sound(self) -> GaitSound {
        let (stride, level_db, range) = match self {
            Self::Crouch => (1.25, -20.0, 8.0),
            Self::Quiet => (1.6, -16.0, 14.0),
            Self::Walk => (1.9, -11.0, 24.0),
            Self::Sprint => (2.3, -6.0, 36.0),
        };
        GaitSound {
            stride,
            level_db,
            range,
        }
    }
}

/// Distance in metres walked since the last step, and the stride it is
/// counting toward.
#[derive(Clone, Copy, Debug, Default)]
pub struct Stride {
    pub travelled: f32,
    pub length: f32,
}

impl Stride {
    /// Adds `moved` metres at `gait`. True when a step lands.
    pub fn advance(&mut self, moved: f32, gait: Option<Gait>) -> bool {
        let Some(gait) = gait else {
            // Standing still: drift back so the next step is a full stride.
            self.travelled = (self.travelled - 0.02).max(0.0);
            return false;
        };
        // A new gait changes the stride length mid-step: keep the phase, so
        // the bob and the weapon's stride motion do not jump.
        let length = gait.sound().stride;
        if length != self.length && self.length > 0.0 {
            self.travelled *= length / self.length;
        }
        self.length = length;
        self.travelled += moved;
        if self.travelled >= self.length {
            self.travelled -= self.length;
            // A teleport or a frame hitch never fires a burst of steps.
            self.travelled = self.travelled.min(self.length * 0.5);
            return true;
        }
        false
    }

    /// 0 at a step, rising to 1 at the next.
    pub fn phase(&self) -> f32 {
        self.travelled / self.length.max(0.1)
    }
}

/// Level in dB of a sound `distance` metres away whose audible range is
/// `range`, or None beyond it. Close by it is nearly full level; it fades
/// smoothly to silence at the edge, so the range is a clean line.
pub fn falloff_db(distance: f32, range: f32) -> Option<f32> {
    if range <= 0.0 || distance >= range {
        return None;
    }
    let x = (distance / range).max(0.0);
    let gain = (1.0 - x * x).powi(2) / (1.0 + 2.0 * x);
    Some(20.0 * gain.max(1e-5).log10())
}

/// The movement sounds of one other player, at their feet.
///
/// The steps and the body sounds (landings, slides, mantles) play on
/// [`ENEMY_BUS`] or [`TEAM_BUS`], and weapon handling on `WeaponFoley`, each
/// through a few positional voices of its own (`Voices3D`), so a step never
/// cuts off the last one and a landing never loses to the kit's rattle.
pub struct Foley {
    steps: Voices3D,
    body: Voices3D,
    gear: Voices3D,
    /// Their voice: a jump's grunt.
    voice: Voices3D,
    /// Seconds since their last jump grunt.
    since_effort: f32,
    /// Whose bus the voices are on now.
    friendly: Option<bool>,
    stride: Stride,
    was_on_floor: bool,
    air_time: f32,
    fall_speed: f32,
    pushed_off: bool,
    stance: Stance,
    mantling: bool,
    /// Seconds sprinting, for the weapon coming back up when it ends.
    sprint_time: f32,
    /// Metres climbed or descended on a ladder since the last rung's sound.
    rung_travel: f32,
    /// The reload's progress last frame, below 0 when not reloading.
    reload_progress: f32,
    /// The gun in their hands last frame, by its key; None before the first
    /// frame of a life.
    weapon: Option<&'static str>,
    /// Seconds since the last shot of a gun whose bolt or pump is worked by
    /// hand, while its cycle is still going.
    cycle: Option<f32>,
    sounds: HashMap<String, Option<Gd<AudioStreamRandomizer>>>,
    /// Steps, and handling sounds (reloads, bolts, draws), played (tests).
    pub steps_played: u32,
    pub gear_played: u32,
}

/// Another player's reload in progress: how far through its animation it is
/// (0 to 1), and whether the magazine was empty.
#[derive(Clone, Copy, Debug)]
pub struct RemoteReload {
    pub progress: f32,
    pub empty: bool,
}

/// What another player's hands are doing with their weapon this frame.
#[derive(Clone, Copy, Debug)]
pub struct Handling {
    pub weapon: WeaponId,
    /// They fired this frame.
    pub fired: bool,
    pub reload: Option<RemoteReload>,
}

/// What a player is doing this frame, as far as their sounds go.
pub struct Motion {
    pub feet: Vector3,
    pub velocity: Vector3,
    pub on_floor: bool,
    pub stance: Stance,
    pub sprinting: bool,
    pub alive: bool,
    pub mantling: bool,
    /// The climb is a vault over cover.
    pub vaulting: bool,
    pub reloading: bool,
    pub walk_speed: f32,
    /// On a ladder: a rung rings under each step instead of footfalls.
    pub ladder: bool,
}

/// A sprint this long or longer plays the weapon coming back up when it
/// ends (shorter ones barely lowered it), at this level (dB).
const SPRINT_OUT_AFTER: f32 = 0.4;
const SPRINT_OUT_DB: f32 = -10.0;

/// A ladder's rungs ring every this far climbed (the rung spacing).
pub const RUNG_STEP: f32 = 0.3;
/// A rung's ring against a walking step's level (dB).
pub const RUNG_DB: f32 = -2.0;

impl Foley {
    /// Makes the players as children of `owner`.
    pub fn new(owner: &mut Gd<Node3D>) -> Self {
        // Volume comes from `falloff_db` per sound, not from distance. A step
        // rings about 0.4 s, a sprint's stride 0.31 s.
        Self {
            steps: Voices3D::new(owner, "Steps", ENEMY_BUS, 2),
            body: Voices3D::new(owner, "BodyFoley", ENEMY_BUS, 3),
            gear: Voices3D::new(owner, "Gear", weapon_foley::BUS, 3),
            voice: Voices3D::new(owner, "Effort", player_sounds::VOICE_BUS, 1),
            since_effort: player_sounds::JUMP_EFFORT_GAP,
            friendly: None,
            stride: Stride::default(),
            was_on_floor: true,
            air_time: 0.0,
            fall_speed: 0.0,
            pushed_off: false,
            stance: Stance::Standing,
            mantling: false,
            sprint_time: 0.0,
            rung_travel: 0.0,
            reload_progress: -1.0,
            weapon: None,
            cycle: None,
            sounds: HashMap::new(),
            steps_played: 0,
            gear_played: 0,
        }
    }

    /// Advances by one frame of `delta` seconds. `listener` is the camera,
    /// `friendly` whether this player is on the listener's team, `hearing`
    /// how perks change their movement's sound (Dead Silence, Awareness;
    /// `perk::heard`), and `hands` what they do with their weapon.
    pub fn update(
        &mut self,
        motion: &Motion,
        delta: f32,
        listener: Option<Vector3>,
        friendly: bool,
        hearing: Hearing,
        hands: Handling,
    ) {
        self.since_effort += delta;
        if self.friendly != Some(friendly) {
            self.friendly = Some(friendly);
            let bus = if friendly { TEAM_BUS } else { ENEMY_BUS };
            self.steps.set_bus(bus);
            self.body.set_bus(bus);
        }
        let speed = Vector2::new(motion.velocity.x, motion.velocity.z).length();
        let (team_db, team_range) = if friendly {
            (TEAMMATE_DB, TEAMMATE_RANGE)
        } else {
            (ENEMY_DB, 1.0)
        };
        let distance = listener.map_or(f32::INFINITY, |l| l.distance_to(motion.feet));
        // Movement: steps, rungs, jumps, landings, slides, and climbs.
        let level = |base_db: f32, range: f32| {
            falloff_db(distance, range * team_range * hearing.range)
                .map(|d| base_db + d + team_db + hearing.db)
        };
        // Handling noise, which the movement perks leave alone.
        let gear_level = |base_db: f32, range: f32| {
            falloff_db(distance, range * team_range).map(|d| base_db + d + team_db)
        };

        if !motion.alive {
            self.was_on_floor = motion.on_floor;
            self.reload_progress = -1.0;
            self.weapon = None;
            self.cycle = None;
            self.sprint_time = 0.0;
            return;
        }

        // The end of a sprint: their weapon comes back up into their hands
        // (cloth and a handling clack), as the local player hears their own.
        if motion.sprinting {
            self.sprint_time += delta;
        } else {
            if self.sprint_time > SPRINT_OUT_AFTER
                && motion.on_floor
                && !motion.mantling
                && let Some(db) = level(SPRINT_OUT_DB, RELOAD_RANGE)
            {
                self.play_shared_gear("res://assets/audio/foley/sprint_out", motion.feet, db);
            }
            self.sprint_time = 0.0;
        }

        // A ladder: a rung rings under each step, and hanging on it is not
        // falling, so stepping off is not a landing.
        if motion.ladder {
            self.rung_travel += motion.velocity.y.abs() * delta;
            if self.rung_travel >= RUNG_STEP {
                self.rung_travel -= RUNG_STEP;
                let walk = Gait::Walk.sound();
                if let Some(db) = level(walk.level_db + RUNG_DB, walk.range) {
                    self.play_rung(motion.feet, db);
                }
            }
            self.was_on_floor = true;
            self.air_time = 0.0;
            self.fall_speed = 0.0;
            self.pushed_off = false;
        }

        // Steps.
        if motion.on_floor && !motion.ladder {
            let gait = Gait::of(motion.stance, motion.sprinting, speed, motion.walk_speed);
            if self.stride.advance(speed * delta, gait)
                && let Some(gait) = gait
            {
                let sound = gait.sound();
                if let Some(db) = level(sound.level_db, sound.range) {
                    self.play_step(motion.feet, db);
                    if !friendly {
                        // An enemy's step is what the listener most needs to
                        // hear: what matters less makes room for it.
                        acoustics::request_step_focus(1.0 - distance / sound.range);
                    }
                    // A sprinting enemy's kit rattles with every stride. A
                    // teammate's does not: their steps are the light ones.
                    if gait == Gait::Sprint && !friendly {
                        self.play_body(
                            "res://assets/audio/player/step_gear",
                            motion.feet,
                            db - 7.0,
                        );
                    }
                }
            }
        }

        // Leaving the ground and landing.
        if !motion.on_floor && !motion.ladder {
            self.air_time += delta;
            self.fall_speed = self.fall_speed.max(-motion.velocity.y);
            // The push off of a jump (not a walk off a ledge). Velocity is
            // estimated from snapshots, so give it a moment to rise.
            if !self.pushed_off && self.air_time < 0.2 && motion.velocity.y > 1.0 {
                self.pushed_off = true;
                if let Some(db) = level(-4.0, Gait::Walk.sound().range) {
                    self.play_body("res://assets/audio/player/jump", motion.feet, db);
                    if self.since_effort >= player_sounds::JUMP_EFFORT_GAP {
                        self.since_effort = 0.0;
                        self.play_voice(
                            player_sounds::JUMP_EFFORT,
                            motion.feet,
                            db + player_sounds::JUMP_EFFORT_DB + 4.0,
                        );
                    }
                }
            }
        } else if !self.was_on_floor {
            if self.air_time > 0.25 {
                let impact = ((self.fall_speed - 2.0) / 8.0).clamp(0.3, 1.0);
                if let Some(db) = level(20.0 * impact.log10(), LAND_RANGE) {
                    self.play_body("res://assets/audio/player/land", motion.feet, db);
                    self.play_step(motion.feet, db - 3.0);
                }
            }
            self.air_time = 0.0;
            self.fall_speed = 0.0;
            self.pushed_off = false;
            self.stride.travelled = 0.0;
        }
        self.was_on_floor = motion.on_floor;

        if motion.stance == Stance::Sliding
            && self.stance != Stance::Sliding
            && let Some(db) = level(SLIDE_DB, SLIDE_RANGE)
        {
            self.play_body("res://assets/audio/player/slide", motion.feet, db);
        }
        self.stance = motion.stance;

        if motion.mantling
            && !self.mantling
            && let Some(db) = level(-4.0, MANTLE_RANGE)
        {
            self.play_body(player_sounds::climb_sound(motion.vaulting), motion.feet, db);
        }
        self.mantling = motion.mantling;

        // Their hands: the reload's beats, as the first-person one plays
        // them, a bolt or pump worked after a shot, and another weapon drawn.
        let def = hands.weapon.def();
        let key = def.model_key();
        let drawn = self.weapon.is_some_and(|held| held != key);
        self.weapon = Some(key);
        if drawn {
            self.cycle = None;
            if let Some(db) = gear_level(DRAW_DB, RELOAD_RANGE) {
                self.play_shared_gear(&weapon_foley::draw_set(hands.weapon), motion.feet, db);
            }
        }
        match hands.reload.filter(|_| motion.reloading) {
            Some(reload) => {
                self.cycle = None;
                let magazine = matches!(def.reload, Reload::Magazine { .. });
                for &(at, event) in weapon_foley::remote_reload_cues(magazine, reload.empty) {
                    if weapon_foley::crossed(self.reload_progress, reload.progress, at)
                        && let Some(db) = gear_level(HANDLING_DB, RELOAD_RANGE)
                    {
                        self.play_gear(hands.weapon, event, motion.feet, db);
                    }
                }
                self.reload_progress = reload.progress;
            }
            None => self.reload_progress = -1.0,
        }
        if hands.fired && def.cycle_time > 0.0 {
            self.cycle = Some(0.0);
        } else if let Some(before) = self.cycle {
            let now = before + delta;
            for beat in cycle_beats(ClipKind::of(def)) {
                let at = weapon_foley::emit_fraction(beat.name, beat.at, def.cycle_time)
                    * def.cycle_time;
                if weapon_foley::crossed(before, now, at)
                    && let Some(db) = gear_level(HANDLING_DB, RELOAD_RANGE)
                {
                    self.play_gear(hands.weapon, beat.name, motion.feet, db);
                }
            }
            self.cycle = (now < def.cycle_time).then_some(now);
        }
    }

    fn play_gear(&mut self, weapon: WeaponId, event: &str, feet: Vector3, volume_db: f32) {
        let key = format!("{}:{event}", weapon.def().model_key());
        let stream = self
            .sounds
            .entry(key)
            .or_insert_with(|| weapon_foley::remote_sound(weapon, event))
            .clone();
        let Some(stream) = stream else { return };
        self.gear.play(&stream, feet + HANDS, volume_db);
        self.gear_played += 1;
    }

    /// A handling sound every weapon shares (`assets/audio/foley/`), at the
    /// hands.
    fn play_shared_gear(&mut self, base: &str, feet: Vector3, volume_db: f32) {
        let Some(stream) = self.sound(base, 1.04) else {
            return;
        };
        self.gear.play(&stream, feet + HANDS, volume_db);
        self.gear_played += 1;
    }

    fn play_step(&mut self, feet: Vector3, volume_db: f32) {
        let surface = floor_surface(self.steps.node(), feet);
        self.play_on_surface(surface, feet + Vector3::UP * 0.05, volume_db);
    }

    /// A ladder's rung under a foot: a metal step at the hands' height.
    fn play_rung(&mut self, feet: Vector3, volume_db: f32) {
        self.play_on_surface(Surface::Metal, feet + Vector3::UP * 0.6, volume_db);
    }

    fn play_on_surface(&mut self, surface: Surface, at: Vector3, volume_db: f32) {
        let path = format!("res://assets/audio/footsteps/{}", surface.footstep_key());
        let Some(stream) = self.sound(&path, 1.08) else {
            return;
        };
        self.steps.play(&stream, at, volume_db);
        self.steps_played += 1;
    }

    fn play_body(&mut self, base: &str, feet: Vector3, volume_db: f32) {
        let Some(stream) = self.sound(base, 1.05) else {
            return;
        };
        self.body.play(&stream, feet + Vector3::UP * 0.4, volume_db);
    }

    /// A sound from their mouth, on the Voice bus.
    fn play_voice(&mut self, base: &str, feet: Vector3, volume_db: f32) {
        let Some(stream) = self.sound(base, 1.06) else {
            return;
        };
        self.voice
            .play(&stream, feet + Vector3::UP * 1.6, volume_db);
    }

    fn sound(&mut self, base: &str, pitch: f32) -> Option<Gd<AudioStreamRandomizer>> {
        self.sounds
            .entry(base.to_owned())
            .or_insert_with(|| audio::variations(base, pitch))
            .clone()
    }
}

/// What the ground under `feet` is made of.
pub fn floor_surface<T: Inherits<Node3D>>(node: &Gd<T>, feet: Vector3) -> Surface {
    let Some(mut space) = node
        .upcast_ref::<Node3D>()
        .get_world_3d()
        .and_then(|w| w.get_direct_space_state())
    else {
        return Surface::Concrete;
    };
    let from = feet + Vector3::UP * 0.3;
    let Some(query) = PhysicsRayQueryParameters3D::create_ex(from, feet + Vector3::DOWN * 0.6)
        .collision_mask(WORLD_LAYER)
        .done()
    else {
        return Surface::Concrete;
    };
    let hit = space.intersect_ray(&query);
    if hit.is_empty() {
        return Surface::Concrete;
    }
    let collider = hit.get_or_nil("collider").try_to::<Gd<Node>>().ok();
    let face = hit.get_or_nil("face_index").try_to::<i32>().unwrap_or(-1);
    surface_at(collider.as_ref(), face)
}

#[cfg(test)]
mod tests {
    use super::*;

    const WALK: f32 = 5.0;

    #[test]
    fn gaits_follow_stance_and_speed() {
        assert_eq!(Gait::of(Stance::Standing, false, 0.2, WALK), None);
        assert_eq!(Gait::of(Stance::Sliding, false, 7.0, WALK), None);
        assert_eq!(
            Gait::of(Stance::Crouching, false, 2.6, WALK),
            Some(Gait::Crouch)
        );
        assert_eq!(
            Gait::of(Stance::Standing, true, 7.4, WALK),
            Some(Gait::Sprint)
        );
        assert_eq!(
            Gait::of(Stance::Standing, false, 5.0, WALK),
            Some(Gait::Walk)
        );
        // Aiming down sights slows a walk into a quiet one.
        assert_eq!(
            Gait::of(Stance::Standing, false, 3.0, WALK),
            Some(Gait::Quiet)
        );
    }

    #[test]
    fn louder_gaits_carry_further_and_stride_longer() {
        let gaits = [Gait::Crouch, Gait::Quiet, Gait::Walk, Gait::Sprint];
        for pair in gaits.windows(2) {
            let (a, b) = (pair[0].sound(), pair[1].sound());
            assert!(a.level_db < b.level_db);
            assert!(a.range < b.range);
            assert!(a.stride < b.stride);
        }
    }

    #[test]
    fn falloff_is_full_close_by_and_silent_at_the_range() {
        assert!(falloff_db(0.0, 20.0).unwrap().abs() < 1e-4);
        assert!(falloff_db(20.0, 20.0).is_none());
        assert!(falloff_db(25.0, 20.0).is_none());
        let mut last = 0.1;
        for d in 0..20 {
            let db = falloff_db(d as f32, 20.0).unwrap();
            assert!(db < last, "falls off with distance");
            last = db;
        }
        // Still clearly audible at half range.
        assert!(falloff_db(10.0, 20.0).unwrap() > -14.0);
    }

    #[test]
    fn a_step_lands_once_per_stride() {
        let mut stride = Stride::default();
        let mut steps = 0;
        // Ten metres of walking at 60 frames per second.
        for _ in 0..120 {
            if stride.advance(5.0 / 60.0, Some(Gait::Walk)) {
                steps += 1;
            }
        }
        let expected = (10.0 / Gait::Walk.sound().stride) as i32;
        assert!((steps - expected).abs() <= 1, "{steps} steps");
    }

    #[test]
    fn a_teleport_fires_one_step_not_a_burst() {
        let mut stride = Stride::default();
        assert!(stride.advance(40.0, Some(Gait::Sprint)));
        assert!(!stride.advance(0.1, Some(Gait::Sprint)));
    }

    #[test]
    fn a_change_of_gait_keeps_the_stride_phase() {
        let mut stride = Stride::default();
        stride.advance(0.0, Some(Gait::Walk));
        stride.advance(Gait::Walk.sound().stride * 0.4, Some(Gait::Walk));
        let before = stride.phase();
        stride.advance(0.0, Some(Gait::Sprint));
        assert!(
            (stride.phase() - before).abs() < 1e-5,
            "{before} -> {}",
            stride.phase()
        );
    }
}
