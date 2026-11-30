//! Small helpers for building sound variations from numbered files.

use godot::classes::{AudioStream, AudioStreamRandomizer, Node3D, ResourceLoader};
use godot::prelude::*;

/// Voices for a gunshot whose snap layer is the whole shot (room and echo
/// included, about 1.2 s): enough that full auto at 600 rounds a minute never
/// cuts a ringing shot short.
pub const WHOLE_SHOT_VOICES: i32 = 14;

/// Voices for each acoustic-space tail of a gun (`tail_open`, `tail_walls`,
/// `tail_small`, `tail_hall`): full auto lets a few seconds of tails overlap,
/// so a hall builds up under a long burst instead of each shot cutting the
/// last one's ring.
pub const TAIL_VOICES: i32 = 8;

/// Voices for the close layer of a four-space gun (its first ~50 ms).
pub const CLOSE_VOICES: i32 = 6;

/// Loads `<base>.ogg`, or `<base>_1.ogg`, `<base>_2.ogg`, ... into a randomizer
/// that never repeats the same file twice in a row. `.wav` files work too; short
/// transient sounds use them because Vorbis smears sharp attacks. Returns `None`
/// when no file exists, so missing optional sounds are skipped silently.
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

pub fn variations(base: &str, pitch: f32) -> Option<Gd<AudioStreamRandomizer>> {
    let mut loader = ResourceLoader::singleton();
    let mut paths = Vec::new();
    paths.extend(find(&mut loader, base));
    for i in 1..=8 {
        let Some(path) = find(&mut loader, &format!("{base}_{i}")) else {
            break;
        };
        paths.push(path);
    }
    if paths.is_empty() {
        return None;
    }
    let mut randomizer = AudioStreamRandomizer::new_gd();
    for path in &paths {
        if let Some(stream) = loader
            .load(path)
            .and_then(|r| r.try_cast::<AudioStream>().ok())
        {
            randomizer.add_stream(-1, &stream);
        }
    }
    randomizer.set_random_pitch(pitch);
    randomizer.set_random_volume_offset_db(1.5);
    Some(randomizer)
}

/// The path of `<stem>.ogg` or `<stem>.wav`, whichever exists.
fn find(loader: &mut Gd<ResourceLoader>, stem: &str) -> Option<String> {
    ["ogg", "wav"]
        .into_iter()
        .map(|ext| format!("{stem}.{ext}"))
        .find(|path| loader.exists(path))
}

/// Plays a positioned Zombies cue if a stream is assigned or present on disk:
/// `asset` is the file's stem under `res://assets/audio/zombies/` (the table
/// in `scripts/zombies_audio.gd`), and numbered files (`<stem>_1.ogg`, ...)
/// are variations. A missing file leaves the cue silent.
pub fn zombies_cue(parent: &mut Gd<Node3D>, cue: &str, asset: &str) {
    use godot::classes::AudioStreamPlayer3D;

    let mut player = if let Some(player) = parent.try_get_node_as::<AudioStreamPlayer3D>(cue) {
        player
    } else {
        let mut player = AudioStreamPlayer3D::new_alloc();
        player.set_name(cue);
        player.set_bus("Effects");
        player.set_unit_size(6.0);
        parent.add_child(&player);
        player
    };
    if player.get_stream().is_none()
        && let Some(stream) = variations(&format!("res://assets/audio/zombies/{asset}"), 1.0)
    {
        player.set_stream(&stream);
    }
    if player.get_stream().is_some() {
        player.play();
    }
}
