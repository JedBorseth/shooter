"""Lightmap UVs for Saffron's meshes, made here rather than by Godot's importer.

Godot unwraps a mesh's second UV set with xatlas each time it imports it, and
the result differs between machines: a lightmap baked on a Mac is read with
other UVs on Linux or Windows, and whole faces come out black or lit by a
stranger's texels. So the generator writes the UVs into the glTF (TEXCOORD_1),
the importer is told to leave them alone (meshes/light_baking=1), and every
machine reads the same ones. `sizes` records each mesh's lightmap size, which
the import script (godot/tools/saffron_import.gd) sets on it.

A chart is a run of faces of one piece, connected by shared vertices, that all
look roughly along the chart's largest face; it is laid on that face's plane
at a fixed number of texels a metre. Charts are packed in shelves, largest
first, with a gutter between them. Edges sit a hair inside texel centres
(`INSET`), so filtering never reaches past a chart's own texels.

No dependencies: the tests run it in plain Python.
"""

from __future__ import annotations

import math

TEXEL = 0.11  # metres a texel, for walls, floors, and anything big
# Charts smaller than this either way (a shutter's slat, a stone's edge) borrow
# the light of the largest one near them that looks the same way: they are too
# small to show a gradient, and there are more of them than of everything else.
SMALL = 0.3
CELL = 0.45  # metres: how near
# Texels between charts. build_saffron.py gives the lightmap's denoiser the same
# range: Godot's default looks 10 texels round, so it would mix in the light of
# the charts next door and leave dark bands on a lit wall.
GUTTER = 2
# Texels. Godot draws the charts half a texel over, then draws every triangle's
# outline. With an edge exactly on a texel's centre, that outline alone lights
# the chart's last row and column: from the very edge of the face, or from down
# in the joint beside it, and so nearly black. Drawn in by this much, the
# outline stays on texels already lit, and the last row copies its neighbour.
INSET = 0.1
SPREAD = 0.5  # cosine of the most a face may turn from its chart's largest


def _normal(points):
    nx = ny = nz = 0.0
    for (x0, y0, z0), (x1, y1, z1) in zip(points, points[1:] + points[:1]):
        nx += (y0 - y1) * (z0 + z1)
        ny += (z0 - z1) * (x0 + x1)
        nz += (x0 - x1) * (y0 + y1)
    length = math.sqrt(nx * nx + ny * ny + nz * nz)
    if length < 1e-12:
        return (0.0, 1.0, 0.0), 0.0
    return (nx / length, ny / length, nz / length), length / 2


def _axes(n):
    """Two axes across a normal; upright on walls, along x on floors."""
    up = (0.0, 1.0, 0.0) if abs(n[1]) < 0.75 else (0.0, 0.0, -1.0)
    u = (up[1] * n[2] - up[2] * n[1], up[2] * n[0] - up[0] * n[2], up[0] * n[1] - up[1] * n[0])
    length = math.sqrt(sum(c * c for c in u))
    u = tuple(c / length for c in u)
    v = (n[1] * u[2] - n[2] * u[1], n[2] * u[0] - n[0] * u[2], n[0] * u[1] - n[1] * u[0])
    return u, v


def charts(verts, faces):
    """[(face indices, normal)]: every face in exactly one."""
    info = [_normal([verts[i] for i in f]) for f in faces]
    # Flat-shaded faces each keep their own vertices, so they are matched by
    # where their corners are, not by number.
    spot: dict[tuple, int] = {}
    weld = [spot.setdefault((round(x, 4), round(y, 4), round(z, 4)), i) for i, (x, y, z) in enumerate(verts)]
    faces = [[weld[i] for i in f] for f in faces]
    at: dict[int, list] = {}
    for fi, f in enumerate(faces):
        for i in f:
            at.setdefault(i, []).append(fi)
    # Faces that share an edge touch; a shared corner alone does not.
    taken = [False] * len(faces)
    out = []
    for seed in sorted(range(len(faces)), key=lambda i: (-info[i][1], i)):
        if taken[seed]:
            continue
        taken[seed] = True
        n = info[seed][0]
        group, stack = [seed], [seed]
        while stack:
            f = stack.pop()
            mine = set(faces[f])
            near = {g for i in faces[f] for g in at[i] if not taken[g]}
            for g in sorted(near):
                m = info[g][0]
                if sum(a * b for a, b in zip(n, m)) >= SPREAD and len(mine.intersection(faces[g])) >= 2:
                    taken[g] = True
                    group.append(g)
                    stack.append(g)
        out.append((group, n))
    return out


def unwrap(pieces, texel=TEXEL):
    """`pieces`: [(verts, faces)]. Returns (per piece, per face, [(u, v) per
    corner]) in 0..1 from the top left, and the lightmap's (width, height)."""
    boxes = []  # (h, w, id, piece, faces, coordinates)
    small: dict[tuple, list] = {}
    todo = []
    for pi, (verts, faces) in enumerate(pieces):
        for group, n in charts(verts, faces):
            pts = [verts[i] for f in group for i in faces[f]]
            lo = [min(p[k] for p in pts) for k in range(3)]
            hi = [max(p[k] for p in pts) for k in range(3)]
            size = max(b - a for a, b in zip(lo, hi))
            if size < SMALL:
                way = max(range(3), key=lambda k: abs(n[k]))
                key = (*(math.floor((a + b) / 2 / CELL) for a, b in zip(lo, hi)), way, n[way] > 0)
                area = sum(_normal([verts[i] for i in faces[f]])[1] for f in group)
                small.setdefault(key, []).append((-area, pi, group, n))
            else:
                todo.append((pi, group, n, ()))
    for near in small.values():
        near.sort(key=lambda c: (c[0], c[1], c[2][0]))
        todo.append((near[0][1], near[0][2], near[0][3], [(c[1], c[2]) for c in near[1:]]))
    todo.sort(key=lambda c: (c[0], c[1][0]))
    borrowed = {}
    for pi, group, n, guests in todo:
        verts, faces = pieces[pi]
        u, v = _axes(n)
        used = sorted({i for f in group for i in faces[f]})
        flat = {i: (sum(a * b for a, b in zip(verts[i], u)), sum(a * b for a, b in zip(verts[i], v))) for i in used}
        u0, v0 = min(p[0] for p in flat.values()), min(p[1] for p in flat.values())
        du, dv = max(p[0] for p in flat.values()) - u0, max(p[1] for p in flat.values()) - v0
        w, h = max(1, math.ceil(du / texel)), max(1, math.ceil(dv / texel))
        su, sv = w / du if du > 1e-6 else 0.0, h / dv if dv > 1e-6 else 0.0
        su, sv = su * (1 - 2 * INSET / w), sv * (1 - 2 * INSET / h)
        local = {i: (INSET + (p[0] - u0) * su, INSET + (p[1] - v0) * sv) for i, p in flat.items()}
        w, h = w + 1, h + 1
        if h > w:
            local = {i: (b, a) for i, (a, b) in local.items()}
            w, h = h, w
        if guests:
            borrowed[len(boxes)] = (guests, w, h)
        boxes.append((h, w, len(boxes), pi, group, local))
    boxes.sort(key=lambda b: (-b[0], -b[1], b[2]))
    area = sum((b[0] + GUTTER) * (b[1] + GUTTER) for b in boxes)
    width = max([64, math.ceil(math.sqrt(area * 1.04)), *(b[1] + 2 * GUTTER for b in boxes)])
    width = math.ceil(width / 4) * 4
    placed, guests = [], []
    shelves: list[list] = []  # [y, height, next x]
    bottom = GUTTER
    for h, w, chart, pi, group, local in boxes:
        shelf = next((s for s in shelves if s[1] >= h and s[2] + w + GUTTER <= width and h * 1.6 + 3 >= s[1]), None)
        if shelf is None:
            shelf = [bottom, h, GUTTER]
            shelves.append(shelf)
            bottom += h + GUTTER
        placed.append((shelf[2], shelf[0], pi, group, local))
        for gi, faces in borrowed.get(chart, ((),))[0]:
            guests.append((gi, faces, shelf[2] + w / 2, shelf[0] + h / 2))
        shelf[2] += w + GUTTER
    height = math.ceil(bottom / 4) * 4
    out = [[None] * len(faces) for _, faces in pieces]
    for x, y, pi, group, local in placed:
        faces = pieces[pi][1]
        for f in group:
            out[pi][f] = [((x + 0.5 + local[i][0]) / width, (y + 0.5 + local[i][1]) / height) for i in faces[f]]
    for pi, group, x, y in guests:
        for f in group:
            out[pi][f] = [(x / width, y / height)] * len(pieces[pi][1][f])
    return out, (width, height)
