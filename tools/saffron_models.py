"""Saffron's models: importing this module registers every one as
`saf_<name>` in slamcity_models.MODELS, for a builder to place.

Using them in a map builder (runs inside Blender):

    import world_looks as W, saffron_looks as SL
    W.SLAMCITY_LOOKS = SL.LOOKS          # before importing build_slamcity_city
    import build_slamcity_city as B, slamcity_models as M
    import saffron_models                # registers saf_...
    model = M.Model(B.part_geo)
    M.MODELS["saf_window"](model, w=1.0, h=1.5, state="ajar", seed=7)

- `model.main` casts shadows and takes the lightmap; `model.detail` is small
  stuff that does neither and may fade out at 45 m. A model with
  `coarse = True` (see FarModel) builds the far version.
- Colour is already baked into every vertex: a builder keeps a piece's own
  colour and calls its look's default only when it has none.
- Four kinds of material are Saffron's own (cloth, leaf cards, decals, wall
  stains): subclass B.Materials as tools/saffron_studio.py does, asking
  `SL.resolve_special(look)` first and `SL.special_material(name)` before the
  shared `_material`. The `stain` look multiplies what is behind it; it is
  always in `detail` and must stay out of the lightmap and the shadow proxy.
- `SL.SEE_THROUGH` looks let light through: leave them out of the shadow
  proxy. `SL.SHADOW_ONLY` pieces go only into it (a palm's crown as a few
  solid blades instead of its cards).
- Pass a different `seed` to each instance.

Origins. Things that stand: on the ground at the footprint's centre, front to
+z. Things on walls: on the wall's outer face, the wall behind (-z). Things in
a hole (window, door, arch, shopfront, roll_shutter): the bottom centre of a
rectangular hole on the wall's outer face, the reveal running back by `depth`,
so the hole in the wall must be at least that deep. facade and house_front:
street face at z = 0, `depth` thick; keep solid walls behind z = -depth and
collide at z = 0.

To look at them: `blender -b --python tools/saffron_studio.py -- OUT [--only a,b]`,
then godot/tests/capture_saffron_models.gd. Without --only the studio also
rewrites the catalogue below.

<catalogue>
arch(kind='horseshoe_pointed', w=2.0, h=3.0, depth=0.4, top=None, look='pl_sand', ring=0.3, stones='ablaq', jambs=True, both=False, tiles=False, seed=0)
    An arch set in a rectangular hole `w` x `top` (default just over its crown): the wall over it, its reveal, and its ring of stones.
    Size 2.8 x 3.3 x 0.5 m (first sample). Triangles 742-1325, far 150-409. Collide: its two jambs.

window(w=1.0, h=1.5, depth=0.25, kind='flat', style='louvre', state='ajar', color=None, look='pl_sand', surround='stone', grille=None, sill=True, hood=False, back=True, stones='plain', seed=0)
    A window in a hole `w` x `h`: reveal, sill, lintel or arch, frame, and two shutter leaves. `state`: closed, ajar, open (folded back on the wall), broken (a leaf hanging, slats gone), or none. `grille`: bars, belly, or lattice. `back` closes the hole with a dark room and a pane; leave it off where a player shoots through.
    Size 1.4 x 2.5 x 0.4 m (first sample). Triangles 904-1576, far 188-348. Collide: none: the wall, or a clip across the hole.

door(w=1.2, h=2.3, depth=0.3, kind='flat', style='panel', state='closed', color=None, look='pl_sand', surround='stone', double=None, step=True, back=True, stones='plain', seed=0)
    A door in a hole `w` x `h`: `style` panel, studded (nail-studded leaves with a wicket and ring knockers), plank, or steel; `state` closed, ajar, open (leaves back against the reveal, the way clear), or off (one leaf down). `back` darkens the room behind a shut door.
    Size 2.5 x 3.2 x 0.5 m (first sample). Triangles 416-4433, far 80-196. Collide: a box across the hole; open or off: the step only.

roll_shutter(w=2.6, h=2.7, depth=0.25, state='closed', color='st_shutter', look='pl_sand', surround='plaster', back=True, stones='plain', seed=0)
    A shop's steel roller shutter in a hole `w` x `h`: `state` closed, half (a third down: walk under it), low (waist high off the ground), open (rolled up), bent (rammed in and torn at one side).
    Size 2.6 x 2.7 x 0.3 m (first sample). Triangles 439-2078, far 90-230. Collide: closed, bent: a box across the hole; half: none; low: a box from 1.15 m up.

shopfront(w=3.4, h=2.8, depth=0.35, color=None, look='pl_sand', door_at='left', state='smashed', back=True, seed=0)
    A small shop's timber front in a hole `w` x `h`: stall riser, plate window with a transom, a glazed door (open, the way clear), and a fascia. `state`: glazed, or smashed (shards left in the frame).
    Size 3.7 x 3.0 x 1.2 m (first sample). Triangles 988-1010, far 322-344. Collide: riser 0.65 m high; glass if glazed.

mashrabiya(w=2.2, h=2.7, d=0.85, color='tb_walnut', roof=True, seed=0)
    A carved timber oriel over the street: turned-lattice screens, an arcaded middle, a panelled belly on carved brackets, and a fretted eave. Origin on the wall at the floor's height; brackets hang 0.75 m below.
    Size 2.7 x 3.8 x 1.2 m (first sample). Triangles 5198-7534, far 639-847. Collide: a box.

iron_balcony(w=2.0, d=0.8, color='st_iron', slab_look='stone_pale', rail=1.0, clutter=True, seed=0)
    An open iron balcony: a stone slab on scrolled brackets and a railing with twisted bars and C-scrolls. Origin on the wall at the slab's top.
    Size 2.0 x 2.4 x 0.8 m (first sample). Triangles 2330-2330, far 440-440. Collide: slab and three rail boxes 1 m high.

cornice(length=4.0, profile='cornice', look='stone_pale', dentils=False, tiles=False, seed=0)
    A moulded course along x, its back on the wall: `profile` string, cornice, cavetto, or coping; optional dentil blocks and a tile band.
    Size 4.0 x 1.0 x 0.3 m (first sample). Triangles 200-572, far 22-54. Collide: none.

parapet(length=4.0, h=0.9, t=0.25, kind='step', look='pl_sand', cap='stone_pale', seed=0)
    A roof-edge wall along x, outer face at z = 0, running back to -t: `kind` plain, step (stepped merlons), crenel, pierced (a lattice of bricks), or wave (scalloped).
    Size 4.0 x 1.4 x 0.3 m (first sample). Triangles 182-1514, far 22-79. Collide: a box to 0.6 h, or whole.

buttress(h=3.2, w=0.7, d=0.6, look='pl_sand', base='fieldstone', seed=0)
    A battered pier against a wall, plaster over a stone foot, its corners broken away.
    Size 0.8 x 3.2 x 0.6 m (first sample). Triangles 220-220, far 136-136. Collide: a box.

vigas(length=4.0, spacing=0.75, out=0.4, rad=0.075, color='tb_dark', seed=0)
    Roof-beam ends poking through a wall along x: round poles, each its own length, with a plaster collar and a rain stain.
    Size 3.4 x 0.6 x 0.5 m (first sample). Triangles 510-510, far 50-50. Collide: none.

rain_spout(kind='timber', out=0.7, seed=0)
    A roof spout: a timber trough, a clay half-pipe, or a stone lip, with the stain it has left down the wall. Origin on the wall at its floor.
    Size 0.3 x 1.7 x 0.8 m (first sample). Triangles 48-218, far 18-56. Collide: none.

brick_patch(w=1.4, h=1.0, look='pl_sand', under='brick_mud', seed=0, m=None)
    A place where the plaster has come off, for a flat wall: centred on its origin. `under`: brick_mud, brick_burnt, or fieldstone.
    Size 1.8 x 1.2 x 0.0 m (first sample). Triangles 180-180, far 96-96. Collide: none.

corner_strip(h=3.0, look='pl_sand', size=0.16, stones=None, seed=0)
    A building's corner, for the outer edge of two walls (-x and -z of the origin): plaster chipped back to brick in bites, or quoins of `stones` (plain, pale, mixed, ablaq, brick). Stands 12 mm proud of both faces.
    Size 0.2 x 3.0 x 0.2 m (first sample). Triangles 180-196, far 0-32. Collide: none.

stairs(w=1.4, rise=3.0, run=4.0, steps=None, look='stone_worn', side='pl_sand', tiles=False, seed=0)
    A solid flight climbing toward -z from the origin (the foot of the first step), each tread hollowed by feet and its nosing chipped.
    Size 1.4 x 3.0 x 4.0 m (first sample). Triangles 432-918, far 112-238. Collide: a ramp.

tile_dado(length=4.0, h=1.2, look='zellige', border='gl_blue', cap=True, broken=0.15, seed=0)
    A band of mosaic along a wall from the ground up, with a row of glazed border tiles, a cap, and places where tiles have dropped off.
    Size 4.0 x 1.3 x 0.0 m (first sample). Triangles 874-874, far 314-314. Collide: none.

column(h=2.4, rad=0.16, style='round', look='stone_pale', seed=0)
    A free-standing column: `style` round, octagon, or twist.
    Size 0.5 x 2.4 x 0.5 m (first sample). Triangles 860-1612, far 274-1032. Collide: a cylinder.

arcade(bays=3, bay=2.4, h=3.7, spring=2.05, depth=0.42, kind='horseshoe_pointed', look='pl_sand', style='round', stones='ablaq', ends=True, tiles=True, two_sided=True, rad=0.15, seed=0)
    A run of arches on columns along x, centred: the caravanserai's court, a gallery, or a shaded street front. Columns stand at every bay line (`ends` puts one at each end); the wall over them is solid to `h`.
    Size 7.7 x 4.3 x 0.6 m (first sample). Triangles 8508-8508, far 1854-1854. Collide: its columns, and a box over the arches.

gate_portal(w=3.0, h=4.0, total_w=6.6, total_h=7.6, depth=1.3, leaves='open', wall=0.45, seed=0)
    The caravanserai's gate: a tall frame standing proud of its wall, a deep niche whose head steps down in tiers of small arches, bands of mosaic, and an arched doorway (`w` x `h`, clear through) with studded leaves. Origin at the threshold's centre on the frame's front face; the doorway's wall is `depth` back and `wall` thick.
    Size 6.7 x 8.7 x 2.0 m (first sample). Triangles 16257-16257, far 4245-4245. Collide: two piers either side of `w`, a box over `h`.

tiled_dome(rad=2.4, tall=2.9, drum=1.3, seed=0, ribs=16, windows=True, look='pl_chalk')
    A glazed dome on a pierced drum, with a brass finial: turquoise tile with a lattice of blue and white, some of it dropped off. Origin at the drum's foot.
    Size 5.2 x 5.2 x 5.2 m (first sample). Triangles 5200-5200, far 1092-1092. Collide: none (roof).

clock_tower(w=2.6, h=13.5, look='pl_sand', accent='pl_terracotta', stopped=(4, 40), seed=0)
    The town's slim clock tower: battered ashlar foot, three stages with arched panels, a stopped clock on each face, an open belfry with a bell, and a small tiled dome. Solid: collide as a box `w` square.
    Size 2.8 x 14.8 x 2.8 m (first sample). Triangles 14294-14294, far 4612-4612. Collide: a box `w` square.

ruined_wall(length=4.0, h=3.2, low=0.7, t=0.4, look='pl_ochre', under='brick_mud', both=True, rubble=True, seed=0)
    The broken end of a wall: full height at -x, stepping down through torn courses to `low` at +x, plaster hanging on in places, reinforcing bars, and a spill of rubble at its foot. Centred; front +z.
    Size 4.2 x 3.3 x 1.5 m (first sample). Triangles 1798-1860, far 635-705. Collide: boxes stepping down.

rubble_pile(w=2.2, d=1.6, h=0.6, look='pl_ochre', under='brick_mud', timbers=True, seed=0)
    A heap of fallen masonry: dust and small stuff underneath, bricks and slabs of plaster on top, a snapped beam or two.
    Size 2.3 x 0.8 x 1.8 m (first sample). Triangles 1666-1666, far 316-316. Collide: a low ramp or none.

wall_skin(w=6.0, h=3.4, holes=(), look='pl_ochre', low=None, low_h=1.0, patches=3, under='brick_mud', depth=0.05, seed=0)
    Weathered plaster for a plain wall: `holes` is [[x, y, w, h], ...] (x the centre, y the bottom) left open. Returns `depth` deep round the edge, so stand it that far off the wall it covers.
    Size 6.0 x 3.4 x 0.1 m (first sample). Triangles 502-502, far 72-72. Collide: none: the wall's own.

facade(w=8.0, h=7.0, openings=(), look='pl_ochre', low=None, low_h=1.1, depth=0.3, patches=3, under='brick_mud', course=(), cap='cornice', parapet=None, vigas=None, corners='plain', stones='plain', seed=0)
    A house front `w` x `h`, its street face at z = 0 and `depth` thick: keep the solid wall behind it at z <= -depth and collide at z = 0. `openings`: [{"type": window|door|roll|shop|arch|hole, "x": centre, "y": bottom, "w", "h", ...that model's own parameters}]; `hole` is left open, its reveal only. `course`: heights of string courses. `cap`: cornice, cavetto, string, or None. `parapet`: a `parapet` kind on top. `vigas`: a height for a row of beam ends. `corners`: plain, chipped, or quoins. `stones`: what its quoins and surrounds are cut from (plain, pale, mixed, ablaq, brick).
    Size 9.1 x 7.9 x 1.3 m (first sample). Triangles 10604-10604, far 1378-1378. Collide: the wall at z = 0 with its openings left out.

house_front(w=8.0, floors=2, ground='mixed', look=None, storey=3.3, depth=0.3, seed=0)
    A house front designed from its seed: a door and shop shutters or barred windows below, shuttered windows, balconies and oriels above, a painted dado, courses, and a roof line. Nothing in it opens: for the walls of blocks nobody enters. Height is `floors` x `storey` + 0.4, plus the parapet.
    Size 8.1 x 7.9 x 1.5 m (first sample). Triangles 5507-7527, far 1742-2148. Collide: a box.

town_house(w=8.0, d=7.0, floors=2, sides='se', ground='mixed', look=None, storey=3.3, roof=True, seed=0)
    A whole house nobody enters, centred on its footprint: a front on each of `sides` (n is -z, s is +z, e is +x, w is -x), plain walls elsewhere, an earth roof behind a parapet, and a stair hut. Collide as a box w x d.
    Size 8.9 x 9.4 x 7.5 m (first sample). Triangles 13109-17556, far 3459-4537. Collide: a box w x d.

canvas_span(length=6.0, width=3.0, colors='saffron', sag=0.45, rise=0.0, tears=1, patches=2, ropes=True, seed=0)
    Canvas strung over a street: `length` along x between two walls, `width` along z, hung by ropes from its corners and middles. Origin at the middle, at the height of its anchors (`rise` lifts the +x end); it sags `sag` below. `colors`: saffron, red, teal, blue, rust, green, sand, plum, patch.
    Size 6.0 x 0.9 x 3.2 m (first sample). Triangles 418-504, far 24-42. Collide: none.

mat_span(length=5.0, width=3.0, holes=3, seed=0)
    Reed mats laid over poles across a street, frayed and slipped, with gaps where light falls through. Origin at the middle, at the poles' height; the poles run along x from wall to wall.
    Size 5.3 x 0.3 x 3.8 m (first sample). Triangles 568-568, far 296-296. Collide: none.

stall(w=2.8, d=1.9, goods='spice', colors='saffron', h=2.15, skirt=None, lamps=True, tears=1, seed=0)
    A market stall: rough posts, a striped canvas roof pitched forward with a cut valance, a counter of `goods` (spice, fruit, bread, pottery, brass, cloth), and things hung from its rail. The counter fills the front 1 m; the keeper stands behind it. Front +z.
    Size 3.4 x 2.6 x 2.4 m (first sample). Triangles 3142-9658, far 612-2760. Collide: a box 0.9 m high over the counter, and its posts.

hanging_rugs(w=3.2, h=2.3, count=3, rail=True, seed=0)
    Rugs hung over a pole against a wall, a rolled pair stood by them. Origin on the wall at the ground; the pole is at `h`, 0.16 m out.
    Size 3.6 x 2.3 x 0.3 m (first sample). Triangles 672-764, far 236-262. Collide: none.

rug_stack(w=1.5, d=1.0, count=7, seed=0)
    Folded rugs in a pile, one laid open over the top, a roll beside it.
    Size 1.5 x 0.5 x 1.3 m (first sample). Triangles 552-552, far 188-188. Collide: a box.

spice_sacks(count=6, cols=3, look='sack', seed=0)
    Open sacks of spice, grain and dried fruit stood in rows, 0.52 m apart.
    Size 1.6 x 0.7 x 1.0 m (first sample). Triangles 1662-1662, far 792-792. Collide: a box.

fruit_crates(stacks=3, high=3, spill=True, seed=0)
    Slatted crates in stacks along x, the top ones full of fruit, some of it rolled out on the ground.
    Size 2.3 x 0.8 x 1.1 m (first sample). Triangles 4070-4070, far 90-90. Collide: a box.

pottery(w=2.0, d=0.9, count=11, seed=0)
    Jars, amphorae, tagines and stacked bowls set out on the ground.
    Size 1.5 x 0.5 x 0.6 m (first sample). Triangles 1204-1204, far 574-574. Collide: a box.

lamp_string(length=5.0, count=7, sag=0.5, kind='lamps', seed=0)
    A cable slung between two walls along x, hung with brass lamps or (`kind` "bulbs") bare bulbs. Origin at the middle, at the anchors' height.
    Size 5.0 x 1.1 x 0.3 m (first sample). Triangles 858-1176, far 0-380. Collide: none.

clothes_rail(w=1.7, h=1.65, count=14, seed=0)
    A steel rail on feet, packed with robes and shirts on hangers.
    Size 1.7 x 1.7 x 0.5 m (first sample). Triangles 716-716, far 376-376. Collide: a box.

baskets(count=5, seed=0)
    Woven baskets: stacked, nested, and one on its side.
    Size 2.4 x 0.5 x 1.0 m (first sample). Triangles 2100-2100, far 721-721. Collide: a box.

scales(seed=0)
    A brass balance on its stand, weights beside it: for a counter.
    Size 0.7 x 0.4 x 0.2 m (first sample). Triangles 748-748, far 386-386. Collide: none.

handcart(load='sacks', seed=0)
    A two-wheeled market barrow, 1.9 m with its shafts, resting on its leg; `load`: sacks, crates, rugs, or None. Shafts toward -x.
    Size 2.0 x 1.2 x 1.8 m (first sample). Triangles 2352-2492, far 940-1082. Collide: a box.

folded_trestle(seed=0)
    A stall packed up: trestles, planks and a rolled canvas leaning on a wall. Origin on the wall at the ground.
    Size 1.9 x 2.4 x 0.6 m (first sample). Triangles 676-676, far 182-182. Collide: a box.

flour_sacks(count=9, seed=0)
    Filled sacks thrown in a pile, one split and spilling.
    Size 1.5 x 0.8 x 1.2 m (first sample). Triangles 1428-1428, far 630-630. Collide: a box.

tea_corner(stools=3, seed=0)
    A low brass tray table with a teapot and glasses, leather poufs and stools round it.
    Size 1.6 x 0.7 x 2.1 m (first sample). Triangles 866-866, far 372-372. Collide: a box.

saloon(state='taxi', color=None, wheels=True, length=4.25, seed=0)
    A boxy old four-door saloon, `length` x 1.7 x 1.45 m (4.7 is roomy, 4.0 a runabout). `state`: taxi (saffron with white doors' band, a roof sign), parked, dusty (flat tyre, a window gone), burnt (rust and ash, no glass or tyres, the bonnet up), or barricade (burnt, with tyres, crates, bags and a bed frame heaped on it to 2.3 m).
    Size 2.0 x 1.7 x 4.3 m (first sample). Triangles 5570-11258, far 1788-4288. Collide: a box.

van(color=None, sign='van_name', doors='closed', rack=True, length=4.05, seed=0)
    A forward-control delivery van, `length` x 1.9 x 2.25 m, its panel sides lettered (`sign`: a picture name, or None), a roof rack on top. `doors`: closed, or open (the rear pair swung back on a load of crates).
    Size 2.3 x 2.4 x 4.1 m (first sample). Triangles 7314-7410, far 2208-2268. Collide: a box.

coach(color='vp_turq', upper='vp_cream', stripe='vp_orange', door='open', load=True, names=('coach_name', 'coach_latin'), length=10.2, seed=0)
    An old country coach, `length` x 2.45 x 3.0 m (3.6 with its load), `upper` over `color`, `names` lettered low and high on its sides, rounded at the corners; its door stands open on the -x side by the front; seats down both sides within, bags roped on the roof.
    Size 3.3 x 3.5 x 10.4 m (first sample). Triangles 11144-16536, far 3766-4244. Collide: a box.

bus_wreck(seed=0)
    The back 4 m of a burnt-out coach, 2.5 wide, 2.5 high, down on its rims: open and torn at +z, no glass, seat frames and ash inside.
    Size 3.4 x 2.7 x 4.7 m (first sample). Triangles 4212-4212, far 1520-1520. Collide: a box.

flatbed(color='vp_blue', load='crates', sides=True, seed=0)
    A small flatbed lorry, 5.2 x 2.1 x 2.05 m: cab, chassis, a plank bed with drop sides. `load`: crates, sacks, or None.
    Size 2.3 x 2.0 x 5.3 m (first sample). Triangles 7876-9624, far 2580-3408. Collide: a box.

lorry(color='vp_green', top='tilt', seed=0)
    The flatbed's big sister, 6.5 x 2.4 x 2.8 m: `top` "tilt" (a sand canvas over hoops, the back flap rolled) or "tank" (an oval fuel tank).
    Size 2.6 x 2.7 x 6.7 m (first sample). Triangles 8930-9056, far 3253-3452. Collide: a box.

overturned_truck(color='vp_green', length=4.4, seed=0)
    The same lorry thrown on its side across a road: `length` long (z), 2.1 high, 2.1 wide, its load of sacks burst out over the ground on +x.
    Size 3.9 x 2.3 x 4.8 m (first sample). Triangles 8958-8958, far 3120-3120. Collide: a box.

scooter(color=None, box_on=True, seed=0)
    A step-through motor scooter on its stand, 1.75 m long: leg shield, humped tail over the engine, a delivery box behind the seat.
    Size 0.7 x 1.2 x 1.9 m (first sample). Triangles 2722-2722, far 1158-1158. Collide: a box.

donkey_cart(load='hay', seed=0)
    A two-wheeled farm cart, 3.2 m with its shafts (toward +z), tipped down on them; `load`: hay, sacks, pots, or None.
    Size 1.6 x 1.5 x 3.2 m (first sample). Triangles 2064-3356, far 764-1308. Collide: a box.
</catalogue>
"""

from __future__ import annotations

import inspect
from pathlib import Path

import saffron_arch  # noqa: F401
import saffron_houses  # noqa: F401
import saffron_souk  # noqa: F401
import saffron_vehicles  # noqa: F401
import slamcity_models as SM

SAMPLES: dict[str, list[dict]] = {
    "arch": [{"kind": "horseshoe_pointed", "w": 2.0, "h": 2.9}, {"kind": "pointed", "w": 1.6, "h": 2.6, "stones": "plain", "seed": 1},
             {"kind": "round", "w": 1.8, "h": 2.4, "stones": "brick", "seed": 2, "look": "pl_blue"}, {"kind": "multifoil", "w": 2.4, "h": 3.0, "top": 3.9, "seed": 3, "tiles": True}],
    "window": [{"state": "ajar", "color": "tb_turquoise"}, {"kind": "horseshoe_pointed", "w": 0.9, "h": 1.6, "state": "closed", "color": "tb_blue", "seed": 1},
               {"state": "broken", "color": "tb_green", "seed": 2, "surround": "timber"}, {"state": "open", "style": "board", "color": "tb_deepblue", "surround": "band", "seed": 3},
               {"state": "none", "grille": "belly", "kind": "flat", "seed": 4, "surround": "tile"}, {"state": "open", "style": "panel", "grille": "lattice", "hood": True, "seed": 5}],
    "door": [{"style": "studded", "kind": "horseshoe_pointed", "w": 1.8, "h": 2.9, "color": "tb_turquoise"}, {"style": "panel", "color": "tb_blue", "seed": 1, "state": "ajar", "w": 1.5},
             {"style": "plank", "color": "tb_grey", "seed": 2, "surround": "timber", "state": "closed"}, {"style": "steel", "color": "st_green", "seed": 3, "surround": "band"},
             {"style": "studded", "state": "open", "w": 1.6, "h": 2.6, "surround": "tile", "seed": 4, "color": "tb_deepblue"}],
    "roll_shutter": [{"state": "closed"}, {"state": "half", "color": "st_shutter_blue", "seed": 1}, {"state": "bent", "color": "st_shutter_green", "seed": 2, "surround": "stone"}, {"state": "low", "seed": 3}],
    "shopfront": [{"color": "tb_turquoise"}, {"color": "tb_red", "state": "glazed", "door_at": "right", "seed": 1}],
    "mashrabiya": [{}, {"w": 1.5, "h": 2.5, "d": 0.7, "color": "tb_turquoise", "seed": 1}],
    "iron_balcony": [{}],
    "cornice": [{"dentils": True, "tiles": True}, {"profile": "cavetto", "seed": 1}, {"profile": "string", "seed": 2}],
    "parapet": [{"kind": "step"}, {"kind": "crenel", "seed": 1}, {"kind": "pierced", "seed": 2, "look": "pl_chalk"}, {"kind": "wave", "seed": 3}],
    "buttress": [{}], "vigas": [{}], "rain_spout": [{}, {"kind": "clay", "seed": 1}, {"kind": "stone", "seed": 2}],
    "brick_patch": [{}, {"under": "fieldstone", "w": 2.0, "seed": 1, "look": "pl_blue"}], "corner_strip": [{}, {"stones": "mixed", "seed": 1}],
    "stairs": [{}, {"tiles": True, "rise": 1.5, "run": 2.4, "seed": 1}], "tile_dado": [{}],
    "column": [{}, {"style": "twist", "seed": 1}, {"style": "octagon", "seed": 2, "rad": 0.2}],
    "arcade": [{}], "gate_portal": [{}], "tiled_dome": [{}], "clock_tower": [{}], "ruined_wall": [{}, {"under": "fieldstone", "look": "pl_blue", "seed": 1}], "rubble_pile": [{}],
    "wall_skin": [{"holes": [[1.0, 0.0, 1.4, 2.3]], "low": "pl_blue"}],
    "facade": [{"w": 9.0, "h": 7.0, "openings": [{"type": "shop", "x": -2.6, "y": 0, "w": 3.2, "h": 2.8}, {"type": "arch", "x": 1.4, "y": 0, "w": 2.0, "h": 2.9},
                {"type": "window", "x": -2.6, "y": 4.2, "w": 1.0, "h": 1.5}, {"type": "window", "x": 1.4, "y": 4.2, "w": 1.0, "h": 1.5, "state": "open", "kind": "horseshoe_pointed"}],
                "course": [3.3], "parapet": "step", "corners": "quoins", "stones": "mixed", "low": "pl_terracotta"}],
    "house_front": [{"seed": i, "w": 8.0 + i % 3} for i in range(6)],
    "canvas_span": [{}, {"colors": "red", "length": 5.0, "seed": 1, "sag": 0.6}, {"colors": "patch", "seed": 2, "width": 2.4}, {"colors": "teal", "seed": 3, "rise": 0.5}],
    "mat_span": [{}], "stall": [{"goods": g, "colors": c, "seed": i} for i, (g, c) in enumerate((("spice", "saffron"), ("fruit", "red"), ("pottery", "sand"), ("brass", "teal"), ("cloth", "blue"), ("bread", "green")))],
    "hanging_rugs": [{}, {"count": 2, "w": 2.4, "seed": 1}], "rug_stack": [{}], "spice_sacks": [{}], "fruit_crates": [{}], "pottery": [{}],
    "lamp_string": [{}, {"kind": "bulbs", "count": 12, "seed": 1}], "clothes_rail": [{}], "baskets": [{}], "scales": [{}], "handcart": [{}, {"load": "rugs", "seed": 1}],
    "folded_trestle": [{}], "flour_sacks": [{}], "tea_corner": [{}],
    "saloon": [{}, {"state": "parked", "color": "vp_turq", "seed": 1}, {"state": "dusty", "seed": 2}, {"state": "burnt", "seed": 3}, {"state": "barricade", "length": 3.9, "seed": 4}], "van": [{}, {"doors": "open", "color": "vp_blue", "sign": None, "seed": 1}],
    "coach": [{}, {"length": 8.0, "color": "vp_taxi", "upper": "vp_taxi", "stripe": "vp_white", "names": [None, "sign_school"], "load": False, "seed": 2}], "bus_wreck": [{}], "lorry": [{}, {"top": "tank", "color": "vp_red", "seed": 1}], "flatbed": [{}, {"load": "sacks", "color": "vp_red", "seed": 1}], "overturned_truck": [{}], "scooter": [{"color": "vp_turq"}, {"color": "vp_red", "seed": 1}],
    "donkey_cart": [{}, {"load": "pots", "seed": 1}],
    "town_house": [{"seed": 1}, {"seed": 2, "floors": 3, "w": 6, "d": 6}],
}


# How to collide each model, where a plain box of its size is wrong.
SOLID = {
    "arch": "its two jambs", "window": "none: the wall, or a clip across the hole", "door": "a box across the hole; open or off: the step only",
    "roll_shutter": "closed, bent: a box across the hole; half: none; low: a box from 1.15 m up", "shopfront": "riser 0.65 m high; glass if glazed", "mashrabiya": "a box",
    "iron_balcony": "slab and three rail boxes 1 m high", "cornice": "none", "vigas": "none", "rain_spout": "none", "brick_patch": "none", "corner_strip": "none", "tile_dado": "none",
    "parapet": "a box to 0.6 h, or whole", "stairs": "a ramp", "column": "a cylinder", "arcade": "its columns, and a box over the arches", "gate_portal": "two piers either side of `w`, a box over `h`",
    "tiled_dome": "none (roof)", "clock_tower": "a box `w` square", "ruined_wall": "boxes stepping down", "rubble_pile": "a low ramp or none", "wall_skin": "none: the wall's own",
    "canvas_span": "none", "mat_span": "none", "lamp_string": "none", "scales": "none", "hanging_rugs": "none", "stall": "a box 0.9 m high over the counter, and its posts",
    "facade": "the wall at z = 0 with its openings left out", "house_front": "a box", "town_house": "a box w x d",
}


def write_catalogue(index):
    """Rewrites the table in this file's docstring from what was just built."""
    rows = []
    for full in saffron_arch.K.NAMES:
        name = full.removeprefix("saf_")
        built = [e for e in index.values() if e["name"] == name]
        if not built:
            raise SystemExit(f"saffron_models.SAMPLES has no {name}")
        raw = SM.MODELS[full].raw
        params = ", ".join(f"{k}={v.default!r}" for k, v in list(inspect.signature(raw).parameters.items())[1:])
        text = " ".join(inspect.getdoc(raw).split())
        size = " x ".join(f"{hi - lo:.1f}" for lo, hi in built[0]["size"])
        near = f"{min(e['triangles'] for e in built)}-{max(e['triangles'] for e in built)}"
        far = f"{min(e['coarse'] for e in built)}-{max(e['coarse'] for e in built)}"
        rows.append(f"{name}({params})\n    {text}\n    Size {size} m (first sample). Triangles {near}, far {far}. Collide: {SOLID.get(name, 'a box')}.")
    path = Path(__file__)
    table = "\n\n".join(rows).replace("\\", "")
    text = path.read_text()
    start, end = text.index("<catalogue>\n") + 12, text.index("</catalogue>")
    path.write_text(text[:start] + table + "\n" + text[end:])


def street(b, models):
    models["saf_arch"](b)
