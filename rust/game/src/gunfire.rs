//! Other players' gunfire, positional, from the same layers as the local
//! player's own gun (`WeaponView`): every weapon sounds like itself, so you
//! can tell an M40 from an AK by ear.
//!
//! Distance changes the character of a shot, not just its level:
//!
//! - **Near** (under about 50 m): the crack and punch (`snap`, `body`) fall
//!   off with the square of distance, and the echo (`tail`) only with
//!   distance. A gun built for the four acoustic spaces has one tail per
//!   space (`tail_open`, `tail_walls`, `tail_small`, `tail_hall`), mixed by
//!   `acoustics::shot_space`: the shooter's room, or outdoors open ground or
//!   near walls as the listener hears it. Older guns have the terrain echo
//!   and, from a shooter inside a reverb zone, the room (`tail_indoor`).
//! - **Mid** (about 25 to 200 m) and **far** (beyond about 100 m): real
//!   recordings of the same gun from down the range (`mid`, `far`), already
//!   dark with distance, cross-faded in as the near layers fade out, falling
//!   6 dB per doubling of distance.
//!
//! A suppressor takes the crack and most of the echo off, as it does for the
//! local player's own gun, and with them the distance: past
//! [`SUPPRESSED_RANGE`] a suppressed shot is not heard at all.
//!
//! And a shot is heard when its sound arrives: at the speed of sound, so a
//! shot 170 m away lands half a second after its muzzle flash. A round that
//! passes the listener cracks before its report (`bullets`).

use std::collections::HashMap;

use godot::classes::audio_stream_player_3d::AttenuationModel;
use godot::classes::{AudioStreamPlayer3D, AudioStreamRandomizer, Node3D};
use godot::global::randf_range;
use godot::prelude::*;
use shooter_sim::weapon::{Attachment, WeaponId};

use crate::acoustics::{self, SPEED_OF_SOUND, SpaceMix};
use crate::audio;
use crate::engine_cache::{EngineCache, EngineCacheKey};
use crate::viewmodel::{base_weapon, view_scene_property};

/// Distance (metres) the crack and punch stay at full level, then fall 12 dB
/// per doubling.
const NEAR_UNIT: f32 = 12.0;
/// Distance the echo stays at full level, then falls 6 dB per doubling.
const FAR_UNIT: f32 = 26.0;
/// Other players' shots against the local player's own gun. A positional sound
/// straight ahead already plays 3 dB under a plain one (Godot splits its power
/// between the two sides), and a rifle a room away should still stand over
/// the boots under it.
const REMOTE_DB: f32 = -2.0;
/// Where the mid and far layers start falling 6 dB per doubling (metres).
const MID_REFERENCE: f32 = 40.0;
const FAR_REFERENCE: f32 = 120.0;
/// Level of the mid and far layers at the reference, before each gun's own trim
/// (`mid_db`, `far_db` in its view scene), so a shot never gets louder with
/// distance: about 4 dB down at 50 m and 11 from 100 m on.
const MID_DB: f32 = 0.8;
const FAR_DB: f32 = -9.0;
/// The bus distant layers play on; it sends into Weapons.
const DISTANT_BUS: &str = "WeaponsDistant";
/// A suppressor swaps the close layer for its own recording (`sup`), this far
/// under the open one, and takes this much off the body and the tails (dB): how
/// the local player hears their own (`viewmodel`), about 6 LU down in all.
pub const SUPPRESSED_DB: [f32; 3] = [4.0, 17.0, 17.0];
/// What it takes off the action, which is what stands out then (dB).
pub const SUPPRESSED_MECH_DB: f32 = 3.0;
/// And this much more off every layer for everyone else (dB): Call of Duty lets
/// you hear your own gun, and hides it from the other team.
const SUPPRESSED_REMOTE_DB: f32 = 10.0;
/// The last round's action over an ordinary one (dB).
pub const LAST_ROUND_DB: f32 = 4.0;
/// A shot after a pause this long (seconds) is a first shot: its thump plays
/// this much louder (dB), and the rounds of a burst sit under it.
const FIRST_SHOT_GAP: f32 = 0.3;
const FIRST_SHOT_DB: f32 = 2.0;
/// Suppressed fire falls off from this much closer, and is gone by this far
/// (metres): heard in the same lane, not across the map.
const SUPPRESSED_UNIT: f32 = 0.5;
pub const SUPPRESSED_RANGE: f32 = 45.0;
/// Teammates' fire sits under enemies' at the same distance.
const TEAMMATE_DB: f32 = -4.0;
/// Highs lost to the air and the ground on the way, above
/// `AIR_CUTOFF_HZ` (dB per metre, up to `AIR_MAX_DB`).
const AIR_DB: f32 = 0.12;
const AIR_MAX_DB: f32 = 12.0;
const AIR_CUTOFF_HZ: f32 = 5000.0;
/// Voices for each distant recording: 2 s long, and full auto lays one over
/// the next every 60 to 100 ms, so with two each was cut after a tenth.
const DISTANT_VOICES: i32 = 8;
/// Shots waiting for their sound to arrive, at most.
const PENDING_MAX: usize = 8;

/// How much of each distance layer plays at `distance` metres: (near, mid,
/// far), each 0 to 1, cross-fading so the sum stays about even.
pub fn layer_weights(distance: f32) -> (f32, f32, f32) {
    // A raised-cosine ramp from 0 at `a` to 1 at `b`.
    let ramp = |a: f32, b: f32| {
        let t = ((distance - a) / (b - a)).clamp(0.0, 1.0);
        0.5 - 0.5 * (std::f32::consts::PI * t).cos()
    };
    let near = 1.0 - ramp(30.0, 70.0);
    let mid = ramp(20.0, 45.0) * (1.0 - ramp(140.0, 220.0));
    let far = ramp(100.0, 170.0);
    (near, mid, far)
}

/// How much louder (dB) the thump of a shot plays `since` seconds after the one
/// before it.
pub fn first_shot_db(since: f32) -> f32 {
    if since > FIRST_SHOT_GAP {
        FIRST_SHOT_DB
    } else {
        0.0
    }
}

/// How much of a suppressed shot is left at `distance` metres: all of it up
/// close, nothing past [`SUPPRESSED_RANGE`].
fn suppressed_weight(distance: f32) -> f32 {
    let t = (distance / SUPPRESSED_RANGE).clamp(0.0, 1.0);
    1.0 - t * t
}

/// The level (dB) of a mid or far layer at `distance`, with its own
/// reference distance: flat inside it, then 6 dB per doubling.
fn distance_db(distance: f32, reference: f32) -> f32 {
    -6.0 * (distance / reference).max(1.0).log2()
}

thread_local! {
    /// Every weapon's layers, shared by all players: reading a weapon's scene
    /// and finding its files took 6 to 8 ms, in the middle of the first shot
    /// each player fired with it.
    static GUNS: EngineCache<HashMap<WeaponId, Option<GunSounds>>> = EngineCache::default();
}

/// The layers of `weapon`, whatever is fitted to it. Asking once behind the
/// loading screen (`CorpseYard::prepare`) keeps the first shot from it.
pub fn precache(weapon: WeaponId) {
    let _ = sounds(weapon);
}

fn sounds(weapon: WeaponId) -> Option<GunSounds> {
    let base = base_weapon(weapon);
    GUNS.with_borrow_mut(|guns| guns.entry(base).or_insert_with(|| load(base)).clone())
}

/// One weapon's layers and levels, from its view scene.
#[derive(Clone)]
struct GunSounds {
    snap: Gd<AudioStreamRandomizer>,
    /// The close layer through a suppressor.
    muffled: Option<Gd<AudioStreamRandomizer>>,
    /// None for the RL-4, whose snap and tail are the whole firing.
    body: Option<Gd<AudioStreamRandomizer>>,
    tail: Option<Gd<AudioStreamRandomizer>>,
    tail_indoor: Option<Gd<AudioStreamRandomizer>>,
    /// One tail per acoustic space (`acoustics::SPACES`), if built that way.
    spaces: [Option<Gd<AudioStreamRandomizer>>; 4],
    mid: Option<Gd<AudioStreamRandomizer>>,
    far: Option<Gd<AudioStreamRandomizer>>,
    /// Snap, body, and tail levels in dB, then those of the shot from down the
    /// range.
    levels: [f32; 3],
    mid_level: f32,
    far_level: f32,
    pitch: f32,
}

/// A shot whose sound has not reached the listener yet.
struct Pending {
    left: f32,
    weapon: WeaponId,
    muzzle: Vector3,
    distance: f32,
    space: SpaceMix,
    friendly: bool,
}

/// The gunshot players of one other player, at their muzzle.
pub struct Gunfire {
    snap: Gd<AudioStreamPlayer3D>,
    body: Gd<AudioStreamPlayer3D>,
    tail: Gd<AudioStreamPlayer3D>,
    /// One player per acoustic space, for four-space guns.
    spaces: [Gd<AudioStreamPlayer3D>; 4],
    mid: Gd<AudioStreamPlayer3D>,
    far: Gd<AudioStreamPlayer3D>,
    pending: Vec<Pending>,
    /// Seconds since the last shot played.
    since: f32,
    /// Shots played (tests).
    pub shots_played: u32,
    /// The level (dB) of the latest shot's close layer (tests).
    pub last_level: f32,
}

impl Gunfire {
    /// Makes the players as children of `owner`.
    pub fn new(owner: &mut Gd<Node3D>) -> Self {
        let mut make = |name: &str, model: AttenuationModel, unit: f32, polyphony: i32| {
            let mut player = AudioStreamPlayer3D::new_alloc();
            player.set_name(name);
            player.set_bus("Weapons");
            player.set_attenuation_model(model);
            player.set_unit_size(unit);
            player.set_max_polyphony(polyphony);
            player.set_max_distance(0.0);
            audio::no_distance_filter(&mut player);
            owner.add_child(&player);
            player
        };
        let spaces = acoustics::SPACES.map(|space| {
            make(
                &format!("ShotTail_{space}"),
                AttenuationModel::INVERSE_DISTANCE,
                FAR_UNIT,
                audio::TAIL_VOICES,
            )
        });
        let disabled = AttenuationModel::DISABLED;
        let mut mid = make("ShotMid", disabled, 1.0, DISTANT_VOICES);
        let mut far = make("ShotFar", disabled, 1.0, DISTANT_VOICES);
        // Distant fire gives way to close fire (`acoustics::request_duck`).
        mid.set_bus(DISTANT_BUS);
        far.set_bus(DISTANT_BUS);
        Self {
            // Room for whole-shot snaps to overlap (`audio::WHOLE_SHOT_VOICES`).
            snap: make(
                "ShotSnap",
                AttenuationModel::INVERSE_SQUARE_DISTANCE,
                NEAR_UNIT,
                audio::WHOLE_SHOT_VOICES,
            ),
            body: make(
                "ShotBody",
                AttenuationModel::INVERSE_SQUARE_DISTANCE,
                NEAR_UNIT,
                audio::CLOSE_VOICES,
            ),
            // One echo at a time, as for the local gun, so full auto does not smear.
            tail: make("ShotTail", AttenuationModel::INVERSE_DISTANCE, FAR_UNIT, 1),
            spaces,
            // Their level comes from `distance_db`; the recordings are already
            // dark with distance.
            mid,
            far,
            pending: Vec::new(),
            since: f32::INFINITY,
            shots_played: 0,
            last_level: 0.0,
        }
    }

    /// One shot of `weapon` from `muzzle`. It plays once its sound reaches
    /// `listener` (now, without one); `space` is the shot's mix of acoustic
    /// spaces (`acoustics::shot_space`), and `friendly` whether a teammate
    /// fired it. False when the weapon has no gunshot layers.
    pub fn fire(
        &mut self,
        weapon: WeaponId,
        muzzle: Vector3,
        listener: Option<Vector3>,
        space: SpaceMix,
        friendly: bool,
    ) -> bool {
        if sounds(weapon).is_none() {
            return false;
        }
        let distance = listener.map_or(0.0, |l| l.distance_to(muzzle));
        let delay = distance / SPEED_OF_SOUND;
        if delay < 0.01 || self.pending.len() >= PENDING_MAX {
            self.play(weapon, muzzle, distance, space, friendly);
        } else {
            self.pending.push(Pending {
                left: delay,
                weapon,
                muzzle,
                distance,
                space,
                friendly,
            });
        }
        true
    }

    /// Plays the shots whose sound has arrived.
    pub fn update(&mut self, delta: f32) {
        self.since += delta;
        if self.pending.is_empty() {
            return;
        }
        let mut due = Vec::new();
        self.pending.retain_mut(|p| {
            p.left -= delta;
            if p.left <= 0.0 {
                due.push((p.weapon, p.muzzle, p.distance, p.space, p.friendly));
                false
            } else {
                true
            }
        });
        for (weapon, muzzle, distance, space, friendly) in due {
            self.play(weapon, muzzle, distance, space, friendly);
        }
    }

    fn play(
        &mut self,
        weapon: WeaponId,
        muzzle: Vector3,
        distance: f32,
        space: SpaceMix,
        friendly: bool,
    ) {
        let Some(mut gun) = sounds(weapon) else {
            return;
        };
        if friendly {
            gun.levels = gun.levels.map(|level| level + TEAMMATE_DB);
            gun.mid_level += TEAMMATE_DB;
            gun.far_level += TEAMMATE_DB;
        }
        gun.levels[1] += first_shot_db(self.since);
        self.since = 0.0;
        let suppressed = weapon.def().fitted.has(Attachment::Suppressor);
        let pitch = randf_range(0.97, 1.03) as f32 * gun.pitch;
        let (mut near, mut mid, mut far) = layer_weights(distance);
        let mut unit = 1.0;
        let mut duck = acoustics::duck_for_distance(distance);
        if suppressed {
            if distance >= SUPPRESSED_RANGE {
                self.shots_played += 1;
                return;
            }
            for (level, cut) in gun.levels.iter_mut().zip(SUPPRESSED_DB) {
                *level -= cut + SUPPRESSED_REMOTE_DB;
            }
            if let Some(muffled) = gun.muffled.take() {
                gun.snap = muffled;
            }
            // The recordings from down the range are of open shots.
            (near, mid, far) = (suppressed_weight(distance), 0.0, 0.0);
            unit = SUPPRESSED_UNIT;
            duck *= 0.3;
        }
        self.last_level = gun.levels[0] + 20.0 * near.max(1e-4).log10();
        acoustics::request_duck(duck);
        self.snap.set_unit_size(NEAR_UNIT * unit);
        self.body.set_unit_size(NEAR_UNIT * unit);
        self.tail.set_unit_size(FAR_UNIT * unit);
        for player in &mut self.spaces {
            player.set_unit_size(FAR_UNIT * unit);
        }
        // Older guns: the room's tail from a shooter indoors.
        let indoors = space[2] + space[3] > 0.5;
        let tail = if indoors {
            gun.tail_indoor.as_ref().or(gun.tail.as_ref())
        } else {
            gun.tail.as_ref()
        };
        for ((player, stream), share) in self.spaces.iter_mut().zip(&gun.spaces).zip(space) {
            let Some(stream) = stream else { continue };
            let (level, weight) = (gun.levels[2], near * share);
            play_layer(player, stream, muzzle, level, weight, pitch, Some(distance));
        }
        let layers = [
            (&mut self.snap, Some(&gun.snap), gun.levels[0], near, true),
            (&mut self.body, gun.body.as_ref(), gun.levels[1], near, true),
            (&mut self.tail, tail, gun.levels[2], near, true),
            (
                &mut self.mid,
                gun.mid.as_ref(),
                gun.mid_level + MID_DB + distance_db(distance, MID_REFERENCE),
                mid,
                false,
            ),
            (
                &mut self.far,
                gun.far.as_ref(),
                gun.far_level + FAR_DB + distance_db(distance, FAR_REFERENCE),
                far,
                false,
            ),
        ];
        for (player, stream, level, weight, near) in layers {
            let Some(stream) = stream else { continue };
            let air = near.then_some(distance);
            play_layer(player, stream, muzzle, level, weight, pitch, air);
        }
        self.shots_played += 1;
    }
}

/// The highs (above `AIR_CUTOFF_HZ`) a shot loses over `distance` metres.
fn air_loss_db(distance: f32) -> f32 {
    (distance * AIR_DB).min(AIR_MAX_DB)
}

/// Takes the highs off a near layer at `level` by how far its sound came. The
/// mid and far recordings are already dark with distance.
///
/// Godot scales its filter by how far the sound is turned down, counting the
/// player's volume as if it were distance: left alone, it took 8 dB off the
/// highs of a rifle fired 3 m away. This asks for what the distance alone
/// takes, whatever the level.
fn air_filter(player: &mut Gd<AudioStreamPlayer3D>, distance: f32, level: f32) {
    let ratio = distance / player.get_unit_size().max(0.1);
    let doublings = ratio.max(1.0).log2();
    let fall = match player.get_attenuation_model() {
        AttenuationModel::INVERSE_SQUARE_DISTANCE => 12.04 * doublings,
        AttenuationModel::INVERSE_DISTANCE => 6.02 * doublings,
        _ => 0.0,
    };
    let scale = 1.0 - 10f32.powf((level - fall) / 20.0).min(0.95);
    player.set_attenuation_filter_cutoff_hz(AIR_CUTOFF_HZ);
    player.set_attenuation_filter_db(-air_loss_db(distance) / scale);
}

/// Plays one layer of a shot at `muzzle`, `weight` (0 to 1) of its `level`,
/// through `air` metres of air (None for a recording made at a distance).
#[allow(clippy::too_many_arguments)]
fn play_layer(
    player: &mut Gd<AudioStreamPlayer3D>,
    stream: &Gd<AudioStreamRandomizer>,
    muzzle: Vector3,
    level: f32,
    weight: f32,
    pitch: f32,
    air: Option<f32>,
) {
    if weight < 0.02 {
        return;
    }
    player.set_global_position(muzzle);
    // Changing the stream would cut off shots still ringing.
    if player.get_stream().map(|s| s.instance_id()) != Some(stream.instance_id()) {
        player.set_stream(stream);
    }
    let level = level + 20.0 * weight.max(1e-4).log10();
    player.set_volume_db(level);
    // Never louder than the gun's own level up close.
    player.set_max_db(level.max(-80.0));
    player.set_pitch_scale(pitch);
    if let Some(distance) = air {
        air_filter(player, distance, level);
    }
    player.play();
}

/// A weapon's gunshot layers: its own (or borrowed, `sound_from`) folder and
/// the levels its view scene sets, as `WeaponView` builds them.
fn load(weapon: WeaponId) -> Option<GunSounds> {
    let read = |name: &str| view_scene_property(weapon, ".", name);
    let float = |name: &str, default: f32| {
        read(name)
            .and_then(|v| v.try_to::<f32>().ok())
            .unwrap_or(default)
    };
    let borrowed = read("sound_from")
        .and_then(|v| v.try_to::<GString>().ok())
        .map(|s| s.to_string())
        .unwrap_or_default();
    let own = weapon.def().model_key().to_owned();
    let key = audio::shot_source(&own, &borrowed);
    let dir = format!("res://assets/audio/weapons/{key}");
    let layer = |name: &str| audio::variations(&format!("{dir}/{name}"), 1.0);
    // The distant recordings, the gun's own first.
    let distant = |name: &str| {
        [&own, &borrowed]
            .into_iter()
            .filter(|k| !k.is_empty())
            .find_map(|k| audio::variations(&format!("res://assets/audio/weapons/{k}/{name}"), 1.0))
    };
    // `WeaponView`'s defaults, for scenes that leave them unset.
    let volume = float("fire_volume_db", -6.0) + REMOTE_DB;
    Some(GunSounds {
        snap: layer("snap")?,
        muffled: layer("sup"),
        body: layer("body"),
        tail: layer("tail"),
        tail_indoor: layer("tail_indoor"),
        spaces: acoustics::SPACES.map(|space| layer(&format!("tail_{space}"))),
        mid: distant("mid"),
        far: distant("far"),
        levels: [
            volume + float("snap_db", 2.0),
            volume + float("body_db", 0.0),
            volume + float("tail_db", -3.0),
        ],
        mid_level: volume + float("mid_db", 0.0),
        far_level: volume + float("far_db", 0.0),
        pitch: float("fire_pitch", 1.0),
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A shot's level by distance, up to a constant, from layers as loud as the
    /// M4's own recordings (`gun_levels_test.gd` holds every gun to them).
    fn shot_db(distance: f32) -> f32 {
        // Near (at its view's levels), mid, and far, LUFS through the mixer.
        const M4: [f32; 3] = [-23.2, -27.0, -26.6];
        let (near, mid, far) = layer_weights(distance);
        // The close shot carries two fifths of it, the tail the rest.
        let crack_db = M4[0] - 4.2 - 12.0 * (distance / NEAR_UNIT).max(1.0).log2();
        let tail_db = M4[0] - 2.2 - 6.0 * (distance / FAR_UNIT).max(1.0).log2();
        let mid_db = M4[1] + MID_DB + distance_db(distance, MID_REFERENCE);
        let far_db = M4[2] + FAR_DB + distance_db(distance, FAR_REFERENCE);
        let power = |db: f32, weight: f32| weight * weight * 10f32.powf(db / 10.0);
        let near = power(crack_db, near) + power(tail_db, near);
        10.0 * (near + power(mid_db, mid) + power(far_db, far)).log10()
    }

    #[test]
    fn a_shot_only_gets_quieter_with_distance() {
        // Within a dB: two layers playing at once add up a little.
        let mut quietest = f32::INFINITY;
        for metres in (5..=300).step_by(5) {
            let now = shot_db(metres as f32);
            assert!(now < quietest + 1.0, "{metres} m: {now} after {quietest}");
            quietest = quietest.min(now);
        }
        let fall = |d: f32| shot_db(5.0) - shot_db(d);
        assert!((3.0..8.0).contains(&fall(50.0)), "{}", fall(50.0));
        assert!((8.0..14.0).contains(&fall(100.0)), "{}", fall(100.0));
        assert!((11.0..18.0).contains(&fall(200.0)), "{}", fall(200.0));
    }

    #[test]
    fn layers_cross_fade_with_distance() {
        assert_eq!(layer_weights(10.0), (1.0, 0.0, 0.0));
        let (near, mid, far) = layer_weights(50.0);
        assert!(near > 0.2 && near < 0.9 && mid > 0.99 && far == 0.0);
        let (near, mid, far) = layer_weights(130.0);
        assert!(near == 0.0 && mid > 0.9 && far > 0.2);
        let (near, mid, far) = layer_weights(300.0);
        assert!(near == 0.0 && mid == 0.0 && far == 1.0);
    }

    #[test]
    fn the_air_takes_highs_by_distance_only() {
        assert!(air_loss_db(3.0) < 0.5);
        assert!((air_loss_db(50.0) - 6.0).abs() < 1e-4);
        assert_eq!(air_loss_db(500.0), AIR_MAX_DB);
    }

    #[test]
    fn a_suppressed_shot_fades_out_inside_its_range() {
        assert_eq!(suppressed_weight(0.0), 1.0);
        assert!(suppressed_weight(20.0) > 0.7);
        assert_eq!(suppressed_weight(SUPPRESSED_RANGE), 0.0);
        assert_eq!(suppressed_weight(200.0), 0.0);
    }

    #[test]
    fn a_first_shot_hits_harder_than_the_rounds_of_a_burst() {
        assert_eq!(first_shot_db(0.075), 0.0);
        assert_eq!(first_shot_db(1.0), FIRST_SHOT_DB);
        assert_eq!(first_shot_db(f32::INFINITY), FIRST_SHOT_DB);
    }

    #[test]
    fn distant_layers_fall_six_db_per_doubling() {
        assert_eq!(distance_db(20.0, 40.0), 0.0);
        assert!((distance_db(80.0, 40.0) + 6.0).abs() < 1e-4);
        assert!((distance_db(160.0, 40.0) + 12.0).abs() < 1e-4);
    }
}
