//! Small helpers for building sound variations from numbered files.

use std::cell::RefCell;
use std::collections::HashMap;
use std::time::{Duration, Instant};

use godot::classes::audio_stream_player_3d::AttenuationModel;
use godot::classes::{
    AudioServer, AudioStream, AudioStreamPlayer, AudioStreamPlayer3D, AudioStreamRandomizer,
    Engine, GDScript, Node, Node3D, ResourceLoader,
};
use godot::prelude::*;

use crate::engine_cache::{EngineCache, EngineCacheKey};

/// The takes [`variations`] has found by base path; none when it found nothing.
type Known = HashMap<String, Vec<Gd<AudioStream>>>;

thread_local! {
    static TAKES: EngineCache<Known> = EngineCache::default();
}

/// Voices for a gunshot whose snap layer is the whole shot (room and echo
/// included, about 1.2 s): enough that full auto at 600 rounds a minute never
/// cuts a ringing shot short.
pub const WHOLE_SHOT_VOICES: i32 = 14;

/// Voices for each acoustic-space tail of a gun (`tail_open`, `tail_walls`,
/// `tail_small`, `tail_hall`): full auto lets a few seconds of tails overlap,
/// so a hall builds up under a long burst instead of each shot cutting the
/// last one's ring.
pub const TAIL_VOICES: i32 = 8;

/// Voices for the close layer of a four-space gun and the thump under it: up to
/// 0.6 s long, and full auto lays one over the next every 50 to 100 ms, so a
/// burst runs together instead of each round cutting the last one's weight.
pub const CLOSE_VOICES: i32 = 8;

/// The script that waits for the mixer on a thread of its own. It is GDScript
/// because this library only calls the engine from the main thread.
const FENCE_SCRIPT: &str = "res://scripts/mixer_fence.gd";

/// Longest wait for the mixer on quitting. Three mixes take about 40 ms; a busy
/// machine can hold the mixing thread up for far longer.
const MIXER_LAST_WAIT: Duration = Duration::from_secs(1);

thread_local! {
    static FENCE: RefCell<Option<Gd<RefCounted>>> = const { RefCell::new(None) };
}

/// Keeps the engine from freeing what the audio mixer is still reading
/// (`godot/scripts/mixer_fence.gd` says why and how). Called once a frame, just
/// before the engine's cleanup.
pub fn fence_mixer() {
    if Engine::singleton().is_editor_hint() {
        return;
    }
    let fence = FENCE.with_borrow_mut(|fence| {
        if fence.is_none() {
            *fence = try_load::<GDScript>(FENCE_SCRIPT)
                .ok()
                .and_then(|mut script| script.try_instantiate(&[]).ok())
                .and_then(|made| made.try_to().ok());
        }
        fence.clone()
    });
    match fence {
        Some(mut fence) => {
            fence.call("frame", &[]);
        }
        // Without the script, wait here: dearer, and as safe.
        None => with_mixer_held(|_| ()),
    }
}

/// Lets go of the mixer, before the audio server goes: ends the fence's thread,
/// then lets the mixer finish the sounds that were playing as the scene closed.
///
/// The mixer fades a stopped sound out and only then frees it. The engine shuts
/// down without waiting for that, so every sound still playing on quitting (the
/// ambience always is) stayed in memory with its recording.
pub fn stop_mixer() {
    if let Some(mut fence) = FENCE.take() {
        fence.call("stop", &[]);
    }
    if Engine::singleton().is_editor_hint() {
        return;
    }
    let server = AudioServer::singleton();
    let give_up = Instant::now() + MIXER_LAST_WAIT;
    // Only a time since the last mix that falls means a mix ran: the first
    // reading alone says nothing.
    let (mut mixes, mut last) = (0, server.get_time_since_last_mix());
    // One mix may have started before the last sound stopped; the next fades it
    // out.
    while mixes < 3 && Instant::now() < give_up {
        let since = server.get_time_since_last_mix();
        if since < last {
            mixes += 1;
        }
        last = since;
        std::thread::sleep(Duration::from_millis(1));
    }
}

/// Runs `change` with the mixer kept out: for adding a bus, which the engine
/// does without its own lock while the mixer walks the list of buses.
pub fn with_mixer_held<R>(change: impl FnOnce(&mut Gd<AudioServer>) -> R) -> R {
    /// Lets the mixer go again, even if `change` panics.
    struct Held(Gd<AudioServer>);
    impl Drop for Held {
        fn drop(&mut self) {
            self.0.unlock();
        }
    }
    let mut held = Held(AudioServer::singleton());
    held.0.lock();
    change(&mut held.0)
}

/// The next voice of a pool: a free one, or else the one whose turn it is (the
/// oldest, since voices are handed out in turn).
fn next_voice(playing: impl Iterator<Item = bool>, turn: usize) -> usize {
    let playing: Vec<bool> = playing.collect();
    let count = playing.len().max(1);
    (0..count)
        .map(|step| (turn + step) % count)
        .find(|&i| !playing.get(i).copied().unwrap_or(false))
        .unwrap_or(turn % count)
}

/// A few positional voices for sounds that follow each other closely (one
/// player's steps, their kit). Each sound takes a voice of its own: Godot's
/// player stops everything it is playing when it is given another stream, and
/// moves and turns up what still rings when it is given another place or
/// level, whatever its polyphony.
pub struct Voices3D {
    players: Vec<Gd<AudioStreamPlayer3D>>,
    turn: usize,
}

impl Voices3D {
    /// `count` voices on `bus`, children of `owner`, called `name`, `name2`...
    /// A sound's level is set as it plays, not by distance.
    pub fn new(owner: &mut Gd<Node3D>, name: &str, bus: &str, count: usize) -> Self {
        let players = (0..count)
            .map(|i| {
                let mut player = AudioStreamPlayer3D::new_alloc();
                player.set_name(&voice_name(name, i));
                player.set_bus(bus);
                player.set_attenuation_model(AttenuationModel::DISABLED);
                no_distance_filter(&mut player);
                owner.add_child(&player);
                player
            })
            .collect();
        Self { players, turn: 0 }
    }

    /// Lets distance set the level instead: full within `unit` metres, 6 dB
    /// less per doubling past it, and gone by `range`.
    pub fn falling_off(mut self, unit: f32, range: f32) -> Self {
        for player in &mut self.players {
            player.set_attenuation_model(AttenuationModel::INVERSE_DISTANCE);
            player.set_unit_size(unit);
            player.set_max_distance(range);
        }
        self
    }

    /// Whether the voices are still in the scene (their owner may be gone).
    pub fn alive(&self) -> bool {
        self.players.iter().all(|p| p.is_instance_valid())
    }

    /// Plays `stream` at `position` at `volume_db`.
    pub fn play(&mut self, stream: &Gd<AudioStreamRandomizer>, position: Vector3, volume_db: f32) {
        let index = next_voice(self.players.iter().map(|p| p.is_playing()), self.turn);
        let Some(player) = self.players.get_mut(index) else {
            return;
        };
        self.turn = index + 1;
        player.set_global_position(position);
        player.set_stream(stream);
        player.set_volume_db(volume_db);
        player.play();
    }

    /// One of the voices, for where it is in the scene.
    pub fn node(&self) -> &Gd<AudioStreamPlayer3D> {
        &self.players[0]
    }

    /// Moves every voice to `bus`, for the sounds it plays from now on.
    pub fn set_bus(&mut self, bus: &str) {
        for player in &mut self.players {
            player.set_bus(bus);
        }
    }
}

/// [`Voices3D`] for the local player's own sounds, heard from inside.
pub struct Voices {
    players: Vec<Gd<AudioStreamPlayer>>,
    turn: usize,
}

impl Voices {
    pub fn new(owner: &mut Gd<Node>, name: &str, bus: &str, count: usize) -> Self {
        let players = (0..count)
            .map(|i| {
                let mut player = AudioStreamPlayer::new_alloc();
                player.set_name(&voice_name(name, i));
                player.set_bus(bus);
                owner.add_child(&player);
                player
            })
            .collect();
        Self { players, turn: 0 }
    }

    pub fn play(&mut self, stream: &Gd<AudioStreamRandomizer>, volume_db: f32) {
        let index = next_voice(self.players.iter().map(|p| p.is_playing()), self.turn);
        let Some(player) = self.players.get_mut(index) else {
            return;
        };
        self.turn = index + 1;
        player.set_stream(stream);
        player.set_volume_db(volume_db);
        player.play();
    }

    pub fn stop(&mut self) {
        for player in &mut self.players {
            player.stop();
        }
    }
}

fn voice_name(name: &str, index: usize) -> String {
    if index == 0 {
        name.to_owned()
    } else {
        format!("{name}{}", index + 1)
    }
}

/// Turns off a positional player's own distance filter. Godot takes up to
/// 24 dB off everything above 5 kHz by how far a sound is turned down, and
/// counts its volume as if it were distance: a quiet sound right beside the
/// listener comes out as dull as one far away.
pub fn no_distance_filter(player: &mut Gd<AudioStreamPlayer3D>) {
    player.set_attenuation_filter_cutoff_hz(20_500.0);
}

/// Whose shot a weapon plays (its key under `assets/audio/weapons/`): its
/// own once it has one (`snap` takes), or else the weapon it borrows from
/// (`lender`, the view's `sound_from`; empty for none). A new weapon ships
/// on a close one's shot, and its own takes over as soon as its files land.
pub fn shot_source(own: &str, lender: &str) -> String {
    let has_own = variations(&format!("res://assets/audio/weapons/{own}/snap"), 1.0).is_some();
    if has_own || lender.is_empty() {
        own.to_owned()
    } else {
        lender.to_owned()
    }
}

/// Loads `<base>.ogg`, or `<base>_1.ogg`, `<base>_2.ogg`, ... into a randomizer
/// that never repeats the same file twice in a row. `.wav` files work too; short
/// transient sounds use them because Vorbis smears sharp attacks. Returns `None`
/// when no file exists, so missing optional sounds are skipped silently.
///
/// The files are found once and shared: that takes a dozen questions to the
/// file system, and every player fires, steps, and reloads with the same
/// recordings. The randomizer is the caller's own, because it is what
/// remembers the last take. Two players on one randomizer would each advance
/// the other's memory, and either could then hear its own last take again.
pub fn variations(base: &str, pitch: f32) -> Option<Gd<AudioStreamRandomizer>> {
    let known = TAKES.with_borrow(|known| known.get(base).cloned());
    let takes = known.unwrap_or_else(|| {
        let found = load_takes(base);
        TAKES.with_borrow_mut(|known| known.insert(base.to_owned(), found.clone()));
        found
    });
    if takes.is_empty() {
        return None;
    }
    let mut randomizer = AudioStreamRandomizer::new_gd();
    for take in &takes {
        randomizer.add_stream(-1, take);
    }
    randomizer.set_random_pitch(pitch);
    randomizer.set_random_volume_offset_db(1.5);
    Some(randomizer)
}

fn load_takes(base: &str) -> Vec<Gd<AudioStream>> {
    let mut loader = ResourceLoader::singleton();
    let mut paths = Vec::new();
    paths.extend(find(&mut loader, base));
    for i in 1..=8 {
        let Some(path) = find(&mut loader, &format!("{base}_{i}")) else {
            break;
        };
        paths.push(path);
    }
    paths
        .iter()
        .filter_map(|path| loader.load(path)?.try_cast::<AudioStream>().ok())
        .collect()
}

/// The path of `<stem>.ogg` or `<stem>.wav`, whichever exists.
fn find(loader: &mut Gd<ResourceLoader>, stem: &str) -> Option<String> {
    ["ogg", "wav"]
        .into_iter()
        .map(|ext| format!("{stem}.{ext}"))
        .find(|path| loader.exists(path))
}

#[cfg(test)]
mod tests {
    use super::next_voice;

    #[test]
    fn a_free_voice_plays_before_a_busy_one_is_cut() {
        assert_eq!(next_voice([false, false, false].into_iter(), 1), 1);
        assert_eq!(next_voice([true, false, true].into_iter(), 2), 1);
        // All busy: the one whose turn it is, the oldest.
        assert_eq!(next_voice([true, true, true].into_iter(), 5), 2);
    }
}
