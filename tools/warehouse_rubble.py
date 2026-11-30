"""Warehouse's rubble, modelled as broken concrete (runs in Blender 4.3+).

    blender -b --python tools/warehouse_rubble.py [-- scatter pile chunk]

The photo pass's rubble (build_warehouse_detail_props.py, cut in #422) was
flat-coloured, flat-shaded 20-sided icospheres: from a few metres they read
as low-poly gems. This rebuilds it from fractured chunks:

- Each chunk starts as a dense rounded box (a cube-ified sphere), is broken
  by four to seven fracture planes (everything past a plane is pushed onto
  it, so the breaks are flat-ish faces meeting at sharp, chipped arrises),
  then roughened: a broad warp so no two chunks share a silhouette, and a
  fine noise on the broken faces only, so the fractures are rough while the
  surviving cast faces stay smooth. Shading is smooth, split at the
  arrises.
- Materials are the repository's CC0 scans (concrete_stained, gravel,
  plaster, painted_metal; see godot/assets/CREDITS.md) with box UVs in
  world metres, tinted per kind: pale broken concrete, darker sooted
  concrete, foam insulation, ballast stones, and the foil facer. A vertex
  colour carries the wear: dust settled on the upper faces, soot and grime
  darkening the undersides and the hollows.

Outputs (godot/assets/props/warehouse_photo/):

- scatter: rubble_scatter.gltf, the debris thrown clear of a pile, the same
  five meshes (by name) as before, so tools/warehouse_rubble_apply.py can put
  them back into Warehouse's scatter multimeshes. Nothing stands above
  0.12 m, so feet never catch.
- pile: rubble_pile.gltf, the roofing that came down through the breach:
  the old pile's dust bed, deck offcuts and membrane, with its debris and
  ballast rebuilt as fractured chunks sitting on the bed.
- chunk: warehouse_apocalypse/charred_debris_chunk.gltf, the sooted lump
  scripts/warehouse_apocalypse.gd scatters round the fires (it was a
  42-vertex icosphere).
"""

from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "godot/assets/props/warehouse_photo"
TEXTURES = ROOT / "godot/assets/textures"
SOURCE_COMMIT = "a21b6259"

# name: (texture set, tint, roughness, metallic)
KINDS = {
    "Broken concrete": ("concrete_stained", (0.78, 0.76, 0.72), 0.92, 0.0),
    "Broken concrete dark": ("concrete_stained", (0.42, 0.4, 0.38), 0.95, 0.0),
    "Polyiso foam": ("plaster", (0.86, 0.74, 0.48), 0.9, 0.0),
    "Roof ballast": ("gravel", (0.7, 0.68, 0.64), 0.9, 0.0),
    "Foil facer": ("painted_metal", (0.8, 0.8, 0.78), 0.35, 0.8),
}


def log(*a):
    print("[rubble]", *a, flush=True)


# --- materials ---------------------------------------------------------------


def material(name: str) -> bpy.types.Material:
    mat = bpy.data.materials.get(name)
    if mat is not None:
        return mat
    tex_set, tint, rough, metal = KINDS[name]
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    img = nt.nodes.new("ShaderNodeTexImage")
    img.image = bpy.data.images.load(str(TEXTURES / tex_set / "albedo.jpg"), check_existing=True)
    vc = nt.nodes.new("ShaderNodeVertexColor")
    vc.layer_name = "Col"
    mul = nt.nodes.new("ShaderNodeMix")
    mul.data_type = "RGBA"
    mul.blend_type = "MULTIPLY"
    mul.inputs["Factor"].default_value = 1.0
    nt.links.new(img.outputs["Color"], mul.inputs["A"])
    nt.links.new(vc.outputs["Color"], mul.inputs["B"])
    nt.links.new(mul.outputs["Result"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    mat["repo"] = {"set": tex_set, "tint": list(tint), "rough": rough, "metal": metal}
    return mat


# --- geometry ----------------------------------------------------------------


def _obj(name: str, bm: bmesh.types.BMesh, mat: bpy.types.Material) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    return obj


def chunk_bmesh(rng: random.Random, size: Vector, cuts: int = 5, detail: int = 3) -> bmesh.types.BMesh:
    """A broken lump of cast material `size` across (metres), resting on z=0."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=detail, use_grid_fill=True)
    # Round the box a little (a cube-ified sphere): cast edges are never razors.
    for v in bm.verts:
        d = v.co.normalized()
        v.co = v.co.lerp(d * 1.3, 0.1)
    bm.verts.ensure_lookup_table()
    bm.verts.index_update()
    seed = rng.uniform(0, 100)
    # Fracture planes: everything past a plane goes onto it.
    broken = set()
    for _ in range(cuts):
        n = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 0.7))).normalized()
        off = rng.uniform(0.25, 0.7)
        for v in bm.verts:
            h = v.co.dot(n) - off
            if h > 0:
                v.co -= n * h
                broken.add(v.index)
    # A broad warp so chunks differ, then rough fracture faces.
    for v in bm.verts:
        p = v.co * 0.6 + Vector((seed, seed * 0.7, seed * 1.3))
        v.co += Vector(noise.noise_vector(p)) * 0.07
        if v.index in broken:
            q = v.co * 3.2 + Vector((seed, 0, 0))
            v.co += v.co.normalized() * (noise.noise(q) * 0.05 + noise.noise(q * 2.7) * 0.025)
    lo = min(v.co.z for v in bm.verts)
    for v in bm.verts:
        v.co = Vector((v.co.x * size.x * 0.5, v.co.y * size.y * 0.5, (v.co.z - lo) * size.z * 0.5))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def box_uv(bm: bmesh.types.BMesh, world: Matrix, scale: float) -> None:
    """World-metre box UVs, so the scans keep their size on every chunk."""
    uv = bm.loops.layers.uv.verify()
    rot = world.to_3x3()
    for f in bm.faces:
        n = rot @ f.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        for loop in f.loops:
            p = world @ loop.vert.co
            if ax == 2:
                loop[uv].uv = (p.x / scale, p.y / scale)
            elif ax == 0:
                loop[uv].uv = (p.y / scale, p.z / scale)
            else:
                loop[uv].uv = (p.x / scale, p.z / scale)


def wear(bm: bmesh.types.BMesh, world: Matrix, rng: random.Random, dust: float = 0.25, soot: float = 0.0) -> None:
    """Vertex colour: dust on top faces, grime and soot under and in hollows."""
    col = bm.loops.layers.color.get("Col") or bm.loops.layers.color.new("Col")
    rot = world.to_3x3()
    base = rng.uniform(0.85, 1.05)
    for f in bm.faces:
        n = (rot @ f.normal).normalized()
        for loop in f.loops:
            p = world @ loop.vert.co
            up = max(0.0, n.z)
            down = max(0.0, -n.z)
            mottle = noise.noise(p * 4.0) * 0.08
            g = base * (1.0 - 0.35 * down - soot * (0.6 + 0.4 * noise.noise(p * 2.0)) + mottle)
            d = dust * up ** 2 * (0.6 + 0.4 * noise.noise(p * 6.0 + Vector((3, 0, 0))))
            r, gg, b = g + d * 0.35, g + d * 0.33, g + d * 0.3
            loop[col] = (max(0.05, min(1.2, r)), max(0.05, min(1.2, gg)), max(0.05, min(1.2, b)), 1.0)


def place(bm: bmesh.types.BMesh, world: Matrix) -> None:
    bmesh.ops.transform(bm, matrix=world, verts=bm.verts[:])


class Batch:
    """Collects chunks per material, joined into one mesh each."""

    def __init__(self):
        self.parts: dict[str, list] = {}

    def add(self, kind: str, bm: bmesh.types.BMesh, world: Matrix, rng: random.Random, uv_scale=1.2, dust=0.25,
            soot=0.0):
        wear(bm, world, rng, dust, soot)
        box_uv(bm, world, uv_scale)
        place(bm, world)
        self.parts.setdefault(kind, []).append(bm)

    def objects(self, names: dict[str, str] | None = None) -> list[bpy.types.Object]:
        out = []
        for kind, bms in self.parts.items():
            mesh_name = (names or {}).get(kind, kind)
            joined = bmesh.new()
            tmp = bpy.data.meshes.new("tmp")
            for b in bms:
                b.to_mesh(tmp)
                joined.from_mesh(tmp)
                b.free()
            bpy.data.meshes.remove(tmp)
            obj = _obj(mesh_name, joined, material(kind))
            smooth(obj)
            out.append(obj)
        return out


def smooth(obj: bpy.types.Object, angle: float = 32.0) -> None:
    for p in obj.data.polygons:
        p.use_smooth = True
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    try:
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(angle))
    except (AttributeError, RuntimeError):
        obj.data.set_sharp_from_angle(angle=math.radians(angle))
    obj.select_set(False)


def chunk_world(rng: random.Random, x: float, y: float, z: float, tilt: float = 0.35) -> Matrix:
    rot = Matrix.Rotation(rng.uniform(0, math.tau), 4, "Z") @ Matrix.Rotation(rng.uniform(-tilt, tilt), 4, "X")
    return Matrix.Translation((x, y, z)) @ rot


# --- outputs -----------------------------------------------------------------


def clear() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def build_scatter() -> list[bpy.types.Object]:
    """Debris thrown clear of a pile, within about 1.5 m, never over 0.12 m."""
    clear()
    rng = random.Random(42)
    batch = Batch()
    names = {"Broken concrete": "Debris", "Broken concrete dark": "Debris.001", "Polyiso foam": "Debris.004",
             "Roof ballast": "Debris.008", "Foil facer": "Foil scrap"}
    for _ in range(80):
        x, y = rng.gauss(0, 0.7), rng.gauss(0, 0.55)
        s = 0.035 + 0.11 * rng.random() ** 2.5
        kind = rng.choice(["Broken concrete", "Broken concrete", "Broken concrete dark", "Roof ballast", "Polyiso foam"])
        if kind == "Roof ballast":
            s = min(s, 0.06)
        h = min(0.11, s * (0.35 if kind == "Polyiso foam" else rng.uniform(0.45, 0.75)))
        bm = chunk_bmesh(rng, Vector((s * rng.uniform(1.0, 1.5), s, h)), cuts=rng.randint(5, 7),
                         detail=2 if s > 0.05 else 1)
        batch.add(kind, bm, chunk_world(rng, x, y, -0.004, 0.15), rng, dust=0.3, soot=0.15 if "dark" in kind else 0.0)
    for _ in range(3):
        bm = bmesh.new()
        w, d = rng.uniform(0.15, 0.35), rng.uniform(0.1, 0.25)
        bmesh.ops.create_grid(bm, x_segments=6, y_segments=4, size=0.5)
        for v in bm.verts:
            v.co = Vector((v.co.x * w, v.co.y * d, 0.003 + abs(noise.noise(v.co * 9.0)) * 0.012))
        batch.add("Foil facer", bm, chunk_world(rng, rng.uniform(-0.6, 0.6), rng.uniform(-0.5, 0.5), 0.0, 0.0), rng,
                  uv_scale=0.4, dust=0.15)
    objs = batch.objects(names)
    export("rubble_scatter", objs)
    return objs


def fetch_pile() -> Path:
    import subprocess

    src = ROOT / "builds/warehouse_rubble_src"
    src.mkdir(parents=True, exist_ok=True)
    for f in ("rubble_pile.gltf", "rubble_pile.bin"):
        blob = subprocess.run(["git", "-C", str(ROOT), "show", f"{SOURCE_COMMIT}:godot/assets/props/warehouse_photo/{f}"],
                              check=True, capture_output=True).stdout
        if blob.startswith(b"version https://git-lfs"):
            blob = subprocess.run(["git", "-C", str(ROOT), "lfs", "smudge"], input=blob, check=True,
                                  capture_output=True).stdout
        (src / f).write_bytes(blob)
    return src / "rubble_pile.gltf"


def build_pile() -> list[bpy.types.Object]:
    """The breach's pile: its old dust bed, offcuts and membrane; new debris."""
    clear()
    bpy.ops.import_scene.gltf(filepath=str(fetch_pile()))
    keep, bed = [], None
    for o in list(bpy.context.scene.objects):
        if o.type != "MESH":
            continue
        if o.data.name.startswith("Roof debris") or o.data.name.startswith("Foil facer"):
            bpy.data.objects.remove(o)
            continue
        keep.append(o)
        if o.data.name == "Dust bed":
            bed = o
    for o in keep:
        o.select_set(True)
    bpy.context.view_layer.objects.active = keep[0]
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for o in [o for o in bpy.context.scene.objects if o.type != "MESH"]:
        bpy.data.objects.remove(o)
    depsgraph = bpy.context.evaluated_depsgraph_get()

    def ground(x: float, y: float) -> float:
        hit, loc, *_ = bed.ray_cast(Vector((x, y, 5.0)), Vector((0, 0, -1)), depsgraph=depsgraph)
        return loc.z if hit else 0.0

    rng = random.Random(41)
    batch = Batch()
    rx, ry = 1.6, 1.3
    for _ in range(70):
        a = rng.uniform(0, math.tau)
        r = rng.random() ** 0.7
        x, y = math.cos(a) * r * rx * 0.95, math.sin(a) * r * ry * 0.95
        s = 0.08 + 0.36 * rng.random() ** 2.0 * (1.2 - r)
        kind = rng.choice(["Broken concrete", "Broken concrete", "Broken concrete dark", "Polyiso foam"])
        flatten = 0.3 if kind == "Polyiso foam" else rng.uniform(0.4, 0.75)
        bm = chunk_bmesh(rng, Vector((s * rng.uniform(0.9, 1.4), s, s * flatten)), cuts=rng.randint(4, 7),
                         detail=3 if s > 0.2 else 2)
        z = ground(x, y) - s * flatten * 0.2
        batch.add(kind, bm, chunk_world(rng, x, y, z, 0.4), rng, dust=0.4, soot=0.25 if "dark" in kind else 0.05)
    for _ in range(90):
        a = rng.uniform(0, math.tau)
        r = rng.random() ** 0.5 * 1.15
        x, y = math.cos(a) * r * rx, math.sin(a) * r * ry
        s = rng.uniform(0.025, 0.06)
        bm = chunk_bmesh(rng, Vector((s, s * 0.9, s * 0.7)), cuts=4, detail=1)
        batch.add("Roof ballast", bm, chunk_world(rng, x, y, max(ground(x, y), 0.0) - s * 0.15), rng, dust=0.3)
    objs = keep + batch.objects({"Broken concrete": "Roof debris", "Broken concrete dark": "Roof debris.001",
                                 "Polyiso foam": "Roof debris.003", "Roof ballast": "Roof debris.008"})
    export("rubble_pile", objs)
    return objs


# --- export ------------------------------------------------------------------


def export(name: str, objs: list[bpy.types.Object], out: Path = OUT) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    path = out / f"{name}.gltf"
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLTF_SEPARATE", use_selection=True,
                              export_texcoords=True, export_normals=True, export_vertex_color="MATERIAL",
                              export_materials="EXPORT", export_image_format="NONE", export_yup=True)
    # Point the materials at the repository's scans (no copies), with their
    # tint, roughness and metal, and the ORM and normal maps beside them.
    g = json.loads(path.read_text())
    images, textures, index = [], [], {}

    def tex(rel: str) -> int:
        if rel not in index:
            index[rel] = len(textures)
            images.append({"uri": "../../textures/" + rel, "mimeType": "image/jpeg"})
            textures.append({"source": len(images) - 1})
        return index[rel]

    for gm in g.get("materials", []):
        mat = bpy.data.materials.get(gm["name"])
        if mat is None or "repo" not in mat:
            continue
        r = mat["repo"]
        tset = r["set"]
        pbr = {"baseColorFactor": [*r["tint"], 1.0], "metallicFactor": r["metal"], "roughnessFactor": r["rough"],
               "baseColorTexture": {"index": tex(f"{tset}/albedo.jpg")}}
        if (TEXTURES / tset / "orm.jpg").exists():
            pbr["metallicRoughnessTexture"] = {"index": tex(f"{tset}/orm.jpg")}
            gm["occlusionTexture"] = {"index": tex(f"{tset}/orm.jpg")}
        if (TEXTURES / tset / "normal.jpg").exists():
            gm["normalTexture"] = {"index": tex(f"{tset}/normal.jpg"), "scale": 0.8}
        gm["pbrMetallicRoughness"] = pbr
        gm.pop("extensions", None)
    g["images"], g["textures"] = images, textures
    g.pop("samplers", None)
    path.write_text(json.dumps(g, indent=2))
    verts = sum(len(o.data.vertices) for o in objs)
    log(f"exported {name}.gltf ({verts} verts, {len(objs)} meshes)")


def build_chunk() -> list[bpy.types.Object]:
    """The charred chunk warehouse_apocalypse.gd scatters round the fires
    (one mesh, stretched per instance): a sooted lump of broken concrete,
    about 0.34 x 0.16 x 0.12 m, sunk a centimetre. Kept to about 60
    vertices: it is drawn some 270 times, and at 220 it cost 0.07 ms on
    Medium (GTX 1060)."""
    clear()
    rng = random.Random(516)
    batch = Batch()
    bm = chunk_bmesh(rng, Vector((0.34, 0.16, 0.12)), cuts=6, detail=2)
    batch.add("Broken concrete dark", bm, Matrix.Translation((0.0, 0.0, -0.01)), rng, uv_scale=0.8, dust=0.3,
              soot=0.45)
    objs = batch.objects({"Broken concrete dark": "CharredDebrisChunk"})
    export("charred_debris_chunk", objs, ROOT / "godot/assets/props/warehouse_apocalypse")
    return objs


def build_gallery() -> list[bpy.types.Object]:
    """A row of chunks to look at (not exported into the game)."""
    clear()
    rng = random.Random(5)
    batch = Batch()
    for i in range(12):
        s = 0.25
        bm = chunk_bmesh(rng, Vector((s * rng.uniform(1.0, 1.5), s, s * rng.uniform(0.45, 0.75))), cuts=rng.randint(5, 7))
        batch.add("Broken concrete" if i % 3 else "Broken concrete dark", bm,
                  chunk_world(rng, (i % 6) * 0.45 - 1.1, (i // 6) * 0.5, 0.0, 0.0), rng, dust=0.35)
    objs = batch.objects()
    export("rubble_gallery", objs)
    return objs


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["scatter", "pile", "chunk"]
    for name in argv:
        {"scatter": build_scatter, "pile": build_pile, "chunk": build_chunk,
         "gallery": build_gallery}[name]()


if __name__ == "__main__":
    main()
