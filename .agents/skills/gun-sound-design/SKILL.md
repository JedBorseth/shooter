---
name: gun-sound-design
description: Make or remake a gun's firing sound (any weapon in godot/data/weapons). Layer it the way Call of Duty does (crack, body and thump, action, a tail per space, suppressed, distance) from real recordings with tools/build_gun_spaces.py, match it to the gun's Call of Duty counterpart by measurement, check it in the game's own mix, and ship it.
---

# Gun sound design

Use this whenever a gunshot is made, changed, or judged.

## What the owner wants

- **It should sound like Call of Duty** (2026-12-22: "make it much more Call of
  Duty inspired so it's like a Call of Duty game"). A player should notice in the
  first burst: a hard crack, a thump in the chest, a thick body, the bolt running
  between rounds, a tail that says where you are, all glued into one wall.
- **Modern Warfare (2019) and Black Ops 6** are the reference, with Black Ops 2 and
  3 where they have the closer gun. Their audio is a measuring stick only: never
  commit, ship, attach, or publish it, and never resample it into our sounds.
- **A gun you can name with your eyes shut.** Each has one word it should sound
  like (the table in `docs/audio.md`, "Gunshots").
- **A different sound per space**: open ground (rings out), near walls (slapback),
  small room (tight, boomy), big hall (big and long), plus distance.
- **Real recordings only.** No AI audio, and no synthesized layers (kicks, sub
  thumps, noise, synthetic reverbs): they made shots sound fake. Any processing of
  a real recording is fine, and so is a recording of something else: the thump
  under every gun is a tank, an explosion, or a heavy suppressed rifle, sped up.
- **Enemy footsteps stay audible under your own fire**, in the gaps between
  rounds. Measure it whenever the body, action or tails change.
- **No listening gate** (2026-11-30: "stop holding stuff for listening just go
  ahead and merge"). Judge by measurement against the reference, then ship.

## What went wrong before, and how to see it

- **Measure in the game, not in the file.** The old guns were matched to their
  references in tone as files, then a bus compressor pushed everything after the
  first 2 ms down by up to 15 dB. Godot's compressor takes off about twice what its
  ratio says; `tools/audio_preview.py` does its arithmetic exactly.
- **Tone is not enough.** Band shares can match to 1 dB while the gun is a row of
  clicks. Two numbers say whether it is a wall, over a spray at the gun's own rate:

  | | Call of Duty | Before | Now |
  | --- | --- | --- | --- |
  | Fall between rounds | 9 to 11 dB | 13 to 27 | 10 to 16 |
  | Peak over average (crest) | 10 to 13 dB | 15 to 22 | 13 to 18 |

- **Recordings made in a field are thin**: 20 ms of crack and nothing. The body has
  to come from close-mic'd or indoor shots layered under them.
- **Highs that hold for long bury footsteps**, and make rounds blur. Hold the lows,
  drop the highs.

## Sources and licences

- **Gunshots and actions:** bart's Free Firearm Sound Library raw tracks (CC0),
  fetched from the Internet Archive one track at a time (`--cache DIR` keeps them).
  Pin every new track's SHA-256 in `build_weapon_audio.RAW_SHA256`.
- **Body and thump:** Freesound, CC0 only, pinned in `gun_recipes.FREESOUND`. Look for
  shots recorded indoors or right at the gun.
- **Spaces:** OpenAIR impulse responses, fetched from
  `https://webfiles.york.ac.uk/OPENAIR/IRs/<space>/` and pinned in
  `build_gun_spaces.IRS`. Each space has its own licence (CC BY 4.0, CC BY-SA 3.0,
  or public domain): read its OpenAIR page and credit it in
  `godot/assets/CREDITS.md`; a tail made with a CC BY-SA space is CC BY-SA too.
  Read the page's category and size before calling a space a room: "Tyndall Bruce
  Monument" is a 40 m³ stone chamber, "Spring Lane Building" a 6000 m³ atrium.
- **Not allowed in this public repo:** the Sonniss GDC bundles. Their licence
  (v2.0, 27 Aug 2026, restriction (c)) forbids publishing the sounds, even
  re-designed, as sound files.

## The recipe (`tools/gun_recipes.py`)

One `Gun` in `GUNS`. The parts that decide how it sounds:

| Field | What it does |
| --- | --- |
| `sessions`, `weights` | Tracks that caught the same shots at once (muzzle, beside, behind). Lined up by envelope, polarity-checked, and kept only if every microphone heard them. The crack and the echo come from here. |
| `shot.bed` | Close-mic'd recordings layered into the body, each with a level and a tape speed (slower is a bigger gun). `echo` is the gun's own echo, brought up. |
| `shot.levels`, `holds`, `falls` | The envelope of each band (under 180 Hz, to 700, to 2500, above). Holds and falls set how full the gap between rounds is: lengthen the lows first. |
| `shot.crack_db`, `clip_db` | How far the crack stands out, and how hard the peak is shaved. |
| `shot.eq` | Third-octave gains from `match`. |
| `thump` | Hits, level, how high it reaches, how long. Over 125 to 160 Hz it turns to mud: lower `low_hz`. |
| `action` | Hits of the bolt going back, coming home, and locking open, and when. |
| `suppressed` | Its own recordings, bed and EQ. |
| `down_range` | Whose down-range recordings lead `mid` and `far`. |

`docs/audio.md` ("Gunshots") says what each file is and how the engine mixes them.

## Steps for a gun

1. **Pick its Call of Duty counterpart** by class and calibre. Get in-game clips
   with `yt-dlp` into a folder outside the repo (weapon showcases with a silent
   floor are best), and pick spray or single-shot segments with no reload, voice or
   music. Put them in `clips`.
2. **Find coherent sessions** and close recordings for the bed. Listen for size and
   dirt in a bed, not for the right gun.
3. **Match**: `uv run tools/build_gun_spaces.py match <gun> --refs DIR`, paste the
   printed EQ and thump level into the recipe, and repeat until it settles. Then
   `--suppressed`.
4. **Build**: `build --only <gun>`, `godot --editor --path godot --import`, run
   `godot/tests/gun_levels_test.gd`, and set the levels it prints in the view scene.
5. **Measure in the game**: `godot/tests/audio_bench.gd` with `--only gun_,mine_` for
   loudness at every distance, and `--only
   enemy_sprint_05m_under,enemy_sprint_10m_under,enemy_sprint_20m_under` for steps
   under fire. Average a few runs: one is only good to about 2 dB.
6. **Compare**: `tools/audio_preview.py compare OUT.mp3 <gun> old=DIR new=DIR` for
   each space and `--suppressed`. Never put reference audio in the comparison.
7. **Ship**: update `CREDITS.md` and `docs/audio.md`, and land it with the ship-pr
   skill.

## Tests that know the layers

- `godot/tests/gun_levels_test.gd`: every gun on the loudness ladder, near and far.
- `godot/tests/smoke_test.gd` `_gunshots`: the layers, their buses, voices and levels.
- `godot/tests/sound_engine_test.gd`: a remote M4's layers, and its suppressed crack.
- `rust/game/src/gunfire.rs`: a shot only gets quieter with distance.

## Status

Every gun but the RL-4 was rebuilt this way (2026-12-22). The RL-4 keeps its own
launcher recordings (`tools/build_launcher_audio.py`).

Known gaps: single-shot guns, the SMGs and the LSW-6 still fall 3 to 5 dB further
between rounds than their references, and every gun is 1 to 5 dB peakier. Closing
that further costs the footsteps.
