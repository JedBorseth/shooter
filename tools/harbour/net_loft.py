"""The net loft: the oldest and biggest warehouse of the harbour (1874), dark
brick on two storeys under a slate roof of two spans.

East, over the hard and the net yard, its working wall: four bays between
brick piers, loading doors one above the other under a hoist, a cart arch
bricked up long ago, the makers' painted sign, and the corner a shell sheared.
South, to Harbour Street, a crow-stepped gable with a boarded hoist housing
over the door. North, to Market Lane, two plain gables over slits. West, to the
forecourt, render, an annexe, and the corner of the roof that burnt.

Below: a fitters' and net store on flags, cast-iron columns, a dry floor a step
up. Above: one long timber loft under queen-post trusses, where nets are mended.
"""

from __future__ import annotations

import math
import random

from . import finish
from .containers import painted
from .kit import Block, Face, rubble
from .plan import (
    COLLIDERS, DAMP, DIRT, NET_LOFT, PARTS, PI, RUST, SIGHT, STREET, T, UPPER, WALK, WEED, Wall, band, blocker, clip, cyl, deco,
    lamp_light, light, prism, shaded, solid, _wound, stain, stair, streak, tube,
)
from .terrain import _noise

X0, X1, Z0, Z1 = NET_LOFT
EAVE = 7.7
VALLEY = -24.6
# The two roof spans: west eave, ridge, east eave, ridge height.
WEST = (X0, -28.8, VALLEY, 10.2)
EAST = (VALLEY, -19.8, X1, 10.8)
HOLE = (X0 + T, X0 + T + 2.3, 11.7, 16.81)  # the stairwell
SIDE = 0.8  # its rail stops short of the top: one steps off the last treads sideways too
WAY = (-19.0, -16.2)  # through the cross wall below
HATCH = (-28.4, -25.6)  # and what is handed through it
LOFT_WAYS = ((-29.4, -26.8), (-20.2, -17.6))  # and through the partition above
SPLIT = (9.3, 9.55)  # the cross wall
TRUSSES = (1.6, 5.4, 12.7, 16.2)
BLIND_S = ((-28.6, -27.3), (-26.2, -24.9))  # the ground floor's south windows, shuttered inside
DRY = 0.4  # the net store's floor, over the flags
BRICK, LIME, TIMBER, TAR = "brick_warehouse", "brick_painted", "timber_weathered", "timber_tarred"
STONE, IRON = "sandstone_trim", "steel_painted_dark"
SOOT = (0.05, 0.047, 0.043)


# --- Small helpers ----------------------------------------------------------------------
GRAIN = {TIMBER: (0.95, 0.60, 0.36), TAR: (0.30, 0.20, 0.13)}
# The blue planks' scan is the one timber whose boards run level: tinted back
# to bare wood it is what a beam is drawn in (the grey boards stand upright).


def solid8(pts, look, colour, detail=False):
    """A six-sided piece from its corners (e, s, t each 0 or 1) in vertex colour."""
    mid = tuple(sum(p[i] for p in pts) / 8 for i in range(3))
    verts, faces = [], []
    for quad in ((0, 1, 3, 2), (4, 5, 7, 6), (0, 1, 5, 4), (2, 3, 7, 6), (0, 2, 6, 4), (1, 3, 7, 5)):
        q = [pts[i] for i in quad]
        c = tuple(sum(p[i] for p in q) / 4 - mid[i] for i in range(3))
        k = len(verts)
        verts += q
        f = (k, k + 1, k + 2, k + 3)
        faces.append(f if _wound(verts, f, c) else tuple(reversed(f)))
    PARTS.append({"kind": "painted", "look": look, "verts": verts, "faces": faces, "colors": [(*colour, 1.15)] * 24, "smooth": False,
                  **({"detail": True} if detail else {})})


def grain(look, at):
    """A beam's own tone: no two baulks weathered the same."""
    f = 0.82 + 0.36 * _noise(at[0] * 1.7 + at[1] * 3.1, at[2] * 1.7, 8.0)
    return tuple(c * f for c in GRAIN[look])


def beam(a, b, w, h, look, detail=False, surface=None):
    """A squared timber or iron from a to b, `w` wide (level) and `h` deep."""
    d = [q - p for p, q in zip(a, b)]
    n = math.hypot(*d)
    d = [c / n for c in d]
    side = (d[2], 0.0, -d[0]) if abs(d[1]) < 0.98 else (1.0, 0.0, 0.0)
    m = math.hypot(*side)
    side = [c / m for c in side]
    up = (d[1] * side[2] - d[2] * side[1], d[2] * side[0] - d[0] * side[2], d[0] * side[1] - d[1] * side[0])
    pts = [tuple(e[i] + side[i] * s * w / 2 + up[i] * t * h / 2 for i in range(3))
           for e in (a, b) for s in (-1, 1) for t in (-1, 1)]
    if look in GRAIN and abs(d[1]) < 0.75:
        solid8(pts, "timber_painted_blue", grain(look, a), detail)
    else:
        PARTS.append({"kind": "hull", "look": look, "points": pts, **({"detail": True} if detail else {})})
    if surface:
        COLLIDERS.append(("convex", surface, pts))


def baulk(x0, x1, y0, y1, z0, z1, look=TIMBER, detail=False):
    """A level timber, its grain along it."""
    solid8([(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)], "timber_painted_blue", grain(look, (x0, y0, z0)), detail)


def hull(points, look, detail=False):
    PARTS.append({"kind": "hull", "look": look, "points": points, **({"detail": True} if detail else {})})


def seen_only(make):
    """Runs `make` and drops the collision it adds."""
    n, s = len(COLLIDERS), len(SIGHT)
    make()
    del COLLIDERS[n:], SIGHT[s:]


def lining(block, side, y0, y1, look, a0=None, a1=None, d=0.014, shut=()):
    """A room's own skin on a wall's inside: limewash, or boards. Its open
    ways stay open; blind windows are covered."""
    wall = block.walls[side]
    face = wall.t0 if wall.out > 0 else wall.t1
    t0, t1 = sorted((face, face - wall.out * d))
    skin = Wall(wall.axis, wall.a0 if a0 is None else a0, wall.a1 if a1 is None else a1, y0, y1, t0, t1, look, out=wall.out)
    skin.holes = [h for h in wall.holes if h[4]]
    seen_only(skin.emit)


def patch(face, a0, a1, y0, y1, d, look, colour, seed=0, ragged=0.0, step=0.3, wear=0.25, under="brick_warehouse"):
    """A thin patch on a wall in its own paint (vertex colours over `look`):
    newer brick, a faded sign's ground, lime render. With `ragged` it is lost
    from its edges a brick at a time, and `under` shows in the same plane: the
    wall itself, hidden behind the patch, bakes black."""
    rng = random.Random(seed)
    nx, ny = max(1, round((a1 - a0) / step)), max(1, round((y1 - y0) / (0.075 if ragged else step)))
    verts, cols = [], []
    for j in range(ny + 1):
        for i in range(nx + 1):
            a, y = a0 + (a1 - a0) * i / nx, y0 + (y1 - y0) * j / ny
            f = max(0.3, 1.0 - wear * _noise(a * 0.9 + seed, y * 1.3, 3.0) - wear * 0.6 * _noise(a * 3.1, y * 0.7 + seed, 5.0))
            verts.append(face.point(a, y, d))
            cols.append((*(c * f for c in colour), 1.0))
    faces, lost = [], []
    for j in range(ny):
        for i in range(nx):
            a, y = a0 + (a1 - a0) * (i + 0.5) / nx, y0 + (y1 - y0) * (j + 0.5) / ny
            deep = min(a - a0, a1 - a, y - y0, y1 - y) / 0.4
            n = 0.55 * _noise(a * 1.4 + seed, y * 1.6, 21.0) + 0.3 * _noise(a * 4.7, y * 5.3 + seed, 22.0) + 0.15 * rng.random()
            k = j * (nx + 1) + i
            (lost if ragged and n + 0.35 * deep < 0.2 + 0.6 * ragged else faces).append((k, k + 1, k + nx + 2, k + nx + 1))
    out = face.point(0, 0, 1)
    base = face.point(0, 0, 0)
    way = tuple(p - q for p, q in zip(out, base))
    painted(look, verts, faces, cols, way)
    if lost:
        painted(under, verts, lost, [(1.0, 1.0, 1.0, 1.0)] * len(verts), way)


def ghost(face, a0, a1, y0, y1, d):
    """The painted ground of an old wall sign, lost brick by brick from its
    edges and in runs."""
    verts, cols, faces = [], [], []
    rows = round((y1 - y0) / 0.075)
    for j in range(rows):
        y, a = y0 + 0.075 * j, a0 - (0.1125 if j % 2 else 0.0)
        while a < a1:
            b, m = a + 0.225, a + 0.1125
            n = 0.5 * _noise(m * 1.3, y * 1.1, 71.0) + 0.5 * _noise(m * 5.1, y * 6.0, 72.0)
            edge = min(m - a0, a1 - m, (y - y0) * 1.1, (y1 - y) * 1.3) / 0.45
            if edge * 0.8 - 0.1 + 1.7 * (n - 0.42) > 0:
                f = 0.72 + 0.4 * _noise(m * 0.8, y * 2.9, 73.0) - 0.12 * _noise(m * 9, y * 9, 74.0)
                k = len(verts)
                verts += [face.point(p, q, d) for p, q in ((a, y), (b, y), (b, y + 0.075), (a, y + 0.075))]
                cols += [(0.60 * f, 0.54 * f, 0.40 * f, 1.1)] * 4
                faces.append((k, k + 1, k + 2, k + 3))
            a = b
    p, q = face.point(0, 0, 0), face.point(0, 0, 1)
    painted(LIME, verts, faces, cols, tuple(v - u for u, v in zip(p, q)))


def cloth(rows, colour, wear=0.3, seed=0, both=False):
    """Canvas or wool over a grid of points, in its own faded colour."""
    n = len(rows[0])
    verts = [p for r in rows for p in r]
    cols = [(*(c * (1 - wear * _noise(p[0] * 3.1 + seed, p[2] * 3.1 + p[1] * 2.3, 81.0)) for c in colour), 1.2) for p in verts]
    faces = [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(len(rows) - 1) for i in range(n - 1)]
    for flip in ((False, True) if both else (False,)):
        PARTS.append({"kind": "painted", "look": "canvas_tan", "verts": verts, "faces": [tuple(reversed(q)) for q in faces] if flip else faces,
                      "colors": cols, "smooth": True})


def roll(x0, x1, y, z, r, colour, seed=0):
    """A bolt of canvas on its side, its end wound."""
    k = 12
    ring = lambda x, q: [(x, y - q * r * math.cos(2 * PI * i / k), z + q * r * math.sin(2 * PI * i / k)) for i in range(k + 1)]  # noqa: E731
    m = 3
    cloth([ring(x0 + (x1 - x0) * i / m, 1.0 + 0.05 * math.sin(i * 2.4 + seed)) for i in range(m, -1, -1)], colour, seed=seed)
    for x, order in ((x0, 1), (x1, -1)):
        cloth([ring(x + order * 0.01 * (j % 2), q) for j, q in enumerate((1.0, 0.7, 0.4, 0.05))][::order], tuple(c * 0.6 for c in colour), seed=seed)


def soot(block, side, a0, a1, y0, y1, w=0.9, seed=0, room=False, toward=1, look=BRICK, out=0.007):
    """Smoke up a wall: thick at the head and toward one end, broken by noise,
    gone where the wall is."""
    face, wall = (block.room if room else block.face)[side], block.walls[side]
    holes = [h for h in wall.holes if h[4] or not room]

    def lines(lo, hi, cuts):
        """Even steps, moved onto the edges of the openings."""
        cuts = sorted({round(c, 4) for c in cuts if lo + 0.02 < c < hi - 0.02} | {lo, hi})
        even = [lo + (hi - lo) * i / round((hi - lo) / 0.24) for i in range(round((hi - lo) / 0.24) + 1)]
        return sorted(cuts + [e for e in even if all(abs(e - c) > 0.1 for c in cuts)])

    aa, yy = lines(a0, a1, [c for h in holes for c in h[:2]]), lines(y0, y1, [c for h in holes for c in h[2:4]])
    nx, ny = len(aa) - 1, len(yy) - 1
    verts, mix = [], []
    for y in yy:
        for a in aa:
            u, v = (a - a0) / (a1 - a0), (y - y0) / (y1 - y0)
            t = u if toward > 0 else 1 - u
            n = 0.6 * _noise(a * 1.1 + seed, y * 0.7, 21.0) + 0.4 * _noise(a * 3.3, y * 1.9 + seed, 22.0)
            k = (0.25 + 0.95 * v) * (0.15 + 1.1 * t) + 1.1 * (n - 0.55)
            k *= min(1.0, v / 0.25) * min(1.0, t / 0.2)
            verts.append(face.point(a, y, out))
            mix.append((*SOOT, w * max(0.0, min(1.0, k)), 1.1))
    faces = []
    for j in range(ny):
        for i in range(nx):
            a, y = (aa[i] + aa[i + 1]) / 2, (yy[j] + yy[j + 1]) / 2
            if any(h[0] < a < h[1] and h[2] < y < h[3] for h in holes):
                continue
            k = j * (nx + 1) + i
            faces.append((k, k + 1, k + nx + 2, k + nx + 1))
    p, q = face.point(0, 0, 0), face.point(0, 0, 1)
    shaded(look, verts, faces, mix, tuple(b - a for a, b in zip(p, q)), False)


def bite(block, side, a0, a1, y0, y1, seed=0):
    """The outer leaf of a brick wall knocked away: one ragged outline, its
    edge stepping by headers and courses."""
    n = round((a1 - a0) / 0.1125)
    am, ym, ra, ry = (a0 + a1) / 2, (y0 + y1) / 2, (a1 - a0) / 2, (y1 - y0) / 2
    for i in range(n):
        u = ((i + 0.5) / n * 2 - 1)
        r = math.sqrt(max(0.0, 1 - u * u))
        tooth = 0.0375 * (i % 2)
        hi = ym + ry * r * (0.5 + 0.8 * _noise(u * 2.6 + seed, 1.0, 31.0)) + tooth
        lo = ym - ry * r * (0.5 + 0.8 * _noise(u * 2.6 + seed, 9.0, 32.0)) - tooth
        lo, hi = (round(v / 0.075) * 0.075 for v in (lo, hi))
        if hi - lo > 0.1:
            block.walls[side].holes.append((a0 + (a1 - a0) * i / n, a0 + (a1 - a0) * (i + 1) / n, lo, hi, False))


def net(a, b, drop, look="paint_teal", sag=0.3, seed=0, corks=7, foot=0.0, thick=0.004):
    """A net hung on a slack rope from a to b, `drop` deep, gathered here and
    there; `foot` metres of it lie on the floor side."""
    rng = random.Random(seed)
    length = math.dist(a, b)
    n, m = max(8, 2 * round(length / 0.36)), max(4, round(drop / 0.2))
    side = ((b[2] - a[2]) / length, (a[0] - b[0]) / length)
    phase = rng.uniform(0, 6)

    def at(t, q):
        y = a[1] + (b[1] - a[1]) * t - sag * 4 * t * (1 - t)
        deep = drop * (0.72 + 0.28 * _noise(t * length * 0.9 + seed, 0.5, 41.0) + 0.1 * math.sin(t * 9 + phase))
        w = 0.05 * math.sin(t * length * 5.2 + phase) * q + 0.07 * math.sin(q * 2.2 + t * 7) * q
        g = 0.05 * math.sin(t * length * 3.1 + phase) * q
        return (a[0] + (b[0] - a[0]) * t + side[0] * w + (b[0] - a[0]) / length * g, y - deep * q,
                a[2] + (b[2] - a[2]) * t + side[1] * w + (b[2] - a[2]) / length * g)

    tube([at(k / 12, 0.0) for k in range(13)], 0.013, "rope_tan", sides=5, detail=False)
    for k in range(n + 1):
        t = 0.03 + 0.94 * k / n
        tube([at(t, q / 3) for q in range(4)], thick, look, sides=3)
    for q in range(1, m + 1):
        tube([at(0.03 + 0.94 * k / (n // 2), q / m) for k in range(n // 2 + 1)], thick, look, sides=3)
    tube([at(0.03 + 0.94 * k / 14, 1.0) for k in range(15)], 0.009, "rope_tan", sides=4)
    for k in range(corks):
        p = at(0.06 + 0.88 * k / max(1, corks - 1), 0.02)
        cyl(p[0], p[1] - 0.055, p[1] + 0.05, p[2], 0.042, "boat_orange" if (k + seed) % 3 else "rope_tan", sides=8, detail=True)


def arched(block, side, a0, a1, y0, spring, rise, rings=1, h=0.23, open_to=None, n=12, stone=False):
    """An arched recess in a wall's outside, its head turned in brick (or with
    `stone` in voussoirs)."""
    wall, face = block.walls[side], block.face[side]
    half = (a1 - a0) / 2
    r = (half * half + rise * rise) / (2 * rise)
    for i in range(n):
        u = ((i + 0.5) / n * 2 - 1) * half
        top = spring + math.sqrt(max(0.0, r * r - u * u)) - (r - rise) + 0.03
        wall.holes.append((a0 + (a1 - a0) * i / n, a0 + (a1 - a0) * (i + 1) / n, y0, top, False))
    for k in range(rings):
        face.arch(a0 - k * 0.2, a1 + k * 0.2, spring + rise + k * (h + 0.01), rise=rise + k * 0.03, h=h,
                  look=STONE if stone else BRICK, d=0.022 + 0.01 * k)


def leaf(face, a0, a1, y0, y1, d, look=None, seed=0, hinge=0):
    """A ledged and braced door leaf: boards, ledges behind strap hinges, a
    missing or slipped board. `hinge` is the side its straps start from."""
    rng = random.Random(seed + round(a0 * 17))
    n = max(4, round((a1 - a0) / 0.15))
    for i in range(n):
        b0, b1 = a0 + (a1 - a0) * i / n, a0 + (a1 - a0) * (i + 1) / n
        drop = rng.uniform(0.0, 0.05) if rng.random() < 0.6 else rng.uniform(0.05, 0.16)
        d1 = d + 0.035 + rng.choice((0.0, 0.004, 0.007))
        if look:
            face.box(b0 + 0.004, b1 - 0.004, y0 + drop, y1, d, d1, look, detail=False)
        else:  # red lead worn into the grain
            f = rng.uniform(0.75, 1.05)
            solid8([face.point(a, y, dd) for a in (b0 + 0.004, b1 - 0.004) for y in (y0 + drop, y1) for dd in (d, d1)], TIMBER,
                   (0.98 * f, 0.36 * f, 0.27 * f))
    for y in (y0 + 0.32, y1 - 0.42):
        s0, s1 = (a0, a0 + (a1 - a0) * 0.8) if hinge <= 0 else (a1 - (a1 - a0) * 0.8, a1)
        face.box(s0, s1, y - 0.03, y + 0.03, d + 0.035, d + 0.052, "rust_heavy")


def round_plate(face, a, y, d=0.0, r=0.21):
    """A cast pattress plate on the end of a tie rod."""
    ring = [(math.cos(2 * PI * i / 14), math.sin(2 * PI * i / 14)) for i in range(14)]
    face.hull([(a + r * c * k, y + r * s * k, d + e) for k, e in ((1.0, 0.0), (1.0, 0.03), (0.75, 0.05)) for c, s in ring], IRON)
    face.box(a - 0.035, a + 0.035, y - 0.035, y + 0.035, d + 0.05, d + 0.11, "rust_heavy")


def cross_plate(face, a, y, d=0.0, r=0.34):
    for t in (0.7, -0.7):
        c, s = math.cos(t), math.sin(t)
        face.hull([(a + u * c * r - v * s * w, y + u * s * r + v * c * w, dd) for u, w in ((-1, 0.035), (0, 0.06), (1, 0.035))
                   for v in (-1, 1) for dd in (d, d + 0.03)], IRON)
    face.box(a - 0.04, a + 0.04, y - 0.04, y + 0.04, d + 0.02, d + 0.1, "rust_heavy")


def plinth(face, a0, a1, h, d, cuts=(), seed=0, look="kerb_stone"):
    """Rough granite blocks along a wall's foot, no two the same length."""
    rng = random.Random(seed)
    spans = [(a0, a1)]
    for c0, c1 in cuts:
        spans = [q for s0, s1 in spans for q in ((s0, min(s1, c0)), (max(s0, c1), s1)) if q[1] - q[0] > 0.05]
    for s0, s1 in spans:
        for y0, y1, back in ((STREET - 0.05, h * 0.55, 0.0), (h * 0.55, h, 0.012)):
            a = s0
            while a < s1 - 0.01:
                b = min(s1, a + rng.uniform(0.5, 1.15))
                if s1 - b < 0.3:
                    b = s1
                face.box(a + 0.004, b - 0.004, y0, y1 - 0.004, -0.02, d - back + rng.uniform(-0.008, 0.008), look, bevel=0.016,
                         detail=False)
                a = b


def flags(x0, x1, z0, z1, y=WALK, seed=0, look="quay_concrete", size=0.8, paths=()):
    """Stone flags in courses of differing width over a dark bed, rocked a
    little, each its own tone: scrubbed along `paths`, black with tar and damp
    away from them. Seen only: the floor's slab carries feet."""
    rng = random.Random(seed)
    deco(x0, x1, y - 0.06, y - 0.022, z0, z1, "crater_soil", faces="top")
    stones = {look: ([], [], []), "kerb_stone": ([], [], [])}
    z = z0
    while z < z1 - 0.01:
        w = rng.uniform(size * 0.75, size * 1.15)
        zb = z1 if z1 - (z + w) < size * 0.5 else z + w
        x = x0
        while x < x1 - 0.01:
            xb = x + rng.uniform(size * 0.7, size * 1.5)
            xb = x1 if x1 - xb < size * 0.5 else xb
            g = 0.007
            verts, cols, faces = stones[look if rng.random() < 0.8 else "kerb_stone"]
            tone, warm, k = rng.uniform(0.78, 1.0), rng.uniform(0.90, 1.0), len(verts)
            for px, pz in ((x + g, z + g), (xb - g, z + g), (xb - g, zb - g), (x + g, zb - g)):
                verts.append((px, y + rng.uniform(-0.013, 0.002), pz))
                run = max((math.exp(-((finish._near(px, pz, line) / 1.1) ** 2)) for line in paths), default=1.0)
                f = tone * (0.40 + 0.55 * run) * rng.uniform(0.92, 1.0)
                cols.append((f, f * (0.96 * warm + 0.04), f * warm * 0.94, 0.75 + 0.35 * run))
            faces.append((k, k + 1, k + 2, k + 3))
            x = xb
        z = zb
    for name, (verts, cols, faces) in stones.items():
        if faces:
            painted(name, verts, faces, cols, (0, 1, 0))


def pendant(x, y, z, top, energy=1.6, rng=8.0, lit=True):
    """An enamelled shade on a flex, and its light."""
    tube([(x, top, z), (x, y + 0.16, z)], 0.008, "paint_black", sides=4)
    ring = [(math.cos(2 * PI * i / 16), math.sin(2 * PI * i / 16)) for i in range(16)]
    hull([(x + c * r, y + h, z + s * r) for r, h in ((0.2, 0.0), (0.2, 0.015), (0.075, 0.12), (0.05, 0.17)) for c, s in ring],
         "timber_painted_green")
    cyl(x, y - 0.045, y, z, 0.035, "bulb" if lit else "glass_dark", sides=10, detail=True)
    if lit:
        lamp_light(x, y - 0.1, z, energy, rng, False)


def column(x, z, y0, y1, r=0.075):
    """A cast-iron column: base, bolted foot, shaft with its rings, bracketed cap."""
    clip(x - 0.11, x + 0.11, y0, y1, z - 0.11, z + 0.11, "metal")
    deco(x - 0.19, x + 0.19, y0 - 0.02, y0 + 0.05, z - 0.19, z + 0.19, "kerb_stone", bevel=0.01)
    for a, b, q in ((0.05, 0.12, 0.13), (0.12, 0.16, 0.1), (0.55, 0.59, 0.092), (y1 - y0 - 0.5, y1 - y0 - 0.45, 0.095),
                    (y1 - y0 - 0.12, y1 - y0 - 0.03, 0.13)):
        cyl(x, y0 + a, y0 + b, z, q, IRON, sides=14, detail=True)
    cyl(x, y0 + 0.05, y1 - 0.03, z, r, IRON, sides=14)
    deco(x - 0.17, x + 0.17, y1 - 0.03, y1, z - 0.3, z + 0.3, IRON)
    for s in (-1, 1):
        prism([(z + s * 0.07, y1 - 0.4), (z + s * 0.07, y1 - 0.03), (z + s * 0.28, y1 - 0.03)], "x", x - 0.015, x + 0.015, IRON)


# --- Outside ------------------------------------------------------------------------------
def east(b):
    """The wall that is the west side of the middle of the map; `a` is z."""
    f, w = b.face["E"], b.walls["E"]
    piers = (-1.62, 3.45, 8.65, 13.75, 18.62)
    for i, a in enumerate(piers):
        f.box(a - 0.33, a + 0.33, 0.0, 6.92, -0.01, 0.12, BRICK, detail=False)
        f.box(a - 0.36, a + 0.36, 0.0, 0.78, 0.0, 0.17, "kerb_stone", bevel=0.03, detail=False)
        f.box(a - 0.36, a + 0.36, 3.55, 3.72, 0.0, 0.15, STONE, bevel=0.012, detail=False)
    cuts = [(a - 0.36, a + 0.36) for a in piers]
    plinth(f, Z0, Z1, 0.62, 0.05, cuts + [(10.75, 13.25), (4.7, 7.3), (0.1, 2.4)], seed=3)
    f.course(Z0, Z1, 3.58, 0.11, 0.045, STONE, cuts=cuts + [(4.6, 7.4)])
    # Corbelled head: the piers run up into it.
    f.box(Z0, Z1, 6.92, 7.0, -0.01, 0.06, BRICK, detail=False)
    a = Z0 + 0.12
    while a < Z1 - 0.1:
        f.box(a, a + 0.11, 7.0, 7.16, -0.01, 0.09, BRICK)
        a += 0.24
    f.box(Z0, Z1, 7.16, 7.31, -0.01, 0.12, BRICK, detail=False)
    f.box(Z0 - 0.03, Z1 + 0.03, 7.31, 7.4, -0.01, 0.16, STONE, bevel=0.015, detail=False)
    f.box(Z0, Z1, 7.4, 7.6, -0.01, 0.1, BRICK, detail=False)
    f.gutter(Z0 - 0.1, Z1 + 0.1, 7.53, d=0.16)
    # Bay 1: a loft window over the cart arch, bricked up in newer brick.
    b.opening("E", 0.0, 1.6, 4.75, 6.3)
    f.arch(-0.05, 1.65, 6.72, rise=0.2, h=0.2)
    arched(b, "E", 0.1, 2.4, 0.0, 1.95, 0.75, rings=2)
    patch(f, 0.05, 2.45, 0.0, 2.8, -0.075, LIME, (0.27, 0.135, 0.10), seed=4, step=0.23, wear=0.4)
    f.box(0.75, 1.75, 0.95, 1.55, -0.08, -0.05, IRON)  # an air brick grille let into it
    for k in range(9):
        f.box(0.8 + k * 0.105, 0.84 + k * 0.105, 1.0, 1.5, -0.05, -0.035, "rust_heavy")
    f.box(0.02, 2.48, 0.0, 0.16, -0.1, 0.07, "kerb_stone", bevel=0.03)
    # Bay 2: loading doors one above the other, the hoist over them.
    a0, a1 = 4.85, 7.15
    arched(b, "E", a0, a1, WALK, 2.35, 0.5, rings=2, h=0.25)
    arched(b, "E", a0 + 0.2, a1 - 0.2, 3.92, 5.75, 0.42, rings=2)
    for y0, y1, x0, x1, seed in ((WALK, 2.86, a0, a1, 1), (3.92, 6.18, a0 + 0.2, a1 - 0.2, 2)):
        mid = (x0 + x1) / 2
        f.box(x0, x1, y0, y1, -0.3, -0.25, TAR, detail=False)
        leaf(f, x0 + 0.08, mid - 0.008, y0 + 0.03, y1, -0.24, seed=seed, hinge=-1)
        leaf(f, mid + 0.008, x1 - 0.08, y0 + 0.03, y1, -0.24, seed=seed + 5, hinge=1)
        for s in (x0, x1 - 0.09):
            f.box(s, s + 0.09, y0, y1 - 0.4, -0.25, -0.1, TIMBER, detail=False)
        f.tube([(mid - 0.12, y0 + 1.1, -0.17), (mid + 0.16, y0 + 1.1, -0.17)], 0.018, "rust_heavy", sides=8)
    f.box(a0 - 0.12, a1 + 0.12, STREET, WALK + 0.02, -0.3, 0.16, "kerb_stone", bevel=0.03, detail=False)
    baulk(X1 - 0.3, X1 + 0.26, 3.62, 3.92, a0 - 0.05, a1 + 0.05)  # the loft door's baulk
    for a in (a0 + 0.15, a1 - 0.15):
        f.hull([(a + s, y, d) for s in (-0.05, 0.05) for y, d in ((3.62, 0.0), (3.62, 0.22), (3.2, 0.0), (3.28, 0.05))], IRON)
        f.box(a - 0.04, a + 0.04, 3.9, 3.935, -0.1, 0.27, "rust_heavy")
    for a in (a0 + 0.3, a1 - 0.3):  # grab irons by the loft door
        f.tube([(a - 0.32 if a < 6 else a + 0.32, 4.55, 0.0), (a - 0.32 if a < 6 else a + 0.32, 4.55, 0.09),
                (a - 0.32 if a < 6 else a + 0.32, 5.1, 0.09), (a - 0.32 if a < 6 else a + 0.32, 5.1, 0.0)], 0.013, "rust_heavy", sides=6)
    hoist(f, 6.0, 6.72, 1.45, 3.35)
    # Bay 3: the way in, the makers' sign fading above it.
    b.door("E", 10.75, 13.25, h=2.3, frame=TIMBER, step="kerb_stone")
    f.arch(10.67, 13.33, 2.86, rise=0.32, h=0.26)
    f.arch(10.45, 13.55, 3.14, rise=0.34, h=0.2)
    f.box(10.61, 13.39, 2.45, 2.62, -0.02, 0.03, TIMBER, bevel=0.012)
    ghost(f, 8.95, 13.4, 3.95, 6.62, 0.006)
    for body, y, size in (("PASCOE BROS", 5.72, 0.6), ("NET & SAIL MAKERS", 5.12, 0.36), ("COTTON  HEMP  MANILA", 4.62, 0.25),
                          ("EST. 1874", 4.22, 0.22)):
        f.text(body, 11.2, y, 0.008, size, "timber_painted_navy", depth=0.002)
    b.window("E", 9.35, 10.35, 1.15, 2.45, lintel="arch", frame="timber_painted_white", panes=(2, 4))
    f.boards(9.32, 10.4, 1.35, 2.3, seed=21, d=0.03)
    # Bay 4: a loft window; the shell burst that sheared the wall's face.
    b.opening("E", 14.5, 16.0, 4.75, 6.3)
    f.arch(14.45, 16.05, 6.72, rise=0.2, h=0.2)
    bite(b, "E", 14.75, 18.15, 1.05, 3.75, seed=6)
    patch(f, 14.6, 18.3, 0.85, 4.0, -0.125, BRICK, (0.95, 0.78, 0.68), seed=9, step=0.14, wear=0.6)
    bite(b, "E", 16.9, 18.0, 5.0, 6.3, seed=14)
    patch(f, 16.7, 18.2, 4.7, 6.6, -0.11, BRICK, (0.9, 0.74, 0.65), seed=10, step=0.14, wear=0.6)
    rubble(X1 + 0.5, 17.95, 0.55, 0.26, seed=6, chunks=30)
    # Pipes, ties, water.
    f.downpipe(8.15, 0.05, 7.45, look="rust_heavy", d=0.075)
    f.downpipe(3.98, 0.05, 7.45, d=0.075)
    f.downpipe(18.12, 4.0, 7.45, look="rust_heavy", d=0.075)  # sheared off by the burst
    for a in piers[1:4]:
        round_plate(f, a, 3.3, 0.12)
    for a in (2.35, 9.6, 12.9, 16.6):
        cross_plate(f, a, 6.75 if a > 5 else 6.6)
    for a, y, wd, ln, seed in ((8.35, 3.4, 0.5, 2.6, 1), (3.9, 6.6, 0.4, 2.8, 2), (17.95, 6.6, 0.55, 2.7, 3), (5.05, 3.5, 0.3, 1.1, 4),
                               (6.95, 3.5, 0.3, 0.9, 5), (0.35, 4.6, 0.4, 1.6, 6), (15.6, 4.6, 0.35, 0.9, 7)):
        x, _, z = f.point(a, 0, 0)
        streak(x, y, z, f.yaw(), wd, ln, BRICK, False, color=RUST if seed in (1, 3, 4, 5) else DIRT, w=0.5, seed=seed, out=0.006)
    band((X1, 13.0), (X1, Z1), PI / 2, 0.62, 1.7, BRICK, False, color=WEED, w=0.5, fade=0.9, seed=1, out=0.005)
    band((X1, Z0), (X1, 4.7), PI / 2, 0.62, 1.5, BRICK, False, color=DAMP, w=0.4, fade=0.8, seed=2, out=0.005)
    band((X1, Z0), (X1, Z1), PI / 2, 6.1, 6.92, BRICK, False, color=DIRT, w=0.35, fade=0.05, seed=3, out=0.005)
    f.quoins(Z0, 1, 0.8, 6.9, seed=3)


def hoist(f, a, y, reach, hook):
    """An iron joist out of the wall at `y`, a trolley on it, block and chain to `hook`."""
    f.box(a - 0.075, a + 0.075, y - 0.012, y, -0.1, reach, IRON, detail=False)
    f.box(a - 0.075, a + 0.075, y - 0.2, y - 0.188, -0.1, reach, IRON, detail=False)
    f.box(a - 0.01, a + 0.01, y - 0.19, y - 0.01, -0.1, reach, IRON, detail=False)
    f.box(a - 0.2, a + 0.2, y - 0.3, y + 0.1, 0.0, 0.1, STONE, bevel=0.015)
    f.tube([(a, y - 0.75, 0.02), (a, y - 0.2, reach - 0.4)], 0.022, IRON, sides=6)
    d = reach - 0.22
    f.box(a - 0.1, a + 0.1, y - 0.31, y - 0.17, d - 0.09, d + 0.09, "rust_heavy")
    f.hull([(a + s * 0.045, y - 0.43 + 0.13 * math.sin(t), d + 0.13 * math.cos(t)) for s in (-1, 1)
            for t in (2 * PI * i / 12 for i in range(12))], IRON)
    f.tube([(a, y - 0.45, d + 0.1), (a, hook + 0.25, d)], 0.012, "rust_heavy", sides=5)
    f.tube([(a, y - 0.45, d - 0.1), (a, hook + 0.7, d - 0.04), (a + 0.02, hook + 0.5, d)], 0.012, "rust_heavy", sides=5)
    f.hull([(a + s * 0.035, hook + 0.2 + 0.1 * math.sin(t), d + 0.1 * math.cos(t)) for s in (-1, 1)
            for t in (2 * PI * i / 10 for i in range(10))], "steel_painted_yellow")
    f.tube([(a, hook + 0.12, d), (a, hook, d + 0.07), (a, hook - 0.08, d), (a, hook - 0.03, d - 0.07)], 0.016, "rust_heavy", sides=7)
    # The hauling fall, tied off to a cleat by the door.
    f.tube([(a, y - 0.5, d - 0.1), (a + 0.9, y - 2.6, 0.5), (a + 1.42, 1.5, 0.08)], 0.011, TIMBER, sides=5)
    f.box(a + 1.36, a + 1.48, 1.36, 1.42, 0.0, 0.1, "rust_heavy")


def north(b):
    """Market Lane: two gables, slits, a low door under a stone lintel."""
    f = b.face["N"]
    b.door("N", -28.5, -26.5, h=2.3, frame=TIMBER)
    f.lintel(-28.5, -26.5, 2.45, h=0.36, d=0.05, over=0.3, look="kerb_stone")
    for a in (-28.62, -26.38):
        f.box(a - 0.14, a + 0.14, 0.0, 2.45, -0.01, 0.04, STONE, bevel=0.012, detail=False)
    for a0, a1 in ((-31.0, -29.6), (-24.5, -23.0), (-20.0, -18.5)):
        b.opening("N", a0, a1, 4.75, 6.3)
    for i, (a0, a1, y0, y1) in enumerate(((-32.1, -31.45, 1.3, 2.75), (-25.2, -24.6, 1.3, 2.75), (-22.4, -21.8, 1.3, 2.75), (-19.6, -19.0, 1.3, 2.75))):
        b.window("N", a0, a1, y0, y1, frame=None)
        for k in range(1, 4):
            a = a0 + (a1 - a0) * k / 4
            f.tube([(a, y0, -0.08), (a, y1, -0.08)], 0.014, "rust_heavy", sides=6)
        if i == 2:
            f.boards(a0, a1, y0 + 0.05, y1 - 0.1, seed=5, d=0.03)
    plinth(f, X0, X1, 0.5, 0.055, [(-28.8, -26.2)], seed=11)
    f.course(X0, X1, 3.62, 0.15, 0.05, BRICK)
    f.course(X0, X1, 7.42, 0.12, 0.07, STONE)
    f.quoins(X0, 1, 0.5, 7.4, seed=12)
    f.quoins(X1, -1, 0.5, 7.4, seed=13)
    f.downpipe(VALLEY, 0.05, 7.4, look="rust_heavy")
    for a, y in ((-26.3, 6.6), (-21.7, 6.6), (-32.2, 3.35), (-17.4, 3.35)):
        cross_plate(f, a, y)
    # The lamp over the door, on a swan neck; the name on an enamel board.
    f.box(-27.62, -27.38, 3.02, 3.26, 0.0, 0.03, IRON)
    f.tube([(-27.5, 3.12, 0.02), (-27.5, 3.42, 0.2), (-27.5, 3.5, 0.45), (-27.5, 3.38, 0.62), (-27.5, 3.28, 0.64)], 0.018, IRON, sides=8)
    x, y, z = f.point(-27.5, 3.12, 0.64)
    ring = [(math.cos(2 * PI * i / 16), math.sin(2 * PI * i / 16)) for i in range(16)]
    hull([(x + c * r, y + h, z + s * r) for r, h in ((0.19, 0.0), (0.19, 0.012), (0.06, 0.13), (0.04, 0.18)) for c, s in ring], "timber_painted_green")
    cyl(x, y - 0.05, y, z, 0.038, "bulb", sides=10, detail=True)
    light(x, y - 0.12, z, 1.5, (1.0, 0.8, 0.55), 6.0, False, shadow=False)
    f.box(-26.05, -24.75, 2.95, 3.4, 0.0, 0.03, "timber_painted_navy", bevel=0.006)
    f.text("NET LOFT", -25.4, 3.07, 0.031, 0.25, "paint_cream", depth=0.004)
    for a, y, s in ((-24.6, 3.5, 1), (-29.3, 3.4, 2), (-19.2, 4.6, 3), (-30.2, 4.6, 4)):
        px, _, pz = f.point(a, 0, 0)
        streak(px, y, pz, f.yaw(), 0.5, 1.9, BRICK, False, color=DIRT if s > 1 else WEED, w=0.55, seed=s, out=0.006)
    band((X0, Z0), (X1, Z0), PI, 0.5, 1.9, BRICK, False, color=WEED, w=0.6, fade=1.0, seed=5, out=0.005)


def south(b):
    """Harbour Street: the crow-stepped gable, the hoist housing, the porch."""
    f = b.face["S"]
    b.door("S", -20.0, -18.0, h=2.3, frame=TIMBER)
    f.arch(-20.1, -17.9, 2.86, rise=0.32, h=0.26, look=STONE)
    for i, (a0, a1, s) in enumerate(((-21.1, -20.1, -1), (-17.9, -16.9, 1))):  # its leaves, folded back
        leaf(f, a0, a1, WALK + 0.05, 2.42, 0.03, seed=30 + i, hinge=-s)
    f.box(-21.1, -16.9, 2.98, 3.4, 0.0, 0.05, "timber_painted_black", bevel=0.008, detail=False)
    f.text("PASCOE BROS  NET LOFT", -19.0, 3.08, 0.051, 0.27, "paint_cream", depth=0.004)
    for a0, a1 in ((-29.0, -27.5), (-24.5, -23.0)):
        b.opening("S", a0, a1, 4.75, 6.3)
        f.arch(a0 - 0.05, a1 + 0.05, 6.74, rise=0.18, h=0.2)
    for i, (a0, a1) in enumerate(((-31.9, -30.6), (-28.6, -27.3), (-26.2, -24.9))):
        b.window("S", a0, a1, 1.05, 2.5, lintel="arch", frame="timber_painted_white", panes=(3, 4), pane="window_dark")
        if i == 1:
            f.boards(a0, a1, 1.1, 2.4, seed=33, d=0.03)
    b.window("S", -16.6, -15.75, 4.75, 6.1, lintel="arch", frame="timber_painted_white", panes=(2, 4))
    # The loft's loading door, over it the hoist housing on its brackets.
    a0, a1 = -20.75, -18.85
    arched(b, "S", a0, a1, 3.85, 5.65, 0.3, rings=2)
    f.box(a0, a1, 3.85, 6.0, -0.3, -0.25, TAR, detail=False)
    mid = (a0 + a1) / 2
    leaf(f, a0 + 0.06, mid - 0.01, 3.9, 5.97, -0.24, seed=40, hinge=-1)
    leaf(f, mid + 0.01, a1 - 0.06, 3.9, 5.97, -0.24, seed=41, hinge=1)
    baulk(a0 - 0.12, a1 + 0.12, 3.66, 3.86, Z1 - 0.3, Z1 + 0.2)
    lucam(f, mid)
    plinth(f, X0, X1, 0.55, 0.05, [(-20.0, -18.0), (-24.05, -21.45)], seed=21)
    f.course(X0, X1, 3.5, 0.13, 0.05, STONE, cuts=[(a0 - 0.15, a1 + 0.15)])
    f.course(-24.6, X1, 7.3, 0.12, 0.08, STONE, cuts=[(mid - 1.05, mid + 1.05)])
    f.quoins(X1, -1, 0.55, 7.3, seed=22)
    f.quoins(X0, 1, 3.75, 6.6, seed=23)
    f.downpipe(VALLEY - 0.15, 3.3, 7.4)
    for a in (-22.3, -17.3):
        round_plate(f, a, 6.6, 0.0, 0.24)
    for a in (-30.4, -25.6):
        cross_plate(f, a, 3.95)
    for a, y, s in ((-24.4, 6.8, 1), (-17.3, 3.4, 2), (-28.2, 4.6, 3)):
        px, _, pz = f.point(a, 0, 0)
        streak(px, y, pz, f.yaw(), 0.5, 1.7, BRICK, False, color=RUST if s == 1 else DIRT, w=0.5, seed=s, out=0.006)
    band((X0, Z1), (X1, Z1), 0.0, 0.55, 1.4, BRICK, False, color=DAMP, w=0.4, fade=0.7, seed=8, out=0.005)
    porch(f)


def lucam(f, a):
    """The hoist housing: a boarded cabin hung out of the gable, open below."""
    w, y0, y1, d = 0.95, 7.35, 9.05, 1.35
    n = 10
    for s in (-1, 1):  # its cheeks
        for i in range(8):
            d0, d1 = d * i / 8, d * (i + 1) / 8
            f.box(a + s * w - 0.02, a + s * w + 0.02, y0 - 0.04 * (i % 3), y1, d0 + 0.004, d1 - 0.004, TAR, detail=False)
        beam(f.point(a + s * w, y0 - 1.05, 0.05), f.point(a + s * w, y0, d - 0.12), 0.12, 0.14, TIMBER)
        beam(f.point(a + s * w, y0, 0.0), f.point(a + s * w, y0, d + 0.05), 0.14, 0.16, TIMBER)
    for i in range(n):  # the front, with its little door
        a0, a1 = a - w + 2 * w * i / n, a - w + 2 * w * (i + 1) / n
        u = abs((a0 + a1) / 2 - a) / w
        if 3 <= i <= 6:
            f.box(a0 + 0.004, a1 - 0.004, y1 - 0.25, y1 + 0.62 * (1 - u), d - 0.02, d + 0.02, TAR, detail=False)
        else:
            f.box(a0 + 0.004, a1 - 0.004, y0 - 0.05 * (i % 2), y1 + 0.62 * (1 - u), d - 0.02, d + 0.02, TAR, detail=False)
    f.box(a - 0.4, a + 0.4, y0, y1 - 0.25, d - 0.28, d - 0.24, TAR, detail=False)
    for s in (-1, 1):  # its slates
        f.hull([(a + s * u, y + e, dd) for u, y in ((0.0, y1 + 0.72), (w + 0.16, y1 - 0.02)) for e in (0.0, 0.05) for dd in (-0.3, d + 0.14)],
               "roof_slate_x", detail=False)
        f.hull([(a + s * u, y + e, dd) for u, y in ((0.0, y1 + 0.6), (w + 0.17, y1 - 0.13)) for e in (0.0, 0.17) for dd in (d + 0.1, d + 0.13)],
               "timber_painted_white", detail=False)
    f.tube([(a, y0 + 0.25, d * 0.6 - 0.09), (a, y0 + 0.25, d * 0.6 + 0.09)], 0.02, IRON)
    f.hull([(a + e, y0 - 0.05 + 0.16 * math.sin(t), d * 0.6 + 0.16 * math.cos(t)) for e in (-0.05, 0.05) for t in (2 * PI * i / 12 for i in range(12))], IRON)
    f.tube([(a, y0 - 0.1, d * 0.6 + 0.15), (a, 4.9, d * 0.6 + 0.06)], 0.012, "rust_heavy", sides=5)
    f.tube([(a, 4.9, d * 0.6 + 0.06), (a, 4.78, d * 0.6 + 0.13), (a, 4.7, d * 0.6 + 0.06), (a, 4.75, d * 0.6)], 0.018, "rust_heavy", sides=7)


def porch(f):
    """The boarded weigh-house against the street front, slates on its lean-to."""
    x0, x1, z1 = -24.0, -21.5, 21.0
    clip(x0, x1, STREET, 3.2, Z1, z1, "wood")
    fr = Face("x", z1, 1)
    we, ea = Face("z", x0, -1), Face("z", x1, 1)
    deco(x0 + 0.05, x1 - 0.05, 0.0, 2.6, Z1, z1 - 0.05, TAR)
    for face, a0, a1, seed in ((fr, x0, x1, 1), (we, Z1, z1, 2), (ea, Z1, z1, 3)):
        rng = random.Random(seed)
        n = round((a1 - a0) / 0.19)
        for i in range(n):
            b0, b1 = a0 + (a1 - a0) * i / n, a0 + (a1 - a0) * (i + 1) / n
            t = 0.0 if face is fr else (((b0 + b1) / 2 - Z1) / (z1 - Z1))
            top = 2.62 if face is fr else 3.2 - 0.6 * t
            face.box(b0 + 0.003, b1 - 0.003, 0.3 + rng.uniform(-0.02, 0.02), top, -0.05, 0.0 - 0.008 * (i % 2), "timber_painted_blue", detail=False)
        plinth(face, a0, a1, 0.32, 0.03, seed=seed)
        face.box(a0, a0 + 0.1, 0.3, 2.62, -0.04, 0.02, TIMBER, detail=False)
        face.box(a1 - 0.1, a1, 0.3, 2.62, -0.04, 0.02, TIMBER, detail=False)
    leaf(fr, x0 + 0.35, x0 + 1.3, 0.34, 2.3, 0.0, look="timber_painted_cream", seed=50, hinge=-1)
    fr.box(x0 + 1.55, x1 - 0.2, 1.25, 2.15, -0.02, 0.03, "timber_painted_cream", bevel=0.01)
    from .plan import K
    K.pane(x0 + 1.61, x1 - 0.26, 1.31, 2.09, z1 + 0.032, "x", 1, False, "window_dark")
    fr.box(x0 + 1.9, x0 + 1.925, 1.3, 2.1, 0.03, 0.045, "timber_painted_cream")
    fr.box(x0 + 1.6, x1 - 0.26, 1.69, 1.715, 0.03, 0.045, "timber_painted_cream")
    hull([(x, y + e, z) for x in (x0 - 0.12, x1 + 0.12) for y, z in ((3.3, Z1), (2.62, z1 + 0.18)) for e in (0.0, 0.06)], "roof_slate")
    COLLIDERS.append(("convex", "concrete", [(x, y, z) for x in (x0, x1) for y, z in ((3.2, Z1), (3.34, Z1), (3.2, z1 - 0.4))]))
    deco(x0 - 0.1, x1 + 0.1, 3.28, 3.42, Z1, Z1 + 0.04, "steel_galv")
    fr.gutter(x0 - 0.1, x1 + 0.1, 2.62, d=0.13)
    fr.text("WEIGH HOUSE", x0 + 0.82, 2.38, 0.006, 0.12, "paint_cream", depth=0.003)


def west(b):
    """The forecourt: rendered to the first floor, an annexe of the 1950s, meters, bins."""
    f = b.face["W"]
    b.door("W", 6.0, 8.0, h=2.3, frame="timber_painted_blue")
    lime = (1.0, 0.73, 0.483)
    # The render, cut round the windows, and where it has come away.
    for a0, a1, y0, y1 in ((Z0, 6.0, 0.35, 1.1), (Z0, 0.4, 1.1, 2.4), (1.9, 3.2, 1.1, 2.4), (4.2, 6.0, 1.1, 2.4), (Z0, 6.0, 2.4, 3.55),
                           (6.0, 8.0, 2.4, 3.55), (8.0, 14.0, 0.35, 1.1), (8.0, 9.4, 1.1, 2.4), (10.9, 14.0, 1.1, 2.4), (8.0, 14.0, 2.4, 3.55)):
        patch(f, a0, a1, y0, y1, 0.02, "render_white", lime, seed=51, step=0.25, wear=0.3)
    from .harbour_office import fallen
    coat = Face(f.axis, f.plane + 0.02 * f.out, f.out)
    for i, (a, y, ra, ry) in enumerate(((Z0 + 0.75, 0.95, 0.5, 0.42), (2.55, 3.05, 0.6, 0.36), (2.6, 0.75, 0.45, 0.26), (5.4, 2.7, 0.3, 0.45),
                                        (8.75, 0.85, 0.5, 0.36), (11.4, 3.0, 0.55, 0.36), (13.4, 2.1, 0.4, 0.6))):
        fallen(coat, a, y, ra, ry, i + 160, coat="render_white", paint=lime)
    f.course(Z0, 14.0, 3.55, 0.13, 0.07, "concrete_wall")
    f.box(Z0, 6.0, 0.0, 0.4, 0.0, 0.05, "render_grey", detail=False)
    f.box(8.0, 14.0, 0.0, 0.4, 0.0, 0.05, "render_grey", detail=False)
    # A cast canopy over the door, and the firm's board.
    f.box(5.6, 8.4, 2.62, 2.76, 0.0, 0.95, "concrete_wall", bevel=0.02, detail=False)
    f.box(5.6, 8.4, 2.76, 2.79, 0.0, 0.97, "roof_felt", detail=False)
    f.box(5.75, 8.25, 2.92, 3.32, 0.02, 0.05, "timber_painted_white", bevel=0.006)
    f.text("PASCOE BROS  OFFICE", 7.0, 3.03, 0.051, 0.21, "timber_painted_navy", depth=0.003)
    for a0, a1, y0, y1, frame, pane in ((0.4, 1.9, 1.1, 2.4, "timber_painted_blue", "window_room"), (3.2, 4.2, 1.1, 2.4, "timber_painted_blue", "window_dark"),
                                        (9.4, 10.9, 1.1, 2.4, "timber_painted_blue", "window_dark")):
        b.window("W", a0, a1, y0, y1, frame=frame, pane=pane, panes=(3, 2), trim="concrete_wall")
        for k in range(1, round((a1 - a0) / 0.14)):
            a = a0 + (a1 - a0) * k / round((a1 - a0) / 0.14)
            f.tube([(a, y0, 0.05), (a, y1, 0.05)], 0.01, "steel_painted_dark", sides=5)
        f.box(a0, a1, y0 + 0.3, y0 + 0.33, 0.04, 0.06, "steel_painted_dark")
        f.box(a0, a1, y1 - 0.33, y1 - 0.3, 0.04, 0.06, "steel_painted_dark")
    for i, (a0, a1) in enumerate(((0.6, 1.7), (3.6, 4.7), (9.9, 11.0), (12.8, 13.9))):
        b.window("W", a0, a1, 4.7, 6.35, frame="timber_painted_white", lintel="arch", panes=(3, 4))
        if i in (1, 3):
            f.boards(a0, a1, 4.8, 6.3, seed=60 + i, d=0.03)
    f.course(Z0, 15.0, 7.3, 0.12, 0.08, STONE)
    f.gutter(Z0 - 0.1, 14.4, 7.53, d=0.14)
    f.downpipe(5.3, 0.05, 7.45, look=IRON)
    f.downpipe(11.7, 0.05, 7.45, look="rust_heavy")
    for a in (2.6, 8.6):
        cross_plate(f, a, 4.1)
    # The meters, their conduits up to the first floor.
    f.box(4.45, 5.1, 0.95, 1.75, 0.02, 0.2, "paint_grey", bevel=0.01)
    f.box(4.5, 4.8, 1.85, 2.2, 0.02, 0.14, "paint_cream", bevel=0.01)
    for a, y in ((4.6, 3.9), (4.75, 3.4), (4.95, 6.9)):
        f.tube([(a, 1.7, 0.06), (a, y, 0.06)], 0.013, "steel_galv", sides=6)
    bins(f)
    annexe()


def bins(f):
    """The bin store against the render: block walls, a slatted front, a lid."""
    a0, a1, d = 11.95, 13.55, 0.85
    clip(X0 - d, X0, STREET, 1.2, a0, a1, "wood")
    for a in (a0, a1 - 0.1):
        f.box(a, a + 0.1, 0.0, 1.14, 0.0, d - 0.05, "blockwork_painted", detail=False)
    n = 11
    for i in range(n):
        s0, s1 = a0 + (a1 - a0) * i / n, a0 + (a1 - a0) * (i + 1) / n
        f.box(s0 + 0.012, s1 - 0.012, 0.08 + 0.02 * (i % 3), 1.1, d - 0.05, d - 0.02, "timber_painted_green", detail=False)
    f.box(a0 + 0.1, a1 - 0.1, 0.0, 1.0, 0.05, d - 0.12, "paint_black", detail=False)
    for m0, m1 in ((a0 - 0.03, (a0 + a1) / 2 - 0.01), ((a0 + a1) / 2 + 0.01, a1 + 0.03)):
        f.hull([(a, y + e, dd) for a in (m0, m1) for y, dd in ((1.22, 0.0), (1.13, d + 0.03)) for e in (0.0, 0.035)], TIMBER, detail=False)


def annexe():
    """The rendered store on the corner: a lean-to under the burnt end."""
    x0, x1, z0, z1, top = -34.4, X0, 14.0, Z1, 3.5
    clip(x0, x1, STREET, 3.6, z0, z1, "concrete")
    w, n, s = Face("z", x0, -1), Face("x", z0, -1), Face("x", z1, 1)
    deco(x0, x1, STREET, top, z0, z1, "render_grey")
    for face, a0, a1 in ((w, z0, z1), (n, x0, x1), (s, x0, x1)):
        face.box(a0 - 0.02, a1 + 0.02, 0.0, 0.42, 0.0, 0.035, "concrete_wall", detail=False)
    rise = 0.75
    for z in (z0, z1 - 0.2):
        prism([(x0, top), (x1, top), (x1, top + rise)], "z", z, z + 0.2, "render_grey")
    hull([(x, y + e, z) for z in (z0 - 0.14, z1 + 0.14) for x, y in ((x0 - 0.22, top - 0.03), (x1, top + rise + 0.03)) for e in (0.0, 0.05)], "roof_sheet_x")
    prism([(x0, 3.6), (x1, 3.6), (x1, top + rise + 0.05)], "z", z0, z1, None, "metal")
    w.gutter(z0 - 0.1, z1 + 0.1, top - 0.02, d=0.12)
    w.downpipe(z0 + 0.35, 0.05, top - 0.05, look="paint_black", d=0.08)
    from .plan import K
    # A side door of two leaves, and steel windows, one with its glass boarded.
    w.box(16.1, 17.9, 0.0, 0.1, 0.0, 0.06, "kerb_stone", bevel=0.02)
    w.box(15.98, 18.02, 0.1, 2.5, 0.0, 0.05, "timber_painted_grey", detail=False)
    leaf(w, 16.06, 16.99, 0.14, 2.42, 0.05, look="timber_painted_blue", seed=70, hinge=-1)
    leaf(w, 17.01, 17.94, 0.14, 2.42, 0.05, look="timber_painted_blue", seed=71, hinge=1)
    for face, a0, a1, boards in ((w, 14.7, 15.6, True),):
        K.pane(a0, a1, 1.3, 2.4, face.plane + face.out * 0.012, face.axis, face.out, False, "window_dark")
        m = 3
        for i in range(m + 1):
            a = a0 + (a1 - a0) * i / m
            face.box(a - 0.02, a + 0.02, 1.3, 2.4, 0.0, 0.04, "paint_white")
        for y in (1.3, 1.72, 2.4):
            face.box(a0 - 0.02, a1 + 0.02, y - 0.02, y + 0.02, 0.0, 0.04, "paint_white")
        face.sill(a0, a1, 1.29, "concrete_wall")
        if boards:
            face.boards(a0, a1, 1.35, 2.3, seed=77, d=0.05)
    for x, z, yaw, seed in ((x0, 18.4, -PI / 2, 2), (-33.8, z0, PI, 4)):  # clear above the damp at its foot
        streak(x, 3.4, z, yaw, 0.5, 1.2, "render_grey", False, color=WEED, w=0.6, seed=seed)
    band((x0, z1), (x0, z0), -PI / 2, 0.42, 1.3, "render_grey", False, color=WEED, w=0.55, fade=0.7, seed=12)
    band((x0, z1), (x1, z1), 0.0, 0.42, 1.2, "render_grey", False, color=DAMP, w=0.5, fade=0.6, seed=13)


# --- The roof -----------------------------------------------------------------------------
def _cut(rects, hole):
    out = []
    for a0, a1, b0, b1 in rects:
        c0, c1, d0, d1 = hole
        if c1 <= a0 or c0 >= a1 or d1 <= b0 or d0 >= b1:
            out.append((a0, a1, b0, b1))
            continue
        m0, m1 = max(a0, c0), min(a1, c1)
        out += [q for q in ((a0, c0, b0, b1), (c1, a1, b0, b1), (m0, m1, b0, d0), (m0, m1, d1, b1))
                if q[1] - q[0] > 1e-6 and q[3] - q[2] > 1e-6]
    return out


def slope(xe, xr, ridge, over, holes=(), lights=()):
    """One slope of slates on boards, from the eave at xe to the ridge at xr;
    `s` runs 0 to 1 up it. `holes` (s0, s1, z0, z1) are burnt or blown;
    `lights` are glazed in iron."""
    rise = ridge - EAVE

    def at(s, z, h):
        return (xe + (xr - xe) * s, EAVE + rise * s + h, z)

    def slab(rect, h0, h1, look):
        s0, s1, z0, z1 = rect
        hull([at(s, z, h) for s in (s0, s1) for z in (z0, z1) for h in (h0, h1)], look)

    whole = [(-over / abs(xr - xe), 1.0, Z0 + 0.02, Z1 - 0.02)]
    shell_ = whole
    for hole in holes:
        shell_ = _cut(shell_, hole)
    for s0, s1, z0, z1 in shell_:
        COLLIDERS.append(("convex", "concrete", [at(s, z, h) for s in (s0, s1) for z in (z0, z1) for h in (0.02, 0.13)]))
    seen = shell_
    for q in lights:
        seen = _cut(seen, q)
    for rect in seen:
        slab(rect, 0.055, 0.125, "roof_slate_x")
        slab(rect, 0.02, 0.055, TIMBER)
    for s0, s1, z0, z1 in lights:
        slab((s0, s1, z0, z1), 0.09, 0.098, "glass_wired")
        e, k = 0.05 / abs(xr - xe), 4
        for q in ((s0 - e, s0 + e, z0, z1), (s1 - e, s1 + e, z0, z1), (s0, s1, z0 - 0.05, z0 + 0.05), (s0, s1, z1 - 0.05, z1 + 0.05)):
            slab(q, 0.02, 0.17, IRON)
        for i in range(1, k):
            z = z0 + (z1 - z0) * i / k
            slab((s0, s1, z - 0.012, z + 0.012), 0.06, 0.13, IRON)
    return at


def burnt():
    """The hole over the stair: strips of slates gone, each to its own height."""
    rng = random.Random(14)
    out, z = [], 13.7
    while z < Z1 - 0.03:
        t = (z - 13.7) / (Z1 - 13.7)
        top = 0.2 + 0.66 * math.sin(min(1.0, t * 1.25) * PI * 0.62) + rng.uniform(-0.08, 0.08)
        out.append((-1.0, top, z, min(Z1, z + 0.35)))
        z += 0.35
    return out


def roofs(b):
    holes = burnt()
    at_ww = slope(WEST[0], WEST[1], WEST[3], 0.24, holes, lights=[(0.42, 0.74, 3.0, 4.5), (0.42, 0.74, 8.0, 9.0)])
    at_we = slope(WEST[2], WEST[1], WEST[3], 0.0, lights=[(0.45, 0.78, 11.4, 12.6)])
    at_ew = slope(EAST[0], EAST[1], EAST[3], 0.0, lights=[(0.45, 0.75, 7.0, 8.2)])
    at_ee = slope(EAST[2], EAST[1], EAST[3], 0.26, holes=[(0.28, 0.5, 14.3, 15.1), (0.34, 0.44, 13.9, 14.3)],
                  lights=[(0.44, 0.74, 1.9, 3.4), (0.44, 0.74, 6.0, 7.5), (0.44, 0.74, 10.3, 11.8)])
    deco(VALLEY - 0.3, VALLEY + 0.3, EAVE + 0.1, EAVE + 0.2, Z0, Z1, "steel_galv")  # the valley's lead
    # Ridge tiles.
    for (_, xr, _, ridge) in (WEST, EAST):
        n = 46
        for i in range(n):
            z0, z1 = Z0 + (Z1 - Z0) * i / n, Z0 + (Z1 - Z0) * (i + 1) / n
            hull([(xr + 0.14 * math.cos(t), ridge + 0.05 + 0.13 * math.sin(t), z) for z in (z0 + 0.005, z1 - 0.005) for t in (0.0, PI / 4, PI / 2, 3 * PI / 4, PI)],
                 "kerb_stone" if i % 9 else "roof_slate", True)
    # Rafters and purlins; over the stair they are charcoal, and some gave way.
    rng = random.Random(3)
    n = 34
    for k, at in enumerate((at_ww, at_we, at_ew, at_ee)):
        for i in range(n):
            z = Z0 + T + 0.2 + (Z1 - Z0 - 2 * T - 0.4) * i / (n - 1)
            char = k == 0 and z > 13.4
            s0, s1 = 0.0, 1.0
            if char and 14.2 < z and rng.random() < 0.55:
                s0 = rng.uniform(0.35, 0.8)
            if char:
                beam(at(s0, z, -0.05), at(s1, z, -0.05), 0.05, 0.12, TAR)
                if s0 and rng.random() < 0.7:
                    beam(at(0.0, z, -0.05), at(rng.uniform(0.08, 0.3), z, -0.05 + rng.uniform(-0.05, 0.1)), 0.05, 0.11, TAR)
            else:
                beam(at(s0, z, -0.05), at(s1, z, -0.05), 0.06, 0.14, TIMBER)
        for s in (0.34, 0.68):
            end = 13.6 if k == 0 else Z1 - T
            beam(at(s, Z0 + T, -0.21), at(s, end, -0.21), 0.14, 0.18, TIMBER)
            if k == 0:
                beam(at(s, end, -0.21), at(s, Z1 - T if s > 0.5 else 15.4, -0.21 if s > 0.5 else -0.4), 0.12, 0.15, TAR)
    gables()
    # A chimney of the stove and the copper, on the west span.
    from .kit import chimney
    chimney(-27.3, 9.42, 8.8, 11.6, w=0.55, l=0.9, pots=2)


def gables():
    # North: plain gables under raking stones, a round vent in each.
    f = Face("x", Z0, -1)
    for xe0, xr, xe1, ridge in (WEST, EAST):
        hull([(x, y, z) for z in (Z0, Z0 + T) for x, y in ((xe0, EAVE - 0.01), (xe1, EAVE - 0.01), (xr, ridge + 0.02))], BRICK)
        prism([(xe0, EAVE), (xe1, EAVE), (xr, ridge)], "z", Z0, Z0 + T, None, "concrete")
        for xe in (xe0, xe1):
            n = 7
            for i in range(n):
                (xa, ya), (xb, yb) = ((xe + (xr - xe) * t, EAVE + (ridge - EAVE) * t) for t in (i / n, (i + 1) / n))
                hull([(x, y + h, z) for x, y in ((xa, ya + 0.004), (xb, yb - 0.004)) for h in (0.1, 0.24) for z in (Z0 - 0.07, Z0 + T + 0.05)], STONE)
        y = EAVE + (ridge - EAVE) * 0.42
        ring = [(math.cos(2 * PI * i / 20), math.sin(2 * PI * i / 20)) for i in range(20)]
        for i in range(20):
            (c0, s0), (c1, s1) = ring[i], ring[(i + 1) % 20]
            f.hull([(xr + c * r, y + s * r, d) for c, s in ((c0, s0), (c1, s1)) for r in (0.4, 0.62) for d in (0.0, 0.035)], STONE)
        f.hull([(xr + c * 0.4, y + s * 0.4, d) for c, s in ring for d in (0.0, 0.008)], "paint_black")
        for j in range(5):
            v = -0.3 + j * 0.15
            half = math.sqrt(max(0.0, 0.16 - v * v))
            f.hull([(xr + e * half, y + v + dy, d) for e in (-1, 1) for dy, d in ((-0.05, 0.03), (0.05, 0.008), (0.06, 0.012), (-0.04, 0.034))], TIMBER)
    # South, over the street: crow steps, each with its stone; a date over the hoist.
    xe0, xr, xe1, ridge = EAST
    half, n = (xe1 - xe0) / 2, 6
    y = EAVE
    for k in range(n):
        w = half * (1 - k / n)
        top = EAVE + 0.45 + (ridge - EAVE) * (k + 1) / n
        solid(xr - w, xr + w, y, top, Z1 - T, Z1, BRICK)
        inner = half * (1 - (k + 1) / n) if k < n - 1 else 0.0
        for s in (-1, 1):
            a, c = sorted((xr + s * (w + 0.06), xr + s * inner))
            deco(a, c, top, top + 0.11, Z1 - T - 0.05, Z1 + 0.07, STONE, bevel=0.02)
        y = top
    s = Face("x", Z1, 1)
    s.box(xr - 0.42, xr + 0.42, 10.05, 10.55, 0.0, 0.05, STONE, bevel=0.02)
    s.text("1874", xr, 10.18, 0.051, 0.3, "paint_black", depth=0.003)
    # South, west span: the plain gable the fire brought half down.
    rng = random.Random(8)
    xe0, xr, xe1, ridge = WEST
    m = 28
    for i in range(m):
        x = xe0 + (xe1 - xe0) * (i + 0.5) / m
        line = EAVE + (ridge - EAVE) * (1 - abs(x - xr) / (4.2))
        gone = -30.7 + 0.9 * _noise(i * 0.7, 3.0, 6.0)
        if x < gone:
            continue
        top = min(line + 0.1, EAVE + 0.25 + (x - gone) * 1.35 + rng.uniform(-0.1, 0.1))
        top = round(top / 0.075) * 0.075 if top < line else line + 0.1
        deco(xe0 + (xe1 - xe0) * i / m, xe0 + (xe1 - xe0) * (i + 1) / m, EAVE - 0.01, top, Z1 - T, Z1, BRICK)
    prism([(-30.6, EAVE), (xe1, EAVE), (xr, ridge)], "z", Z1 - T, Z1, None, "concrete")
    for i in range(3, 8):
        (xa, ya), (xb, yb) = ((xr + (xe1 - xr) * t, ridge - (ridge - EAVE) * t) for t in ((i - 3) / 5, (i - 2) / 5))
        hull([(x, y + h, z) for x, y in ((xa, ya), (xb, yb)) for h in (0.1, 0.24) for z in (Z1 + 0.07, Z1 - T - 0.05)], STONE)


def ragged_top(b):
    """The corner the fire weakened: its brick gone in steps from the head."""
    rng = random.Random(5)
    for side, a0, a1, deep in (("S", X0, -30.4, 1.3), ("W", 15.2, Z1 - T, 1.0)):
        n = round((a1 - a0) / 0.24)
        for i in range(n):
            t = (i + 0.5) / n
            t = 1 - t if side == "W" else t
            low = EAVE - round((deep * (1 - t) ** 1.2 * rng.uniform(0.7, 1.1)) / 0.075) * 0.075
            if low < EAVE - 0.05:
                b.walls[side].holes.append((a0 + (a1 - a0) * i / n, a0 + (a1 - a0) * (i + 1) / n, low, EAVE, True))
                b.face[side].box(a0 + (a1 - a0) * i / n, a0 + (a1 - a0) * (i + 1) / n, low, low + 0.012, -T - 0.02, 0.0, TAR, detail=False)


def trusses():
    """Queen-post trusses on the walls and the posts under the valley."""
    for i, z in enumerate(TRUSSES):
        for k, (xe0, xr, xe1, ridge) in enumerate((WEST, EAST)):
            look = TAR if k == 0 and z > 14 else TIMBER
            half, rise = (xe1 - xe0) / 2, ridge - EAVE
            a0, a1 = xe0 + (T if k == 0 else 0.0), xe1 - (T if k == 1 else 0.0)
            beam((a0, 7.13, z), (a1, 7.13, z), 0.2, 0.28, look)
            q, qy = half * 0.36, EAVE + rise * 0.64 - 0.42
            for s in (-1, 1):
                beam((xr + s * q, 7.2, z), (xr + s * q, qy + 0.2, z), 0.16, 0.18, look)
                beam((xr + s * (half - 0.38), 7.3, z), (xr + s * q, qy, z), 0.16, 0.2, look)
                beam((xr + s * (q + 0.02), 7.35, z), (xr + s * (half * 0.66), EAVE + rise * 0.34 - 0.42, z), 0.1, 0.12, look)
                for y in (7.13,):
                    deco(xr + s * q - 0.035, xr + s * q + 0.035, y - 0.16, y + 0.55, z - 0.115, z + 0.115, IRON, detail=True)
            beam((xr - q, qy, z), (xr + q, qy, z), 0.16, 0.2, look)
        # The post under the valley, braced four ways.
        clip(VALLEY - 0.12, VALLEY + 0.12, UPPER, 7.0, z - 0.12, z + 0.12, "wood")
        deco(VALLEY - 0.12, VALLEY + 0.12, UPPER, 7.38, z - 0.12, z + 0.12, TIMBER, bevel=0.02)
        for s in (-1, 1):
            beam((VALLEY + s * 0.08, 6.1, z), (VALLEY + s * 0.85, 7.02, z), 0.1, 0.12, TIMBER)
            beam((VALLEY, 6.4, z + s * 0.08), (VALLEY, 7.4, z + s * 0.85), 0.1, 0.12, TIMBER)
    beam((VALLEY, 7.5, Z0 + T), (VALLEY, 7.5, Z1 - T), 0.28, 0.26, TIMBER)


# --- Inside ---------------------------------------------------------------------------------
def inside(b):
    x0, x1, z0, z1 = X0 + T, X1 - T, Z0 + T, Z1 - T
    low = UPPER - 0.2
    # Linings: cream paint in the ground floor's north rooms, limewash everywhere else.
    lining(b, "S", WALK, EAVE, LIME)
    lining(b, "N", WALK, low, "brick_cream", a1=-23.0)
    lining(b, "W", WALK, low, "brick_cream", a1=SPLIT[0])
    lining(b, "W", WALK, UPPER, LIME, a0=SPLIT[1])
    lining(b, "E", WALK, low, LIME, a0=4.0)
    lining(b, "N", WALK, low, BRICK, a0=-23.0)
    lining(b, "E", WALK, low, BRICK, a1=4.0)
    lining(b, "W", UPPER, EAVE, LIME, a1=SPLIT[0])
    lining(b, "N", UPPER, EAVE, LIME)
    lining(b, "E", UPPER, EAVE, LIME, a1=SPLIT[0])
    for i, (a0, a1) in enumerate(((0.6, 1.7), (3.6, 4.7))):  # shutters nailed over the blind sashes
        b.room["W"].boards(a0, a1, 4.75, 6.3, seed=90 + i, d=0.02, gap=0.2)
    lining(b, "E", UPPER, EAVE, LIME, a0=SPLIT[1])
    lining(b, "W", UPPER, EAVE, LIME, a0=SPLIT[1])
    soot(b, "W", 11.0, Z1 - T - 0.02, 4.3, EAVE - 0.02, w=1.0, seed=5, room=True, look=LIME, out=0.02)
    soot(b, "S", X0 + T + 0.02, -25.5, 4.2, EAVE - 0.02, w=1.0, seed=6, room=True, toward=-1, look=LIME, out=0.02)
    for a, c, y, side in ((-15.35, 4.0, 9.3, "E"), (-15.35, 9.55, 18.65, "E")):  # damp up from the flags
        band((a, y), (a, c), -PI / 2, WALK, 1.0, LIME, False, color=DAMP, w=0.55, fade=0.7, seed=round(c), out=0.018)
    band((X0 + T, z1), (x1, z1), PI, WALK, 1.1, LIME, False, color=WEED, w=0.45, fade=0.8, seed=15, out=0.018)
    # Ground floor: flags in the working rooms, sealed concrete by the forecourt, the net store a step up.
    clip(x0, x1, STREET, WALK, z0, z1, "concrete", sight=False)
    # Red oxide paint under the fitters' feet, worn to the concrete from door to door.
    finish.laid(x0, -23.0, z0, SPLIT[0], WALK, "floor_concrete_sealed", (0.46, 0.085, 0.045), (0.74, 0.60, 0.50), [
        [(-27.5, z0), (-27.2, 3.0), (-26.0, 6.4), (-23.0, 7.2)], [(x0, 7.0), (-29.0, 6.9), (-26.0, 6.4)]],
        blots=((-29.4, 5.0, 0.9, (0.07, 0.06, 0.05), 0.75), (-30.6, 7.9, 1.0, (0.10, 0.08, 0.07), 0.6), (-24.6, 2.2, 0.8, (0.16, 0.12, 0.10), 0.5)), wear=0.8, seed=2)
    for a in ((-30.9, 2.2), (-28.6, 2.2)):  # the bay a van backs into
        finish.strip([(a[0], z0 + 0.3), (a[0], 4.4)], WALK + 0.003, 0.09, (0.85, 0.52, 0.06), "floor_concrete_sealed")
    ways = [[(-23.0, 7.2), (-19.6, 7.0), (-17.6, SPLIT[0]), (-17.6, 11.4), (x1, 12.0)], [(-21.6, 3.9), (-21.0, 7.0)], [(-17.6, 11.4), (-19.0, z1)], [(-17.6, 11.4), (-24.0, 11.6), (-31.4, 10.9)]]
    flags(-23.0, x1, 3.9, SPLIT[0], seed=1, paths=ways)
    flags(x0, x1, SPLIT[0], z1, seed=2, paths=ways)
    clip(-22.75, x1, STREET, WALK + DRY, z0, 4.0, "wood", sight=False)
    finish.laid(-22.75, x1, z0, 3.93, WALK + DRY, "floor_timber", (0.40, 0.30, 0.22), (1.0, 0.94, 0.86), [[(-21.6, 3.9), (-20.6, 0.6), (-17.6, 0.6)]], seed=3)
    deco(-22.75, x1, WALK, WALK + DRY - 0.05, 3.9, 3.95, TAR)
    baulk(-22.75, x1, WALK + DRY - 0.06, WALK + DRY, 3.86, 4.01)
    for x in (-22.6, -20.8, -19.0, -17.2, -15.5):
        deco(x - 0.06, x + 0.06, WALK, WALK + DRY - 0.05, 3.94, 3.985, TIMBER)
    for x, z, r, c, i in ((-29.4, 5.2, 1.0, (0.05, 0.045, 0.04), 41), (-29.3, 8.2, 0.8, (0.03, 0.03, 0.03), 42), (-25.6, 0.7, 0.9, DAMP, 43), (-27.4, 0.2, 1.2, DAMP, 44)):
        stain(x, z, r, "floor_concrete_sealed", False, y=WALK + 0.002, color=c, w=0.18, rough=0.6, seed=i, stretch=1.9)
    # Upper floor and the beams under it.
    h = HOLE
    for a0, a1, b0, b1 in ((h[1], x1, z0, z1), (h[0], h[1], z0, h[2]), (h[0], h[1], h[3], z1)):
        solid(a0, a1, low, UPPER, b0, b1, "floor_timber", "wood")
    # The boards overhead limewashed between the joists, to throw the lamps' light about.
    finish.laid(x0, x1, z0, z1, low - 0.003, "plaster_painted_light", (0.80, 0.70, 0.50), edge=0.3, step=1.2, gloss=(1.0, 1.0), seed=23, up=-1, holes=(HOLE,),
                blots=((-28.8, 9.0, 1.3, (0.20, 0.13, 0.08), 0.6), (-19.4, 15.0, 1.0, (0.16, 0.11, 0.08), 0.6)))
    k = 36
    for i in range(k):
        z = z0 + 0.25 + (z1 - z0 - 0.5) * i / (k - 1)
        a = h[1] if h[2] - 0.05 < z < h[3] + 0.05 else x0
        baulk(a, x1, low - 0.19, low, z - 0.04, z + 0.04)
    for x in (VALLEY, -19.8):
        baulk(x - 0.14, x + 0.14, low - 0.5, low - 0.19, z0, z1)
        for z in (z0, z1):  # corbels at the walls
            s = 1 if z == z0 else -1
            deco(x - 0.2, x + 0.2, low - 0.72, low - 0.5, min(z, z + s * 0.24), max(z, z + s * 0.24), "kerb_stone", bevel=0.02)
    baulk(h[1], h[1] + 0.12, low - 0.24, low, h[2] - 0.1, h[3] + 0.1)
    for x, z in ((VALLEY, 1.6), (VALLEY, 6.4), (VALLEY, 12.4), (VALLEY, 16.4), (-19.8, 6.4), (-19.8, 12.6)):
        column(x, z, WALK, low - 0.5)
    column(-19.8, 1.4, WALK + DRY, low - 0.5)
    # Brick piers on the walls between the windows.
    for side, spots in (("E", (3.45, 8.7, 13.75)), ("W", (3.0, 9.0))):
        for a in spots:
            look = "brick_cream" if side == "W" else BRICK if a < 4 else LIME
            b.room[side].box(a - 0.24, a + 0.24, WALK, low, 0.0, 0.13, look, detail=False)
    # Blue boarding to the elbow round the store, as the walls' damp made them do.
    room = b.room
    for side, a0, a1, ways in (("S", -28.9, x1, ((-20.0, -18.0), *BLIND_S)), ("E", SPLIT[1], z1, ((10.75, 13.25),)), ("E", 4.05, SPLIT[0], ())):
        for p, q in _runs(a0, a1, ways):
            room[side].box(p, q, WALK + 0.16, WALK + 1.05, 0.014, 0.04, "timber_painted_blue", detail=False)
            room[side].box(p, q, WALK, WALK + 0.16, 0.014, 0.05, TAR, detail=False)
            room[side].box(p, q, WALK + 1.05, WALK + 1.1, 0.014, 0.065, TIMBER, bevel=0.008, detail=False)
    from .harbour_office import shutters
    for a0, a1 in BLIND_S:
        shutters(Face("x", z1 - 0.014, -1), a0, a1, 1.05, 2.5, "timber_painted_blue")
    # The room's mark: a drifter's bronze screw on the cross wall, and the firm's board.
    cross = Face("x", SPLIT[0], -1)
    finish.propeller(cross, -21.6, 2.32, 0.78)
    finish.board(cross, -24.3, 2.75, "FITTERS", 0.26, "timber_painted_red", "sign_white")
    south = Face("x", SPLIT[1], 1)
    finish.board(south, -22.4, 2.72, "NET STORE", 0.3, "timber_painted_navy", "sign_white")
    # Nets slung under the beams to dry, over everyone's heads.
    for p, q, look, k in (((-32.2, 3.12, 10.6), (-25.0, 3.12, 10.6), "paint_green", 1), ((-24.2, 3.12, 14.6), (-20.1, 3.12, 14.6), "paint_orange", 2),
                          ((-24.2, 3.12, 6.0), (-20.2, 3.12, 6.0), "paint_teal", 4)):
        finish.swag(p, q, look, sag=0.28, tail=0.0, seed=k, floats="paint_yellow" if look == "paint_orange" else "paint_orange")
    # Conduit to the switches, and a water main round the forecourt side.
    w = room["W"]
    finish.conduit(w, [(5.6, 3.35), (5.6, 1.6)])
    room["N"].tube([(-32.5, 3.05, 0.1), (-29.2, 3.05, 0.1), (-29.2, 2.85, 0.1), (-25.9, 2.85, 0.1), (-25.9, 3.05, 0.1), (-23.2, 3.05, 0.1)], 0.045, "paint_red", sides=8)
    cross_walls()
    steps()
    boiler()
    store()
    cage()
    cart()
    table()
    workbench()
    loft()
    for x, z, y, top, lit in ((-28.0, 3.2, 2.7, low - 0.19, True), (-19.0, 5.6, 2.75, low - 0.19, True), (-26.0, 14.2, 2.7, low - 0.19, True),
                              (-19.0, 14.6, 2.75, low - 0.19, True), (-28.8, 5.4, 6.1, 7.0, True), (-19.8, 1.6, 6.15, 7.0, True),
                              (-26.3, 12.7, 6.1, 7.0, True), (-18.6, 12.7, 6.1, 7.0, True)):
        pendant(x, y, z, top, 2.0 if y < 3 else 1.2, 7.5, lit)


def _runs(a0, a1, ways):
    """What is left of a0..a1 once the ways through are cut out, with their frames."""
    spans = [(a0, a1)]
    for c0, c1 in ways:
        spans = [q for p0, p1 in spans for q in ((p0, min(p1, c0 - 0.1)), (max(p0, c1 + 0.1), p1)) if q[1] - q[0] > 0.1]
    return spans


def cross_walls():
    low = UPPER - 0.2
    wall = Wall("x", X0 + T, X1 - T, WALK, low, *SPLIT, LIME, inner=LIME, trim=TIMBER)
    wall.door(*WAY, WALK + 2.4)
    wall.window(*HATCH, WALK + 1.1, WALK + 2.4)
    wall.emit()
    for z, s in ((SPLIT[0], -1), (SPLIT[1], 1)):  # a tarred dado below, a scrubbed line above
        for a0, a1 in ((X0 + T, WAY[0] - 0.1), (WAY[1] + 0.1, X1 - T)):
            t = sorted((z, z + s * 0.022))
            deco(a0, a1, WALK, WALK + 1.05, *t, TAR)
            t = sorted((z, z + s * 0.04))
            deco(a0, a1, WALK + 1.05, WALK + 1.1, *t, TIMBER)
    baulk(HATCH[0] - 0.05, HATCH[1] + 0.05, WALK + 1.09, WALK + 1.14, SPLIT[0] - 0.12, SPLIT[1] + 0.12)  # its counter
    # Above, a stud partition in boards up to the slates.
    n, s = len(PARTS), len(SIGHT)
    wall = Wall("x", X0 + T, X1 - T, UPPER, EAVE, *SPLIT, TIMBER, trim=TAR)
    for a, b in LOFT_WAYS:
        wall.door(a, b, UPPER + 2.3)
    wall.emit()
    for xe0, xr, xe1, ridge in (WEST, EAST):
        pts = [(xe0, EAVE - 0.01), (xe1, EAVE - 0.01), (xr, ridge)]
        prism(pts, "z", *SPLIT, TIMBER, "wood")
    for z, sg in ((SPLIT[0], -1), (SPLIT[1], 1)):
        t = sorted((z, z + sg * 0.05))
        x = X0 + T + 0.05
        while x < X1 - T:
            if not any(a - 0.12 < x < b + 0.12 for a, b in LOFT_WAYS):
                deco(x - 0.045, x + 0.045, UPPER, EAVE, *t, TIMBER)
            x += 0.92
        for y in (UPPER + 0.02, UPPER + 2.42):
            deco(X0 + T, LOFT_WAYS[0][0] - 0.05, y, y + 0.1, *t, TIMBER)
            deco(LOFT_WAYS[0][1] + 0.05, LOFT_WAYS[1][0] - 0.05, y, y + 0.1, *t, TIMBER)
            deco(LOFT_WAYS[1][1] + 0.05, X1 - T, y, y + 0.1, *t, TIMBER)
    # Which loft it is, in letters you read from the far window.
    for z, sg in ((SPLIT[0] - 0.052, -1), (SPLIT[1] + 0.052, 1)):
        Face("x", z, sg).text("LOFT 2", -23.5, 4.75 if sg > 0 else 5.0, 0.0, 0.85, "timber_painted_cream", depth=0.004)
    # The net store's own wall, below.
    wall = Wall("z", Z0 + T, 4.0, WALK, low, -23.0, -22.75, "brick_cream", inner=LIME, out=-1)
    wall.emit()
    deco(-23.03, -22.72, WALK, low - 0.2, 3.98, 4.03, TIMBER, bevel=0.01)


def steps():
    """The warehouse stair: closed strings, worn treads, a boarded side with a
    cupboard under it, square newels. Collision is the plain stair's ramp."""
    a0, a1, z0, z1 = HOLE[0] + 0.05, HOLE[1] - 0.05, HOLE[2] + 0.1, HOLE[3]
    n = len(PARTS)
    stair("z", a0, a1, z0, z1, WALK, UPPER, rails=(False, False), solid=True, surface="wood")
    del PARTS[n:]
    count = 19
    run, rise = (z1 - z0) / count, (UPPER - WALK) / count
    line = lambda z: WALK + (z - z0) / (z1 - z0) * (UPPER - WALK)  # noqa: E731
    for i in range(count):
        y, z = WALK + rise * (i + 1), z0 + run * i
        dip = 0.006 * (i % 3)
        hull([(x, y + e - (dip if abs(x - (a0 + a1) / 2) < 0.3 else 0.0), zz) for x in (a0, a0 + 0.45, a1 - 0.45, a1) for e in (-0.045, 0.0)
              for zz in (z - 0.035, z + run)], TIMBER)
        deco(a0, a1, y - rise, y - 0.045, z, z + 0.022, TAR)
    end = z1 - SIDE
    for x0, x1, zt in ((a0 - 0.05, a0 + 0.01, z1), (a1 - 0.01, a1 + 0.05, end)):  # the strings
        hull([(x, y, z) for x in (x0, x1) for z, y in ((z0 - 0.1, WALK), (z0 - 0.1, WALK + 0.24), (zt, line(zt) + 0.24), (zt, line(zt) - 0.2), (z0 + 0.45, WALK))], TIMBER)
    m = 32
    for i in range(m):  # the boarded side
        b0, b1 = z0 + 0.4 + (z1 - z0 - 0.4) * i / m, z0 + 0.4 + (z1 - z0 - 0.4) * (i + 1) / m
        hull([(x, y, z) for x in (a1 + 0.002, a1 + 0.022 + 0.005 * (i % 2)) for z, y in ((b0 + 0.003, WALK), (b1 - 0.003, WALK), (b0 + 0.003, line(b0) - 0.15), (b1 - 0.003, line(b1) - 0.15))],
             "timber_painted_blue")
    hull([(x, y, z) for x in (a1 - 0.012, a1 + 0.002) for z, y in ((z0 + 0.42, WALK), (z1, WALK), (z0 + 0.42, line(z0 + 0.42) - 0.16), (z1, line(z1) - 0.16))], TAR)
    side, back = Face("z", a1 + 0.025, 1), Face("x", z1, 1)
    leaf(side, 15.6, 16.4, WALK + 0.05, 2.0, 0.0, look="timber_painted_cream", seed=3, hinge=1)
    side.frame(15.55, 16.45, WALK, 2.05, TIMBER, w=0.07, d=0.06, back=0.0)
    leaf(back, a0, (a0 + a1) / 2 - 0.006, WALK, UPPER - 0.22, 0.0, look="timber_painted_blue", seed=5, hinge=-1)
    leaf(back, (a0 + a1) / 2 + 0.006, a1, WALK, UPPER - 0.22, 0.0, look="timber_painted_blue", seed=4, hinge=1)
    for z, y in ((z0 - 0.05, WALK), ((z0 + end) / 2, line((z0 + end) / 2)), (end, line(end))):
        deco(a1 - 0.03, a1 + 0.08, y - 0.1, y + 1.15, z - 0.055, z + 0.055, TIMBER, bevel=0.012)
        deco(a1 - 0.045, a1 + 0.095, y + 1.15, y + 1.2, z - 0.07, z + 0.07, TIMBER, bevel=0.012)
    for h, w in ((0.95, 0.07), (0.5, 0.04)):
        beam((a1 + 0.025, WALK + h, z0 - 0.02), (a1 + 0.025, line(end) + h, end), w, 0.06, TIMBER)
    beam((a0 + 0.03, WALK + 0.95, z0 - 0.05), (a0 + 0.03, UPPER + 0.9, z1 - 0.1), 0.05, 0.05, TIMBER)
    COLLIDERS.append(("convex", "wood", [(x, line(z) + h, z) for x in (a1 - 0.01, a1 + 0.05) for z in (z0 + 0.1, end) for h in (0.0, 0.98)]))
    # Round the stairwell above: posts, a top rail, boards below.
    x0, x1, zb = HOLE[0], HOLE[1], HOLE[2]
    for a, c in (((x1, zb), (x1, end)), ((x0, zb), (x1, zb))):
        clip(min(a[0], c[0]) - 0.04, max(a[0], c[0]) + 0.04, UPPER, UPPER + 1.05, min(a[1], c[1]) - 0.04, max(a[1], c[1]) + 0.04, "wood", sight=False)
        length = math.dist(a, c)
        k = max(1, round(length / 1.6))
        for i in range(k + 1):
            px, pz = a[0] + (c[0] - a[0]) * i / k, a[1] + (c[1] - a[1]) * i / k
            deco(px - 0.045, px + 0.045, UPPER - 0.2, UPPER + 1.08, pz - 0.045, pz + 0.045, TIMBER, bevel=0.01)
        for y, w, hh in ((1.03, 0.09, 0.05), (0.62, 0.03, 0.12), (0.3, 0.03, 0.12), (0.06, 0.03, 0.12)):
            beam((a[0], UPPER + y, a[1]), (c[0], UPPER + y, c[1]), w, hh, TIMBER)


def boiler():
    """The copper in its brick setting, where nets were barked and tarred."""
    x0, x1, z0, z1 = -30.75, -29.35, 17.3, Z1 - T
    clip(x0, x1, WALK, WALK + 1.0, z0, z1, "concrete")
    deco(x0, x1, WALK, WALK + 0.9, z0, z1, BRICK, bevel=0.03)
    deco(x0 - 0.03, x1 + 0.03, WALK + 0.9, WALK + 0.97, z0 - 0.03, z1, "kerb_stone", bevel=0.02)
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    ring = [(math.cos(2 * PI * i / 24), math.sin(2 * PI * i / 24)) for i in range(24)]
    copper = (0.36, 0.17, 0.09, 0.7)
    verts = [(cx + c * r, WALK + y, cz + s * r) for r, y in ((0.6, 0.97), (0.6, 1.02), (0.52, 1.03), (0.5, 0.98), (0.46, 0.8), (0.0001, 0.8)) for c, s in ring]
    faces = [(j * 24 + i, j * 24 + (i + 1) % 24, (j + 1) * 24 + (i + 1) % 24, (j + 1) * 24 + i) for j in range(4) for i in range(24)]
    painted("steel_painted", verts, faces, [copper] * len(verts), (0, 1, 0))
    cyl(cx, WALK + 0.7, WALK + 0.88, cz, 0.47, "paint_black", sides=24)  # tar, gone hard
    f = Face("x", z0, -1)
    f.box(cx - 0.22, cx + 0.22, WALK + 0.14, WALK + 0.5, 0.0, 0.03, IRON, bevel=0.01)
    f.box(cx - 0.17, cx + 0.17, WALK + 0.19, WALK + 0.45, 0.03, 0.05, "rust_heavy", bevel=0.01)
    f.box(cx + 0.08, cx + 0.14, WALK + 0.3, WALK + 0.33, 0.05, 0.1, "rust_heavy")
    tube([(x1 - 0.2, WALK + 0.95, z1 - 0.14), (x1 - 0.2, 2.9, z1 - 0.14), (x1 - 0.2, 3.1, z1 + 0.1)], 0.075, "rust_heavy", sides=12)
    stain(cx, z0 - 0.35, 0.6, "quay_concrete", False, y=WALK + 0.004, color=(0.05, 0.045, 0.04), w=0.4, rough=0.4, seed=1, stretch=1.8)
    streak(cx, 3.4, z1 - 0.016, PI, 1.3, 2.2, LIME, False, color=SOOT, w=0.8, seed=2)


def store():
    """The net store: racks on the dry floor, floats and gear on them."""
    y0 = WALK + DRY
    rng = random.Random(6)
    for x0, x1, z0, z1, along in ((-22.3, -15.5, Z0 + T, Z0 + T + 0.7, "x"), (-22.75, -22.1, -0.7, 3.2, "z")):
        clip(x0, x1, y0, y0 + 2.2, z0, z1, "wood")
        n = max(1, round((x1 - x0 if along == "x" else z1 - z0) / 1.5))
        for i in range(n + 1):
            for t in (0.05, 1.0):
                if along == "x":
                    x, z = x0 + 0.05 + (x1 - x0 - 0.1) * i / n, z0 + (z1 - z0 - 0.05) * t
                else:
                    x, z = x0 + (x1 - x0 - 0.05) * t, z0 + 0.05 + (z1 - z0 - 0.1) * i / n
                deco(x - 0.04, x + 0.04, y0, y0 + 2.2, z - 0.04, z + 0.04, TIMBER)
        for h in (0.12, 0.82, 1.5, 2.12):
            for j in range(3):
                if along == "x":
                    w = (z1 - z0) / 3
                    baulk(x0, x1, y0 + h, y0 + h + 0.03, z0 + w * j + 0.01, z0 + w * (j + 1) - 0.01)
                else:
                    w = (x1 - x0) / 3
                    baulk(x0 + w * j + 0.01, x0 + w * (j + 1) - 0.01, y0 + h, y0 + h + 0.03, z0, z1)
        # Floats on the top shelves, by colour as they were sorted.
        for i in range(14 if along == "x" else 7):
            r = rng.uniform(0.11, 0.17)
            px = rng.uniform(x0 + 0.25, x1 - 0.25)
            pz = rng.uniform(z0 + 0.2, z1 - 0.2)
            look = ("paint_orange", "paint_orange", "paint_yellow", "paint_teal", "paint_white")[int((px * 3 + pz) % 5)]
            ball(px, y0 + 2.15 + r, pz, r, look)

    clip(-17.0, X1 - T, y0, y0 + 0.45, -0.6, 3.0, "wood", sight=False)


def ball(x, y, z, r, look):
    pts = []
    for lat in (-0.55, 0.0, 0.55):
        for i in range(10):
            t = 2 * PI * (i + (0.5 if lat else 0.0)) / 10
            pts.append((x + r * math.cos(t) * math.sqrt(1 - lat * lat), y + r * lat, z + r * math.sin(t) * math.sqrt(1 - lat * lat)))
    pts += [(x, y + r, z), (x, y - r, z)]
    PARTS.append({"kind": "smooth_hull", "look": look, "points": pts, "levels": 0, "detail": True})


def cage():
    """The chandlery cage along the west wall: boarded to the counter, barred above."""
    x0, x1, z0, z1 = X0 + T, X0 + T + 1.2, Z0 + T, 3.0
    clip(x0, x1, WALK, 2.75, z0, z1, "metal")
    f, e = Face("z", x1, 1), Face("x", z1, 1)
    for face, a0, a1 in ((f, z0, z1), (e, x0, x1)):
        n = round((a1 - a0) / 0.17)
        for i in range(n):
            b0, b1 = a0 + (a1 - a0) * i / n, a0 + (a1 - a0) * (i + 1) / n
            face.box(b0 + 0.003, b1 - 0.003, WALK, WALK + 1.0, -0.03, 0.0 - 0.004 * (i % 2), "timber_painted_green", detail=False)
            face.tube([(b0, WALK + 1.05, -0.02), (b0, 2.72, -0.02)], 0.008, IRON, sides=5)
        face.box(a0, a1, WALK, WALK + 1.0, -0.045, -0.03, TAR, detail=False)
        face.box(a0, a1, WALK + 1.0, WALK + 1.05, -0.3, 0.05, TIMBER, bevel=0.012, detail=False)
        face.box(a0, a1, 2.68, 2.75, -0.05, 0.01, IRON, detail=False)
        face.box(a0, a1, 1.95, 1.98, -0.03, -0.01, IRON, detail=False)
        for a in (a0 + 0.02, (a0 + a1) / 2, a1 - 0.04):
            face.box(a - 0.03, a + 0.04, WALK, 2.75, -0.06, 0.005, IRON, detail=False)
    for y in (0.95, 1.45, 1.95):
        deco(x0, x0 + 0.42, WALK + y, WALK + y + 0.03, z0, z1, TIMBER)
    f.box(0.4, 1.3, 2.3, 2.62, 0.0, 0.02, "timber_painted_cream", bevel=0.006)
    f.text("CHANDLERY", 0.85, 2.42, 0.021, 0.13, "timber_painted_navy", depth=0.003)


def cart():
    """The two-wheeled barrow that takes a net down to the boats."""
    x0, x1, z0, z1 = -24.2, -21.7, 17.05, 18.55
    blocker(x0, x1, WALK + 0.68, WALK + 0.98, z0 + 0.15, z1 - 0.15, surface="wood")  # its bed and wheels
    for z in (z0, z1 - 0.17):
        blocker(x0 + 0.47, x0 + 1.43, WALK, WALK + 1.0, z, z + 0.17, surface="wood")
    y, cz = WALK + 0.72, (z0 + z1) / 2
    for i in range(7):
        a, c = z0 + 0.2 + (z1 - z0 - 0.4) * i / 7, z0 + 0.2 + (z1 - z0 - 0.4) * (i + 1) / 7
        deco(x0 + 0.05, x1 - 0.35, y, y + 0.035, a + 0.004, c - 0.004, TIMBER)
    for z in (z0 + 0.24, z1 - 0.24):
        beam((x0 + 0.02, y - 0.05, z), (x1 + 0.35, y + 0.02, z), 0.07, 0.1, "timber_painted_blue")
        deco(x0 + 0.05, x1 - 0.35, y + 0.04, y + 0.2, z - 0.015, z + 0.015, "timber_painted_blue")
        deco(x1 - 0.5, x1 - 0.42, WALK, y, z - 0.04, z + 0.04, TIMBER)
    cx = x0 + 0.95
    tube([(cx, WALK + 0.52, z0 + 0.02), (cx, WALK + 0.52, z1 - 0.02)], 0.03, "rust_heavy", sides=8, detail=False)
    for z in (z0 + 0.08, z1 - 0.08):
        m = 20
        for i in range(m):
            t0, t1 = 2 * PI * i / m, 2 * PI * (i + 1) / m
            hull([(cx + r * math.cos(t), WALK + 0.52 + r * math.sin(t), z + e) for t in (t0, t1) for r in (0.44, 0.5) for e in (-0.03, 0.03)], TIMBER, True)
            hull([(cx + r * math.cos(t), WALK + 0.52 + r * math.sin(t), z + e) for t in (t0, t1) for r in (0.5, 0.515) for e in (-0.03, 0.03)], "rust_heavy", True)
        for i in range(10):
            t = 2 * PI * i / 10
            beam((cx + 0.06 * math.cos(t), WALK + 0.52 + 0.06 * math.sin(t), z), (cx + 0.45 * math.cos(t), WALK + 0.52 + 0.45 * math.sin(t), z), 0.03, 0.045, TIMBER, True)
        tube([(cx, WALK + 0.52, z - 0.07), (cx, WALK + 0.52, z + 0.07)], 0.075, TIMBER, sides=12)



def table():
    """The cutting table: canvas and headline rope are measured out on it."""
    x0, x1, z0, z1 = -27.0, -25.0, 13.5, 15.0
    blocker(x0, x1, WALK, WALK + 1.1, z0, z1, surface="wood")
    top = WALK + 0.98
    for i in range(6):
        a, c = z0 + (z1 - z0) * i / 6, z0 + (z1 - z0) * (i + 1) / 6
        baulk(x0, x1, top - 0.055, top - 0.004 * (i % 2), a + 0.003, c - 0.003)
    for x in (x0 + 0.14, x1 - 0.14):
        for z in (z0 + 0.14, z1 - 0.14):
            deco(x - 0.055, x + 0.055, WALK, top - 0.05, z - 0.055, z + 0.055, TIMBER, bevel=0.01)
        deco(x - 0.03, x + 0.03, top - 0.2, top - 0.055, z0 + 0.1, z1 - 0.1, TIMBER)
    for z in (z0 + 0.14, z1 - 0.14):
        deco(x0 + 0.1, x1 - 0.1, top - 0.2, top - 0.055, z - 0.03, z + 0.03, TIMBER)
    deco(x0 + 0.1, x1 - 0.1, WALK + 0.25, WALK + 0.28, z0 + 0.1, z1 - 0.1, TIMBER)
    for i, (z, r, colour) in enumerate(((z0 + 0.32, 0.13, (0.40, 0.32, 0.21)), (z0 + 0.62, 0.15, (0.46, 0.44, 0.38)), (z0 + 0.95, 0.12, (0.07, 0.10, 0.13)),
                                        (z0 + 0.46, 0.12, (0.13, 0.15, 0.10)))):
        roll(x0 + 0.16 + 0.05 * i, x1 - 0.18 - 0.04 * i, WALK + 0.28 + (r if i < 3 else 0.36), z, r, colour, seed=i)
    roll(x0 + 0.25, x1 - 0.5, top + 0.075, z1 - 0.28, 0.075, (0.44, 0.39, 0.29), seed=7)
    hull([(x, top + e, z) for x, z in ((x0 + 0.3, z0 + 0.25), (x1 - 0.6, z0 + 0.2), (x1 - 0.52, z1 - 0.27), (x0 + 0.27, z1 - 0.3)) for e in (0.0, 0.006)], "canvas_tan")


def workbench():
    x0, x1, z0, z1 = -32.55, -29.55, 8.6, SPLIT[0]
    clip(x0, x1, WALK, WALK + 0.92, z0, z1, "wood")
    for i in range(3):
        a, c = z0 + (z1 - z0) * i / 3, z0 + (z1 - z0) * (i + 1) / 3
        baulk(x0, x1, WALK + 0.85, WALK + 0.92 - 0.004 * (i % 2), a + 0.002, c - 0.002)
    for x in (x0 + 0.1, (x0 + x1) / 2, x1 - 0.1):
        for z in (z0 + 0.09, z1 - 0.09):
            deco(x - 0.05, x + 0.05, WALK, WALK + 0.86, z - 0.05, z + 0.05, TIMBER, bevel=0.01)
    deco(x0 + 0.05, x1 - 0.05, WALK + 0.66, WALK + 0.86, z0 + 0.04, z0 + 0.07, TIMBER)
    deco(x0 + 0.05, x1 - 0.05, WALK + 0.2, WALK + 0.23, z0 + 0.08, z1 - 0.05, TIMBER)
    deco(x0, x1, WALK + 1.15, WALK + 1.95, z1 - 0.045, z1 - 0.022, "timber_painted_cream")  # the tool board
    f, y = Face("x", z1 - 0.045, -1), WALK + 1.15
    for a in (x0 + 0.25, x0 + 0.42, x0 + 0.57, x0 + 0.70, x0 + 0.81):  # spanners by size
        n = 0.34 - 0.5 * (a - x0 - 0.25) * 0.6
        f.hull([(a + e, y + q, d) for e in (-0.011, 0.011) for q in (0.66 - n, 0.66) for d in (0.004, 0.014)], IRON)
        for q in (0.66 - n, 0.66):
            f.hull([(a + 0.026 * math.cos(t), y + q + 0.026 * math.sin(t), d) for t in (2 * PI * i / 8 for i in range(8)) for d in (0.002, 0.017)], IRON)
    a = x0 + 1.05  # a tenon saw and a panel saw
    for k, (w, h, q) in enumerate(((0.42, 0.10, 0.56), (0.62, 0.15, 0.22))):
        f.hull([(a + u, y + v, d) for u, v in ((0.0, q), (0.0, q + h), (w, q + h), (w, q + h * 0.45)) for d in (0.004, 0.008)], "steel_galv")
        f.hull([(a + u, y + v, d) for u, v in ((-0.12, q - 0.01), (-0.12, q + h * 0.7), (-0.05, q + h + 0.02), (0.02, q + h), (0.02, q)) for d in (0.0, 0.024)], "timber_painted_red")
    for a, q, w in ((x0 + 1.95, 0.36, 0.13), (x0 + 2.2, 0.32, 0.17), (x0 + 2.47, 0.40, 0.10)):  # hammers and a mallet
        f.box(a - 0.013, a + 0.013, y + 0.02 + (0.36 - q) * 0.5, y + q + 0.04, 0.008, 0.03, "rope_tan", bevel=0.004)
        f.box(a - w / 2, a + w / 2, y + q, y + q + (0.05 if w < 0.15 else 0.09), 0.002, 0.045, IRON if w < 0.15 else TIMBER, bevel=0.006)
    f.tube([(x0 + 2.72, y + 0.62, 0.02), (x0 + 2.72, y + 0.3, 0.02)], 0.012, "timber_painted_red", sides=7)
    f.tube([(x0 + 2.72, y + 0.3, 0.02), (x0 + 2.72, y + 0.12, 0.02)], 0.005, "steel_galv", sides=6)


def bench(x0, x1, z0, z1, y=UPPER, h=0.75):
    """A mending bench: a plank on trestles."""
    clip(x0, x1, y, y + h, z0, z1, "wood")
    along = x1 - x0 > z1 - z0
    baulk(x0, x1, y + h - 0.05, y + h, z0, z1)
    n = max(1, round((x1 - x0 if along else z1 - z0) / 1.3))
    for i in range(n + 1):
        for s in (0.0, 1.0):
            if along:
                x, z = x0 + 0.1 + (x1 - x0 - 0.2) * i / n, z0 + 0.07 + (z1 - z0 - 0.14) * s
            else:
                x, z = x0 + 0.07 + (x1 - x0 - 0.14) * s, z0 + 0.1 + (z1 - z0 - 0.2) * i / n
            deco(x - 0.035, x + 0.035, y, y + h - 0.05, z - 0.035, z + 0.035, TIMBER)


def gramophone(x, y, z):
    """A wind-up gramophone, its horn turned to the room."""
    deco(x - 0.19, x + 0.19, y, y + 0.17, z - 0.19, z + 0.19, "timber_painted_red", bevel=0.012)
    cyl(x, y + 0.17, y + 0.185, z, 0.15, "paint_black", sides=20, detail=True)
    tube([(x + 0.14, y + 0.17, z + 0.14), (x + 0.15, y + 0.36, z + 0.15), (x + 0.08, y + 0.42, z + 0.1)], 0.016, "brass", sides=7)
    tube([(x + 0.13, y + 0.3, z + 0.14), (x + 0.03, y + 0.2, z + 0.02)], 0.01, "brass", sides=6)
    a = (x + 0.08, y + 0.42, z + 0.1)
    axis = (-0.72, 0.5, -0.2)
    n = math.hypot(*axis)
    ax = [c / n for c in axis]
    u = (ax[2] / math.hypot(ax[0], ax[2]), 0.0, -ax[0] / math.hypot(ax[0], ax[2]))
    v = (ax[1] * u[2] - ax[2] * u[1], ax[2] * u[0] - ax[0] * u[2], ax[0] * u[1] - ax[1] * u[0])
    k = 16
    verts = [tuple(a[j] + ax[j] * t + (u[j] * math.cos(q) + v[j] * math.sin(q)) * r for j in range(3))
             for t, r in ((0.0, 0.016), (0.16, 0.035), (0.3, 0.075), (0.4, 0.14), (0.44, 0.21)) for q in (2 * PI * i / k for i in range(k))]
    rim = [(j * k + i, j * k + (i + 1) % k, (j + 1) * k + (i + 1) % k, (j + 1) * k + i) for j in range(4) for i in range(k)]
    for flip, tone in ((False, 0.75), (True, 1.0)):  # both sides of the horn
        PARTS.append({"kind": "painted", "look": "brass", "verts": verts, "faces": [tuple(reversed(f)) if flip else f for f in rim],
                      "colors": [(0.34 * tone, 0.21 * tone, 0.06 * tone, 1.0)] * len(verts), "smooth": True})


def sail():
    """A sail spread on the boards for a new cloth to be sewn in, one corner
    thrown back over itself."""
    x0, x1, z0, z1 = -23.6, -19.2, 13.3, 15.6
    n, m = 26, 14
    rows = []
    for j in range(m + 1):
        row = []
        for i in range(n + 1):
            u, v = i / n, j / m
            x = x0 + (x1 - x0) * u * (1 - 0.32 * v) + 0.16 * math.sin(v * 5)
            z = z0 + (z1 - z0) * v + 0.12 * math.sin(u * 6 + 1)
            y = UPPER + 0.008 + 0.055 * max(0.0, _noise(u * 7 + v * 2, v * 5, 95.0) - 0.45) + 0.02 * max(0.0, math.sin(u * 21 + v * 6)) * _noise(u * 3, v * 3, 96.0)
            if u + v > 1.62:  # the corner thrown back
                k = u + v - 1.62
                x, z, y = x - k * 2.6, z - k * 1.3, y + 0.05 + 0.05 * math.sin(k * 9)
            row.append((x, y, z))
        rows.append(row)
    cloth(rows, (0.36, 0.31, 0.22), 0.4, 6, both=True)
    for v in (0.28, 0.55):  # its seams
        tube([(x0 + (x1 - x0) * u * (1 - 0.32 * v) + 0.16 * math.sin(v * 5), UPPER + 0.03, z0 + (z1 - z0) * v + 0.12 * math.sin(u * 6 + 1)) for u in (k / 12 for k in range(10))],
             0.006, "rope_tan", sides=4)


def corking():
    """A head rope laid down the loft, corks being strung on it."""
    at = lambda t: (-31.2 + 9.0 * t + 0.1 * math.sin(t * 9), UPPER + 0.015, 4.55 + 0.22 * math.sin(t * 7 + 1))  # noqa: E731
    tube([at(k / 30) for k in range(31)], 0.012, "rope_tan", sides=5)
    for k in range(17):
        (x, y, z), t = at(0.05 + 0.034 * k), k
        tube([(x - 0.045, y + 0.035, z), (x + 0.045, y + 0.035, z + 0.012 * (t % 3 - 1))], 0.042, "boat_orange" if k % 4 else "rope_tan", sides=8)
    rng = random.Random(12)
    for k in range(9):  # those still to go on
        x, z, t = -24.9 + rng.uniform(-0.4, 0.4), 4.9 + rng.uniform(-0.25, 0.3), rng.uniform(0, 3)
        tube([(x - 0.045 * math.cos(t), UPPER + 0.042, z - 0.045 * math.sin(t)), (x + 0.045 * math.cos(t), UPPER + 0.042, z + 0.045 * math.sin(t))], 0.042, "boat_orange", sides=8)


def loft():
    """The long loft: mending benches by the windows, a stove, a bed."""
    # The boards: black with net tar and linseed at the walls, pale down the middle.
    x0, x1, z0, z1 = X0 + T, X1 - T, Z0 + T, Z1 - T
    ways = [[(-31.5, 11.0), (-28.1, 9.4), (-27.6, 5.0), (-22.0, 3.6), (-18.4, 5.0), (-18.9, 9.4), (-20.5, 13.0), (-27.5, 13.2), (-29.5, 17.4)], [(-27.6, 5.0), (-27.0, 0.6)], [(-28.1, 9.4), (-27.5, 13.2)]]
    finish.laid(x0, x1, z0, z1, UPPER + 0.004, "floor_timber", (0.36, 0.25, 0.17), (1.0, 0.93, 0.84), ways, holes=(HOLE,), step=0.8, wide=1.15, wear=0.9,
                blots=((-31.0, 17.6, 1.6, (0.06, 0.05, 0.05), 0.8), (-23.0, 8.2, 0.8, (0.08, 0.07, 0.06), 0.7), (-17.2, 11.0, 0.9, (0.05, 0.16, 0.18), 0.45)), seed=5)
    # Nets hauled up to the ties to dry, a colour to each boat.
    for p, q, look, k in (((-32.2, 6.95, 1.6), (-25.4, 6.95, 1.6), "paint_orange", 11), ((-23.8, 6.95, 1.6), (-15.8, 6.95, 1.6), "paint_teal", 12), ((-32.2, 6.95, 5.4), (-25.4, 6.95, 5.4), "paint_navy", 14),
                          ((-23.8, 6.95, 12.7), (-15.8, 6.95, 12.7), "paint_green", 16)):
        finish.swag(p, q, look, r=0.1, sag=0.42, tail=0.35, seed=k, floats="paint_yellow" if look == "paint_orange" else "paint_orange")
    bench(-22.7, -20.3, Z0 + T, Z0 + T + 0.62)
    bench(X1 - T - 0.6, X1 - T, 1.9, 4.4)
    bench(-27.2, -25.0, Z1 - T - 0.62, Z1 - T)
    # Nets hung to dry along the walls, clear of the windows, and the one on the
    # floor where the mender stopped, its edge still over the bench.
    net((X1 - T - 0.3, 6.85, 2.2), (X1 - T - 0.3, 6.95, 8.9), 2.1, "paint_teal", seed=1)
    net((X0 + T + 0.3, 6.9, -1.4), (X0 + T + 0.3, 6.8, 5.6), 1.9, "paint_green", seed=2)
    net((-26.4, 6.75, SPLIT[1] + 0.3), (-20.7, 6.85, SPLIT[1] + 0.3), 2.0, "paint_orange", seed=3)
    net((-22.4, 6.9, Z1 - T - 0.3), (-16.0, 6.75, Z1 - T - 0.3), 1.9, "paint_navy", seed=4)
    # The stove against the partition, its pipe up through the slates.
    x, z = -23.0, SPLIT[0] - 0.5
    clip(x - 0.32, x + 0.32, UPPER, UPPER + 0.85, z - 0.3, z + 0.3, "metal")
    deco(x - 0.5, x + 0.5, UPPER, UPPER + 0.03, z - 0.6, SPLIT[0], "kerb_stone", bevel=0.008)
    for a in (-0.24, 0.24):
        for c in (-0.2, 0.2):
            deco(x + a - 0.025, x + a + 0.025, UPPER + 0.03, UPPER + 0.17, z + c - 0.025, z + c + 0.025, IRON)
    deco(x - 0.3, x + 0.3, UPPER + 0.16, UPPER + 0.72, z - 0.26, z + 0.26, "paint_black", bevel=0.03)
    deco(x - 0.34, x + 0.34, UPPER + 0.72, UPPER + 0.77, z - 0.3, z + 0.3, IRON, bevel=0.01)
    deco(x - 0.16, x + 0.16, UPPER + 0.28, UPPER + 0.58, z - 0.285, z - 0.26, "rust_heavy", bevel=0.008)
    tube([(x, UPPER + 0.77, z + 0.12), (x, 8.7, z + 0.12)], 0.065, "rust_heavy", sides=12, detail=False)
    y = UPPER + 0.77
    light(x, UPPER + 0.42, z - 0.55, 0.3, (1.0, 0.5, 0.2), 2.6, False, shadow=False)
    gramophone(-15.75, UPPER + 0.75, 2.3)
    # An iron bed someone has made up, out of the draught.
    x0, x1, z0, z1 = X0 + T + 0.05, X0 + T + 2.0, 6.2, 7.05
    clip(x0, x1, UPPER, UPPER + 0.5, z0, z1, "wood", sight=False)
    for a in (x0, x1 - 0.04):
        h = 0.95 if a == x0 else 0.7
        for c in (z0 + 0.02, z1 - 0.02):
            tube([(a + 0.02, UPPER, c), (a + 0.02, UPPER + h, c)], 0.018, IRON, sides=7)
        tube([(a + 0.02, UPPER + h, z0 + 0.02), (a + 0.02, UPPER + h, z1 - 0.02)], 0.018, IRON, sides=7)
        for k in range(1, 6):
            c = z0 + (z1 - z0) * k / 6
            tube([(a + 0.02, UPPER + 0.3, c), (a + 0.02, UPPER + h, c)], 0.009, IRON, sides=5)
    top = UPPER + 0.44
    deco(x0 + 0.05, x1 - 0.05, UPPER + 0.28, top - 0.015, z0 + 0.03, z1 - 0.03, "canvas_tan", bevel=0.05)
    # A grey army blanket slept under and thrown back, its edge down the side.
    rows = []
    for j in range(15):
        a = x0 + 0.62 + (x1 - x0 - 0.68) * j / 14
        row = []
        for i in range(13):
            q = i / 12 * 1.2 - 0.3  # the first part hangs
            hump = 0.07 * _noise(a * 3.2, q * 3.4, 91.0) + 0.05 * math.exp(-(((a - x0 - 1.3) / 0.35) ** 2)) + (0.06 if j < 2 else 0.0)
            if q < 0:
                row.append((a + 0.02 * math.sin(i * 2 + j), top + hump * 0.6 + q * (0.9 + 0.2 * math.sin(j * 0.8)), z0 - 0.02 - 0.015 * math.sin(j * 1.9)))
            else:
                row.append((a, top + 0.01 + hump * min(1.0, 0.3 + q * 3), z0 - 0.01 + (z1 - z0) * min(1.0, q / 0.88)))
        rows.append(row)
    cloth(rows, (0.105, 0.105, 0.085), 0.35, 3, both=True)
    rows = [[(x0 + 0.08 + 0.36 * i / 7, top - 0.01 + 0.11 * (math.sin(PI * i / 7) * math.sin(PI * j / 8)) ** 0.45 * (1 - 0.35 * math.exp(-((i - 3.4) ** 2 + (j - 4) ** 2) / 4)),
              z0 + 0.12 + (z1 - z0 - 0.24) * j / 8) for i in range(8)] for j in range(9)]
    cloth(rows, (0.42, 0.39, 0.32), 0.2, 5, both=True)
    sail()
    corking()
    for i, (z, k, colour) in enumerate(((16.15, 0, (0.40, 0.33, 0.23)), (16.49, 0, (0.42, 0.39, 0.32)), (16.83, 0, (0.16, 0.10, 0.07)), (16.32, 1, (0.10, 0.12, 0.09)), (16.66, 1, (0.38, 0.31, 0.21)))):
        roll(-16.42 + 0.07 * (i % 3), -15.42, UPPER + 0.165 + 0.285 * k, z, 0.165, colour, seed=20 + i)  # bolts of sailcloth
    # What the fire dropped by the stair, and the rain on the boards.
    beam((-32.5, UPPER + 0.07, 11.6), (-30.6, UPPER + 0.07, 11.2), 0.12, 0.14, TAR)
    beam((-32.4, UPPER + 0.05, 10.9), (-31.1, UPPER + 0.19, 11.45), 0.08, 0.1, TAR)
    stain(-31.3, 17.8, 1.3, "floor_timber", False, y=UPPER, color=(0.09, 0.08, 0.07), w=0.5, rough=0.25, seed=5, stretch=1.3)
    stain(-29.6, 15.4, 0.7, "floor_timber", False, y=UPPER, color=(0.08, 0.075, 0.07), w=0.6, rough=0.25, seed=6, stretch=1.2)


def stands():
    """Collision for what dressing_net_loft.tscn stands on the floors."""
    low, up = WALK, UPPER
    for x0, x1, y0, h, z0, z1, surface in (
            (X0 + T, -31.9, low, 2.3, 3.4, 5.72, "metal"),  # shelves by the office door
            (-28.97, -27.42, low, 0.92, 17.75, 18.62, "wood"),  # tar barrels
            (-15.98, X1 - T, low, 0.75, 13.9, 15.55, "wood"),  # boxes by the east door
            (-23.0, -21.85, low, 0.9, 8.45, SPLIT[0], "wood"),  # crates against the cross wall
            (-23.62, -23.03, low, 1.0, 0.1, 2.0, "wood"),  # fish boxes and a chest by the store's wall
            (-21.6, -21.2, up, 0.6, -0.5, -0.1, "wood"),  # stools
            (-16.6, -16.2, up, 0.6, 2.5, 2.9, "wood"), (-26.4, -26.0, up, 0.6, 17.25, 17.65, "wood"),
            (-22.35, -21.9, up, 0.9, 8.25, 8.75, "wood"),  # the chair by the stove
            (-25.5, -24.4, up, 0.5, 8.35, SPLIT[0], "wood"), (-26.05, -23.05, low, 0.85, Z0 + T, -0.3, "wood"), (-16.45, X1 - T, up, 0.6, 15.98, 17.0, "wood")):
        clip(x0, x1, y0, y0 + h, z0, z1, surface, sight=False)


def build():
    b = Block(X0, X1, Z0, Z1, EAVE, BRICK)
    east(b)
    north(b)
    south(b)
    west(b)
    ragged_top(b)
    soot(b, "S", X0 + 0.02, -27.0, 3.9, EAVE - 0.02, seed=1, toward=-1)
    soot(b, "W", 11.6, Z1 - 0.4, 4.4, EAVE - 0.02, seed=2)
    b.emit()
    roofs(b)
    trusses()
    inside(b)
    stands()
