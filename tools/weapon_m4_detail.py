"""Adds the M4A1 lower receiver's small parts to the source pack's mesh,
which models the receivers as smooth shells with none of them: the pins
that hold the action together, the bolt catch and the magazine release.
Imported by tools/build_weapons.py (the M4's `detail` step), which runs it
on the imported source after the rear sight is rebuilt and before the
source is split into parts; `weapon_finish` then paints them like the rest
of the gun (phosphated steel).

On an AR-15-pattern lower:

- the front pivot pin, at the magazine well's front, and the rear takedown pin
  behind the selector, both with a broad domed head on the left and a
  detent end on the right;
- the hammer and trigger pins over the trigger, their ends flush but for a
  slight dome;
- the bolt catch on the left over the magazine well's back: a paddle with a
  grip ribs on its lower half, standing out of a raised boss;
- the magazine release on the right, ahead of the trigger guard: a round
  checkered button inside a raised fence.

Source space (metres, the pack's: +Y toward the muzzle, +Z up). Each part
is seated on the receiver's side, found by a ray from outside at its
(y, z), so it follows the pack's surface.
"""

from __future__ import annotations

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

from weapon_m870 import rounded
from weapon_shapes import box, cut, grooves, lathe, side_profile

# Pins: (name, y, z, head radius left, head radius right).
PINS = [
    ("PivotPin", 0.1005, -0.001, 0.0034, 0.0024),
    ("TakedownPin", -0.094, 0.0, 0.0034, 0.0024),
    ("HammerPin", -0.035, -0.0125, 0.0021, 0.0021),
    ("TriggerPin", -0.015, -0.0195, 0.0021, 0.0021),
]
# Bolt catch (left): the paddle's outline in (y, z) and its pivot boss.
BOLT_CATCH = [(0.000, 0.004, 0.0015), (0.015, 0.004, 0.0015), (0.016, -0.004, 0.002), (0.012, -0.013, 0.003),
              (0.002, -0.013, 0.003), (-0.001, -0.004, 0.002)]
BOLT_CATCH_BOSS = (0.0075, 0.0005, 0.0045)
# Magazine release (right): centre (y, z), button radius, fence radius.
MAG_RELEASE = (0.0085, -0.0135, 0.0042, 0.0064)
# Every part's group: zoned as steel by the M4's finish rules.
GROUP = "Pins"


def _surface(obj, y: float, z: float, side: float) -> float | None:
    """The x of the receiver's side at (y, z), from a ray coming in from
    `side` (+1 right, -1 left), or None if the ray misses near the centre."""
    hit, location, _normal, _index = obj.ray_cast(Vector((side * 0.08, y, z)), Vector((-side, 0.0, 0.0)))
    if not hit or abs(location.x) > 0.022 or np.sign(location.x) != side:
        return None
    return location.x


def _along_x(p, side: float):
    """Turns a part built pointing +Y (a lathe) to point out of the side."""
    p.data.transform(Matrix.Rotation(-side * np.pi / 2, 4, "Z"))
    return p


def _pin(name: str, y: float, z: float, x: float, side: float, radius: float, dome: bool) -> object:
    """A pin's end on the side at x: a domed head (the takedown pins'
    left ends) or a flush end with a slight dome and a ring round it."""
    proud = 0.0012 if dome else 0.0004
    loop = [(-0.0015, 0.0), (-0.0015, radius), (proud * 0.45, radius), (proud * 0.85, radius * 0.82),
            (proud, radius * 0.5), (proud, 0.0)]
    head = lathe(name, loop, 24, "Y")
    _along_x(head, side)
    head.data.transform(Matrix.Translation((x, y, z)))
    return head


def _bolt_catch(x: float) -> list:
    paddle = side_profile("BoltCatch", rounded(BOLT_CATCH, 0.0, steps=3), x - 0.0024, x + 0.0004)
    paddle = cut(paddle, grooves("BoltCatchRib", 4, (x - 0.0026, 0.007, -0.006), (0.0, 0.0, -0.0018),
                                 (0.0012, 0.012, 0.0007)))
    y, z, r = BOLT_CATCH_BOSS
    boss = lathe("BoltCatchBoss", [(-0.001, 0.0), (-0.001, r), (0.0018, r), (0.0026, r * 0.8), (0.0026, 0.0)],
                 24, "Y")
    _along_x(boss, -1.0)
    boss.data.transform(Matrix.Translation((x, y, z)))
    return [paddle, boss]


def _mag_release(x: float) -> list:
    y, z, r, fence = MAG_RELEASE
    # The fence: a raised ring round the button, open at its rear.
    ring = lathe("MagFence", [(-0.001, r + 0.0006), (-0.001, fence), (0.0022, fence), (0.0026, fence - 0.0006),
                              (0.0026, r + 0.0006)], 32, "Y")
    _along_x(ring, 1.0)
    ring.data.transform(Matrix.Translation((x, y, z)))
    ring = cut(ring, [box("MagFenceOpen", (x - 0.002, y - fence - 0.002, z - r * 0.7),
                          (x + 0.006, y - r * 0.4, z + r * 0.7))])
    button = lathe("MagButton", [(-0.001, 0.0), (-0.001, r), (0.0028, r), (0.0034, r * 0.85), (0.0034, 0.0)],
                   32, "Y")
    _along_x(button, 1.0)
    button.data.transform(Matrix.Translation((x, y, z)))
    # Checkering across its face.
    cutters = []
    for k in range(-3, 4):
        for angle in (np.pi / 4, -np.pi / 4):
            g = box(f"MagCheck{k}{angle:.1f}", (x + 0.0029, y - 0.0003 + k * 0.0012, z - r - 0.001),
                    (x + 0.0040, y + 0.0003 + k * 0.0012, z + r + 0.001))
            g.data.transform(Matrix.Translation((x, y, z)) @ Matrix.Rotation(angle, 4, "X")
                             @ Matrix.Translation((-x, -y, -z)))
            cutters.append(g)
    button = cut(button, cutters)
    return [ring, button]


def apply(obj):
    """Adds the parts to `obj` (the joined source mesh, its parts as vertex
    groups) in the group `GROUP`."""
    made = []
    for name, y, z, r_left, r_right in PINS:
        for side, radius in ((-1.0, r_left), (1.0, r_right)):
            x = _surface(obj, y, z, side)
            if x is None:
                print(f"[weapon_m4_detail] {name}: no receiver side at y={y} z={z} side={side}")
                continue
            made.append(_pin(f"{name}{side:+.0f}", y, z, x, side, radius, dome=side < 0 and r_left > 0.003))
    left = _surface(obj, BOLT_CATCH_BOSS[0], BOLT_CATCH_BOSS[1], -1.0)
    if left is not None:
        made += _bolt_catch(left)
    else:
        print("[weapon_m4_detail] bolt catch: no receiver side")
    right = _surface(obj, MAG_RELEASE[0], MAG_RELEASE[1], 1.0)
    if right is not None:
        made += _mag_release(right)
    else:
        print("[weapon_m4_detail] magazine release: no receiver side")
    material = obj.data.materials[0]
    uv_name = obj.data.uv_layers.active.name
    for p in made:
        tm = bmesh.new()
        tm.from_mesh(p.data)
        bmesh.ops.triangulate(tm, faces=[f for f in tm.faces if len(f.verts) > 4])
        bmesh.ops.recalc_face_normals(tm, faces=tm.faces)
        tm.to_mesh(p.data)
        tm.free()
        for poly in p.data.polygons:
            poly.use_smooth = True
        p.data.set_sharp_from_angle(angle=np.radians(40.0))
        p.data.materials.clear()
        p.data.materials.append(material)
        if not p.data.uv_layers:
            p.data.uv_layers.new(name=uv_name)
        g = p.vertex_groups.new(name=GROUP)
        g.add([v.index for v in p.data.vertices], 1.0, "REPLACE")
    bpy.ops.object.select_all(action="DESELECT")
    for p in made:
        p.select_set(True)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.join()
    print(f"[weapon_m4_detail] added {len(made)} parts")
    return bpy.context.view_layer.objects.active
