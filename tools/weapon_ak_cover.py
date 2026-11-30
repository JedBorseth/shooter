"""Models the AK pattern's stamped dust cover in Blender, replacing the
source pack's (a soft, lumpy sculpt whose ribs read as waves once the cover
fills the bottom of the aimed picture). Imported by tools/build_weapons.py
(`AK_COVER["model"]`), which runs it on the imported source before the
cover gets its own UVs and maps, for the AK-47, KR-12 and LSW-6 alike.

An AKM-style ribbed cover, one stamped sheet about 0.9 mm thick:

- its section: straight sides that sit in the receiver's rails, a 45 degree
  shoulder step, and the raised round-topped centre the bolt runs under;
- three transverse ribs pressed out across the raised centre, fading out
  at the shoulder;
- a stiffening bead pressed along each side;
- the rear end bent down at about 50 degrees, with a rectangular window the
  recoil spring guide's rear tab (the button that releases the cover)
  stands through;
- the front end a cut edge that butts against the rear sight block.

Source space (metres, the pack's own: -Y toward the muzzle, +Z up, centred
on x = 0). The section and the rib, bead and bend positions follow the
pack's cover, measured, so the parts round it still fit.
"""

from __future__ import annotations

import bmesh
import bpy
import numpy as np
from mathutils import Vector

# The pack's cover section at mid-length (x >= 0, from the bottom of the
# side up to the top centre).
SECTION = [
    (0.0206, 0.0947), (0.0207, 0.0975), (0.0210, 0.0990), (0.0210, 0.1077), (0.0207, 0.1099),
    (0.0198, 0.1116), (0.0181, 0.1131), (0.0160, 0.1150), (0.0146, 0.1168), (0.0139, 0.1189),
    (0.0134, 0.1210), (0.0130, 0.1229), (0.0127, 0.1245), (0.0122, 0.1260), (0.0114, 0.1275),
    (0.0104, 0.1288), (0.0091, 0.1300), (0.0076, 0.1310), (0.0058, 0.1319), (0.0039, 0.1325),
    (0.0020, 0.1329), (0.0, 0.1330),
]
# Where the cover runs (y, front to rear).
FRONT = -0.2312
REAR = 0.0285
# The ribs: centres along y, half width at the base, height. Pressed ribs
# have a rounded crown and flanks that run out into the sheet.
RIBS = (-0.2000, -0.1280, -0.0600)
RIB_HALF = 0.0040
RIB_HEIGHT = 0.0013
# Ribs fade out over this band of height, at the shoulder.
RIB_FADE = (0.1150, 0.1185)
# The side bead: z centre and half height, how far it stands out, and the
# y range it runs over (its ends rounded over BEAD_END).
BEAD_Z = (0.1021, 0.0026)
BEAD_OUT = 0.0007
BEAD_Y = (-0.1780, 0.0030)
BEAD_END = 0.006
# The rear bend: the plane the top bends down onto (its height at BEND_AT
# and its fall per metre of y), and the bend's radius as a smooth minimum.
BEND_AT = (0.0120, 0.1176)
BEND_FALL = 1.2
BEND_SOFT = 0.0022
# The guide's tab window in the bent-down rear: half width, and its y range.
WINDOW_X = 0.0047
WINDOW_Y = (0.0105, 0.0172)
GAP = 0.00045
TAB_PROUD = 0.0032
TAB_BEVEL = 0.0009
SHEET = 0.0009
# Pieces of the pack's own cover are dropped: its islands inside this box
# (y from, to, z above, |x| under) with this many faces (the cover's outer
# and inner skins), or behind `SOURCE_REAR_OF` and reaching above `TALL`
# (the guide's tab). The rear sight block's back faces (y -0.2313 to
# -0.2271) and small hidden plates under the cover stay.
SOURCE_BOX = (-0.2316, 0.040, 0.0895, 0.0222)
# Nothing above the cover's top (its ribs' crowns) is the cover's: the
# rear sight's slider stands just above it.
SOURCE_TOP = 0.1350
SOURCE_MIN_FACES = 100
SOURCE_REAR_OF = -0.2260
SOURCE_TALL = 0.1
# Face attribute marking the modelled faces (build_weapons paints them
# from the finish alone: there is no pack art under them).
MODELLED = "modelled"


def _resample(points, step) -> np.ndarray:
    """The polyline `points` with extra points so no span is longer than
    `step(midpoint)`, smoothed once (an average that keeps the ends)."""
    pts = np.asarray(points, np.float64)
    out = [pts[0]]
    for a, b in zip(pts[:-1], pts[1:]):
        n = max(1, int(np.ceil(np.linalg.norm(b - a) / step(0.5 * (a + b)))))
        for k in range(1, n + 1):
            out.append(a + (b - a) * k / n)
    out = np.asarray(out)
    smooth = out.copy()
    smooth[1:-1] = 0.25 * out[:-2] + 0.5 * out[1:-1] + 0.25 * out[2:]
    return smooth


def _column_step(p) -> float:
    """Finer where the section bends or the bead stands, coarse on the
    straight sides."""
    z = p[1]
    if abs(z - BEAD_Z[0]) < BEAD_Z[1] * 1.3:
        return 0.0009
    if z < 0.1075:
        return 0.004
    return 0.0016


def _half_section() -> np.ndarray:
    """x >= 0 half of the section, bottom to top, with a column exactly at
    the tab window's half width (the window's sides fall on grid lines)."""
    pts = _resample(SECTION, _column_step)
    # Snap the top point nearest the window edge onto it.
    top = pts[:, 1] > 0.128
    idx = np.where(top)[0]
    k = idx[np.argmin(np.abs(pts[idx, 0] - WINDOW_X))]
    pts[k, 0] = WINDOW_X
    return pts


def _normals(section: np.ndarray) -> np.ndarray:
    """Outward normals of the full section (x from -max to +max)."""
    t = np.gradient(section, axis=0)
    n = np.stack([t[:, 1], -t[:, 0]], axis=1)
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    # Outward: away from the cover's inside (x = 0, z = 0.1).
    centre = np.array([0.0, 0.105])
    flip = ((section - centre) * n).sum(axis=1) < 0
    n[flip] *= -1.0
    return n


def _smoothstep(lo, hi, x):
    t = np.clip((x - lo) / (hi - lo), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _rib(y: float) -> float:
    """Rib height at `y`: a pressed rib's rounded crown and run-out."""
    h = 0.0
    for c in RIBS:
        d = abs(y - c) / RIB_HALF
        if d < 1.0:
            # A pressed rib: a rounded crown on steep flanks.
            h = max(h, RIB_HEIGHT * (0.5 + 0.5 * np.cos(np.pi * d)) ** 0.55)
    return h


def _bead_along(y: float) -> float:
    y0, y1 = BEAD_Y
    return float(_smoothstep(y0, y0 + BEAD_END, y) * (1.0 - _smoothstep(y1 - BEAD_END, y1, y)))


def _rows() -> list[float]:
    """The cover's rings along y: dense over the ribs, the bead's ends, the
    bend and the window, sparse where the section runs straight."""
    ys = {FRONT, FRONT + 0.0008, REAR}
    for c in RIBS:
        for d in np.linspace(-1.0, 1.0, 9):
            ys.add(c + d * RIB_HALF * 1.05)
    for y0 in BEAD_Y:
        for d in np.linspace(-BEAD_END, BEAD_END, 5):
            ys.add(y0 + d)
    # The bend (dense round its crease) and the sloped rear.
    for y in np.arange(-0.0050, 0.0070, 0.0012):
        ys.add(float(y))
    for y in np.arange(0.0070, REAR, 0.0025):
        ys.add(float(y))
    ys.update(WINDOW_Y)
    ys = sorted(y for y in ys if FRONT <= y <= REAR)
    out = [ys[0]]
    for y in ys[1:]:
        if y - out[-1] > 0.0006:
            out.append(y)
    # The window edges must be rows exactly.
    for w in WINDOW_Y:
        k = int(np.argmin([abs(y - w) for y in out]))
        out[k] = w
    return out


def _bend(y: float) -> float:
    return BEND_AT[1] - BEND_FALL * (y - BEND_AT[0])


def _smin(a: np.ndarray, b: float, k: float) -> np.ndarray:
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b * (1.0 - h) + a * h - k * h * (1.0 - h)


def cover_mesh() -> bpy.types.Object:
    half = _half_section()
    section = np.concatenate([half * [1.0, 1.0], (half * [-1.0, 1.0])[::-1][1:]])
    # Order: +x side bottom -> top centre -> -x side bottom.
    normals = _normals(section)
    rows = _rows()
    bm = bmesh.new()
    grid = []
    for y in rows:
        rib = _rib(y)
        bead = _bead_along(y)
        ring = []
        for (x, z), (nx, nz) in zip(section, normals):
            fade = _smoothstep(RIB_FADE[0], RIB_FADE[1], z)
            push = rib * fade
            d = abs(z - BEAD_Z[0]) / BEAD_Z[1]
            if d < 1.0 and abs(x) > 0.0195:
                push += BEAD_OUT * bead * (0.5 + 0.5 * np.cos(np.pi * d))
            px, pz = x + nx * push, z + nz * push
            pz = float(_smin(np.array(pz), _bend(y), BEND_SOFT))
            ring.append(bm.verts.new((px, y, pz)))
        grid.append(ring)
    n = len(section)
    window = []
    for i in range(len(rows) - 1):
        for j in range(n - 1):
            ym = 0.5 * (rows[i] + rows[i + 1])
            xm = 0.5 * (section[j][0] + section[j + 1][0])
            face = bm.faces.new((grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j]))
            if WINDOW_Y[0] < ym < WINDOW_Y[1] and abs(xm) < WINDOW_X:
                window.append(face)
    bmesh.ops.delete(bm, geom=window, context="FACES_ONLY")
    # The rear end closes down to the receiver: a cap from the last ring.
    last = grid[-1]
    bottom = [bm.verts.new((v.co.x, REAR, section[0][1])) for v in last]
    for j in range(n - 1):
        if (last[j].co - bottom[j].co).length > 1e-5 or (last[j + 1].co - bottom[j + 1].co).length > 1e-5:
            try:
                bm.faces.new((last[j], bottom[j], bottom[j + 1], last[j + 1]))
            except ValueError:
                pass
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # Make the faces point out (away from the inside of the receiver).
    for f in bm.faces:
        c = f.calc_center_median()
        if (f.normal.x * c.x + f.normal.z * (c.z - 0.105)) < 0 and f.normal.y < 0.9:
            f.normal_flip()
    bm.normal_update()
    # Sheet thickness on the edges the eye can see: the front cut and the
    # window. (The sides end inside the receiver's rails.)
    front_edges = [e for e in bm.edges if e.is_boundary and all(abs(v.co.y - FRONT) < 1e-6 for v in e.verts)]
    window_edges = [e for e in bm.edges if e.is_boundary and all(
        WINDOW_Y[0] - 1e-6 <= v.co.y <= WINDOW_Y[1] + 1e-6 and abs(v.co.x) <= WINDOW_X + 1e-6 for v in e.verts)]
    for edges in (front_edges, window_edges):
        if not edges:
            continue
        verts = {v for e in edges for v in e.verts}
        normal = {v: v.normal.copy() for v in verts}
        out = bmesh.ops.extrude_edge_only(bm, edges=edges)
        made = [g for g in out["geom"] if isinstance(g, bmesh.types.BMVert)]
        for v in made:
            src = min(verts, key=lambda s: (s.co - v.co).length)
            v.co -= normal[src] * SHEET
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        c = f.calc_center_median()
        if abs(c.y - FRONT) < SHEET * 2 and abs(f.normal.y) > 0.5 and f.normal.y > 0:
            f.normal_flip()
    mesh = bpy.data.meshes.new("AkCover")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("AkCover", mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def tab() -> bpy.types.Object:
    """The recoil spring guide's rear tab, standing through the window: a
    block square to the bent-down rear, its outer edges rounded."""
    y0, y1 = WINDOW_Y
    yc = 0.5 * (y0 + y1)
    zc = _bend(yc)
    # The bend's normal (in y, z) and its direction up the slope.
    nrm = Vector((0.0, BEND_FALL, 1.0)).normalized()
    up = Vector((0.0, -1.0, BEND_FALL)).normalized()
    half_up = 0.5 * (y1 - y0) * np.sqrt(1.0 + BEND_FALL ** 2) - GAP
    half_x = WINDOW_X - GAP
    bm = bmesh.new()
    corners = []
    for s in (-SHEET * 2.0, TAB_PROUD):
        for a in (-1, 1):
            for b in (-1, 1):
                p = Vector((a * half_x, yc, zc)) + up * (b * half_up) + nrm * s
                corners.append(bm.verts.new(p))
    bmesh.ops.convex_hull(bm, input=corners)
    mesh = bpy.data.meshes.new("AkCoverTab")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("AkCoverTab", mesh)
    bpy.context.scene.collection.objects.link(obj)
    mod = obj.modifiers.new("Bevel", "BEVEL")
    mod.width = TAB_BEVEL
    mod.segments = 3
    mod.limit_method = "ANGLE"
    with bpy.context.temp_override(object=obj, active_object=obj):
        bpy.ops.object.modifier_apply(modifier=mod.name)
    return obj


def _drop_source(obj):
    """Deletes the pack's cover pieces (`SOURCE_BOX`)."""
    y0, y1, z0, x_max = SOURCE_BOX
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    world = obj.matrix_world
    # Bone-less pieces are the optic rail that sits on the cover: kept.
    names = {g.index: g.name for g in obj.vertex_groups}
    loose = [not v.groups or names[max(v.groups, key=lambda g: g.weight).group] == "<none>"
             for v in obj.data.vertices]
    seen, doomed = set(), []
    for start in bm.verts:
        if start.index in seen:
            continue
        stack, piece = [start], []
        seen.add(start.index)
        while stack:
            v = stack.pop()
            piece.append(v)
            for e in v.link_edges:
                o = e.other_vert(v)
                if o.index not in seen:
                    seen.add(o.index)
                    stack.append(o)
        co = np.array([(world @ v.co)[:] for v in piece])
        inside = (co[:, 1].min() >= y0 and co[:, 1].max() <= y1 and co[:, 2].min() >= z0
                  and co[:, 2].max() <= SOURCE_TOP and np.abs(co[:, 0]).max() <= x_max)
        faces = {f for v in piece for f in v.link_faces}
        if any(loose[v.index] for v in piece):
            continue
        if inside and (len(faces) >= SOURCE_MIN_FACES or (co[:, 1].min() > SOURCE_REAR_OF and co[:, 2].max() > SOURCE_TALL)):
            doomed.extend(piece)
    bmesh.ops.delete(bm, geom=doomed, context="VERTS")
    bm.to_mesh(obj.data)
    bm.free()
    return len(doomed)


def apply(obj, group: str = "ANCHOR"):
    """Replaces the source's dust cover in `obj` (the joined source mesh,
    its parts as vertex groups, in source space under its own transform)
    with the modelled one, in vertex group `group`. Marks the modelled
    faces (`MODELLED`)."""
    dropped = _drop_source(obj)
    parts = [cover_mesh(), tab()]
    inverse = obj.matrix_world.inverted()
    material = obj.data.materials[0]
    uv_name = obj.data.uv_layers.active.name
    if MODELLED not in obj.data.attributes:
        obj.data.attributes.new(MODELLED, "INT", "FACE")
    for p in parts:
        p.data.transform(inverse)
        tm = bmesh.new()
        tm.from_mesh(p.data)
        bmesh.ops.triangulate(tm, faces=[f for f in tm.faces if len(f.verts) > 4])
        tm.to_mesh(p.data)
        tm.free()
        for poly in p.data.polygons:
            poly.use_smooth = True
        p.data.set_sharp_from_angle(angle=np.radians(50.0))
        p.data.materials.clear()
        p.data.materials.append(material)
        if not p.data.uv_layers:
            p.data.uv_layers.new(name=uv_name)
        attr = p.data.attributes.new(MODELLED, "INT", "FACE")
        attr.data.foreach_set("value", [1] * len(p.data.polygons))
        g = p.vertex_groups.new(name=group)
        g.add([v.index for v in p.data.vertices], 1.0, "REPLACE")
        p.matrix_world = obj.matrix_world
    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.join()
    joined = bpy.context.view_layer.objects.active
    print(f"  ak cover: dropped {dropped} source verts, modelled cover joined", flush=True)
    return joined
