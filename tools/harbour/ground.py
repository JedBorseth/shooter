"""What lies flat on the ground: old setts showing through, asphalt repairs,
worn paint, drains, rust, tracks, and the damp foot of every wall.

All of it is looked at and nothing is felt: no piece has collision or stands
more than a centimetre proud. terrain.py draws the paving under it and calls
`build` here. Each kind of piece keeps to a height of its own, so no two that
can overlap share a plane:

    0.0025  the bays' joints (terrain.py)
    0.0035  sheets: another paving showing through
    0.0045  tar run into a seam
    0.0055  paint
    0.0060  drains, with their slots at 0.0078, and the rails' tar (hard.py, quay.py: up to 0.0070)
    0.0080  and up: what multiplies the ground under it (`film` here, plan.py's `stain`)
"""

from __future__ import annotations

import math
import random

from .plan import BASIN, CRATERS, DAMP, OIL, RAMPS, STREET, deco, shaded, stain

SHEET, TAR, PAINT, FILM = 0.0035, 0.0045, 0.0055, 0.0086
RUSTY = (0.66, 0.36, 0.2)  # what rust, algae and wash-down multiply the ground by, sRGB
ALGAE = (0.42, 0.52, 0.26)
SILT = (0.5, 0.44, 0.35)
WASH = (0.52, 0.5, 0.47)
WHITE, YELLOW = "marking_white", "marking_yellow"


def noise(x, z, size=1.0, seed=0.0):
    from .terrain import _noise
    return _noise(x / size, z / size, seed)


def over(*coats, rough=1.0):
    """Several (r, g, b, weight) coats, sRGB, one over the other, as one vertex mix."""
    out = [1.0, 1.0, 1.0]
    for *colour, w in coats:
        out = [c * (1.0 + (((q + 0.055) / 1.055) ** 2.4 - 1.0) * min(0.95, w * 1.45)) for c, q in zip(out, colour)]
    # `shaded` lifts a weight of 0.66 to 0.95: near enough the colour itself.
    return (*(1.055 * c ** (1 / 2.4) - 0.055 for c in out), 0.66, rough)


def _clear(x, z):
    """Metres of street-level ground left before a crater's broken edge, the
    dock, its ramp, the terrace or the rock bank (negative past it)."""
    from .hard import RAMP_UP, STEPS, TERRACE_RECT
    from .terrain import ROCKS, _reach
    best = 9.0
    a, b, c, d = TERRACE_RECT
    holes = [tuple(v + s * 0.44 for v, s in zip(BASIN, (-1, 1, -1, 1))), (a - 0.1, b + 0.1, c - 0.1, d + 0.1),
             (RAMP_UP[0] - 0.03, RAMP_UP[1] + 0.03, RAMP_UP[2] - 0.03, c), (STEPS[0], STEPS[1], d, STEPS[2])]
    holes += [(x0, x1, z0 - 0.31, z1 + 0.31) for x0, x1, z0, z1, _ in RAMPS]
    for x0, x1, z0, z1 in holes:
        out = max(x0 - x, x - x1, z0 - z, z - z1)
        best = min(best, out)
    for rock in ROCKS:
        if rock.inside(x, z):
            best = min(best, 0.35 - 12 * abs(rock.base(x, z) - STREET))
    for c in CRATERS:
        if abs(x - c[0]) < c[2] + 1.0 and abs(z - c[1]) < c[2] + 1.0:
            best = min(best, _reach(c, x, z))
    return best


# --- Pieces cut along a ragged line ----------------------------------------------------
class Cut:
    """Faces kept where a field is above zero, cut along the line where it is
    zero, so an outline is torn and not stepped."""

    def __init__(self, y, field, tone):
        self.y, self.field, self.tone = y, field, tone
        self.verts, self.mix, self.index, self.faces, self.seen = [], [], {}, [], {}

    def f(self, x, z):
        key = (round(x, 4), round(z, 4))
        if key not in self.seen:
            self.seen[key] = self.field(x, z)
        return self.seen[key]

    def vert(self, x, z, f):
        key = (round(x, 4), round(z, 4))
        if key not in self.index:
            self.index[key] = len(self.verts)
            self.verts.append((x, self.y, z))
            self.mix.append(self.tone(x, z, f))
        return self.index[key]

    def poly(self, corners):
        """Add a small polygon, less what lies under zero. True if any stayed."""
        fs = [self.f(*c) for c in corners]
        if max(fs) <= 0:
            return
        out = []
        for (a, fa), (b, fb) in zip(zip(corners, fs), zip(corners[1:] + corners[:1], fs[1:] + fs[:1])):
            if fa > 0:
                out.append((*a, fa))
            if (fa > 0) != (fb > 0):
                t = fa / (fa - fb)
                out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, 0.0))
        if len(out) > 2:
            self.faces.append([self.vert(*v) for v in out])

    def done(self, look):
        if self.faces:
            shaded(look, self.verts, self.faces, self.mix, (0.0, 1.0, 0.0), False)


def sheet(look, rect, field, seed=0.0, ragged=0.5, fine=0.28, y=SHEET, warm=0.0, dirt=0.35):
    """Another paving showing through the one that is drawn, where `field(x, z)`
    (metres inside its outline) is above zero, its edge broken by noise."""
    def edge(x, z):
        f = field(x, z) + ragged * (noise(x, z, 0.9, seed) - 0.5) + ragged * 0.8 * (noise(x, z, 0.28, seed + 1) - 0.5)
        return min(f, _clear(x, z) - 0.03)

    def tone(x, z, f):
        # Dirt in the broken joint, and the sheet's own dark and light patches.
        rim = max(0.0, 1.0 - f / 0.2)
        n = max(0.0, noise(x, z, 2.3, seed + 4) - 0.4)
        own = (1.0, 1.0 - 0.13 * warm, 1.0 - 0.3 * warm, 0.55 * warm)
        return over(own, (0.4, 0.36, 0.29, min(0.62, dirt * n * 1.6 + 0.5 * rim)), rough=1.0 + 0.25 * warm)

    from .terrain import _near, _thrown
    x0, x1, z0, z1 = rect
    craters = _near(rect)
    cut = Cut(y, edge, (lambda x, z, f: _thrown(craters, lambda x, z: tone(x, z, f))(x, z)) if craters else tone)

    def grid(a0, a1, b0, b1, step):
        nx, nz = max(1, round((a1 - a0) / step)), max(1, round((b1 - b0) / step))
        for i in range(nx):
            for k in range(nz):
                c0, c1 = a0 + (a1 - a0) * i / nx, a0 + (a1 - a0) * (i + 1) / nx
                d0, d1 = b0 + (b1 - b0) * k / nz, b0 + (b1 - b0) * (k + 1) / nz
                corners = [(c0, d0), (c0, d1), (c1, d1), (c1, d0)]
                if step > fine * 1.5:
                    probe = [cut.f(*c) for c in corners + [((c0 + c1) / 2, (d0 + d1) / 2)]]
                    if max(probe) < -0.7 * step:
                        continue
                    if min(probe) < 0.55 * step:
                        grid(c0, c1, d0, d1, step / 3)
                        continue
                cut.poly(corners)

    grid(x0, x1, z0, z1, fine * 3)
    cut.done(look)


def box_field(x0, x1, z0, z1):
    """Metres inside a rectangle."""
    return lambda x, z: min(x - x0, x1 - x, z - z0, z1 - z)


def seam(points, width=0.035, seed=0):
    """Tar run into a joint: a thin wandering ribbon, gone in places."""
    rng = random.Random(seed)
    for (ax, az), (bx, bz) in zip(points, points[1:]):
        long = math.dist((ax, az), (bx, bz))
        n = max(1, round(long / 0.3))
        ux, uz = (bx - ax) / long, (bz - az) / long
        verts, ring = [], []
        for i in range(n + 1):
            off, w = rng.uniform(-0.012, 0.012), width * rng.uniform(0.6, 1.5)
            x, z = ax + ux * long * i / n - uz * off, az + uz * long * i / n + ux * off
            verts += [(x - uz * w / 2, TAR, z + ux * w / 2), (x + uz * w / 2, TAR, z - ux * w / 2)]
            ring.append(_clear(x, z) > 0.03)
        faces = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(n) if ring[i] and ring[i + 1]]
        if faces:
            shaded("roof_felt", verts, faces, [(0.1, 0.1, 0.1, 0.3, 0.8)] * len(verts), (0.0, 1.0, 0.0), False)


def trench(x0, x1, z0, z1, seed=0):
    """A service trench made good: asphalt in a sawn slot, its edges sealed."""
    sheet("asphalt_worn", (x0 - 0.1, x1 + 0.1, z0 - 0.1, z1 + 0.1), box_field(x0, x1, z0, z1), seed=seed, ragged=0.05, dirt=0.15, fine=0.4)
    seam([(x0, z0), (x1, z0), (x1, z1), (x0, z1), (x0, z0)], 0.05, seed)


# --- Paint --------------------------------------------------------------------------------
def stroke(a, b, width, look=YELLOW, wear=0.42, seed=0.0, y=PAINT):
    """A painted line from a to b, worn through in flakes: more where wheels run."""
    long = math.dist(a, b)
    ux, uz = (b[0] - a[0]) / long, (b[1] - a[1]) / long

    def field(x, z):
        broad = noise(x, z, 1.7, seed + 7) - 0.5
        f = 0.6 * noise(x, z, 0.19, seed) + 0.4 * noise(x, z, 0.08, seed + 3) - wear + 0.09 - 0.55 * broad
        return min(f, (_clear(x, z) - 0.02) * 2) if y == PAINT else f

    def tone(x, z, f):
        thin = max(0.0, 1.0 - f / 0.42)
        return (0.47, 0.44, 0.39, 0.2 + 0.46 * thin, 1.15)

    cut = Cut(y, field, tone)
    n, m = max(1, round(long / 0.15)), max(1, round(width / 0.08))
    for j in range(m):
        run = None
        v0, v1 = width * (j / m - 0.5), width * ((j + 1) / m - 0.5)

        def quad(i0, i1, v0=v0, v1=v1):
            t0, t1 = long * i0 / n, long * i1 / n
            return [(a[0] + ux * t - uz * v, a[1] + uz * t + ux * v) for t, v in ((t0, v0), (t0, v1), (t1, v1), (t1, v0))]

        for i in range(n + 1):
            whole = i < n and min(cut.f(*c) for c in quad(i, i + 1)) > 0.02
            if whole and run is not None and i - run < 5:
                continue
            if run is not None:
                cut.poly(quad(run, i))
                run = None
            if whole:
                run = i
            elif i < n:
                cut.poly(quad(i, i + 1))
    cut.done(look)


def dashes(a, b, width, on, off, **kw):
    long = math.dist(a, b)
    t = 0.0
    while t < long - 0.2:
        e = min(long, t + on)
        stroke(*[(a[0] + (b[0] - a[0]) * q / long, a[1] + (b[1] - a[1]) * q / long) for q in (t, e)], width, **kw)
        t = e + off


def outline(x0, x1, z0, z1, width=0.1, **kw):
    h = width / 2
    for a, b in (((x0, z0 + h), (x1, z0 + h)), ((x0, z1 - h), (x1, z1 - h)), ((x0 + h, z0 + width), (x0 + h, z1 - width)), ((x1 - h, z0 + width), (x1 - h, z1 - width))):
        stroke(a, b, width, **kw)


def hatch(x0, x1, z0, z1, pitch=0.8, width=0.12, **kw):
    """Diagonal lines across a box, cut off at its edges."""
    k = x0 - (z1 - z0) + pitch / 2
    while k < x1:
        a, b = max(k, x0), min(k + z1 - z0, x1)
        if b - a > 0.25:
            stroke((a, z0 + a - k), (b, z0 + b - k), width, **kw)
        k += pitch


# Stencil letters as strokes in a cell 0.6 wide and 1 high, y up; the gaps are the stencil's bridges.
GLYPHS = {
    "A": "0,0 0,.8 .12,1 .25,1|.35,1 .48,1 .6,.8 .6,0|.1,.4 .5,.4", "B": "0,0 0,1|.1,1 .5,1 .6,.85 .6,.65 .5,.52 .1,.52|.5,.48 .6,.35 .6,.15 .5,0 .1,0",
    "C": "0,.44 0,.15 .12,0 .48,0 .6,.15 .6,.28|0,.56 0,.85 .12,1 .48,1 .6,.85 .6,.72", "D": "0,0 0,1|.12,1 .46,1 .6,.82 .6,.18 .46,0 .12,0",
    "E": "0,0 0,1|.1,1 .6,1|.1,.5 .48,.5|.1,0 .6,0", "F": "0,0 0,1|.1,1 .6,1|.1,.5 .48,.5",
    "G": "0,.44 0,.15 .12,0 .48,0 .6,.15 .6,.45 .36,.45|0,.56 0,.85 .12,1 .48,1 .6,.85", "H": "0,0 0,1|.6,0 .6,1|.1,.5 .5,.5",
    "I": ".3,0 .3,1", "K": "0,0 0,1|.1,.46 .58,1|.2,.52 .6,0", "L": "0,1 0,0|.1,0 .6,0", "M": "0,0 0,1 .26,.5|.34,.5 .6,1 .6,0",
    "N": "0,0 0,1|.05,.94 .55,.06|.6,0 .6,1", "O": "0,.44 0,.15 .12,0 .48,0 .6,.15 .6,.44|0,.56 0,.85 .12,1 .48,1 .6,.85 .6,.56",
    "P": "0,0 0,1|.1,1 .5,1 .6,.85 .6,.6 .5,.46 .1,.46", "Q": "0,0 0,1", "R": "0,0 0,1|.1,1 .5,1 .6,.85 .6,.62 .5,.48 .1,.48|.36,.4 .6,0",
    "S": "0,.12 .12,0 .48,0 .6,.13 .6,.36 .48,.5 .12,.5 0,.64 0,.87 .12,1 .48,1 .6,.88", "T": ".3,0 .3,.88|0,1 .6,1",
    "U": "0,1 0,.15 .12,0 .25,0|.35,0 .48,0 .6,.15 .6,1", "W": "0,1 .13,0 .27,.55|.33,.55 .47,0 .6,1", "Y": ".3,0 .3,.42|0,1 .27,.5|.33,.5 .6,1",
    "0": "0,.44 0,.15 .12,0 .48,0 .6,.15 .6,.44|0,.56 0,.85 .12,1 .48,1 .6,.85 .6,.56", "1": ".12,.8 .32,1 .32,0", "2": "0,.82 .12,1 .48,1 .6,.85 .6,.62 0,.06|.0,0 .6,0",
    "3": "0,.88 .12,1 .48,1 .6,.87 .6,.64 .48,.52 .22,.52|.5,.48 .6,.36 .6,.13 .48,0 .12,0 0,.12", "4": ".46,0 .46,1 0,.32|0,.27 .36,.27|.52,.27 .64,.27",
    "5": ".56,1 .06,1 .04,.58 .48,.58 .6,.44 .6,.14 .48,0 .12,0 0,.12", "6": ".56,.88 .46,1 .12,1 0,.85 0,.56|0,.44 0,.15 .12,0 .48,0 .6,.15 .6,.42 .48,.55 .12,.55",
    "7": "0,1 .6,1 .22,0", "8": "0,.44 0,.13 .12,0 .48,0 .6,.13 .6,.44|0,.58 0,.87 .12,1 .48,1 .6,.87 .6,.58|.1,.51 .5,.51",
}


def lettering(body, x, z, heading, size=0.8, look=WHITE, wear=0.36, seed=0.0, wide=1.0):
    """Stencilled letters on the ground, centred at (x, z), read by someone who
    looks along `heading` (degrees, 0 north, 90 east)."""
    t = math.radians(heading)
    fx, fz, rx, rz = math.sin(t), -math.cos(t), math.cos(t), math.sin(t)
    pitch, thick = 0.86 * size * wide, 0.15 * size
    left = -(len(body) * pitch - 0.26 * size * wide) / 2
    for i, c in enumerate(body):
        for line in GLYPHS.get(c, "").split("|"):
            pts = [tuple(float(v) for v in p.split(",")) for p in line.split()] if line else []
            pts = [(left + i * pitch + u * size * wide, (v - 0.5) * size) for u, v in pts]
            for j, (p, q) in enumerate(zip(pts, pts[1:])):
                long = math.dist(p, q)
                # Corners meet: a stroke that carries on runs half its width past its end.
                e0, e1 = (thick * 0.4 if j else 0.0), (thick * 0.4 if j < len(pts) - 2 else 0.0)
                du, dv = (q[0] - p[0]) / long, (q[1] - p[1]) / long
                p, q = (p[0] - du * e0, p[1] - dv * e0), (q[0] + du * e1, q[1] + dv * e1)
                stroke(*[(x + rx * u + fx * v, z + rz * u + fz * v) for u, v in (p, q)], thick, look=look, wear=wear, seed=seed)


# --- What multiplies the ground --------------------------------------------------------------
def film(points, width, colour, w, seed=0, one_sided=0, step=0.5, y=FILM, breaks=0.0, even=False):
    """A soft-edged stain along a path, `width` across, uneven along its length.
    `one_sided` (1 or -1) keeps it to one side, darkest on the line itself: the
    damp along a wall."""
    rng = random.Random(seed * 7919 + round(points[0][0] * 31 + points[0][1] * 17))
    line = []
    for (ax, az), (bx, bz) in zip(points, points[1:]):
        n = max(1, round(math.dist((ax, az), (bx, bz)) / step))
        line += [(ax + (bx - ax) * i / n, az + (bz - az) * i / n) for i in range(n)]
    line.append(points[-1])
    across = ((0.0, 1.0), (0.4, 0.62), (1.0, 0.0)) if one_sided else ((-0.5, 0.0), (-0.16, 1.0), (0.16, 1.0), (0.5, 0.0))
    verts, mix, n = [], [], len(line)
    for i, (x, z) in enumerate(line):
        p, q = line[max(0, i - 1)], line[min(n - 1, i + 1)]
        d = math.dist(p, q) or 1.0
        nx, nz = -(q[1] - p[1]) / d * (one_sided or 1), (q[0] - p[0]) / d * (one_sided or 1)
        reach = width * (1.0 if even else rng.uniform(0.55, 1.35))
        k = w * max(0.0, rng.uniform(0.55, 1.0) - breaks * (rng.random() < 0.4))
        k *= 1.0 if one_sided else min(1.0, i / 1.5, (n - 1 - i) / 1.5)
        for u, s in across:
            verts.append((x + nx * u * reach, y, z + nz * u * reach))
            mix.append((*colour, k * s, 1.0))
    c = len(across)
    faces = [(i * c + j, i * c + j + 1, (i + 1) * c + j + 1, (i + 1) * c + j) for i in range(n - 1) for j in range(c - 1)
             if y > 0.02 or y < 0 or min(_clear(*line[i]), _clear(*line[i + 1])) > 0]
    shaded("stain_mul", verts, faces, mix, (0.0, 1.0, 0.0), False)


def drain(x0, x1, z0, z1, seed=0):
    """A run of slotted iron gratings let in flush, rust bleeding out of it."""
    along = x1 - x0 > z1 - z0
    long = (x1 - x0) if along else (z1 - z0)
    n = max(1, round(long / 0.75))
    for i in range(n):
        t0, t1 = long * i / n + 0.006, long * (i + 1) / n - 0.006
        x, z = ((x0 + x1) / 2, (z0 + z1) / 2)
        cx, cz = (x0 + (t0 + t1) / 2, z) if along else (x, z0 + (t0 + t1) / 2)
        if _clear(cx, cz) < 0.5:
            continue
        box = (x0 + t0, x0 + t1, z0, z1) if along else (x0, x1, z0 + t0, z0 + t1)
        deco(box[0], box[1], STREET, 0.006, box[2], box[3], "steel_painted_dark", faces="top")
        for k in range(6):
            s = t0 + (t1 - t0) * (k + 0.5) / 6
            bar = (x0 + s - 0.022, x0 + s + 0.022, z0 + 0.035, z1 - 0.035) if along else (x0 + 0.035, x1 - 0.035, z0 + s - 0.022, z0 + s + 0.022)
            deco(bar[0], bar[1], STREET, 0.0078, bar[2], bar[3], "rubber", detail=True, faces="top")
    mid = ((x0, (z0 + z1) / 2), (x1, (z0 + z1) / 2)) if along else (((x0 + x1) / 2, z0), ((x0 + x1) / 2, z1))
    film(mid, 0.95, RUSTY, 0.3, seed=seed, y=0.0050, breaks=0.6)


# --- The foot of every wall --------------------------------------------------------------------
# Where a wall meets the ground outdoors, doorways left out: ("x": it runs along
# x at z = at, "z": along z at x = at), the side the ground is on, at, from, to,
# the ground's height. Listed from the built map's collision.
FEET = [
    ('x', -1, -29.5, -12.6, -9, 0), ('x', -1, -28, -9, 1, 0), ('x', -1, -28, 3.8, 10, 0), ('x', -1, -26, -35, -32, 0), ('x', -1, -26, -29.5, -26.5, 0),
    ('x', -1, -26, -24, -21, 0), ('x', -1, -26, -18.5, -15, 0), ('x', -1, -24, 14, 15.4, 0), ('x', -1, -24, 18, 34, 0), ('x', -1, -23.5, -41, -39.2, 0),
    ('x', -1, -21.5, 13.1, 14, 0), ('x', -1, -20.5, 34, 35.2, 0), ('x', -1, -18.5, 39.4, 41, 0), ('x', -1, -14, -36.9, -35, 0),
    ('x', -1, -12.3, 39.2, 41, 0), ('x', -1, -2, -33, -28.5, 0), ('x', -1, -2, -26.5, -15, 0), ('x', -1, 0, -41, -38.2, 0), ('x', -1, 0.8, 15, 17, 0),
    ('x', -1, 3, 17, 20.4, 0), ('x', -1, 3, 23.4, 34, 0), ('x', -1, 3.3, 34.1, 35.8, 0), ('x', -1, 9.8, 38, 41, 0), ('x', -1, 10, -10, -4.2, 0),
    ('x', -1, 10, -1.8, 1, 0), ('x', -1, 10, 4, 10, 0), ('x', -1, 11, -41, -38.5, 0), ('x', -1, 14, -34.4, -33, 0), ('x', -1, 24.4, 27.4, 29, 0.15),
    ('x', -1, 24.4, 32.3, 34.2, 0.15), ('x', -1, 25, 13, 24, 0), ('x', -1, 25, 24, 27.2, 0.06), ('x', -1, 25, 29, 32.3, 0.15),
    ('x', -1, 25, 34.2, 41, 0), ('x', -1, 26, -41, -24.6, 0), ('x', -1, 26, -24.6, -18.4, 0.15), ('x', -1, 26, -18.4, -13, 0), ('x', -1, 29, 3, 4.5, 0),
    ('x', -1, 32, 12, 12.9, 0.15), ('x', -1, 33, -13, -5.9, 0), ('x', -1, 33, -4.9, 12, 0.15), ('x', 1, -36, -13, -4, 0), ('x', 1, -36, 1, 13, 0),
    ('x', 1, -33, -41, -35.6, 0), ('x', 1, -33, -34.5, -28, 0), ('x', 1, -33, -23.5, -13, 0), ('x', 1, -31, 13, 16.2, 0), ('x', 1, -31, 18.7, 41, 0),
    ('x', 1, -30.2, -28, -23.5, 0), ('x', 1, -29.6, -35.6, -34.5, 0), ('x', 1, -29.3, 16.2, 18.7, 0), ('x', 1, -26, -11.5, -10, 0),
    ('x', 1, -20, -41, -39.2, 0), ('x', 1, -19, 13.1, 14, 0), ('x', 1, -15, -10, -7.5, 0), ('x', 1, -15, -4.5, 5.9, 0), ('x', 1, -15, 8.3, 10, 0),
    ('x', 1, -14, 39.4, 41, 0), ('x', 1, -11, 34, 35.2, 0), ('x', 1, -10, -36.9, -35, 0), ('x', 1, -9, -35, -27, 0), ('x', 1, -9, -24.5, -19, 0),
    ('x', 1, -9, -17, -15, 0), ('x', 1, -8.9, 39.2, 41, 0), ('x', 1, -7.4, -19, -17, 0), ('x', 1, -4, 14, 24.5, 0), ('x', 1, -4, 27, 34, 0),
    ('x', 1, 5.9, 34.1, 35.8, 0), ('x', 1, 7.5, -41, -38.2, 0), ('x', 1, 13, 38, 41, 0), ('x', 1, 14.6, -41, -38.5, 0), ('x', 1, 18, 15, 20, 0),
    ('x', 1, 18, 22.7, 27, 0.15), ('x', 1, 18, 30, 33.9, 0.15), ('x', 1, 19, -34.4, -32.9, 0), ('x', 1, 19, -32.9, -24.1, 0.15),
    ('x', 1, 19, -21.4, -20, 0.15), ('x', 1, 19, -18, -15, 0.15), ('x', 1, 19.4, 20, 22.6, 0), ('x', 1, 21, -24, -21.5, 0), ('x', 1, 24, -10, -0.7, 0),
    ('x', 1, 24, -0.7, 7.4, 0.15), ('x', 1, 30.6, 3, 4.5, 0), ('z', -1, -36.9, -14, -10, 0), ('z', -1, -35.6, -33, -29.6, 0),
    ('z', -1, -35, -26, -18.5, 0), ('z', -1, -35, -16, -14, 0), ('z', -1, -35, -10, -9, 0), ('z', -1, -34.4, 14, 19, 0), ('z', -1, -33, -2, 6, 0),
    ('z', -1, -33, 8, 14, 0), ('z', -1, -28, -33, -30.2, 0), ('z', -1, -24, 19, 20, 0.15), ('z', -1, -24, 20, 21, 0), ('z', -1, -19, -9, -7.4, 0),
    ('z', -1, -12.6, -29.5, -28, 0), ('z', -1, -10.4, -23.5, -21.9, 0), ('z', -1, -10, -26, -23.5, 0), ('z', -1, -10, -21.9, -20.6, 0),
    ('z', -1, -10, -18.2, -15, 0), ('z', -1, -10, 10, 15, 0), ('z', -1, -10, 17.4, 24, 0), ('z', -1, 3, 29, 30.6, 0), ('z', -1, 12, 32, 32.9, 0.15),
    ('z', -1, 13, -36, -31, 0), ('z', -1, 13, 25.6, 32, 0.15), ('z', -1, 13.1, -21.5, -19, 0), ('z', -1, 14, -24, -21.5, 0), ('z', -1, 14, -19, -14, 0),
    ('z', -1, 14, -11.5, -4, 0), ('z', -1, 15, 0.8, 5, 0), ('z', -1, 15, 9, 18, 0), ('z', -1, 16.2, -31, -29.3, 0), ('z', -1, 20, 18, 19.4, 0),
    ('z', -1, 38, 9.8, 13, 0), ('z', -1, 39.2, -12.3, -8.9, 0), ('z', -1, 39.4, -18.5, -14, 0), ('z', -1, 41, -31, -18.5, 0),
    ('z', -1, 41, -14, -12.3, 0), ('z', -1, 41, -8.9, 9.8, 0), ('z', -1, 41, 13, 25, 0), ('z', 1, -41, -33, -23.5, 0), ('z', 1, -41, -20, 0, 0),
    ('z', 1, -41, 7.5, 11, 0), ('z', 1, -41, 14.6, 26, 0), ('z', 1, -39.2, -23.5, -20, 0), ('z', 1, -38.5, 11, 14.6, 0), ('z', 1, -38.2, 0, 7.5, 0),
    ('z', 1, -34.5, -33, -29.6, 0), ('z', 1, -23.5, -33, -30.2, 0), ('z', 1, -21.5, 19, 20.5, 0.15), ('z', 1, -17, -9, -7.4, 0),
    ('z', 1, -15, -26, -17, 0), ('z', 1, -15, -14.5, -9, 0), ('z', 1, -15, -2, 10.8, 0), ('z', 1, -15, 14.4, 17.5, 0), ('z', 1, -14.4, 13.6, 14.4, 0),
    ('z', 1, -13, -36, -33, 0), ('z', 1, -13, 26, 33, 0), ('z', 1, -9, -29.5, -28, 0), ('z', 1, 4.5, 29, 30.6, 0.18), ('z', 1, 10, -28, -18.9, 0),
    ('z', 1, 10, -16.5, -15, 0), ('z', 1, 10, 10, 12.4, 0), ('z', 1, 10, 14.8, 21.4, 0), ('z', 1, 17, 0.8, 3, 0), ('z', 1, 18.7, -31, -29.3, 0),
    ('z', 1, 22.6, 18, 19.2, 0.15), ('z', 1, 34, -24, -20.5, 0), ('z', 1, 34, -8.4, -4, 0), ('z', 1, 34, 5.9, 13.2, 0), ('z', 1, 34, 16, 18, 0),
    ('z', 1, 35.2, -20.5, -11, 0), ('z', 1, 35.8, 3.3, 5.9, 0),
]


def feet():
    """Algae and silt gather where the broom and the wheels never reach: green
    on the shaded sides, brown on the sunny ones."""
    for i, (axis, side, at, a, b, y) in enumerate(FEET):
        pts = [(a, at), (b, at)] if axis == "x" else [(at, a), (at, b)]
        shade = axis == "x" and side < 0
        turn = side if axis == "x" else -side
        film(pts, 0.62 if shade else 0.42, ALGAE if shade or i % 3 == 0 else SILT, 0.62 if shade else 0.5, seed=i,
             one_sided=turn, y=y + (FILM if y < 0.01 else 0.02), breaks=0.35, step=0.9)


# --- Places -----------------------------------------------------------------------------------------
def hard():
    """The hard was laid in setts for carts, concreted for lorries, and dug up
    for every pipe since."""
    from .hard import CRANE_X, RAILS
    # The crane's rails still lie in their setts.
    for x in CRANE_X:
        for z0, z1 in RAILS[x]:
            sheet("setts", (x - 1.3, x + 1.3, z0 - 0.7, min(z1 + 0.7, 9.9)), box_field(x - 0.78, x + 0.78, z0 - 0.4, z1 + 0.4), seed=x, ragged=0.55, warm=0.6)
            film([(x, z0), (x, z1)], 0.9, RUSTY, 0.42, seed=round(x))
            for s in (-1, 1):
                if not (x < 0 and s > 0 and z0 < 0) and not (x > 0 and s < 0):  # the dock's edge is there
                    dashes((x + s * 1.15, z0 + 0.1), (x + s * 1.15, z1 - 0.1), 0.11, 1.5, 0.12, seed=x + s)
    # Where the passages' setts run out under the concrete.
    sheet("setts", (-15.0, -9.0, -15.0, -11.6), lambda x, z: min(-10.2 - x, -12.7 - z + 0.35 * (-x - 12.0)), seed=3, ragged=1.3, warm=0.7)
    sheet("setts", (9.4, 14.0, -15.0, -10.6), lambda x, z: min(x - 10.2, -11.7 - z), seed=5, ragged=1.4, warm=0.7)
    sheet("setts", (-15.0, -12.2, -10.4, -0.6), lambda x, z: min(-13.4 - x - 0.18 * abs(z + 5.5), z + 10.0, -1.0 - z), seed=6, ragged=1.0, warm=0.7)
    # The carters' way past the pub.
    sheet("setts", (-8.0, 7.6, 7.2, 10.0), lambda x, z: min(z - 8.55, x + 7.4, 7.0 - x), seed=8, ragged=0.9, warm=0.8)
    # Freight Lane's asphalt spills out through its mouth.
    sheet("asphalt_worn", (9.6, 14.0, -4.6, 3.6), lambda x, z: min(x - 11.6, z + 4.4 - 0.2 * (14 - x), 3.0 - z), seed=9, ragged=1.0)
    trench(-2.9, -1.9, -14.9, -11.85, 1)
    trench(4.4, 9.7, -13.1, -12.35, 2)
    trench(-14.8, -11.9, 3.6, 4.4, 3)
    drain(-6.6, 7.2, -14.32, -14.1, 1)
    drain(-3.9, 6.6, 5.12, 5.34, 2)
    # The working marks: the lifting bay under the hook, the way kept open past the office.
    stroke((-12.2, -12.0), (3.8, -12.0), 0.11, seed=2, wear=0.5)
    lettering("KEEP CLEAR", 1.2, -13.05, 0, 0.62, look=YELLOW, wear=0.4, seed=1)
    outline(9.9, 12.2, -10.2, -5.6, 0.1, look=WHITE, seed=4)
    lettering("7", 11.05, -9.0, 0, 1.1, seed=2)
    lettering("CRANE", -10.2, 3.7, 90, 0.6, look=YELLOW, seed=5)
    lettering("HARD 2", -12.6, 7.6, 90, 0.8, seed=6)
    hatch(-4.6, 6.4, 5.62, 6.5, 0.9, 0.12, seed=7, wear=0.5)
    # Oil and rust under the crane's bogies, and what the wash-down leaves.
    for x, z, r, c, w, s in ((8.75, -5.75, 0.8, OIL, 0.6, 2), (-9.0, 3.0, 0.65, OIL, 0.5, 4),
                             (11.1, -7.6, 0.8, OIL, 0.5, 5), (-13.0, 4.8, 1.0, DAMP, 0.35, 6), (2.6, 7.0, 1.2, RUSTY, 0.4, 7), (-4.4, -13.4, 0.7, OIL, 0.4, 8)):
        stain(x, z, r, "slipway_concrete", False, color=c, w=w, seed=s, stretch=1.4)
    tracks((-14.4, -6.2), (-12.2, -9.6), (-8.4, -13.0), (0.0, -13.1), (8.4, -13.4), (11.6, -16.0), gauge=1.5)
    tracks((14.0, -2.0), (12.7, -3.0), (12.0, -5.6), (10.9, -9.0), (11.4, -13.4), gauge=1.5)


def slope(look, rect, top, foot, head, seed=0.0):
    """A ramp's face, `foot` to `head` along x or z by `top(x, z)`: grooved for
    grip, worn pale and black by wheels, green along its sides and its low end."""
    x0, x1, z0, z1 = rect
    along = abs(top(x1, z0) - top(x0, z0)) > 1e-6
    long, wide = (x1 - x0, z1 - z0) if along else (z1 - z0, x1 - x0)
    n, m = max(4, round(long / 0.32)), max(4, round(wide / 0.34))
    verts, mix = [], []
    for i in range(n + 1):
        for j in range(m + 1):
            u, v = long * i / n, wide * j / m
            x, z = (x0 + u, z0 + v) if along else (x0 + v, z0 + u)
            y = top(x, z)
            low = 1.0 - (y - foot) / (head - foot)
            side = max(0.0, 1.0 - min(v, wide - v) / 0.6)
            wheel = max(0.0, 1.0 - abs(abs(v - wide / 2) - 0.75) / 0.42)
            n1, n2 = noise(x, z, 1.4, seed), noise(x, z, 0.5, seed + 2)
            verts.append((x, y, z))
            mix.append(over((1.0, 0.88, 0.7, 0.45), (*ALGAE, min(0.62, (0.75 * side + 0.45 * low * low) * (0.4 + n1))),
                            (0.3, 0.27, 0.23, min(0.6, 0.5 * wheel * n2 + 0.7 * max(0.0, n1 - 0.55))), rough=1.1))
    faces = [(i * (m + 1) + j, i * (m + 1) + j + 1, (i + 1) * (m + 1) + j + 1, (i + 1) * (m + 1) + j) for i in range(n) for j in range(m)]
    shaded(look, verts, faces, mix, (0.0, 1.0, 0.0), False)
    # Grooves across it, tarred with dirt.
    k = 0.3
    while k < long - 0.15:
        a = [(x0 + k + d, z) if along else (x, z0 + k + d) for d in (0.0, 0.028) for x, z in ((x0 + 0.24, z0 + 0.12), (x1 - 0.24, z1 - 0.12))]
        shaded("roof_felt", [(x, top(x, z) + 0.004, z) for x, z in a], [(0, 1, 3, 2)], [(0.4, 0.38, 0.33, 0.4, 1.0)] * 4, (0.0, 1.0, 0.0), False)
        k += 0.34


def tracks(*knots, gauge=1.6, w=0.2):
    """Where lorries always turn: two faint wet ribbons."""
    from .lanes import curve
    line = curve(*knots, step=1.4)
    for s in (-gauge / 2, gauge / 2):
        side = []
        for i, (x, z) in enumerate(line):
            p, q = line[max(0, i - 1)], line[min(len(line) - 1, i + 1)]
            d = math.dist(p, q) or 1.0
            side.append((x - (q[1] - p[1]) / d * s, z + (q[0] - p[0]) / d * s))
        film(side, 0.34, (0.12, 0.12, 0.12), w, seed=round(s * 10), step=1.4, even=True)


def quays():
    """The fish quay and its landing grid, the pier head, and the freight quay
    with its rails in setts and its box ground."""
    # Fish quay: a cart road of setts along the market's doors; lots painted to land fish on.
    sheet("setts", (-35.0, -14.6, -28.4, -26.0), lambda x, z: min(-27.05 - z, x + 34.6, -15.2 - x), seed=11, ragged=0.9, warm=0.8)
    drain(-33.6, -15.6, -28.72, -28.5, 3)
    stroke((-34.2, -32.15), (-28.4, -32.15), 0.13, seed=11, wear=0.45)
    stroke((-23.0, -32.15), (-13.6, -32.15), 0.13, seed=12, wear=0.45)
    for i, x in enumerate((-33.9, -32.0, -30.1)):
        outline(x, x + 1.8, -31.75, -29.55, 0.09, look=WHITE, seed=20 + i, wear=0.4)
        lettering(str(i + 1), x + 0.9, -30.65, 180, 0.85, seed=i)
    lettering("FISH ONLY", -25.4, -29.35, 180, 0.7, seed=13)
    lettering("KEEP CLEAR", -30.7, -27.75, 180, 0.5, look=YELLOW, seed=14)
    for x, z, r, s in ((-30.8, -28.9, 1.5, 1), (-25.2, -27.9, 1.5, 2), (-17.6, -27.9, 1.1, 3), (-32.6, -30.6, 1.0, 4)):
        stain(x, z, r, "quay_concrete", False, color=WASH, w=0.42, rough=0.5, seed=s, stretch=0.6)
    tracks((-39.0, -24.0), (-38.2, -28.6), (-33.0, -29.2), (-22.0, -29.0), (-12.0, -31.6), (-4.0, -31.8), gauge=1.5)
    # The market road's mouth, asphalt over the quay's first bays.
    sheet("asphalt_worn", (-41.0, -35.0, -29.6, -26.0), lambda x, z: min(-27.6 - z + 0.3 * (-38 - x), -35.6 - x), seed=12, ragged=1.1)
    trench(-37.4, -36.6, -32.9, -29.9, 4)
    # Pier head: the setts of the first pier round the light, and a trench out to it.
    sheet("setts", (-7.6, 5.0, -36.0, -30.6), lambda x, z: min(4.7 - math.hypot((x + 1.5) * 0.85, z + 34.6), z + 35.95), seed=14, ragged=0.9, warm=0.75)
    sheet("setts", (6.6, 13.0, -31.2, -28.0), lambda x, z: min(x - 8.6 + 0.4 * (-z - 29), -29.0 - z + 1.0, 13.0 - x), seed=15, ragged=1.2, warm=0.7)
    trench(1.4, 2.1, -31.2, -28.2, 5)
    drain(-12.0, 9.4, -28.62, -28.4, 4)
    stroke((-12.4, -35.05), (-6.8, -35.05), 0.13, seed=15, wear=0.45)
    stroke((4.4, -35.05), (11.2, -35.05), 0.13, seed=16, wear=0.45)
    lettering("NO PARKING", -0.7, -29.35, 0, 0.58, look=YELLOW, seed=17)
    for x, z, r, c, w, s in ((-9.8, -32.4, 1.1, OIL, 0.45, 1), (9.4, -33.4, 1.2, RUSTY, 0.5, 2), (0.4, -30.2, 1.5, WASH, 0.4, 3), (-11.8, -34.2, 1.3, ALGAE, 0.55, 4)):
        stain(x, z, r, "quay_concrete", False, color=c, w=w, seed=s, stretch=1.5)
    # Freight quay: rails in setts, box slots between them, the loaders' lane.
    sheet("setts", (15.0, 35.6, -28.1, -25.9), lambda x, z: min(0.72 - abs(z + 27.0), x - 15.3, 35.2 - x), seed=16, ragged=0.55, warm=0.6)
    sheet("setts", (20.4, 35.6, -31.0, -29.5), lambda x, z: min(0.7 - abs(z + 30.45), x - 20.8, 35.2 - x), seed=17, ragged=0.55, warm=0.6)
    film([(15.6, -27.0), (34.8, -27.0)], 0.95, RUSTY, 0.45, seed=5)
    film([(21.2, -30.45), (26.9, -30.45)], 0.95, RUSTY, 0.45, seed=6)
    outline(19.6, 25.66, -29.72, -27.9, 0.1, look=WHITE, seed=18, wear=0.4)
    lettering("08", 24.6, -28.8, 270, 0.95, seed=18)
    stroke((21.4, -31.0 + 0.24), (26.4, -31.0 + 0.24), 0.11, seed=19)
    lettering("CRANE", 21.6, -26.05, 90, 0.42, look=YELLOW, seed=20, wear=0.38)
    hatch(13.4, 18.0, -25.9, -24.35, 0.75, 0.12, seed=21, wear=0.45)
    trench(18.9, 19.7, -26.3, -24.2, 6)
    for x, z, r, c, w, s in ((23.4, -28.5, 0.8, OIL, 0.4, 1), (16.6, -28.5, 1.3, OIL, 0.5, 2), (30.2, -26.0, 1.2, RUSTY, 0.5, 3), (38.6, -27.4, 1.5, OIL, 0.4, 4),
                             (39.6, -30.0, 1.2, ALGAE, 0.5, 5), (14.6, -27.0, 1.0, RUSTY, 0.45, 6)):
        stain(x, z, r, "quay_concrete", False, color=c, w=w, seed=s, stretch=1.6)
    tracks((8.0, -32.0), (12.4, -29.0), (17.6, -28.2), (26.0, -28.6), (32.6, -25.0), (37.6, -24.4), (38.4, -18.0), gauge=1.8)
    tracks((19.4, -29.0), (23.0, -26.2), (29.0, -25.4), (36.4, -24.6), gauge=2.2, w=0.15)
    sheet("asphalt_worn", (34.0, 41.0, -27.4, -24.0), lambda x, z: min(-24.9 - z + 1.4 - abs(x - 37.6) * 0.25, x - 34.3), seed=18, ragged=1.2)


def roads():
    """The lorries' ground: bay lines in the forecourt, the market road, the
    freight road and yard."""
    kw = {"look": WHITE, "wear": 0.44}
    for z in (-9.0, -6.2):
        stroke((-40.7, z), (-38.4, z), 0.11, seed=z, **kw)
    lettering("SLOW", -36.95, -19.6, 180, 1.0, seed=30)
    dashes((-35.7, -25.4), (-35.7, -20.6), 0.1, 2.2, 0.9, seed=31, look=YELLOW)
    trench(-39.9, -39.0, -17.8, -11.4, 7)
    trench(-40.4, -36.6, 8.6, 9.4, 8)
    lettering("STOP", 37.6, 7.6, 0, 1.2, seed=32, wear=0.4)
    stroke((36.0, 6.4), (40.4, 6.4), 0.24, seed=32, **kw)
    dashes((37.4, -10.4), (37.4, -23.6), 0.1, 1.8, 1.2, seed=33, **kw)
    lettering("10", 38.2, 13.4, 0, 1.3, look=YELLOW, seed=34, wear=0.42)
    trench(35.4, 36.2, 9.0, 16.6, 9)
    trench(35.6, 40.6, -14.2, -13.4, 10)
    for x, z, r, s in ((-39.2, -7.6, 0.9, 1), (-37.2, -13.0, 0.8, 2), (37.0, -17.6, 1.0, 3), (39.4, -21.2, 0.9, 4), (36.6, 12.0, 1.0, 5), (-38.4, 21.8, 1.0, 6)):
        stain(x, z, r, "asphalt_worn", False, w=0.55, seed=s, stretch=1.5)
    tracks((36.8, 17.4), (37.8, 11.0), (37.4, 4.0), (37.8, -6.0), (37.2, -16.0), (38.0, -24.0), gauge=1.8)
    tracks((-37.6, -25.0), (-37.4, -17.0), (-37.0, -9.0), (-36.2, -3.0), (-37.2, 5.0), (-38.4, 14.0), gauge=1.7)


def terrace():
    """The loading terrace: a yellow edge to its drops, a bay to stand boxes in."""
    from .hard import TERRACE
    y = TERRACE + PAINT
    stroke((7.99, 4.2), (7.99, 5.5), 0.1, seed=41, y=y)
    stroke((11.5, 4.3), (11.5, 9.1), 0.1, seed=42, y=y)
    stain(9.4, 6.6, 1.0, "quay_concrete", False, y=TERRACE, w=0.45, seed=1, stretch=1.5)
    stain(10.6, 8.4, 0.9, "quay_concrete", False, y=TERRACE, color=RUSTY, w=0.5, seed=2, stretch=1.3)


def dock_floor():
    """The dock never dries: algae along its walls, rust under the hull."""
    from .plan import BASIN, DOCK
    x0, x1, z0, z1 = BASIN
    y = DOCK + FILM
    for pts, turn in (([(-4.0, z0), (x1, z0)], 1), ([(x1, z0), (x1, -4.4)], 1), ([(x1, -1.4), (x1, z1)], 1), ([(-4.0, z1), (x1, z1)], -1)):
        film(pts, 1.1, ALGAE, 0.72, seed=round(pts[0][0] * 3 + pts[1][1]), one_sided=turn, y=y)
    for x, z, r, c, s in ((2.8, -8.6, 1.6, RUSTY, 1), (4.6, -2.6, 1.4, RUSTY, 2), (5.6, 1.6, 1.5, ALGAE, 3), (4.8, -6.2, 1.2, OIL, 4), (3.4, 2.8, 1.2, WASH, 5)):
        stain(x, z, r, "slipway_concrete", False, y=DOCK, color=c, w=0.5, seed=s, stretch=1.3)


def build():
    feet()
    hard()
    quays()
    roads()
    terrace()
    dock_floor()
