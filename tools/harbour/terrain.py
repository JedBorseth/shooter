"""The ground: slabs, streets, the sunken dock, and the shell craters.

Collision and mesh come from one height function (`height`), so boots stand on
what is drawn. A crater is a bowl of flat facets (SECTORS round, RINGS out);
the mesh follows the facets and adds a couple of centimetres of rubble noise.
"""

from __future__ import annotations

import math
import random

from . import ground
from .plan import (
    BASIN, BOUNDS, COLLIDERS, CRATERS, DOCK, GROUND, PARTS, PI, RAMPS, SIGHT, STREET, clip, deco, shaded,
)

SECTORS = 8
RINGS = ((0.0, 1.0), (0.32, 1.0), (0.68, 0.42), (1.0, 0.0))  # (share of the radius, share of the depth)
DEEP = -3.0


def _subtract(rects, hole):
    out = []
    for x0, x1, z0, z1 in rects:
        a0, a1, b0, b1 = hole
        if a1 <= x0 or a0 >= x1 or b1 <= z0 or b0 >= z1:
            out.append((x0, x1, z0, z1))
            continue
        if a0 > x0:
            out.append((x0, a0, z0, z1))
        if a1 < x1:
            out.append((a1, x1, z0, z1))
        m0, m1 = max(x0, a0), min(x1, a1)
        if b0 > z0:
            out.append((m0, m1, z0, b0))
        if b1 < z1:
            out.append((m0, m1, b1, z1))
    return out


def crater_square(c):
    x, z, r, _ = c
    return (x - r, x + r, z - r, z + r)


def crater_drop(c, x, z):
    """How far below the street a crater's facets are at (x, z)."""
    cx, cz, r, depth = c
    dx, dz = x - cx, z - cz
    d = math.hypot(dx, dz)
    if d < 1e-9:
        return depth
    step = 2 * PI / SECTORS
    a = math.atan2(dz, dx) % step - step / 2
    s = d * math.cos(a) / math.cos(step / 2) / r
    for (s0, d0), (s1, d1) in zip(RINGS, RINGS[1:]):
        if s <= s1:
            return depth * (d0 + (d1 - d0) * (s - s0) / (s1 - s0))
    return 0.0


def height(x, z):
    """The ground's height at (x, z), without pavements."""
    for rock in ROCKS:
        if rock.inside(x, z):
            return rock.base(x, z)
    x0, x1, z0, z1 = BASIN
    if x0 <= x <= x1 and z0 <= z <= z1:
        return DOCK
    for a0, a1, b0, b1, start in RAMPS:
        if a0 <= x <= a1 and b0 <= z <= b1:
            t = (x - a0) / (a1 - a0)
            return DOCK * (t if start == "W" else 1.0 - t)
    for c in CRATERS:
        if math.hypot(x - c[0], z - c[1]) < c[2]:
            return STREET - crater_drop(c, x, z)
    return STREET


def _hull(points, surface="concrete"):
    COLLIDERS.append(("convex", surface, [tuple(p) for p in points]))


def _crater_collision(c):
    cx, cz, r, depth = c
    pts = [(cx + r * math.cos(2 * PI * k / SECTORS), cz + r * math.sin(2 * PI * k / SECTORS)) for k in range(SECTORS)]

    def at(k, share):
        px, pz = pts[k % SECTORS]
        return cx + (px - cx) * share, cz + (pz - cz) * share

    share = RINGS[1][0]
    _hull([(*(lambda q: (q[0], y, q[1]))(at(k, share)),) for k in range(SECTORS) for y in (STREET - depth, DEEP)],
          "water")  # rain stands in the bottom
    for (s0, d0), (s1, d1) in zip(RINGS[1:], RINGS[2:]):
        for k in range(SECTORS):
            top = [(at(k, s0), d0), (at(k + 1, s0), d0), (at(k + 1, s1), d1), (at(k, s1), d1)]
            _hull([(x, y, z) for (x, z), d in top for y in (STREET - depth * d, DEEP)], "dirt")
    # Out to the square the slabs leave round it: flat pieces, with its corners.
    for k in range(SECTORS):
        a0, a1 = 2 * PI * k / SECTORS, 2 * PI * (k + 1) / SECTORS

        def edge(a):
            q = r / max(abs(math.cos(a)), abs(math.sin(a)))
            return cx + q * math.cos(a), cz + q * math.sin(a)

        flat = [at(k, 1.0), at(k + 1, 1.0), edge(a1), edge(a0)]
        for q in (PI / 4, 3 * PI / 4, 5 * PI / 4, 7 * PI / 4):
            if a0 + 1e-6 < q < a1 - 1e-6:
                flat.append(edge(q))
        _hull([(x, y, z) for x, z in flat for y in (STREET, DEEP)])


def _collision():
    x0, x1, z0, z1 = BOUNDS
    slabs = [(x0, x1, z0, z1)]
    holes = [BASIN] + [r[:4] for r in RAMPS] + [r.rect for r in ROCKS] + [crater_square(c) for c in CRATERS]
    for h in holes:
        slabs = _subtract(slabs, h)
    for a0, a1, b0, b1 in slabs:
        clip(a0, a1, DEEP, STREET, b0, b1)
    for a0, a1, b0, b1 in _open_floor():
        clip(a0, a1, DEEP, DOCK, b0, b1)
    for rock in ROCKS:
        rock.collide()
    for a0, a1, b0, b1, start in RAMPS:
        y0, y1 = (STREET, DOCK) if start == "W" else (DOCK, STREET)
        _hull([(x, y, z) for z in (b0, b1) for x, y in ((a0, y0), (a1, y1), (a1, DEEP), (a0, DEEP))])
    for c in CRATERS:
        _crater_collision(c)


def _noise(x, z, seed=0.0):
    """Smooth value noise, 0 to 1, about one feature a metre."""
    def h(i, k):
        return math.sin(i * 127.1 + k * 311.7 + seed * 74.7) * 43758.5453 % 1.0

    i, k = math.floor(x), math.floor(z)
    u, v = x - i, z - k
    u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
    return ((h(i, k) * (1 - u) + h(i + 1, k) * u) * (1 - v) + (h(i, k + 1) * (1 - u) + h(i + 1, k + 1) * u) * v)


def _dirt(x, z):
    """A vertex's grime: (r, g, b, weight, roughness)."""
    n = 0.6 * _noise(x / 3.1, z / 3.1, 1.0) + 0.4 * _noise(x / 0.9, z / 0.9, 2.0)
    return (0.2, 0.19, 0.17, max(0.0, n - 0.42) * 0.8, 1.0)


def _near(rect):
    """The craters whose lip or scorched surround lies in a rectangle."""
    x0, x1, z0, z1 = rect
    return [c for c in CRATERS
            if math.hypot(max(x0 - c[0], 0, c[0] - x1), max(z0 - c[1], 0, c[1] - z1)) < c[2] * 1.7]


def _thrown(craters, tone):
    """A tone with the soil each crater threw over the paving round it, in rays."""
    def out(x, z):
        own = tone(x, z)
        soil = 0.0
        for cx, cz, radius, _ in craters:
            d = math.hypot(x - cx, z - cz) / radius
            if d < 1.7:
                a = math.atan2(z - cz, x - cx)
                ray = _noise(3.0 * math.cos(a) + cx, 3.0 * math.sin(a) + cz, 9.0)
                soil = max(soil, min(0.62, max(0.0, (1.0 + 1.1 * ray - d)) * 0.8))
        return ground.over(own[:4], (0.2, 0.17, 0.13, soil), rough=own[4]) if soil else own
    return out


def patch(rect, look, step=1.0, y=STREET, tone=_dirt):
    """A flat piece of ground, its vertices dirtied by noise, with the craters
    in it cut out along their round lips."""
    x0, x1, z0, z1 = rect
    craters = _near(rect) if y == STREET else []
    if craters:
        tone = _thrown(craters, tone)
    verts, index, faces = [], {}, []

    def vert(x, z):
        key = (round(x, 4), round(z, 4))
        if key not in index:
            index[key] = len(verts)
            verts.append((x, y, z))
        return index[key]

    def grid(a0, a1, b0, b1, step, cutting=None):
        nx, nz = max(1, math.ceil((a1 - a0) / step - 1e-6)), max(1, math.ceil((b1 - b0) / step - 1e-6))
        for k in range(nz):
            for i in range(nx):
                c0, c1 = a0 + (a1 - a0) * i / nx, a0 + (a1 - a0) * (i + 1) / nx
                d0, d1 = b0 + (b1 - b0) * k / nz, b0 + (b1 - b0) * (k + 1) / nz
                corners = [(c0, d0), (c0, d1), (c1, d1), (c1, d0)]
                if cutting:
                    corners = _outside(corners, cutting)
                    if len(corners) > 2:
                        faces.append([vert(*q) for q in corners])
                    continue
                hit = [c for c in craters if math.hypot(max(c0 - c[0], 0, c[0] - c1), max(d0 - c[1], 0, c[1] - d1)) < c[2] * 1.04]
                if hit:
                    grid(c0, c1, d0, d1, 0.14, hit)
                elif step > 0.4 and any(math.hypot((c0 + c1) / 2 - c[0], (d0 + d1) / 2 - c[1]) < c[2] * 1.7 + step for c in craters):
                    grid(c0, c1, d0, d1, 0.3)
                else:
                    faces.append([vert(*q) for q in corners])

    grid(x0, x1, z0, z1, step)
    if faces:
        shaded(look, verts, faces, [tone(x, z) for x, _, z in verts], (0.0, 1.0, 0.0), False)


def _broken(c):
    """The broken edge of the paving round a crater: slabs snap in straight
    lines, so a polygon of uneven sides, (angle, radius) round its centre."""
    rng = random.Random(round(c[0] * 17 + c[1] * 29))
    n = 9 + round(c[2] * 4)
    return [(2 * PI * (i + rng.uniform(-0.32, 0.32)) / n, c[2] * rng.uniform(0.87, 1.03)) for i in range(n)]


BROKEN = {}


def _reach(c, x, z):
    """How far (x, z) lies outside the broken edge of a crater, in metres."""
    if c not in BROKEN:
        BROKEN[c] = _broken(c)
    edge = BROKEN[c]
    a = math.atan2(z - c[1], x - c[0])
    for i, (a0, r0) in enumerate(edge):
        a1, r1 = edge[(i + 1) % len(edge)]
        if i == len(edge) - 1:
            a1 += 2 * PI
        for turn in (0, 2 * PI, -2 * PI):
            if a0 <= a + turn < a1:
                # Where the ray at this angle meets the straight side.
                k = r0 * r1 * math.sin(a1 - a0)
                return math.hypot(x - c[0], z - c[1]) - k / (r0 * math.sin(a + turn - a0) + r1 * math.sin(a1 - a - turn))
    return math.hypot(x - c[0], z - c[1]) - c[2]


def _outside(corners, craters):
    """What is left of a small polygon outside the craters' broken edges."""
    for c in craters:
        out = []
        for (ax, az), (bx, bz) in zip(corners, corners[1:] + corners[:1]):
            da, db = _reach(c, ax, az), _reach(c, bx, bz)
            if da >= 0:
                out.append((ax, az))
            if (da >= 0) != (db >= 0):
                t = da / (da - db)
                out.append((ax + (bx - ax) * t, az + (bz - az) * t))
        corners = out
        if len(corners) < 3:
            break
    return corners


def bays(rect, look, holes=(), size=3.4, y=STREET):
    """Concrete cast in bays: each its own tone, tarred joints between them,
    here and there a patch cast later. The bays run on under every hole."""
    x0, x1, z0, z1 = rect
    nx, nz = max(1, round((x1 - x0) / size)), max(1, round((z1 - z0) / size))
    for i in range(nx):
        for k in range(nz):
            bay = (x0 + (x1 - x0) * i / nx, x0 + (x1 - x0) * (i + 1) / nx, z0 + (z1 - z0) * k / nz, z0 + (z1 - z0) * (k + 1) / nz)
            rng = random.Random(round(bay[0] * 131 + bay[2] * 37))
            # What it was cast from, and when: pale, buff, dark and old, green with damp, or iron-stained.
            cast, sheen = rng.choice(((None, 0.9), ((1.0, 0.86, 0.66, 0.5), 1.1), ((1.0, 0.9, 0.74, 0.55), 1.2), ((0.56, 0.52, 0.45, 0.45), 1.3),
                                      ((0.78, 0.8, 0.6, 0.34), 1.15), ((0.9, 0.7, 0.52, 0.4), 1.25)))
            edge = [rng.uniform(0.1, 0.35) for _ in range(4)]

            def tone(x, z, bay=bay, cast=cast, sheen=sheen, edge=edge):
                r, g, b, w, _ = _dirt(x, z)
                near = max(e * max(0.0, 1 - d / 0.5) for e, d in zip(edge, (x - bay[0], bay[1] - x, z - bay[2], bay[3] - z)))
                return ground.over(*((cast,) if cast else ()), (r * 1.1, g, b, min(0.8, w + near)), rough=sheen)

            parts = [bay]
            for hole in holes:
                parts = _subtract(parts, hole)
            for part in parts:
                patch(part, look, step=0.55, y=y, tone=tone)
    lines = [(x0 + (x1 - x0) * i / nx - 0.011, x0 + (x1 - x0) * i / nx + 0.011, z0, z1) for i in range(1, nx)]
    lines += [(x0, x1, z0 + (z1 - z0) * k / nz - 0.011, z0 + (z1 - z0) * k / nz + 0.011) for k in range(1, nz)]
    for hole in holes:
        lines = _subtract(lines, hole)
    for cx, cz, r, _ in _near(rect):
        cut = []
        for a0, a1, b0, b1 in lines:
            along = a1 - a0 > b1 - b0
            off = (b0 + b1) / 2 - cz if along else (a0 + a1) / 2 - cx
            half = math.sqrt(max(0.0, r * r - off * off))
            hole = (cx - half, cx + half, b0 - 1, b1 + 1) if along else (a0 - 1, a1 + 1, cz - half, cz + half)
            cut += _subtract([(a0, a1, b0, b1)], hole) if half else [(a0, a1, b0, b1)]
        lines = cut
    for a0, a1, b0, b1 in lines:
        deco(a0, a1, y, y + 0.0025, b0, b1, "roof_felt", faces="top")


def _crater_mesh(c, look):
    """The bowl: soil in the middle and broken paving round the lip, on one
    polar grid with a ragged edge between them (patch() cuts the paving round it)."""
    cx, cz, r, depth = c
    rng = random.Random(round(cx * 31 + cz * 17))
    n = 32
    # Each spoke breaks the paving at its own radius.
    lip = [rng.uniform(0.72, 0.95) for _ in range(n)]
    ragged = [(lip[k - 1] + 2 * lip[k] + lip[(k + 1) % n]) / 4 for k in range(n)]
    shares = [0.0, 0.15, 0.32, 0.5, 0.68, None, 1.0]

    def ring(j, k):
        k %= n
        share = ragged[k] if shares[j] is None else shares[j]
        a = 2 * PI * k / n
        x, z = cx + r * share * math.cos(a), cz + r * share * math.sin(a)
        y = STREET - crater_drop(c, x, z)
        if 0 < j < 6:
            y += (_noise(x * 2.3, z * 2.3, 5.0) - 0.5) * 0.04
        return x, y, z

    def mesh(j0, j1, name, tone):
        verts = [ring(j, k) for j in range(j0, j1 + 1) for k in range(n)]
        faces = [((j - j0) * n + k, (j - j0) * n + (k + 1) % n, (j - j0 + 1) * n + (k + 1) % n, (j - j0 + 1) * n + k)
                 for j in range(j0, j1) for k in range(n)]
        shaded(name, verts, faces, [tone(x, z) for x, _, z in verts], (0.0, 1.0, 0.0), False)

    def scorch(x, z):
        d = math.hypot(x - cx, z - cz) / r
        return (0.07, 0.065, 0.06, 0.55 * (1.0 - d) + 0.25 * _noise(x * 2, z * 2, 7.0), 1.0)

    mesh(0, 5, "crater_soil", scorch)
    mesh(5, 6, "crater_rubble", scorch)
    # Rubble carries on under the paving, and the paving shows its thickness.
    verts = [ring(6, k) for k in range(n)]
    verts += [(cx + (x - cx) * 1.06, STREET - 0.012, cz + (z - cz) * 1.06) for x, _, z in verts]
    faces = [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)]
    shaded("crater_rubble", verts, faces, [scorch(x, z) for x, _, z in verts], (0.0, 1.0, 0.0), False)
    edge = [(cx + q * math.cos(a), cz + q * math.sin(a)) for a, q in _broken(c)]
    for (ax, az), (bx, bz) in zip(edge, edge[1:] + edge[:1]):
        steps = max(1, round(math.hypot(bx - ax, bz - az) / 0.2))
        line = [(ax + (bx - ax) * i / steps, az + (bz - az) * i / steps) for i in range(steps + 1)]
        verts = [(x, STREET, z) for x, z in line]
        verts += [(x, STREET - crater_drop(c, x, z) - 0.06, z) for x, z in line]
        faces = [(i, i + 1, steps + 2 + i, steps + 1 + i) for i in range(steps)]
        inward = (cx - (ax + bx) / 2, 0.0, cz - (az + bz) / 2)
        shaded(SECTION.get(look, look), verts, faces, [scorch(x, z) for x, _, z in verts], inward, False)


# What the paving is made of where it broke through.
SECTION = {"quay_concrete": "concrete_wall", "slipway_concrete": "concrete_wall", "setts": "kerb_stone", "gravel_yard": "crater_soil"}


def _mesh():
    holes = [BASIN] + [r[:4] for r in RAMPS] + [r.rect for r in ROCKS]
    done = []
    for rect, look in GROUND.values():
        if look in ("quay_concrete", "slipway_concrete"):
            bays(rect, look, holes + done)
        else:
            parts = [rect]
            for h in holes + done:
                parts = _subtract(parts, h)
            for part in parts:
                patch(part, look)
        done.append(rect)
    for c in CRATERS:
        _crater_mesh(c, next(look for (x0, x1, z0, z1), look in GROUND.values() if x0 <= c[0] <= x1 and z0 <= c[1] <= z1))
    # The dock: its floor, its ramp, and its granite walls where they still stand.
    x0, x1, z0, z1 = BASIN
    for rect in _open_floor():
        patch(rect, "slipway_concrete", y=DOCK)
    for a0, a1, b0, b1, start in RAMPS:
        ya, yb = (STREET, DOCK) if start == "W" else (DOCK, STREET)
        ground.slope("slipway_concrete", (a0, a1, b0, b1), lambda x, z, a0=a0, a1=a1, ya=ya, yb=yb: ya + (yb - ya) * (x - a0) / (a1 - a0),
                     DOCK, STREET, seed=5.0)
        for z in (b0, b1):
            a, b = (b0 - 0.3, b0) if z == b0 else (b1, b1 + 0.3)
            deco(a0, a1, DOCK - 0.1, STREET + 0.004, a, b, "kerb_stone")
    walls = [(x0, x1, z0 - 0.4, z0), (x0, x1, z1, z1 + 0.4), (x0 - 0.4, x0, z0, z1), (x1, x1 + 0.4, z0, z1)]
    for hole in [r[:4] for r in RAMPS] + [r.rect for r in ROCKS]:
        walls = _subtract(walls, hole)
    for a0, a1, b0, b1 in walls:
        # Courses of granite blocks under a coping that oversails them.
        deco(a0, a1, DOCK - 0.1, STREET - 0.3, b0, b1, "concrete_wall")
        along = a1 - a0 > b1 - b0
        length = a1 - a0 if along else b1 - b0
        n = max(1, round(length / 1.15))
        rng = random.Random(round(a0 * 7 + b0 * 13))
        for i in range(n):
            u0, u1 = length * i / n + 0.005, length * (i + 1) / n - 0.005
            y = STREET + 0.006 + rng.uniform(-0.004, 0.01)
            lip = 0.03 + rng.uniform(0, 0.015)
            box_ = (a0 + u0, a0 + u1, b0 - lip, b1 + lip) if along else (a0 - lip, a1 + lip, b0 + u0, b0 + u1)
            deco(box_[0], box_[1], STREET - 0.31, y, box_[2], box_[3], "kerb_stone", bevel=0.025)
    for rock in ROCKS:
        rock.mesh()
    # The broken end of the west wall, where the slope begins.
    for a0, a1, top, b0, b1 in ((-7.95, -7.12, -0.34, FALL[0] - 0.35, FALL[0]), (-7.92, -7.3, -0.12, FALL[0] - 0.3, FALL[0] - 0.08),
                                (-7.95, -7.12, -0.3, 1.2, 1.5)):
        deco(a0, a1, DOCK - 0.1, top, b0, b1, "concrete_wall", bevel=0.04)


def _open_floor():
    parts = [BASIN]
    for rock in ROCKS:
        parts = _subtract(parts, rock.rect)
    return parts


class Rock:
    """Ground that is not flat: a rectangle whose height is a function,
    walked on as facets (`cell` metres) and drawn finer, with ledges and
    fissures laid over the facets. It is rock where `edge(x, z, height)` is
    above zero, and `kind(x, z, height)` picks the look of the rest."""

    def __init__(self, rect, cell, shape, kind, edge):
        self.rect, self.shape, self.kind, self.edge = rect, shape, kind, edge
        x0, x1, z0, z1 = rect
        self.nx, self.nz = round((x1 - x0) / cell), round((z1 - z0) / cell)
        self.dx, self.dz = (x1 - x0) / self.nx, (z1 - z0) / self.nz
        self.grid = [[shape(x0 + i * self.dx, z0 + k * self.dz) for i in range(self.nx + 1)] for k in range(self.nz + 1)]

    def inside(self, x, z):
        return self.rect[0] <= x <= self.rect[1] and self.rect[2] <= z <= self.rect[3]

    def base(self, x, z):
        """The facets' height: each cell is two triangles, split along its x+z diagonal."""
        u, v = (x - self.rect[0]) / self.dx, (z - self.rect[2]) / self.dz
        i, k = min(self.nx - 1, max(0, int(u))), min(self.nz - 1, max(0, int(v)))
        u, v = u - i, v - k
        a, b, c, d = self.grid[k][i], self.grid[k][i + 1], self.grid[k + 1][i], self.grid[k + 1][i + 1]
        if u + v <= 1:
            return a + (b - a) * u + (c - a) * v
        return d + (c - d) * (1 - u) + (b - d) * (1 - v)

    def collide(self):
        """Facets for the slopes; level cells of a row join into one slab."""
        x0, _, z0, _ = self.rect
        for k in range(self.nz):
            za, zb = z0 + k * self.dz, z0 + (k + 1) * self.dz
            run = None
            for i in range(self.nx + 1):
                p = None
                if i < self.nx:
                    p = [(x0 + (i + a) * self.dx, self.grid[k + b][i + a], z0 + (k + b) * self.dz) for a, b in ((0, 0), (1, 0), (0, 1), (1, 1))]
                    ys = [q[1] for q in p]
                    if max(ys) - min(ys) < 1e-6:
                        if run and run[2] == ys[0]:
                            run[1] = p[1][0]
                            continue
                    else:
                        ys = None
                if run:
                    clip(run[0], run[1], DEEP, run[2], za, zb)
                    run = None
                if p is None:
                    continue
                if ys:
                    run = [p[0][0], p[1][0], ys[0]]
                    continue
                low = min(q[1] for q in p)
                if low > 0.4:
                    SIGHT.append((p[0][0], p[3][0], STREET, low, za, zb))
                surface = "concrete"
                for tri in ((p[0], p[1], p[2]), (p[3], p[2], p[1])):
                    _hull([(x, y, z) for x, h, z in tri for y in (h, DEEP)], surface)

    def mesh(self, step=0.1):
        x0, x1, z0, z1 = self.rect
        nx, nz = round((x1 - x0) / step), round((z1 - z0) / step)
        verts, tones = [], []
        for k in range(nz + 1):
            for i in range(nx + 1):
                x, z = x0 + (x1 - x0) * i / nx, z0 + (z1 - z0) * k / nz
                h = self.base(x, z)
                rim = min(1.0, min(x - x0, x1 - x, z - z0, z1 - z) / 0.5)
                rock = max(0.0, min(1.0, abs(h - STREET) / 0.25)) * rim
                verts.append((x, h + relief(x, z, h) * rock, z))
                damp = max(0.0, min(1.0, (0.1 - h) / 1.2))
                n = _noise(x / 1.3, z / 1.3, 3.0)
                tones.append((0.1, 0.11, 0.08, 0.45 * damp + max(0.0, n - 0.5) * 0.5, 1.0 - 0.35 * damp))
        # The rock breaks out of the ground along the line where `edge` is zero:
        # every triangle it crosses is cut there, so the outline is not the grid's.
        field = [self.edge(x, z, self.base(x, z)) for x, _h, z in verts]
        for v, f in enumerate(field):
            if abs(f) < 0.12:  # dirt lies in the joint
                r, g, b, mix, rough = tones[v]
                tones[v] = (r, g, b, max(mix, 0.55 * (1.0 - abs(f) / 0.12)), rough)
        cuts = {}

        def cut(a, b):
            key = (min(a, b), max(a, b))
            if key not in cuts:
                t = field[a] / (field[a] - field[b])
                verts.append(tuple(p + (q - p) * t for p, q in zip(verts[a], verts[b])))
                tones.append(tuple(p + (q - p) * t for p, q in zip(tones[a], tones[b])))
                cuts[key] = len(verts) - 1
            return cuts[key]

        by_look = {}

        def put(corners, rock):
            n = len(corners)
            if rock:
                look = ROCK
            else:
                x, z = sum(verts[v][0] for v in corners) / n, sum(verts[v][2] for v in corners) / n
                look = self.kind(x, z, self.base(x, z))
            by_look.setdefault(look, []).extend((corners[0], corners[i], corners[i + 1]) for i in range(1, n - 1))

        for k in range(nz):
            for i in range(nx):
                a = k * (nx + 1) + i
                for tri in ((a, a + nx + 1, a + 1), (a + nx + 1, a + nx + 2, a + 1)):
                    sides = [field[v] > 0 for v in tri]
                    if all(sides) or not any(sides):
                        put(tri, sides[0])
                        continue
                    parts = {True: [], False: []}
                    for v, w in zip(tri, tri[1:] + tri[:1]):
                        parts[field[v] > 0].append(v)
                        if (field[v] > 0) != (field[w] > 0):
                            c = cut(v, w)
                            parts[True].append(c)
                            parts[False].append(c)
                    for rock, corners in parts.items():
                        put(corners, rock)
        for look, faces in by_look.items():
            used = sorted({v for f in faces for v in f})
            index = {v: j for j, v in enumerate(used)}
            tris = [tuple(index[v] for v in f) for f in faces]
            shaded(look, [verts[v] for v in used], tris, [tones[v] for v in used], (0.0, 1.0, 0.0), False)
            PARTS[-1]["smooth"] = True


def relief(x, z, h):
    """The rock's skin over the facets: joints that open along two sets, and weathering."""
    warp = _noise(x * 0.8, z * 0.8, 11.0)
    out = (_noise(x * 1.9, z * 1.9, 13.0) - 0.5) * 0.12 + (_noise(x * 5.0, z * 5.0, 14.0) - 0.5) * 0.035
    for u, pitch in ((z * 0.9 - x * 0.44, 1.35), (x * 0.95 + z * 0.3, 1.9)):
        joint = abs((u / pitch + warp * 0.7) % 1.0 - 0.5) * 2.0 * pitch / 2
        out -= 0.13 * max(0.0, 1.0 - joint / 0.13)
    return out


# --- The west side of the dock: a way up to the trawler, and the wall that fell in --------
# A tongue of bedrock the yard filled and rolled for a road up to the trawler's
# deck, between the crane's legs: toe, head, the head's height, the middle line,
# and half the width that is level across.
WAY = (-12.7, -6.5, 2.3, -1.35, 1.5)
FALL = (-9.3, -4.0)  # north of it the dock's wall fell in: a slope to walk down


def _way(x, z):
    """The road's height, its flanks falling away steep; -9 outside it."""
    x0, x1, top, mid, half = WAY
    if x < x0 - 0.3 or x > x1 + 0.35:
        return -9.0
    t = min(1.0, max(0.0, (x - x0) / (x1 - x0 - 0.5)))
    h = top * t
    # Broad at the toe, with banks that steepen towards the crane's legs.
    out = abs(z - mid) - half - 0.85 * (1.0 - t) - 0.4 * (_noise(x * 0.9, z * 0.3 + (5.0 if z > mid else 0.0), 23.0) - 0.5)
    return h if out <= 0 else h - out * (1.6 + 2.2 * t)


def _west(x, z):
    """The way up, and north of it the slope of the collapsed dock wall."""
    in_dock = x > BASIN[0] and z > BASIN[2]
    ground = STREET
    if in_dock:
        ground = DOCK
    z0, z1 = FALL
    if z0 < z < z1:
        t = min(1.0, max(0.0, (x + 8.1) / 3.3))
        ground = min(0.0, DOCK * t + 0.35 * (_noise(x * 0.8, z * 0.8, 23.0) - 0.4) * math.sin(PI * t))
    return max(ground, _way(x, z))


def _west_edge(x, z, h):
    """Above zero is bedrock: the flanks of the way up and here and there its
    middle, and the steep of the slope."""
    x0, x1, _top, mid, half = WAY
    way = _way(x, z)
    up = min(way + 0.02, abs(z - mid) - half - 0.85 * (x1 - x) / (x1 - x0) + 0.35 + 0.9 * (_noise(x * 1.3, z * 1.3, 33.0) - 0.4) + 0.12 * _noise(x * 7.0, z * 7.0, 34.0))
    slope = min(h - DOCK - 0.1, abs(h - STREET) - 0.01, 1.3 * _noise(x, z, 31.0) - 0.75) if z < FALL[1] else -1.0
    return max(up, slope) if h > DOCK + 0.02 else -1.0


def _west_kind(x, z, h):
    return "slipway_concrete" if h <= DOCK + 0.01 or abs(h) < 0.01 else "rock_rubble"


ROCK = "rock_shore"
ROCKS = [Rock((-13.2, -4.2, -9.3, 1.2), 0.5, _west, _west_kind, _west_edge)]


def _edges():
    """What closes the map: the buildings and water round it stop players, and
    let a shot out to sea fly on."""
    x0, x1, z0, z1 = BOUNDS
    for a0, a1, b0, b1 in ((x0 - 1, x0 + 1, z0, z1), (x1 - 1, x1 + 1, z0, z1),
                           (x0, -13.0, z0 - 1, -33.0), (-13.0, 13.0, z0 - 1, -36.0), (13.0, x1, z0 - 1, -31.0),
                           (x0, -13.0, 26.0, z1 + 1), (-13.0, 13.0, 33.0, z1 + 1), (13.0, x1, 25.0, z1 + 1)):
        clip(a0, a1, STREET, 16.0, b0, b1, "body")


def build():
    _collision()
    _mesh()
    ground.build()
    _edges()
