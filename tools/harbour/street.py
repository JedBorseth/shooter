"""Harbour Street, the south lane, and the yards beside The Anchor.

The street is not one plane: a stone culvert humps up where the west part joins
the square, the high walk stands two steps over the square in front of the
mission, and the smokehouse has its loading bank. Both spawn ends stay at 0.
The harbour tramway's rails run in the setts on either side of the square, cut
where the shells fell (plan.CRATERS).
"""

from __future__ import annotations

import math
import random

from .containers import Local
from .kit import Block, Face, chimney, pavement, pitched_roof, rubble
from .plan import COLLIDERS, CRATERS, OIL, PARTS, PI, SIGHT, STREET, WALK, blocker, clip, cyl, deco, light, oriented, shaded, stain, text, tube
from .terrain import _dirt

STONE = "sandstone_trim"
GRANITE = "kerb_stone"
IRON = "steel_painted_dark"
TAR = "timber_tarred"
OLD = "timber_weathered"
WHITE = "timber_painted_white"
HIGH = 0.42  # the high walk and the loading bank


# --- Small things -----------------------------------------------------------------------
def ring(at, c, r, axis, tube_r, look, sides=5, n=14, detail=True):
    """A hoop: a tyre, a rim, a coil. `axis` "x": it stands across x."""
    pts = []
    for i in range(n + 1):
        t = 2 * PI * i / n
        u, v = r * math.cos(t), r * math.sin(t)
        pts.append(at((c[0], c[1] + v, c[2] + u) if axis == "x" else (c[0] + u, c[1] + v, c[2]) if axis == "z" else (c[0] + u, c[1], c[2] + v)))
    tube(pts, tube_r, look, sides=sides, detail=detail)


def drum(at, a, b, r, look, sides=16, detail=False):
    tube([at(a), at(b)], r, look, sides=sides, detail=detail)


def bicycle(x, z, yaw, look, lean=0.12, y=STREET, basket=False):
    """A roadster, leaning; local z runs along it."""
    base = Local(x, y, z, yaw)

    def at(p):
        return base((p[0] + p[1] * lean, p[1], p[2]))

    for zc in (-0.53, 0.53):
        ring(at, (0.0, 0.34, zc), 0.325, "x", 0.017, "paint_black", n=18)
        for k in range(4):
            t = PI * k / 4
            tube([at((0, 0.34 + 0.32 * math.sin(t), zc + 0.32 * math.cos(t))), at((0, 0.34 - 0.32 * math.sin(t), zc - 0.32 * math.cos(t)))], 0.0025, "steel_galv", sides=3)
        pts = [at((0, 0.34 + 0.36 * math.sin(t), zc + 0.36 * math.cos(t))) for t in [PI * (0.15 + 0.75 * i / 6) for i in range(7)]]
        tube(pts, 0.02, look, sides=4)
    seat, crank, head = (0, 0.86, -0.2), (0, 0.3, -0.05), (0, 0.84, 0.36)
    for a, b in ((seat, crank), (head, crank), (head, (0, 0.8, -0.18)), ((0, 0.34, -0.53), crank), ((0, 0.34, -0.53), (0, 0.78, -0.18)),
                 (head, (0, 0.34, 0.53)), (head, (0, 1.0, 0.3))):
        tube([at(a), at(b)], 0.014, look, sides=6)
    tube([at(q) for q in ((-0.27, 0.99, 0.12), (-0.24, 1.0, 0.26), (0, 1.0, 0.3), (0.24, 1.0, 0.26), (0.27, 0.99, 0.12))], 0.012, "steel_galv", sides=5)
    PARTS.append({"kind": "hull", "look": TAR, "detail": True, "points": [at(q) for q in ((-0.09, 0.9, -0.34), (0.09, 0.9, -0.34), (-0.02, 0.9, -0.06), (0.02, 0.9, -0.06), (-0.09, 0.95, -0.34), (0.09, 0.95, -0.34), (0, 0.93, -0.06))]})
    ring(at, (0.03, 0.3, -0.05), 0.09, "x", 0.008, "steel_galv", n=10)
    if basket:
        PARTS.append({"kind": "hull", "look": "rope_tan", "detail": True, "points": [at((u * k, h, 0.5 + v * k)) for h, k in ((0.72, 0.8), (1.0, 1.0)) for u in (-0.19, 0.19) for v in (-0.14, 0.14)]})


def creel(x, y, z, yaw, seed=0, plain=False):
    """A lobster creel: a slatted base, three hazel bows, twine over them."""
    at = Local(x, y, z, yaw)
    rng = random.Random(seed)
    l, w, h = 0.33, 0.22, 0.34
    for u in (-w, -w / 3, w / 3, w):
        at.box(u - 0.025, u + 0.025, 0.02, 0.05, -l, l, OLD, True)
    for v in (-l + 0.03, 0.0, l - 0.03):
        at.box(-w - 0.02, w + 0.02, 0.0, 0.025, v - 0.03, v + 0.03, OLD, True)
        tube([at((w * math.cos(t), 0.05 + h * math.sin(t) ** 0.8 if 0 < t < PI else 0.05, v)) for t in [PI * k / 5 for k in range(6)]], 0.012, "rope_tan", sides=3)
    net = rng.choice(("paint_teal", "paint_orange", "paint_navy", "paint_green"))
    for t in (0.25, 0.42, 0.58, 0.75):
        a = PI * t
        tube([at((w * math.cos(a), 0.05 + h * math.sin(a) ** 0.8, v)) for v in (-l + 0.03, 0.0, l - 0.03)], 0.006, net, sides=3)
    for s in (() if plain else (-1, 1)):
        v0 = -l + 0.03 if s < 0 else 0.0
        for k in (1, 2):
            v = v0 + (l - 0.03) * k / 3
            tube([at((w * 0.98 * math.cos(t), 0.05 + h * 0.98 * math.sin(t) ** 0.8 if 0 < t < PI else 0.05, v)) for t in [PI * j / 4 for j in range(5)]], 0.004, net, sides=3)


def fish_box(at, x, y, z, along="x", look=OLD, full=False):
    """A wooden fish box, 0.75 x 0.42 x 0.2."""
    a, b = (0.375, 0.21) if along == "x" else (0.21, 0.375)
    at.box(x - a, x + a, y, y + 0.02, z - b, z + b, look, True)
    for s in (-1, 1):
        if along == "x":
            at.box(x - a, x + a, y, y + 0.19, z + s * b - 0.012, z + s * b + 0.012, look, True)
            at.box(x + s * a - 0.015, x + s * a + 0.015, y, y + 0.205, z - b, z + b, look, True)
        else:
            at.box(x + s * a - 0.012, x + s * a + 0.012, y, y + 0.19, z - b, z + b, look, True)
            at.box(x - a, x + a, y, y + 0.205, z + s * b - 0.015, z + s * b + 0.015, look, True)
    if full:
        at.box(x - a + 0.02, x + a - 0.02, y + 0.02, y + 0.15, z - b + 0.02, z + b - 0.02, "crater_rubble", True)


def lamp_post(x, z, y=STREET, lean=(0.0, 0.0), on=False, broken=False):
    """A cast-iron lamp standard with a square lantern, 3.7 m tall."""
    def at(px, h, pz):
        return x + px + lean[0] * h, y + h, z + pz + lean[1] * h

    def turn(h0, h1, r0, r1, look="paint_green", n=10):
        PARTS.append({"kind": "hull", "look": look, "points": [at(r * math.cos(2 * PI * k / n), h, r * math.sin(2 * PI * k / n)) for h, r in ((h0, r0), (h1, r1)) for k in range(n)]})

    for q in ((0.0, 0.12, 0.17, 0.17), (0.12, 0.7, 0.13, 0.1), (0.7, 0.78, 0.13, 0.13), (0.78, 3.0, 0.062, 0.045), (1.5, 1.56, 0.075, 0.075), (3.0, 3.08, 0.09, 0.1)):
        turn(*q)
    tube([at(-0.32, 2.86, 0), at(0.32, 2.86, 0)], 0.016, "paint_green", sides=6, detail=False)
    if not broken:
        for sx in (-1, 1):
            for sz in (-1, 1):
                tube([at(sx * 0.1, 3.08, sz * 0.1), at(sx * 0.17, 3.52, sz * 0.17)], 0.013, "paint_green", sides=4, detail=False)
        PARTS.append({"kind": "hull", "look": "paint_green", "points": [at(sx * r, h, sz * r) for h, r in ((3.52, 0.21), (3.56, 0.21), (3.72, 0.07)) for sx in (-1, 1) for sz in (-1, 1)]})
        tube([at(0, 3.1, 0), at(0, 3.32, 0)], 0.035, "lamp_warm" if on else "paint_cream", sides=8)
        PARTS.append({"kind": "hull", "look": "glass_clear", "detail": True, "points": [at(sx * r, h, sz * r) for h, r in ((3.09, 0.095), (3.51, 0.162)) for sx in (-1, 1) for sz in (-1, 1)]})
        if on:
            lx, ly, lz = at(0, 3.0, 0)
            light(lx, ly, lz, 1.5, (1.0, 0.8, 0.52), 7.5, False, size=0.04)
    clip(x - 0.09, x + 0.09, y, y + 3.0, z - 0.09, z + 0.09, "metal", sight=False)


# --- Ground ------------------------------------------------------------------------------
def slab_hull(points, surface="concrete"):
    COLLIDERS.append(("convex", surface, [tuple(p) for p in points]))


def culvert():
    """The hump where the burn goes under the street: a stone bridge so low
    that only the kerbs and the drain mouths tell."""
    prof = ((-16.3, 0.0), (-14.6, 0.36), (-11.6, 0.38), (-9.7, 0.0))
    for (xa, ya), (xb, yb) in zip(prof, prof[1:]):
        for x0, x1, z1 in ((xa, xb, 26.0),) if xb <= -13.0 else ((xa, xb, 26.7),) if xa >= -13.0 else ((xa, -13.0, 26.0), (-13.0, xb, 26.7)):
            h = lambda x: ya + (yb - ya) * (x - xa) / (xb - xa)  # noqa: B023,E731
            z0 = 23.2 if x1 <= -10.0 else 24.05
            pts = [(x, q, z) for x in (x0, x1) for z in (z0, z1) for q in (-0.2, max(h(x), 0.0))]
            slab_hull(pts)
            nx, nz = max(1, round((x1 - x0) / 0.6)), 5
            verts = [(x0 + (x1 - x0) * i / nx, h(x0 + (x1 - x0) * i / nx) + 0.004, z0 + (z1 - z0) * k / nz) for k in range(nz + 1) for i in range(nx + 1)]
            faces = [(k * (nx + 1) + i, (k + 1) * (nx + 1) + i, (k + 1) * (nx + 1) + i + 1, k * (nx + 1) + i + 1) for k in range(nz) for i in range(nx)]
            shaded("setts", verts, faces, [_dirt(x, z) for x, _, z in verts], (0.0, 1.0, 0.0), False)

    def top(x):
        for (xa, ya), (xb, yb) in zip(prof, prof[1:]):
            if xa <= x <= xb:
                return ya + (yb - ya) * (x - xa) / (xb - xa)
        return 0.0

    rng = random.Random(3)
    for z, a, b in ((26.7, -13.0, -9.8), (23.2, -16.2, -14.02)):  # its edge stones
        n = round((b - a) / 0.8)
        for i in range(n):
            x0, x1 = a + (b - a) * i / n + 0.006, a + (b - a) * (i + 1) / n - 0.006
            lift = rng.uniform(0.0, 0.02)
            PARTS.append({"kind": "hull", "look": GRANITE, "points": [(x, y, q) for x in (x0, x1) for q in (z - 0.17, z + 0.13) for y in (-0.05, top(x) + 0.02 + lift)]})
    # The arch on the square's side: a ring of voussoirs round a dark mouth, a trickle and weed below it.
    f = Face("x", 26.83, 1)
    f.hull([(-12.3 + 0.62 * math.cos(PI * k / 8), 0.02 + 0.27 * math.sin(PI * k / 8), d) for k in range(9) for d in (0.0, 0.004)], "paint_black")
    stain(-12.0, 27.6, 0.8, "setts", False, color=(0.05, 0.06, 0.04), w=0.7, rough=0.3, seed=2, stretch=1.7, yaw=1.2)


def rails():
    """The harbour tramway: two grooved rails flush in the setts, wrenched up
    and cut where shells landed on them."""
    def crossed(x, z, r=0.0):
        return any(math.hypot(x - cx, z - cz) < cr * 0.93 + r for cx, cz, cr, _ in CRATERS)

    for x0, x1, z in ((-40.95, -17.2, 22.2), (16.0, 40.4, 21.4)):
        for dz in (-0.53, 0.53):
            run, x = None, x0
            while x <= x1 + 1e-6:
                if crossed(x, z + dz) or x > x1 - 0.12:
                    if run is not None and x - run > 0.3:
                        deco(run, x, STREET, 0.012, z + dz - 0.035, z + dz + 0.035, "rust_heavy")
                        deco(run, x, STREET, 0.007, z + dz - 0.13, z + dz + 0.13, "asphalt_worn", faces="top")
                    if x <= x1 - 0.12 and run is not None:  # the torn end, bent into the air
                        s = 1 if dz > 0 else -1
                        tube([(x - 0.5, 0.0, z + dz), (x, 0.05, z + dz), (x + 0.35, 0.18, z + dz + 0.05 * s), (x + 0.62, 0.36, z + dz + 0.2 * s)], 0.04, "rust_heavy", sides=4, detail=False)
                    run = None
                elif run is None:
                    run = x
                x += 0.12
    # Gauge ties showing where the paving is gone at the crater's lip.
    for x, z, yaw in ((-28.9, 22.2, 1.5), (-26.0, 22.2, 1.7), (24.4, 21.5, 1.6)):
        at = Local(x, -0.02, z, yaw)
        at.box(-0.75, 0.75, 0.0, 0.06, -0.09, 0.09, TAR)


def trench(x0, x1, z0, z1, seed=0, look="asphalt_worn"):
    """A service trench filled and never relaid: a strip of tar, sunk or proud."""
    rng = random.Random(seed)
    along = x1 - x0 > z1 - z0
    ln = x1 - x0 if along else z1 - z0
    n = max(4, round(ln / 0.4))
    verts = []
    for i in range(n + 1):
        t = i / n
        for s in (0, 1):
            j = rng.uniform(-0.05, 0.05)
            verts.append((x0 + ln * t, 0.006, (z1 if s else z0) + j) if along else ((x1 if s else x0) + j, 0.006, z0 + ln * t))
    faces = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(n)]
    shaded(look, verts, faces, [(0.05, 0.05, 0.05, 0.5 * rng.random(), 0.9) for _ in verts], (0.0, 1.0, 0.0), False)


def gully(x, z, along="x"):
    """A road gully: an iron grate in a granite frame."""
    a, b = (0.27, 0.2) if along == "x" else (0.2, 0.27)
    deco(x - a - 0.07, x + a + 0.07, -0.02, 0.012, z - b - 0.07, z + b + 0.07, GRANITE, faces="top")
    deco(x - a, x + a, -0.02, 0.015, z - b, z + b, "paint_black", faces="top")
    for i in range(6):
        q = -a + 0.04 + i * (2 * a - 0.08) / 5
        deco(x + q - 0.018, x + q + 0.018, 0.0, 0.024, z - b, z + b, "rust_heavy", detail=True)


def slumped(x0, x1, z0, z1, toward, seed=0):
    """Flags of a pavement that has dropped into the hole beside it: each
    lies at its own tilt, none over 0.13 m, on a flat slab a boot can cross."""
    rng = random.Random(seed)
    clip(x0, x1, STREET, 0.06, z0, z1, "concrete", sight=False)
    deco(x0, x1, STREET - 0.02, 0.03, z0, z1, "crater_rubble", faces="top")
    nx, nz = max(1, round((x1 - x0) / 0.85)), max(1, round((z1 - z0) / 0.75))
    for i in range(nx):
        for j in range(nz):
            cx, cz = x0 + (x1 - x0) * (i + 0.5) / nx, z0 + (z1 - z0) * (j + 0.5) / nz
            if rng.random() < 0.12:
                continue
            at = Local(cx, 0.02, cz, rng.uniform(-0.12, 0.12))
            hx, hz = (x1 - x0) / nx / 2 - 0.012, (z1 - z0) / nz / 2 - 0.012
            tx, tz = rng.uniform(-0.05, 0.05), (-0.09 if toward < 0 else 0.09) * rng.uniform(0.3, 1.0)
            at.hull([(sx * hx, 0.045 + tx * sx - tz * sz * 0.5 + d, sz * hz) for sx in (-1, 1) for sz in (-1, 1) for d in (-0.06, 0.0)], "quay_concrete")


def pavements():
    # West: a narrow walk under the fronts, broken where the crater took it, a wide one under the net loft.
    pavement(-34.2, -26.6, 25.05, 26.0, "N", seed=1)
    slumped(-26.6, -23.8, 25.0, 26.0, -1, seed=4)
    pavement(-23.8, -19.3, 25.05, 26.0, "NE", seed=2)
    pavement(-32.9, -24.05, 19.0, 20.05, "SW", seed=3)
    pavement(-21.45, -15.05, 19.0, 20.5, "SW", seed=4)
    # The square: The Anchor's side, and the far side in two levels: the high walk, then the shops'.
    pavement(-0.7, 10.0, 24.0, 25.5, "SWE", seed=5)
    pavement(-13.0, -5.9, 31.45, 33.0, "", y=HIGH, seed=6)
    pavement(-4.9, 13.0, 31.5, 33.0, "NW", seed=7)
    clip(-5.9, -4.9, STREET, 0.28, 31.45, 33.0, sight=False)  # its step down
    deco(-5.9, -4.9, STREET, 0.28, 31.45, 33.0, GRANITE, bevel=0.02)
    wall_edge(-13.0, -5.9, 31.45, HIGH, 6)
    pavement(11.5, 13.0, 25.6, 31.5, "WN", seed=8)
    # Smokehouse Row: the loading bank, then a walk under the houses.
    bank(18.5, 23.9, 23.55, 25.0)
    pavement(27.4, 34.2, 24.1, 25.0, "NW", seed=9)
    slumped(24.0, 27.4, 24.1, 25.0, -1, seed=10)
    pavement(22.7, 33.9, 18.0, 19.15, "SEW", seed=11)


def wall_edge(x0, x1, z, y, seed):
    """A raised walk's granite face, two courses under a rounded nosing, with
    a flight of shallow steps let into it."""
    rng = random.Random(seed)
    for row, (y0, y1, out) in enumerate(((-0.05, 0.2, 0.02), (0.2, y - 0.1, 0.0), (y - 0.1, y + 0.012, 0.05))):
        x = x0 + 0.01 - (0.4 if row == 1 else 0.0)
        while x < x1 - 0.02:
            w = rng.uniform(0.75, 1.15)
            a, b = max(x0 + 0.01, x), min(x1, x + w)
            if b - a > 0.05:
                deco(a, b - 0.008, y0, y1, z - out, z + 0.25, GRANITE, bevel=0.016)
            x += w
    # Two steps before the mission's door.
    a, b = -10.4, -8.2
    for k, (d, h) in enumerate(((0.62, 0.14), (0.32, 0.28))):
        clip(a, b, STREET, h, z - d, z, sight=False)
        deco(a, b, STREET - 0.02, h, z - d, z - d + 0.34, GRANITE, bevel=0.02)


def bank(x0, x1, z0, z1):
    """The smokehouse's loading bank: worn setts behind a granite edge, a
    cobbled ramp at its west end, iron-shod where the barrows go up."""
    clip(x0, x1, STREET, HIGH, z0, z1, sight=False)
    deco(x0, x1, HIGH - 0.05, HIGH, z0 + 0.25, z1, "setts", faces="top")
    n = 6
    for i in range(n):
        a, b = x0 + (x1 - x0) * i / n, x0 + (x1 - x0) * (i + 1) / n
        deco(a + 0.005, b - 0.005, STREET - 0.05, HIGH - 0.14, z0 + 0.02, z0 + 0.3, GRANITE, bevel=0.015)
        deco(a + 0.005, b - 0.005, HIGH - 0.14, HIGH + 0.01, z0 - 0.03, z0 + 0.3, GRANITE, bevel=0.02)
    deco(x1 - 0.02, x1 + 0.01, STREET, HIGH, z0, z1, GRANITE)
    pts = [(x0 - 1.6, 0.0), (x0, HIGH), (x0, 0.0)]
    slab_hull([(x, y, z) for x, y in pts for z in (z0 + 0.15, z1)])
    verts = [(x0 - 1.6 * (1 - t), HIGH * t + 0.004, z) for z in (z0 + 0.15, z1) for t in (0.0, 0.5, 1.0)]
    shaded("setts", verts, [(0, 1, 4, 3), (1, 2, 5, 4)], [_dirt(x, z) for x, _, z in verts], (0, 1, 0), False)
    PARTS.append({"kind": "hull", "look": GRANITE, "points": [(x, y, z) for x, y in ((x0 - 1.65, 0.0), (x0, 0.0), (x0, HIGH + 0.012), (x0 - 1.65, 0.02)) for z in (z0, z0 + 0.16)]})
    for z in (z0 + 0.55, z0 + 1.1):
        PARTS.append({"kind": "hull", "look": "rust_heavy", "points": [(x, y + k, q) for x, y in ((x0 - 1.55, 0.02), (x0 + 0.02, HIGH + 0.008)) for k in (0.0, 0.012) for q in (z - 0.07, z + 0.07)]})


def broken_main():
    """The water main the crater opened by the memorial: the pipe's two ends,
    a pool, and the trench the water board dug and walked away from."""
    x, z = -1.8, 27.4
    for a, b in (((-3.05, -0.2, 26.9), (-2.35, -0.24, 27.15)), ((-0.62, -0.26, 27.85), (-0.35, -0.14, 28.0))):
        tube([a, b], 0.13, "rust_heavy", sides=12, detail=False)
        tube([b, tuple(q + (q - p) * 0.04 for p, q in zip(a, b))], 0.155, "rust_heavy", sides=12, detail=False)
    PARTS.append({"kind": "hull", "look": "water_pit", "points": [(x + 0.72 * math.cos(PI * k / 7) * (1 + 0.1 * math.sin(k * 2.0)), h, z + 0.66 * math.sin(PI * k / 7)) for k in range(14) for h in (-0.43, -0.425)]})


# --- The buildings that are mine ----------------------------------------------------------------
def end_house():
    """The terrace's last house: four metres wide, three floors up a gable, its
    neighbour's fireplaces still on the wall it lost them from."""
    x0, x1, z0, z1 = -14.0, -10.0, 19.0, 23.2
    clip(x0, x1, STREET, 6.5, z0, z1)
    b = Block(x0, x1, z0, z1, 6.5, "render_white", looks={"W": "brick_warehouse", "N": "brick_warehouse"})
    for w in b.walls.values():
        w.surface = None
    s, w, n = b.face["S"], b.face["W"], b.face["N"]
    # Front: a door up a step, a wide window with its geraniums dead, a sash on each floor over it.
    b.walls["S"].holes.append((-13.6, -12.72, 0.55, 2.98, False))
    s.box(-13.6, -12.72, 0.55, 2.6, -0.22, -0.17, "timber_painted_blue", detail=False)
    for y0, y1 in ((0.75, 1.35), (1.5, 2.4)):
        for a0, a1 in ((-13.5, -13.2), (-13.12, -12.82)):
            s.box(a0, a1, y0, y1, -0.17, -0.15, "timber_painted_blue", bevel=0.01)
    s.box(-13.25, -13.07, 1.4, 1.44, -0.17, -0.13, "paint_yellow")
    s.box(-13.6, -12.72, 2.6, 2.66, -0.2, -0.13, WHITE)
    s.box(-13.6, -12.72, 2.66, 2.98, -0.18, -0.17, "glass_dark")
    s.frame(-13.6, -12.72, 0.55, 2.98, WHITE, w=0.07)
    s.box(-13.72, -12.6, 0.38, 0.56, -0.2, 0.3, GRANITE, bevel=0.02, detail=False)
    s.lintel(-13.6, -12.72, 2.98, GRANITE)
    b.window("S", -12.15, -10.6, 1.25, 2.75, pane="window_curtain", frame=WHITE, panes=(3, 2), trim=GRANITE)
    b.window("S", -13.45, -12.6, 3.75, 5.15, pane="window_curtain", frame=WHITE, panes=(2, 4), trim=GRANITE)
    b.window("S", -11.4, -10.55, 3.75, 5.15, pane="window_room", frame=WHITE, panes=(2, 4), trim=GRANITE)
    s.quoins(x0, 1, 0.4, 6.4, GRANITE, seed=12)
    s.course(x0, x1, STREET, 0.42, 0.04, "render_grey", cuts=((-13.75, -12.58),))
    s.box(-12.1, -10.65, 1.0, 1.16, 0.09, 0.27, "timber_painted_red", bevel=0.01)
    # The west wall was a party wall: hearths, two wallpapers, the line of a stair.
    w.box(19.35, 22.85, 0.35, 2.75, 0.0, 0.02, "plaster_dado", detail=False)
    w.box(19.35, 22.3, 3.05, 5.2, 0.0, 0.02, "render_pink", detail=False)
    w.hull([(22.3, 3.05, d) for d in (0.0, 0.02)] + [(22.85, 3.05, d) for d in (0.0, 0.02)] + [(22.3, 4.3, d) for d in (0.0, 0.02)], "render_pink")
    for y in (0.3, 3.0):
        w.box(20.4, 21.9, y, y + 2.1, 0.0, 0.1, "brick_warehouse", detail=False)
        w.box(20.75, 21.55, y + 0.05, y + 0.85, 0.1, 0.105, "paint_black")
        w.box(20.55, 21.75, y + 1.0, y + 1.07, 0.1, 0.2, WHITE, bevel=0.01)
    for i in range(7):
        w.box(19.6 + i * 0.5, 19.69 + i * 0.5, 2.8, 2.98, 0.0, 0.05 + 0.1 * (i % 3 == 0), TAR)
    n.course(x0, x1, 3.2, 0.12, 0.05, "brick_warehouse")
    b.window("N", -12.6, -11.7, 3.9, 5.2, pane="window_dark", frame=WHITE, lintel="arch")
    n.downpipe(-10.4, STREET, 6.4)
    b.emit()
    pitched_roof(x0, x1, z0, z1, 6.5, 8.6, "z", gable="render_white", verge=WHITE, collide=False)
    s.box(-12.3, -11.7, 6.65, 7.45, -0.01, 0.015, "glass_dark")
    s.frame(-12.3, -11.7, 6.65, 7.45, WHITE, back=-0.01)
    chimney(-13.6, 21.2, 6.4, 9.6, pots=3, l=1.5)
    chimney(-11.0, 19.5, 7.0, 9.2, pots=2, l=0.9)


def net_store():
    """The net-makers' store on the south lane: tarred base, blue boards, a
    crooked slate roof, its half-door and a lean of poles beside it."""
    x0, x1, z0, z1 = -41.0, -38.5, 11.0, 14.6
    clip(x0, x1, STREET, 3.0, z0, z1, "wood")
    deco(x0, x1, STREET, 2.7, z0, z1, "timber_painted_blue")
    e, n, s = Face("z", x1, 1), Face("x", z0, -1), Face("x", z1, 1)
    rng = random.Random(6)
    for f, a0, a1 in ((e, z0, z1), (n, x0, x1), (s, x0, x1)):
        f.box(a0 - 0.03, a1 + 0.03, STREET, 0.45, -0.02, 0.06, TAR, detail=False)
        k = round((a1 - a0) / 0.21)
        for i in range(k + 1):  # board on board
            a = a0 + (a1 - a0) * i / k
            f.box(a - 0.075, a + 0.075, 0.45 - rng.uniform(0, 0.03), 2.7, 0.0, 0.028, "timber_painted_blue", detail=False)
    for y0, y1, look in ((0.2, 1.15, "timber_painted_red"), (1.2, 2.1, "timber_painted_red")):
        e.boarded_door(12.3, 13.3, y0, y1, 0.04, look)
    e.frame(12.2, 13.4, 0.15, 2.2, OLD, back=-0.05)
    e.box(11.35, 11.95, 1.25, 1.95, 0.02, 0.04, "glass_dark")
    e.frame(11.3, 12.0, 1.2, 2.0, OLD, back=-0.03, sill=True)
    e.text("NETS", 12.8, 2.3, 0.042, 0.26, "paint_cream", depth=0.0)
    pitched_roof(x0 - 0.1, x1, z0, z1, 2.7, 3.9, "z", look="roof_slate", gable="timber_painted_blue", verge=OLD, collide=False)
    for k in range(5):  # poles on its south wall
        s.tube([(-40.6 + k * 0.17, 0.0, 0.45 - 0.04 * k), (-40.3 + k * 0.1, 2.9 + 0.1 * k, 0.1)], 0.035, OLD, sides=6, detail=False)


def fuel_point():
    """The yard's gas oil: a riveted tank over a brick bund, its gauge and
    dip, and a hand pump at the front where the vans pull up."""
    x0, x1, z0, z1 = 37.2, 41.0, 9.8, 13.0
    clip(x0, x1, STREET, 2.8, z0, z1, "metal")
    deco(x0 + 0.05, x1, STREET, 1.05, z0 + 0.05, z1 - 0.05, "brick_blue")
    for a0, a1, b0, b1 in ((x0, x1, z0, z0 + 0.3), (x0, x1, z1 - 0.3, z1), (x0, x0 + 0.3, z0 + 0.3, z1 - 0.3)):
        deco(a0, a1, 1.05, 1.17, b0, b1, GRANITE, bevel=0.02)
    deco(x0 + 0.3, x1, 1.05, 1.08, z0 + 0.3, z1 - 0.3, "gravel_yard", faces="top")
    for x in (38.4, 40.3):
        PARTS.append({"kind": "hull", "look": "concrete_wall", "points": [(x + u, y, 11.4 + v) for u in (-0.12, 0.12) for y, v in ((1.05, -0.95), (1.05, 0.95), (1.75, -0.95), (1.75, 0.95), (1.35, 0.0))]})
    tube([(37.8, 2.1, 11.4), (41.2, 2.1, 11.4)], 0.92, "paint_green", sides=24, detail=False)
    for x in (37.78, 38.6, 39.5, 40.4):
        tube([(x, 2.1, 11.4), (x + 0.05, 2.1, 11.4)], 0.945, "paint_green", sides=24, detail=False)
    w = Face("z", 37.78, -1)
    w.text("GAS OIL", 11.4, 2.2, 0.014, 0.36, "paint_cream", depth=0.0)
    w.box(11.0, 11.8, 1.72, 1.86, 0.0, 0.012, "paint_red")
    tube([(39.2, 3.0, 11.4), (39.2, 3.3, 11.4), (39.2, 3.36, 11.55), (39.2, 3.2, 11.62)], 0.035, "steel_galv", sides=8)
    # Pump against the bund's front.
    at = Local(37.02, STREET, 10.7, -PI / 2)
    at.box(-0.22, 0.22, 0.0, 0.1, -0.17, 0.2, GRANITE)
    at.box(-0.19, 0.19, 0.1, 1.35, -0.14, 0.14, "paint_red")
    at.box(-0.15, 0.15, 0.95, 1.25, 0.14, 0.15, "paint_cream", True)
    tube([at((0, 1.1, 0.15)), at((0.08, 1.16, 0.155))], 0.006, "paint_black", sides=4)
    at.hull([(u, y, v) for u, v in ((-0.2, -0.15), (0.2, -0.15), (-0.2, 0.15), (0.2, 0.15)) for y in (1.35, 1.4)] + [(0.0, 1.55, 0.0)], "paint_cream")
    tube([at(q) for q in ((0.2, 1.0, 0.0), (0.3, 0.75, 0.05), (0.27, 0.25, 0.1), (0.24, 0.6, 0.12), (0.21, 0.92, 0.1))], 0.018, "paint_black", sides=6)
    stain(36.5, 10.9, 0.9, "asphalt_worn", False, color=OIL, w=0.6, rough=0.4, seed=1)


def brick_kiln():
    """The smokehouse's old outside kiln, hard against the boat shed: iron
    doors, a tarred cap with slatted sides, soot down every course."""
    x0, x1, z0, z1 = 20.0, 22.6, 18.0, 20.4
    clip(x0, x1, STREET, 3.4, z0, z1)
    deco(x0, x1, STREET, 3.1, z0, z1, "brick_warehouse")
    s, w, e = Face("x", z1, 1), Face("z", x0, -1), Face("z", x1, 1)
    for f, a0, a1 in ((s, x0, x1), (w, z0, z1), (e, z0, z1)):
        f.course(a0 - 0.05, a1 + 0.05, STREET, 0.3, 0.05, GRANITE)
        f.course(a0 - 0.06, a1 + 0.06, 2.95, 0.15, 0.06, "brick_warehouse")
        f.course(a0 - 0.09, a1 + 0.09, 3.1, 0.08, 0.1, GRANITE)
    s.box(20.75, 21.85, 0.35, 1.95, 0.0, 0.03, "paint_black", detail=False)
    s.arch(20.75, 21.85, 1.95, rise=0.16, look="brick_warehouse", d=0.03)
    for a0, a1 in ((20.79, 21.28), (21.32, 21.81)):
        s.box(a0, a1, 0.4, 1.92, 0.03, 0.055, "rust_heavy", detail=False)
        for y in (0.6, 1.15, 1.65):
            s.box(a0, a1, y, y + 0.07, 0.055, 0.075, IRON)
    s.tube([(21.24, 0.95, 0.07), (21.24, 1.05, 0.13), (21.24, 1.3, 0.13), (21.24, 1.4, 0.07)], 0.012, IRON, sides=5)
    s.text("3", 22.2, 1.55, 0.014, 0.42, "paint_cream", depth=0.0)
    from .backdrop import smoke_stain
    smoke_stain(s, 21.3, 2.15, 1.5, 0.85, "brick_warehouse", 5)
    for y in (0.7, 1.3, 1.9, 2.5):  # rungs up its side
        w.tube([(18.7, y, 0.0), (18.7, y, 0.12), (19.05, y, 0.12), (19.05, y, 0.0)], 0.012, "rust_heavy", sides=5)
    for k in range(4):
        y = 3.22 + k * 0.17
        PARTS.append({"kind": "hull", "look": TAR, "points": [(21.3 + sx * h, y + v, 19.2 + sz * (h - 0.1)) for sx in (-1, 1) for sz in (-1, 1) for h, v in ((0.95, 0.0), (0.82, 0.13))]})
    PARTS.append({"kind": "hull", "look": "roof_slate", "points": [(21.3 + sx * 1.12, 3.92, 19.2 + sz * 1.05) for sx in (-1, 1) for sz in (-1, 1)] + [(21.3 + sx * 1.12, 3.98, 19.2 + sz * 1.05) for sx in (-1, 1) for sz in (-1, 1)] + [(21.3 + u, 4.65, 19.2) for u in (-0.4, 0.4)]})


def coal_store():
    """The pub's outhouse in the shed yard: whitewashed block, a lean-to of
    rusted sheet, a coal hatch, the outside gents."""
    x0, x1, z0, z1 = 12.5, 15.0, 13.5, 16.0
    clip(x0, x1, STREET, 2.6, z0, z1)
    deco(x0, x1, STREET, 2.3, z0, z1, "blockwork_painted")
    PARTS.append({"kind": "hull", "look": "corrugated_rusty", "points": [(x, y + k, z) for x, y in ((x0 - 0.25, 2.35), (x1, 2.95)) for k in (0.0, 0.05) for z in (z0 - 0.15, z1 + 0.15)]})
    PARTS.append({"kind": "hull", "look": "blockwork_painted", "points": [(x, y, z) for x, y in ((x0, 2.3), (x1, 2.3), (x1, 2.9), (x0, 2.36)) for z in (z0 + 0.01, z1 - 0.01)]})
    w, s, n = Face("z", x0, -1), Face("x", z1, 1), Face("x", z0, -1)
    w.boarded_door(14.0, 14.8, 0.08, 2.0, 0.02, "timber_painted_green")
    w.frame(13.92, 14.88, 0.05, 2.08, OLD, back=-0.03)
    w.text("GENTS", 14.4, 2.08, 0.014, 0.17, "paint_black", depth=0.0)
    w.box(15.15, 15.6, 1.55, 1.85, 0.0, 0.02, "paint_black")
    w.box(15.1, 15.65, 1.5, 1.55, 0.0, 0.07, GRANITE)
    s.box(12.9, 13.9, 0.0, 0.85, 0.0, 0.03, "paint_black", detail=False)
    for k in range(4):
        s.box(12.85, 13.95, 0.02 + k * 0.17, 0.17 + k * 0.17, 0.03, 0.065, TAR)
    s.frame(12.85, 13.95, 0.0, 0.95, OLD, back=-0.05)
    n.downpipe(12.75, STREET, 2.3, look="rust_heavy")
    rubble(13.35, 16.35, 0.42, 0.2, look="paint_black", seed=3, collide=False, chunks=26, dust="roof_felt")


def bus_shelter():
    """The stop on the bend: a council shelter in brick and concrete, open to
    the square; its glass is over the bench and the floor."""
    x0, x1, z0, z1 = 11.2, 13.4, 22.8, 25.0
    t = 0.16
    for a0, a1, b0, b1 in ((x0, x1, z0, z0 + t), (x1 - t, x1, z0 + t, z1), (x0, x1, z1 - t, z1)):
        clip(a0, a1, STREET, 2.7, b0, b1)
        deco(a0, a1, STREET, 0.95, b0, b1, "brick_warehouse")
        deco(a0 - 0.02, a1 + 0.02, 0.95, 1.02, b0 - 0.02, b1 + 0.02, "concrete_wall", bevel=0.01)
        deco(a0, a1, 1.02, 2.42, b0 + 0.04 * (b1 - b0 < 1), b1 - 0.04 * (b1 - b0 < 1), "render_grey")
    clip(x0 - 0.15, x1 + 0.05, 2.42, 2.7, z0 - 0.05, z1, sight=False)
    deco(x0 - 0.25, x1 + 0.06, 2.42, 2.58, z0 - 0.08, z1 + 0.02, "concrete_wall", bevel=0.03)
    deco(x0 - 0.2, x1, 2.58, 2.61, z0 - 0.03, z1, "roof_felt", faces="top")
    deco(x0, x1, STREET, 0.05, z0, z1, "quay_concrete", faces="top")
    for z in (z0 + 0.06, z1 - 0.06):
        deco(x0 - 0.03, x0 + 0.06, STREET, 2.42, z - 0.05, z + 0.05, "paint_green", bevel=0.01)
    # A fin of wired glass either side of the opening, one of them mostly gone.
    for z, k in ((z0 + 0.34, 1.0), (z1 - 0.34, 0.45)):
        deco(x0, x0 + 0.03, 1.0, 1.04, z - 0.24, z + 0.24, "paint_green")
        deco(x0, x0 + 0.03, 2.3, 2.34, z - 0.24, z + 0.24, "paint_green")
        PARTS.append({"kind": "hull", "look": "glass_clear", "detail": True, "points": [(x0 + 0.012, y, z + u) for u, y in ((-0.23, 1.04), (0.23, 1.04), (-0.23, 1.04 + 1.26 * k), (0.23, 1.04 + 1.26 * k * k))] + [(x0 + 0.018, 1.04, z)]})
    # Bench, timetable, stop flag, and the glass on the floor.
    b = Face("z", x1 - t, -1)
    for d in (0.16, 0.3, 0.44):
        b.box(z0 + 0.25, z1 - 0.25, 0.44, 0.48, d - 0.055, d + 0.055, "timber_painted_green", bevel=0.008, detail=False)
    for a in (z0 + 0.45, z1 - 0.5):
        b.box(a, a + 0.07, 0.05, 0.44, 0.06, 0.48, "concrete_wall")
    clip(x1 - t - 0.52, x1 - t, STREET, 0.48, z0 + t, z1 - t, "wood", sight=False)
    s = Face("x", z0 + t, 1)
    s.box(11.75, 12.45, 1.15, 2.1, 0.0, 0.03, "paint_green")
    s.box(11.8, 12.4, 1.2, 2.05, 0.03, 0.034, "paint_cream")
    s.text("HARBOUR ST", 12.1, 1.93, 0.045, 0.085, "paint_red", depth=0.0, detail=True)
    for r in range(9):
        for a0, a1 in ((11.84, 12.0), (12.04, 12.18), (12.22, 12.36)):
            s.box(a0, a1 - 0.03 * ((r * 7 + round(a0 * 100)) % 3), 1.25 + r * 0.07, 1.27 + r * 0.07, 0.034, 0.0345, "paint_grey")
    rng = random.Random(44)
    for _ in range(46):
        x, z, r = x0 + rng.uniform(-0.5, 1.5), z1 - 0.35 + rng.uniform(-1.0, 0.25), rng.uniform(0.015, 0.06)
        PARTS.append({"kind": "hull", "look": "glass_shard", "detail": True, "points": [(x, 0.052 * (x > x0), z), (x + r, 0.052 * (x > x0) + r * 0.3, z + r * 0.4), (x + r * 0.3, 0.052 * (x > x0), z - r), (x + r * 0.4, 0.052 * (x > x0) + 0.005, z)]})
    tube([(10.95, 0.0, 22.6), (10.95, 2.75, 22.6)], 0.035, "paint_green", sides=8, detail=False)
    deco(10.62, 10.92, 2.35, 2.72, 22.585, 22.615, "paint_red")
    text("BUS", 10.77, 2.48, 22.62, 0.0, 0.14, "paint_cream", depth=0.0)
    text("BUS", 10.77, 2.48, 22.58, PI, 0.14, "paint_cream", depth=0.0)


# --- The memorial ------------------------------------------------------------------------
def memorial():
    """To the men lost at sea: a granite block of names, and on it a man in
    oilskins with a line over his shoulder, looking out past the pier."""
    cx, cz = 3.75, 29.75
    clip(2.5, 5.0, STREET, 0.36, 28.5, 31.0)
    clip(2.62, 4.88, 0.36, 2.2, 28.62, 30.88)
    clip(cx - 0.45, cx + 0.45, 2.2, 3.9, cz - 0.4, cz + 0.4)
    for r, y0, y1 in ((1.25, 0.0, 0.18), (1.17, 0.18, 0.36)):
        n = 3
        for i in range(n):  # steps in three stones a side
            for j in range(n):
                if i == 1 and j == 1:
                    continue
                a0, a1 = cx - r + 2 * r * i / n, cx - r + 2 * r * (i + 1) / n
                b0, b1 = cz - r + 2 * r * j / n, cz - r + 2 * r * (j + 1) / n
                deco(a0 + 0.004, a1 - 0.004, y0, y1, b0 + 0.004, b1 - 0.004, GRANITE, bevel=0.02)
    for r, y0, y1, look, bv in ((1.13, 0.36, 0.62, GRANITE, 0.03), (1.0, 0.62, 1.92, STONE, 0.02), (1.06, 1.92, 2.0, GRANITE, 0.02), (1.14, 2.0, 2.16, GRANITE, 0.04), (0.72, 2.16, 2.3, GRANITE, 0.03)):
        deco(cx - r, cx + r, y0, y1, cz - r, cz + r, look, bevel=bv)
    names = {"N": ("LOST AT SEA", ("J. PRYDE", "A. TAIT", "O. HARKER")),
             "S": ("1911  1934", ("R. MARLOW", "T. PRYDE"))}
    for f, key, a in ((Face("x", cz - 1.0, -1), "N", cx), (Face("x", cz + 1.0, 1), "S", cx), (Face("z", cx - 1.0, -1), "W", cz), (Face("z", cx + 1.0, 1), "E", cz)):
        f.box(a - 0.8, a + 0.8, 0.76, 1.78, 0.0, 0.025, GRANITE, bevel=0.012, detail=False)
        if key in names:
            head, rows = names[key]
            f.text(head, a, 1.6, 0.036, 0.14, "paint_yellow", depth=0.0)
            for i, row in enumerate(rows):
                f.text(row, a, 1.36 - i * 0.2, 0.036, 0.13, "paint_cream", depth=0.0, detail=True)
        else:  # an anchor and cable in relief on the other two
            for pts, r in (([(a, 0.9, 0.04), (a, 1.62, 0.04)], 0.035), ([(a - 0.22, 1.5, 0.04), (a + 0.22, 1.5, 0.04)], 0.028),
                           ([(a - 0.36, 1.12, 0.04), (a - 0.27, 0.95, 0.04), (a, 0.86, 0.04), (a + 0.27, 0.95, 0.04), (a + 0.36, 1.12, 0.04)], 0.04),
                           ([(a + 0.08 * math.cos(PI * k / 5), 1.68 + 0.06 * math.sin(PI * k / 5), 0.04) for k in range(11)], 0.018),
                           ([(a + 0.08, 1.66, 0.05), (a + 0.3, 1.36, 0.06), (a - 0.1, 1.22, 0.075), (a + 0.12, 1.0, 0.075), (a + 0.5, 0.9, 0.05)], 0.018)):
                f.tube(pts, r, STONE, sides=7, detail=False)
    fisherman(cx, 2.3, cz)
    # Shrapnel: one corner knocked off the block, scars across the names, the pieces on the steps.
    rng = random.Random(8)
    for _ in range(26):
        side = rng.random()
        a, y, r = rng.uniform(-0.9, 0.95), rng.uniform(0.7, 1.85), rng.uniform(0.02, 0.055)
        f = Face("x", cz - 1.0, -1) if side < 0.55 else Face("z", cx - 1.0, -1)
        q = (cx if side < 0.55 else cz) + a
        f.hull([(q + r * math.cos(t) * rng.uniform(0.6, 1.2), y + r * math.sin(t) * rng.uniform(0.6, 1.2), 0.0275) for t in [PI * k / 3 for k in range(6)]] + [(q, y, 0.02)], "concrete_wall")
    for k in range(7):
        x, z, r = cx - 1.28 - rng.uniform(0.0, 0.5), cz - 1.2 - rng.uniform(-0.3, 0.45), rng.uniform(0.04, 0.12)
        PARTS.append({"kind": "hull", "look": GRANITE if k % 2 else STONE, "detail": True, "points": [(x + r * rng.uniform(-1, 1), r * rng.uniform(0, 1.2), z + r * rng.uniform(-1, 1)) for _ in range(7)]})
    # Wreaths: leaves round a hoop, a ribbon; one still fresh.
    for (x, y, z, lean), look, card in (((cx - 0.45, 0.66, cz - 1.12, 0.3), "paint_green", "paint_red"), ((cx + 0.42, 0.62, cz - 1.16, 0.36), "goods_green", "paint_cream"), ((cx + 0.05, 0.64, cz + 1.14, -0.3), "rope_tan", "paint_navy")):
        s = -1 if lean > 0 else 1
        for i in range(22):
            t = 2 * PI * i / 22 + rng.uniform(-0.1, 0.1)
            r = 0.21 + rng.uniform(-0.035, 0.035)
            p = (x + r * math.cos(t), y + r * math.sin(t) * 0.94, z - s * r * math.sin(t) * abs(lean))
            q = (p[0] + 0.07 * math.cos(t + 0.9), p[1] + 0.07 * math.sin(t + 0.9), p[2] + s * 0.045)
            PARTS.append({"kind": "hull", "look": look if i % 5 else card, "detail": True, "points": [p, q, (p[0] + 0.03 * math.sin(t), p[1] - 0.03 * math.cos(t), p[2] + s * 0.035), (p[0], p[1], p[2] + s * 0.03)]})
        PARTS.append({"kind": "hull", "look": card, "detail": True, "points": [(x + u, y + v, z + s * 0.05 - s * v * abs(lean)) for u, v in ((-0.09, -0.12), (0.05, -0.2), (0.13, -0.12), (-0.02, -0.03))] + [(x, y - 0.1, z + s * 0.035)]})


def fisherman(x, y, z):
    """Granite, a little over life size, facing the sea (north)."""
    n = 14

    def loft(rings, look, levels=1, twist=0.0):
        verts = [(x + cx + rx * math.cos(2 * PI * k / n), y + h, z + cz + rz * math.sin(2 * PI * k / n)) for h, rx, rz, cx, cz in rings for k in range(n)]
        faces = [(r * n + k, (r + 1) * n + k, (r + 1) * n + (k + 1) % n, r * n + (k + 1) % n) for r in range(len(rings) - 1) for k in range(n)]
        faces += [tuple(range(n)), tuple(range((len(rings) - 1) * n + n - 1, (len(rings) - 1) * n - 1, -1))]
        PARTS.append({"kind": "smooth", "look": look, "verts": verts, "faces": faces, "levels": levels})

    look = STONE
    for s in (-1, 1):  # sea boots, one forward
        dz = -0.1 if s > 0 else 0.07
        loft([(0.0, 0.1, 0.17, s * 0.13, dz - 0.05), (0.09, 0.1, 0.16, s * 0.13, dz - 0.04), (0.17, 0.08, 0.1, s * 0.13, dz + 0.02), (0.45, 0.095, 0.105, s * 0.125, dz * 0.7), (0.52, 0.105, 0.115, s * 0.125, dz * 0.6)], look)
    # The oilskin coat, flared and blown back a little by the wind off the water.
    loft([(0.36, 0.33, 0.25, 0.0, 0.06), (0.4, 0.335, 0.26, 0.0, 0.06), (0.75, 0.27, 0.21, 0.0, 0.03), (1.05, 0.24, 0.18, 0.0, 0.0), (1.3, 0.265, 0.19, 0.0, -0.01), (1.48, 0.27, 0.175, 0.0, 0.0), (1.57, 0.2, 0.14, 0.0, 0.0), (1.63, 0.095, 0.095, 0.0, -0.01)], look)
    loft([(1.6, 0.075, 0.08, 0.0, -0.02), (1.68, 0.09, 0.105, 0.0, -0.04), (1.77, 0.1, 0.12, 0.0, -0.04), (1.88, 0.095, 0.115, 0.0, -0.03), (1.93, 0.05, 0.06, 0.0, -0.02)], look)
    PARTS.append({"kind": "hull", "look": look, "points": [(x + u, y + h, z + d) for u, h, d in ((-0.02, 1.81, -0.15), (0.02, 1.81, -0.15), (-0.026, 1.745, -0.18), (0.026, 1.745, -0.18), (0.0, 1.73, -0.15))]})
    loft([(1.62, 0.06, 0.05, 0.0, -0.12), (1.7, 0.09, 0.08, 0.0, -0.09), (1.74, 0.08, 0.06, 0.0, -0.09)], look)  # his beard
    # The sou'wester: a brim long at the back.
    loft([(1.835, 0.17, 0.225, 0.0, 0.05), (1.86, 0.175, 0.23, 0.0, 0.045), (1.875, 0.118, 0.14, 0.0, -0.02), (1.97, 0.1, 0.115, 0.0, -0.02), (2.02, 0.045, 0.05, 0.0, -0.02)], look)
    # Arms: the right hand up at the line on his shoulder, the left hanging, a coil in it.
    for pts, r in (([(0.25, 1.46, 0.0), (0.37, 1.2, 0.02), (0.27, 1.14, -0.2), (0.17, 1.33, -0.24)], 0.075), ([(-0.25, 1.46, 0.0), (-0.36, 1.18, 0.05), (-0.35, 0.88, -0.05)], 0.075)):
        tube([(x + a, y + b, z + c) for a, b, c in pts], r, look, sides=9, detail=False)
    for a, b, c in ((0.16, 1.36, -0.25), (-0.35, 0.83, -0.07)):
        PARTS.append({"kind": "hull", "look": look, "points": [(x + a + 0.055 * sx, y + b + 0.065 * sy, z + c + 0.05 * sz) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]})
    tube([(x + a, y + b, z + c) for a, b, c in ((0.16, 1.2, -0.25), (0.16, 1.38, -0.27), (0.15, 1.56, -0.08), (0.14, 1.55, 0.1), (0.05, 1.2, 0.24), (0.0, 0.7, 0.3))], 0.028, look, sides=7, detail=False)
    for k in range(3):
        ring(lambda p: p, (x - 0.35 + 0.03 * (k - 1), y + 0.62 - 0.01 * k, z - 0.07), 0.19 - 0.012 * k, "x", 0.02, look, n=14, detail=False)


# --- Vehicles ------------------------------------------------------------------------------
def vehicles():
    """The fishmonger's van, two tyres down where it was left."""
    from .van import pryde_van
    x, z, yaw = -31.0, 23.9, -PI / 2 - 0.1
    pryde_van(x, z, yaw)
    oriented(x, z, 1.0, 2.4, yaw, STREET, 2.3)
    stain(-30.6, 23.8, 0.75, "setts", False, color=OIL, w=0.7, rough=0.4, seed=5)


def balk(at, axis, a0, a1, u0, u1, y0, y1, tone, seed):
    """A squared balk along local `axis`: each side in long strips a shade
    apart (its grain), its ends darker and checked."""
    from .van import wound
    rng = random.Random(seed)
    put = (lambda a, y, u: (u, y, a)) if axis == "z" else (lambda a, y, u: (a, y, u))
    verts, faces, mix = [], [], []
    mid = put((a0 + a1) / 2, (y0 + y1) / 2, (u0 + u1) / 2)

    def quad(q, k, face):
        o = len(verts)
        verts.extend(q)
        mix.extend([(*(c * k for c in tone), 0.93, 1.25)] * 4)
        faces.extend(wound(verts, [(o, o + 1, o + 2, o + 3)], lambda m: face))

    cuts = [0.0, rng.uniform(0.2, 0.34), rng.uniform(0.42, 0.6), rng.uniform(0.7, 0.85), 1.0]
    for p, q in zip(cuts, cuts[1:]):
        for y, s in ((y0, -1), (y1, 1)):
            if s > 0:
                quad([put(a, y, u0 + (u1 - u0) * t) for a, t in ((a0, p), (a1, p), (a1, q), (a0, q))], rng.uniform(0.8, 1.25), (0.0, s, 0.0))
        for u, s in ((u0, -1), (u1, 1)):
            f = tuple(e - g for e, g in zip(put(mid[2] if axis == "z" else mid[0], mid[1], u), mid))
            quad([put(a, y0 + (y1 - y0) * t, u) for a, t in ((a0, p), (a1, p), (a1, q), (a0, q))], rng.uniform(0.72, 1.3), f)
        for a in (a0, a1):
            f = tuple(e - g for e, g in zip(put(a, mid[1], (u0 + u1) / 2), mid))
            quad([put(a, y, u0 + (u1 - u0) * t) for y, t in ((y0, p), (y1, p), (y1, q), (y0, q))], rng.uniform(0.4, 0.75), f)
    PARTS.append({"kind": "shaded", "look": "timber_painted_grey", "verts": [at(q) for q in verts], "faces": faces, "mix": mix})


def crib():
    """What holds the chandler's front up since the shell: a crib of railway
    sleepers packed with its own broken brick, and two raking shores off it to
    a wall plate."""
    x, z, yaw, h = -7.1, 25.25, PI / 2 + 0.03, 2.3
    hw, hl = 0.95, 1.7
    from .hard import beam
    at, rng = Local(x, STREET, z, yaw), random.Random(12)
    oriented(x, z, hw, hl, yaw, STREET, h, surface="wood")
    n, c = 10, 0.225
    at.box(-hw + 0.2, hw - 0.2, 0.0, h - 0.12, -hl + 0.2, hl - 0.2, "crater_rubble")
    for k in range(n):
        y = 0.01 + k * c
        for q in ((-0.8, 0.0, 0.8) if k % 2 == 0 else (-1.5, -0.75, 0.0, 0.75, 1.5)):
            if q == 0.0 and k % 2 == 0 and k < n - 2:
                continue  # inside the packing
            j, e0, e1, w = rng.uniform(-0.02, 0.02), rng.uniform(-0.09, 0.02), rng.uniform(-0.02, 0.09), rng.uniform(0.115, 0.13)
            tone = rng.choice(((0.36, 0.32, 0.28), (0.44, 0.41, 0.37), (0.5, 0.48, 0.44), (0.29, 0.255, 0.225)))
            if k % 2 == 0:
                balk(at, "z", -hl + e0 * 0.5, hl + e1 * 0.5, q + j - w, q + j + w, y, y + c - 0.006, tone, k * 10 + round(q * 4))
            else:
                balk(at, "x", -hw + e0 * 0.5, hw + e1 * 0.5, q + j - w, q + j + w, y, y + c - 0.006, tone, k * 10 + round(q * 4))
    # Brick showing between the timbers, whole ones laid in dry.
    for s in (-1, 1):
        for k in range(1, n, 2):
            for p in (-1.12, -0.38, 0.38, 1.12):
                for i in range(2):
                    u, y = p - 0.12 + 0.235 * i + rng.uniform(-0.01, 0.01), 0.01 + k * c + 0.075 * 0
                    for r in range(3):
                        if rng.random() < 0.85:
                            d = rng.uniform(0.03, 0.09)
                            at.box(*sorted((s * (hw - d), s * (hw - 0.3))), y + 0.073 * r, y + 0.073 * r + 0.066, u - 0.108, u + 0.108, "brick_warehouse")
    # Sole plate, shores, folding wedges, the wall piece and its needle.
    at.hull([(u, y, p) for u in (-0.55, -0.2) for y in (h - 0.02, h + 0.08) for p in (-1.65, 1.65)], OLD)
    for px, top in ((-8.35, 6.15), (-5.95, 5.75)):
        beam((px, h + 0.06, 25.62), (px, top, 24.2), 0.2, 0.2, OLD)
        beam((px, h + 0.06, 25.5), (px, top - 1.55, 24.2), 0.16, 0.16, OLD)
        deco(px - 0.14, px + 0.14, 3.95, top + 0.5, 24.0, 24.1, OLD)
        deco(px - 0.1, px + 0.1, top - 0.02, top + 0.14, 24.08, 24.32, TAR)
        PARTS.append({"kind": "hull", "look": TAR, "points": [(px + u, y, q) for u in (-0.16, 0.16) for y, q in ((h + 0.08, 25.95), (h + 0.08, 25.6), (h + 0.24, 25.95))]})
    # Two iron dogs and a hurricane lamp hung on the corner for the night.
    for p in (-1.2, 0.9):
        tube([at(q) for q in ((hw + 0.02, 0.6, p), (hw + 0.045, 0.6, p), (hw + 0.045, 0.95, p + 0.1), (hw + 0.02, 0.95, p + 0.1))], 0.012, "rust_heavy", sides=5)


def kiln_wood():
    """Oak and alder for Harker's kilns, tipped here when the lorry could get
    no further and stacked where it lay, under old roofing sheets."""
    from .van import wound
    x, z, yaw, h = 31.2, 23.3, PI / 2 + 0.15, 2.2
    hw, hl = 1.0, 2.4
    at, rng = Local(x, STREET, z, yaw), random.Random(71)
    oriented(x, z, hw, hl, yaw, STREET, h, surface="wood")
    at.box(-hw + 0.2, hw - 0.2, 0.0, 1.9, -hl + 0.12, hl - 0.12, "paint_black")
    n = 7
    for s in (-1, 1):
        verts, faces, mix, caps, pale, ends = [], [], [], [], [], []
        row, y = 0, 0.1
        while y < 1.95:
            p = -hl + 0.13 + (0.115 if row % 2 else 0.0)
            while p < hl - 0.1:
                r = rng.uniform(0.098, 0.128)
                d, tone, split = hw + rng.uniform(-0.09, 0.03), rng.random(), rng.random() < 0.4
                turn, cy = rng.uniform(0, 2 * PI), y + rng.uniform(-0.012, 0.012)
                sweep = [PI * k / (n - 1) for k in range(n)] if split else [2 * PI * k / n for k in range(n)]
                ring = [(r * q * math.cos(turn + t), r * q * math.sin(turn + t)) for t in sweep for q in (rng.uniform(0.92, 1.05),)]
                o = len(verts)
                for e in (d, d - 0.5):
                    verts += [(s * e, cy + v, p + u) for u, v in ring]
                    mix += [(0.2, 0.17, 0.13, 0.35 + 0.4 * tone, 1.1) for _ in ring]
                m = (s * d, cy, p)
                faces += wound(verts, [(o + k, o + (k + 1) % n, o + n + (k + 1) % n, o + n + k) for k in range(n)], lambda q, m=m: (0.0, q[1] - m[1], q[2] - m[2]))
                o = len(caps)
                caps += [(s * d, cy + v, p + u) for u, v in ring] + [(s * (d + 0.004), cy, p)]
                wood = (0.74, 0.65, 0.52) if tone > 0.55 else (0.62, 0.55, 0.46) if tone > 0.2 else (0.5, 0.48, 0.44)
                pale += [(*(0.76 * q for q in wood), 0.94, 1.3)] * n + [(*(0.95 * q for q in wood), 0.94, 1.3)]
                faces2 = wound(caps, [(o + k, o + (k + 1) % n, o + n) for k in range(n)], lambda q: (s, 0.0, 0.0))  # noqa: B023
                ends += faces2
                p += 0.232
            y += 0.2
            row += 1
        PARTS.append({"kind": "shaded", "look": OLD, "verts": [at(v) for v in verts], "faces": faces, "mix": mix, "smooth": True})
        PARTS.append({"kind": "shaded", "look": "timber_painted_cream", "verts": [at(v) for v in caps], "faces": ends, "mix": pale})
    # Stakes at the ends, logs laid across to bind it, wire between them.
    for e in (-1, 1):
        for u in (-0.75, 0.0, 0.75):
            at.hull([(u + a, y, e * (hl - 0.02) + b) for a in (-0.05, 0.05) for b in (-0.05, 0.05) for y in (0.0, 2.02 + 0.1 * abs(u))], OLD)
        for k in range(9):
            y = 0.12 + k * 0.215
            tube([at((-hw + rng.uniform(0.0, 0.1), y, e * (hl - 0.16))), at((hw - rng.uniform(0.0, 0.1), y, e * (hl - 0.16)))], 0.108, OLD, sides=7, detail=False)
    # Four sheets of old roofing, lapped, held with setts and a rope.
    for i in range(4):
        a, b = -hl - 0.1 + i * 1.23, -hl + 1.22 + i * 1.23
        t = rng.uniform(-0.03, 0.03)
        at.hull([(u, y + 0.012 * (i % 2) + t * (u > 0) + e, p) for u, y in ((-hw - 0.12, 1.99), (hw + 0.12, 2.12)) for p in (a, min(b, hl + 0.12)) for e in (0.0, 0.018)], "corrugated_rusty")
    for u, p in ((-0.7, -1.9), (0.5, -1.4), (-0.6, -0.5), (0.65, 0.3), (-0.75, 0.9), (0.4, 1.9), (-0.5, 2.0)):
        y = 2.07 + 0.056 * u
        at.hull([(u + a, y + d, p + b) for a in (-0.09, 0.09) for b in (-0.07, 0.07) for d in (-0.01, 0.1)], GRANITE)
    for p in (-0.95, 1.4):
        tube([at(q) for q in ((-hw - 0.05, 0.5, p), (-hw - 0.14, 1.99, p), (0.0, 2.085, p), (hw + 0.14, 2.14, p), (hw + 0.06, 0.6, p))], 0.014, "rope_tan", sides=5)
    for i in range(14):  # bark and splinters underfoot
        at.box(*(lambda u, v: (u, u + rng.uniform(0.05, 0.16)))(rng.uniform(-1.4, 1.2), 0), 0.0, 0.02, *(lambda v: (v, v + rng.uniform(0.02, 0.05)))(rng.choice((-1, 1)) * rng.uniform(0.2, 2.3)), OLD, True)


# --- Work going on ----------------------------------------------------------------------------
def skip():
    """The skip under the corner house, half full of its ceilings, and the
    chute from the first-floor window that fills it."""
    x0, x1, z0, z1, h = -19.0, -16.8, 23.2, 26.0, 1.25
    blocker(x0, x1, STREET, h, z0, z1)
    look = "paint_yellow"
    for pts in ([(x0 + 0.28, 0.14, z) for z in (z0 + 0.15, z1 - 0.3)] + [(x0, h, z) for z in (z0, z1)] + [(x0 + 0.32, 0.14, z) for z in (z0 + 0.15, z1 - 0.3)] + [(x0 + 0.04, h, z) for z in (z0, z1)],
                [(x1 - 0.28, 0.14, z) for z in (z0 + 0.15, z1 - 0.3)] + [(x1, h, z) for z in (z0, z1)] + [(x1 - 0.32, 0.14, z) for z in (z0 + 0.15, z1 - 0.3)] + [(x1 - 0.04, h, z) for z in (z0, z1)]):
        PARTS.append({"kind": "hull", "look": look, "points": pts})
    for za, zb, s in ((z0 + 0.35, z0, 1), (z1 - 0.35, z1 - 0.03, -1)):
        PARTS.append({"kind": "hull", "look": look, "points": [(x, y, z + d) for x in (x0 + 0.05, x1 - 0.05) for y, z in ((0.14, za), (h, zb)) for d in (0.0, 0.04 * s)]})
    deco(x0 + 0.28, x1 - 0.28, 0.1, 0.18, z0 + 0.3, z1 - 0.3, IRON)
    for x in (x0 + 0.45, x1 - 0.55):
        deco(x, x + 0.1, 0.0, 0.12, z0 + 0.3, z1 - 0.3, IRON)
    for a, b in (((x0 - 0.02, h, z0), (x0 - 0.02, h, z1)), ((x1 + 0.02, h, z0), (x1 + 0.02, h, z1)), ((x0, h, z0), (x1, h, z0)), ((x0, h, z1 - 0.02), (x1, h, z1 - 0.02))):
        tube([a, b], 0.045, look, sides=6, detail=False)
    for x, s in ((x0 + 0.1, -1), (x1 - 0.1, 1)):  # ribs and lifting lugs
        for z in (z0 + 0.75, z0 + 1.4, z0 + 2.05):
            PARTS.append({"kind": "hull", "look": look, "points": [(x + s * (0.12 - 0.27 * (1 - t)) + s * d, 0.16 + 1.05 * t, z + u) for t in (0.0, 1.0) for d in (-0.02, 0.05) for u in (-0.04, 0.04)]})
        tube([(x + s * 0.02, 0.8, z0 + 1.08), (x + s * 0.14, 0.8, z0 + 1.08)], 0.05, IRON, sides=8)
    w = Face("x", z0 + 0.18, -1)
    w.text("NORTH  QUAY  SKIPS", (x0 + x1) / 2, 0.68, 0.05, 0.17, "paint_black", depth=0.0)
    # What came down the chute: a mound of plaster and lath, joists, a door, a mattress.
    from .hard import beam
    rng = random.Random(26)
    mid = (x0 + x1) / 2
    deco(x0 + 0.12, x1 - 0.12, 0.86, 0.9, z0 + 0.14, z1 - 0.14, "crater_rubble", faces="top")
    rubble(mid + 0.1, z1 - 1.0, 0.72, 0.5, look="brick_cream", seed=5, base=0.88, collide=False, chunks=40)
    # Joists stand on the skip's floor and lean out over its rim, clear of the sides.
    for k, (xa, xb, zb, over) in enumerate(((-0.72, -0.5, 0.15, 0.55), (-0.5, -0.62, 0.0, 0.8), (-0.28, -0.2, 0.2, 0.4), (-0.05, 0.12, 0.05, 0.95), (0.2, 0.3, 0.2, 0.5), (0.62, 0.55, 0.0, 0.7))):
        p, q = (mid + xa, 0.95, z0 + 1.7 + 0.1 * (k % 3)), (mid + xb, h + 0.1 + 0.03 * k, z0 + zb)
        q = tuple(e + (e - g) * over / 1.8 for g, e in zip(p, q))
        beam(p, q, 0.05, 0.13, OLD if k % 3 else WHITE)
    # A panelled door thrown in last, on top of the lot.
    d = Local(mid + 0.35, 1.32, z0 + 1.05, 0.5)
    d.hull([(u, 0.28 * (u + 0.36) + 0.06 * v + e, v) for u in (-0.36, 0.36) for v in (-0.75, 0.85) for e in (0.0, 0.04)], "timber_painted_green")
    # The chute: tapered drums hung in one another on chains, from the window's sill.
    top, foot = (-16.9, 3.95, 25.86), (-17.65, 1.75, 25.2)
    n = 5
    for i in range(n):
        t0, t1 = i / n, (i + 1.18) / n
        a, b = ([p + (q - p) * t for p, q in zip(top, foot)] for t in (t0, t1))
        pts = [(c[0] + r * math.cos(PI * k / 7), c[1] + 0.25 * r * math.cos(PI * k / 7), c[2] + r * math.sin(PI * k / 7)) for c, r in ((a, 0.3), (b, 0.22)) for k in range(14)]
        PARTS.append({"kind": "hull", "look": "bin_red" if i % 2 else "paint_orange", "points": pts})
    for s in (-1, 1):
        tube([(-16.9 + s * 0.34, 4.0, 25.95), (-17.65 + s * 0.27, 1.9, 25.25)], 0.012, "steel_galv", sides=4)
    deco(-17.5, -16.3, 3.62, 3.7, 25.72, 26.0, OLD)


def creel_stack():
    """Creels drying in the net yard, three high, their ropes coiled on top."""
    x0, x1, z0, z1 = -14.5, -12.8, 15.0, 17.0
    blocker(x0, x1, STREET, 1.1, z0, z1, surface="wood")
    rng = random.Random(15)
    k = 0
    for lvl in range(3):
        for i in range(3):
            for j in range(4):
                if lvl == 2 and (i + j) % 4 == 1:
                    continue
                creel(x0 + 0.29 + i * 0.56, lvl * 0.37, z0 + 0.27 + j * 0.49, PI / 2 + rng.uniform(-0.08, 0.08), seed=k, plain=not (i == 0 or j == 3 or (lvl == 2 and i == 2)))
                k += 1
    at = lambda p: p  # noqa: E731
    for r in range(4):
        ring(at, (x0 + 0.85, 1.12 + 0.02 * r, z0 + 0.8), 0.2 - 0.015 * r, "y", 0.013, "rope_tan", sides=4)


def crate_stacks():
    """Fish boxes: a stack waiting at the lane's end, another by the sail loft."""
    for x0, x1, z0, z1, seed in ((-40.8, -39.4, 20.4, 22.4, 1), (37.5, 39.5, 20.5, 22.0, 2)):
        blocker(x0, x1, STREET, 1.1, z0, z1, surface="wood")
        rng = random.Random(seed)
        at = Local((x0 + x1) / 2, STREET, (z0 + z1) / 2, 0.0)
        hx, hz = (x1 - x0) / 2, (z1 - z0) / 2
        nx, nz = max(1, int(2 * hx / 0.68)), int(2 * hz / 0.46)
        for i in range(nx):
            for j in range(nz):
                for k in range(5 if (i + j + seed) % 4 else 4):
                    look = OLD if rng.random() < 0.7 else rng.choice(("timber_painted_blue", "timber_painted_green", "timber_painted_white"))
                    fish_box(at, -hx + 2 * hx * (i + 0.5) / nx + rng.uniform(-0.02, 0.02), k * 0.21, -hz + 2 * hz * (j + 0.5) / nz + rng.uniform(-0.015, 0.015), "x", look, full=k == 3 and rng.random() < 0.3)


def tea_stall():
    """The mission's tea stall under the bank: a trestle, a striped canvas, an
    urn on a gas ring. It opens at six for whoever is about."""
    x0, x1, z0, z1 = 9.0, 11.2, 31.7, 32.45
    y = WALK
    blocker(x0, x1, y, y + 0.95, z0, z1, surface="wood")
    for i in range(4):
        deco(x0, x1, y + 0.9, y + 0.94, z0 + i * 0.19, z0 + i * 0.19 + 0.18, OLD)
    deco(x0 + 0.05, x1 - 0.05, y + 0.12, y + 0.88, z0 + 0.02, z0 + 0.04, "timber_painted_blue")
    for x in (x0 + 0.06, x1 - 0.06):
        for z, h in ((z0 - 0.02, 2.05), (z1 + 0.35, 2.45)):
            tube([(x, y, z), (x, y + h, z)], 0.022, "steel_galv", sides=6, detail=False)
    n = 10
    for i in range(n):  # the canvas, sagging between the poles, its scallops over the counter
        a, b = x0 - 0.12 + (x1 - x0 + 0.24) * i / n, x0 - 0.12 + (x1 - x0 + 0.24) * (i + 1) / n
        sag = [-0.09 * math.sin(PI * (q - x0 + 0.12) / (x1 - x0 + 0.24)) for q in (a, b)]
        look = "paint_red" if i % 2 else "paint_cream"
        PARTS.append({"kind": "hull", "look": look, "points": [(q, y + h + s * k + d, z) for q, s in zip((a, b), sag) for z, h, k in ((z0 - 0.3, 2.0, 0.6), (z1 + 0.42, 2.48, 1.0)) for d in (0.0, 0.012)]})
        PARTS.append({"kind": "hull", "look": look, "points": [(q, y + h + s * 0.6, z0 - 0.3 - e) for q, s in zip((a, b), sag) for h, e in ((2.01, 0.0), (1.84, 0.015))] + [((a + b) / 2, y + 1.78 + sag[0] * 0.6, z0 - 0.31)]})
    f = Face("x", z0 + 0.02, -1)
    f.text("TEA  &  A  WAD", 10.1, y + 0.45, 0.014, 0.24, "paint_cream", depth=0.0)
    cyl(9.45, y + 0.94, y + 1.42, z0 + 0.4, 0.15, "steel_galv", sides=16)  # the urn
    PARTS.append({"kind": "hull", "look": "steel_galv", "points": [(9.45 + r * math.cos(PI * k / 6), y + h, z0 + 0.4 + r * math.sin(PI * k / 6)) for r, h in ((0.155, 1.42), (0.03, 1.5)) for k in range(12)]})
    tube([(9.45, y + 1.02, z0 + 0.26), (9.45, y + 1.02, z0 + 0.19), (9.45, y + 0.98, z0 + 0.19)], 0.012, "paint_yellow", sides=6)
    for i, (x, z) in enumerate(((9.8, 0.2), (9.9, 0.24), (9.86, 0.34), (10.0, 0.18), (10.45, 0.3))):  # mugs
        cyl(x, y + 0.94, y + 1.03, z0 + z, 0.038, ("paint_cream", "paint_white", "paint_blue", "paint_cream", "paint_white")[i], sides=10, detail=True)
    deco(10.6, 11.0, y + 0.94, y + 1.06, z0 + 0.15, z0 + 0.42, "steel_galv", detail=True)
    for i in range(4):
        PARTS.append({"kind": "hull", "look": "rope_tan", "detail": True, "points": [(10.66 + i * 0.09 + 0.035 * math.cos(t), y + h, z0 + 0.28 + 0.09 * math.sin(t)) for t in [PI * k / 3 for k in range(6)] for h in (1.05, 1.11)]})
    # A hurricane lamp hung under the canvas, lit.
    tube([(10.2, y + 1.62, z0 + 0.1), (10.2, y + 1.78, z0 + 0.1)], 0.045, "lamp_warm", sides=8)
    tube([(10.2, y + 1.56, z0 + 0.1), (10.2, y + 1.62, z0 + 0.1)], 0.07, "paint_green", sides=8)
    tube([(10.2, y + 1.78, z0 + 0.1), (10.2, y + 1.84, z0 + 0.1), (10.2, y + 2.1, z0 + 0.1)], 0.02, "paint_green", sides=6)
    light(10.2, y + 1.66, z0 - 0.02, 1.2, (1.0, 0.74, 0.42), 5.0, False, size=0.04)


def phone_box():
    """A telephone kiosk by the post office: red iron, small panes, a dome."""
    x0, x1, z0, z1, h = 12.0, 12.92, 31.95, 32.87, 2.45
    y = WALK
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    clip(x0, x1, y, y + h, z0, z1, "metal")
    red = "paint_red"
    deco(x0, x1, y, y + 0.16, z0, z1, "paint_black", bevel=0.01)
    deco(x0 - 0.02, x1 + 0.02, y + 2.05, y + 2.3, z0 - 0.02, z1 + 0.02, red, bevel=0.03)
    PARTS.append({"kind": "hull", "look": red, "points": [(cx + sx * r, y + q, cz + sz * r) for r, q in ((0.47, 2.3), (0.36, 2.44), (0.15, 2.5)) for sx in (-1, 1) for sz in (-1, 1)]})
    deco(x0 + 0.08, x1 - 0.08, y + 0.16, y + 2.05, z0 + 0.08, z1 - 0.08, "glass_dark")
    for sx in (x0, x1 - 0.1):
        for sz in (z0, z1 - 0.1):
            deco(sx, sx + 0.1, y + 0.16, y + 2.05, sz, sz + 0.1, red, bevel=0.012)
    for f, a in ((Face("x", z0, -1), x0), (Face("z", x0, -1), z0)):
        f.box(a + 0.1, a + 0.82, y + 0.16, y + 0.42, -0.06, -0.02, red)
        for k in range(8):
            q = y + 0.42 + 1.63 * k / 8
            f.box(a + 0.1, a + 0.82, q, q + 0.025, -0.07, -0.03, red)
        for u in (0.24, 0.66):
            f.box(a + u, a + u + 0.025, y + 0.42, y + 2.05, -0.07, -0.03, red)
        f.box(a + 0.14, a + 0.78, y + 2.1, y + 2.24, -0.02, 0.025, "paint_cream")
        f.text("TELEPHONE", a + 0.46, y + 2.125, 0.036, 0.11, "paint_black", depth=0.0, detail=True)


def post_box(x, z, y=WALK):
    """A pillar box."""
    for y0, y1, r, look in ((0.0, 0.18, 0.225, "paint_black"), (0.18, 1.32, 0.2, "paint_red"), (1.32, 1.4, 0.235, "paint_red")):
        cyl(x, y + y0, y + y1, z, r, look, sides=18)
    PARTS.append({"kind": "hull", "look": "paint_red", "points": [(x + r * math.cos(PI * k / 9), y + h, z + r * math.sin(PI * k / 9)) for r, h in ((0.23, 1.4), (0.13, 1.49)) for k in range(18)]})
    deco(x - 0.215, x - 0.19, y + 1.12, y + 1.17, z - 0.11, z + 0.11, "paint_black")
    deco(x - 0.21, x - 0.19, y + 0.74, y + 0.95, z - 0.07, z + 0.07, "paint_cream")
    clip(x - 0.2, x + 0.2, y, y + 1.45, z - 0.2, z + 0.2, "metal")


def barrow(x, z, yaw, y=STREET):
    """A two-wheeled fish barrow, tipped on its legs."""
    at = Local(x, y, z, yaw)
    for i in range(5):
        u = -0.36 + i * 0.18
        at.box(u - 0.08, u + 0.08, 0.5, 0.53, -0.75, 0.65, OLD)
    for s in (-1, 1):
        at.hull([(s * 0.4 + d, h + k, v) for d in (-0.03, 0.03) for k in (0.0, 0.07) for v, h in ((-0.8, 0.45), (1.35, 0.62))], "timber_painted_blue")
        ring(at, (s * 0.52, 0.32, -0.25), 0.3, "x", 0.025, "rust_heavy", n=16, detail=False)
        for k in range(4):
            t = PI * k / 4
            tube([at((s * 0.52, 0.32 + 0.29 * math.sin(t), -0.25 + 0.29 * math.cos(t))), at((s * 0.52, 0.32 - 0.29 * math.sin(t), -0.25 - 0.29 * math.cos(t)))], 0.012, "timber_painted_blue", sides=4)
        at.box(s * 0.38 - 0.025, s * 0.38 + 0.025, 0.0, 0.5, 0.5, 0.56, "timber_painted_blue")
    tube([at((-0.56, 0.32, -0.25)), at((0.56, 0.32, -0.25))], 0.02, "rust_heavy", sides=6)
    for k, (u, v) in enumerate(((-0.02, -0.35), (0.02, 0.15))):
        for q in range(2 - k):
            fish_box(at, u, 0.53 + q * 0.21, v, "x", OLD, full=q == 1 - k)
    oriented(x, z, 0.5, 0.78, yaw, y, y + 0.85, surface="wood")
    SIGHT.pop()


def lamps():
    lamp_post(-22.3, 20.2, WALK, on=True)
    lamp_post(-33.6, 25.25, WALK, lean=(0.05, -0.04), broken=True)
    lamp_post(-12.2, 31.75, HIGH, on=True)
    lamp_post(9.6, 25.25, WALK, lean=(0.02, 0.03))
    lamp_post(-0.2, 31.8, WALK, lean=(-0.03, -0.11), broken=True)
    lamp_post(33.3, 18.95, WALK, on=True)
    lamp_post(11.75, 25.95, WALK)


def clutter():
    bicycle(-33.0, 25.55, PI / 2 + 0.04, "paint_black", lean=-0.16, y=WALK, basket=True)
    bicycle(1.2, 24.42, PI / 2 - 0.05, "paint_green", lean=0.2, y=WALK)
    bicycle(27.75, 24.6, PI / 2 + 0.1, "paint_red", lean=-0.18, y=WALK)
    barrow(20.0, 24.35, PI / 2 + 0.25, HIGH)
    barrow(-22.6, 21.75, 0.3)


def surface():
    trench(-24.0, -17.4, 23.35, 23.95, 1)
    trench(-9.6, -3.2, 28.2, 28.85, 2)
    trench(5.8, 6.5, 25.6, 31.4, 3)
    trench(14.6, 24.0, 22.45, 22.95, 4)
    trench(29.4, 36.0, 20.0, 20.5, 5)
    trench(-39.9, -39.3, 11.4, 25.6, 6, "asphalt_broken")
    for x, z, a in ((-29.4, 24.86, "x"), (-20.4, 24.86, "x"), (-16.9, 20.72, "x"), (1.7, 25.72, "x"), (8.9, 25.72, "x"), (2.2, 31.25, "x"), (11.28, 29.4, "z"), (29.9, 23.9, "x"), (25.0, 19.36, "x"), (-12.2, 24.4, "z")):
        gully(x, z, a)


def stands():
    """Collision for what the dressing scene stands about (dressing_street.tscn)."""
    for x0, x1, y0, h, z0, z1, surface in (
            (0.6, 3.05, WALK, 0.8, 32.25, 32.9, "wood"),  # the bench under the burnt house
            (-26.2, -23.75, WALK, 0.8, 19.05, 19.65, "wood"),  # the bench by the hoist
            (20.75, 21.45, HIGH, 0.9, 24.25, 24.95, "wood"), (24.6, 25.3, 0.06, 0.9, 24.3, 25.0, "wood"),  # Harker's barrels
            (7.6, 8.2, WALK, 0.85, 32.2, 32.8, "metal"),  # the brazier by the tea stall
            (10.1, 10.85, STREET, 0.9, 11.2, 12.4, "metal"),  # the pub's bins
            (22.87, 23.73, WALK, 1.0, 18.15, 18.7, "wood"),  # fish boxes by the kiln
            (6.72, 7.18, WALK, 0.9, 32.3, 32.8, "wood"),  # the chair by the brazier
            (-10.75, -10.1, STREET, 0.9, 11.4, 12.6, "metal")):  # oil drums in the net yard
        clip(x0, x1, y0, y0 + h, z0, z1, surface, sight=False)


PIECES = (culvert, rails, surface, pavements, broken_main, end_house, net_store, fuel_point, brick_kiln, coal_store, bus_shelter,
          memorial, vehicles, crib, kiln_wood, skip, creel_stack, crate_stacks, tea_stall, phone_box, lamps, clutter, stands)


def build():
    for piece in PIECES:
        piece()
    post_box(12.62, 27.5)
