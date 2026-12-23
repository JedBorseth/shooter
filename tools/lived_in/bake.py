"""Bakes the lived-in pieces of a kit onto one atlas and writes their glTFs
(tools/build_lived_in.py). Runs inside Blender.

A kit's modelled parts keep their scans on their own `src` UVs; every part gets
islands on the shared `atlas` layer, and Cycles bakes colour, relief (tangent
space, OpenGL) and occlusion/roughness/metal there. Ropes and nets are not
baked: they repeat along their own small tiling sheets (tools/lived_in/strips.py)
and carry their shade in the vertex colours."""

from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from lived_in import looks, shapes

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "godot/assets/props/harbour_life"
GAP = 8.0


# How near people come to a piece, so how sharp it must be next to the rest.
CLOSE = {
    "bottles_row": 1.7, "mug_and_plate": 1.6, "kettle": 1.4, "framed_pictures": 1.6, "books_row": 1.7, "ledger_open": 1.8, "newspaper_stack": 1.9, "_ale": 1.6, "_stout": 1.6,
    "_pot": 0.9, "oilskin_coats": 0.9, "fender_tyre_chain": 0.8, "wood_chair_a": 0.95,
    "oil_lantern": 1.9, "candle_bottle": 2.3, "ashtray": 2.4, "cards_and_coins": 2.6, "dartboard_case": 1.3, "tea_urn": 1.2, "chart_table": 1.0, "bucket_mop": 1.1, "coal_scuttle": 1.1,
    "filing_cabinet": 0.85, "settle_bench": 0.85, "curtains_pair": 0.8, "cloth_table": 0.9, "_wellingtons": 1.3, "pigeonhole_rack": 0.9,
    "gull_standing": 1.6, "gull_perched": 1.6, "life_ring_board": 1.15, "bicycle_leaning": 1.2, "tarp_over_pile": 0.72, "washing_line": 0.85, "sack_pile": 0.8, "_cart_box": 1.35, "chain_heap": 0.9,
}


class Kit:
    def __init__(self, name, size=2048, samples=16):
        self.name, self.size, self.samples = name, size, samples
        self.pieces: dict[str, dict] = {}

    def piece(self, name, parts=(), clones=()):
        """Adds a prop. `clones` are other pieces of the kit set down again:
        (name, at, turn, tint) with `turn` in degrees about z, or (x, y, z), and
        `tint` a dye for all of it, or {material: dye}."""
        self.pieces[name] = {"parts": list(parts), "clones": list(clones), "at": (0.0, 0.0, 0.0)}
        for part in parts:
            attribute = part.data.attributes.new("piece", "INT", "FACE")
            attribute.data.foreach_set("value", np.full(len(part.data.polygons), len(self.pieces) - 1, np.int32))
            part.hide_render = True
        print(f"[lived_in] {name}: {sum(shapes.triangles(p) for p in parts)} triangles of its own", flush=True)

    def bake(self, preview=False):
        solid, shared = [], []
        for i, (name, piece) in enumerate(self.pieces.items()):
            unseen(name, piece["parts"])
            for part in piece["parts"]:
                part["weight"] = part.get("weight", 1.0) * CLOSE.get(name, 1.0)
            piece["at"] = ((i % 8) * GAP, (i // 8) * GAP, 0.0)
            for part in piece["parts"]:
                shapes.move(part, piece["at"])
                part.hide_render = False
                material = part.data.materials[0].name if part.data.materials else ""
                if material in looks.SHARED:
                    shared.append(part)
                else:
                    unwrap(part)
                    solid.append(part)
        self.solid, self.shared = None, None
        for part in shared:
            part.hide_render = part.data.materials[0].name in ("net", "glass")
        if solid:
            self.solid = shapes.join(solid)
            pack(self.solid, 2.5 / self.size)
            used = area(self.solid.data, "atlas") / 1.0
            metres = sum(p.area for p in self.solid.data.polygons)
            print(f"[lived_in] {self.name}: {metres:.1f} m2, {used:.0%} of the atlas, "
                  f"{self.size * math.sqrt(used / metres):.0f} px/m", flush=True)
            render_maps(self.solid, self.name, 768 if preview else self.size, 4 if preview else self.samples)
        if shared:
            self.shared = shapes.join(shared)
            shade(self.shared)

    def export(self):
        OUT.mkdir(parents=True, exist_ok=True)
        materials(self.name)
        own = {}
        for i, (name, piece) in enumerate(self.pieces.items()):
            own[name] = [s for obj in (self.solid, self.shared) if obj for s in surfaces(obj, i, piece["at"], self.name)]

        def whole(name):
            """The surfaces of a piece and, one or more deep, of its clones."""
            found = list(own[name])
            for other, at, turn, tint in self.pieces[name]["clones"]:
                turn = (0, 0, turn) if isinstance(turn, (int, float)) else turn
                found += [moved(s, at, turn, tint) for s in whole(other)]
            return found

        for name in self.pieces:
            if not name.startswith("_"):  # a part other pieces are made of
                write(name, whole(name))


def unseen(name, parts):
    """Drops the faces nobody can ever see: inside a joint, or flat against the
    wall or the ground a big piece never leaves. They cost room on the atlas."""
    solid = [q for q in parts if q.data.materials[0].name not in looks.SHARED and not q.data.materials[0].name.startswith(("cloth", "oilskin"))]
    if not solid:
        return
    verts, faces = [], []
    for part in solid:
        faces += [tuple(v + len(verts) for v in f.vertices) for f in part.data.polygons]
        verts += [tuple(co) for co in shapes.points(part)]
    tree = BVHTree.FromPolygons(verts, faces)
    lo, hi = shapes.bounds(parts)
    wall, heavy = lo[2] < -0.05 and hi[1] < 0.01, hi[2] > 0.6
    k = np.arange(40) + 0.5
    z, a = 1 - 2 * k / 40, k * 2.399963
    rays = [Vector(d) for d in np.stack([np.sqrt(1 - z * z) * np.cos(a), np.sqrt(1 - z * z) * np.sin(a), z], 1)]
    before = gone = 0
    for part in solid:
        mesh = bmesh.new()
        mesh.from_mesh(part.data)
        mesh.normal_update()
        drop = []
        for face in mesh.faces:
            n, middle = face.normal, face.calc_center_median()
            against = wall and n.y > 0.95 and middle.y > -0.004 or heavy and not wall and n.z < -0.95 and middle.z < 0.004
            if not against:
                spots = [middle] + [middle.lerp(v.co, 0.94) for v in face.verts] + across(face)
                against = not any(tree.ray_cast(at + n * 0.0006, d)[0] is None for at in spots for d in rays if d.dot(n) > 0.05)
            if against:
                drop.append(face)
        before, gone = before + len(mesh.faces), gone + len(drop)
        if drop and len(drop) < len(mesh.faces):
            bmesh.ops.delete(mesh, geom=drop, context="FACES")
            mesh.to_mesh(part.data)
        elif drop:  # keep the object, but as good as nothing of it
            bmesh.ops.delete(mesh, geom=drop[1:], context="FACES")
            mesh.to_mesh(part.data)
        mesh.free()
    if gone:
        print(f"[lived_in] {name}: {gone} of {before} faces are never seen", flush=True)


def across(face, step=0.04):
    """Points all over a face, no more than `step` metres apart."""
    out, corners = [], [v.co for v in face.verts]
    for b, c in zip(corners[1:-1], corners[2:]):
        a = corners[0]
        n = min(40, math.ceil(max((b - a).length, (c - a).length, (c - b).length) / step))
        out += [a + (b - a) * ((i + 0.33) / n) + (c - a) * ((j + 0.33) / n) for i in range(n) for j in range(n - i)] if n > 1 else []
    return out


def unwrap(part):
    mesh = part.data
    atlas = mesh.uv_layers.new(name="atlas")
    source = mesh.uv_layers["src"]  # after the new layer: adding one moves the others
    if part.get("smart"):
        mesh.uv_layers.active = atlas
        shapes.active(part)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(55), island_margin=0.0, correct_aspect=False, scale_to_bounds=False)
        bpy.ops.object.mode_set(mode="OBJECT")
        atlas = mesh.uv_layers["atlas"]
    else:
        uv = np.empty(len(mesh.loops) * 2, np.float32)
        source.data.foreach_get("uv", uv)
        atlas.data.foreach_set("uv", uv)
    surface = sum(p.area for p in mesh.polygons)
    scale = part.get("weight", 1.0) * math.sqrt(surface / max(area(mesh, "atlas"), 1e-9))
    uv = np.empty(len(mesh.loops) * 2, np.float32)
    atlas.data.foreach_get("uv", uv)
    atlas.data.foreach_set("uv", uv * scale)


def area(mesh, layer):
    mesh.calc_loop_triangles()
    tri = np.empty(len(mesh.loop_triangles) * 3, np.int32)
    mesh.loop_triangles.foreach_get("loops", tri)
    uv = np.empty(len(mesh.loops) * 2, np.float32)
    mesh.uv_layers[layer].data.foreach_get("uv", uv)
    a, b, c = np.moveaxis(uv.reshape(-1, 2)[tri.reshape(-1, 3)], 1, 0)
    u, v = b - a, c - a
    return float(np.abs(u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]).sum() / 2)


def pack(obj, margin):
    mesh = obj.data
    mesh.uv_layers.active = mesh.uv_layers["atlas"]
    mesh.uv_layers["src"].active_render = True
    shapes.active(obj)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, rotate_method="ANY", scale=True, merge_overlap=False, margin_method="FRACTION",
                            margin=margin, shape_method="CONCAVE")
    bpy.ops.object.mode_set(mode="OBJECT")


def cycles(samples):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    # On the CPU unless asked: a distribution's Blender first compiles its GPU
    # kernels for five minutes, and a card busy with a game runs out of memory.
    scene.cycles.device = "CPU"
    if os.environ.get("LIVED_IN_GPU"):
        devices = bpy.context.preferences.addons["cycles"].preferences
        devices.compute_device_type = "CUDA"
        devices.get_devices()
        for device in devices.devices:
            device.use = device.type == "CUDA"
        scene.cycles.device = "GPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = False
    scene.cycles.use_adaptive_sampling = False
    scene.render.bake.use_selected_to_active = False
    scene.render.bake.use_clear = True
    scene.render.bake.margin = 8
    scene.render.bake.margin_type = "EXTEND"


def passes(material, kind):
    """Shows the look's colour or its occlusion/roughness/metal as plain light,
    or its own shader for the relief."""
    tree = material.node_tree
    out = next(n for n in tree.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output)
    shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    if kind == "nor_gl":
        tree.links.new(shader.outputs[0], out.inputs[0])
        return

    def feed(name, to):
        socket = shader.inputs[name]
        if socket.is_linked:
            tree.links.new(socket.links[0].from_socket, to)
        else:
            value = socket.default_value
            to.default_value = value

    light = tree.nodes.new("ShaderNodeEmission")
    if kind == "diff":
        feed("Base Color", light.inputs[0])
    else:
        combine = tree.nodes.new("ShaderNodeCombineColor")
        occlusion = tree.nodes.new("ShaderNodeAmbientOcclusion")
        occlusion.inputs["Distance"].default_value = 0.25
        occlusion.samples = 8
        tree.links.new(occlusion.outputs["AO"], combine.inputs[0])
        feed("Roughness", combine.inputs[1])
        feed("Metallic", combine.inputs[2])
        tree.links.new(combine.outputs[0], light.inputs[0])
    tree.links.new(light.outputs[0], out.inputs[0])


def render_maps(obj, name, size, samples):
    cycles(samples)
    shapes.active(obj)
    OUT.mkdir(parents=True, exist_ok=True)
    for kind in ("diff", "arm", "nor_gl"):
        image = bpy.data.images.new(f"{name}_{kind}", size, size, alpha=False)
        image.colorspace_settings.name = "sRGB" if kind == "diff" else "Non-Color"
        if kind == "nor_gl":
            image.generated_color = (0.5, 0.5, 1, 1)
        for slot in obj.material_slots:
            passes(slot.material, kind)
            nodes = slot.material.node_tree.nodes
            target = nodes.new("ShaderNodeTexImage")
            target.image = image
            nodes.active = target
        if kind == "nor_gl":
            bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT")
        else:
            bpy.ops.object.bake(type="EMIT")
        pixels = np.empty(size * size * 4, np.float32)
        image.pixels.foreach_get(pixels)
        if pixels.reshape(-1, 4)[:, :3].std() < 0.01:
            raise SystemExit(f"{name}_{kind} came out blank: the graphics card ran out of memory? Try without LIVED_IN_GPU.")
        image.filepath_raw = str(OUT / f"{name}_{kind}.jpg")
        image.file_format = "JPEG"
        image.save(quality=93)
        print(f"[lived_in] baked {name}_{kind}", flush=True)


def shade(obj):
    """How deep each corner of a rope or net sits, into its vertex colours."""
    cycles(48)
    mesh = obj.data
    mesh.color_attributes.new("ao", "FLOAT_COLOR", "POINT")
    mesh.color_attributes.active_color = mesh.color_attributes["ao"]
    bpy.context.scene.world = bpy.context.scene.world or bpy.data.worlds.new("w")
    bpy.context.scene.world.light_settings.distance = 0.25
    shapes.active(obj)
    hidden = obj.hide_render
    obj.hide_render = False
    for slot in obj.material_slots:
        slot.material.use_nodes = True
    bpy.ops.object.bake(type="AO", target="VERTEX_COLORS")
    obj.hide_render = hidden
    ao = np.empty(len(mesh.vertices) * 4, np.float32)
    mesh.color_attributes["ao"].data.foreach_get("color", ao)
    ao = np.clip(ao.reshape(-1, 4)[:, 0], 0, 1)
    loops = np.empty(len(mesh.loops), np.int32)
    mesh.loops.foreach_get("vertex_index", loops)
    colour = np.empty(len(loops) * 4, np.float32)
    mesh.color_attributes["Col"].data.foreach_get("color", colour)
    colour = colour.reshape(-1, 4)
    colour[:, :3] *= (0.25 + 0.75 * np.minimum(ao * 1.25, 1.0) ** 1.2)[loops, None]
    mesh.color_attributes["Col"].data.foreach_set("color", colour.ravel())


def surfaces(obj, index, at, kit):
    """The triangles of piece `index`, by material: dicts of corner arrays."""
    mesh = obj.data
    if "tri" not in obj:
        shapes.apply(obj, "TRIANGULATE", keep_custom_normals=True) if False else None
        obj["tri"] = 1
    mesh.calc_loop_triangles()
    n = len(mesh.loop_triangles)
    loops, polys = np.empty(n * 3, np.int32), np.empty(n, np.int32)
    mesh.loop_triangles.foreach_get("loops", loops)
    mesh.loop_triangles.foreach_get("polygon_index", polys)
    owner = np.empty(len(mesh.polygons), np.int32)
    mesh.attributes["piece"].data.foreach_get("value", owner)
    slot = np.empty(len(mesh.polygons), np.int32)
    mesh.polygons.foreach_get("material_index", slot)
    verts = np.empty(len(mesh.loops), np.int32)
    mesh.loops.foreach_get("vertex_index", verts)
    co = shapes.points(obj)
    normal = np.empty(len(mesh.loops) * 3, np.float32)
    mesh.corner_normals.foreach_get("vector", normal)
    normal = normal.reshape(-1, 3)
    names = [s.material.name for s in obj.material_slots]
    names = [m if m in looks.SHARED else f"{kit}_cloth" if m.startswith(("cloth", "oilskin")) else kit for m in names]
    uvs = {}
    for layer in ("atlas", "src"):
        if layer in mesh.uv_layers:
            uvs[layer] = np.empty(len(mesh.loops) * 2, np.float32)
            mesh.uv_layers[layer].data.foreach_get("uv", uvs[layer])
            uvs[layer] = uvs[layer].reshape(-1, 2)
    colour = np.empty(len(mesh.loops) * 4, np.float32)
    mesh.color_attributes["Col"].data.foreach_get("color", colour)
    colour = colour.reshape(-1, 4)[:, :3]
    found = []
    for material in sorted(set(names)):
        slots = [i for i, m in enumerate(names) if m == material]
        keep = (owner[polys] == index) & np.isin(slot[polys], slots)
        if not keep.any():
            continue
        corner = loops.reshape(-1, 3)[keep].ravel()
        found.append({"material": material, "co": co[verts[corner]] - np.array(at, np.float32), "no": normal[corner],
                      "uv": uvs["src" if material in looks.SHARED else "atlas"][corner], "col": colour[corner]})
    return found


def moved(surface, at, turn, tint):
    from mathutils import Euler

    m = np.array(Euler([math.radians(a) for a in turn]).to_matrix(), np.float32)
    if isinstance(tint, dict):
        tint = tint.get(surface["material"], (1, 1, 1))
    return {**surface, "co": surface["co"] @ m.T + np.array(at, np.float32), "no": surface["no"] @ m.T,
            "col": surface["col"] * np.array(tint, np.float32)}


MATERIAL = """[gd_resource type="StandardMaterial3D" format=3]

{files}
[resource]
resource_name = "{name}"
vertex_color_use_as_albedo = true
{rest}"""
IMPORT_MODEL = """[remap]

importer="scene"
importer_version=1
type="PackedScene"

[params]

meshes/ensure_tangents=true
meshes/generate_lods=true
meshes/create_shadow_meshes=true
meshes/light_baking={bake}
meshes/lightmap_texel_size=0.1
import_script/path="res://tools/lived_in_import.gd"
"""
IMPORT_TEXTURE = """[remap]

importer="texture"
type="CompressedTexture2D"

[params]

compress/mode=2
compress/high_quality={bc7}
compress/normal_map={normal}
mipmaps/generate=true
process/fix_alpha_border=false
detect_3d/compress_to=0
"""
CUT = """transparency = 2
alpha_scissor_threshold = 0.4
alpha_antialiasing_mode = 1
alpha_antialiasing_edge = 0.3
"""


def once(path: Path, text: str) -> None:
    """Godot rewrites .import files and adds ids to them: only start them off."""
    if not path.exists():
        path.write_text(text)


def materials(kit) -> None:
    """The shared Godot materials (godot/tools/lived_in_import.gd puts them on)."""
    folder = f"res://assets/props/{OUT.name}/"

    def one(name, sheet, rest="", arm=True, end="jpg"):
        files = [f"{sheet}_diff.{end}", f"{sheet}_nor_gl.jpg"] + ([f"{sheet}_arm.jpg"] if arm else [])
        text = "".join(f'[ext_resource type="Texture2D" path="{folder}{f}" id="{i + 1}"]\n' for i, f in enumerate(files))
        lines = 'albedo_texture = ExtResource("1")\nnormal_enabled = true\nnormal_texture = ExtResource("2")\n'
        if arm:
            lines += ('metallic = 1.0\nmetallic_texture = ExtResource("3")\nmetallic_texture_channel = 2\n'
                      'roughness_texture = ExtResource("3")\nroughness_texture_channel = 1\n'
                      'ao_enabled = true\nao_texture = ExtResource("3")\nao_texture_channel = 0\n')
        else:
            lines += "roughness = 0.8\n"
        (OUT / f"{name}.tres").write_text(MATERIAL.format(files=text, name=name, rest=lines + rest))
        for f in files:
            once(OUT / f"{f}.import", IMPORT_TEXTURE.format(bc7="false", normal=int("_nor_gl" in f)))

    one(kit, kit)
    one(f"{kit}_cloth", kit, "cull_mode = 2\n")
    if (OUT / "rope_diff.jpg").exists():  # sets with ropes and nets (strips.write)
        one("rope", "rope")
        one("net", "net", CUT + "cull_mode = 2\n", arm=False, end="png")
        one("net_heap", "net", "cull_mode = 2\n", arm=False, end="png")
    (OUT / "glass.tres").write_text(
        '[gd_resource type="StandardMaterial3D" format=3]\n\n[resource]\nresource_name = "glass"\ntransparency = 1\n'
        "albedo_color = Color(0.72, 0.78, 0.76, 0.2)\nroughness = 0.05\nmetallic_specular = 0.7\n")


def write(name, found):
    """One mesh, a surface for each material, y up."""
    merged: dict[str, list] = {}
    for surface in found:
        merged.setdefault(surface["material"], []).append(surface)
    data = {"asset": {"version": "2.0", "generator": "tools/build_lived_in.py"}, "scene": 0, "scenes": [{"nodes": [0]}],
            "nodes": [{"mesh": 0, "name": name}], "meshes": [{"name": name, "primitives": []}], "accessors": [], "bufferViews": [],
            "materials": []}
    blob = bytearray()

    def store(array, kind, target, bounds=False):
        while len(blob) % 4:
            blob.append(0)
        data["bufferViews"].append({"buffer": 0, "byteOffset": len(blob), "byteLength": array.nbytes, "target": target})
        blob.extend(array.tobytes())
        component = {"float32": 5126, "uint32": 5125, "uint16": 5123}[array.dtype.name]
        accessor = {"bufferView": len(data["bufferViews"]) - 1, "componentType": component, "count": len(array), "type": kind}
        if bounds:
            accessor |= {"min": [float(v) for v in array.min(0)], "max": [float(v) for v in array.max(0)]}
        data["accessors"].append(accessor)
        return len(data["accessors"]) - 1

    total = 0
    for material in sorted(merged):
        parts = merged[material]
        whole = {k: np.concatenate([p[k] for p in parts]).astype(np.float32) for k in ("co", "no", "uv", "col")}
        co, no = (whole[k][:, [0, 2, 1]] * np.array([1, 1, -1], np.float32) for k in ("co", "no"))
        uv = whole["uv"] * np.array([1, -1], np.float32) + np.array([0, 1], np.float32)
        no /= np.maximum(np.linalg.norm(no, axis=1), 1e-6)[:, None]
        rows = np.concatenate([np.round(co, 5), np.round(no, 3), np.round(uv, 5), np.round(whole["col"], 3)], 1).astype(np.float32)
        rows, index = np.unique(rows + 0.0, axis=0, return_inverse=True)
        index = index.reshape(-1, 3)
        index = index[(index[:, 0] != index[:, 1]) & (index[:, 1] != index[:, 2]) & (index[:, 0] != index[:, 2])]
        total += len(index)
        no = rows[:, 3:6] / np.maximum(np.linalg.norm(rows[:, 3:6], axis=1), 1e-6)[:, None]
        attributes = {"POSITION": store(np.ascontiguousarray(rows[:, :3]), "VEC3", 34962, True),
                      "NORMAL": store(np.ascontiguousarray(no), "VEC3", 34962),
                      "TEXCOORD_0": store(np.ascontiguousarray(rows[:, 6:8]), "VEC2", 34962)}
        if np.abs(rows[:, 8:] - 1).max() > 0.004:
            attributes["COLOR_0"] = store(np.ascontiguousarray(rows[:, 8:]), "VEC3", 34962)
        kind = np.uint16 if len(rows) < 65535 else np.uint32
        data["materials"].append({"name": material})
        data["meshes"][0]["primitives"].append(
            {"attributes": attributes, "indices": store(index.astype(kind).ravel(), "SCALAR", 34963), "material": len(data["materials"]) - 1})
    data["buffers"] = [{"uri": f"{name}.bin", "byteLength": len(blob)}]
    (OUT / f"{name}.bin").write_bytes(blob)
    # Godot looks at the .gltf alone to see whether to import again, and a new
    # packing of the atlas changes only the .bin.
    data["asset"]["extras"] = {"bin_md5": hashlib.md5(blob).hexdigest()}
    (OUT / f"{name}.gltf").write_text(json.dumps(data, indent=1) + "\n")
    co = np.concatenate([s["co"] for s in found])
    size = co.max(0) - co.min(0)
    # Only what is big enough for 10 cm lightmap texels takes part in the bake.
    big = size.max() > 0.7 and not {"net", "rope"} & set(merged)
    once(OUT / f"{name}.gltf.import", IMPORT_MODEL.format(bake=2 if big else 0))
    print(f"[lived_in] {name}: {total} triangles, {len(merged)} surfaces, {size[0]:.2f} x {size[2]:.2f} x {size[1]:.2f} m", flush=True)
