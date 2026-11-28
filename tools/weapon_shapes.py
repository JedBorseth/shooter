"""Hard-surface modelling helpers for the weapon tools (run inside Blender):
solids of revolution, boxes, extruded side profiles, bevels, booleans, and
joining parts into one shaded, single-material object. Everything is in
metres in Blender view space: +Y toward the muzzle, +X right, +Z up.
Imported by tools/weapon_optics.py and tools/weapon_m870.py.
"""

from __future__ import annotations

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

# Edges sharper than this get a bevel, and shade hard.
BEVEL_ANGLE = 30.0
SHARP_ANGLE = 50.0

# The weapon tools build each model twice: the game mesh, and a high-detail
# mesh whose shape tools/weapon_finish.py bakes onto it (normals, occlusion,
# edge wear). `HIGH` is set while the high-detail one is built: lathes get
# HIGH_SEGMENTS times the sides (at least HIGH_MIN_SIDES), bevels round
# over HIGH_BEVEL_SEGMENTS segments, and `detail()` parts (screws, pins,
# serrations, engraved seams) are only made then. Both share every
# dimension, so the game mesh lies within a fraction of a millimetre of it.
HIGH = False
HIGH_SEGMENTS = 2
HIGH_MIN_SIDES = 48
HIGH_BEVEL_SEGMENTS = 5


def set_high(high: bool):
    global HIGH
    HIGH = high


def sides(segments: int) -> int:
    """`segments` round sides in the game mesh, more in the high one."""
    return max(segments * HIGH_SEGMENTS, HIGH_MIN_SIDES) if HIGH else segments


# Turns +Y (the axis things are built along) to each axis.
_AXES = {
    "Y": Matrix.Identity(4),
    "Z": Matrix.Rotation(np.pi / 2, 4, "X"),
    "X": Matrix.Rotation(-np.pi / 2, 4, "Z"),
}


def _link(name: str, bm) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return canonical(obj)


def lathe(name: str, loop, segments: int = 48, axis: str = "Y", at=(0.0, 0.0, 0.0), turn: float = 0.0):
    """A solid of revolution: `loop` is a closed outline of (along, radius)
    points round the +Y axis, then turned to point along `axis` and moved to
    `at`. `turn` rotates it about its own axis (to line up flats)."""
    segments = sides(segments)
    bm = bmesh.new()
    rings = []
    for y, r in loop:
        ring = []
        for i in range(segments):
            a = 2.0 * np.pi * i / segments + turn
            ring.append(bm.verts.new((r * np.sin(a), y, r * np.cos(a))))
        rings.append(ring)
    for k in range(len(rings)):
        a, b = rings[k], rings[(k + 1) % len(rings)]
        for i in range(segments):
            j = (i + 1) % segments
            quad = [a[i], b[i], b[j], a[j]]
            if len({v.co.to_tuple(9) for v in quad}) >= 3:
                bm.faces.new(quad)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    bmesh.ops.transform(bm, matrix=Matrix.Translation(at) @ _AXES[axis], verts=bm.verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _link(name, bm)


def box(name: str, lo, hi) -> bpy.types.Object:
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    lo, hi = Vector(lo), Vector(hi)
    bmesh.ops.scale(bm, vec=hi - lo, verts=bm.verts)
    bmesh.ops.translate(bm, vec=(lo + hi) * 0.5, verts=bm.verts)
    return _link(name, bm)


def side_profile(name: str, outline, x0: float, x1: float) -> bpy.types.Object:
    """An outline of (y, z) points extruded across from x0 to x1."""
    bm = bmesh.new()
    verts = [bm.verts.new((x0, y, z)) for y, z in outline]
    face = bm.faces.new(verts)
    ext = bmesh.ops.extrude_face_region(bm, geom=[face])
    moved = [e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=(x1 - x0, 0.0, 0.0), verts=moved)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _link(name, bm)


def bevel(obj, width: float, segments: int = 2):
    """Rounds the edges sharper than BEVEL_ANGLE, as machining does."""
    mod = obj.modifiers.new("Bevel", "BEVEL")
    mod.width = width
    mod.segments = max(segments, HIGH_BEVEL_SEGMENTS) if HIGH else segments
    mod.limit_method = "ANGLE"
    mod.angle_limit = np.radians(BEVEL_ANGLE)
    mod.harden_normals = False
    _apply(obj, mod)
    return canonical(obj)


def _apply(obj, mod):
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)


def boolean(obj, other, operation: str, overlapping: bool = False):
    """`overlapping`: `other` is several solids that may overlap each other
    (cutters joined into one object)."""
    mod = obj.modifiers.new("Boolean", "BOOLEAN")
    mod.operation = operation
    mod.solver = "EXACT"
    mod.use_self = overlapping
    mod.object = other
    _apply(obj, mod)
    bpy.data.objects.remove(other)
    canonical(obj)
    return obj


def _key(co) -> tuple:
    return tuple(round(c, 6) for c in co)


def canonical(obj):
    """Puts `obj`'s vertices and faces in an order that depends only on the
    geometry. BMesh operators (extrude, bevel, the exact boolean) hand back
    their new faces in an order that follows memory addresses, so the same
    mesh came out in a different order on each run, and that reshuffled
    everything built from it (UV islands, the decimated `World`, the baked
    maps): a rebuild changed models nobody touched. Every helper here ends
    with this. Vertices sort by
    position (then by their neighbours'), each face starts at its lowest
    vertex with its winding kept, and faces sort by their vertices. Keeps
    each face's material and smoothing and each vertex's groups."""
    mesh = obj.data
    verts = mesh.vertices
    neighbours = [[] for _ in verts]
    for e in mesh.edges:
        a, b = e.vertices
        neighbours[a].append(_key(verts[b].co))
        neighbours[b].append(_key(verts[a].co))
    order = sorted(range(len(verts)), key=lambda i: (_key(verts[i].co), sorted(neighbours[i])))
    new_index = {old: new for new, old in enumerate(order)}
    faces = []
    for poly in mesh.polygons:
        ring = [new_index[v] for v in poly.vertices]
        start = ring.index(min(ring))
        faces.append((ring[start:] + ring[:start], poly.material_index, poly.use_smooth))
    faces.sort(key=lambda f: f[0])
    weights = {g.index: g.name for g in obj.vertex_groups}
    groups = [[(weights[w.group], w.weight) for w in verts[i].groups] for i in order]
    coords = [verts[i].co.copy() for i in order]
    names = [g.name for g in obj.vertex_groups]
    mesh.clear_geometry()
    # Vertex groups live on the mesh, so clearing it drops them: put them
    # back in their order.
    for name in names:
        if obj.vertex_groups.get(name) is None:
            obj.vertex_groups.new(name=name)
    mesh.from_pydata(coords, [], [f[0] for f in faces])
    mesh.polygons.foreach_set("material_index", [f[1] for f in faces])
    mesh.polygons.foreach_set("use_smooth", [f[2] for f in faces])
    mesh.update()
    for i, entries in enumerate(groups):
        for name, weight in entries:
            obj.vertex_groups[name].add([i], weight, "REPLACE")
    return obj


def group(obj, name: str):
    """Puts every vertex of `obj` in the vertex group `name` (its finish)."""
    g = obj.vertex_groups.new(name=name)
    g.add([v.index for v in obj.data.vertices], 1.0, "REPLACE")
    return obj


def join(name: str, parts: list) -> bpy.types.Object:
    if HIGH:
        # Weighted normals suit hard surfaces only: on a lofted, organic
        # surface (a stock, a grip) faces of uneven size bend the normals
        # into streaks. Mark the vertices they may touch.
        for p in parts:
            if not p.get("organic"):
                g = p.vertex_groups.new(name="_hard")
                g.add([v.index for v in p.data.vertices], 1.0, "REPLACE")
    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    obj.name = name
    obj.data.name = name
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    bm.to_mesh(obj.data)
    bm.free()
    canonical(obj)
    for poly in obj.data.polygons:
        poly.use_smooth = True
    obj.data.set_sharp_from_angle(angle=np.radians(SHARP_ANGLE))
    if HIGH:
        hard = obj.vertex_groups.get("_hard")
        if hard is not None:
            weighted_normals(obj, "_hard")
            obj.vertex_groups.remove(obj.vertex_groups["_hard"])
    material = bpy.data.materials.get("Weapon") or bpy.data.materials.new("Weapon")
    obj.data.materials.clear()
    obj.data.materials.append(material)
    return obj


def ribs(name: str, count: int, radius: float, along: tuple, width: float, depth: float,
         axis: str, at) -> list:
    """Grip ribs round a cap: `count` small bars standing proud of a
    cylinder of `radius`, spanning `along` on its axis."""
    out = []
    for k in range(count):
        a = 2.0 * np.pi * k / count
        rib = box(f"{name}{k}", (-width / 2, along[0], radius - depth), (width / 2, along[1], radius + depth))
        rib.data.transform(Matrix.Translation(at) @ _AXES[axis] @ Matrix.Rotation(a, 4, "Y"))
        bevel(rib, 0.0002, 1)
        out.append(rib)
    return out


def transform(obj, matrix: Matrix):
    """Moves an object's mesh (not its origin)."""
    obj.data.transform(matrix)
    return obj


def decimated_copy(name: str, objects: list, ratio: float) -> bpy.types.Object:
    """Every object copied, merged, and decimated to `ratio` of its
    triangles (for other players' weapons)."""
    copies = []
    for obj in objects:
        copy = obj.copy()
        copy.data = obj.data.copy()
        copy.matrix_world = obj.matrix_world.copy()
        bpy.context.scene.collection.objects.link(copy)
        copies.append(copy)
    bpy.ops.object.select_all(action="DESELECT")
    for c in copies:
        c.select_set(True)
    bpy.context.view_layer.objects.active = copies[0]
    if len(copies) > 1:
        bpy.ops.object.join()
    merged = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    merged.name = name
    merged.data.name = name
    mod = merged.modifiers.new("Decimate", "DECIMATE")
    mod.ratio = ratio
    mod.use_collapse_triangulate = True
    _apply(merged, mod)
    return merged


def weighted_normals(obj, group: str = ""):
    """Shading normals weighted by face area: a big flat face keeps its own
    normal right up to the rounded edge beside it, instead of leaning toward
    it (the high-detail mesh's normals are what the game mesh's map shows)."""
    mod = obj.modifiers.new("Weighted", "WEIGHTED_NORMAL")
    mod.mode = "FACE_AREA"
    mod.weight = 100
    mod.keep_sharp = True
    mod.vertex_group = group
    _apply(obj, mod)
    return obj


def detail(make):
    """Parts only the high-detail mesh has: `make()` returns a list of
    them, called only while `HIGH` is set (an empty list otherwise)."""
    return make() if HIGH else []


def cut(obj, cutters: list):
    """Cuts every one of `cutters` out of `obj` in one boolean (grooves,
    serrations, seams, screw slots)."""
    if not cutters:
        return obj
    if len(cutters) > 1:
        bpy.ops.object.select_all(action="DESELECT")
        for c in cutters:
            c.select_set(True)
        bpy.context.view_layer.objects.active = cutters[0]
        bpy.ops.object.join()
        cutter = bpy.context.view_layer.objects.active
    else:
        cutter = cutters[0]
    return boolean(obj, cutter, "DIFFERENCE", overlapping=len(cutters) > 1)


def cut_detail(obj, make):
    """`cut(obj, make())`, only in the high-detail mesh."""
    return cut(obj, make()) if HIGH else obj


def screw(name: str, at, axis: str = "X", radius: float = 0.0022, proud: float = 0.0004,
          slot: str = "hex", turn: float = 0.0):
    """A screw or bolt head standing `proud` of a face at `at` whose outward
    normal is +`axis` (or -`axis` for a name ending in "-"): a low dome with
    a hex socket or a slot. `axis` is "X", "-X", "Y", "-Y", "Z" or "-Z"."""
    sign = -1.0 if axis.startswith("-") else 1.0
    ax = axis[-1]
    head = lathe(name, [(-0.0006, 0.0), (-0.0006, radius), (proud * 0.55, radius),
                        (proud * 0.9, radius * 0.8), (proud, radius * 0.45), (proud, 0.0)], 24, "Y")
    if slot == "hex":
        socket = lathe(name + "Socket", [(proud - 0.0008, 0.0), (proud - 0.0008, radius * 0.42),
                                         (proud + 0.001, radius * 0.42), (proud + 0.001, 0.0)], 6, "Y")
    else:
        socket = box(name + "Slot", (-radius * 1.2, proud - 0.0006, -radius * 0.14),
                     (radius * 1.2, proud + 0.001, radius * 0.14))
        socket.data.transform(Matrix.Rotation(turn, 4, "Y"))
    head = boolean(head, socket, "DIFFERENCE")
    # Built along +Y; turn it to face out along the axis.
    flip = Matrix.Rotation(np.pi, 4, "Z") if sign < 0 else Matrix.Identity(4)
    head.data.transform(Matrix.Translation(Vector(at)) @ _AXES[ax] @ flip)
    return canonical(head)


def pin(name: str, at, axis: str = "X", radius: float = 0.002, proud: float = 0.0003):
    """A pin's end, flush but for a slight dome and a ring round it."""
    sign = -1.0 if axis.startswith("-") else 1.0
    ax = axis[-1]
    head = lathe(name, [(-0.0006, 0.0), (-0.0006, radius), (proud * 0.4, radius), (proud, radius * 0.7),
                        (proud, 0.0)], 20, "Y")
    flip = Matrix.Rotation(np.pi, 4, "Z") if sign < 0 else Matrix.Identity(4)
    head.data.transform(Matrix.Translation(Vector(at)) @ _AXES[ax] @ flip)
    return canonical(head)


def grooves(name: str, count: int, start, step, size) -> list:
    """`count` box cutters of `size` (x, y, z), the first centred at
    `start`, each next one moved by `step`: serrations, ribs, vents."""
    out = []
    for k in range(count):
        c = Vector(start) + Vector(step) * k
        h = Vector(size) * 0.5
        out.append(box(f"{name}{k}", c - h, c + h))
    return out


def loft(name: str, rings: list, cap_start: bool = True, cap_end: bool = True, organic: bool = False):
    """A solid lofted through `rings`, each a list of the same number of
    (x, y, z) points round a section: a grip, a stock, a magazine body.
    `organic`: a freeform surface (a stock, a grip), shaded smooth in the
    high-detail twin without area weighting."""
    bm = bmesh.new()
    verts = [[bm.verts.new(p) for p in ring] for ring in rings]
    n = len(rings[0])
    for r0, r1 in zip(verts, verts[1:]):
        for k in range(n):
            j = (k + 1) % n
            bm.faces.new((r0[k], r0[j], r1[j], r1[k]))
    if cap_start:
        bm.faces.new(tuple(reversed(verts[0])))
    if cap_end:
        bm.faces.new(tuple(verts[-1]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = _link(name, bm)
    obj["organic"] = organic
    return obj


def superellipse(cx: float, cz: float, half_x: float, half_z: float, count: int, power: float = 3.0) -> list:
    """(x, z) points round a rounded rectangle (a superellipse), from +x
    anticlockwise seen from +y."""
    count = sides(count)
    out = []
    for k in range(count):
        a = 2.0 * np.pi * k / count
        c, s = np.cos(a), np.sin(a)
        out.append((cx + half_x * np.sign(c) * abs(c) ** (2.0 / power),
                    cz + half_z * np.sign(s) * abs(s) ** (2.0 / power)))
    return out
