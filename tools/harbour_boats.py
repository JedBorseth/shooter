"""The harbour's vessels: the trawler shored up in the dry dock (the map's
landmark), a day-boat on a cradle, a clinker dinghy, and the timber hull in
build on the boat shed's slip.

The hulls are real lofted surfaces: a half-breadth for every height and
station, plated or planked over. Their weathering is painted per vertex
(`Kit`): every plate fades a little apart, rust runs from the scuppers and
seams, weed and barnacle grow below the waterline. Nothing is one flat colour
and no texture carries the look alone.

Local space: y up from the ground the vessel stands on. The trawler's bow is
at -z; the smaller boats lie along x, bow at +x. Importing this module (from
tools/breakwater_models.py) registers the models.
"""

from __future__ import annotations

import math
import random

from slamcity_models import Model, model

PI = math.pi

# Looks the vessels are painted over; vertex colours carry the paint.
STEEL = "steel_painted"
WOOD = "timber_weathered"

# Paint and growth, sRGB.
TEAL = (0.135, 0.285, 0.315)
TEAL_CHALK = (0.3, 0.425, 0.43)
TEAL_DARK = (0.07, 0.19, 0.22)
RED = (0.42, 0.145, 0.1)
RED_FADED = (0.5, 0.25, 0.185)
CREAM = (0.8, 0.78, 0.7)
WHITE = (0.82, 0.82, 0.77)
RUST = (0.36, 0.185, 0.1)
RUST_DARK = (0.22, 0.115, 0.07)
RUST_ORANGE = (0.5, 0.26, 0.12)
WEED = (0.2, 0.225, 0.11)
SLIME = (0.13, 0.15, 0.09)
MOSS = (0.24, 0.29, 0.1)
BARNACLE = (0.43, 0.41, 0.35)
PRIMER_GREY = (0.52, 0.53, 0.52)
PRIMER_RED = (0.5, 0.2, 0.14)
BLACK = (0.1, 0.1, 0.105)
GREY = (0.42, 0.44, 0.45)
DECK = (0.3, 0.37, 0.34)
YELLOW = (0.72, 0.5, 0.12)
ORANGE = (0.85, 0.33, 0.08)
WIRE = (0.27, 0.24, 0.21)
NET = (0.13, 0.36, 0.27)


# --- Noise and colour --------------------------------------------------------------------
def _h(i, j, k):
    n = (i * 374761393 + j * 668265263 + k * 2147483647 + 1274126177) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0


def noise(x, y, z=0.0):
    """Value noise, 0 to 1, a cell a unit across."""
    ix, iy, iz = math.floor(x), math.floor(y), math.floor(z)
    fx, fy, fz = (t * t * (3 - 2 * t) for t in (x - ix, y - iy, z - iz))

    def lane(j, k):
        a, b = _h(ix, j, k), _h(ix + 1, j, k)
        return a + (b - a) * fx

    a = lane(iy, iz) + (lane(iy + 1, iz) - lane(iy, iz)) * fy
    b = lane(iy, iz + 1) + (lane(iy + 1, iz + 1) - lane(iy, iz + 1)) * fy
    return a + (b - a) * fz


def fbm(x, y, z=0.0):
    return noise(x, y, z) * 0.55 + noise(x * 2.1, y * 2.1, z * 2.1) * 0.3 + noise(x * 4.3, y * 4.3, z * 4.3) * 0.15


def step(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    t = max(0.0, min(1.0, t))
    return tuple(p + (q - p) * t for p, q in zip(a, b))


def shade(c, k):
    return tuple(min(1.0, v * k) for v in c)


class Kit:
    """Paints what it adds: each vertex gets the part's colour, faded, dirtied,
    and rusted by noise in the model's own space."""

    def __init__(self, b: Model, look=STEEL, seed=0):
        self.b, self.look, self.seed = b, look, seed

    def mesh(self, verts, faces, colours, look=None, smooth=True, detail=False):
        """Faces in the look, a colour (r, g, b[, roughness scale]) a vertex."""
        self.b._add({"kind": "shaded", "look": look or self.look, "verts": verts, "faces": faces, "smooth": smooth,
                     "mix": [(*c[:3], 1.0, c[3] if len(c) > 3 else 1.0) for c in colours]}, detail)

    def wear(self, colour, v, rust, dirt=0.35):
        n = fbm(v[0] * 3.1 + self.seed, v[1] * 3.1, v[2] * 3.1)
        c = shade(colour, 0.8 + 0.4 * n)
        c = mix(c, (0.2, 0.18, 0.15), dirt * step(0.45, 0.8, noise(v[0] * 1.3, v[1] * 1.3 + 7, v[2] * 1.3)))
        r = step(0.72 - 0.5 * rust, 0.86 - 0.42 * rust, fbm(v[0] * 5.3 + 11, v[1] * 2.7, v[2] * 5.3 + self.seed))
        return (*mix(c, RUST if n < 0.55 else RUST_DARK, r * min(1.0, rust * 1.6)), 1.0 + 0.25 * r)

    def add(self, part, colour, rust=0.25, look=None, detail=False, dirt=0.35):
        for _, verts, faces, smooth, _, _ in self.b._part_geo({**part, "look": "x"}).pieces:
            self.mesh(verts, faces, [self.wear(colour, v, rust, dirt) for v in verts], look, smooth, detail)

    def box(self, x0, x1, y0, y1, z0, z1, colour, bevel=0.0, **kw):
        self.add({"kind": "box", "min": (min(x0, x1), min(y0, y1), min(z0, z1)),
                  "max": (max(x0, x1), max(y0, y1), max(z0, z1)), "bevel": bevel}, colour, **kw)

    def hull(self, points, colour, **kw):
        self.add({"kind": "hull", "points": points}, colour, **kw)

    def cyl(self, axis, a0, a1, c, r, colour, sides=12, **kw):
        self.add({"kind": "cyl", "axis": axis, "a0": min(a0, a1), "a1": max(a0, a1), "c": c, "r": r, "sides": sides},
                 colour, **kw)

    def tube(self, points, r, colour, sides=6, **kw):
        self.add({"kind": "tube", "points": points, "r": r, "sides": sides}, colour, **kw)

    def beam(self, a, e, w, h, colour, **kw):
        """A squared timber or bar from a to e, w wide and h deep."""
        d = [q - p for p, q in zip(a, e)]
        n = math.sqrt(sum(v * v for v in d))
        d = [v / n for v in d]
        up = (0.0, 1.0, 0.0) if abs(d[1]) < 0.9 else (1.0, 0.0, 0.0) if abs(d[0]) > abs(d[2]) else (0.0, 0.0, 1.0)
        u = _unit(_cross(d, up))
        v = _cross(u, d)
        pts = [tuple(p[i] + u[i] * s * w / 2 + v[i] * t * h / 2 for i in range(3))
               for p in (a, e) for s in (-1, 1) for t in (-1, 1)]
        self.hull(pts, colour, **kw)

    def lathe(self, axis, c, profile, colour, sides=14, **kw):
        """A turned shape: `profile` is (along the axis, radius), `c` the centre
        on the other two axes, as cyl's."""
        verts, faces = [], []
        for a, r in profile:
            for i in range(sides):
                t = 2 * PI * i / sides
                u, w = math.cos(t) * r, math.sin(t) * r
                verts.append({"y": (c[0] + u, a, c[1] + w), "x": (a, c[0] + u, c[1] + w),
                              "z": (c[0] + u, c[1] + w, a)}[axis])
        for k in range(len(profile) - 1):
            for i in range(sides):
                j = (i + 1) % sides
                faces.append((k * sides + i, k * sides + j, (k + 1) * sides + j, (k + 1) * sides + i))
        axis_i = "xyz".index(axis)

        def away(p):
            q = list(c)
            q.insert(axis_i, p[axis_i])
            return tuple(a - e for a, e in zip(p, q))
        faces = [f if _facing(verts, f, away(_mid(verts, f))) else f[::-1] for f in faces]
        smooth = [True] * len(faces)
        up = (profile[-1][0] > profile[0][0])
        for k, s in ((0, -1 if up else 1), (len(profile) - 1, 1 if up else -1)):
            cap = tuple(range(k * sides, (k + 1) * sides))
            d = tuple(s if i == axis_i else 0.0 for i in range(3))
            faces.append(cap if _facing(verts, cap, d) else cap[::-1])
            smooth.append(False)
        rust = kw.pop("rust", 0.25)
        dirt = kw.pop("dirt", 0.35)
        self.mesh(verts, faces, [self.wear(colour, v, rust, dirt) for v in verts], smooth=smooth, **kw)

    def grid(self, rows, colour, away, look=None, smooth=True, detail=False, skip=None):
        """A sheet through rows of points; `colour(point, i, j)` paints it,
        `away(point)` is its outward direction, `skip(i, j)` leaves a hole."""
        n = len(rows[0])
        verts = [p for row in rows for p in row]
        faces = []
        for i in range(len(rows) - 1):
            for j in range(n - 1):
                if skip and skip(i, j):
                    continue
                f = [i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j]
                keep = [k for x, k in enumerate(f) if math.dist(verts[k], verts[f[x - 1]]) > 1e-4]
                if len(keep) < 3:
                    continue
                keep = tuple(keep)
                faces.append(keep if _facing(verts, keep, away(_mid(verts, keep))) else keep[::-1])
        self.mesh(verts, faces, [colour(rows[i][j], i, j) for i in range(len(rows)) for j in range(n)], look, smooth,
                  detail)


def _ribbon(k: Kit, rows, colour, look=None, detail=False):
    """A bar through closed rings of points (first point repeated), wound
    away from its own axis."""
    n = len(rows[0])
    verts = [p for row in rows for p in row]
    faces = []
    for i in range(len(rows) - 1):
        c = _mid(rows[i][:-1] + rows[i + 1][:-1], range(2 * n - 2))
        for j in range(n - 1):
            f = (i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j)
            m = _mid(verts, f)
            faces.append(f if _facing(verts, f, tuple(a - b for a, b in zip(m, c))) else f[::-1])
    for i, o in ((0, 1), (len(rows) - 1, len(rows) - 2)):
        f = tuple(range(i * n, i * n + n - 1))
        d = tuple(a - b for a, b in zip(_mid(verts, f), _mid(rows[o], range(n - 1))))
        faces.append(f if _facing(verts, f, d) else f[::-1])
    k.mesh(verts, faces, [colour(p) for p in verts], look, False, detail)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _unit(v):
    n = math.sqrt(sum(c * c for c in v)) or 1.0
    return tuple(c / n for c in v)


def _mid(verts, face):
    return tuple(sum(verts[i][k] for i in face) / len(face) for k in range(3))


def _facing(verts, face, d):
    # Newell's normal, so a face with a short edge still knows its side.
    n = [0.0, 0.0, 0.0]
    for i in range(len(face)):
        p, q = verts[face[i]], verts[face[(i + 1) % len(face)]]
        n[0] += (p[1] - q[1]) * (p[2] + q[2])
        n[1] += (p[2] - q[2]) * (p[0] + q[0])
        n[2] += (p[0] - q[0]) * (p[1] + q[1])
    return sum(a * b for a, b in zip(n, d)) >= 0


# --- The trawler's lines -----------------------------------------------------------------------
FLOOR_KEEL = 0.45  # the keel's underside, on the blocks
BASE = 0.6  # where the plating meets the keel
MAIN = 3.6  # the deck
WL0, WL1 = 2.16, 2.32  # the white boot-top band
STERN = 7.1
BEAM = 2.4
# Where the bulwark stops for the two gangways: side, z0, z1.
GAPS = ((-1, -6.9, -5.3), (1, 5.25, 6.94))
# Freeing ports along the deck edge.
PORTS = [(s, z, z + 0.52) for s in (-1, 1) for z in (-3.9, -2.2, -0.5, 1.2, 2.9)] + [(-1, 5.4, 5.92)]


def stem(y):
    """z of the stem at height y: raked, and curved into the forefoot."""
    return -5.0 - 2.2 * max(0.0, (y - BASE) / (MAIN - BASE)) ** 0.62


def rail(z):
    """The bulwark's top: a sheer rising to the bow."""
    return 4.5 + 0.34 * step(-1.5, -7.6, z) ** 1.4 + 0.05 * step(4.0, 7.1, z)


def under(z):
    """The bottom's height on the centreline: the forefoot forward, the counter aft."""
    if z > 2.6:
        return BASE + 1.48 * ((z - 2.6) / 4.5) ** 1.35
    if z < -5.0:
        return BASE + (MAIN - BASE) * ((-5.0 - z) / 2.2) ** (1 / 0.62)
    return BASE


def breadth(z, y):
    """The hull's half breadth at station z and height y."""
    aft = under(z) if z > 0 else BASE
    t = max(0.0, min(1.0, (y - aft) / (MAIN - aft)))
    w = BEAM * (1 - (1 - t) ** 3) ** 0.55
    h = max(0.0, min(1.35, (y - BASE) / (MAIN - BASE)))
    length = 6.5 - 2.0 * min(1.0, h)
    u = max(0.0, min(1.0, (z - stem(y)) / length))
    p, q = 1.25 + 1.25 * min(1.0, h) ** 1.6, 1.0 - 0.545 * min(1.0, h) ** 1.3
    w *= max(0.0, 1 - (1 - u) ** p) ** q
    if z > 2.5:
        w *= 1 - 0.2 * ((z - 2.5) / 4.6) ** 2
    return w


def plating(z, y):
    """`breadth`, dished between the frames as old plating is."""
    w = breadth(z, y)
    frame = abs(math.sin(PI * (z + 0.1) / 0.52))
    hungry = 0.011 * frame * step(0.0, 0.6, w) * (0.4 + 1.2 * noise(z * 0.7, y * 0.9, 3.0))
    dent = 0.05 * step(0.72, 0.95, noise(z * 1.1 + 4, y * 1.6, 9.0)) * step(0.4, 1.2, w)
    return max(0.0, w - (hungry + dent) * (0.35 if y > MAIN else 1.0))


def on_hull(side, z, y, out=0.0):
    """A point on the shell, `out` metres proud of it."""
    e = 0.04
    w = plating(z, y)
    gz = (breadth(z + e, y) - breadth(z - e, y)) / (2 * e)
    gy = (breadth(z, y + e) - breadth(z, y - e)) / (2 * e)
    n = _unit((1.0, -gy, -gz))
    return (side * (w + n[0] * out), y + n[1] * out, z + n[2] * out + lean(z, y))


def lean(z, y):
    """The transom's rake."""
    return 0.16 * (y - MAIN) * step(5.4, 7.1, z)


def _away(p):
    return (p[0], (p[1] - 2.7) * 0.8 if p[1] < 2.4 else 0.0, p[2] * 0.12)


def _gap(side, z, ports=False):
    return any(s == side and z0 < z < z1 for s, z0, z1 in (PORTS if ports else GAPS))


def hull_paint(side, z, y, top):
    """The colour of the shell at a point: three coats of paint, thirty winters."""
    k = side * 13.7
    big = fbm(z * 0.55 + k, y * 0.8, 1.0)
    fine = noise(z * 6.3, y * 6.3, k)
    plate = _h(math.floor((z + (0.9 if y > 2.55 else 0.0)) / 1.95), 0 if y < 1.4 else 1 if y < 2.55 else 2, side + 5)
    # Vertical runs: a source high up, its streak narrowing on the way down.
    runs = noise(z * 7.5 + k, y * 0.55, 2.0) * 0.65 + noise(z * 2.4, y * 0.3, k) * 0.45
    if y > WL1 + 0.005:
        c = mix(TEAL, TEAL_CHALK, step(0.42, 0.75, big) * 0.75 + 0.15 * fine)
        c = shade(c, 0.88 + 0.26 * plate)
        c = mix(c, TEAL_DARK, 0.5 * step(0.55, 0.8, noise(z * 1.7, y * 2.2, k + 4)))
        scrape = step(0.56, 0.72, fbm(z * 1.5, y * 6.0 + k, 6.0)) * step(3.4, 2.4, y)
        c = mix(c, RUST, 0.75 * scrape)
        c = mix(c, RUST, 0.8 * step(0.68, 0.86, runs) * (0.5 + 0.5 * step(2.3, 3.4, y)))
        if y < 2.7:
            c = mix(c, RUST_DARK, 0.45 * step(2.75, 2.32, y) * step(0.35, 0.7, big))
        rough = 1.15 + 0.3 * scrape
    elif y > WL0 - 0.005:
        c = mix(WHITE, (0.62, 0.62, 0.5), 0.35 + 0.5 * big)
        c = mix(c, RUST, 0.55 * step(0.62, 0.8, runs) + 0.35 * step(0.6, 0.8, fine))
        c = mix(c, SLIME, 0.35 * step(0.5, 0.8, noise(z * 1.9, 5.0, k)))
        rough = 1.2
    else:
        c = mix(RED, RED_FADED, step(0.35, 0.75, big) * 0.9)
        c = shade(c, 0.86 + 0.26 * plate)
        bare = step(0.6, 0.72, fbm(z * 1.2 + 9, y * 1.9 + k, 4.0))
        c = mix(c, RUST_DARK if fine > 0.5 else RUST, 0.85 * bare)
        c = mix(c, RUST, 0.6 * step(0.7, 0.85, runs))
        # Old weed: a belt under the waterline, and a skirt low on the bilge.
        belt = step(1.35, 2.12, y) * step(0.36, 0.62, noise(z * 3.1 + k, y * 1.4, 8.0) + 0.25 * (y - 1.6))
        c = mix(c, WEED if fine > 0.45 else SLIME, 0.8 * belt)
        c = mix(c, BARNACLE, 0.4 * step(0.66, 0.85, noise(z * 9.0, y * 9.0, k + 2)) * step(2.1, 1.2, y))
        c = shade(mix(c, (0.3, 0.17, 0.13), 0.35), 0.95)  # chalked dull by the weather
        rough = 1.35
    if y > 3.34 and top - y < 0.1:
        c = mix(c, RUST, 0.5 * step(0.4, 0.7, fine))
    return (*c, rough)


def _stations():
    """The shell's stations: about 13 cm apart, closer round the bow, and on
    every edge of the gaps and ports."""
    cuts = sorted({z for _, a, b in GAPS for z in (a, b)} | {z for _, a, b in PORTS for z in (a, b)})
    zs = [stem(5.0) + 0.012]
    while zs[-1] < STERN - 0.05:
        zs.append(zs[-1] + (0.055 if zs[-1] < -7.0 else 0.09 if zs[-1] < -6.2 else 0.17))
    zs = [z for z in zs if z < STERN - 0.06 and all(abs(z - c) > 0.045 for c in cuts)]
    return sorted(zs + cuts + [STERN])


RUBBER = (3.3, 3.48)  # the rubbing band


def _heights(z):
    """The shell's rows at station z, keel to rail, then clamped to the stem."""
    lo = max(under(z), BASE)
    lo_wl = min(lo, WL0 - 0.02)
    rows = [lo_wl + (WL0 - 0.02 - lo_wl) * (i / 13) ** 1.9 for i in range(14)]
    rows += [WL0, WL1 - 0.0, WL1 + 0.02, 2.5, 2.7, 2.9, 3.1, 3.3, 3.48, MAIN + 0.03, MAIN + 0.26]
    top = rail(z)
    rows += [MAIN + 0.26 + (top - MAIN - 0.26) * k for k in (0.5, 1.0)]
    return [min(top, max(y, lo)) for y in rows]


def _shell(k: Kit):
    zs = _stations()
    port_row = 23  # the row whose cells the freeing ports cut
    for side in (-1, 1):
        rows, tops = [], []
        for z in zs:
            tops.append(rail(z))
            rows.append([(side * max(0.03 if j else 0.0, plating(z, y)), y, z + lean(z, y)) for j, y in enumerate(_heights(z))])

        def skip(i, j, side=side):
            z = (zs[i] + zs[i + 1]) / 2
            return (j >= port_row - 0 and _gap(side, z)) or (j == port_row and _gap(side, z, True))
        k.grid(rows, lambda p, i, j, side=side: hull_paint(side, zs[i], p[1], tops[i]), _away, skip=skip)
        # The bulwark's inside: paler, rust at the deck where water lies.
        inner = []
        for i, z in enumerate(zs):
            if z < stem(MAIN) + 0.2:
                continue
            ys = [MAIN - 0.01, MAIN + 0.03, MAIN + 0.26, MAIN + 0.26 + (tops[i] - MAIN - 0.26) * 0.5, tops[i]]
            inner.append([(side * max(0.0, breadth(z, y) - 0.05), y, z + lean(z, y)) for y in ys])
        skipped = len(zs) - len(inner)

        def skip_in(i, j, side=side):
            z = (zs[i + skipped] + zs[i + skipped + 1]) / 2
            return j > 0 and _gap(side, z) or j == 1 and _gap(side, z, True)

        def inside(p, i, j):
            n = fbm(p[2] * 1.7, p[1] * 2.0, side * 3.0)
            c = mix((0.66, 0.68, 0.63), TEAL_CHALK, 0.25 + 0.3 * n)
            c = mix(c, RUST, 0.9 * step(0.42 + 0.35 * (p[1] - MAIN), 0.66 + 0.35 * (p[1] - MAIN), n))
            return (*(mix(c, MOSS, 0.5 * step(0.5, 0.8, noise(p[2] * 2.3, 1.0))) if j < 2 else c), 1.2)
        k.grid(inner, inside, lambda p: (-p[0], 0.0, 0.0), skip=skip_in)
    # The transom, raked, with the bulwark's inside behind it.
    cols = [-1 + 2 * i / 14 for i in range(15)]
    ys = _heights(STERN)
    rows = [[(plating(STERN, y) * c * (1.0 if y > 2.0 else 1.0), y, STERN + lean(STERN, y)) for c in cols] for y in ys]
    k.grid(rows, lambda p, i, j: hull_paint(1, p[0] * 0.9 + 21.0, p[1], rail(STERN)), lambda p: (0.0, 0.0, 1.0))
    top = rail(STERN)
    rows = [[((breadth(STERN, y) - 0.04) * c, y, STERN - 0.05 + lean(STERN, y)) for c in cols]
            for y in (MAIN - 0.01, MAIN + 0.25, top)]
    k.grid(rows, lambda p, i, j: (*mix((0.66, 0.68, 0.63), RUST, (0.8, 0.35, 0.3)[i] * noise(p[0] * 4, i, 2.0) * 1.5),
                                  1.2), lambda p: (0.0, 0.0, -1.0))
    _deck(k, zs)


def _deck(k: Kit, zs):
    """The steel deck: worn to rust along the ways people walk, paint left under
    the edges, moss where the water lies."""
    cols = [-1 + 2 * i / 10 for i in range(11)]
    rows = [[(c * max(0.0, breadth(z, MAIN) - 0.03), MAIN, z) for c in cols] for z in zs if z > stem(MAIN) + 0.02]
    rows[-1] = [(x, y, STERN - 0.02) for x, y, _ in rows[-1]]

    def colour(p, i, j):
        x, _, z = p
        edge = abs(cols[j])
        n = fbm(x * 1.3, z * 1.3, 5.0)
        c = mix(DECK, (0.42, 0.47, 0.43), noise(x * 0.9, z * 0.9, 1.0))
        c = mix(c, (0.33, 0.27, 0.22), 0.8 * step(0.42, 0.62, n))
        c = mix(c, RUST, 0.7 * step(0.52, 0.72, noise(x * 2.9, z * 2.9, 7.0)))
        c = mix(c, RUST_DARK, 0.7 * step(0.8, 1.0, edge) * step(0.3, 0.6, noise(z * 2.0, side_seed(x), 2.0)))
        c = mix(c, MOSS, 0.65 * step(0.86, 1.0, edge) * step(0.5, 0.7, noise(z * 1.6, 9.0, side_seed(x))))
        return (*shade(c, 0.74), 1.1 + 0.3 * n)
    k.grid(rows, colour, lambda p: (0.0, 1.0, 0.0))


def side_seed(x):
    return 1.5 if x > 0 else 8.5


def _strip(k: Kit, side, z0, z1, y, profile, colour, spacing=0.25, gaps=False, detail=False):
    """A bar swept along the shell at height y (a number or y(z)): `profile` is
    (out, up) points, closed; stops at the gangway gaps when `gaps`."""
    runs, run = [], []
    n = max(2, round((z1 - z0) / spacing))
    zs = sorted({z0 + (z1 - z0) * i / n for i in range(n + 1)}
                | {z for s, a, b in GAPS for z in (a, b) if gaps and s == side and z0 < z < z1})
    for z in zs:
        run.append(z)
        if gaps and any(s == side and abs(z - a) < 1e-6 for s, a, _ in GAPS):
            runs.append(run)
            run = []
        elif gaps and any(s == side and a < z < b - 1e-6 for s, a, b in GAPS):
            run = []
    runs.append(run)
    for run in runs:
        if len(run) < 2:
            continue
        rows = []
        for z in run:
            yy = y(z) if callable(y) else y
            e = 0.05
            gz = (breadth(z + e, yy) - breadth(z - e, yy)) / (2 * e)
            n_ = _unit((1.0, 0.0, -gz))
            w = breadth(z, yy)
            ring = [(side * (w + n_[0] * o), yy + u, z + n_[2] * o + lean(z, yy)) for o, u in profile]
            rows.append(ring + [ring[0]])

        def away(p, y=y):
            yy = y(p[2]) if callable(y) else y
            cu = yy + sum(u for _, u in profile) / len(profile)
            co = sum(o for o, _ in profile) / len(profile)
            return (p[0] - side * (breadth(p[2], yy) + co), p[1] - cu, 0.0)
        k.grid(rows, colour, away, smooth=False, detail=detail)
        for ring, s in ((rows[0], -1), (rows[-1], 1)):
            f = tuple(range(len(profile)))
            f = f if _facing(ring, f, (0.0, 0.0, s)) else f[::-1]
            k.mesh(ring[:-1], [f], [colour(p, 0, 0) for p in ring[:-1]], smooth=False, detail=detail)


def _trim(k: Kit):
    """Rubbing band, cap rail, bilge keels, weld seams, the stem bar."""
    def band(p, i, j):
        n = fbm(p[2] * 2.2, p[1] * 5, 3.0)
        return (*mix(shade(BLACK, 1.2), RUST, step(0.45, 0.7, n) * 0.9), 1.2)

    def cap(p, i, j):
        n = fbm(p[2] * 2.7 + p[0], 4.0, 1.0)
        return (*mix(shade(WHITE, 0.9), RUST, 0.95 * step(0.42, 0.62, n)), 1.1)

    def seam(p, i, j):
        c = hull_paint(1 if p[0] > 0 else -1, p[2], p[1], 9.0)
        return (*mix(shade(c[:3], 0.72), RUST, 0.55 * step(0.4, 0.7, noise(p[2] * 3.0, p[1] * 3.0, 4.0))), 1.3)

    y0, y1 = RUBBER
    for side in (-1, 1):
        _strip(k, side, -6.95, 7.1, y0, [(-0.02, 0.0), (0.05, 0.02), (0.085, 0.09), (0.05, 0.16), (-0.02, 0.18)], band)
        _strip(k, side, -7.5, 7.1, rail, [(-0.095, 0.0), (0.05, 0.0), (0.065, 0.025), (0.05, 0.05), (-0.095, 0.05)],
               cap, spacing=0.3, gaps=True)
        _strip(k, side, -2.6, 2.4, 1.06, [(0.0, -0.03), (0.13, -0.1), (0.14, -0.08), (0.0, 0.0)],
               lambda p, i, j: shade(hull_paint(side, p[2], 1.0, 9.0)[:3], 0.36), spacing=0.5)
        weld = [(-0.004, -0.014), (0.007, 0.0), (-0.004, 0.014)]
        for y, a, e in ((1.38, -5.2, 5.0), (2.58, -6.3, 7.05)):
            _strip(k, side, a, e, y, weld, seam, spacing=0.4, detail=True)
        # Butts between the plates.
        for row, (ya, yb) in enumerate(((0.95, 1.38), (1.38, 2.58), (2.58, 3.3))):
            for m in range(-3, 4):
                z = m * 1.95 + (0.0 if row == 1 else 0.95)
                if not stem(ya) + 0.4 < z < 6.4 or under(z) > ya:
                    continue
                pts, cols = [], []
                n = 3
                for i in range(n + 1):
                    y = ya + (yb - ya) * i / n
                    for dz, o in ((-0.014, -0.003), (0.0, 0.007), (0.014, -0.003)):
                        pts.append(on_hull(side, z + dz, y, o))
                        cols.append(seam(pts[-1], 0, 0))
                rows = [pts[i * 3:i * 3 + 3] for i in range(n + 1)]
                k.grid(rows, lambda p, i, j: cols[i * 3 + j], lambda p: (side, 0.0, 0.0), detail=True)
        # The bulwark's ends at the gangways, and its stays.
        for s, a, e in GAPS:
            if s == side:
                for z in (a, e):
                    k.tube([(side * (breadth(z, y) - 0.02), y, z + lean(z, y)) for y in (MAIN, MAIN + 0.5, rail(z) + 0.02)],
                           0.034, WHITE, sides=7, rust=0.6)
        z = -7.0
        while z < 6.9:
            if not _gap(side, z) and not _gap(side, z, True) and breadth(z, MAIN) > 0.5:
                w0, w1, yt = breadth(z, MAIN) - 0.05, breadth(z, 4.4) - 0.05, rail(z) - 0.03
                k.hull([(side * (w0 - o), y, z + dz) for dz in (-0.008, 0.008) for o, y in
                        ((0.0, MAIN), (0.24, MAIN), (0.2, MAIN + 0.05))]
                       + [(side * (w1 - o), yt, z + dz) for dz in (-0.008, 0.008) for o in (0.0, 0.05)],
                       (0.62, 0.65, 0.6), rust=0.55)
            z += 0.72
    # The cap rail and rubbing band across the transom, and its corner bars.
    zt = STERN + lean(STERN, rail(STERN))
    w = breadth(STERN, rail(STERN)) + 0.05
    k.box(-w, w, rail(STERN), rail(STERN) + 0.05, zt - 0.1, zt + 0.06, WHITE, rust=0.6)
    zt = STERN + lean(STERN, 3.4)
    w = breadth(STERN, 3.4) + 0.06
    k.hull([(x, y, zt + o) for x in (-w, w) for o, y in ((-0.02, y0), (0.05, y0 + 0.02), (0.085, y0 + 0.09),
            (0.05, y0 + 0.16), (-0.02, y1))], shade(BLACK, 1.2), rust=0.5)
    # Stem bar, keel, deadwood, and the shoe under the propeller.
    ys = [5.0 - (5.0 - BASE) * i / 16 for i in range(17)]
    pts = [(0.0, min(y, rail(-7.6) + 0.05), stem(y) + 0.02) for y in ys] + [(0.0, 0.54, -4.6)]
    for a, e in zip(pts, pts[1:]):
        c = hull_paint(1, a[2], a[1], 9.0)[:3]
        k.beam(a, e, 0.1, 0.1, c, rust=0.35)
    k.box(-0.08, 0.08, FLOOR_KEEL, BASE + 0.03, -4.8, 5.7, RED, rust=0.5)
    k.hull([(x, y, z) for x in (-0.07, 0.07) for z, y in ((2.4, 0.5), (5.62, 0.5), (5.62, 1.42), (4.6, 1.12))], RED,
           rust=0.5)
    k.box(-0.07, 0.07, FLOOR_KEEL, 0.56, 5.6, 7.0, RED, rust=0.6)


def _stern_gear(k: Kit):
    """Propeller, shaft boss, rudder, zinc anodes."""
    py, pz = 1.04, 5.98
    bronze = (0.34, 0.27, 0.16)
    k.lathe("z", (0.0, py), [(5.45, 0.13), (5.8, 0.12), (5.84, 0.09)], RED, rust=0.4)
    k.lathe("z", (0.0, py), [(5.84, 0.1), (5.98, 0.115), (6.1, 0.09), (6.18, 0.03)], bronze, rust=0.1)
    for q in range(4):
        t0 = PI / 4 + q * PI / 2
        rows = []
        for f, chord, twist in ((0.1, 0.1, 1.0), (0.2, 0.2, 0.8), (0.31, 0.27, 0.62), (0.4, 0.21, 0.5), (0.45, 0.04, 0.45)):
            row = []
            for m in range(5):
                c = (m / 4 - 0.5) * chord
                a = t0 + c * math.cos(twist) / f * 0.9
                row.append((math.cos(a) * f, py + math.sin(a) * f, pz + c * math.sin(twist) * 1.1))
            rows.append(row)
        for d in (-1.0, 1.0):
            sheet = [[(x, y, z + d * 0.006) for x, y, z in row] for row in rows]
            k.grid(sheet, lambda p, i, j: (*mix(bronze, (0.2, 0.36, 0.28), noise(p[0] * 9, p[1] * 9, 2.0)), 0.8),
                   lambda p, d=d: (0.0, 0.0, d))
    k.hull([(x, y, z) for z, w in ((6.42, 0.05), (6.62, 0.055), (7.05, 0.012)) for x in (-w, w) for y in (0.6, 1.86)],
           RED, rust=0.55)
    k.cyl("y", 0.5, 2.1, (0.0, 6.5), 0.055, RUST, rust=0.4, sides=10)
    for y in (0.85, 1.55):
        k.box(-0.075, 0.075, y - 0.05, y + 0.05, 6.4, 6.72, RUST, rust=0.4)
    for side in (-1, 1):
        for z in (4.4, 5.1):
            y = under(z) + 0.42
            x, yy, zz = on_hull(side, z, y, 0.02)
            k.box(x - 0.04, x + 0.04, yy - 0.05, yy + 0.05, zz - 0.16, zz + 0.16, (0.24, 0.24, 0.225), bevel=0.02, rust=0.4,
                  detail=True)


def _patch(k: Kit, side, z, y, rz, ry, colour, seed, out=0.006, jag=0.35, look=None, detail=False, n=18, rim=None):
    """An irregular coat on the shell: primer, bare steel, a repaired plate."""
    rng = random.Random(seed)
    radii = [1.0 + rng.uniform(-jag, jag * 0.5) for _ in range(n)]
    verts, cols = [on_hull(side, z, y, out)], [(*shade(colour, 0.95), 1.1)]
    rings = (0.6, 0.9, 1.0) if rim else (0.55, 1.0)
    for f in rings:
        for i in range(n):
            t = 2 * PI * i / n
            # Squared off a little: people grind and roll paint in rectangles.
            c, s = math.cos(t), math.sin(t)
            q = (abs(c) ** 4 + abs(s) ** 4) ** -0.25
            dz, dy = c * q * rz * radii[i] * f, s * q * ry * radii[i] * f
            verts.append(on_hull(side, z + dz, y + dy, out * (1.0 if f < 1 else 0.7)))
            cc = colour if f < 1 or rim is None else rim
            cols.append((*shade(cc, 0.85 + 0.3 * noise(verts[-1][2] * 4, verts[-1][1] * 4, seed)), 1.1))
    faces = [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)]
    faces += [(o + i, o + (i + 1) % n, o + n + (i + 1) % n, o + n + i) for i in range(n)
              for o in (1 + n * m for m in range(len(rings) - 1))]
    faces = [f if _facing(verts, f, (side, 0.0, 0.0)) else f[::-1] for f in faces]
    k.mesh(verts, faces, cols, look, True, detail)


def _coat(k: Kit, side, z, y, rz, ry, colour, seed, out):
    """Primer rolled on in overlapping strokes, their ends ragged."""
    rng = random.Random(seed)
    n = max(3, round(ry * 2 / 0.13))
    for i in range(n):
        yc = y - ry + (i + 0.5) * 2 * ry / n
        h = ry / n * 1.18
        a, e = z - rz * rng.uniform(0.7, 1.08), z + rz * rng.uniform(0.7, 1.08)
        tone = rng.uniform(0.84, 1.08)
        rows = []
        for m in range(4):
            v = yc - h + 2 * h * m / 3
            j0, j1 = rng.uniform(0.0, 0.07), rng.uniform(0.0, 0.07)
            rows.append([on_hull(side, a + j0 + (e - j1 - a - j0) * q / 6, v, out + 0.0006 * (i % 2)) for q in range(7)])
        k.grid(rows, lambda p, _i, _j, tone=tone: (*shade(colour, tone * (0.85 + 0.3 * noise(p[2] * 5, p[1] * 5, seed))), 1.1),
               lambda p: (side, 0.0, 0.0))


def _run(k: Kit, side, z, y, width, length, colour=RUST_ORANGE, seed=0, weight=0.85, out=0.005):
    """A run-off streak down the shell from (z, y), melting into the paint."""
    rng = random.Random(seed)
    rows, cols = [], []
    drift = 0.0
    for f, w, s in ((0.0, 0.9, 0.7), (0.12, 1.0, 1.0), (0.4, 0.75, 0.85), (0.7, 0.4, 0.7), (1.0, 0.0, 0.5)):
        drift += rng.uniform(-0.12, 0.12) * width
        yy = max(y - f * length, under(z) + 0.05)
        row = []
        for c, wc in ((-0.5, 0.0), (-0.17, 1.0), (0.17, 0.9), (0.5, 0.0)):
            zz = z + c * width * s + drift
            row.append(on_hull(side, zz, yy, out))
            cols.append((*mix(hull_paint(side, zz, yy, 9.0)[:3], colour, weight * w * wc), 1.25))
        rows.append(row)
    k.grid(rows, lambda p, i, j: cols[i * 4 + j], lambda p: (side, 0.0, 0.0))


def _letters(b: Model, k: Kit, body, side, z, y, size, colour, out=0.009):
    """Painted letters laid on the shell, centred at (z, y), reading from outside."""
    part = {"kind": "text", "body": body, "pos": (0.0, 0.0, 0.0), "yaw": 0.0, "size": size, "look": "x", "depth": 0.002,
            "font": "barlow", "align": "CENTER", "bevel": 0.0, "tube": 0.0}
    for _, verts, faces, _, _, _ in b._part_geo(part).pieces:
        front = [f for f in faces if all(verts[i][2] > 0.0015 for i in f)]
        used = sorted({i for f in front for i in f})
        index = {i: n for n, i in enumerate(used)}
        if side == 0:  # the transom, read from astern
            pts = [(verts[i][0], y + verts[i][1], STERN + lean(STERN, y + verts[i][1]) + out) for i in used]
        else:
            pts = [on_hull(side, z - side * verts[i][0], y + verts[i][1], out) for i in used]
        cols = [(*mix(colour, RUST, 0.55 * step(0.6, 0.8, fbm(p[2] * 3 + p[0], p[1] * 4, 2.0))), 1.0) for p in pts]
        ref = (0.0, 0.0, 1.0) if side == 0 else (side, 0.0, 0.0)
        faces = [tuple(index[i] for i in f) for f in front]
        k.mesh(pts, [f if _facing(pts, f, ref) else f[::-1] for f in faces], cols, smooth=False, detail=False)


def _hull_marks(b: Model, k: Kit):
    """What years and yard hands left on the shell."""
    rng = random.Random(114)
    for side in (-1, 1):
        for s, a, e in PORTS:
            if s != side:
                continue
            # A frame round each freeing port, two bars across it, and its rust.
            for y in (MAIN + 0.03, MAIN + 0.26):
                k.tube([on_hull(side, z, y, 0.006) for z in (a, (a + e) / 2, e)], 0.014, RUST, sides=4, rust=0.5,
                       detail=True)
            k.tube([(side * (breadth(z, MAIN + 0.14) - 0.03), MAIN + 0.145, z) for z in (a, e)], 0.012, RUST_DARK, sides=4,
                   detail=True)
            for j in range(3):
                _run(k, side, a + 0.08 + j * 0.18 + rng.uniform(-0.04, 0.04), RUBBER[0] - 0.01, rng.uniform(0.05, 0.13),
                     rng.uniform(0.5, 1.25), rng.choice((RUST, RUST_ORANGE, RUST_DARK)), seed=round(a * 100) + j)
        for j in range(16):
            z = rng.uniform(-6.0, 6.6)
            _run(k, side, z, rng.choice((RUBBER[0] - 0.01, 2.57, 2.31)), rng.uniform(0.03, 0.08), rng.uniform(0.3, 0.9),
                 rng.choice((RUST, RUST_ORANGE)), seed=900 + j * 7 + side, weight=0.7)
        # Overflow pipes with their stains.
        for z, y in ((-1.1, 2.72), (2.3, 2.86), (4.4, 2.7)):
            p, q = on_hull(side, z, y, -0.02), on_hull(side, z, y, 0.05)
            k.tube([p, q], 0.045, RUST_DARK, sides=8, detail=True)
            _run(k, side, z, y - 0.04, 0.12, 0.8, RUST_DARK if side > 0 else SLIME, seed=int(z * 10), weight=0.9)
    # Primer where work is under way, and older repairs.
    for side, z, y, rz, ry, c, rim in (
            (1, -3.1, 2.8, 0.62, 0.36, PRIMER_GREY, PRIMER_RED), (1, -1.7, 2.9, 0.36, 0.26, PRIMER_RED, RUST),
            (1, -2.3, 1.8, 0.5, 0.22, PRIMER_RED, RUST), (-1, 0.7, 2.86, 0.55, 0.3, PRIMER_GREY, PRIMER_RED),
            (-1, 4.7, 2.95, 0.4, 0.22, (0.16, 0.36, 0.42), TEAL), (-1, -3.1, 1.75, 0.45, 0.25, PRIMER_RED, RUST),
            (1, 3.6, 2.9, 0.44, 0.24, (0.15, 0.35, 0.4), TEAL)):
        _coat(k, side, z, y, rz * 1.12, ry * 1.15, rim, seed=int(z * 31 + y * 7), out=0.004)
        _coat(k, side, z + 0.03, y, rz * 0.95, ry * 0.95, c, seed=int(z * 17 + y * 5), out=0.008)
    # Paint flaked to rusted steel, in the rust scan itself.
    for j in range(32):
        side = rng.choice((-1, 1))
        y = rng.choice((rng.uniform(2.35, 2.75), rng.uniform(1.2, 2.1), rng.uniform(2.7, 3.25)))
        z = rng.uniform(stem(y) + 0.5, 5.6)
        if under(z) + 0.3 > y or (-5.4 < z < -2.9 and y > 2.5):
            continue
        r = rng.uniform(0.03, 0.12)
        _patch(k, side, z, y, r * rng.uniform(1.0, 2.2), r * 0.7, (0.95, 0.85, 0.8), seed=j * 13, look="rust_heavy", n=13,
               out=0.004, jag=0.55, rim=(0.8, 0.7, 0.62))
    # Barnacles, in clumps under the waterline.
    verts, faces, cols = [], [], []
    for j in range(24):
        side = rng.choice((-1, 1))
        zc, yc = rng.uniform(-5.0, 6.2), rng.uniform(1.0, 2.1)
        for _ in range(11):
            z, y = zc + rng.gauss(0, 0.07), yc + rng.gauss(0, 0.04)
            if y > 2.14 or under(z) + 0.08 > y or z < stem(y) + 0.1:
                continue
            r = rng.uniform(0.005, 0.012)
            o = len(verts)
            verts += [on_hull(side, z + dz * r, y + dy * r, 0.0) for dz, dy in ((-1, -0.7), (1, -0.7), (0, 1.1))]
            verts.append(on_hull(side, z, y, r * 1.1))
            faces += [f if _facing(verts, f, (side, 0.0, 0.0)) else f[::-1]
                      for f in ((o, o + 1, o + 3), (o + 1, o + 2, o + 3), (o + 2, o, o + 3))]
            cols += [(*shade(BARNACLE, 0.6), 1.3)] * 3 + [(*BARNACLE, 1.3)]
    k.mesh(verts, faces, cols, smooth=False, detail=True)
    # Shell splinters: she took a burst off the starboard bow.
    for j in range(22):
        z, y = -3.9 + rng.gauss(0, 0.7), 2.7 + rng.gauss(0, 0.35)
        if not 2.0 < y < 3.25:
            continue
        r = rng.uniform(0.012, 0.035)
        _patch(k, 1, z, y, r * 2.0, r * 1.9, (0.62, 0.6, 0.57), seed=300 + j, n=8, out=0.004, rim=RUST, jag=0.5)
        _patch(k, 1, z, y, r, r, (0.015, 0.015, 0.015), seed=400 + j, n=6, out=0.007, jag=0.5)
    # Name, registration, draught marks.
    for side in (-1, 1):
        _letters(b, k, "MAREN SKYE", side, -3.55 if side < 0 else -4.65, 3.98, 0.34, WHITE)
        _letters(b, k, "BW 114", side, -4.1, 2.72, 0.5, WHITE)
        for j, y in enumerate((1.35, 1.6, 1.85, 2.4)):
            _letters(b, k, str(j + 5), side, stem(y) + 0.5, y, 0.17, WHITE, out=0.011)
    _letters(b, k, "MAREN SKYE", 0, 0.0, 3.84, 0.5, WHITE)
    _letters(b, k, "BREAKWATER", 0, 0.0, 2.9, 0.24, WHITE)


# --- Superstructure ----------------------------------------------------------------------------
WH = (-0.02, 3.38, 1.35, 1.9, 2.6)  # the wheelhouse: centre x, z, half sizes, height (dock.py's collision)


def _wall(k: Kit, a, e, y0, y1, out, holes, colour, inner=(0.3, 0.28, 0.25), depth=0.06, seg=0.24):
    """A steel wall from a to e ((x, z)) facing `out` (dx, dz), with holes
    (from a: u0, u1, y0, y1), their reveals, rubber seals, and glass."""
    length = math.dist(a, e)
    ux, uz = (e[0] - a[0]) / length, (e[1] - a[1]) / length
    us, ys = {0.0, length}, {y0, y1}
    for u0, u1, v0, v1 in holes:
        us |= {u0, u1}
        ys |= {v0, v1}

    def fill(s):
        s = sorted(s)
        full = []
        for p, q in zip(s, s[1:]):
            n = max(1, round((q - p) / seg))
            full += [p + (q - p) * i / n for i in range(n)]
        return full + [s[-1]]
    us, ys = fill(us), fill(ys)

    def at(u, y, d=0.0):
        return (a[0] + ux * u + out[0] * d, y, a[1] + uz * u + out[1] * d)

    def skip(i, j):
        u, y = (us[i] + us[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2
        return any(u0 < u < u1 and v0 < y < v1 for u0, u1, v0, v1 in holes)
    k.grid([[at(u, y) for y in ys] for u in us], lambda p, i, j: colour(us[i], p[1], holes), lambda p: (out[0], 0.0, out[1]),
           skip=skip)
    k.grid([[at(u, y, -0.05) for y in (y0, y1)] for u in (0.0, length)] if not holes else
           [[at(u, y, -0.05) for y in ys] for u in us], lambda p, i, j: (*inner, 1.2),
           lambda p: (-out[0], 0.0, -out[1]), skip=skip if holes else None)
    for u0, u1, v0, v1 in holes:
        loop = [(u0, v0), (u1, v0), (u1, v1), (u0, v1), (u0, v0)]
        mid = at((u0 + u1) / 2, (v0 + v1) / 2)
        k.grid([[at(u, y, d) for u, y in loop] for d in (0.0, -0.05)], lambda p, i, j: (*shade(CREAM, 0.6), 1.2),
               lambda p: tuple(m - q for m, q in zip(mid, p)), smooth=False)
        # The seal round the pane.
        w = 0.035
        for q0, q1, r0, r1 in ((u0 - w, u1 + w, v0 - w, v0 + 0.012), (u0 - w, u1 + w, v1 - 0.012, v1 + w),
                               (u0 - w, u0 + 0.012, v0, v1), (u1 - 0.012, u1 + w, v0, v1)):
            k.hull([at(u, y, d) for u in (q0, q1) for y in (r0, r1) for d in (-0.01, 0.014)], BLACK, rust=0.12)
        k.b._add({"kind": "pane", "look": "glass_cab", "normal": (out[0], 0.0, out[1]),
                  "corners": [at(u0, v0, -0.025), at(u1, v0, -0.025), at(u1, v1, -0.025), at(u0, v1, -0.025)]}, False)


def house_paint(seed):
    """Dirty cream over the dado, with rust under the windows and at the deck."""
    def colour(u, y, holes):
        h = y - MAIN
        n = fbm(u * 1.4 + seed, y * 1.4, seed)
        c = mix(CREAM, (0.66, 0.63, 0.53), step(0.35, 0.75, n))
        if h < 0.42:
            c = mix(TEAL, TEAL_CHALK, n)
        c = mix(c, RUST, 0.6 * step(0.66, 0.85, noise(u * 6.0 + seed, y * 0.7, 3.0) + 0.3 * step(0.5, 0.0, h)))
        for u0, u1, v0, _ in holes:
            if u0 - 0.1 < u < u1 + 0.1 and y < v0:
                near = step(1.0, 0.0, v0 - y)
                c = mix(c, RUST, 0.25 * near * step(0.45, 0.7, noise(u * 9.0, 2.0, seed)))
        c = mix(c, MOSS, 0.5 * step(0.12, 0.0, h) * step(0.4, 0.7, noise(u * 3.0, 6.0, seed)))
        return (*shade(c, 0.85 + 0.15 * step(0.0, 0.5, h)), 1.0)
    return colour


def _wheelhouse(b: Model, k: Kit):
    cx, cz, hx, hz, h = WH
    y0, y1 = MAIN, MAIN + h - 0.14
    r = 0.14
    v0, v1 = MAIN + 1.18, MAIN + 1.98
    x0, x1, z0, z1 = cx - hx, cx + hx, cz - hz, cz + hz
    wide = 2 * (hx - r)
    front = [(0.05 + i * (wide - 0.1) / 3 + 0.05, 0.05 + (i + 1) * (wide - 0.1) / 3 - 0.05, v0, v1) for i in range(3)]
    _wall(k, (x0 + r, z0), (x1 - r, z0), y0, y1, (0.0, -1.0), front, house_paint(1.0))
    sides = [(0.08, 0.86, v0, v1), (1.02, 1.8, v0, v1)]
    _wall(k, (x0, z0 + r), (x0, z1 - r), y0, y1, (-1.0, 0.0), sides, house_paint(2.0))
    _wall(k, (x1, z0 + r), (x1, z1 - r), y0, y1, (1.0, 0.0), sides, house_paint(3.0))
    _wall(k, (x0 + r, z1), (x1 - r, z1), y0, y1, (0.0, 1.0), [(0.25, 0.85, v0 + 0.1, v1 - 0.1)], house_paint(4.0))
    paint = house_paint(5.0)
    for sx, sz in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        ox, oz = cx + sx * (hx - r), cz + sz * (hz - r)
        ys = [y0 + (y1 - y0) * i / 9 for i in range(10)]
        rows = [[(ox + sx * r * math.sin(PI / 2 * i / 4), y, oz + sz * r * math.cos(PI / 2 * i / 4)) for y in ys]
                for i in range(5)]
        k.grid(rows, lambda p, i, j: paint(i * 0.05 + sx, p[1], []), lambda p: (p[0] - ox, 0.0, p[2] - oz))
    # The roof: a crowned slab with a brow over the front windows and a gutter bar.
    o = 0.1
    k.hull([(cx + sx * (hx + o - e), y, z) for sx in (-1, 1)
            for y, e in ((y1, 0.02), (y1 + 0.07, 0.0), (y1 + 0.14, 0.08))
            for z in (z0 - 0.2 + e, z1 + o - e)], WHITE, rust=0.35)
    _grime_sheet(k, cx, cz, hx + 0.0, hz + 0.02, y1 + 0.143)
    k.tube([(x0 - 0.1, y1 + 0.03, z1), (x0 - 0.1, y1 + 0.03, z0 - 0.2), (x1 + 0.1, y1 + 0.03, z0 - 0.2),
            (x1 + 0.1, y1 + 0.03, z1)], 0.022, WHITE, sides=6, rust=0.6, detail=True)
    # Rust from the window corners and the gutter.
    for a, (dx, dz), hs in (((x0 + r, z0), (1, 0), front), ((x0, z0 + r), (0, 1), sides), ((x1, z0 + r), (0, 1), sides)):
        out = (0.0, -1.0) if dx else (-1.0 if a[0] < cx else 1.0, 0.0)
        for i, (u0, u1, b0, _) in enumerate(hs):
            for u in (u0 - 0.01, u1 + 0.005, (u0 + u1) / 2 + 0.07):
                _wall_run(k, a[0] + dx * u, b0 - 0.03, a[1] + dz * u, out, 0.05 + 0.03 * noise(u * 9, i), 0.25 + 0.5 * noise(u * 7, i, 3),
                          RUST_ORANGE if i % 2 else RUST, seed=round(u * 100) + i)
    # Doors: port side aft, and the engine-room door in the back wall.
    for a, out in (((x0, z1 - 0.52), (-1, 0)), ((cx + 0.28, z1), (0, 1))):
        _door(k, a, out)
    # Inside: the console, the wheel, a chair, a chart shelf, a dark lining.
    dark = (0.16, 0.13, 0.11)
    k.box(x0 + 0.1, x1 - 0.1, y0 + 0.9, y0 + 1.12, z0 + 0.08, z0 + 0.5, dark, rust=0.0)
    k.box(x0 + 0.06, x1 - 0.06, y0 + 0.86, y0 + 0.88, z0 + 0.06, z1 - 0.06, (0.12, 0.1, 0.09), rust=0.0)
    k.box(x0 + 0.06, x1 - 0.06, y1 - 0.02, y1 - 0.005, z0 + 0.06, z1 - 0.06, (0.55, 0.5, 0.4), rust=0.1)
    for x, w in ((-0.75, 0.16), (-0.35, 0.12), (0.7, 0.2)):
        k.box(cx + x - w, cx + x + w, y0 + 1.12, y0 + 1.36, z0 + 0.2, z0 + 0.42, (0.2, 0.21, 0.2), bevel=0.02, rust=0.05)
    k.tube([(cx + 0.05 + math.cos(2 * PI * i / 12) * 0.24, y0 + 1.22 + math.sin(2 * PI * i / 12) * 0.24, z0 + 0.62)
            for i in range(13)], 0.018, (0.35, 0.2, 0.1), sides=5, rust=0.0)
    k.box(cx + 0.35, cx + 0.8, y0 + 0.88, y0 + 1.6, z0 + 1.15, z0 + 1.25, (0.14, 0.13, 0.13), bevel=0.03, rust=0.0)
    # Handrails along the sides, lifebuoys, and lamps.
    for s, x in ((-1, x0), (1, x1)):
        xx = x + s * 0.07
        k.tube([(x, y0 + 1.06, z0 + 0.25), (xx, y0 + 1.06, z0 + 0.3), (xx, y0 + 1.06, z1 - 0.95),
                (x, y0 + 1.06, z1 - 0.9)], 0.017, WHITE, sides=6, rust=0.5, detail=True)
        _lifebuoy(k, (x + s * 0.05, y0 + 0.62, z0 + 0.95), s)
        # Side lights on their boards.
        zz = z0 + 0.55
        k.box(x + s * 0.1 - 0.02, x + s * 0.1 + 0.02, y1 + 0.14, y1 + 0.38, zz - 0.3, zz + 0.3, BLACK, rust=0.2)
        k.cyl("y", y1 + 0.17, y1 + 0.34, (x + s * 0.18, zz - 0.18), 0.055, (0.5, 0.03, 0.03) if s < 0 else (0.03, 0.35, 0.12),
              sides=8, rust=0.0, dirt=0.1, detail=True)
        k.box(x + s * 0.1, x + s * 0.24, y1 + 0.34, y1 + 0.36, zz - 0.26, zz - 0.1, BLACK, detail=True)
    # Work lamps on the brow and over the aft deck.
    for x, z, s in ((cx - 0.85, z0 - 0.2, -1), (cx + 0.85, z0 - 0.2, -1), (cx, z1 + 0.1, 1)):
        k.box(x - 0.11, x + 0.11, y1 + 0.16, y1 + 0.32, z - 0.05, z + 0.05, GREY, bevel=0.02, rust=0.4, detail=True)
        b.box(x - 0.09, x + 0.09, y1 + 0.18, y1 + 0.3, z + s * 0.05, z + s * 0.056, "light_lens", detail=True)
        k.box(x - 0.015, x + 0.015, y1 + 0.1, y1 + 0.18, z - 0.02, z + 0.02, BLACK, detail=True)


def _wall_run(k: Kit, x, y, z, out, width, length, colour, seed, base=CREAM):
    """A narrow rust run down a flat wall facing `out` (dx, dz)."""
    rng = random.Random(seed)
    ux, uz = -out[1], out[0]
    rows, cols, drift = [], [], 0.0
    for f, w, s in ((0.0, 0.8, 0.6), (0.1, 1.0, 1.0), (0.45, 0.7, 0.8), (1.0, 0.0, 0.45)):
        drift += rng.uniform(-0.15, 0.15) * width
        rows.append([(x + ux * (c * width * s + drift) + out[0] * 0.004, y - f * length,
                      z + uz * (c * width * s + drift) + out[1] * 0.004) for c in (-0.5, -0.15, 0.15, 0.5)])
        cols += [(*mix(shade(base, 0.86), colour, 0.9 * w * wc), 1.2) for wc in (0.0, 1.0, 0.9, 0.0)]
    k.grid(rows, lambda p, i, j: cols[i * 4 + j], lambda p: (out[0], 0.0, out[1]), detail=True)


def _grime_sheet(k, cx, cz, hx, hz, y):
    rows = [[(cx + hx * (-1 + 2 * i / 8), y, cz + hz * (-1 + 2 * j / 10)) for j in range(11)] for i in range(9)]

    def colour(p, i, j):
        n = fbm(p[0] * 1.8, p[2] * 1.8, 3.0)
        c = mix(WHITE, (0.45, 0.44, 0.38), n)
        c = mix(c, RUST, 0.8 * step(0.5, 0.68, noise(p[0] * 3.3, p[2] * 3.3, 1.0)))
        return (*mix(c, MOSS, 0.6 * step(0.55, 0.75, noise(p[0] * 2.0, p[2] * 2.0, 8.0))), 1.2)
    k.grid(rows, colour, lambda p: (0.0, 1.0, 0.0))


def _door(k: Kit, at, out):
    """A steel weathertight door centred at `at` (x, z) on a wall facing `out`:
    raised leaf on a coaming, dogs, hinges, a round light."""
    ax, az = at
    ux, uz = -out[1], out[0]

    def p(u, y, d):
        return (ax + ux * u + out[0] * d, MAIN + y, az + uz * u + out[1] * d)

    def slab(u0, u1, v0, v1, d0, d1, c, **kw):
        k.hull([p(u, y, d) for u in (u0, u1) for y in (v0, v1) for d in (d0, d1)], c, **kw)
    slab(-0.38, 0.38, 0.12, 2.02, 0.0, 0.025, shade(CREAM, 0.8), rust=0.6)
    slab(-0.33, 0.33, 0.18, 1.96, 0.02, 0.055, TEAL_CHALK, rust=0.45)
    for y in (0.45, 1.05, 1.7):
        slab(0.29, 0.4, y - 0.018, y + 0.018, 0.05, 0.085, GREY, rust=0.6, detail=True)
        slab(-0.42, -0.29, y - 0.05, y + 0.05, 0.05, 0.07, RUST, rust=0.6, detail=True)
    axis = "x" if out[0] else "z"
    x, y, z = p(0.0, 1.55, 0.0)
    c = (y, z) if axis == "x" else (x, y)
    base = x if axis == "x" else z
    s = out[0] or out[1]
    k.cyl(axis, base + s * 0.05, base + s * 0.075, c, 0.14, (0.55, 0.45, 0.25), sides=14, rust=0.3, detail=True)
    k.cyl(axis, base + s * 0.07, base + s * 0.08, c, 0.11, (0.04, 0.05, 0.055), sides=14, rust=0.0, dirt=0.0, detail=True)
    k.tube([p(0.2, 0.95, 0.06), p(0.2, 0.95, 0.11), p(0.2, 1.2, 0.11), p(0.2, 1.2, 0.06)], 0.012, GREY, sides=5,
           rust=0.4, detail=True)


def _lifebuoy(k: Kit, c, side):
    """An orange ring with white bands, hung flat on a wall facing `side` on x."""
    n = 20
    rows, cols = [], []
    for i in range(n + 1):
        t = 2 * PI * i / n
        band = (i % 5) == 0
        row = []
        for j in range(7):
            a = 2 * PI * j / 6
            r = 0.28 + math.cos(a) * 0.055
            row.append((c[0] + math.sin(a) * 0.045, c[1] + math.sin(t) * r, c[2] + math.cos(t) * r))
        rows.append(row)
        cols.append(shade(WHITE, 0.95) if band else ORANGE)
    k.grid(rows, lambda p, i, j: (*shade(cols[i], 0.75 + 0.35 * noise(p[1] * 7, p[2] * 7, 1.0)), 1.1),
           lambda p: (p[0] - c[0], 0.0, 0.0) if abs(p[0] - c[0]) > 0.02 else
           tuple(v * (1 if math.dist(p[1:], c[1:]) > 0.28 else -1) for v in (0.0, p[1] - c[1], p[2] - c[2])))
    k.tube([(c[0] + side * 0.02, c[1] + math.sin(2 * PI * i / 8 + 0.4) * 0.35, c[2] + math.cos(2 * PI * i / 8 + 0.4) * 0.35)
            for i in range(9)], 0.008, (0.7, 0.66, 0.55), sides=4, rust=0.0, detail=True)


def _roof_gear(b: Model, k: Kit):
    cx, cz, hx, hz, h = WH
    y = MAIN + h
    # The radar mast: a tapered tripod, crosstree, scanner, whips. Under 7.6 m.
    mz = cz - 0.5
    k.tube([(cx, y - 0.02, mz), (cx, y + 1.22, mz)], 0.05, WHITE, sides=8, rust=0.45)
    for s in (-1, 1):
        k.tube([(cx + s * 0.4, y, mz + 0.6), (cx, y + 0.95, mz)], 0.028, WHITE, sides=6, rust=0.5)
    k.box(cx - 0.55, cx + 0.55, y + 0.9, y + 0.94, mz - 0.04, mz + 0.04, WHITE, rust=0.5)
    k.box(cx - 0.17, cx + 0.17, y + 0.62, y + 0.68, mz - 0.42, mz, GREY, rust=0.4)
    k.box(cx - 0.13, cx + 0.13, y + 0.68, y + 0.86, mz - 0.4, mz - 0.12, WHITE, bevel=0.03, rust=0.1)
    k.hull([(cx + sx * (0.62 - e) * 0.94 + 0.12 * sz, y + yy, mz - 0.26 + sz * d + sx * 0.18) for sx in (-1, 1) for sz in (-1, 1)
            for yy, e, d in ((0.88, 0.0, 0.05), (0.98, 0.03, 0.035))], WHITE, rust=0.1)
    for x, t in ((-0.5, 0.36), (0.5, 0.28), (0.3, 0.2)):
        k.tube([(cx + x, y + 0.94, mz), (cx + x, y + 0.94 + t, mz)], 0.007, BLACK, sides=4, detail=True)
    k.cyl("y", y + 1.22, y + 1.34, (cx, mz), 0.045, (0.75, 0.73, 0.65), sides=8, rust=0.0, detail=True)
    # Searchlight, horn, compass, and the liferaft in its cradle.
    k.cyl("y", y, y + 0.22, (cx + 0.7, cz - 1.55), 0.03, GREY, sides=6, rust=0.5, detail=True)
    k.lathe("z", (cx + 0.7, y + 0.34), [(cz - 1.4, 0.05), (cz - 1.45, 0.13), (cz - 1.68, 0.15)], GREY, rust=0.35, sides=12)
    b.cyl("z", cz - 1.69, cz - 1.68, (cx + 0.7, y + 0.34), 0.135, "light_lens", sides=12, detail=True)
    k.lathe("z", (cx - 0.65, y + 0.14), [(cz - 1.35, 0.03), (cz - 1.6, 0.04), (cz - 1.75, 0.09)], (0.5, 0.42, 0.22), rust=0.2,
            sides=10, detail=True)
    rx, rz, ry = cx - 0.72, cz + 0.95, y + 0.3
    k.lathe("z", (rx, ry), [(rz - 0.56, 0.16), (rz - 0.53, 0.235), (rz - 0.46, 0.255), (rz - 0.02, 0.255), (rz, 0.27),
                            (rz + 0.02, 0.255), (rz + 0.46, 0.255), (rz + 0.53, 0.235), (rz + 0.56, 0.16)], WHITE, rust=0.12,
            sides=16)
    for z in (rz - 0.3, rz + 0.3):
        k.lathe("z", (rx, ry), [(z - 0.02, 0.262), (z + 0.02, 0.262)], BLACK, rust=0.0, sides=16, detail=True)
        k.hull([(rx + sx, yy, z + dz) for dz in (-0.03, 0.03) for sx, yy in ((-0.27, y), (0.27, y), (-0.27, y + 0.16),
                                                                         (0.27, y + 0.16))], GREY, rust=0.5)
    # The exhaust up the back of the house, its muffler box and flap.
    ex, ez = cx + 0.95, cz + hz + 0.17
    k.cyl("y", MAIN, y + 0.75, (ex, ez), 0.075, (0.2, 0.17, 0.15), sides=10, rust=0.75)
    k.cyl("y", MAIN + 1.5, y - 0.1, (ex, ez), 0.11, (0.45, 0.43, 0.4), sides=10, rust=0.55)
    k.tube([(ex, y + 0.73, ez), (ex, y + 0.86, ez), (ex, y + 0.94, ez + 0.16)], 0.075, (0.13, 0.11, 0.1), sides=10, rust=0.6)
    for yy in (MAIN + 1.1, MAIN + 2.3):
        k.box(ex - 0.12, ex + 0.12, yy, yy + 0.05, ez - 0.18, ez + 0.09, GREY, rust=0.6, detail=True)
    # Rails round the roof aft, and the ladder up to them.
    x0, x1, z0, z1 = cx - hx + 0.05, cx + hx - 0.05, cz + 0.15, cz + hz - 0.05
    loop = [(x0, z0), (x0, z1), (x1, z1), (x1, z0)]
    for t, r in ((0.62, 0.02), (0.32, 0.013)):
        k.tube([(x, y + t, z) for x, z in loop], r, WHITE, sides=6, rust=0.55)
    for (xa, za), (xb, zb) in zip(loop, loop[1:]):
        for i in range(3):
            f = i / 2
            k.tube([(xa + (xb - xa) * f, y - 0.01, za + (zb - za) * f), (xa + (xb - xa) * f, y + 0.62, za + (zb - za) * f)],
                   0.016, WHITE, sides=5, rust=0.55, detail=True)
    lx, lz = cx - 1.02, cz + hz + 0.13
    for s in (-0.19, 0.19):
        k.tube([(lx + s, MAIN, lz), (lx + s, y + 0.55, lz), (lx + s, y + 0.6, lz - 0.2)], 0.019, WHITE, sides=6, rust=0.55)
    for i in range(8):
        k.tube([(lx - 0.19, MAIN + 0.28 + i * 0.3, lz), (lx + 0.19, MAIN + 0.28 + i * 0.3, lz)], 0.013, WHITE, sides=5, rust=0.7,
               detail=True)


# --- Deck gear --------------------------------------------------------------------------------------
def _block(k: Kit, x, y, z, r, axis="x"):
    """A hanging sheave block: cheeks, sheave, pin, and shackle; `y` is its top."""
    cy = y - r * 1.55
    for s in (-1, 1):
        a0, a1 = s * 0.035, s * 0.055
        c = (cy, z) if axis == "x" else (x, cy)
        base = x if axis == "x" else z
        k.cyl(axis, base + a0, base + a1, c, r, YELLOW, sides=14, rust=0.6)
        k.cyl(axis, base + a1, base + s * 0.075, c, r * 0.28, RUST_DARK, sides=8, detail=True)
    base = x if axis == "x" else z
    k.cyl(axis, base - 0.033, base + 0.033, (cy, z) if axis == "x" else (x, cy), r * 0.82, RUST_DARK, sides=14, rust=0.4)
    k.box(x - 0.03, x + 0.03, cy + r * 0.8, y, z - 0.03, z + 0.03, GREY, rust=0.7)


def _chain(k: Kit, a, e, n=None, r=0.011, colour=RUST, sag=0.0):
    """Links of chain from a to e, alternate ones turned."""
    length = math.dist(a, e)
    n = n or max(2, round(length / 0.085))
    d = _unit(tuple(q - p for p, q in zip(a, e)))
    up = (0.0, 1.0, 0.0) if abs(d[1]) < 0.9 else (1.0, 0.0, 0.0)
    u = _unit(_cross(d, up))
    v = _cross(d, u)
    for i in range(n):
        f = (i + 0.5) / n
        c = [p + (q - p) * f for p, q in zip(a, e)]
        c[1] -= sag * 4 * f * (1 - f)
        w = u if i % 2 else v
        h = length / n * 0.68
        ring = [tuple(c[m] + d[m] * h * ca + w[m] * 0.024 * sa for m in range(3))
                for ca, sa in ((-1, -0.6), (1, -0.6), (1, 0.6), (-1, 0.6), (-1, -0.6))]
        k.tube(ring, r, colour, sides=4, rust=0.5, detail=True)


def _coil(k: Kit, x, y, z, r, turns, colour, seed=0):
    """A mooring rope flaked down in a coil."""
    rng = random.Random(seed)
    pts = []
    n = turns * 9
    for i in range(n + 1):
        t = 2 * PI * i / 9
        f = i / n
        rr = r * (1 - 0.35 * f) + rng.uniform(-0.015, 0.015)
        pts.append((x + math.cos(t) * rr, y + 0.02 + 0.024 * (i / 9), z + math.sin(t) * rr))
    k.tube(pts, 0.022, colour, sides=4, rust=0.0, dirt=0.6, detail=True)


def _bitts(k: Kit, x, z, along="z"):
    k.box(x - 0.1, x + 0.1, MAIN, MAIN + 0.03, z - 0.26, z + 0.26, GREY, rust=0.7)
    for s in (-0.15, 0.15):
        k.lathe("y", (x, z + s), [(MAIN + 0.03, 0.065), (MAIN + 0.32, 0.06), (MAIN + 0.33, 0.085), (MAIN + 0.37, 0.085)],
                BLACK, rust=0.55, sides=10)


def _deck_gear(b: Model, k: Kit):
    y = MAIN
    # The fish hatch: a welded coaming, boards, a tarpaulin wedged down one end.
    x0, x1, z0, z1 = HATCH
    for a in ((x0, x0 + 0.03, z0, z1), (x1 - 0.03, x1, z0, z1), (x0, x1, z0, z0 + 0.03), (x0, x1, z1 - 0.03, z1)):
        k.box(a[0], a[1], y, y + 0.62, a[2], a[3], TEAL_CHALK, rust=0.55)
    k.box(x0 - 0.05, x1 + 0.05, y + 0.56, y + 0.6, z0 - 0.05, z1 + 0.05, TEAL_CHALK, rust=0.7)
    for i in range(7):
        zz = z0 + (z1 - z0) * i / 6
        for x, s in ((x0, -1), (x1, 1)):
            k.hull([(x + s * o, yy, zz + dz) for dz in (-0.008, 0.008) for o, yy in ((0.0, y), (0.1, y), (0.05, y + 0.56),
                                                                                  (0.0, y + 0.56))], TEAL_CHALK, rust=0.6)
    wood = Kit(k.b, WOOD, 4)
    n = 9
    rng = random.Random(5)
    for i in range(n):
        a = z0 + (z1 - z0) * i / n + 0.006
        e = z0 + (z1 - z0) * (i + 1) / n - 0.006
        t = 0.66 + rng.uniform(-0.006, 0.01)
        wood.box(x0 + 0.02, x1 - 0.02, y + 0.6, y + t, a, e, shade((1.0, 0.94, 0.86), rng.uniform(0.75, 1.0)), rust=0.0)
    for x in (-0.45, 0.45):
        k.box((x0 + x1) / 2 + x - 0.03, (x0 + x1) / 2 + x + 0.03, y + 0.66, y + 0.68, z0 - 0.02, z1 + 0.02, GREY, rust=0.8)
    # The mast ahead of the hatch, its boom over it.
    mx, mz, mt = 0.0, MAST_Z, 7.52
    k.lathe("y", (mx, mz), [(y, 0.2), (y + 0.03, 0.2), (y + 0.031, 0.115), (y + 2.4, 0.1), (mt - 0.15, 0.075), (mt, 0.07)],
            shade(YELLOW, 0.95), rust=0.42, sides=14)
    k.box(mx - 0.7, mx + 0.7, y + 3.05, y + 3.11, mz - 0.05, mz + 0.05, YELLOW, rust=0.5)
    for s in (-1, 1):
        k.tube([(mx + s * 0.62, y + 3.05, mz), (mx + s * 0.09, y + 2.55, mz)], 0.022, YELLOW, sides=6, rust=0.6)
        b.box(mx + s * 0.5 - 0.09, mx + s * 0.5 + 0.09, y + 2.86, y + 3.0, mz + 0.07, mz + 0.078, "light_lens", detail=True)
        k.box(mx + s * 0.5 - 0.11, mx + s * 0.5 + 0.11, y + 2.84, y + 3.02, mz - 0.04, mz + 0.07, GREY, rust=0.4, detail=True)
        # Shrouds to the bulwark, with their turnbuckles.
        for dz in (-0.75, 0.7):
            w = breadth(mz + dz, 4.4) - 0.1
            foot, head = (s * w, 4.32, mz + dz), (s * 0.08, mt - 0.35, mz)
            k.tube([foot, head], 0.009, WIRE, sides=4, rust=0.5)
            m1 = tuple(a + (e - a) * 0.12 for a, e in zip(foot, head))
            k.tube([foot, m1], 0.02, GREY, sides=5, rust=0.7, detail=True)
    k.cyl("y", mt, mt + 0.07, (mx, mz), 0.05, (0.75, 0.72, 0.62), sides=8, rust=0.0, detail=True)
    for i in range(12):
        yy = y + 0.45 + i * 0.27
        k.tube([(mx - 0.17, yy, mz - 0.1), (mx + 0.17, yy, mz - 0.1)], 0.011, YELLOW, sides=4, rust=0.7, detail=True)
    heel, end = (mx, y + 1.95, mz + 0.13), (0.55, y + 3.15, 0.35)
    k.tube([heel, end], 0.06, YELLOW, sides=10, rust=0.45)
    k.box(mx - 0.07, mx + 0.07, y + 1.8, y + 2.05, mz + 0.06, mz + 0.2, GREY, rust=0.7)
    k.tube([(end[0], end[1] + 0.04, end[2]), (mx, mt - 0.12, mz)], 0.011, WIRE, sides=4, rust=0.5)
    hang = tuple(a + (e - a) * 0.62 for a, e in zip(heel, end))
    _chain(k, (hang[0], hang[1] - 0.05, hang[2]), (hang[0], hang[1] - 0.3, hang[2]))
    _block(k, hang[0], hang[1] - 0.28, hang[2], 0.12)
    k.tube([(hang[0], hang[1] - 0.6, hang[2]), (hang[0], hang[1] - 0.75, hang[2]), (hang[0] + 0.05, hang[1] - 0.82, hang[2]),
            (hang[0] + 0.08, hang[1] - 0.76, hang[2])], 0.016, GREY, sides=6, rust=0.6)
    _gallows(k)
    _winch(k)
    _net_drum(k)
    _windlass(k)
    for x, z in ((-1.75, -3.35), (1.7, -4.55), (-1.72, 6.3), (1.95, 4.85)):
        _bitts(k, x * 0.97, z)
    _coil(k, 1.35, y, -5.1, 0.24, 5, (0.5, 0.44, 0.3), 1)
    _coil(k, -1.5, y, 6.5, 0.22, 4, (0.2, 0.36, 0.42), 2)
    # Cowl vents either side of the mast.
    for s in (-1, 1):
        vx, vz = s * 0.62, mz - 0.1
        k.cyl("y", y, y + 0.42, (vx, vz), 0.075, WHITE, sides=10, rust=0.5)
        k.lathe("z", (vx, y + 0.5), [(vz + 0.1, 0.05), (vz + 0.05, 0.105), (vz - 0.08, 0.13), (vz - 0.16, 0.15)], WHITE, rust=0.4,
                sides=12)
        k.cyl("z", vz - 0.165, vz - 0.15, (vx, y + 0.5), 0.125, (0.03, 0.03, 0.03), sides=12, rust=0.2, detail=True)
    # Fish boxes and a bucket left on deck against the bulwark.
    for i, (x, z, c) in enumerate(((1.62, 0.1, (0.62, 0.3, 0.1)), (1.62, 0.1, (0.16, 0.3, 0.5)), (1.66, 0.85, (0.62, 0.3, 0.1)))):
        yy = y + (0.24 if i == 1 else 0.0)
        for a in ((-0.2, -0.18, -0.34, 0.34), (0.18, 0.2, -0.34, 0.34), (-0.2, 0.2, -0.34, -0.32), (-0.2, 0.2, 0.32, 0.34)):
            k.box(x + a[0], x + a[1], yy, yy + 0.23, z + a[2], z + a[3], c, rust=0.0, dirt=0.7)
        k.box(x - 0.2, x + 0.2, yy, yy + 0.02, z - 0.34, z + 0.34, shade(c, 0.6), rust=0.0, dirt=0.8)


HATCH = (-0.85, 0.85, -3.45, -1.95)
MAST_Z = -3.85


def _gallows(k: Kit):
    """The starboard gallows (an arch over the rail for the trawl door) and the
    gantry over the stern, each with its hanging block."""
    z0, z1, h = -1.75, -0.65, 2.5
    pts = []
    for z, yy in ((z0, 0.0), (z0 + 0.04, 1.7), (z0 + 0.16, 2.2), (z0 + 0.36, h), (z1 - 0.36, h), (z1 - 0.16, 2.2),
                  (z1 - 0.04, 1.7), (z1, 0.0)):
        pts.append((breadth(z, MAIN) - 0.2 + 0.2 * (yy / h) ** 2, MAIN + yy, z))
    for a, e in zip(pts, pts[1:]):
        k.beam(a, e, 0.13, 0.13, YELLOW, rust=0.55)
    mid = pts[3]
    zc = (z0 + z1) / 2
    k.tube([(pts[5][0], pts[5][1], pts[5][2]), (breadth(0.35, 4.4) - 0.12, 4.45, 0.35)], 0.035, YELLOW, sides=8, rust=0.6)
    for z in (z0, z1):
        k.box(pts[0][0] - 0.16, pts[0][0] + 0.14, MAIN, MAIN + 0.025, z - 0.16, z + 0.16, GREY, rust=0.8)
    _chain(k, (mid[0], MAIN + h - 0.06, zc), (mid[0], MAIN + h - 0.28, zc))
    _block(k, mid[0], MAIN + h - 0.26, zc, 0.15, "x")
    # The stern gantry: legs on the quarters, a round beam, two blocks, knees.
    zg, w = 7.0, breadth(7.0, MAIN) - 0.17
    top = MAIN + 2.55
    for s in (-1, 1):
        k.tube([(s * w, MAIN, zg), (s * w, top - 0.3, zg - 0.05), (s * (w - 0.08), top - 0.08, zg - 0.05), (s * (w - 0.3), top, zg - 0.05)],
               0.075, YELLOW, sides=10, rust=0.5)
        k.tube([(s * w, MAIN + 1.55, zg), (s * (w - (0.0 if s < 0 else 0.6)), MAIN + (0.0 if s < 0 else 2.45), zg - (0.85 if s < 0 else 0.05))], 0.04, YELLOW, sides=8, rust=0.6)
        k.box(s * w - 0.14, s * w + 0.14, MAIN, MAIN + 0.025, zg - 0.14, zg + 0.14, GREY, rust=0.8)
        _chain(k, (s * 0.85, top - 0.08, zg - 0.05), (s * 0.85, top - 0.3, zg - 0.05))
        _block(k, s * 0.85, top - 0.28, zg - 0.05, 0.14, "x")
    k.tube([(-(w - 0.28), top, zg - 0.05), (w - 0.28, top, zg - 0.05)], 0.075, YELLOW, sides=10, rust=0.5)


def _winch(k: Kit):
    """The trawl winch athwart the deck: two wire drums between cheeks, the
    gearcase, warping heads, brake bands and levers."""
    y, z = MAIN, WINCH_Z
    k.box(-0.95, 0.95, y, y + 0.08, z - 0.32, z + 0.32, GREY, rust=0.7)
    k.cyl("x", -1.12, 1.12, (y + 0.45, z), 0.045, GREY, sides=8, rust=0.5)
    for s in (-1, 1):
        a, e = s * 0.24, s * 0.78
        k.lathe("x", (y + 0.45, z), [(a, 0.34), (a + s * 0.02, 0.34), (a + s * 0.021, 0.23), (e - s * 0.021, 0.23),
                                     (e - s * 0.02, 0.34), (e, 0.34)], TEAL_CHALK, rust=0.6, sides=18)
        # The warp: turns of wire, one lay to a ridge.
        prof = []
        n = 9
        for i in range(n):
            c = a + (e - a) * (0.07 + 0.86 * i / (n - 1))
            prof += [(c - s * 0.022, 0.262), (c, 0.285)]
        k.lathe("x", (y + 0.45, z), prof, WIRE, rust=0.35, sides=14)
        k.hull([(s * x, y + yy, z + dz) for x in (0.82, 0.88) for dz, yy in ((-0.28, 0.08), (0.28, 0.08), (0.1, 0.62), (-0.1, 0.62))],
               TEAL_CHALK, rust=0.55)
        k.lathe("x", (y + 0.45, z), [(s * 0.9, 0.13), (s * 0.98, 0.085), (s * 1.08, 0.085), (s * 1.14, 0.13)], GREY, rust=0.6,
                sides=12)
        k.tube([(s * 0.52, y + 0.08, z + 0.3), (s * 0.54, y + 0.86, z + 0.36)], 0.014, RUST, sides=5, rust=0.4, detail=True)
        k.cyl("y", y + 0.84, y + 0.9, (s * 0.54, z + 0.36), 0.026, (0.5, 0.06, 0.05), sides=6, rust=0.0, detail=True)
    k.box(-0.2, 0.2, y + 0.08, y + 0.78, z - 0.27, z + 0.27, TEAL_CHALK, bevel=0.05, rust=0.45)


WINCH_Z = -0.75
DRUM_Z = 0.62


def _net_drum(k: Kit):
    """The net drum before the wheelhouse, a green trawl still wound on it."""
    y, z = MAIN, DRUM_Z
    cy = y + 0.47
    for s in (-1, 1):
        k.lathe("x", (cy, z), [(s * 0.76, 0.42), (s * 0.79, 0.42)], YELLOW, rust=0.6, sides=20)
        k.hull([(s * x, y + yy, z + dz) for x in (0.82, 0.88) for dz, yy in ((-0.3, 0.0), (0.3, 0.0), (0.09, 0.6), (-0.09, 0.6))],
               GREY, rust=0.65)
        for i in range(5):
            t = 2 * PI * i / 5
            c, sn = math.cos(t), math.sin(t)
            k.beam((s * 0.8, cy + c * 0.08, z + sn * 0.08), (s * 0.8, cy + c * 0.4, z + sn * 0.4), 0.05, 0.03, YELLOW, rust=0.7,
                   detail=True)
    k.cyl("x", -0.95, 0.95, (cy, z), 0.05, GREY, sides=8, rust=0.6)
    rows = []
    for i in range(15):
        x = -0.75 + 1.5 * i / 14
        rows.append([(x, cy + math.cos(2 * PI * j / 18) * r, z + math.sin(2 * PI * j / 18) * r) for j in range(19)
                     for r in (0.29 + 0.11 * fbm(x * 3.1, math.cos(2 * PI * j / 18) * 1.7, math.sin(2 * PI * j / 18) * 1.7),)])

    def colour(p, i, j):
        n = noise(p[0] * 14, p[1] * 14, p[2] * 14)
        c = mix(NET, (0.3, 0.42, 0.33), n)
        return (*mix(c, (0.5, 0.27, 0.12), 0.7 * step(0.7, 0.8, noise(p[0] * 3, p[1] * 5, p[2] * 5))), 1.4)
    k.grid(rows, colour, lambda p: (0.0, p[1] - cy, p[2] - z), smooth=False)
    # Folds of net and headline floats riding on top.
    rng = random.Random(8)
    for i in range(5):
        x = -0.6 + 0.29 * i
        t = rng.uniform(-0.9, 0.6)
        c = (x, cy + math.cos(t) * 0.39, z + math.sin(t) * 0.39)
        k.lathe("x", (c[1], c[2]), [(x - 0.075, 0.02), (x - 0.055, 0.055), (x, 0.078), (x + 0.055, 0.055), (x + 0.075, 0.02)],
                (0.75, 0.42, 0.1), rust=0.0, dirt=0.5, sides=8, detail=True)
    for i in range(6):
        x = -0.66 + 0.26 * i
        k.tube([(x + 0.05 * math.sin(4 * t), cy + math.cos(t) * 0.385, z + math.sin(t) * 0.385)
                for t in (2 * PI * m / 10 + i for m in range(11))], 0.013, rng.choice((NET, (0.55, 0.5, 0.35), (0.1, 0.24, 0.2))),
               sides=4, rust=0.0, detail=True)


def _windlass(k: Kit):
    """The anchor windlass, its chain to the hawse, and the anchors."""
    y, x, z = MAIN, 0.42, -5.95
    k.box(x - 0.42, x + 0.42, y, y + 0.05, z - 0.22, z + 0.22, GREY, rust=0.75)
    k.cyl("x", x - 0.5, x + 0.5, (y + 0.32, z), 0.04, GREY, sides=8, rust=0.5)
    for s in (-1, 1):
        k.hull([(x + s * q, y + yy, z + dz) for q in (0.2, 0.25) for dz, yy in ((-0.17, 0.05), (0.17, 0.05), (0.07, 0.42), (-0.07, 0.42))],
               TEAL_CHALK, rust=0.55)
        k.lathe("x", (y + 0.32, z), [(x + s * 0.3, 0.12), (x + s * 0.36, 0.08), (x + s * 0.44, 0.08), (x + s * 0.5, 0.12)], GREY,
                rust=0.6, sides=12)
    k.lathe("x", (y + 0.32, z), [(x - 0.12, 0.17), (x - 0.05, 0.11), (x + 0.05, 0.11), (x + 0.12, 0.17)], RUST, rust=0.5, sides=12)
    k.box(x - 0.2, x + 0.2, y + 0.05, y + 0.3, z + 0.08, z + 0.24, TEAL_CHALK, bevel=0.03, rust=0.5)
    # Chain over the gypsy, along the deck, and out of the starboard hawse.
    hz = -6.35
    hx = breadth(hz, MAIN + 0.1)
    _chain(k, (x, y + 0.49, z - 0.02), (hx - 0.1, y + 0.14, hz), sag=0.05)
    side = 1
    az, ay = -5.9, 2.98
    k.lathe("x", (MAIN + 0.12, hz), [(hx - 0.12, 0.11), (hx + 0.02, 0.1), (hx + 0.05, 0.13)], RUST_DARK, rust=0.5, sides=12)
    top = on_hull(side, az, ay + 0.24, 0.1)
    _chain(k, (hx + 0.03, MAIN + 0.08, hz), top)
    # A stockless anchor hauled up against the shell: shank, crown, flukes.
    foot = on_hull(side, az + 0.06, ay - 0.42, 0.11)
    k.beam(top, foot, 0.1, 0.08, RUST, rust=0.4)
    for s in (-1, 1):
        crown = on_hull(side, az + 0.06 + s * 0.24, ay - 0.45, 0.11)
        tip = on_hull(side, az + 0.06 + s * 0.36, ay + 0.12, 0.15)
        k.beam(foot, crown, 0.17, 0.15, RUST, rust=0.4)
        k.hull([tuple(c + d for c, d in zip(crown, o)) for o in ((0.05, 0, -0.1), (0.05, 0, 0.1), (-0.05, 0, -0.1), (-0.05, 0, 0.1))]
               + [tip], RUST, rust=0.5)
    _patch(k, side, az, ay - 0.1, 0.42, 0.34, RUST, seed=77, out=0.005, rim=TEAL_DARK)
    _run(k, side, az, ay - 0.4, 0.4, 0.9, RUST_ORANGE, seed=3)
    # Roller fairleads on the bulwark either side of the stem.
    for s in (-1, 1):
        z = -6.95
        w = breadth(z, rail(z))
        k.box(s * w - 0.1, s * w + 0.08, rail(z) + 0.05, rail(z) + 0.08, z - 0.16, z + 0.16, GREY, rust=0.7)
        for d in (-0.1, 0.1):
            k.cyl("y", rail(z) + 0.08, rail(z) + 0.2, (s * w, z + d), 0.035, GREY, sides=8, rust=0.6)


def _lower_rails(k: Kit):
    """A pipe rail over the bulwark round the bow, where the sheer is highest."""
    for side in (-1, 1):
        a = -5.1 if side < 0 else -7.3
        zs = [a + (-4.0 - a) * i / 10 for i in range(11)] if side > 0 else []
        if zs:
            pts = [(side * (breadth(z, rail(z)) - 0.02), rail(z) + 0.36, z) for z in zs]
            k.tube([(pts[0][0], rail(a) + 0.03, a)] + pts + [(pts[-1][0], rail(-4.0) + 0.03, -3.98)], 0.018, WHITE, sides=6, rust=0.55)
            for i in range(2, 10, 3):
                k.tube([(pts[i][0], rail(zs[i]) + 0.03, zs[i]), pts[i]], 0.015, WHITE, sides=5, rust=0.6, detail=True)


@model
def trawler(b: Model):
    """MAREN SKYE, BW 114: a 14.4 m steel trawler years in dry dock, bow to -z,
    her deck 3.6 m over the dock floor. The map stands her on `keel_blocks`."""
    k = Kit(b)
    _shell(k)
    _trim(k)
    _stern_gear(k)
    _hull_marks(b, k)
    _wheelhouse(b, k)
    _roof_gear(b, k)
    _deck_gear(b, k)
    _lower_rails(k)


# The lead lamps under her: a side, and the station of the bilge shore each hangs by.
LEAD_LAMPS = ((1, -2.0), (-1, -2.0), (-1, 1.2), (1, 1.2), (1, 4.3), (-1, 4.3))


def lead_lamp(side, z):
    """Where a lead lamp's bulb hangs, in the vessel's own space."""
    head = on_hull(side, z, under(z) + 0.62, 0.07)
    foot = (side * 2.34, 0.06)
    return (foot[0] * 0.5 + head[0] * 0.5, (foot[1] + head[1]) * 0.5 - 0.12, z + 0.17)


# --- What holds her up ---------------------------------------------------------------------------
@model
def dock_shores(b: Model):
    """Under and round the trawler, in her own space: keel blocks, bilge and
    side shores with their wedges, and a painter's stage hung on the starboard
    side. The shores stand within the hull's own beam, so the dock's floor
    stays clear to walk."""
    k = Kit(b, WOOD, 2)
    steel = Kit(b, STEEL, 3)
    rng = random.Random(7)
    z = -4.35
    while z < 5.5:
        # Baulks laid crosswise, a hardwood cap on top, wedges between.
        for lay, (y0, y1, hx, hz) in enumerate(((0.0, 0.16, 0.62, 0.17), (0.16, 0.31, 0.5, 0.15), (0.34, 0.45, 0.4, 0.13))):
            dx, dz = rng.uniform(-0.05, 0.05), rng.uniform(-0.02, 0.02)
            k.box(dx - hx, dx + hx, y0, y1 - 0.004, z + dz - hz, z + dz + hz, shade((0.9, 0.82, 0.72), rng.uniform(0.6, 0.95)),
                  bevel=0.015, rust=0.0)
        for s in (-1, 1):
            k.hull([(s * x, y, z + d) for d in (-0.1, 0.1) for x, y in ((0.08, 0.31), (0.46, 0.31), (0.46, 0.35), (0.08, 0.33))],
                   (0.95, 0.85, 0.68), rust=0.0)
        z += 1.22
    for side in (-1, 1):
        for i, z in enumerate((-3.6, -2.0, -0.4, 1.2, 2.8, 4.3)):
            if i % 2:
                # A bilge shore: from the floor in under the turn of the bilge.
                y = under(z) + 0.62
                head = on_hull(side, z, y, 0.07)
                foot = (side * 2.34, 0.06, z + rng.uniform(-0.1, 0.1))
            else:
                y = 2.05 if z < 3.0 else 2.3
                head = on_hull(side, z, y, 0.06)
                foot = (side * 2.52, 0.06, z + rng.uniform(-0.15, 0.15))
            c = shade((1.0, 0.9, 0.78), rng.uniform(0.65, 1.0))
            k.beam(foot, head, 0.15, 0.15, c, rust=0.0)
            # A sole plate with a folding wedge, a pad at the head, dogs.
            k.box(foot[0] - 0.24, foot[0] + 0.12 + (0.12 if side < 0 else 0.0), 0.0, 0.055, foot[2] - 0.2, foot[2] + 0.2, shade(c, 0.8),
                  bevel=0.01, rust=0.0)
            pad = [on_hull(side, z + dz, y + dy, o) for dz in (-0.16, 0.16) for dy in (-0.1, 0.1) for o in (0.012, 0.055)]
            k.hull(pad, shade((0.95, 0.88, 0.75), 0.8), rust=0.0)
            mid = tuple(a + (e - a) * 0.93 for a, e in zip(foot, head))
            steel.tube([(mid[0], mid[1], mid[2] - 0.085), (mid[0], mid[1], mid[2] + 0.085)], 0.011, RUST, sides=4, detail=True)
    # Lead lamps hooked on the shores for whoever is scraping her bottom, each
    # with its cage, its shade, and a cable trailing back to the keel blocks.
    for side, lz in LEAD_LAMPS:
        x, y, z = lead_lamp(side, lz)
        steel.lathe("y", (x, z), [(y + 0.16, 0.022), (y + 0.07, 0.026), (y + 0.06, 0.036)], (0.75, 0.42, 0.06), rust=0.0, sides=10)
        steel.lathe("y", (x, z), [(y + 0.058, 0.026), (y, 0.034), (y - 0.05, 0.026), (y - 0.068, 0.008)], (1.0, 1.0, 1.0),
                    look="bulb", rust=0.0, dirt=0.0, sides=10)
        for i in range(6):
            a = 2 * PI * i / 6
            c, s = math.cos(a), math.sin(a)
            steel.tube([(x + 0.034 * c, y + 0.06, z + 0.034 * s), (x + 0.052 * c, y, z + 0.052 * s),
                        (x + 0.034 * c, y - 0.075, z + 0.034 * s), (x, y - 0.09, z)], 0.0025, (0.45, 0.45, 0.44), sides=4,
                       rust=0.2, detail=True)
        steel.tube([(x, y + 0.15, z), (x + side * 0.03, y + 0.24, z), (x + side * 0.06, y + 0.2, z - 0.1),
                    (x + side * 0.1, 0.25, z - 0.13), (x + side * 0.05, 0.02, z - 0.2), (x - side * 0.5, 0.012, z - 0.12),
                    (x - side * 1.0, 0.012, z + 0.2), (side * 0.6, 0.012, z + 0.05)], 0.008, (0.05, 0.05, 0.055), sides=5,
                   rust=0.0)
    # The stage: two planks on needles, slung from the rail by ropes.
    z0, z1, y = -3.9, -1.15, 2.02
    xs = [on_hull(1, z, y, 0.0)[0] for z in (z0, z1)]
    for z, x in ((z0 + 0.25, xs[0] + 0.02), (z1 - 0.25, xs[1] + 0.0)):
        x = breadth(z, y)
        k.beam((x + 0.02, y - 0.05, z), (x + 0.52, y - 0.05, z), 0.07, 0.09, (0.8, 0.7, 0.58), rust=0.0)
        for o in (0.08, 0.48):
            xt = breadth(z, rail(z)) + (0.07 if o < 0.2 else 0.09)
            steel.tube([(x + o, y - 0.11, z), (x + o, y + 0.05, z), (xt, rail(z) + 0.06, z), (xt - 0.2, rail(z) + 0.06, z),
                        (xt - 0.22, rail(z) - 0.35, z)], 0.009, (0.4, 0.35, 0.25), sides=5, rust=0.0, detail=True)
    for i, o in enumerate((0.1, 0.33)):
        a, e = breadth(z0, y) + o, breadth(z1, y) + o
        k.beam((a + 0.1, y + 0.018, z0 - 0.1 * i), (e + 0.1, y + 0.018 + 0.004 * i, z1 + 0.12 * i), 0.215, 0.036,
               shade((1.0, 0.92, 0.8), 0.95 - 0.2 * i), rust=0.0)
    for z, c in ((-2.9, PRIMER_RED), (-1.75, PRIMER_GREY)):
        x = breadth(z, y) + 0.32
        steel.lathe("y", (x, z), [(y + 0.04, 0.085), (y + 0.22, 0.09), (y + 0.225, 0.098), (y + 0.235, 0.09)], (0.5, 0.51, 0.5),
                    rust=0.3, sides=12, detail=True)
        steel.cyl("y", y + 0.2, y + 0.237, (x, z), 0.08, c, sides=12, rust=0.0, detail=True)


# --- Small boats -------------------------------------------------------------------------------------
class Lines:
    """A small boat's shell: `at(u, v, side)` with u from the stern (0) to the
    stem (1) and v from the keel (0) to the sheer (1); she lies along x, bow at
    +x, her keel's underside at y = `keel`."""

    def __init__(self, length, half, depth, keel=0.0, sheer=0.22, transom=0.62, rake=0.35, full=2.3, rise=0.12):
        self.length, self.half, self.depth, self.keel = length, half, depth, keel
        self.sheer, self.transom, self.rake, self.full, self.rise = sheer, transom, rake, full, rise

    def at(self, u, v, side, out=0.0):
        x, y, z = self._point(u, v)
        if out:
            e = 0.004
            u0, v0 = min(max(u, e), 1 - e), min(max(v, e), 1 - e)
            du = [p - q for p, q in zip(self._point(u0 + e, v0), self._point(u0 - e, v0))]
            dv = [p - q for p, q in zip(self._point(u0, v0 + e), self._point(u0, v0 - e))]
            n = _unit(_cross(dv, du))
            if n[2] < 0:
                n = tuple(-c for c in n)
            x, y, z = x + n[0] * out, y + n[1] * out, max(0.0, z + n[2] * out)
        return (x, y, side * z)

    def _point(self, u, v):
        mid = 0.42
        if u > mid:
            b = max(0.0, 1 - ((u - mid) / (1 - mid)) ** self.full) ** 0.8
        else:
            b = 1 - (1 - self.transom) * ((mid - u) / mid) ** 2.2
        fine = step(0.5, 1.0, u)
        g = (1 - max(0.0, 1 - v) ** 2.3) ** (0.62 + 0.55 * fine)
        top = self.depth * (1 + self.sheer * ((u - 0.38) / 0.62) ** 2)
        low = self.rise * self.depth * (max(0.0, (0.3 - u) / 0.3) ** 1.6 + 1.6 * max(0.0, (u - 0.72) / 0.28) ** 2.2)
        y = low + (top - low) * (v ** 1.45 * 0.75 + 0.25 * v)
        x = self.length * (u - 0.5) - self.rake * fine ** 2 * max(0.0, 1 - v) ** 1.4 * self.length * 0.3
        return x, self.keel + y, self.half * b * g


def _planked(k: Kit, lines: Lines, strakes, colour, inner, look=None, lap=0.012, thick=0.014, nu=18, keep=None, inside=None):
    """A shell of `strakes` planks a side, each lapped `lap` over the one below
    (0 for carvel, whose seams show as gaps), drawn inside and out. `keep(j)`
    gives the (u0, u1) that plank j covers."""
    for side in (-1, 1):
        for j in range(strakes):
            u0, u1 = keep(j, side) if keep else (0.0, 1.0)
            if u1 - u0 < 0.02:
                continue
            v0, v1 = j / strakes, (j + 1) / strakes
            e = 0.09 / strakes
            n = max(3, round(nu * (u1 - u0)))
            us = [u0 + (u1 - u0) * i / n for i in range(n + 1)]
            sect = ([(v0, 0.0), (v0, thick + lap), ((v0 + v1) / 2, thick + lap * 0.5), (v1, thick), (v1, 0.0)] if lap else
                    [(v0, thick * 0.55), (v0 + e, thick), ((v0 + v1) / 2, thick), (v1 - e, thick), (v1, thick * 0.55)])
            rows = [[lines.at(u, v, side, o) for v, o in sect] for u in us]
            k.grid(rows, lambda p, i, q, j=j, side=side: colour(p, us[i], j, side, q),
                   lambda p, side=side: (0.0, p[1] - lines.keel - lines.depth * 0.95, side * 0.6), look=look, smooth=False)
            rows = [[lines.at(u, v, side) for v in (v0, (v0 + v1) / 2, v1)] for u in us]
            k.grid(rows, lambda p, i, q, j=j, side=side: inner(p, us[i], j, side, q),
                   lambda p, side=side: (0.0, lines.keel + lines.depth * 1.3 - p[1], -side * 0.8), look=inside or look, smooth=False)


def _rib(k: Kit, lines: Lines, u, v1, w, d, colour, side, look=None, n=7, out=-0.004, v0=0.0):
    """A frame following the shell inside (or, bare, on its own) at station u."""
    rows = []
    for i in range(n + 1):
        v = v0 + (v1 - v0) * i / n
        ring = []
        for du, o in ((-w / 2, out), (w / 2, out), (w / 2, out - d), (-w / 2, out - d)):
            x, y, z = lines.at(u, v, side, 0.0)
            q = lines.at(u, v, side, 0.01)
            nn = _unit(tuple(a - b for a, b in zip(q, (x, y, z))) if z * side > 0.012 else (0.0, -1.0, 0.0))
            ring.append((x + du, y + nn[1] * o, z + nn[2] * o))
        rows.append(ring + [ring[0]])
    _ribbon(k, rows, lambda p: k.wear(colour, p, 0.0), look)


def _gunwale(k: Kit, lines: Lines, v, w, h, colour, look=None, u0=0.0, u1=1.0, n=16, sides=(-1, 1), out=0.0, rust=0.0):
    """A square strake or stringer along the shell at v, `w` out by `h` deep."""
    for side in sides:
        rows = []
        for i in range(n + 1):
            u = u0 + (u1 - u0) * i / n
            x, y, z = lines.at(u, v, side)
            rows.append([(x, y + b, side * max(0.0, abs(z) + a + out)) for a, b in ((0, 0), (w, 0), (w, h), (0, h), (0, 0))])
        _ribbon(k, rows, lambda p: k.wear(colour, p, rust), look)


def _end(k: Kit, lines: Lines, u, d, colour, look=None, n=8, thick=0.03, out=0.0):
    """A flat transom at station u, facing `d` (-1 aft)."""
    for s, off in ((d, 0.0), (-d, thick)):
        rows = [[tuple(a + b for a, b in zip(lines.at(u, i / n, 1, out), (-d * off, 0.0, 0.0)))[:2]
                 + (lines.at(u, i / n, 1, out)[2] * c,) for c in (-1, -0.5, 0, 0.5, 1)] for i in range(n + 1)]
        k.grid(rows, lambda p, i, j: k.wear(colour, p, 0.05, 0.6), lambda p, s=s: (s, 0.0, 0.0), look=look, smooth=False)


def _stem_bar(k: Kit, lines: Lines, w, d, colour, look=None, n=8, keel_u=0.1, rust=0.0):
    """Keel, forefoot and stem in one run of timber."""
    pts = [lines.at(keel_u + (0.98 - keel_u) * i / 6, 0.0, 1) for i in range(7)] + [lines.at(1.0, i / n, 1) for i in range(1, n + 1)]
    pts = [(x, y, 0.0) for x, y, _ in pts]
    pts.append((pts[-1][0] + 0.02, pts[-1][1] + 0.06, 0.0))
    for a, e in zip(pts, pts[1:]):
        ext = _unit(tuple(q - p for p, q in zip(a, e)))
        k.beam(a, tuple(q + c * 0.01 for q, c in zip(e, ext)), w, d, colour, look=look, rust=rust)


PLANK = "wood"  # planed boards, weathered
FRESH = "wood_floor"  # new larch
CANVAS = "tarp_blue"  # its weave; the colour is painted over it


@model
def rowing_boat(b: Model, upturned=False, hue=0):
    """A 3.2 m clinker dinghy, bow to +x. `upturned` lays her keel up across a
    pair of trestles; `hue` picks her paint."""
    m = Model(b._part_geo) if upturned else b
    k = Kit(m, STEEL, 5 + hue)
    lines = Lines(3.2, 0.68, 0.5, keel=0.06, sheer=0.42, transom=0.6, rake=0.32)
    top, low = ((CREAM, (0.2, 0.36, 0.42)), ((0.3, 0.45, 0.5), (0.42, 0.15, 0.1)), ((0.62, 0.2, 0.13), CREAM))[hue % 3]

    def paint(p, u, j, side, q):
        n = fbm(p[0] * 2.6 + side, p[1] * 5, p[2] * 2.6)
        c = shade(top if j >= 4 else low, 0.82 + 0.3 * noise(j * 3.7 + side, 1.0, hue + 0.5))
        c = mix(c, (0.38, 0.33, 0.27), 0.6 * step(0.48, 0.75, n))  # bare wood under the flaked coat
        return (*shade(c, 0.45 if q in (0, 1) else 0.95 + 0.1 * n), 1.2)

    def bare(p, u, j, side, q):
        n = fbm(p[0] * 2.0, p[1] * 4, p[2] * 3 + side)
        c = mix((0.86, 0.76, 0.62), (0.45, 0.47, 0.4), n)
        return (*shade(c, 0.55 + 0.5 * step(0.0, 0.35, p[1] - lines.keel)), 1.2)
    _planked(k, lines, 7, paint, bare, inside=PLANK, nu=15)
    _end(k, lines, 0.0, -1, top, out=0.027)
    _stem_bar(k, lines, 0.045, 0.07, (0.9, 0.78, 0.62), look=PLANK)
    k.box(-1.5, 0.75, 0.0, 0.075, -0.022, 0.022, (0.8, 0.7, 0.56), look=PLANK, rust=0.0)
    _gunwale(k, lines, 1.0, 0.03, 0.035, (0.95, 0.82, 0.64), look=PLANK, n=14)
    for i in range(7):
        for side in (-1, 1):
            _rib(k, lines, 0.1 + 0.115 * i, 0.98, 0.022, 0.014, (0.75, 0.64, 0.5), side, look=PLANK, n=5)
    for u in (0.2, 0.47, 0.72):
        x, y, z = lines.at(u, 0.7, 1)
        k.box(x - 0.11, x + 0.11, y, y + 0.024, -z - 0.03, z + 0.03, (0.92, 0.82, 0.68), look=PLANK, rust=0.0)
        for s in (-1, 1):
            k.hull([(x + dx, y + yy, s * (z + zz)) for dx in (-0.018, 0.018) for yy, zz in ((0.02, 0.04), (0.02, -0.14),
                                                                                       (0.17, 0.075))],
                   (0.7, 0.6, 0.46), look=PLANK, rust=0.0, detail=True)
    for z in (-0.24, -0.08, 0.08, 0.24):
        k.box(-1.05, 0.75, 0.13, 0.145, z - 0.065, z + 0.065, (0.72, 0.66, 0.56), look=PLANK, rust=0.0)
    x, y, z = lines.at(0.38, 1.0, 1)
    for s in (-1, 1):
        k.tube([(x + math.cos(t) * 0.045, y + 0.1 - math.sin(t) * 0.055, s * (z + 0.012)) for t in (0.1 + 0.98 * i for i in range(4))],
               0.008, GREY, sides=5, rust=0.6, detail=True)
        k.tube([(x, y - 0.02, s * (z + 0.012)), (x, y + 0.05, s * (z + 0.012))], 0.009, GREY, sides=5, rust=0.6, detail=True)
    if not upturned:
        for s in (-1, 1):
            a, e = (-1.15, 0.42, s * 0.2), (1.0, 0.44, s * 0.13)
            k.tube([a, e], 0.021, (0.95, 0.8, 0.6), sides=6, look=PLANK, rust=0.0)
            k.beam(tuple(p + (q - p) * 0.72 for p, q in zip(a, e)), tuple(p + (q - p) * 1.04 for p, q in zip(a, e)), 0.12, 0.014,
                   (0.7, 0.66, 0.58), rust=0.0)
        return
    from mathutils import Matrix  # noqa: PLC0415 (Blender only)

    turn = Matrix.Translation((0.0, 1.27, 0.0)) @ Matrix.Rotation(PI, 4, "X")
    b.main.extend(m.main, turn)
    b.detail.extend(m.detail, turn)
    t = Kit(b, PLANK, 9)
    for x in (-0.85, 0.75):
        t.box(x - 0.045, x + 0.045, 0.62, 0.71, -0.78, 0.78, (0.85, 0.72, 0.55), rust=0.0)
        for s in (-1, 1):
            for d in (-1, 1):
                t.beam((x + d * 0.2, 0.0, s * 0.68), (x + d * 0.02, 0.66, s * 0.58), 0.07, 0.04, (0.75, 0.64, 0.5), rust=0.0)
            t.box(x - 0.15, x + 0.15, 0.2, 0.26, s * 0.65 - 0.015, s * 0.65 + 0.015, (0.8, 0.68, 0.52), rust=0.0)


@model
def yacht_cradle(b: Model):
    """A 5 m day-boat laid up on a steel cradle under a torn tarpaulin, bow to
    +x, within 2.6 x 2.0 m of her centre and 3.2 m high."""
    k = Kit(b, STEEL, 21)
    keel = 0.62
    lines = Lines(5.0, 0.98, 0.98, keel=keel, sheer=0.3, transom=0.68, rake=0.42, rise=0.16)
    wl = keel + 0.5

    def paint(p, u, j, side, q):
        n = fbm(p[0] * 1.6, p[1] * 3, p[2] * 1.6 + 4)
        if p[1] > wl:
            c = mix((0.75, 0.74, 0.68), (0.56, 0.55, 0.48), n)
        else:
            c = mix((0.16, 0.26, 0.36), (0.3, 0.38, 0.42), n)
            c = mix(c, SLIME, 0.7 * step(0.5, 0.7, noise(p[0] * 3, p[1] * 4, side)))
        c = mix(c, (0.36, 0.3, 0.24), 0.9 * step(0.56, 0.68, noise(p[0] * 2.2, j * 1.7, side * 3.0)))
        return (*shade(c, 0.55 if q in (0, 4) else 0.85 + 0.2 * _h(j, side, 4)), 1.1)

    def bare(p, u, j, side, q):
        return (*shade((0.7, 0.62, 0.52), 0.5 + 0.6 * fbm(p[0] * 2, p[1] * 4, p[2])), 1.2)
    _planked(k, lines, 11, paint, bare, lap=0.0, thick=0.02, nu=23, inside=PLANK)
    _end(k, lines, 0.0, -1, (0.95, 0.72, 0.5), look=PLANK, out=0.024)
    _stem_bar(k, lines, 0.07, 0.1, (0.16, 0.26, 0.36))
    # The ballast keel, its rudder, the rubbing strake and toe rail.
    k.hull([(x, y, z) for z in (-0.05, 0.05) for x, y in ((-1.75, keel + 0.1), (0.95, keel + 0.1), (0.6, 0.3), (-1.55, 0.22))],
           RED, rust=0.5)
    k.hull([(x, y, z) for z in (-0.022, 0.022) for x, y in ((-2.52, keel + 1.12), (-2.3, 0.4), (-1.78, 0.32), (-2.46, keel + 1.12),
                                                            (-1.95, keel + 0.3))], (0.62, 0.5, 0.36), look=PLANK, rust=0.0)
    _gunwale(k, lines, 0.88, 0.035, 0.05, (0.8, 0.66, 0.48), look=PLANK, n=18, out=0.02)
    _gunwale(k, lines, 1.0, 0.03, 0.05, (0.85, 0.7, 0.5), look=PLANK, n=18)
    for i in range(9):
        for side in (-1, 1):
            _rib(k, lines, 0.06 + 0.1 * i, 0.98, 0.035, 0.025, (0.7, 0.58, 0.44), side, look=PLANK, n=5)
    # The foredeck and a low cuddy, seen where the tarpaulin has gone.
    rows = [[(lambda p, c=c: (p[0], p[1] + 0.02 + 0.05 * (1 - c * c), p[2] * c))(lines.at(0.6 + 0.4 * i / 8, 1.0, 1))
             for c in (-1, -0.6, -0.2, 0.2, 0.6, 1)] for i in range(9)]
    k.grid(rows, lambda p, i, j: (*mix((0.6, 0.58, 0.5), (0.42, 0.36, 0.28), fbm(p[0] * 3, p[2] * 3, 1.0)), 1.2),
           lambda p: (0.0, 1.0, 0.0))
    sheer = keel + 1.0
    k.hull([(x, y, s * z) for s in (-1, 1) for x, y, z in ((-0.35, sheer, 0.62), (1.35, sheer + 0.06, 0.42), (-0.3, sheer + 0.36, 0.52),
                                                          (1.05, sheer + 0.32, 0.34))], (0.72, 0.7, 0.62), rust=0.1, dirt=0.7)
    for s in (-1, 1):
        k.hull([(x, y, s * z) for x, y, z in ((0.0, sheer + 0.12, 0.612), (0.7, sheer + 0.13, 0.515), (0.66, sheer + 0.24, 0.478),
                (0.04, sheer + 0.25, 0.566), (0.0, sheer + 0.12, 0.585), (0.7, sheer + 0.13, 0.49))], (0.05, 0.06, 0.065), rust=0.0)
    _tarpaulin(k, lines)
    # The cradle: two bilge rails on posts with pads, cross beams, a keel shoe.
    for x in (-1.35, 0.85):
        k.beam((x, 0.09, -1.2), (x, 0.09, 1.2), 0.12, 0.14, (0.27, 0.17, 0.115), rust=0.7)
        for s in (-1, 1):
            u = x / 5.0 + 0.5
            hx, hy, hz = lines.at(u, 0.5, s, 0.05)
            k.beam((x, 0.1, s * 1.12), (x, hy - 0.03, s * (abs(hz) + 0.08)), 0.07, 0.07, (0.27, 0.17, 0.115), rust=0.6)
            k.beam((x, 0.14, s * 0.4), (x, hy * 0.62, s * 1.0), 0.05, 0.05, (0.27, 0.17, 0.115), rust=0.7)
            pad = [lines.at(u + du, 0.5 + dv, s, o) for du in (-0.05, 0.05) for dv in (-0.08, 0.08) for o in (0.022, 0.06)]
            k.hull(pad, (0.2, 0.17, 0.13), rust=0.0)
            k.box(x - 0.12, x + 0.12, 0.0, 0.03, s * 1.12 - 0.12, s * 1.12 + 0.12, (0.27, 0.17, 0.115), rust=0.6)
    for s in (-0.32, 0.32):
        k.beam((-1.95, 0.16, s), (1.5, 0.16, s), 0.09, 0.09, (0.27, 0.17, 0.115), rust=0.7)
    for x in (-1.3, -0.4, 0.45):
        k.box(x - 0.1, x + 0.1, 0.2, 0.26 if x > 0 else 0.23, -0.4, 0.4, (0.8, 0.7, 0.56), look=PLANK, rust=0.0)
    k.beam((1.62, 0.0, 0.0), (1.72, keel + 0.32, 0.0), 0.1, 0.1, (0.8, 0.68, 0.52), look=PLANK, rust=0.0)


def _tarpaulin(k: Kit, lines: Lines):
    """A blue-green tarp over a ridge pole, sagging between its lashings and
    torn open forward: a double-sided sheet with a ragged edge."""
    nu, nv = 26, 16
    ridge = lines.keel + lines.depth + 0.78

    def at(i, j):
        u, c = i / nu, -1 + 2 * j / nv
        x = -2.56 + 3.75 * u
        uu = max(0.0, min(1.0, x / 5.0 + 0.5))
        ex, ey, ez = lines.at(uu, 1.0, 1)
        a = abs(c)
        side = 1 if c > 0 else -1
        # Straight down from the ridge to the rail, then hanging beside it.
        if a < 0.68:
            f = a / 0.68
            y = ridge + (ey + 0.13 - ridge) * f ** 1.1 - 0.13 * math.sin(PI * f) * (0.5 + 0.5 * math.sin(u * 17.0) ** 2)
            z = (ez + 0.11) * f
        else:
            f = (a - 0.68) / 0.32
            y = ey + 0.13 - 0.42 * f * (0.75 + 0.5 * noise(u * 9, side + 2.0))
            z = ez + 0.11 + 0.035 * math.sin(u * 40 + side) * f + 0.03 * f
        y += 0.025 * (noise(u * 14, c * 7, 3.0) - 0.5) - 0.05 * math.sin(u * PI * 3) ** 2 * (1 - a)
        return (x + 0.05 * (noise(c * 6, u * 3) - 0.5), y, side * z)
    pts = [[at(i, j) for j in range(nv + 1)] for i in range(nu + 1)]

    def torn(i, j):
        u, c = (i + 0.5) / nu, -1 + 2 * (j + 0.5) / nv
        edge = 0.8 + 0.22 * noise(c * 5.0, 3.0) - (0.2 if 0.1 < c < 0.55 else 0.0)
        hole = (u - 0.42) ** 2 / 0.012 + (c + 0.42) ** 2 / 0.03 < 0.5 + noise(i, j, 4.0)
        return u > edge or hole

    def colour(p, i, j):
        n = fbm(p[0] * 1.7, p[1] * 2.2, p[2] * 1.7)
        c = mix((0.11, 0.23, 0.33), (0.3, 0.42, 0.47), n)
        c = mix(c, (0.26, 0.27, 0.2), 0.6 * step(0.5, 0.75, noise(p[0] * 2.4, p[2] * 2.4, 7.0)))
        return (*shade(c, 0.9 if j in (0, nv) else 1.0), 1.5)
    mid = lambda p: (0.0, 1.0, 0.0) if abs(p[2]) < 0.75 and p[1] > lines.keel + lines.depth + 0.2 else (0.0, 0.25, p[2])  # noqa: E731
    k.grid(pts, colour, mid, look=CANVAS, skip=torn)
    inner = [[(x, y - 0.012, z * 0.985) for x, y, z in row] for row in pts]
    k.grid(inner, lambda p, i, j: (*shade(colour(p, i, j)[:3], 0.55), 1.5), lambda p: tuple(-c for c in mid(p)), look=CANVAS, skip=torn)
    k.tube([(-2.5, ridge - 0.12, 0.0), (1.55, ridge - 0.16, 0.0)], 0.03, (0.8, 0.68, 0.5), sides=7, look=PLANK, rust=0.0)
    for x in (-2.2, 1.45):
        k.tube([(x, lines.keel + 0.6, 0.0), (x, ridge - 0.12, 0.0)], 0.028, (0.75, 0.63, 0.46), sides=6, look=PLANK, rust=0.0)
    # Lashings down to the cradle.
    for i in range(3, 21, 4):
        for j, s in ((0, -1), (nv, 1)):
            p = pts[i][j]
            k.tube([p, (p[0] + 0.1, 0.16, s * 0.34)], 0.007, (0.62, 0.56, 0.42), sides=4, rust=0.0, detail=True)


@model
def hull_in_build(b: Model):
    """A 9.2 m larch hull on the slip, bow to +x, planked from the stern: keel,
    frames, and stringers stand bare toward the bow. 2.6 m high, 3 m across;
    she stands on her own keel blocks and shores."""
    k = Kit(b, PLANK, 31)
    keel = 0.395
    lines = Lines(9.0, 1.36, 1.62, keel=keel, sheer=0.3, transom=0.66, rake=0.36, rise=0.15)
    new, old = (0.72, 0.78, 0.84), (1.0, 0.9, 0.76)
    n = 14

    def reach(j, side):
        # Planking goes on from the garboard up and the sheer down, from the stern.
        ends = (0.84, 0.8, 0.72, 0.66, 0.6, 0.52, 0.44, 0.34, 0.0, 0.0, 0.0, 0.46, 0.62, 0.78)
        return (0.0, max(0.0, ends[j] + (0.05 if side < 0 and ends[j] else 0.0) + 0.03 * (_h(j, side, 2) - 0.5)))

    def plank(p, u, j, side, q):
        c = shade(new, 0.72 + 0.4 * _h(j, side + 3, 8))
        c = shade(c, 0.9 + 0.2 * fbm(p[0] * 1.5, p[1] * 5, 2.0))
        if j < 2:
            c = mix(c, (0.62, 0.3, 0.2), 0.75)  # red lead on the lowest strakes
        return (*shade(c, 0.4 if q in (0, 4) else 1.0), 1.2)

    def inner(p, u, j, side, q):
        return (*shade(new, 0.5 + 0.3 * fbm(p[0], p[1] * 3, 5.0)), 1.2)
    _planked(k, lines, n, plank, inner, look=FRESH, lap=0.0, thick=0.03, nu=26, keep=reach)
    _end(k, lines, 0.0, -1, (0.8, 0.82, 0.84), look=FRESH, out=0.034, thick=0.05)
    _stem_bar(k, lines, 0.13, 0.17, old, look=PLANK, n=10, keel_u=0.02)
    k.box(-4.2, 2.7, keel - 0.17, keel + 0.03, -0.075, 0.075, old, rust=0.0)
    k.box(-4.1, 2.9, keel + 0.09, keel + 0.18, -0.06, 0.06, shade(old, 0.85), rust=0.0)
    m = 17
    for i in range(m):
        u = 0.035 + 0.905 * i / (m - 1)
        for side in (-1, 1):
            _rib(k, lines, u, 1.03 if i % 2 else 0.995, 0.055, 0.075, shade(old, 0.8 + 0.2 * _h(i, side, 5)), side, n=8)
        x, y, _ = lines.at(u, 0.0, 1)
        w = lines.at(u, 0.2, 1)[2]
        if w > 0.12:
            k.hull([(x + dx, y + yy, s * z) for dx in (-0.03, 0.03) for s in (-1, 1) for yy, z in ((0.03, 0.06), (0.17, w * 0.94), (0.2, 0.0))],
                   shade(old, 0.85), rust=0.0)
    # Ribbands hold the frames fair where no plank is on; the beam shelf inside.
    for v, u0 in ((0.4, 0.62), (0.63, 0.02), (0.72, 0.02), (0.88, 0.62)):
        _gunwale(k, lines, v, 0.03, 0.05, (1.0, 0.88, 0.7), u0=u0, u1=0.985, n=14, out=0.0)
    _gunwale(k, lines, 0.93, 0.04, 0.09, shade(old, 0.8), u0=0.01, u1=0.93, n=14, out=-0.15)
    for i in range(6):
        u = 0.1 + 0.14 * i
        x, y, z = lines.at(u, 0.95, 1)
        k.box(x - 0.045, x + 0.045, y - 0.02, y + 0.07, -z + 0.08, z - 0.08, shade(old, 0.9), rust=0.0)
    # Blocks, bilge shores, a temporary brace over the frames, clamps on the last plank.
    for x in (-3.6, -2.2, -0.8, 0.6, 2.0):
        k.box(x - 0.13, x + 0.13, 0.0, 0.14, -0.32, 0.32, shade(old, 0.7), bevel=0.012, rust=0.0)
        k.box(x - 0.11, x + 0.11, 0.14, keel - 0.17, -0.24, 0.24, shade(old, 0.85), bevel=0.012, rust=0.0)
    for x in (-2.9, -0.6, 1.5):
        u = x / 9.0 + 0.5
        for s in (-1, 1):
            hx, hy, hz = lines.at(u, 0.34, s, 0.06)
            foot = (x, 0.04, s * 1.4)
            k.beam(foot, (hx, hy, hz), 0.09, 0.09, shade(old, 0.75), rust=0.0)
            k.box(x - 0.13, x + 0.13, 0.0, 0.05, s * 1.36 - 0.13, s * 1.36 + 0.13, shade(old, 0.6), rust=0.0)
    steel = Kit(b, STEEL, 33)
    for side in (-1, 1):
        for j in (6, 11):
            u = max(0.05, reach(j, side)[1] - 0.03)
            p, q = lines.at(u, (j + 0.9) / n, side, 0.05), lines.at(u, (j + 0.9) / n, side, -0.13)
            steel.tube([p, (p[0], p[1] + 0.1, p[2]), (q[0], q[1] + 0.1, q[2]), q], 0.013, (0.25, 0.3, 0.42), sides=5, rust=0.4,
                       detail=True)
