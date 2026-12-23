"""Model the rubble decals and photograph them from straight above:

    blender -b --python tools/render_decal_rubble.py [-- name ...]

Writes 16-bit colour (linear, straight alpha) and height (0 to 1 is 0 to
10 cm) pictures to ~/.cache/shooter-textures/rubble_renders, which
tools/harbour_decals.py turns into the decals. Lumps are broken convex pieces,
half a brick at the largest, skinned with the CC0 Poly Haven scans that
tools/harbour_decals.py downloads (build any plaster decal first).
"""

import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Vector

CACHE = Path.home() / ".cache/shooter-textures"
OUT = CACHE / "rubble_renders"
SCAN = {"brick": ("rust_coarse_01", 2.2), "mortar": ("rough_plasterbrick_05", 1.5), "concrete": ("concrete_debris", 2.0),
        "render": ("cracked_concrete_wall", 1.0), "soot": ("burned_ground_01", 1.0)}
# Multiplies the scan, in linear colour.
TINT = {"brick": (0.60, 0.60, 0.62), "mortar": (0.62, 0.58, 0.52), "concrete": (0.44, 0.44, 0.44),
        "render": (0.40, 0.40, 0.385), "soot": (0.9, 0.9, 0.9)}
# name: size in metres, pixels, seed, lumps, kinds and weights, where they lie
SCENES = {
    "brick": ((2.4, 2.4), (2048, 2048), 3, 1500, (("brick", 6), ("mortar", 4), ("render", 1.5), ("soot", 0.7)), "heap"),
    "concrete": ((2.4, 2.0), (2048, 1706), 8, 1300, (("concrete", 6), ("mortar", 3), ("render", 2), ("brick", 0.5)), "drift"),
    "wall_foot": ((3.0, 1.0), (2048, 683), 5, 1500, (("render", 4), ("mortar", 4), ("brick", 3.5)), "foot"),
}


def material(kind):
    name, metres = SCAN[kind]
    mat = bpy.data.materials.new(kind)
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    nodes.clear()
    coord = nodes.new("ShaderNodeTexCoord")
    scale = nodes.new("ShaderNodeMapping")
    scale.inputs["Scale"].default_value = (1 / metres,) * 3
    shift = nodes.new("ShaderNodeObjectInfo")
    spread = nodes.new("ShaderNodeVectorMath")
    spread.operation = "SCALE"
    spread.inputs["Scale"].default_value = 7.3
    links.new(shift.outputs["Random"], spread.inputs[0])
    links.new(coord.outputs["Object"], scale.inputs["Vector"])
    links.new(spread.outputs["Vector"], scale.inputs["Location"])
    image = nodes.new("ShaderNodeTexImage")
    image.image = bpy.data.images.load(str(CACHE / "polyhaven" / f"{name}_diff_2k.jpg"))
    image.projection = "BOX"
    image.projection_blend = 0.2
    links.new(scale.outputs["Vector"], image.inputs["Vector"])
    tint = nodes.new("ShaderNodeVectorMath")
    tint.operation = "MULTIPLY"
    tint.inputs[1].default_value = TINT[kind]
    links.new(image.outputs["Color"], tint.inputs[0])
    tone = nodes.new("ShaderNodeMapRange")
    tone.inputs["To Min"].default_value, tone.inputs["To Max"].default_value = 0.55, 1.35
    links.new(shift.outputs["Random"], tone.inputs["Value"])
    shade = nodes.new("ShaderNodeVectorMath")
    shade.operation = "SCALE"
    links.new(tint.outputs["Vector"], shade.inputs[0])
    links.new(tone.outputs["Result"], shade.inputs["Scale"])
    # Height pass: world z, 0 to 10 cm.
    place = nodes.new("ShaderNodeNewGeometry")
    split = nodes.new("ShaderNodeSeparateXYZ")
    links.new(place.outputs["Position"], split.inputs["Vector"])
    tall = nodes.new("ShaderNodeMath")
    tall.operation = "MULTIPLY"
    tall.inputs[1].default_value = 10
    links.new(split.outputs["Z"], tall.inputs[0])
    glow = nodes.new("ShaderNodeEmission")
    out = nodes.new("ShaderNodeOutputMaterial")
    links.new(glow.outputs["Emission"], out.inputs["Surface"])
    return mat, (links, shade.outputs["Vector"], tall.outputs["Value"], glow.inputs["Color"])


def lump(kind, rng):
    """A broken piece about 1 across: a sliced box for brick, a shard for the rest."""
    mesh = bmesh.new()
    shape = {"brick": (1.0, 0.8, 0.55), "render": (1.0, 0.8, 0.22), "mortar": (1.0, 0.85, 0.6)}.get(kind, (1.0, 0.8, 0.5))
    bmesh.ops.create_cube(mesh, size=1.0)
    for v in mesh.verts:
        v.co = Vector((v.co.x * shape[0], v.co.y * shape[1], v.co.z * shape[2]))
    for _ in range(rng.randint(4, 8)):
        way = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 0.5))).normalized()
        cut = bmesh.ops.bisect_plane(mesh, geom=mesh.verts[:] + mesh.edges[:] + mesh.faces[:], plane_co=way * rng.uniform(0.22, 0.42),
                                     plane_no=way, clear_outer=True)
        rim = [e for e in cut["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
        if rim:
            bmesh.ops.edgenet_fill(mesh, edges=rim)
    bmesh.ops.triangulate(mesh, faces=mesh.faces[:])
    bmesh.ops.subdivide_edges(mesh, edges=mesh.edges[:], cuts=3, use_grid_fill=True)
    for v in mesh.verts:
        v.co += Vector([rng.gauss(0, 0.012) for _ in range(3)])
    data = bpy.data.meshes.new(kind)
    mesh.to_mesh(data)
    mesh.free()
    return data


def place(layout, size, rng):
    w, h = size
    while True:
        x, y = rng.uniform(-w / 2, w / 2), rng.uniform(-h / 2, h / 2)
        if layout == "heap":
            near = math.exp(-((x / (w * 0.24)) ** 2 + (y / (h * 0.24)) ** 2)) + 0.05
        elif layout == "drift":
            near = math.exp(-(((x + y * 0.5) / (w * 0.27)) ** 2 + ((y - x * 0.25) / (h * 0.2)) ** 2)) + 0.05
        else:
            out = h / 2 - y  # from the wall, at the top of the picture
            near = math.exp(-out / 0.20) * (0.35 + 0.65 * math.cos(x / w * math.pi) ** 0.6) + 0.02
        edge = min(w / 2 - abs(x), h / 2 + y if layout == "foot" else h / 2 - abs(y))
        if rng.random() < near and edge > 0.10:
            return x, y, near


def scene(name):
    size, pixels, seed, count, kinds, layout = SCENES[name]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rng = random.Random(seed)
    looks = {kind: material(kind) for kind, _ in kinds}
    shapes = {kind: [lump(kind, rng) for _ in range(14)] for kind, _ in kinds}
    for kind, meshes in shapes.items():
        for mesh in meshes:
            mesh.materials.append(looks[kind][0])
    collection = bpy.context.scene.collection
    for _ in range(count):
        kind = rng.choices([k for k, _ in kinds], [w for _, w in kinds])[0]
        x, y, near = place(layout, size, rng)
        across = min(0.125, 0.011 * (1 - rng.random()) ** (-1 / 1.25)) * (0.6 + 0.5 * min(1, near))
        piece = bpy.data.objects.new(kind, rng.choice(shapes[kind]))
        piece.scale = (across * rng.uniform(0.8, 1.3), across, across * rng.uniform(0.7, 1.0))
        flat = 0.25 if kind == "render" else 0.5
        piece.rotation_euler = Euler((rng.gauss(0, flat), rng.gauss(0, flat), rng.uniform(0, math.tau)))
        piece.location = (x, y, across * rng.uniform(0.05, 0.16) + 0.012 * min(1, near) * rng.random())
        collection.objects.link(piece)
    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = max(size)
    camera.location = (0, 0, 2)
    collection.objects.link(camera)
    render = bpy.context.scene.render
    bpy.context.scene.camera = camera
    render.engine = "CYCLES"
    bpy.context.scene.cycles.samples = 24
    bpy.context.scene.cycles.use_denoising = False
    bpy.context.scene.cycles.max_bounces = 0
    bpy.context.scene.cycles.transparent_max_bounces = 0
    render.resolution_x, render.resolution_y = pixels
    render.film_transparent = True
    render.image_settings.file_format = "PNG"
    render.image_settings.color_mode = "RGBA"
    render.image_settings.color_depth = "16"
    bpy.context.scene.view_settings.view_transform = "Raw"
    bpy.context.scene.sequencer_colorspace_settings.name = "Linear Rec.709"
    for channel in ("colour", "height"):
        for links, colour, tall, into in (look[1] for look in looks.values()):
            links.new(colour if channel == "colour" else tall, into)
        render.filepath = str(OUT / f"{name}_{channel}.png")
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    chosen = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    for each in chosen or SCENES:
        scene(each)
