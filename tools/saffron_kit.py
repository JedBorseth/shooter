"""The shapes Saffron's models are made of (runs inside Blender), over the
shared model API in tools/slamcity_models.py.

What it adds to that API:

- bevelled boxes, lathes, pipes, mouldings, flat shapes with holes, cloth and
  leaf cards, each placed by an optional matrix `m`;
- chipped edges: a bevel may show the bare stuff under the paint;
- `finish`: after a model is built, every vertex gets its look's colour with
  occlusion, dust on what faces up, dirt rising from the ground, and a slow
  tonal drift baked in, so shapes sit on the ground and no two boards match.

`saf` registers a builder and runs `finish` once over the whole model;
`sub` puts one model inside another.

Local space: y up, metres. Things that stand: origin on the ground at the
footprint's centre, front toward +z. Things on walls: origin on the wall's
outer face (z = 0), the wall behind (-z), the street in front (+z).
"""

from __future__ import annotations

import functools
import json
import math
import random

from pathlib import Path

import slamcity_models as SM
from mathutils import Matrix, Vector, noise
from mathutils.bvhtree import BVHTree
from mathutils.geometry import delaunay_2d_cdt
from saffron_looks import LOOKS, SEE_THROUGH, linear

PI = math.pi
TAU = math.tau
DUST = (0.70, 0.57, 0.40)
DIRT = (0.20, 0.15, 0.10)
# What shows where the surface chips away, by the look's texture set.
UNDER = {"saf_timber": (0.62, 0.52, 0.40), "saf_timber_h": (0.62, 0.52, 0.40), "saf_plaster": (0.80, 0.70, 0.56),
         "saf_stone": (0.93, 0.84, 0.70), "saf_ashlar": (0.95, 0.90, 0.80), "painted_metal": (0.34, 0.20, 0.12)}


# Where each picture is in the atlases (tools/saffron_atlas.py).
PICTURES = json.loads((Path(__file__).resolve().parent / "saffron_atlas.json").read_text())


# How far the sun and dust have bleached a paint, by texture set.
FADE = {"saf_timber": 0.11, "saf_timber_h": 0.11, "painted_metal": 0.13}
BARE = {k + s for k in ("tb_bare", "tb_dark", "tb_walnut", "tb_char", "tb_grey") for s in ("", "_h")} | {"st_iron", "st_ironrust"}


def rng(*seed) -> random.Random:
    return random.Random("|".join(str(s) for s in seed))


def move(x=0.0, y=0.0, z=0.0, yaw=0.0, pitch=0.0, roll=0.0, scale=1.0) -> Matrix:
    """Roll (about z), then pitch (x), then yaw (y), then the move."""
    m = Matrix.Translation((x, y, z)) @ Matrix.Rotation(yaw, 4, "Y") @ Matrix.Rotation(pitch, 4, "X")
    m = m @ Matrix.Rotation(roll, 4, "Z")
    return m @ Matrix.Scale(scale, 4) if scale != 1.0 else m


def along(a, b, roll=0.0) -> Matrix:
    """Places something modelled up +y from the origin so it runs from a to b."""
    a, b = Vector(a), Vector(b)
    turn = Vector((0, 1, 0)).rotation_difference((b - a).normalized()).to_matrix().to_4x4()
    return Matrix.Translation(a) @ turn @ Matrix.Rotation(roll, 4, "Y")


def coarse(b) -> bool:
    """True for a model seen only from far away: leave out what is small."""
    return bool(getattr(b, "coarse", False))


def lite(b) -> bool:
    """True for a model that repeats down a street (`house_front`,
    `town_house`), or a coarse one: keep the shape and the reveals, leave out
    chamfers and what is under a centimetre."""
    return bool(getattr(b, "lite", False)) or coarse(b)


def lerp(a, b, t):
    return a + (b - a) * t


def smoothstep(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


# --- Adding geometry ------------------------------------------------------------------
def add(b, look, verts, faces, smooth=False, uvs=None, color=None, detail=False, m=None):
    """`color` is None, ("tone", per vertex (r, g, b, weight)), ("ftone",
    the same per face), or ("sway", per vertex amount, tones or None)."""
    if not faces:
        return
    if m is not None:
        verts = [tuple(m @ Vector(v)) for v in verts]
        if m.determinant() < 0:
            faces = [tuple(reversed(f)) for f in faces]
            uvs = [list(reversed(u)) for u in uvs] if uvs else uvs
    (b.detail if detail else b.main).add(look, [tuple(v) for v in verts], [tuple(f) for f in faces], smooth, uvs, color)


def flat(look, w, h):
    """The look whose timber grain runs along the longer side."""
    if LOOKS.get(look, {}).get("set") == "saf_timber" and w > h:
        return look + "_h"
    return look


def box(b, x0, x1, y0, y1, z0, z1, look, bevel=0.0, m=None, detail=False, r=None, wear=0.0, tone=None, skip="",
        taper=0.0, warp=0.0):
    """A box with chamfered edges. `wear` (0-1) chips the chamfers down to
    what is under the paint; `tone` (shade, or r, g, b, weight) tints it;
    `skip` leaves out faces ("b" back, "f" front, "d" down, "u" up, "l", "r");
    `taper` narrows the top; `warp` (metres) shoves each corner about."""
    x0, x1, y0, y1, z0, z1 = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1), min(z0, z1), max(z0, z1)
    look = flat(look, max(x1 - x0, z1 - z0), y1 - y0)
    if lite(b) and bevel < 0.025:
        bevel = 0.0
    if coarse(b):
        bevel = 0.0
        if detail and max(x1 - x0, y1 - y0, z1 - z0) < 0.25:
            return
    c = ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
    h = ((x1 - x0) / 2, (y1 - y0) / 2, (z1 - z0) / 2)
    e = min(bevel, h[0] * 0.45, h[1] * 0.45, h[2] * 0.45)
    signs = [(sx, sy, sz) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
    shove = {s: [(r.random() - 0.5) * 2 * warp for _ in range(3)] if warp and r else (0, 0, 0) for s in signs}
    names = {(0, -1): "l", (0, 1): "r", (1, -1): "d", (1, 1): "u", (2, -1): "b", (2, 1): "f"}

    def corner(s, axis):
        p = [h[i] - (e if i != axis and e > 1e-4 else 0.0) for i in range(3)]
        k = 1.0 - taper if s[1] > 0 else 1.0
        return tuple(c[i] + s[i] * p[i] * (k if i != 1 else 1.0) + shove[s][i] for i in range(3))

    verts, faces, chips = [], [], []
    index = {}

    def vert(s, axis):
        key = (s, axis if e > 1e-4 else 0)
        if key not in index:
            index[key] = len(verts)
            verts.append(corner(s, axis))
        return index[key]

    def face(ring, normal, chip):
        p = [Vector(verts[i]) for i in ring[:3]]
        n = (p[1] - p[0]).cross(p[2] - p[0])
        faces.append(tuple(ring) if n.dot(Vector(normal)) >= 0 else tuple(reversed(ring)))
        chips.append(chip)

    for axis in range(3):
        a1, a2 = [i for i in range(3) if i != axis]
        for s in (-1, 1):
            if names[(axis, s)] in skip:
                continue
            ring = []
            for u, v in ((-1, -1), (-1, 1), (1, 1), (1, -1)):
                k = [0, 0, 0]
                k[axis], k[a1], k[a2] = s, u, v
                ring.append(vert(tuple(k), axis))
            n = [0, 0, 0]
            n[axis] = s
            face(ring, n, False)
    if e > 1e-4:
        for a in range(3):
            for a2 in range(a + 1, 3):
                free = 3 - a - a2
                for sa in (-1, 1):
                    for sb in (-1, 1):
                        if names[(a, sa)] in skip or names[(a2, sb)] in skip:
                            continue
                        ring = []
                        for sf, ax in ((-1, a), (-1, a2), (1, a2), (1, a)):
                            k = [0, 0, 0]
                            k[a], k[a2], k[free] = sa, sb, sf
                            ring.append(vert(tuple(k), ax))
                        n = [0, 0, 0]
                        n[a], n[a2] = sa, sb
                        face(ring, n, True)
        for s in signs:
            if any(names[(ax, s[ax])] in skip for ax in range(3)):
                continue
            face([vert(s, ax) for ax in range(3)], s, True)
    base = _tone(tone)
    under = UNDER.get(LOOKS.get(look, {}).get("set"), (0.66, 0.58, 0.46))
    tones = []
    for chip in chips:
        if chip and wear and r:
            w = wear * r.choice((0.2, 0.4, 0.7, 1.0)) * r.uniform(0.6, 1.0)
            tones.append((*under, w) if w > base[3] else base)
        else:
            tones.append(base)
    add(b, look, verts, faces, color=("ftone", tones), detail=detail, m=m)


def _tone(tone):
    if tone is None:
        return (0.0, 0.0, 0.0, 0.0)
    if isinstance(tone, (int, float)):
        # A shade: below 0 toward black, above 0 toward chalk.
        return (0.05, 0.04, 0.03, -tone) if tone < 0 else (0.95, 0.90, 0.80, tone)
    return tuple(tone)


def vary(r, amount=0.16):
    """A tone for one board, stone or slat among many."""
    return r.uniform(-amount, amount)


def lathe(b, profile, look, sides=16, m=None, detail=False, smooth=True, tone=None, wobble=0.0, r=None, cap=True,
          arc=TAU):
    """A turned shape about +y: `profile` is [(radius, y), ...] from the bottom.
    Two points closer than a sharp turn keep a crease (repeat a point)."""
    if coarse(b):
        sides = max(5, sides // 2)
        if detail and max(p[0] for p in profile) < 0.12:
            return
    elif lite(b):
        sides = max(6, sides * 2 // 3)
    verts, faces, smooths = [], [], []
    full = arc > TAU - 1e-3
    n = sides if full else sides + 1
    phase = r.random() * TAU if (r and full) else 0.0
    lump = [1.0 + (wobble * (r.random() - 0.5) * 2 if r and wobble else 0.0) for _ in range(n)]
    for rad, y in profile:
        for k in range(n):
            a = phase + arc * k / sides
            verts.append((math.cos(a) * rad * lump[k], y, math.sin(a) * rad * lump[k]))
    for i in range(len(profile) - 1):
        if math.dist(profile[i], profile[i + 1]) < 1e-6:
            continue
        for k in range(sides):
            j = (k + 1) % n
            faces.append((i * n + k, (i + 1) * n + k, (i + 1) * n + j, i * n + j))
            smooths.append(smooth)
    if cap and full:
        if profile[0][0] > 1e-4:
            faces.append(tuple(range(n)))
            smooths.append(False)
        if profile[-1][0] > 1e-4:
            faces.append(tuple(reversed(range((len(profile) - 1) * n, len(profile) * n))))
            smooths.append(False)
    add(b, look, verts, faces, smooths, color=("tone", [_tone(tone)] * len(verts)), detail=detail, m=m)


def rounded(profile, steps=2):
    """A profile's points joined by a smooth curve (Catmull-Rom), `steps` new
    points in every span longer than 3 cm: thrown pots and carved stone have
    no flat facets. A sharp lip (a short span) stays as it is."""
    out = [profile[0]]
    n = len(profile)
    for i in range(n - 1):
        p0, p1, p2, p3 = profile[max(0, i - 1)], profile[i], profile[i + 1], profile[min(n - 1, i + 2)]
        if math.dist(p1, p2) > 0.03:
            for k in range(1, steps + 1):
                t = k / (steps + 1)
                q = [0.5 * (2 * p1[c] + (p2[c] - p0[c]) * t + (2 * p0[c] - 5 * p1[c] + 4 * p2[c] - p3[c]) * t * t + (3 * p1[c] - p0[c] - 3 * p2[c] + p3[c]) * t ** 3) for c in (0, 1)]
                out.append((max(0.0001, q[0]), q[1]))
        out.append(p2)
    return out


def crease(profile):
    """Doubles every point of a profile, so each band of a lathe is its own
    smooth ring with a hard edge between (turned metal, stone mouldings)."""
    out = []
    for i, p in enumerate(profile):
        out.append(p)
        if 0 < i < len(profile) - 1:
            out.append(p)
    return out


def pipe(b, points, rad, look, sides=6, m=None, detail=False, tone=None, cap=True, ends=None):
    """A round bar through `points`; `ends` tapers it (radius scale per point)."""
    if coarse(b):
        sides = max(3, sides // 2)
        if rad < 0.02 and detail:
            return
    elif lite(b):
        sides = max(3, min(sides, 4 if rad < 0.05 else 6))
    pts = [Vector(p) for p in points]
    verts, faces = [], []
    ref = None
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        if ref is None:
            ref = Vector((0, 1, 0)) if abs(d.y) < 0.9 else Vector((0, 0, 1))
        u = d.cross(ref).normalized()
        w = u.cross(d).normalized()
        ref = w
        k_r = rad * (ends[i] if ends else 1.0)
        for k in range(sides):
            a = TAU * k / sides
            verts.append(tuple(p + (u * math.cos(a) + w * math.sin(a)) * k_r))
    for i in range(len(pts) - 1):
        for k in range(sides):
            j = (k + 1) % sides
            faces.append((i * sides + k, (i + 1) * sides + k, (i + 1) * sides + j, i * sides + j))
    smooths = [sides > 4] * len(faces)
    if cap:
        faces += [tuple(range(sides)), tuple(reversed(range(len(verts) - sides, len(verts))))]
        smooths += [False, False]
    add(b, look, verts, faces, smooths, color=("tone", [_tone(tone)] * len(verts)), detail=detail, m=m)


def hang(a, b_, sag, n=8):
    """Points along a rope or cable hung between two points."""
    a, b_ = Vector(a), Vector(b_)
    return [tuple(a.lerp(b_, i / n) - Vector((0, sag * 4 * (i / n) * (1 - i / n), 0))) for i in range(n + 1)]


def ball(b, c, rad, look, m=None, detail=False, tone=None, rings=5, sides=8, squash=1.0):
    p = [(max(1e-5, math.sin(PI * i / rings)) * rad, -math.cos(PI * i / rings) * rad * squash) for i in range(rings + 1)]
    mm = Matrix.Translation(c)
    lathe(b, p, look, sides=sides, m=m @ mm if m is not None else mm, detail=detail, tone=tone, cap=False)


def moulding(b, length, profile, look, m=None, detail=False, r=None, chip=0.0, tone=None, step=0.9, ends=True, closed=False):
    """A moulding running along x, centred: `profile` is [(z, y), ...] from
    the wall at the bottom, out, and back to the wall at the top. `chip`
    (metres) knocks bites out of its outer edges."""
    n = max(1, round(length / (step * (2 if lite(b) else 1)))) if r and chip and not coarse(b) else 1
    xs = [-length / 2 + length * i / n for i in range(n + 1)]
    if r and chip:
        xs = [xs[0]] + [x + r.uniform(-0.3, 0.3) * length / n for x in xs[1:-1]] + [xs[-1]]
    zmax = max(p[0] for p in profile) or 1.0
    k = len(profile)
    verts, tones = [], []
    for x in xs:
        bite = r.uniform(0.3, 1.0) * chip if (r and chip and r.random() < 0.5) else 0.0
        for z, y in profile:
            out = max(0.0, z / zmax)
            verts.append((x, y - bite * 0.4 * out, z - bite * out))
            tones.append((*UNDER.get(LOOKS.get(look, {}).get("set"), DUST), min(0.8, bite / chip * 0.7 * out)) if bite
                         else _tone(tone))
    faces = []
    for i in range(n):
        for j in range(k if closed else k - 1):
            q = (j + 1) % k
            faces.append((i * k + j, i * k + q, (i + 1) * k + q, (i + 1) * k + j))
    # Wind outward: the first face's normal must point away from the wall.
    if faces:
        p = [Vector(verts[i]) for i in faces[len(faces) // 2][:3]]
        mid = Vector((0, sum(q[1] for q in profile) / k, sum(q[0] for q in profile) / k))
        f = faces[len(faces) // 2]
        cen = sum((Vector(verts[i]) for i in f), Vector()) / 4
        nrm = (p[1] - p[0]).cross(p[2] - p[0])
        if nrm.dot(Vector((0, cen.y - mid.y, cen.z - mid.z))) < 0:
            faces = [tuple(reversed(f_)) for f_ in faces]
    if ends:
        faces += _cap(verts, list(range(k)), (-1, 0, 0)) + _cap(verts, list(range(n * k, n * k + k)), (1, 0, 0))
    add(b, look, verts, faces, color=("tone", tones), detail=detail, m=m)


def _cap(verts, ring, normal):
    n = Vector((0, 0, 0))
    for i in range(len(ring)):
        a, c = Vector(verts[ring[i]]), Vector(verts[ring[(i + 1) % len(ring)]])
        n += a.cross(c)
    return [tuple(ring) if n.dot(Vector(normal)) > 0 else tuple(reversed(ring))]


# --- Flat shapes with holes ---------------------------------------------------------------
def inside(p, poly) -> bool:
    x, y = p
    hit = False
    for i in range(len(poly)):
        (x0, y0), (x1, y1) = poly[i], poly[i - 1]
        if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / (y1 - y0) + x0:
            hit = not hit
    return hit


def _edge_dist(p, poly) -> float:
    best = 1e9
    for i in range(len(poly)):
        (x0, y0), (x1, y1) = poly[i], poly[i - 1]
        dx, dy = x1 - x0, y1 - y0
        q = dx * dx + dy * dy
        t = 0.0 if q < 1e-12 else max(0.0, min(1.0, ((p[0] - x0) * dx + (p[1] - y0) * dy) / q))
        best = min(best, math.hypot(p[0] - x0 - dx * t, p[1] - y0 - dy * t))
    return best


def fill(outline, holes=(), grid=0.0, r=None):
    """Triangles over `outline` less `holes` (2D polygons), with extra points
    every `grid` metres for vertex colours: (points, triangles)."""
    pts, edges = [], []
    for poly in (outline, *holes):
        base = len(pts)
        pts += [Vector(p) for p in poly]
        edges += [(base + i, base + (i + 1) % len(poly)) for i in range(len(poly))]
    if grid:
        x0, x1 = min(p[0] for p in outline), max(p[0] for p in outline)
        y0, y1 = min(p[1] for p in outline), max(p[1] for p in outline)
        nx, ny = max(1, round((x1 - x0) / grid)), max(1, round((y1 - y0) / grid))
        for i in range(1, nx):
            for j in range(1, ny):
                p = (x0 + (x1 - x0) * i / nx + (r.uniform(-0.25, 0.25) * grid if r else 0),
                     y0 + (y1 - y0) * j / ny + (r.uniform(-0.25, 0.25) * grid if r else 0))
                if (inside(p, outline) and _edge_dist(p, outline) > grid * 0.3
                        and not any(inside(p, h) or _edge_dist(p, h) < grid * 0.3 for h in holes)):
                    pts.append(Vector(p))
    out, _e, tris, *_ = delaunay_2d_cdt(pts, edges, [], 0, 1e-5)
    keep = []
    for t in tris:
        c = (sum(out[i].x for i in t) / 3, sum(out[i].y for i in t) / 3)
        area = abs((out[t[1]] - out[t[0]]).cross(out[t[2]] - out[t[0]]))
        if area > 1e-7 and inside(c, outline) and not any(inside(c, h) for h in holes):
            keep.append(tuple(t))
    return [(p.x, p.y) for p in out], keep


def sheet(b, outline, z, look, holes=(), m=None, grid=0.0, r=None, tone=None, detail=False, back=False):
    """A flat shape in the xy plane at depth z, facing +z (or -z). `tone` may be
    a function of (x, y)."""
    pts, tris = fill(outline, holes, grid, r)
    verts = [(x, y, z) for x, y in pts]
    faces = []
    for t in tris:
        a, c, d = (pts[i] for i in t)
        ccw = (c[0] - a[0]) * (d[1] - a[1]) - (c[1] - a[1]) * (d[0] - a[0]) > 0
        faces.append(t if ccw != back else tuple(reversed(t)))
    tones = [_tone(tone(x, y)) for x, y in pts] if callable(tone) else [_tone(tone)] * len(verts)
    add(b, look, verts, faces, color=("tone", tones), detail=detail, m=m)


def rim(b, outline, z0, z1, look, inward=False, m=None, tone=None, detail=False, smooth=False, closed=True, skip_floor=None):
    """The edge of a flat shape: quads from z0 (back) to z1 (front). `inward`
    faces them into the shape (a hole's reveal)."""
    n = len(outline)
    area = sum(outline[i - 1][0] * outline[i][1] - outline[i][0] * outline[i - 1][1] for i in range(n))
    verts = [(x, y, z) for z in (z0, z1) for x, y in outline]
    faces = []
    for i in range(n if closed else n - 1):
        j = (i + 1) % n
        if skip_floor is not None and max(outline[i][1], outline[j][1]) <= skip_floor + 1e-4:
            continue
        f = (i, j, n + j, n + i)
        faces.append(f if (area > 0) != inward else tuple(reversed(f)))
    add(b, look, verts, faces, smooth, color=("tone", [_tone(tone)] * len(verts)), detail=detail, m=m)


def slab(b, outline, z0, z1, look, holes=(), m=None, tone=None, back=False, detail=False, smooth_rim=False, look_rim=None):
    """A flat shape with thickness and holes."""
    sheet(b, outline, z1, look, holes, m, tone=tone, detail=detail)
    if back:
        sheet(b, outline, z0, look, holes, m, tone=tone, detail=detail, back=True)
    rim(b, outline, z0, z1, look_rim or look, m=m, tone=tone, detail=detail, smooth=smooth_rim)
    for h in holes:
        rim(b, h, z0, z1, look_rim or look, inward=True, m=m, tone=tone, detail=detail, smooth=smooth_rim)


def ragged(cx, cy, w, h, r, n=22, rough=0.35):
    """A torn, blotchy outline about a point."""
    lobes = [(r.uniform(0.1, 0.32), r.randint(2, 5), r.random() * TAU) for _ in range(3)]
    out = []
    for i in range(n):
        a = TAU * i / n
        k = 1.0 + sum(s * math.sin(f * a + p) for s, f, p in lobes) * rough * 2 + r.uniform(-1, 1) * rough * 0.4
        k = max(0.35, k)
        out.append((cx + math.cos(a) * w / 2 * k, cy + math.sin(a) * h / 2 * k))
    return out


# --- Cloth and cards ---------------------------------------------------------------------
def cloth(b, grid, looks, uv_size=None, sway=None, tones=None, detail=False, holes=(), m=None):
    """A sheet through `grid[i][j]` (i across, j down), its columns coloured by
    `looks` (one name, or a list with one per column: stripes). `sway[i][j]`
    is how loose each point is; `holes` drops cells (i, j)."""
    ni, nj = len(grid), len(grid[0])
    du = [0.0]
    for i in range(1, ni):
        du.append(du[-1] + math.dist(grid[i][nj // 2], grid[i - 1][nj // 2]))
    dv = [0.0]
    for j in range(1, nj):
        dv.append(dv[-1] + math.dist(grid[ni // 2][j], grid[ni // 2][j - 1]))
    groups: dict = {}
    for i in range(ni - 1):
        look = looks if isinstance(looks, str) else looks[i % len(looks)]
        groups.setdefault(look, []).append(i)
    # Shared normals: one smooth piece per colour would crease at each seam
    # only where its columns end, which reads as the stitched seam.
    for look, cols in groups.items():
        verts, faces, uvs, sways, tone = [], [], [], [], []
        index = {}
        for i in cols:
            for j in range(nj - 1):
                if (i, j) in holes:
                    continue
                ring = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]
                ids = []
                for key in ring:
                    if key not in index:
                        index[key] = len(verts)
                        verts.append(tuple(grid[key[0]][key[1]]))
                        sways.append(sway[key[0]][key[1]] if sway else 0.0)
                        tone.append(_tone(tones(*key)) if callable(tones) else (0, 0, 0, 0))
                    ids.append(index[key])
                faces.append(tuple(ids))
                uvs.append([(du[p], dv[q]) for p, q in ring])
        add(b, look, verts, faces, True, uvs, ("sway", sways, tone), detail=detail, m=m)


def card(b, corners, rect, look="decal", tint=(1, 1, 1), sway=(0, 0, 0, 0), detail=True, m=None, tone=None):
    """A picture from an atlas on four corners: bottom left, bottom right, top
    right, top left. `rect` is (u0, v0, u1, v1), v from the top down."""
    u0, v0, u1, v1 = rect
    uvs = [[(u0, v1), (u1, v1), (u1, v0), (u0, v0)]]
    if look == "leaf":
        color = ("leaf", [tint] * 4, list(sway))
    else:
        color = ("tone", [_tone(tone)] * 4)
    add(b, look, corners, [(0, 1, 2, 3)], False, uvs, color, detail=detail, m=m)


def decal(b, name, w, m=None, x=0.0, y=0.0, z=0.004, h=None, tone=None, detail=True):
    """A picture from the atlas `w` wide, centred on (x, y), facing +z."""
    u0, v0, u1, v1, ratio = PICTURES["atlas"][name]
    h = h or w / ratio
    card(b, [(x - w / 2, y - h / 2, z), (x + w / 2, y - h / 2, z), (x + w / 2, y + h / 2, z), (x - w / 2, y + h / 2, z)], (u0, v0, u1, v1), tone=tone,
         detail=detail, m=m)


def picture(b, name, grid, detail=False, tones=None, m=None, sheet_="atlas", look="decal", sway=None):
    """A picture over a bent sheet `grid[i][j]` (i across from its left, j
    down from its top): a hung rug, a palm frond."""
    u0, v0, u1, v1, _ratio = PICTURES[sheet_][name]
    ni, nj = len(grid), len(grid[0])
    verts = [tuple(p) for col in grid for p in col]
    faces, uvs = [], []
    for i in range(ni - 1):
        for j in range(nj - 1):
            ring = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]
            faces.append(tuple(a * nj + c for a, c in ring))
            uvs.append([(lerp(u0, u1, a / (ni - 1)), lerp(v0, v1, c / (nj - 1))) for a, c in ring])
    if look == "leaf":
        color = ("leaf", [tones] * len(verts), [sway[i][j] if sway else 0.0 for i in range(ni) for j in range(nj)])
    else:
        color = ("tone", [_tone(tones)] * len(verts))
    add(b, look, verts, faces, True, uvs, color, detail=detail, m=m)


def flecks(b, x0, x1, y0, y1, z, look, r, n=14, size=0.03, m=None, low=1.6):
    """Paint knocked off a flat face: small ragged chips showing `look`,
    more of them low down."""
    if coarse(b):
        return
    for _ in range(n // 2 if lite(b) else n):
        q = size * r.uniform(0.4, 1.5)
        x, y = r.uniform(x0 + q, x1 - q), y0 + q + (y1 - y0 - 2 * q) * r.random() ** low
        k = r.randint(5, 7)
        pts = [(x + math.cos(TAU * i / k) * q * r.uniform(0.35, 1.0), y + math.sin(TAU * i / k) * q * r.uniform(0.5, 1.6), z) for i in range(k)]
        add(b, look, pts, [tuple(range(k))], color=("tone", [_tone(vary(r, 0.2))] * k), detail=True, m=m)


# --- Finishing ------------------------------------------------------------------------------
_RAYS = []
for _i in range(16):
    _z = 1 - (_i + 0.5) / 16
    _r = math.sqrt(1 - _z * _z)
    _a = _i * 2.399963
    _RAYS.append((math.cos(_a) * _r, math.sin(_a) * _r, _z))


def base_color(look):
    spec = LOOKS.get(look)
    if spec is None:
        raise SystemExit(f"unknown look {look!r}: add it to tools/saffron_looks.py")
    if "set" in spec:
        return tuple(linear(c) for c in spec["tint"]), spec.get("rough", 1.0) / 2.0
    if spec.get("special") in ("foliage", "decal", "stain"):
        return (1.0, 1.0, 1.0), 1.0
    if "color" in spec and "glow" not in spec and spec.get("special") in (None, "cloth", "vpaint"):
        return tuple(linear(c) for c in spec["color"]), spec.get("rough", 0.6)
    return None, None


def finish(b, seed=0, dust=0.4, dirt=0.5, reach=0.45, ao=0.75, ground=True, drift=0.10):
    """Bakes colour into every vertex: the look's own, the tones the builder
    asked for, occlusion within `reach`, `dust` on what faces up, `dirt`
    rising from the ground (when it stands on it), and a slow `drift`."""
    pieces = [(geo, i, p) for geo in (b.main, b.detail) for i, p in enumerate(geo.pieces)]
    verts, tris = [], []
    for _g, _i, (look, v, f, *_rest) in pieces:
        if look in SEE_THROUGH or look == "shadow_only" or "glow" in LOOKS.get(look, {}):
            continue
        base = len(verts)
        verts += v
        for face in f:
            tris += [(base + face[0], base + face[k], base + face[k + 1]) for k in range(1, len(face) - 1)]
    tree = BVHTree.FromPolygons(verts, tris, all_triangles=True) if tris and ao > 0 else None
    off = Vector((seed * 7.31 % 97, seed * 3.17 % 89, seed * 5.77 % 83))
    rays = _RAYS[::2] if coarse(b) else _RAYS
    cache: dict = {}

    def occlusion(p, n):
        if tree is None:
            return 0.0
        key = (round(p[0], 3), round(p[1], 3), round(p[2], 3), round(n.x, 1), round(n.y, 1), round(n.z, 1))
        if key in cache:
            return cache[key]
        t = n.orthogonal().normalized()
        s = n.cross(t)
        start = Vector(p) + n * 0.012
        total = 0.0
        for x, y, z in rays:
            d = t * x + s * y + n * z
            hit = tree.ray_cast(start, d, reach)
            dist = hit[3] if hit[0] is not None else None
            if ground and d.y < -0.05 and start.y >= -0.02:
                g = start.y / -d.y
                if g < reach and (dist is None or g < dist):
                    dist = max(0.0, g)
            if dist is not None:
                total += (1.0 - dist / reach) ** 0.7
        cache[key] = total / len(rays)
        return cache[key]

    for geo, i, (look, v, f, smooth, uvs, color) in pieces:
        if look == "stain":
            continue
        rgb, alpha = base_color(look)
        if rgb is None or look == "shadow_only":
            geo.pieces[i] = (look, v, f, smooth, uvs, None)
            continue
        kind = color[0] if isinstance(color, tuple) and color and isinstance(color[0], str) else None
        if kind is None and color:
            continue
        special = LOOKS[look].get("special")
        fade = FADE.get(LOOKS[look].get("set"), 0.0) if look not in BARE else 0.0
        if special == "cloth":
            fade = 0.08
        smooths = [smooth] * len(f) if isinstance(smooth, bool) else list(smooth)
        per_face = kind == "ftone"
        # Split the vertices of flat faces, so each face carries its own light;
        # smooth ones share theirs.
        nv, nf, src, normals = [], [], [], []
        shared: dict = {}
        vn = [Vector((0, 0, 0)) for _ in v]
        fn = []
        for face in f:
            n = Vector((0, 0, 0))
            for k in range(len(face)):
                a, c = v[face[k]], v[face[(k + 1) % len(face)]]
                n += Vector(((a[1] - c[1]) * (a[2] + c[2]), (a[2] - c[2]) * (a[0] + c[0]), (a[0] - c[0]) * (a[1] + c[1])))
            fn.append(n)
            for k in face:
                vn[k] += n
        for fi, face in enumerate(f):
            ring = []
            for k in face:
                key = (k, fi if per_face else -1) if smooths[fi] else (k, fi)
                if key not in shared:
                    shared[key] = len(nv)
                    nv.append(v[k])
                    normals.append((vn[k] if smooths[fi] else fn[fi]).normalized())
                    src.append((k, fi))
                ring.append(shared[key])
            nf.append(tuple(ring))
        cols = []
        for (p, n, (k, fi)) in zip(nv, normals, src):
            c = list(rgb)
            a = alpha
            if kind in ("tone", "ftone"):
                tr, tg, tb, tw = color[1][fi if per_face else k]
                if tw:
                    c = [x + (linear(t) - x) * tw for x, t in zip(c, (tr, tg, tb))]
            elif kind == "leaf":
                c = [linear(t) if t <= 1 else t for t in color[1][k]]
                a = color[2][k]
            elif kind == "sway":
                tr, tg, tb, tw = color[2][k] if color[2] else (0, 0, 0, 0)
                if tw:
                    c = [x + (linear(t) - x) * tw for x, t in zip(c, (tr, tg, tb))]
                a = color[1][k]
            if n.length < 0.5:
                n = Vector((0, 1, 0))
            q = Vector(p)
            swing = noise.noise((q + off) * 0.55) + 0.5 * noise.noise((q + off) * 2.3)
            c = [x * (1.0 + swing * drift * 2) for x in c]
            if fade:
                # Old paint: chalky and dusty where the sun gets at it.
                sun = 0.5 + 0.5 * noise.noise((q + off) * 1.1)
                k_f = fade * (0.35 + 0.9 * sun + 0.35 * max(0.0, n.y) + 0.25 * min(1.0, max(0.0, p[1]) / 2.5))
                lum = sum(c) / 3
                c = [x + (t * (0.55 + lum) - x) * min(0.75, k_f) for x, t in zip(c, (0.62, 0.60, 0.53))]
            if special != "foliage":
                occ = occlusion(p, n) * ao
                if special == "cloth":
                    occ *= 0.5
                dark = [linear(t) * 0.35 for t in DIRT]
                c = [x + (d - x) * min(0.9, occ) for x, d in zip(c, dark)]
                fine = 0.5 + 0.5 * noise.noise((q + off) * 3.1)
                w = dust * max(0.0, n.y) ** 1.5 * (0.35 + 0.65 * fine)
                rise = 0.0
                if ground:
                    rise = dirt * math.exp(-max(0.0, p[1]) / 0.28) * (0.4 + 0.7 * fine) * (1 - max(0.0, n.y))
                w = min(0.85, w * (1 - occ) + rise * 0.6)
                c = [x + (linear(t) * 0.8 - x) * w for x, t in zip(c, DUST)]
                if special in (None, "vpaint"):
                    top = 0.5 if "set" in LOOKS[look] else 0.92
                    a = a + (max(a, top) - a) * min(1.0, w * 1.3)
            # The mesh stores colour as whole numbers: over 1 wraps round to 0.
            cols.append((*(min(1.0, max(0.0, x)) for x in c), min(1.0, a)))
        geo.pieces[i] = (look, nv, nf, smooth, uvs, cols)


def saf(**options):
    """Registers a builder in slamcity_models.MODELS and finishes what it
    makes. `options` go to `finish`."""
    def wrap(fn):
        @functools.wraps(fn)
        def build(b, **params):
            fn(b, **params)
            finish(b, seed=params.get("seed", 0), **options)
        build.raw = fn
        build.options = options
        # Every Saffron model is `saf_...`: the shared table has a `door` too.
        SM.MODELS["saf_" + fn.__name__] = build
        NAMES.append("saf_" + fn.__name__)
        return build
    return wrap


NAMES: list[str] = []


def sub(b, build, m=None, **params):
    """Builds another model inside this one, placed by `m`, unfinished."""
    if isinstance(build, str):
        build = SM.MODELS[build]
    inner = SM.Model(b._part_geo)
    if coarse(b):
        inner.coarse = True
    if lite(b):
        inner.lite = True
    getattr(build, "raw", build)(inner, **params)
    for src, dst in ((inner.main, b.main), (inner.detail, b.detail)):
        for look, v, f, smooth, uvs, color in src.pieces:
            if m is not None:
                v = [tuple(m @ Vector(p)) for p in v]
            dst.add(look, v, f, smooth, uvs, color)


def letters(b, body, size, look, m=None, depth=0.02, font="barlow", detail=True):
    """Raised letters, centred, baseline at y = 0, facing +z."""
    tmp = SM.Model(b._part_geo)
    tmp.text(body, 0, 0, 0, 0.0, size, look, depth=depth, font=font)
    for _look, v, f, smooth, _uvs, _c in tmp.detail.pieces:
        add(b, look, v, f, smooth, detail=detail, m=m)


def streak(b, x, y, w, length, r, m=None, z=0.006, strength=0.45, color=(0.62, 0.50, 0.38)):
    """Rain and rust runs down a wall from (x, y): a ragged comb of thin
    stains, dark where they start and gone at the bottom."""
    if coarse(b):
        return
    x0 = x - w / 2
    n = max(2, round(w / 0.07))
    verts, faces, cols = [], [], []
    for i in range(n):
        a = x0 + w * i / n
        c = a + w / n * r.uniform(0.7, 1.25)
        far = length * r.uniform(0.25, 1.0) * (0.55 + 0.45 * math.sin(PI * (i + 0.5) / n))
        k = strength * r.uniform(0.35, 1.0)
        base = len(verts)
        for t, fade in ((0.0, 0.75), (0.12, 1.0), (0.5, 0.55), (1.0, 0.0)):
            pinch = (c - a) * 0.22 * t
            for px in (a + pinch, c - pinch):
                verts.append((px, y - far * t, z + i * 0.0002))
                cols.append((*(1.0 - (1.0 - linear(q)) * k * fade for q in color), 1.0))
        for j in range(3):
            q = base + j * 2
            faces.append((q, q + 2, q + 3, q + 1))
    add(b, "stain", verts, faces, color=cols, detail=True, m=m)
