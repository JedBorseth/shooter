//! A map's background sound: a bed for outdoors and one for indoors, and the
//! hum and buzz of props that make noise.
//!
//! Indoors is wherever the listener is inside an enclosed `ReverbZone`, the
//! same boxes that give rooms their reverb (outdoor reflection zones keep the
//! listener outdoors). Stepping inside fades
//! the outdoor bed down and closes a low-pass over it (heard through the
//! walls), and fades the room tone in. Air conditioners hum and lamps buzz
//! from where they stand, found by the prop they were instanced from, so a map
//! gets them without placing any.
//!
//! A map places the rest with [`AmbientSound`] nodes: loops (water on a quay
//! wall, a line ticking on a mast) and sparse one-shots (a gull, a ship's
//! horn). As with Call of Duty's looping emitters, each fades evenly from its
//! level at its feet to nothing at its reach (theirs run from about 2.5 m to
//! 18 m), so walking the map changes what is heard. Only the nearest
//! [`LOOP_VOICES`] loops play, props' included, and one-shots keep
//! [`ONE_SHOT_GAP`] seconds from each other, on [`ONE_SHOT_VOICES`] voices.
//! Walls muffle them like any positional sound (`acoustics.rs`).
//!
//! On top of the beds, the world moves: wind gusts sweep past and metal creaks
//! somewhere nearby every so often (outdoors; muffled like the bed indoors).
//! Neither has a hit in it, so neither can pass for a step. A map can also set
//! `distant_battle` for a fight far beyond its edges: real far-away recordings
//! of the game's guns in bursts, from 250-400 m out, one voice at a time. It is
//! off by default, so on multiplayer maps every gunshot you hear is a real one,
//! and it has no explosions, so every one of those is real everywhere.
//!
//! `rain` sets a map in the rain: a third bed in the open, and in its place
//! under a roof, that roof's own sound, drumming on sheet metal or a mutter
//! through slates. Rays up from the listener say how much is overhead and what
//! it is made of (`metal_roofs` names rooms whose collision does not say), so a
//! container, a covered bridge, and a hole in a roof all sound right without
//! being marked. Indoors the rain outside is muffled with the outdoor bed.
//!
//! A map picks how all of this sounds with `preset`. `town` is a market town
//! just after everyone left ([`TOWN`]): its own beds, canvas and shutters in
//! the wind, doves, dogs streets away, and a war over the hills (guns and a
//! helicopter too far and too soft at the front to pass for the match's own). A
//! `ReverbZone` can name its own `bed`, so a tiled shop, a plaster room, and a
//! courtyard each have their air. Sounds that stay in one place (a radio, a
//! stall's awning, flies) play from any `Marker3D` in a group of
//! [`PLACED_SOUNDS`].
//!
//! Beds play on the Ambience bus, which ducks under gunfire (a compressor keyed
//! from the Weapons bus) and sits low enough never to cover a footstep. Nothing
//! starts until there is a camera, so the dedicated server never plays any.

use std::collections::HashMap;

use godot::classes::audio_stream_player_3d::AttenuationModel;
use godot::classes::{
    AudioEffectLowPassFilter, AudioServer, AudioStream, AudioStreamOggVorbis, AudioStreamPlayer,
    AudioStreamPlayer3D, AudioStreamRandomizer, INode3D, Node, Node3D, PhysicsRayQueryParameters3D,
    ResourceLoader,
};
use godot::global::randf_range;
use godot::prelude::*;

use crate::acoustics::place_at;
use crate::audio;
use crate::engine_cache::{EngineCache, EngineCacheKey};
use crate::surfaces::{Surface, surface_at};
use crate::target::WORLD_LAYER;

const AMBIENCE_DIR: &str = "res://assets/audio/ambience";
const BUS: &str = "Ambience";
/// The outdoor bed's own bus, so it can be muffled indoors.
const OUTDOOR_BUS: &str = "Ambience (outdoor)";
/// The outdoor bed's low-pass, open outdoors and closed to this indoors.
const INDOOR_CUTOFF_HZ: f32 = 650.0;
const OPEN_CUTOFF_HZ: f32 = 20_000.0;
/// How much quieter the outdoor bed is from indoors, in dB.
const INDOOR_OUTDOOR_DB: f32 = 9.0;
/// How fast indoors and outdoors cross-fade, per second.
const BLEND_RATE: f32 = 1.8;
/// How many of a preset's one-shots are the wind, as on any map.
const GUST_SHARE: f64 = 0.3;
/// Silence, in dB, for a bed faded all the way out.
const SILENT_DB: f32 = -60.0;

/// How many loops play at once, the nearest for their reach first.
const LOOP_VOICES: usize = 8;
/// How much nearer (in shares of its reach) a silent loop must be to take the
/// place of one that plays, so two never trade places back and forth.
const KEEP_VOICE: f32 = 0.1;
/// How often who plays is judged, and how long a loop takes to fade in or out
/// (seconds).
const VOICE_INTERVAL: f32 = 0.2;
const VOICE_FADE: f32 = 0.7;
/// Placed one-shots sounding at once, and the least time between two starts.
const ONE_SHOT_VOICES: usize = 3;
const ONE_SHOT_GAP: f32 = 2.5;

/// Rain: how far up a roof still shelters (metres), how often it is looked for
/// (seconds), and where from: overhead, and at an arm's length each way, so
/// cover comes on across a doorway instead of all at once.
const ROOF_HEIGHT: f32 = 14.0;
const COVER_INTERVAL: f32 = 0.2;
const COVER_RAYS: [Vector3; 5] = [
    Vector3::ZERO,
    Vector3::new(0.9, 0.0, 0.0),
    Vector3::new(-0.9, 0.0, 0.0),
    Vector3::new(0.0, 0.0, 0.9),
    Vector3::new(0.0, 0.0, -0.9),
];
/// How much quieter the rain in the open is from under cover, in dB.
const COVERED_RAIN_DB: f32 = 6.0;

/// The guns of the distant battle (their `far` recordings), and whether each
/// fires bursts.
const BATTLE_GUNS: [(&str, bool); 6] = [
    ("m4", true),
    ("ak47", true),
    ("lsw6", true),
    ("pdw9", true),
    ("br3", false),
    ("m40", false),
];

/// A horizontal offset of `distance` metres in a random direction, `rise`
/// metres up.
fn around(distance: f32, rise: f32) -> Vector3 {
    let angle = randf_range(0.0, std::f64::consts::TAU) as f32;
    Vector3::new(angle.sin() * distance, rise, angle.cos() * distance)
}

/// A one-shot's takes (`ambience/<name>_N.ogg`).
fn one_shot(name: &str) -> Option<Gd<AudioStreamRandomizer>> {
    thread_local! {
        static CACHE: EngineCache<HashMap<String, Option<Gd<AudioStreamRandomizer>>>> =
            EngineCache::default();
    }
    CACHE.with_borrow_mut(|cache| {
        cache
            .entry(name.to_owned())
            .or_insert_with(|| audio::variations(&format!("{AMBIENCE_DIR}/{name}"), 1.06))
            .clone()
    })
}

/// Props that make a sound: a part of their scene path, the loop, its level,
/// and how far it carries (metres).
const PROP_SOUNDS: &[(&str, &str, f32, f32)] = &[
    ("/props/aircon/", "hum", -8.0, 16.0),
    ("/props/street_lamp/", "buzz", -20.0, 6.0),
    ("/props/security_light/", "buzz", -22.0, 5.0),
    ("/props/utility_box/", "buzz", -24.0, 4.0),
];

/// What is over the listener's head, in shares of the sky.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
struct Cover {
    metal: f32,
    roof: f32,
}

impl Cover {
    /// From what each ray up met: None for the sky, or whether it is sheet metal.
    fn of(rays: &[Option<bool>]) -> Self {
        let share = |metal: bool| {
            rays.iter().filter(|r| **r == Some(metal)).count() as f32 / rays.len().max(1) as f32
        };
        Self {
            metal: share(true),
            roof: share(false),
        }
    }

    fn toward(self, target: Self, t: f32) -> Self {
        Self {
            metal: self.metal + (target.metal - self.metal) * t,
            roof: self.roof + (target.roof - self.roof) * t,
        }
    }
}

/// A sound a map places: the map's [`Soundscape`] plays it from here.
#[derive(GodotClass)]
#[class(init, base = Node3D)]
pub struct AmbientSound {
    /// A file in `assets/audio/ambience`, or for a one-shot its numbered takes.
    #[export]
    sound: GString,
    /// Its level where it stands.
    #[export]
    level_db: f32,
    /// How far it carries (metres), fading evenly to nothing there. 0: the same
    /// over the whole map, for a sound whose distance is in the recording; the
    /// node then only gives its direction.
    #[export]
    #[init(val = 15.0)]
    reach: f32,
    /// The shortest and longest wait between plays, in seconds. Zero: a loop.
    #[export]
    every: Vector2,
    /// How far to any side of here each play of a one-shot may be (metres).
    #[export]
    scatter: f32,
    base: Base<Node3D>,
}

/// A loop and the voice it plays on while it is one of the nearest.
struct Loop {
    player: Gd<AudioStreamPlayer3D>,
    level_db: f32,
    reach: f32,
    /// Whether it should sound now, and how far it has faded in (0 to 1).
    wanted: bool,
    gain: f32,
}

/// A placed one-shot, and the seconds until it plays next.
struct Sparse {
    place: Gd<AmbientSound>,
    stream: Gd<AudioStreamRandomizer>,
    next: f32,
}

/// Groups a map puts a `Marker3D` in to make a sound there: the group, the
/// loop, its level, and how far it carries (metres).
const PLACED_SOUNDS: &[(&str, &str, f32, f32)] = &[
    ("sound_radio", "town_radio", -20.0, 18.0),
    ("sound_awning", "town_awning", -18.0, 14.0),
    ("sound_flies", "town_flies", -20.0, 5.0),
];

/// A sound that comes from somewhere around the listener now and then.
struct Shot {
    /// `ambience/<name>_N.ogg`.
    name: &'static str,
    /// How often it is picked, against the others.
    weight: f64,
    level_db: f32,
    /// How far away it is placed (metres), and how high.
    near: f32,
    far: f32,
    rise: f32,
    /// Heard through walls too (a war carries; a dove does not).
    indoors: bool,
}

/// How a map sounds when nothing happens: its beds and what it plays now and
/// then, and the seconds between those.
struct Preset {
    name: &'static str,
    outdoor: &'static str,
    outdoor_db: f32,
    indoor: &'static str,
    indoor_db: f32,
    shots: &'static [Shot],
    every: (f64, f64),
}

const fn shot(name: &'static str, weight: f64, level_db: f32, near: f32, far: f32) -> Shot {
    Shot {
        name,
        weight,
        level_db,
        near,
        far,
        rise: 3.0,
        indoors: false,
    }
}

const fn over_the_hills(name: &'static str, weight: f64, level_db: f32) -> Shot {
    Shot {
        name,
        weight,
        level_db,
        near: 250.0,
        far: 400.0,
        rise: 30.0,
        indoors: true,
    }
}

/// Every preset a map can name. Without one a map gets the exports as set, and
/// gusts and creaks.
const PRESETS: &[Preset] = &[TOWN];

/// Saffron: a border market town, late afternoon, after the evacuation.
const TOWN: Preset = Preset {
    name: "town",
    outdoor: "town",
    outdoor_db: -14.0,
    indoor: "town_plaster",
    indoor_db: -14.0,
    shots: &[
        shot("town_canvas", 3.0, -19.0, 10.0, 25.0),
        shot("town_shutter", 1.5, -23.0, 25.0, 45.0),
        shot("town_doves", 2.0, -20.0, 12.0, 30.0),
        shot("town_dogs", 1.2, -23.0, 80.0, 140.0),
        over_the_hills("town_artillery", 1.6, -14.0),
        over_the_hills("town_helicopter", 0.5, -17.0),
    ],
    every: (5.0, 14.0),
};

#[derive(GodotClass)]
#[class(init, base = Node3D)]
pub struct Soundscape {
    /// The place this map sounds like: `town`, or empty for the beds below
    /// with gusts and creaks. A preset sets the beds and their levels.
    #[export]
    preset: GString,
    /// Outdoor bed: a loop in `assets/audio/ambience` (`day`),
    /// or empty for none.
    #[export]
    #[init(val = GString::from("day"))]
    outdoor: GString,
    #[export]
    #[init(val = -16.0)]
    outdoor_db: f32,
    /// Indoor bed, while the listener is in an indoor reverb zone.
    #[export]
    #[init(val = GString::from("interior"))]
    indoor: GString,
    #[export]
    #[init(val = -14.0)]
    indoor_db: f32,
    /// Give air conditioners, lamps, and utility boxes their sounds.
    #[export]
    #[init(val = true)]
    prop_sounds: bool,
    /// Wind gusts and creaking metal now and then, outdoors.
    #[export]
    #[init(val = true)]
    one_shots: bool,
    /// A fight far beyond the map: distant bursts.
    #[export]
    distant_battle: bool,

    /// Rain, or empty for none: `<rain>`, `<rain>_metal`, and `<rain>_roof` in
    /// `assets/audio/ambience`, for the open, under sheet metal, and under any
    /// other roof.
    #[export]
    rain: GString,
    #[export]
    #[init(val = -19.5)]
    rain_db: f32,
    #[export]
    #[init(val = -18.0)]
    rain_metal_db: f32,
    #[export]
    #[init(val = -16.0)]
    rain_roof_db: f32,
    /// Rooms (boxes in the map's space) under sheet metal whose collision is not
    /// tagged so.
    #[export]
    metal_roofs: Array<Aabb>,

    /// The rain's beds, and how much of the sky over the listener is sheet
    /// metal and how much another roof (0 to 1 each, together at most 1): found,
    /// and blended.
    rain_open: Option<Gd<AudioStreamPlayer>>,
    rain_metal: Option<Gd<AudioStreamPlayer>>,
    rain_roof: Option<Gd<AudioStreamPlayer>>,
    found_cover: Cover,
    cover: Cover,
    next_cover: f32,

    /// One-shot players: a gust (non-positional, on the outdoor bus), a creak
    /// and the distant battle (positional), and when each plays next.
    gust_player: Option<Gd<AudioStreamPlayer>>,
    creak_player: Option<Gd<AudioStreamPlayer3D>>,
    battle_player: Option<Gd<AudioStreamPlayer3D>>,
    next_one_shot: f32,
    next_battle: f32,
    /// A burst in progress: rounds left, seconds between them, and the gun.
    burst: Option<(u32, f32, usize)>,
    battle_guns: Vec<Option<Gd<AudioStreamRandomizer>>>,
    /// One-shots and battle sounds played (tests).
    one_shots_played: u32,
    battle_played: u32,

    started: bool,
    /// 0 outdoors, 1 indoors, blended.
    indoors: f32,
    outdoor_player: Option<Gd<AudioStreamPlayer>>,
    indoor_player: Option<Gd<AudioStreamPlayer>>,
    loops: Vec<Loop>,
    next_voices: f32,
    sparse: Vec<Sparse>,
    sparse_voices: Vec<Gd<AudioStreamPlayer3D>>,
    since_sparse: f32,
    /// Placed one-shots played (tests).
    placed_played: u32,
    /// The beds the map's reverb zones name, each with how far it is faded in
    /// (0 to 1), and the one the listener is in. None: no such file.
    room_beds: HashMap<String, (Option<Gd<AudioStreamPlayer>>, f32)>,
    room_bed: String,
    /// What the preset plays now and then, and the last one it did.
    shots: Option<&'static Preset>,
    last_shot: usize,
    shot_player: Option<Gd<AudioStreamPlayer3D>>,
    base: Base<Node3D>,
}

#[godot_api]
impl INode3D for Soundscape {
    fn process(&mut self, delta: f64) {
        let _profile = crate::profile::scope("ambience");
        let Some(camera) = self.base().get_viewport().and_then(|v| v.get_camera_3d()) else {
            return;
        };
        let listener = camera.get_global_position();
        if !self.started {
            self.start();
        }
        let dt = delta as f32;
        let (inside, bed) = place_at(&self.base().get_tree(), listener);
        let target = if inside { 1.0 } else { 0.0 };
        let t = 1.0 - (-BLEND_RATE * dt).exp();
        self.indoors += (target - self.indoors) * t;
        if self.rain_open.is_some() {
            self.next_cover -= dt;
            if self.next_cover <= 0.0 {
                self.next_cover = COVER_INTERVAL;
                self.found_cover = self.cover_over(listener);
            }
            self.cover = self.cover.toward(self.found_cover, t);
        }
        self.enter_room(&bed, t);
        self.apply_blend();
        self.update_one_shots(listener, dt);
        self.update_battle(listener, dt);
        self.update_loops(listener, dt);
        self.update_sparse(listener, dt);
    }

    fn exit_tree(&mut self) {
        // The next map starts with the outdoor bus open.
        set_outdoor_cutoff(OPEN_CUTOFF_HZ);
    }
}

#[godot_api]
impl Soundscape {
    /// 0 outdoors, 1 indoors (tests).
    #[func]
    fn indoors(&self) -> f32 {
        self.indoors
    }

    /// The rain's players (tests): in the open, under metal, under a roof.
    #[func]
    fn rain_beds(&self) -> Array<Gd<AudioStreamPlayer>> {
        [&self.rain_open, &self.rain_metal, &self.rain_roof]
            .into_iter()
            .flatten()
            .cloned()
            .collect()
    }

    /// The beds' players (tests): outdoor, then indoor.
    #[func]
    fn beds(&self) -> Array<Gd<AudioStreamPlayer>> {
        self.outdoor_player
            .iter()
            .chain(self.indoor_player.iter())
            .cloned()
            .collect()
    }

    /// One-shots (gusts and creaks) played (tests).
    #[func]
    fn one_shots_heard(&self) -> u32 {
        self.one_shots_played
    }

    /// The room bed playing and how far it is faded in, 0 to 1 (tests).
    #[func]
    fn room_bed(&self) -> VarDictionary {
        let level = self.room_beds.get(&self.room_bed).map_or(0.0, |bed| bed.1);
        vdict! { "name" => self.room_bed.clone(), "level" => level }
    }

    #[func]
    fn battle_heard(&self) -> u32 {
        self.battle_played
    }

    /// The props' and the placed looping sounds, playing or not (tests).
    #[func]
    fn emitters(&self) -> Array<Gd<AudioStreamPlayer3D>> {
        self.loops.iter().map(|l| l.player.clone()).collect()
    }

    /// The voices placed one-shots play on (tests).
    #[func]
    fn sparse_voices(&self) -> Array<Gd<AudioStreamPlayer3D>> {
        self.sparse_voices.iter().cloned().collect()
    }

    /// Placed one-shots played (tests).
    #[func]
    fn placed_heard(&self) -> u32 {
        self.placed_played
    }
}

impl Soundscape {
    fn start(&mut self) {
        self.started = true;
        ensure_outdoor_bus();
        let wanted = self.preset.to_string();
        if let Some(preset) = PRESETS.iter().find(|p| p.name == wanted) {
            self.outdoor = preset.outdoor.into();
            self.outdoor_db = preset.outdoor_db;
            self.indoor = preset.indoor.into();
            self.indoor_db = preset.indoor_db;
            self.shots = Some(preset);
        } else if !wanted.is_empty() {
            godot_warn!("Soundscape: no preset called {wanted}");
        }
        let outdoor = self.outdoor.to_string();
        let indoor = self.indoor.to_string();
        self.outdoor_player = self.bed(&outdoor, OUTDOOR_BUS, "OutdoorBed");
        self.indoor_player = self.bed(&indoor, BUS, "IndoorBed");
        let rain = self.rain.to_string();
        if !rain.is_empty() {
            self.rain_open = self.bed(&rain, OUTDOOR_BUS, "Rain");
            self.rain_metal = self.bed(&format!("{rain}_metal"), BUS, "RainMetal");
            self.rain_roof = self.bed(&format!("{rain}_roof"), BUS, "RainRoof");
        }
        if self.prop_sounds {
            self.attach_prop_sounds();
        }
        self.gather_placed();
        if self.one_shots {
            let mut gust = AudioStreamPlayer::new_alloc();
            gust.set_name("Gust");
            gust.set_bus(OUTDOOR_BUS);
            self.base_mut().add_child(&gust);
            self.gust_player = Some(gust);
            self.creak_player = Some(self.positional("Creak", 2));
            if self.shots.is_some() {
                self.shot_player = Some(self.positional("Around", 3));
            }
            self.next_one_shot = randf_range(4.0, 10.0) as f32;
        }
        if self.distant_battle {
            self.battle_player = Some(self.positional("DistantBattle", 3));
            self.battle_guns = BATTLE_GUNS
                .iter()
                .map(|(key, _)| {
                    audio::variations(&format!("res://assets/audio/weapons/{key}/far"), 1.04)
                })
                .collect();
            self.next_battle = randf_range(2.0, 6.0) as f32;
        }
        self.apply_blend();
    }

    fn positional(&mut self, name: &str, polyphony: i32) -> Gd<AudioStreamPlayer3D> {
        let mut player = AudioStreamPlayer3D::new_alloc();
        player.set_name(name);
        player.set_bus(BUS);
        player.set_as_top_level(true);
        // Levels are set per sound; distance is in the recordings.
        player.set_attenuation_model(AttenuationModel::DISABLED);
        player.set_max_polyphony(polyphony);
        self.base_mut().add_child(&player);
        player
    }

    /// A gust or a creak every 7-18 s, outdoors.
    fn update_one_shots(&mut self, listener: Vector3, dt: f32) {
        if self.gust_player.is_none() {
            return;
        }
        self.next_one_shot -= dt;
        if self.next_one_shot > 0.0 {
            return;
        }
        if let Some(preset) = self.shots
            && randf_range(0.0, 1.0) > GUST_SHARE
        {
            self.next_one_shot = randf_range(preset.every.0, preset.every.1) as f32;
            self.play_shot(preset, listener);
            return;
        }
        self.next_one_shot = randf_range(7.0, 18.0) as f32;
        if self.indoors > 0.7 {
            return;
        }
        if self.shots.is_some() || randf_range(0.0, 1.0) < 0.7 {
            let level = self.outdoor_db + 3.0;
            if let (Some(stream), Some(player)) = (one_shot("gust"), self.gust_player.as_mut()) {
                player.set_stream(&stream);
                player.set_volume_db(level);
                player.play();
            }
        } else if let (Some(stream), Some(player)) = (one_shot("creak"), self.creak_player.as_mut())
        {
            let at = listener + around(randf_range(10.0, 25.0) as f32, 1.0);
            player.set_global_position(at);
            player.set_stream(&stream);
            player.set_volume_db(-20.0);
            player.play();
        }
        self.one_shots_played += 1;
    }

    /// One of the preset's sounds, from somewhere around the listener, never
    /// the same one twice running.
    fn play_shot(&mut self, preset: &'static Preset, listener: Vector3) {
        let inside = self.indoors > 0.7;
        let last = self.last_shot;
        let open = |i: usize, s: &Shot| i != last && (s.indoors || !inside);
        let total: f64 = preset
            .shots
            .iter()
            .enumerate()
            .filter(|(i, s)| open(*i, s))
            .map(|(_, s)| s.weight)
            .sum();
        let mut pick = randf_range(0.0, total);
        let Some((index, shot)) = preset.shots.iter().enumerate().find(|(i, s)| {
            if !open(*i, s) {
                return false;
            }
            pick -= s.weight;
            pick <= 0.0
        }) else {
            return;
        };
        let muffled = if inside { INDOOR_OUTDOOR_DB } else { 0.0 };
        if let (Some(stream), Some(player)) = (one_shot(shot.name), self.shot_player.as_mut()) {
            let distance = randf_range(f64::from(shot.near), f64::from(shot.far)) as f32;
            player.set_global_position(listener + around(distance, shot.rise));
            player.set_stream(&stream);
            player.set_volume_db(shot.level_db - muffled);
            player.play();
            self.last_shot = index;
            self.one_shots_played += 1;
        }
    }

    /// Fades in the bed of the room the listener is in and the others out.
    fn enter_room(&mut self, bed: &str, t: f32) {
        if self.room_bed != bed {
            bed.clone_into(&mut self.room_bed);
            if !bed.is_empty() && !self.room_beds.contains_key(bed) {
                let player = self.bed(bed, BUS, "RoomBed");
                self.room_beds.insert(bed.to_owned(), (player, 0.0));
            }
        }
        for (name, (player, amount)) in &mut self.room_beds {
            let target = if *name == self.room_bed { 1.0 } else { 0.0 };
            *amount += (target - *amount) * t;
            if let Some(player) = player {
                player.set_volume_db(fade_db(self.indoor_db, *amount));
            }
        }
    }

    /// The distant battle: a burst from one gun every 4-15 s, always far
    /// beyond the map.
    fn update_battle(&mut self, listener: Vector3, dt: f32) {
        if self.battle_player.is_none() {
            return;
        }
        self.next_battle -= dt;
        if self.next_battle > 0.0 {
            return;
        }
        // Inside, the battle is barely there.
        let level = -14.0 - 10.0 * self.indoors;
        match self.burst {
            Some((left, gap, gun)) if left > 0 => {
                let stream = self.battle_guns.get(gun).cloned().flatten();
                if let (Some(stream), Some(player)) = (stream, self.battle_player.as_mut()) {
                    player.set_stream(&stream);
                    player.set_volume_db(level);
                    player.play();
                }
                self.battle_played += 1;
                self.burst = Some((left - 1, gap, gun));
                self.next_battle = gap * randf_range(0.85, 1.2) as f32;
            }
            _ => {
                self.burst = None;
                self.next_battle = randf_range(4.0, 15.0) as f32;
                let at = listener + around(randf_range(250.0, 400.0) as f32, 0.0);
                if let Some(player) = self.battle_player.as_mut() {
                    player.set_global_position(at);
                }
                let gun = (randf_range(0.0, BATTLE_GUNS.len() as f64) as usize)
                    .min(BATTLE_GUNS.len() - 1);
                let (_, automatic) = BATTLE_GUNS[gun];
                let (rounds, gap) = if automatic {
                    (randf_range(3.0, 9.0) as u32, randf_range(0.08, 0.11) as f32)
                } else {
                    (randf_range(1.0, 4.0) as u32, randf_range(0.4, 0.9) as f32)
                };
                self.burst = Some((rounds, gap, gun));
                self.next_battle = 0.0;
            }
        }
    }

    fn bed(&mut self, name: &str, bus: &str, node: &str) -> Option<Gd<AudioStreamPlayer>> {
        let stream = looped(name)?;
        let length = stream.get_length();
        let mut player = AudioStreamPlayer::new_alloc();
        player.set_name(node);
        player.set_stream(&stream);
        player.set_bus(bus);
        player.set_volume_db(SILENT_DB);
        self.base_mut().add_child(&player);
        // Start somewhere in the loop, so each visit sounds a little different.
        player
            .play_ex()
            .from_position(randf_range(0.0, length) as f32)
            .done();
        Some(player)
    }

    fn apply_blend(&mut self) {
        let indoors = self.indoors.clamp(0.0, 1.0);
        if let Some(player) = &mut self.outdoor_player {
            player.set_volume_db(self.outdoor_db - INDOOR_OUTDOOR_DB * indoors);
        }
        if let Some(player) = &mut self.indoor_player {
            // A room with a bed of its own takes the common one's place.
            let own = self
                .room_beds
                .values()
                .filter(|(player, _)| player.is_some())
                .map(|(_, amount)| amount)
                .sum::<f32>();
            let common = (indoors - own).clamp(0.0, 1.0);
            player.set_volume_db(fade_db(self.indoor_db, common));
        }
        let Cover { metal, roof } = self.cover;
        let covered = (metal + roof).min(1.0);
        if let Some(player) = &mut self.rain_open {
            let level = self.rain_db - INDOOR_OUTDOOR_DB * indoors - COVERED_RAIN_DB * covered;
            player.set_volume_db(level);
        }
        if let Some(player) = &mut self.rain_metal {
            player.set_volume_db(fade_db(self.rain_metal_db, metal));
        }
        if let Some(player) = &mut self.rain_roof {
            player.set_volume_db(fade_db(self.rain_roof_db, roof));
        }
        // Closes evenly in octaves as the listener steps inside.
        let cutoff = OPEN_CUTOFF_HZ * (INDOOR_CUTOFF_HZ / OPEN_CUTOFF_HZ).powf(indoors);
        set_outdoor_cutoff(cutoff);
    }

    /// What keeps the rain off the listener: rays up, against the world.
    fn cover_over(&self, listener: Vector3) -> Cover {
        let Some(mut space) = self
            .base()
            .get_world_3d()
            .and_then(|w| w.get_direct_space_state())
        else {
            return Cover::default();
        };
        let named = self
            .metal_roofs
            .iter_shared()
            .any(|room| room.contains_point(listener));
        let rays = COVER_RAYS.map(|side| {
            let from = listener + side;
            let query =
                PhysicsRayQueryParameters3D::create_ex(from, from + Vector3::UP * ROOF_HEIGHT)
                    .collision_mask(WORLD_LAYER)
                    .done()?;
            let hit = space.intersect_ray(&query);
            let collider = hit.get("collider")?.try_to::<Gd<Node>>().ok();
            let face = hit
                .get("face_index")
                .and_then(|f| f.try_to::<i32>().ok())
                .unwrap_or(-1);
            Some(named || surface_at(collider.as_ref(), face) == Surface::Metal)
        });
        Cover::of(&rays)
    }

    /// A looping sound on every prop that makes one, at the prop's middle.
    fn attach_prop_sounds(&mut self) {
        let Some(root) = self.base().get_parent() else {
            return;
        };
        let mut found = Vec::new();
        collect_props(&root, &mut found);
        let tree = self.base().get_tree();
        for (group, name, db, range) in PLACED_SOUNDS {
            for node in tree.get_nodes_in_group(*group).iter_shared() {
                if let Ok(marker) = node.try_cast::<Node3D>()
                    && root.is_ancestor_of(&marker)
                {
                    found.push((marker, *name, *db, *range));
                }
            }
        }
        for (mut prop, name, level_db, range) in found {
            let Some(stream) = looped(name) else {
                continue;
            };
            let mut player = AudioStreamPlayer3D::new_alloc();
            player.set_name("PropSound");
            player.set_stream(&stream);
            player.set_bus(BUS);
            player.set_attenuation_model(AttenuationModel::INVERSE_SQUARE_DISTANCE);
            player.set_unit_size(3.0);
            player.set_max_distance(range);
            player.set_position(Vector3::UP * 0.6);
            self.add_loop(&mut prop, player, level_db, range);
        }
    }

    /// Puts a loop's player under the node it sounds from, silent until
    /// `update_loops` gives it a voice.
    fn add_loop(
        &mut self,
        place: &mut Gd<Node3D>,
        mut player: Gd<AudioStreamPlayer3D>,
        level_db: f32,
        reach: f32,
    ) {
        player.set_volume_db(SILENT_DB);
        place.add_child(&player);
        self.loops.push(Loop {
            player,
            level_db,
            reach,
            wanted: false,
            gain: 0.0,
        });
    }

    /// Finds the map's `AmbientSound` nodes and makes ready what they play.
    fn gather_placed(&mut self) {
        let Some(root) = self.base().get_parent() else {
            return;
        };
        let mut found = Vec::new();
        collect_placed(&root, &mut found);
        for place in found {
            let (sound, level_db, reach, every) = {
                let p = place.bind();
                (p.sound.to_string(), p.level_db, p.reach, p.every)
            };
            if every.y > 0.0 {
                let Some(stream) = audio::variations(&format!("{AMBIENCE_DIR}/{sound}"), 1.04)
                else {
                    godot_warn!("Soundscape: no takes of {sound}");
                    continue;
                };
                // Anywhere in the first wait, so a match does not open on them all.
                let next = randf_range(3.0, f64::from(every.y)) as f32;
                self.sparse.push(Sparse {
                    place,
                    stream,
                    next,
                });
            } else if let Some(stream) = looped(&sound) {
                let mut player = AudioStreamPlayer3D::new_alloc();
                player.set_name("Loop");
                player.set_stream(&stream);
                player.set_bus(BUS);
                reach_to(&mut player, reach);
                self.add_loop(&mut place.upcast(), player, level_db, reach);
            }
        }
        if !self.sparse.is_empty() {
            self.sparse_voices = (0..ONE_SHOT_VOICES)
                .map(|i| self.positional(&format!("Placed{}", i + 1), 1))
                .collect();
        }
    }

    /// Gives the nearest loops the voices, and fades each toward where it
    /// should be. A silent one does not play, so it costs nothing.
    fn update_loops(&mut self, listener: Vector3, dt: f32) {
        // A prop may have gone with its loop.
        self.loops.retain(|l| l.player.is_instance_valid());
        self.next_voices -= dt;
        if self.next_voices <= 0.0 {
            self.next_voices = VOICE_INTERVAL;
            let nearness: Vec<Option<f32>> = self
                .loops
                .iter()
                .map(|l| {
                    let away = l.player.get_global_position().distance_to(listener);
                    voice_claim(away, l.reach, l.wanted)
                })
                .collect();
            for (l, wanted) in self.loops.iter_mut().zip(nearest(&nearness, LOOP_VOICES)) {
                l.wanted = wanted;
            }
        }
        for l in &mut self.loops {
            let target = if l.wanted { 1.0 } else { 0.0 };
            if l.gain == target {
                continue;
            }
            if l.gain == 0.0 {
                let length = l.player.get_stream().map_or(0.0, |s| s.get_length());
                l.player.set_volume_db(SILENT_DB);
                // Somewhere in the loop, so two of the same never run together.
                l.player
                    .play_ex()
                    .from_position(randf_range(0.0, length) as f32)
                    .done();
            }
            let step = dt / VOICE_FADE;
            l.gain = (l.gain + (target - l.gain).clamp(-step, step)).clamp(0.0, 1.0);
            if l.gain == 0.0 {
                l.player.stop();
            } else {
                l.player.set_volume_db(fade_db(l.level_db, l.gain));
            }
        }
    }

    /// Plays the placed one-shots as they come due, one at a time.
    fn update_sparse(&mut self, listener: Vector3, dt: f32) {
        self.since_sparse += dt;
        let mut due = None;
        for (i, s) in self.sparse.iter_mut().enumerate() {
            s.next -= dt;
            if s.next <= 0.0 && due.is_none() {
                due = Some(i);
            }
        }
        let Some(index) = due.filter(|_| self.since_sparse >= ONE_SHOT_GAP) else {
            return;
        };
        let sparse = &mut self.sparse[index];
        if !sparse.place.is_instance_valid() {
            self.sparse.remove(index);
            return;
        }
        let (level_db, reach, every, scatter) = {
            let p = sparse.place.bind();
            (p.level_db, p.reach, p.every, p.scatter)
        };
        sparse.next = randf_range(f64::from(every.x), f64::from(every.y)) as f32;
        let at = sparse.place.get_global_position()
            + around(randf_range(0.0, f64::from(scatter)) as f32, 0.0);
        if reach > 0.0 && at.distance_to(listener) >= reach {
            return;
        }
        let Some(voice) = self.sparse_voices.iter_mut().find(|v| !v.is_playing()) else {
            return;
        };
        reach_to(voice, reach);
        voice.set_global_position(at);
        voice.set_stream(&sparse.stream);
        voice.set_volume_db(level_db);
        voice.play();
        self.since_sparse = 0.0;
        self.placed_played += 1;
    }
}

/// Lets a sound fade evenly with distance to nothing at `reach` metres, or (0)
/// play at one level everywhere.
fn reach_to(player: &mut Gd<AudioStreamPlayer3D>, reach: f32) {
    player.set_attenuation_model(AttenuationModel::DISABLED);
    player.set_max_distance(reach.max(0.0));
    audio::no_distance_filter(player);
}

/// How strong a loop's claim to a voice is (less is stronger): its distance in
/// shares of its reach, or None out of reach. One that already plays holds on
/// to its voice a little.
fn voice_claim(distance: f32, reach: f32, playing: bool) -> Option<f32> {
    if reach > 0.0 && distance >= reach {
        return None;
    }
    let share = if reach > 0.0 { distance / reach } else { 0.0 };
    Some(if playing { share - KEEP_VOICE } else { share })
}

/// Which of the `claims` are among the `voices` strongest.
fn nearest(claims: &[Option<f32>], voices: usize) -> Vec<bool> {
    let mut order: Vec<(f32, usize)> = claims
        .iter()
        .enumerate()
        .filter_map(|(i, claim)| claim.map(|c| (c, i)))
        .collect();
    order.sort_by(|a, b| a.0.total_cmp(&b.0));
    let mut out = vec![false; claims.len()];
    for (_, i) in order.into_iter().take(voices) {
        out[i] = true;
    }
    out
}

/// The `AmbientSound` nodes under `node`.
fn collect_placed(node: &Gd<Node>, out: &mut Vec<Gd<AmbientSound>>) {
    if let Ok(place) = node.clone().try_cast::<AmbientSound>() {
        out.push(place);
    }
    for child in node.get_children().iter_shared() {
        collect_placed(&child, out);
    }
}

/// Props under `node` that make a sound, with that sound's settings.
fn collect_props(node: &Gd<Node>, out: &mut Vec<(Gd<Node3D>, &'static str, f32, f32)>) {
    let path = node.get_scene_file_path().to_string();
    if !path.is_empty()
        && let Some((_, name, db, range)) = PROP_SOUNDS.iter().find(|(key, ..)| path.contains(key))
        && let Ok(prop) = node.clone().try_cast::<Node3D>()
    {
        out.push((prop, name, *db, *range));
        return;
    }
    for child in node.get_children().iter_shared() {
        collect_props(&child, out);
    }
}

/// `assets/audio/ambience/<name>.ogg`, set to loop.
fn looped(name: &str) -> Option<Gd<AudioStream>> {
    if name.is_empty() {
        return None;
    }
    let path = format!("{AMBIENCE_DIR}/{name}.ogg");
    let mut loader = ResourceLoader::singleton();
    if !loader.exists(&path) {
        godot_warn!("Soundscape: no ambience loop at {path}");
        return None;
    }
    let stream = loader.load(&path)?.try_cast::<AudioStream>().ok()?;
    if let Ok(mut ogg) = stream.clone().try_cast::<AudioStreamOggVorbis>() {
        ogg.set_loop(true);
    }
    Some(stream)
}

/// `level_db` at full `amount`, fading to silence at 0 on a curve that
/// sounds even.
fn fade_db(level_db: f32, amount: f32) -> f32 {
    if amount <= 0.001 {
        return SILENT_DB;
    }
    (level_db + 20.0 * amount.log10()).max(SILENT_DB)
}

/// The outdoor bed's bus with its low-pass, made once. It sends into the
/// Ambience bus, so the ambience volume and the gunfire ducking apply.
fn ensure_outdoor_bus() {
    if AudioServer::singleton().get_bus_index(OUTDOOR_BUS) >= 0 {
        return;
    }
    crate::audio::with_mixer_held(|server| {
        let index = server.get_bus_count();
        server.add_bus();
        server.set_bus_name(index, OUTDOOR_BUS);
        server.set_bus_send(index, BUS);
        let mut filter = AudioEffectLowPassFilter::new_gd();
        filter.set_cutoff(OPEN_CUTOFF_HZ);
        server.add_bus_effect(index, &filter);
    });
}

fn set_outdoor_cutoff(cutoff: f32) {
    let mut server = AudioServer::singleton();
    let index = server.get_bus_index(OUTDOOR_BUS);
    if index < 0 || server.get_bus_effect_count(index) == 0 {
        return;
    }
    if let Some(mut filter) = server
        .get_bus_effect(index, 0)
        .and_then(|e| e.try_cast::<AudioEffectLowPassFilter>().ok())
    {
        filter.set_cutoff(cutoff);
    }
    // Wide open, the filter only costs time.
    server.set_bus_effect_enabled(index, 0, cutoff < OPEN_CUTOFF_HZ * 0.95);
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_bed_fades_to_silence() {
        assert_eq!(fade_db(-14.0, 1.0), -14.0);
        assert_eq!(fade_db(-14.0, 0.0), SILENT_DB);
        assert!(fade_db(-14.0, 0.5) < -14.0 && fade_db(-14.0, 0.5) > -24.0);
    }

    #[test]
    fn cover_is_shared_between_the_roofs_overhead() {
        assert_eq!(Cover::of(&[None; 5]), Cover::default());
        let edge = Cover::of(&[Some(true), Some(true), Some(false), None, None]);
        assert_eq!((edge.metal, edge.roof), (0.4, 0.2));
        let blended = Cover::default().toward(edge, 0.5);
        assert_eq!((blended.metal, blended.roof), (0.2, 0.1));
    }

    #[test]
    fn the_nearest_loops_get_the_voices() {
        let claims = [Some(0.9), None, Some(0.1), Some(0.5)];
        assert_eq!(nearest(&claims, 2), [false, false, true, true]);
        assert_eq!(nearest(&claims, 8), [true, false, true, true]);
        assert_eq!(nearest(&[], 2), [false; 0]);
    }

    #[test]
    fn a_loop_out_of_reach_wants_no_voice() {
        assert_eq!(voice_claim(15.0, 15.0, true), None);
        assert_eq!(voice_claim(7.5, 15.0, false), Some(0.5));
        assert_eq!(voice_claim(400.0, 0.0, false), Some(0.0));
    }

    #[test]
    fn a_playing_loop_keeps_its_voice_from_one_barely_nearer() {
        let kept = voice_claim(8.0, 16.0, true);
        assert!(kept < voice_claim(7.2, 16.0, false));
        assert!(kept > voice_claim(5.6, 16.0, false));
    }

    #[test]
    fn every_prop_sound_has_a_range() {
        for (key, name, _, range) in PROP_SOUNDS {
            assert!(key.starts_with("/props/") && key.ends_with('/'));
            assert!(!name.is_empty() && *range > 0.0);
        }
    }
}
