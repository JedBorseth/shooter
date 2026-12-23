"""The fishmonger's van on Harbour Street: a pre-war snub-nosed panel van, its
cab open to look into, painted panel by panel with a year of mud and rain.

Local space: x across, y up, z forward, 4.8 m long. Panels are grids of quads
whose vertices carry the paint and its dirt ("shaded" parts), so nothing on it
is one flat colour; openings are left out of the grid along its own lines.
"""

from __future__ import annotations

import math

from .containers import Local
from .plan import PARTS, PI, tube, text

HL, HW, TOP = 2.4, 1.0, 2.2
BELT, SCREEN = 1.44, 2.0  # the windows' sill and the windscreen's head
COWL = 1.42  # where the cab's side ends at the belt
RAKE = 0.6  # how far the screen leans back per metre
WHEELS = (-1.5, 1.62)
R = 0.36
MUD, RUST, BLACK, CHALK = (0.4, 0.345, 0.275), (0.33, 0.17, 0.09), (0.05, 0.05, 0.05), (0.33, 0.37, 0.45)


def _hash(a, b, c=0):
    v = math.sin(a * 127.1 + b * 311.7 + c * 74.7) * 43758.5453
    return v - math.floor(v)


def _noise(x, y, seed=0):
    i, j = math.floor(x), math.floor(y)
    u, v = x - i, y - j
    u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
    return (_hash(i, j, seed) * (1 - u) + _hash(i + 1, j, seed) * u) * (1 - v) + (_hash(i, j + 1, seed) * (1 - u) + _hash(i + 1, j + 1, seed) * u) * v


def _dirt(p):
    """(r, g, b, weight, roughness) on the paint at a local point: road mud up
    from the sills and behind the wheels, rust at the seams, rain down the
    sides, paint gone to chalk on top."""
    x, y, z = p
    mud = max(0.0, 1.0 - (y - 0.38) / 0.55) ** 1.4 * (0.55 + 0.5 * _noise(z * 3, y * 4, 1))
    for w in WHEELS:
        mud += 0.5 * max(0.0, 1.0 - math.hypot(z - w + 0.35, (y - 0.5) * 1.2) / 0.7) * _noise(z * 7, y * 7, 2)
    rust = max(0.0, _noise(z * 5.5, y * 5.5, 3) - 0.74) * 3.2 * max(0.15, 1.0 - (y - 0.4) / 0.8)
    run = max(0.0, _noise(z * 11, y * 0.7, 4) - 0.55) * 1.0 * (0.4 < y < 1.95) * abs(x) ** 2
    top = max(0.0, (y - 1.95) / 0.25) * (0.3 + 0.3 * _noise(x * 2, z * 2, 5))
    best = max((mud, MUD, 1.5), (rust, RUST, 1.6), (run * 0.75, (0.16, 0.17, 0.17), 1.3), (top, CHALK, 1.25))
    return (*best[1], max(0.0, min(0.9, best[0])), best[2])


def wound(verts, faces, target):
    """The faces, each wound so that it looks along `target(its middle)`."""
    out = []
    for f in faces:
        a, b, c = (verts[k] for k in f[:3])
        n = [(b[(i + 1) % 3] - a[(i + 1) % 3]) * (c[(i + 2) % 3] - a[(i + 2) % 3]) - (b[(i + 2) % 3] - a[(i + 2) % 3]) * (c[(i + 1) % 3] - a[(i + 1) % 3]) for i in range(3)]
        t = target([sum(verts[k][i] for k in f) / len(f) for i in range(3)])
        out.append(tuple(f) if sum(p * q for p, q in zip(n, t)) >= 0 else tuple(reversed(f)))
    return out


def _plating(p):
    """Chrome gone grey, with rust pricking through it low down."""
    pit = max(0.0, _noise(p[0] * 14 + 3, p[2] * 14 + p[1] * 9, 11) - 0.62) * 2.2
    return (0.34, 0.24, 0.17, min(0.9, 0.55 + pit), 3.0) if pit > 0.1 else (0.36, 0.37, 0.39, 0.82, 1.8)


class _Van:
    def __init__(self, x, z, yaw, look):
        self.at, self.look = Local(x, 0.0, z, yaw), look

    def mesh(self, verts, faces, look=None, mix=None, smooth=True, away=(0.0, 1.1, None), inward=False):
        """Faces wound to look away from a point (z None: level with the face), or toward it."""
        def target(m):
            return [(m[i] - (m[2] if away[i] is None else away[i])) * (-1 if inward else 1) for i in range(3)]
        shade = mix or [_dirt(v) for v in verts]
        PARTS.append({"kind": "shaded", "look": look or self.look, "verts": [self.at(v) for v in verts], "faces": wound(verts, faces, target), "mix": shade, "smooth": smooth})

    def tube(self, pts, r, look, sides=6, detail=False):
        if look != "chrome":
            tube([self.at(p) for p in pts], r, look, sides=sides, detail=detail)
            return
        # Plating years old: a rod whose vertices dull and pit the bright metal.
        verts, rings = [], []
        for i, p in enumerate(pts):
            a, b = pts[max(0, i - 1)], pts[min(len(pts) - 1, i + 1)]
            d = [q - w for w, q in zip(a, b)]
            m = math.hypot(*d) or 1.0
            d = [q / m for q in d]
            ref = (0.0, 1.0, 0.0) if abs(d[1]) < 0.8 else (1.0, 0.0, 0.0)
            u = (d[1] * ref[2] - d[2] * ref[1], d[2] * ref[0] - d[0] * ref[2], d[0] * ref[1] - d[1] * ref[0])
            m = math.hypot(*u)
            u = [q / m for q in u]
            w = (d[1] * u[2] - d[2] * u[1], d[2] * u[0] - d[0] * u[2], d[0] * u[1] - d[1] * u[0])
            rings.append(range(len(verts), len(verts) + sides))
            verts += [tuple(p[j] + r * (math.cos(2 * PI * k / sides) * u[j] + math.sin(2 * PI * k / sides) * w[j]) for j in range(3)) for k in range(sides)]
        for i in range(len(pts) - 1):
            mid = [(p + q) / 2 for p, q in zip(pts[i], pts[i + 1])]
            own = [verts[k] for k in (*rings[i], *rings[i + 1])]
            faces = [(k, (k + 1) % sides, sides + (k + 1) % sides, sides + k) for k in range(sides)]
            faces += [tuple(range(sides))] * (i == 0) + [tuple(range(sides, 2 * sides))] * (i == len(pts) - 2)
            side = wound(own, faces[:sides], lambda q, mid=mid: [q[j] - mid[j] for j in range(3)])
            caps = wound(own, faces[sides:], lambda q, mid=mid: [q[j] - mid[j] for j in range(3)])
            PARTS.append({"kind": "shaded", "look": "chrome", "verts": [self.at(q) for q in own], "faces": side + caps, "mix": [_plating(q) for q in own], "smooth": True,
                          **({"detail": True} if detail else {})})

    def lathe(self, c, axis, prof, look, n=20, mix=None, squash=None, face=None):
        """`prof` (along, radius) turned about `axis` ("x" or "z") through c;
        its faces look away from its middle, or along `face`."""
        verts, rings, faces = [], [], []
        for a, r in prof:
            ring = []
            for k in range(n if r > 0 else 1):
                t = 2 * PI * k / n
                p = (c[0] + a, c[1] + r * math.sin(t), c[2] + r * math.cos(t)) if axis == "x" else (c[0] + r * math.cos(t), c[1] + r * math.sin(t), c[2] + a)
                ring.append(len(verts))
                verts.append(squash(p) if squash else p)
            rings.append(ring * n if r <= 0 else ring)
        for p, q in zip(rings, rings[1:]):
            faces += [tuple(dict.fromkeys((p[k], p[(k + 1) % n], q[(k + 1) % n], q[k]))) for k in range(n)]
        mid = sum(a for a, _ in prof) / len(prof)
        o = (c[0] + mid, c[1], c[2]) if axis == "x" else (c[0], c[1], c[2] + mid)
        target = (lambda m: face) if face else (lambda m: [m[i] - o[i] for i in range(3)])
        PARTS.append({"kind": "shaded", "look": look, "verts": [self.at(v) for v in verts], "faces": wound(verts, faces, target),
                      "mix": [mix(v) for v in verts] if mix else [_plating(v) for v in verts] if look == "chrome" else [(0, 0, 0, 0.0, 1.0)] * len(verts), "smooth": True})


def _section(z):
    """Half the body's outline at z, sill to roof's middle: (x, y)."""
    k = max(0.0, (-HL + 0.34 - z) / 0.34)  # the tail tucks in and its roof rolls down
    w, h = HW * (1.0 - 0.09 * k * k), TOP - 0.15 * k * k
    h -= 0.05 * max(0.0, z - 0.2) ** 2
    return [(0.955 * w, 0.42), (0.98 * w, 0.56), (0.995 * w, 0.8), (w, 1.08), (0.995 * w, 1.3), (0.985 * w, BELT),
            (0.962 * w, 1.68), (0.935 * w, 1.9), (0.905 * w, h - 0.2), (0.84 * w, h - 0.105), (0.72 * w, h - 0.045), (0.5 * w, h - 0.008), (0.25 * w, h + 0.012), (0.0, h + 0.018)]


def _body(v: _Van):
    # Columns: (z at the belt, how far each follows the screen's rake above it).
    cols = [(-2.4, 0), (-2.33, 0), (-2.22, 0), (-2.06, 0), (-1.94, 0), (-1.72, 0), (-1.5, 0), (-1.28, 0), (-1.06, 0), (-0.8, 0), (-0.5, 0), (-0.2, 0), (0.1, 0), (0.36, 0),
            (0.46, 0), (0.72, 0.3), (1.0, 0.65), (1.28, 1), (COWL, 1)]
    n = len(_section(0.0))
    for s in (-1, 1):
        verts = []
        for zb, lean in cols:
            for i in range(n):
                z = zb
                x, y = _section(z)[i]
                if y > BELT:
                    z = zb - lean * RAKE * (min(y, SCREEN + 0.02) - BELT)
                    x, y = _section(z)[i]
                verts.append((s * x, y, z))
        faces = []
        for c in range(len(cols) - 1):
            for i in range(n - 1):
                if cols[c][0] in (0.46, 0.72, 1.0) and i in (5, 6):  # the door's glass
                    continue
                if i < 2 and any(abs((cols[c][0] + cols[c + 1][0]) / 2 - w) < (0.44, 0.25)[i] for w in WHEELS):
                    continue
                faces.append((c * n + i, (c + 1) * n + i, (c + 1) * n + i + 1, c * n + i + 1))
        v.mesh(verts, faces)
        # Its inside, from the bulkhead forward, in the undercoat.
        inner = [(x - s * 0.03, y - 0.03 * (y > 1.9), z) for x, y, z in verts]
        v.mesh(inner, [f for f in faces if f[0] // n >= 13], "paint_grey", [(0.1, 0.1, 0.09, 0.5, 1.2)] * len(inner), inward=True)
        # Glass in the door, its rubber, and the shut line round the door.
        gl = [verts[c * n + i] for c, i in ((14, 5), (17, 5), (17, 7), (14, 7))]
        gl = [(x - s * 0.012, y, z) for x, y, z in gl]
        v.at.hull(gl + [(x - s * 0.005, y, z) for x, y, z in gl], "glass_cab")
        v.tube(gl + gl[:1], 0.017, "rubber", 5)
        mid = [(gl[0][i] * 0.35 + gl[1][i] * 0.65, gl[3][i] * 0.35 + gl[2][i] * 0.65) for i in range(3)]
        v.tube([[p[0] for p in mid], [p[1] for p in mid]], 0.009, "chrome", 4, True)
        shut = lambda z, i0, i1, lean=0.0: [(s * (_section(z)[i][0] + 0.002), _section(z)[i][1], z - lean * max(0.0, _section(z)[i][1] - BELT)) for i in range(i0, i1)]  # noqa: E731
        back = shut(0.38, 0, 9)
        front = shut(1.36, 3, 6)
        top = [(s * (_section(q)[8][0] + 0.004), _section(q)[8][1], q) for q in (0.38, 0.65, 0.95)]
        for pts in (back, front, top):
            v.tube(pts, 0.006, "paint_black", 4)
        for y in (0.98, 1.36):  # hinges
            v.tube([(s * 1.005, y - 0.05, 1.34), (s * 1.005, y + 0.05, 1.34)], 0.016, v.look, 6)
        v.tube([(s * 1.0, 1.2, 0.47), (s * 1.045, 1.2, 0.48), (s * 1.045, 1.19, 0.6)], 0.012, "chrome", 5)
        # Drip rail over the door, a moulding along the belt, coach lines.
        v.tube([(s * (_section(z)[8][0] + 0.012), _section(z)[8][1] + 0.03, z) for z in (-2.2, -1.2, -0.2, 0.5, 1.0)], 0.013, v.look, 5)
        for y, r, look in ((1.35, 0.013, v.look), (0.72, 0.004, "paint_cream")):
            for z0, z1 in (((-2.3, 0.36), (0.4, 1.34)) if y > 1 else ((-0.98, 0.36),)):
                v.tube([(s * (0.997 if y > 1 else 0.992), y, z0), (s * (0.997 if y > 1 else 0.992), y, z1)], r, look, 5)
    # The tail: two doors, their lights, straps, handle, lamp, plate.
    ring = _section(-HL)
    full = [(x, y, -HL) for x, y in ring] + [(-x, y, -HL) for x, y in reversed(ring[:-1])]
    hole = [(sx, y) for sx in (0.12, 0.62) for y in (1.42, 1.78)]
    verts = [(sx * x, y, -HL - 0.03 * (1 - (x / 0.92) ** 2)) for sx in (-1, 1) for x in (0.0, 0.12, 0.37, 0.62, 0.8) for y in (0.44, 0.62, 0.9, 1.2, 1.42, 1.6, 1.78, 1.9)]
    faces = [(o + a * 8 + b, o + (a + 1) * 8 + b, o + (a + 1) * 8 + b + 1, o + a * 8 + b + 1) for o in (0, 40) for a in range(4) for b in range(7) if not (a in (1, 2) and b in (4, 5))]
    v.mesh(verts, faces, away=(0.0, 1.1, 0.0))
    # Fill between that panel and the body's rolled edge.
    edge = [(max(-0.8, min(0.8, x)), max(0.44, min(1.9, y))) for x, y, _ in full]
    k = len(full)
    vv = [(x, y, -HL - 0.03 * (1 - (x / 0.92) ** 2)) for x, y in edge] + full
    v.mesh(vv, [(i, i + 1, i + k + 1, i + k) for i in range(k - 1)], away=(0.0, 1.1, 0.0))
    for s in (-1, 1):
        a = [(s * x, y, -HL - 0.02) for x, y in (hole[0], hole[1], hole[3], hole[2])]
        v.at.hull(a + [(x, y, z + 0.006) for x, y, z in a], "glass_cab")
        v.tube(a + a[:1], 0.017, "rubber", 5)
        for y in (0.75, 1.25, 1.84):
            v.at.box(*sorted((s * 0.5, s * 0.86)), y - 0.02, y + 0.02, -HL - 0.035, -HL + 0.0, v.look)
        v.lathe((s * 0.84, 0.7, -HL - 0.005), "z", [(-0.055, 0.0), (-0.05, 0.04), (-0.02, 0.05), (0.03, 0.05)], "paint_red", 10)
    v.tube([(0.0, 0.44, -HL - 0.034), (0.0, 1.9, -HL - 0.034)], 0.007, "paint_black", 4)
    v.tube([(0.05, 1.05, -HL - 0.035), (0.05, 1.05, -HL - 0.085), (0.05, 1.2, -HL - 0.085)], 0.013, "chrome", 5)
    _plate(v, -HL - 0.05, 0.62, -1)
    v.tube([(-0.9, 0.42, -HL + 0.1), (-0.8, 0.43, -HL - 0.1), (0.8, 0.43, -HL - 0.1), (0.9, 0.42, -HL + 0.1)], 0.045, "chrome", 8)
    # Floor, bulkhead, chassis.
    v.at.box(-0.93, 0.93, 0.42, 0.48, -HL + 0.05, 1.4, "paint_black")
    v.at.hull([(x, y, z) for z in (0.28, 0.31) for x, y in ((-0.94, 0.48), (0.94, 0.48), (-0.94, 1.5), (0.94, 1.5), (-0.84, 1.98), (0.84, 1.98), (-0.6, 2.1), (0.6, 2.1))], "paint_black")
    v.at.box(-0.45, 0.45, 0.26, 0.42, -HL + 0.2, 2.1, "paint_black")


def _plate(v, z, y, s):
    v.at.box(-0.26, 0.26, y - 0.06, y + 0.06, z - 0.008, z + 0.008, "paint_black")
    text("HB  417", *v.at((0.0, y - 0.04, z + s * 0.022)), v.at.yaw + (0.0 if s > 0 else PI), 0.115, "timber_painted_white", depth=0.0, detail=True)


def _screen(x):
    """The windscreen's base z at x: a shallow vee."""
    return COWL + 0.12 * (1.0 - abs(x) / 0.96)


def _cab(v: _Van):
    # Windscreen: two panes in one rubber, a painted post between; the header over it.
    for s in (-1, 1):
        q = [(s * x, y, _screen(x) - RAKE * (y - BELT)) for x, y in ((0.045, BELT + 0.03), (0.87, BELT + 0.03), (0.82, SCREEN - 0.05), (0.045, SCREEN - 0.05))]
        v.at.hull(q + [(x, y, z - 0.008) for x, y, z in q], "glass_cab")
        v.tube(q + q[:1], 0.018, "rubber", 5)
        # The pillar at the corner, the wiper.
        v.tube([(s * 0.955, BELT - 0.02, COWL - 0.0), (s * 0.925, 1.72, COWL - RAKE * 0.28), (s * 0.895, SCREEN + 0.01, COWL - RAKE * 0.57)], 0.04, v.look, 8)
        a = (s * 0.3, SCREEN - 0.03, _screen(0.3) - RAKE * (SCREEN - BELT) + 0.045)
        b = (s * 0.5, 1.62, _screen(0.5) - RAKE * 0.18 + 0.028)
        v.tube([a, b], 0.006, "paint_black", 4)
        v.tube([(s * 0.44, 1.72, _screen(0.44) - RAKE * 0.28 + 0.028), (s * 0.55, 1.51, _screen(0.55) - RAKE * 0.07 + 0.026)], 0.007, "rubber", 4)
    v.tube([(0.0, BELT, _screen(0) + 0.006), (0.0, SCREEN, _screen(0) - RAKE * (SCREEN - BELT) + 0.006)], 0.032, v.look, 6)
    ring = [p for p in _section(1.07)[8:]]
    m = len(ring)
    hdr = []
    for x, y in ring + [(-x, y) for x, y in reversed(ring[:-1])]:
        zt = COWL - RAKE * (SCREEN + 0.02 - BELT)
        hdr += [(x, max(y, SCREEN + 0.02), zt), (x * 0.99, (SCREEN + 0.02 + y) / 2, _screen(min(0.96, abs(x))) - RAKE * (SCREEN - BELT) + 0.03), (x * 0.985, SCREEN - 0.055, _screen(min(0.96, abs(x))) - RAKE * (SCREEN - 0.05 - BELT) + 0.012)]
    k = 2 * m - 1
    v.mesh(hdr, [(3 * i + j, 3 * i + 3 + j, 3 * i + 4 + j, 3 * i + 1 + j) for i in range(k - 1) for j in (0, 1)], away=(0.0, 1.6, 0.0))
    # Scuttle, below the glass.
    row = [(-0.95, 0), (-0.6, 0), (-0.3, 0), (0.0, 0), (0.3, 0), (0.6, 0), (0.95, 0)]
    sc = [p for x, _ in row for p in ((x, BELT + 0.035, _screen(abs(x)) - 0.02), (x * 1.025, BELT - 0.01, _screen(abs(x)) + 0.05 * (abs(x) < 0.9)), (x * 1.045, BELT - 0.1, _screen(abs(x)) + 0.08 * (abs(x) < 0.9)), (x * 1.04, 0.5, _screen(abs(x)) + 0.03 * (abs(x) < 0.9)))]
    v.mesh(sc, [(4 * i + j, 4 * i + 4 + j, 4 * i + 5 + j, 4 * i + 1 + j) for i in range(6) for j in range(3)], away=(0.0, 1.0, 0.0))
    # Inside: a bench in cracked cloth, wheel and column, dash with two clocks, gear lever.
    v.at.hull([(x, y, z) for x in (-0.86, 0.86) for y, z in ((0.48, 0.34), (0.48, 0.85), (0.86, 0.38), (0.9, 0.9), (0.78, 0.95))], "canvas_tan")
    v.at.hull([(x, y, z) for x in (-0.86, 0.86) for y, z in ((0.86, 0.34), (0.88, 0.52), (1.5, 0.33), (1.48, 0.42))], "canvas_tan")
    v.at.hull([(x, y, z) for x in (-0.93, 0.93) for y, z in ((1.18, 1.42), (1.16, 1.22), (1.4, 1.2), (BELT, 1.42))], "paint_black")
    c, ax = (0.42, 1.3, 1.02), 0.75
    v.tube([(c[0] + 0.21 * math.cos(2 * PI * i / 16), c[1] + 0.21 * math.sin(2 * PI * i / 16) * math.sin(ax), c[2] + 0.21 * math.sin(2 * PI * i / 16) * math.cos(ax) * -1) for i in range(17)], 0.013, "paint_black", 5)
    v.tube([(0.21, 1.3, 1.02), (0.63, 1.3, 1.02)], 0.01, "paint_black", 4)
    v.tube([c, (0.42, 0.75, 1.42)], 0.022, "paint_black", 6)
    v.tube([(0.05, 0.5, 1.1), (0.07, 0.95, 0.98)], 0.01, "steel_galv", 5, True)
    v.at.box(-0.7, -0.35, 1.405, 1.42, 1.22, 1.4, "paint_cream", True)  # delivery notes on the dash


def _nose(v: _Van):
    """Bonnet, grille, its louvres and hinge."""
    st = [(1.44, 0.86, 1.41), (1.58, 0.75, 1.40), (1.78, 0.64, 1.37), (1.98, 0.55, 1.325), (2.13, 0.49, 1.265), (2.22, 0.45, 1.19), (2.27, 0.41, 1.1)]
    half = [(1.0, None), (1.0, 0.80), (0.99, 0.9), (0.93, 0.965), (0.78, 0.99), (0.5, 1.0), (0.22, 1.004), (0.0, 1.006)]
    verts = []
    for z, w, h in st:
        for u, t in half + [(-u, t) for u, t in reversed(half[:-1])]:
            verts.append((u * w, 0.5 if t is None else 0.5 + (h - 0.5) * t, z))
    m = 2 * len(half) - 1
    v.mesh(verts, [(c * m + i, (c + 1) * m + i, (c + 1) * m + i + 1, c * m + i + 1) for c in range(len(st) - 1) for i in range(m - 1)], away=(0.0, 0.75, None))
    v.tube([(0.0, h + 0.008, z) for z, _, h in st], 0.008, "chrome", 5)  # its piano hinge
    for s in (-1, 1):
        v.tube([(s * (w + 0.002), 0.5 + (h - 0.5) * 0.7, z) for z, w, h in st], 0.006, "paint_black", 4)  # where the bonnet shuts
        for i in range(6):  # louvres
            z = 1.62 + i * 0.075
            w = 0.75 + (0.55 - 0.75) * (z - 1.58) / 0.4 - 0.008
            v.at.hull([(s * (w + o), y, z + d) for y in (0.98, 1.09) for o, d in ((0.0, 0.0), (0.026, 0.012), (0.0, 0.045))], v.look)
        v.tube([(s * 0.58, 1.13, 1.94), (s * 0.61, 1.12, 1.94), (s * 0.6, 1.04, 1.95)], 0.009, "chrome", 5, True)
    # The grille: a rounded shell of plated bars over a dark core.
    def shell(k, z):
        arch = [(0.42 * k, 0.5), (0.425 * k, 0.8), (0.4 * k, 0.98), (0.31 * k, 1.07), (0.16 * k, 1.115), (0.0, 1.125)]
        return [(x, 0.5 + (y - 0.5) * (1 if k == 1 else 0.96), z) for x, y in arch] + [(-x, 0.5 + (y - 0.5) * (1 if k == 1 else 0.96), z) for x, y in reversed(arch[:-1])]
    v.at.hull(shell(0.95, 2.2) + shell(0.95, 2.275), "paint_black")
    v.tube(shell(1.0, 2.285), 0.03, "chrome", 8)
    for i in range(15):
        x = -0.35 + 0.05 * i
        hgt = 1.09 - 0.55 * max(0.0, abs(x) - 0.2) ** 1.3 - 0.02
        v.tube([(x, 0.52, 2.292), (x, hgt * 0.7 + 0.15, 2.302), (x, hgt, 2.288)], 0.0085, "chrome", 4)
    v.lathe((0.0, 1.03, 2.31), "z", [(0.012, 0.0), (0.012, 0.045), (0.0, 0.05), (-0.02, 0.05)], "paint_red", 12)
    v.tube([(0.0, 0.62, 2.31), (0.0, 0.52, 2.33)], 0.012, "chrome", 5, True)
    # Bumper, irons, overriders, plate.
    v.tube([(-0.98, 0.45, 2.18), (-0.8, 0.45, 2.37), (0.0, 0.45, 2.43), (0.8, 0.45, 2.37), (0.98, 0.44, 2.18)], 0.05, "chrome", 8)
    for s in (-1, 1):
        v.at.hull([(s * 0.38 + u, y, z) for u in (-0.03, 0.03) for y, z in ((0.33, 2.42), (0.58, 2.43), (0.36, 2.47), (0.55, 2.475))], "steel_galv")
    _plate(v, 2.485, 0.45, 1)


def _wing(v: _Van, zc, x_in, x_out, r, t0, t1, tail=0.0, lip=0.03):
    """A pressed wing over a wheel: swept round it from t0 to t1 (radians from
    the front), rolled over its outer edge, dark and muddy underneath."""
    prof = [(0.0, 0.05), (0.4, 0.06), (0.7, 0.045), (0.88, 0.01), (0.97, -0.045), (1.0, -0.1)]
    n = 16
    for s in (-1, 1):
        verts, under, mixes = [], [], []
        for k in range(n + 1):
            t = t0 + (t1 - t0) * k / n
            back = max(0.0, (t - PI * 0.62) / (PI * 0.4)) * tail
            for u, d in prof:
                rr = r + d
                p = (s * (x_in + (x_out - x_in) * u), 0.36 + rr * math.sin(t) * (1.0 + 0.05 * math.sin(t)), zc + rr * math.cos(t) - back)
                verts.append(p)
                under.append((p[0] - s * 0.012 * (u > 0.9), 0.36 + (rr - 0.02) * math.sin(t) * (1.0 + 0.05 * math.sin(t)), zc + (rr - 0.02) * math.cos(t) - back))
                c = _dirt(p)
                edge = 0.75 * (u > 0.96) * _noise(t * 5, s * 3.0, 7)
                mixes.append((*RUST, edge, 1.5) if edge > c[3] else c)
        m = len(prof)
        faces = [(k * m + i, (k + 1) * m + i, (k + 1) * m + i + 1, k * m + i + 1) for k in range(n) for i in range(m - 1)]
        c = (s * (x_in - 0.2), 0.36, zc)
        v.mesh(verts, faces, mix=mixes, away=c)
        v.mesh(under, faces, "paint_black", [(*MUD, 0.5 * _hash(i, s), 1.5) for i in range(len(under))], away=c, inward=True)
        rim = [verts[k * m + m - 1] for k in range(n + 1)]
        v.tube(rim, 0.012, v.look, 5)


def _wheels(v: _Van, flat):
    tyre = [(-0.09, 0.2), (-0.095, 0.26), (-0.085, 0.325), (-0.055, 0.352), (0.0, 0.36), (0.055, 0.352), (0.085, 0.325), (0.095, 0.26), (0.085, 0.205)]
    for zc in WHEELS:
        for s in (-1, 1):
            soft = (zc > 0, s) in flat
            c = (s * 0.88, R - (0.085 if soft else 0.012), zc)

            def squash(p, c=c, soft=soft):
                x, y, z = p
                if soft and y < 0.12:
                    x = c[0] + (x - c[0]) * (1.0 + 0.55 * (0.12 - max(0.0, y)) / 0.12)
                return x, max(0.003, y), z

            v.lathe(c, "x", tyre, "rubber", 24, lambda q: (*MUD, 0.55 * _noise(q[1] * 9, q[2] * 9, 8), 1.0), squash)
            out = [(0.075, 0.21), (0.085, 0.2), (0.05, 0.185), (0.035, 0.12), (0.05, 0.095), (0.05, 0.0)]
            rim = [(s * a, r) for a, r in out]
            v.lathe(c, "x", rim, "paint_cream", 20, face=(s, 0.0, 0.0), mix=lambda q: (*(MUD if _hash(q[1], q[2]) > 0.4 else RUST), 0.6 * _noise(q[1] * 12, q[2] * 12, 9), 1.2))
            cap = [(s * a, r) for a, r in ((0.04, 0.092), (0.075, 0.085), (0.09, 0.05), (0.095, 0.0))]
            if not (zc < 0 and s > 0):  # one hub cap is gone
                v.lathe(c, "x", cap, "chrome", 14, face=(s, 0.0, 0.0))
            for k in range(5):
                t = 2 * PI * k / 5
                q = (c[0] + s * 0.05, c[1] + 0.145 * math.sin(t), c[2] + 0.145 * math.cos(t))
                v.tube([q, (q[0] + s * 0.012, q[1], q[2])], 0.013, "rust_heavy", 5, True)


def _lamps(v: _Van):
    for s in (-1, 1):
        c = (s * 0.72, 1.0, 2.1)
        v.lathe(c, "z", [(0.07, 0.125), (0.02, 0.122), (-0.08, 0.1), (-0.17, 0.055), (-0.21, 0.0)], v.look, 18, mix=_dirt)  # the bowl
        v.lathe(c, "z", [(0.092, 0.108), (0.1, 0.12), (0.085, 0.132), (0.062, 0.128)], "chrome", 18)
        v.lathe(c, "z", [(-0.03, 0.0), (-0.015, 0.05), (0.03, 0.09), (0.075, 0.112)], "chrome", 16, face=(0.0, 0.0, 1.0))  # reflector
        v.lathe(c, "z", [(0.02, 0.0), (0.02, 0.022), (-0.02, 0.022)], "paint_cream", 8)  # bulb
        v.lathe(c, "z", [(0.112, 0.0), (0.108, 0.05), (0.095, 0.095), (0.088, 0.112)], "glass_clear", 16, face=(0.0, 0.0, 1.0))
        v.tube([(s * 0.72, 0.9, 2.06), (s * 0.7, 0.78, 2.0)], 0.03, v.look, 6)
        v.lathe((s * 0.86, 0.87, 2.02), "z", [(0.05, 0.0), (0.045, 0.03), (0.0, 0.038), (-0.06, 0.02), (-0.075, 0.0)], "chrome", 10)  # sidelight
        # Mirror on an arm from the door's front.
        v.tube([(s * 0.985, 1.4, 1.36), (s * 1.12, 1.5, 1.4), (s * 1.14, 1.56, 1.38)], 0.008, "chrome", 5)
        v.lathe((s * 1.14, 1.62, 1.375), "z", [(-0.014, 0.0), (-0.012, 0.07), (0.0, 0.075), (0.02, 0.05), (0.028, 0.0)], "chrome", 14)


def _boards(v: _Van):
    for s in (-1, 1):  # running boards, ribbed, between the wings
        x0, x1 = sorted((s * 0.88, s * 1.05))
        v.at.box(x0, x1, 0.36, 0.4, -1.03, 1.1, "paint_black")
        for k in range(4):
            x = s * (0.92 + 0.035 * k)
            v.tube([(x, 0.403, -1.0), (x, 0.403, 1.07)], 0.007, "rubber", 4, True)
        v.tube([(s * 1.05, 0.38, -1.03), (s * 1.05, 0.38, 1.1)], 0.014, "chrome", 5)


def pryde_van(x, z, yaw):
    v = _Van(x, z, yaw, "paint_navy")
    _body(v)
    _cab(v)
    _nose(v)
    _wing(v, WHEELS[1], 0.44, 1.05, 0.46, -0.32, PI + 0.02, tail=0.12)
    _wing(v, WHEELS[0], 0.93, 1.07, 0.45, -0.05, PI + 0.05)
    _wheels(v, ((False, -1), (True, -1)))
    _lamps(v)
    _boards(v)
    for s in (-1, 1):  # signwriting
        for body, size, y in (("PRYDE", 0.4, 0.98), ("WET FISH", 0.19, 0.78)):
            text(body, *v.at((s * 1.008, y, -0.42)), v.at.yaw + s * PI / 2, size, "paint_cream", depth=0.0)
    # Two empty boxes and a coil roped on the roof rack.
    for zz in (-1.9, -1.0, -0.1):
        v.tube([(-0.8, 2.13, zz), (-0.76, 2.25, zz), (0.76, 2.25, zz), (0.8, 2.13, zz)], 0.014, "steel_galv", 6)
    for u in (-0.72, 0.72):
        v.tube([(u, 2.265, -2.0), (u, 2.265, 0.0)], 0.014, "steel_galv", 6)
