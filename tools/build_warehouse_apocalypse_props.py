#!/usr/bin/env python3
"""Build reproducible charred/apocalyptic Blender props for Warehouse Zombies.

    blender -b --python tools/build_warehouse_apocalypse_props.py [-- name ...]

Writes glTF scenes to godot/assets/props/warehouse_apocalypse/ and rewrites
their image URIs to reference shared textures under godot/assets/textures/.
"""

from __future__ import annotations

import json
import math
import random
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

REPO = Path(__file__).resolve().parents[1]
OUT_DIR = REPO / "godot/assets/props/warehouse_apocalypse"
TEXTURES = REPO / "godot/assets/textures"


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_pbr_material(
    name: str,
    tex_set: str,
    tint: tuple[float, float, float],
    rough_mult: float = 1.0,
    metallic: float = 0.0,
    use_vertex_color: bool = False,
    albedo_override: str | None = None,
) -> bpy.types.Material:
    """Create a Principled BSDF material backed by existing repo textures."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = rough_mult

    # Albedo texture
    if albedo_override:
        alb_path = TEXTURES / albedo_override
    else:
        alb_path = TEXTURES / tex_set / "albedo.jpg"
    tex_alb = nt.nodes.new("ShaderNodeTexImage")
    tex_alb.image = bpy.data.images.load(str(alb_path), check_existing=True)
    tex_alb.image.colorspace_settings.name = "sRGB"

    mix_tint = nt.nodes.new("ShaderNodeMix")
    mix_tint.data_type = "RGBA"
    mix_tint.blend_type = "MULTIPLY"
    mix_tint.inputs["Factor"].default_value = 1.0
    mix_tint.inputs["B"].default_value = (*tint, 1.0)
    nt.links.new(tex_alb.outputs["Color"], mix_tint.inputs["A"])

    if use_vertex_color:
        vcol = nt.nodes.new("ShaderNodeVertexColor")
        vcol.layer_name = "Col"
        mix_vc = nt.nodes.new("ShaderNodeMix")
        mix_vc.data_type = "RGBA"
        mix_vc.blend_type = "MULTIPLY"
        mix_vc.inputs["Factor"].default_value = 1.0
        nt.links.new(mix_tint.outputs["Result"], mix_vc.inputs["A"])
        nt.links.new(vcol.outputs["Color"], mix_vc.inputs["B"])
        nt.links.new(mix_vc.outputs["Result"], bsdf.inputs["Base Color"])
    else:
        nt.links.new(mix_tint.outputs["Result"], bsdf.inputs["Base Color"])

    norm_path = TEXTURES / tex_set / "normal.jpg"
    if albedo_override:
        norm_path = alb_path.with_name(alb_path.stem.removesuffix("_albedo") + "_normal.png")
    if norm_path.exists():
        tex_n = nt.nodes.new("ShaderNodeTexImage")
        tex_n.image = bpy.data.images.load(str(norm_path), check_existing=True)
        tex_n.image.colorspace_settings.name = "Non-Color"
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = 0.7
        nt.links.new(tex_n.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
        mat["repo_normal"] = str(norm_path.relative_to(TEXTURES))

    # Store metadata for post-export glTF URI rewrite & exact baseColorFactor.
    mat["repo_albedo"] = str(alb_path.relative_to(TEXTURES))
    if not albedo_override and (TEXTURES / tex_set / "orm.jpg").exists():
        mat["repo_orm"] = f"{tex_set}/orm.jpg"
    mat["repo_tint"] = list(tint)
    mat["repo_rough"] = rough_mult
    mat["repo_metal"] = metallic
    return mat


def make_fire_damage_material(
    name: str,
    texture: str,
    tint: tuple[float, float, float] = (1.0, 1.0, 1.0),
    roughness: float = 0.96,
) -> bpy.types.Material:
    return make_pbr_material(
        name,
        "zombies",
        tint,
        rough_mult=roughness,
        albedo_override=f"zombies/{texture}_albedo.png",
    )


def box_uv(bm: bmesh.types.BMesh, scale: float = 1.0) -> None:
    """Assign clean world-metre box UVs so PBR scans never stretch."""
    uv_layer = bm.loops.layers.uv.verify()
    for face in bm.faces:
        n = face.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in face.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                u, v = co.x * scale, co.y * scale
            elif ax >= ay:
                u, v = co.y * scale, co.z * scale
            else:
                u, v = co.x * scale, co.z * scale
            loop[uv_layer].uv = (u, v)


def add_box(bm: bmesh.types.BMesh, size: tuple[float, float, float], center: tuple[float, float, float], rot: tuple[float, float, float] = (0.0, 0.0, 0.0), mat_idx: int = 0) -> list[bmesh.types.BMVert]:
    sx, sy, sz = size
    mat = Matrix.Translation(center) @ Euler(rot, "XYZ").to_matrix().to_4x4() @ Matrix.Diagonal((sx, sy, sz, 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=mat)
    verts = ret["verts"]
    vset = set(verts)
    for f in bm.faces:
        if all(v in vset for v in f.verts):
            f.material_index = mat_idx
    return verts


def export_gltf(name: str, objects: list[bpy.types.Object], materials: list[bpy.types.Material]) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]

    out_path = OUT_DIR / f"{name}.gltf"
    bpy.ops.export_scene.gltf(
        filepath=str(out_path),
        export_format="GLTF_SEPARATE",
        use_selection=True,
        export_texcoords=True,
        export_normals=True,
        export_vertex_color="MATERIAL",
        export_materials="EXPORT",
        export_image_format="NONE",
        export_yup=True,
    )

    # Rewrite glTF materials to reference existing repo textures cleanly
    # (relative path ../../textures/<rel>) with exact darkened baseColorFactor
    # so zero raster images are duplicated in warehouse_apocalypse/.
    doc = json.loads(out_path.read_text())
    images: list[dict] = []
    textures: list[dict] = []
    img_idx: dict[str, int] = {}

    def get_tex(rel_path: str) -> int:
        uri = "../../textures/" + rel_path
        if uri not in img_idx:
            mime = "image/png" if rel_path.endswith(".png") else "image/jpeg"
            img_idx[uri] = len(images)
            images.append({"uri": uri, "mimeType": mime})
            textures.append({"source": img_idx[uri]})
        return img_idx[uri]

    mat_by_name = {m.name: m for m in materials}
    for gm in doc.get("materials", []):
        bm = mat_by_name.get(gm.get("name", ""))
        if bm is None:
            continue
        tint = list(bm["repo_tint"])
        rough = float(bm["repo_rough"])
        metal = float(bm["repo_metal"])
        pbr = {
            "baseColorFactor": [tint[0], tint[1], tint[2], 1.0],
            "metallicFactor": metal,
            "roughnessFactor": rough,
        }
        if "repo_albedo" in bm:
            pbr["baseColorTexture"] = {"index": get_tex(bm["repo_albedo"])}
        if "repo_orm" in bm:
            orm_i = get_tex(bm["repo_orm"])
            pbr["metallicRoughnessTexture"] = {"index": orm_i}
            gm["occlusionTexture"] = {"index": orm_i, "strength": 0.8}
        gm["pbrMetallicRoughness"] = pbr
        if "repo_normal" in bm:
            gm["normalTexture"] = {"index": get_tex(bm["repo_normal"]), "scale": 0.75}
        gm["doubleSided"] = True

    if images:
        doc["images"] = images
        doc["textures"] = textures
    else:
        doc.pop("images", None)
        doc.pop("textures", None)

    out_path.write_text(json.dumps(doc, indent=2) + "\n")
    # Clean up any stray images Blender might have dropped
    for stray in OUT_DIR.glob("*.png"):
        stray.unlink()
    for stray in OUT_DIR.glob("*.jpg"):
        stray.unlink()
    print(f"wrote {out_path.relative_to(REPO)}")


def build_charred_beam() -> None:
    """Fallen, heat-warped charred steel I-beam (~4.8 m long)."""
    clear_scene()
    mat_steel = make_pbr_material("CharredBeamSteel", "rust", (0.14, 0.12, 0.11), rough_mult=0.88, metallic=0.25)
    mat_soot = make_pbr_material("CharredBeamSoot", "rusty_paint", (0.08, 0.075, 0.07), rough_mult=0.95, metallic=0.1)

    bm = bmesh.new()
    segs = 12
    length = 4.8
    # Build segmented I-beam with heat-sag bend and twist along X
    for i in range(segs):
        x0 = -length * 0.5 + (i / segs) * length
        x1 = -length * 0.5 + ((i + 1) / segs) * length
        xm = (x0 + x1) * 0.5
        dx = (x1 - x0) * 1.01
        t = (xm / (length * 0.5))  # -1..1
        sag = -0.14 * (1.0 - t * t)
        sway = 0.09 * math.sin(t * 2.2)
        twist = 0.22 * t
        mid_z = 0.16 + sag
        m_idx = 1 if (i % 3 == 1) else 0
        # Bottom flange, top flange, center web
        add_box(bm, (dx, 0.22, 0.025), (xm, sway, mid_z - 0.12), (twist, 0.0, 0.0), m_idx)
        add_box(bm, (dx, 0.22, 0.025), (xm, sway, mid_z + 0.12), (twist, 0.0, 0.0), m_idx)
        add_box(bm, (dx, 0.024, 0.23), (xm, sway, mid_z), (twist, 0.0, 0.0), 0)
        if i in (0, segs - 1, segs // 2):
            add_box(bm, (0.04, 0.21, 0.22), (xm, sway, mid_z), (twist, 0.0, 0.0), 1)

    box_uv(bm, scale=0.8)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("CharredBeam")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("CharredBeam", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat_steel)
    obj.data.materials.append(mat_soot)
    export_gltf("charred_beam", [obj], [mat_steel, mat_soot])


def build_collapsed_roof_panel() -> None:
    """Buckled, scorched corrugated roof deck sheet (~3.6 x 1.8 m)."""
    clear_scene()
    mat_roof = make_pbr_material("CharredRoofDeck", "corrugated", (0.11, 0.10, 0.095), rough_mult=0.9, metallic=0.25)

    bm = bmesh.new()
    nx, ny = 18, 10
    w, d = 3.6, 1.8
    grid = []
    rng = random.Random(102)
    for iy in range(ny + 1):
        row = []
        v = iy / ny
        y = (v - 0.5) * d
        for ix in range(nx + 1):
            u = ix / nx
            x = (u - 0.5) * w
            # Corrugated ribs along X + buckled sag + curled damaged edge
            rib = 0.032 * math.sin(u * math.pi * 16.0)
            buckle = 0.22 * math.sin(u * math.pi) * math.sin(v * math.pi * 0.85)
            curl = 0.35 * max(0.0, u - 0.65) ** 1.5 * (1.0 if v > 0.4 else -0.6)
            jitter = rng.uniform(-0.015, 0.015)
            z = max(0.02, 0.06 + rib + buckle + curl + jitter)
            row.append(bm.verts.new((x, y, z)))
        grid.append(row)

    for iy in range(ny):
        for ix in range(nx):
            # Jagged torn corner
            if ix >= nx - 3 and iy >= ny - 2:
                continue
            bm.faces.new((grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix]))

    # Give thin solid thickness so both faces shade cleanly
    bmesh.ops.solidify(bm, geom=list(bm.faces), thickness=0.025)
    box_uv(bm, scale=0.65)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("CollapsedRoofPanel")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("CollapsedRoofPanel", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat_roof)
    export_gltf("collapsed_roof_panel", [obj], [mat_roof])


def build_burnt_pallet() -> None:
    """Charred, half-smashed wooden warehouse pallet (~1.2 x 1.0 x 0.14 m)."""
    clear_scene()
    mat_char = make_fire_damage_material("CharredWood", "charred_wood")
    mat_scorch = make_fire_damage_material("ScorchedWood", "charred_wood", (1.0, 0.92, 0.82), roughness=0.92)

    bm = bmesh.new()
    rng = random.Random(204)
    # Three stringers
    for sy in (-0.43, 0.0, 0.43):
        add_box(bm, (1.18, 0.055, 0.095), (0.0, sy, 0.052), (0.0, 0.0, rng.uniform(-0.02, 0.02)), 0)
    # Top deck boards — some broken, tilted, or missing
    board_xs = [-0.52, -0.34, -0.17, 0.0, 0.18, 0.36, 0.52]
    for i, bx in enumerate(board_xs):
        if i == 2:
            # Snapped short board
            add_box(bm, (0.11, 0.48, 0.022), (bx, -0.24, 0.112), (0.06, -0.05, 0.08), 0)
            continue
        if i == 5:
            # Tilted splintered plank resting diagonally
            add_box(bm, (0.11, 0.92, 0.022), (bx + 0.03, 0.05, 0.145), (0.14, 0.09, 0.18), 1)
            continue
        mat_i = 0 if i in (0, 3, 6) else 1
        add_box(
            bm,
            (0.11, 0.98, 0.022),
            (bx, rng.uniform(-0.02, 0.02), 0.112),
            (rng.uniform(-0.02, 0.02), rng.uniform(-0.03, 0.03), rng.uniform(-0.04, 0.04)),
            mat_i,
        )
    # Bottom runners
    for bx in (-0.5, 0.0, 0.5):
        add_box(bm, (0.10, 0.96, 0.018), (bx, 0.0, 0.009), (0.0, 0.0, 0.0), 0)

    box_uv(bm, scale=1.2)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("BurntPallet")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("BurntPallet", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat_char)
    obj.data.materials.append(mat_scorch)
    export_gltf("burnt_pallet", [obj], [mat_char, mat_scorch])


def build_burnt_crate() -> None:
    """Charred, stove-in wooden stock crate (~1.1 x 0.85 x 0.82 m)."""
    clear_scene()
    mat_char = make_fire_damage_material("CharredCrateWood", "charred_wood")
    mat_scorch = make_fire_damage_material("ScorchedCrateWood", "charred_wood", (1.0, 0.92, 0.82), roughness=0.92)

    bm = bmesh.new()
    w, d, h = 1.06, 0.82, 0.78
    # Corner posts
    for sx in (-1, 1):
        for sy in (-1, 1):
            tilt = (0.08, -0.07, 0.0) if (sx > 0 and sy > 0) else (0.0, 0.0, 0.0)
            ph = h * 0.72 if (sx > 0 and sy > 0) else h
            add_box(bm, (0.07, 0.07, ph), (sx * (w / 2 - 0.035), sy * (d / 2 - 0.035), ph / 2), tilt, 0)
    # Side slats (leave one corner broken/burned open)
    for row in range(4):
        z = 0.11 + row * 0.18
        m_i = 0 if row >= 2 else 1
        add_box(bm, (w, 0.025, 0.14), (0.0, -d / 2 + 0.015, z), (0.0, 0.0, 0.0), m_i)
        if row < 3:
            add_box(bm, (w * (0.72 if row == 2 else 1.0), 0.025, 0.14), (-0.12 if row == 2 else 0.0, d / 2 - 0.015, z), (0.0, 0.04 if row == 2 else 0.0, 0.0), 0)
        add_box(bm, (0.025, d, 0.14), (-w / 2 + 0.015, 0.0, z), (0.0, 0.0, 0.0), m_i)
        if row < 2:
            add_box(bm, (0.025, d, 0.14), (w / 2 - 0.015, 0.0, z), (0.0, 0.0, 0.0), 0)
    # Collapsed lid plank pitched inward
    add_box(bm, (0.95, 0.24, 0.025), (-0.04, -0.18, h - 0.05), (0.28, 0.12, 0.05), 0)
    add_box(bm, (0.82, 0.22, 0.025), (0.05, 0.12, 0.36), (-0.42, 0.22, 0.35), 1)
    # Floor slats
    add_box(bm, (w - 0.08, d - 0.08, 0.03), (0.0, 0.0, 0.02), (0.0, 0.0, 0.0), 0)

    box_uv(bm, scale=1.1)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("BurntCrate")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("BurntCrate", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat_char)
    obj.data.materials.append(mat_scorch)
    export_gltf("burnt_crate", [obj], [mat_char, mat_scorch])


def build_ash_pile() -> None:
    """Low ash and cinder mound (~2.6 x 2.2 m, 0.2 m at its crown) where
    something burned down to nothing.

    The mound is a fine, smooth-shaded mesh (12 rings of 64) whose ragged rim
    sinks just under the floor, so the floor cuts its outline along a broken,
    wandering line instead of a polygon's straight edges, and its vertex
    colour darkens from pale ash at the crown to charcoal at the rim, where it
    meets the soft scorch decal laid under every pile
    (`tools/warehouse_apocalypse_layout.py`). Cinders and charred timber ends
    lie half-buried in it."""
    clear_scene()
    mat_ash = make_pbr_material(
        "AshMound", "zombies", (1.0, 1.0, 1.0), rough_mult=0.98, use_vertex_color=True,
        albedo_override="zombies/ash_ground_albedo.png",
    )
    mat_char = make_fire_damage_material("AshCharWood", "charred_wood", (0.75, 0.72, 0.68), roughness=0.98)

    rng = random.Random(308)
    rings, segs = 12, 64
    rx, ry = 1.3, 1.1
    # Two phases per harmonic: the rim wanders like spilled ash, not a star.
    harm = [(k, rng.uniform(0.02, 0.09) / (1 + k * 0.15), rng.uniform(0, math.tau)) for k in (2, 3, 5, 7, 11, 17)]

    def rim(ang: float) -> float:
        return 1.0 + sum(a * math.sin(k * ang + ph) for k, a, ph in harm)

    def lump(x: float, y: float) -> float:
        return (0.018 * math.sin(7.1 * x + 1.3) * math.sin(6.3 * y + 0.4)
                + 0.010 * math.sin(15.0 * x - 2.0) * math.cos(13.0 * y + 1.1))

    bm = bmesh.new()
    col = bm.loops.layers.color.new("Col")
    centre = bm.verts.new((0.0, 0.0, 0.2))
    shade = {centre: (1.0, 1.0)}
    rows = []
    for r in range(1, rings + 1):
        frac = r / rings
        row = []
        for s in range(segs):
            ang = (s + (0.5 if r % 2 else 0.0)) / segs * math.tau
            w = rim(ang) * (1.0 + rng.uniform(-0.035, 0.035) * frac)
            x, y = math.cos(ang) * rx * frac * w, math.sin(ang) * ry * frac * w
            h = 0.2 * (1.0 - frac) ** 1.6 + lump(x, y) * (1.0 - frac) + rng.uniform(-0.006, 0.006)
            # The last two rings dip under the slab by varying amounts, so the
            # floor plane draws the visible edge.
            if r == rings:
                h = -0.03
            elif r == rings - 1:
                h = rng.uniform(-0.012, 0.01)
            v = bm.verts.new((x, y, h))
            # Pale ash at the crown, charcoal toward the rim, mottled; the
            # outer third thins out to nothing (vertex alpha, drawn with
            # alpha hash by ash_mound.tres) so it feathers into the soot.
            g = max(0.2, min(1.0, 1.05 - 0.85 * frac ** 1.7 + rng.uniform(-0.12, 0.08)))
            fade = min(1.0, max(0.0, (1.0 - frac) / 0.38 + rng.uniform(-0.18, 0.12)))
            shade[v] = (g, fade)
            row.append(v)
        rows.append(row)

    faces = []
    for s in range(segs):
        faces.append(bm.faces.new((centre, rows[0][s], rows[0][(s + 1) % segs])))
    for r in range(rings - 1):
        for s in range(segs):
            sn = (s + 1) % segs
            faces.append(bm.faces.new((rows[r][s], rows[r + 1][s], rows[r + 1][sn], rows[r][sn])))
    for f in faces:
        f.material_index = 0
        f.smooth = True

    # Cinders: lumps of charcoal half sunk in the ash, smooth not faceted.
    for k in range(26):
        a = rng.uniform(0, math.tau)
        d = rng.random() ** 0.8 * 0.85
        x, y = math.cos(a) * d * rx, math.sin(a) * d * ry
        frac = d
        ground = 0.2 * (1.0 - frac) ** 1.6
        size = rng.uniform(0.025, 0.07)
        ret = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
        for v in ret["verts"]:
            n = v.co.copy()
            v.co = Vector((n.x * size * rng.uniform(1.0, 1.6), n.y * size, n.z * size * 0.6)) * rng.uniform(0.85, 1.1)
            v.co.rotate(Euler((0.0, 0.0, rng.uniform(0, math.tau))))
            v.co += Vector((x, y, ground - size * 0.15))
            shade[v] = (1.0, 1.0)
        for f in {f for v in ret["verts"] for f in v.link_faces}:
            f.material_index = 1
            f.smooth = True

    # Charred timber ends, half buried.
    splinters = [
        ((0.62, 0.07, 0.045), (-0.18, 0.14, 0.14), (0.12, -0.22, 0.45)),
        ((0.48, 0.08, 0.04), (0.28, -0.22, 0.11), (-0.18, 0.16, 1.85)),
        ((0.55, 0.06, 0.035), (-0.05, -0.35, 0.09), (0.08, 0.14, 2.6)),
        ((0.36, 0.09, 0.05), (0.12, 0.26, 0.13), (-0.12, -0.15, 0.95)),
    ]
    for sz, pos, rot in splinters:
        for v in add_box(bm, sz, pos, rot, 1):
            shade[v] = (1.0, 1.0)

    for f in bm.faces:
        for loop in f.loops:
            g, a = shade.get(loop.vert, (1.0, 1.0))
            loop[col] = (g, g * 0.98, g * 0.95, a)

    box_uv(bm, scale=0.85)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("AshPile")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("AshPile", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat_ash)
    obj.data.materials.append(mat_char)
    export_gltf("ash_pile", [obj], [mat_ash, mat_char])


def build_covered_body() -> None:
    """Shrouded corpse under a creased, stained canvas tarp (~1.85 x 0.72 x 0.34 m)."""
    clear_scene()
    mat_tarp = make_pbr_material(
        "ShroudCanvas",
        "canvas",
        (0.24, 0.22, 0.19),
        rough_mult=0.93,
        metallic=0.0,
        use_vertex_color=True,
    )

    bm = bmesh.new()
    # Sculpted profile along length X (-0.92 head to +0.92 feet) and width Y
    nx, ny = 22, 12
    length, width = 1.86, 0.74
    rng = random.Random(412)
    grid = []
    for ix in range(nx + 1):
        u = ix / nx  # 0=head, 1=feet
        x = (u - 0.5) * length
        # Longitudinal silhouette height & half-width of a prone/supine covered figure
        if u < 0.14:
            # Head
            t = u / 0.14
            h_prof = 0.23 * math.sin(t * math.pi * 0.85)
            w_prof = 0.16 + 0.10 * t
        elif u < 0.22:
            # Neck dip
            h_prof = 0.17
            w_prof = 0.24
        elif u < 0.52:
            # Shoulders & chest
            t = (u - 0.22) / 0.30
            h_prof = 0.29 + 0.04 * math.sin(t * math.pi)
            w_prof = 0.34 - 0.05 * t
        elif u < 0.68:
            # Waist / hips
            t = (u - 0.52) / 0.16
            h_prof = 0.24 - 0.02 * t
            w_prof = 0.29 - 0.04 * t
        else:
            # Legs tapering to boots
            t = (u - 0.68) / 0.32
            h_prof = 0.22 * (1.0 - 0.45 * t)
            if t > 0.78:
                h_prof += 0.07 * math.sin(((t - 0.78) / 0.22) * math.pi)
            w_prof = 0.25 * (1.0 - 0.32 * t)
        # End tapers of the draped tarp
        end_taper = math.sin(min(1.0, u * 6.0) * math.pi * 0.5) * math.sin(min(1.0, (1.0 - u) * 6.0) * math.pi * 0.5)
        row = []
        for iy in range(ny + 1):
            v = iy / ny  # 0..1 across width
            s = (v - 0.5) * 2.0  # -1..1
            y = s * (width * 0.5)
            # Cross-section dome over body width, draping down to floor edges
            body_s = abs(y) / max(w_prof, 0.08)
            if body_s < 1.0:
                z = h_prof * math.sqrt(max(0.0, 1.0 - body_s * body_s))
            else:
                drape = max(0.0, 1.0 - (body_s - 1.0) * 1.4)
                z = 0.045 * drape * drape
            z *= end_taper
            # Cloth folds and ripples
            fold = 0.018 * math.sin(u * 23.0 + s * 4.5) * (0.4 + 0.6 * abs(s))
            if iy in (0, ny) or ix in (0, nx):
                z = 0.0
            else:
                z = max(0.008, z + fold + rng.uniform(-0.006, 0.006))
            row.append(bm.verts.new((x, y, z)))
        grid.append(row)

    for ix in range(nx):
        for iy in range(ny):
            bm.faces.new((grid[ix][iy], grid[ix + 1][iy], grid[ix + 1][iy + 1], grid[ix][iy + 1]))

    # Vertex colors: dark dried blood soaking through the chest/shoulder area
    col_layer = bm.loops.layers.color.new("Col")
    for face in bm.faces:
        for loop in face.loops:
            co = loop.vert.co
            # Blood stain centered around torso (-0.28, 0.05) and shoulder (-0.52, -0.06)
            d1 = math.hypot((co.x + 0.28) / 0.34, (co.y - 0.05) / 0.26)
            d2 = math.hypot((co.x + 0.52) / 0.24, (co.y + 0.06) / 0.20)
            stain = max(max(0.0, 1.0 - d1), max(0.0, 1.0 - d2))
            stain = min(1.0, stain * stain * 1.35)
            # Dark dirty crease darkening near floor
            edge_ao = 0.55 + 0.45 * min(1.0, co.z / 0.16)
            r = edge_ao * (1.0 - 0.55 * stain)
            g = edge_ao * (1.0 - 0.90 * stain)
            b = edge_ao * (1.0 - 0.92 * stain)
            loop[col_layer] = (r, g, b, 1.0)

    box_uv(bm, scale=1.35)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("CoveredBody")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("CoveredBody", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat_tarp)
    export_gltf("covered_body", [obj], [mat_tarp])


def build_scattered_paper() -> None:
    """Single slightly curled, singed office paper sheet (~0.24 x 0.32 m) for MultiMesh scatter."""
    clear_scene()
    mat_paper = make_pbr_material(
        "SingedPaper",
        "warehouse",
        (0.55, 0.50, 0.43),
        rough_mult=0.92,
        metallic=0.0,
        albedo_override="warehouse/label_albedo.png",
    )

    bm = bmesh.new()
    nx, ny = 3, 4
    w, d = 0.24, 0.32
    grid = []
    for iy in range(ny + 1):
        v = iy / ny
        y = (v - 0.5) * d
        row = []
        for ix in range(nx + 1):
            u = ix / nx
            x = (u - 0.5) * w
            # Gentle curled corner lift so it catches grazing firelight without z-fighting
            curl = 0.016 * (u * u * v) + 0.008 * math.sin(u * math.pi) * math.sin(v * math.pi)
            row.append(bm.verts.new((x, y, 0.006 + curl)))
        grid.append(row)

    uv_layer = bm.loops.layers.uv.verify()
    for iy in range(ny):
        for ix in range(nx):
            f = bm.faces.new((grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix]))
            for loop in f.loops:
                co = loop.vert.co
                loop[uv_layer].uv = (co.x / w + 0.5, co.y / d + 0.5)

    bmesh.ops.triangulate(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("ScatteredPaper")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("ScatteredPaper", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat_paper)
    export_gltf("scattered_paper_sheet", [obj], [mat_paper])


def build_charred_debris_chunk() -> None:
    """Small jagged charred wood/rubble chunk (~0.32 x 0.14 x 0.11 m) for MultiMesh scatter."""
    clear_scene()
    mat_char = make_fire_damage_material("CharredChunk", "charred_wood")

    bm = bmesh.new()
    ret = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.14)
    rng = random.Random(516)
    for v in ret["verts"]:
        v.co.x *= 1.45 * rng.uniform(0.75, 1.25)
        v.co.y *= 0.85 * rng.uniform(0.75, 1.25)
        v.co.z = max(0.0, (v.co.z + 0.12) * 0.55 * rng.uniform(0.7, 1.2))
    box_uv(bm, scale=2.0)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("CharredDebrisChunk")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("CharredDebrisChunk", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat_char)
    export_gltf("charred_debris_chunk", [obj], [mat_char])


BUILDERS = {
    "charred_beam": lambda: build_charred_beam(),
    "collapsed_roof_panel": lambda: build_collapsed_roof_panel(),
    "burnt_pallet": lambda: build_burnt_pallet(),
    "burnt_crate": lambda: build_burnt_crate(),
    "ash_pile": lambda: build_ash_pile(),
    "covered_body": lambda: build_covered_body(),
    "scattered_paper": lambda: build_scattered_paper(),
    "charred_debris_chunk": lambda: build_charred_debris_chunk(),
}


def main() -> None:
    """Build every prop, or only those named after `--`."""
    import sys

    names = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else list(BUILDERS)
    for name in names:
        BUILDERS[name]()


if __name__ == "__main__":
    main()
