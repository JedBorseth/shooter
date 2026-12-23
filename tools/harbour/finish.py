"""What finishes a room: floors laid in one skin that shows where people walk,
toned ceilings, and the few big things a room is known by.

Everything here is seen, not touched. Floors are flat; whatever hangs clears
2.3 m, so nothing narrows a way through.
"""

from __future__ import annotations

import math
import random

from .containers import painted
from .plan import PARTS, PI, WALK, deco, tube
from .terrain import _noise


def _near(x, z, line):
    """How far (x, z) is from a polyline."""
    best = 1e9
    for (ax, az), (bx, bz) in zip(line, line[1:]):
        dx, dz = bx - ax, bz - az
        t = max(0.0, min(1.0, ((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz)))
        best = min(best, math.hypot(x - ax - dx * t, z - az - dz * t))
    return best


def _lines(a0, a1, step, cuts):
    """Grid lines from a0 to a1 about `step` apart that also fall on `cuts`."""
    at = sorted({a0, a1, *[c for c in cuts if a0 < c < a1]})
    out = [a0]
    for p, q in zip(at, at[1:]):
        n = max(1, round((q - p) / step))
        out += [p + (q - p) * i / n for i in range(1, n + 1)]
    return out


def laid(x0, x1, z0, z1, y, look, coat, bare=(0.95, 0.92, 0.88), paths=(), blots=(), holes=(), step=1.0, wide=0.95, wear=0.85,
         edge=0.3, gloss=(0.7, 1.1), seed=0, up=1):
    """A floor (or with `up` -1 a ceiling) in one skin over `look`: `coat` (a
    colour the look is multiplied by: varnish, floor paint) worn to `bare`
    along `paths` (polylines from door to door), dirty at the walls. `blots`
    (x, z, radius, colour, weight) are stains with a cause; `holes` are left out."""
    xs = _lines(x0, x1, step, [v for h in holes for v in h[:2]])
    zs = _lines(z0, z1, step, [v for h in holes for v in h[2:]])
    verts, cols = [], []
    for z in zs:
        for x in xs:
            n = _noise(x * 0.8 + seed, z * 0.8, 131.0)
            fine = _noise(x * 2.9, z * 2.9 + seed, 132.0)
            w = max((math.exp(-((_near(x, z, line) / wide) ** 2)) for line in paths), default=0.0)
            w = min(1.0, wear * w * (0.7 + 0.6 * n))
            c = [a * (1 - w) + b * w for a, b in zip(coat, bare)]
            rim = min(x - x0, x1 - x, z - z0, z1 - z)
            k = (0.84 + 0.3 * fine) * (1.0 - edge * math.exp(-((rim / 0.55) ** 2)))
            c = [v * k for v in c]
            rough = gloss[0] * (1 - w) + gloss[1] * w
            for bx, bz, r, colour, weight in blots:
                q = weight * math.exp(-(((x - bx) ** 2 + (z - bz) ** 2) / (r * r)))
                c = [v * (1 - q) + b * q for v, b in zip(c, colour)]
            verts.append((x, y, z))
            cols.append((*c, rough))
    m = len(xs)
    faces = []
    for j in range(len(zs) - 1):
        for i in range(m - 1):
            cx, cz = (xs[i] + xs[i + 1]) / 2, (zs[j] + zs[j + 1]) / 2
            if not any(h[0] < cx < h[1] and h[2] < cz < h[3] for h in holes):
                faces.append((j * m + i, j * m + i + 1, (j + 1) * m + i + 1, (j + 1) * m + i))
    painted(look, verts, faces, cols, (0, up, 0), smooth=True)


def chequer(x0, x1, z0, z1, y, one, two, size=0.45, paths=(), seed=0, look="floor_vinyl", lost=0.0):
    """Tiles in two colours, trodden dull along `paths`, a few of them gone."""
    rng = random.Random(seed)
    nx, nz = max(1, round((x1 - x0) / size)), max(1, round((z1 - z0) / size))
    dx, dz = (x1 - x0) / nx, (z1 - z0) / nz
    verts, cols, faces = [], [], []
    for j in range(nz):
        for i in range(nx):
            if rng.random() < lost:
                continue
            x, z = x0 + i * dx, z0 + j * dz
            w = max((math.exp(-((_near(x, z, line) / 0.8) ** 2)) for line in paths), default=0.0) * 0.45
            k = rng.uniform(0.82, 1.0)
            c = tuple(k * (v * (1 - w) + 0.26 * w) for v in ((one, two)[(i + j) % 2]))
            b = len(verts)
            verts += [(x, y, z), (x + dx, y, z), (x + dx, y, z + dz), (x, y, z + dz)]
            cols += [(*c, 1.15 + 0.4 * w)] * 4
            faces.append((b, b + 1, b + 2, b + 3))
    painted(look, verts, faces, cols, (0, 1, 0))


def strip(points, y, width, colour, look="floor_timber", rough=1.0):
    """A line painted or chalked on a floor through `points` (x, z)."""
    verts, faces = [], []
    for i, (x, z) in enumerate(points):
        p, q = points[max(0, i - 1)], points[min(len(points) - 1, i + 1)]
        l = math.hypot(q[0] - p[0], q[1] - p[1]) or 1.0
        nx, nz = -(q[1] - p[1]) / l * width / 2, (q[0] - p[0]) / l * width / 2
        verts += [(x + nx, y, z + nz), (x - nx, y, z - nz)]
        if i:
            b = 2 * i
            faces.append((b - 2, b - 1, b + 1, b))
    painted(look, verts, faces, [(*colour, rough)] * len(verts), (0, 1, 0))


def threshold(x0, x1, z0, z1, y=WALK, look="timber_weathered"):
    """A worn sill let into the floor of a doorway: proud by a few millimetres."""
    deco(x0, x1, y - 0.02, y + 0.007, z0, z1, look, bevel=0.004)


TWINE = {"paint_orange": (0.40, 0.095, 0.018), "paint_green": (0.022, 0.17, 0.085), "paint_teal": (0.02, 0.19, 0.20), "paint_navy": (0.03, 0.075, 0.24)}


def twine(points, r, colour):
    """A strand of dyed twine through points: three sides, matt cloth, no paint to chip."""
    rings = []
    for i, p in enumerate(points):
        a, b = points[max(0, i - 1)], points[min(len(points) - 1, i + 1)]
        d = [q - o for o, q in zip(a, b)]
        flat = math.hypot(d[0], d[2])
        side = (-d[2] / flat, 0.0, d[0] / flat) if flat > 1e-4 else (1.0, 0.0, 0.0)
        long = math.hypot(flat, d[1]) or 1.0
        up = ((side[1] * d[2] - side[2] * d[1]) / long, (side[2] * d[0] - side[0] * d[2]) / long, (side[0] * d[1] - side[1] * d[0]) / long)
        rings.append([tuple(o + r * (u * math.cos(t) + v * math.sin(t)) for o, u, v in zip(p, side, up)) for t in (0.5, 2.6, 4.7)])
    loft(rings, "fabric_white", [(*colour, 1.3)] * len(rings))


def swag(a, b, look, r=0.075, sag=0.45, tail=0.5, seed=0, floats="paint_orange", rope="rope_tan"):
    """A net gathered into a hank and slung from a to b to dry: strands of twine
    wound round each other, slack bights fallen out of them, corks, lashings."""
    rng = random.Random(seed)
    phase = rng.uniform(0, 6)
    length = math.dist(a, b)
    ux, uz = (b[0] - a[0]) / length, (b[2] - a[2]) / length
    colour, lash = TWINE[look], 4

    def top(t):
        x, y, z = (p + (q - p) * t for p, q in zip(a, b))
        return x, y - sag * 4 * t * (1 - t) - 0.05 * abs(math.sin(PI * lash * t)), z

    def off(t, c, v):
        x, y, z = top(t)
        return x - uz * c, y + v, z + ux * c

    fat = lambda t: r * (0.75 + 0.55 * abs(math.sin(PI * lash * t)))  # noqa: E731
    n = 6
    rings = [[off(i / n, 0.8 * fat(i / n) * math.cos(2 * PI * k / 5), fat(i / n) * (math.sin(2 * PI * k / 5) - 0.6)) for k in range(5)] for i in range(n + 1)]
    loft(rings, "fabric_white", [(*(q * 0.42 for q in colour), 1.3)] * (n + 1))
    m = 7
    for k in range(5):  # the strands on its outside
        pts, turn, slack = [], rng.uniform(-3.5, 3.5), rng.uniform(0.95, 1.35)
        for i in range(m + 1):
            t = i / m
            q = 2 * PI * k / 5 + turn * t + 0.5 * math.sin(t * 11 + k + phase)
            pts.append(off(t, slack * fat(t) * 0.85 * math.cos(q), slack * fat(t) * (math.sin(q) - 0.6)))
        twine(pts, r * (0.20 + 0.10 * (k % 3)), [v * (0.8 + 0.12 * (k % 3)) for v in colour])
    for i in range(lash + 1):
        t = min(0.99, max(0.01, i / lash))
        tube([off(t, 0.0, 0.10), off(t, r * 1.0, -r * 0.6), off(t, 0.0, -r * 1.9), off(t, -r * 1.0, -r * 0.6), off(t, 0.0, 0.10)], 0.012, rope, sides=3)
    tube([(a[0], a[1] + 0.2, a[2]), a, *[off(k / 4, 0.0, 0.09) for k in range(1, 4)], b, (b[0], b[1] + 0.2, b[2])], 0.013, rope, sides=3)
    for i in range(lash):
        t0, t1 = (i + rng.uniform(0.05, 0.25)) / lash, (i + rng.uniform(0.75, 0.95)) / lash
        for e in range(2):  # bights of it, slack
            low = r * (1.6 + 1.1 * e) * rng.uniform(0.85, 1.15)
            twine([off(t0 + (t1 - t0) * u / 3, (e - 0.5) * r * 0.6, -r - low * math.sin(PI * u / 3)) for u in range(4)], 0.0065, colour)
        if floats:
            x, y, z = off((t0 + t1) / 2, 0.0, -r * rng.uniform(2.6, 3.6))
            tube([(x - ux * 0.05, y, z - uz * 0.05), (x + ux * 0.05, y - 0.02, z + uz * 0.05)], 0.042, floats, sides=5)
    if tail:  # the end hangs, unravelling
        for k in range(3):
            q = 2 * PI * k / 3
            x, y, z = b
            twine([(x + r * 0.5 * math.cos(q), y - r * 0.5, z + r * 0.5 * math.sin(q)), (x + r * 0.55 * math.cos(q + 0.7), y - tail * 0.5, z + r * 0.55 * math.sin(q + 0.7)),
                  (x + r * 0.8 * math.cos(q + 1.2), y - tail * (0.8 + 0.1 * k), z + r * 0.8 * math.sin(q + 1.2))], r * 0.28, colour)


FLAG = {"red": (0.60, 0.035, 0.025), "blue": (0.03, 0.09, 0.42), "yellow": (0.80, 0.46, 0.03), "white": (0.72, 0.69, 0.58),
        "black": (0.03, 0.03, 0.035), "green": (0.03, 0.26, 0.11)}


def flags(a, b, count, size=0.34, sag=0.12, seed=0):
    """Signal flags on a line from a to b, two colours each, both sides."""
    rng = random.Random(seed)
    at = lambda t: tuple(p + (q - p) * t - (sag * 4 * t * (1 - t) if i == 1 else 0) for i, (p, q) in enumerate(zip(a, b)))  # noqa: E731
    tube([at(k / 8) for k in range(9)], 0.007, "rope_tan", sides=4)
    length = math.dist(a, b)
    pairs = (("red", "white"), ("blue", "yellow"), ("white", "blue"), ("yellow", "red"), ("green", "white"), ("black", "yellow"), ("red", "yellow"))
    w = size / length
    for i in range(count):
        t0 = (i + 0.5) / count - w / 2
        c0, c1 = pairs[(i * 3 + seed) % len(pairs)]
        kind = (i + seed) % 3
        verts, cols, faces = [], [], []
        lean = rng.uniform(-0.03, 0.03)
        nu, nv = ((2, 1), (1, 3), (3, 3))[kind]  # halves, bars, a square in the middle
        for r in range(nv):
            for c in range(nu):
                u0, v0 = c / nu, r / nv
                first = (c == 0) if kind == 0 else (r != 1) if kind == 1 else (c != 1 or r != 1)
                colour = tuple(v * rng.uniform(0.8, 1.0) for v in FLAG[c0 if first else c1])
                k = len(verts)
                for u, v in ((u0, v0), (u0 + 1 / nu, v0), (u0 + 1 / nu, v0 + 1 / nv), (u0, v0 + 1 / nv)):
                    x, y, z = at(t0 + u * w)
                    out = 0.035 * math.sin(u * 5 + i) * v + lean * v
                    dx, dz = (b[2] - a[2]) / length, -(b[0] - a[0]) / length
                    verts.append((x + dx * out, y - size * 0.8 * v, z + dz * out))
                    cols.append((*colour, 1.1))
                faces.append((k, k + 1, k + 2, k + 3))
        n = ((b[2] - a[2]) / length, 0.0, -(b[0] - a[0]) / length)
        painted("fabric_white", verts, faces, cols, n)
        painted("fabric_white", verts, faces, cols, tuple(-v for v in n))


def loft(rings, look, colours, smooth=True):
    """A skin through closed rings of points (the same count each), its ends shut."""
    m = len(rings[0])
    verts = [p for r in rings for p in r]
    c = [sum(v[i] for v in verts) / len(verts) for i in range(3)]
    cols = [(*colours[j], 0.8) if len(colours[j]) == 3 else colours[j] for j in range(len(rings)) for _ in range(m)]
    for j in range(len(rings) - 1):
        mid = [sum(p[i] for p in rings[j] + rings[j + 1]) / (2 * m) for i in range(3)]
        for i in range(m):
            f = (j * m + i, j * m + (i + 1) % m, (j + 1) * m + (i + 1) % m, (j + 1) * m + i)
            at = [sum(verts[k][q] for k in f) / 4 for q in range(3)]
            _LOFT.append((f, tuple(p - q for p, q in zip(at, mid))))
    from .containers import _wound
    faces = [f if _wound(verts, f, n) else tuple(reversed(f)) for f, n in _LOFT]
    _LOFT.clear()
    for j in (0, len(rings) - 1):
        at = [sum(p[i] for p in rings[j]) / m for i in range(3)]
        f = tuple(range(j * m, j * m + m))
        faces.append(f if _wound(verts, f, tuple(p - q for p, q in zip(at, c))) else tuple(reversed(f)))
    PARTS.append({"kind": "painted", "look": look, "verts": verts, "faces": faces, "colors": cols, "smooth": smooth})


_LOFT: list = []


def gilt_cod(x, y, z, length=2.3, hang=1.2):
    """The market's carved cod, gilded, hung over the slabs along z: its nose north."""
    gold, belly = (0.62, 0.30, 0.035), (0.78, 0.50, 0.12)
    prof = ((0.0, 0.03, 0.0), (0.05, 0.10, -0.01), (0.14, 0.17, -0.02), (0.28, 0.205, -0.03), (0.42, 0.19, -0.02), (0.58, 0.14, 0.0),
            (0.74, 0.085, 0.01), (0.88, 0.045, 0.01), (0.93, 0.04, 0.01))
    rings, cols = [], []
    for t, r, dy in prof:
        rings.append([(x + 0.62 * r * math.cos(a), y + dy + r * math.sin(a), z + (t - 0.5) * length) for a in (2 * PI * k / 12 for k in range(12))])
        cols.append(tuple(g * 0.8 + b * 0.2 for g, b in zip(gold, belly)) if 0.2 < t < 0.7 else gold)
    loft(rings, "steel_painted", [(*c, 0.55) for c in cols])

    def fin(pts, colour=gold):
        for s in (-1, 1):
            painted("steel_painted", [(x + s * 0.012, y + b, z + (a - 0.5) * length) for a, b in pts], [tuple(range(len(pts)))], [(*colour, 0.6)] * len(pts), (s, 0, 0))
    fin(((0.90, 0.03), (1.04, 0.22), (1.0, 0.0), (0.90, -0.02)))
    fin(((0.90, 0.02), (1.0, 0.0), (1.04, -0.20), (0.90, -0.02)))
    for a, b, h in ((0.24, 0.40, 0.14), (0.43, 0.60, 0.11), (0.63, 0.80, 0.085)):  # a cod's three back fins
        base = 0.16 - 0.17 * (a - 0.24)
        fin(((a, base), (a + 0.04, base + h), (b, base - 0.045), (b - 0.01, base - 0.07)))
    for a, b, h in ((0.48, 0.62, 0.12), (0.66, 0.80, 0.08)):
        base = -0.18 + 0.27 * (a - 0.48)
        fin(((a, base), (b, base + 0.05), (a + 0.05, base - h)))
    for s in (-1, 1):  # eye, gill, the pale line down its side
        tube([(x + s * 0.075, y + 0.045, z - 0.39 * length), (x + s * 0.10, y + 0.045, z - 0.39 * length)], 0.03, "paint_black", sides=10)
        tube([(x + s * 0.112, y + 0.11, z - 0.29 * length), (x + s * 0.126, y - 0.02, z - 0.275 * length), (x + s * 0.10, y - 0.14, z - 0.30 * length)], 0.011, "paint_oxide", sides=5)
    tube([(x, y - 0.13, z - 0.43 * length), (x, y - 0.24, z - 0.42 * length)], 0.009, "paint_yellow", sides=5)
    for t in (0.3, 0.68):
        tube([(x, y + 0.12, z + (t - 0.5) * length), (x, y + hang, z + (t - 0.5) * length)], 0.008, "steel_painted_dark", sides=5)


def propeller(face, a, y, r=0.72, d=0.05, blades=3):
    """A bronze screw bolted flat to a wall: raked blades, one with its tip bitten off by a rock."""
    bronze, worn = (0.44, 0.205, 0.05), (0.66, 0.37, 0.12)
    p, q = face.point(0, 0, 0), face.point(0, 0, 1)
    out = tuple(v - u for u, v in zip(p, q))
    n = 9
    for b in range(blades):
        t = PI / 2 + 0.25 + b * 2 * PI / blades
        c, s = math.cos(t), math.sin(t)
        verts, cols = [], []
        reach = 0.90 if b == 1 else 1.0
        for i in range(n + 1):
            f = i / n
            q1 = r * (0.16 + (reach - 0.16) * f)
            half = r * (0.10 + 0.30 * math.sin(PI * min(1.0, f * 0.86 + 0.06)) ** 0.9) * (1.0 if f < 0.8 else math.sqrt(max(0.02, 1 - ((f - 0.8) / 0.2) ** 2)))
            skew = r * 0.34 * f * f
            for k, e in ((-1, 0.0), (-0.3, 0.05), (0.4, 0.09), (1, 0.12)):
                u = skew + k * half
                verts.append(face.point(a + q1 * c - u * s, y + q1 * s + u * c, d + e * (1 - 0.45 * f)))
                w = abs(k) ** 3 * 0.8 + 0.2 * f
                cols.append((*(m * (1 - w) + g * w for m, g in zip(bronze, worn)), 0.7))
        faces = [(i * 4 + k, i * 4 + k + 1, (i + 1) * 4 + k + 1, (i + 1) * 4 + k) for i in range(n) for k in range(3)]
        painted("steel_painted", verts, faces, cols, out, smooth=True)
        painted("steel_painted", verts, faces, cols, tuple(-v for v in out), smooth=True)
    rings = []
    for q1, d1 in ((0.20, 0.0), (0.20, 0.13), (0.15, 0.20), (0.07, 0.27)):
        rings.append([face.point(a + q1 * r * math.cos(2 * PI * k / 14), y + q1 * r * math.sin(2 * PI * k / 14), d1) for k in range(14)])
    loft(rings, "steel_painted", [(*bronze, 0.7)] * 3 + [(*worn, 0.6)])


def dial(face, a, y, r, ring, plate, ink, marks, hands, letters=(), d=0.03):
    """A round instrument on a wall: `hands` are (angle clockwise from up,
    length, width, look), `letters` (word, angle)."""
    disc = lambda q, d0, d1, look: face.tube([(a, y, d0), (a, y, d1)], q, look, sides=20, detail=False)  # noqa: E731
    disc(r, 0.0, d + 0.02, ring)
    disc(r * 0.9, d + 0.02, d + 0.026, plate)
    right = 1 if (face.axis == "x") == (face.out > 0) else -1  # which way along the wall is the reader's right
    for k in range(marks):
        t = 2 * PI * k / marks
        s, c = math.sin(t) * right, math.cos(t)
        q0 = 0.74 if marks <= 12 or k % 4 == 0 else 0.81
        face.tube([(a + r * q0 * s, y + r * q0 * c, d + 0.028), (a + r * 0.87 * s, y + r * 0.87 * c, d + 0.028)], 0.012 * r / 0.5, ink, sides=4)
    for word, t in letters:
        s, c = math.sin(t) * right, math.cos(t)
        face.text(word, a + r * 0.58 * s, y + r * 0.58 * c - 0.07 * r / 0.5, d + 0.027, 0.2 * r / 0.5, ink, depth=0.003, detail=True)
    for t, l, w, look in hands:
        s, c = math.sin(t) * right, math.cos(t)
        face.hull([(a + s * q * r + c * e * right, y + c * q * r - s * e * right, d + 0.034 + g) for q, ww in ((-0.2, w), (l, w * 0.25)) for e in (-ww, ww) for g in (0.0, 0.008)], look)
    face.tube([(a, y, d + 0.02), (a, y, d + 0.05)], 0.05 * r / 0.5, ring, sides=10)


def conduit(face, points, r=0.012, look="steel_galv", box=True):
    """Pipe or conduit on a wall through (a, y), clipped, a switch at its end."""
    face.tube([(a, y, r + 0.012) for a, y in points], r, look, sides=6)
    if box:
        a, y = points[-1]
        face.box(a - 0.045, a + 0.045, y - 0.09, y + 0.03, 0.0, 0.045, look, bevel=0.006)
        face.box(a - 0.012, a + 0.012, y - 0.05, y - 0.02, 0.045, 0.06, "paint_black")


def board(face, a, y, words, size, look, ink, w=None, h=None, frame=None):
    """A painted board on a wall, one line of words."""
    w = w or len(words) * size * 0.62 + size
    h = h or size * 1.7
    face.box(a - w / 2, a + w / 2, y - h / 2, y + h / 2, 0.0, 0.03, look, bevel=0.008, detail=False)
    if frame:
        for b in ((a - w / 2 - 0.05, a + w / 2 + 0.05, y + h / 2, y + h / 2 + 0.05), (a - w / 2 - 0.05, a + w / 2 + 0.05, y - h / 2 - 0.05, y - h / 2),
                  (a - w / 2 - 0.05, a - w / 2, y - h / 2, y + h / 2), (a + w / 2, a + w / 2 + 0.05, y - h / 2, y + h / 2)):
            face.box(*b, 0.0, 0.05, frame, bevel=0.008)
    face.text(words, a, y - size * 0.37, 0.031, size, ink, depth=0.006)


def hung_sign(x, z, y, top, words, look, ink, along="x", size=0.3):
    """A board on two chains from above, read from both sides."""
    from .plan import text
    w = len(words) * size * 0.62 + size
    h = size * 1.75
    if along == "x":
        deco(x - w / 2, x + w / 2, y, y + h, z - 0.02, z + 0.02, look, bevel=0.006)
    else:
        deco(x - 0.02, x + 0.02, y, y + h, z - w / 2, z + w / 2, look, bevel=0.006)
    for s in (-1, 1):
        px, pz = (x + s * w * 0.4, z) if along == "x" else (x, z + s * w * 0.4)
        tube([(px, y + h, pz), (px, top, pz)], 0.007, "steel_painted_dark", sides=4)
        yaw = (0.0 if s > 0 else PI) if along == "x" else (PI / 2 if s > 0 else -PI / 2)
        tx, tz = (x, z + s * 0.021) if along == "x" else (x + s * 0.021, z)
        text(words, tx, y + h / 2 - size * 0.37, tz, yaw, size, ink, depth=0.004)
