# The Big Cat

Instantiate `res://assets/characters/big_cat/big_cat.glb` at ground level.
The rig is in metres with **−Z forward** and **+Y up** in Godot. In the rest
pose it is about 3.8 m at the shoulder, 7.0 m from nose to rump, and 5.6 m to
the ear tufts. One skinned mesh carries 25,716 triangles before import LOD
reduction. Its surfaces are `BigCatCoat` (normal-mapped atlas),
`BigCatFurCards` (two-sided alpha scissor), `BigCatIris` (emissive), and
`BigCatWetGore` (normal-mapped tissue with lower roughness).

## Animations

The GLB has one `AnimationPlayer`. Movement and the pounce trajectory are
driven by the game. The clips include local body offsets for weight shifts.

| Clip | Seconds | Playback |
| --- | ---: | --- |
| `idle` | 3.20 | Loop. Breathing, ears and tail twitch. |
| `walk` | 1.20 | Loop. Four-beat walk authored for 3.2 m/s. |
| `run` | 0.80 | Loop. Gallop authored for 6.6 m/s. |
| `swipe` | 1.55 | Left paw draws back to 0.70 s, sweeps across the face of the attack, then recovers from 0.95 s. |
| `pounce` | 2.90 | Windup 0–1.10 s, flight pose 1.10–1.90 s, land and recover 1.90–2.90 s. |
| `roar` | 2.60 | Draws back for 0.80 s, then opens the jaw for a sustained yowl. |
| `hit` | 0.50 | Head and shoulders recoil, then settle. |
| `death` | 4.00 | Stumbles, drops onto its side, and settles. Hold the last pose. |

## Skeleton sockets

Attach a `BoneAttachment3D` to one of these bones on
`BigCatRig/Skeleton3D`. Left and right are the cat's.

| Bone | Location |
| --- | --- |
| `head` | Skull pivot. |
| `weak_spot` | Forehead, parented to `head`. |
| `eye_L`, `eye_R` | Center of each iris. |
| `paw_FL`, `paw_FR` | Claw line of each front paw. |

## Rebuild

Run `python3 tools/prepare_big_cat_textures.py` with Pillow and NumPy, then
`blender -b --factory-startup --python tools/build_big_cat.py` in Blender 4.3
or later. Add `-- --renders /tmp/big_cat_renders` for studio views. The GLB
embeds the prepared images. See [PROMPTS.md](PROMPTS.md) for the ChatGPT
texture prompts.

The look follows the clear elite silhouette of [Brutus in Black Ops
Zombies](https://www.callofduty.com/br/pt/blog/2018-10/bo4-zombies-alcatraz)
and the localized glowing critical areas of the [Modern Warfare Zombies
Mega Abomination](https://www.callofduty.com/guides/zombies/call-of-duty-guides-modern-warfare-zombies-bestiary).
The single feline face comes from the owner's cat. The 0.70 s swipe tell
and 1.10 s pounce tell use the timings in the boss simulation branch.
