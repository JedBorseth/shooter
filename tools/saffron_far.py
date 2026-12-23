"""What stands just past Saffron's edge, 0 to 100 m out: cheap town blocks, a
minaret, the dry riverbed with its broken bridge, scrub. Beyond that the sky
draws the country (tools/horizon_saffron.py). None of it is meant to be seen
closer than about 15 m.
"""

from __future__ import annotations

import math

import saffron_arch as A
import saffron_kit as K
import saffron_plants as P
from mathutils import Vector, noise
from saffron_kit import PI, TAU, add, box, coarse, lathe, lerp, move, pipe, rng, saf, smoothstep, vary

WALLS = ("far_wall", "far_wall_pale", "far_wall_rose", "far_wall", "pl_terracotta", "pl_chalk")
SHUT = ("tb_turquoise", "tb_blue", "tb_green", "tb_bare", "far_window", "far_window", "far_window")


def _house(b, r, m, w, d, floors, look, storey=3.2, faces=("s", "e", "w", "n"), roof=True):
    """A box of a house with real window holes only in the way they shade:
    dark panes set in a proud plaster frame, a sill, a shutter half open."""
    h = floors * storey
    x, z = w / 2, d / 2
    t = vary(r, 0.10)
    n = 1 if coarse(b) else max(1, round(w / 2.2))
    # Walls as grids, so the damp and dust baked in the vertices has somewhere
    # to sit; no floor.
    for mm, ln in ((move(0, 0, z), w), (move(0, 0, -z, yaw=PI), w), (move(x, 0, 0, yaw=PI / 2), d), (move(-x, 0, 0, yaw=-PI / 2), d)):
        cols = 1 if coarse(b) else max(1, round(ln / 2.2))
        rows = 2 if coarse(b) else floors * 2
        v = [(-ln / 2 + ln * i / cols, -1.2 + (h + 1.2) * j / rows, 0) for i in range(cols + 1) for j in range(rows + 1)]
        f = [(i * (rows + 1) + j, (i + 1) * (rows + 1) + j, (i + 1) * (rows + 1) + j + 1, i * (rows + 1) + j + 1) for i in range(cols) for j in range(rows)]
        tones = []
        for px, py, _z in v:
            damp = 0.45 * smoothstep(1.2, 0.0, py) + 0.35 * max(0.0, noise.noise((px * 0.4 + w, py * 0.5, ln)))
            tones.append(K._tone((0.50, 0.38, 0.27, damp)))
        add(b, look, v, f, True, m=m @ mm, color=("tone", tones))
    p = 0.55 + 0.35 * r.random()
    for x0, x1, z0, z1 in ((-x, x, z - 0.22, z), (-x, x, -z, -z + 0.22), (-x, -x + 0.22, -z, z), (x - 0.22, x, -z, z)):
        box(b, x0, x1, h - 0.001, h + p, z0, z1, look, m=m, tone=t)
    box(b, -x, x, h - 0.05, h, -z, z, "roof_earth", m=m)
    sides = {"s": (move(0, 0, z), w), "n": (move(0, 0, -z, yaw=PI), w), "e": (move(x, 0, 0, yaw=PI / 2), d), "w": (move(-x, 0, 0, yaw=-PI / 2), d)}
    for name in faces:
        mm, ln = sides[name]
        mm = m @ mm
        count = max(1, int(ln / 2.4))
        for fl in range(floors):
            for k in range(count):
                if r.random() < (0.2 if fl else 0.35):
                    continue
                cx = (k + 0.5) / count * ln - ln / 2 + r.uniform(-0.2, 0.2)
                ww, hh, y = r.choice((0.8, 0.95, 1.1)), r.choice((1.2, 1.45)), fl * storey + 1.05
                shut = r.choice(SHUT)
                if fl == 0 and r.random() < 0.4:
                    ww, hh, y, shut = r.choice((1.1, 1.0, 2.4)), 2.3, 0.0, r.choice(("tb_blue", "tb_bare", "st_shutter", "st_shutter_blue", "tb_turquoise"))
                q = ww / 2
                add(b, shut, [(cx - q, y, 0.02), (cx + q, y, 0.02), (cx + q, y + hh, 0.02), (cx - q, y + hh, 0.02)], [(0, 1, 2, 3)], m=mm)
                if coarse(b):
                    continue
                e = 0.10
                fr = "pl_chalk" if look != "pl_chalk" else "far_wall"
                for a0, a1, y0, y1 in ((cx - q - e, cx - q, y, y + hh), (cx + q, cx + q + e, y, y + hh), (cx - q - e, cx + q + e, y + hh, y + hh + 0.14)):
                    box(b, a0, a1, y0, y1, 0, 0.07, fr, m=mm)
                if y > 0:
                    box(b, cx - q - e, cx + q + e, y - 0.08, y, 0, 0.13, "stone_worn", m=mm)
                    if shut == "far_window" and r.random() < 0.5:
                        s = r.choice((-1, 1))
                        box(b, 0 if s > 0 else -q, q if s > 0 else 0, 0, hh, 0, 0.03, r.choice(SHUT[:4]), m=mm @ move(cx + s * q, y, 0.07, yaw=-s * 0.5) @ move(0, 0, 0))
            if fl and r.random() < 0.3 and not coarse(b):
                cx = r.uniform(-0.3, 0.3) * ln
                box(b, cx - 0.9, cx + 0.9, fl * storey - 0.1, fl * storey, 0, 0.75, "stone_worn", m=mm)
                box(b, cx - 0.9, cx + 0.9, fl * storey, fl * storey + 0.9, 0.70, 0.74, "st_iron", m=mm) if r.random() < 0.0 else None
                for k in range(10):
                    q = cx - 0.88 + k * 0.196
                    box(b, q - 0.012, q + 0.012, fl * storey, fl * storey + 0.9, 0.71, 0.735, "st_iron", m=mm, detail=True)
                box(b, cx - 0.9, cx + 0.9, fl * storey + 0.88, fl * storey + 0.93, 0.70, 0.745, "st_iron", m=mm)
        if r.random() < 0.25 and name in "se":
            cx = r.uniform(-0.25, 0.25) * ln
            aw = min(2.4, ln * 0.6)
            K.cloth(b, [[(cx + (i / 2 - 0.5) * aw, 2.75 - 0.75 * j - (0.05 if i == 1 else 0), 0.05 + 1.15 * j) for j in range(2)] for i in range(3)], r.choice(("cl_red", "cl_teal", "cl_sand", "cl_saffron")), m=mm)
    if roof:
        if r.random() < 0.65:
            rw, rd = w * r.uniform(0.3, 0.45), d * r.uniform(0.35, 0.5)
            sx, sz = r.choice((-1, 1)), r.choice((-1, 1))
            cx, cz = sx * (x - rw / 2), sz * (z - rd / 2)
            box(b, cx - rw / 2, cx + rw / 2, h, h + 2.5, cz - rd / 2, cz + rd / 2, look, m=m, tone=t)
            box(b, cx - rw / 2 - 0.1, cx + rw / 2 + 0.1, h + 2.5, h + 2.62, cz - rd / 2 - 0.1, cz + rd / 2 + 0.1, "stone_worn", m=m)
            add(b, "far_window", [(cx - 0.4, h, cz + rd / 2 + 0.01), (cx + 0.4, h, cz + rd / 2 + 0.01), (cx + 0.4, h + 2.0, cz + rd / 2 + 0.01), (cx - 0.4, h + 2.0, cz + rd / 2 + 0.01)], [(0, 1, 2, 3)], m=m)
        if r.random() < 0.6:
            lathe(b, [(0.5, 0.2), (0.52, 1.1), (0.2, 1.35), (0.0001, 1.4)], r.choice(("plastic_white", "plastic_blue", "galv")), 10, m=m @ move(r.uniform(-0.3, 0.3) * w, h, r.uniform(-0.3, 0.3) * d))
        if r.random() < 0.6 and not coarse(b):
            c = m @ move(r.uniform(-0.35, 0.35) * w, h, z - 0.5)
            pipe(b, [(0, 0, 0), (0, 1.3, 0)], 0.025, "galv", 4, m=c)
            lathe(b, [(0.0001, 0), (0.3, 0.05), (0.42, 0.13)], "st_white", 10, m=c @ move(0, 1.3, 0.05, pitch=PI / 2 - 0.7), cap=False)
            lathe(b, [(0.42, 0.125), (0.3, 0.045), (0.0001, -0.005)], "st_grey", 10, m=c @ move(0, 1.3, 0.05, pitch=PI / 2 - 0.7), cap=False)
        if r.random() < 0.3 and not coarse(b):
            c = m @ move(0, h, -z * 0.3)
            for k in range(4):
                gx = -1.2 + k * 0.7
                K.cloth(b, [[(gx + i * 0.55, 1.75 - 0.9 * j, 0.06 * j) for j in range(2)] for i in range(2)], r.choice(("cl_white", "cl_blue", "cl_red", "cl_white")), m=c, sway=[[0, 0.5], [0, 0.5]])
            pipe(b, [(-1.5, 1.76, 0), (1.6, 1.76, 0)], 0.01, "cable_black", 3, m=c)
    return h


@saf(dust=0.35, dirt=0.3, reach=1.2, ao=0.7, drift=0.06)
def far_town(b, w=48.0, d=24.0, rows=2, rise=2.0, floors=(1, 3), palms=2, seed=0):
    """A block of backdrop town: `rows` of flat-roofed houses `w` wide facing
    +z, each row `rise` metres higher than the one before, with roof huts,
    tanks, dishes, washing and `palms`. For 15 m away and more."""
    r = rng("ftown", seed)
    for row in range(rows):
        x = -w / 2
        zc = d / 2 - d * (row + 0.5) / rows
        y = rise * row
        while x < w / 2 - 4.5:
            hw = min(r.uniform(5.5, 9.5), w / 2 - x)
            hd = d / rows * r.uniform(0.66, 0.92)
            fl = r.randint(*floors) + (1 if row and r.random() < 0.3 else 0)
            m = move(x + hw / 2, y, zc + r.uniform(-0.8, 0.8), yaw=r.uniform(-0.05, 0.05))
            _house(b, r, m, hw - 0.05, hd, fl, r.choice(WALLS), faces=("s", "e", "w") if row == 0 else ("s",))
            x += hw + (r.uniform(1.4, 3.0) if r.random() < 0.28 else 0.02)
        if row:
            box(b, -w / 2, w / 2, y - rise - 0.2, y - 0.02, zc + d / rows * 0.46, zc + d / rows * 0.50, "fieldstone")
            add(b, "dust_ground", [(-w / 2, y - 0.02, zc + d / rows * 0.48), (w / 2, y - 0.02, zc + d / rows * 0.48), (w / 2, y - 0.02, zc - d / rows * 0.5), (-w / 2, y - 0.02, zc - d / rows * 0.5)], [(0, 1, 2, 3)])
    for k in range(palms):
        K.sub(b, P.date_palm, move(r.uniform(-0.45, 0.45) * w, 0, d / 2 + r.uniform(0.3, 1.5), yaw=r.random() * 6), h=r.uniform(6, 9), seed=seed * 5 + k, dates=False)


@saf(dust=0.25, dirt=0.2, reach=1.0, ao=0.7, drift=0.05)
def far_minaret(b, h=24.0, look="far_wall", seed=0):
    """A square tower with tile bands, a gallery and a green ribbed cap, for
    the skyline behind the roofs."""
    w = h * 0.155
    x = w / 2
    y1 = h * 0.70
    box(b, -x, x, -1, y1, -x, x, look, 0.04)
    for y, look2 in ((h * 0.20, "stone_pale"), (h * 0.42, "stone_pale")):
        box(b, -x - 0.06, x + 0.06, y, y + 0.22, -x - 0.06, x + 0.06, look2, 0.03)
    box(b, -x - 0.03, x + 0.03, y1 - h * 0.095, y1 - h * 0.02, -x - 0.03, x + 0.03, "zellige", 0.0)
    for k in range(4):
        m = move(yaw=k * PI / 2) @ move(0, 0, x)
        for y0, q, hh in ((h * 0.08, 0.35, 1.8), (h * 0.27, 0.35, 1.6), (h * 0.47, 0.5, 2.6)):
            for c in (-0.45, 0.45) if y0 > h * 0.4 else (0,):
                pts = [(px + c * w * 0.45, y0 + py) for px, py in A.opening("horseshoe_pointed", q * 2, hh, 8)]
                add(b, "far_window", [(px, py, 0.015) for px, py in pts], [tuple(range(len(pts)))], m=m)
                if not coarse(b):
                    A.voussoirs(b, "horseshoe_pointed", q * 2, hh, rng("m", seed, k), ring=0.22, z0=0.0, z1=0.06, count=9, m=m @ move(c * w * 0.45, y0, 0))
    box(b, -x - 0.35, x + 0.35, y1, y1 + 0.25, -x - 0.35, x + 0.35, "stone_pale", 0.05)
    for k in range(4):
        m = move(yaw=k * PI / 2)
        n = 5
        for i in range(n):
            c = (i - (n - 1) / 2) * (w + 0.5) / n
            box(b, c - 0.22, c + 0.22, y1 + 0.25, y1 + 1.05, x + 0.12, x + 0.32, look, 0.03, m=m)
    q = w * 0.27
    box(b, -q, q, y1, h * 0.86, -q, q, look, 0.03)
    box(b, -q - 0.05, q + 0.05, h * 0.86 - 0.7, h * 0.86 - 0.1, -q - 0.05, q + 0.05, "glaze_green", 0)
    box(b, -q - 0.12, q + 0.12, h * 0.86, h * 0.86 + 0.15, -q - 0.12, q + 0.12, "stone_pale", 0.03)
    s = h * 0.86 + 0.15
    lathe(b, [(q * 0.95, s), (q * 1.05, s + q * 0.6), (q * 0.9, s + q * 1.4), (q * 0.45, s + q * 2.1), (0.08, s + q * 2.5)], "glaze_green", 14)
    for y, a in ((s + q * 2.7, 0.22), (s + q * 3.3, 0.16), (s + q * 3.8, 0.10)):
        K.ball(b, (0, y, 0), a, "brass_old", rings=5, sides=8)
    pipe(b, [(0, s + q * 2.4, 0), (0, s + q * 4.3, 0)], 0.035, "brass_old", 5)


def _bed(x, z, w, depth, seed):
    """The riverbed's height `z` metres from the near bank's lip, `w` wide."""
    lip = 1.6 * noise.noise((x * 0.05, 1.0, seed)) + 0.7 * noise.noise((x * 0.21, 2.0, seed))
    a = smoothstep(0.0, 6.5, z - 1.0 + lip)
    c = smoothstep(w, w - 9.0, z + lip * 2)
    k = min(a, c)
    braid = 0.55 * noise.noise((x * 0.035, z * 0.13, seed + 3)) + 0.22 * noise.noise((x * 0.16, z * 0.35, seed + 5))
    channel = -0.7 * math.exp(-((z - w * 0.52 - 5 * math.sin(x * 0.05 + seed)) / 4.0) ** 2)
    return -depth * k + (braid + channel) * k + 0.10 * noise.noise((x * 0.6, z * 0.6, 7)) * (1 - k)


@saf(dust=0.0, dirt=0.0, reach=2.5, ao=0.6, ground=False, drift=0.05)
def wadi(b, length=120.0, w=62.0, depth=4.6, beyond=26.0, scrub=60, seed=0):
    """The dry riverbed: `length` along x, falling from y = 0 at z = 0 (the
    map's edge) to a stony bed `depth` down, up a far bank at z = `w`, then
    `beyond` metres of plain. Boulders, drift, dead scrub, a damp braid."""
    r = rng("wadi", seed)
    sx = 5.0 if coarse(b) else 2.2
    nx = round(length / sx)
    zs = [0.0]
    while zs[-1] < w + beyond:
        z = zs[-1]
        near = z < 9 or w - 12 < z < w + 1
        zs.append(z + (1.0 if near else 2.0 + z * 0.02) * (2 if coarse(b) else 1))
    v, tones = [], []
    for i in range(nx + 1):
        x = -length / 2 + length * i / nx
        for z in zs:
            y = _bed(x, z, w, depth, seed) if z > 0 else 0.0
            v.append((x, y, z))
            k = smoothstep(-depth * 0.35, -depth * 0.85, y)
            wet = math.exp(-((z - w * 0.52 - 5 * math.sin(x * 0.05 + seed)) / 3.0) ** 2) * k
            tones.append(K._tone((0.42, 0.33, 0.24, 0.55 * wet) if wet > 0.15 else (0.86, 0.72, 0.52, 0.30 + 0.3 * noise.noise((x * 0.1, z * 0.2, 2)))))
    n = len(zs)
    bank, bed = [], []
    for i in range(nx):
        for j in range(n - 1):
            q = (i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j)
            m = (zs[j] + zs[j + 1]) / 2
            (bed if v[q[0]][1] < -depth * 0.55 or (v[q[2]][1] < -depth * 0.55 and 5 < m < w - 5) else bank).append(q)
    for look, faces in (("dust_ground", bank), ("wadi_bed", bed)):
        used = sorted({k for q in faces for k in q})
        at = {k: i for i, k in enumerate(used)}
        add(b, look, [v[k] for k in used], [tuple(at[k] for k in q) for q in faces], True, color=("tone", [tones[k] for k in used]))
    for _ in range(26 if coarse(b) else 90):
        x, z = r.uniform(-0.49, 0.49) * length, r.uniform(3, w - 4)
        s = 0.25 + 1.1 * r.random() ** 3
        boulder(b, move(x, _bed(x, z, w, depth, seed) + s * 0.12, z, yaw=r.random() * 6), s, r)
    for _ in range(scrub if not coarse(b) else scrub // 2):
        x = r.uniform(-0.49, 0.49) * length
        z = r.choice((r.uniform(0.5, 6), r.uniform(6, w - 8), r.uniform(w - 8, w + beyond)))
        s = r.uniform(0.5, 1.5)
        P.tuft(b, ("scrub", "twigs", "grass_dry", "grass_dry_b"), move(x, _bed(x, z, w, depth, seed) - 0.03, z), r, s * 1.3, s, 3)


def boulder(b, m, s, r):
    n, k_ = (5, 3) if coarse(b) or s < 0.4 else (8, 5)
    seed = r.random() * 80
    v, f = [], []
    for i in range(k_ + 1):
        t = PI * i / k_
        for k in range(n):
            a = TAU * k / n
            p = Vector((math.sin(t) * math.cos(a), math.cos(t) * 0.62, math.sin(t) * math.sin(a)))
            p *= 1 + 0.55 * noise.noise(p * 1.4 + Vector((seed, 0, 0)))
            v.append(tuple(p * s * 0.6))
    for i in range(k_):
        for k in range(n):
            c = (k + 1) % n
            f.append((i * n + k, i * n + c, (i + 1) * n + c, (i + 1) * n + k))
    add(b, "stone_worn", v, f, m=m, color=("tone", [K._tone(vary(r, 0.2))] * len(v)))


@saf(dust=0.5, dirt=0.4, reach=1.5, ao=0.75)
def broken_bridge(b, length=62.0, w=5.5, depth=4.6, gap=(24.0, 38.0), seed=0):
    """The old stone bridge over the riverbed, along +z from the map's edge:
    arches on cutwater piers, its middle blown out between `gap`, the deck's
    broken ends sagging, rubble and a fallen span below."""
    r = rng("bridge", seed)
    span = 10.5
    n = max(2, round((length - 2) / span))
    span = (length - 2) / n
    pier = 1.8
    x = w / 2

    def alive(z):
        return not gap[0] < z < gap[1]
    for k in range(n + 1):
        z = 1 + k * span
        whole = alive(z)
        top = -0.9 if whole else -depth + r.uniform(1.2, 2.4)
        box(b, -x, x, -depth - 1, top, z - pier / 2, z + pier / 2, "ashlar", 0.05, r=r, wear=0.4)
        for s in (-1, 1):
            # Cutwaters: wedges against the flood.
            A.stone(b, [(-pier / 2, 0), (pier / 2, 0), (0, 1.3)], depth + 1 - min(depth - 0.6, -top + 0.2), depth + 1 + 0.0, "ashlar_dark", 0.05, m=move(s * x, 0, z, yaw=s * PI / 2) @ move(pitch=PI / 2) @ move(0, 0, 0), r=r) if False else None
            v = [(s * x, y, z + q) for y in (-depth - 1, min(top, -1.4)) for q in (-pier / 2, pier / 2)] + [(s * (x + 1.2), y, z) for y in (-depth - 1, min(top, -1.4))] + [(s * x, min(top, -1.4) + 0.8, z)]
            f = [(0, 4, 5, 2), (4, 1, 3, 5), (2, 5, 6), (5, 3, 6)]
            add(b, "ashlar_dark", v, f + [q[::-1] for q in f] if False else [q if s < 0 else q[::-1] for q in f])
    for k in range(n):
        z0, z1 = 1 + k * span + pier / 2, 1 + (k + 1) * span - pier / 2
        if not (alive(z0 - 1) and alive(z1 + 1)):
            continue
        # The barrel: a spandrel on each face with the arch cut out, and its soffit.
        c, rad = (z0 + z1) / 2, (z1 - z0) / 2
        rise = min(rad, depth - 0.7) * 0.86
        m_ = 7 if coarse(b) else 14
        arc = [(c - rad * math.cos(PI * i / m_), -0.95 - rise + rise * math.sin(PI * i / m_)) for i in range(m_ + 1)]
        for s in (-1, 1):
            v = [(s * x, y, z) for z, y in arc] + [(s * x, -0.05, z) for z, _y in arc]
            f = [(i, i + 1, m_ + 2 + i, m_ + 1 + i) for i in range(m_)]
            add(b, "ashlar", v, [q if s < 0 else q[::-1] for q in f])
            for i in range(m_):
                (za, ya), (zb, yb) = arc[i], arc[i + 1]
                na, nb = Vector((za - c, (ya + 0.95 + rise) * rad / rise)).normalized() * 0.55, Vector((zb - c, (yb + 0.95 + rise) * rad / rise)).normalized() * 0.55
                v = [(s * (x + 0.05), ya, za), (s * (x + 0.05), yb, zb), (s * (x + 0.05), min(-0.08, yb + nb.y), zb + nb.x), (s * (x + 0.05), min(-0.08, ya + na.y), za + na.x)]
                add(b, "stone_pale" if i % 2 else "stone_rose", v, [(0, 1, 2, 3) if s < 0 else (3, 2, 1, 0)])
        v = [(q * x, y, z) for z, y in arc for q in (-1, 1)]
        add(b, "ashlar_dark", v, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(m_)][:], True)
    # Pier tops between spans, the deck, the parapets.
    for a, c in ((0.0, gap[0]), (gap[1], length)):
        end = c if a == 0 else a
        steps = max(2, round((c - a) / 1.6))
        for i in range(steps):
            z0, z1 = a + (c - a) * i / steps, a + (c - a) * (i + 1) / steps
            near_end = abs((z0 + z1) / 2 - end) < 1.7
            if near_end:
                for q in range(5):
                    qx = -x + w * q / 5
                    cut = r.uniform(0.0, 1.5)
                    lo, hi = (z0, z1 - cut) if a == 0 else (z0 + cut, z1)
                    if hi - lo > 0.2:
                        box(b, qx, qx + w / 5, -0.6 - r.uniform(0, 0.4), -0.02, lo, hi, "ashlar_dark", 0.06, r=r, wear=1.0)
                continue
            box(b, -x, x, -0.95 if i == 0 or not coarse(b) else -0.95, -0.02, z0, z1, "ashlar_dark", 0.0)
            add(b, "dust_ground", [(-x + 0.4, 0.0, z0), (-x + 0.4, 0.0, z1), (x - 0.4, 0.0, z1), (x - 0.4, 0.0, z0)], [(0, 1, 2, 3)])
            for s in (-1, 1):
                if r.random() < 0.13:
                    continue
                ph = 0.85 + r.uniform(-0.04, 0.02)
                box(b, s * x - 0.2 - 0.02 * s, s * x + 0.2 - 0.02 * s, -0.05, ph, z0 + 0.01, z1 - 0.01, "ashlar", 0.035, r=r, wear=0.8, tone=vary(r, 0.08))
                box(b, s * x - 0.26 - 0.02 * s, s * x + 0.26 - 0.02 * s, ph, ph + 0.14, z0 + 0.01, z1 - 0.01, "stone_pale", 0.03, r=r, wear=0.8)
    # The fallen span.
    mid = (gap[0] + gap[1]) / 2
    for k in range(16 if coarse(b) else 46):
        z = mid + r.gauss(0, (gap[1] - gap[0]) * 0.28)
        px = r.gauss(0, w * 0.42)
        s = r.uniform(0.3, 1.1) * (1.5 if k < 5 else 1)
        box(b, -s, s, -s * 0.35, s * 0.35, -s * 0.55, s * 0.55, r.choice(("ashlar", "ashlar_dark", "stone_pale")), 0.05, m=move(px, -depth + s * 0.25 + max(0, 0.9 - abs(z - mid) * 0.12 - abs(px) * 0.12) * r.random() * 1.5, z, yaw=r.random() * 6, pitch=r.uniform(-0.5, 0.5), roll=r.uniform(-0.5, 0.5)), r=r, wear=0.8, tone=vary(r, 0.14))
    for s in (-1, 1):
        box(b, -w * 0.42, w * 0.42, -0.45, 0.35, -3.0, 3.0, "ashlar_dark", 0.08, m=move(0.4 * s, -depth + 1.0, mid + s * 3.4, pitch=s * 0.42, roll=0.08 * s), r=r, wear=1.0)
    lathe(b, [(5.2, 0), (3.2, 0.5), (0.0001, 1.0)], "rubble_bed", 12, m=move(0, -depth - 0.15, mid), wobble=0.2, r=r, cap=False)


@saf(dust=0.0, dirt=0.0, ground=False, ao=0.3)
def scrub(b, w=24.0, d=14.0, count=40, palms=3, seed=0):
    """Rough ground dressing past the edge: thorn scrub, dead grass, stones and
    a few palms over `w` x `d`."""
    r = rng("scrub", seed)
    for _ in range(count):
        s = r.uniform(0.4, 1.3)
        P.tuft(b, ("scrub", "twigs", "grass_dry", "scrub", "grass_dry_b"), move(r.uniform(-0.5, 0.5) * w, -0.03, r.uniform(-0.5, 0.5) * d), r, s * 1.3, s, 3)
    for _ in range(count // 3):
        s = 0.2 + 0.6 * r.random() ** 2
        boulder(b, move(r.uniform(-0.5, 0.5) * w, s * 0.1, r.uniform(-0.5, 0.5) * d, yaw=r.random() * 6), s, r)
    for k in range(palms):
        K.sub(b, P.date_palm, move(r.uniform(-0.45, 0.45) * w, 0, r.uniform(-0.45, 0.45) * d, yaw=r.random() * 6), h=r.uniform(4, 9), lean=r.uniform(0.2, 1.0), seed=seed * 7 + k)


del lerp
