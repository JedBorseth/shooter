# Maps

Every shipped map: its layout, the modes it carries, its look, and how it is
built. How we lay maps out, and what we learned from real Call of Duty maps,
is in [map-design.md](map-design.md). How a scene marks its spawns and
objectives is under "Map markers" there.

| Map | Scene | Server key | Modes | Built from |
| --- | --- | --- | --- | --- |
| Saffron | `scenes/saffron.tscn` | `saffron` | Hardpoint, Search and Destroy, Domination | `tools/saffron_layout.py` |
| Testing Area | `scenes/main.tscn` | `arena` | None: a scene for tests, on no menu | `map_testing_area` in `tools/gear_models.py` |

Saffron is the one multiplayer map: every match from the title screen is
played on it (`MAP` in `godot/scripts/match_options.gd`). The Testing Area is kept
for the tests and captures that need a plain, known scene; nothing in the game
opens it. A dedicated server takes `--map saffron|arena`
(`godot/scripts/net/bootstrap.gd`), Saffron by default. Every map has a
minimap (`godot/assets/minimaps/`).

## Saffron

![Saffron: the depot street under the hotel's balcony, the caravanserai's courtyard, the souk under canvas, and the river road](media/saffron.jpg)

A border market town on a dry riverbed, in low late-afternoon sun, an hour
after everyone left. 84 x 74 m, in the Black Ops 2 three-lane tradition with
Modern Warfare's town dressing: compact loops round a central landmark. The
plan is `tools/map_blockout/saffron_2026_12.py`. The two sides are different
streets, not one half turned: balance comes from walking times and sightlines,
which the checks measure.

- **Spawns.** Blue (team 0) starts at the bus depot on the west edge, Red
  (team 1) at the school yard on the east. Each side has two more spawn areas,
  on the lane north by the souk and on the ramp south to the river road, which
  its respawns move between ([spawns.md](spawns.md)).
- **The caravanserai** is the landmark: a courtyard round a well house, an
  arcade and a gallery on its west and east sides, each gallery with its own
  stair, two great gates, and four smaller ways in. The merchants' hall's
  glazed dome and the clock tower beside it stand over the whole map.
- **Three lanes.** The souk, north (close range): stalls under canvas in three
  streets that jog round the spice store and the tailors' hall. The middle: the
  hotel's street, the square and its fountain house, the courtyard, cinema
  street, and the police post's street. The river road, south (the longest
  lines): wrecks on tarmac past the date store, the tea house, and the bakery,
  above the dry riverbed.
- **Buildings you can enter:** the hotel and the police post, both of two
  storeys with a balcony over their own street, a stair, and a climb onto the
  balcony from a crate and the kiosk beside it; the cinema and its foyer; the
  spice store; the tailors' hall; the garage and the date store; the tea house
  and the bakery. Six windows are low enough to mantle.

| Measure (`blockout.py` and `saffron_competitive.py`) | Value |
| --- | --- |
| Spawn to the courtyard, Blue / Red | 5.2 / 5.5 s |
| Median longest eye-height line | 26.5 m |
| Floor that sees past 40 m | 4% |
| Longest line | 50 m |

Market stands have a plank wall down their middles, so each is two shop fronts
and no line runs over it; the fountain house, the kiosks, the lorry and the
fuel tanker each cut a street that would otherwise run from one side to the
other; and the hotel is blank toward the square upstairs.

Objectives (all in `tools/saffron_layout.py`):

- **Domination:** A on depot street under the hotel's balcony, B in the
  courtyard, C on school street under the police post's.
- **Hardpoint:** Courtyard, Bakery, Tailors, Lower Souk, Spice Store, always in
  that order.
- **Search and Destroy:** A in the cinema, B on the river road behind the
  bakery, both on Red's half. Blue attacks from the west.
- **Bots** follow three lanes: North (the souk), Middle, South (the river road).

**Ranked play.** `python3 tools/saffron_competitive.py` measures the map as
a 4v4 league map: it walks the collision at sprint speed (6.2 m/s, no slides
or jumps) and prints arrivals, rotations, bomb-site leads, what each power
position sees and how many ways lead up to it, head-glitches, and where the
spawn rules put each team with every hill or set of flags held.
`saffron_checks.check_competitive` fails CI outside its limits, the same league
limits Breakwater, the map before it, was held to:

| Measure | Saffron | Limit |
| --- | --- | --- |
| First hill, Blue / Red | 5.2 / 5.5 s | within 0.3 s |
| Rotations | 4.3, 6.7, 4.0, 4.1, 4.9 s | 3.9 to 9 s |
| Hills nearer Blue / Red | 2 / 2, alternating | equal |
| Site A, attackers / defenders | 9.5 / 5.4 s (lead 4.1) | lead 2.5 to 4.5 s |
| Site B, attackers / defenders | 9.0 / 5.8 s (lead 3.2) | lead 2.5 to 4.5 s |
| Domination A, B, C (Blue) | 1.2, 5.6, 9.9 s | |
| Domination A, B, C (Red) | 10.1, 5.7, 1.3 s | |
| Head-glitches onto an objective | 0 | 0 |

`godot/tests/map_routes_test.gd` walks a player from both spawns to every
objective and up every stair. Power positions and what answers them:

| Position | Sees | Answered from |
| --- | --- | --- |
| Caravanserai's galleries | Nearly all of the first hill and flag B | Its own stair, and the other gallery straight across; each hides half the ground under it |
| Hotel, street side | Half of flag A; no hill | The stair, the balcony, and the square |
| Hotel, souk side | 7% of the Spice Store | Four ways up and in |
| Police post, street side | Its own flag; 19% of the Bakery | The stair and the balcony |
| Police post, river side | 11% of site B | Three ways |

**The look.** Ochre, saffron, terracotta, and chalk plaster, each building its
own mix (`Building` in `tools/saffron_facades.py`: a rectangle becomes four
thick walls with real openings, and every other bay gets shutters, a barred
window, a shop's roller shutter, an old door, a carved oriel, or an iron
balcony). Plaster is blown in patches to brick or stone, corners are chipped or
quoined, roof beams and rain spouts poke through, and walls meet the ground at
a worn plinth with sand banked against it. Joinery, stalls, vehicles, plants,
signs, and the far town come from the model library
(`tools/saffron_models.py`); sign lettering is correct, mundane Arabic and
French for invented shops. Rooms are furnished (`tools/saffron_rooms.py`) and
lit by bulbs, tubes, and the sun through their openings.

**Beyond the edge** the low river wall looks over a dry riverbed with a broken
bridge, and houses, roofs, and minarets rise behind the edge streets
(`beyond()` in `tools/saffron_outside.py`, the `far` chunks: unlit by the bake,
no shadows, built coarser). Past that, a horizon strip draws the plain and
hills (`tools/horizon_saffron.py`).

**Lightmap coordinates are written by the generator.** Godot's importer unwraps
a mesh for the lightmap with a library whose result differs between processors,
so a bake made on a Mac could be fitted to other coordinates than a Linux
machine imports. `tools/saffron_unwrap.py` packs the second UV set itself and
writes it into `city.gltf`; the importer is told not to unwrap, so every
platform reads the same bytes. `check_lightmap_uvs` in
`tools/saffron_checks.py` (run in CI) fails if any baked mesh is without them.

**Built with:** the shared generator kit first written for Slamcity, a cut map:
the primitives in `tools/slamcity_layout.py`, the mesh builder in
`tools/build_slamcity_city.py`, and the looks in `tools/world_looks.py` with
Saffron's own in `tools/saffron_looks.py`. `tools/saffron_layout.py` is the
map; `saffron_masonry.py` (walls with holes, arches, domes, stairs),
`saffron_facades.py`, `saffron_dressing.py` (cover, stalls, canvas),
`saffron_fittings.py` (furniture and vehicles that are cover),
`saffron_rooms.py`, `saffron_ground.py` (kerbs, sand, rubble, paper),
`saffron_outside.py` (signs, roofs, wires, plants, the far town), and
`saffron_lights.py` fill it. `tools/build_saffron_city.py` builds
`godot/assets/maps/saffron/city.gltf` in Blender; `tools/build_saffron.py`
writes the scene and refuses a layout that fails `tools/saffron_checks.py`
(also run in CI by `tools/test_saffron_layout.py`).

```sh
python3 tools/saffron_checks.py                      # half a minute, before anything else
blender -b --python tools/build_saffron_city.py
python3 tools/build_saffron.py
tools/bake_lightmaps.sh res://scenes/saffron.tscn
MINIMAPS=saffron godot --headless --path godot --script res://tools/build_minimaps.gd
```

## Testing Area

A 64 m square concrete training range by day, inside 6 m precast walls with
open country beyond (a horizon strip from `tools/build_horizon.py`). It is
where tests and captures drive movement and weapons offline: an armoury line of weapon
benches to pick guns from, target dummies, printed cardboard silhouettes and
steel plates swinging on chains in front of a HESCO-type backstop along the
east wall, a lined culvert to crawl through, a platform of HESCO-type
bastions with a steel ramp, two block walls for tall cover, and a control
tower with a ladder. Only offline, `T` refills all ammo here.

- **Spawns.** None are authored, so a server lines the teams up round the
  player start, 14 m apart, and Domination's flags fall back to points worked
  out from those spawns.
- **Hardpoint:** Crossroads, The Platform, Tunnel, Target Range.
- **Bots** have no lanes.

Each armoury bench (`scenes/props/range_bench.tscn`, the `range_bench`
model) carries its own kit of Poly Haven props under `Armory/<rack>/Kit`
(ammunition cans, toolboxes, jerrycans, crates, extinguishers), and the gun
lies on the bench's mat. Real props also stand along the walls: a range
store of shelving, totes and a tool cart on the west wall, a generator and a
work light under the tower, generators, gas bottles and fuel by the office,
crates and a rack by the container; each has a hidden collision box. A
second firing line 2.5 m east of the benches has a sandbag rest per lane
(`FiringPoint*` collision), a 4 cm rubber shooting mat behind it (thick
enough to cast its own shadow; a flatter mat went into the shadowless floor
mesh and read as a decal) and the lane's number painted on the slab. The
HESCO-type cells (`hesco_run` in `tools/map_dressing.py`) are geotextile
bags in welded mesh, each bulging between its panel's edges and sagging on
top, with galvanised coil joints; the mesh is in their texture
(`tools/range_hesco_texture.py`, from the canvas scan). The silhouettes'
faces are printed (`tools/range_target_texture.py`): the practical-shooting
zones on tan cardboard, shot and patched, four variants. The mesh's wires are
dull weathered zinc close to the fabric's own value, and each cell's bulge is
smooth-shaded (flat-shaded, its grid of quads drew a mosaic of facets), and
the cells differ by only a shade (a wider spread drew a checkerboard), so at
range they read as filled fabric, not a tiled wall. The control tower's cab is
glazed with tinted glass over a furnished room (range-control desks with
radios, monitors and log books, chairs, a key cabinet), so from the range
below you see through it to the sky beyond; the site office's windows show
their rooms (interior mapping), unlit by day. The platform's ramp stands on
four frames of square posts and cross beams, braced along its sides. The
culvert has a cast invert with silt along its walls and a damp channel
down its middle, and its galvanised lining is pale enough to take the light
from its mouths; two weak, warm fill lights just inside its mouths
(`BakedLights`, baked only, removed in game by `scripts/baked_lights.gd`)
stand in for the bounce a 1.4 m tube gets off the sunlit slab, which the bake
undercounted, so the crawl reads as corrugated steel instead of a black hole
and still darkens toward its middle. Its headwalls are cast concrete. Every slab is a
pour of its own: the floor shader varies each one's tone by up to 32% and
tints some cooler and greyer, some warmer, and a sixth are newer patch
pours.

**Built with:** `map_testing_area` in `tools/gear_models.py`, dressed by
`tools/map_dressing.py` (per-slab shading, stains, the tower, office,
container, targets, sandbags, floodlights), built by
`blender -b --python tools/build_models.py`. Hidden CSG in the scene keeps the
collision. The dressing is described in [art-direction.md](art-direction.md).
The perimeter wall's panels have their own shader (`shaders/range_wall.gdshader`):
every 4 m panel
between the posts is its own casting with its own patch of the concrete scan,
with a grid of lifting-insert pockets (some weeping rust), rain streaks down
from the coping on some panels, grime and a damp band with a salt line at the
foot, and sand banked against it where the floor's masks drift it. Behind the
targets, the east wall's inner face is pocked by rounds that missed, densest
round the target and steel heights, under a grey haze of lead and dust. The
sandbags are slumped and
squarer, with the folded end tucked under; the culvert is darker, weathered
concrete. The floor is drawn by its own shader (`shaders/range_floor.gdshader`):
every 4 m slab is its own pour with its own patch of
the concrete scan, turned and shifted so the range never repeats, a few newer
patch pours ringed in sealant, cracks and stains from a tiling mask, and
saw-cut joints drawn in the shader. Over that lie masks painted by
`tools/range_floor_masks.py` (`assets/textures/range/floor_layout_{a,b}.png`,
12 px a metre): sand blown in and drifted against the walls (deepest on the
north and west walls and in the corners) and round cover and kit, grime where
anything meets the slab, the vehicle route's tyre tracks, spalled slab corners,
oil, and damp round the drains and culvert. At 12 px a metre a track's mask is
a soft ramp; the shader reads only its narrow middle, so each track is a
hard-edged band about a tyre wide, worn patchy (read across the whole ramp,
the tracks and the oil's halo looked like blurred shadows). Stains live
only in these masks: the per-slab vertex shading carries each slab's tone and
the grime toward the walls, but no patches (a patch a few metres across,
sampled at a 4 m slab's corners, smeared across its two triangles as soft
diagonal streaks). Rerun
the tool after moving anything on the floor. The lightmap bakes at high quality
with four bounces at 1.5 times the import's texel density, and the sun's
indirect energy (2.2) lifts the bake's 2.0 a little past the 2.9 `looks.gd`
gives the sun in game, so shaded walls take a strong bounce off the sunlit
slab, as Modern Warfare's sunlit spaces do. The floor and wall shaders apply
their scans' normal maps in world space: the quads carry no UVs, so their mesh
tangents are meaningless.
