"""The soldier's kit: helmet, headset, goggles, face covering, scarf, plate
carrier, pack, belt, holster, and knee pads (run inside Blender by
tools/blender_characters.py).

Every piece is modelled twice from the same functions: a game mesh of a few
hundred triangles and a dense mesh (about 1.5 mm) that carries the stitching,
webbing, creases, and wear, baked onto the game mesh's maps with the clothes
(tools/blender_hilo.py). The building blocks (rounded boxes, panels cast onto
the body, cords, the painted properties) are tools/blender_vest.py's.

The design is this game's own: no maker's shapes, marks, or names. What it
takes from how soldiers dress is the layout: a high-cut helmet over a headset,
goggles and a scarf so no skin shows, a plate high on the chest with the
magazines low on it, a radio on the off side with its cable to the headset,
and a small pack on the back.

Blender's axes: +Z up, -Y forward, the soldier's left at +X. The soldier
stands in the skeleton's rest pose, a T-pose 1.83 m tall with the eyes at
1.717 m.
"""

from __future__ import annotations

import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

import blender_gear as gear
import blender_hilo as hl
import blender_vest as vest
from blender_vest import ALBEDO, HARD, RIB, ROUGH, VELCRO, bulge, noise, pouch_detail, soft_box, smoothstep, strip, worn

HEAD = "DEF-head"
CHEST = ["DEF-spine.002", "DEF-spine.003"]
# The carrier and everything on it moves as one stiff piece: a plate does not
# bend, and pouches skinned to the ribs shear.
PLATES = ["DEF-spine.002=0.4", "DEF-spine.003=0.6"]
HIPS = "DEF-hips"
UP = Vector((0.0, 0.0, 1.0))


def log(*args):
    print("[operator]", *args, flush=True)


def ridged(p: np.ndarray, scale, seed: int) -> np.ndarray:
    """Creased cloth: broad soft swells that meet in narrow valleys, 0 to 1.
    `scale` is the creases' spacing in metres along each axis."""
    return hl.folds(p, 1.0 / np.asarray(scale, dtype=float), seed)


# --- Building blocks ---------------------------------------------------------------


def sweep(name: str, path, width: float, thick: float, role: str, material: str, detail=None, low: int = 8, seed: int = 0,
          high: bool = True, radius: float | None = None, closed: bool = False, round_low: bool = False, **props):
    """A strap, rail, or bar: a rounded rectangle `width` by `thick` swept
    along `path`, a function of t in 0..1 that gives (point, outward). The
    strap lies on `path` with its outer face `thick` above it.
    `detail(p, along, across, edge, outer, rows)` gives the dense mesh's
    offset along its normal: `along` and `across` in metres, `edge` the
    distance to the nearer long edge, `outer` 1 on the outer face."""
    r = min(radius if radius is not None else thick * 0.4, thick * 0.49, width * 0.49)
    probe = [path(float(t))[0] for t in np.linspace(0, 1, 65)]
    seg = np.r_[0.0, np.cumsum([(b - a).length for a, b in zip(probe, probe[1:])])]
    length = float(seg[-1])

    def section(dense: bool):
        """(across, out, normal across, normal out) round the rectangle."""
        hw, ht = width / 2, thick / 2
        if not dense and not round_low:
            pts = [(-hw, -ht), (-hw + r, ht), (hw - r, ht), (hw, -ht)]
            if thick > 0.008:
                pts = [(-hw, -ht), (-hw, ht - r), (-hw + r, ht), (hw - r, ht), (hw, ht - r), (hw, -ht)]
            return [(x, y) for x, y in pts]
        out = []
        step = 0.0016 if dense else 1e9
        corner = 4 if dense else 1
        for cx, cy, a0 in ((-hw + r, ht - r, 180), (hw - r, ht - r, 90), (hw - r, -ht + r, 0), (-hw + r, -ht + r, -90)):
            for k in range(corner + 1):
                a = math.radians(a0 - 90 * k / corner)
                out.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
        full = []
        for a, b in zip(out, out[1:] + out[:1]):
            n = max(1, int(math.dist(a, b) / step))
            full += [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n)]
        return full

    made = []
    for dense in ((False, True) if high else (False,)):
        n = max(6, int(length / 0.0018)) if dense else low
        ts = np.linspace(0, 1, n + 1)[: n if closed else n + 1]
        # Even spacing along the path, whatever its parameter does.
        ts = np.interp(ts * length, seg, np.linspace(0, 1, 65))
        sec = section(dense)
        verts, along, across, outward, normals = [], [], [], [], []
        for t in ts:
            q, o = path(float(t))
            e = 1e-3
            a, b = path(max(0.0, float(t) - e))[0], path(min(1.0, float(t) + e))[0]
            tangent = (b - a).normalized()
            o = (o - tangent * o.dot(tangent)).normalized()
            side = tangent.cross(o)
            for sx, sy in sec:
                verts.append(q + side * sx + o * (sy + thick / 2))
                along.append(float(np.interp(t, np.linspace(0, 1, 65), seg)))
                across.append(sx)
                outward.append(sy)
        faces = gear.grid_faces(len(ts), len(sec), closed=True)
        if not dense and thick < 0.006:
            # The underside of a strap lies on what it is sewn to.
            faces = [f for k, f in enumerate(faces) if k % len(sec) != len(sec) - 1]
        if closed:
            last = (len(ts) - 1) * len(sec)
            faces += [(last + i, last + (i + 1) % len(sec), (i + 1) % len(sec), i) for i in range(len(sec) - (not dense and thick < 0.006))]
        else:
            faces += [tuple(reversed(range(len(sec)))), tuple(range((len(ts) - 1) * len(sec), len(ts) * len(sec)))]
        obj = gear.new_object(name + ("_high" if dense else ""), verts, faces, role, material, **props)
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        bm.to_mesh(obj.data)
        bm.free()
        gear.smooth(obj, 180 if dense else 50)
        if dense:
            co, nn = vest.coords(obj), vest.vertex_normals(obj)
            rows = vest.base_rows(len(co))
            u, v = np.array(along), np.array(across)
            outer = (np.array(outward) > 0).astype(float)
            edge = width / 2 - np.abs(v)
            if detail is not None:
                off = detail(co, u, v, edge, outer, rows)
                vest.set_coords(obj, co + nn * off[:, None])
            worn(rows, co, edge, seed)
            vest.paint(obj, rows)
        else:
            strip_uvs(obj, len(ts), len(sec), length, width, thick, closed)
        made.append(obj)
    if high:
        vest.pair(made[0], made[1], cage=0.003, ray=0.008)
    return made[0]


def strip_uvs(obj, rings: int, sec: int, length: float, width: float, thick: float, closed: bool):
    """A swept strap unrolled flat: one long island, and its two ends."""
    me = obj.data
    uv = me.uv_layers.new(name="UVMap")
    co = vest.coords(obj).reshape(rings, sec, 3)
    around = np.zeros((rings, sec + 1))
    around[:, 1:] = np.cumsum(np.linalg.norm(np.roll(co, -1, axis=1) - co, axis=2), axis=1)
    mid = co.mean(axis=1)
    run = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(np.vstack([mid, mid[:1]]), axis=0), axis=1))]
    for poly in me.polygons:
        idx = list(poly.vertices)
        rows, cols = [i // sec for i in idx], [i % sec for i in idx]
        if len(set(rows)) == 1:
            for li, i in zip(poly.loop_indices, idx):
                p = co[i // sec, i % sec] - mid[i // sec]
                uv.data[li].uv = (float(p @ np.array([0.7, 0.7, 0.1])), float(p[2]) + 10.0 + rows[0])
            continue
        for li, rr, cc in zip(poly.loop_indices, rows, cols):
            c = cc + sec if cc == 0 and max(cols) == sec - 1 and min(cols) == 0 and cols.count(0) and (sec - 1) in cols else cc
            r = rr + rings if closed and rr == 0 and max(rows) == rings - 1 else rr
            uv.data[li].uv = (float(run[r]), float(around[min(rr, rings - 1), c]))
    obj["uv_done"] = True


def patch(name: str, fn, low: tuple[int, int], size: tuple[float, float], role: str, material: str, inside: Vector, detail=None, seed: int = 0,
          closed: bool = True, cap: bool = False, crease: float = 50.0, step: float = 0.0016, cage: float = 0.004, ray: float = 0.01, unroll: bool = True, **props):
    """A surface `fn(u, v)` over 0..1 by 0..1 (arrays), as a game mesh with
    `low` cells and a dense mesh about `step` metres a cell over its `size`.
    `closed` joins u = 1 to u = 0, `cap` closes v = 1 in one point. It faces
    away from `inside`. With `unroll` its map is the flat sheet."""
    made = []
    for dense in (False, True):
        nu, nv = (max(8, int(size[0] / step)), max(6, int(size[1] / step))) if dense else low
        us = np.linspace(0, 1, nu + 1)[: nu if closed else nu + 1]
        vs = np.linspace(0, 1, nv + 1)[: nv if cap else nv + 1]
        U, V = np.meshgrid(us, vs)
        pts = fn(U, V).reshape(-1, 3)
        cols = len(us)
        faces = gear.grid_faces(len(vs), cols, closed=closed)
        if cap:
            pts = np.vstack([pts, fn(np.zeros((1, 1)), np.ones((1, 1))).reshape(1, 3)])
            last = (len(vs) - 1) * cols
            faces += [(last + i, last + (i + 1) % cols, len(pts) - 1) for i in range(cols if closed else cols - 1)]
        obj = vest.from_arrays(name + ("_high" if dense else ""), pts, faces, role, material, **props)
        co, n = vest.coords(obj), vest.vertex_normals(obj)
        if ((co - np.array(inside)) * n).sum() < 0:
            obj.data.flip_normals()
            n = -n
        if dense:
            rows = vest.base_rows(len(co))
            u = np.r_[U.reshape(-1), np.zeros(int(cap))]
            v = np.r_[V.reshape(-1), np.ones(int(cap))]
            if detail is not None:
                vest.set_coords(obj, co + n * detail(co, n, u, v, rows)[:, None])
            vest.paint(obj, rows)
        if not dense and unroll:
            uv = obj.data.uv_layers.new(name="UVMap")
            at_u = np.r_[U.reshape(-1), np.zeros(int(cap))]
            at_v = np.r_[V.reshape(-1), np.ones(int(cap))]
            for poly in obj.data.polygons:
                around = [float(at_u[i]) for i in poly.vertices]
                over = closed and max(around) - min(around) > 0.5
                for li, i, a in zip(poly.loop_indices, poly.vertices, around):
                    uv.data[li].uv = ((a + 1.0 if over and a < 0.5 else a) * size[0], float(at_v[i]) * size[1])
            obj["uv_done"] = True
        gear.smooth(obj, 180 if dense else crease)
        made.append(obj)
    vest.pair(made[0], made[1], cage=cage, ray=ray)
    made[1]["contact"] = 1.6
    return made[0]


def webbing(period: float = 0.0, rib: float = 1.0):
    """A nylon strap: ribbed across, stitched down both edges, and with
    `period` a bar tack every so often."""

    def fn(p, u, v, edge, outer, rows):
        rows[:, RIB] = rib
        rows[:, ALBEDO] -= 0.03
        off = 0.00025 * np.sin(u * 2 * math.pi / 0.0032) * outer
        line = smoothstep(0.0006, 0.0, np.abs(edge - 0.0028)) * strip(u, 0.0036, 0.0022, 0.0004) * outer
        off -= 0.0004 * line
        rows[:, ALBEDO] += 0.06 * line
        if period:
            tack = strip(u, period, 0.004, 0.0006) * outer
            off += 0.0005 * tack
            rows[:, ALBEDO] += 0.05 * tack
        return off

    return fn


def moulded(albedo: float = 0.06, rough: float = 0.55, slots: float = 0.0, tinted: bool = False):
    """Moulded polymer: smooth, with a groove down the middle and slots."""

    def fn(p, u, v, edge, outer, rows):
        rows[:, HARD] = 1.0
        rows[:, ALBEDO] = 0.42 if tinted else albedo
        rows[:, ROUGH] = rough
        off = np.zeros(len(p))
        if slots:
            cut = strip(u, slots, slots * 0.45, 0.0006) * smoothstep(0.003, 0.0045, edge) * outer
            off -= 0.0018 * cut
            rows[:, ALBEDO] *= 1.0 - 0.35 * cut
        return off

    return fn


def nylon(seed: int, amount: float = 0.0012, **kw):
    """A sewn pouch whose cloth puckers along its seams and creases over
    what it holds (vest.pouch_detail underneath)."""
    base = pouch_detail(seed, **kw)

    def fn(p, n, h, rows):
        off = base(p, n, h, rows)
        face, edge, along = vest.box_edges(p, h)
        near = smoothstep(0.022, 0.006, edge)
        pucker = np.sin(along * 2 * math.pi / 0.0095 + 3.0 * noise(p, 90.0, seed)) * near * smoothstep(0.004, 0.007, edge)
        crease = ridged(p, (0.045, 0.045, 0.03), seed + 3) - 0.5
        off += amount * (0.55 * pucker + 1.3 * crease * smoothstep(0.004, 0.012, edge))
        rows[:, ALBEDO] += 0.05 * crease
        return off

    return fn


def sagged(amount: float = 0.004, heavy: float = 0.0, seed: int = 0):
    """Shape: a full pouch, swollen in the middle of its face and hanging a
    little lower and fuller at the bottom, never quite square."""
    swell = bulge(amount)

    def fn(p, n, h):
        low = np.clip(-p[:, 2] / h[2], 0, 1)
        lumps = noise(p + seed * 0.31, 60.0, seed) - 0.5
        return swell(p, n, h) + heavy * low * np.clip(-n[:, 1], 0, 1) + 0.0022 * lumps

    return fn


# --- Head ---------------------------------------------------------------------------

EYE_Z = 1.717
SHELL_C = Vector((0.0, -0.052, 1.737))
SHELL_R = (0.1135, 0.137, 0.138)


def rim_height(a):
    """The helmet's rim round the head, by angle (0 = front, pi = back): a
    finger above the goggles, cut high over the ear cups, and down to the
    nape behind them."""
    return eased(a, RIM)


def eased(a, table):
    """A height given at a few angles round the head (degrees, the same on
    both sides), interpolated without corners."""
    deg = np.degrees(np.abs(np.arctan2(np.sin(a), np.cos(a))))
    grid = np.arange(-60, 241)
    z = np.interp(np.where(grid < 0, -grid, np.where(grid > 180, 360 - grid, grid)), *zip(*table))
    kernel = np.hanning(25)
    z = np.convolve(np.pad(z, 12, mode="edge"), kernel / kernel.sum(), mode="valid")
    return np.interp(deg, grid, z)


RIM = ((0, 1.7575), (35, 1.757), (52, 1.7625), (66, 1.771), (100, 1.771), (118, 1.752), (138, 1.706), (180, 1.692))
BAND = ((0, 1.7875), (40, 1.789), (75, 1.799), (110, 1.797), (150, 1.770), (180, 1.764))


def shell_point(a, z):
    """The helmet's outer surface at angle `a` and height `z` (arrays)."""
    rx, ry, rz = SHELL_R
    k = (z - SHELL_C.z) / rz
    ring = np.where(k > 0, np.sqrt(np.clip(1 - np.abs(k) ** 2.4, 0, 1)), 1.0 - 0.9 * np.clip(-k, 0, 1) ** 2)
    s, c = np.sin(a), np.cos(a)
    # A little squarer than an ellipse in plan, and flatter at the brow.
    f = 1.0 / (np.abs(s) ** 2.25 + np.abs(c) ** 2.25) ** (1 / 2.25)
    x = SHELL_C.x + rx * ring * s * f
    y = SHELL_C.y - ry * ring * c * f
    # The brow's lip turns out a few millimetres.
    lip = 0.004 * np.exp(-(((z - rim_height(a)) / 0.012) ** 2)) * np.clip(c, 0, 1)
    return np.stack([x, y - lip, z], axis=-1)


def on_shell(a: float, z: float, lift: float = 0.0):
    p = Vector(shell_point(np.array(a), np.array(z)))
    e = 1e-3
    da = Vector(shell_point(np.array(a + e), np.array(z))) - p
    dz = Vector(shell_point(np.array(a), np.array(z + e))) - p
    n = da.cross(dz).normalized()
    if n.dot(p - SHELL_C) < 0:
        n = -n
    return p + n * lift, n


def helmet() -> list:
    """A high-cut helmet in a fabric cover: seams and creases, hook-and-loop
    fields, a rolled edge, side rails, a night-vision mount with its bungees,
    a battery box at the back with its cable over the crown, and the team's
    band."""
    out = []
    top = SHELL_C.z + SHELL_R[2]
    lip = 0.055

    def surface(U, V):
        """v runs from inside the rim, round its rolled edge, to the crown."""
        a = U * 2 * math.pi
        rim = rim_height(a)
        k = np.clip((V - lip) / (1 - lip), 0, 1)
        z = np.minimum(rim + (top - rim) * np.sin(k * math.pi / 2), top - 1e-6)
        q = shell_point(a, z)
        t = np.clip(1 - V / lip, 0, 1)[..., None]
        inward = np.array(tuple(SHELL_C)) - q
        inward[..., 2] = 0
        inward /= np.maximum(np.linalg.norm(inward, axis=-1, keepdims=True), 1e-9)
        return q + inward * 0.013 * t + np.array([0, 0, 0.004]) * t * t

    def detail(p, n, u, v, rows):
        a = u * 2 * math.pi
        x, y, z = p[:, 0], p[:, 1], p[:, 2]
        above = np.where(v > lip, z - rim_height(a), 0.0)
        cover = smoothstep(0.006, 0.0085, above)
        off = 0.0016 * smoothstep(0.0, 0.003, above) * (1 - cover)
        rows[:, ALBEDO] -= 0.12 * (1 - cover)
        # The cover's cloth: pulled over the shell, gathered at the edge.
        gather = np.sin(a * 46 + 3 * noise(p, 40.0, 3)) * smoothstep(0.034, 0.012, above)
        crease = ridged(p, (0.07, 0.085, 0.04), 5) - 0.6
        off += cover * (0.0006 * gather + 0.0030 * crease)
        rows[:, ALBEDO] += 0.05 * crease * cover
        # Panel seams: two run front to back over the crown, one across it.
        for d in (np.abs(np.abs(x) - 0.043), np.abs(y - SHELL_C.y - 0.062) + 10.0 * (np.abs(x) > 0.043)):
            seam = smoothstep(0.0045, 0.0, d) * cover
            stitched = smoothstep(0.0007, 0.0, np.abs(d - 0.003)) * strip(y + z, 0.0036, 0.0022, 0.0004) * cover
            off += 0.0009 * seam - 0.0005 * stitched
            rows[:, ALBEDO] += 0.06 * stitched - 0.05 * smoothstep(0.0012, 0.0, d) * cover
        # Hook-and-loop fields: the crown, and both sides behind the rails.
        crown = np.maximum(np.abs(x) - 0.031, np.abs(y - SHELL_C.y + 0.02) - 0.05) + 10.0 * (z < 1.82)
        side = np.maximum(np.abs(y - SHELL_C.y - 0.02) - 0.04, np.abs(z - 1.8215) - 0.0145) + 10.0 * (np.abs(x) < 0.06)
        for d in (crown, side):
            field = smoothstep(0.0008, -0.0008, d)
            off += 0.0009 * field
            rows[:, VELCRO] = np.maximum(rows[:, VELCRO], field)
            rows[:, ALBEDO] -= 0.09 * field
            rows[:, ROUGH] += 0.1 * field
        rows[:, ROUGH] += 0.05
        worn(rows, p, np.abs(above) + 0.001, 4, grime=0.18)
        return off

    out.append(patch("helmet_shell", surface, (28, 9), (0.74, 0.22), "helmet", "helmet", SHELL_C, detail=detail, cap=True, unroll=False, rigid=HEAD))

    # The team's band: an elastic round the cover just above the rim.
    def band(t):
        a = t * 2 * math.pi
        return on_shell(a, float(eased(np.array(a), BAND)), 0.0004)

    out.append(sweep("helmet_band", band, 0.021, 0.0026, "accent", "band", detail=webbing(0.055, rib=0.7), low=30, seed=9,
                     closed=True, rigid=HEAD))
    # Side rails.
    for sx in (-1, 1):
        def rail(t, sx=sx):
            a = math.radians(47 + 74 * t)
            z = float(rim_height(np.array(a))) + 0.0115
            return on_shell(sx * a, z, 0.0)

        out.append(sweep(f"rail_{sx}", rail, 0.019, 0.0085, "webbing", "plastic", detail=moulded(tinted=True, slots=0.017), low=6,
                         seed=11, rigid=HEAD))
    # The night-vision mount: a plate on the brow with a notch and a lanyard.
    p, n = on_shell(0.0, 1.791, 0.0)
    fr = Matrix((Vector((1, 0, 0)), -n, Vector((1, 0, 0)).cross(-n))).transposed()

    def mount(p_, n_, h, rows):
        rows[:, HARD] = 1.0
        rows[:, ALBEDO] = 0.055
        rows[:, ROUGH] = 0.45
        x, y, z = p_[:, 0], p_[:, 1], p_[:, 2]
        front = n_[:, 1] < -0.5
        notch = smoothstep(0.0006, -0.0006, np.maximum(np.abs(x) - 0.0075, np.abs(z + 0.003) - 0.011)) * front
        screws = sum(smoothstep(0.0032, 0.0026, np.hypot(x - sx * 0.0185, z - sz * 0.012)) for sx in (-1, 1) for sz in (-1, 1)) * front
        worn(rows, p_, vest.box_edges(p_, h)[1], 13, grime=0.05)
        rows[:, ALBEDO] += 0.05 * screws
        return -0.0035 * notch + 0.0008 * screws

    out.append(soft_box("nvg_mount", p + n * 0.0045, (0.052, 0.012, 0.038), 0.004, "metal", "metal", frame=fr, detail=mount,
                        cuts=(2, 1, 2), seed=13, rigid=HEAD))
    for sx in (-1, 1):
        # Bungees from the mount back to the rails.
        path = [on_shell(sx * math.radians(d), z, 0.003)[0] for d, z in ((9, 1.797), (22, 1.796), (36, 1.79), (50, 1.782))]
        out.append(vest.cord(f"bungee_{sx}", path, 0.0021, segments=4, rigid=HEAD))
    # The battery box at the back, and its cable over the crown.
    p, n = on_shell(math.pi, 1.782, 0.0)
    fr = Matrix((Vector((-1, 0, 0)), -n, Vector((-1, 0, 0)).cross(-n))).transposed()
    out.append(soft_box("battery_box", p + n * 0.008, (0.082, 0.021, 0.048), 0.007, "webbing", "cordura", frame=fr, shape=sagged(0.003, 0.0, 15),
                        detail=nylon(15, velcro=(-0.028, 0.028, -0.012, 0.012)), cuts=(1, 1, 1), seed=15, rigid=HEAD))
    path = []
    for k in range(8):
        t = k / 7
        ang = math.radians(168 - 150 * t)
        z = 1.822 + 0.041 * math.sin(math.pi * min(1.0, t * 1.12)) - 0.012 * t
        q = Vector((0.026 + 0.012 * math.sin(math.pi * t), SHELL_C.y - math.cos(ang) * SHELL_R[1] * 0.98, z))
        d = (q - SHELL_C)
        # Onto the shell along the ray from its middle.
        lo, hi = 0.5, 1.5
        for _ in range(24):
            m = (lo + hi) / 2
            w = SHELL_C + d * m
            zz = min(w.z, SHELL_C.z + SHELL_R[2] - 1e-4)
            aa = math.atan2(w.x - SHELL_C.x, -(w.y - SHELL_C.y))
            s = Vector(shell_point(np.array(aa), np.array(zz)))
            if math.hypot(w.x - SHELL_C.x, w.y - SHELL_C.y) > math.hypot(s.x - SHELL_C.x, s.y - SHELL_C.y) or w.z > zz:
                hi = m
            else:
                lo = m
        path.append(SHELL_C + d * lo + d.normalized() * 0.002)
    out.append(vest.cord("nvg_cable", path, 0.0024, role="metal", material="polymer", segments=4, rigid=HEAD))
    return out


def headset() -> list:
    """Ear cups under the helmet's cut, hung from the rails, with a boom
    microphone on the left."""
    out = []
    for sx in (-1, 1):
        c = Vector((sx * 0.1015, -0.045, 1.7125))
        fr = Matrix((Vector((0, -sx, 0)), Vector((-sx, 0, 0)), UP)).transposed()
        fr = fr @ Matrix.Rotation(math.radians(6), 3, "X")

        def cup(p, n, h, rows):
            rows[:, HARD] = 0.7
            rows[:, ALBEDO] = 0.40
            rows[:, ROUGH] = 0.62
            x, y, z = p[:, 0], p[:, 1], p[:, 2]
            front = np.clip(-n[:, 1], 0, 1)
            d = np.hypot(x / 0.72, z)
            ring = smoothstep(0.0016, 0.0, np.abs(d - 0.029)) * front
            plate = smoothstep(0.0222, 0.021, d) * front
            ribs = plate * strip(z, 0.006, 0.0026, 0.0006)
            pad = smoothstep(0.002, 0.004, y - (-h[1] + 0.02))
            rows[:, ALBEDO] -= 0.14 * pad + 0.08 * ring
            rows[:, ROUGH] += 0.15 * pad
            worn(rows, p, np.abs(d - 0.036), 21, grime=0.1)
            return -0.0016 * ring + 0.0012 * plate - 0.0012 * ribs - 0.0035 * smoothstep(0.004, 0.0, np.abs(y - (-h[1] + 0.02)))

        out.append(soft_box(f"ear_cup_{sx}", c, (0.066, 0.037, 0.082), 0.0165, "webbing", "plastic", frame=fr,
                            shape=lambda p, n, h: -0.010 * np.clip((np.hypot(p[:, 0] / h[0], p[:, 2] / h[2]) - 0.92) / 0.45, 0, 1),
                            detail=cup, cuts=(3, 2, 3), seed=21, rigid=HEAD))

        def arm(t, sx=sx):
            return Vector((sx * (0.1165 + 0.004 * math.sin(math.pi * t)), -0.03 + 0.004 * t, 1.735 + 0.044 * t)), Vector((sx, 0, 0))

        out.append(sweep(f"cup_arm_{sx}", arm, 0.012, 0.005, "metal", "polymer", detail=moulded(), low=2, seed=23, rigid=HEAD))
    path = [Vector((0.112, -0.075, 1.690)), Vector((0.104, -0.112, 1.665)), Vector((0.079, -0.150, 1.647)), Vector((0.047, -0.178, 1.642))]
    out.append(vest.cord("mic_boom", path, 0.0019, role="metal", material="polymer", segments=4, rigid=HEAD))
    out.append(soft_box("mic", path[-1] + Vector((-0.006, -0.001, 0)), (0.026, 0.013, 0.013), 0.006, "metal", "polymer",
                        detail=pouch_detail(24, hard=True), cuts=(1, 1, 1), seed=24, rigid=HEAD))
    return out


def goggles() -> list:
    """Low-profile ballistic goggles: a soft frame with vents, a curved lens
    with a dark coating, and an elastic strap back to the ear cups."""
    out = []
    c = Vector((0.0, -0.066, 0.0))
    span = math.radians(68)

    def surface(a, v, lift):
        """`a` across the face, `v` -1 (bottom) to 1 (top)."""
        s, k = np.sin(a), np.cos(a)
        u = np.abs(a) / span
        top = 1.7505 - 0.007 * u ** 2.2
        nose = 0.0155 * np.exp(-((a / 0.23) ** 2))
        bottom = 1.6815 + nose + 0.011 * u ** 2.4
        z = bottom + (top - bottom) * (v + 1) / 2
        bow = 0.006 * (1 - v ** 2)
        tilt = -0.005 * v
        r_x, r_y = 0.089 + lift, 0.114 + lift + bow + tilt
        return np.stack([c.x + r_x * s, c.y - r_y * k ** 0.9, z], axis=-1)

    def outline(U, inset: float):
        """Round the frame: a rounded rectangle in (a / span, v)."""
        th = U * 2 * math.pi
        e = 0.42
        ca, sa = np.cos(th), np.sin(th)
        x = np.sign(ca) * np.abs(ca) ** e
        y = np.sign(sa) * np.abs(sa) ** e
        return x * span * (1 - inset * 0.62), y * (1 - inset * 1.55)

    def frame(U, V):
        """v from the frame's back edge on the face, out, over, and in to the
        lens's seat."""
        a, v = outline(U, 0.0)
        ks = [0.0, 0.30, 0.45, 0.80, 1.0]
        lift = np.interp(V, ks, [-0.013, 0.0, 0.0035, 0.0035, -0.001])
        inset = np.interp(V, ks, [-0.03, 0.0, 0.02, 0.105, 0.13])
        a, v = outline(U, inset)
        return surface(a, v, lift)

    def frame_detail(p, n, u, v, rows):
        rows[:, HARD] = 1.0
        rows[:, ALBEDO] = 0.05
        rows[:, ROUGH] = 0.6
        vents = strip(u, 1 / 44, 0.5 / 44, 0.0016) * smoothstep(0.06, 0.1, v) * smoothstep(0.27, 0.23, v)
        rows[:, ALBEDO] *= 1 - 0.7 * vents
        ridge = np.exp(-(((v - 0.62) / 0.05) ** 2))
        rows[:, ALBEDO] += 0.03 * np.exp(-(((v - 0.42) / 0.05) ** 2)) * noise(p, 200.0, 27)
        return 0.0007 * ridge - 0.0022 * vents

    out.append(patch("goggle_frame", frame, (26, 5), (0.40, 0.03), "metal", "polymer", c + Vector((0, 0.02, EYE_Z)), detail=frame_detail,
                     seed=27, step=0.0009, rigid=HEAD))
    # The lens: one curved piece in the frame's seat.
    def pane(U, V):
        a, v = outline(U, 0.13)
        k = np.sin(V * math.pi / 2)
        return surface(a * (1 - k), v * (1 - k), -0.0005 + 0.0015 * k)

    lens = patch("goggle_lens", pane, (20, 3), (0.36, 0.08), "visor", "lens", c + Vector((0, 0.02, EYE_Z)), cap=True, crease=180, step=0.004, unroll=False, rigid=HEAD)
    drop(lens, dense_only=True)  # clear plastic: its colour is the lens material's
    out.append(lens)
    for sx in (-1, 1):
        def strap(t, sx=sx):
            a = span * 0.97 + t * 0.62
            q = Vector((sx * (0.0885 * math.sin(a) + 0.004 + 0.008 * t), c.y - 0.114 * math.cos(a), 1.7165 + 0.006 * t))
            return q, Vector((sx * math.sin(a), -math.cos(a), 0))

        out.append(sweep(f"goggle_strap_{sx}", strap, 0.026, 0.0028, "webbing", "strap", detail=webbing(), low=4, seed=29, rigid=HEAD))
    return out


def face_out(obj, centre: Vector):
    """Turns an open surface's faces away from `centre`."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.normal_update()
    if sum((f.calc_center_median() - centre).dot(f.normal) for f in bm.faces) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    bm.to_mesh(obj.data)
    bm.free()


def face_mask(human, triangles: int = 900) -> list:
    """A knit balaclava over the whole head and neck, made from the head it
    hides: the features soften under it, creases run from the nose and the
    corners of the mouth, and a seam runs over the bridge of the nose."""
    co = hl.coords(human)
    # It ends inside the scarf, above where the neck widens into shoulders
    # that move with the arms.
    keep = (co[:, 2] > 1.56) & (np.abs(co[:, 0]) < 0.105) & (co[:, 2] < 1.80)
    base = hl.copy_faces(human, keep, "mask_base")
    # Loose shells inside the head (the mouth, the eye sockets) go.
    largest_piece(base)
    hl.taubin_smooth(base, 60)
    p, n = hl.coords(base), hl.vertex_normals(base)
    hl.set_coords(base, p + n * 0.0045)
    high = hl.duplicate(base, "face_mask_high")
    hl.subdivide(high, 2)
    p, n = hl.coords(high), hl.vertex_normals(high)
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    rows = vest.base_rows(len(p), 0.5, 0.92)
    rows[:, RIB] = 0.55
    front = smoothstep(-0.07, -0.12, y)
    crease = ridged(p, (0.03, 0.05, 0.017), 31) - 0.5
    pull = np.sin((z - 0.35 * np.abs(x)) * 2 * math.pi / 0.0125 + 4 * noise(p, 45.0, 33)) * front * smoothstep(1.70, 1.67, z)
    neck = smoothstep(1.62, 1.57, z)
    off = 0.0022 * crease * (0.5 + 0.5 * neck + 0.4 * front) + 0.0008 * pull
    seam = smoothstep(0.0022, 0.0, np.abs(x)) * front
    off += 0.0006 * seam
    rows[:, ALBEDO] += 0.08 * crease - 0.05 * smoothstep(0.0007, 0.0, np.abs(x)) * front
    # Damp and darker over the mouth.
    breath = np.exp(-((x / 0.028) ** 2 + ((z - 1.645) / 0.02) ** 2)) * front
    rows[:, ALBEDO] -= 0.06 * breath
    hl.set_coords(high, p + n * off[:, None])
    vest.paint(high, rows)
    hl.shade_smooth(high)
    low = base
    low.name = "face_mask"
    decimate_to(low, triangles)
    hl.shade_smooth(low)
    for o in (low, high):
        o["role"], o["material"], o["group"] = "mask", "knit", 0
        o["prebound"] = True  # it keeps the head's own weights
    vest.pair(low, high, cage=0.005, ray=0.011)
    return [low]


def scarf(body, human) -> list:
    """A cotton scarf wound twice round the neck and bunched under the chin,
    its end tucked into the carrier: it fills the gap between the mask and
    the collar and breaks the neck's outline."""
    inside = gear.Body([human])
    mid = Vector((0.0, -0.012, 0.0))
    angles = np.linspace(0, 2 * math.pi, 49)
    heights = np.linspace(1.42, 1.62, 17)
    # The neck and shoulders by angle and height, smoothed.
    radius = np.zeros((len(heights), len(angles)))
    for i, z in enumerate(heights):
        for k, a in enumerate(angles):
            o = Vector((mid.x, mid.y - 0.02 * (z - 1.50) / 0.1, z))
            d = Vector((math.sin(a), -math.cos(a), 0))
            q = inside.surface(o, d, o + d * 0.12, distance=0.13)
            radius[i, k] = min((q - o).length, 0.115)
    for _ in range(3):
        ring = radius[:, :-1]
        ring = 0.5 * ring + 0.25 * (np.roll(ring, 1, 1) + np.roll(ring, -1, 1))
        radius[:, :-1], radius[:, -1] = ring, ring[:, 0]
        radius[1:-1] = 0.5 * radius[1:-1] + 0.25 * (radius[:-2] + radius[2:])

    def neck(a, z):
        fa = np.mod(a, 2 * math.pi) / (2 * math.pi) * 48
        fz = np.clip((z - heights[0]) / (heights[-1] - heights[0]) * 16, 0, 15.999)
        ia, iz = np.minimum(fa.astype(int), 47), fz.astype(int)
        ta, tz = fa - ia, fz - iz
        return ((radius[iz, ia] * (1 - ta) + radius[iz, ia + 1] * ta) * (1 - tz)
                + (radius[iz + 1, ia] * (1 - ta) + radius[iz + 1, ia + 1] * ta) * tz)

    def wind(U, V):
        a = U * 2 * math.pi
        front = np.clip(np.cos(a), 0, 1) ** 1.5
        # Not level: the wraps ride up at one side and sag at the front.
        lean = 0.007 * np.sin(a + 0.6) + 0.004 * np.sin(2 * a + 1.0)
        z0 = 1.462 - 0.028 * front + lean * 0.4
        z1 = 1.606 - 0.020 * front + lean
        z = z0 + (z1 - z0) * V
        r = neck(a, z)
        # Three fat rolls, over each other from the top down.
        roll = np.abs(np.sin(math.pi * (V * 2.6 + 0.10 * np.sin(a * 2 + 0.5) + 0.13 * np.sin(a + 2.0)))) ** 0.7
        fat = 0.026 + 0.012 * front + 0.004 * np.sin(3 * a + 0.7)
        body_ = np.sin(np.clip(V * 0.93 + 0.07, 0, 1) * math.pi) ** 0.55
        thick = body_ * (fat + 0.0095 * roll) + 0.001
        q = np.stack([np.sin(a), -np.cos(a), np.zeros_like(a)], axis=-1) * (r + thick)[..., None]
        q[..., 1] += mid.y - 0.02 * (z - 1.50) / 0.1
        q[..., 2] = z + 0.005 * roll
        return q

    def cloth(p, n, u, v, rows):
        a = u * 2 * math.pi
        # Folds run round the neck, slanting, and gather at the front.
        q = np.stack([np.cos(a) * 0.09, np.sin(a) * 0.09, p[:, 2] + 0.012 * np.sin(2 * a)], axis=1)
        big = ridged(q, (0.075, 0.075, 0.013), 151) - 0.55
        fine = ridged(q, (0.03, 0.03, 0.0065), 152) - 0.55
        off = 0.0052 * big + 0.0016 * fine
        rows[:, ROUGH] = 0.95
        rows[:, RIB] = 0.35
        rows[:, ALBEDO] += 0.13 * big + 0.05 * fine
        # A woven check, faint, following the cloth.
        check = strip(a * 0.1 + p[:, 2] * 0.4, 0.016, 0.004, 0.0008) + strip(p[:, 2] * 1.6 - a * 0.02, 0.016, 0.004, 0.0008)
        rows[:, ALBEDO] -= 0.055 * np.clip(check, 0, 1)
        return off * smoothstep(0.0, 0.08, v) * smoothstep(1.0, 0.94, v)

    return [patch("scarf", wind, (26, 9), (0.60, 0.24), "scarf", "knit", Vector((0, -0.02, 1.52)), detail=cloth, seed=150, step=0.0018, crease=180,
                  cage=0.006, ray=0.016, bones=["DEF-neck", "DEF-spine.003"])]


def largest_piece(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    seen, pieces = set(), []
    for v in bm.verts:
        if v.index in seen:
            continue
        stack, piece = [v], []
        seen.add(v.index)
        while stack:
            a = stack.pop()
            piece.append(a)
            for e in a.link_edges:
                b = e.other_vert(a)
                if b.index not in seen:
                    seen.add(b.index)
                    stack.append(b)
        pieces.append(piece)
    big = max(pieces, key=len)
    bmesh.ops.delete(bm, geom=[v for q in pieces if q is not big for v in q], context="VERTS")
    bm.to_mesh(obj.data)
    bm.free()


def decimate_to(obj, triangles: int):
    now = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    if now <= triangles:
        return
    mod = obj.modifiers.new("decimate", "DECIMATE")
    mod.ratio = triangles / now
    for o in bpy.context.selected_objects:
        o.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod.name)


# --- Plate carrier ---------------------------------------------------------------------

PLATE_Z = (1.165, 1.462)


def panel(body, name: str, side: int, xs, zs, gap: float, thickness: float, seed: int, taper: float, **props):
    """A plate bag, narrower over the top (`taper` metres each side) as a
    shooter's plate is cut to clear the arms: vest.plate's stiffened cast with
    its top corners drawn in."""
    made = {}

    def keep(fn):
        def wrapped(U, V):
            t = np.clip((V - (zs[1] - 0.095)) / 0.095, 0, 1)
            half = (xs[1] - xs[0]) / 2
            k = 1 - taper / half * t * t * (3 - 2 * t)
            return fn(U * k, V)

        return wrapped

    original = vest.shell

    def tapered(name_, pts_fn, *a, **kw):
        return original(name_, keep(pts_fn), *a, **kw)

    vest.shell = tapered
    try:
        made = vest.plate(body, name, xs, zs, side, gap, thickness, seed, **props)
    finally:
        vest.shell = original
    return made


def magazines(front_y, z0: float) -> list:
    """Three open pouches side by side low on the plate, each with a rifle
    magazine standing in it, held by a shock cord with a pull tab."""
    out = []
    for i, x in enumerate((-0.083, 0.0, 0.083)):
        y = front_y(x, z0 + 0.06) - 0.018
        tilt = (0.0, 0.008, -0.004)[i]
        size = (0.077, 0.036, 0.118)
        c = Vector((x, y, z0 + size[2] / 2 + tilt))
        out.append(soft_box(f"mag_pouch_{i}", c, size, 0.009, "webbing", "cordura", shape=sagged(0.004, 0.002, 60 + i),
                            detail=nylon(60 + i, elastic_top=0.016, pals_front=0), cuts=(2, 1, 3), seed=60 + i, fixed=PLATES))
        # Laser-cut slots read as two dark rows on the pouch's face: drawn by
        # a strap across it instead, with the shock cord's keeper.
        def keeper(t, c=c, size=size):
            return Vector((c.x - size[0] / 2 + size[0] * t, c.y - size[1] / 2 - 0.0035 - 0.0035 * math.sin(math.pi * t), c.z + 0.012)), Vector((0, -1, 0))

        out.append(sweep(f"mag_keeper_{i}", keeper, 0.019, 0.0026, "webbing", "strap", detail=webbing(0.025), low=3, seed=64 + i,
                         fixed=PLATES))
        top = c.z + size[2] / 2 + 0.043 + (0.0, 0.006, -0.005)[i]
        out += vest.flatten(vest.magazine(f"mag_{i}", Vector((x, y - 0.0005, top)), fixed=PLATES))
        for dx in (-0.017, 0.017):
            pts = [Vector((x + dx, y + 0.0165, c.z + 0.05)), Vector((x + dx, y + 0.0145, top - 0.004)),
                   Vector((x + dx * 0.9, y, top + 0.004)), Vector((x + dx * 0.7, y - 0.016, top - 0.006)),
                   Vector((x + dx * 0.3, y - 0.0215, c.z + 0.046))]
            out.append(vest.cord(f"mag_cord_{i}_{dx > 0}", pts, 0.0021, segments=4, fixed=PLATES))
        out.append(soft_box(f"mag_tab_{i}", Vector((x, y - 0.0235, c.z + 0.036)), (0.019, 0.005, 0.03), 0.002, "webbing", "strap",
                            detail=pouch_detail(67), cuts=(1, 1, 1), seed=67, fixed=PLATES))
    return out


def hanger(front_y, z0: float) -> list:
    """A pouch hung under the front plate, for what the soldier wants in one
    hand: it covers the belly between the carrier and the belt."""
    y = front_y(0.0, z0 + 0.02)
    c = Vector((0.0, y - 0.020, z0 - 0.050))
    tilt = Matrix.Rotation(math.radians(-7), 3, "X")
    out = [soft_box("hanger_pouch", c, (0.186, 0.052, 0.102), 0.017, "webbing", "cordura", frame=tilt, shape=sagged(0.006, 0.004, 74),
                    detail=nylon(74, amount=0.0017, zip_top=True), cuts=(4, 1, 2), seed=74, fixed=PLATES)]
    for sx in (-1, 1):
        def strap(t, sx=sx):
            top = Vector((sx * 0.058, y - 0.003, z0 + 0.022))
            end = c + tilt @ Vector((sx * 0.058, -0.034, 0.004))
            return top.lerp(end, t) + Vector((0, -0.005 * math.sin(math.pi * t), 0)), Vector((0, -1, 0.12))

        out.append(sweep(f"hanger_strap_{sx}", strap, 0.024, 0.0028, "webbing", "strap", detail=webbing(0.02), low=3, seed=76, fixed=PLATES))
    return out


def chest_kit(body, front_y, z0: float) -> list:
    """What sits above the magazines: a flat admin pouch with a hook-and-loop
    field and the team's patch, a light stick, and a pen."""
    out = []
    z = z0 + 0.232
    y = front_y(0.0, z)
    out.append(soft_box("admin_pouch", Vector((0.0, y - 0.0135, z)), (0.178, 0.027, 0.086), 0.009, "webbing", "cordura",
                        shape=sagged(0.005, 0.0, 70), detail=nylon(70, velcro=(-0.072, 0.072, -0.012, 0.034), zip_top=True),
                        cuts=(4, 1, 2), seed=70, fixed=PLATES))
    out.append(soft_box("team_patch", Vector((0.044, y - 0.0335, z + 0.011)), (0.05, 0.0035, 0.03), 0.0016, "accent", "band",
                        detail=pouch_detail(71), cuts=(1, 1, 1), seed=71, fixed=PLATES))
    out.append(soft_box("name_tape", Vector((-0.034, y - 0.0335, z + 0.014)), (0.066, 0.003, 0.021), 0.0014, "vest", "strap",
                        detail=pouch_detail(72), cuts=(1, 1, 1), seed=72, fixed=PLATES))
    out.append(gear.cylinder("light_stick", Vector((-0.074, y - 0.032, z - 0.036)), Vector((-0.074, y - 0.032, z + 0.052)), 0.0062,
                             "metal", "polymer", segments=6, fixed=PLATES))
    return out


def radio(body, z0: float) -> list:
    """A radio in an open pouch at the left front of the carrier, its aerial
    folded up behind the shoulder, and the cable from it up to a push-to-talk
    on the strap and on to the headset."""
    out = []
    ang = math.radians(38)
    d = Vector((math.sin(ang) * 1.0, -math.cos(ang), 0.0)).normalized()
    hit = body.surface(Vector((0.02, -0.02, z0 + 0.09)) + d * 0.6, -d, Vector((0.14, -0.1, z0 + 0.09)))
    fr = Matrix((Vector((-d.y, d.x, 0)) * 1.0, -d, UP)).transposed()
    if fr.determinant() < 0:
        fr = Matrix((Vector((d.y, -d.x, 0)), -d, UP)).transposed()
    c = hit + d * 0.045 + Vector((0, 0, 0.012))
    out.append(soft_box("radio_pouch", c, (0.068, 0.046, 0.138), 0.009, "webbing", "cordura", frame=fr, shape=sagged(0.003, 0.002, 80),
                        detail=nylon(80, elastic_top=0.018), cuts=(2, 1, 3), seed=80, fixed=PLATES))
    top = c + Vector((0, 0, 0.069))
    out.append(soft_box("radio_body", top + Vector((0, 0, 0.016)), (0.058, 0.036, 0.046), 0.004, "metal", "metal", frame=fr,
                        detail=pouch_detail(81, hard=True), cuts=(1, 1, 1), seed=81, fixed=PLATES))
    out.append(gear.cylinder("radio_knob", top + fr @ Vector((-0.016, 0, 0.038)), top + fr @ Vector((-0.016, 0, 0.053)), 0.0082,
                             "metal", "polymer", segments=8, fixed=PLATES))
    b = top + fr @ Vector((0.014, 0, 0.038))
    aerial = [b, b + Vector((0.004, 0.010, 0.05)), b + Vector((0.004, 0.036, 0.098)), b + Vector((-0.010, 0.075, 0.128))]
    out.append(vest.cord("radio_aerial", aerial, 0.0034, role="metal", material="polymer", segments=5, fixed=PLATES))
    return out


def cable(name: str, pts: list, radius: float = 0.0026, **props) -> object:
    return vest.cord(name, pts, radius, role="metal", material="polymer", segments=4, **props)


def side_pouches(body, z0: float) -> list:
    """A tall general pouch on the right of the cummerbund and a grenade
    pouch behind it; a tourniquet in its holder on the left."""
    out = []
    for name, deg, size, seed, flap in (("general_pouch", -47, (0.085, 0.05, 0.128), 85, 0.045),
                                        ("smoke_pouch", -96, (0.066, 0.055, 0.118), 88, 0.04),
                                        ("utility_side", 88, (0.092, 0.045, 0.118), 91, 0.042)):
        a = math.radians(deg)
        d = Vector((math.sin(a), -math.cos(a), 0.0))
        o = Vector((0.0, -0.02, z0 + 0.075))
        hit = body.surface(o + d * 0.6, -d, o + d * 0.17)
        fr = Matrix((Vector((d.y, -d.x, 0)), -d, UP)).transposed()
        if fr.determinant() < 0:
            fr = Matrix((Vector((-d.y, d.x, 0)), -d, UP)).transposed()
        c = hit + d * (0.022 + size[1] / 2)
        out += flapped(name, c, size, seed, fr, flap, fixed=PLATES)
    return out


def flapped(name: str, c: Vector, size, seed: int, fr: Matrix, flap: float, role: str = "webbing", **props) -> list:
    """A closed pouch: a full body, a flap folded over its top and down its
    front, and a buckled strap over the flap."""
    w, d, h = size
    out = [soft_box(name, c, size, 0.011, role, "cordura", frame=fr, shape=sagged(0.005, 0.003, seed), detail=nylon(seed), cuts=(2, 1, 2),
                    seed=seed, **props)]

    def lid(t):
        # From behind the top edge, over, and down the front.
        s = t * (d * 0.8 + flap)
        if s < d * 0.8:
            k = s / (d * 0.8)
            q = Vector((0, d / 2 - 0.006 - (d - 0.010) * k, h / 2 + 0.0005 + 0.004 * math.sin(math.pi * k)))
            n = Vector((0, -0.25 + 0.0 * k - 0.6 * max(0.0, k - 0.6), 1))
        else:
            k = (s - d * 0.8) / flap
            q = Vector((0, -d / 2 - 0.004 - 0.005 * math.sin(math.pi * min(1.0, k * 0.8 + 0.1)), h / 2 - 0.004 - flap * k))
            n = Vector((0, -1, 0.5 * max(0.0, 0.3 - k)))
        return c + fr @ q, (fr @ n).normalized()

    def cloth(p, u, v, edge, outer, rows):
        tape = smoothstep(0.0062, 0.0052, edge)
        crease = ridged(p, (0.04, 0.04, 0.03), seed + 5) - 0.5
        rows[:, ALBEDO] += 0.05 * crease - 0.03 * tape
        return 0.0008 * tape + 0.0016 * crease * (1 - tape)

    out.append(sweep(f"{name}_flap", lid, w + 0.007, 0.004, role, "cordura", detail=cloth, low=5, seed=seed + 1, **props))

    def pull(t):
        q = Vector((0, -d / 2 - 0.0125 - 0.002 * math.sin(math.pi * t), h / 2 - 0.012 - (flap + 0.016) * t))
        return c + fr @ q, (fr @ Vector((0, -1, 0))).normalized()

    out.append(sweep(f"{name}_strap", pull, 0.02, 0.0024, role, "strap", detail=webbing(0.03), low=2, seed=seed + 2, **props))
    out.append(soft_box(f"{name}_buckle", c + fr @ Vector((0, -d / 2 - 0.0165, h / 2 - flap + 0.004)), (0.027, 0.0065, 0.019), 0.0025, "metal",
                        "polymer", frame=fr, detail=pouch_detail(seed + 3, hard=True), cuts=(1, 1, 1), seed=seed + 3, **props))
    return out


def pack(body, back_y, z0: float) -> list:
    """A slim assault pack on the back plate: a main bag with a zip over its
    top, a front pocket, webbing and compression straps with their buckles, a
    grab handle, and a drinking hose over the left shoulder."""
    out = []
    y = back_y
    turn = Matrix.Rotation(math.pi, 3, "Z")
    c = Vector((0.0, y + 0.041, z0 + 0.158))
    size = (0.232, 0.082, 0.312)

    def main_shape(p, n, h):
        top = np.clip((p[:, 2] / h[2] - 0.45) / 0.55, 0, 1)
        back = np.clip(-n[:, 1], 0, 1)
        lumps = noise(p, 34.0, 95) - 0.5
        return bulge(0.010)(p, n, h) - 0.022 * back * top ** 2 + 0.007 * lumps * np.clip(-n[:, 1] + 0.4, 0, 1)

    out.append(soft_box("pack", c, size, 0.028, "vest", "cordura", frame=turn, shape=main_shape,
                        detail=nylon(95, amount=0.0021, pals_front=6), cuts=(4, 2, 5), seed=95, fixed=PLATES))

    def pocket_shape(p, n, h):
        lumps = noise(p, 48.0, 96) - 0.5
        return bulge(0.008)(p, n, h) + 0.006 * lumps * np.clip(-n[:, 1] + 0.3, 0, 1)

    out.append(soft_box("pack_pocket", c + Vector((0, size[1] / 2 + 0.013, -0.062)), (0.188, 0.038, 0.142), 0.017, "vest", "cordura",
                        frame=turn, shape=pocket_shape, detail=nylon(96, amount=0.0018, zip_top=True), cuts=(3, 1, 3), seed=96, fixed=PLATES))
    out.append(soft_box("pack_patch", c + Vector((0.0, size[1] / 2 + 0.0085, 0.052)), (0.074, 0.0045, 0.036), 0.0018, "accent", "band",
                        frame=turn @ Matrix.Rotation(math.radians(-5), 3, "X"), detail=pouch_detail(97), cuts=(1, 1, 1), seed=97, fixed=PLATES))
    for sx in (-1, 1):
        for k, dz in enumerate((-0.085, 0.045)):
            def comp(t, sx=sx, dz=dz):
                a = t * 1.0
                depth = size[1] + 0.004
                if a < 0.5:
                    q = Vector((sx * (size[0] / 2 + 0.004), y + 0.006 + depth * a / 0.5, 0))
                    n = Vector((sx, 0.35 * max(0, a - 0.35) / 0.15, 0))
                else:
                    kk = (a - 0.5) / 0.5
                    q = Vector((sx * (size[0] / 2 - 0.002 - 0.05 * kk), y + depth + 0.009 + 0.004 * math.sin(kk * math.pi), 0))
                    n = Vector((sx * 0.5 * (1 - kk) ** 2, 1, 0))
                return q + Vector((0, 0, c.z + dz)), n

            out.append(sweep(f"pack_strap_{sx}_{k}", comp, 0.019, 0.0026, "webbing", "strap", detail=webbing(), low=6, seed=98 + k, fixed=PLATES))
            q, n = comp(0.72)
            out.append(soft_box(f"pack_buckle_{sx}_{k}", q + n.normalized() * 0.006, (0.03, 0.008, 0.024), 0.003, "metal", "polymer", frame=turn,
                                detail=pouch_detail(99, hard=True), cuts=(1, 1, 1), seed=99, fixed=PLATES))

    def handle(t):
        a = math.pi * t
        return Vector((-0.045 * math.cos(a), y + 0.028, z0 + 0.306 + 0.026 * math.sin(a))), Vector((-math.cos(a) * 0.8, 0, math.sin(a) + 0.2))

    out.append(sweep("pack_handle", handle, 0.022, 0.006, "webbing", "strap", detail=webbing(), low=6, seed=101, fixed=PLATES))
    return out


def shoulder_strap(body, sx: int, seed: int):
    """A padded strap over the shoulder from the front plate's top corner to
    the back's, lying on the shirt over the collar bone."""
    x = 0.098
    knots = [Vector((sx * 0.092, -0.176, 1.440))]
    for a in np.linspace(-48, 48, 9):
        # Onto the shoulder from outside, round a point inside it.
        o = Vector((sx * (x + 0.012 * math.cos(math.radians(a))), -0.03 + 0.012 * a / 48, 1.40))
        d = Vector((0.0, math.sin(math.radians(a)), math.cos(math.radians(a))))
        knots.append(body.surface(o + d * 0.4, -d, o + d * 0.11) + d * 0.004)
    knots.append(Vector((sx * 0.096, 0.112, 1.452)))
    pts = np.array([tuple(k) for k in knots])
    seg = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
    ts = seg / seg[-1]

    def path(t):
        q = Vector([float(np.interp(t, ts, pts[:, i])) for i in range(3)])
        a = Vector([float(np.interp(max(0.0, t - 0.03), ts, pts[:, i])) for i in range(3)])
        b = Vector([float(np.interp(min(1.0, t + 0.03), ts, pts[:, i])) for i in range(3)])
        along = (b - a).normalized()
        out = Vector((sx * 0.35, 0, 0)).cross(along) * 0 + Vector((sx * 0.25, 0.0, 1.0))
        if t < 0.25:
            out = out.lerp(Vector((0, -1, 0.3)), 1 - t / 0.25)
        elif t > 0.75:
            out = out.lerp(Vector((0, 1, 0.3)), (t - 0.75) / 0.25)
        return q, (out - along * out.dot(along)).normalized()

    def pad(p, u, v, edge, outer, rows):
        length = seg[-1]
        tape = smoothstep(0.0068, 0.0056, edge)
        rows[:, ALBEDO] -= 0.03 * tape
        # Webbing sewn down the middle of the pad in loops, as on the plates.
        web = smoothstep(0.0132, 0.0124, np.abs(v)) * outer
        tack = strip(u, 0.038, 0.004, 0.0006) * web
        crease = ridged(p, (0.03, 0.03, 0.03), seed) - 0.5
        rows[:, ALBEDO] += 0.05 * tack + 0.04 * crease
        rows[:, RIB] = web
        ends = np.minimum(u, length - u)
        return (0.0008 * tape + 0.0016 * web - 0.0010 * tack + 0.0012 * crease) * smoothstep(0.0, 0.006, ends)

    return sweep(f"shoulder_strap_{sx}", smoothed(path, 20, passes=3), 0.056, 0.011, "vest", "molle", detail=pad, low=9, seed=seed,
                 fixed=["DEF-spine.003=0.5", f"DEF-shoulder.{'L' if sx > 0 else 'R'}=0.5"])


def cummerbund(body, name: str, z: float, sx: int, seed: int):
    """One side of the elastic cummerbund, from inside the front plate bag's
    edge round the ribs to inside the back's, with a bungee-laced ladder of
    webbing over it."""
    height, columns = 0.118, 17
    grid = np.zeros((7, columns, 3))
    for r in range(7):
        h = z - height / 2 + height * r / 6
        knots = [Vector((sx * 0.112, -0.166, h)), Vector((sx * 0.134, -0.146, h))]
        for deg in (68, 82, 96, 110, 122):
            a = math.radians(deg)
            d = Vector((sx * math.sin(a), -math.cos(a), 0))
            o = Vector((0, -0.025, h))
            knots.append(body.surface(o + d * 0.4, -d, o + d * 0.15) + d * 0.008)
        knots += [Vector((sx * 0.138, 0.082, h)), Vector((sx * 0.118, 0.102, h))]
        pts = np.array([tuple(k) for k in knots])
        seg = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
        ts = np.linspace(0, seg[-1], columns)
        grid[r] = np.column_stack([np.interp(ts, seg, pts[:, i]) for i in range(3)])
    for _ in range(3):
        grid[:, 1:-1] = 0.5 * grid[:, 1:-1] + 0.25 * (grid[:, :-2] + grid[:, 2:])
        grid[1:-1] = 0.5 * grid[1:-1] + 0.25 * (grid[:-2] + grid[2:])
    length = float(np.linalg.norm(np.diff(grid[3], axis=0), axis=1).sum())

    def at(U, V):
        # v goes up the outside; its first and last tenth turn in over the edge.
        w = np.clip((V - 0.08) / 0.84, 0, 1)
        fu, fv = np.clip(U, 0, 1) * (columns - 1.001), w * 5.999
        iu, iv = fu.astype(int), fv.astype(int)
        tu, tv = (fu - iu)[..., None], (fv - iv)[..., None]
        q = (grid[iv, iu] * (1 - tu) * (1 - tv) + grid[iv, iu + 1] * tu * (1 - tv) + grid[iv + 1, iu] * (1 - tu) * tv + grid[iv + 1, iu + 1] * tu * tv)
        over = np.maximum(np.clip((0.08 - V) / 0.08, 0, 1), np.clip((V - 0.92) / 0.08, 0, 1))
        inward = np.array([0.0, -0.025, 0.0]) - q
        inward[..., 2] = 0
        inward /= np.linalg.norm(inward, axis=-1, keepdims=True)
        return q + inward * (0.012 * over)[..., None]

    def detail(p, n, u, v, rows):
        edge = np.minimum(v - 0.08, 0.92 - v) * height
        tape = smoothstep(0.0068, 0.0056, edge)
        off = 0.0008 * tape
        off += vest.pals(u * length, p[:, 2], rows, smoothstep(0.006, 0.010, edge), v0=z - height / 2 + 0.012, count=2)
        crease = ridged(p, (0.05, 0.05, 0.03), seed) - 0.5
        rows[:, ALBEDO] += 0.04 * crease - 0.03 * tape
        worn(rows, p, np.maximum(edge, 0), seed, grime=0.15)
        return off + 0.0014 * crease

    return patch(name, at, (10, 5), (length, height * 1.2), "vest", "molle", Vector((0, -0.025, z)), detail=detail, seed=seed, closed=False,
                 step=0.0018, cage=0.006, ray=0.014, fixed=PLATES)


def carrier(body, human) -> list:
    """The plate carrier and everything on it."""
    z0, z1 = PLATE_Z
    out = []
    front = panel(body, "plate_front", -1, (-0.138, 0.138), (z0, z1), 0.034, 0.034, 41, 0.042, fixed=PLATES)
    back = panel(body, "plate_back", 1, (-0.142, 0.142), (z0, z1 + 0.012), 0.032, 0.032, 42, 0.04, fixed=PLATES)
    out += [front, back]
    on_front = gear.Body([front])

    def front_y(x, z):
        return on_front.surface(Vector((x, -0.6, z)), Vector((0, 1, 0)), Vector((x, -0.2, z))).y

    cz = z0 + 0.078
    for sx, side in ((1, "l"), (-1, "r")):
        out.append(cummerbund(body, f"cummerbund_{side}", cz, sx, 43 + (sx > 0)))
        out.append(shoulder_strap(body, sx, 47 + (sx > 0)))
    out += magazines(front_y, z0 + 0.006)
    out += hanger(front_y, z0)
    out += chest_kit(body, front_y, z0)
    dressed = gear.Body([human])
    out += radio(dressed, z0)
    out += side_pouches(dressed, z0)
    back_y = max(v.co.y for v in back.data.vertices) - 0.004
    out += pack(body, back_y, z0)
    # The push-to-talk on the left strap, and the cables.
    strap = gear.Body([o for o in out if o.name.startswith("shoulder_strap_1")])
    q = strap.surface(Vector((0.108, -0.6, z1 + 0.004)), Vector((0, 1, 0)), Vector((0.108, -0.13, z1)))
    out.append(soft_box("push_to_talk", q + Vector((0, -0.011, 0)), (0.034, 0.02, 0.046), 0.006, "metal", "polymer",
                        detail=pouch_detail(110, hard=True), cuts=(1, 1, 1), seed=110, fixed=PLATES))
    r = next(o for o in out if o.name == "radio_body")
    top = max((v.co for v in r.data.vertices), key=lambda w: w.z).copy()
    out.append(cable("radio_cable", [top + Vector((-0.02, -0.004, 0.0)), top + Vector((-0.026, -0.024, 0.03)),
                                     Vector((0.12, q.y - 0.034, z1 - 0.075)), q + Vector((0.004, -0.016, -0.022))], fixed=PLATES))
    out.append(cable("headset_cable", [q + Vector((-0.004, -0.014, 0.02)), q + Vector((-0.012, -0.012, 0.055)),
                                       Vector((0.098, -0.07, 1.565)), Vector((0.104, -0.045, 1.615)), Vector((0.104, -0.045, 1.674))],
                     bones=["DEF-spine.003", "DEF-head", "DEF-neck"]))
    # A tourniquet on the right strap.
    strap = gear.Body([o for o in out if o.name.startswith("shoulder_strap_-1")])
    ends = [strap.surface(Vector((-0.112, -0.6, z)), Vector((0, 1, 0)), Vector((-0.112, -0.12, z))) + Vector((0, -0.017, 0))
            for z in (z1 - 0.05, z1 + 0.022)]
    out.append(gear.cylinder("tourniquet", ends[0], ends[1], 0.0145, "webbing", "strap", segments=8, fixed=PLATES))
    return out


# --- Belt, holster, knees ---------------------------------------------------------------


def belt(body, z: float = 0.995) -> list:
    """A padded belt with its buckle, pistol magazines at the left front, a
    first-aid pouch at the back, a rolled dump pouch, and a pistol in a
    moulded holster on the right hip."""
    made = vest.belt(body, z)
    keep = ("battle_belt", "buckle", "buckle_bar", "pistol_mag_pouch", "ifak")
    out = [o for o in made if o.name.startswith(keep)]
    for o in made:
        if o not in out:
            drop(o)
    return out


def trim(parts: list):
    """Deletes the faces of pieces that move as one which lie against each
    other (the backs of pouches, the plate under them): never seen."""
    groups: dict[str, list] = {}
    for o in parts:
        key = o.get("rigid") or ("plates" if list(o.get("fixed", [])) == PLATES else None)
        if key:
            groups.setdefault(key, []).append(o)
    for group in groups.values():
        whole = [(o, hl.duplicate(o, "cover")) for o in group if len(o.data.polygons) > 8]
        for o, own in whole:
            gear.remove_hidden(o, [c for _, c in whole if c is not own], 0.012)
        for _, c in whole:
            bpy.data.objects.remove(c)


def drop(obj, dense_only: bool = False):
    """Removes a game mesh and its dense partner (or only that)."""
    for pair in [q for q in vest.PAIRS if q[0] is obj]:
        vest.PAIRS.remove(pair)
        bpy.data.objects.remove(pair[1])
    if dense_only:
        return
    bpy.data.objects.remove(obj)


def holster(body, hip: Vector, knee: Vector) -> list:
    """A moulded holster on the outside of the right thigh, hung from the belt
    on a strap and held by one leg strap, with the pistol's grip and slide
    standing out of it."""
    out = []
    rigid = "DEF-thigh.R"
    down = (knee - hip).normalized()
    side = Vector((-1, 0, 0))
    c0 = hip + down * 0.075
    hit = body.surface(c0 + side * 0.3, -side, c0 + side * 0.1)
    fr = Matrix((Vector((0, 1, 0)), -side, UP)).transposed()  # -Y of the box faces out; +X is back
    if fr.determinant() < 0:
        fr = Matrix((Vector((0, -1, 0)), -side, UP)).transposed()
    fr = fr @ Matrix.Rotation(math.radians(5), 3, "Y")
    c = hit + side * 0.03

    def hard(p, n, h, rows):
        rows[:, HARD] = 1.0
        rows[:, ALBEDO] = 0.42
        rows[:, ROUGH] = 0.5
        face, edge, along = vest.box_edges(p, h)
        front = (face == 1) & (p[:, 1] < 0)
        # The slide's and guard's form pressed into the shell.
        form = smoothstep(0.0015, -0.0015, np.abs(p[:, 0] + 0.012) - 0.0135) * front
        screws = sum(smoothstep(0.0042, 0.0034, np.hypot(p[:, 0] - 0.024, p[:, 2] - z)) for z in (-0.045, 0.0, 0.045)) * front
        rows[:, ALBEDO] -= 0.2 * screws
        worn(rows, p, edge, 121, grime=0.08)
        return 0.0026 * form - 0.0012 * screws

    def tapered(p, n, h):
        low = np.clip(-p[:, 2] / h[2], 0, 1)
        return -0.009 * low * np.abs(n[:, 0])

    out.append(soft_box("holster", c, (0.074, 0.04, 0.155), 0.012, "webbing", "plastic", frame=fr, shape=tapered, detail=hard, cuts=(2, 1, 3),
                        seed=121, rigid=rigid))
    out.append(soft_box("holster_hood", c + fr @ Vector((-0.012, -0.001, 0.083)), (0.036, 0.042, 0.022), 0.007, "webbing", "plastic", frame=fr,
                        detail=hard, cuts=(1, 1, 1), seed=122, rigid=rigid))
    out.append(soft_box("pistol_slide", c + fr @ Vector((-0.012, -0.001, 0.099)), (0.024, 0.026, 0.026), 0.003, "metal", "metal", frame=fr,
                        detail=pouch_detail(123, hard=True), cuts=(1, 1, 1), seed=123, rigid=rigid))
    grip = fr @ Matrix.Rotation(math.radians(-64), 3, "Y")

    def stipple(p, n, h, rows):
        rows[:, HARD] = 1.0
        rows[:, ALBEDO] = 0.05
        rows[:, ROUGH] = 0.7
        return 0.0006 * (np.sin(p[:, 0] * 2100) * np.sin(p[:, 2] * 2100)) * (np.abs(p[:, 2]) < h[2] - 0.01)

    out.append(soft_box("pistol_grip", c + fr @ Vector((0.031, -0.001, 0.099)), (0.034, 0.03, 0.075), 0.008, "metal", "polymer", frame=grip,
                        detail=stipple, cuts=(1, 1, 2), seed=124, rigid=rigid))
    u = down.cross(side).normalized()

    def leg_strap(t):
        a = 2 * math.pi * t
        o = hip + down * 0.115
        d = side * math.cos(a) + u * math.sin(a)
        # Over the highest fold under the strap's width; the smoothing below
        # draws the loop in a little.
        far = 0.0
        for c in (o + down * h for h in (-0.014, -0.005, 0.005, 0.014)):
            if math.cos(a) > -0.35:
                q = body.surface(c + d * 0.17, -d, c + d * 0.09, distance=0.17)
            else:  # from inside, clear of the other leg
                q = body.surface(c, d, c + d * 0.09, distance=0.13)
            far = max(far, (q - c).dot(d))
        return o + d * (far + 0.006), d

    out.append(sweep("leg_strap", smoothed(leg_strap, 28, closed=True), 0.031, 0.0032, "webbing", "strap", detail=webbing(), low=18, seed=126,
                     closed=True, rigid=rigid))

    def hanger(t):
        top = Vector((hit.x - 0.012, hit.y, 1.0))
        q = top.lerp(c + Vector((0.014, 0, 0.05)), t)
        return q + side * 0.006 * math.sin(math.pi * t), side

    out.append(sweep("holster_hanger", hanger, 0.045, 0.004, "webbing", "strap", detail=webbing(0.03), low=3, seed=127, bones=[HIPS, rigid]))
    return out


def smoothed(path, n: int, closed: bool = False, passes: int = 3):
    """`path` sampled at `n` places, smoothed, and interpolated."""
    ts = np.linspace(0, 1, n + 1)
    pts = np.array([tuple(path(float(t))[0]) for t in ts])
    nrm = np.array([tuple(path(float(t))[1]) for t in ts])
    for _ in range(passes):
        for a in (pts, nrm):
            if closed:
                b = a[:-1]
                b[:] = 0.5 * b + 0.25 * (np.roll(b, 1, 0) + np.roll(b, -1, 0))
                a[-1] = a[0]
            else:
                a[1:-1] = 0.5 * a[1:-1] + 0.25 * (a[:-2] + a[2:])

    def fn(t):
        t = min(max(t, 0.0), 1.0)
        return (Vector([float(np.interp(t, ts, pts[:, i])) for i in range(3)]),
                Vector([float(np.interp(t, ts, nrm[:, i])) for i in range(3)]).normalized())

    return fn


def knee_pads(body, knees: dict) -> list:
    """Knee pads worn over the trousers: a segmented hard cap on a padded
    cloth wing, with one strap behind the calf."""
    out = []
    for s, (knee, ankle) in knees.items():
        down = (ankle - knee).normalized()
        front = Vector((0, -1, 0))
        side = Vector((1, 0, 0))
        centre = knee + down * 0.012

        def cast(h: float, ang: float, lift: float, centre=centre, down=down):
            o = centre - down * h
            d = (front * math.cos(ang) + side * math.sin(ang)).normalized()
            return body.surface(o, d, o + d * 0.065, distance=0.12) + d * lift

        def grid(half_arc: float, lo: float, hi: float, lift: float, dome: float):
            us, vs = np.linspace(-half_arc, half_arc, 13), np.linspace(lo, hi, 11)
            g = np.array([[tuple(cast(float(v), float(u), lift)) for u in us] for v in vs])
            for _ in range(4):
                g[1:-1] = 0.5 * g[1:-1] + 0.25 * (g[:-2] + g[2:])
                g[:, 1:-1] = 0.5 * g[:, 1:-1] + 0.25 * (g[:, :-2] + g[:, 2:])

            def fn(U, V):
                # Narrower over the top, where the thigh folds away from it.
                a = U / 0.07 * (1.0 - 0.42 * smoothstep(lo + 0.45 * (hi - lo), hi, V))
                fu = np.clip((a + half_arc) / (2 * half_arc) * 12, 0, 11.999)
                fv = np.clip((V - lo) / (hi - lo) * 10, 0, 9.999)
                iu, iv = fu.astype(int), fv.astype(int)
                tu, tv = (fu - iu)[..., None], (fv - iv)[..., None]
                q = (g[iv, iu] * (1 - tu) * (1 - tv) + g[iv, iu + 1] * tu * (1 - tv) + g[iv + 1, iu] * (1 - tu) * tv + g[iv + 1, iu + 1] * tu * tv)
                k = dome * np.clip(1 - (a / half_arc) ** 2, 0, 1) * np.clip(1 - ((V - (lo + hi) / 2) / ((hi - lo) / 2)) ** 2, 0, 1)
                return q + np.array(front)[None, None, :] * k[..., None]

            return fn

        lo, hi, arc = -0.098, 0.046, 1.06
        fn = grid(arc, lo, hi, 0.004, 0.004)

        def wing(p, n, u, v, edge, rows, seed=130):
            tape = smoothstep(0.0065, 0.0055, edge)
            quilt = smoothstep(0.0014, 0.0, np.abs(np.mod(v, 0.022) - 0.011)) * smoothstep(0.008, 0.012, edge)
            rows[:, ALBEDO] -= 0.03 * tape + 0.03 * quilt
            worn(rows, p, edge, seed, grime=0.25)
            return 0.0009 * tape - 0.0013 * quilt

        out.append(vest.shell(f"knee_wing_{s}", fn, (-arc * 0.07, arc * 0.07), (lo, hi), 0.036, (8, 6), 0.007, 0.002, "webbing", "cordura",
                              lambda q, c=centre: q - c, detail=wing, seed=130, offset=1.0, bones=[f"DEF-shin.{s}", f"DEF-thigh.{s}"]))
        lo, hi, arc2 = -0.074, 0.030, 0.74
        fn2 = grid(arc2, lo, hi, 0.0105, 0.009)

        def cap(p, n, u, v, edge, rows, seed=133):
            rows[:, HARD] = 1.0
            rows[:, ALBEDO] = 0.4
            rows[:, ROUGH] = 0.55
            # Three overlapping plates, a ridge down the middle, scuffed.
            groove = sum(smoothstep(0.0018, 0.0, np.abs(v - q - 0.008 * (u / 0.05) ** 2)) for q in (-0.040, 0.002))
            step = sum(smoothstep(q, q + 0.012, v) - smoothstep(q + 0.012, q + 0.03, v) for q in (-0.040, 0.002))
            scuffs = smoothstep(0.55, 0.8, noise(p * np.array([1.0, 1.0, 2.5]), 150.0, seed)) * np.exp(-((v + 0.005) / 0.035) ** 2)
            rows[:, ALBEDO] += 0.16 * scuffs - 0.1 * groove
            rows[:, ROUGH] += 0.2 * scuffs
            worn(rows, p, edge, seed, grime=0.1)
            return 0.0016 * step - 0.0025 * groove + 0.0018 * np.exp(-((u / 0.009) ** 2))

        out.append(vest.shell(f"knee_cap_{s}", fn2, (-arc2 * 0.07, arc2 * 0.07), (lo, hi), 0.028, (7, 6), 0.007, 0.0025, "webbing", "plastic",
                              lambda q, c=centre: q - c, detail=cap, seed=133, offset=1.0, bones=[f"DEF-shin.{s}", f"DEF-thigh.{s}"]))
        for k, h in enumerate((0.05, -0.07)):
            def strap(t, h=h):
                a = 1.0 + (2 * math.pi - 2.0) * t
                return cast(h, a, 0.005), (front * math.cos(a) + side * math.sin(a)).normalized()

            if k == 0:
                continue  # one strap: the upper one would cross the knee's bend
            out.append(sweep(f"knee_strap_{s}", smoothed(strap, 20), 0.024, 0.003, "webbing", "strap", detail=webbing(), low=9, seed=136,
                             rigid=f"DEF-shin.{s}"))
    return out


def arm_bands(body, shoulders: dict) -> list:
    """The team's bands round both upper arms: hook-and-loop, wrapped over the
    sleeve with its end showing."""
    out = []
    for s, (shoulder, elbow) in shoulders.items():
        axis = (elbow - shoulder).normalized()
        centre = shoulder + (elbow - shoulder) * 0.62
        v = axis.cross(UP)

        def wrap(t, centre=centre, v=v, axis=axis):
            a = 2 * math.pi * t
            d = UP * math.cos(a) + v * math.sin(a)
            # Over the highest fold under the band's width.
            r = max((body.surface(c + d * 0.13, -d, c + d * 0.06) - c).dot(d) for c in (centre + axis * h for h in (-0.02, -0.01, 0, 0.01, 0.02)))
            return centre + d * (r + 0.004), d

        def cloth(p, u, v_, edge, outer, rows):
            rows[:, RIB] = 0.6
            crease = ridged(p, (0.02, 0.03, 0.03), 141) - 0.5
            rows[:, ALBEDO] += 0.05 * crease
            line = smoothstep(0.0007, 0.0, np.abs(edge - 0.003)) * strip(u, 0.0036, 0.0022, 0.0004)
            return 0.0012 * crease * outer - 0.0004 * line

        out.append(sweep(f"arm_band_{s}", smoothed(wrap, 24, closed=True, passes=2), 0.043, 0.003, "accent", "band", detail=cloth, low=14, seed=141,
                         closed=True, rigid=f"DEF-upper_arm.{s}"))
    return out
