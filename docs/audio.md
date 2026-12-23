# Sound

How the game's sound is built and mixed, and where each part lives. The
reference is a modern Call of Duty: every gun has its own voice, the space
around a shot answers it, footsteps tell you where people are, and handling is
heard beat by beat. In a 4v4 ranked match sound is information first: an
enemy's footsteps matter most, then their hands and their gun, and nothing may
cover them (ambience, your own breath, your own echo). Sources and licences for every file are in
[`godot/assets/CREDITS.md`](../godot/assets/CREDITS.md).

## Buses

The layout is `godot/default_bus_layout.tres`.

| Bus | Sends to | What plays on it |
| --- | --- | --- |
| Master | | `MixCompressor` (off unless the audio mix turns it on), then a hard limiter at -0.5 dBFS. |
| Weapons | Master | Gunshots, yours and everyone else's near layers, slapback, the sentry's gun. A compressor glues them ([below](#the-gun-bus)). No engine reverb: tails are baked. |
| WeaponBody | Weapons | What your own shots have left after the crack, so it can make room for an enemy's steps. |
| WeaponMech | Weapons | Your own gun's action, for the same reason. |
| WeaponTails | Weapons | The tails of your own shots and their slapback. They make room for an enemy's steps, and `TailsUnderFire`, a compressor keyed from Weapons, tucks them under a burst. |
| WeaponsDistant | Weapons | Other players' `mid` and `far` layers. Ducked by close gunfire and enemy steps. |
| Effects | Master | Impacts, near misses, explosions, grenades. Gets the room reverb indoors. |
| Casings | Effects | Fired cases hitting the floor. Ducked by enemy steps. |
| WeaponFoley | Effects | Weapon handling (`weapon_foley.rs`), so a reload follows the Effects slider and never ducks anything. |
| Footsteps | Master | Enemies' steps, ladder rungs, landings, slides, mantles. Nothing ducks it. Gets the room reverb indoors. |
| FootstepsOwn | Footsteps | The same sounds from you, and your kit. Ducked by gunfire and enemy steps. |
| FootstepsTeam | FootstepsOwn | The same from teammates, with the weight taken out (a 250 Hz high-pass and 6 dB off above 2.5 kHz), so with friendly fire on a teammate is light scuffs where an enemy is boots. |
| Ambience | Master | Beds, prop hums, one-shots. `GunfireDuck`, a compressor keyed from Weapons (threshold -30 dB, ratio 6, 600 ms release), pulls it down under gunfire. |
| UI | Master | Menus, hit markers, medals, match stings, mode calls. |
| Player | Master | Your own heartbeat, being hit, death. |
| Breath | Player | Your own breath. Ducked by enemy steps. |
| Voice | Master | Battle chatter, the squad radio, command, and a jump's grunt ([Voice and battle chatter](#voice-and-battle-chatter)). |

Buses made at runtime:

- `AudioEnvironment` (`acoustics.rs`) adds filtered copies on demand:
  `"<bus> (occluded)"` (a low-pass), `"<bus> (behind)"` (a high shelf),
  `"<bus> (above)"` and `"<bus> (below)"` (two shelves), and
  `"<bus> (occluded above)"` and `"<bus> (occluded below)"` (all three). Godot's
  shelf `gain` is the square root of the change it makes; `shelf_gain` turns dB
  into it.
- `Soundscape` (`ambience.rs`) adds `"Ambience (outdoor)"`, the outdoor bed's
  own bus, so it can be muffled indoors.

Both add the bus with the mixer held (`audio::with_mixer_held`): Godot 4.7
changes its list of buses without its own lock.

The volume sliders (Master, Weapons, Effects, Footsteps, Voice, Ambience, Interface)
and the Audio mix choice (Headphones, Speakers, Competitive, Night) are in
`godot/scripts/settings.gd`. A mix sets the panning width of every positional
sound, dB offsets on top of the sliders, and whether `MixCompressor` runs
(Competitive and Night). Headphones pans at 1.5 times Godot's strength (a sound
hard to one side is 12 dB louder there; it was 6 dB at 1), Competitive at 1.7
(16 dB), Speakers and Night at 0.8. See [settings.md](settings.md).

### Loudness priority

Two things turn what matters less down for a moment (`acoustics::DUCKS`), with an
amplifier of the environment's own (`PriorityDuck`) so the sliders stay as set:

| Bus | Close gunfire | An enemy's step |
| --- | --- | --- |
| FootstepsOwn (and FootstepsTeam through it) | 4 dB | 5 dB |
| WeaponsDistant | 6 dB | 4 dB |
| WeaponTails | | 4 dB, and 18 dB more above 900 Hz |
| WeaponBody | | 15 dB above 900 Hz |
| WeaponMech | | 8 dB, and 10 dB more above 900 Hz |
| Casings | | 9 dB, and 9 dB more above 900 Hz |
| Breath | | 8 dB, and 8 dB more above 900 Hz |
| Ambience | (its own compressor) | 8 dB |

- **Close gunfire** (`request_duck`): your own shot at full strength, anyone
  else's falling off to nothing at 15 m (`DUCK_RANGE`). It lets go over 0.35 s.
- **An enemy's step** (`request_step_focus`): full strength in the nearer half of
  the step's range, easing off to its edge. It lets go over 0.6 s, long enough to
  hold from one step to the next.

Enemies' steps are never ducked. Handling sounds never duck anything.

**Steps under your own fire.** Your gun's crack lasts about 30 ms and the next
round is 60 to 100 ms away, so the ear picks a step out in the gap between them.
A Call of Duty gun fills that gap with its own body, and so do these; so while an
enemy's step sounds, the body, the action, the echo and the cases give up the
band a step is told by (1 to 8 kHz) and keep everything under it. The crack is
never turned down. The body's own highs also die in about 30 ms, long before its
lows. An enemy sprinting while you hold the trigger, in that band:

| Distance | Against the whole mix | In the gaps between rounds |
| --- | --- | --- |
| 5 m | -11 dB (was -8) | +4 dB (was +3) |
| 10 m | -13 dB (was -13) | +1 dB (was +2) |
| 20 m | -20 dB (was -21) | -7 dB (was -8) |

(`audio_bench.py bench` with the M4, the mean of three to four runs; "was" is the
same bench on the guns before these.) So the fuller gun costs a step nothing in the
gaps, where it is heard. Under your own fire you hear who is in the fight with you and
not who is a room further off: from 20 m, stop shooting to listen. The reference is Black Ops 6, whose mix gives every sound a
[live priority](https://www.callofduty.com/blog/2024/10/call-of-duty-black-ops-6-dynamic-soundscape-audio-intel)
and lifts an enemy closing on you over the clutter. The steps' own level and range
stay as they are: Modern Warfare 4's beta turned both down for being too much.
Activision publishes no figures, so the sizes here are ours.

Those figures are from before the steps and the guns were remade. The steps of
today, against the set before them under the same guns, stand further over the gaps
between rounds: +9, +6, and -2 dB at 5, 10, and 20 m, where the old set
managed +3, +1, and -8 (one recording each; a run varies by a couple of dB).

**Steps while hurt.** Below 40% health the heart beats and below 35% you gasp for
air, just when you listen hardest. The breath sits in a step's band, so it gives
way (the Breath row above). In 1 to 8 kHz it measures -48 dBFS (it was -36)
against -33, -35, and -43 for an enemy sprinting 5, 10, and 20 m away.

**The mix as a whole.** `audio_bench.py match` checks a recorded 4v4 Hardpoint
(`godot/tests/record_match_audio.gd`, hard bots) and its busiest 10 seconds. Three
matches with the guns before these, then three with them (no two matches are alike,
so read the spread):

| | Before | Now |
| --- | --- | --- |
| Effects against Weapons, whole match | -3.9, -0.2, -1.3 LU | -1.1, -5.3, -4.5 LU |
| Busiest 10 s | -22.0, -23.4, -23.5 LUFS | -23.3, -21.3, -21.6 LUFS |
| Peak going into the limiter there | +0.1, -1.2, -3.9 dBFS | -2.6, -2.8, -1.3 dBFS |
| Limiter takes off over 1 dB | 1, 8, 1% of the time | 0, 3, 0% |
| Steps over everything else, voices included, in the gaps | -8, -3, -2 dB | -6, -5, +1 dB |

So the guns lead the mix more, at a lower peak, and a step is as clear in it as it
was. The gunfire itself does cover steps more than it did (they stood about 35 dB
over it in the gaps, and stand about 24 dB over it now); voices and effects cover them
first.

Each sound a player must not miss stands this far over those seconds in its
clearest third of an octave, at the median and at the worst tenth of moments
(the lowest of the three matches):

| Sound | Median | Worst tenth |
| --- | --- | --- |
| Hit, headshot, kill | +22, +26, +24 dB | +9, +16, +15 dB |
| Low ammo (the last rounds' ring) | +28 dB | +16 dB |
| Next hill | +28 dB | +19 dB |
| Bomb planted | +23 dB | +11 dB |
| Bomb beep at 5 m, 15 m | +44, +34 dB | +32, +23 dB |
| Grenade bounce at 4 m, 8 m | +28, +22 dB | +18, +12 dB |

The markers, stings, and bounces have been remade since, louder and with more of
their pitch in the middle ([hits and kills](#hits-and-kills),
[stings](#stings-and-calls)).

Being shot never dulls your hearing: there is no low-pass on the world at low
health and no ringing after a hit, so footsteps and gunfire stay as clear as at
full health. Only a blast rings the ears: a flashbang by how hard it caught
you, and a frag or the Search and Destroy charge within 9 m of the eye
(`BLAST_RING_RANGE`, twice as far for the charge). The ring is a beating
3.15 kHz tone generated in `godot/scripts/equipment/ear_ring.gd`, 0.6 to 2 s
long by strength.

### Voices

Every sound plays from a fixed set of players; nothing is made per shot.

| Source | Voices |
| --- | --- |
| Your gun (`WeaponView`): crack, body, suppressed crack, one tail per space, action, last round, hollow | crack, suppressed crack and body 8 (`audio::CLOSE_VOICES`), each tail 8 (`audio::TAIL_VOICES`), the rest 3 |
| Your RL-4: snap, tail, indoor tail | snap 4, each tail 1 |
| Your weapon's handling (`WeaponFoley`) | 4, round-robin |
| Each other player's gunfire (`Gunfire`): snap, body, tail, space tails, mid, far | snap 14, body 4, tail 1, each space tail 8, mid 8, far 8 |
| Each other player's movement (`footsteps::Foley`): steps, body, gear | 2, 3, 3 |
| Impacts and ricochets, everyone's (`ShotTracer`) | 10, taken in turn |
| Near misses | 2 |
| Slapback | 2 players of 6 voices |
| Fired cases' clinks (`CombatEffects`) | 4 |
| Grenade bounces, everyone's (`GrenadeShow`) | 4, taken in turn |
| Your steps, landings, and slides (`FpsPlayer`) | 2 and 2 |
| Your body (`PlayerSounds`): breath, heart, hurt, body, gear | 2, 2, 2, 3, 2 |

Giving a Godot audio player another stream stops everything it is playing, so
its own polyphony only helps a sound that repeats. Where the sounds differ
(steps on changing ground, a reload's beats) each voice is a player of its own,
taken in turn (`audio::Voices`, `audio::Voices3D`).

Godot 4.7 frees a playing sound's old bus and volumes one frame after replacing
them, even if the mixing thread is still reading them, and then the game crashes
in `AudioServer::_mix_step`
([godot#124217](https://github.com/godotengine/godot/issues/124217)). Every
moving sound replaces them every tick. `MixerFence`
(`godot/scripts/mixer_fence.gd`, run by `audio::fence_mixer`) makes a frame wait
when a mix has been running since the frame before, and only then. On macOS
Godot plays one silent buffer if a mix starts at the instant something else
holds the audio lock; the fence holds it for about a microsecond a frame.

On quitting, `audio::stop_mixer` waits for three mixes (about 40 ms, at most
250) after the scene is gone. The mixer frees a stopped sound only once it has
faded it out, and the engine shuts down without waiting, so every sound playing
at that moment used to stay in memory with its recording.

Sounds that wait to arrive wait in bounded queues: other players' gunfire at
the speed of sound (8 per player), bullet sounds at the bullet's speed (16),
and slapback (4).

## Gunshots

A gun here is built the way a modern Call of Duty builds one: a stack of
recordings, each doing one job, glued into one hit by compression. What to listen
for, and what makes it:

- **The crack** hits first and hardest.
- **The thump** lands in the chest with it, the low end of something far bigger
  than the gun.
- **The body** holds for a moment after the crack and then falls, so automatic
  fire is a wall and not a row of clicks.
- **The action** is audible between rounds.
- **The tail** says where you are, sits under a burst, and rolls out when you let
  go of the trigger.

The targets are measured from Modern Warfare (2019) and Black Ops 6, with Black
Ops 2 and 3 where those have the closer gun. In a spray, their guns fall 9 to 11 dB
between rounds and peak 10 to 13 dB over their average; ours used to fall 13 to
27 dB and peak 15 to 22 dB over. That was the "row of clicks".

Each gun's shot is a folder under `godot/assets/audio/weapons/<key>/`, built by
`tools/build_gun_spaces.py` from the recipe in `tools/gun_recipes.py`. Every layer
is a real recording, or one through a real measured space; nothing is synthesized,
and no game audio is used. The RL-4 has its own launcher recordings
([below](#the-rl-4-toolsbuild_launcher_audiopy)).

| Weapon | Its own recording | Under it, close | Reference | Should sound |
| --- | --- | --- | --- | --- |
| M4 | AR-15 | a rifle fired indoors | Modern Warfare M4A1, Black Ops 6 XM4 | tight, snappy, even |
| AK-47 | AK-47 | AK-47s in an indoor range | Modern Warfare AK-47, Black Ops 6 AK-74 | heavier and slower, a bark with a wooden knock |
| KR-12 | Arisaka | a Kalashnikov indoors, a Blaser R8 | Modern Warfare SCAR 17, Black Ops 2 Type 25 | deep, thick, a big round |
| BR-3 | Norinco SKS | the M4's rifle, sped up; a machine gun | Black Ops 3 XR-2, Modern Warfare FR 5.56 | three shots as one rip |
| PDW-9 | Carl Gustav M45 | a close pistol shot, a suppressed 9 mm | Modern Warfare MP7, Black Ops 6 Kompakt 92 | dry, quick, controlled |
| CQ-10 | PPSh | a fast machine gun, a suppressed 9 mm | Modern Warfare ISO | a buzz saw |
| BP-9 | Walther PPQ | a suppressed 9 mm, a close pistol shot | Black Ops 3 L-CAR 9 | sharp and light, a snap burst |
| M1911 | 1911 | a pistol fired indoors | Modern Warfare 1911, Black Ops 6 GS45 | a fat .45 thud |
| DM-7 | Marlin 336 | a Blaser R8, a shotgun | Modern Warfare's marksman rifles | one hard, long crack |
| LSW-6 | Mosin-Nagant | an M60, AK-47s indoors | Modern Warfare M91 | the biggest wall there is |
| M40 | Tikka T3 | a Blaser R8, a shotgun, a cannon | Modern Warfare HDR and AX-50 | the loudest thing on the map |
| M870 | Benelli Nova, Charles Daly | shotgun blasts, a cannon | Modern Warfare Model 680 | a slab |
| SG-12 | Winchester Model 12 | the same, faster | Modern Warfare Origin-12 | the slab, over and over |

A newer gun's view still names a close gun in `sound_from`: it borrows that gun's
last-rounds ring and foley where it has none of its own (`audio::shot_source`).
Guns are made with the
[gun-sound-design](../.agents/skills/gun-sound-design/SKILL.md) skill.

### The layers (`tools/build_gun_spaces.py`)

| File | Takes | What it is |
| --- | --- | --- |
| `snap_N.wav` | 8 | The crack: the first 14 to 34 ms. The muzzle of the gun's own recording (every microphone that caught the shot at once, lined up to the sample) over the bed below. |
| `body_N.wav` | 8 | The rest of the shot, 0.3 to 0.6 s, and the thump. It crosses in under the crack at equal power, because the game picks the two takes apart. |
| `tail_open_N.ogg` | 8 | Open ground: the shot's own recorded echo, the shot through a forest (OpenAIR Wheldrake Wood), and the rumble of a distant explosion. |
| `tail_walls_N.ogg` | 8 | Near walls: that and the shot through a limestone gorge (OpenAIR Creswell Crags). |
| `tail_small_N.ogg` | 8 | Small room: the shot through a 35 m³ live room (OpenAIR Genesis 6) and a stone vault (Falkland Palace bottle dungeon, its ring shortened to about 0.8 s). |
| `tail_hall_N.ogg` | 8 | Big hall: the shot through a 3500 m³ concrete hall (OpenAIR R1 reactor hall), its ring shortened from about 5 s to 3.5 s. |
| `mech_N.wav` | 6 | The action: the bolt or slide going back and coming home at that gun's speed. |
| `last_N.wav` | 3 | The action on the last round: it slams back and stays there. |
| `sup_N.wav` | 5 | The crack through a suppressor. |
| `mid_N.ogg`, `far_N.ogg` | 4 each | The shot from down the range, for other players' fire. |
| `hollow_N.wav` | 3 | The last-rounds ring ([below](#the-action-the-last-rounds-and-the-first)). |

How a shot is made:

1. **The bed.** The gun's own recordings were made at arm's length in a field and
   are over in 20 ms. Close-mic'd shots from other recordings, and the gun's own
   echo brought up, are layered under them. Each is split into four bands (at 180,
   700 and 2500 Hz), its own envelope is divided out, and each band gets one hold
   and one fall: long in the lows, short in the highs. So rounds run together
   underneath and stay apart above, where a footstep is heard.
2. **Saturation** in each band, then over the whole.
3. **The crack** on top, then the EQ, then a soft clip under the peak.
4. **The thump**: a tank gun, an explosion, and a heavy suppressed rifle in turn,
   sped up to the gun's size and low-passed at 115 to 170 Hz.

`build_gun_spaces.py match <gun> --refs DIR` fires the gun at its reference's
cadence through the game's own compressor and limiter (`tools/audio_preview.py`
does their arithmetic exactly), compares third octaves with the footage, and
prints the EQ and the thump's level for the recipe. The footage is only measured.

Each tail is centered: a recording made beside a tree line has its echo on one
side, which would pull every shot that way whichever way you face. The tails are
stronger than a file at full scale allows, so they are written 8 dB down and the
view scene gives it back (`tail_db` = `snap_db` + 8). Each tail has 8 voices: a burst builds up its space.

Which tails play, and how loud, is a mix of the four spaces (`acoustics::SpaceMix`):

- **Your gun** uses `acoustics::listener_space`: indoors by the reverb zone
  around you (a zone's `space` is `SmallRoom` or `Hall`; `Auto` makes it a hall
  from 1500 m³ or a 22 m side), outdoors by the slapback rays: each of the
  eight directions with a wall between 3 and 15 m makes it a third more "near
  walls". Indoors and outdoors blend over about a quarter second, walls over
  about a third of a second.
- **Someone else's gun** uses `acoustics::shot_space`: the shooter's room if
  they are in an indoor zone, else your own open/walls split.

Map tags: every Breakwater room and the Testing Area's tunnel are small rooms.

### The gun bus

The Weapons compressor (threshold -14 dB, ratio 1.5, 5 ms attack, 90 ms release,
+2 dB) lets the crack through and leans on what follows, so rounds and layers stick
together. It is gentle because Godot's compressor is not: it takes off about
twice what its ratio says, and the ratio of 4 that stood here before pushed
everything after the first 2 ms of a shot down by up to 15 dB, body and all.

`TailsUnderFire` on WeaponTails is keyed from Weapons (threshold -24 dB, ratio 1.7,
3 ms, 200 ms). While you fire, the echo tucks under the shots; let go and it comes
up and rolls out.

### How loud each gun is

Every gun has a place on one ladder, in dB over the M4, and keeps it at every
distance. A sniper rifle is the loudest thing on the map.

| dB over the M4 | Guns |
| --- | --- |
| +8 | M40 |
| +6 | M870 |
| +5.5 | SG-12 |
| +5 | RL-4, DM-7 |
| +3 | M1911 |
| +2 | LSW-6, BP-9 |
| +1.5 | BR-3 |
| +1 | AK-47, KR-12 |
| 0 | M4 |
| -1 | PDW-9, CQ-10 |

The order is Black Ops 3's, measured from one recording of all its guns fired in
turn (loudest 100 ms of a shot, class medians, against its assault rifles):
snipers +7 dB, shotguns +7, single-shot rifles +6, semi-automatic pistols +4.6,
light machine guns +2, submachine guns level. The pistols sit lower here, so a
sidearm never beats a rifle by much.

A view scene sets it with `snap_db`, `body_db` and `tail_db` (up close), and `mid_db` and
`far_db`, which put the gun's recordings from down the range level with its close
ones. `godot/tests/gun_levels_test.gd` measures every gun's files at those levels
and fails if one is more than 0.8 dB off the ladder, or if anything comes within
1 dB of the M40; it prints what to change.

Another player's shot then never gets louder with distance (LUFS over its loudest
400 ms, through the game's mixer: `audio_bench.py guns`):

| | 5 m | 20 m | 50 m | 75 m | 100 m | 150 m |
| --- | --- | --- | --- | --- | --- | --- |
| M40 | -20.7 | -23.5 | -25.7 | -30.0 | -32.2 | -32.7 |
| AK-47 | -27.7 | -30.7 | -31.8 | -38.1 | -39.6 | -39.7 |
| M4 | -28.8 | -31.1 | -32.3 | -37.5 | -40.2 | -39.5 |
| M40 before | -27.6 | -27.7 | -31.6 | -34.6 | -36.4 | -38.4 |
| AK-47 before | -33.1 | -32.4 | -36.8 | -40.7 | -43.7 | -45.2 |
| M4 before | -33.5 | -34.1 | -36.7 | -40.9 | -42.8 | -44.6 |

Every range is 2 to 7 dB louder than before, so a fight across the map is heard. The
M4 is the mean of five runs, the others one, which is good to about 1 dB.

### The action, the last rounds, and the first

**The action** (`mech`, in your hands only) is the bolt or slide of a real gun
worked by hand: back 12 to 28 ms after the shot, home at 31 to 82 ms, each gun at
its own speed, with the weight of a heavy door under the one that comes home. It
plays 10 dB under the crack (`mech_db`), loud enough to hear the gun run in the
gaps, and gives way to an enemy's step. The M40 and M870 are worked by hand and
the RL-4 has none.

**The last round** plays `last` in its place, 4 dB louder (`LAST_ROUND_DB`): the bolt
goes back and does not come home, so you hear the gun is empty before you pull the
trigger again.

**The last rounds** ring (`hollow`): a real empty gun's bolt or slide running (an M16,
an Uzi, a Browning Hi-Power, a Ruger 10/22, at each gun's own speed), over the faint
real ring of an empty steel clip (`tools/sound_design/low_mag.scd`). It plays over
the last 2 to 5 rounds (a fifth of the magazine), rising from -9 dB to full and up to
6% in pitch, and stands at least 3 dB over the gun's own spray in its clearest band.

**The first round** after 0.3 s of quiet has 2 dB more body (`first_shot_db`), and the
rest of the burst sits under it. Other players' guns do the same.

Each layer picks from numbered takes and never plays the same take twice running
(`audio::variations`). Your gun, and each player's steps and handling, remember
their own last take; other players' shots share one memory for each gun.

### Suppressed

A suppressor swaps the crack for a recording of its own (`sup`: suppressed .300
Blackout and 9 mm, over heavier suppressed shots), and takes 17 dB off the body and the
echo, 3 off the action and 10 more off the slapback (`gunfire::SUPPRESSED_DB`). What is
left is a short, dirty thwip with the bolt clacking behind it, about 6 LU under the
open gun in your own hands. It used to be the open shot turned down 14 dB.

To everyone else it is 10 dB quieter again (`SUPPRESSED_REMOTE_DB`), falls off from
half as far, never plays the distant recordings, and is gone by 45 m
(`SUPPRESSED_RANGE`): Call of Duty lets you enjoy your own gun and hides it from the
other team.

### Space around a shot

Outdoors, your shot answers off the two nearest walls between 3 and 45 m (on top
of its near-walls tail): the
`AudioEnvironment` tracks the walls around the listener with one ray a frame
over eight directions and plays the gun's `mid` recording at each wall, delayed
by the round trip at 343 m/s, 5 dB under the level that puts it even with the
close shot and 6 dB quieter per doubling past 5 m.

Other players' shots (`gunfire.rs`) play at their muzzle once the sound gets
there (distance / 343 m/s), 2 dB under your own (`REMOTE_DB`), and Godot's panning
takes 3 dB more off a sound straight ahead; teammates' play 4 dB lower again. The near
layers (crack, body, and the tails of the space the shooter is in) fade out
between 30 and 70 m; snap and body fall 12 dB per doubling past 12 m, the tail
6 dB per doubling past 26 m. The `mid` recording fades in from 20 to 45 m and
out from 140 to 220 m, and the `far` one in from 100 to 170 m, each falling 6 dB
per doubling past its own reference (40 and 120 m), on WeaponsDistant
(`gunfire::layer_weights`). Both are the gun's own shot as the air and the ground
leave it, led by the crack of a real recording made that far down the range, in
the middle of the image so the shooter's direction stays sharp. The near layers lose highs to the air by distance
alone (0.12 dB a metre above 5 kHz, at most 12 dB: `gunfire::air_filter`).
Godot's own distance filter is not used on them, or on steps: it counts a
player's volume as distance, and took the crack off a rifle 5 m away.

The Testing Area's training sentry fires a light machine gun's rounds
(`sentry/fire_N.ogg`; see [Equipment and the training sentry](#equipment-and-the-training-sentry)).

### The RL-4 (`tools/build_launcher_audio.py`)

The launcher is Black Ops 2's RPG, and it sounds like one: three real RPG
firings (klangfabrik's, recorded outside at medium range), each with a
rocket motor's ignition from US Government footage laid under it. It is
layered like the other guns, so a launch sounds like where it is fired:

| Layer | What it is |
| --- | --- |
| `snap` | The dry launch: the firing's first 0.14 s (the blast as the rocket leaves the tube, the motor lighting), fading out by 0.26 s. |
| `tail` | Outdoors: the rest of the same firing, its roar rolling away, fading in as the snap fades out. Snap and tail together are the whole recording again; the view scene plays both at the same level (`tail_db = 7.5`, as `snap_db`). |
| `tail_indoor` | Indoors: the snap through a real small room ([Indoor rooms](#indoor-rooms-a-real-impulse-response)), 3 dB over the snap's own energy above 150 Hz, in place of the outdoor roar. |

Outdoors a launch is the old whole shot to the sample when the snap and
tail come from the same firing; the game picks each layer's take on its
own, and a snap from one firing over another's tail is within 0.25 LU of
the old shot (0.8 dB at its loudest moment; the three firings' lows differ
by up to 4 dB, as before). Indoors
the blast is the same, about 2 dB louder at its peak (the room piling onto
it), heavier below 500 Hz, and it dies in the room by about 0.7 s instead
of roaring on for 1.5 s. Your own launch cross-fades the two tails by
`acoustics::listener_indoors()`; another player's picks the room when they
fire inside an indoor reverb zone (`gunfire.rs`). Its `mid` and `far` takes
are the same firings band-limited as heard down range, so other players'
launches far off are a launcher, not the M870 that lent its shot before.
The view scene still names the M870 in `sound_from` for the handling and
the last-round ring. Every rocket in flight carries a motor loop
(`equipment/rocket_flight`, the rocket's roar with its fade evened out) on
`scenes/equipment/rocket.tscn`'s `Motor`, 6 m unit size. Nothing is
synthesized; the shared processing is `tools/recorded_audio.py`.

## Weapon handling (foley)

`WeaponView` (`viewmodel.rs`) emits `foley_event(name)` at each handling beat.
The beats come from the keyed clips in `weapon_clips.rs`, built from each
weapon's reload timings. The names are the contract between the animation and
the sound (`weapon_foley::EVENTS`):

`mag_out`, `mag_in`, `bolt_release`, `charge`, `shell_in`, `pump_back`,
`pump_forward`, `bolt_up`, `bolt_back`, `bolt_forward`, `bolt_down`, `draw`,
`holster`, `ads_in`, `ads_out`, `inspect`, `dry`, `pickup`, `sprint_in`,
`sprint_out`, `pin`, `spoon`; and an inspect's contacts, `check_mag_in`,
`check_bolt_release`, `check_pump_back`, `check_pump_forward`, `check_bolt_up`,
`check_bolt_down`, `check_tube`.

Every first-person view has a `WeaponFoley` child connected to that signal. The
animation decides *when*; the sound module decides *what*. To move a beat, move
its emit point; no sound code changes. The same event twice within 0.2 s plays
once. A gun without a bolt release plays its charge instead, and the other way
round. Handling sits 9 dB under the gun's level (`BASE_DB`).

Each recorded take is cut so its loudest hit (the magazine seating, the bolt
slamming home) sits `weapon_foley::lead(name)` seconds into the file. Emit an
event that long before the contact it animates (`weapon_foley::emit_fraction`
does the arithmetic for a fraction-keyed timeline) and the hit lands on the
frame. Events with no contact (`draw`, `holster`, `ads_in`, `ads_out`,
`inspect`, `dry`, `pickup`) have no lead.

Call of Duty's reloads are close, dense, and built in parts, and so are these
(`tools/sfx/handling.py`): a rattle or a scrape leads into each contact, the
contact is 20 to 40 ms of metal and polymer with a knock under it, and something
small settles after. The gun's own recording is the voice of every beat: the
tool reads only the tracks it needs out of the Free Firearm Library's 3.3 GB
archive with HTTP range requests, checks each against a pinned SHA-256, and
writes `assets/audio/weapons/<key>/foley/<event>_N.ogg`. Where the library has no
such gun, the nearest action stands in, pitched and coloured so no two weapons
share a voice (`FOLEY` in `tools/build_weapon_audio.py`). They used to be that one
recording, bare: the M4's magazine going in had 1% of its energy under 500 Hz and
now has 16%, and its loudest 20 ms are 3 dB louder at the same peak.

The breath held to steady a scope, and let go after, is people breathing
(`tools/sound_design/breath.scd`). It carries no more of the 1 to 8 kHz step
band than the synthesized breath it replaced, because it plays while you hold
still and listen.

Each kind of gun is drawn and holstered its own way (`weapon_foley::kind_set`,
`tools/sfx/handling.py`): cloth moves first, then the hands close on a rifle's
sling and handguard, an SMG's lighter rattle, an LMG's belt and pack, a pistol out
of its holster, or a launcher's tube on the shoulder. Turning a gun over and
reaching for a magazine are recordings too (`tools/sound_design/handling.scd`). An
inspect also plays the gun's own parts where the animation works
them (`weapon_clips::inspect_beats`): the magazine checked and seated, the bolt
let go, the pump or bolt cracked, 8 dB quieter than in a reload.

Aiming in and out is recorded (`tools/sound_design/aim.scd`): a jacket sleeve
moving and a rifle settling into the hands, six takes each way. Up, the hands
close on the gun about 0.1 s in, as it meets the shoulder; down, the grip eases
first and the cloth is darker. They sit about 4 dB lower than the synthesized
ones did, because a ranked player aims every few seconds and has to hear steps
through it. Nobody had listened to them when they merged.

The knife (`tools/sfx/body.py`): the swing is air torn by something thin and fast
over an arm's heavier whoosh; the strike is a blow to a body with a blade going
in and a wet end.

Other players' hands are heard too, from the same recordings at their position,
on the WeaponFoley bus, out to 16 m (`RELOAD_RANGE`), no louder than the same player's
steps (`HANDLING_DB`):

- **Reloads:** magazine out at 20%, in at 69%, and the bolt release at 82% after
  an empty one; a pump gun's pump and shell at 0 and 50%
  (`weapon_foley::remote_reload_cues`).
- **The bolt or pump** worked after a shot, on the beats of the first-person clip
  (`weapon_clips::cycle_beats`).
- **A weapon switch:** the draw.

A gun with no recordings of its own borrows them from its `sound_from` gun, as it
does in first person (`weapon_foley::remote_sound`).

## Footsteps and movement

`footsteps.rs` holds the rules for everyone, the local player and others alike.
A gait sets the stride, the level, and how far another player hears it:

| Gait | When | Stride | Level | Heard to |
| --- | --- | --- | --- | --- |
| Crouch | crouched or prone, moving | 1.25 m | -20 dB | 8 m |
| Quiet | standing, under 72% of walking speed (aiming down sights) | 1.6 m | -16 dB | 14 m |
| Walk | standing | 1.9 m | -11 dB | 24 m |
| Sprint | sprinting | 2.3 m | -6 dB | 36 m |

The levels are for anyone; an enemy's steps play 2 dB over them (`ENEMY_DB`).
No steps below 0.6 m/s or in a slide. Other players' steps ignore Godot's
distance attenuation: each step's level comes from `falloff_db` over its gait's
range, nearly full close by and silent at the edge, so every gait has a range a
player can learn. Teammates are 6 dB down, carry 60% as far, have no kit rattle,
and play through their own bus's filters; your own steps are 14 dB down
(`OWN_STEP_DB`) and your landings, slides, and climbs 8 dB (`OWN_BODY_DB`), so
enemy steps stand out. Measured in game, sprinting on concrete: an enemy 5 m away
-27 dB, you -38 dB, a teammate 5 m away about -43 dB (loudest 100 ms). Dead Silence and Awareness scale level and range
(`perk::heard`; see [create-a-class.md](create-a-class.md)).

| Movement sound | Heard to |
| --- | --- |
| Landing after 0.25 s in the air (louder the faster the fall) | 32 m |
| Slide scrape (-3 dB) | 28 m |
| Mantle | 20 m |
| Jump push-off | a walk's range |
| Ladder rung, every 0.3 m climbed, 2 dB over a walking step | a walk's range |

Each step plays the set for the surface under the feet (`surfaces.rs`):
concrete, wood, metal, dirt, grass, gravel, tile, and carpet, glass borrowing
tile. `water` is a hard floor under a puddle: the concrete step with a splash
over it, as loud in the step band as a dry one (-22.7 against -23.1 dB), so a
puddle changes a step's character and not how far it carries. A round into it
hits the concrete below. A collider's `surface` metadata says what it is; untagged geometry is
judged from the hit triangle's material name (`gravel_0`, `planks_1`,
`tread_plate_0`), so maps and props sound right without hand tagging. A sprinting soldier's kit
rattles under every stride.

### What a step is made of

Modern Call of Duty is the reference: its boots land in three parts within 90 ms,
the heel's weight, the surface breaking under the sole, and the toe after it. So do
these (`tools/sfx/steps.py`), eight takes for each surface, all real boots.
`tools/step_finder.py` finds every step in a recording and keeps the cleanest and
most typical; the design then puts the heel, the surface, and the toe each in its
own band.

The part you read is the surface: which floor, and which way. It has to sit in 1 to
5 kHz, where a headset places a sound, and the old sets mostly did not. Their
weight was right and their middle was missing, so a step under gunfire was a thud
with no direction:

| Surface | Middle of the spectrum, before | After |
| --- | --- | --- |
| metal | 665 Hz | 1360 Hz |
| wood | 294 Hz | 1200 Hz |
| tile | 465 Hz | 1740 Hz |
| carpet | 238 Hz | 1160 Hz |
| dirt | 1118 Hz | 2030 Hz |
| grass | 798 Hz | 3300 Hz |

The weight is short, so ten people sprinting do not become rumble. The same tool
makes `player/step_gear` (a rifle on its sling, straps, buckles) and
`player/step_cloth`, which carry a sprint.

## Designing a sound (`tools/build_sfx.py`)

Every sound that is not a gunshot, a voice, or one of the few below is a design in
`tools/sfx/`: Python that cuts slices of pinned CC0 recordings, shapes them, and
layers them. It needs nothing but Python.

    uv run tools/build_sfx.py list
    uv run tools/build_sfx.py build [--only ui/hit,player/slide]
    uv run tools/build_sfx.py report [--only ...] [--old DIR]
    godot --headless --path godot --import

| Module | What it makes |
| --- | --- |
| `feedback.py` | Hit, heavy hit, headshot, kill, headshot kill |
| `handling.py` | Reloads, bolts, pumps, draws, holsters, a grenade's pin |
| `steps.py` | Footsteps, kit, cloth |
| `body.py` | Slide, landing, being shot, dying, a round into a body, the knife, brass |
| `blasts.py` | The frag near, indoors, and far; the flashbang; bounces; the charge |
| `bullets.py` | Impacts by surface, cracks, whizzes, ricochets |
| `match.py` | Stings, objective calls, countdowns, medals, menus |
| `town.py` | The town's beds and what moves in it |

`engine.py` is the kit they share: `cut` a recording, `drive` it into a soft clip,
`decay` or `swell` it, `squeeze`, `tilt`, put it in a real room (`roomy`), `mix`
with offsets and levels. `sources.toml` pins every recording by SHA-256. Synthesis
is for stings, menus, and a small layer under a marker or a blow (a low swing, a
short struck ring); everything with a body in the world is a recording.

`@sound` says how a set is finished: its loudness, its peak, how long it may be.
The tool trims and levels each take and refuses a set that clips, has a DC offset,
starts late, ends on a click, varies between takes, or has two takes too alike. A
seed fixes every random choice, so a build gives the same sound twice.

A few sounds are SuperCollider designs in `tools/sound_design/`
(`tools/build_sound_design.py build`, SuperCollider 3.13): a gun's action under its
shots (`mech`), its last rounds (`low_mag`), aiming (`aim`), turning a gun over and
its pouches (`handling`), breath, a grenade's spoon and a sprint's start (`close`), the
smoke grenade, and the old maps' background (`beds`, `weather`).

All of it was judged by measurement: spectrograms, the numbers of `report`, and
the game's own mix (`audio_bench.py`). Nobody had listened to it when it merged.

## Bullets

Snapshots say that another player fired, not where the round went, so the
client rebuilds each remote shot as a ray: `ShotTracer::trace` (`bullets.rs`)
casts from 0.6 m in front of the shooter's eye along their view against the
world and the hit zones, out to 300 m, and returns a `ShotRay`. At most three
rounds a snapshot per player and twelve a frame across everyone are traced. The
local player adds the tracer, so the dedicated server has none. Every traced
shot is also emitted as `ShotTracer.shot_traced(muzzle, end, normal, surface,
hit, weapon)`; effects that want other players' tracers or impacts connect to it
(group `shot_tracer`) instead of casting their own rays.

- **Near miss.** A round whose path passes within 3.5 m of the camera, and more
  than 2 m from the shooter, plays at the closest point when the bullet gets
  there (850 m/s for rifle rounds, 330 m/s otherwise): a crack for supersonic
  rounds (its shock wave, then the air behind it), a whiz for
  pistols, the 9 mm SMGs, and buckshot, louder the
  closer it passes. It calls `suppress(strength)` on group `lens`, weaker for
  subsonic rounds, so the picture closes in with the sound.
- **Impact.** Within 40 m of the listener, an impact plays at the hit from the
  surface's own set of eight takes (flesh for a hit zone). Metal, concrete, and
  tile ricochet 15% of the time. The local player's own impacts use the same
  pool. Within 13 m an impact gets no louder (`IMPACT_CEILING_DB`, -10 dB):
  without that, a burst into steel 2 m away was 10 dB louder than the gun, and
  Effects, not Weapons, was the loudest thing in a match.

A crack (`tools/sfx/bullets.py`) is the shock wave's snap, struck twice as the round
passes, with torn air behind it. It is 4 dB louder at the same peak than the one it
replaced. A whizz is a short tearing pass that falls in pitch, and a ricochet a
strike and a whine going away.

An impact in Call of Duty is dense for its size, and these are built the same way
on every surface: a snap a few milliseconds long, a fist of the material (stone on
stone, a plate struck, an axe into a board, a thump into turf), and what it
knocked loose, all inside 150 ms with enough low end to feel solid. They carry 3
to 6 dB more in their loudest 20 ms than before under the same ceiling. Metal's
ring stays well under its strike, so a burst into a container is a row of hits and
not one held note. Carpet is the softest and nothing falls off it.

A round into a body (`impacts/flesh`, eight takes) is a slap, a punch's thud, and a
wet end, short enough for a burst to stay a row of hits.

## Room sound, occlusion, and direction

All in `acoustics.rs`, judged from where the listener (the current camera) is.

- **Reverb zones.** A map marks its rooms and tunnels with `ReverbZone` boxes.
  While the camera is inside one, a reverb blends onto Effects and Footsteps
  toward that zone's settings. Gunshots carry their own tails instead; a zone's
  `space` (small room or hall) picks a gun's tail. A zone
  with `outdoor = true` or `wet` under 0.10 adds its
  light reflection but keeps the listener outdoors for the soundscape, the
  gunshot tails, and slapback.
- **Occlusion.** Every playing positional sound is checked with a ray from the
  listener every 0.1 s (12 rays a frame, 4 more for sounds just started; sounds
  that start together within 1.5 m share one). Behind a wall it drops up to
  9 dB and plays through the occluded bus (a 900 Hz low-pass). A wall within
  0.4 m of the source does not count, so an impact on the near face of a wall is
  not muffled. Footsteps lose less, 4 dB and a 1.8 kHz low-pass: plainly behind
  a wall, and still followed. Someone whose feet are hidden but whose chest is
  not is behind low cover, and is not muffled.
- **Front and back.** A sound more than about 107° from the view direction, and
  further than 1.5 m, plays 1.5 dB quieter through the behind bus (8 dB off
  above 2.2 kHz), so a step behind you sounds different from one ahead.
- **Above and below.** Panning says nothing about height, so the tone does. Steps,
  handling, and gunfire from more than 1.2 m above the ear are lighter (6 dB off
  below 300 Hz, 2 dB on above 5 kHz), and from a floor below heavier and duller
  (4 dB on, 8 dB off), when the source is at least a fifth as high or low as it
  is far (`acoustics::Level`).

### Indoor rooms: a real impulse response

The RL-4's indoor tail is the launch
fired through a real room: a recorded impulse response (convolution, not
a synthetic reverb), `recorded_audio.ROOM_IR`, fetched by the build from
its pinned URL and SHA-256 like every other source. It is OpenAIR's
Hoffmann Lime Kiln at Langcliffe (Audiolab, University of York), position
1 (`ir_p1.wav`, 3.8 m from the source, B-format), released in the public
domain: a brick and stone industrial chamber from 1873 with T20 of 0.9 s at
250 Hz, 0.6 s at 1 kHz, and 0.34 s at 4 kHz (measured from the file). That
is a small hard room like Breakwater's ice house, harbour office, net loft,
and boat shed (zones with room size 0.35 to 0.55). The other OpenAIR rooms
on hand were wrong for it: Genesis 6's live room is a treated studio
(0.2 s), Spring Lane is a 6000 m³ atrium, the Falkland bottle dungeon rings
at 196 Hz, and the University of York stairway (1.0 s, brighter) is CC
BY-SA.

`recorded_audio.room_ir` decodes the B-format to two cardioids facing left
and right, starts it at the direct sound's arrival, takes the direct sound
out (the dry sound plays as itself), cuts the kiln's boom below 150 Hz, and
ends it at the recording's noise floor (0.95 s). `through_room` sets the
room's level as its energy over the dry sound's above 150 Hz, so a sound's
sub-bass does not decide how loud its room is. This is the indoor half of
today's two-way split (`tail` and `tail_indoor`); a finer split by space
can give each space its own response in the same files' place.

## The player and feedback

`PlayerSounds` (`player_sounds.rs`, local player only) plays:

- breathing after 2.5 s of sprinting, and recovery breaths after it for up to
  4 s, a real runner's (`tools/build_sound_design.py`), kept low (-23 dB)
  because breath shares the footsteps' band; hurt breathing below 35%
  health, the voice's own heavy breathing, cut into breaths in and out by
  `tools/build_voice_lines.py`;
  the held breath and release on a scope;
- a heartbeat below 40% health, racing from one every 0.95 s to 0.55 s: six
  beats cut from the owner's recorded heartbeat and taken down to a thump
  (under 110 Hz, with a knock at 180 to 400 Hz) by `tools/build_voice_lines.py`,
  so it never covers a step's click (1 to 8 kHz);
- being hit, at -10 dB (-14 dB for a hard landing): a round's crack, a heavy blow
  to a body, and a wet thud under it, driven until it lands as one punch in under
  0.22 s with no boom or ring (`tools/sfx/body.py`);
- death: the last round, the rifle dropping, and the body down after it; four
  different falls;
- a jump's push-off, hands on a ledge when mantling, or one hand on the
  cover when vaulting; a jump also grunts (the voice's "huh", on the Voice
  bus, 6 dB under the push-off), unless it grunted in the last 3 s, so
  jumping again and again is not a grunt every time. Other players' jumps
  grunt the same way, from their mouth;
- the kit under each step (sprint and walk, none crouched or quiet) and cloth
  under each sprinting step.

The player plays its landings itself (`player.rs`, louder for a longer drop),
and the weapon view plays a sprint's start and end as the `sprint_in` and
`sprint_out` handling events: hands, then cloth, as the weapon goes down, and
the reverse as it comes back up. Tapping sprint plays neither. Other players' sprints carry the same
kit rattle, and their jumps, landings, mantles, vaults, and sprint ends the
same sounds, at their position (`footsteps::Foley`).

### Movement sounds

A landing (`tools/sfx/body.py`) is both boots, 25 ms apart, grit under them,
and the kit dropping after. A slide is Call of Duty's
loudest movement, and it was three quarters of a second of soft snow crunch: now it is
the drop onto the hip, a long dirty scrape that slows as you do, and the kit settling,
four takes of it, at -3 dB (it was -9).

The rest is `tools/build_movement_audio.py`'s. The jump, mantle, vault, and
sprint-out are real recordings, built the way gunshots are
(`tools/build_gun_spaces.py`): CC0 recordings from Freesound, fetched by pinned
hash, cut, layered, and processed in code (band limits, shelves, compression, a
look-ahead limiter, loudness), never synthesized. Each is several takes, so
repeats vary. The reference is modern Call of Duty (Modern Warfare 2019 onward):

| Sound | Files | What it is |
| --- | --- | --- |
| Jump | `player/jump_1..4` | Boots scuffing off rock as they push off, a rifle's kit jostling 50 ms later, a nylon jacket's swish. 0.26 s, short and dry. |
| Mantle | `player/mantle_1..3` | Two hands slapping a wall 65-100 ms apart, then a body and boots scraping up onto a concrete roof, jacket and kit. |
| Vault | `player/vault_1..3` | One hand planted, the jacket swishing as the body swings over, a boot scuff on the top, kit. 0.33 s, as quick as the vault. |
| Sprint out | `foley/sprint_out_1..4` | The jacket settling and an AR-15's hardware clacking as the weapon comes back into the hands. |

The recordings, by Freesound id: Nox_Sound's mountain boots jumping and landing on
rock (558477), Juandamb's hands on a wall (430599), modusmogulus's ledge climb
(812599), IENBA's nylon jacket (658410), a rifle being moved and rattled (719241),
and jackthemurray's AR-15 hardware (393732). The tool uses each sound's
high-quality preview (no account needed); with Freesound's original files
downloaded, `--originals DIR` builds from those instead, on the same timeline.
`build_movement_audio.py preview OUT.mp3 --old DIR` writes a listening clip with
the old and new takes at the same loudness.

### Hits and kills

The HUD (`godot/scripts/hud.gd`, `marker_for`) answers every round you land, on
UI (`tools/sfx/feedback.py`):

| Marker | When | What it is |
| --- | --- | --- |
| `hit` | a body hit | A crack and a thwack, and a smaller tick 34 ms after: Call of Duty's marker is two strikes, and that is what the ear knows it by. 0.13 s. |
| `hit_heavy` | a DM-7 or M40 round that did not kill | The same, lower and longer, a plate struck. |
| `hit_head` | a headshot | The strike with a bright, short helmet ring over it. |
| `kill` | a kill | Longer, heavier, and in two blows: the round, and 72 ms later the weight dropping, with a short metal ding on it. |
| `kill_head` | a headshot kill | The kill, with the helmet's ring over both blows. |

A kill has a voice of its own (`_kill_sound`), so a hit on someone else never cuts
it short. They have to be heard while your own gun is emptying. In its clearest third of an octave, how far each stands over an M4 held
down, at the worst tenth of moments for every take (offline, both through the same
mix, before the last pass gave them more edge):

| | Before | After |
| --- | --- | --- |
| Hit, by take | -24 to 0 dB | -4 to +5 dB |
| Kill, by take | -6 to +7 dB | +7 to +11 dB |

Two takes in five used to vanish under your own fire. Recorded in the game (`audio_bench.py`, `own_hits_under_fire`), counting only what
a laptop's speakers play (above 600 Hz), a hit now stands 4 to 7 dB over the held
M4, a headshot 10 to 11, and a kill 6 to 10. Loud guns stay loud; the markers live
between 2 and 5 kHz, where a rifle leaves room.

## Equipment and the training sentry

A frag is heard from pin to blast, layered from real recordings
(`tools/sfx/blasts.py`; the spoon is `tools/sound_design/close.scd`):

- **Pin and spoon** (`foley/pin`, `foley/spoon`): your own hands, on the frames
  the throw clip pulls the ring and lets the lever go, for every thrown grenade
  (`WeaponFoley` events `pin` and `spoon`).
- **Bounces** (`equipment/bounce`, six takes): where the grenade hits, for
  everyone's grenades, quieter for a softer hit, full level within 4 m and gone
  by 28 m. The client judges them from the path it draws
  (`grenade_view::bounce_speed`), so nothing is sent for them.
- **The blast** (`frag_blast.gd`): `frag_close` outdoors, `frag_indoor` (the
  same layers in a measured brick chamber) when it goes off in a room. Call of
  Duty's explosions are a short story, and so is this: a crack that stings, a dense
  blast that fills the middle of the spectrum for a fifth of a second, a drop into
  the low end, and half a second later the world coming back down as rubble and
  grit. It loses
  5 dB per doubling of distance past 4 m, gives way to the distant takes
  (`ambience/explosion_far`) between 22 and 55 m, and arrives at the speed of
  sound, so how loud it is says how near it was. The distant takes are a thud and its roll
  through the streets.

A smoke grenade (`equipment/smoke_hiss`, `tools/sound_design/smoke.scd`) is a
fire extinguisher's first burst, then an air hose dying away. Hiss covers steps,
so it is kept dark and quiet. A flashbang (`equipment/flash_bang`,
`tools/sfx/blasts.py`) is a hard crack off concrete with a
bigger charge's shove under it, shorter and brighter than a frag. Scavenger
pickups play
the pouch sound.

The Testing Area's training sentry (`scenes/props/sentry.tscn`) fires a light
machine gun's rounds on Weapons, cut from one real CC0 recording by
`tools/build_sentry_audio.py`. Each take
is one round cut out of a real burst, with the burst's own ring-out laid under
it, so a stream of them keeps every round distinct rather than smearing into a
wall.

## The world and the match

Each map's `Soundscape` (`ambience.rs`) plays an outdoor bed and an indoor room
tone that cross-fade at indoor reverb zones: indoors the outdoor bed drops 9 dB
behind a 650 Hz low-pass, as if through the walls. Air conditioners hum and
street lamps, security lights, and utility boxes buzz from where they stand,
found by the prop scene they came from, so a map gets them without placing any.
Outdoors, every 7 to 18 s, a wind gust sweeps across or metal creaks 10 to 25 m
away.

That is `day`, recorded (`tools/sound_design/beds.scd`, `weather.scd`):

| Sound | Recording | Length |
| --- | --- | --- |
| `day` | Hamburg's harbour at night from across the Elbe, over Baltimore's basin | 62 s |
| `interior` | An empty warehouse, its fans far off | 30 s |
| `hum`, `buzz` | An industrial air conditioner; a transformer | 16 s, 10 s |
| `gust_1`–`5` | Wind through a yard, in grass, and in a storm | 6 s |
| `creak_1`–`6` | Metal stairs groaning on a moored boat | 1.6 s |

None of it may pass for a step, a gun, or a cue. The loops have no voice, gull or
clank in them: in the band steps live in (1 to 8 kHz) their busiest 20 ms rises at
most 5 dB over the second around it, their joint included, and the build refuses
one over 6 (`stir`). Gusts and creaks swell slowly and have no hit; the
synthesized rattle they replace was all hits, and 18 dB louder in that band.
Nobody had listened to them when they merged.

| Map | Outdoor bed | Distant battle |
| --- | --- | --- |
| Testing Area | `day` | yes |
| Breakwater | `harbour`, in the rain | no |

A map that is somewhere else picks a preset ([below](#the-town-and-how-a-map-picks-it)).

`distant_battle` plays a fight far beyond the map on one voice, 250 to 400 m
out: bursts of the game's own guns' `far` recordings. Multiplayer maps leave it
off, so every gunshot heard in a match is real. It used to play a distant
explosion too, the same recording a real grenade plays from far off, so that was
cut: an explosion is always one that happened.

### The docks

Breakwater is a fishing harbour in the rain, and most of what is heard there has
a place. `AmbientSound` nodes under the `Soundscape` say where: a loop, or a
one-shot with random takes at random times (`every`) and in a random direction
(`scatter`). `tools/harbour/sound.py` lists them all (`AMBIENT`), and
`tools/build_breakwater.py` writes them into the scene. This is how Call of Duty
builds a level: a low constant bed, and looping emitters with a short reach (Call
of Duty 4's stock compressor, `emt_whopper_comp`, starts to fall off at 100 units
and is gone by 720, about 2.5 to 18 m;
[its sound aliases](https://wiki.zeroy.com/index.php/Call_of_Duty_4:_Sounds)).

| Sound | Where | Reach |
| --- | --- | --- |
| `harbour` | The bed: light wind, far surf, a port too far off to pick anything out | the map |
| `harbour_lap`, `harbour_dock` | Water on the quay wall; slap and drip in the sunken dock | near |
| `harbour_halyard`, `harbour_tarp` | Rigging by the trawler and on the quay; the flag and tarpaulins | near |
| `harbour_compressor` | The cold store and the ice plant | near |
| `harbour_hook`, `harbour_loft`, `harbour_drips` | The boat shed's crane; wind in the net loft's windows; the cold store | the room |
| `harbour_radio`, `buzz` | The harbour office | the room |
| `rain_gutter`, `rain_puddles`, `rain_drips` | Downpipes; the dock's puddles; the crane and gangplanks | near |
| `harbour_gull`, `_gull_far`, `_buoy`, `_horn`, `_timber`, `_chain`, `_door` | One-shots, minutes apart for the gulls and the horn | far |

The nearest 8 loops in reach play, and fade over 0.7 s; at most 3 one-shots play,
at least 2.5 s apart. Nothing starts without a camera, so the dedicated server
plays none of it. It is all on the Ambience bus, so its slider, the gunfire
compressor, and the drop for an enemy's step apply, and walls muffle it like any
other sound (`acoustics.rs`).

**Rain.** `rain` on the `Soundscape` adds three beds: `rain` in the open, and
under cover `rain_metal`, drumming on sheet metal, or `rain_roof`, a mutter
through slates. Five rays up from the listener, five times a second, say how much
is overhead and what it is made of, so a container, a covered bridge, and a hole
in a roof sound right unmarked, and the edge of a roof is a blend. `metal_roofs`
names rooms whose collision does not say they are metal. The open rain drops 6 dB
under cover and goes behind the walls with the outdoor bed.

**Steps stay clear.** Rain is broadband and would sit on the step band (1 to 8
kHz), so it is held down there and heard below and above. `tools/build_harbour_audio.py
report` measures everything against an enemy walking 12 m away on concrete and
fails if a loop comes within 9 dB of that step, a one-shot within 4 dB, or the beds
together leave it more than 0.3 dB less clear than the dry map's did:

| Listener | Beds, LUFS | Step stands over them by |
| --- | ---: | ---: |
| Outdoors before, on `day` | -45.5 | 21.4 dB |
| Outdoors, harbour and rain | -44.8 | 21.4 dB |
| Dry room | -45.7 | 18.8 dB |
| Under sheet metal | -45.6 | 20.4 dB |
| Under another roof | -45.6 | 19.6 dB |

Loops near the listener add to that, so `report` also works it out for every
metre of the map in the open, 1.6 m up: a step stands 21.3 dB over the beds and
loops at the middling spot and 19.9 dB at the worst, and it fails if any spot is
more than 1.5 dB less clear than the dry map was. Walls, which only help, are
left out. The game takes a further 8 dB off the Ambience bus on an enemy's step.

Nobody had listened to any of it when it merged.

### The town, and how a map picks it

`town` is a border market town just after everyone left, late in the afternoon
(`tools/sfx/town.py`; `TOWN` in `ambience.rs`): dry wind down the alleys, canvas and
shutters moving in it, doves, dogs streets away, and a war over the hills. Call of
Duty's maps have one place each and a fight beyond the edge of it. A map gets it with:

1. `preset = "town"` on its `Soundscape`. That sets both beds and their levels, and
   what moves: every 5 to 14 s a gust, canvas, a shutter, doves, dogs, artillery, or,
   seldom, a helicopter.
2. `bed` on the `ReverbZone`s that need their own air: `town_tile` in a tiled shop,
   `town_courtyard` in a courtyard (an `outdoor` zone). A zone without one gets
   `town_plaster`, the preset's bed indoors. Beds cross-fade as you walk through.
3. `Marker3D`s in the groups `sound_radio` (heard to 18 m), `sound_awning` (14 m), and
   `sound_flies` (5 m), each where that thing is.

| Sound | What it is |
| --- | --- |
| `town` | The street's bed: wind down an alley, dry grass by the riverbed, cicadas far off, with a hole where steps live |
| `town_plaster`, `town_tile`, `town_courtyard` | The same air from inside a room, a tiled shop, and a courtyard |
| `town_canvas`, `town_shutter`, `town_awning` | Cloth and shutters in the wind |
| `town_doves`, `town_dogs`, `town_flies`, `town_radio` | What is still there |
| `town_artillery`, `town_helicopter` | The war, 250 to 400 m out |

The rule above holds: none of it may pass for a step, a gun, or a cue. The beds sit
under 1 kHz, what bangs is far off and soft at the front, and artillery is a roll
with no crack, where a real grenade always has one. `distant_battle` still adds far
gunfire on top; leave it off on a multiplayer map.

### Stings and calls

`MatchStings` (`godot/scripts/net/match_stings.gd`, on UI) says what the match says
without words. It is one family in one key, so a player learns it like a language
(`tools/sfx/match.py`; real brass, drums, and struck steel played as notes):

- **ours** climbs a fourth onto D; **theirs** falls away from it; **contested**
  rocks between D and E flat; **news** is one D;
- the bigger the moment, the more joins in: steel alone for a menu, steel and a drum
  for a call, brass for a round, everyone for the match;
- each opens on a strike inside 10 ms and has its pitch above 250 Hz, where laptop
  speakers play and gunfire does not cover. The old stings' middle was at 110 to
  200 Hz; these are at 560 to 1060.

| When | Sound |
| --- | --- |
| The last 5 s before a match or a round goes live | `count` each second, `count_last` on the last |
| A match goes live; its result | `match_start`; `win`, `loss`, `draw` |
| A later Search and Destroy round goes live; any round's result | `round_start`; `round_win`, `round_loss` |
| Halftime | `halftime` |
| 30 s left (captioned when Subtitles is on), then the last 10 | `time_warning`, then `clock` each second |
| The hill or a flag is taken by us, by them, or lost | `objective_ours`, `objective_theirs`, `objective_lost` |
| The hill is contested; a new one; it is about to move | `objective_contested`, `objective_new`, `objective_note` |
| The bomb is planted; dropped or picked up; yours | `charge_planted`; `objective_note`; `objective_new` |
| We take or lose the lead; match point or last alive | `lead`, `lead_lost`; `match_point` |
| The intro, and the report after a match | `intro` (its drop is at 3.05 s), `report` |

All of it but two moments comes from `MatchCalls`' signals
([modes.md](modes.md#calls-across-modes)): every call, countdown number, start, and
result, as it lands on the screen, so a sound is always on its picture (`CALLS` maps
a call's name to its sound). A Search and Destroy round's result and the last ten
seconds' clock have no signal and are read from the client. Big stings, calls, and
ticks each have a voice, so a tick never cuts a result off.

For 4 s after any call the hill changing hands is shown but not heard
(`HOLDER_QUIET`): a fight over it flips it every couple of seconds (45 calls in 105 s
of a bot match), and the call that the hill is moving has to stand out.
Command speaks over the squad radio as well; see below.

Medals (`score_feed.gd`) chime: `medal`, `medal_multi` for a double kill and up, and
`medal_streak` for a streak, each a step bigger.

### Menus

Every button in every menu sounds because it is a button: the `MenuSounds` autoload
(`godot/scripts/ui/menu_sounds.gd`) hears each one as it enters the tree. Moving onto
an item ticks (`hover`), choosing it throws a switch (`click`), going back lets the
switch go (`back`), and taking a class or an item puts a gun in your hands (`equip`).
A menu opening on its first item is silent. A button with meta `sound` names its own,
or none (`&""`).

During a killcam the live players are muted; the replayed bodies make the
sounds.

Search and Destroy's charge (`scripts/net/snd_view.gd`): a tense sting when it is
planted, a strike with a two-note alarm on it, which is what stands over a
firefight; its beep from where it stands (`tools/build_world_audio.py`), a dry 2.6
kHz piezo chirp every second, then faster as the fuse runs down (the fuse left
divided by 25 s, between 1 s and 0.12 s, as Call of Duty's bomb ticks faster to
the end), heard by everyone within 45 m on the Effects bus; and a close explosion
when it goes off, heard across the map, over the frag's blast. A defuse has no
sting of its own: it ends the round, whose sting plays.

The explosion (`tools/sfx/blasts.py`) is the frag's, slowed, lower, and longer, with
a second charge under it and rubble, stones, and grit landing after. `snd_view.gd`
plays `world/charge_explosion_indoor.ogg` instead when the charge goes off inside an
indoor reverb zone (`explosion_at`: the smallest zone around the point, and only
an enclosed one, by `ReverbZone.is_indoor`, as `acoustics::place_at`
decides): the same blast with the [real room](#indoor-rooms-a-real-impulse-response)
answering in place of most of the open-air roar. A listener in that room also gets
the Effects bus's own reverb on top; one outside, through the door, still hears the
room.

## Voice and battle chatter

Every voice is the project owner's own recording (`tools/voice/`, as
recorded), cleaned by `tools/build_voice_lines.py`: cut to the words (a
phone take's taps and stop chime come after them), a spectral gate takes its
room down about 24 dB, a high-pass at 90 Hz, 2 dB less of a close mic's 250 Hz
and 2 dB more air above 5 kHz, a light compressor, and each line at -16 LUFS
(the effort grunt at -21). A line heard over the radio is built from the same
take: band-passed to a handheld's 350 Hz to 3.2 kHz, lifted 5 dB at 1.7 kHz,
driven into a soft clip (tanh, 3x), band-passed again so the drive's
harmonics stay in the speaker, squashed (5:1), with a receiver's hiss 27 dB
under the voice, a transmitter keyed before it (a click and 85 ms of
squelch), and a walkie-talkie let go after it (a squelch burst and the
receiver's tick). The key, the release, and the hiss are real CC0
recordings (`RADIO` in the tool). Radio lines sit at -17 LUFS.

Call of Duty's soldiers call out what they do and what happens to them, and
command talks to the team over the radio; this does the same, with the
owner's lines:

| Line | Said | Heard |
| --- | --- | --- |
| "On me, on me!" | First of a team onto a flag it does not own, or into a hill it does not hold | World; radio from far |
| "I'm just gonna reload my gun really quick here, hold on." | Starting a reload | World |
| "Hey, I'm just gonna throw a grenade in." | Throwing a frag | World |
| "Flashbang out!" | Throwing a flashbang (restricted in ranked, so not heard there) | World |
| "F***ing grenade!" | An enemy's frag within 6 m | World |
| "He's on me!" | Shot by an enemy, still above 35% health | World; radio from far |
| "Oh no, he cracked me!" | Shot by an enemy, down under 35% health | World; radio from far |
| "I got one!" | Killing an enemy | World; radio from far |
| "Game's almost over guys, time limit's about to end." | 30 s left in a match (Hardpoint; Domination's second half; never a Search and Destroy round) | Command, radio |
| "You're triple capping 'em, you're dominating, keep going!" | Your team takes every flag | Command, radio |
| "Hey soldier, you're on a 10 spree, nice work!" | A 10-kill streak | Command, radio |

**Who decides.** The server (`rust/sim/src/chatter.rs`, `NetServer::say`),
from what it simulates, so everyone hears the same callouts and bots talk
too. A player says one line at a time, a more urgent line (a grenade, then a
hit, then the rest, then a reload) cutting them off, and each line is held
back after it is said: 20 s for "on me" and a reload, 15 s for a hit, 10 s for
a kill, 6 s for a throw or a grenade. Nothing is said by the dead, about a
teammate's or one's own damage, or about a teammate's grenade. A line goes to
the speaker's team, and to an enemy only within 25 m, as far as a sprint
carries (`HEARD_BY_ENEMIES`), so it is never a wallhack. Call of Duty
publishes none of these numbers; they keep a callout to about once a fight.

**How it is heard** (`godot/scripts/net/voice_lines.gd`): your own voice from
inside your head at -3 dB; anyone else's from their mouth (an
`AudioStreamPlayer3D` on their body, so the room, walls, and direction apply),
full within 5 m and falling 6 dB per doubling past it, +2 dB for a teammate
and 0 dB for an enemy. A teammate more than 12 m away is on the radio
instead (-1 dB, not positional) for the fight calls above, and not heard for
the rest. In a fight many players say the same thing at once, so the world
carries one other voice at a time and the same line once every 6 s (a grenade
warning always), and the radio carries one transmission: a teammate's call
waits 3 s after the last and is dropped rather than talk over one, and the
same call goes over it once every 8 s. Command cuts a teammate off and waits
for other command. Nothing is heard during a killcam. With Subtitles on, each
line is captioned with its speaker.

In a recorded 4v4 Domination bot match (`record_match_audio.gd`, 120 s),
about four lines are heard every 10 seconds. In the speech band (300 Hz to
3.4 kHz), over the 0.8 s after each starts, a line stands a median of 10 dB
over everything else playing, and 0.5 dB over it at the worst tenth (an
own voice under one's own gunfire). Voices 12 to 20 m off were 9 to 19 dB under
the fight until teammates that far went to the radio.

## Reviewing sound without listening

- `tools/audio_report.py files OUT <paths>` writes a waveform and spectrogram
  PNG per sound and a table of peak, RMS, LUFS, crest factor, spectral centroid,
  energy below 120 Hz, and decay time. `tools/audio_report.py mix` lays several
  sounds on one time axis at given offsets and gains, with event markers, and
  draws the sum: a gunshot's layers, or a reload's beats against its animation.
- `godot/tests/audio_bench.gd` plays one source at a time through the game's own
  mixer (an enemy's steps by distance, side, height, and through a wall, a
  teammate's, your own, steps under your own fire, shots, handling, a frag, your
  own reloads, slide, and jump, hit markers alone and under your fire; and,
  when asked with `--only gun_,mine_`, every gun at eight ranges) and
  records every bus; `tools/audio_bench.py bench DIR [--against OLD]` turns that
  into levels, brightness, and left-right balance, against another build's.
- `godot/tests/record_match_audio.gd` joins a real bot match, plays it, and
  records what a player hears, bus by bus; `tools/audio_bench.py match DIR` gives
  each bus's loudness and peak, the time spent at the limiter, and how far the
  footsteps stand over everything else.
- `tools/audio_preview.py compare OUT.mp3 <gun> old=DIR new=DIR` renders
  listening clips of your own gunfire mixed the way `viewmodel.rs` plays it
  (three single shots, then a burst at the fire rate, through the same
  arithmetic as Godot's compressors and limiter), several builds back to back,
  with loudness numbers. `--space walls|small|hall` renders the other tails and
  `--suppressed` the suppressed gun.
- `tools/build_sfx.py report --old DIR` measures every set against an older copy of
  `godot/assets/audio`: loudness, peak, length, brightness, and spread.
- `godot/tests/weapon_foley_test.gd` writes every foley event with its time when
  `FOLEY_TRACE` names a file.
