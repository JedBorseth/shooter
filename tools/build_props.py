"""Build the map props from CC0 Poly Haven models. Runs inside Blender:

    blender -b --python tools/build_props.py [-- name ...]
    blender -b --python tools/build_props.py -- --inspect name-or-asset ...

The props are listed in tools/prop_library.py. For each one it downloads the
model's 1K glTF (cached in ~/.cache/shooter-props), keeps the parts named in
`keep`, joins them, welds split vertices, cuts the triangle count to `tris` with a collapse
decimate (the textures carry the fine detail), moves the origin to the bottom
centre (or, for a kit piece, to the joint its `origin` names), and writes godot/assets/props/<folder>/<name>.gltf with its .bin and
1K textures beside it (a kit's pieces share their folder and textures).
Then run `uv run tools/build_textures.py --fix-imports` after the first
import so the textures are VRAM compressed, and
`python3 tools/prop_catalog.py --write` to update the catalog.

Every prop is CC0; credit it in godot/assets/CREDITS.md. Needs Blender 4.2+.
"""

from __future__ import annotations

import fnmatch
import json
import math
import sys
import urllib.request
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prop_library import PROPS, folder

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "godot/assets/props"
CACHE = Path.home() / ".cache/shooter-props"
USER_AGENT = "shooter-asset-pipeline"


def log(*args):
    print("[build_props]", *args, flush=True)


def fetch(url: str, path: Path) -> None:
    if path.exists():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    log(f"  downloading {url}")
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=300) as response:
        path.write_bytes(response.read())


def download(asset: str, maps: str = "1k") -> Path:
    folder = CACHE / asset
    info_path = folder / "files.json"
    fetch(f"https://api.polyhaven.com/files/{asset}", info_path)
    info = json.loads(info_path.read_text())
    gltf = info["gltf"][maps]["gltf"]
    main = folder / Path(gltf["url"]).name
    fetch(gltf["url"], main)
    for relative, entry in gltf.get("include", {}).items():
        fetch(entry["url"], folder / relative)
    return main


def load(asset: str, maps: str = "1k"):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(download(asset, maps)))
    return [o for o in bpy.data.objects if o.type == "MESH"]


def triangles(obj) -> int:
    return sum(len(p.vertices) - 2 for p in obj.data.polygons)


def inspect(names):
    for name in names:
        asset = PROPS[name].asset if name in PROPS else name
        for obj in load(asset):
            log(asset, obj.name, triangles(obj), tuple(round(d, 2) for d in obj.dimensions),
                tuple(round(v, 2) for v in obj.matrix_world.translation))


def weld(obj) -> None:
    """Joins the vertices a glTF splits at texture seams and hard edges. Left
    split, a decimate treats every seam as an open border: seams crack apart
    and thin parts (cables, chains, handles) vanish."""
    mesh = bmesh.new()
    mesh.from_mesh(obj.data)
    bmesh.ops.remove_doubles(mesh, verts=mesh.verts, dist=1e-5)
    mesh.to_mesh(obj.data)
    mesh.free()


def merge_flat(obj) -> None:
    """Merges faces that lie in one plane and share one flat texture mapping,
    so a wall's grid becomes a few large faces with its bricks untouched. A
    collapse decimate slides points across seams there and bends the courses."""
    mesh = bmesh.new()
    mesh.from_mesh(obj.data)
    uv = mesh.loops.layers.uv.active
    for edge in mesh.edges:
        edge.seam = len(edge.link_faces) != 2 or not _same_mapping(*edge.link_faces, uv)
    bmesh.ops.dissolve_limit(
        mesh, angle_limit=0.002, verts=mesh.verts, edges=mesh.edges, delimit={"SEAM", "MATERIAL"}
    )
    for edge in mesh.edges:
        edge.seam = False
    bmesh.ops.triangulate(mesh, faces=mesh.faces)
    mesh.to_mesh(obj.data)
    mesh.free()


def _same_mapping(one, other, uv) -> bool:
    """Whether the first face's texture mapping, carried on over the second,
    lands where the second face's own texture coordinates are."""
    a, b, c = one.loops[0], one.loops[1], one.loops[2]
    u, v = b.vert.co - a.vert.co, c.vert.co - a.vert.co
    uu, uv_, vv = u.dot(u), u.dot(v), v.dot(v)
    area = uu * vv - uv_ * uv_
    if area < 1e-14:
        return False
    for loop in other.loops:
        d = loop.vert.co - a.vert.co
        s = (vv * d.dot(u) - uv_ * d.dot(v)) / area
        t = (uu * d.dot(v) - uv_ * d.dot(u)) / area
        guess = a[uv].uv + (b[uv].uv - a[uv].uv) * s + (c[uv].uv - a[uv].uv) * t
        if (guess - loop[uv].uv).length > 0.002:
            return False
    return True


def recolour(meshes, asset: str, mean: tuple[float, float, float], chroma: float, contrast=1.0, grain=0.0) -> None:
    """Rebalances the source's colour maps to a mean linear albedo, keeping
    `chroma` of their own hues. The mean is taken where the meshes' UVs lie, as
    the padding between a scan's islands is no part of the rock."""
    for image in {
        node.image
        for obj in meshes
        for slot in obj.material_slots
        for node in slot.material.node_tree.nodes
        if node.type == "TEX_IMAGE" and node.image and node.image.colorspace_settings.name == "sRGB"
    }:
        width, height = image.size
        pixels = np.empty(width * height * 4, dtype=np.float32)
        image.pixels.foreach_get(pixels)
        rgb = pixels.reshape(height, width, 4)[..., :3]
        linear = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
        spots = []
        for obj in meshes:
            uv = np.empty(len(obj.data.loops) * 2, dtype=np.float32)
            obj.data.uv_layers.active.data.foreach_get("uv", uv)
            spots.append(uv.reshape(-1, 2) % 1.0)
        at = (np.concatenate(spots) * (width, height)).astype(int)
        used = linear[np.minimum(at[:, 1], height - 1), np.minimum(at[:, 0], width - 1)]
        weights = np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
        average = used.mean(0)
        shape = (np.maximum(linear @ weights, 1e-4) / (average @ weights)) ** (contrast - 1.0)
        used = used * shape[np.minimum(at[:, 1], height - 1), np.minimum(at[:, 0], width - 1)][:, None]
        linear = linear * shape[..., None]
        average = used.mean(0)
        if grain:
            linear = linear * fine_grain("albedo", width, metres_across(meshes)) ** grain
        light = np.maximum(linear @ weights, 1e-4)[..., None]
        hue = average / (average @ weights)
        out = light * (hue + (linear / light - hue) * chroma) * np.array(mean, dtype=np.float32) / average
        out = np.clip(out, 0.012, 0.75)
        pixels.reshape(height, width, 4)[..., :3] = np.where(
            out <= 0.0031308, out * 12.92, 1.055 * out ** (1 / 2.4) - 0.055
        )
        # A copy under the same name, so the exporter carries it over as it is.
        path = CACHE / asset / "recoloured" / Path(image.filepath).name
        path.parent.mkdir(parents=True, exist_ok=True)
        image.pixels.foreach_set(pixels)
        image.save(filepath=str(path), quality=92)
        # The importer packed the original into the image: point at the new file.
        image.user_remap(bpy.data.images.load(str(path)))


def metres_across(meshes) -> float:
    """How many metres of the model the whole texture square covers."""
    area = surface = 0.0
    for obj in meshes:
        uv = obj.data.uv_layers.active.data
        for face in obj.data.polygons:
            a, b, c = (uv[i].uv for i in face.loop_indices[:3])
            area += abs((b - a).cross(c - a)) / 2
            surface += face.area
    return math.sqrt(surface / max(area, 1e-9))


def fine_grain(kind: str, size: int, metres: float) -> np.ndarray:
    """The harbour's `rock` set, tiled at its real size over a texture that
    covers `metres`, without its broad shapes: a brightness factor for the
    albedo, the slopes for the normal."""
    image = bpy.data.images.load(str(REPO / f"godot/assets/textures/harbour/rock/{kind}.jpg"), check_existing=True)
    repeats = max(1, round(metres / 2.7))
    small = min(image.size[0], size // repeats)
    image = image.copy()  # the scan stays whole for the next prop
    image.scale(small, small)
    pixels = np.empty(small * small * 4, dtype=np.float32)
    image.pixels.foreach_get(pixels)
    pixels = pixels.reshape(small, small, 4)[..., :3]
    data = pixels[..., 1:2] ** 2.2 if kind == "albedo" else pixels[..., :2] * 2 - 1
    wave = np.fft.fftfreq(small) * small
    # Keeps features under about 15 cm.
    keep = 1 - np.exp(-((wave[:, None] ** 2 + wave[None, :] ** 2) / 18.0**2))
    if kind == "albedo":
        data = np.log(np.maximum(data, 1e-3))
    fine = np.fft.ifft2(np.fft.fft2(data, axes=(0, 1)) * keep[..., None], axes=(0, 1)).real.astype(np.float32)
    at = (np.arange(size) * small * repeats // size) % small
    fine = fine[at][:, at]
    return np.exp(fine) if kind == "albedo" else fine


def add_grain(meshes, asset: str, amount: float) -> None:
    """Lays the rock set's fine relief over the source's normal map."""
    for image in list(bpy.data.images):
        if "_nor_" not in image.name and "_nor_" not in image.filepath:
            continue
        size = image.size[0]
        pixels = np.empty(size * size * 4, dtype=np.float32)
        image.pixels.foreach_get(pixels)
        shaped = pixels.reshape(size, size, 4)
        slope = shaped[..., :2] * 2 - 1 + amount * fine_grain("normal", size, metres_across(meshes))
        length = np.sqrt((slope**2).sum(2) + np.maximum(shaped[..., 2] * 2 - 1, 0.1) ** 2)
        shaped[..., 2] = np.maximum(shaped[..., 2] * 2 - 1, 0.1) / length * 0.5 + 0.5
        shaped[..., :2] = slope / length[..., None] * 0.5 + 0.5
        path = CACHE / asset / "recoloured" / Path(image.filepath).name
        path.parent.mkdir(parents=True, exist_ok=True)
        image.pixels.foreach_set(pixels)
        image.save(filepath=str(path), quality=92)
        fresh = bpy.data.images.load(str(path))
        fresh.colorspace_settings.name = "Non-Color"
        image.user_remap(fresh)


def pose(meshes, poses):
    """The parts laid out as `poses` says, each from the bottom centre it has
    in the source."""
    placed = []
    for part, at, turn, scale in poses:
        source = next(o for o in meshes if o.name == part)
        obj = source.copy()
        obj.data = source.data.copy()
        bpy.context.scene.collection.objects.link(obj)
        world = source.matrix_world
        corners = [world @ Vector(c) for c in source.bound_box]
        lo, hi = (Vector(f(c[i] for c in corners) for i in range(3)) for f in (min, max))
        centre = Matrix.Translation((-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z))
        rotation = Euler([math.radians(a) for a in turn]).to_matrix().to_4x4()
        obj.parent = None
        obj.matrix_world = Matrix.Translation(at) @ rotation @ Matrix.Scale(scale, 4) @ centre @ world
        placed.append(obj)
    return placed


def build(name: str):
    prop = PROPS[name]
    asset, keep, budget = prop.asset, prop.keep, prop.tris
    log(name, asset)
    meshes = load(asset, prop.maps)
    if prop.colour:
        recolour(meshes, asset, prop.colour, prop.chroma, prop.contrast, prop.grain)
    if prop.grain:
        add_grain(meshes, asset, prop.grain)
    if prop.poses:
        meshes = pose(meshes, prop.poses)
    kept = [o for o in meshes if not keep or any(fnmatch.fnmatchcase(o.name, k) for k in keep)]
    if not kept:
        raise SystemExit(f"{name}: no parts match {keep}")
    pivot = kept[0].matrix_world.translation.copy()
    # Unparent first, so a kept part keeps its place when the rest is deleted.
    for obj in kept:
        world = obj.matrix_world.copy()
        obj.parent = None
        obj.matrix_world = world
    for obj in bpy.data.objects:
        if obj not in kept:
            bpy.data.objects.remove(obj, do_unlink=True)
    bpy.ops.object.select_all(action="DESELECT")
    for obj in kept:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = kept[0]
    if len(kept) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if obj.data.shape_keys:
        obj.shape_key_clear()  # keeps the rest shape; decimating needs none
    before = triangles(obj)
    if before > budget or prop.flat:
        weld(obj)
        if prop.flat:
            merge_flat(obj)
        if triangles(obj) > budget:
            modifier = obj.modifiers.new("Decimate", "DECIMATE")
            modifier.decimate_type = "COLLAPSE"
            modifier.ratio = budget / triangles(obj)
            modifier.use_collapse_triangulate = True
            bpy.ops.object.modifier_apply(modifier=modifier.name)
        # The source's normals no longer fit the cut mesh; take them from its
        # own angles (about 34 degrees counts as a hard edge).
        if obj.data.has_custom_normals:
            bpy.ops.mesh.customdata_custom_splitnormals_clear()
        bpy.ops.object.shade_smooth_by_angle(angle=0.6)
    # Origin at the bottom centre, so a prop stands on the floor where it is
    # placed, or at the joint of a kit piece, so the kit snaps together.
    corners = [obj.matrix_world @ v.co for v in obj.data.vertices]
    min_x = min(c.x for c in corners)
    max_x = max(c.x for c in corners)
    min_y = min(c.y for c in corners)
    max_y = max(c.y for c in corners)
    min_z = min(c.z for c in corners)
    if prop.origin:
        offset = tuple(-c for c in (pivot if prop.origin == "pivot" else prop.origin))
    else:
        offset = (-(min_x + max_x) / 2, -(min_y + max_y) / 2, -min_z)
    for v in obj.data.vertices:
        v.co.x += offset[0]
        v.co.y += offset[1]
        v.co.z += offset[2]
    if prop.height:
        # A few sources are authored at the wrong scale; set the real height.
        factor = prop.height / obj.dimensions.z
        for v in obj.data.vertices:
            v.co *= factor
        obj.data.update()
    log(f"  {before} -> {triangles(obj)} triangles, size {tuple(round(d, 2) for d in obj.dimensions)}")
    target = OUT / folder(name) / f"{name}.gltf"
    target.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(target),
        export_format="GLTF_SEPARATE",
        export_yup=True,
        export_tangents=True,
        export_image_format="AUTO",
    )
    cut_out(target, asset)
    settle_opaque(target)


def settle_opaque(target: Path) -> None:
    """A material marked as blended whose colour is opaque everywhere (the
    factory windows' dirty panes: the source keeps their alpha in a map its
    glTF leaves out) looks solid anyway, but would draw in the transparent
    pass, unsorted and without depth. Make it opaque, on the JPEG the exporter
    wrote for the same texture's solid parts if there is one."""
    data = json.loads(target.read_text())
    images = data.get("images", [])
    changed = False
    for material in data.get("materials", []):
        pbr = material.get("pbrMetallicRoughness", {})
        colour = pbr.get("baseColorTexture")
        if material.get("alphaMode") != "BLEND" or colour is None:
            continue
        if pbr.get("baseColorFactor", [1, 1, 1, 1])[3] < 1:
            continue
        texture = data["textures"][colour["index"]]
        uri = images[texture["source"]]["uri"]
        if min(list(bpy.data.images.load(str(target.parent / uri)).pixels)[3::4]) < 1:
            continue
        del material["alphaMode"]
        solid = [i for i, image in enumerate(images) if image["uri"] == f"{Path(uri).stem}.jpg"]
        if solid:
            texture["source"] = solid[0]
            images[:] = [i if i["uri"] != uri else images[solid[0]] for i in images]
        changed = True
        log(f"  {material['name']} has no alpha: opaque")
    if changed:
        target.write_text(json.dumps(data, indent=2))
        drop_unused(target.parent)


def drop_unused(folder: Path) -> None:
    """Deletes the images in a prop's folder that none of its glTFs use."""
    used = set()
    for gltf in folder.glob("*.gltf"):
        used |= {i.get("uri") for i in json.loads(gltf.read_text()).get("images", [])}
    for path in folder.iterdir():
        if path.suffix in (".png", ".jpg") and path.name not in used:
            path.unlink()
            Path(f"{path}.import").unlink(missing_ok=True)


def alpha_map(asset: str, material: str) -> Path | None:
    """The source's separate alpha map for a material, if it has one. Poly Haven
    leaves alpha out of its glTF packages, so a chain-link fence or a crate's
    holes come out solid without it. Maps are keyed `alpha` (or `opacity`) for
    an asset's own material and `<part>_alpha` for a material named
    `<asset>_<part>`."""
    info = json.loads((CACHE / asset / "files.json").read_text())
    part = material[len(asset) + 1 :].lower() if material.startswith(asset + "_") else ""
    keys = {key.lower(): key for key in info}
    for kind in ("alpha", "opacity"):
        key = keys.get(f"{part}_{kind}" if part else kind)
        maps = info.get(key, {})
        if "1k" in maps and "png" in maps["1k"]:
            url = maps["1k"]["png"]["url"]
            path = CACHE / asset / "maps" / Path(url).name
            fetch(url, path)
            return path
    return None


def cut_out(target: Path, asset: str) -> None:
    """Turns the see-through parts of a prop (wire mesh, crate holes, speaker
    grilles) from alpha blending into an alpha cut-out at 0.5, with the alpha
    map packed into the colour texture: cut-outs sort correctly, cast shadows,
    and bake. Glass (a material with "glass" in its name or a colour alpha
    below 1) stays blended."""
    data = json.loads(target.read_text())
    changed = False
    for material in data.get("materials", []):
        if material.get("alphaMode") not in ("BLEND", "MASK"):
            continue
        pbr = material.get("pbrMetallicRoughness", {})
        if "glass" in material["name"].lower() or pbr.get("baseColorFactor", [1, 1, 1, 1])[3] < 1:
            continue
        mask = alpha_map(asset, material["name"])
        colour = pbr.get("baseColorTexture")
        if mask is None or colour is None:
            continue
        image = data["images"][data["textures"][colour["index"]]["source"]]
        source = target.parent / image["uri"]
        out = source.with_name(f"{source.stem}_cutout.png")
        rgba = bpy.data.images.load(str(source))
        alpha = bpy.data.images.load(str(mask))
        alpha.scale(rgba.size[0], rgba.size[1])
        pixels = list(rgba.pixels)
        pixels[3::4] = list(alpha.pixels)[0::4]
        packed = bpy.data.images.new(out.stem, rgba.size[0], rgba.size[1], alpha=True)
        packed.pixels.foreach_set(pixels)
        packed.filepath_raw = str(out)
        packed.file_format = "PNG"
        packed.save()
        image["uri"] = out.name
        image["mimeType"] = "image/png"
        material["alphaMode"] = "MASK"
        material["alphaCutoff"] = 0.5
        changed = True
        log(f"  cut out {material['name']} with {mask.name}")
    if not changed:
        return
    target.write_text(json.dumps(data, indent=2))
    drop_unused(target.parent)  # the uncut colour map


def main():
    args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    if args and args[0] == "--inspect":
        inspect(args[1:] or list(PROPS))
        return
    for name in args or [n for n, p in PROPS.items() if not p.generator]:
        build(name)
    log("done")


main()
