# Maps

Every shipped map: its layout, the modes it carries, its look, and how it is
built. How we lay maps out, and what we learned from real Call of Duty maps,
is in [map-design.md](map-design.md). How a scene marks its spawns and
objectives is under "Map markers" there.

| Map | Scene | Server key | Modes in the menu | Built from |
| --- | --- | --- | --- | --- |
| Breakwater | `scenes/breakwater.tscn` | `breakwater` | TDM, FFA, Gun Game, CTF, Domination, Hardpoint, Search and Destroy, Free Roam | `tools/breakwater_layout.py` |
| Warehouse | `scenes/warehouse.tscn` | `warehouse` | Zombies (its own title-screen page) | The restored factory scene; Zombies layout by `tools/warehouse_zombies_layout.py` |
| Testing Area | `scenes/main.tscn` | `arena` | Its own title-screen item, and the Map row of every match setup but Search and Destroy | `map_testing_area` in `tools/gear_models.py` |

Breakwater is the one multiplayer map. The match setup's map row
(`MAPS` in `godot/scripts/tdm_setup.gd`) offers it and the Testing Area,
Breakwater first; Search and Destroy, which needs marked sites, is played on
Breakwater with no map row, and Free Roam loads Breakwater straight from the
title screen. A dedicated server takes `--map breakwater|arena`
(`godot/scripts/net/bootstrap.gd`), Breakwater by default. Every map has a
minimap (`godot/assets/minimaps/`).

## Warehouse

The Zombies map: a corrugated-box plant at night. The hall's north half is
production (machine lines, the ink room, a catwalk), its south half stock
(pallet racking, the pick mezzanine, a breach in the roof over the paper-roll
stockpile), with the two-storey shift office in the north-east corner. Outside
are the Field (an overgrown lot north and west), the substation pad behind the
office (walled off: where the start room's zombies come from), and the docks,
a truck apron 1.25 m below the hall with two trailers backed into its bays.

For Zombies the plant is split into five zones by pallet walls and doors at
rising prices: the start in the shift office, Production, the Stock Hall, the
Docks, and the Field. [zombies.md](zombies.md#warehouse) has the plan, the
prices, and where every machine stands.

**Built with:** the shell (walls, floors, roofs) is Cyclops blocks (the
`cyclops_level_builder` plugin must be enabled for them to show in the editor
and in a bake); the factory is the restored photo pass. The Zombies layout,
its night lights, and the start room's window openings in the north wall are
written by `tools/warehouse_zombies_layout.py`:

```sh
python3 tools/warehouse_zombies_layout.py
python3 tools/warehouse_dressing_fixes.py
python3 tools/warehouse_occluders.py
uv run tools/warehouse_burn_masks.py
tools/bake_lightmaps.sh res://scenes/warehouse.tscn
godot --headless --path godot --script res://tests/zombies_layout_test.gd
```

**Look.** Night, burning: a procedural night sky (`shaders/night_sky.gdshader`)
over a burning town on the horizon strip (`tools/build_horizon.py --map warehouse`,
`tools/horizon_burning_town.py`: an industrial estate, houses, the town and the
city on its ridge, rendered at night lit by their own fires, with leaning smoke
columns; the fires' emission is a second strip the sky adds so they bloom), baked moonlight and firelight
(both static lights in the bake, shadows and all), fog and volumetric haze,
a few sodium night lamps and the work lights' floods in the bake, and the
high-bays the power switch brings on ([zombies.md](zombies.md#night-and-apocalyptic-fire)).
The slab and tilt-up walls keep their shaders
(`shaders/warehouse_floor.gdshader`, `shaders/warehouse_tiltup.gdshader`; the
walls' spalls and cracks draw on High only). The same shader draws the shift
office's and the maintenance room's walls as painted steel sandwich panels
(`materials/warehouse/panel_white.tres`): aged off-white paint over a
CC0 painted-metal scan, shallow micro-ribs every 20 cm in the normal map with
dirt along their roots, boot and pallet scuffs at the foot, the floor's soot
climbing them above the start room's barrel, and a smoke band under the
office's top (they were flat pale boxes). The hall's slab carries the fire's
aftermath everywhere, not just round the fires: a patchy film of settled soot
(`burn_film`) and pale ash drifted where the dust banks (`ash_drifts`).

![Before (left) and after, Medium (top) and High: the shift office's walls](media/warehouse-office-walls-before-after.jpg)

![Before (left) and after, Medium: the start room's slab and Production's aisle](media/warehouse-floor-before-after.jpg) `tools/warehouse_occluders.py`
turns the shell's solid walls into occluders, so the yards and the hall hide
each other. `tools/warehouse_dressing_fixes.py` repairs the photo pass's
dressing that met nothing: it brings the conduit drops down the walls onto
disconnect boxes (they used to stop in the air) and drops the threaded rods
that hung from the deck with nothing on them.

![Before (left) and after, Medium: the burning town past the Field fence and from both ends of the docks](media/warehouse-skyline-before-after.jpg)

The rubble is modelled broken concrete (`tools/warehouse_rubble.py`, Blender):
each chunk a dense rounded block broken by four to seven fracture planes and
roughened only on its broken faces, smooth-shaded and split at the arrises,
in the repository's CC0 concrete, gravel, plaster and foil scans with dust on
its upper faces and grime and soot under it in vertex colour
(`materials/warehouse/rubble/`). It rebuilds the debris thrown round the hall
(`rubble_scatter`, whose meshes `tools/warehouse_rubble_meshes.gd` and
`tools/warehouse_rubble_apply.py` put back into the scene's scatter
multimeshes), the roofing heaped under the breach (`rubble_pile`, on its
old dust bed), and the sooted lump `scripts/warehouse_apocalypse.gd` scatters
round the fires (`charred_debris_chunk`); they had been flat-coloured,
flat-shaded 20-sided balls.

The carton and sheet stacks and their pallets are worn per stack
(`shaders/warehouse_carton.gdshader`, mapped in through each stack's import
settings): from a hash of the stack's position each gets its own shade and
age, dust and ash on its top, soot heavier the higher it stood, on about
half a damp band and a brown tide line where floor water was drawn up, and
one of four freight labels (`textures/label_atlas_albedo.png`,
`tools/warehouse_carton_labels.py`), or none, torn away. The Field's broken
tilt-up panels wear the hall walls' own shader (`materials/warehouse/tiltup_stub.tres`),
so they carry the same cast face, inserts, streaks and soot from the fires
round them instead of a smooth pale cream that read pink in the firelight.

The hero machines (the flexo lines, the die cutter and its feed, the folder
gluer, the strappers, the stretch wrapper, the inspection bank, the auxiliary
station) and the orange pallet racks are rebuilt by
`tools/warehouse_machines.py` (Blender 4.5; it bakes on a CUDA card when there
is one) from the photo pass's clean models: drive motors and gearboxes, cable
trays, filter-regulators, flex conduit, a pulled access panel with its wiring
out, board dumped on top, and pallets of banded sheet on the racks in place of
the curved formers. Each is unwrapped into its own atlas and baked in Cycles
with chipped edges, crevice grime, rust and water runs (broken into streaks
a metre or so long: run the full height of a face, they read as a stretched
texture), ash on every upward
face, smoke soot by height and burn, and rounded edges in the normal map, into
one material (`assets/props/warehouse_photo/baked/`):

```sh
blender -b --python tools/warehouse_machines.py [-- name ...]
```

![Before (left) and after, High: the racks' pallets of sheet, the die cutter and the flexo line sooted and worn](media/warehouse-machines-before-after.jpg)

A machine's bare flank gets guard doors (`guard_doors`, listed per machine as
`guards`): bolted sheet doors with their gaps, hinges, a latch and key lock,
a louvred vent on every other door, warning and ID plates, corner bolts and a
kick rail, all baked with the rest. The die cutter's back (a 7.5 m blank
panel) and its feed end (the post plate the production aisle looks at) were
flat faces with nothing on them; as on a real die cutter's drive side, they
are now its guarding.

![Before (left) and after, Medium: the die cutter's feed end from the production aisle, and its back](media/warehouse-die-cutter-guards-before-after.jpg)

The same bake, without the machine kit, wears the walkthrough trailers, the
blue container, the crashed delivery truck, the truck through the wall, the
six paper-roll stacks, and the Field's box truck (from the photo pass's
flat-colour `delivery_truck.glb`, written out as `delivery_truck.gltf`; it was
the one white, untextured box left on the map), heavily sooted by the Field's
fires.

All twelve rack runs share one model, so they carried the same loads at the
same heights with the same label in the same place. The bake tags each load's
parts in its vertex colour (the part, the load's number, the height above its
pallet), and `shaders/warehouse_rack.gdshader` varies every load on every rack
from a hash of that and the rack's position: the stack squashed to its own
height, kraft lighter or darker or grey chipboard, a white-lined cap board on
a few, white or black straps, the label yellowed, sooted or torn away, a damp
band and tide line at the foot of some, soot by height. No textures beyond the
bake.

![Before (left) and after, Medium: the Field's box truck past the fence, and a rack run in the Stock Hall](media/warehouse-truck-racks-before-after.jpg)

The two pallet stacks beside the breach, under the pick mezzanine's deck, faced
away from every fire and read as black voids; a small bake-only fill
(`ZombiesLayout/BakedFireLights/BakedBreachStackFill`, firelight thrown back
off the slab) lifts them to dark kraft without changing the floor's light
levels round the breach. It bakes its direct light, with shadows
(`light_bake_mode` static): in the default dynamic mode a bake light leaves
only its bounce in the lightmap, and the tall stack nearest the breach
stayed near black.

![Before (left) and after, High: the tall stack by the breach](media/warehouse-breach-stack-fill-before-after.jpg)

Two more bake-only fills of the same kind: `BakedMezzStackFill` lifts the
bowed stacks under the mezzanine on the side the player sees from the
stairs (warm, firelight off the slab), and `BakedFeedSideFill` is the
moonlit aisle's floor bouncing onto the die cutter's guard doors (cool),
which read as a near-black brown panel. The Field's bare ground (worn soil,
tracks and gravel in `shaders/warehouse_field.gdshader`) is only a little
brighter than the dead grass round it: at twice its albedo the patches under
the weeds read as pale grey slabs under the moon.

![Before (left) and after, Medium: the die cutter's side, the die-cut feed, the flexo line, and the stacks by the breach](media/warehouse-machine-runs-before-after.jpg)

The paper-roll stacks unwrap one island a face (`unwrap="faces"`): Smart UV
Project packed their sides into thin strips in a quarter of the atlas, and
they smeared vertically.

![Before (left) and after, Medium: the start room's paper rolls](media/warehouse-roll-stacks-before-after.jpg) The tilt-up walls' shader streaks them with rain from
the roof line, blackens their heads where smoke poured out under the roof's
edge, and grimes their feet.

![Before (left) and after, Medium: the trailers and walls past the Field fence, the start room's paper rolls, the hall from the Field](media/warehouse-wear-before-after.jpg)

![Before (left) and after: the start room's conduit drops onto disconnect boxes, the Field's dried weeds, the deck's empty hanger rods gone](media/warehouse-fixes-before-after.jpg) `scripts/warehouse.gd` must leave the scene alone when a tool
re-saves it (the bake's first step does): it checks the
`keep_baked_lights` meta, as `scripts/baked_lights.gd` does.

## Breakwater

![Breakwater from above, the control house over the main road, a tanker under the loading rack, the quay, the rack's deck, and the tank farm](media/breakwater.jpg)

A coastal fuel terminal on a mole between two harbour basins, in late-morning
sun. 84 x 74 m, in the Black Ops 2 three-lane tradition: compact loops round a
central landmark (Raid, Standoff, Slums). The plan is
`tools/map_blockout/breakwater_2026_11.py`.

- **Spawns.** Blue (team 0) at the truck gate on the west edge, Red (team 1)
  at the east gate; 20 spawn points per team, from the gate yard out to the
  gate road, the gate lane, and the ground floors of the nearest buildings.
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
  tank farm), the drum store, and the pump shed.
- **Balance.** Red's half is Blue's turned 180 degrees, dressed differently:
  the control house is the laboratory, the workshop the fire station.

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

- **Capture the Flag:** each flag in its gate yard, by the gatehouse at the
  main road's mouth.
- **Domination:** A and C on each team's main road, B in the crossing under
  the rack's deck (3 m circle).
- **Hardpoint:** Loading Rack, Pump House, Rack Deck (a floor up), Fire Pumps.
- **Search and Destroy:** A in the pump house's east room on the north route,
  B on Red's quay by the containers on the south route.
- **Bots** follow three lanes: North, Middle, South.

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
where players try movement and weapons offline: an armoury line of weapon
benches to pick guns from, target dummies, printed cardboard silhouettes and
steel plates swinging on chains in front of a HESCO-type backstop along the
east wall, a lined culvert to crawl through, a platform of HESCO-type
bastions with a steel ramp, two block walls for tall cover, and a control
tower with a ladder. Only offline, `T` refills all ammo here.

- **Spawns.** None are authored, so a server lines the teams up round the
  player start, 14 m apart, and CTF and Domination fall back to points worked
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
The perimeter wall's panels have their own shader (`shaders/range_wall.gdshader`,
after Warehouse's tilt-up panels without their damage pass): every 4 m panel
between the posts is its own casting with its own patch of the concrete scan,
with a grid of lifting-insert pockets (some weeping rust), rain streaks down
from the coping on some panels, grime and a damp band with a salt line at the
foot, and sand banked against it where the floor's masks drift it. Behind the
targets, the east wall's inner face is pocked by rounds that missed, densest
round the target and steel heights, under a grey haze of lead and dust. The
sandbags are slumped and
squarer, with the folded end tucked under; the culvert is darker, weathered
concrete. The floor is drawn by its own shader (`shaders/range_floor.gdshader`,
after Warehouse's slab): every 4 m slab is its own pour with its own patch of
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
