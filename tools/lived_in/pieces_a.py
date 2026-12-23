"""The first batch: nets, creels, ropes, boxes, seats, and what stands on a
shelf, a table or a peg. Each function returns the parts of one piece."""

from __future__ import annotations

import fnmatch
import math
import random

import bmesh
import bpy
import numpy as np

from lived_in import palette as p
from lived_in import shapes as s
from lived_in.looks import CACHE, fetch
from lived_in.strips import HEMP, PLAIN

TAU = 2 * math.pi


def model(asset, keep=(), tris=1500, height=0.0, weight=1.0, tint=(1, 1, 1), darken=None, maps="1k"):
    """A Poly Haven model as one part, cut to `tris`, standing on its base."""
    import json
    from pathlib import Path

    folder = CACHE / asset
    info = json.loads(fetch(f"https://api.polyhaven.com/files/{asset}", folder / "files.json").read_text())["gltf"][maps]["gltf"]
    main = fetch(info["url"], folder / Path(info["url"]).name)
    for relative, entry in info.get("include", {}).items():
        fetch(entry["url"], folder / relative)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(main))
    new = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in new if o.type == "MESH" and (not keep or any(fnmatch.fnmatchcase(o.name, k) for k in keep))]
    assert meshes, f"{asset}: no parts match {keep}: {[o.name for o in new]}"
    for obj in meshes:
        world = obj.matrix_world.copy()
        obj.parent = None
        obj.matrix_world = world
        obj.data = obj.data.copy()
        while len(obj.data.uv_layers) > 1:
            obj.data.uv_layers.remove(obj.data.uv_layers[-1])
        obj.data.uv_layers[0].name = "src"
        for layer in list(obj.data.color_attributes):
            obj.data.color_attributes.remove(layer)
    for obj in new:
        if obj not in meshes:
            bpy.data.objects.remove(obj, do_unlink=True)
    obj = s.join(meshes)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if obj.data.shape_keys:
        obj.shape_key_clear()
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bm.to_mesh(obj.data)
    bm.free()
    if obj.data.has_custom_normals:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    s.cut(obj, tris)
    lo, hi = s.bounds([obj])
    s.move(obj, (-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]))
    if height:
        s.move(obj, scale=height / float(hi[2] - lo[2]))
    return s.finish(obj, None, tint, weight, angle=0)


def ground():
    """A floor for things to fall on; not part of any piece."""
    obj = s.link(bpy.data.meshes.new("floor"))
    obj.data.from_pydata([(-6, -6, 0), (6, -6, 0), (6, 6, 0), (-6, 6, 0)], [], [(0, 1, 2, 3)])
    obj.hide_render = True
    return obj


def away(*objs):
    for obj in objs:
        bpy.data.objects.remove(obj, do_unlink=True)


def mound(look, rx, ry, h, seed, tint, tile=0.4, n=22, bumps=0.16):
    """The solid inside of a heap."""
    rng = np.random.default_rng(seed)
    phase = rng.uniform(0, TAU, (7, 2))
    waves = rng.uniform(1.5, 6.0, 7)

    def place(u, v):
        x, y = 2 * u - 1, 2 * v - 1
        # square to disc
        X, Y = x * math.sqrt(1 - y * y / 2), y * math.sqrt(1 - x * x / 2)
        r = math.hypot(X, Y)
        lift = max(0.0, 1 - r**2.2) ** 0.75
        w = sum(math.sin(X * f + a) * math.cos(Y * f * 1.2 + b) for f, (a, b) in zip(waves, phase)) / 3
        edge = 1 + 0.12 * math.sin(3 * math.atan2(Y, X) + phase[0][0])
        return X * rx * edge, Y * ry * edge, h * lift * (1 + bumps * 2 * w) - 0.01

    return s.sheet(look, place, n, n, (2.6 * rx / tile, 2.6 * ry / tile), tint)


def bead(look, r, at, tint=(1, 1, 1), sides=10, long=1.0, turn=(0, 0, 0), hole=0.18, weight=1.0):
    """A net float: a ball or egg with a hole through it."""
    profile = [(r * hole, -r * long * 0.97)] + [
        (r * math.sin(a), -r * long * math.cos(a)) for a in np.linspace(0.35, math.pi - 0.35, 7)] + [(r * hole, r * long * 0.97), (0, r * long * 0.8)]
    return s.turned(look, profile, sides, at, turn, tint, weight)


# Nets ----------------------------------------------------------------------


def draped(look, over, width, depth, n, seed, tint, tris, at=(0, 0), slack=0.86, height=0.75, turn=0.0, tile=0.4, bend=0.05, frames=60, mass=0.5):
    """A sheet let fall over `over` with some slack in it, so it folds as it
    lands."""
    rng = np.random.default_rng(seed)
    m = max(2, int(n * depth / width))
    obj = s.sheet(look, lambda u, v: ((u - 0.5) * width, (v - 0.5) * depth, 0), n, m, (width / tile, depth / tile), tint)
    flat = s.points(obj).copy()
    # Its corners gathered in: a net is no tablecloth.
    a, b = flat[:, 0] / width * 2, flat[:, 1] / depth * 2
    flat[:, 0] *= np.sqrt(1 - b * b * 0.42)
    flat[:, 1] *= np.sqrt(1 - a * a * 0.42)
    co = flat.copy()
    for k in range(10):
        a, f, q = rng.uniform(0, TAU), rng.uniform(4, 15), rng.uniform(0, TAU)
        co[:, 2] += 0.55 / f * np.sin((co[:, 0] * math.cos(a) + co[:, 1] * math.sin(a)) * f + q) * rng.uniform(0.3, 1)
    co[:, :2] *= slack
    c, d = math.cos(turn), math.sin(turn)
    co[:, :2] = co[:, :2] @ np.array([[c, d], [-d, c]]) + np.array(at)
    co[:, 2] += height - co[:, 2].min()
    s.set_points(obj, co)
    floor = ground()
    s.settle(obj, frames, solid=[floor, *over], rest=flat, bend=bend, self_gap=0.008, gap=0.008, mass=mass, stiff=4, friction=40, air=2)
    away(floor)
    co = s.points(obj)
    co[:, 2] = np.maximum(co[:, 2], 0.004)
    s.set_points(obj, co)
    return s.cut(obj, tris, angle=80)


def nets_heap():
    core = mound(p.CORE(), 0.60, 0.46, 0.36, 3, (0.10, 0.25, 0.18), bumps=0.22)
    solid = s.copy(core, scale=(0.96, 0.96, 0.94))
    # Two folds of net thick enough not to see through, then loose ones.
    first = draped(p.CORE(), [solid], 2.1, 1.8, 64, 5, (0.15, 0.40, 0.29), 1700, slack=0.66)
    second = draped(p.CORE(), [solid, first], 1.25, 0.95, 44, 9, (0.90, 0.31, 0.08), 900, at=(0.22, -0.18), slack=0.6, turn=0.5)
    loose = draped(p.NET(), [solid, first, second], 1.9, 1.5, 44, 21, (0.16, 0.44, 0.31), 1200, at=(-0.10, 0.05), slack=0.68, height=1.0, turn=0.3)
    top = bvh([solid, first, second])
    rng = random.Random(7)
    parts = [core, first, second, loose]
    # The headline: a rope with its floats, thrown over the heap.
    line = []
    for k in range(15):
        t = k / 14
        a = -2.5 + 5.6 * t
        r = 0.30 + 0.34 * abs(math.sin(2.2 * a + 0.4))
        line.append((r * math.cos(a) * 1.15, r * math.sin(a) * 0.95))
    path = s.curve([(x, y, drop(top, x, y) + 0.02) for x, y in line], count=70)
    path = np.array([(x, y, drop(top, x, y) + 0.014) for x, y, z in path])
    path[1:-1, 2] = np.maximum(path[1:-1, 2], (path[:-2, 2] + path[1:-1, 2] + path[2:, 2]) / 3)
    parts.append(s.rope(p.ROPE(), path, 0.016, 5, HEMP))
    for k in range(5, 66, 9):
        d = path[k + 1] - path[k - 1]
        yaw = math.degrees(math.atan2(d[1], d[0]))
        x, y, z = path[k]
        parts.append(bead(FLOAT(), 0.058, (x, y, z + 0.035), rng.choice([(0.95, 0.17, 0.025), (0.95, 0.17, 0.025), (0.7, 0.62, 0.45)]),
                          turn=(0, 90 - rng.uniform(5, 25), yaw), long=1.25, weight=0.7))
    away(solid)
    return parts


def FLOAT():
    from lived_in.looks import look

    return look("float", None, (0.72, 0.72, 0.70), rough=0.45, patchy=0.2, patch=0.05, worn=(0.9, 0.88, 0.82), wear=0.35, dirt=0.8,
                spots=(0.25, 0.22, 0.18), spot=0.25, spot_wave=0.03)


def bvh(objs):
    from mathutils.bvhtree import BVHTree

    verts, faces, n = [], [], 0
    for obj in objs:
        verts += [tuple(c) for c in s.points(obj)]
        faces += [[v + n for v in f.vertices] for f in obj.data.polygons]
        n = len(verts)
    return BVHTree.FromPolygons(verts, faces)


def drop(tree, x, y, start=3.0):
    hit = tree.ray_cast((x, y, start), (0, 0, -1))
    return hit[0].z if hit[0] else 0.0


def net_hanging():
    """Hung from five pegs in swags; the rail or wall is the user's. The top
    rope is at the origin, the net falls 1.75 m below it."""
    w, h, nx, nz = 3.6, 1.72, 84, 40
    pegs = np.linspace(-1.2, 1.2, 5) + np.array([0, 0.06, -0.05, 0.08, 0])
    share = np.array([0, 0.22, 0.52, 0.74, 1.0])
    rng = np.random.default_rng(2)

    def top(u):
        x = np.interp(u, share, pegs)
        k = min(3, int(np.searchsorted(share, u, "right")) - 1)
        t = (u - share[k]) / (share[k + 1] - share[k])
        slack = (share[k + 1] - share[k]) * w - (pegs[k + 1] - pegs[k])
        return x, -0.55 * math.sqrt(slack) * 4 * t * (1 - t) * 0.5

    def place(u, v):
        x, z = top(u)
        fold = 0.035 * math.sin(u * 46) + 0.02 * math.sin(u * 23 + 1.7 + v * 2)
        return x, -0.075 + fold * (0.35 + 0.65 * v), z - v * h

    net = s.sheet(p.NET(), place, nx, nz, (w / 0.4, h / 0.4), p.GREEN)
    flat = np.array([[(i / nx - 0.5) * w, 0, -j / nz * h] for j in range(nz + 1) for i in range(nx + 1)])
    wall = s.link(bpy.data.meshes.new("wall"))
    wall.data.from_pydata([(-4, 0, -4), (4, 0, -4), (4, 0, 1), (-4, 0, 1)], [], [(0, 1, 2, 3)])
    pins = [i for i in range(nx + 1)]
    s.settle(net, 70, pins=pins, solid=[wall], rest=flat, bend=0.05, mass=0.5, self_gap=0.008, gap=0.012, air=2)
    away(wall)
    co = s.points(net)
    co[:, 1] = np.minimum(co[:, 1], -0.008)
    s.set_points(net, co)
    line = co[: nx + 1].copy()
    foot = co[-(nx + 1):].copy()
    s.cut(net, 2300, angle=80)
    parts = [net, s.rope(p.ROPE(), line[::2], 0.018, 6, HEMP), s.rope(p.ROPE(), foot[::3], 0.012, 5, PLAIN, tint=p.BLUE)]
    for k, x in enumerate(pegs):
        i = int(np.argmin(np.abs(line[:, 0] - x)))
        q = line[i]
        parts.append(s.rope(p.rusty(), s.curve([(x, 0.0, 0.022), (x, -0.07, 0.016), (x, -0.105, 0.02), (x, -0.115, 0.055)], count=6), 0.012, 6, weight=0.6))
        loop = [(x + 0.022 * math.cos(a), -0.08 + 0.018 * math.sin(a), q[2] + 0.012 + 0.012 * math.sin(a * 2)) for a in np.linspace(0, TAU, 8, endpoint=False)]
        parts.append(s.rope(p.ROPE(), loop, 0.008, 4, HEMP, closed=True))
    for k in range(6, nx - 3, 8):
        d = line[k + 1] - line[k - 1]
        parts.append(bead(FLOAT(), 0.042, line[k] + np.array([0, -0.02, -0.012]), (0.95, 0.17, 0.025) if rng.random() < 0.7 else (0.7, 0.62, 0.45),
                          turn=(0, 90 - math.degrees(math.atan2(d[2], abs(d[0]))) * np.sign(d[0] or 1), 0), long=1.3, sides=9, weight=0.6))
    return parts


# Creels ----------------------------------------------------------------------


def lobster_pot(tint=(1, 1, 1)):
    """A creel: a slatted base, three hoops, net laced over, a bait door."""
    L, W, H = 0.66, 0.46, 0.38
    wood, parts = p.driftwood(), []
    random.seed(12)
    for x in (-L / 2 + 0.03, 0, L / 2 - 0.03):
        parts.append(s.box(wood, (0.045, W, 0.035), (x, 0, 0), grain="y"))
    for k in range(6):
        y = -W / 2 + 0.035 + k * (W - 0.07) / 5
        parts.append(s.box(wood, (L, 0.042, 0.014), (random.uniform(-0.006, 0.006), y, 0.035), (0, 0, random.uniform(-1, 1))))
    hoop = lambda x, lift=0.0: [(x, math.cos(a) * (W / 2 - 0.012), 0.04 + max(0.0, math.sin(a)) ** 0.8 * (H - 0.05 + lift)) for a in np.linspace(math.pi, 0, 13)]  # noqa: E731
    for x in (-L / 2 + 0.03, 0.0, L / 2 - 0.03):
        parts.append(s.rope(p.pine(), hoop(x), 0.02, 6, weight=0.8))
    for a in (math.pi / 2, 0.62, math.pi - 0.62):
        y, z = math.cos(a) * (W / 2 - 0.002), 0.04 + math.sin(a) ** 0.8 * (H - 0.045)
        parts.append(s.box(wood, (L - 0.02, 0.03, 0.013), (0, y, z - 0.004), (90 - math.degrees(a) if a != math.pi / 2 else 0, 0, 0), bevel=0.003))

    def skin(u, v):
        x = (u - 0.5) * (L - 0.05)
        a = math.pi * (1 - v)
        pinch = 1 - 0.055 * abs(math.sin(u * TAU))
        return x, math.cos(a) * (W / 2 - 0.006) * pinch, 0.045 + math.sin(a) ** 0.8 * (H - 0.045) * pinch

    parts.append(s.sheet(p.NET(), skin, 8, 14, (1.9, 2.9), tint))
    for side in (-1, 1):
        def end(u, v, side=side):
            a = math.pi * (1 - u)
            r = 1 - v
            dip = 0.10 * v ** 1.3
            return side * (L / 2 - 0.03 - dip), math.cos(a) * (W / 2 - 0.01) * r, 0.045 + (math.sin(a) ** 0.8 * r + 0.42 * v) * (H - 0.05)
        parts.append(s.sheet(p.NET(), end, 14, 3, (2.4, 0.9), tint))
    # The eye the lobster walks in by, lacing, the becket rope and its coil.
    eye = [(L / 2 - 0.13, 0.055 * math.cos(a), 0.19 + 0.055 * math.sin(a)) for a in np.linspace(0, TAU, 12, endpoint=False)]
    parts.append(s.rope(p.ROPE(), eye, 0.010, 5, PLAIN, closed=True, tint=(0.9, 0.35, 0.1)))
    lace = [(x + 0.012 * (-1) ** k, math.cos(a) * (W / 2 + 0.006), 0.04 + max(0, math.sin(a)) ** 0.8 * (H - 0.036))
            for x in (0.0,) for k, a in enumerate(np.linspace(2.9, 0.25, 26))]
    parts.append(s.rope(p.ROPE(), lace, 0.006, 3, PLAIN, tint=(0.9, 0.35, 0.1)))
    becket = s.curve([(-0.25, -0.05, H + 0.0), (-0.16, -0.02, H + 0.05), (0.0, 0.03, H + 0.03), (0.15, 0.0, H + 0.055), (0.25, -0.03, H + 0.0)], count=16)
    parts.append(s.rope(p.ROPE(), becket, 0.014, 6, HEMP))
    parts.append(bead(FLOAT(), 0.034, (0.02, 0.035, H + 0.035), (0.95, 0.17, 0.025), turn=(0, 84, 10), long=1.3, sides=8, weight=0.6))
    return parts


# Ropes -------------------------------------------------------------------------


def coil(turns, r0, r1, d, z0, lift, seed, wobble=0.012, start=0.0, steps=18):
    """Points of a hand-laid coil from r0 to r1."""
    rng = np.random.default_rng(seed)
    n = int(turns * steps)
    a = start + np.linspace(0, turns * TAU, n)
    r = np.linspace(r0, r1, n) + wobble * np.interp(np.linspace(0, turns * 4, n), np.arange(int(turns * 4) + 2), rng.uniform(-1, 1, int(turns * 4) + 2))
    z = z0 + lift * np.linspace(0, 1, n) + 0.12 * d * np.sin(a * 2.3 + seed)
    return np.stack([r * np.cos(a), r * np.sin(a), np.full(n, 0.0) + z], 1)


def rope_coil_large():
    d = 0.042
    low = coil(6.0, 0.47, 0.22, d, d / 2, 0.004, 1)
    mid = coil(5.0, 0.24, 0.44, d, d * 1.42, 0.004, 2, start=1.0)
    top = coil(4.0, 0.42, 0.24, d, d * 2.32, 0.006, 3, start=2.0, wobble=0.02)
    path = np.vstack([low, s.curve([low[-1], (low[-1] + mid[0]) / 2 + np.array([0, 0, 0.01]), mid[0]], count=3)[1:-1], mid, top])
    tail = s.curve([top[-1], top[-1] + np.array([0.12, 0.16, 0.012]), (0.36, 0.40, d * 2.6), (0.56, 0.36, d * 0.6), (0.72, 0.10, d / 2), (0.62, -0.16, d / 2)], count=20)
    path = np.vstack([path[::1], tail[1:]])
    rope = s.rope(p.ROPE(), path, d, 6, HEMP)
    whip = s.rope(p.ROPE(), tail[-3:] + np.array([0, 0, 0.0]), d * 1.12, 6, PLAIN, tint=(0.12, 0.2, 0.4))
    return [rope, whip]


def rope_coil_hung():
    """A hank on a peg; the peg's root is at the origin."""
    d, parts = 0.022, []
    rng = np.random.default_rng(5)
    path = []
    for k in range(9):
        drop_, half = 0.60 + rng.uniform(-0.05, 0.06), 0.13 + rng.uniform(-0.02, 0.02)
        y = -0.035 - (k % 4) * d * 0.95 - rng.uniform(0, 0.004)
        x = (k % 3 - 1) * 0.012
        for a in np.linspace(0, TAU, 14, endpoint=False):
            s_ = math.sin(a) * half * (0.55 + 0.45 * math.sin((1 - math.cos(a)) * math.pi / 2 * 0.9) ** 1)
            path.append((x + s_ * 1.0, y - 0.012 * (1 - math.cos(a)) * 0.5, 0.018 - (1 - math.cos(a)) / 2 * drop_ + d * 0.25 * (k % 2)))
    path = np.array(path)
    parts.append(s.rope(p.ROPE(), s.curve(path, step=0.034), d, 5, HEMP))
    band = []
    for k in range(5):
        for a in np.linspace(0, TAU, 12, endpoint=False):
            band.append((0.098 * math.cos(a), -0.075 + 0.062 * math.sin(a), -0.20 - (k + a / TAU) * d * 0.95))
    co = path[(path[:, 2] < -0.18) & (path[:, 2] > -0.33)]
    if len(co):
        band = np.array(band)
        wide = max(0.06, float(np.abs(co[:, 0]).max()) + d * 0.6)
        band[:, 0] *= wide / 0.098
    parts.append(s.rope(p.ROPE(), band, d, 5, HEMP))
    end = s.curve([(0.09, -0.12, -0.31), (0.075, -0.13, -0.42), (0.10, -0.115, -0.60), (0.085, -0.10, -0.74)], count=9)
    parts.append(s.rope(p.ROPE(), end, d, 6, HEMP))
    parts.append(s.turned(p.oak(), [(0.0, 0), (0.030, 0), (0.030, 0.012), (0.015, 0.018), (0.014, 0.13), (0.021, 0.145), (0.018, 0.162), (0, 0.166)], 10,
                          (0, 0, 0), (82, 0, 0)))
    return parts


# Boxes and fender -----------------------------------------------------------------


def fish_box():
    """A stacking plastic box, 0.8 x 0.45 x 0.21 m, ribbed, with hand holds and
    drain slots; pale, so the pieces dye it."""
    L, W, H, t = 0.80, 0.45, 0.21, 0.012
    plain, marked, parts = p.plastic(), p.plastic("fish_box"), []
    slope = 0.94
    parts.append(s.box(plain, (L * slope - 0.01, W * slope - 0.01, t), (0, 0, 0.012), bevel=0.002, weight=0.7))
    for side in (-1, 1):
        turn = math.degrees(math.atan2(W * (1 - slope) / 2, H))
        parts.append(s.box(marked, (L - 0.02, t, H - 0.03), (0, side * (W * slope / 2 + 0.001), 0.012), (-side * turn, 0, 0), prn="front" if side < 0 else "back", bevel=0.0015))
        for k in range(5):
            x = (k - 2) * 0.18
            if k in (0, 4):  # clear of the mark
                parts.append(s.box(plain, (0.016, 0.012, H - 0.055), (x, side * (W * slope / 2 + 0.010), 0.012), (-side * turn, 0, 0), bevel=0.003, weight=0.6))
        parts.append(s.box(plain, (L, 0.034, 0.026), (0, side * (W / 2 - 0.012), H - 0.026), bevel=0.009, seg=2, weight=0.8))
        # The ends, each round a hand hold.
        lean = math.degrees(math.atan2(L * (1 - slope) / 2, H))
        x = side * (L * slope / 2 + 0.003)
        for size, at in (((t, W * 0.95, 0.10), (x, 0, 0.012)), ((t, W * 0.32, 0.062), (x + side * 0.012, -W * 0.315, 0.11)),
                         ((t, W * 0.32, 0.062), (x + side * 0.012, W * 0.315, 0.11))):
            parts.append(s.box(plain, size, at, (0, side * lean, 0), bevel=0.002, grain="y"))
        parts.append(s.box(plain, (0.034, W, 0.034), (side * (L / 2 - 0.012), 0, H - 0.034), bevel=0.009, seg=2, grain="y", weight=0.8))
        for y in (-0.16, 0.16):
            parts.append(s.box(plain, (0.05, 0.05, 0.014), (side * 0.33, y, 0), bevel=0.004, weight=0.5))
    return parts


def chain(path_points, wire, look, sides=5, segs=10, weight=0.5, tint=(1, 1, 1), length=5.2, width=3.4):
    """Links along a line, each a quarter turn from the last."""
    pitch = (length - 2) * wire
    path = s.curve(path_points, step=pitch)
    links = []
    for k in range(len(path) - 1):
        a, b = path[k], path[k + 1]
        d = (b - a) / max(np.linalg.norm(b - a), 1e-9)
        ref = np.array([0.0, 1, 0]) if abs(d[1]) < 0.8 else np.array([1.0, 0, 0])
        side = np.cross(d, ref)
        side /= np.linalg.norm(side)
        other = np.cross(d, side)
        c, sn = (1.0, 0.25) if k % 2 else (-0.25, 1.0)
        flat = c * side + sn * other
        flat /= np.linalg.norm(flat)
        mid = (a + b) / 2
        ring = []
        straight, r = (length - width) / 2 * wire, (width - 1) / 2 * wire
        for q in np.linspace(0, TAU, segs, endpoint=False) + TAU / segs / 2:
            ring.append(mid + d * (math.cos(q) * r + math.copysign(straight, math.cos(q))) + flat * math.sin(q) * r)
        links.append(s.rope(look, ring, wire, sides, closed=True, weight=weight, tint=tint))
    return links


def fender_tyre_chain():
    """Hangs on a quay wall: the ring bolts at the origin's height, the tyre
    1.1 m under it."""
    tyre = model("old_tyre", tris=1500, weight=0.75)
    lo, hi = s.bounds([tyre])
    size = hi - lo
    if size[2] < size[0] * 0.6:  # lying down: stand it against the wall
        s.move(tyre, (0, 0, -size[2] / 2))
        s.move(tyre, turn=(90, 0, 0))
    lo, hi = s.bounds([tyre])
    s.move(tyre, (0, -hi[1] - 0.015, -1.05 - (lo[2] + hi[2]) / 2), (0, 0, 0))
    lo, hi = s.bounds([tyre])
    mid, radius = (lo[1] + hi[1]) / 2, (hi[2] - lo[2]) / 2
    parts, rust = [tyre], p.rusty()
    for side in (-1, 1):
        a = 0.72
        x = side * radius * math.sin(a) * 0.80
        z = -1.05 + radius * math.cos(a) * 0.80
        up = [(side * 0.30, -0.055, -0.035), (side * 0.27, -0.09, -0.3), (x * 1.0, mid - 0.12, z + 0.12), (x * 0.92, mid - 0.125, z - 0.02)]
        parts += chain(up, 0.016, rust, sides=4, weight=0.55)
        ring = [(side * 0.30 + 0.036 * math.cos(q), -0.05 + 0.012 * math.sin(q), -0.012 + 0.036 * math.sin(q)) for q in np.linspace(0, TAU, 12, endpoint=False)]
        parts.append(s.rope(rust, ring, 0.014, 6, closed=True, weight=0.6))
        parts.append(s.box(rust, (0.09, 0.012, 0.10), (side * 0.30, -0.006, -0.05), bevel=0.002, weight=0.6))
        parts.append(s.rope(rust, [(side * 0.30, 0, 0.02), (side * 0.30, -0.03, 0.02), (side * 0.30, -0.052, 0.012)], 0.02, 6, weight=0.6))
    return parts


# Seats --------------------------------------------------------------------------


def wood_chair_a():
    return [model("painted_wooden_chair_02", tris=1246, height=0.92)]


def wood_chair_b():
    """A plain kitchen chair: four legs, two slats, a plywood seat; one that
    has been mended with a batten."""
    oak, parts = p.oak(), []
    for side in (-1, 1):
        parts.append(s.rope(oak, s.curve([(side * 0.185, -0.185, 0.0), (side * 0.178, -0.180, 0.22), (side * 0.172, -0.175, 0.44)], count=4), 0.036, 8, taper=[0.72, 0.9, 1, 1]))
        back = s.curve([(side * 0.180, 0.235, 0.0), (side * 0.172, 0.190, 0.25), (side * 0.170, 0.178, 0.46), (side * 0.172, 0.215, 0.70), (side * 0.178, 0.265, 0.90)], count=10)
        parts.append(s.rope(oak, back, 0.034, 8, taper=[0.75, 0.9, 1, 1, 1, 1, 0.95, 0.9, 0.85, 0.7]))
        for z in (0.16, 0.27):
            parts.append(s.rope(oak, s.curve([(side * 0.180, -0.18, z), (side * 0.178, 0.02, z + 0.004), (side * 0.175, 0.20, z)], count=4), 0.018, 6, taper=[0.8, 1.15, 1.15, 0.8], weight=0.8))
    for y, z in ((-0.182, 0.20), (-0.182, 0.31), (0.205, 0.22)):
        parts.append(s.rope(oak, s.curve([(-0.178, y, z), (0, y, z), (0.178, y, z)], count=5), 0.02, 6, taper=[0.8, 1, 1.2, 1, 0.8], weight=0.8))
    outline = [(0.205 * math.copysign(abs(math.cos(a)) ** 0.45, math.cos(a)) * (1 - 0.06 * math.sin(a)), 0.2 * math.copysign(abs(math.sin(a)) ** 0.45, math.sin(a)))
               for a in np.linspace(0, TAU, 28, endpoint=False)]
    parts.append(s.plate(oak, outline, 0.024, (0, 0, 0.44), bevel=0.006, weight=1.1))
    for z, h in ((0.80, 0.085), (0.63, 0.05)):
        def slat(u, v, z=z, h=h, back=0):
            x = (u - 0.5) * 0.345
            lean = 0.215 + (z - 0.70) * 0.25 + v * h * 0.25
            return x, lean + 0.035 * (1 - (2 * u - 1) ** 2) + back, z + v * h + 0.012 * (1 - (2 * u - 1) ** 2) * (1 if h > 0.06 else 0)
        for back in (-0.007, 0.007):
            face = s.sheet(oak, lambda u, v, b=back: slat(u if b < 0 else 1 - u, v, back=b), 8, 1, (0.345, h), uv=lambda u, v, h=h: (u * 0.345, v * h + z))
            parts.append(face)
        for v in (0.0, 1.0):
            parts.append(s.sheet(oak, lambda u, q, v=v: np.array(slat(u if v < 0.5 else 1 - u, v)) + np.array([0, (q - 0.5) * -0.014, 0]), 8, 1, (0.345, 0.014), weight=0.6))
    parts.append(s.box(p.pine(), (0.05, 0.014, 0.17), (0.172, -0.200, 0.08), (0, 3, 0), bevel=0.003, weight=0.8))
    return parts


def stool():
    return [model("wooden_stool_01", tris=1300, height=0.62)]


# On a shelf, a table ----------------------------------------------------------------


def _bottle(name, h, r, neck, shoulder, colour, label, cork=None, lab=(0.18, 0.5, 0.42), sides=14, at=(0, 0, 0), turn=0.0, round_=0.6, lean=0):
    lip = neck * 1.28
    z = h * shoulder
    profile = [(0, 0.004), (r * 0.8, 0.0), (r, r * 0.16), (r, z)]
    for t in (0.33, 0.66, 1.0):
        a = t * math.pi / 2
        profile.append((neck + (r - neck) * (math.cos(a) ** round_ if t < 1 else 0), z + (h * 0.88 - z) * 0.55 * math.sin(a)))
    profile += [(neck, h * 0.93), (lip, h * 0.935), (lip, h), (neck * 0.6, h), (neck * 0.6, h * 0.95)]
    parts = [s.turned(p.bottle(name, colour, label), profile, sides, at, (lean, 0, turn), prn=(h * lab[0], h * lab[1], lab[2]) if label else None)]
    if cork:
        parts.append(s.turned(cork, [(neck * 0.7, h - 0.004), (neck * 0.8, h + 0.018), (0, h + 0.019)], 8, at, (lean, 0, turn), weight=0.7))
    return parts


GREENISH, BROWN, CLEAR, BLACKISH, BLUISH = (0.006, 0.026, 0.010), (0.030, 0.009, 0.002), (0.075, 0.095, 0.085), (0.006, 0.009, 0.006), (0.012, 0.045, 0.058)


def bottles_row():
    """Eight old bottles in a row 0.8 m long, none the same."""
    cork = p.pine()
    parts = []
    parts += _bottle("wine", 0.30, 0.038, 0.0145, 0.60, GREENISH, "label_rum", cork, at=(-0.355, 0.01, 0), turn=8)
    parts += _bottle("stout", 0.235, 0.031, 0.013, 0.56, BROWN, "label_stout", at=(-0.262, -0.02, 0), turn=-14, round_=0.8)
    parts += _bottle("gin", 0.27, 0.041, 0.017, 0.70, CLEAR, "label_gin", cork, at=(-0.160, 0.012, 0), turn=5, round_=0.35)
    parts += _bottle("squat", 0.215, 0.054, 0.018, 0.48, BLACKISH, "label_rum", cork, lab=(0.12, 0.46, 0.34), at=(-0.045, 0.0, 0), turn=20)
    parts += _bottle("tall", 0.335, 0.035, 0.0135, 0.55, BLUISH, None, at=(0.062, 0.018, 0), turn=0)
    parts += _bottle("ale", 0.235, 0.031, 0.013, 0.56, BROWN, "label_ale", at=(0.145, -0.018, 0), turn=26, round_=0.8)
    parts += _bottle("whisky", 0.265, 0.040, 0.0155, 0.66, (0.075, 0.026, 0.004), "label_stout", cork, at=(0.250, 0.008, 0), turn=-9, round_=0.4)
    parts += _bottle("medicine", 0.165, 0.029, 0.013, 0.66, (0.007, 0.016, 0.05), None, cork, at=(0.342, -0.012, 0), sides=12, round_=0.35)
    return parts


def glasses_row():
    """Six tumblers and pint glasses, two upside down, one stout glass with
    its foam ring dried in."""
    glass, parts = p.GLASS(), []

    def tumbler(x, y, h, r0, r1, turned_over=False, sides=14):
        wall = 0.0022
        profile = [(0, 0.0), (r0 * 0.94, 0.0), (r0, 0.004), (r1, h), (r1 - wall, h), (r0 - wall, 0.014), (0, 0.012)]
        return s.turned(glass, profile, sides, (x, y, h if turned_over else 0), (180 if turned_over else 0, 0, 0))

    parts += [tumbler(-0.27, 0.01, 0.148, 0.030, 0.043), tumbler(-0.165, -0.012, 0.148, 0.030, 0.043, True),
              tumbler(-0.055, 0.012, 0.092, 0.033, 0.038), tumbler(0.035, -0.014, 0.092, 0.033, 0.038, True),
              tumbler(0.135, 0.008, 0.148, 0.030, 0.043), tumbler(0.245, -0.006, 0.066, 0.021, 0.025)]
    from lived_in.looks import look

    dregs = look("dregs", None, (0.022, 0.009, 0.004), rough=0.12, patchy=0.4, patch=0.02, spots=(0.42, 0.34, 0.22), spot=0.4, spot_wave=0.012, spot_rough=0.5, dirt=0)
    parts.append(s.turned(dregs, [(0.0277, 0.014), (0.0300, 0.036), (0, 0.036)], 14, (-0.27, 0.01, 0)))
    parts.append(s.turned(dregs, [(0.0195, 0.0142), (0.0200, 0.020), (0, 0.020)], 12, (0.245, -0.006, 0)))
    return parts


def crate_of_bottles():
    """A brewer's crate, twelve holes, nine bottles left."""
    L, W = 0.47, 0.36
    wood, parts = p.pine(), []
    random.seed(4)
    for side in (-1, 1):
        for z, h in ((0.012, 0.105), (0.13, 0.115)):
            parts.append(s.box(wood, (L, 0.012, h), (0, side * (W / 2 - 0.006), z), bevel=0.002))
        for z, h in ((0.012, 0.105), (0.13, 0.12)):
            parts.append(s.box(wood, (0.016, W - 0.024, h), (side * (L / 2 - 0.010), 0, z), bevel=0.002, grain="y"))
        parts.append(s.box(p.driftwood(), (0.022, W * 0.55, 0.03), (side * (L / 2 + 0.010), 0, 0.17), bevel=0.005, grain="y"))
    parts.append(s.box(wood, (L - 0.02, W - 0.02, 0.012), (0, 0, 0.004), bevel=0.001))
    for k in range(1, 4):
        parts.append(s.box(wood, (0.006, W - 0.03, 0.11), (-L / 2 + k * L / 4, 0, 0.02), weight=0.7, grain="y"))
    for k in range(1, 3):
        parts.append(s.box(wood, (L - 0.035, 0.006, 0.11), (0, -W / 2 + k * W / 3, 0.021), weight=0.7))
    return parts


def crate_bottles():
    """Where the nine left stand: clones of the two bottles."""
    random.seed(4)
    missing, places = {(1, 2), (3, 0), (2, 1)}, []
    for i in range(4):
        for j in range(3):
            if (i, j) not in missing:
                at = (-0.235 + (i + 0.5) * 0.1175, -0.18 + (j + 0.5) * 0.12, 0.016)
                places.append(("_ale" if (i + j) % 3 else "_stout", at, random.uniform(-160, 160), (0.8, 0.8, 0.8)))
    return places


def mug_and_plate():
    """An enamel plate with bread and the last of a herring, a mug of tea, a
    knife: somebody's lunch."""
    from lived_in.looks import look

    white = p.enamel("white", (0.62, 0.61, 0.55), rim=(0.012, 0.018, 0.05))
    blue = p.enamel("blue", (0.022, 0.05, 0.13), chips=0.2)
    parts = [s.turned(white, [(0, 0.006), (0.066, 0.004), (0.075, 0.006), (0.088, 0.016), (0.112, 0.022), (0.113, 0.024), (0.088, 0.0185), (0.074, 0.0085), (0, 0.0085)], 24, (-0.06, 0, 0))]
    mug = (0.125, 0.03, 0)
    parts.append(s.turned(blue, [(0, 0.003), (0.038, 0.0), (0.041, 0.004), (0.042, 0.080), (0.0435, 0.083), (0.041, 0.083), (0.039, 0.078), (0.039, 0.058)], 18, mug))
    tea = look("tea", None, (0.075, 0.028, 0.009), rough=0.06, patchy=0.1, dirt=0.3, soft=0.0)
    parts.append(s.turned(tea, [(0.0392, 0.056), (0, 0.056)], 18, mug))
    handle = s.curve([(0.041, 0, 0.068), (0.066, 0, 0.066), (0.070, 0, 0.040), (0.058, 0, 0.018), (0.040, 0, 0.016)], count=8)
    parts.append(s.move(s.rope(blue, handle, 0.009, 6, flat=0.6), mug, (0, 0, -35)))
    crust = look("crust", "stained_pine", (0.20, 0.092, 0.032), chroma=0.5, size=0.25, rough=0.85, bump=1.2, patchy=0.5, patch=0.02, spots=(0.42, 0.28, 0.13), spot=0.35, spot_wave=0.02)
    crumb = look("crumb", None, (0.52, 0.37, 0.19), rough=0.95, patchy=0.35, patch=0.008, dirt=0.4, dirt_at=0.02)
    outline = [(0.045 * math.cos(a) * (1.25 if math.sin(a) > 0 else 1), 0.032 * math.sin(a) + (0.006 if math.sin(a) > 0.3 else 0)) for a in np.linspace(0, TAU, 14, endpoint=False)]
    parts.append(s.plate(crumb, outline, 0.012, (-0.095, 0.022, 0.0095), (4, -3, 25), bevel=0.002))
    heel = s.turned(crust, [(0, 0), (0.028, 0.001), (0.037, 0.012), (0.034, 0.030), (0.018, 0.041), (0, 0.043)], 12, (-0.035, 0.035, 0.009), (0, 0, 20), squash=(1.25, 0.85))
    parts.append(heel)
    skin = look("herring", None, (0.20, 0.22, 0.235), rough=0.3, metal=0.25, patchy=0.5, patch=0.012, spots=(0.03, 0.045, 0.06), spot=0.35, spot_wave=0.02, spot_rough=0.35, dirt=0.4)
    body = s.curve([(-0.10, -0.045, 0.014), (-0.05, -0.052, 0.017), (0.0, -0.045, 0.016), (0.028, -0.030, 0.014)], count=10)
    parts.append(s.rope(skin, body, 0.026, 8, flat=0.6, taper=[0.25, 0.7, 0.95, 1, 1, 0.9, 0.75, 0.55, 0.35, 0.22]))
    parts.append(s.plate(skin, [(0, 0), (0.022, 0.014), (0.017, 0.0), (0.022, -0.014)], 0.002, (0.027, -0.031, 0.0125), (0, 0, 32)))
    steel = look("cutlery", None, (0.42, 0.42, 0.41), rough=0.32, metal=0.95, patchy=0.3, patch=0.02, spots=(0.12, 0.09, 0.06), spot=0.25, spot_wave=0.02)
    blade = [(0, -0.008), (0.085, -0.008), (0.105, 0.0), (0.105, 0.004), (0, 0.006)]
    parts.append(s.plate(steel, blade, 0.0016, (0.045, -0.085, 0.001), (0, 0, 8)))
    parts.append(s.box(p.oak(), (0.095, 0.017, 0.012), (0.0, -0.092, 0.0), (0, 0, 8), bevel=0.004))
    return parts


def kettle():
    """A two-litre enamel stove kettle, soot up its sides."""
    from lived_in.looks import look

    pot = look("kettle", None, (0.028, 0.085, 0.062), rough=0.22, patchy=0.12, worn=(0.02, 0.018, 0.018), wear=0.4, wear_at=0.004,
               spots=(0.05, 0.03, 0.02), spot=0.16, spot_wave=0.03, foot=(0.09, 0.85), grime=(0.012, 0.011, 0.010), dirt=0.6)
    parts = [s.turned(pot, [(0, 0.002), (0.098, 0.0), (0.108, 0.008), (0.112, 0.03), (0.108, 0.075), (0.092, 0.115), (0.066, 0.138), (0.062, 0.146), (0.056, 0.146)], 22)]
    parts.append(s.turned(pot, [(0.064, 0.144), (0.060, 0.150), (0.036, 0.160), (0.012, 0.165), (0, 0.165)], 18))
    parts.append(s.turned(p.oak(), [(0.006, 0.163), (0.007, 0.172), (0.015, 0.180), (0.014, 0.190), (0, 0.194)], 10))
    spout = s.curve([(0.086, 0, 0.045), (0.125, 0, 0.068), (0.148, 0, 0.108), (0.176, 0, 0.140)], count=9)
    parts.append(s.rope(pot, spout, 0.046, 10, taper=[1.15, 1.05, 0.92, 0.8, 0.7, 0.62, 0.56, 0.54, 0.6]))
    bail = s.curve([(-0.076, 0, 0.128), (-0.090, 0, 0.18), (-0.060, 0, 0.245), (0.0, 0, 0.268), (0.060, 0, 0.245), (0.090, 0, 0.18), (0.076, 0, 0.128)], count=18)
    parts.append(s.rope(p.iron(), bail, 0.007, 6))
    parts.append(s.rope(p.oak(), bail[6:12], 0.021, 8, taper=[0.75, 1, 1.05, 1.05, 1, 0.75]))
    for side in (-1, 1):
        parts.append(s.box(p.iron(), (0.012, 0.022, 0.03), (side * 0.077, 0, 0.112), (0, side * 38, 0), bevel=0.002))
    return parts


# Hung up ------------------------------------------------------------------------


def _coat(look, seed, width=0.46, length=0.98, collar=0.07, open_=True, sleeve=0.60, folds=1.0):
    """A coat hung by its loop, which is at the origin: the shoulders fall
    away from the hook, the back lies on the wall, and the skirt folds more the
    lower it hangs. Its `prn` shows what is sewn on the front."""
    rng = np.random.default_rng(seed)
    q = rng.uniform(0, TAU, 12)
    lean = rng.uniform(-0.02, 0.02)
    heights = [0.0, 0.05, 0.14, 0.24, 0.5, 1.0]
    halves = [0.050, 0.075, 0.150, width * 0.43, width * 0.45, width * 0.50]
    deeps = [0.040, 0.055, 0.072, 0.085, 0.080, 0.088]

    def skin(u, v):
        t = v ** 0.92
        # From the front edge round the back to the other edge, lapped over it.
        a = -math.pi / 2 + (0.02 + u * 1.055) * TAU
        half, deep = np.interp(t, heights, halves), np.interp(t, heights, deeps)
        x = half * math.copysign(abs(math.cos(a)) ** 0.85, math.cos(a))
        y = deep * math.sin(a)
        amp = folds * (0.003 + 0.026 * t**1.3) * (0.45 if math.sin(a) > 0.3 else 1.0)
        w = (math.sin(3 * a + q[0] + 0.8 * t) + 0.75 * math.sin(5 * a + q[1] - 1.1 * t) + 0.45 * math.sin(9 * a + q[2] + 1.5 * t)) / 1.5
        w = math.copysign(abs(w) ** 0.8, w)
        droop = 0.010 * math.exp(-((t - 0.22) / 0.1) ** 2) * math.sin(4 * a + q[3])
        r = amp * w + droop + (0.011 if u > 0.93 else 0.0)
        x, y = x + math.cos(a) * r, y + math.sin(a) * r * 1.1
        hem = 0.012 * math.sin(2 * a + q[4]) * t
        return x + lean * t, min(y, 0.078 + 0.012 * t) - 0.095, -t * length + hem - 0.05 * abs(x) * (1 if t > 0.1 else 0)

    parts = []
    n, m = 34, 14
    body = s.sheet(look, skin, n, m, (TAU * width * 0.35, length), angle=70, weight=0.8)
    prn = body.data.uv_layers.new(name="prn") if "prn" not in body.data.uv_layers else body.data.uv_layers["prn"]
    k = 0
    for j in range(m):
        for i in range(n):
            for c, d in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
                u = c / n
                side = u + 0.5 if u < 0.27 else u - 0.5 if u > 0.75 else None
                prn.data[k].uv = ((side - 0.5) * 1.75 + 0.5, 1 - d / m) if side is not None and open_ else s.OFF
                k += 1
    parts.append(body)
    if collar:
        def lapel(u, v):
            a = -math.pi / 2 + (0.05 + u * 0.90) * TAU
            r = 0.056 + 0.030 * v + 0.006 * math.sin(3 * a + q[5])
            return r * 1.15 * math.cos(a) + lean * 0.1, min(r * 0.85 * math.sin(a), 0.07) - 0.090, 0.012 - collar * v * (1.25 if math.sin(a) < 0 else 0.8) - 0.012 * abs(math.cos(a))
        parts.append(s.sheet(look, lapel, 14, 2, (0.36, collar), angle=70))
    for side in (-1, 1):
        bend = rng.uniform(-0.02, 0.03)
        fwd = rng.uniform(0.0, 0.03)
        path = s.curve([(side * width * 0.27, -0.088, -length * 0.0 - 0.115), (side * width * 0.46, -0.092 - fwd * 0.3, -0.20), (side * (width * 0.52 + 0.012), -0.095 - fwd, -0.36),
                        (side * (width * 0.51 + bend), -0.100 - fwd * 1.5, -0.115 - sleeve * 0.75), (side * (width * 0.50 + bend * 1.5), -0.105 - fwd * 2, -0.115 - sleeve)], count=17)

        def tube(u, v, path=path, side=side):
            k = v * 16
            i = min(15, int(k))
            c = path[i] + (path[i + 1] - path[i]) * (k - i)
            a = u * TAU
            r = np.interp(v, [0, 0.12, 0.3, 1.0], [0.050, 0.068, 0.062, 0.052])
            # Creases where the elbow was, and long flutes below the shoulder.
            r += folds * (0.007 * math.sin(2 * a + q[6] + side) + 0.005 * math.sin(4 * a + q[7]) + 0.0065 * math.sin(v * 42 + 1.5 * math.sin(a + q[8])) * math.exp(-((v - 0.52) / 0.2) ** 2))
            return c[0] + r * 0.88 * math.cos(a), min(c[1] + r * 1.05 * math.sin(a), -0.004), c[2] + (0.02 * side * math.cos(a) * -1 if v < 0.2 else 0)

        parts.append(s.sheet(look, tube, 10, 12, (0.38, sleeve), angle=70, weight=0.7))
    for part in parts:  # faces out
        inward = sum(p_.normal.y * p_.area for p_ in part.data.polygons if p_.center.y < -0.12)
        if inward > 0:
            part.data.flip_normals()
    return parts


def _hook(x, look, parts, z=0.0):
    parts.append(s.box(look, (0.018, 0.006, 0.07), (x, -0.028, z - 0.03), bevel=0.0015, weight=0.7))
    parts.append(s.rope(look, s.curve([(x, -0.03, z - 0.018), (x, -0.062, z - 0.028), (x, -0.078, z - 0.004), (x, -0.074, z + 0.016)], count=8), 0.008, 6, weight=0.7))
    parts.append(s.rope(look, s.curve([(x, -0.03, z + 0.028), (x, -0.065, z + 0.045), (x, -0.095, z + 0.072)], count=6), 0.008, 6, weight=0.7, taper=[1, 1, 1, 1, 1.2, 1.7]))


def oilskin_coats():
    """Two oilskins and a jersey on a rail 1.3 m long; the rail's middle is at
    the origin, the coats fall about 1.05 m below it."""
    parts = [s.box(p.painted("green", (0.030, 0.062, 0.045)), (1.32, 0.024, 0.11), (0, -0.012, -0.055), bevel=0.005)]
    iron = p.iron()
    for k in range(5):
        _hook(-0.52 + k * 0.26, iron, parts)
    yellow = _coat(p.oilskin("yellow", (0.40, 0.205, 0.012)), 1, 0.48, 1.02, sleeve=0.64)
    navy = _coat(p.oilskin("navy", (0.008, 0.014, 0.030)), 2, 0.46, 0.92)
    jersey = _coat(p.cloth("jersey", "knitted_fleece", (0.12, 0.105, 0.085), size=0.25, wrinkle=0.5), 5, 0.42, 0.66, collar=0.035, open_=False, folds=0.7, sleeve=0.55)
    for coat, x, turn in ((yellow, -0.52, 0), (navy, 0.0, 0), (jersey, 0.52, 0)):
        parts += [s.move(q, (x, -0.030, 0.0), (0, turn, 0)) for q in coat]
    return parts


def framed_pictures():
    """Four small harbour photographs, hung over the years, none quite level.
    1.15 m wide; the middle of the group is at the origin."""
    parts = []
    frames = {"black": p.painted("black", (0.018, 0.017, 0.016), wear=0.45, chips=0.1), "oak": p.oak(), "pine": p.pine(),
              "gilt": p.painted("gilt", (0.26, 0.16, 0.05), rough=0.4, chips=0.1)}

    def frame(photo, look, x, z, w, h, roll, bar=0.022, deep=0.020):
        own = [s.box(p.paper(photo), (w, 0.004, h), (0, -0.008, -h / 2), prn="front", weight=1.5)]
        for side in (-1, 1):
            own.append(s.box(frames[look], (bar, deep, h + 2 * bar), (side * (w / 2 + bar / 2), -deep / 2, -h / 2 - bar), bevel=0.003))
            own.append(s.box(frames[look], (w, deep, bar), (0, -deep / 2, side * (h / 2 + bar / 2) - bar / 2), bevel=0.003))
        parts.extend(s.move(q, (x, 0, z), (0, roll, 0)) for q in own)

    frame("photo_town", "oak", -0.365, 0.055, 0.34, 0.235, 1.2)
    frame("photo_boats", "black", 0.005, -0.015, 0.215, 0.288, -0.8, 0.016)
    frame("photo_masts", "gilt", 0.345, 0.115, 0.285, 0.197, -2.6, 0.026)
    frame("photo_shore", "pine", 0.330, -0.165, 0.235, 0.162, 0.7, 0.014)
    return parts


def books_row():
    """Fourteen worn books, 0.55 m, two of them leaning."""
    from lived_in.looks import look

    colours = [(0.10, 0.022, 0.018), (0.018, 0.035, 0.065), (0.022, 0.052, 0.030), (0.13, 0.075, 0.03), (0.035, 0.022, 0.018), (0.16, 0.13, 0.085)]
    bindings = [look(f"binding{i}", "book_pattern", c, chroma=0.05, size=0.3, rough=0.8, worn=tuple(0.25 * v + 0.16 for v in c), wear=0.55, wear_at=0.004,
                     patchy=0.3, patch=0.04, prn="spines", prn_wear=0.6, prn_rough=0.5) for i, c in enumerate(colours)]
    pages = p.paper()
    rng = random.Random(8)
    parts, x = [], -0.275
    for k in range(14):
        t, h, d = rng.uniform(0.022, 0.05), rng.uniform(0.17, 0.26), rng.uniform(0.12, 0.165)
        lean = {12: 9, 13: 13}.get(k, rng.choice([0, 0, 0.6]))
        look_, pick = bindings[(k * 5 + k // 4) % 6], (k * 3) % 8
        case = []
        r = t * 0.32
        # The case: a rounded spine to the front and two boards.
        outline = [(t / 2 * math.sin(a), 0.004 - r * math.cos(a)) for a in np.linspace(-math.pi / 2, math.pi / 2, 8)]
        verts = [(ox, oy, z) for z in (0, h) for ox, oy in outline]
        m = len(outline)
        faces = [(i, i + 1, i + 1 + m, i + m) for i in range(m - 1)]
        mesh = bpy.data.meshes.new("case")
        mesh.from_pydata(verts, [], faces)
        run = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(np.array(outline), axis=0).T))])
        uv, prn = [], []
        for i in range(m - 1):
            uv += [(run[i], 0), (run[i + 1], 0), (run[i + 1], h), (run[i], h)]
            u0, u1 = (verts[i][0] / t + 0.5 + pick) / 8, (verts[i + 1][0] / t + 0.5 + pick) / 8
            prn += [(u0, 0), (u1, 0), (u1, 1), (u0, 1)]
        mesh.uv_layers.new(name="src").data.foreach_set("uv", np.array(uv, np.float32).ravel())
        mesh.uv_layers.new(name="prn").data.foreach_set("uv", np.array(prn, np.float32).ravel())
        case.append(s.finish(s.link(mesh), look_, angle=45))
        case.append(s.box(pages, (t - 0.0052, d * 0.95, h - 0.008), (0, d * 0.5 + 0.005, 0.004), weight=0.8, grain="z"))
        for side in (-1, 1):
            case.append(s.box(look_, (0.0028, d - 0.005, h), (side * (t / 2 - 0.0014), d / 2 + 0.0025, 0), weight=0.8, grain="z"))
        width = t + math.sin(math.radians(lean)) * h * (0.35 if lean > 5 else 0)
        if lean > 5:
            for q in case:
                s.move(q, (-t / 2, 0, 0))
                s.move(q, (t / 2, 0, 0), (0, -lean, 0))
        parts += [s.move(q, (x + width / 2, -0.07 + rng.uniform(-0.008, 0.008), 0)) for q in case]
        x += width + 0.0012
    lo, hi = s.bounds(parts)
    for q in parts:
        s.move(q, (-(lo[0] + hi[0]) / 2, 0, -max(0.0, lo[2])))
    return parts


def ledger_open():
    """The landings book, open at today, and the pencil in its fold."""
    from lived_in.looks import look

    W, D = 0.46, 0.31
    cover = look("ledger_cover", "book_pattern", (0.030, 0.045, 0.034), chroma=0.1, size=0.3, rough=0.7, worn=(0.2, 0.16, 0.1), wear=0.5)
    parts = [s.box(cover, (W + 0.012, D + 0.012, 0.004), (0, 0, 0), bevel=0.001, weight=0.7)]

    def height(u):
        q = abs(2 * u - 1)
        return 0.005 + 0.021 * (1 - math.exp(-q * 9)) * (1 - 0.35 * q) * (1.12 if u < 0.5 else 0.8)

    parts.append(s.sheet(p.paper("ledger"), lambda u, v: ((u - 0.5) * W, (v - 0.5) * D, height(u)), 20, 1, (W, D), prn=True, weight=1.5))
    edge = p.paper()
    for v, flip in ((0.0, False), (1.0, True)):
        parts.append(s.sheet(edge, lambda u, q, v=v, f=flip: (((1 - u if f else u) - 0.5) * W, (v - 0.5) * D, 0.004 + q * (height(1 - u if f else u) - 0.004)), 20, 1, (W, 0.02), weight=0.7))
    for u, flip in ((0.0, True), (1.0, False)):
        parts.append(s.sheet(edge, lambda q, v, u=u, f=flip: ((u - 0.5) * W, ((1 - q if f else q) - 0.5) * D, 0.004 + v * (height(u) - 0.004)), 1, 1, (D, 0.02), weight=0.7))
    lead = look("pencil", None, (0.26, 0.045, 0.02), rough=0.4, patchy=0.1, worn=(0.4, 0.28, 0.15), wear=0.5, wear_at=0.002)
    tip = p.pine()
    a, b = np.array([0.075, -0.045, 0.0268]), np.array([0.175, 0.095, 0.0235])
    d = (b - a) / np.linalg.norm(b - a)
    parts.append(s.rope(lead, [a, b], 0.0072, 6))
    parts.append(s.rope(tip, [a, a - d * 0.018], 0.0072, 6, taper=[1, 0.08]))
    return parts


def newspaper_stack():
    """A bundle of old Echoes, tied, one loose on top."""
    parts = []
    rng = random.Random(6)
    W, D, z = 0.30, 0.205, 0.0
    plain = p.paper()
    for k in range(9):
        h = rng.uniform(0.010, 0.017)
        top = k == 8
        look_ = p.paper("newspaper") if top else plain
        q = s.box(look_, (W + rng.uniform(-0.006, 0.006), D * 2 * 0.5 + rng.uniform(-0.006, 0.006), h), (rng.uniform(-0.008, 0.008), rng.uniform(-0.008, 0.008), z), (0, 0, rng.uniform(-3.5, 3.5)),
                  bevel=0.003, seg=1, weight=0.9 if not top else 1.4)
        if top:  # folded once: the front page's upper half shows
            layer = q.data.uv_layers["prn"]
            for face in q.data.polygons:
                for li in face.loop_indices:
                    co = q.data.vertices[q.data.loops[li].vertex_index].co
                    layer.data[li].uv = (co.x / W + 0.5, 0.5 + 0.5 * (co.y / D + 0.5)) if face.normal.z > 0.5 else s.OFF
        parts.append(q)
        z += h - 0.0004
    loop = [(0.04, -D / 2 - 0.012, z * 0.5), (0.042, -D / 2 - 0.004, z + 0.002), (0.045, 0, z + 0.003), (0.048, D / 2 + 0.004, z + 0.002), (0.05, D / 2 + 0.012, z * 0.5), (0.05, D / 2 + 0.006, 0.004)]
    parts.append(s.rope(p.ROPE(), s.curve(loop, count=18), 0.004, 4, HEMP))
    front = [(0.038, -D / 2 - 0.006, 0.004), (0.04, -D / 2 - 0.012, z * 0.5)]
    parts.append(s.rope(p.ROPE(), front, 0.004, 4, HEMP))
    return parts


BLUE_DYE, ORANGE_DYE, GREY_DYE = (0.045, 0.15, 0.38), (0.72, 0.15, 0.02), (0.55, 0.57, 0.57)


def fill(kit, want):
    """Adds the batch's pieces to `kit` (all, or those `want` names)."""
    single = {f.__name__: f for f in (nets_heap, net_hanging, rope_coil_large, rope_coil_hung, fender_tyre_chain, wood_chair_a, wood_chair_b,
                                      stool, bottles_row, glasses_row, mug_and_plate, kettle, oilskin_coats, framed_pictures,
                                      books_row, ledger_open, newspaper_stack)}
    for name, make in single.items():
        if want(name):
            random.seed(name)
            kit.piece(name, make())
    if want("crate_of_bottles"):
        for kind in ("ale", "stout"):
            kit.piece(f"_{kind}", _bottle(kind, 0.235, 0.031, 0.013, 0.56, BROWN, f"label_{kind}", round_=0.8, sides=9))
        kit.piece("crate_of_bottles", crate_of_bottles(), crate_bottles())
    if want("lobster_pot"):
        kit.piece("_pot", lobster_pot())
        blue, orange, green = {"net": p.BLUE}, {"net": (0.80, 0.20, 0.035)}, {"net": (0.06, 0.24, 0.16)}
        kit.piece("lobster_pot", (), [("_pot", (0, 0, 0), 0, blue)])
        kit.piece("lobster_pot_orange", (), [("_pot", (0, 0, 0), 0, orange)])
        kit.piece("lobster_pot_stack", stack_ropes(), [("_pot", (-0.02, 0.0, 0), 1.5, blue), ("_pot", (0.03, 0.50, 0), 183, green),
                                                       ("_pot", (0.72, 0.12, 0), 94, orange), ("_pot", (0.04, 0.24, 0.40), (2, 1, -7), orange)])
    if want("fish_box"):
        kit.piece("_fish_box", fish_box())
        kit.piece("fish_box", (), [("_fish_box", (0, 0, 0), 0, BLUE_DYE)])
        kit.piece("fish_box_orange", (), [("_fish_box", (0, 0, 0), 0, ORANGE_DYE)])
        kit.piece("fish_box_stack", (), [
            ("_fish_box", (0, 0, 0), 0.6, BLUE_DYE), ("_fish_box", (0.008, 0.004, 0.198), 180.8, BLUE_DYE), ("_fish_box", (-0.010, -0.004, 0.396), -1.4, ORANGE_DYE),
            ("_fish_box", (0.004, 0.006, 0.594), 178.5, GREY_DYE), ("_fish_box", (0.02, 0.0, 0.792), 4.5, BLUE_DYE)])


def stack_ropes():
    """The back line that ties the stacked creels together, and its tail."""
    path = s.curve([(-0.30, -0.10, 0.43), (-0.10, -0.02, 0.45), (0.12, -0.16, 0.42), (0.36, -0.27, 0.30), (0.42, -0.36, 0.05), (0.30, -0.46, 0.012), (0.08, -0.40, 0.012),
                    (-0.02, -0.52, 0.012), (0.22, -0.60, 0.012), (0.44, -0.50, 0.012), (0.40, -0.38, 0.026), (0.12, -0.44, 0.026)], count=70)
    return [s.rope(p.ROPE(), path, 0.014, 6, PLAIN, tint=(0.95, 0.42, 0.12))]
