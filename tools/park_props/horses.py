"""Playland's carousel gallopers, for tools/park_props/rides.py. The carving is Poly Haven's CC0
`horse_statue_01`, tipped down off its rearing stand into a gallop, its neck lifted and its hind legs and
tail thrown out; everything it wears (blanket, saddle, straps, jewels) is modelled here onto its hide.
One carving is baked, pale, and dyed four ways."""

from __future__ import annotations

import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

from lived_in import looks, pieces_a
from lived_in import shapes as s
from park_props import palette as p

TAU = 2 * math.pi
SIZE = 1.62  # the statue is 1 m tall; a galloper is 1.5 m from nose to tail

# The statue's UV islands by where their middles lie on its sheet: which part each is.
ISLANDS = {
    "head": [(0.496, 0.831), (0.62, 0.085)],
    "hide": [(0.25, 0.262), (0.234, 0.686), (0.87, 0.14), (0.754, 0.534), (0.922, 0.163), (0.575, 0.302), (0.968, 0.014), (0.663, 0.009),
             (0.392, 0.137), (0.372, 0.109), (0.284, 0.018), (0.84, 0.008)],
    "near": [(0.231, 0.533)], "off": [(0.509, 0.56), (0.141, 0.093)],
    "mane": [(0.085, 0.846), (0.253, 0.848), (0.948, 0.962), (0.885, 0.306), (0.031, 0.034), (0.088, 0.12), (0.931, 0.097), (0.009, 0.113)],
    "tail": [(0.621, 0.12), (0.228, 0.042), (0.075, 0.67), (0.539, 0.274), (0.405, 0.013), (0.767, 0.025), (0.783, 0.053), (0.806, 0.08)],
    "stand": [(0.763, 0.813), (0.724, 0.359), (0.31, 0.956), (0.966, 0.335), (0.311, 0.982), (0.99, 0.311)],
}


def step(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def bend(co, pivot, degrees, weight):
    """Turns points about y at `pivot` (x, z), each by its share."""
    a = np.radians(degrees) * weight
    x, z = co[:, 0] - pivot[0], co[:, 2] - pivot[1]
    out = co.copy()
    out[:, 0] = pivot[0] + x * np.cos(a) + z * np.sin(a)
    out[:, 2] = pivot[1] - x * np.sin(a) + z * np.cos(a)
    return out


def sorted_islands(obj):
    """The part every face of the statue belongs to."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uv = bm.loops.layers.uv["src"]
    known = [(np.array(at), part) for part, all_ in ISLANDS.items() for at in all_]
    found: dict = {}
    for face in bm.faces:
        if face in found:
            continue
        group, todo = {face}, [face]
        while todo:
            for loop in todo.pop().loops:
                ends = (loop.vert, loop[uv].uv), (loop.link_loop_next.vert, loop.link_loop_next[uv].uv)
                for other in loop.edge.link_loops:
                    if other.face not in group:
                        there = {x.vert: x[uv].uv for x in other.face.loops}
                        if all((there[v] - at).length < 1e-5 for v, at in ends):
                            group.add(other.face)
                            todo.append(other.face)
        middle = np.mean([loop[uv].uv for f in group for loop in f.loops], axis=0)
        part = min(known, key=lambda k: np.linalg.norm(k[0] - middle))[1]
        found |= dict.fromkeys(group, part)
    parts = [found[f] for f in bm.faces]
    bm.free()
    return parts


def hide_look():
    """Pale enamel over the scan's own carving; hooves, nostrils and creases painted dark."""
    if "gallop" in looks._made:
        return looks._made["gallop"]
    material = bpy.data.materials.new("gallop")
    n = looks.Nodes(material)
    folder = looks.CACHE / "horse_statue_01/textures"
    uv = n.add("ShaderNodeUVMap", uv_map="src").outputs[0]
    maps = {}
    for kind in ("nor_gl", "arm"):
        image = bpy.data.images.load(str(folder / f"horse_statue_01_{kind}_1k.jpg"), check_existing=True)
        image.colorspace_settings.name = "Non-Color"
        maps[kind] = n.add("ShaderNodeTexImage", {0: uv}, image=image).outputs[0]
    crease = n.add("ShaderNodeSeparateColor", {0: maps["arm"]}).outputs[0]
    dark = n.add("ShaderNodeAttribute", attribute_name="dark").outputs["Fac"]
    shade = n.math("ADD", n.math("MULTIPLY", n.noise(0.3), 0.12), 0.9)
    base = n.add("ShaderNodeVectorMath", {0: (0.86, 0.85, 0.83), "Scale": shade}, operation="SCALE").outputs[0]
    base = n.mix(n.math("SUBTRACT", 1.0, n.ramp(crease, 0.25, 0.95)), base, (0.30, 0.25, 0.22))
    base = n.mix(n.ramp(dark, 0.4, 0.6), base, (0.045, 0.032, 0.026))
    rough = n.blend(n.ramp(crease, 0.2, 0.9), 0.5, 0.2)
    normal = n.add("ShaderNodeNormalMap", {0: 1.25, 1: maps["nor_gl"]}, uv_map="src").outputs[0]
    n.add("ShaderNodeOutputMaterial", {0: n.add("ShaderNodeBsdfPrincipled", {"Base Color": base, "Roughness": rough, "Normal": normal}).outputs[0]})
    looks._made["gallop"] = material
    return material


def carving(tris=(3600, 1500)):
    """(hide, hair) in the pose, facing -x, the pole at the origin, hooves over the floor."""
    obj = pieces_a.model("horse_statue_01", tris=10**6, height=1.0)
    s.move(obj, (0, 0, -.5))
    s.move(obj, (0, 0, .5), (0, -34, 0))
    parts = sorted_islands(obj)
    co, bm = s.points(obj), bmesh.new()
    bm.from_mesh(obj.data)
    of = {k: np.zeros(len(co), bool) for k in ISLANDS}
    for face, part in zip(bm.faces, parts):
        for v in face.verts:
            of[part][v.index] = True
    neck = step(-(co[:, 0] + .10) * .8 + (co[:, 2] - .62) * .6, 0.0, .17) * ~(of["near"] | of["off"] | of["tail"])
    neck *= step(-co[:, 0], .06, .12) * step(co[:, 2], .50, .60)
    out = bend(co, (-.15, .64), 13, neck)
    knee = step(-co[:, 2], -.50, -.36)
    for side, thigh, shin in (("near", 30, -8), ("off", 14, 4)):
        mine = knee * of[side]
        out = np.where(of[side][:, None], bend(bend(co, (.21, .335), shin, step(-co[:, 2], -.36, -.30)), (.20, .50), -thigh, mine), out)
    tail = of["tail"] * step(np.hypot(co[:, 0] - .275, co[:, 2] - .595), .0, .12)
    out = np.where(of["tail"][:, None], bend(co, (.275, .595), -38, tail), out)
    for v, at in zip(bm.verts, out):
        v.co = at
    hair = bm.faces.layers.int.new("hair")
    stand = [f for f, part in zip(bm.faces, parts) if part == "stand"]
    for face, part in zip(bm.faces, parts):
        face[hair] = part in ("mane", "tail")
    bmesh.ops.delete(bm, geom=stand, context="FACES")
    holes = [e for e in bm.edges if e.is_boundary]
    bmesh.ops.holes_fill(bm, edges=holes, sides=0)
    bm.to_mesh(obj.data)
    bm.free()
    shift = np.array([-.02, .004, .33])
    out = out * SIZE + shift
    s.move(obj, tuple(shift), scale=SIZE)
    tips = []  # the ends of the four hooves, for the paint
    legs = {"near": of["near"], "off": of["off"]}
    fore = of["hide"] & (out[:, 2] < 1.06) & (out[:, 0] < -.12)
    legs |= {"fore": fore & (out[:, 1] < 0), "fore off": fore & (out[:, 1] > 0)}
    for mask in legs.values():
        tips.append(out[mask][out[mask][:, 2].argmin()])
    FACE["points"], FACE["tips"] = out[of["head"]], np.array(tips)
    pair = []
    for want, count in ((0, tris[0]), (1, tris[1])):
        piece = s.copy(obj)
        bm = bmesh.new()
        bm.from_mesh(piece.data)
        layer = bm.faces.layers.int["hair"]
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f[layer] != want], context="FACES")
        bm.to_mesh(piece.data)
        bm.free()
        s.cut(piece, count, 0)
        co = s.points(piece)
        far = np.min(np.linalg.norm(co[:, None] - FACE["tips"][None], axis=2), axis=1)
        layer = piece.data.attributes.new("dark", "FLOAT", "POINT")
        layer.data.foreach_set("value", (1 - step(far, .05, .12) if not want else np.zeros(len(co))).astype(np.float32))
        pair.append(s.finish(piece, hide_look(), weight=1.0, angle=70))
    pieces_a.away(obj)
    return pair


# What they wear ------------------------------------------------------------


class Hide:
    """The horse's own surface, to lay leather on."""

    def __init__(self, obj):
        self.tree = BVHTree.FromPolygons([tuple(c) for c in s.points(obj)], [tuple(f.vertices) for f in obj.data.polygons])
        q = FACE["points"]
        middle = q.mean(0)
        axis = np.linalg.svd(q - middle, full_matrices=False)[2][0]
        self.down = axis * -np.sign(axis[2])  # along the face, from the poll to the muzzle
        side = np.array([-.48, .83, .37])  # from the near ear and nostril to the off ones: the head is turned
        side -= self.down * (side @ self.down)
        self.side = side / np.linalg.norm(side)
        self.brow = np.cross(self.side, self.down)
        self.brow *= -np.sign(self.brow[0])  # out of the forehead
        run = (q - middle) @ self.down
        self.poll, self.long = middle + self.down * run.min(), run.max() - run.min()

    def hit(self, start, toward, lift=0.0, reach=2.0):
        """Where a ray meets the hide, `lift` out along the ray, and which way the hide faces there."""
        d = Vector(toward).normalized()
        at, n, _, _ = self.tree.ray_cast(Vector(start), d, reach)
        return (None, None) if at is None else (np.array(at - d * lift), np.array(n))

    def round(self, centre, out, up, angle, lift=0.0, far=0.6):
        """The hide at `angle` (degrees) round `centre`: 0 is `out`, 90 is `up`."""
        a = math.radians(angle)
        d = np.array(out) * math.cos(a) + np.array(up) * math.sin(a)
        d /= np.linalg.norm(d)
        at, n = self.hit(np.array(centre) + d * far, -d, lift)
        return (np.array(centre) + d * .05, d) if at is None else (at, n)

    def face(self, share, angle, lift=0.0):
        """The head's skin `share` of the way from poll to muzzle, `angle` round from the forehead."""
        a, middle = math.radians(angle), self.poll + self.down * self.long * share
        d = self.brow * math.cos(a) + self.side * math.sin(a)
        at, n = self.hit(middle, d, -lift)  # from inside, so the neck and the mane are never in the way
        return at, n


def ribbon(look, spots, wide, thick, tint=(1, 1, 1), closed=False, weight=1.0):
    """A strap: `spots` are (point, normal) along it; it stands `thick` proud with its edges turned under."""
    at = np.array([q for q, _ in spots])
    n = np.array([m for _, m in spots])
    for _ in range(2):
        n[1:-1] = (n[:-2] + 2 * n[1:-1] + n[2:]) / 4
    n /= np.linalg.norm(n, axis=1)[:, None]
    t = np.roll(at, -1, 0) - np.roll(at, 1, 0) if closed else np.gradient(at, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None]
    side = np.cross(n, t)
    side /= np.linalg.norm(side, axis=1)[:, None]
    section = ((.5, -.006), (.42, thick), (-.42, thick), (-.5, -.006))
    count = len(at)
    run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(at, axis=0), axis=1))])

    def place(u, v):
        i = round(v * (count - 1 if not closed else count)) % count
        a, h = section[round(u * 3)]
        return at[i] + side[i] * a * wide + n[i] * h

    return s.sheet(look, place, 3, count if closed else count - 1, (wide * 1.3, run[-1]), tint, weight, angle=50)


def dome(look, at, normal, r, high=.55, sides=8, rows=2, weight=1.5):
    """A jewel or a boss."""
    profile = [(r * math.cos(a), r * high * math.sin(a)) for a in np.linspace(0, math.pi / 2, rows + 1)]
    profile[-1] = (0.0, r * high)
    obj = s.turned(look, profile, sides, weight=weight, angle=75)
    obj.data.transform(Vector(normal).to_track_quat("Z", "Y").to_matrix().to_4x4())
    return s.move(obj, tuple(at))


def gilt():
    return looks.look("gilt", None, (0.86, 0.52, 0.12), rough=0.24, metal=0.9, patchy=0.15, patch=0.05, dirt=0.6, dirt_at=0.02, grime=(0.10, 0.045, 0.012))


def barley():
    """Twisted brass: the twist is in the relief."""
    if "barley" in looks._made:
        return looks._made["barley"]
    material = bpy.data.materials.new("barley")
    n = looks.Nodes(material)
    uv = n.add("ShaderNodeSeparateXYZ", {0: n.add("ShaderNodeUVMap", uv_map="src").outputs[0]})
    turn = n.math("ADD", n.math("MULTIPLY", uv.outputs[0], 3 / (TAU * POLE)), n.math("MULTIPLY", uv.outputs[1], 5 / .65))
    wave = n.math("ABSOLUTE", n.math("SINE", n.math("MULTIPLY", turn, math.pi)))
    height = n.math("POWER", wave, .6)
    base = n.mix(n.ramp(height, .1, .75), (0.22, 0.095, 0.02), (0.90, 0.58, 0.16))
    normal = n.add("ShaderNodeBump", {"Strength": 1.0, "Distance": .009, "Height": height}).outputs[0]
    rough = n.blend(n.ramp(height, .1, .7), .6, .2)
    n.add("ShaderNodeOutputMaterial", {0: n.add("ShaderNodeBsdfPrincipled", {"Base Color": base, "Roughness": rough, "Metallic": .9, "Normal": normal}).outputs[0]})
    looks._made["barley"] = material
    return material


def barrel(hide, x, angle, lift):
    """The hide round the barrel at `x`: angle 0 is the spine, + the off side."""
    return hide.round((x, 0, 1.16), (0, 0, 1), (0, 1, 0), angle, lift)


def cloth(hide, look, x0, x1, half, lift, nu, nv, prn=False, weight=1.0):
    """A cover over the back from x0 to x1, `half(u)` degrees down each side, `lift(u, v)` proud; and its rim."""
    r = np.empty((nu + 1, nv + 1, 3))
    for i in range(nu + 1):
        for j in range(nv + 1):
            u, v = i / nu, j / nv
            r[i, j] = barrel(hide, x0 + (x1 - x0) * u, (2 * v - 1) * half(u), lift(u, 2 * v - 1))[0]
    for _ in range(2):  # it bridges the hollows
        q = r.copy()
        q[1:-1, 1:-1] = (r[:-2, 1:-1] + r[2:, 1:-1] + r[1:-1, :-2] + r[1:-1, 2:] + 2 * r[1:-1, 1:-1]) / 6
        r = np.where((np.linalg.norm(q - (0, 0, 1.16), axis=2) > np.linalg.norm(r - (0, 0, 1.16), axis=2))[..., None], q, r * .7 + q * .3)
    wide = np.linalg.norm(np.diff(r[nu // 2], axis=0), axis=1).sum()
    obj = s.sheet(look, lambda u, v: r[round(u * nu), round(v * nv)], nu, nv, (x1 - x0, wide), prn=prn, weight=weight)
    rim = [r[i, 0] for i in range(nu)] + [r[nu, j] for j in range(nv)] + [r[i, nv] for i in range(nu, 0, -1)] + [r[0, j] for j in range(nv, 0, -1)]
    return obj, np.array(rim)


def tack(hide):
    """What all four wear alike: (leather to dye, saddle to dye, gilding, jewels to dye)."""
    strap = p.gloss("strap", (0.82, 0.80, 0.77), rough=0.35)
    seat_look = looks.look("saddle", "brown_leather", (0.80, 0.78, 0.75), chroma=0.0, contrast=0.35, size=0.4, rough=0.38, bump=0.6, dirt=0.6, dirt_at=0.05)
    jewel = p.gloss("jewel", (0.85, 0.85, 0.86), rough=0.08, wear=0)
    gold = gilt()
    leather, seat, gilding, gems = [], [], [], []

    # The saddle: a dipped seat between a pommel and a high cantle, on short flaps.
    def lift(u, v):
        bow = max(0.0, math.cos(v * 1.45)) ** .8
        return .024 + bow * (.050 * math.exp(-(u / .16) ** 2) + .098 * math.exp(-((1 - u) / .15) ** 2) + .012)

    def half(u):
        return 38 + 46 * math.sin(math.pi * min(1, .12 + u * .95)) ** 1.5

    saddle, rim = cloth(hide, seat_look, .015, .300, half, lift, 12, 16)
    under, _ = cloth(hide, seat_look, .015, .300, half, lambda u, v: .014, 12, 16, weight=.5)
    top, flat = s.points(saddle), s.points(under)
    edge = np.array([j in (0, 16) or i in (0, 12) for j in range(17) for i in range(13)])
    s.set_points(under, np.where(edge[:, None], top, flat))  # its underside, seen past the cantle
    under.data.flip_normals()
    seat += [saddle, under]
    gilding.append(s.rope(gold, s.curve(rim, count=46, closed=True)[:-1], .014, 5, closed=True))
    for side in (-1, 1):  # a carved scroll on each flap
        spots = [barrel(hide, .155 + .05 * math.cos(a) * (1 - a / 9), side * (57 + 15 * math.sin(a) * (1 - a / 9)), .036) for a in np.linspace(0, 7.2, 13)]
        gilding.append(s.rope(gold, [q for q, _ in spots], .010, 4, taper=np.linspace(.6, 1.2, 13), ends=False))
        at, n = barrel(hide, .16, side * 57, .034)
        gems.append(dome(jewel, at, n, .017))
        # the stirrup, on its strap
        x = .115
        spots = [barrel(hide, x, side * a, .032) for a in np.linspace(60, 96, 6)]
        end = spots[-1][0]
        spots += [(end + (0, 0, -.05), spots[-1][1]), (end + (0, 0, -.10), spots[-1][1])]
        leather.append(ribbon(strap, spots, .026, .006))
        leather.append(ribbon(strap, [(q, -n) for q, n in spots[-4:]], .026, .002))
        foot = end + (0, side * .003, -.10)
        loop = [foot + np.array(q) for q in ((0, 0, .008), (.030, 0, -.022), (.044, 0, -.070), (.040, 0, -.092), (0, 0, -.096), (-.040, 0, -.092), (-.044, 0, -.070), (-.030, 0, -.022))]
        gilding.append(s.rope(gold, loop, .012, 5, closed=True))

    # The breast collar, hung with jewels.
    def chest(angle):
        dip = .045 * math.cos(math.radians(angle)) ** 2
        return hide.round((-.02, 0, 1.225 - dip), (-1, 0, 0), (0, 1, 0), angle, .004)

    leather.append(ribbon(strap, [chest(a) for a in np.linspace(-104, 104, 27)], .050, .009))
    for k, a in enumerate(np.linspace(-90, 90, 11)):
        at, n = chest(a)
        big = k % 2 == 1
        gilding.append(dome(gold, at + n * .007, n, .026 if big else .015, .5, 10 if big else 7))
        if big:
            gems.append(dome(jewel, at + n * .014, n, .017, .8))

    # Over the rump to the tail, with a strap down each haunch.
    def spine(x):
        at, n = hide.hit((x, 0, 2), (0, 0, -1), .004)
        return at, n

    back = [spine(x) for x in np.linspace(.325, .462, 7)]
    leather.append(ribbon(strap, back, .034, .008))
    for at, n in back[1::2]:
        gilding.append(dome(gold, at + n * .006, n, .017, .5, 8))
        gems.append(dome(jewel, at + n * .010, n, .011, .8, 6))
    for x, low, side in ((.385, 78, -1), (.385, 78, 1)):
        fall = [barrel(hide, x + .05 * (a / 78) ** 2, side * a, .004) for a in np.linspace(3, low, 9)]
        leather.append(ribbon(strap, fall, .030, .007))
        for at, n in (fall[3], fall[5], fall[7]):
            gilding.append(dome(gold, at + n * .005, n, .015, .5, 7))
        at, n = fall[-1]
        gilding.append(dome(gold, at + n * .004, n, .030, .45, 10))
        gems.append(dome(jewel, at + n * .013, n, .018, .8))
        # a swag from the blanket to the haunch
        sag = [barrel(hide, .325 + (.435 - .325) * t, side * (62 + 16 * t + 12 * math.sin(math.pi * t)), .004) for t in np.linspace(0, 1, 6)]
        leather.append(ribbon(strap, sag, .024, .006))

    # The bridle: noseband, browband, cheek straps, bit and reins.
    for share, wide, reach in ((.70, .024, 360), (.27, .026, 98)):
        ring = [hide.face(share, a, .003) for a in (np.linspace(0, 360, 17)[:-1] if reach == 360 else np.linspace(-reach, reach, 11))]
        leather.append(ribbon(strap, ring, wide, .006, closed=reach == 360))
        ring = [hide.face(share, 0, .003)]
        at, n = ring[0]
        gilding.append(dome(gold, at + n * .004, n, .019, .5, 8))
        gems.append(dome(jewel, at + n * .010, n, .012, .8, 6))
    for side in (-1, 1):
        cheek = [hide.face(t, side * (94 + 14 * t), .003) for t in np.linspace(.27, .72, 6)]
        leather.append(ribbon(strap, cheek, .020, .006))
        for at, n in (cheek[0], cheek[-1]):
            gilding.append(dome(gold, at + n * .003, n, .021, .4, 9))
        gems.append(dome(jewel, cheek[0][0] + cheek[0][1] * .008, cheek[0][1], .013, .8, 6))
        # the rein, along the neck to the pommel
        a, b = cheek[-1][0] + cheek[-1][1] * .012, np.array([.03, side * .045, spine(.03)[0][2] + .055])
        rein = np.array([a + (b - a) * t + np.array([0, side * .065, -.10]) * math.sin(math.pi * t) for t in np.linspace(0, 1, 12)])
        for turn in range(5):
            if turn:
                rein[1:-1] = (rein[:-2] + rein[2:] + 2 * rein[1:-1]) / 4
            for k, q in enumerate(rein[1:], 1):
                near, n, _, _ = hide.tree.find_nearest(Vector(q))
                if (Vector(q) - near).dot(n) < .012:
                    rein[k] = near + n * .012
        leather.append(s.rope(strap, s.curve(rein, count=13), .013, 4, ends=False))
    # The girth.
    leather.append(ribbon(strap, [barrel(hide, .12, a, .003) for a in np.linspace(84, 276, 15)], .036, .006))
    return leather, seat, gilding, gems


def eyes(hide):
    """Dark glass eyes in a painted lid, with the painter's dot of light."""
    lid, dark = p.gloss("eyelid", (0.05, 0.03, 0.022), rough=0.4, wear=0), p.gloss("eyedark", (0.030, 0.014, 0.007), rough=0.05, wear=0)
    white = p.gloss("eyewhite", (0.9, 0.9, 0.88), rough=0.1, wear=0)
    parts = []
    for side in (-1, 1):
        at, n = hide.face(EYE[0], side * EYE[1], 0)
        ahead = np.cross(n, np.cross(hide.down, n))
        ahead /= np.linalg.norm(ahead)
        for look, r, out, long in ((lid, .0138, -.001, 1.45), (dark, .0110, .0012, 1.30)):
            obj = dome(look, (0, 0, 0), (0, 0, 1), r, .6 if look is not lid else .4, 10)
            m = Matrix((ahead * long, np.cross(n, ahead), n)).transposed()
            obj.data.transform(m.to_4x4())
            parts.append(s.move(obj, tuple(at + n * out)))
        parts.append(dome(white, at + n * .0085 - ahead * .004 + np.array([0, 0, .0045]), n, .0028, .4, 5, 1))
    return parts


EYE = (.415, 67)


def round_pole():
    twist = s.turned(barley(), [(POLE, 0), (POLE, .65)], 10, weight=.85)
    gold = gilt()
    ends = [s.turned(gold, [(.075, 0), (.075, .012), (.058, .022), (.040, .030), (.034, .055), (.042, .065), (.034, .078), (POLE, .085)], 14),
            s.turned(gold, [(POLE, 2.50), (.036, 2.508), (.044, 2.522), (.036, 2.536), (.034, 2.565), (.052, 2.59), (.052, 2.60), (0, 2.60)], 12)]
    return [twist], ends


POLE = .023
FACE: dict = {}


def print_blankets(folder):
    """Four saddle cloths, each its own pattern, laid flat: up the picture is from the near side to the off."""
    from PIL import Image, ImageDraw

    w, h = 768, 1024
    schemes = {
        "white": ((24, 62, 168), (246, 196, 60), (252, 246, 230), "star"),
        "bay": ((246, 232, 200), (12, 128, 118), (214, 60, 38), "scale"),
        "black": ((176, 18, 30), (248, 200, 70), (255, 240, 214), "diamond"),
        "palomino": ((112, 44, 160), (255, 150, 190), (255, 226, 130), "flower"),
    }
    for name, (ground, trim, light, kind) in schemes.items():
        im = Image.new("RGBA", (w, h), (*ground, 255))
        d = ImageDraw.Draw(im)

        def star(x, y, r, colour, n=5, inner=.45, turn=0.0):
            d.polygon([(x + math.cos(turn + math.pi * k / n) * r * (1 if k % 2 == 0 else inner), y + math.sin(turn + math.pi * k / n) * r * (1 if k % 2 == 0 else inner)) for k in range(2 * n)], fill=(*colour, 255))

        for j in range(9):
            for i in range(7):
                x, y = 110 + i * 92 + (46 if j % 2 else 0), 112 + j * 100
                if x > w - 90:
                    continue
                if kind == "star":
                    star(x, y, 26, trim if (i + j) % 3 else light, 5, .42, .3 * i)
                elif kind == "scale":
                    for r, c in ((52, trim), (40, ground), (28, light), (14, ground)):
                        d.pieslice((x - r, y - r, x + r, y + r), 0, 180, fill=(*c, 255))
                elif kind == "diamond":
                    for r, c in ((44, trim), (32, ground), (18, light)):
                        d.polygon([(x - r, y), (x, y - r * 1.2), (x + r, y), (x, y + r * 1.2)], fill=(*c, 255))
                else:
                    for k in range(6):
                        a = TAU * k / 6
                        cx, cy = x + 17 * math.cos(a), y + 17 * math.sin(a)
                        d.ellipse((cx - 12, cy - 12, cx + 12, cy + 12), fill=(*trim, 255))
                    d.ellipse((x - 10, y - 10, x + 10, y + 10), fill=(*light, 255))
        for inset, wide, colour in ((0, 58, trim), (58, 10, light), (76, 5, trim)):  # its border
            d.rectangle((inset, inset, w - inset - 1, h - inset - 1), outline=(*colour, 255), width=wide)
        for k in range(12):
            for y in (28, h - 28):
                star(40 + k * (w - 80) / 11, y, 15, ground, 4, .4)
        for k in range(1, 16):
            for x in (28, w - 28):
                star(x, 28 + k * (h - 56) / 16, 15, ground, 4, .4)
        im.save(folder / f"blanket_{name}.png")


def dyes():
    """How each hide is painted, by where on the horse a corner is (kit axes: facing -y)."""
    tips = np.stack([FACE["tips"][:, 1] * -1, FACE["tips"][:, 0], FACE["tips"][:, 2]], 1)
    noise = np.random.default_rng(5)
    waves = noise.uniform(-1, 1, (24, 3)) * 48
    phase = noise.uniform(0, TAU, 24)

    def paint(coat, sock=None, high=.30, dapple=0.0):
        coat = np.array(coat, np.float32) / .84

        def tint(co):
            out = np.tile(coat, (len(co), 1))
            if dapple:
                spots = np.cos(co @ waves.T + phase).sum(1) / 4.5
                haunch = step(co[:, 2], .95, 1.15) * (step(co[:, 1], .25, .45) + step(-co[:, 1], -.05, .15) * .7)
                out *= (1 - dapple * step(spots, -.25, .55) * haunch)[:, None] * np.array([1, 1.0, 1.03])
            if sock is not None:
                far = np.linalg.norm(co[:, None] - tips[None], axis=2)
                reach = np.array([high, high * .75, high * .85, high * 1.05])
                amount = 1 - step((far / reach).min(1), .85, 1.1)
                out += (np.array(sock) / .84 - out) * amount[:, None]
            return out.astype(np.float32)

        return tint

    return {"white": paint((.84, .83, .81), dapple=.42), "bay": paint((.34, .105, .030), (.03, .018, .012), .34),
            "black": paint((.022, .021, .026), (.80, .78, .74), .22), "palomino": paint((.80, .42, .12), (.84, .80, .72), .26)}


#          hair                saddle              straps              jewels              up
WEARS = {
    "white": ((.80, .74, .62), (.72, .025, .03), (.70, .02, .03), (.03, .16, .80), .06),
    "bay": ((.030, .018, .014), (.015, .40, .34), (.88, .78, .56), (.80, .03, .04), -.06),
    "black": ((.86, .56, .16), (.70, .02, .03), (.66, .015, .025), (.02, .55, .30), .02),
    "palomino": ((.86, .82, .72), (.27, .06, .56), (.24, .05, .50), (.95, .16, .40), -.02),
}


def horses(kit, want):
    if not any(want(f"carousel_horse_{name}") for name in WEARS):
        return
    hide, hair = carving()
    skin = Hide(hide)
    leather, seat, gilding, gems = tack(skin)
    blankets = {}
    wool = lambda name: looks.look(f"blanket_{name}", "knitted_fleece", (.7, .7, .7), chroma=0, contrast=.4, size=.3, rough=.8, bump=.5, dirt=.4,  # noqa: E731
                                   prn=f"blanket_{name}", prn_wear=.0, prn_rough=.7)
    for name in WEARS:
        blankets[name], rim = cloth(skin, wool(name), -.085, .335, lambda u: 92 - 14 * math.sin(math.pi * u) + 6 * u, lambda u, v: .013, 12, 14, prn=True)
    gilding.append(s.rope(gilt(), s.curve(rim[::2], count=40, closed=True)[:-1], .013, 5, closed=True))
    twist, ends = round_pole()
    for part in [hide, hair, *leather, *seat, *gilding, *gems, *blankets.values(), *(look_ := eyes(skin))]:
        s.move(part, turn=(0, 0, 90))
    kit.piece("_hide", [hide])
    kit.piece("_hair", [hair])
    kit.piece("_leather", leather)
    kit.piece("_seat", seat)
    kit.piece("_gilding", [*gilding, *look_])
    kit.piece("_gems", gems)
    kit.piece("_twist", twist)
    kit.piece("_pole", ends, [("_twist", (0, 0, .65 * k), 0, (1, 1, 1)) for k in range(4)])
    for name, blanket in blankets.items():
        kit.piece(f"_blanket_{name}", [blanket])
    coats = dyes()
    over = lambda c: tuple(v / .8 for v in c)  # noqa: E731
    for name, (mane, saddle, straps, jewels, up) in WEARS.items():
        kit.piece(f"carousel_horse_{name}", [], [
            ("_hide", (0, 0, up), 0, coats[name]), ("_hair", (0, 0, up), 0, over(mane)), ("_leather", (0, 0, up), 0, over(straps)),
            ("_seat", (0, 0, up), 0, over(saddle)), ("_gilding", (0, 0, up), 0, (1, 1, 1)), ("_gems", (0, 0, up), 0, over(jewels)),
            (f"_blanket_{name}", (0, 0, up), 0, (1, 1, 1)), ("_pole", (0, 0, 0), 0, (1, 1, 1))])
