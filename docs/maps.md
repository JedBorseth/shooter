# Maps

Every shipped map: its layout, the modes it carries, its look, and how it is
built. How we lay maps out, and what we learned from real Call of Duty maps,
is in [map-design.md](map-design.md). How a scene marks its spawns and
objectives is under "Map markers" there.

| Map | Scene | Server key | Modes | Built from |
| --- | --- | --- | --- | --- |
| Breakwater | `scenes/breakwater.tscn` | `breakwater` | Hardpoint, Search and Destroy, Domination | `tools/breakwater_layout.py` |
| Saffron | `scenes/saffron.tscn` | `saffron` | Hardpoint, Search and Destroy, Domination | `tools/saffron_layout.py` |
| Testing Area | `scenes/main.tscn` | `arena` | None: a scene for tests, on no menu | `map_testing_area` in `tools/gear_models.py` |

Every match from the title screen is played on Breakwater (`PLAYED` in
`godot/scripts/maps.gd`); Saffron is built and tested beside it. The Testing Area is kept
for the tests and captures that need a plain, known scene; nothing in the game
opens it. A dedicated server takes `--map breakwater|saffron|arena`
(`godot/scripts/net/bootstrap.gd`), Breakwater by default. Every map has a
minimap (`godot/assets/minimaps/`).

## Breakwater

![Breakwater in the rain: the trawler shored up in the sunken dock, the crane over it, and the painted town behind](media/breakwater.jpg)

A working fishing harbour that has been shelled, in late-morning rain.
84 x 74 m, for 4v4. The halves are different places, balanced by walking times
and sightlines, not by a twin: nothing on the map is mirrored or turned. The
first plan is `tools/map_blockout/breakwater_2026_12.py`; the map has since been
opened up from it. The owner asked for this map in December 2026 in place of the
fuel terminal that had the name before.

- **Three lanes.** *North*, long: the open quay, past the fish market, the
  pier head and the freight quay. *Middle*, short to mid: Market Lane, the
  hard, and Freight Lane. *South*, mid: Harbour Street, bending round
  the bronze of Bernard, the harbour cat. Passages join them on both sides of
  every building.
- **The hard** is the landmark: a trawler shored up in a sunken dock under a
  portal crane. Everyone walks up onto its deck, nobody has to jump: a bank of
  rock and gravel from Market Lane, and a wide gangplank on each side. The deck
  is bare but for its wheelhouse, mast and net drum, so it is a place to move
  through, not to camp: it sees most of the middle, and most of the middle sees
  it. The dock's floor goes under the hull, by a ramp on one side and a slope of
  fallen wall on the other.
- **Room to move.** The owner found the first build claustrophobic. Ways between
  spawns and objectives are 4 m or wider nearly everywhere, and doorways on them
  2.4 m. What stands in a lane is cover someone fights from, set to one side;
  everything else stands against a wall. This is what Treyarch calls path
  clarity ([dev talk on maps](https://xboxera.com/2025/09/09/call-of-duty-black-ops-7-dev-talk-discussion-on-multiplayer-maps)):
  three lanes with a purpose each, and cover placed one piece at a time
  ([Xbox Wire](https://news.xbox.com/en-us/2025/10/27/how-treyarch-crafts-multiplayer-maps-call-of-duty-black-ops-7/)).
  `godot/tools/walk_map.gd` walks the map on foot and lists what still pinches,
  floats, or cannot be walked onto.
- **West, the town's side:** the fish market and its ice house, and Pascoe
  Bros net loft, two floors with half its roof burnt off. **East, the freight
  side:** the cold store with its loading platform, and the boat shed with a
  hull in build and a gallery.
- **The middle's buildings:** the harbour office (two floors, over the dock and
  over the pier head) on the north side, and the Anchor, a pub with a ship
  chandler's next door, on the south.
- **Spawns.** Blue (team 0) starts on the west forecourt, Red (team 1) at the
  east gate. Each side has two more areas, on its quay corner and at its end of
  Harbour Street ([spawns.md](spawns.md)).
- **Height.** The dock is 1.2 m down, the trawler's deck 2.4 m up, the upper
  floors 3.8 m, the boat shed's gallery 3.2 m, the cold store's platform 1.1 m,
  and rock banks climb out of the paving. 20 shell craters, 0.3 to
  0.6 m deep and none wider than 3.2 m, are real holes in the ground
  (`CRATERS` in `tools/harbour/plan.py`), and they hold water.

Objectives (all in `tools/breakwater_layout.py`):

- **Domination:** A in Market Lane, B on the hard by the dock's south end, C in
  Freight Lane (3 m circles).
- **Hardpoint:** The Hard, Harbour Office, Net Loft, Boat Shed, Ice House,
  always in that order.
- **Search and Destroy:** A on the freight quay by the kiosk, B in the yard
  between the Anchor and the boat shed. Red defends.
- **Bots** follow three lanes: North, Middle, South.

**Ranked play.** `python3 tools/breakwater_competitive.py` measures the map as
a 4v4 league map: it walks the collision at sprint speed (6.2 m/s, no slides
or jumps) and prints arrivals, rotations, bomb-site leads, what each power
position sees and how many ways lead up to it, head-glitches, and where the
spawn rules put each team with every hill or set of flags held.
`breakwater_checks.check_competitive` fails CI outside its limits.

| Hill | Blue / Red from their starts | Rotation to it | Respawn to it, Blue / Red (nearest point) |
| --- | --- | --- | --- |
| The Hard | 5.5 / 5.4 s | 4.5 s | 5.2 / 5.3 s |
| Harbour Office | 7.4 / 5.0 s | 5.2 s | 6.5 / 4.4 s |
| Net Loft | 3.6 / 8.8 s | 7.7 s | 3.4 / 8.3 s |
| Boat Shed | 8.6 / 3.4 s | 5.1 s | 7.5 / 3.4 s |
| Ice House | 4.4 / 7.8 s | 7.4 s | 4.2 / 7.3 s |

| Objective | Time |
| --- | --- |
| Site A, attackers / defenders | 9.4 / 5.3 s (lead 4.2) |
| Site B, attackers / defenders | 8.9 / 5.3 s (lead 3.5) |
| Flag A, Blue / Red | 0.9 / 10.6 s |
| Flag B, Blue / Red | 6.1 / 5.9 s |
| Flag C, Blue / Red | 10.8 / 0.7 s |

`godot/tests/map_routes_test.gd` walks a player from both spawns to every
objective, up every stair, and up the climbs. Power positions and what answers
them:

| Position | Sees | Ways up |
| --- | --- | --- |
| Harbour office, over the dock | Hill 1 84%, hill 3 16%, hill 4 82%, site B 54%, flag A 4%, flag B 88% | 1 |
| Harbour office, over the pier head | Hill 4 13%, site B 54% | 3 |
| Net loft, over Market Lane | Hill 1 100%, hill 4 23%, flag A 40%, flags B and C 100% | 3 |
| Net loft, over Harbour Street | Hill 1 5% | 3 |
| Boat shed gallery | Hill 1 6%, hill 4 62% | 1 |
| Trawler deck | Hill 1 100%, hill 2 26%, hill 3 51%, hill 4 52%, hill 5 56%, site A 11%, site B 3%, flag A 68%, flags B and C 100% | 2 |
| Cold store platform | Site A 100% | 1 |

**Ground.** The ground is a surface of its own (`tools/harbour/terrain.py`),
not slabs: paving with joint lines and worn patches, broken along each crater's
lip into slabs of real thickness over soil, tilted plates, and rock banks cut to
an outline. Collision follows it, with a crater's hole left open so a player
walks down into it.

**Shots go where they look like they go.** Collision on boats, vehicles, crane
legs and rubble follows the model, so a gap a player sees through is one they
can shoot through. Where a body must not follow (between a trailer's wheels,
under a hull, past the map's edge out to sea) the blocker's surface is `"body"`:
it stops players, bots and grenades but not bullets or sight, which is what
Call of Duty's maps do with player clip.

**Rain.** `godot/scripts/rain.gd` draws the rain, its splashes, and the drips
from edges, and `lens_drops.gd` the drops on the player's screen, which come
when they look up into open sky and clear under a roof. The world shaders wet
every surface the sky can reach and stand water in puddles and craters. What is
under cover is baked from the map by `tools/bake_rain_cover.py`, so a roof
that stops the rain also keeps its floor dry; run it again after moving a roof
or a prop. How it looks is in [art-direction.md](art-direction.md), what it
costs in [performance.md](performance.md).

**Sound.** `tools/harbour/sound.py` places the docks' life (water on the quay,
rigging, gulls, a buoy, rain on each kind of roof) over a low bed
([audio.md](audio.md)).

**Dressing.** Every prop is placed by hand in the editor, for a reason you can
name from where it stands: whose bench it is, what was being unloaded, what
fell. They live in one scene per area
(`godot/scenes/breakwater/dressing_<area>.tscn`), instanced by the generator, so
a rebuild never loses them. `godot/tools/dress.gd` is the helper for placing
them on the ground or against a wall. Dressing never collides; what a player can
stand behind is a blocker in the area's module. Small dressing casts no sun
shadow and hides at a distance (`scripts/breakwater.gd`). Signs, posters, soot,
leaks and moss are decals, and ivy, bramble, weeds and grass grow where nobody
walks.

**Built with** one module per area in `tools/harbour/` (`fish_market.py`,
`hard.py`, `street.py`, ...), over the shared generator kit first written for
Slamcity, a cut map: the primitives in `tools/slamcity_layout.py`, the models
in `tools/slamcity_models.py`, and the mesh builder in
`tools/build_slamcity_city.py`. `tools/harbour/plan.py` holds the footprints,
levels and craters they share, `tools/harbour_boats.py` the trawler and the
boats, `machines.py` and `van.py` the vehicles (over `rig.py`), `fronts.py` what
hangs on the outer walls, `finish.py` the rooms' floors, ceilings and signs,
`ground.py` what lies on the ground, `bernard.json` the cat
(`tools/build_bernard.py`), `tools/harbour_looks.py` the 42 surface materials, and
`tools/harbour/tints.py` the paint colours laid over them. Lettering up to
12 mm thick is built flat, because raised letters cost four times the
triangles and nobody can tell. `tools/build_breakwater_city.py` builds
`godot/assets/maps/breakwater/city.gltf` in Blender; `tools/build_breakwater.py`
writes the scene and refuses a layout that fails `tools/breakwater_checks.py`
(also run in CI by `tools/test_breakwater_layout.py`).

To work on it, `python3 tools/map_edit.py rebuild` builds a draft into the open
editor in under a minute, and `python3 tools/map_edit.py look out.jpg
name:x,y,z,heading,pitch ...` takes pictures of it from eye height. To ship it:

```sh
blender -b --python tools/build_breakwater_city.py
python3 tools/build_breakwater.py
python3 tools/bake_rain_cover.py
tools/bake_lightmaps.sh res://scenes/breakwater.tscn
MINIMAPS=breakwater godot --headless --path godot --script res://tools/build_minimaps.gd
```

## Saffron

![Saffron: the depot street under the hotel's balcony, the caravanserai's courtyard, the souk under canvas, and the river road](media/saffron.jpg)

Built beside Breakwater and not played yet: `PLAYED` in
`godot/scripts/maps.gd` picks the map matches use.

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
  and the bakery. Six windows are low enough to mantle. Doors on the street
  are 2.4 m wide, doors upstairs at least 1.7 m, and stairs about 2 m.

| Measure (`blockout.py` and `saffron_competitive.py`) | Value |
| --- | --- |
| Spawn to the courtyard, Blue / Red | 5.2 / 5.5 s |
| Median longest eye-height line | 28.0 m |
| Floor that sees past 40 m | 7% |
| Longest line | 52 m |

Market stands have a plank wall down their middles, so each is two shop fronts
and no line runs over it; the fountain house, the kiosks, the lorry and the
fuel tanker each cut a street that would otherwise run from one side to the
other; and the hotel is blank toward the square upstairs.

Objectives (all in `tools/saffron_layout.py`):

- **Domination:** A on depot street under the hotel's balcony, B in the
  courtyard, C on school street under the police post's.
- **Hardpoint:** Courtyard, Spice Store, Lower Souk, Tailors, Bakery, always in
  that order. Blue holds Spice Store and Tailors more easily, Red the other two,
  so the strong hills alternate. Only this order and its reverse keep every move
  within the limits below.
- **Search and Destroy:** A in the cinema, B on the river road behind the
  bakery, both on Red's half. Blue attacks from the west.
- **Bots** follow three lanes: North (the souk), Middle, South (the river road).

**Ranked play.** `python3 tools/saffron_competitive.py` measures the map as
a 4v4 league map: it walks the collision at sprint speed (6.2 m/s, no slides
or jumps) and prints arrivals, rotations, bomb-site leads, what each power
position sees and how many ways lead up to it, head-glitches, and where the
spawn rules put each team with every hill or set of flags held.
`saffron_checks.check_competitive` fails CI outside its limits, the same league
limits Breakwater is held to:

| Measure | Saffron | Limit |
| --- | --- | --- |
| First hill, Blue / Red | 5.2 / 5.5 s | within 0.3 s |
| Rotations | 4.6, 4.2, 3.9, 6.6, 4.1 s | 3.9 to 9 s |
| Hills nearer Blue / Red | 2 / 2, alternating | equal |
| Site A, attackers / defenders | 9.5 / 5.4 s (lead 4.1) | lead 2.5 to 4.5 s |
| Site B, attackers / defenders | 9.1 / 5.9 s (lead 3.3) | lead 2.5 to 4.5 s |
| Domination A, B, C (Blue) | 1.2, 5.6, 9.9 s | |
| Domination A, B, C (Red) | 10.1, 5.7, 1.3 s | |
| Head-glitches onto an objective | 0 | 0 |

`godot/tests/map_routes_test.gd` walks a player from both spawns to every
objective and up every stair. Power positions and what answers them:

| Position | Sees | Answered from |
| --- | --- | --- |
| Caravanserai's galleries | Nearly all of the first hill and flag B | Its own stair, and the other gallery straight across; each hides half the ground under it |
| Hotel, street side | Half of flag A; no hill | The stair, the balcony, and the square |
| Hotel, souk side | 9% of the Spice Store | Four ways up and in |
| Police post, street side | Its own flag; 21% of the Bakery | The stair and the balcony |
| Police post, river side | The river road's street; no objective | Three ways |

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
`saffron_marks.py` (shrapnel, scorch, and tyre decals, weeds),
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
