---
name: gun-sound-design
description: Make or remake a gun's firing sound (any weapon in godot/data/weapons). Build it from real recordings and real measured spaces with tools/build_gun_spaces.py (a close layer plus one tail per acoustic space), match its tone to the gun's Black Ops 3/2 counterpart by measurement, check it against the reference, and ship it.
---

# Gun sound design

Use this whenever a gunshot is made, changed, or judged.

## What the owner wants

- **Black Ops 3 / Black Ops 2** is the reference (2026-11-27): the tone, punch,
  density between rounds in full auto, and tail behaviour of their guns.
  Their audio is a measuring stick only: never commit, ship, attach, or
  publish it, and never resample it into our sounds.
- **A different sound per space**, Black Ops style: open ground (rings out),
  near walls (slapback), small room (tight, boomy), big hall (big and long),
  plus distance.
- **Real recordings only.** No AI audio, and no synthesized layers (kicks, sub
  thumps, noise, synthetic reverbs): they made shots sound fake. Processing
  real recordings is fine: EQ, compression, saturation, convolution with a
  real measured space.
- **No listening gate** (2026-11-30: "stop holding stuff for listening just go
  ahead and merge"). Judge by measurement against the reference, have a fresh
  reviewer challenge the numbers, then ship with the ship-pr skill. Earlier
  versions of this skill held every gun for approval by ear; that is gone.

## Sources and licences

- **Gunshots:** bart's Free Firearm Sound Library raw tracks (CC0), master
  sheet `/mnt/slamdrive/slammer/shooter-weapon-raw/meta/master.xlsx`, tracks
  beside it (pass `--cache /mnt/slamdrive/slammer/shooter-weapon-raw`). Pin
  every new track's SHA-256 in `build_weapon_audio.RAW_SHA256`.
- **Spaces:** OpenAIR impulse responses, fetched from
  `https://webfiles.york.ac.uk/OPENAIR/IRs/<space>/` (openairlib.net is
  IPv6-only from Josh's dev box) and pinned in `build_gun_spaces.IRS`. Each
  space has its own licence (CC BY 4.0, CC BY-SA 3.0, or public domain): read
  its OpenAIR page and credit it in `godot/assets/CREDITS.md`; a tail made with
  a CC BY-SA space is CC BY-SA too. Read the page's category and size before
  calling a space a room: "Tyndall Bruce Monument" is a 40 m³ stone chamber,
  "Spring Lane Building" a 6000 m³ atrium.
- **Not allowed in this public repo:** the Sonniss GDC bundles. Their licence
  (v2.0, 27 Aug 2026, restriction (c)) forbids publishing the sounds, even
  re-designed, as sound files. Freesound CC0 is fine.

## The pipeline (`tools/build_gun_spaces.py`)

Per gun, a `Recipe` in `RECIPES`:

| Field | What it does |
| --- | --- |
| `sessions`, `weights` | Tracks that caught the same shots at once (muzzle, beside, behind) and each one's level. Shots are lined up by envelope cross-correlation, polarity-checked, and kept only if every microphone heard them. |
| `close_end` | Where the close layer stops: before the recording range's first echo (21 ms on the rifle sessions). Compressing past it turns the range's echoes into a double tap in every space. |
| `dense`, `drive`, `shave_db` | Light parallel squash, tanh drive, soft clip under the peak: the punch. |
| `eq` | Third-octave gains from `match`. |
| `reference`, `reference_clips` | The Black Ops gun it matches, and clip segments (file, start, end) under `--refs`. |
| `levels` | Each tail part's level against the close layer (see `Levels`). |
| `lufs` | The gun's open-ground preview loudness, so the guns sit level with each other. |

Each take is written as `snap_N.wav` (the close layer) and
`tail_{open,walls,small,hall}_N.ogg`: the close layer through each space (open
also carries the recording's own terrain echo of the same shot). The view
scene sets `tail_db` equal to `snap_db`, since the files carry the balance. The
engine mixes the tails with `acoustics::listener_space` (your gun) and
`acoustics::shot_space` (others'), 8 voices each; see `docs/audio.md`.

## Steps for a gun

1. **Pick its Black Ops counterpart** by class and calibre (the M4 is the BO3
   KN-44/ICR-1). Get in-game clips with `yt-dlp` into
   `~/.cache/shooter-realism/evidence/gun-sounds-v2/ref/` (weapon showcases
   with a silent floor are best), plot their envelopes, and pick spray or
   single-shot segments with no reload, voice or music.
2. **Find coherent sessions**: check the tracks really caught the same shots
   (onset times line up within 20 ms); many "sessions" in the library do not.
3. **Match**: `uv run tools/build_gun_spaces.py match <gun> --cache ...` and
   paste the printed EQ into the recipe.
4. **Measure against the reference**: band shares over a spray, crest factor,
   level between rounds (median in each gap, at the reference's fire rate),
   and the tail after the last shot (20 ms RMS against the burst's mean power,
   at 0.1/0.2/0.5/1/1.5 s, from a burst end whose next shot is >2 s away).
   M4 against the KN-44: bands within 2 dB, tail −13/−17/−29/−35/−44 dB
   against −12/−17/−23/−30/−34.
5. **Review**: give a fresh subagent only the bar, the clips, the reference
   numbers and the space descriptions, and check every claim it makes against
   the audio before acting.
6. **Build and ship**: `build --only <gun>`, check the files equal the
   prototype you measured, `godot --headless --editor --path godot --import`,
   render `tools/audio_preview.py compare OUT.mp3 <gun> --space <space> DIR`
   for each space and keep the clips with the PR, update `CREDITS.md` and
   `docs/audio.md`, and land it with the ship-pr skill.

## Tests that know the layers

- `godot/tests/smoke_test.gd` `_gunshots`: a four-space gun has all four
  tails with at least 8 voices and no body; a whole-shot gun has no body and
  at least 12 snap voices; a layered gun needs body and tail. Every gun that
  loads itself needs a `mech` layer (`tools/sound_design/mech.scd`).
- `godot/tests/sound_engine_test.gd` fires a remote M4 and checks `ShotSnap`
  and `ShotTail_open`.

## Status

Every gun but the RL-4 is a four-space gun (2026-11-30); the table of guns,
recordings and references is in `docs/audio.md` ("Gunshots"), and each
recipe notes its match. The RL-4 keeps its own launcher recordings
(`tools/build_launcher_audio.py`, outdoor and indoor tails).

Known gaps against the Black Ops footage: every gun is 2-6 dB peakier (crest)
and 5-14 dB lower between rounds than its reference clip (the clips carry map
ambience and their own fire cadence, so read these as upper bounds); the open
tail falls faster than Black Ops 3's after 0.5 s; no gun has a separate
mechanical layer.
