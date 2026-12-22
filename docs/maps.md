# Maps

Every shipped map: its layout, the modes it carries, its look, and how it is
built. How we lay maps out, and what we learned from real Call of Duty maps,
is in [map-design.md](map-design.md). How a scene marks its spawns and
objectives is under "Map markers" there.

| Map | Scene | Server key | Modes | Built from |
| --- | --- | --- | --- | --- |
| Breakwater | `scenes/breakwater.tscn` | `breakwater` | Hardpoint, Search and Destroy, Domination | `tools/breakwater_layout.py` |
| Testing Area | `scenes/main.tscn` | `arena` | None: a scene for tests, on no menu | `map_testing_area` in `tools/gear_models.py` |

Breakwater is the one multiplayer map: every match from the title screen is
played on it (`MAP` in `godot/scripts/match_options.gd`). The Testing Area is kept
for the tests and captures that need a plain, known scene; nothing in the game
opens it. A dedicated server takes `--map breakwater|arena`
(`godot/scripts/net/bootstrap.gd`), Breakwater by default. Every map has a
minimap (`godot/assets/minimaps/`).

## Breakwater

![Breakwater from above, the control house over the main road, a tanker under the loading rack, the quay, the rack's deck, and the tank farm](media/breakwater.jpg)

A coastal fuel terminal on a mole between two harbour basins, in late-morning
sun. 84 x 74 m, in the Black Ops 2 three-lane tradition: compact loops round a
central landmark (Raid, Standoff, Slums). The plan is
`tools/map_blockout/breakwater_2026_11.py`.

- **Spawns.** Blue (team 0) starts at the truck gate on the west edge, Red
  (team 1) at the east gate. Each side has two more spawn areas, on the quay
  corner and in the tank farm's corner, which its respawns move between
  ([spawns.md](spawns.md)).
- **The loading rack** is the landmark: an island deck under a canopy, set
  diagonally across the middle, with a tanker in the bay on each side. Each
  team climbs onto its own end of the deck by its own stair; a crossing under
  the deck's middle joins the bays.
- **Three routes.** The main road (mid range) runs from the gate into the
  rack. The north route runs along the quay past the loading arms and the
  moored tanker (mid to long range), then through the pump house into the far
  tank farm (close quarters round the tanks). The south route is its turned
  twin, through the fire pumps.
- **Buildings you can enter:** the control house (an upper floor over the
  main road and the quay), the meter shed, the workshop (a roof deck over the
  tank farm), the drum store, and the Blend Shed (Red's twin: the Compressors).
- **Balance.** Red's half is Blue's turned 180 degrees, dressed differently:
  the control house is the laboratory, the workshop the fire station, the
  Blend Shed the Compressors.

| Measure (plan, `blockout.py`) | Value |
| --- | --- |
| Spawn to spawn | 78.6 m (10.6 s) |
| Spawn to the rack | 5.7 and 5.8 s |
| Median longest eye-height line | 29.0 m |
| Floor that sees past 40 m | 7% |
| Longest line | 58 m |

Pipe bridges with clad screens cross the main road at the gate and where it
meets the rack, so the deck and the far upper floors cannot see down the road
into the spawn yard; the control house has no windows on its east face; and
a plant room and a louvred screen bound the workshop's roof deck, so it fights
over the tank farm rather than across to the other roof.

Objectives (all in `tools/breakwater_layout.py`):

- **Domination:** A and C on each team's main road, B in the crossing under
  the rack's deck (3 m circle).
- **Hardpoint:** Loading Rack, Pump House, Blend Shed, Compressors, Fire Pumps,
  always in that order.
- **Search and Destroy:** A at the west end of Red's tank farm on the north
  route, B on Red's quay by the containers on the south route.
- **Bots** follow three lanes: North, Middle, South.

**Ranked play.** `python3 tools/breakwater_competitive.py` measures the map as
a 4v4 league map: it walks the collision at sprint speed (6.2 m/s, no slides
or jumps) and prints arrivals, rotations, bomb-site leads, what each power
position sees and how many ways lead up to it, head-glitches, and where the
spawn rules put each team with every hill or set of flags held.
`breakwater_checks.check_competitive` fails CI outside its limits. Before and
after the ranked pass of 2026-12-21, at the 6.9 m/s sprint of the time (the
slower sprint since makes every time about 1.1 times as long):

| Measure | Before | After |
| --- | --- | --- |
| Hills | 4, two of them on one spot | 5, each its own place |
| First hill, Blue / Red | 4.5 / 4.4 s | 4.3 / 4.3 s |
| Rotations | 3.6, 5.1, 4.5, 4.2 s | 4.0, 7.7, 7.0, 7.5, 4.4 s |
| Hills nearer Blue / Red | 1 / 1 | 2 / 2, alternating |
| Respawn to the live hill, Blue / Red | from the gate each time, up to 8 s; the spawns never moved | 4.3 / 4.3, 4.3 / 4.4, 5.1 / 6.8, 6.8 / 5.1, 4.4 / 4.3 s, in hill order |
| Site A, attackers / defenders | 7.5 / 5.7 s (lead 1.7) | 8.0 / 4.8 s (lead 3.2) |
| Site B, attackers / defenders | 9.0 / 5.4 s (lead 3.6) | 8.5 / 5.5 s (lead 3.0) |
| Domination A, B, C (Blue) | 1.8, 4.8, 8.0 s | the same |
| Ways up to the rack deck | 0 (the stair ended in a booth) | 2 |
| The control house's upper floor on foot | no (a plan chest closed the stair head) | yes |
| Head-glitches onto an objective | 2 | 0 |

(The four old rotations are what they would have been had the deck been
reachable.) The first hill is the crossing, its own twin; the order then
swings between Red's half and Blue's, so the team that lost a hill is the
nearer one to the next but one. Spawns move with the hill between three areas
a side ([spawns.md](spawns.md)), and `godot/tests/map_routes_test.gd` walks a
player from both spawns to every objective and up every stair. Power positions and what answers them:

| Position | Sees | Answered from |
| --- | --- | --- |
| Rack deck | 62% of the first hill, all of flags A and C, 24% of B, 31 to 46% of site A | Its two stairs, one from each side; both control houses' windows; its rail is no cover |
| Control house, over the main road | Its own side's flag (35 to 70%); Blue's sees 34% of site B, 50 m off | Its stair and the office behind; the rack deck |
| Workshop roof deck (Red's: the fire station) | Red's: 81% of site A, the defenders' overwatch | One stair, up from the ground floor; the crate and the tank cover the plant from it |
| Loading-arm berth | Red's: 97% of site B; 8 to 16% of two hills | Both ends of the quay; it is 1.2 m up and open |

**Dressing.** Besides the terminal's own modelled plant, Breakwater places
props from the library (`prop()` in the layout; the scene points kit pieces
at their kit's folder): oil drums on yellow spill pallets (`drums()`), the
chain-link fence kit along the west boundary (`fence_run()`), kit downpipes
with a shoe, hopper head, and scupper on the garage row, the control house,
the workshop, the pump house, and the meter shed (`downpipe()`), flood lights
and isolator boxes over doors, and bins, tyres, jerrycans, gas bottles, a
compressor, a welding cart, a tool chest, a steel rack, and an office desk
(`dressing()`). Pallets are modelled EUR pallets (1.2 x 0.8 m: bottom boards,
nine blocks, stringers, five deck boards in three weathered woods), stacked
with a little turn and shift each. Anything a player could stand behind has a
blocker, so collision stays twinned. In the game, props shorter than 1.3 m
cast no sun shadow (theirs is in the lightmap) and hide beyond 45 m
(`scripts/breakwater.gd`), like the map mesh's detail.

**Interiors and shade.** Every room carries its services (`interiors()`):
galvanised cable trays with drops to the switchgear, distribution boards,
staff lockers and a microwave in the mess, filing cabinets upstairs, a green
pipe header high through both pump rooms to a valve, racks, totes and a
caged work lamp in the workshop and stores. Ceilings carry twin-tube
battens (`batten`) and the rack's canopy eight LED floodlights
(`canopy_flood`), all lit and baked (`light()`), so the canopy and interiors
read as lit spaces in daylight, as a working terminal's do. Each batten
(`lamp_light`) throws most of its light down a 60° cone and keeps only a weak
unshadowed fill for the ceiling round it, so floors pool under the fittings and
walls fall off toward the ceiling with a scallop where the cone meets them (an
80° cone lit a room as evenly as a hemisphere). Painted steel is
paint, not bare metal: the Breakwater looks keep paint dielectric (metallic
paint lost its diffuse light in baked shade with no reflection probes), and
roof undersides are off-white liner panels (`soffit`). The control house is fitted
out (`fit_out`): painted dados with a dark rail (grey in the switch room, the
side's colour elsewhere), and suspended ceilings of mineral tiles a shade apart
on a T-bar grid upstairs and in the mess; the workshop and the pump house have
yellow walkways and keep-clear boxes painted on their floors. All of it is in
the plaster and paint materials those rooms already draw.

**Beyond the boundary** (`backdrops()`, the `far` chunk) the land is laid in
parts that never overlap, each with Red's twin: the landside west of the gate
(the access road with its markings and footway, a lorry park with waiting
tankers, a car park, the terminal office, a canteen, a weighbridge hut, the
depot workshop and fire station, light masts, dry-grass verges, and the quay
face along the basin) and the main tank farm south of the map (bunded
compounds with gravel floors, big tanks, roads, and pipe tracks on sleepers),
whose twin runs on east of Blue's basin. The far chunk casts no shadows, so
far tanks, sheds and bund walls get a fake sun shadow: a multiply stain swept
north by the sun (`far_shadow_box`, `far_shadow_round`). The far geometry is
split into one mesh per quadrant (`far_nw` ... `far_se`) so each culls on its
own, and its fine detail (`far_*_detail`: rails, marks, fittings) stops
drawing beyond 90 m; one far mesh drawn whole cost about 0.4 ms on Medium.
Models placed out there (the lorry park's tankers, the cars, the light masts,
the quays' bollards) are built coarser (`FarModel` in
`tools/build_breakwater_city.py`): half the sides on round parts, one
subdivision level, and none of the fittings too small to see past 40 m. The
moored ship keeps its full detail.

**Built with:** the shared generator kit first written for Slamcity, a cut
map: the primitives in `tools/slamcity_layout.py`, the models in
`tools/slamcity_models.py`, the mesh builder in `tools/build_slamcity_city.py`,
the looks in `tools/world_looks.py`, and the chain-link pattern from
`tools/build_slamcity_signs.py`. They keep their names because Breakwater's
mesh hash covers their bytes. `tools/breakwater_layout.py` describes the map;
`tools/breakwater_models.py` models the terminal (storage tanks with
staggered plate welds, anchor chairs, flanged nozzles, gate valves, foam
chambers, spiral stairs with continuous rails, and cone roofs of lapped
plates with a guardrail, the stair-head landing, a walkway to the gauging
platform, the gauge hatch, a pressure-vacuum valve, a free vent and a bolted
manhole; pipe racks, loading arms, the additive skid and manifold, the moored
product tanker's hull, deck, catwalk, manifold and hose crane, and the far
tank farm). Two models have their own modules: the road tanker
(`tools/breakwater_tanker.py`: a 6x2 rigid fuel tanker with a day cab whose
glass shows its dash, wheel and seats, a bumper with projector headlamps and
DRLs, the class II, IV, V and VI mirrors, steps, grab rails and a beacon bar;
frame rails, leaf-sprung front axle, air-sprung rear axles, a D-section fuel
tank, AdBlue tank, air tanks and battery box; ten-stud disc wheels with hand
holes; an elliptical barrel on saddles with baffle bands, rollover rails,
domed manlids with vents, red contour tape, the API coupler cabinet, hose
tubes, ADR extinguisher boxes, rear underrun with ECE 70 plates; built
coarser for the lorry park, its glass opaque there) and the ship's aft house
(`tools/breakwater_ship.py`: four accommodation tiers with framed windows,
doors on coamings, open decks with railings, inclined ladders and life
rings; the wheelhouse's raked windows under a visor and wings behind
bulwarks with their navigation lights; the monkey island's radar mast,
satellite domes, horn and whip aerials; the funnel's band, louvres and
ladder; the freefall lifeboat on its ramp, the rescue boat under its davit
crane, and liferaft canisters). The rooms' kit is in `tools/breakwater_furniture.py` (task chairs, desk setups with monitors, keyboards and phones, a printer, a plan chest, a kitchenette with its fridge, sink, cupboards, kettle and coffee machine, wall TVs, first-aid and eyewash stations, framed notices, a pillar drill, bench grinder, parts washer, pallet truck, drum trolley and spill kit), merged into the rooms' meshes like every procedural model, so it adds triangles but no draw calls. The far tank farm's tanks are plated in courses a shade apart with their rails, stair, vents and wind girder. The tankers' polished barrels
(`shaders/polished_alu.gdshader`) reflect a panorama baked from the map
(`tools/breakwater_reflection.py`). `tools/build_breakwater_city.py` builds
`godot/assets/maps/breakwater/city.gltf` in Blender;
`tools/build_breakwater.py` writes the scene and refuses a layout that fails
`tools/breakwater_checks.py` (also run in CI by
`tools/test_breakwater_layout.py`).

```sh
blender -b --python tools/build_breakwater_city.py
python3 tools/build_breakwater.py
tools/bake_lightmaps.sh res://scenes/breakwater.tscn
MINIMAPS=breakwater godot --headless --path godot --script res://tools/build_minimaps.gd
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
