"""Shipping containers, corrugated in the mesh and each one its own: paint,
faded panels, rust that climbs from the sills and runs from the corner castings,
dents, a stencilled owner and number, and doors shut, ajar or gone.
"""

from __future__ import annotations

import math
import random

from .plan import PARTS, PI, STREET, _wound, oriented
from .plan import text as _text
from .tints import TINTS

HALF_W, HEIGHT = 1.219, 2.591
LENGTH = 6.058
RUST = (0.075, 0.030, 0.016)
PITCH = 0.28


class Local:
    """Local (x across, y up, z along) to world, turned `yaw` (Godot's)."""

    def __init__(self, x, y, z, yaw):
        self.at, self.c, self.s, self.yaw = (x, y, z), math.cos(yaw), math.sin(yaw), yaw

    def __call__(self, p):
        x, y, z = p
        return (self.at[0] + x * self.c + z * self.s, self.at[1] + y, self.at[2] - x * self.s + z * self.c)

    def hull(self, points, look, detail=False):
        PARTS.append({"kind": "hull", "look": look, "points": [self(p) for p in points],
                      **({"detail": True} if detail else {})})

    def box(self, x0, x1, y0, y1, z0, z1, look, detail=False):
        self.hull([(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)], look, detail)

    def solid(self, x0, x1, y0, y1, z0, z1, surface="metal"):
        cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
        wx, _, wz = self((cx, 0, cz))
        oriented(wx, wz, (x1 - x0) / 2, (z1 - z0) / 2, self.yaw, self.at[1] + y0, self.at[1] + y1, surface=surface)


def painted(look, verts, faces, colors, out, smooth=False):
    """Faces with their own vertex colours, each wound to face `out`."""
    faces = [f if _wound(verts, f, out) else tuple(reversed(f)) for f in faces]
    PARTS.append({"kind": "painted", "look": look, "verts": verts, "faces": faces, "colors": colors, "smooth": smooth})


def _sheet(at, rng, colour, u0, u1, y0, y1, place, out, pitch=PITCH, depth=0.036, rust=1.0, dented=True):
    """A corrugated wall panel. `place(u, y, d)` gives the local point `d`
    behind the panel's face; vertices carry the paint, its fading and its rust."""
    base = TINTS[colour]["tint"]
    n = max(2, round((u1 - u0) / pitch))
    step = (u1 - u0) / n
    us = []
    for i in range(n):
        a = u0 + i * step
        us += [(a, 0.0), (a + step * 0.26, 0.0), (a + step * 0.5, depth), (a + step * 0.76, depth)]
    us.append((u1, 0.0))
    dents = [(rng.uniform(u0, u1), rng.uniform(y0 + 0.4, y1 - 0.5), rng.uniform(0.25, 0.6), rng.uniform(0.02, 0.07))
             for _ in range(rng.randint(0, 3) if dented else 0)]
    rows = [y0, y0 + 0.16, y0 + 0.4, y0 + 0.9, (y0 + y1) / 2 + 0.2, y1 - 0.45, y1 - 0.1, y1]
    runs = {}
    fade = [rng.uniform(0.82, 1.08) for _ in range(8)]
    verts, mix = [], []
    for y in rows:
        for k, (u, d) in enumerate(us):
            for du, dy, r, deep in dents:
                q = math.hypot(u - du, y - dy) / r
                if q < 1:
                    d += deep * (1 - q * q) ** 2
            verts.append(at(place(u, y, d)))
            run = runs.setdefault(k // 2, rng.random() ** 3)
            low = max(0.0, 1 - (y - y0) / (0.18 + 0.7 * run))
            high = max(0.0, 1 - (y1 - y) / (0.08 + 0.9 * run)) * 0.7
            w = min(0.92, rust * (0.85 * low + high * run + 0.05 * rng.random()))
            t = (u - u0) / (u1 - u0) * 6.99
            f = (fade[int(t)] * (1 - t % 1) + fade[min(7, int(t) + 1)] * (t % 1)) * (0.94 + 0.08 * (y - y0))
            paint = tuple(c * f for c in base)
            r = tuple(c / 0.5 for c in RUST)
            col = tuple(p * (1 - w) + q * w for p, q in zip(paint, r))
            mix.append((*col, 1.0 + 0.7 * w))
    m = len(us)
    faces = [(j * m + i, j * m + i + 1, (j + 1) * m + i + 1, (j + 1) * m + i) for j in range(len(rows) - 1) for i in range(m - 1)]
    o = at((0, 0, 0))
    n = at(out)
    painted("steel_painted", verts, faces, mix, tuple(b - a for a, b in zip(o, n)))


def container(x, z, yaw=0.0, colour="paint_blue", base=STREET, doors="shut", through=False, mark="", number="",
              seed=0, collide=True, rust=1.0, text_look="paint_white", length=LENGTH):
    """A container (6.06 m, or a 2.99 m one) centred on x, z, its doors toward local +z. `doors`:
    shut, ajar, open, or gone; `through` opens the far end too, so players run
    through it (doors open or gone)."""
    rng = random.Random(seed * 101 + round(x * 13 + z * 7))
    at = Local(x, base, z, yaw)
    w, h, l = HALF_W, HEIGHT, length / 2
    open_ = doors in ("open", "gone")
    # Corner posts, rails and castings.
    for sx in (-1, 1):
        for sz in (-1, 1):
            at.box(sx * w, sx * (w - 0.16), 0.11, h - 0.11, sz * l, sz * (l - 0.1), colour)
            for y in (0.0, h - 0.118):
                at.box(sx * (w + 0.004), sx * (w - 0.162), y, y + 0.118, sz * (l + 0.004), sz * (l - 0.178), colour, True)
        at.box(sx * w, sx * (w - 0.05), 0.0, 0.16, -l + 0.1, l - 0.1, colour)
        at.box(sx * w, sx * (w - 0.06), h - 0.07, h, -l + 0.1, l - 0.1, colour)
        _sheet(at, rng, colour, -l + 0.1, l - 0.1, 0.1, h - 0.03,
               lambda u, y, d, s=sx: (s * (w - 0.012 - d), y, u), (sx, 0, 0), rust=rust, dented=not open_)
        if open_:
            _sheet(at, rng, "paint_grey", -l + 0.1, l - 0.1, 0.1, h - 0.03,
                   lambda u, y, d, s=sx: (s * (w - 0.056 - d), y, u), (-sx, 0, 0), rust=0.5 * rust, dented=False)
    for sz in (-1, 1):
        at.box(-w + 0.16, w - 0.16, 0.0, 0.14, sz * l, sz * (l - 0.09), colour)
        at.box(-w + 0.16, w - 0.16, h - 0.11, h, sz * l, sz * (l - 0.09), colour)
    if not through:
        _sheet(at, rng, colour, -w + 0.16, w - 0.16, 0.1, h - 0.06, lambda u, y, d: (u, y, -l + 0.012 + d), (0, 0, -1), pitch=0.24, rust=rust)
        if open_:
            _sheet(at, rng, "paint_grey", -w + 0.16, w - 0.16, 0.1, h - 0.06, lambda u, y, d: (u, y, -l + 0.06 + d), (0, 0, 1), pitch=0.24, rust=0.4, dented=False)
    # Roof and floor.
    n = 5
    verts, cols = [], []
    tint = TINTS[colour]["tint"]
    for k in range(n + 1):
        for i in range(4):
            verts.append(at((-w + 0.02 + (2 * w - 0.04) * i / 3, h - 0.03 - 0.02 * (i in (1, 2)) * rng.random(), -l + 0.05 + (2 * l - 0.1) * k / n)))
            q = rng.uniform(0.25, 0.75) * rust
            cols.append((*(c * 0.8 * (1 - q) + r / 0.5 * q for c, r in zip(tint, RUST)), 1.3))
    faces = [(k * 4 + i, (k + 1) * 4 + i, (k + 1) * 4 + i + 1, k * 4 + i + 1) for k in range(n) for i in range(3)]
    painted("steel_painted", verts, faces, cols, (0, 1, 0))
    if open_:
        at.box(-w + 0.06, w - 0.06, h - 0.08, h - 0.05, -l + 0.06, l - 0.06, "paint_grey")
        at.box(-w + 0.05, w - 0.05, 0.05, 0.15, -l + 0.02, l - 0.02, "timber_weathered")
    else:
        at.box(-w + 0.06, w - 0.06, 0.02, 0.14, -l + 0.06, l - 0.06, "steel_painted_dark")
    # Doors: two leaves with locking bars, cams and hinges.
    ends = [1] + ([-1] if through else [])
    for end in ends:
        if doors == "gone":
            continue
        for s in (-1, 1):
            swing = {"shut": 0.0, "ajar": 0.35 if s > 0 else 0.0, "open": 1.48 * PI}[doors]
            hx, hz = s * (w - 0.16 if swing < 1 else w + 0.1), end * (l - 0.02)
            leaf = w - 0.17

            def door(u, y, d, s=s, end=end, hx=hx, hz=hz, a=swing):
                # u from the hinge across the leaf; d out of its face. An open leaf folds right back along the side.
                return hx - s * math.cos(a) * u + s * math.sin(a) * d, y, hz + end * (math.sin(a) * u + math.cos(a) * d)

            def slab(u0, u1, y0, y1, d0, d1, look, detail=True):
                at.hull([door(u, y, d) for u in (u0, u1) for y in (y0, y1) for d in (d0, d1)], look, detail)

            slab(0.0, leaf, 0.15, h - 0.12, -0.03, 0.0, colour, False)
            for y0, y1 in ((0.15, 0.27), (h - 0.24, h - 0.12), (0.9, 0.97), (1.62, 1.69)):
                slab(0.0, leaf, y0, y1, 0.0, 0.025, colour)
            for u in (0.03, leaf - 0.07):
                slab(u, u + 0.04, 0.15, h - 0.12, 0.0, 0.025, colour)
            for u in (0.3, 0.72):
                at_pts = [door(u, 0.12, 0.055), door(u, h - 0.1, 0.055)]
                PARTS.append({"kind": "tube", "points": [at(p) for p in at_pts], "r": 0.017, "look": "steel_galv",
                              "sides": 6, "detail": True})
                slab(u - 0.01, u + 0.24, 1.18, 1.215, 0.045, 0.065, "steel_galv")
                for y in (0.5, 1.3, 2.05):
                    slab(u - 0.035, u + 0.035, y, y + 0.05, 0.0, 0.075, "steel_galv")
            for y in (0.35, 0.95, 1.6, 2.2):
                slab(-0.03, 0.09, y, y + 0.09, 0.0, 0.035, "steel_painted_dark")
    # Its owner along both sides and its number by the doors.
    if mark:
        for s in (-1, 1):
            px, py, pz = at((s * (w + 0.006), h * 0.52, 0.0))
            _text(mark, px, py, pz, yaw + s * PI / 2, 0.62 if length > 4 else 0.4, text_look, depth=0.004)
    if number:
        for s in (-1, 1):
            px, py, pz = at((s * (w + 0.006), h - 0.42, s * (0.9 - l)))
            _text(number, px, py, pz, yaw + s * PI / 2, 0.17, text_look, depth=0.004, detail=True)
    if collide:
        if open_:
            for s in (-1, 1):
                at.solid(s * w if s < 0 else w - 0.1, -w + 0.1 if s < 0 else w, 0.0, h, -l, l)
            at.solid(-w, w, h - 0.1, h, -l, l)
            at.solid(-w, w, 0.0, 0.15, -l, l, "wood")
            if not through:
                at.solid(-w, w, 0.0, h, -l, -l + 0.1)
        else:
            at.solid(-w, w, 0.0, h, -l, l)
    return at
