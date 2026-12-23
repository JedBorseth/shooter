"""Bakes one piece of tools/build_quay_rubble.py. Runs inside Blender, which
that tool starts; its argument is the piece as JSON."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import bpy
import numpy as np

SPEC = json.loads(sys.argv[sys.argv.index("--") + 1])
NAME, SIZE, OUT = SPEC["name"], SPEC["size"], Path(SPEC["out"])


def add(name, verts, faces, masks=None):
    data = bpy.data.meshes.new(name)
    data.from_pydata(verts.tolist(), [], faces.tolist())
    data.validate()
    layer = data.attributes.new("masks", "FLOAT_COLOR", "POINT")
    if masks is None:
        masks = np.tile((0.0, 0.0, 1.0), (len(verts), 1))
    layer.data.foreach_set("color", np.c_[masks, np.ones(len(verts))].astype(np.float32).ravel())
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    return obj


def only(*objects):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[-1]


def join(objects, name):
    only(*objects)
    if len(objects) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    obj.name = name
    return obj


def surface():
    """The scans by mask: cast, broken, granite, rust, laid on from all sides."""
    material = bpy.data.materials.new("fine")
    material.use_nodes = True
    nodes, links = material.node_tree.nodes, material.node_tree.links
    shader = nodes["Principled BSDF"]
    where = nodes.new("ShaderNodeTexCoord").outputs["Object"]
    masks = nodes.new("ShaderNodeAttribute")
    masks.attribute_name = "masks"
    split = nodes.new("ShaderNodeSeparateColor")
    links.new(masks.outputs["Color"], split.inputs[0])

    def scan(path, metres, colour=True):
        scale = nodes.new("ShaderNodeMapping")
        scale.inputs["Scale"].default_value = (1 / metres,) * 3
        links.new(where, scale.inputs[0])
        node = nodes.new("ShaderNodeTexImage")
        node.image = bpy.data.images.load(str(path), check_existing=True)
        node.image.colorspace_settings.name = "sRGB" if colour else "Non-Color"
        node.projection, node.projection_blend = "BOX", 0.3
        links.new(scale.outputs[0], node.inputs[0])
        return node.outputs["Color"]

    def mix(a, b, factor):
        node = nodes.new("ShaderNodeMix")
        node.data_type = "RGBA"
        links.new(factor, node.inputs[0])
        for value, socket in ((a, node.inputs[6]), (b, node.inputs[7])):
            if isinstance(value, tuple):
                socket.default_value = value
            else:
                links.new(value, socket)
        return node.outputs[2]

    textures, stones = Path(SPEC["textures"]), Path(SPEC["aggregate"])
    broken, granite, rust = split.outputs[0], split.outputs[1], split.outputs[2]
    colour = mix(scan(textures / "concrete_cast/albedo.jpg", 2.71), scan(stones / "grey_1k.png", 1.4), broken)
    stone = scan(stones / "granite.png", 1.66)
    if SPEC["rock"]:
        # Lichen in patches, most of it on what faces the sky.
        up = nodes.new("ShaderNodeSeparateXYZ")
        links.new(nodes.new("ShaderNodeNewGeometry").outputs["Normal"], up.inputs[0])
        patches = nodes.new("ShaderNodeTexNoise")
        patches.inputs["Scale"].default_value, patches.inputs["Detail"].default_value = 2.2, 6.0
        links.new(where, patches.inputs["Vector"])
        gather = nodes.new("ShaderNodeMath")
        gather.operation = "MULTIPLY_ADD"
        gather.inputs[1].default_value = 0.13
        links.new(up.outputs["Z"], gather.inputs[0])
        links.new(patches.outputs[0], gather.inputs[2])
        edge = nodes.new("ShaderNodeMapRange")
        edge.inputs["From Min"].default_value, edge.inputs["From Max"].default_value = 0.56, 0.68
        links.new(gather.outputs[0], edge.inputs[0])
        stone = mix(scan(textures / "rock/albedo.jpg", 2.7), scan(textures / "rock_lichen/albedo.jpg", 3.0), edge.outputs[0])
    colour = mix(colour, stone, granite)
    dull = nodes.new("ShaderNodeHueSaturation")
    dull.inputs["Saturation"].default_value, dull.inputs["Value"].default_value = 0.8, 0.72
    links.new(scan(textures / "rust/albedo.jpg", 0.7), dull.inputs["Color"])
    colour = mix(colour, dull.outputs[0], rust)
    links.new(colour, shader.inputs["Base Color"])
    rough = mix((0.84,) * 3 + (1,), (0.93,) * 3 + (1,), broken)
    rough = mix(rough, (0.78,) * 3 + (1,), granite)
    links.new(mix(rough, (0.88,) * 3 + (1,), rust), shader.inputs["Roughness"])
    height = mix((0.5, 0.5, 0.5, 1), scan(stones / "height_1k.jpg", 1.4, False), broken)
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 0.02
    links.new(height, bump.inputs["Height"])
    grain = nodes.new("ShaderNodeBump")
    grain.inputs["Distance"].default_value = 0.05 if SPEC["rock"] else 0.006
    links.new(colour, grain.inputs["Height"])
    links.new(bump.outputs[0], grain.inputs["Normal"])
    links.new(grain.outputs[0], shader.inputs["Normal"])
    return material


def bake(fine, coarse, kind, name, colour=False, samples=4, size=SIZE, **options):
    image = bpy.data.images.new(name, size, size, float_buffer=not colour)
    image.colorspace_settings.name = "sRGB" if colour else "Non-Color"
    node = coarse.data.materials[0].node_tree.nodes["target"]
    node.image = image
    bpy.context.scene.cycles.samples = samples
    only(fine, coarse)
    bpy.ops.object.bake(type=kind, use_selected_to_active=True, cage_extrusion=0.03, max_ray_distance=0.08,
                        margin=12, **options)
    pixels = np.empty(size * size * 4, np.float32)
    image.pixels.foreach_get(pixels)
    return pixels.reshape(size, size, 4)[..., :3].copy()


def save(pixels, name):
    size = len(pixels)
    image = bpy.data.images.new(name, size, size)
    image.colorspace_settings.name = "Non-Color"
    image.pixels.foreach_set(np.concatenate([np.clip(pixels, 0, 1), np.ones((size, size, 1))], 2).astype(np.float32).ravel())
    image.file_format = "JPEG"
    image.save(filepath=str(OUT / name), quality=92)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    data = np.load(SPEC["source"])
    count = lambda kind: sum(k.startswith(kind) and k.endswith("_v") for k in data.files)  # noqa: E731
    solids = [add(f"part{i}", data[f"part{i}_v"], data[f"part{i}_f"], data[f"part{i}_m"]) for i in range(count("part"))]
    rods = [add(f"rod{i}", data[f"rod{i}_v"], data[f"rod{i}_f"]) for i in range(count("rod"))]
    rod_tris = sum(len(o.data.polygons) for o in rods)
    areas = [len(o.data.polygons) for o in solids]
    coarse_parts = []
    for obj, area in zip(solids, areas):
        low = obj.copy()
        low.data = obj.data.copy()
        bpy.context.collection.objects.link(low)
        modifier = low.modifiers.new("Decimate", "DECIMATE")
        # Small chunks need more triangles for their size than big ones.
        share = area**0.7 / sum(a**0.7 for a in areas)
        modifier.ratio = min(1.0, (SPEC["tris"] - rod_tris) * share / area)
        only(low)
        bpy.ops.object.modifier_apply(modifier=modifier.name)
        coarse_parts.append(low)
    for rod in rods:
        low = rod.copy()
        low.data = rod.data.copy()
        bpy.context.collection.objects.link(low)
        coarse_parts.append(low)
    fine, coarse = join(solids + rods, "fine"), join(coarse_parts, NAME)
    only(fine)
    bpy.ops.object.shade_smooth()
    fine.data.materials.clear()
    fine.data.materials.append(surface())
    only(coarse)
    bpy.ops.object.shade_smooth_by_angle(angle=1.0)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.004, area_weight=0.3)
    bpy.ops.object.mode_set(mode="OBJECT")
    material = bpy.data.materials.new("quay_rubble")
    material.use_nodes = True
    target = material.node_tree.nodes.new("ShaderNodeTexImage")
    target.name = "target"
    material.node_tree.nodes.active = target
    coarse.data.materials.clear()
    coarse.data.materials.append(material)
    # The cut mesh lies in the fine one's surface: keep it out of the light.
    for ray in ("camera", "diffuse", "glossy", "shadow", "transmission"):
        setattr(coarse, f"visible_{ray}", False)
    OUT.mkdir(parents=True, exist_ok=True)
    colour = bake(fine, coarse, "DIFFUSE", "colour", colour=True, pass_filter={"COLOR"})
    save(colour, f"{NAME}_diff.jpg")
    save(bake(fine, coarse, "NORMAL", "normal"), f"{NAME}_nor_gl.jpg")
    rough = bake(fine, coarse, "ROUGHNESS", "rough", samples=1, size=1024)
    occlusion = bake(fine, coarse, "AO", "occlusion", samples=16, size=1024)
    save(np.dstack([occlusion[..., 0], rough[..., 0], np.zeros((1024, 1024))]), f"{NAME}_arm.jpg")
    # Origin at the ground, centred on the piece.
    xyz = np.empty(len(coarse.data.vertices) * 3, np.float32)
    coarse.data.vertices.foreach_get("co", xyz)
    xyz = xyz.reshape(-1, 3)
    low, high = xyz.min(0), xyz.max(0)
    xyz -= ((low[0] + high[0]) / 2, (low[1] + high[1]) / 2, 0.0 if SPEC["rock"] else low[2])
    coarse.data.vertices.foreach_set("co", xyz.ravel())
    coarse.data.update()
    coarse.data.attributes.remove(coarse.data.attributes["masks"])
    material.node_tree.nodes.remove(target)
    only(coarse)
    path = OUT / f"{NAME}.gltf"
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLTF_SEPARATE", export_yup=True, export_tangents=True,
                              use_selection=True)
    gltf = json.loads(path.read_text())
    gltf["images"] = [{"mimeType": "image/jpeg", "name": f"{NAME}_{k}", "uri": f"{NAME}_{k}.jpg"} for k in ("diff", "nor_gl", "arm")]
    gltf["samplers"] = [{"magFilter": 9729, "minFilter": 9987}]
    gltf["textures"] = [{"sampler": 0, "source": i} for i in range(3)]
    gltf["materials"] = [{"name": "quay_rubble", "normalTexture": {"index": 1}, "occlusionTexture": {"index": 2},
                          "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicRoughnessTexture": {"index": 2}}}]
    path.write_text(json.dumps(gltf, indent=2))
    size = [round(float(v), 2) for v in high - low]
    print(f"{NAME}: {len(fine.data.polygons)} -> {len(coarse.data.polygons)} triangles, {size} m, "
          f"mean colour {colour[colour.sum(2) > 0].mean():.2f} sRGB", flush=True)


main()
