"""Build Playland's own props: carousel horses, bumper cars, food carts, prizes, arcade machines, and
the rest of what stands in an amusement park. Runs inside Blender:

    blender -b --python tools/build_park_props.py -- rides
    blender -b --python tools/build_park_props.py -- --sheet OUT.png rides [piece ...]

A batch is a module of tools/park_props/ with `fill(kit, want)`, which models each piece it is asked for
from the parts of tools/lived_in/shapes.py in the looks of tools/park_props/palette.py and adds it with
`kit.piece(name, parts, clones)`; prints (labels, screens, signs) are drawn by the batch's own
`prints(folder)` with Pillow. A batch bakes onto one 2K atlas, one set of textures and one material, into
godot/assets/props/playland/ (tools/lived_in/bake.py). --sheet only models the batch, or the pieces
named, and renders them side by side, in a few seconds. List every piece in tools/prop_library.py
(`_park`), and credit new scans in godot/assets/CREDITS.md. Needs Blender 4.2+ and Pillow.
"""

from __future__ import annotations

import importlib
import math
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lived_in import bake, looks, shapes  # noqa: E402
from lived_in import prints as pictures  # noqa: E402

bake.OUT = bake.REPO / "godot/assets/props/playland"


def sheet(kit, out):
    """Every piece in a row on a grey floor, 1.8 m posts between the rows, in plain daylight."""
    scene, x, y, deep = bpy.context.scene, 0.0, 0.0, 0.0
    widest = max(6.0, 1.3 * math.sqrt(sum((shapes.bounds(p["parts"])[1] - shapes.bounds(p["parts"])[0])[:2].prod() for p in kit.pieces.values() if p["parts"])) * 1.6)
    for piece in kit.pieces.values():
        if not piece["parts"]:
            continue
        lo, hi = shapes.bounds(piece["parts"])
        if x and x + hi[0] - lo[0] > widest:
            x, y, deep = 0.0, y + deep + 0.5, 0.0
        for part in piece["parts"]:
            shapes.move(part, (x - lo[0], y - lo[1], 0))
            part.hide_render = False
        x, deep = x + hi[0] - lo[0] + 0.4, max(deep, hi[1] - lo[1])
    size, far = widest, y + deep
    bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, -0.002))
    floor = bpy.data.materials.new("floor")
    floor.use_nodes = True
    floor.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.16, 0.16, 0.17, 1)
    bpy.context.object.data.materials.append(floor)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.4, far / 2, 0.9), scale=(0.06, 0.06, 1.8))
    sun = bpy.data.lights.new("sun", "SUN")
    sun.energy, sun.angle = 2.2, 0.05
    lamp = bpy.data.objects.new("sun", sun)
    lamp.rotation_euler = (0.75, 0.15, 0.6)
    scene.collection.objects.link(lamp)
    scene.world = bpy.data.worlds.new("sky")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.3, 0.38, 0.5, 1)
    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    scene.collection.objects.link(camera)
    camera.data.type, scene.camera = "ORTHO", camera
    tilt = math.radians(62)
    camera.data.ortho_scale = max(size + 1.2, (far * math.cos(tilt) + 2.4) * 16 / 9)
    centre = (size / 2 - 0.2, far / 2, 0.8)
    camera.rotation_euler = (tilt, 0, 0)
    camera.location = (centre[0], centre[1] - 30 * math.sin(tilt), centre[2] + 30 * math.cos(tilt))
    scene.render.engine, scene.cycles.samples, scene.cycles.use_denoising = "CYCLES", 24, False
    scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
    scene.view_settings.view_transform = "Standard"
    scene.render.filepath = str(Path(out).resolve())
    bpy.ops.render.render(write_still=True)


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = args[1] if args[:1] == ["--sheet"] else None
    batch, *names = args[2:] if out else args
    module = importlib.import_module(f"park_props.{batch}")
    looks.PRINTS = looks.CACHE / "park_prints"
    looks.PRINTS.mkdir(parents=True, exist_ok=True)
    pictures.OUT = looks.PRINTS
    if hasattr(module, "prints"):
        module.prints(looks.PRINTS)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    looks._made.clear()
    bake.CLOSE.update(getattr(module, "CLOSE", {}))
    kit = bake.Kit(f"park_{batch}")
    module.fill(kit, (lambda n: not names or n in names or n.startswith("_")) if out else (lambda n: True))
    if out:
        sheet(kit, out)
    else:
        kit.bake()
        kit.export()


main()
