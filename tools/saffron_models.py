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

date_palm(h=7.5, lean=0.35, fronds=26, wind=0.0, dates=True, skirt=True, seed=0)
    A date palm, `h` to the crown's heart (its leaves reach about 1.6 m higher and 3 m out), leaning `lean` metres toward +x. `wind` 0 to 1 sweeps the crown toward +x. Fronds arch up, out, and down in rings; old ones hang dead against the trunk (`skirt`).
    Size 6.4 x 10.0 x 6.4 m (first sample). Triangles 4032-5264, far 434-872. Collide: a cylinder 0.25 m round for the trunk.

young_palm(h=1.0, fronds=15, seed=0)
    A young or fan-less palm, its crown near the ground: a shrub 2.5 m across, for planters and yards.
    Size 3.0 x 2.1 x 2.7 m (first sample). Triangles 421-421, far 131-131. Collide: a cylinder 0.3 m round.

bougainvillea(w=3.2, h=2.6, drop=1.3, color='pink', trunk=True, seed=0)
    Bougainvillea climbing a wall and spilling over its top: `w` wide along x, the wall's face at z = 0, its top at y = `h`, the flowers falling `drop` in front and a little behind. `color`: pink or orange. `trunk`: stems from the ground.
    Size 4.2 x 3.3 x 1.5 m (first sample). Triangles 584-728, far 267-289. Collide: none.

tree(kind='olive', h=4.2, spread=2.0, seed=0)
    A small tree: "olive" (a twisted split trunk, silver leaves) or "fig" (a low forked trunk, broad dark leaves). `h` to its top, `spread` its radius.
    Size 4.9 x 4.8 x 4.5 m (first sample). Triangles 1127-1217, far 365-373. Collide: a cylinder 0.3 m round for the trunk.

pots(w=1.6, d=0.5, count=5, seed=0)
    A row of potted plants in clay, glaze, and old oil tins, some dried out; stands on the ground, a doorstep, or a roof.
    Size 1.9 x 1.1 x 1.1 m (first sample). Triangles 644-944, far 260-326. Collide: a box 0.4 m high, or none.

grass(w=1.6, d=1.0, count=9, kind='dry', seed=0)
    Tufts along a wall's foot or a kerb. `kind`: dry, green, scrub.
    Size 1.8 x 0.5 x 1.4 m (first sample). Triangles 216-216, far 36-36. Collide: none.

planter(w=2.5, d=1.5, h=0.62, plant='mixed', look='pl_chalk', tiles=True, seed=0)
    A masonry planter with a tile band and a worn stone cap, 1.05 m high or more with what grows in it (`plant`: mixed, palm, dead).
    Size 2.6 x 1.3 x 1.6 m (first sample). Triangles 908-1482, far 236-421. Collide: a box to `h`.

cactus(h=1.6, seed=0)
    A prickly pear: flat pads budding from each other, with red fruit.
    Size 1.1 x 1.2 x 2.1 m (first sample). Triangles 4744-4744, far 1032-1032. Collide: none, or a box 0.8 m high.

saloon(state='taxi', color=None, wheels=True, bonnet=False, length=4.25, seed=0)
    A boxy old four-door saloon, `length` x 1.7 x 1.45 m (4.7 is roomy, 4.0 a runabout). `state`: taxi (saffron with white doors' band, a roof sign), parked, dusty (flat tyre, a window gone), burnt (rust and ash, no glass or tyres, the bonnet up), or barricade (burnt, with tyres, crates, bags and a bed frame heaped on it to 2.3 m). `bonnet` stands its bonnet open over the engine.
    Size 2.0 x 1.7 x 4.3 m (first sample). Triangles 5570-11258, far 1788-4288. Collide: a box to 0.95 m, and one 1.2 x 2.0 to 1.42 m for the cabin; barricade: one box to 2.2 m.

van(color=None, sign='van_name', doors='closed', rack=True, length=4.05, seed=0)
    A forward-control delivery van, `length` x 1.9 x 2.25 m, its panel sides lettered (`sign`: a picture name, or None), a roof rack on top. `doors`: closed, or open (the rear pair swung back on a load of crates).
    Size 2.3 x 2.4 x 4.1 m (first sample). Triangles 7314-7410, far 2208-2268. Collide: a box.

coach(color='vp_turq', upper='vp_cream', stripe='vp_orange', door='open', load=True, names=('coach_name', 'coach_latin'), length=10.2, seed=0)
    An old country coach, `length` x 2.45 x 3.0 m (3.6 with its load), `upper` over `color`, `names` lettered low and high on its sides, rounded at the corners; its door stands open on the -x side by the front; seats down both sides within, bags roped on the roof.
    Size 3.3 x 3.5 x 10.4 m (first sample). Triangles 11144-16536, far 3766-4244. Collide: a box; its door is not a way in.

bus_wreck(seed=0)
    The back 4 m of a burnt-out coach, 2.5 wide, 2.5 high, down on its rims: open and torn at +z, no glass, seat frames and ash inside.
    Size 3.4 x 2.7 x 4.7 m (first sample). Triangles 4212-4212, far 1520-1520. Collide: a box.

flatbed(color='vp_blue', load='crates', sides=True, seed=0)
    A small flatbed lorry, 5.2 x 2.1 x 2.05 m: cab, chassis, a plank bed with drop sides. `load`: crates, sacks, or None.
    Size 2.3 x 2.0 x 5.3 m (first sample). Triangles 7876-9624, far 2580-3408. Collide: the cab, and a box to 1.25 m for the bed.

lorry(color='vp_green', top='tilt', seed=0)
    The flatbed's big sister, 6.5 x 2.4 x 2.8 m: `top` "tilt" (a sand canvas over hoops, the back flap rolled) or "tank" (an oval fuel tank).
    Size 2.6 x 2.7 x 6.7 m (first sample). Triangles 8930-9056, far 3253-3452. Collide: a box.

overturned_truck(color='vp_green', length=4.4, seed=0)
    The same lorry thrown on its side across a road: `length` long (z), 2.1 high, 2.1 wide, its load of sacks burst out over the ground on +x.
    Size 3.9 x 2.3 x 4.8 m (first sample). Triangles 8958-8958, far 3120-3120. Collide: a box; the sacks: none.

scooter(color=None, box_on=True, seed=0)
    A step-through motor scooter on its stand, 1.75 m long: leg shield, humped tail over the engine, a delivery box behind the seat.
    Size 0.7 x 1.2 x 1.9 m (first sample). Triangles 2722-2722, far 1158-1158. Collide: a box 0.45 x 1.6 x 1.0.

donkey_cart(load='hay', seed=0)
    A two-wheeled farm cart, 3.2 m with its shafts (toward +z), tipped down on them; `load`: hay, sacks, pots, or None.
    Size 1.6 x 1.5 x 3.2 m (first sample). Triangles 2064-3356, far 764-1308. Collide: a box 1.3 x 1.8 x 1.1.

fountain(rad=1.95, h=2.6, sides=8, seed=0)
    The square's fountain, dry: a tiled octagonal basin on a worn step, a turned stone stem with two bowls and a finial, `h` high. Dust, leaves, a fallen tile or two and a tide line inside.
    Size 3.6 x 2.7 x 3.6 m (first sample). Triangles 6656-6656, far 1891-1891. Collide: an octagon 0.7 m high, a cylinder 0.8 m round to 1.3 m and 0.45 to `h`.

well(h=2.7, seed=0)
    A covered well, 2 x 2 m: a round stone kerb with rope grooves, four timber posts and a tiled pyramid roof, a windlass, a bucket on its rope.
    Size 2.4 x 2.8 x 2.4 m (first sample). Triangles 2285-2285, far 1017-1017. Collide: a cylinder 0.75 m round to 0.75 m, four posts, a clip box over the roof.

kiosk(kind='tea', w=None, d=None, h=None, awning=True, seed=0)
    A free-standing booth facing +z, its hatch over a counter. `kind`: tea (2.9 x 2.2, a samovar, glasses, a striped awning), news (2.0 x 1.6, papers on racks and strings), ticket (2.7 x 2.1, two barred windows, a timetable), guard (1.5 x 1.5, red and white, windows all round, an open door at the back). Counters and awnings reach about 0.4 m past `d`.
    Size 3.2 x 3.0 x 3.3 m (first sample). Triangles 2570-10972, far 798-3855. Collide: a box; guard: a box, its door is not a way in.

poster_column(rad=0.75, h=2.6, seed=0)
    A round advertising column with a tiled foot and a small tin dome, pasted with film and concert posters, some torn.
    Size 1.7 x 2.6 x 1.7 m (first sample). Triangles 1274-1274, far 728-728. Collide: a cylinder.

bus_shelter(w=3.4, d=1.4, h=2.45, seed=0)
    A concrete bus shelter open to +z, its slab roof tipped up at the front; a slatted bench, a timetable, posters, the stop's flag on a pole.
    Size 4.4 x 2.8 x 1.6 m (first sample). Triangles 1614-1614, far 222-222. Collide: back and side walls, the roof, the bench.

shop_sign(name='spices', w=3.0, lamps=True, frame='tb_dark', tilt=0.1, seed=0)
    A painted board over a shop, on the wall's face (origin: its middle at the bottom). `name`: spices, bakery, cafe, hotel, garage, pharmacy, grocer, barber, carpets, cloth, pottery, books, phone, repair, station, police, school, cinema, news, ticket. `lamps`: two gooseneck lamps over it.
    Size 3.1 x 1.0 x 0.6 m (first sample). Triangles 654-654, far 238-238. Collide: none.

blade_sign(name='round_stop', w=0.6, out=0.75, seed=0)
    A sign standing out from a wall on an iron bracket, read from both ways along the street: any atlas picture (`sign_...`, `plate_...`, `poster_cola`). Origin: the wall at the bracket's height.
    Size 0.1 x 1.2 x 0.8 m (first sample). Triangles 162-162, far 50-50. Collide: none.

vertical_sign(name='cinema', h=4.6, lit=True, seed=0)
    A tall projecting sign, `name` cinema or hotel, `h` high, standing 1 m out from the wall on steel arms, bulbs down its edges (`lit`). Origin: the wall, at its foot.
    Size 0.3 x 5.0 x 1.1 m (first sample). Triangles 1704-2040, far 121-121. Collide: none.

marquee(w=6.0, d=1.7, lit=True, seed=0)
    The cinema's canopy: a slab `d` deep on the wall's face, letter boards on three sides, bulbs under it and along its lip, tie rods up to the wall. Origin: the wall, at the underside. Hang it 3 m up or more.
    Size 6.1 x 2.2 x 1.8 m (first sample). Triangles 3596-3596, far 60-60. Collide: a clip box.

posters(w=2.4, count=4, torn=True, names=None, seed=0)
    Bills pasted in an uneven row on a wall, corners lifting. Origin: the row's foot, on the wall. `names`: pictures to use (default: a mix).
    Size 2.4 x 1.0 x 0.1 m (first sample). Triangles 54-72, far 6-8. Collide: none.

wall_paint(name='paint_tyres', w=2.6, seed=0)
    Letters painted or sprayed straight on a wall or a shutter. `name`: paint_cafe, paint_tyres, paint_dates, paint_hotel, scrawl_a, scrawl_b, scrawl_c, scrawl_arrow, stencil_exit, stencil_closed, ... Origin: the middle, on the wall.
    Size 2.6 x 1.0 x 0.0 m (first sample). Triangles 2-2, far 2-2. Collide: none.

road_sign(name='round_stop', h=2.5, w=0.62, lean=0.05, plate=None, seed=0)
    A sign on a pipe post, leaning a little: round_stop, round_noparking, round_oneway, round_limit, plate_road1, plate_road2, plate_check, ... with an optional smaller `plate` under it.
    Size 0.7 x 2.6 x 0.3 m (first sample). Triangles 212-366, far 52-129. Collide: none.

sandbags(length=2.4, h=1.05, bend=0.0, depth=2, slits=0, seed=0)
    A wall of filled bags along x, laid in bond, `depth` bags thick at the foot; `bend` metres its ends come forward (+z). `slits`: firing gaps left in the top two courses.
    Size 2.7 x 1.1 x 1.0 m (first sample). Triangles 8040-9360, far 2948-3432. Collide: a box to `h`, or two for a bend.

road_block(length=2.0, paint='red', seed=0)
    A cast concrete road barrier along x, 0.8 m high, chipped, with lifting eyes; `paint`: red, yellow or None for its worn bands.
    Size 2.0 x 0.9 x 0.6 m (first sample). Triangles 212-228, far 28-44. Collide: a box 0.8 m high.

tyres(count=4, loose=1, seed=0)
    A leaning stack of worn tyres, 0.65 m across, with one or two beside.
    Size 1.0 x 0.8 x 0.8 m (first sample). Triangles 1620-2592, far 720-1152. Collide: a cylinder.

barricade(w=5.0, d=2.4, h=2.3, seed=0)
    A street closed in a hurry, `w` along x: concrete blocks, tyres stacked behind, pallets, doors, a table and bed frame on top, planks, and coils of wire. Solid to about 1.3 m, broken above that to `h`.
    Size 5.0 x 2.3 x 2.0 m (first sample). Triangles 17327-17327, far 6292-6292. Collide: a box to 2.3 m.

barrier_gate(length=4.2, up=0.0, seed=0)
    A checkpoint's lifting pole across x, red and white, on a post with a counterweight at x = 0; `up` 0 closed to 1 upright. A stop plate hangs from its middle.
    Size 5.4 x 1.2 x 0.5 m (first sample). Triangles 724-724, far 290-290. Collide: the post; the pole: a box at 1 m.

bollards(count=4, spacing=1.4, kind='stone', chain=True, seed=0)
    Bollards along x: turned "stone", or "iron" ones painted in bands, with a chain slung between.
    Size 4.6 x 1.0 x 0.4 m (first sample). Triangles 1212-1284, far 648-692. Collide: cylinders; the chains: none.

power_pole(h=7.5, arms=2, transformer=False, lamp=True, lean=0.1, seed=0)
    A weathered timber pole with `arms` crossarms along x, brown insulators, a stay, a meter, coils of spare cable and a tangle under the arms; an optional `transformer` can and street lamp (reaching to +z). Wire ends: the insulators, 0.12 m above arms at h - 0.35 and h - 1.0, at x = -0.75, -0.45, 0.45 and 0.75; `cable_run` spans between them.
    Size 1.8 x 7.5 x 3.4 m (first sample). Triangles 2705-3463, far 887-1263. Collide: a cylinder 0.2 m round.

cable_run(length=12.0, count=5, sag=0.55, drop=0.0, spread=1.5, tangle=1, seed=0)
    Wires along x from (0, 0, 0) to (`length`, -`drop`, 0), `count` of them `spread` apart across z, each with its own sag, two of them twisted together; `tangle` adds that many knots and a pair of shoes or rags.
    Size 12.0 x 0.8 x 1.5 m (first sample). Triangles 828-828, far 190-190. Collide: none.

wall_cables(length=5.0, count=4, boxes=2, seed=0)
    Cables stapled along a wall's face (x, at z = 0), drooping between clips, with junction boxes and a loose end or two.
    Size 5.0 x 2.1 x 0.1 m (first sample). Triangles 656-656, far 380-380. Collide: none.

ac_unit(w=0.82, stain=True, seed=0)
    An air conditioner's outdoor box on brackets, its fan behind a wire guard, pipes into the wall, and a rust run below. Origin: the wall, at its foot.
    Size 1.0 x 1.9 x 0.4 m (first sample). Triangles 984-984, far 162-162. Collide: none.

drainpipe(h=6.0, color='galv', shoe=True, seed=0)
    A rainwater pipe down a wall: a hopper at the top, clips, one joint that leaks, and a kicked-in shoe at the foot (`shoe`; without it the pipe stops short, broken off). Origin: the wall, at the pipe's foot.
    Size 0.3 x 6.1 x 0.3 m. Collide: none.

meters(count=3, seed=0)
    Electricity meters and a fuse box on a painted board, conduit up and down. Origin: the wall, at the board's foot.
    Size 0.8 x 2.4 x 0.1 m (first sample). Triangles 582-582, far 262-262. Collide: none.

sat_dish(rad=0.45, wall=False, seed=0)
    A satellite dish aimed up to +z, on a roof post, or on a wall arm (`wall`: origin on the wall's face).
    Size 0.9 x 1.1 x 0.8 m (first sample). Triangles 458-460, far 223-231. Collide: none.

water_tank(kind='plastic', seed=0)
    A rooftop water tank with its pipe, about 1.2 m across and 1.7 m high: "plastic" (a ribbed white or blue drum on blocks) or "steel" (a riveted galvanised cylinder on an angle-iron stand).
    Size 1.8 x 1.6 x 1.2 m (first sample). Triangles 956-1416, far 427-683. Collide: a cylinder.

laundry(length=4.5, count=8, sag=0.22, poles=False, wall=False, seed=0)
    Washing on a line from (-x, 0, 0) to (x, 0, 0): sheets, shirts, trousers, a rug, pegged. `poles`: stands it on two roof poles 1.9 m high (the origin is then the ground).
    Size 4.5 x 1.4 x 0.3 m (first sample). Triangles 570-794, far 170-238. Collide: none.

luggage(count=7, w=1.8, cart=False, seed=0)
    Bags dropped by people leaving: cases standing and burst open, bundles, a pram-sized trunk; `cart` loads them on a two-wheeled hand truck.
    Size 2.0 x 0.5 x 2.0 m (first sample). Triangles 1663-2883, far 877-934. Collide: a box 0.5 m high, or none.

crates(w=2.0, d=1.4, h=2.2, kind='mixed', seed=0)
    A stack of goods to `h`: slatted and boarded crates, cartons, drums, under a tarpaulin corner. `kind`: mixed, wood, bottles.
    Size 2.2 x 2.3 x 1.5 m (first sample). Triangles 3566-3688, far 630-756. Collide: a box.

bins(count=3, bags=5, seed=0)
    Steel rubbish bins, one lid off, one tipped over, with tied bags and litter, along x.
    Size 2.9 x 1.0 x 1.9 m (first sample). Triangles 3346-3346, far 1586-1586. Collide: a box 0.85 m high.

litter(w=3.0, d=2.0, count=22, seed=0)
    Papers, cartons, leaves and a shoe blown over `w` x `d` of ground.
    Size 3.0 x 0.1 x 2.1 m (first sample). Triangles 569-569, far 241-241. Collide: none.

utility_hut(w=2.4, d=2.6, h=2.6, seed=0)
    A small flat-roofed block hut (transformer, pump, latrine): louvred steel doors at +z, a vent, a danger plate, a drain.
    Size 2.7 x 3.0 x 2.8 m (first sample). Triangles 2544-2544, far 726-726. Collide: a box.

kiln(seed=0)
    A potter's updraught kiln, 2.8 x 2.4 x 2.4 m: a mud-and-brick beehive, scorched round its fire mouth (+z), wood stacked by it, wasters on top.
    Size 2.8 x 2.1 x 3.0 m (first sample). Triangles 3136-3136, far 1652-1652. Collide: a cylinder 1.2 m round to 1.4 m.

dye_vats(nx=2, nz=1, size=1.0, seed=0)
    Dyers' vats: round plastered pits built up in a block, each a different colour, 1 m high, 1 m a vat; a rail with dyed cloth over one side.
    Size 2.0 x 1.4 x 1.4 m (first sample). Triangles 728-1544, far 536-1040. Collide: a box 0.9 m high.

bench(w=1.7, look='tb_green', seed=0)
    A slatted street bench with cast-iron ends, facing +z.
    Size 1.7 x 0.9 x 0.6 m (first sample). Triangles 500-500, far 168-168. Collide: a box 0.48 m high.

gas_bottles(count=4, seed=0)
    Cooking-gas cylinders in a row, blue, orange and bare.
    Size 1.4 x 0.7 x 0.4 m (first sample). Triangles 1896-1896, far 856-856. Collide: a box 0.6 m high.

chair(style='wood', color=None, fallen=False, seed=0)
    A chair, 0.45 wide, its seat to +z. `style`: wood (a rush seat and ladder back), cafe (bent steel, a wooden seat), plastic (a white garden chair), office (a steel swivel chair). `fallen` lies on its back.
    Size 0.4 x 0.9 x 0.5 m (first sample). Triangles 300-710, far 120-310. Collide: none, or a box 0.45 m high.

cafe_table(stools=3, rad=0.34, game=True, chairs=False, seed=0)
    The tea house's table: a round stone top on an iron pedestal, tea and a game of dominoes left on it, stools (or `chairs`) round it, one knocked over. About 1.9 m across with its stools.
    Size 1.6 x 1.0 x 1.5 m (first sample). Triangles 2524-2908, far 679-811. Collide: a cylinder 0.35 m round and 0.76 high.

divan(w=2.4, d=0.75, look='cushion_red', wood='tb_dark', tiled=False, seed=0)
    A built-in bench along a wall (its back at -z): a panelled or `tiled` base, seat cushions, bolsters and cushions pushed about.
    Size 2.5 x 0.9 x 0.8 m (first sample). Triangles 1118-1654, far 84-114. Collide: a box 0.52 m high.

hotel_desk(w=2.6, d=2.0, h=2.2, wood='tb_walnut', seed=0)
    The hotel's reception: a panelled counter with a tile band and a stone top (front, +z), a gap for the porter, and the key rack against the back, its keys half gone. A ledger, a bell, a lamp, the telephone off its hook.
    Size 2.7 x 2.2 x 2.0 m (first sample). Triangles 5816-5816, far 895-895. Collide: the counter 1.08 m high, the rack a box 0.4 deep to `h`.

lounge(w=2.5, d=2.0, h=2.2, looks=('cushion_red', 'cushion_teal'), wood='tb_walnut', seed=0)
    Two sofas back to back on a carved lattice screen `h` high, which stops sight; the seats are 0.45 m high.
    Size 2.5 x 2.3 x 1.9 m (first sample). Triangles 6758-6758, far 510-510. Collide: the seats 0.45 m high, the screen a wall to `h`.

bed(w=1.0, length=2.0, style='iron', state='slept', cover='cl_blue', seed=0)
    A bed, its head at -z, its foot at +z. `style`: iron (barred ends with brass knobs), wood (panelled ends). `state`: made, slept (the covers thrown back), stripped (a rolled mattress on the springs), cot (a police or army cot: no footboard, a grey blanket).
    Size 1.1 x 1.1 x 2.0 m (first sample). Triangles 1490-1890, far 246-482. Collide: a box 0.55 m high.

wardrobe(w=1.3, d=0.56, h=2.05, wood='tb_walnut', state='ajar', mirror=True, seed=0)
    A wardrobe, its back at -z: a cornice, panelled doors, a `mirror` on the left one. `state`: closed, ajar (the right door open 0.4 m past the front, clothes left behind), empty.
    Size 1.4 x 2.0 x 1.2 m (first sample). Triangles 826-1140, far 66-110. Collide: a box; the open door: none.

bedside(w=0.46, d=0.38, h=0.62, lamp=True, wood='tb_walnut', seed=0)
    A bedside cabinet: a drawer left open, a lamp with a cloth shade, a book, a glass of water, a stopped alarm clock.
    Size 0.5 x 1.0 x 0.4 m (first sample). Triangles 676-676, far 182-182. Collide: a box or none.

dresser(w=1.05, d=0.48, h=0.92, look='tb_walnut', mirror=True, drawers=3, open_at=1, seed=0)
    A chest of drawers, one pulled out; with `mirror`, a swing glass on top (1.65 m). In st_green or st_grey it is an office's plan chest.
    Size 1.1 x 1.6 x 0.7 m (first sample). Triangles 886-1019, far 126-271. Collide: a box.

washbasin(w=0.56, mirror=True, towel=True, seed=0)
    A hotel basin on its pedestal against a wall (z = 0): a tiled splash, a mirror, a shelf, a towel on its ring. 1.8 m high.
    Size 1.0 x 1.9 x 0.5 m (first sample). Triangles 1066-1066, far 484-484. Collide: a box 0.85 m high.

tile_floor(w=4.0, d=3.0, look='cement_tile', border='zellige', band=0.24, broken=0.5, seed=0)
    A tiled floor laid on another, 1.2 cm thick, centred on its origin: a field, a `border` band between dark strips, tiles gone or cracked in a few spots (`broken`). Lay one per room; it needs no collision.
    Size 4.0 x 0.0 x 3.0 m (first sample). Triangles 77-77, far 26-26. Collide: none.

tea_counter(w=3.0, d=1.6, h=2.1, wood='tb_blue', trim='tb_white', tile='glaze_teal', seed=0)
    The tea house's counter (front, +z): tiled, with a stone top, a samovar, trays of glasses and pots, before shelves of tins and jars on a boarded wall `h` high; behind that a bench with cushions faces -z.
    Size 3.1 x 2.1 x 1.6 m (first sample). Triangles 10176-10176, far 1534-1534. Collide: the counter 1.05 m high, the wall to `h`, the bench 0.45 m high.

police_desk(w=5.0, d=1.8, h=2.1, look='tb_green', trim='tb_white', seed=0)
    The charge desk: a counter with a stone top (1.05 m) along x, a screen down its middle to `h` with a barred hatch, notices and faces on both sides, a bench before each long side.
    Size 5.1 x 2.1 x 1.8 m (first sample). Triangles 5458-5458, far 1092-1092. Collide: the counter 1.05 m high, the screen a wall to `h`, two benches.

notice_board(w=1.5, h=0.95, look='tb_dark', seed=0)
    A framed cork board on a wall (z = 0, centred), full of papers.
    Size 1.5 x 0.9 x 0.1 m (first sample). Triangles 898-898, far 54-54. Collide: none.

lockers(w=2.6, d=2.0, h=2.1, look='st_green', seed=0)
    Two banks of steel lockers back to back, `h` high, some hanging open and emptied, a changing bench before each bank.
    Size 2.6 x 2.1 x 2.0 m (first sample). Triangles 3860-3860, far 644-644. Collide: a box 1.0 deep to `h`, two benches 0.44 m high.

filing_cabinet(count=2, h=1.32, look='st_green', rifled=True, seed=0)
    Steel filing cabinets side by side (0.47 x 0.62 each), four drawers each; `rifled` leaves some out, files strewn on top and before them.
    Size 1.0 x 1.3 x 1.3 m (first sample). Triangles 472-1484, far 84-216. Collide: a box.

office_desk(w=1.5, d=0.8, look='st_green', chair=True, lamp=True, seed=0)
    A clerk's desk (0.76 m high), the sitter's side at -z: a steel or timber (`look`) double pedestal, a typewriter with a page in it, a lamp, the telephone, papers, a chair pushed back.
    Size 1.5 x 1.1 x 1.5 m (first sample). Triangles 3344-3376, far 694-770. Collide: a box 0.76 m high.

cell_bars(w=3.0, h=2.9, gate=0.9, open=0.9, gate_at=0.0, look='st_grey', seed=0)
    A run of cell bars along x, floor to ceiling: upright bars through flat rails, a gate `gate` wide at `gate_at` along it swung `open` radians to +z (0 shut), its lock plate and hasp.
    Size 3.0 x 2.9 x 0.7 m (first sample). Triangles 1372-1372, far 434-434. Collide: a wall either side of the gate that shots pass, and the gate.

cell_bunk(w=1.95, d=0.72, seed=0)
    A cell's plank bunk chained to the wall behind it (-z), a thin mattress and a blanket slipping off, a bucket, tallies scratched in its edge.
    Size 1.9 x 1.1 x 0.8 m (first sample). Triangles 908-908, far 320-320. Collide: a box 0.45 m high.

ceiling_fan(rad=0.66, drop=0.45, blades=4, light=False, turn=None, look='tb_walnut', seed=0)
    A ceiling fan hung from its origin at the ceiling: a rod, a brass motor, bowed blades `rad` long, a pull chain; with `light`, a glass bowl.
    Size 1.2 x 0.9 x 1.2 m (first sample). Triangles 854-858, far 460-482. Collide: none.

pendant(kind='enamel', drop=0.9, lit=True, seed=0)
    A hanging lamp, its origin at the ceiling. `kind`: enamel (a green tin shade for workshops), globe (a milk glass ball), brass (a six-armed hotel light), pierced (a big souk lantern), cage (a police post's bulkhead).
    Size 0.5 x 1.1 x 0.5 m (first sample). Triangles 318-1256, far 188-628. Collide: none.

tube_light(w=1.25, tubes=2, drop=0.0, lit=1.0, seed=0)
    A fluorescent batten on the ceiling (its origin), along x: `tubes` tubes, of which a share `lit` still burn; `drop` hangs it on chains.
    Size 1.2 x 0.1 x 0.2 m (first sample). Triangles 276-300, far 84-100. Collide: none.

wall_lamp(kind='brass', lit=True, seed=0)
    A lamp on a wall (z = 0, centred on its plate). `kind`: brass (a curled arm and a glass tulip), pierced (a half lantern), fan (the cinema's plaster shell).
    Size 0.1 x 0.3 x 0.2 m (first sample). Triangles 262-296, far 135-219. Collide: none.

far_town(w=48.0, d=24.0, rows=2, rise=2.0, floors=(1, 3), palms=2, seed=0)
    A block of backdrop town: `rows` of flat-roofed houses `w` wide facing +z, each row `rise` metres higher than the one before, with roof huts, tanks, dishes, washing and `palms`. For 15 m away and more.
    Size 48.3 x 18.6 x 28.0 m (first sample). Triangles 17146-18506, far 2521-2728. Collide: none (out of reach).

far_minaret(h=24.0, look='far_wall', seed=0)
    A square tower with tile bands, a gallery and a green ribbed cap, for the skyline behind the roofs.
    Size 4.4 x 26.1 x 4.4 m (first sample). Triangles 5736-5736, far 704-704. Collide: none.

wadi(length=120.0, w=62.0, depth=4.6, beyond=26.0, scrub=60, seed=0)
    The dry riverbed: `length` along x, falling from y = 0 at z = 0 (the map's edge) to a stony bed `depth` down, up a far bank at z = `w`, then `beyond` metres of plain. Boulders, drift, dead scrub, a damp braid.
    Size 120.0 x 7.0 x 91.8 m (first sample). Triangles 11440-11440, far 2052-2052. Collide: none.

broken_bridge(length=62.0, w=5.5, depth=4.6, gap=(24.0, 38.0), seed=0)
    The old stone bridge over the riverbed, along +z from the map's edge: arches on cutwater piers, its middle blown out between `gap`, the deck's broken ends sagging, rubble and a fallen span below.
    Size 12.7 x 6.6 x 62.0 m (first sample). Triangles 8300-8300, far 2472-2472. Collide: none past the map's edge.

scrub(w=24.0, d=14.0, count=40, palms=3, seed=0)
    Rough ground dressing past the edge: thorn scrub, dead grass, stones and a few palms over `w` x `d`.
    Size 24.0 x 11.8 x 16.6 m (first sample). Triangles 17262-17262, far 3068-3068. Collide: none.

car_lift(car='vp_white', length=3.95, h=0.52, seed=0)
    A scissor lift with a car on it (`car` is its paint, or None), its bonnet up and one front wheel off; the control post, a trolley jack, an oil tray and a creeper beside and under it. The car runs along z, its nose to +z; 2.5 x 4.0 x 2.1 m with the car. You can see under it, just.
    Size 2.6 x 2.2 x 4.2 m (first sample). Triangles 9581-9581, far 3440-3440. Collide: a box 0.55 to 1.5 m up for the car, a low box for the lift; or one box.

tool_wall(w=3.0, h=1.1, seed=0)
    A garage's tool board on a wall (z = 0, its foot at y = 0): spanners in order of size, hammers, saws, pliers, belts, each over its painted outline; some hooks are empty.
    Size 3.0 x 1.2 x 0.1 m (first sample). Triangles 5142-5142, far 132-132. Collide: none.

workbench(w=2.8, d=0.7, seed=0)
    A mechanic's bench (0.9 m high, its back at -z): thick scarred planks, drawers, a vice, a cylinder head in pieces, oil cans, rags, a lamp.
    Size 2.8 x 1.1 x 0.9 m (first sample). Triangles 2848-2848, far 989-989. Collide: a box 0.9 m high.

tyre_rack(w=2.4, d=0.55, h=2.0, rows=3, seed=0)
    An angle-iron rack of tyres stood on edge, gaps where some have gone, price tags, inner tubes hung at its end.
    Size 2.5 x 2.0 x 0.6 m (first sample). Triangles 10388-10388, far 4860-4860. Collide: a box.

engine_hoist(h=2.0, engine=True, seed=0)
    A folding engine crane, 1.0 x 1.7 m, an engine swinging from its chain over a tray.
    Size 1.0 x 2.0 x 1.7 m (first sample). Triangles 2420-2420, far 1200-1200. Collide: its legs 0.16 m high, the post, the engine.

bread_oven(w=2.6, d=1.6, h=2.3, look='pl_chalk', lit=True, seed=0)
    The bakery's wood oven (front, +z): a plastered block with a brick arch round its mouth, embers and loaves inside, soot up its face, a tiled shelf, a wood store under it, an iron door swung open, a hood and a flue stub to `h`. Peels lean at its side.
    Size 2.7 x 2.3 x 2.4 m (first sample). Triangles 3698-3698, far 1014-1014. Collide: a box to `h` - 0.4.

bread_rack(w=0.75, d=0.6, h=1.75, trays=6, seed=0)
    A baker's trolley: wire-sided steel uprights on castors, trays of loaves and long bread, some empty, one pulled half out.
    Size 0.8 x 1.8 x 0.8 m (first sample). Triangles 5006-5006, far 708-708. Collide: a box.

dough_table(w=2.0, d=0.85, seed=0)
    A baker's table (0.86 m high) white with flour: balls of dough in rows, a rolling pin, a scraper, a bowl, a sack, a scale, a wooden trough on its lower shelf.
    Size 2.5 x 1.2 x 0.9 m (first sample). Triangles 3130-3130, far 847-847. Collide: a box 0.86 m high.

shelving(w=3.4, d=1.8, h=2.3, goods='spice', wood='tb_dark', double=True, feet=True, bays=None, seed=0)
    A shop's shelves, stocked. `double`: two faces back to back on a boarded wall, for the middle of a room; or one face, its back at -z. `goods`: spice, tea, grocer, cloth, bread, pots, files. If `d` leaves room, sacks or baskets stand at their feet (`feet`).
    Size 3.4 x 2.3 x 1.9 m (first sample). Triangles 3686-18224, far 278-2436. Collide: a box to `h` as deep as the shelves, one 0.5 m high for the sacks.

shop_counter(w=2.2, d=0.7, kind='spice', wood='tb_green', seed=0)
    A shopkeeper's counter (0.98 m high, front to +z): a glazed or tiled front, scales, a till, wrapping paper, and what the shop sells in it. `kind`: spice, bread, grocer, cloth.
    Size 2.2 x 1.4 x 0.8 m (first sample). Triangles 1964-6576, far 200-997. Collide: a box 0.98 m high.

sewing_table(w=1.1, d=0.55, chair=True, seed=0)
    A treadle sewing machine on its iron stand, cloth under the needle and down to the floor, thread, shears, a chair pushed back (to +z).
    Size 1.1 x 1.1 x 1.3 m (first sample). Triangles 2492-2492, far 1178-1178. Collide: a box 0.76 m high.

cinema_seats(w=3.0, d=1.6, h=2.2, seed=0)
    Two short rows of tip-up seats back to back against a hoarding of film bills `h` high (cover in the hall): some seats down, some slashed.
    Size 3.0 x 2.2 x 1.4 m (first sample). Triangles 5136-5136, far 684-684. Collide: the hoarding a wall to `h`, the seats 0.65 m high.

seat_row(count=5, missing=1, seed=0)
    A row of tip-up cinema seats facing +z, 0.54 m each, `missing` of them torn out to the standards.
    Size 2.8 x 0.9 x 0.7 m (first sample). Triangles 2058-2058, far 260-260. Collide: a box 0.9 m high.

cinema_screen(w=9.0, h=4.4, torn=2, curtain=1.2, seed=0)
    The cinema's screen on a wall (origin: the wall, the screen's bottom centre): white cloth laced in a black frame, `torn` slashes hanging open, red curtains `curtain` wide either side reaching 0.8 m below it, a swagged pelmet with a gold fringe over it, `h` + 0.75 high.
    Size 11.7 x 6.0 x 0.4 m (first sample). Triangles 2026-2026, far 600-600. Collide: none: the wall.

ticket_booth(w=3.0, d=2.0, h=2.4, seed=0)
    The cinema's box office (front, +z), its corners cut: red panels with brass flutes, a marble sill, glass with a brass grille and a speaking hole, a roof with bulbs along its edge, film bills on its sides, rolls of tickets and a stool inside.
    Size 3.1 x 2.4 x 2.1 m (first sample). Triangles 6756-6756, far 1048-1048. Collide: a box.

projector(h=1.75, lens=1.18, seed=0)
    A 35 mm film projector on its cast pedestal, its lens to +z at `lens` high: two spool boxes, a lamp house with a chimney, the film threaded; a stack of tins at its foot. 0.7 x 1.4 m.
    Size 0.9 x 1.9 x 1.0 m (first sample). Triangles 2640-2640, far 1122-1122. Collide: a box.

snack_bar(w=3.4, d=0.75, seed=0)
    The foyer's snack bar (front, +z): a striped counter with a stone top, a popcorn cart's glass box, a row of bottles, cups, a till.
    Size 3.4 x 1.8 x 0.8 m (first sample). Triangles 7909-7909, far 442-442. Collide: a box 1.0 m high, the popcorn machine to 1.8.
</catalogue>
"""

from __future__ import annotations

import inspect
import math
from pathlib import Path

import saffron_arch  # noqa: F401
import saffron_houses
import saffron_interior  # noqa: F401
import saffron_far  # noqa: F401
import saffron_plants  # noqa: F401
import saffron_souk  # noqa: F401
import saffron_street  # noqa: F401
import saffron_trades  # noqa: F401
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
    "date_palm": [{}, {"h": 4.2, "lean": 0.6, "seed": 1}, {"h": 9.5, "lean": 1.2, "wind": 0.7, "dates": False, "seed": 2}], "young_palm": [{}],
    "bougainvillea": [{}, {"w": 2.2, "h": 2.2, "color": "orange", "seed": 1}], "tree": [{}, {"kind": "fig", "h": 3.4, "seed": 1}], "pots": [{}, {"count": 3, "w": 1.0, "seed": 1}],
    "grass": [{}, {"kind": "green", "seed": 1}, {"kind": "scrub", "seed": 2}], "planter": [{}, {"plant": "palm", "seed": 1}, {"plant": "dead", "look": "pl_ochre", "w": 2.0, "d": 1.2, "seed": 2}], "cactus": [{}],
    "fountain": [{}], "well": [{}], "kiosk": [{}, {"kind": "news", "seed": 1}, {"kind": "ticket", "seed": 2}, {"kind": "guard", "seed": 3}], "poster_column": [{}], "bus_shelter": [{}],
    "shop_sign": [{}, {"name": "hotel", "w": 3.6, "seed": 1}], "blade_sign": [{"name": "poster_cola"}, {"name": "sign_barber", "w": 1.1, "out": 1.25}], "vertical_sign": [{}, {"name": "hotel", "h": 3.6, "seed": 1}],
    "marquee": [{}], "posters": [{}, {"count": 3, "w": 1.8, "seed": 1}], "wall_paint": [{}, {"name": "scrawl_a", "w": 1.8}], "road_sign": [{}, {"name": "plate_check", "w": 0.9, "h": 2.2, "seed": 1}, {"name": "round_oneway", "plate": "plate_road2", "seed": 2}],
    "sandbags": [{}, {"length": 3.0, "bend": 0.5, "slits": 1, "seed": 1}], "road_block": [{}, {"paint": None, "seed": 1}], "tyres": [{}, {"count": 6, "loose": 2, "seed": 1}], "barricade": [{}], "barrier_gate": [{}],
    "bollards": [{}, {"kind": "iron", "seed": 1}], "power_pole": [{}, {"transformer": True, "seed": 1}], "cable_run": [{}], "wall_cables": [{}], "ac_unit": [{}], "meters": [{}], "sat_dish": [{}, {"wall": True, "seed": 1}],
    "water_tank": [{}, {"kind": "steel", "seed": 1}], "laundry": [{}, {"poles": True, "seed": 1}], "luggage": [{}, {"count": 4, "w": 1.2, "seed": 1}], "crates": [{}, {"kind": "wood", "h": 1.05, "seed": 1}],
    "bins": [{}], "litter": [{}], "utility_hut": [{}], "kiln": [{}], "dye_vats": [{}, {"nx": 3, "nz": 2, "seed": 1}], "bench": [{}], "gas_bottles": [{}],
    "far_town": [{}, {"rows": 3, "w": 40.0, "d": 34.0, "seed": 1}], "far_minaret": [{}], "wadi": [{}], "broken_bridge": [{}], "scrub": [{}],
    "chair": [{}, {"style": "cafe", "seed": 1}, {"style": "plastic", "seed": 2}, {"style": "office", "seed": 3}, {"fallen": True, "seed": 4}],
    "cafe_table": [{}, {"chairs": True, "seed": 1}], "divan": [{}, {"tiled": True, "look": "cushion_teal", "w": 1.8, "seed": 1}],
    "hotel_desk": [{}], "lounge": [{}], "bed": [{}, {"style": "wood", "state": "made", "cover": "cl_red", "w": 1.35, "seed": 1}, {"state": "stripped", "seed": 2}, {"state": "cot", "w": 0.85, "seed": 3}],
    "wardrobe": [{}, {"state": "closed", "mirror": False, "wood": "tb_green", "seed": 1}], "bedside": [{}], "dresser": [{}, {"look": "st_green", "mirror": False, "h": 1.0, "drawers": 5, "seed": 1}],
    "washbasin": [{}], "tile_floor": [{}, {"look": "cement_tile_rose", "border": "glaze_teal", "seed": 1}], "tea_counter": [{}],
    "police_desk": [{}], "notice_board": [{}], "lockers": [{}], "filing_cabinet": [{}, {"count": 1, "look": "st_grey", "rifled": False, "seed": 1}],
    "office_desk": [{}, {"look": "tb_walnut", "seed": 1}], "cell_bars": [{}], "cell_bunk": [{}],
    "ceiling_fan": [{}, {"light": True, "blades": 3, "seed": 1}], "pendant": [{"kind": k, "seed": i} for i, k in enumerate(("enamel", "globe", "brass", "pierced", "cage"))],
    "tube_light": [{}, {"drop": 0.4, "lit": 0.5, "seed": 1}], "wall_lamp": [{}, {"kind": "pierced", "seed": 1}, {"kind": "fan", "seed": 2}],
    "car_lift": [{}], "tool_wall": [{}], "workbench": [{}], "tyre_rack": [{}], "engine_hoist": [{}],
    "bread_oven": [{}], "bread_rack": [{}], "dough_table": [{}],
    "shelving": [{}, {"goods": "cloth", "seed": 1}, {"goods": "grocer", "double": False, "d": 0.42, "w": 2.2, "seed": 2}, {"goods": "bread", "double": False, "d": 0.45, "w": 2.0, "wood": "tb_bare", "seed": 3},
                 {"goods": "pots", "w": 2.4, "d": 1.0, "h": 2.2, "wood": "tb_bare", "seed": 4}, {"goods": "files", "double": False, "d": 0.36, "w": 1.8, "h": 2.1, "wood": "tb_grey", "seed": 5}],
    "shop_counter": [{}, {"kind": "bread", "wood": "tb_turquoise", "seed": 1}, {"kind": "cloth", "wood": "tb_walnut", "seed": 2}], "sewing_table": [{}],
    "cinema_seats": [{}], "seat_row": [{}], "cinema_screen": [{}], "ticket_booth": [{}], "projector": [{}], "snack_bar": [{}],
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
    "date_palm": "a cylinder 0.25 m round for the trunk", "young_palm": "a cylinder 0.3 m round", "bougainvillea": "none", "tree": "a cylinder 0.3 m round for the trunk", "pots": "a box 0.4 m high, or none",
    "grass": "none", "planter": "a box to `h`", "cactus": "none, or a box 0.8 m high",
    "saloon": "a box to 0.95 m, and one 1.2 x 2.0 to 1.42 m for the cabin; barricade: one box to 2.2 m", "van": "a box", "coach": "a box; its door is not a way in", "bus_wreck": "a box",
    "lorry": "a box", "flatbed": "the cab, and a box to 1.25 m for the bed", "overturned_truck": "a box; the sacks: none", "scooter": "a box 0.45 x 1.6 x 1.0", "donkey_cart": "a box 1.3 x 1.8 x 1.1",
    "fountain": "an octagon 0.7 m high, a cylinder 0.8 m round to 1.3 m and 0.45 to `h`", "well": "a cylinder 0.75 m round to 0.75 m, four posts, a clip box over the roof", "kiosk": "a box; guard: a box, its door is not a way in",
    "poster_column": "a cylinder", "bus_shelter": "back and side walls, the roof, the bench", "shop_sign": "none", "blade_sign": "none", "vertical_sign": "none", "marquee": "a clip box", "posters": "none", "wall_paint": "none",
    "road_sign": "none", "sandbags": "a box to `h`, or two for a bend", "road_block": "a box 0.8 m high", "tyres": "a cylinder", "barricade": "a box to 2.3 m", "barrier_gate": "the post; the pole: a box at 1 m",
    "bollards": "cylinders; the chains: none", "power_pole": "a cylinder 0.2 m round", "cable_run": "none", "wall_cables": "none", "ac_unit": "none", "meters": "none", "sat_dish": "none", "water_tank": "a cylinder",
    "laundry": "none", "luggage": "a box 0.5 m high, or none", "crates": "a box", "bins": "a box 0.85 m high", "litter": "none", "utility_hut": "a box", "kiln": "a cylinder 1.2 m round to 1.4 m", "dye_vats": "a box 0.9 m high",
    "bench": "a box 0.48 m high", "gas_bottles": "a box 0.6 m high",
    "chair": "none, or a box 0.45 m high", "cafe_table": "a cylinder 0.35 m round and 0.76 high", "divan": "a box 0.52 m high", "hotel_desk": "the counter 1.08 m high, the rack a box 0.4 deep to `h`",
    "lounge": "the seats 0.45 m high, the screen a wall to `h`", "bed": "a box 0.55 m high", "wardrobe": "a box; the open door: none", "bedside": "a box or none", "dresser": "a box", "washbasin": "a box 0.85 m high",
    "tile_floor": "none", "tea_counter": "the counter 1.05 m high, the wall to `h`, the bench 0.45 m high", "police_desk": "the counter 1.05 m high, the screen a wall to `h`, two benches", "notice_board": "none",
    "lockers": "a box 1.0 deep to `h`, two benches 0.44 m high", "filing_cabinet": "a box", "office_desk": "a box 0.76 m high", "cell_bars": "a wall either side of the gate that shots pass, and the gate", "cell_bunk": "a box 0.45 m high",
    "car_lift": "a box 0.55 to 1.5 m up for the car, a low box for the lift; or one box", "tool_wall": "none", "workbench": "a box 0.9 m high", "tyre_rack": "a box", "engine_hoist": "its legs 0.16 m high, the post, the engine",
    "bread_oven": "a box to `h` - 0.4", "bread_rack": "a box", "dough_table": "a box 0.86 m high", "shelving": "a box to `h` as deep as the shelves, one 0.5 m high for the sacks", "shop_counter": "a box 0.98 m high",
    "sewing_table": "a box 0.76 m high", "cinema_seats": "the hoarding a wall to `h`, the seats 0.65 m high", "seat_row": "a box 0.9 m high", "cinema_screen": "none: the wall", "ticket_booth": "a box",
    "projector": "a box", "snack_bar": "a box 1.0 m high, the popcorn machine to 1.8",
    "ceiling_fan": "none", "pendant": "none", "tube_light": "none", "wall_lamp": "none",
    "far_town": "none (out of reach)", "far_minaret": "none", "wadi": "none", "broken_bridge": "none past the map's edge", "scrub": "none",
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


half = math.pi / 2
# Small scenes to judge the pieces together: (model, x, z, yaw, y, its parameters).
SCENES = {
    # A gate across the far end, houses down both sides, stalls under canvas,
    # a taxi, palms, wires. Stand at (0, 1.7, 14) looking toward -z.
    "street": (
        ("gate_portal", 0, -14.0, 0, 0, {}), ("house_front", -5.0, 2.0, half, 0, {"w": 9.0, "seed": 3}), ("house_front", -5.0, -7.5, half, 0, {"w": 9.0, "seed": 5}),
        ("house_front", 5.0, 3.0, -half, 0, {"w": 9.0, "seed": 4}), ("house_front", 5.0, -6.5, -half, 0, {"w": 9.0, "seed": 8}), ("stall", -3.6, 0.0, half, 0, {"goods": "spice"}),
        ("stall", -3.6, -5.0, half, 0, {"goods": "brass", "colors": "teal", "seed": 2}), ("saloon", 2.9, 1.0, 0.06, 0, {}), ("canvas_span", 0, -3.4, 0, 4.6, {"length": 9.6}), ("canvas_span", 0, -8.0, 0, 4.9, {"length": 9.6, "colors": "teal", "seed": 2}),
        ("date_palm", 3.9, -10.4, 0, 0, {"h": 7.0}), ("date_palm", -3.8, 8.5, 1.0, 0, {"h": 5.2, "seed": 1}), ("power_pole", 4.4, 6.4, -half, 0, {}), ("cable_run", -4.8, 5.4, 0, 6.6, {"length": 9.6}),
        ("shop_sign", -4.96, 2.0, half, 3.0, {"name": "spices"}), ("shop_sign", 4.96, 3.0, -half, 3.1, {"name": "hotel", "w": 3.2}), ("luggage", 1.6, 5.0, 0.4, 0, {}), ("litter", 0, 3, 0, 0, {"w": 7, "d": 12, "count": 26}),
        ("spice_sacks", 3.9, -3.6, -half, 0, {}), ("rug_stack", -3.7, 4.2, half, 0, {}), ("posters", 4.94, -9.6, -half, 0.9, {}), ("bollards", 0, 9.4, 0, 0, {"count": 3}), ("ac_unit", 4.96, -5.0, -half, 3.6, {}),
        ("lamp_string", 0, 0.6, 0, 4.4, {"length": 9.4}), ("handcart", 1.2, -9.0, 0.7, 0, {}), ("pots", -4.6, 6.2, half, 0, {}), ("bougainvillea", -4.98, 7.0, half, 0, {"h": 3.4}),
    ),
    # Rooms: stand at (0, 1.6, 4) looking toward -z.
    "hotel_hall": (
        ("room", 0, 0, 0, 0, {"look": "pl_mint"}), ("tile_floor", 0, 0.5, 0, 0, {"w": 7.4, "d": 5.6}), ("hotel_desk", 1.6, -1.8, 0, 0, {}), ("lounge", -2.2, -0.2, half, 0, {}), ("ceiling_fan", 0.2, 0.2, 0, 3.6, {"light": True}),
        ("pendant", 1.6, -1.2, 0, 3.6, {"kind": "brass"}), ("wall_lamp", -1.4, -3.0, 0, 2.1, {}), ("pots", 3.4, 0.9, 0, 0, {"count": 2, "w": 0.7}), ("luggage", 0.6, 0.9, 0.3, 0, {"count": 4, "w": 1.2}), ("bedside", 3.6, -0.6, -half, 0, {}),
    ),
    "hotel_room": (
        ("room", 0, 0, 0, 0, {"w": 5.4, "d": 4.6, "h": 3.1, "look": "pl_rose", "low": "pl_terracotta", "floor": "cement_tile_rose"}), ("bed", -1.2, -1.2, 0, 0, {"w": 1.35, "cover": "cl_teal"}), ("bedside", -2.2, -2.0, 0, 0, {}),
        ("wardrobe", 0.6, -2.0, 0, 0, {}), ("dresser", 2.4, -0.4, -half, 0, {}), ("washbasin", -2.7, 0.7, half, 0, {}), ("chair", 1.5, 0.8, 0.8, 0, {"fallen": True}), ("ceiling_fan", 0, 0, 0, 3.1, {}), ("wall_lamp", -0.4, -2.3, 0, 1.7, {}),
    ),
    "tea_room": (
        ("room", 0, 0, 0, 0, {"look": "pl_mint", "low": "pl_indigo"}), ("tea_counter", 1.6, -1.7, 0, 0, {}), ("divan", -3.55, -0.2, half, 0, {"w": 3.2, "tiled": True}), ("cafe_table", -2.2, -0.9, 0, 0, {}), ("cafe_table", -2.0, 1.3, 1, 0, {"chairs": True, "seed": 2}),
        ("cafe_table", 1.0, 1.3, 2, 0, {"seed": 3}), ("pendant", -2.2, -0.6, 0, 3.6, {"kind": "pierced"}), ("pendant", 0.8, 0.6, 0, 3.6, {"kind": "pierced", "seed": 1}), ("hanging_rugs", -1.6, -3.0, 0, 0.6, {"count": 2, "w": 2.2}),
    ),
    "garage_bay": (
        ("room", 0, 0, 0, 0, {"w": 10.0, "d": 7.0, "h": 4.0, "look": "pl_grey", "low": "pl_blue", "floor": "sidewalk"}), ("car_lift", 0, -0.4, 0.5, 0, {}), ("workbench", -3.0, -3.1, 0, 0, {}), ("tool_wall", -3.0, -3.5, 0, 1.2, {}), ("tyre_rack", 1.6, -3.2, 0, 0, {}),
        ("engine_hoist", 3.8, -0.9, -0.6, 0, {}), ("tube_light", -2.0, -1.5, 0, 4.0, {"drop": 0.8}), ("tube_light", 1.6, -1.0, 0, 4.0, {"drop": 0.8, "seed": 1}), ("tyres", -4.4, 0.4, 0, 0, {}),
    ),
    "bake_house": (
        ("room", 0, 0, 0, 0, {"look": "pl_chalk", "low": "pl_mint", "floor": "flags"}), ("bread_oven", -1.6, -2.2, 0, 0, {}), ("dough_table", 1.6, -0.9, 0.1, 0, {}), ("bread_rack", 3.3, -2.3, -0.3, 0, {}), ("shelving", 3.7, 0.4, -half, 0, {"goods": "bread", "double": False, "d": 0.42, "w": 2.2, "wood": "tb_bare"}),
        ("shop_counter", -2.6, 1.2, half, 0, {"kind": "bread", "wood": "tb_turquoise"}), ("flour_sacks", 0.7, -2.4, 0, 0, {}), ("pendant", 0.6, -0.6, 0, 3.6, {"kind": "enamel"}),
    ),
    "picture_house": (
        ("room", 0, 0, 0, 0, {"w": 13.0, "d": 9.0, "h": 7.0, "look": "pl_terracotta", "low": "pl_scorched", "floor": "flags_dark"}), ("cinema_screen", 0, -4.5, 0, 1.5, {}), ("cinema_seats", -2.6, 0.2, 0, 0, {}), ("seat_row", 2.6, -0.6, math.pi, 0, {}),
        ("seat_row", 2.6, 0.6, math.pi, 0, {"seed": 2}), ("projector", 4.9, 2.4, math.pi, 0, {}), ("wall_lamp", -6.5, -1.0, half, 3.0, {"kind": "fan"}), ("wall_lamp", 6.5, -1.0, -half, 3.0, {"kind": "fan"}), ("snack_bar", -4.4, 3.0, half, 0, {}),
    ),
    "charge_room": (
        ("room", 0, 0, 0, 0, {"w": 9.0, "d": 7.0, "look": "pl_sand", "low": "pl_blue", "floor": "cement_tile"}), ("police_desk", 1.2, 0.0, 0, 0, {}), ("cell_bars", -2.8, -1.4, 0, 0, {"w": 3.4, "h": 3.6}), ("cell_bunk", -3.0, -3.1, 0, 0, {}), ("notice_board", 0.6, -3.5, 0, 1.7, {}),
        ("filing_cabinet", 2.4, -3.1, 0, 0, {}), ("shelving", 3.8, -3.3, 0, 0, {"goods": "files", "double": False, "d": 0.36, "w": 1.4, "wood": "tb_grey"}), ("office_desk", 0.4, -2.0, math.pi, 0, {}), ("pendant", 1.0, -1.0, 0, 3.6, {"kind": "globe"}), ("chair", -2.8, 1.6, 1.2, 0, {"style": "plastic"}),
    ),
    # The map's south edge: the riverbed, the bridge, town on both banks.
    # Stand at (0, 3, -6) looking toward +z.
    "crossing": (
        ("wadi", 0, 0, 0, 0, {"length": 200.0}), ("broken_bridge", 16.0, 0, 0, 0, {}), ("far_town", -46.0, 78.0, math.pi, 0, {"rows": 1, "d": 11.0, "w": 36.0, "seed": 4}),
        ("scrub", 6.0, 72.0, 0, 0, {"palms": 5}), ("scrub", 50.0, 74.0, 0, 0, {"palms": 4, "seed": 3}), ("far_town", 78.0, 84.0, math.pi, 0, {"rows": 1, "d": 11.0, "w": 30.0, "seed": 6}),
    ),
}


def room(b, w=8.0, d=6.0, h=3.6, look="pl_mint", low="pl_blue", floor="cement_tile", seed=0):
    """Three walls and half a ceiling round a scene's furniture, open to +z."""
    box = saffron_arch.K.box
    box(b, -w / 2, w / 2, -0.1, 0, -d / 2, d / 2 + 2, floor)
    for x0, x1, z0, z1 in ((-w / 2 - 0.3, -w / 2, -d / 2, d / 2 + 2), (w / 2, w / 2 + 0.3, -d / 2, d / 2 + 2), (-w / 2, w / 2, -d / 2 - 0.3, -d / 2)):
        box(b, x0, x1, 1.15, h, z0, z1, look)
        box(b, x0, x1, 0, 1.15, z0, z1, low)
    box(b, -w / 2 - 0.3, w / 2 + 0.3, h, h + 0.3, -d / 2 - 0.3, d / 2 + 1, look)
    saffron_arch.K.finish(b, seed=seed, dust=0.1, dirt=0.4)


def scene(b, models, name):
    """Places the parts of one of SCENES, each with its own finish."""
    for part in SCENES[name]:
        name, x, z, yaw, y, params = part
        inner = SM.Model(b._part_geo)
        room(inner, **params) if name == "room" else models["saf_" + name](inner, **params)
        m = saffron_arch.K.move(x, y, z, yaw=yaw)
        for src, dst in ((inner.main, b.main), (inner.detail, b.detail)):
            for look, v, *rest in src.pieces:
                dst.add(look, [tuple(m @ saffron_arch.K.Vector(p)) for p in v], *rest)
