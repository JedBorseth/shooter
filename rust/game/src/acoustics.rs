//! Room sound and occlusion, both judged from where the listener (the current
//! camera) is.
//!
//! **Reverb zones.** A map marks its tunnels and rooms with `ReverbZone` boxes.
//! While the camera is inside one, `AudioEnvironment` blends a reverb onto the
//! Effects and Footsteps buses toward that zone's settings, and back off
//! outside. Judging by the listener rather than by each source (as `Area3D`
//! reverb buses do) covers sounds that are not positional, and a fight in one
//! room is heard in that room's acoustics. Gunshots carry their own baked
//! tails, so the Weapons bus gets no engine reverb on top.
//!
//! **Acoustic spaces.** A gun's tail comes in four spaces, the way Black Ops
//! builds them: open ground, near walls (outdoors with walls close by), a
//! small room and a big hall. [`listener_space`] says how much of each the
//! listener hears now: indoors by the reverb zone around them (a zone is a
//! small room or a hall by its `space`, or by its size), outdoors by how many
//! walls the slapback rays find close by. [`shot_space`] does the same for
//! someone else's shot: the shooter's room if they are inside one, else the
//! listener's outdoor mix. Guns built before the four spaces still pick their
//! outdoor or indoor tail by [`listener_indoors`].
//!
//! **Slapback.** Outdoors, a shot answers off the nearest walls: the
//! environment keeps the distance to the walls around the listener (one ray
//! a frame, in turn over eight directions), and [`AudioEnvironment::slapback`]
//! plays a distant copy of the shot at the two nearest within 45 m, delayed
//! by the sound's round trip.
//!
//! **Occlusion.** Every playing `AudioStreamPlayer3D` is checked against the
//! world with a ray from the listener. A sound behind a wall gets quieter and
//! plays through a low-pass copy of its bus (`"<bus> (occluded)"`, made on
//! demand), so gunfire and footsteps in the next room sound muffled.
//!
//! **Front and back.** Stereo panning puts a sound left or right but cannot
//! tell in front from behind. A sound behind the listener plays through a copy
//! of its bus with its highs shelved down (`"<bus> (behind)"`), the way the
//! head shadows sound from behind, so a step behind you sounds different from
//! one ahead. Every source also gets the panning strength of the audio mix
//! (`set_panning_strength`, from Settings).
//!
//! **Height.** Stereo panning cannot say that someone is upstairs, so a sound
//! from another floor changes tone: lighter from above, heavier from below.
//!
//! **Priority.** Close gunfire, and an enemy's footstep in earshot, turn what
//! matters less down for a moment ([`DUCKS`]).
//!
//! The volume and bus a sound has when it starts playing are what it goes
//! back to, and a change made while it plays (a new footstep's level) is kept.

use godot::classes::audio_stream_player_3d::AttenuationModel;
use godot::classes::{
    AudioEffect, AudioEffectAmplify, AudioEffectHighShelfFilter, AudioEffectLowPassFilter,
    AudioEffectLowShelfFilter, AudioEffectReverb, AudioServer, AudioStreamPlayer3D,
    AudioStreamRandomizer, INode, INode3D, PhysicsRayQueryParameters3D,
};
use godot::prelude::*;

use crate::audio;
use crate::footsteps::ENEMY_BUS;
use crate::player_sounds;
use crate::target::WORLD_LAYER;

/// Buses the zone reverb is blended onto. Not Weapons: gunshots have their
/// own indoor tails.
const REVERB_BUSES: [&str; 2] = ["Effects", "Footsteps"];
/// Directions around the listener whose nearest wall is tracked, for slapback.
const WALL_DIRECTIONS: usize = 8;
/// Walls further than this give no slapback (metres).
const SLAPBACK_RANGE: f32 = 45.0;
/// Echoes that ring together off each wall, enough for full auto.
const ECHO_VOICES: i32 = 6;
/// Walls closer than this are part of the shot itself.
const SLAPBACK_MIN: f32 = 3.0;
/// Walls within this distance make the listener "near walls" (metres); this
/// many directions with one makes it fully so.
const NEAR_WALLS_RANGE: f32 = 15.0;
const NEAR_WALLS_FULL: usize = 3;
/// A zone left on `Auto` is a big hall from this volume (m³) or this longest
/// side (m); smaller ones are small rooms.
const HALL_VOLUME: f32 = 1500.0;
const HALL_SIDE: f32 = 22.0;

/// The acoustic spaces a gun's tail is built for, in this order: the files are
/// `tail_<name>_N` in the gun's folder.
pub const SPACES: [&str; 4] = ["open", "walls", "small", "hall"];
/// How much of each of [`SPACES`] is heard, summing to 1.
pub type SpaceMix = [f32; 4];
/// Speed of sound, m/s.
pub const SPEED_OF_SOUND: f32 = 343.0;

/// Priority: the sound that matters most turns down what matters less, by
/// these many dB, so it stays clear without a bus compressor pumping
/// everything. Two things ask for it: close gunfire (the local player's own,
/// or anyone's within `DUCK_RANGE` metres), and an enemy's footstep the
/// listener can hear (`request_step_focus`). Enemies' steps play on the
/// Footsteps bus itself and nothing turns them down.
struct Duck {
    bus: &'static str,
    gunfire_db: f32,
    step_db: f32,
    /// What a step takes off above `STEP_SHELF_HZ` as well.
    step_shelf_db: f32,
}
const DUCKS: [Duck; 8] = [
    // The local player's own steps, and teammates' through the bus they share.
    Duck {
        bus: "FootstepsOwn",
        gunfire_db: 4.0,
        step_db: 5.0,
        step_shelf_db: 0.0,
    },
    Duck {
        bus: "WeaponsDistant",
        gunfire_db: 6.0,
        step_db: 4.0,
        step_shelf_db: 0.0,
    },
    // The echo of the local player's own shots: it fills the gaps between
    // rounds, which is where a step is heard. It gives up the band a step lives
    // in and keeps its boom, and the shots themselves are left alone, so the gun
    // stays as strong.
    Duck {
        bus: "WeaponTails",
        gunfire_db: 0.0,
        step_db: 4.0,
        step_shelf_db: 18.0,
    },
    // What a shot has left after its crack: it gives up the same band and keeps
    // its weight, so a burst stays a wall with room in it for a step.
    Duck {
        bus: "WeaponBody",
        gunfire_db: 0.0,
        step_db: 0.0,
        step_shelf_db: 15.0,
    },
    // The action comes home in the same gaps, all of it in a step's band.
    Duck {
        bus: "WeaponMech",
        gunfire_db: 0.0,
        step_db: 8.0,
        step_shelf_db: 10.0,
    },
    // Fired cases hitting the floor fill the same gaps.
    Duck {
        bus: "Casings",
        gunfire_db: 0.0,
        step_db: 9.0,
        step_shelf_db: 9.0,
    },
    // The local player's own breath sits in a step's band, and is loudest when
    // they are hurt and listening hardest.
    Duck {
        bus: player_sounds::BREATH_BUS,
        gunfire_db: 0.0,
        step_db: 8.0,
        step_shelf_db: 8.0,
    },
    // Gunfire already pulls the ambience down (its GunfireDuck compressor).
    Duck {
        bus: "Ambience",
        gunfire_db: 0.0,
        step_db: 8.0,
        step_shelf_db: 0.0,
    },
];
pub const DUCK_RANGE: f32 = 15.0;
/// Seconds the gunfire duck takes to let go, and the footstep one: long
/// enough to hold from one step of a sprint or a walk to the next.
const DUCK_RELEASE: f32 = 0.35;
const FOCUS_RELEASE: f32 = 0.6;
/// How much of its range an enemy's step may be through and still get the
/// whole duck; from there it eases off to the edge.
const FOCUS_FULL: f32 = 0.5;
const DUCK_NAME: &str = "PriorityDuck";
/// Where the shelf of `step_shelf_db` turns: a step is told by what it has from
/// 1 to 8 kHz.
const STEP_SHELF_HZ: f32 = 900.0;
const SHELF_NAME: &str = "StepShelf";

thread_local! {
    /// How far indoors the listener is, 0 to 1, blended.
    static LISTENER_INDOORS: std::cell::Cell<f32> = const { std::cell::Cell::new(0.0) };
    /// The listener's mix of acoustic spaces, blended.
    static LISTENER_SPACE: std::cell::Cell<SpaceMix> = const { std::cell::Cell::new([1.0, 0.0, 0.0, 0.0]) };
    /// The strongest duck asked for since the environment last looked.
    static DUCK_REQUEST: std::cell::Cell<f32> = const { std::cell::Cell::new(0.0) };
    /// The same for the footstep focus.
    static FOCUS_REQUEST: std::cell::Cell<f32> = const { std::cell::Cell::new(0.0) };
}

/// Asks for the loudness-priority duck at `strength` (0 to 1): the local
/// player's shot is 1, another player's falls off over `DUCK_RANGE`.
pub fn request_duck(strength: f32) {
    DUCK_REQUEST.with(|c| c.set(c.get().max(strength.clamp(0.0, 1.0))));
}

/// Asks for room for an enemy's footstep that is `nearness` of the way from
/// the edge of its hearing range (0) to the listener (1).
pub fn request_step_focus(nearness: f32) {
    let strength = (nearness / FOCUS_FULL).clamp(0.0, 1.0);
    FOCUS_REQUEST.with(|c| c.set(c.get().max(strength)));
}

/// The duck strength of gunfire `distance` metres from the listener.
pub fn duck_for_distance(distance: f32) -> f32 {
    (1.0 - distance / DUCK_RANGE).clamp(0.0, 1.0)
}

/// How far indoors the current listener is: 0 outdoors, 1 inside a reverb
/// zone, blended over about a quarter second. Gunshots pick their tail by it.
pub fn listener_indoors() -> f32 {
    LISTENER_INDOORS.with(|c| c.get())
}

/// How much of each acoustic space ([`SPACES`]) the listener hears now.
pub fn listener_space() -> SpaceMix {
    LISTENER_SPACE.with(|c| c.get())
}

/// The space mix for `indoors` (0 to 1), how much of the indoor part is a
/// big hall (`hall`, 0 to 1), and how much of the outdoor part is near walls
/// (`walls`, 0 to 1).
pub fn space_mix(indoors: f32, hall: f32, walls: f32) -> SpaceMix {
    let (indoors, hall, walls) = (
        indoors.clamp(0.0, 1.0),
        hall.clamp(0.0, 1.0),
        walls.clamp(0.0, 1.0),
    );
    let outdoors = 1.0 - indoors;
    [
        outdoors * (1.0 - walls),
        outdoors * walls,
        indoors * (1.0 - hall),
        indoors * hall,
    ]
}

/// How "near walls" `walls` (distances to the nearest wall around the
/// listener, by direction) makes the listener: 0 with none within
/// `NEAR_WALLS_RANGE`, 1 with `NEAR_WALLS_FULL` or more directions closed in.
pub fn near_walls(walls: &[f32]) -> f32 {
    let close = walls
        .iter()
        .filter(|d| (SLAPBACK_MIN..=NEAR_WALLS_RANGE).contains(*d))
        .count();
    (close as f32 / NEAR_WALLS_FULL as f32).min(1.0)
}

/// The space mix of a shot fired at `muzzle`, as the listener hears it: the
/// room the shooter is in, if any, else the listener's own outdoor mix (open
/// ground or near walls).
pub fn shot_space(tree: &Gd<SceneTree>, muzzle: Vector3) -> SpaceMix {
    if let Some(zone) = zone_at(tree, muzzle).filter(|z| z.bind().is_indoor()) {
        let hall = if zone.bind().is_hall() { 1.0 } else { 0.0 };
        return space_mix(1.0, hall, 0.0);
    }
    let [open, walls, ..] = listener_space();
    let outdoors = open + walls;
    let walls = if outdoors > 1e-3 {
        walls / outdoors
    } else {
        0.0
    };
    space_mix(0.0, 0.0, walls)
}
/// Name of the reverb effect this module adds to each bus.
const REVERB_NAME: &str = "ZoneReverb";
/// How fast the reverb follows the listener between zones, per second.
const REVERB_BLEND_RATE: f32 = 4.0;
/// Seconds between looking up which zone the listener is in.
const ZONE_INTERVAL: f32 = 0.03;

/// Seconds between occlusion checks of one playing source.
const OCCLUSION_INTERVAL: f32 = 0.1;
/// Most occlusion rays cast per frame, and a few more for sounds that just
/// started once those are spent. Sounds that start together within
/// `SHARE_VERDICT_DISTANCE` of each other share one ray.
const OCCLUSION_RAYS_PER_FRAME: usize = 12;
const OCCLUSION_FRESH_RAYS: usize = 4;
const SHARE_VERDICT_DISTANCE: f32 = 1.5;
/// A wall closer than this to the source still lets it through: an impact on
/// the near face of a wall is not behind that wall.
const OCCLUSION_SLACK: f32 = 0.4;
/// Volume taken off a fully occluded sound, in dB.
const OCCLUDED_DB: f32 = 9.0;
/// Low-pass cutoff of the occluded buses, in Hz.
const OCCLUDED_CUTOFF_HZ: f32 = 900.0;
/// Footsteps through a wall lose less: muffled enough to say "behind that
/// wall", clear enough to follow. At the full cut a sprint in the next room
/// was lost under the outdoor bed.
const STEP_OCCLUDED_DB: f32 = 4.0;
const STEP_OCCLUDED_CUTOFF_HZ: f32 = 1_800.0;
/// Someone whose feet a wall hides but whose chest it does not is behind low
/// cover, not behind a wall (metres above the feet).
const STEP_CHEST: f32 = 1.2;
/// How fast occlusion changes once a source is playing, per second, so a
/// sound does not jump when someone steps out from behind a pillar.
const OCCLUSION_RATE: f32 = 8.0;
/// A source is behind the listener once the cosine of its angle from the
/// view direction drops below `BEHIND_ENTER` (about 107 degrees), and in
/// front again above `BEHIND_EXIT`, so it does not flicker at the edge.
const BEHIND_ENTER: f32 = -0.3;
const BEHIND_EXIT: f32 = -0.1;
/// Sources closer than this are around the listener's head; no rear cue.
const BEHIND_MIN_DISTANCE: f32 = 1.5;
/// The rear shelf: highs above this frequency, down by this many dB. Much
/// more, and a step behind you measures the same as one behind a wall.
const BEHIND_SHELF_HZ: f32 = 2_200.0;
const BEHIND_SHELF_DB: f32 = -8.0;
/// Volume taken off a sound behind the listener, in dB.
const BEHIND_DB: f32 = 1.5;
/// A source this far above the listener's ear (metres), or this far below it
/// (feet on the listener's own floor are 1.65 m below), is on another level,
/// if it is also at least `ELEVATED_SLOPE` as high as it is far. Stereo
/// panning says nothing about height, so the tone does: a sound above is
/// lighter (less low end, a touch of the 6 kHz-up lift the outer ear gives
/// sounds from overhead), a sound below is heavier and duller.
const ABOVE_ENTER: f32 = 1.2;
const ABOVE_EXIT: f32 = 0.9;
const BELOW_ENTER: f32 = -3.0;
const BELOW_EXIT: f32 = -2.6;
const ELEVATED_SLOPE: f32 = 0.2;
/// The tone of each level: dB below `LEVEL_LOW_HZ` and above `LEVEL_HIGH_HZ`.
const LEVEL_LOW_HZ: f32 = 300.0;
const LEVEL_HIGH_HZ: f32 = 5_000.0;
const ABOVE_DB: (f32, f32) = (-6.0, 2.0);
const BELOW_DB: (f32, f32) = (4.0, -8.0);
/// The buses whose sounds say where someone is, so their height matters.
const LEVEL_BUSES: [&str; 5] = [
    "Footsteps",
    "FootstepsTeam",
    "WeaponFoley",
    "Weapons",
    "WeaponsDistant",
];
/// Group the environment joins, for Settings to reach it.
pub const GROUP: &str = "audio_environment";
/// Zones whose reverb wet is below this threshold are treated as outdoor
/// reflection zones (a yard can use `wet = 0.06` for light wall slap while
/// keeping the listener outdoors). Every enclosed room uses `wet >= 0.16`.
pub const OUTDOOR_REVERB_WET_THRESHOLD: f32 = 0.10;

/// Pure classification of whether a `ReverbZone` counts as indoors for
/// gunshot tails, slapback, and the soundscape's indoor/outdoor cross-fade.
pub fn is_indoor_zone_params(outdoor: bool, wet: f32) -> bool {
    !outdoor && wet >= OUTDOOR_REVERB_WET_THRESHOLD
}

/// A box of a map with its own acoustics, in the node's local space (centred
/// on its origin). Zones may overlap; the smallest one around the listener
/// wins, so a room inside a larger hall sounds like the room.
#[derive(GodotClass)]
#[class(init, base = Node3D)]
pub struct ReverbZone {
    /// Full size of the box, in metres.
    #[export]
    #[init(val = Vector3::new(4.0, 3.0, 4.0))]
    size: Vector3,
    /// `AudioEffectReverb` settings: room size and damping 0 to 1, and how
    /// much reverb is mixed in (wet).
    #[export]
    #[init(val = 0.4)]
    room_size: f32,
    #[export]
    #[init(val = 0.5)]
    damping: f32,
    #[export]
    #[init(val = 0.25)]
    wet: f32,
    /// Delay before the first reflection, in ms (larger rooms, longer delay).
    #[export]
    #[init(val = 20.0)]
    predelay_ms: f32,
    /// True for an outdoor reflection zone (light slap off nearby walls):
    /// applies its reverb, but keeps the listener outdoors for gunshot tails,
    /// slapback, and the soundscape's outdoor bed.
    #[export]
    #[init(val = false)]
    outdoor: bool,
    /// Which indoor space gunshots ring in here: a small room or a big hall
    /// (`Auto`: a hall from 1500 m³ or a 22 m side). Ignored outdoors.
    #[export(enum = (Auto = 0, SmallRoom = 1, Hall = 2))]
    #[init(val = 0)]
    space: i32,
    /// What this place sounds like when nothing happens in it: a loop in
    /// `assets/audio/ambience` (`town_tile`, `town_courtyard`) that plays while
    /// the listener is here. Empty: the soundscape's indoor bed, or in an
    /// outdoor zone only the outdoor one.
    #[export]
    bed: GString,
    base: Base<Node3D>,
}

#[godot_api]
impl INode3D for ReverbZone {
    fn ready(&mut self) {
        self.base_mut().add_to_group(ReverbZone::GROUP);
    }
}

#[godot_api]
impl ReverbZone {
    const GROUP: &'static str = "reverb_zones";

    /// True if `point` (global) is inside the box.
    #[func]
    pub fn contains(&self, point: Vector3) -> bool {
        let local = self.base().get_global_transform().affine_inverse() * point;
        let half = self.size * 0.5;
        local.x.abs() <= half.x && local.y.abs() <= half.y && local.z.abs() <= half.z
    }

    fn settings(&self) -> Reverb {
        Reverb {
            room_size: self.room_size,
            damping: self.damping,
            wet: self.wet,
            predelay_ms: self.predelay_ms,
        }
    }

    fn volume(&self) -> f32 {
        self.size.x * self.size.y * self.size.z
    }

    /// True for an enclosed room, false for an outdoor reflection zone
    /// (`is_indoor_zone_params`). Exposed so scripts pick indoor sounds by
    /// the same rule.
    #[func]
    pub fn is_indoor(&self) -> bool {
        is_indoor_zone_params(self.outdoor, self.wet)
    }

    /// True if gunshots in here ring like a big hall rather than a small room.
    pub fn is_hall(&self) -> bool {
        is_hall_zone(self.space, self.size)
    }
}

/// Pure classification of a zone's indoor space (see `ReverbZone::space`).
pub fn is_hall_zone(space: i32, size: Vector3) -> bool {
    match space {
        1 => false,
        2 => true,
        _ => size.x * size.y * size.z >= HALL_VOLUME || size.x.max(size.z) >= HALL_SIDE,
    }
}

/// Reverb settings, blended between zones.
#[derive(Clone, Copy, Debug, PartialEq)]
struct Reverb {
    room_size: f32,
    damping: f32,
    wet: f32,
    predelay_ms: f32,
}

impl Reverb {
    /// Outdoors: no reverb, but keep the last room's shape while it fades.
    fn outdoors(from: Reverb) -> Reverb {
        Reverb { wet: 0.0, ..from }
    }

    fn approach(self, target: Reverb, t: f32) -> Reverb {
        // The last of the way in one step: too little to hear, and a reverb
        // that has arrived is not set again.
        let lerp = |a: f32, b: f32| {
            let next = a + (b - a) * t;
            if (b - next).abs() < 1e-3 { b } else { next }
        };
        Reverb {
            room_size: lerp(self.room_size, target.room_size),
            damping: lerp(self.damping, target.damping),
            wet: lerp(self.wet, target.wet),
            predelay_ms: lerp(self.predelay_ms, target.predelay_ms),
        }
    }
}

/// What one tracked source sounded like before occlusion, and how occluded it
/// is now.
struct Source {
    id: InstanceId,
    player: Gd<AudioStreamPlayer3D>,
    bus: StringName,
    /// Whether that bus carries footsteps, and whether a sound on it is
    /// filtered by its level (read off its name, so worked out once).
    step: bool,
    levelled: bool,
    volume_db: f32,
    occlusion: f32,
    /// Seconds until the next ray; negative means check now.
    next_check: f32,
    /// The latest ray's verdict.
    blocked: bool,
    playing: bool,
    behind: bool,
    level: Level,
    /// The volume and bus this module last set, to notice outside changes.
    applied_db: f32,
    applied_bus: StringName,
    /// The volume asked for and the filter chosen last, to leave a player
    /// alone while neither changes.
    asked_db: f32,
    filter: Option<Filter>,
}

impl Source {
    fn new(player: Gd<AudioStreamPlayer3D>) -> Source {
        let bus = player.get_bus();
        let volume_db = player.get_volume_db();
        let mut source = Source {
            id: player.instance_id(),
            volume_db,
            applied_db: volume_db,
            asked_db: volume_db,
            applied_bus: bus.clone(),
            filter: None,
            bus: StringName::default(),
            step: false,
            levelled: false,
            player,
            occlusion: 0.0,
            next_check: -1.0,
            blocked: false,
            playing: false,
            behind: false,
            level: Level::Same,
        };
        source.meant_for(bus);
        source
    }

    /// Notes the bus the game plays the sound on.
    fn meant_for(&mut self, bus: StringName) {
        self.step = is_step_bus(&bus);
        self.levelled = LEVEL_BUSES.iter().any(|level| bus == *level);
        self.bus = bus;
    }

    /// Notes that the game put the player on `bus`: off the filtered copy it
    /// may have been left on, until this module picks one again.
    fn put_on(&mut self, bus: StringName) {
        self.meant_for(authored_bus(&bus));
        if self.bus != bus {
            self.player.set_bus(&self.bus);
        }
        self.applied_bus = self.bus.clone();
        self.filter = None;
    }

    /// Notes that the game set the player's volume.
    fn play_at(&mut self, volume_db: f32) {
        self.volume_db = volume_db;
        self.applied_db = volume_db;
        self.asked_db = volume_db;
    }

    /// Puts the player back as the game set it, but keeps a bus or volume the
    /// game has set since (a player who changed teams as their step ended).
    fn restore(&mut self) {
        if self.player.get_bus() == self.applied_bus {
            self.player.set_bus(&self.bus);
        }
        if self.player.get_volume_db() == self.applied_db {
            self.player.set_volume_db(self.volume_db);
        }
    }
}

/// Whether a sound comes from the listener's own floor or another.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
enum Level {
    #[default]
    Same,
    Above,
    Below,
}

impl Level {
    /// The level of a source `offset` from the listener's ear that was at
    /// `self` a moment ago, so it does not flicker at an edge.
    fn next(self, offset: Vector3) -> Level {
        let high = offset.y.abs() >= ELEVATED_SLOPE * offset.length();
        let above = if self == Level::Above {
            ABOVE_EXIT
        } else {
            ABOVE_ENTER
        };
        let below = if self == Level::Below {
            BELOW_EXIT
        } else {
            BELOW_ENTER
        };
        if high && offset.y > above {
            Level::Above
        } else if high && offset.y < below {
            Level::Below
        } else {
            Level::Same
        }
    }
}

/// Applies reverb zones and occlusion for the local listener. The player adds
/// one to itself; nothing else needs one.
#[derive(GodotClass)]
#[class(init, base = Node)]
pub struct AudioEnvironment {
    reverb: Option<Reverb>,
    /// The zone the listener is in, and seconds until it is looked up again.
    zone: Option<Gd<ReverbZone>>,
    next_zone: f32,
    sources: Vec<Source>,
    /// Panning strength every source gets (the audio mix).
    #[init(val = 1.0)]
    panning: f32,
    /// Round-robin position for occlusion rays.
    cursor: usize,
    /// How far indoors the listener is, blended (see `listener_indoors`).
    indoors: f32,
    /// How much of the indoors is a big hall, and how much of the outdoors is
    /// near walls, each blended 0 to 1 (see `listener_space`).
    hall: f32,
    near_walls: f32,
    /// Distance to the nearest wall in each of `WALL_DIRECTIONS` directions
    /// (infinite for none), and which direction is checked next.
    walls: [f32; WALL_DIRECTIONS],
    next_wall: usize,
    /// Slapback voices, and reflections waiting for their round trip:
    /// (seconds left, stream, where, level).
    echoes: Vec<Gd<AudioStreamPlayer3D>>,
    next_echo: usize,
    pending_echoes: Vec<(f32, Gd<AudioStreamRandomizer>, Vector3, f32)>,
    /// The priority ducks now, 0 to 1: gunfire's, and enemy footsteps'.
    duck: f32,
    focus: f32,
    base: Base<Node>,
}

#[godot_api]
impl INode for AudioEnvironment {
    fn ready(&mut self) {
        self.base_mut().add_to_group(GROUP);
        self.walls = [f32::INFINITY; WALL_DIRECTIONS];
        for i in 0..2 {
            let mut echo = AudioStreamPlayer3D::new_alloc();
            echo.set_name(&format!("Slapback{i}"));
            echo.set_bus("WeaponTails");
            echo.set_attenuation_model(AttenuationModel::DISABLED);
            echo.set_max_polyphony(ECHO_VOICES);
            audio::no_distance_filter(&mut echo);
            self.base_mut().add_child(&echo);
            self.echoes.push(echo);
        }
        // Settings knows the mix; it also calls `set_panning_strength` later.
        if let Some(settings) = self.base().get_node_or_null("/root/Settings")
            && settings.has_method("panning_strength")
        {
            let value = settings.clone().call("panning_strength", &[]);
            self.panning = value.try_to::<f32>().unwrap_or(1.0);
        }
        let mut tree = self.base().get_tree();
        let callable = self.base().callable("track");
        tree.connect("node_added", &callable);
        let callable = self.base().callable("untrack");
        tree.connect("node_removed", &callable);
        let root = tree.get_root();
        for node in root
            .find_children_ex("*")
            .type_("AudioStreamPlayer3D")
            .owned(false)
            .done()
            .iter_shared()
        {
            self.track(node);
        }
    }

    fn process(&mut self, delta: f64) {
        let _profile = crate::profile::scope("acoustics");
        let Some((listener, forward)) = self.listener() else {
            return;
        };
        let delta = delta as f32;
        self.update_reverb(listener, delta);
        self.update_occlusion(listener, forward, delta);
        self.update_walls(listener);
        self.update_echoes(delta);
        self.update_duck(delta);
    }

    fn exit_tree(&mut self) {
        // Leave the buses as the project defines them for the next scene.
        set_reverb(None);
        LISTENER_INDOORS.with(|c| c.set(0.0));
        LISTENER_SPACE.with(|c| c.set(space_mix(0.0, 0.0, 0.0)));
        set_ducks(0.0, 0.0);
        for mut source in std::mem::take(&mut self.sources) {
            if source.player.is_instance_valid() {
                source.restore();
            }
        }
    }
}

#[godot_api]
impl AudioEnvironment {
    /// Starts watching a newly added node if it is a positional sound.
    #[func]
    fn track(&mut self, node: Gd<Node>) {
        let Ok(player) = node.try_cast::<AudioStreamPlayer3D>() else {
            return;
        };
        let id = player.instance_id();
        if self.sources.iter().all(|s| s.id != id) {
            self.sources.push(Source::new(player));
        }
    }

    /// Forgets a sound that leaves the tree, before it can be freed.
    #[func]
    fn untrack(&mut self, node: Gd<Node>) {
        let id = node.instance_id();
        if let Some(at) = self.sources.iter().position(|s| s.id == id) {
            let mut source = self.sources.swap_remove(at);
            if source.playing {
                source.restore();
            }
        }
    }

    /// Panning strength for every positional sound, a multiplier on the
    /// project's base 3D panning strength (0 centred, 1 as tuned for
    /// headphones, up to 3): the audio mix's, from Settings.
    #[func]
    pub fn set_panning_strength(&mut self, strength: f32) {
        self.panning = strength.clamp(0.0, 3.0);
        for source in &mut self.sources {
            source.player.set_panning_strength(self.panning);
        }
    }

    /// Whether a tracked sound is playing through its rear filter (tests).
    #[func]
    fn is_behind(&self, player: Gd<AudioStreamPlayer3D>) -> bool {
        self.source_of(&player).is_some_and(|s| s.behind)
    }

    /// How occluded a tracked sound is now, 0 (clear) to 1 (tests).
    #[func]
    fn occlusion_of(&self, player: Gd<AudioStreamPlayer3D>) -> f32 {
        self.source_of(&player).map_or(0.0, |s| s.occlusion)
    }

    /// How far indoors the listener is, 0 to 1 (tests).
    #[func]
    fn indoors_amount(&self) -> f32 {
        self.indoors
    }

    /// The listener's mix of acoustic spaces, in `SPACES` order (tests).
    #[func]
    fn space_amounts(&self) -> PackedFloat32Array {
        PackedFloat32Array::from(&listener_space()[..])
    }

    /// How many of the tracked directions have a wall close enough to
    /// answer a shot (tests).
    #[func]
    fn walls_in_reach(&self) -> i32 {
        self.walls
            .iter()
            .filter(|d| (SLAPBACK_MIN..=SLAPBACK_RANGE).contains(*d))
            .count() as i32
    }

    /// The loudness-priority duck now, 0 to 1 (tests).
    #[func]
    fn duck_amount(&self) -> f32 {
        self.duck
    }

    /// How much room an enemy's footsteps are being given, 0 to 1 (tests).
    #[func]
    fn step_focus(&self) -> f32 {
        self.focus
    }

    /// The reverb mixed in now (wet, 0 outdoors), for tests and debugging.
    #[func]
    fn reverb_wet(&self) -> f32 {
        self.reverb.map_or(0.0, |r| r.wet)
    }
}

impl AudioEnvironment {
    /// The scene's environment, if the local player made one.
    pub fn find(tree: &Gd<SceneTree>) -> Option<Gd<AudioEnvironment>> {
        tree.get_first_node_in_group(GROUP)
            .and_then(|n| n.try_cast::<AudioEnvironment>().ok())
    }

    /// Plays `stream` (a shot as heard from a distance) off the nearest two
    /// walls around the listener, each delayed by its round trip, when
    /// outdoors. Returns how many reflections were queued.
    pub fn slapback(&mut self, stream: &Gd<AudioStreamRandomizer>, level_db: f32) -> usize {
        if self.indoors > 0.5 {
            return 0;
        }
        let Some((listener, _)) = self.listener() else {
            return 0;
        };
        let mut near: Vec<(f32, usize)> = self
            .walls
            .iter()
            .enumerate()
            .filter(|(_, d)| d.is_finite() && **d >= SLAPBACK_MIN && **d <= SLAPBACK_RANGE)
            .map(|(i, d)| (*d, i))
            .collect();
        near.sort_by(|a, b| a.0.total_cmp(&b.0));
        let mut queued = 0;
        for (distance, index) in near.into_iter().take(self.echoes.len()) {
            let at = listener + wall_direction(index) * distance;
            // Quieter the further the wall: 6 dB per doubling past 5 m.
            let fall = -6.0 * (distance / 5.0).max(1.0).log2();
            if self.pending_echoes.len() < 4 {
                self.pending_echoes.push((
                    2.0 * distance / SPEED_OF_SOUND,
                    stream.clone(),
                    at,
                    level_db + fall,
                ));
                queued += 1;
            }
        }
        queued
    }

    fn update_duck(&mut self, delta: f32) {
        let follow = |now: f32, asked: f32, release: f32| {
            let next = asked.max(now * (-delta / release).exp());
            if next < 0.01 { 0.0 } else { next }
        };
        let asked = DUCK_REQUEST.with(|c| c.replace(0.0));
        let duck = follow(self.duck, asked, DUCK_RELEASE);
        let asked = FOCUS_REQUEST.with(|c| c.replace(0.0));
        let focus = follow(self.focus, asked, FOCUS_RELEASE);
        if (duck, focus) != (self.duck, self.focus) {
            (self.duck, self.focus) = (duck, focus);
            set_ducks(duck, focus);
        }
    }

    /// One wall ray a frame, in turn around the listener.
    fn update_walls(&mut self, listener: Vector3) {
        let Some(mut space) = self
            .base()
            .get_viewport()
            .and_then(|v| v.find_world_3d())
            .and_then(|w| w.get_direct_space_state())
        else {
            return;
        };
        let index = self.next_wall % WALL_DIRECTIONS;
        self.next_wall = index + 1;
        // At head height, a little up, so low kerbs do not count as walls.
        let from = listener + Vector3::UP * 0.3;
        let to = from + wall_direction(index) * SLAPBACK_RANGE;
        self.walls[index] = PhysicsRayQueryParameters3D::create_ex(from, to)
            .collision_mask(WORLD_LAYER)
            .done()
            .and_then(|query| {
                space
                    .intersect_ray(&query)
                    .get_or_nil("position")
                    .try_to::<Vector3>()
                    .ok()
            })
            .map_or(f32::INFINITY, |hit| from.distance_to(hit));
    }

    fn update_echoes(&mut self, delta: f32) {
        if self.pending_echoes.is_empty() {
            return;
        }
        let mut due = Vec::new();
        self.pending_echoes.retain_mut(|(left, stream, at, level)| {
            *left -= delta;
            if *left <= 0.0 {
                due.push((stream.clone(), *at, *level));
                false
            } else {
                true
            }
        });
        for (stream, at, level) in due {
            let index = self.next_echo % self.echoes.len().max(1);
            self.next_echo = index + 1;
            if let Some(echo) = self.echoes.get_mut(index) {
                echo.set_global_position(at);
                // Another stream would cut off the echoes still ringing.
                if echo.get_stream().map(|s| s.instance_id()) != Some(stream.instance_id()) {
                    echo.set_stream(&stream);
                }
                echo.set_volume_db(level);
                echo.play();
            }
        }
    }

    /// The camera's position and view direction.
    fn listener(&self) -> Option<(Vector3, Vector3)> {
        let camera = self.base().get_viewport()?.get_camera_3d()?;
        let transform = camera.get_global_transform();
        Some((transform.origin, -transform.basis.col_c()))
    }

    fn source_of(&self, player: &Gd<AudioStreamPlayer3D>) -> Option<&Source> {
        self.sources.iter().find(|s| s.id == player.instance_id())
    }

    fn update_reverb(&mut self, listener: Vector3, delta: f32) {
        self.next_zone -= delta;
        let gone = |z: &Gd<ReverbZone>| !z.is_instance_valid();
        if self.next_zone <= 0.0 || self.zone.as_ref().is_some_and(gone) {
            self.next_zone = ZONE_INTERVAL;
            self.zone = zone_at(&self.base().get_tree(), listener);
        }
        let zone = self.zone.clone();
        let inside = if zone.as_ref().is_some_and(|z| z.bind().is_indoor()) {
            1.0
        } else {
            0.0
        };
        let hall = if zone
            .as_ref()
            .is_some_and(|z| z.bind().is_indoor() && z.bind().is_hall())
        {
            1.0
        } else {
            0.0
        };
        let blend = 1.0 - (-8.0 * delta).exp();
        self.indoors += (inside - self.indoors) * blend;
        // A room's kind changes with the room; walls come and go more gently.
        if inside > 0.5 {
            self.hall += (hall - self.hall) * blend;
        }
        let walls = near_walls(&self.walls);
        self.near_walls += (walls - self.near_walls) * (1.0 - (-3.0 * delta).exp());
        LISTENER_INDOORS.with(|c| c.set(self.indoors));
        LISTENER_SPACE.with(|c| c.set(space_mix(self.indoors, self.hall, self.near_walls)));
        let target = zone.map(|z| z.bind().settings());
        let current = match (self.reverb, target) {
            (None, None) => return,
            // Entering the first room: start from its shape, faded out.
            (None, Some(t)) => Reverb::outdoors(t),
            (Some(c), _) => c,
        };
        let target = target.unwrap_or_else(|| Reverb::outdoors(current));
        let t = 1.0 - (-REVERB_BLEND_RATE * delta).exp();
        let next = current.approach(target, t);
        if target.wet <= 0.0 && next.wet < 0.005 {
            self.reverb = None;
            set_reverb(None);
        } else if self.reverb != Some(next) {
            self.reverb = Some(next);
            set_reverb(Some(next));
        }
    }

    fn update_occlusion(&mut self, listener: Vector3, forward: Vector3, delta: f32) {
        let Some(mut space) = self
            .base()
            .get_viewport()
            .and_then(|v| v.find_world_3d())
            .and_then(|w| w.get_direct_space_state())
        else {
            return;
        };

        let mut budget = OCCLUSION_RAYS_PER_FRAME;
        let mut fresh_budget = OCCLUSION_FRESH_RAYS;
        let mut verdicts: Vec<(Vector3, bool)> = Vec::new();
        let count = self.sources.len().max(1);
        for step in 0..self.sources.len() {
            let source = &mut self.sources[(self.cursor + step) % count];
            let playing = source.player.is_playing();
            if !playing {
                if source.playing {
                    // Restore it, so the next play starts as authored.
                    source.restore();
                    source.occlusion = 0.0;
                    source.next_check = -1.0;
                    source.behind = false;
                    source.level = Level::Same;
                }
                source.playing = false;
                continue;
            }
            let just_started = !source.playing;
            source.playing = true;
            if just_started {
                // Whatever the game set before playing is the sound as meant.
                source.put_on(source.player.get_bus());
                source.play_at(source.player.get_volume_db());
                source.player.set_panning_strength(self.panning);
            } else {
                let volume = source.player.get_volume_db();
                if volume != source.applied_db {
                    source.play_at(volume);
                }
                let bus = source.player.get_bus();
                if bus != source.applied_bus {
                    source.put_on(bus);
                }
            }
            let position = source.player.get_global_position();
            let offset = position - listener;
            let distance = offset.length();
            let facing = if distance > BEHIND_MIN_DISTANCE {
                offset.dot(forward) / distance
            } else {
                1.0
            };
            source.behind = if source.behind {
                facing < BEHIND_EXIT
            } else {
                facing < BEHIND_ENTER
            };
            source.level = source.level.next(offset);
            source.next_check -= delta;
            if source.next_check < 0.0 {
                // Sounds that start together near one spot (a shotgun's
                // pellets on a wall) share one ray's verdict.
                let shared = just_started
                    .then(|| {
                        verdicts
                            .iter()
                            .find(|(at, _)| at.distance_to(position) < SHARE_VERDICT_DISTANCE)
                    })
                    .flatten()
                    .map(|(_, blocked)| *blocked);
                if let Some(verdict) = shared {
                    source.blocked = verdict;
                    source.next_check = OCCLUSION_INTERVAL;
                } else if budget > 0 || (just_started && fresh_budget > 0) {
                    // A sound that just started gets its first verdict now,
                    // from a small budget of its own, so it does not start
                    // unmuffled behind a wall.
                    if budget > 0 {
                        budget -= 1;
                    } else {
                        fresh_budget -= 1;
                    }
                    source.next_check = OCCLUSION_INTERVAL;
                    source.blocked = blocked(&mut space, listener, position)
                        && (!source.step
                            || blocked(&mut space, listener, position + Vector3::UP * STEP_CHEST));
                    if just_started && verdicts.len() < 8 {
                        verdicts.push((position, source.blocked));
                    }
                }
            }
            let target = if source.blocked { 1.0 } else { 0.0 };
            source.occlusion = if just_started {
                target
            } else {
                let t = 1.0 - (-OCCLUSION_RATE * delta).exp();
                source.occlusion + (target - source.occlusion) * t
            };
            apply_occlusion(source);
        }
        self.cursor = (self.cursor + 1) % count;
    }
}

/// The horizontal direction of wall check `index` (of `WALL_DIRECTIONS`).
fn wall_direction(index: usize) -> Vector3 {
    let angle = index as f32 * std::f32::consts::TAU / WALL_DIRECTIONS as f32;
    Vector3::new(angle.sin(), 0.0, angle.cos())
}

/// True if the world blocks the line from the listener to a sound, short of
/// the sound itself.
fn blocked(
    space: &mut Gd<godot::classes::PhysicsDirectSpaceState3D>,
    from: Vector3,
    to: Vector3,
) -> bool {
    let distance = from.distance_to(to);
    if distance <= OCCLUSION_SLACK {
        return false;
    }
    let Some(query) = PhysicsRayQueryParameters3D::create_ex(from, to)
        .collision_mask(WORLD_LAYER)
        .done()
    else {
        return false;
    };
    let hit = space.intersect_ray(&query);
    let Ok(point) = hit.get_or_nil("position").try_to::<Vector3>() else {
        return false;
    };
    from.distance_to(point) < distance - OCCLUSION_SLACK
}

fn apply_occlusion(source: &mut Source) {
    let occlusion = source.occlusion.clamp(0.0, 1.0);
    let rear_db = if source.behind { BEHIND_DB } else { 0.0 };
    let through_wall = if source.step {
        STEP_OCCLUDED_DB
    } else {
        OCCLUDED_DB
    };
    let volume = source.volume_db - through_wall * occlusion - rear_db;
    // Fades end on a value they never quite reach.
    if (volume - source.asked_db).abs() > 0.01 {
        source.asked_db = volume;
        source.player.set_volume_db(volume);
        source.applied_db = source.player.get_volume_db();
    }
    let level = if source.levelled {
        source.level
    } else {
        Level::Same
    };
    let filter = match (occlusion > 0.5, level) {
        (true, Level::Same) => Some(Filter::Occluded),
        (true, Level::Above) => Some(Filter::OccludedAbove),
        (true, Level::Below) => Some(Filter::OccludedBelow),
        (false, Level::Above) => Some(Filter::Above),
        (false, Level::Below) => Some(Filter::Below),
        (false, Level::Same) => source.behind.then_some(Filter::Behind),
    };
    if filter == source.filter {
        return;
    }
    source.filter = filter;
    source.applied_bus = match filter {
        Some(filter) => filtered_bus(&source.bus, filter),
        None => source.bus.clone(),
    };
    source.player.set_bus(&source.applied_bus);
}

/// Whether `bus` carries footsteps (`footsteps::ENEMY_BUS`, `TEAM_BUS`).
fn is_step_bus(bus: &StringName) -> bool {
    bus.to_string().starts_with(ENEMY_BUS)
}

/// The filtered copies of a bus this module makes.
#[derive(Clone, Copy, PartialEq, Eq)]
enum Filter {
    Occluded,
    OccludedAbove,
    OccludedBelow,
    Behind,
    Above,
    Below,
}

impl Filter {
    const ALL: [Filter; 6] = [
        Filter::Occluded,
        Filter::OccludedAbove,
        Filter::OccludedBelow,
        Filter::Behind,
        Filter::Above,
        Filter::Below,
    ];

    fn suffix(self) -> &'static str {
        match self {
            Filter::Occluded => " (occluded)",
            Filter::OccludedAbove => " (occluded above)",
            Filter::OccludedBelow => " (occluded below)",
            Filter::Behind => " (behind)",
            Filter::Above => " (above)",
            Filter::Below => " (below)",
        }
    }
}

/// The bus a sound was authored on, if `bus` is one of the filtered copies.
fn authored_bus(bus: &StringName) -> StringName {
    let name = bus.to_string();
    Filter::ALL
        .iter()
        .find_map(|f| name.strip_suffix(f.suffix()))
        .map_or_else(|| bus.clone(), StringName::from)
}

/// The `gain` that makes one of Godot's shelf filters change its band by `db`.
/// The property reads like a linear gain, but the filter applies its square:
/// 0.5 is -12 dB, not -6.
fn shelf_gain(db: f32) -> f32 {
    10f32.powf(db / 40.0)
}

/// The filtered copy of `bus`, made the first time it is needed: a low-pass
/// for occlusion, a high shelf for the rear, and two shelves for another
/// level. It sends into `bus`, so that
/// bus's volume setting and effects still apply.
fn filtered_bus(bus: &StringName, filter: Filter) -> StringName {
    let name = StringName::from(format!("{bus}{}", filter.suffix()).as_str());
    if AudioServer::singleton().get_bus_index(&name) < 0 {
        crate::audio::with_mixer_held(|server| add_filtered_bus(server, &name, bus, filter));
    }
    name
}

/// Adds `bus`'s filtered copy, called `name`.
fn add_filtered_bus(
    server: &mut Gd<AudioServer>,
    name: &StringName,
    bus: &StringName,
    filter: Filter,
) {
    let index = server.get_bus_count();
    server.add_bus();
    server.set_bus_name(index, &name.to_string());
    server.set_bus_send(index, bus);
    if matches!(
        filter,
        Filter::Occluded | Filter::OccludedAbove | Filter::OccludedBelow
    ) {
        let mut effect = AudioEffectLowPassFilter::new_gd();
        effect.set_cutoff(if is_step_bus(bus) {
            STEP_OCCLUDED_CUTOFF_HZ
        } else {
            OCCLUDED_CUTOFF_HZ
        });
        server.add_bus_effect(index, &effect);
    }
    let gains = match filter {
        Filter::Above | Filter::OccludedAbove => Some(ABOVE_DB),
        Filter::Below | Filter::OccludedBelow => Some(BELOW_DB),
        Filter::Behind | Filter::Occluded => None,
    };
    if let Some((low, high)) = gains {
        let mut effect = AudioEffectLowShelfFilter::new_gd();
        effect.set_cutoff(LEVEL_LOW_HZ);
        effect.set_gain(shelf_gain(low));
        server.add_bus_effect(index, &effect);
        let mut effect = AudioEffectHighShelfFilter::new_gd();
        effect.set_cutoff(LEVEL_HIGH_HZ);
        effect.set_gain(shelf_gain(high));
        server.add_bus_effect(index, &effect);
    }
    if matches!(filter, Filter::Behind) {
        let mut effect = AudioEffectHighShelfFilter::new_gd();
        effect.set_cutoff(BEHIND_SHELF_HZ);
        effect.set_gain(shelf_gain(BEHIND_SHELF_DB));
        server.add_bus_effect(index, &effect);
    }
}

/// The smallest reverb zone around `point`, if any: the room it is in.
pub fn zone_at(tree: &Gd<SceneTree>, point: Vector3) -> Option<Gd<ReverbZone>> {
    tree.get_nodes_in_group(ReverbZone::GROUP)
        .iter_shared()
        .filter_map(|node| node.try_cast::<ReverbZone>().ok())
        .filter(|zone| zone.bind().contains(point))
        .min_by(|a, b| a.bind().volume().total_cmp(&b.bind().volume()))
}

/// Whether `point` is in an enclosed (indoor) reverb zone, and the room bed the
/// zone around it names (often none; an outdoor zone can name one too).
pub fn place_at(tree: &Gd<SceneTree>, point: Vector3) -> (bool, String) {
    zone_at(tree, point).map_or_else(Default::default, |zone| {
        let zone = zone.bind();
        (zone.is_indoor(), zone.bed.to_string())
    })
}

/// Turns the `DUCKS` down by `gunfire` and `focus` (0 to 1 each), with effects
/// of this module's own, so their volume settings stay as set.
fn set_ducks(gunfire: f32, focus: f32) {
    for duck in &DUCKS {
        let amount = (duck.gunfire_db * gunfire).max(duck.step_db * focus);
        set_bus_effect(duck.bus, DUCK_NAME, amount > 0.0, |e| {
            let mut effect = e.unwrap_or_else(AudioEffectAmplify::new_gd);
            effect.set_volume_db(-amount);
            effect
        });
        let shelf = duck.step_shelf_db * focus;
        set_bus_effect(duck.bus, SHELF_NAME, shelf > 0.0, |e| {
            let mut effect = e.unwrap_or_else(AudioEffectHighShelfFilter::new_gd);
            effect.set_cutoff(STEP_SHELF_HZ);
            effect.set_gain(shelf_gain(-shelf));
            effect
        });
    }
}

/// Sets up the effect called `name` on `bus` with `tune`, which gets the one
/// already there or makes one, and turns it on or off. One that would be off
/// and does not exist yet is not made.
fn set_bus_effect<T>(bus: &str, name: &str, on: bool, tune: impl FnOnce(Option<Gd<T>>) -> Gd<T>)
where
    T: Inherits<AudioEffect>,
{
    let mut server = AudioServer::singleton();
    let index = server.get_bus_index(bus);
    if index < 0 {
        return;
    }
    let found = (0..server.get_bus_effect_count(index)).find_map(|slot| {
        let effect = server.get_bus_effect(index, slot)?;
        (effect.get_name() == name).then_some((slot, effect))
    });
    let slot = match found {
        Some((slot, effect)) => {
            tune(effect.try_cast::<T>().ok());
            slot
        }
        None if !on => return,
        None => {
            let mut effect = tune(None).upcast::<AudioEffect>();
            effect.set_name(name);
            server.add_bus_effect(index, &effect);
            server.get_bus_effect_count(index) - 1
        }
    };
    server.set_bus_effect_enabled(index, slot, on);
}

/// Puts `reverb` on the reverb buses, or turns their zone reverb off.
fn set_reverb(reverb: Option<Reverb>) {
    let mut server = AudioServer::singleton();
    for bus in REVERB_BUSES {
        let index = server.get_bus_index(bus);
        if index < 0 {
            continue;
        }
        let existing = (0..server.get_bus_effect_count(index)).find(|&i| {
            server
                .get_bus_effect(index, i)
                .is_some_and(|e| e.get_name() == REVERB_NAME)
        });
        let Some(reverb) = reverb else {
            if let Some(i) = existing {
                server.set_bus_effect_enabled(index, i, false);
            }
            continue;
        };
        let (slot, mut effect) = match existing.and_then(|i| {
            let effect = server
                .get_bus_effect(index, i)?
                .try_cast::<AudioEffectReverb>()
                .ok()?;
            Some((i, effect))
        }) {
            Some(found) => found,
            None => {
                let mut effect = AudioEffectReverb::new_gd();
                effect.set_name(REVERB_NAME);
                // Keep the dry signal at full level; the zone only adds room.
                effect.set_dry(1.0);
                effect.set_spread(0.8);
                effect.set_hpf(0.15);
                server.add_bus_effect(index, &effect);
                (server.get_bus_effect_count(index) - 1, effect)
            }
        };
        effect.set_room_size(reverb.room_size);
        effect.set_damping(reverb.damping);
        effect.set_wet(reverb.wet);
        effect.set_predelay_msec(reverb.predelay_ms);
        server.set_bus_effect_enabled(index, slot, true);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn space_mix_sums_to_one_and_splits_by_kind() {
        for (i, h, w) in [
            (0.0, 0.0, 0.0),
            (1.0, 0.0, 0.3),
            (0.4, 0.7, 0.5),
            (1.0, 1.0, 1.0),
        ] {
            let m = space_mix(i, h, w);
            assert!((m.iter().sum::<f32>() - 1.0).abs() < 1e-5);
        }
        assert_eq!(space_mix(0.0, 1.0, 0.0), [1.0, 0.0, 0.0, 0.0]);
        assert_eq!(space_mix(0.0, 0.0, 1.0), [0.0, 1.0, 0.0, 0.0]);
        assert_eq!(space_mix(1.0, 0.0, 1.0), [0.0, 0.0, 1.0, 0.0]);
        assert_eq!(space_mix(1.0, 1.0, 0.0), [0.0, 0.0, 0.0, 1.0]);
    }

    #[test]
    fn another_floor_is_told_from_the_same_one() {
        let from = Level::Same;
        // Feet on the listener's own floor, near and far, and a muzzle.
        assert_eq!(from.next(Vector3::new(0.0, -1.65, -2.0)), Level::Same);
        assert_eq!(from.next(Vector3::new(0.0, -1.65, -20.0)), Level::Same);
        assert_eq!(from.next(Vector3::new(3.0, -0.2, -8.0)), Level::Same);
        // Feet a storey (3.7 m) up and down.
        assert_eq!(from.next(Vector3::new(0.0, 2.05, -6.0)), Level::Above);
        assert_eq!(from.next(Vector3::new(0.0, -5.35, -6.0)), Level::Below);
        // Too far off for the height to matter.
        assert_eq!(from.next(Vector3::new(0.0, 2.05, -30.0)), Level::Same);
        // It takes more to change than to stay.
        assert_eq!(from.next(Vector3::new(0.0, 1.0, -3.0)), Level::Same);
        assert_eq!(
            Level::Above.next(Vector3::new(0.0, 1.0, -3.0)),
            Level::Above
        );
    }

    #[test]
    fn walls_close_in_from_three_directions() {
        let inf = f32::INFINITY;
        assert_eq!(near_walls(&[inf; 8]), 0.0);
        // Too close (part of the shot) or too far (slapback only) do not count.
        assert_eq!(near_walls(&[1.0, 30.0, inf, inf, inf, inf, inf, inf]), 0.0);
        assert!((near_walls(&[6.0, inf, inf, inf, inf, inf, inf, inf]) - 1.0 / 3.0).abs() < 1e-5);
        assert_eq!(near_walls(&[6.0, 9.0, 12.0, 14.0, inf, inf, inf, inf]), 1.0);
    }

    #[test]
    fn zones_are_halls_by_choice_or_size() {
        let small = Vector3::new(8.0, 4.0, 10.0);
        let big = Vector3::new(30.0, 8.0, 20.0);
        assert!(!is_hall_zone(0, small));
        assert!(is_hall_zone(0, big));
        assert!(is_hall_zone(2, small));
        assert!(!is_hall_zone(1, big));
    }

    #[test]
    fn outdoor_reverb_zones_do_not_count_as_indoors() {
        // Explicit outdoor flag wins even with higher wet.
        assert!(!is_indoor_zone_params(true, 0.25));
        // Light outdoor slap zones (wet = 0.06).
        assert!(!is_indoor_zone_params(false, 0.06));
        // Enclosed rooms (0.16 to 0.30, default 0.25).
        assert!(is_indoor_zone_params(false, 0.16));
        assert!(is_indoor_zone_params(false, 0.25));
        assert!(is_indoor_zone_params(false, 0.30));
    }
}
