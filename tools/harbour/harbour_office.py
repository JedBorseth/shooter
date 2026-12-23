"""The harbour office: the harbour master's house of the 1890s, between the
pier head and the dock.

Four fronts, as such a house weathers: the pier side is the public one, ochre
render and stone with a clock gable and a pilots' lookout bay; the weather side
over the ice passage is hung with slate and carries the big chimney; the dock
side is limewashed brick with the pipes, the tide board and the hole a shell
made; the kiosk passage has lost its render below the first floor. Downstairs
the counter hall (east) and the pilots' ready room (west, with the stair),
upstairs the chart room and the radio room.
"""

from __future__ import annotations

import math
import random

from . import finish
from .kit import Block, Face, chimney
from .plan import (
    COLLIDERS, OFFICE, PARTS, PI, STREET, T, UPPER, WALK, Wall, blocker, clip, deco, lamp_light, roof, solid,
    stair, tube,
)

EAVE = 7.98
RIDGE = 10.55
CEIL_DOWN, CEIL_UP = 3.6, 7.4
HOLE = (-8.1, -2.4, OFFICE[2] + T, OFFICE[2] + T + 2.0)  # the stair well
STAIR_WAY, WIDE_WAY = (-27.3, -24.7), (-22.9, -19.5)  # upstairs, the two ways between the rooms
WHITE, NAVY, BROWN, GREEN = "timber_painted_white", "timber_painted_blue", "floor_timber", "timber_painted_green"
STONE, IRON, BRASS = "kerb_stone", "steel_painted_dark", "brass"
COAT = "render_ochre"  # the public fronts: ochre limewash behind white stone and navy joinery
CLOTH = "fabric_white"  # plain matt colour: its vertices carry the paint


# --- Shapes the quay uses too ----------------------------------------------------------
def surf(look, verts, faces, out, colors=None, smooth=False, mix=None):
    """An open mesh, each face turned to look along `out(centre)`. `colors`:
    linear (r, g, b, roughness) per vertex; otherwise the look's own colour."""
    turned = []
    for f in faces:
        a, b, c = (verts[i] for i in f[:3])
        u, v = [q - p for p, q in zip(a, b)], [q - p for p, q in zip(a, c)]
        n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
        o = out([sum(verts[i][k] for i in f) / len(f) for k in range(3)])
        turned.append(tuple(f) if sum(p * q for p, q in zip(n, o)) >= 0 else tuple(reversed(f)))
    part = {"look": look, "verts": verts, "faces": turned, "smooth": smooth}
    if colors:
        part.update(kind="painted", colors=colors)
    else:
        part.update(kind="shaded", mix=mix or [(0.0, 0.0, 0.0, 0.0, 1.0)] * len(verts))
    PARTS.append(part)


def lathe(x, z, rings, look, sides=16, turn=0.0, smooth=True, arc=(0.0, 1.0), colors=None, inside=False):
    """A turned shape round the upright at x, z through (radius, y) rings, seen
    from outside whichever end the rings start at (`inside`: a shade's lining).
    A piece facing the wrong way still draws, but bakes black."""
    if (sum((r0 + r1) * (y1 - y0) for (r0, y0), (r1, y1) in zip(rings, rings[1:])) < 0) != inside:
        rings, colors = rings[::-1], colors and colors[::-1]
    whole = arc == (0.0, 1.0)
    n = sides if whole else sides + 1
    verts = [(x + r * math.cos(t), y, z + r * math.sin(t)) for r, y in rings
             for t in (turn + 2 * PI * (arc[0] + (arc[1] - arc[0]) * k / sides) for k in range(n))]
    faces = [(j * n + k, j * n + (k + 1) % n, (j + 1) * n + (k + 1) % n, (j + 1) * n + k)
             for j in range(len(rings) - 1) for k in range(sides)]
    for j in range(len(rings) - 1):
        (r0, y0), (r1, y1) = rings[j], rings[j + 1]
        nr, ny = (y1 - y0), (r0 - r1)
        surf(look, [verts[i] for i in range(j * n, (j + 2) * n)], [tuple(i - j * n for i in f) for f in faces[j * sides:(j + 1) * sides]],
             lambda c, nr=nr, ny=ny: ((c[0] - x) * nr, ny * 0.5 * (r0 + r1), (c[2] - z) * nr), smooth=smooth,
             colors=colors and [colors[j + (i >= n)] for i in range(2 * n)])


def beam(a, b, w, h, look, detail=False):
    """A square bar from a to b, `w` wide (level) and `h` deep."""
    d = [q - p for p, q in zip(a, b)]
    n = math.hypot(*d)
    d = [c / n for c in d]
    side = (d[2], 0.0, -d[0]) if abs(d[1]) < 0.98 else (1.0, 0.0, 0.0)
    m = math.hypot(*side)
    side = [c / m for c in side]
    up = (d[1] * side[2] - d[2] * side[1], d[2] * side[0] - d[0] * side[2], d[0] * side[1] - d[1] * side[0])
    pts = [tuple(e[i] + side[i] * s * w / 2 + up[i] * t * h / 2 for i in range(3)) for e in (a, b) for s in (-1, 1) for t in (-1, 1)]
    PARTS.append({"kind": "hull", "look": look, "points": pts, **({"detail": True} if detail else {})})


def noise1(t, seed=0.0):
    i = math.floor(t)
    u = t - i
    u = u * u * (3 - 2 * u)
    h = lambda k: math.sin(k * 127.1 + seed * 311.7) * 43758.5453 % 1.0  # noqa: E731
    return h(i) * (1 - u) + h(i + 1) * u


def fallen(face, a, y, ra, ry, seed=0, under="brick_warehouse", coat="render_white", lip=0.022, paint=None):
    """Render that has come away: the wall under it, and the broken edge of
    what still holds standing proud round the hole. `paint` is the coat's own
    vertex colour, where it was laid with one (net_loft.patch)."""
    rng = random.Random(seed * 77 + round(a * 13 + y * 7))
    n = 34
    s = rng.uniform(0, 50)
    lobe = lambda i, f: noise1(s + f * math.cos(2 * PI * i / n), 1) + noise1(s + f * math.sin(2 * PI * i / n), 2)  # noqa: E731
    k = [0.18 + 0.5 * lobe(i, 1.6) + 0.24 * (lobe(i, 5.0) - 0.8) + rng.uniform(-0.09, 0.09) for i in range(n)]
    ring = [(math.cos(2 * PI * i / n) * ra * k[i], math.sin(2 * PI * i / n) * ry * k[i]) for i in range(n)]
    if min(ra, ry) > 0.3:
        for _ in range(rng.randint(2, 4)):  # chips round it
            t = rng.uniform(0, 2 * PI)
            q = rng.uniform(1.0, 1.35)
            fallen(face, a + ra * q * math.cos(t), y + ry * q * math.sin(t), rng.uniform(0.08, 0.2), rng.uniform(0.06, 0.16), seed + 5, under, coat, lip, paint)
    out = face.point(0, 0, 1)
    base = face.point(0, 0, 0)
    nrm = tuple(p - q for p, q in zip(out, base))
    verts = [face.point(a, y, 0.003)] + [face.point(a + u, y + v, 0.003) for u, v in ring]
    surf(under, verts, [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)], lambda c: nrm,
         mix=[(0.1, 0.09, 0.08, 0.25 * rng.random(), 1.0) for _ in verts])
    rows = [[(u * 0.985, v * 0.985, 0.002) for u, v in ring], [(u * 1.01, v * 1.01, lip) for u, v in ring],
            [(u + math.copysign(0.09, u) * abs(u) / ra, v + math.copysign(0.09, v) * abs(v) / ry, 0.0015) for u, v in ring]]
    verts = [face.point(a + u, y + v, d) for row in rows for u, v, d in row]
    faces = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in (0, 1) for i in range(n)]
    if paint:
        surf(coat, verts, faces, lambda c: nrm, colors=[(*(c * (0.8 if j < 2 else 0.9) for c in paint), 1.0) for j in range(3) for _ in range(n)])
        return
    surf(coat, verts, faces, lambda c: nrm, mix=[(0.16, 0.15, 0.13, 0.22 if j < 2 else 0.05, 1.0) for j in range(3) for _ in range(n)])


def ragged(face, a0, a1, y0, y1, look, holes=(), d=0.03, wild=0.35, seed=0, step=0.09, top=False):
    """A coat over the upper part of a wall whose lower (or with `top`, upper)
    edge has broken away unevenly, cut round `holes` (a0, a1, y0, y1)."""
    cuts = sorted({a0, a1, *[c for h in holes for c in h[:2] if a0 < c < a1]})
    marks = []
    for p, q in zip(cuts, cuts[1:]):
        n = max(1, round((q - p) / step))
        marks += [p + (q - p) * i / n for i in range(n)]
    marks.append(a1)
    rng = random.Random(seed)
    edge = [((y1 if top else y0) + wild * (2.2 * noise1(a / 1.7, seed) + 0.9 * noise1(a / 0.33, seed + 5) - 1.55) + rng.uniform(-0.07, 0.07)) for a in marks]
    nrm = tuple(p - q for p, q in zip(face.point(0, 0, 1), face.point(0, 0, 0)))
    verts, faces, lips = [], [], []
    for i in range(len(marks) - 1):
        p, q = marks[i], marks[i + 1]
        lo = (y0, y0) if top else (edge[i], edge[i + 1])
        hi = (edge[i], edge[i + 1]) if top else (y1, y1)
        spans = [(lo, hi)]
        for h0, h1, k0, k1 in holes:
            if h0 < (p + q) / 2 < h1:
                spans = [s for l_, u in spans for s in ((l_, (min(u[0], k0), min(u[1], k0))), ((max(l_[0], k1), max(l_[1], k1)), u))
                         if min(s[1]) - max(s[0]) > 0.01]
        for l_, u in spans:
            b = len(verts)
            verts += [face.point(p, l_[0], d), face.point(q, l_[1], d), face.point(q, u[1], d), face.point(p, u[0], d)]
            faces.append((b, b + 1, b + 2, b + 3))
        lips.append((p, q, edge[i], edge[i + 1]))
    surf(look, verts, faces, lambda c: nrm)
    down = (0, 1 if top else -1, 0)
    verts, faces = [], []
    for p, q, e0, e1 in lips:
        b = len(verts)
        verts += [face.point(p, e0, d), face.point(q, e1, d), face.point(q, e1 - 0.02 * down[1], 0.0), face.point(p, e0 - 0.02 * down[1], 0.0)]
        faces.append((b, b + 1, b + 2, b + 3))
    surf(look, verts, faces, lambda c: down, mix=[(0.15, 0.14, 0.12, 0.5, 1.0)] * len(verts))


# --- Joinery and furniture, drawn on a room's wall ---------------------------------------
def spans_of(a0, a1, cuts):
    spans = [(a0, a1)]
    for c0, c1 in cuts:
        spans = [q for s0, s1 in spans for q in ((s0, min(s1, c0)), (max(s0, c1), s1)) if q[1] - q[0] > 0.03]
    return spans


def dado(room, a0, a1, y, look, h=1.05, cuts=(), rail=BROWN, picture=None):
    """Matchboarding with its skirting and rail; `picture` is a picture rail's height."""
    for s0, s1 in spans_of(a0, a1, cuts):
        room.box(s0, s1, y + 0.18, y + h, 0.0, 0.018, look, detail=False)
        room.box(s0, s1, y, y + 0.18, 0.0, 0.032, rail, bevel=0.008, detail=False)
        room.box(s0, s1, y + h, y + h + 0.06, 0.0, 0.045, rail, bevel=0.012, detail=False)
    if picture:
        room.box(a0, a1, picture, picture + 0.05, 0.0, 0.035, rail, bevel=0.01, detail=False)


def coat(room, a0, a1, y0, y1, colour, holes=(), w=0.85):
    """A room's own distemper over the wall: the painted-plaster look, toned."""
    cuts = sorted({a0, a1, *[c for h in holes for c in h[:2] if a0 < c < a1]})
    nrm = tuple(p - q for p, q in zip(room.point(0, 0, 1), room.point(0, 0, 0)))
    verts, faces = [], []
    for p, q in zip(cuts, cuts[1:]):
        spans = [(y0, y1)]
        for h0, h1, k0, k1 in holes:
            if h0 < (p + q) / 2 < h1:
                spans = [t for u, v in spans for t in ((u, min(v, k0)), (max(u, k1), v)) if t[1] - t[0] > 0.01]
        n = max(1, round((q - p) / 0.8))
        for u, v in spans:
            m = max(1, round((v - u) / 0.8))
            o = len(verts)
            verts += [room.point(p + (q - p) * i / n, u + (v - u) * j / m, 0.004) for j in range(m + 1) for i in range(n + 1)]
            faces += [(o + j * (n + 1) + i, o + j * (n + 1) + i + 1, o + (j + 1) * (n + 1) + i + 1, o + (j + 1) * (n + 1) + i) for j in range(m) for i in range(n)]
    dirt = lambda v: 0.75 + 0.35 * noise1(v[0] * 0.7 + v[2] * 0.9, 4) - 0.12 * noise1(v[1] * 1.3 + v[0], 6)  # noqa: E731
    surf("plaster_dado", verts, faces, lambda c: nrm, mix=[(*(min(1.0, c * dirt(v)) for c in colour), w, 1.0) for v in verts])


def inlay(points, y, colour, w=0.7, look="floor_vinyl"):
    """A piece of coloured tile let into the floor."""
    surf(look, [(x, y, z) for x, z in points], [tuple(range(len(points)))], lambda c: (0, 1, 0), mix=[(*colour, w, 1.0)] * len(points))


def carpet(x0, x1, z0, z1, y, field, border, seed=0, step=0.11):
    """A worn woven carpet: a border, a field, and medallions, its colours trodden out."""
    nx, nz = round((x1 - x0) / step), round((z1 - z0) / step)
    verts, cols, faces = [], [], []
    for k in range(nz):
        for i in range(nx):
            u, v = min(i, nx - 1 - i), min(k, nz - 1 - k)
            edge = min(u, v)
            m, q = abs((u % 8) - 4), abs((v % 8) - 4)
            c = (0.25, 0.215, 0.15) if edge in (1, 5) else border if edge < 5 and (i + k) % 3 else field if m + q > 3 or edge < 5 else (0.24, 0.17, 0.085) if m + q > 1 else border
            wear = 0.42 + 0.5 * noise1(i * 0.13 + seed, 1) * noise1(k * 0.17, 2) + 0.3 * noise1(i * 1.7 + k * 0.9, 3)
            tread = min(0.6, max(0.08, 1.15 * noise1(i * 0.21 + seed + k * 0.05, 7) * noise1(k * 0.24, 8)))
            c = tuple(t * (1 - tread) + g * tread for t, g in zip(c, (0.085, 0.05, 0.032)))
            b = len(verts)
            yy = y + 0.006
            verts += [(x0 + i * step, yy, z0 + k * step), (x0 + (i + 1) * step, yy, z0 + k * step), (x0 + (i + 1) * step, yy, z0 + (k + 1) * step), (x0 + i * step, yy, z0 + (k + 1) * step)]
            cols += [(*(t * wear * f for t, f in zip(c, (0.52, 0.40, 0.36))), 1.2)] * 4
            faces.append((b, b + 1, b + 2, b + 3))
    surf(CLOTH, verts, faces, lambda c: (0, 1, 0), colors=cols)


def architrave(room, a0, a1, y0, y1, look, sill=False, w=0.11):
    room.box(a0 - w, a0, y0, y1 + w, 0.0, 0.04, look, bevel=0.01, detail=False)
    room.box(a1, a1 + w, y0, y1 + w, 0.0, 0.04, look, bevel=0.01, detail=False)
    room.box(a0, a1, y1, y1 + w, 0.0, 0.04, look, bevel=0.01, detail=False)
    room.box(a0 - w - 0.04, a1 + w + 0.04, y1 + w, y1 + w + 0.05, 0.0, 0.07, look, bevel=0.012, detail=False)
    if sill:
        room.box(a0 - w - 0.03, a1 + w + 0.03, y0 - 0.05, y0, -0.02, 0.12, look, bevel=0.012, detail=False)


def leaf(room, a0, a1, y0, y1, look, d=0.03, knob=1):
    """A panelled door folded back against the wall."""
    room.box(a0, a1, y0 + 0.01, y1, d, d + 0.04, look, detail=False)
    w = 0.1
    for b in ((a0 + w, a1 - w, y0 + 0.24, y0 + 0.82), (a0 + w, (a0 + a1) / 2 - 0.04, y0 + 1.05, y1 - 0.13),
              ((a0 + a1) / 2 + 0.04, a1 - w, y0 + 1.05, y1 - 0.13)):
        room.box(b[0], b[1], b[2], b[3], d + 0.04, d + 0.052, look, bevel=0.01)
        room.box(b[0] + 0.05, b[1] - 0.05, b[2] + 0.05, b[3] - 0.05, d + 0.052, d + 0.062, look, bevel=0.008)
    k = a1 - 0.07 if knob > 0 else a0 + 0.07
    room.box(k - 0.03, k + 0.03, y0 + 0.86, y0 + 1.06, d + 0.04, d + 0.05, BRASS)
    room.tube([(k, y0 + 0.98, d + 0.05), (k, y0 + 0.98, d + 0.11)], 0.026, BRASS, sides=8)


def shutters(room, a0, a1, y0, y1, look, gap=0.0):
    """A window seen from inside with its panelled shutters closed and barred."""
    architrave(room, a0, a1, y0, y1, look, sill=True)
    n = 4 if a1 - a0 > 1.05 else 2
    for i in range(n):
        p, q = a0 + (a1 - a0) * i / n + 0.004, a0 + (a1 - a0) * (i + 1) / n - 0.004
        room.box(p, q, y0, y1, 0.0, 0.02, look, detail=False)
        for k0, k1 in ((y0 + 0.08, (y0 + y1) / 2 - 0.04), ((y0 + y1) / 2 + 0.04, y1 - 0.08)):
            room.box(p + 0.05, q - 0.05, k0, k1, 0.02, 0.03, look, bevel=0.008)
    room.box(a0 + 0.04, a1 - 0.04, (y0 + y1) / 2 - 0.02, (y0 + y1) / 2 + 0.02, 0.03, 0.045, IRON)


def portrait(room, a0, a1, y0, y1, d, seed):
    """A pierhead painter's portrait of a ship: sea, sky and a different vessel in every frame."""
    nrm = tuple(p - q for p, q in zip(room.point(0, 0, 1), room.point(0, 0, 0)))
    verts, faces, cols = [], [], []
    w, h, flip = a1 - a0, y1 - y0, seed % 2

    def poly(points, c, lift, shade=0.0):
        b = len(verts)
        for u, v in points:
            q = 1 - u if flip else u
            verts.append(room.point(a0 + w * min(0.985, max(0.015, q)), y0 + h * v, d + 0.0006 * lift))
            cols.append((*(t * (1 + shade * (u - 0.5)) for t in c), 0.7))
        faces.extend((b, b + i, b + i + 1) for i in range(1, len(points) - 1))

    n, sea = 9, 0.27 + 0.02 * (seed % 4)
    dusk = (seed % 3) == 2
    rows = [0.0, sea * 0.5, sea, sea + 0.001] + [sea + (1 - sea) * k / 5 for k in range(1, 6)]
    for k, v in enumerate(rows):  # a streaked sea, then sky, warm low down
        for i in range(n + 1):
            t = 0.8 + 0.4 * noise1(i * 0.45 + seed + v * 5, seed) * (1.0 if k > 2 else 0.6)
            c = (0.085 + 0.05 * v, 0.125 + 0.06 * v, 0.13 + 0.05 * v) if k <= 2 else tuple(p * (1 - v) + q * v for p, q in zip((0.42, 0.33, 0.21) if dusk else (0.40, 0.39, 0.33), (0.13, 0.17, 0.21) if dusk else (0.20, 0.27, 0.30)))
            verts.append(room.point(a0 + w * i / n, y0 + h * v, d))
            cols.append((*(p * t for p in c), 0.7))
    faces.extend((k * (n + 1) + i, k * (n + 1) + i + 1, (k + 1) * (n + 1) + i + 1, (k + 1) * (n + 1) + i) for k in range(len(rows) - 1) for i in range(n))
    hull, white, buff = (0.022, 0.024, 0.028), (0.46, 0.43, 0.35), (0.30, 0.17, 0.05)
    b = sea - 0.05
    if seed % 3 == 0:  # a steam drifter
        poly([(0.2, b), (0.8, b), (0.84, b + 0.17), (0.72, b + 0.12), (0.3, b + 0.1), (0.17, b + 0.13)], hull, 1)
        poly([(0.2, b), (0.8, b), (0.802, b + 0.025), (0.198, b + 0.025)], (0.17, 0.03, 0.02), 2)
        poly([(0.36, b + 0.1), (0.5, b + 0.1), (0.5, b + 0.22), (0.36, b + 0.22)], white, 2)
        poly([(0.43, b + 0.22), (0.485, b + 0.22), (0.475, b + 0.42), (0.42, b + 0.42)], buff, 1, 0.8)
        poly([(0.42, b + 0.42), (0.475, b + 0.42), (0.36, b + 0.56), (0.12, b + 0.6), (0.14, b + 0.5)], (0.13, 0.12, 0.11), 1)
        for u, v in ((0.68, 0.56), (0.26, 0.44)):
            poly([(u, b + 0.1), (u + 0.012, b + 0.1), (u + 0.01, b + v), (u + 0.002, b + v)], (0.09, 0.05, 0.025), 1)
        poly([(0.27, b + 0.14), (0.27, b + 0.42), (0.36, b + 0.16)], (0.17, 0.05, 0.03), 2, 0.6)
    elif seed % 3 == 1:  # a pilot cutter, hard pressed
        poly([(0.28, b), (0.66, b), (0.76, b + 0.1), (0.27, b + 0.085)], hull, 1)
        poly([(0.74, b + 0.09), (0.92, b + 0.14), (0.92, b + 0.15), (0.74, b + 0.105)], (0.09, 0.05, 0.025), 1)
        poly([(0.55, b + 0.09), (0.565, b + 0.09), (0.555, b + 0.66), (0.545, b + 0.66)], (0.09, 0.05, 0.025), 1)
        poly([(0.54, b + 0.13), (0.2, b + 0.15), (0.27, b + 0.6), (0.535, b + 0.48)], (0.24, 0.09, 0.045), 2, 0.7)
        poly([(0.57, b + 0.62), (0.91, b + 0.16), (0.63, b + 0.14)], white, 2, -0.7)
        poly([(0.535, b + 0.5), (0.3, b + 0.61), (0.54, b + 0.66)], (0.22, 0.085, 0.04), 1, 0.5)
    else:  # a barque in full sail
        poly([(0.17, b), (0.8, b), (0.87, b + 0.13), (0.5, b + 0.09), (0.15, b + 0.12)], hull, 1)
        poly([(0.17, b + 0.055), (0.815, b + 0.055), (0.83, b + 0.08), (0.165, b + 0.08)], white, 2)
        for u, k in ((0.7, 0.95), (0.49, 1.05)):
            poly([(u, b + 0.1), (u + 0.01, b + 0.1), (u + 0.006, b + 0.66 * k), (u + 0.002, b + 0.66 * k)], (0.09, 0.05, 0.025), 1)
            for i in range(4):
                q0, q1, v = 0.105 - i * 0.016, 0.088 - i * 0.016, b + (0.14 + i * 0.125) * k
                poly([(u - q0, v), (u, v + 0.018), (u + q0, v), (u + q1, v + 0.11 * k), (u - q1, v + 0.11 * k)], white, 2 + i % 2, -2.2)
        poly([(0.3, b + 0.1), (0.31, b + 0.1), (0.306, b + 0.55), (0.303, b + 0.55)], (0.09, 0.05, 0.025), 1)
        poly([(0.3, b + 0.15), (0.13, b + 0.17), (0.2, b + 0.44), (0.3, b + 0.36)], white, 2, 1.0)
        poly([(0.78, b + 0.52), (0.98, b + 0.17), (0.86, b + 0.16)], white, 2, -0.8)
    surf(CLOTH, verts, faces, lambda c: nrm, colors=cols)


def picture(room, a0, a1, y0, y1, kind, seed=0, frame=BROWN, d=0.012):
    """A framed thing on a wall: a sea chart, a plan, a ship's portrait."""
    if kind == "ship":
        portrait(room, a0, a1, y0, y1, d + 0.012, seed)
    else:
        paint_chart(lambda u, v: room.point(a0 + (a1 - a0) * u, y0 + (y1 - y0) * v, d + 0.012),
                    tuple(p - q for p, q in zip(room.point(0, 0, 1), room.point(0, 0, 0))), (a1 - a0) / (y1 - y0), kind, seed)
    room.box(a0, a1, y0, y1, 0.0, d, frame)
    if frame:
        for b in ((a0 - 0.045, a1 + 0.045, y0 - 0.045, y0), (a0 - 0.045, a1 + 0.045, y1, y1 + 0.045), (a0 - 0.045, a0, y0, y1), (a1, a1 + 0.045, y0, y1)):
            room.box(*b, 0.0, d + 0.03, frame, bevel=0.008)


def paint_chart(at, nrm, ratio, kind="chart", seed=0, cells=18):
    ny = cells
    nx = max(4, round(ny * ratio))
    verts, cols = [], []
    for j in range(ny + 1):
        for i in range(nx + 1):
            u, v = i / nx, j / ny
            verts.append(at(u, v))
            x, y = u * ratio * 3.2 + seed * 9.1, v * 3.2 + seed * 3.7
            h = 0.6 * noise1(x + 0.8 * noise1(y, seed), seed + 1) + 0.4 * noise1(y * 1.3 + 0.9 * noise1(x * 1.7, seed + 3), seed + 2)
            edge = min(u * ratio, (1 - u) * ratio, v, 1 - v) < 0.7 / ny
            if kind == "ship":
                c = (0.10, 0.13, 0.14) if v < 0.33 + 0.03 * math.sin(u * 30) else (0.33 - 0.12 * v, 0.33 - 0.09 * v, 0.29)
                hull = 0.18 < u < 0.82 and 0.3 < v < 0.46 + 0.1 * abs(u - 0.5)
                c = (0.03, 0.03, 0.035) if hull else (0.55, 0.52, 0.44) if any(abs(u - m) < 0.09 and 0.48 < v < 0.9 - abs(u - m) * 2 for m in (0.36, 0.6)) else c
            elif h + 0.35 * (v - 0.45) > 0.56:
                c = (0.36, 0.32, 0.21)
            else:
                c = (0.29, 0.37, 0.39) if h + 0.35 * (v - 0.45) > 0.47 else (0.47, 0.48, 0.43)
            if edge and kind != "ship":
                c = (0.44, 0.40, 0.31)
            fox = 0.82 + 0.3 * noise1(x * 2 + y, 9)
            cols.append((*(q * fox for q in c), 0.8))
    surf(CLOTH, verts, [(j * (nx + 1) + i, j * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i) for j in range(ny) for i in range(nx)],
         lambda c: nrm, colors=cols)


def oilskin(room, a, y, colour, length=1.05, w=0.5, seed=0):
    """A coat hung by its collar: shoulders, folds, and a wet hem."""
    rng = random.Random(seed)
    nx, ny = 10, 7
    verts, cols = [], []
    for j in range(ny + 1):
        v = j / ny
        half = w * (0.10 + 0.34 * min(1.0, v / 0.13) ** 0.7 + 0.1 * v)
        for i in range(nx + 1):
            u = i / nx * 2 - 1
            fold = math.sin(u * 8.0 + seed + v * 1.5) * 0.022 * min(1.0, v * 3)
            verts.append(room.point(a + u * half, y - v * length + 0.03 * math.sin(u * 5 + seed) * v,
                                    0.015 + (0.10 + 0.03 * v) * math.sqrt(max(0.0, 1 - u * u)) + fold))
            k = (0.62 + 0.38 * math.sqrt(max(0.0, 1 - u * u)) + 9 * fold) * (1.0 - 0.35 * v * rng.uniform(0.5, 1.0))
            cols.append((*(c * k for c in colour), 0.42))
    base = room.point(a, y - 0.5, -0.3)
    surf(CLOTH, verts, [(j * (nx + 1) + i, j * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i) for j in range(ny) for i in range(nx)],
         lambda c: tuple(p - q for p, q in zip(c, base)), colors=cols, smooth=True)
    for s in (-1, 1):
        room.tube([(a + s * w * 0.38, y - 0.12, 0.08), (a + s * w * 0.54, y - 0.45, 0.07), (a + s * w * 0.5, y - 0.72, 0.1)], 0.05, "fabric_green" if colour[2] > colour[0] * 0.6 else "rope_tan" if colour[0] > 0.6 else BRASS, sides=7)


def pegs(room, a0, a1, y, n, look=BROWN):
    room.box(a0, a1, y - 0.05, y + 0.06, 0.0, 0.022, look, bevel=0.006)
    for i in range(n):
        a = a0 + (a1 - a0) * (i + 0.5) / n
        room.tube([(a, y + 0.03, 0.02), (a, y, 0.08), (a, y + 0.05, 0.12)], 0.008, IRON, sides=6)


def pendant(x, z, ceiling, drop=0.75, energy=1.5, rng=6.5, shade="paint_green"):
    """An enamel shade on a flex: a real fitting for each of the rooms' lights."""
    y = ceiling - drop
    lathe(x, z, [(0.05, ceiling), (0.055, ceiling - 0.03), (0.0, ceiling - 0.04)], WHITE, sides=10)
    tube([(x, ceiling - 0.03, z), (x, y + 0.17, z)], 0.007, "paint_black", sides=5)
    lathe(x, z, [(0.032, y + 0.2), (0.035, y + 0.12), (0.09, y + 0.09), (0.2, y), (0.205, y - 0.012)], shade, sides=18)
    lathe(x, z, [(0.2, y - 0.002), (0.085, y + 0.082), (0.03, y + 0.1)], "paint_white", sides=18, inside=True)
    lathe(x, z, [(0.02, y + 0.09), (0.042, y + 0.04), (0.03, y + 0.005), (0.0, y - 0.004)], "lamp_warm", sides=10)
    lamp_light(x, y - 0.03, z, energy, rng, False)


def bench(room, a0, a1, y, look=BROWN, d=0.46):
    """A waiting-room bench fixed along a wall: slatted seat and back on cast ends."""
    room.solid(a0, a1, y, y + 0.45, 0.02, d, None, "wood")
    for i in range(4):
        room.box(a0, a1, y + 0.41, y + 0.445, 0.06 + i * 0.1, 0.145 + i * 0.1, look, bevel=0.008, detail=False)
    for k0, k1 in ((0.58, 0.68), (0.74, 0.84), (0.9, 0.99)):
        room.box(a0, a1, y + k0, y + k1, 0.05, 0.075, look, bevel=0.008, detail=False)
    n = max(1, round((a1 - a0) / 1.3))
    for i in range(n + 1):
        a = a0 + 0.06 + (a1 - a0 - 0.12) * i / n
        room.tube([(a, y, 0.42), (a, y + 0.3, 0.36), (a, y + 0.4, 0.1), (a, y + 1.02, 0.045)], 0.018, IRON, sides=6)
        room.tube([(a, y, 0.06), (a, y + 0.4, 0.1)], 0.018, IRON, sides=6)
        room.tube([(a, y + 0.4, 0.4), (a, y + 0.64, 0.42), (a, y + 0.68, 0.08)], 0.016, IRON, sides=6)


def radiator(room, a0, a1, y, h=0.72):
    n = max(3, round((a1 - a0) / 0.075))
    for i in range(n):
        a = a0 + (a1 - a0) * (i + 0.5) / n
        room.box(a - 0.028, a + 0.028, y + 0.1, y + h, 0.06, 0.2, "paint_cream", bevel=0.02)
    for yy in (y + 0.16, y + h - 0.06):
        room.tube([(a0, yy, 0.13), (a1, yy, 0.13)], 0.022, "paint_cream", sides=8)
    room.tube([(a1, y + 0.16, 0.13), (a1 + 0.1, y + 0.16, 0.13), (a1 + 0.1, y - 0.02, 0.13)], 0.014, "paint_cream", sides=6)
    room.tube([(a1 + 0.1, y + 0.16, 0.13), (a1 + 0.1, y + 0.24, 0.13)], 0.022, "paint_red", sides=8)


def pigeonholes(room, a0, a1, y0, y1, cols, rows, d=0.3, seed=0, fill="paper", look=BROWN):
    rng = random.Random(seed)
    room.box(a0, a1, y0, y1, 0.0, 0.02, look, detail=False)
    for i in range(cols + 1):
        a = a0 + (a1 - a0) * i / cols
        room.box(a - 0.011, a + 0.011, y0, y1, 0.0, d, look, detail=False)
    for j in range(rows + 1):
        y = y0 + (y1 - y0) * j / rows
        room.box(a0 - 0.02, a1 + 0.02, y - 0.011, y + 0.011, 0.0, d + 0.005, look, detail=False)
    room.box(a0 - 0.06, a1 + 0.06, y1 + 0.011, y1 + 0.08, 0.0, d + 0.06, look, bevel=0.015, detail=False)
    w, h = (a1 - a0) / cols, (y1 - y0) / rows
    flags = ("paint_red", "paint_blue", "paint_yellow", "fabric_white", "paint_navy", "paint_green")
    for i in range(cols):
        for j in range(rows):
            if rng.random() < 0.25:
                continue
            a, y = a0 + w * i + 0.02, y0 + h * j + 0.011
            if fill == "flags":
                for k in range(rng.choice((1, 1, 2))):
                    c = a + w * (0.32 + 0.3 * k)
                    room.tube([(c, y + h * 0.32, 0.03), (c, y + h * 0.32, d - rng.uniform(-0.02, 0.05))], min(w, h) * 0.24, rng.choice(flags), sides=8)
                continue
            top = rng.uniform(0.25, 0.85) * h
            room.box(a, a + (w - 0.04) * rng.uniform(0.6, 1.0), y, y + top, 0.03, d - rng.uniform(0.02, 0.09),
                     rng.choice(("paper_white", "paper_brown", "paper_sheet", "paper_sheet")))


def drawers(face, a0, a1, y0, y1, d, cols, rows, look=BROWN, pull=BRASS):
    """Drawer fronts with cup pulls on a cabinet whose face is `d` off the wall."""
    w, h = (a1 - a0) / cols, (y1 - y0) / rows
    for i in range(cols):
        for j in range(rows):
            p, q = a0 + w * i, y0 + h * j
            face.box(p + 0.012, p + w - 0.012, q + 0.01, q + h - 0.01, d, d + 0.016, look, bevel=0.006)
            for s in ((0.5,) if w < 0.7 else (0.25, 0.75)):
                face.box(p + w * s - 0.045, p + w * s + 0.045, q + h * 0.5 - 0.012, q + h * 0.5 + 0.02, d + 0.016, d + 0.035, pull, bevel=0.008)


# --- The house ------------------------------------------------------------------------------
def outside():
    x0, x1, z0, z1 = OFFICE
    house = Block(x0, x1, z0, z1, 8.0, COAT, inner="plaster_painted_light", inner_top=CEIL_UP,
                  looks={"S": "brick_ochre", "W": "render_grey", "E": "brick_warehouse"})
    for side, a0, a1 in (("N", 1.2, 3.6), ("S", 5.9, 8.3), ("W", -20.6, -18.2), ("E", -18.9, -16.5)):
        house.door(side, a0, a1, h=2.3, frame=NAVY if side != "W" else "timber_weathered")
    house.opening("S", -7.5, -4.5, 0.95, 2.6, trim="kerb_stone")
    for a0, a1 in ((-7.0, -5.0), (-3.0, -1.4), (3.0, 5.0)):
        house.opening("S", a0, a1, 4.75, 6.1, trim="kerb_stone")
    for a0, a1 in ((-7.0, -5.4), (4.0, 6.0)):
        house.opening("N", a0, a1, 4.75, 6.1, glazing=WHITE)
    pier_front(house)
    dock_front(house)
    weather_side(house)
    kiosk_side(house)
    house.emit()
    slates()
    return house


def pier_front(house):
    n = house.face["N"]
    door = (1.2, 3.6)
    n.course(-10, 10, STREET, 0.5, 0.07, "kerb_stone", cuts=[(1.0, 3.8)])
    n.course(-10, 10, 3.66, 0.2, 0.08, cuts=[(1.0, 3.8)])
    n.course(-10, 10, 4.5, 0.08, 0.05, cuts=[(1.0, 3.8), (7.0, 9.4)])
    n.course(-10.12, 10.12, 7.5, 0.12, 0.09)
    n.course(-10.2, 10.2, 7.62, 0.16, 0.17)
    n.course(-10.3, 10.3, 7.78, 0.2, 0.27)
    a = -9.95
    while a < 10:  # dentils under the cornice
        if not 0.8 < a < 3.9:
            n.box(a, a + 0.11, 7.53, 7.62, 0.08, 0.15, STONE)
        a += 0.33
    n.quoins(10, -1, 0.5, 7.5, seed=1)
    # Windows: tall sashes below, one bricked behind its frame, one boarded.
    for a0, a1 in ((-5.7, -4.6), (5.2, 6.3), (7.65, 8.75)):
        house.window("N", a0, a1, 1.1, 2.95, frame=WHITE, panes=(2, 4), pane="window_room" if a0 > 7 else "window_dark")
        n.hull([(a0 + 0.42 - k * 0.05, 2.93 + yy, d) for k, yy in ((0, 0.0), (1, 0.3)) for d in (0.0, 0.055)]
               + [(a1 - 0.42 + k * 0.05, 2.93 + yy, d) for k, yy in ((0, 0.0), (1, 0.3)) for d in (0.0, 0.055)], STONE)
        for w0, w1 in ((a0 - 0.13, a0), (a1, a1 + 0.13)):
            n.box(w0, w1, 1.1, 2.95, -0.01, 0.03, STONE, bevel=0.008, detail=False)
    n.boards(5.2, 6.3, 1.7, 2.7, seed=4, d=0.03)
    house.window("N", -3.5, -2.4, 4.75, 6.4, frame=WHITE, panes=(2, 4))
    n.boards(-3.5, -2.4, 4.8, 5.5, seed=6, d=0.03)
    # The door bay: stone, standing a little forward, up to the clock in its gable.
    m0, m1 = 1.0, 3.8
    for b in ((m0, door[0] - 0.02, 0.0, 2.75), (door[1] + 0.02, m1, 0.0, 2.75), (m0, m1, 2.45, 4.6), (m0, 1.75, 4.6, 6.5), (3.05, m1, 4.6, 6.5), (m0, m1, 6.5, 8.05)):
        n.box(*b, -0.01, 0.13, COAT if b[2] > 2 else "kerb_stone", detail=False)
    for a, side in ((m0, 1), (m1, -1)):
        rng = random.Random(3)
        for k in range(12):
            y = 3.1 + k * 0.4
            w = 0.36 if k % 2 else 0.22
            p, q = sorted((a - side * 0.01, a + side * w))
            n.box(p, q, y + 0.006, y + 0.394, 0.12, 0.152 + rng.uniform(0, 0.008), STONE, bevel=0.01)
    house.window("N", 1.75, 3.05, 4.75, 6.4, frame=WHITE, panes=(3, 4), lintel="", sill=False, pane="window_room")
    n.sill(1.75, 3.05, 4.75, STONE, d=0.22)
    n.lintel(1.75, 3.05, 6.4, STONE, h=0.26, d=0.17)
    # The porch hood on carved brackets, with the office's name in the frieze.
    n.box(m0 - 0.12, m1 + 0.12, 2.56, 2.98, 0.1, 0.24, STONE, bevel=0.012, detail=False)
    n.text("HARBOUR OFFICE", 2.4, 2.68, 0.243, 0.25, "timber_painted_cream", depth=0.01)
    n.box(m0 - 0.3, m1 + 0.3, 2.98, 3.1, 0.0, 0.72, STONE, bevel=0.02, detail=False)
    n.hull([(a, y, d) for d in (0.05, 0.62) for a, y in ((m0 - 0.2, 3.1), (m1 + 0.2, 3.1), (2.4, 3.72))], STONE, detail=False)
    for s in (-1, 1):  # raking cornices and lead over them
        lo, hi = (2.4 + s * 1.76, 3.06), (2.4, 3.8)
        n.hull([(a, y + k, d) for a, y in (lo, hi) for k in (0.0, 0.11) for d in (0.0, 0.74)], STONE, detail=False)
        n.hull([(a, y + k, d) for a, y in (lo, hi) for k in (0.11, 0.125) for d in (0.0, 0.77)], "paint_grey", detail=False)
        c = 2.4 + s * 1.2
        prof = [(2.56, 0.6), (2.98, 0.6), (2.98, 0.12), (2.0, 0.12), (2.05, 0.2), (2.3, 0.28), (2.45, 0.45)]
        for k in range(len(prof) - 3):
            n.hull([(c + u, y, d) for u in (-0.1, 0.1) for y, d in (prof[1], prof[2], prof[3 + k], prof[(4 + k) % 7])], STONE)
    # Its steps: two worn stones a player walks up.
    n.solid(1.0, 3.8, STREET, WALK, 0.0, 0.42, None, "concrete", sight=False)
    n.box(1.0, 3.8, -0.02, WALK, 0.0, 0.42, "kerb_stone", bevel=0.03, detail=False)
    # The gable and its clock, stopped when the shell came.
    n.hull([(a, y, d) for d in (0.13, -3.2) for a, y in ((m0, 8.0), (m1, 8.0), (m1, 8.75), (2.4, 9.75), (m0, 8.75))], COAT, detail=False)
    for s in (-1, 1):
        n.hull([(a, y + k, d) for a, y in ((2.4 + s * 1.62, 8.6), (2.4, 9.75)) for k in (0.0, 0.13) for d in (-3.3, 0.24)], "roof_slate", detail=False)
        n.hull([(a, y + k, d) for a, y in ((2.4 + s * 1.68, 8.6), (2.4, 9.8)) for k in (-0.02, 0.15) for d in (0.1, 0.27)], STONE, detail=False)
    n.box(2.28, 2.52, 9.75, 10.1, 0.02, 0.26, STONE, bevel=0.03)
    ring = [(math.cos(2 * PI * k / 28), math.sin(2 * PI * k / 28)) for k in range(28)]
    for r0, r1, d0, d1, look in ((0.0, 0.52, 0.12, 0.17, "paint_white"), (0.5, 0.62, 0.12, 0.21, STONE)):
        for k in range(28):
            u, v = ring[k], ring[(k + 1) % 28]
            n.hull([(2.4 + c[0] * r, 8.6 + c[1] * r, d) for c in (u, v) for r in (r0, r1) for d in (d0, d1)], look)
    for k in range(12):
        t = 2 * PI * k / 12
        c, s = math.cos(t), math.sin(t)
        n.hull([(2.4 + c * r - s * w, 8.6 + s * r + c * w, d) for r in (0.38, 0.47) for w in (-0.014, 0.014) for d in (0.165, 0.178)], "paint_black")
    for t, r, w in ((PI / 2 - 2 * PI * 4.2 / 12, 0.27, 0.02), (PI / 2 - 2 * PI * 12 / 60, 0.41, 0.013)):
        c, s = math.cos(-t), math.sin(t)
        n.hull([(2.4 + c * q - s * o, 8.6 + s * q + c * o, d) for q in (-0.08, r) for o in (-w, w) for d in (0.18, 0.19)], "paint_black")
    lookout(n)
    # What fell and what ran: patches down to the brick, thickest where the damp gets in.
    for a, y, ra, ry, s in ((-8.0, 6.6, 0.75, 0.6, 1), (-3.9, 3.0, 0.5, 0.9, 2), (-7.1, 1.1, 0.8, 0.5, 3), (-1.0, 6.6, 0.9, 0.55, 4),
                            (4.6, 3.1, 0.42, 0.4, 5), (6.7, 5.0, 0.24, 0.55, 6), (9.0, 0.95, 0.5, 0.4, 7), (0.2, 1.2, 0.5, 0.6, 8), (4.5, 1.0, 0.45, 0.35, 9)):
        fallen(n, a, y, ra, ry, s, coat=COAT)
    n.downpipe(0.55, STREET, 7.5, look="paint_navy")
    n.gutter(-10.4, 10.4, 7.98, look="paint_navy", d=0.2)
    # A lamp on a swan neck by the door.
    n.tube([(4.25, 3.0, 0.0), (4.25, 3.3, 0.18), (4.25, 3.32, 0.42), (4.25, 3.12, 0.5)], 0.02, IRON, sides=8)
    x, y, z = n.point(4.25, 2.9, 0.5)
    lathe(x, z, [(0.04, y + 0.24), (0.06, y + 0.17), (0.2, y + 0.04), (0.21, y)], "paint_green", sides=16)
    lathe(x, z, [(0.06, y + 0.1), (0.07, y + 0.02), (0.0, y - 0.03)], "lamp_warm", sides=10)


def lookout(n):
    """The pilots' bay: three sides of glass on a corbel, under lead."""
    a0, a1, b0, b1, d = 7.0, 9.4, 7.45, 8.95, 0.72
    plan = [(a0, 0.0), (b0, d), (b1, d), (a1, 0.0)]
    big = lambda k: [((a - 8.2) * k + 8.2, e * k) for a, e in plan]  # noqa: E731
    for q0, q1, y0, y1, look in ((0.35, 0.72, 3.42, 3.8, STONE), (0.72, 1.0, 3.8, 4.12, STONE), (1.06, 1.06, 4.12, 4.22, STONE), (1.0, 1.0, 4.22, 4.82, NAVY),
                                 (1.05, 1.05, 4.82, 4.9, NAVY), (1.0, 1.0, 6.35, 6.6, NAVY), (1.1, 1.12, 6.6, 6.72, NAVY)):
        n.hull([(a, y0, e) for a, e in big(q0)] + [(a, y1, e) for a, e in big(q1)], look, detail=False)
    n.hull([(a, 6.72, e) for a, e in big(1.1)] + [(a, 7.25, e) for a, e in ((7.6, 0.0), (7.9, 0.3), (8.5, 0.3), (8.8, 0.0))], "paint_grey", detail=False)
    n.hull([(a, y, e) for y in (4.85, 6.6) for a, e in big(0.86)], "paint_black", detail=False)
    for (p, e0), (q, e1) in zip(plan, plan[1:]):
        length = math.hypot(q - p, e1 - e0)
        at = lambda t, y, o=0.0, p=p, q=q, e0=e0, e1=e1, length=length: (p + (q - p) * t + (e1 - e0) / length * -o, y, e0 + (e1 - e0) * t + (q - p) / length * o)  # noqa: E731
        corners = [n.point(*at(t, y, -0.05)) for t, y in ((0, 4.9), (1, 4.9), (1, 6.35), (0, 6.35))]
        c, o = n.point(*at(0.5, 5, 0)), n.point(*at(0.5, 5, 1))
        PARTS.append({"kind": "pane", "corners": corners, "normal": tuple(v - u for u, v in zip(c, o)), "look": "window_dark"})
        k = 3 if length > 1.2 else 2
        for t0, t1, y0, y1 in [(i / k - 0.03 / length, i / k + 0.03 / length, 4.9, 6.35) for i in range(k + 1)] + [(0, 1, 5.92, 5.97), (0, 1, 4.9, 4.96), (0, 1, 6.29, 6.35)]:
            n.hull([at(t, y, o) for t in (t0, t1) for y in (y0, y1) for o in (-0.05, 0.02)], WHITE)
        for i in range(k):  # panels under the sill
            n.hull([at(t, y, o) for t in ((i + 0.12) / k, (i + 0.88) / k) for y in (4.32, 4.72) for o in (0.0, 0.025)], NAVY)
    COLLIDERS.append(("convex", "wood", [n.point(a, y, e) for a, e in plan for y in (3.8, 7.0)]))


def dock_front(house):
    s = house.face["S"]
    s.course(-10, 10, STREET, 0.42, 0.05, "kerb_stone", cuts=[(5.9, 8.3)])
    s.course(-10, 10, 3.62, 0.15, 0.03, "brick_ochre")
    for k in range(3):  # corbelled brick eaves
        s.course(-10 - k * 0.05, 10 + k * 0.05, 7.6 + k * 0.1, 0.1, 0.05 + 0.05 * k, "brick_ochre", bevel=0.0)
    s.gutter(-10.4, 10.4, 7.98, look=IRON, d=0.2)
    s.downpipe(-9.4, STREET, 7.75)
    # The lavatory's soil pipe and its waste, the way such things are added on.
    s.tube([(2.45, STREET, 0.09), (2.45, 8.9, 0.09)], 0.055, IRON, sides=10, detail=False)
    s.tube([(1.45, 4.5, 0.0), (1.45, 4.42, 0.09), (2.4, 4.0, 0.09)], 0.03, IRON, sides=8)
    for y in (0.7, 2.6, 4.6, 6.6):
        s.box(2.37, 2.53, y - 0.03, y + 0.03, 0.0, 0.15, IRON)
    house.window("S", 0.95, 1.65, 4.95, 5.9, frame=WHITE, panes=(2, 2), lintel="", trim="kerb_stone")
    s.arch(0.95, 1.65, 5.9, look="brick_ochre")
    house.window("S", -2.9, -1.9, 1.3, 2.4, frame=NAVY, panes=(2, 2), lintel="", trim="kerb_stone")
    s.arch(-2.9, -1.9, 2.4, look="brick_ochre")
    for k in range(7):
        a = -2.85 + k * 0.15
        s.tube([(a, 1.28, 0.03), (a, 2.45, 0.03)], 0.011, IRON, sides=5)
    # Where the shell went in, over the door: closed with what was to hand.
    house.breach("S", 7.0, 9.3, 4.2, 6.9, seed=3)
    s.box(6.9, 9.4, 4.1, 7.0, -0.2, -0.17, "timber_tarred", detail=False)
    s.boards(7.25, 9.0, 4.55, 6.5, seed=12, d=-0.05, gap=0.8)
    for a in (7.55, 8.8):
        s.box(a - 0.06, a + 0.06, 4.25, 6.75, 0.02, 0.06, "timber_weathered", detail=False)
    s.course(5.65, 8.55, 2.5, 0.2, 0.05, "kerb_stone")
    # By the door: the tide board, the barometer in its case, the letter box.
    tide_board(s, 3.1, 4.9, 0.95, 2.65)
    s.box(5.08, 5.5, 1.15, 2.35, 0.0, 0.14, BROWN, bevel=0.012, detail=False)
    s.box(5.13, 5.45, 1.2, 2.3, 0.14, 0.15, "paint_cream")
    s.box(5.265, 5.315, 1.3, 2.0, 0.15, 0.165, BRASS)
    s.tube([(5.29, 2.08, 0.15), (5.29, 2.08, 0.18)], 0.1, BRASS, sides=18)
    s.tube([(5.29, 2.08, 0.18), (5.29, 2.08, 0.183)], 0.082, "paint_white", sides=18)
    s.hull([(5.01, 2.35, 0.0), (5.57, 2.35, 0.0), (5.01, 2.35, 0.2), (5.57, 2.35, 0.2), (5.29, 2.52, 0.0), (5.29, 2.52, 0.2)], "paint_grey")
    s.text("PILOTS & DUES", -1.2, 4.0, 0.002, 0.42, "timber_painted_navy", depth=0.003)
    # Conduit from the meter to the lamp and the crane's cable, looped along the wall.
    s.box(0.3, 0.85, 1.2, 1.95, 0.0, 0.16, "paint_grey", bevel=0.02)
    s.box(0.36, 0.79, 1.55, 1.85, 0.16, 0.168, "paint_black")
    for k, (a, y) in enumerate(((0.4, 3.45), (0.5, 3.5), (0.6, 3.4))):
        pts = [(a, 1.95, 0.04 + 0.02 * k), (a, y, 0.04 + 0.02 * k)]
        for j in range(5):
            pts += [(a + 1.1 * (j + 1) - 0.55, y - 0.07 - 0.015 * k, 0.05 + 0.02 * k), (a + 1.1 * (j + 1), y, 0.04 + 0.02 * k)]
        s.tube(pts, 0.014, "rubber", sides=6)
    s.tube([(5.95, 3.3, 0.0), (5.95, 3.42, 0.3), (5.95, 3.3, 0.42)], 0.018, IRON, sides=8)
    x, y, z = s.point(5.95, 3.08, 0.42)
    lathe(x, z, [(0.03, y + 0.24), (0.05, y + 0.18), (0.17, y + 0.1), (0.18, y + 0.07)], "paint_grey", sides=14)
    lathe(x, z, [(0.075, y + 0.12), (0.08, y - 0.03), (0.0, y - 0.08)], "lamp_warm", sides=10)
    # Cement over old damp, brick where the limewash has blown.
    for a, y, ra, ry, k in ((-8.7, 1.0, 0.8, 0.6, 1), (-0.6, 0.9, 0.9, 0.45, 2), (9.0, 1.3, 0.55, 0.8, 3), (6.2, 6.9, 0.8, 0.3, 4), (-4.0, 5.6, 0.45, 0.5, 5)):
        fallen(s, a, y, ra, ry, k + 20, coat="brick_ochre", lip=0.01)


def tide_board(face, a0, a1, y0, y1):
    """High water and low water, chalked up every morning until they stopped."""
    face.box(a0, a1, y0, y1, 0.0, 0.05, "paint_black", detail=False)
    for b in ((a0 - 0.07, a1 + 0.07, y0 - 0.07, y0), (a0 - 0.07, a1 + 0.07, y1, y1 + 0.07), (a0 - 0.07, a0, y0, y1), (a1, a1 + 0.07, y0, y1)):
        face.box(*b, 0.0, 0.09, WHITE, bevel=0.01, detail=False)
    mid = (a0 + a1) / 2
    face.text("TIDES AT THIS BAR", mid, y1 - 0.24, 0.052, 0.18, "paint_white", depth=0.004)
    face.box(a0 + 0.05, a1 - 0.05, y1 - 0.31, y1 - 0.3, 0.05, 0.054, "paint_white")
    face.box(mid + 0.02, mid + 0.028, y0 + 0.32, y1 - 0.36, 0.05, 0.054, "paint_white")
    rows = (("HIGH", "06.12", "4.6"), ("LOW", "12.27", "0.9"), ("HIGH", "18.41", "4.4"), ("LOW", "--.--", "-.-"))
    for i, (w, t, h) in enumerate(rows):
        y = y1 - 0.56 - i * 0.24
        face.text(w, a0 + 0.38, y, 0.052, 0.17, "paint_cream", depth=0.004, detail=True)
        face.text(t, mid + 0.3 - 0.1, y, 0.052, 0.17, "paper_white", depth=0.004, detail=True)
        face.text(h, a1 - 0.25, y, 0.052, 0.17, "paper_white", depth=0.004, detail=True)
    face.text("WIND SW 7  RAIN", mid, y0 + 0.1, 0.052, 0.14, "paper_white", depth=0.004, detail=True)
    face.box(a0 + 0.1, a1 - 0.1, y0 - 0.02, y0 + 0.01, 0.05, 0.12, WHITE)


def weather_side(house):
    w = house.face["W"]
    z0, z1 = OFFICE[2], OFFICE[3]
    w.course(z0, z1, STREET, 0.6, 0.06, "kerb_stone", cuts=[(-20.6, -18.2)])
    # Slate hung over the upper storey, its foot kicked out over the render.
    stack = (-23.5, -21.9)
    pane = (-17.6, -16.6, 5.0, 6.2)
    house.window("W", *pane, frame=WHITE, panes=(2, 4), lintel="", sill=False)
    for p, q in spans_of(z0, z1, [stack]):
        for b0, b1, y0, y1 in ((p, min(q, pane[0]), 3.75, 7.8), (max(p, pane[0]), min(q, pane[1]), 3.75, pane[2]), (max(p, pane[0]), min(q, pane[1]), pane[3], 7.8), (max(p, pane[1]), q, 3.75, 7.8)):
            if b1 - b0 > 0.02:
                w.box(b0, b1, y0, y1, 0.0, 0.07, "roof_slate", detail=False)
        w.hull([(a, y, d) for a in (p, q) for y, d in ((3.55, 0.0), (3.55, 0.16), (3.6, 0.17), (3.95, 0.07), (3.95, 0.0))], "roof_slate", detail=False)
    w.box(pane[0] - 0.08, pane[1] + 0.08, pane[2] - 0.08, pane[2], 0.0, 0.16, WHITE, bevel=0.01)
    for b in ((pane[0] - 0.08, pane[0]), (pane[1], pane[1] + 0.08)):
        w.box(*b, pane[2], pane[3], 0.0, 0.1, WHITE)
    w.box(pane[0] - 0.12, pane[1] + 0.12, pane[3], pane[3] + 0.1, 0.0, 0.14, WHITE, bevel=0.01)
    rng = random.Random(8)
    for _ in range(26):  # slates gone, the battens and felt behind
        a, y = rng.choice((rng.uniform(-27.0, -24.0), rng.uniform(-21.4, -15.6))), rng.uniform(4.2, 7.4)
        if pane[0] - 0.3 < a < pane[1] + 0.3 and pane[2] - 0.3 < y < pane[3] + 0.3:
            continue
        y = 3.96 + round((y - 3.96) / 0.18) * 0.18
        w.box(a, a + 0.24, y, y + 0.18, 0.066, 0.073, "timber_tarred")
    # The big stack, stepping in at the shoulders.
    w.solid(*stack, STREET, 3.2, 0.0, 0.42, "brick_warehouse")
    w.box(stack[0] - 0.05, stack[1] + 0.05, STREET, 0.6, 0.0, 0.48, "kerb_stone", bevel=0.02, detail=False)
    w.hull([(a, 3.2, d) for a in stack for d in (0.0, 0.42)] + [(a, 3.75, d) for a in (stack[0] + 0.25, stack[1] - 0.25) for d in (0.0, 0.34)], "kerb_stone", detail=False)
    w.solid(stack[0] + 0.25, stack[1] - 0.25, 3.7, 8.2, 0.0, 0.34, "brick_warehouse")
    chimney(-9.9, -22.7, 8.1, 11.6, w=0.85, l=1.1, pots=3)
    # A window onto the passage, barred; the pilots' own door under a slate canopy.
    house.window("W", -26.0, -24.9, 1.25, 2.5, frame=NAVY, panes=(2, 2), trim="kerb_stone")
    for k in range(7):
        w.tube([(-25.9 + k * 0.15, 1.22, 0.04), (-25.9 + k * 0.15, 2.52, 0.04)], 0.011, IRON, sides=5)
    w.hull([(a, y, d) for a in (-20.95, -17.85) for y, d in ((3.12, 0.0), (3.2, 0.0), (2.78, 0.72), (2.7, 0.72))], "roof_slate", detail=False)
    for a in (-20.85, -17.95):
        w.tube([(a, 2.2, 0.02), (a, 2.68, 0.62)], 0.025, "timber_weathered", sides=6)
        w.tube([(a, 2.72, 0.0), (a, 2.68, 0.68)], 0.03, "timber_weathered", sides=6)
    w.text("PILOTS", -21.4, 2.2, 0.02, 0.24, "timber_painted_navy", depth=0.01)
    w.box(-21.82, -20.98, 2.12, 2.46, 0.0, 0.02, "timber_painted_white")
    w.downpipe(-15.35, STREET, 7.75, look="paint_navy")
    w.gutter(z0 - 0.4, z1 + 0.4, 7.98, look="paint_navy", d=0.2)
    for a, y, ra, ry, k in ((-16.4, 1.9, 0.7, 0.9, 1), (-24.6, 3.1, 0.6, 0.35, 2), (-21.45, 1.15, 0.38, 0.42, 3)):
        fallen(w, a, y, ra, ry, k + 40, coat="render_grey")


def kiosk_side(house):
    e = house.face["E"]
    z0, z1 = OFFICE[2], OFFICE[3]
    holes = [(-26.2, -25.1, 4.8, 6.4), (-22.6, -21.5, 4.8, 6.4)]
    house.window("E", *holes[0], frame=WHITE, panes=(2, 4))
    # The other one was bricked up long ago, its sill left.
    e.box(-22.6, -21.5, 4.8, 6.4, -0.01, 0.012, "brick_painted", detail=False)
    e.sill(-22.6, -21.5, 4.8)
    ragged(e, z0, z1, 3.75, 7.8, COAT, holes=[(a - 0.02, b + 0.02, c - 0.09, d + 0.22) if a < -25 else (a, b, c - 0.09, d) for a, b, c, d in holes], seed=6, wild=0.5)
    e.quoins(z0, 1, 0.6, 7.6, seed=9)
    e.course(z0, z1, STREET, 0.45, 0.05, "kerb_stone", cuts=[(-18.9, -16.5)])
    e.lintel(-18.9, -16.5, 2.46, "kerb_stone", h=0.26, over=0.2)
    # Render still holding low down by the corner.
    ragged(e, -28.0, -24.2, 0.45, 1.7, COAT, seed=12, wild=0.45, top=True)
    # A doorway filled with blocks, a vent over it; the kiosk's mains coming in.
    e.box(-24.1, -22.9, WALK, 2.4, -0.01, 0.015, "blockwork_painted", detail=False)
    e.lintel(-24.1, -22.9, 2.4, "kerb_stone")
    e.box(-23.75, -23.25, 1.9, 2.15, 0.015, 0.04, IRON)
    for k in range(5):
        e.box(-23.73, -23.27, 1.92 + k * 0.045, 1.94 + k * 0.045, 0.04, 0.055, "paint_grey")
    for k in range(3):
        z = -20.7 + k * 0.12
        e.tube([(z, 3.3, 2.05), (z, 3.05 - 0.03 * k, 1.0), (z, 3.35, 0.05), (z, 2.1, 0.05)], 0.016, "rubber", sides=6)
    e.box(-20.95, -20.2, 1.3, 2.1, 0.0, 0.14, "paint_grey", bevel=0.02)
    e.box(-20.8, -20.35, 3.28, 3.36, 0.0, 0.12, IRON)
    e.downpipe(-27.2, STREET, 7.75, look=IRON)
    e.gutter(z0 - 0.4, z1 + 0.4, 7.98, look=IRON, d=0.2)
    for a, y, ra, ry, k in ((-19.6, 6.7, 0.7, 0.5, 1), (-24.2, 5.4, 0.4, 0.7, 2), (-16.3, 5.6, 0.6, 0.8, 3)):
        # Over the coat, not the wall: the patch sits on its face.
        fallen(Face("z", 10.031, 1), a, y, ra, ry, k + 60, coat=COAT)


def slates():
    """A hipped roof of slate, shallow, with lead on its hips; the signal mast."""
    x0, x1, z0, z1 = -10.45, 10.45, -28.45, -14.55
    zm, r0, r1 = -21.5, -3.7, 3.7
    a, b, c, d = (x0, EAVE, z0), (x1, EAVE, z0), (x1, EAVE, z1), (x0, EAVE, z1)
    e, f = (r0, RIDGE, zm), (r1, RIDGE, zm)
    for look, quad in (("roof_slate", (a, b, f, e)), ("roof_slate", (d, c, f, e)), ("roof_slate_x", (a, d, e)), ("roof_slate_x", (b, c, f))):
        surf(look, list(quad), [tuple(range(len(quad)))], lambda c_: (0, 1, 0))
    deco(x0, x1, EAVE - 0.06, EAVE - 0.005, z0, z1, WHITE)
    COLLIDERS.append(("convex", "concrete", [a, b, c, d, e, f]))
    for p, q in ((a, e), (d, e), (b, f), (c, f), (e, f)):
        beam((p[0], p[1] + 0.03, p[2]), (q[0], q[1] + 0.03, q[2]), 0.3, 0.05, "paint_grey")
        tube([(p[0], p[1] + 0.07, p[2]), (q[0], q[1] + 0.07, q[2])], 0.055, "paint_grey", sides=8, detail=False)
    slope = lambda x, z: EAVE + (RIDGE - EAVE) * min(abs(z - (z0 if z < zm else z1)) / 6.95, (x - x0) / 6.75, (x1 - x) / 6.75)  # noqa: E731
    # A hole on the pier side, over the chart room's leak, and slates slipped round it.
    rng = random.Random(17)
    for _ in range(34):
        x, z = rng.gauss(1.0, 1.6) - 1.2, rng.gauss(-25.9, 0.6)
        z = -28.4 + round((z + 28.4) / 0.19) * 0.19
        if -4.5 < x < 0.7 and -28.2 < z < -23:
            y = slope(x, z)
            k = (RIDGE - EAVE) / 6.95
            PARTS.append({"kind": "hull", "look": "timber_tarred", "detail": True, "points": [
                (x + u, y + v * k + h, z + v) for u in (0, 0.26) for v in (0, 0.19) for h in (0.0, 0.008)]})
    chimney(5.6, -18.2, slope(5.6, -17.6) - 0.3, 11.9, look="brick_ochre", pots=2, axis="x", w=0.6, l=1.0)
    # The mast: yard, stays, halyards, the storm cone still hoisted, a flag in rags.
    mx, mz, top = -4.6, -20.2, 16.4
    foot = slope(mx, mz)
    lathe(mx, mz, [(0.17, foot - 0.1), (0.16, foot + 0.35), (0.09, foot + 0.4)], "paint_grey", sides=12)
    lathe(mx, mz, [(0.085, foot), (0.08, 12.6), (0.05, top), (0.0, top + 0.02)], "paint_white", sides=12)
    lathe(mx, mz, [(0.0, top), (0.09, top + 0.03), (0.09, top + 0.07), (0.0, top + 0.1)], BRASS, sides=12)
    tube([(mx - 1.7, 13.6, mz - 0.5), (mx, 13.6, mz), (mx + 1.7, 13.6, mz + 0.5)], 0.04, "paint_white", sides=8, detail=False)
    for x, z in ((-9.6, -16.0), (-1.0, -15.6), (-3.0, -26.0), (-9.0, -25.5)):
        tube([(mx, 13.4, mz), (x, slope(x, z), z)], 0.008, "steel_galv", sides=4, detail=False)
    for s in (-1, 1):
        x, z = mx + s * 1.55, mz + s * 0.45
        tube([(x, 13.58, z), (mx + s * 0.25, foot + 0.5, mz + 0.1)], 0.006, "rope_tan", sides=4, detail=False)
    lathe(mx + 1.5, mz + 0.44, [(0.0, 12.75), (0.36, 11.95), (0.0, 11.93)], "paint_black", sides=14)
    tube([(mx, 14.2, mz), (mx + 0.75, 15.0, mz - 0.55)], 0.03, "paint_white", sides=8)
    nx, ny, verts, cols = 12, 6, [], []
    rng = random.Random(2)
    for i in range(nx + 1):
        for j in range(ny + 1):
            u, v = i / nx, j / ny
            verts.append((mx + 0.08 + 1.5 * u, 15.9 - 0.95 * v - 0.35 * u * u + 0.05 * math.sin(6 * u + v), mz + 0.17 * math.sin(7.5 * u + 1.2 * v) * (0.3 + u)))
            c = (0.30, 0.02, 0.02) if (0.3 < v < 0.7) or u < 0.32 else (0.42, 0.41, 0.37)
            k = 0.65 + 0.35 * math.cos(7.5 * u + 1.2 * v)
            cols.append((*(q * k for q in c), 0.9))
    faces = [(i * (ny + 1) + j, i * (ny + 1) + j + 1, (i + 1) * (ny + 1) + j + 1, (i + 1) * (ny + 1) + j)
             for i in range(nx) for j in range(ny) if i < nx - 3 or rng.random() < 0.55 - 0.12 * (i - nx + 3)]
    for z in (-1, 1):
        surf(CLOTH, verts, faces, lambda c, z=z: (0, 0, z), colors=cols)


# --- Inside -----------------------------------------------------------------------------------
def rooms(house):
    x0, x1, z0, z1 = OFFICE
    west, east = -0.85, -0.65
    clip(x0 + T, -0.75, STREET, WALK, z0 + T, z1 - T, "wood", sight=False)
    clip(-0.75, x1 - T, STREET, WALK, z0 + T, z1 - T, "concrete", sight=False)
    # Dark varnish in the ready room, worn off from the door to the stair and the hall; ochre tile in the hall, trodden grey.
    finish.laid(x0 + T, -0.75, z0 + T, z1 - T, WALK, "floor_timber", (0.40, 0.20, 0.11), (1.0, 0.90, 0.78), [
        [(x0 + T, -19.4), (-6.2, -20.4), (-0.75, -23.25)], [(-6.2, -20.4), (-8.9, -24.6)]], blots=((-8.9, -22.7, 0.7, (0.05, 0.045, 0.04), 0.7),), wide=0.85, seed=6)
    finish.laid(-0.75, x1 - T, z0 + T, z1 - T, WALK, "floor_vinyl", (0.62, 0.40, 0.20), (0.80, 0.68, 0.50), [
        [(-0.75, -23.25), (2.4, -23.6), (2.4, z0 + T)], [(2.4, -23.6), (7.4, -20.2), (x1 - T, -17.7)], [(7.4, -20.2), (7.1, z1 - T)]], wide=0.9, wear=0.8, gloss=(0.75, 1.15), seed=7)
    finish.threshold(-0.87, -0.63, -24.6, -21.9, look="brass")
    # Upstairs: green lino in the radio room, its edge bound in brass; the chart room's boards kept dark as a ship's saloon.
    well = (HOLE,)
    finish.laid(x0 + T, -0.75, z0 + T, z1 - T, UPPER + 0.004, "floor_timber", (0.38, 0.22, 0.13), (0.9, 0.8, 0.68), [[(-2.2, -26.6), (-0.75, -26.0)], [(-2.2, -26.6), (-2.0, -21.2)]], holes=well, seed=8)
    lino = (-9.0, -1.6, -24.9, -16.1)
    finish.laid(*lino, UPPER + 0.007, "floor_vinyl", (0.045, 0.24, 0.15), (0.34, 0.42, 0.29), [[(-1.6, -21.2), (-5.2, -20.6), (-8.4, -20.0)], [(-5.2, -20.6), (-3.8, -17.4)], [(-1.6, -21.2), (-2.4, -24.9)]],
                wide=0.7, wear=0.7, edge=0.15, gloss=(0.6, 1.1), seed=9)
    for a0, a1, b0, b1 in ((lino[0] - 0.03, lino[1] + 0.03, lino[2] - 0.03, lino[2] + 0.01), (lino[0] - 0.03, lino[1] + 0.03, lino[3] - 0.01, lino[3] + 0.03),
                           (lino[0] - 0.03, lino[0] + 0.01, lino[2], lino[3]), (lino[1] - 0.01, lino[1] + 0.03, lino[2], lino[3])):
        deco(a0, a1, UPPER, UPPER + 0.01, b0, b1, BRASS, faces="top")
    finish.laid(-0.75, x1 - T, z0 + T, z1 - T, UPPER + 0.004, "floor_timber", (0.36, 0.17, 0.09), (1.0, 0.86, 0.70), [
        [(-0.75, -26.0), (2.0, -24.6), (7.0, -23.2)], [(-0.75, -21.2), (1.6, -19.2), (4.2, -17.6)], [(2.0, -24.6), (1.6, -19.2)]], wide=0.8, wear=0.75,
        blots=((0.9, -26.6, 0.8, (0.10, 0.08, 0.06), 0.6), (8.6, -16.4, 0.8, (0.12, 0.10, 0.08), 0.5)), seed=10)
    for cut in (STAIR_WAY, WIDE_WAY):
        finish.threshold(-0.87, -0.63, *cut, y=UPPER + 0.005, look=BROWN)
    for a0, a1, b0, b1 in ((x0 + T, x1 - T, HOLE[3], z1 - T), (x0 + T, HOLE[0], HOLE[2], HOLE[3]), (HOLE[1], x1 - T, HOLE[2], HOLE[3])):
        solid(a0, a1, UPPER - 0.2, UPPER, b0, b1, "floor_timber")
    roof(x0 + T, x1 - T, z0 + T, z1 - T, CEIL_UP, False, look="timber_tarred", ceiling="plaster_painted_light")
    for y0, y1, cuts in ((WALK, CEIL_DOWN, [(-24.6, -21.9)]), (UPPER, CEIL_UP, [STAIR_WAY, WIDE_WAY])):
        wall = Wall("z", z0 + T, z1 - T, y0, y1, west, east, "plaster_painted_light", inner="plaster_painted_light")
        for cut in cuts:
            wall.door(*cut, y0 + 2.2, frame=False)
        wall.emit()
    n, s, w, e = (house.room[k] for k in "NSWE")
    p_hall, p_pilots = Face("z", east, 1), Face("z", west, -1)
    hall(n, s, e, p_hall)
    pilots(n, s, w, p_pilots)
    radio_room(n, s, w, p_pilots)
    chart_room(n, s, e, p_hall)
    the_stair()


def hall(n, s, e, p):
    """The counter hall: dues, passes and complaints."""
    y = WALK
    # A plastered ceiling between two beams, with a cornice.
    finish.laid(-0.65, 9.65, -27.65, -15.35, 3.57, "plaster_painted_light", (0.86, 0.72, 0.47), edge=0.12, step=1.4, gloss=(1.0, 1.0),
                blots=((2.3, -25.8, 0.6, (0.42, 0.33, 0.2), 0.5), (6.6, -25.8, 0.6, (0.42, 0.33, 0.2), 0.5), (1.1, -17.2, 0.6, (0.42, 0.33, 0.2), 0.5), (8.9, -16.2, 1.1, (0.40, 0.30, 0.16), 0.6)), up=-1)
    for z in (-24.0, -19.6):
        deco(-0.65, 9.65, 3.32, 3.58, z - 0.12, z + 0.12, GREEN, bevel=0.02)
        for side in (-1, 1):
            deco(-0.65, 9.65, 3.34, 3.37, z + side * 0.12 - 0.012, z + side * 0.12 + 0.012, BRASS, detail=False)
    for f, a0, a1 in ((n, -0.65, 9.65), (s, -0.65, 9.65), (e, -27.65, -15.35), (p, -27.65, -15.35)):
        f.box(a0, a1, 3.46, 3.57, 0.0, 0.09, "plaster_painted_light", bevel=0.03, detail=False)
    kw = {"h": 1.1, "picture": 3.13}
    # The floor's border and the compass rose the house was proud of.
    oxide, slate = (0.30, 0.11, 0.08), (0.12, 0.13, 0.15)
    for k, (d0, d1, c) in enumerate(((0.61, 0.76, slate), (0.915, 1.22, oxide), (1.3, 1.36, slate))):
        a0, a1, b0, b1 = -0.65, 9.65, -27.65, -15.35
        for q in ([(a0 + d0, b0 + d0), (a1 - d0, b0 + d0), (a1 - d1, b0 + d1), (a0 + d1, b0 + d1)], [(a0 + d0, b1 - d0), (a1 - d0, b1 - d0), (a1 - d1, b1 - d1), (a0 + d1, b1 - d1)],
                  [(a0 + d0, b0 + d0), (a0 + d1, b0 + d1), (a0 + d1, b1 - d1), (a0 + d0, b1 - d0)], [(a1 - d0, b0 + d0), (a1 - d1, b0 + d1), (a1 - d1, b1 - d1), (a1 - d0, b1 - d0)]):
            inlay(q, y + 0.003, c)
    cx, cz = 5.0, -22.0
    for r0, r1, c in ((1.62, 1.75, slate), (1.8, 1.88, oxide)):
        for k in range(32):
            t0, t1 = 2 * PI * k / 32, 2 * PI * (k + 1) / 32
            inlay([(cx + r_ * math.cos(t), cz + r_ * math.sin(t)) for r_, t in ((r0, t0), (r1, t0), (r1, t1), (r0, t1))], y + 0.003, c)
    for k in range(16):
        long = (1.55, 0.62, 1.05, 0.62)[k % 4]
        t, w_ = 2 * PI * k / 16, PI / 8 if k % 4 else PI / 4
        in_ = 0.4 if k % 4 == 0 else 0.42
        for s_, c in ((-1, oxide if k % 4 == 0 else (0.42, 0.33, 0.18)), (1, slate)):
            inlay([(cx, cz), (cx + in_ * math.cos(t + s_ * w_ / 1.6), cz + in_ * math.sin(t + s_ * w_ / 1.6)), (cx + long * math.cos(t), cz + long * math.sin(t))],
                  y + (0.005 if k % 4 == 0 else 0.004 if k % 4 == 2 else 0.0035), c, 0.75)
    dado(n, -0.65, 9.65, y, GREEN, cuts=[(1.09, 3.71)], **kw)
    dado(s, -0.65, 9.65, y, GREEN, cuts=[(5.79, 8.41)], **kw)
    dado(e, -27.65, -15.35, y, GREEN, cuts=[(-19.01, -16.39)], **kw)
    dado(p, -27.65, -15.35, y, GREEN, cuts=[(-24.71, -21.79)], **kw)
    for f, a0, a1, h in ((n, 1.2, 3.6, 2.45), (s, 5.9, 8.3, 2.45), (e, -18.9, -16.5, 2.45), (p, -24.6, -21.9, 2.35)):
        architrave(f, a0, a1, y, h, BROWN)
    leaf(n, -0.12, 1.07, y, 2.42, NAVY, d=0.05)
    leaf(n, 3.73, 4.92, y, 2.42, NAVY, d=0.05, knob=-1)
    leaf(s, 8.43, 9.62, y, 2.42, NAVY, d=0.05, knob=-1)
    leaf(e, -20.2, -19.03, y, 2.42, NAVY, d=0.05)
    shutters(n, 5.2, 6.3, 1.1, 2.95, WHITE)
    shutters(n, 7.65, 8.75, 1.1, 2.95, WHITE)
    # The counter: panelled, its flap up, an iron grille on the cash end.
    c0, c1, z0, z1, top = -0.65, 2.9, -19.2, -18.6, y + 1.1
    clip(c0, c1, y, top, z0, z1, "wood")
    front = Face("x", z0 + 0.06, -1)
    deco(c0, c1 - 0.04, y, top - 0.05, z0 + 0.06, z1 - 0.05, BROWN)
    deco(c0, c1 + 0.05, top - 0.05, top, z0 - 0.06, z1 + 0.03, "timber_tarred", bevel=0.014)
    deco(c0, c1, y, y + 0.14, z0 + 0.03, z0 + 0.07, "timber_tarred", bevel=0.01)
    for i in range(5):
        a0 = c0 + 0.08 + i * 0.695
        front.box(a0, a0 + 0.61, y + 0.22, top - 0.14, 0.0, 0.02, BROWN, bevel=0.008)
        front.box(a0 + 0.08, a0 + 0.53, y + 0.3, top - 0.22, 0.02, 0.038, BROWN, bevel=0.014)
    end = Face("z", c1 - 0.04, 1)
    end.box(z0 + 0.13, z1 - 0.12, y + 0.25, top - 0.16, 0.0, 0.02, BROWN, bevel=0.01)
    for i in range(13):
        x = -0.6 + i * 0.1
        tube([(x, top, -18.9), (x, top + 0.62, -18.9)], 0.007, BRASS, sides=5)
    for yy in (0.02, 0.45, 0.62):
        tube([(c0, top + yy, -18.9), (0.6, top + yy, -18.9)], 0.011, BRASS, sides=6)
    tube([(0.6, top, -18.9), (0.6, top + 0.66, -18.9)], 0.018, BRASS, sides=8)
    # The writing desk callers stood at to fill their forms, sloped both ways.
    x0, x1, b0, b1, dt = 6.0, 6.7, -20.7, -18.5, y + 1.02
    clip(x0, x1, y, dt + 0.06, b0, b1, "wood")
    deco(x0 + 0.05, x1 - 0.05, y + 0.1, dt - 0.02, b0 + 0.05, b1 - 0.05, BROWN)
    deco(x0 + 0.09, x1 - 0.09, y, y + 0.1, b0 + 0.09, b1 - 0.09, "timber_tarred")
    PARTS.append({"kind": "hull", "look": "timber_tarred", "points": [(x, yy, z) for z in (b0, b1) for x, yy in (
        (x0, dt - 0.05), (x1, dt - 0.05), (x0, dt), (x1, dt), (x0 + 0.27, dt + 0.12), (x1 - 0.27, dt + 0.12))]})
    for side in (Face("z", x0 + 0.05, -1), Face("z", x1 - 0.05, 1)):
        for i in range(3):
            a = b0 + 0.12 + i * 0.67
            side.box(a, a + 0.6, y + 0.2, dt - 0.12, 0.0, 0.018, GREEN, bevel=0.008)
    for z in (b0 + 0.45, b1 - 0.4):
        lathe(6.35, z, [(0.045, dt + 0.12), (0.05, dt + 0.15), (0.03, dt + 0.18), (0.0, dt + 0.18)], BRASS, sides=12)
    # Behind it: the pigeonholes over cupboards, a ledger shelf.
    s.solid(-0.6, 3.6, y, y + 0.86, 0.02, 0.5, BROWN, "wood")
    s.box(-0.62, 3.64, y + 0.86, y + 0.9, 0.02, 0.54, "timber_tarred", bevel=0.01, detail=False)
    drawers(s, -0.56, 3.56, y + 0.08, y + 0.84, 0.5, 6, 2)
    pigeonholes(s, -0.5, 2.7, y + 1.08, y + 2.38, 12, 6, seed=5)
    # Waiting: benches along the east wall and by the door, the pipes warm once.
    bench(e, -26.9, -24.0, y)
    bench(e, -23.3, -20.8, y)
    radiator(n, 5.0, 6.5, y)
    radiator(p, -21.3, -20.2, y)
    # Over the ways: where they lead, in the port's own lettering.
    finish.board(p, -23.25, 2.78, "PILOTS", 0.24, NAVY, "sign_white", w=1.6)
    finish.board(s, 1.1, 2.88, "HARBOUR DUES", 0.27, GREEN, "sign_white", w=2.6)
    # What people came to read: the tide tables, the port chart, the notices' board.
    picture(p, -21.45, -19.75, 1.35, 2.6, "chart", seed=3)
    e.box(-24.9, -22.3, 1.55, 2.6, 0.0, 0.03, "fabric_green", detail=False)
    for b in ((-24.96, -22.24, 1.49, 1.55), (-24.96, -22.24, 2.6, 2.66), (-24.96, -24.9, 1.55, 2.6), (-22.3, -22.24, 1.55, 2.6)):
        e.box(*b, 0.0, 0.05, BROWN, bevel=0.008)
    rng = random.Random(21)
    for i in range(11):
        a, yy = -24.75 + (i % 6) * 0.41 + rng.uniform(-0.04, 0.04), 1.66 + (i // 6) * 0.48 + rng.uniform(-0.04, 0.04)
        ww, hh = rng.choice(((0.21, 0.297), (0.297, 0.21), (0.15, 0.21), (0.24, 0.34)))
        t = rng.uniform(-0.03, 0.03)
        e.hull([(a, yy, 0.031), (a + ww, yy + t, 0.031), (a + ww - t, yy + hh + t, 0.031), (a - t, yy + hh, 0.031), (a, yy, 0.034), (a + ww, yy + t, 0.034 + 0.02 * rng.random()),
                (a + ww - t, yy + hh + t, 0.034), (a - t, yy + hh, 0.034)], rng.choice(("paper_white", "paper_sheet", "paper_sheet", "paint_cream")))
    e.text("NOTICES TO MARINERS", -23.6, 2.7, 0.012, 0.13, "paint_navy", depth=0.008, detail=True)
    # The harbour's first steam drifter in a glass case, by the lookout window.
    ship_case(n)
    # The clock that ran the port, and hooks for wet umbrellas.
    p.box(-26.3, -25.7, y, y + 2.2, 0.02, 0.3, BROWN, detail=False)
    p.solid(-26.3, -25.7, y, y + 2.2, 0.02, 0.3, None, "wood", sight=False)
    p.box(-26.38, -25.62, y + 2.2, y + 2.3, 0.02, 0.36, BROWN, bevel=0.03)
    p.box(-26.36, -25.64, y, y + 0.2, 0.02, 0.35, BROWN, bevel=0.02)
    p.box(-26.18, -25.82, y + 0.5, y + 1.45, 0.3, 0.312, "paint_black")
    p.tube([(-26.0, y + 1.4, 0.32), (-26.02, y + 0.75, 0.32)], 0.008, BRASS, sides=5)
    p.tube([(-26.02, y + 0.72, 0.314), (-26.02, y + 0.72, 0.33)], 0.075, BRASS, sides=14)
    p.tube([(-26.0, y + 1.84, 0.3), (-26.0, y + 1.84, 0.325)], 0.23, BRASS, sides=24)
    p.tube([(-26.0, y + 1.84, 0.325), (-26.0, y + 1.84, 0.33)], 0.2, "paint_cream", sides=24)
    for t, r in ((2.2, 0.1), (0.6, 0.16)):
        p.tube([(-26.0, y + 1.84, 0.335), (-26.0 + math.cos(t) * r, y + 1.84 + math.sin(t) * r, 0.335)], 0.006, "paint_black", sides=4)
    for x, z in ((2.3, -25.8), (6.6, -25.8), (1.1, -17.2), (6.6, -21.6)):
        pendant(x, z, 3.57, drop=0.7 if z < -20 else 0.95, energy=1.35)


def ship_case(n):
    """A glazed case on a table in the corner, a model drifter in it."""
    import harbour_boats as boats

    y, a0, a1 = WALK, 8.15, 9.6
    n.solid(a0, a1, y, y + 0.8, 0.02, 0.56, None, "wood")
    n.box(a0, a1, y + 0.7, y + 0.8, 0.02, 0.56, BROWN, bevel=0.01, detail=False)
    for a in (a0 + 0.04, a1 - 0.04):
        for d in (0.07, 0.5):
            n.box(a - 0.035, a + 0.035, y, y + 0.7, d - 0.035, d + 0.035, BROWN, bevel=0.01)
    for a in (a0 + 0.02, a1 - 0.02):
        for d in (0.05, 0.53):
            n.box(a - 0.012, a + 0.012, y + 0.8, y + 1.5, d - 0.012, d + 0.012, BROWN)
    for d in (0.05, 0.53):
        n.box(a0, a1, y + 1.48, y + 1.51, d - 0.015, d + 0.015, BROWN)
    n.box(a0, a1, y + 0.82, y + 1.49, 0.54, 0.544, "glass_clear", detail=False)
    lines = boats.Lines(1.15, 0.13, 0.17, keel=0.0)
    x, yy, z = n.point((a0 + a1) / 2, y + 0.9, 0.3)
    verts, cols = [], []
    for side in (-1, 1):
        base = len(verts)
        for i in range(17):
            for j in range(7):
                px, py, pz = lines.at(i / 16, j / 6, side)
                verts.append((x + px, yy + py, z + pz))
                cols.append((*((0.13, 0.02, 0.015) if j < 3 else (0.02, 0.02, 0.025) if j < 6 else (0.5, 0.45, 0.3)), 0.4))
        surf(CLOTH, verts[base:], [(i * 7 + j, i * 7 + j + 1, (i + 1) * 7 + j + 1, (i + 1) * 7 + j) for i in range(16) for j in range(6)],
             lambda c, side=side: (0, 0, side), colors=cols[base:], smooth=True)
    deco(x - 0.5, x + 0.46, yy + 0.13, yy + 0.145, z - 0.07, z + 0.07, "paint_cream", detail=True)
    deco(x - 0.35, x - 0.12, yy + 0.145, yy + 0.24, z - 0.045, z + 0.045, "paint_white", detail=True)
    tube([(x - 0.05, yy + 0.14, z), (x - 0.05, yy + 0.33, z)], 0.028, "paint_red", sides=10)
    for m, h in ((0.3, 0.5), (-0.42, 0.42)):
        tube([(x + m, yy + 0.13, z), (x + m, yy + h, z)], 0.006, BROWN, sides=5)


def pilots(n, s, w, p):
    """The ready room: pegs, lockers, the stove, the window onto the dock."""
    y = WALK
    # The floor above is the ceiling here: joists, blackened over the stove.
    for i in range(9):
        z = -25.4 + i * 1.19
        deco(-9.65, -0.85, 3.4, 3.6, z - 0.045, z + 0.045, "timber_tarred", bevel=0.008)
    kw = {"h": 1.2, "rail": BROWN}
    smoke = (0.92, 0.78, 0.5)
    coat(s, -9.65, -0.85, y + 1.2, 3.6, smoke, [(-7.5, -4.5, 0.95, 2.6)])
    coat(w, -27.65, -15.35, y + 1.2, 3.6, smoke, [(-20.6, -18.2, 0.1, 2.45), (-23.55, -21.85, 0.1, 3.6)])
    coat(p, -27.65, -15.35, y + 1.2, 3.6, smoke, [(-24.6, -21.9, 0.1, 2.35)])
    coat(n, -9.65, -0.85, y, 7.4, smoke, [(-7.0, -5.4, 4.75, 6.1)])
    carpet(-8.4, -6.3, -23.6, -21.9, y, (0.12, 0.05, 0.04), (0.05, 0.06, 0.08), seed=3)
    dado(s, -9.65, -0.85, y, NAVY, cuts=[(-7.62, -4.38)], **kw)
    s.box(-7.62, -4.38, y + 0.18, 0.88, 0.0, 0.018, NAVY, detail=False)
    dado(w, -27.65, -15.35, y, NAVY, cuts=[(-20.71, -18.09), (-23.6, -21.8)], **kw)
    dado(p, -25.6, -15.35, y, NAVY, cuts=[(-24.71, -21.79)], **kw)
    architrave(s, -7.5, -4.5, 0.95, 2.6, NAVY, sill=True)
    architrave(w, -20.6, -18.2, y, 2.45, NAVY)
    architrave(p, -24.6, -21.9, y, 2.35, NAVY)
    shutters(s, -2.9, -1.9, 1.3, 2.4, NAVY)
    shutters(w, -26.0, -24.9, 1.25, 2.5, NAVY)
    leaf(w, -18.07, -16.9, y, 2.42, "timber_weathered", d=0.05, knob=-1)
    # The chimney breast and the stove on its hearth.
    w.solid(-23.55, -21.85, y, 3.6, 0.0, 0.3, "brick_painted")
    w.box(-23.62, -21.78, 1.72, 1.82, 0.0, 0.5, "timber_tarred", bevel=0.012, detail=False)
    w.box(-23.6, -21.8, y, y + 0.05, 0.3, 1.05, "kerb_stone", bevel=0.01, detail=False)
    w.solid(-23.05, -22.35, y, y + 0.86, 0.36, 0.86, None, "metal")
    w.box(-23.0, -22.4, y + 0.2, y + 0.8, 0.4, 0.82, "paint_black", bevel=0.03, detail=False)
    w.box(-23.06, -22.34, y + 0.8, y + 0.86, 0.36, 0.87, "paint_black", bevel=0.015, detail=False)
    w.box(-22.88, -22.52, y + 0.36, y + 0.66, 0.82, 0.84, IRON, bevel=0.01)
    for k in range(5):
        w.box(-22.83 + k * 0.055, -22.79 + k * 0.055, y + 0.42, y + 0.48, 0.838, 0.843, "led_amber")
    for a in (-22.97, -22.43):
        for d in (0.43, 0.79):
            w.tube([(a, y + 0.2, d), (a - 0.02, y + 0.05, d + 0.02)], 0.022, "paint_black", sides=6)
    w.tube([(-22.7, y + 0.84, 0.6), (-22.7, 2.5, 0.6), (-22.7, 2.72, 0.5), (-22.7, 2.8, 0.25)], 0.065, "paint_black", sides=12)
    # Pegs with the pilots' oilskins, a shelf for their caps, their boots under it.
    pegs(w, -26.0, -23.85, 1.92, 6)
    w.box(-26.05, -23.8, 2.12, 2.15, 0.0, 0.26, "timber_tarred", detail=False)
    for i, (c, ln) in enumerate((((0.42, 0.25, 0.02), 1.1), ((0.36, 0.20, 0.02), 1.0), ((0.035, 0.045, 0.06), 0.95), ((0.45, 0.27, 0.03), 1.08))):
        oilskin(w, -25.82 + (i + (i > 1)) * 0.358, 1.9, c, ln, seed=i * 3 + 1)
    # Lockers along the partition, one door gone.
    q0, q1 = -21.4, -18.7
    p.solid(q0, q1, y, y + 1.95, 0.02, 0.48, None, "metal")
    p.box(q0, q1, y + 0.08, y + 1.95, 0.02, 0.46, "paint_grey", detail=False)
    p.box(q0 + 0.03, q1 - 0.03, y, y + 0.08, 0.04, 0.42, "paint_black", detail=False)
    names = ("ROSS", "HALE", "MORAY", "", "FINN", "ABEL")
    for i in range(6):
        a0, a1 = q0 + 0.45 * i + 0.012, q0 + 0.45 * (i + 1) - 0.012
        if i == 3:
            p.box(a0 + 0.01, a1 - 0.01, y + 0.12, y + 1.9, 0.44, 0.463, "paint_black", detail=False)
            continue
        p.box(a0, a1, y + 0.1, y + 1.92, 0.46, 0.48, "paint_green" if i != 4 else "paint_grey", bevel=0.004)
        for k in range(4):
            p.box(a0 + 0.1, a1 - 0.1, y + 1.62 + k * 0.05, y + 1.64 + k * 0.05, 0.48, 0.488, "paint_black")
        p.box(a1 - 0.07, a1 - 0.045, y + 1.0, y + 1.14, 0.48, 0.505, "steel_galv")
        p.box(a0 + 0.1, a1 - 0.1, y + 1.4, y + 1.47, 0.48, 0.484, "paint_white")
        p.text(names[i], (a0 + a1) / 2, y + 1.41, 0.485, 0.06, "paint_black", depth=0.002, detail=True)
    finish.conduit(p, [(-15.8, 3.5), (-15.8, 1.55)], look=BRASS)
    # Yellow oars crossed over the way to the hall, won at some regatta.
    for q0, q1 in (((-25.2, 2.62), (-21.4, 3.3)), ((-21.3, 2.62), (-25.1, 3.3))):
        p.tube([(q0[0], q0[1], 0.05), (q1[0], q1[1], 0.05)], 0.022, "timber_painted_red", sides=7)
        t = 0.2
        e0, e1 = (q1[0] + (q0[0] - q1[0]) * t, q1[1] + (q0[1] - q1[1]) * t), q1
        p.hull([(a, yy + o, d) for a, yy in (e0, e1) for o in (-0.075, 0.075) for d in (0.03, 0.055)], "paint_yellow")
    # The duty board.
    p.box(-18.3, -16.2, 1.45, 2.65, 0.0, 0.03, "paint_black", detail=False)
    for b in ((-18.36, -16.14, 1.39, 1.45), (-18.36, -16.14, 2.65, 2.71), (-18.36, -18.3, 1.45, 2.65), (-16.2, -16.14, 1.45, 2.65)):
        p.box(*b, 0.0, 0.055, BROWN, bevel=0.008)
    p.text("PILOTS ON CALL", -17.25, 2.42, 0.032, 0.17, "paper_white", depth=0.003)
    for i, (who, what) in enumerate((("ROSS", "MAREN SKYE"), ("HALE", "OUTER BAR"), ("MORAY", "SICK"), ("FINN", "?"))):
        p.text(who, -16.75, 2.14 - i * 0.18, 0.032, 0.12, "paper_white", depth=0.003, detail=True)
        p.text(what, -17.65, 2.14 - i * 0.18, 0.032, 0.12, "paint_cream", depth=0.003, detail=True)
    # The table in the window, a bench to it, a settle by the door.
    s.solid(-7.4, -4.7, y, y + 0.76, 0.05, 0.85, None, "wood")
    s.box(-7.4, -4.7, y + 0.71, y + 0.76, 0.04, 0.87, BROWN, bevel=0.01, detail=False)
    s.box(-7.3, -4.8, y + 0.6, y + 0.71, 0.1, 0.8, BROWN, detail=False)
    for a in (-7.28, -4.82):
        for d in (0.12, 0.78):
            s.box(a - 0.04, a + 0.04, y, y + 0.62, d - 0.04, d + 0.04, BROWN, bevel=0.01)
    s.solid(-3.9, -1.3, y, y + 0.48, 0.03, 0.55, BROWN, "wood")
    s.box(-3.9, -1.3, y + 0.48, y + 1.35, 0.03, 0.08, BROWN, detail=False)
    for a in (-3.9, -1.36):
        s.box(a, a + 0.06, y, y + 0.8, 0.03, 0.55, BROWN, bevel=0.01)
    s.box(-3.8, -1.4, y + 0.48, y + 0.55, 0.1, 0.53, "fabric_blue", bevel=0.03, detail=False)
    pendant(-5.6, -23.6, 3.6, energy=1.35, shade="paint_navy")
    pendant(-5.6, -18.4, 3.6, energy=1.35, shade="paint_navy")


def the_stair():
    """Up from the ready room: closed string, panelled under, turned newels."""
    x0, x1, z1 = HOLE[0] + 0.1, HOLE[1], HOLE[3]
    # The well's end, over the foot of the flight.
    clip(HOLE[0] - 0.04, HOLE[0] + 0.04, UPPER, UPPER + 1.05, HOLE[2], z1, "wood", sight=False)
    for y0, y1, w in ((0.98, 1.04, 0.035), (0.0, 0.06, 0.03)):
        deco(HOLE[0] - w, HOLE[0] + w, UPPER + y0, UPPER + y1, HOLE[2], z1, BROWN, bevel=0.01)
    for i in range(1, 16):
        z = HOLE[2] + (z1 - HOLE[2]) * i / 16
        deco(HOLE[0] - 0.013, HOLE[0] + 0.013, UPPER + 0.06, UPPER + 0.98, z - 0.013, z + 0.013, WHITE, detail=True)
    stair("x", HOLE[2] + 0.05, z1 - 0.05, x0, x1, WALK, UPPER, tread="floor_timber", frame=BROWN, rails=(False, False), solid=True,
          fill="floor_timber", surface="wood")
    side = Face("x", z1, 1)
    rise = (UPPER - WALK) / (x1 - x0)
    at = lambda x: WALK + (x - x0) * rise  # noqa: E731
    # Panels under the string, a cupboard where it is high enough.
    n = 6
    for i in range(1, n):
        a0, a1 = x0 + (x1 - x0) * i / n, x0 + (x1 - x0) * (i + 1) / n
        lo, h0, h1 = WALK + 0.16, at(a0) - 0.42, at(a1) - 0.42
        if h0 < lo + 0.12:
            continue
        side.hull([(a, y, d) for d in (-0.01, 0.012) for a, y in ((a0 + 0.07, lo + 0.06), (a1 - 0.07, lo + 0.06), (a1 - 0.07, h1 - 0.12), (a0 + 0.07, h0 - 0.02))], NAVY, detail=False)
        side.hull([(a, y, d) for d in (0.012, 0.026) for a, y in ((a0 + 0.15, lo + 0.14), (a1 - 0.15, lo + 0.14), (a1 - 0.15, h1 - 0.24), (a0 + 0.15, h0 - 0.14))], NAVY, detail=False)
    side.box(x0, x1, WALK, WALK + 0.16, 0.0, 0.03, BROWN, detail=False)
    side.box(x1 - 0.2, x1 - 0.14, 1.15, 1.25, 0.026, 0.06, BRASS)
    beam((x0, at(x0) + 0.17, z1 + 0.01), (x1, at(x1) + 0.17, z1 + 0.01), 0.07, 0.05, BROWN)
    # Newels, handrail, balusters: the flight, then round the well.
    zr = z1 - 0.03
    for x, y in ((x0 - 0.02, WALK), (x1, UPPER - 0.4)):
        deco(x - 0.055, x + 0.055, y, y + 1.3 + (0.35 if y > 1 else 0), zr - 0.055, zr + 0.055, BROWN, bevel=0.01)
        top = y + 1.3 + (0.35 if y > 1 else 0)
        lathe(x, zr, [(0.075, top), (0.075, top + 0.03), (0.035, top + 0.05), (0.07, top + 0.12), (0.05, top + 0.18), (0.0, top + 0.2)], BROWN, sides=12)
    beam((x0, at(x0) + 1.0, zr), (x1, at(x1) + 1.0, zr), 0.065, 0.055, BROWN)
    k = 38
    for i in range(1, k):
        x = x0 + (x1 - x0) * i / k
        deco(x - 0.014, x + 0.014, at(x) + 0.1, at(x) + 0.98, zr - 0.014, zr + 0.014, WHITE, detail=True)
    clip(HOLE[0] - 0.04, HOLE[1] + 0.04, UPPER, UPPER + 1.05, z1 - 0.04, z1 + 0.04, "wood", sight=False)
    deco(HOLE[0], HOLE[1], UPPER + 0.98, UPPER + 1.04, z1 - 0.035, z1 + 0.035, BROWN, bevel=0.015)
    deco(HOLE[0], HOLE[1], UPPER, UPPER + 0.06, z1 - 0.03, z1 + 0.03, BROWN, bevel=0.01)
    k = 48
    for i in range(1, k):
        x = HOLE[0] + (HOLE[1] - HOLE[0]) * i / k
        if i % 17 != 5:  # a couple kicked out
            deco(x - 0.013, x + 0.013, UPPER + 0.06, UPPER + 0.98, z1 - 0.013, z1 + 0.013, WHITE, detail=True)
    deco(HOLE[0] - 0.06, HOLE[0] + 0.06, UPPER, UPPER + 1.2, z1 - 0.06, z1 + 0.06, BROWN, bevel=0.01)


def cornice(faces, y):
    for f, a0, a1 in faces:
        f.box(a0, a1, y - 0.1, y, 0.0, 0.1, "plaster_painted_light", bevel=0.03, detail=False)


def radio_room(n, s, w, p):
    y = UPPER
    finish.laid(-9.65, -0.85, -27.65, -15.35, CEIL_UP - 0.022, "plaster_painted_light", (0.62, 0.78, 0.66), edge=0.15, step=1.5, gloss=(1.0, 1.0),
                blots=((-5.4, -23.4, 0.7, (0.36, 0.36, 0.27), 0.45), (-5.4, -18.4, 0.7, (0.36, 0.36, 0.27), 0.45), (-9.2, -26.9, 1.3, (0.42, 0.34, 0.20), 0.6)), up=-1)
    for k in range(1, 6):  # its boarding's battens
        deco(-9.65, -0.85, CEIL_UP - 0.045, CEIL_UP - 0.02, -27.65 + k * 2.05 - 0.03, -27.65 + k * 2.05 + 0.03, WHITE, detail=False)
    # Three clocks over the way through: here, Greenwich, and the ice.
    for a, word, t in ((-19.0 - 0.95, "PORT", 5.4), (-21.2, "GMT", 4.9), (-22.45, "ICELAND", 4.3)):
        finish.dial(p, a, 6.62, 0.31, BRASS, "paint_cream", "paint_black", 12, ((t, 0.5, 0.05, "paint_black"), (t * 12 % 6.28, 0.78, 0.035, "paint_black")))
        p.text(word, a, 6.19, 0.006, 0.11, "paint_navy", depth=0.004, detail=True)
    # The aerial's lead round the wall on white insulators.
    for a in (-26.4, -24.0, -21.6):
        w.tube([(a, 7.05, 0.0), (a, 7.05, 0.09)], 0.022, "paint_white", sides=8)
    w.tube([(-27.4, 7.06, 0.1), (-21.5, 7.06, 0.1)], 0.009, BRASS, sides=4)
    coat(s, -9.65, -0.85, y, CEIL_UP, (1.0, 1.0, 0.95), [(-7.0, -5.0, 4.75, 6.1), (-3.0, -1.4, 4.75, 6.1)])
    coat(w, -27.65, -15.35, y, CEIL_UP, (1.0, 1.0, 0.95))
    coat(p, -27.65, -15.35, y, CEIL_UP, (1.0, 1.0, 0.95), [(*w_, 3.7, 6.0) for w_ in (STAIR_WAY, WIDE_WAY)])
    cornice(((n, -9.65, -0.85), (s, -9.65, -0.85), (w, -27.65, -15.35), (p, -27.65, -15.35)), CEIL_UP)
    for f, a0, a1, cuts in ((n, -9.65, -0.85, []), (s, -9.65, -0.85, []), (w, -27.65, -15.35, []), (p, -27.65, -15.35, [(w_[0] - 0.11, w_[1] + 0.11) for w_ in (STAIR_WAY, WIDE_WAY)])):
        for q0, q1 in spans_of(a0, a1, cuts):
            f.box(q0, q1, y, y + 0.2, 0.0, 0.03, WHITE, bevel=0.008, detail=False)
        f.box(a0, a1, y + 2.5, y + 2.55, 0.0, 0.035, WHITE, bevel=0.01, detail=False)
    for q0, q1 in ((-7.0, -5.0), (-3.0, -1.4)):
        architrave(s, q0, q1, 4.75, 6.1, WHITE, sill=True)
    architrave(n, -7.0, -5.4, 4.75, 6.1, WHITE, sill=True)
    for w_ in (STAIR_WAY, WIDE_WAY):
        architrave(p, *w_, y, y + 2.2, WHITE)
    shutters(w, -17.6, -16.6, 5.0, 6.2, WHITE)
    shutters(n, -3.5, -2.4, 4.75, 6.4, WHITE)
    # The radio desk under the coast chart: sets, a rack, the log, a lead to the mast.
    w.solid(-21.4, -18.5, y, y + 0.76, 0.03, 0.78, None, "wood")
    w.box(-21.4, -18.5, y + 0.71, y + 0.76, 0.02, 0.8, "timber_tarred", bevel=0.01, detail=False)
    for q0, q1 in ((-21.35, -20.75), (-19.15, -18.55)):
        w.box(q0, q1, y, y + 0.71, 0.05, 0.72, BROWN, detail=False)
        drawers(w, q0, q1, y + 0.06, y + 0.7, 0.72, 1, 3)
    w.box(-21.3, -20.6, y + 0.76, y + 1.5, 0.06, 0.5, "paint_grey", bevel=0.01, detail=False)
    rng = random.Random(4)
    for j in range(3):
        yy = y + 0.8 + j * 0.235
        w.box(-21.27, -20.63, yy, yy + 0.21, 0.5, 0.515, "paint_black", bevel=0.004)
        for k in range(4):
            w.tube([(-21.17 + k * 0.12, yy + 0.06, 0.515), (-21.17 + k * 0.12, yy + 0.06, 0.54)], 0.022, "paint_grey", sides=10)
        w.box(-20.95 if j % 2 else -21.2, -20.72 if j % 2 else -20.95, yy + 0.11, yy + 0.18, 0.515, 0.518, "lamp_warm" if j == 1 else "paint_cream")
    picture(w, -20.4, -18.6, 5.05, 6.15, "chart", seed=8, frame="paint_black")
    picture(w, -25.3, -24.35, 5.2, 5.85, "ship", seed=4, frame="paint_black")
    picture(w, -23.6, -22.95, 5.1, 5.95, "chart", seed=17, frame="paint_black")
    w.tube([(-21.35, y + 1.4, 0.2), (-21.5, y + 1.6, 0.03), (-21.5, 7.3, 0.03)], 0.012, "rubber", sides=6)
    # Filing along the dock wall; the flag locker by the way through.
    for i in range(3):
        a = -4.75 + i * 0.5
        s.solid(a, a + 0.47, y, y + 1.32, 0.03, 0.62, "paint_green" if i != 1 else "paint_grey", "metal")
        drawers(s, a, a + 0.47, y + 0.05, y + 1.3, 0.62, 1, 4, look="paint_green" if i != 1 else "paint_grey", pull="steel_galv")
    p.solid(-18.8, -16.4, y, y + 1.95, 0.02, 0.36, None, "wood")
    p.solid(-18.8, -16.4, y + 1.95, y + 3.1, 0.02, 0.36, None, "body")  # nobody climbs on it from the cabinets
    pigeonholes(p, -18.78, -16.42, y + 0.1, y + 1.87, 10, 7, d=0.34, seed=9, fill="flags")
    p.box(-18.8, -16.4, y, y + 0.1, 0.02, 0.36, BROWN, detail=False)
    p.text("FLAGS", -17.6, y + 2.05, 0.01, 0.13, "paint_navy", depth=0.006, detail=True)
    # Pilot books, between the two ways through.
    p.solid(-24.45, -23.15, y, y + 1.9, 0.02, 0.3, None, "wood")
    for a in (-24.43, -23.8, -23.17):
        p.box(a - 0.02, a + 0.02, y, y + 1.9, 0.02, 0.3, BROWN, detail=False)
    p.box(-24.45, -23.15, y, y + 1.9, 0.0, 0.03, BROWN, detail=False)
    for j in range(6):
        yy = y + 0.06 + j * 0.36
        p.box(-24.45, -23.15, yy, yy + 0.025, 0.02, 0.3, BROWN, detail=False)
        a = -24.4
        while a < -23.3 and j < 5:
            t = rng.uniform(0.03, 0.075)
            if rng.random() < 0.86:
                p.box(a, a + t - 0.004, yy + 0.025, yy + 0.025 + rng.uniform(0.2, 0.3), 0.05, rng.uniform(0.2, 0.27),
                      rng.choice(("paint_navy", "paint_red", "paint_green", "paper_brown", "paint_black", "paper_brown")))
            a += t
    pendant(-5.4, -23.4, CEIL_UP, energy=1.35, shade="paint_white")
    pendant(-5.4, -18.4, CEIL_UP, energy=1.35, shade="paint_white")


def chart_room(n, s, e, p):
    y = UPPER
    # Overhead like a ship's saloon: varnished beams on old cream paint.
    finish.laid(-0.65, 9.65, -27.65, -15.35, CEIL_UP - 0.022, "plaster_painted_light", (0.88, 0.74, 0.50), edge=0.15, step=1.5, gloss=(1.0, 1.0),
                blots=((0.9, -26.6, 1.2, (0.34, 0.24, 0.13), 0.7), (3.2, -23.2, 0.6, (0.42, 0.32, 0.2), 0.45), (4.6, -18.4, 0.6, (0.42, 0.32, 0.2), 0.45), (8.4, -16.0, 1.2, (0.34, 0.24, 0.13), 0.6)), up=-1)
    for z in (-25.3, -22.0, -19.9, -17.2):
        deco(-0.65, 9.65, CEIL_UP - 0.17, CEIL_UP - 0.02, z - 0.075, z + 0.075, "timber_tarred", bevel=0.015)
    # The wind dial, geared to the vane on the roof: what the room is known by.
    finish.dial(p, -21.2, 6.70, 0.56, BRASS, "paint_cream", "paint_navy", 16, ((2.45, 0.82, 0.05, "paint_red"),), (("N", 0.0), ("E", PI / 2), ("S", PI), ("W", -PI / 2)))
    p.tube([(-21.2, 7.2, 0.06), (-21.2, CEIL_UP, 0.06)], 0.03, BRASS, sides=8)
    blue = (0.62, 0.78, 1.0)
    coat(n, -0.65, 9.65, y + 0.86, CEIL_UP, blue, [(4.0, 6.0, 4.75, 6.1)])
    coat(s, -0.65, 9.65, y + 0.86, CEIL_UP, blue, [(3.0, 5.0, 4.75, 6.1)])
    coat(e, -27.65, -15.35, y + 0.86, CEIL_UP, blue)
    coat(p, -27.65, -15.35, y + 0.86, CEIL_UP, blue, [(*w_, 3.7, 6.0) for w_ in (STAIR_WAY, WIDE_WAY)])
    carpet(2.2, 6.6, -23.6, -20.1, y, (0.13, 0.03, 0.025), (0.03, 0.045, 0.08))
    cornice(((n, -0.65, 9.65), (s, -0.65, 9.65), (e, -27.65, -15.35), (p, -27.65, -15.35)), CEIL_UP)
    kw = {"h": 0.86, "picture": y + 2.78}
    dado(n, -0.65, 9.65, y, BROWN, **kw)
    dado(s, -0.65, 9.65, y, BROWN, **kw)
    dado(e, -27.65, -15.35, y, BROWN, **kw)
    dado(p, -27.65, -15.35, y, BROWN, cuts=[(w_[0] - 0.11, w_[1] + 0.11) for w_ in (STAIR_WAY, WIDE_WAY)], **kw)
    architrave(n, 4.0, 6.0, 4.75, 6.1, BROWN, sill=True)
    architrave(s, 3.0, 5.0, 4.75, 6.1, BROWN, sill=True)
    for w_ in (STAIR_WAY, WIDE_WAY):
        architrave(p, *w_, y, y + 2.2, BROWN)
    shutters(n, 1.75, 3.05, 4.75, 6.4, BROWN)
    shutters(s, 0.95, 1.65, 4.95, 5.9, BROWN)
    shutters(e, -26.2, -25.1, 4.8, 6.4, BROWN)
    # The shell's hole from inside: boards, the lath bare round them, the dirt it left.
    fallen(s, 8.15, 5.72, 1.1, 0.95, 81, coat="plaster_dado")
    s.boards(7.2, 9.1, 4.7, 6.3, seed=15, d=0.03, gap=0.2)
    fallen(p, -16.1, 5.6, 0.5, 0.6, 83, coat="plaster_dado", under="timber_weathered")
    fallen(n, 0.5, 5.9, 0.6, 0.5, 84, coat="plaster_dado", under="timber_weathered")
    # The chart table under the east wall, plan drawers below, the harbour spread on it.
    a0, a1, d = -25.0, -21.0, 1.3
    e.solid(a0, a1, y, y + 0.95, 0.03, d, None, "wood")
    e.box(a0 + 0.06, a1 - 0.06, y + 0.08, y + 0.88, 0.03, d - 0.08, BROWN, detail=False)
    e.box(a0 + 0.1, a1 - 0.1, y, y + 0.08, 0.05, d - 0.14, "timber_tarred", detail=False)
    e.box(a0, a1, y + 0.88, y + 0.95, 0.03, d, BROWN, bevel=0.015, detail=False)
    drawers(e, a0 + 0.1, a1 - 0.1, y + 0.1, y + 0.86, d - 0.08, 3, 5)
    for c0, c1, d0, d1, k, t in ((-24.5, -22.9, 0.25, 1.2, 1, 0.03), (-22.8, -21.5, 0.15, 1.05, 5, -0.05)):
        paint_chart(lambda u, v, c0=c0, c1=c1, d0=d0, d1=d1, t=t: e.point(c0 + (c1 - c0) * u + t * v, y + 0.953 + 0.015 * max(0.0, abs(u - 0.5) - 0.42) * 12, d1 + (d0 - d1) * v + t * u),
                    (0, 1, 0), (c1 - c0) / (d1 - d0), "chart", k)
    e.tube([(-22.0, y + 1.0, 0.2), (-21.1, y + 1.0, 0.24)], 0.035, "paper_sheet", sides=10)
    e.tube([(-22.1, y + 0.99, 0.3), (-21.15, y + 0.99, 0.31)], 0.028, "paper_white", sides=10)
    picture(e, -24.6, -22.2, 5.15, 6.1, "chart", seed=12)
    signal_flags(e, -19.35, -17.45, 5.22, 6.32)
    picture(e, -16.75, -16.05, 5.3, 5.85, "ship", seed=9)
    # A lamp on a long arm over it.
    e.tube([(-23.3, y + 2.42, 0.0), (-23.3, y + 2.4, 0.75), (-23.3, y + 2.2, 0.8)], 0.012, BRASS, sides=6)
    # The harbour master's desk, between the windows over the dock.
    s.solid(0.2, 2.0, y, y + 0.78, 0.03, 0.85, None, "wood")
    s.box(0.2, 2.0, y + 0.73, y + 0.78, 0.03, 0.87, BROWN, bevel=0.01, detail=False)
    s.box(0.5, 1.7, y + 0.781, y + 0.785, 0.3, 0.8, "fabric_green")
    for q0, q1 in ((0.24, 0.72), (1.48, 1.96)):
        s.box(q0, q1, y, y + 0.73, 0.05, 0.8, BROWN, detail=False)
        drawers(s, q0, q1, y + 0.06, y + 0.72, 0.8, 1, 3)
    picture(s, -0.4, 0.6, 5.2, 5.9, "ship", seed=2)
    # Map drawers under the flags, rolls on top.
    e.solid(-19.5, -17.3, y, y + 1.12, 0.03, 0.75, "timber_tarred", "wood")
    drawers(e, -19.46, -17.34, y + 0.08, y + 1.08, 0.75, 2, 7, look=BROWN)
    rng = random.Random(6)
    for i in range(7):
        c = 0.14 + i * 0.08
        r = rng.uniform(0.025, 0.045)
        e.tube([(-19.4 + rng.uniform(0, 0.2), y + 1.12 + r, c), (-18.2 + rng.uniform(0, 0.4), y + 1.12 + r, c + rng.uniform(-0.03, 0.03))], r, rng.choice(("paper_white", "paper_sheet", "paper_brown")), sides=9)
    picture(p, -19.0, -17.0, 4.85, 6.1, "chart", seed=21)
    # The leak: a hole in the ceiling's plaster by the pier wall.
    lath(0.9, -26.6)
    telescope(7.1, -27.1)
    pendant(3.2, -23.2, CEIL_UP, energy=1.35, shade="paint_navy")
    pendant(4.6, -18.4, CEIL_UP, energy=1.35, shade="paint_navy")
    x, yy, z = e.point(-23.3, y + 2.1, 0.8)
    lathe(x, z, [(0.03, yy + 0.12), (0.17, yy), (0.175, yy - 0.01)], "paint_green", sides=16)
    lathe(x, z, [(0.05, yy + 0.06), (0.05, yy + 0.01), (0.0, yy - 0.01)], "lamp_warm", sides=10)


def signal_flags(room, a0, a1, y0, y1):
    """The code of signals, hand-painted on a varnished board: thirty flags in rows."""
    red, blue, yellow, white, black = (0.30, 0.025, 0.02), (0.025, 0.06, 0.18), (0.42, 0.27, 0.03), (0.46, 0.44, 0.37), (0.02, 0.02, 0.022)
    room.box(a0, a1, y0, y1, 0.0, 0.02, BROWN, detail=False)
    for b in ((a0 - 0.04, a1 + 0.04, y0 - 0.04, y0), (a0 - 0.04, a1 + 0.04, y1, y1 + 0.04), (a0 - 0.04, a0, y0, y1), (a1, a1 + 0.04, y0, y1)):
        room.box(*b, 0.0, 0.04, "timber_tarred", bevel=0.008)
    two = [(white, blue), (red, white), (yellow, blue), (blue, white), (red, yellow), (white, red), (yellow, black), (blue, yellow), (white, black), (yellow, red)]
    cut = (lambda u, v: u > 0.5, lambda u, v: v > 0.5, lambda u, v: abs(u - 0.5) < 0.17 or abs(v - 0.5) < 0.2, lambda u, v: abs(v - 0.5) < 0.17, lambda u, v: (u > 0.5) != (v > 0.5),
           lambda u, v: abs(u - 0.5) < 0.2 and abs(v - 0.5) < 0.22, lambda u, v: u > v, lambda u, v: abs(u - v) < 0.2 or abs(u + v - 1) < 0.2)
    verts, faces, cols, n = [], [], [], 6
    w, h = (a1 - a0 - 0.1) / 6, (y1 - y0 - 0.1) / 5
    for i in range(30):
        q0, r0 = a0 + 0.05 + (i % 6) * w + 0.05, y0 + 0.05 + (i // 6) * h + 0.05
        c, f = two[(i * 7 + i // 6) % 10], cut[(i * 5 + i // 4) % 8]
        for k in range(n):
            for j in range(n):
                b, p, q = len(verts), (w - 0.1) / n, (h - 0.08) / n
                verts += [room.point(q0 + (k + u) * p, r0 + (j + v) * q, 0.0215) for u, v in ((0, 0), (1, 0), (1, 1), (0, 1))]
                fade = 0.7 + 0.35 * noise1(i * 1.3 + k * 0.4 + j * 0.7, 5)
                cols += [(*(t * fade for t in c[1 if f((k + 0.5) / n, (j + 0.5) / n) else 0]), 0.75)] * 4
                faces.append((b, b + 1, b + 2, b + 3))
    nrm = tuple(p - q for p, q in zip(room.point(0, 0, 1), room.point(0, 0, 0)))
    surf(CLOTH, verts, faces, lambda c: nrm, colors=cols)


def lath(x, z):
    """Ceiling plaster down: laths showing through a ragged hole."""
    y = CEIL_UP - 0.021
    ring = [(x + 0.85 * (0.7 + 0.5 * noise1(i * 0.9, 3)) * math.cos(2 * PI * i / 20), z + 0.62 * (0.7 + 0.5 * noise1(i * 0.9, 3)) * math.sin(2 * PI * i / 20)) for i in range(20)]
    surf("timber_tarred", [(x, y - 0.002, z)] + [(a, y - 0.002, b) for a, b in ring], [(0, 1 + i, 1 + (i + 1) % 20) for i in range(20)], lambda c: (0, -1, 0))
    outer = [(x + (a - x) * 1.12, y - 0.001, z + (b - z) * 1.12) for a, b in ring]
    lip = [(a, y - 0.022, b) for a, b in ring]
    surf("plaster_painted_light", lip + outer, [(i, (i + 1) % 20, 20 + (i + 1) % 20, 20 + i) for i in range(20)], lambda c: (0, -1, 0), mix=[(0.3, 0.27, 0.2, 0.6, 1.0)] * 20 + [(0.3, 0.27, 0.2, 0.3, 1.0)] * 20)
    for k in range(14):
        b = z - 0.52 + k * 0.08
        half = 0.8 * math.sqrt(max(0.0, 1 - ((b - z) / 0.62) ** 2)) * (0.75 + 0.3 * noise1(k * 1.7, 8))
        if half > 0.1:
            deco(x - half, x + half, y - 0.014, y - 0.004, b, b + 0.032, "timber_weathered", detail=True)


def kettle(x, y, z):
    lathe(x, z, [(0.095, y), (0.11, y + 0.03), (0.1, y + 0.1), (0.045, y + 0.14), (0.018, y + 0.15), (0.02, y + 0.175), (0.0, y + 0.18)], "paint_navy", sides=16)
    tube([(x + 0.08, y + 0.06, z), (x + 0.15, y + 0.11, z), (x + 0.165, y + 0.135, z)], 0.014, "paint_navy", sides=7)
    tube([(x - 0.07, y + 0.12, z), (x - 0.06, y + 0.21, z), (x + 0.05, y + 0.215, z), (x + 0.07, y + 0.12, z)], 0.007, IRON, sides=5)


def mug(x, y, z, look="paint_white", turn=0.0):
    lathe(x, z, [(0.034, y), (0.038, y + 0.09), (0.034, y + 0.09), (0.032, y + 0.06), (0.0, y + 0.06)], look, sides=12)
    c, s = math.cos(turn), math.sin(turn)
    tube([(x + 0.036 * c, y + 0.075, z + 0.036 * s), (x + 0.066 * c, y + 0.06, z + 0.066 * s), (x + 0.036 * c, y + 0.02, z + 0.036 * s)], 0.005, look, sides=5)


def telescope(x, z):
    """A brass glass on its tripod, trained on the bar."""
    y = UPPER
    for t in (0.4, 2.5, 4.6):
        beam((x + 0.42 * math.cos(t), y, z + 0.32 * math.sin(t)), (x + 0.03 * math.cos(t), y + 1.25, z + 0.03 * math.sin(t)), 0.04, 0.025, BROWN)
    lathe(x, z, [(0.05, y + 1.22), (0.05, y + 1.3), (0.02, y + 1.32), (0.02, y + 1.4)], BRASS, sides=10)
    a, b = (x + 0.28, y + 1.32, z + 0.4), (x - 0.42, y + 1.52, z - 0.5)
    mid = tuple((p + q) / 2 for p, q in zip(a, b))
    tube([a, mid], 0.028, BRASS, sides=12)
    tube([mid, b], 0.042, BROWN, sides=12)
    tube([tuple(p + (q - p) * 0.94 for p, q in zip(a, b)), b], 0.05, BRASS, sides=12)


def build():
    house = outside()
    rooms(house)
    # A brew on the stove, mugs where people put them down.
    kettle(-9.08, WALK + 0.86, -22.8)
    for x, y, z, look, t in ((-6.1, WALK + 0.76, -15.85, "paint_white", 0.6), (-5.75, WALK + 0.76, -16.1, "paint_blue", 2.2), (-6.9, WALK + 0.76, -16.0, "paint_cream", 4.0),
                             (2.1, WALK + 1.1, -18.75, "paint_white", 1.0), (-9.0, UPPER + 0.76, -19.2, "paint_cream", 5.0), (8.6, UPPER + 0.95, -21.3, "paint_navy", 3.0),
                             (1.35, UPPER + 0.78, -16.0, "paint_white", 0.2)):
        mug(x, y, z, look, t)
    # What the dressing stands on the floor, where a player could walk into it.
    for x, z, w, d, y, h in ((-9.35, -16.3, 0.45, 0.85, WALK, 0.35), (-9.4, -16.75, 0.5, 1.1, UPPER, 0.34), (7.1, -27.1, 0.6, 0.6, UPPER, 1.3)):
        blocker(x - w / 2, x + w / 2, y, y + h, z - d / 2, z + d / 2, surface="wood")
