"""Models the M4A1's folding rear sight in Blender, replacing the source
pack's (a blocky leaf on a slab, its knobs loose boxes). Imported by
tools/build_weapons.py (the M4's `rebuild` step), which runs it on the
imported source before the source is split into parts.

A folding backup sight of the common pattern on a flat-top upper:

- a clamp base on the rail with a recoil lug, its cross bolt and nut, and
  a recess the leaf folds into;
- two protective ears round the leaf, each with a lightening window;
- a windage drum on the right with grip flutes and a detent plate;
- the leaf on its hinge pin: a 4.6 mm close-range aperture in a raised
  ring (the aimed picture's ghost ring), its edges broken.

Source space (metres, the pack's: +Y toward the muzzle, +Z up), the
aperture's centre at the spec's rear sight point. Its faces join the source
mesh in the source's own groups, so `split` makes the leaf the `RearSight`
node (pivot at the hinge) and the rest part of `Body`: base and ears in
"Sight", the drum in "Switch1".
"""

from __future__ import annotations

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

from weapon_m870 import rounded
from weapon_shapes import bevel, box, cut, grooves, lathe, side_profile

# The flat-top rail's top under the sight, the aperture's centre (y, z) and
# the line's offset to the left, and the leaf's hinge.
RAIL_TOP = 0.0512
APERTURE = (-0.0693, 0.0774)
SIGHT_X = -0.00079
HINGE = (-0.0693, 0.0565)
APERTURE_R = 0.0023
# The groups the source's sight is made of: these faces are replaced.
SOURCE_GROUPS = ("Sight", "Sight_2", "Switch1", "Switch2")


def _x(obj, dx: float):
    obj.data.transform(Matrix.Translation((dx, 0.0, 0.0)))
    return obj


def base() -> tuple[list, list]:
    """The clamp base, the cross bolt and its nut; and the two ears, which
    stand on the leaf's hinge block and fold flat with it under an optic
    (standing, they would sit in a red dot's window)."""
    y0, y1 = -0.0885, -0.0490
    top = RAIL_TOP + 0.0095
    body = side_profile("SightBase", rounded([
        (y0, RAIL_TOP - 0.0045, 0.0), (y1, RAIL_TOP - 0.0045, 0.0), (y1, RAIL_TOP + 0.004, 0.003),
        (y1 - 0.012, top, 0.006), (y0 + 0.003, top, 0.002), (y0, top - 0.003, 0.002),
    ], 0.0, steps=4), -0.0118, 0.0118)
    bevel(body, 0.0009, 2)
    # The rail's own slot the base straddles, the recess the leaf folds
    # into, and the windows in the ears below.
    channel = box("Channel", (-0.0106, y0 - 0.01, RAIL_TOP - 0.006), (0.0106, y1 + 0.01, RAIL_TOP + 0.0002))
    recess = box("Recess", (-0.0068, -0.0745, top - 0.0035), (0.0068, -0.0505, top + 0.01))
    bevel(recess, 0.0006, 1)
    body = cut(body, [channel, recess])
    parts = [body]
    ears = []
    for side in (-1.0, 1.0):
        x0, x1 = sorted((side * 0.0080, side * 0.0115))
        ear = side_profile(f"Ear{side}", rounded([
            # Thin as the leaf's frame, centred on the hinge, so folded they lie
            # flat along the base.
            (HINGE[0] - 0.0045, top - 0.002, 0.0), (HINGE[0] + 0.0045, top - 0.002, 0.0),
            (HINGE[0] + 0.0030, APERTURE[1] + 0.0045, 0.002), (HINGE[0] - 0.0030, APERTURE[1] + 0.0045, 0.002),
        ], 0.0, steps=5), x0, x1)
        bevel(ear, 0.0006, 2)
        window = box(f"Window{side}", (x0 - 0.002, HINGE[0] - 0.0022, top + 0.0045), (x1 + 0.002, HINGE[0] + 0.0022, top + 0.0105))
        bevel(window, 0.0012, 3)
        ears.append(cut(ear, [window]))
    # The cross bolt: a slotted head on the left, a hex nut on the right.
    head = lathe("BoltHead", [(-0.0128, 0.0), (-0.0128, 0.0032), (-0.0116, 0.0032), (-0.0116, 0.0)], 20, "X",
                 (0.0, -0.0560, RAIL_TOP - 0.0012))
    slot = box("BoltSlot", (-0.0131, -0.0563 - 0.0025, RAIL_TOP - 0.0018), (-0.0124, -0.0563 + 0.0025, RAIL_TOP - 0.0006))
    head = cut(head, [slot])
    nut = lathe("BoltNut", [(0.0116, 0.0), (0.0116, 0.0036), (0.0130, 0.0036), (0.0130, 0.0)], 6, "X",
                (0.0, -0.0560, RAIL_TOP - 0.0012), turn=np.pi / 6)
    for p in (head, nut):
        bevel(p, 0.0003, 1)
        parts.append(p)
    return parts, ears


def drum() -> list:
    """The windage drum on the right, fluted for the thumb."""
    at = (0.0, -0.0790, RAIL_TOP + 0.0060)
    knob = lathe("Windage", [(0.0116, 0.0), (0.0116, 0.0052), (0.0168, 0.0052), (0.0174, 0.0044), (0.0174, 0.0)],
                 32, "X", at)
    bevel(knob, 0.0003, 1)
    flutes = []
    for k in range(12):
        f = box(f"Flute{k}", (0.0122, -0.0006, 0.0049), (0.0180, 0.0006, 0.0060))
        f.data.transform(Matrix.Translation(at) @ Matrix.Rotation(2.0 * np.pi * k / 12, 4, "X"))
        flutes.append(f)
    return [cut(knob, flutes)]


def leaf() -> list:
    """The leaf on its hinge: a plate with a rounded top, its aperture in a
    raised ring on both faces."""
    y = APERTURE[0]
    t = 0.0014
    bm_outline = rounded([(-0.0060, HINGE[1], 0.0), (0.0060, HINGE[1], 0.0), (0.0060, APERTURE[1] + 0.0042, 0.004),
                          (-0.0060, APERTURE[1] + 0.0042, 0.004)], 0.0, steps=6)
    # An outline in (x, z), extruded along the gun.
    bm = bmesh.new()
    front = [bm.verts.new((x + SIGHT_X, y - t, z)) for x, z in bm_outline]
    back = [bm.verts.new((x + SIGHT_X, y + t, z)) for x, z in bm_outline]
    n = len(bm_outline)
    for k in range(n):
        j = (k + 1) % n
        bm.faces.new((front[k], front[j], back[j], back[k]))
    bm.faces.new(tuple(reversed(front)))
    bm.faces.new(tuple(back))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("Leaf")
    bm.to_mesh(mesh)
    bm.free()
    plate = bpy.data.objects.new("Leaf", mesh)
    bpy.context.scene.collection.objects.link(plate)
    bevel(plate, 0.0004, 2)
    ring = lathe("ApertureRing", [(y - t - 0.0010, APERTURE_R + 0.0002), (y - t - 0.0010, 0.0046),
                                  (y + t + 0.0010, 0.0046), (y + t + 0.0010, APERTURE_R + 0.0002)],
                 40, "Y", (SIGHT_X, 0.0, APERTURE[1]))
    bevel(ring, 0.0004, 2)
    hole = lathe("Aperture", [(y - 0.01, 0.0), (y - 0.01, APERTURE_R), (y + 0.01, APERTURE_R), (y + 0.01, 0.0)],
                 40, "Y", (SIGHT_X, 0.0, APERTURE[1]))
    plate = cut(plate, [hole])
    hinge = lathe("Hinge", [(-0.0068, 0.0), (-0.0068, 0.0021), (0.0068, 0.0021), (0.0068, 0.0)], 20, "X",
                  (SIGHT_X, HINGE[0], HINGE[1]))
    bevel(hinge, 0.0003, 1)
    # Serrations across the leaf's back above the ring, against glare.
    plate = cut(plate, grooves("LeafSerr", 3, (SIGHT_X, y - t, APERTURE[1] - 0.0062), (0.0, 0.0, -0.0012),
                               (0.010, 0.0006, 0.0005)))
    return [plate, ring, hinge]


def apply(obj):
    """Replaces the source's rear sight in `obj` (the joined source mesh,
    its parts as vertex groups) with the modelled one."""
    groups = {g.name: g.index for g in obj.vertex_groups}
    drop = {groups[g] for g in SOURCE_GROUPS if g in groups}
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    deform = bm.verts.layers.deform.verify()
    doomed = [v for v in bm.verts if any(k in drop for k in v[deform].keys())]
    bmesh.ops.delete(bm, geom=doomed, context="VERTS")
    bm.to_mesh(obj.data)
    bm.free()
    fixed, ears = base()
    made = {"Sight": fixed, "Switch1": drum(), "Sight_2": leaf() + ears}
    material = obj.data.materials[0]
    uv_name = obj.data.uv_layers.active.name
    parts = []
    for group, objs in made.items():
        for p in objs:
            # Triangles only: the glTF export computes tangents, and the
            # source mesh is all triangles and quads.
            tm = bmesh.new()
            tm.from_mesh(p.data)
            bmesh.ops.triangulate(tm, faces=[f for f in tm.faces if len(f.verts) > 4])
            tm.to_mesh(p.data)
            tm.free()
            for poly in p.data.polygons:
                poly.use_smooth = True
            p.data.set_sharp_from_angle(angle=np.radians(40.0))
            p.data.materials.clear()
            p.data.materials.append(material)
            if not p.data.uv_layers:
                p.data.uv_layers.new(name=uv_name)
            g = p.vertex_groups.new(name=group)
            g.add([v.index for v in p.data.vertices], 1.0, "REPLACE")
            parts.append(p)
    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.join()
    return bpy.context.view_layer.objects.active
