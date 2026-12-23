"""Build Saffron's meshes in Blender from tools/saffron_layout.py. Runs inside
Blender (4.2+):

    blender -b --python tools/build_saffron_city.py

Slamcity's pipeline (tools/build_slamcity_city.py, whose geometry and
material code this reuses): every visual part of the layout and every model it
places (tools/saffron_models.py) is generated, merged by chunk of the map and
by material, and written to godot/assets/maps/saffron/city.gltf. Each mesh
keeps its material's name, and the import script (godot/tools/saffron_import.gd)
swaps in the matching material from godot/materials/saffron/ or world/.

Chunks split the map in a 3 x 2 grid (west, centre, east by north, south);
`far_*` holds everything outside the boundary, by quadrant; `_detail` chunks
hold small things that cast no shadow and are hidden at a distance; every
other chunk gets a `_shadow` twin that casts its shadows in one draw.

The lit chunks carry their own lightmap UVs (tools/saffron_unwrap.py), so a
bake made on one machine fits the meshes on every other; city.lightmap.json
holds each one's lightmap size.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import bpy

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))

import saffron_looks as SL  # noqa: E402
import world_looks as W  # noqa: E402

# Slamcity's material folding reads its look table by name when it is
# imported; point it at ours first. A few looks are tuned for this map's low
# sun, which turns a saturated plaster to poster paint: strong colour is for
# doors and cloth.
for name, change in {
        "pl_ochre": {"tint": (0.80, 0.65, 0.44)}, "pl_saffron": {"tint": (0.84, 0.62, 0.34)},
        "pl_terracotta": {"tint": (0.68, 0.48, 0.37)}, "pl_rose": {"tint": (0.79, 0.64, 0.55)},
        "pl_blue": {"tint": (0.42, 0.56, 0.62)}, "pl_mud": {"tint": (0.62, 0.51, 0.39)},
        "pl_indigo": {"tint": (0.26, 0.35, 0.48)}, "ashlar": {"tint": (0.96, 0.95, 0.94)},
        "cement_tile": {"size": 0.5, "tint": (0.86, 0.86, 0.84)}, "cement_tile_rose": {"size": 0.5, "tint": (0.84, 0.76, 0.70)},
        "pl_mint": {"tint": (0.63, 0.70, 0.62)}, "cl_red": {"color": (0.50, 0.13, 0.10)},
}.items():
    SL.LOOKS[name] = {**SL.LOOKS[name], **change}
W.SLAMCITY_LOOKS = SL.LOOKS

import build_slamcity_city as B  # noqa: E402
import saffron_checks as C  # noqa: E402
import saffron_layout as L  # noqa: E402
import saffron_models  # noqa: E402,F401  (registers the models)
import saffron_unwrap as U  # noqa: E402
import slamcity_models as M  # noqa: E402

OUT = REPO / "godot/assets/maps/saffron/city.gltf"
SIZES = OUT.with_name("city.lightmap.json")
B.MATERIALS = REPO / "godot/materials/saffron"
DETAIL_CELL = 16.0
# A piece goes into its chunk's shadow proxy when it is at least this long and
# this thick (metres): walls, tanks, trucks, and machines, not pipes and rails.
SHADOW_MIN = 1.0
SHADOW_THIN = 0.12


def log(*args):
    print("[saffron]", *args, flush=True)


def chunk_of(centre, part) -> str:
    chunk = _chunk_of(centre, part)
    if chunk == "far":
        # By quadrant, so the renderer culls the ones behind the camera.
        x, _, z = centre
        far = "far_" + ("n" if z < 0.0 else "s") + ("w" if x < 0.0 else "e")
        return far + "_detail" if part.get("detail") else far
    return chunk


def _chunk_of(centre, part) -> str:
    x, _, z = centre
    x0, x1, z0, z1 = L.BOUNDS
    if part.get("chunk"):
        return part["chunk"]
    if x < x0 + 0.5 or x > x1 - 0.5 or z < z0 + 0.5 or z > z1 - 0.5:
        return "far"
    if part.get("detail"):
        # A chunk of detail takes one probe reading, at its middle: what lies in
        # a room must not share it with the street outside.
        for name, at, size, *_ in L.REVERB_ROOMS:
            if name != "Courtyard" and all(abs(p - c) < s / 2 + 0.3 for p, c, s in zip(centre, at, size)):
                return f"r_{name.lower()}_detail"
        return f"g{int((x - x0 + 6.0) // DETAIL_CELL)}_{int((z - z0 + 6.0) // DETAIL_CELL)}_detail"
    col = "w" if x < -14.0 else "e" if x > 14.0 else "c"
    row = "n" if z < 0.0 else "s"
    return col + row


class FarModel(M.Model):
    """A far placement's model, built coarser: half the sides on cylinders,
    tubes, and lathed rings, one subdivision level, and none of the fittings
    too small to make out past 40 m. Builders that know read `coarse` and
    leave out what only shows up close."""

    coarse = True

    def _add(self, part, detail):
        part = dict(part)
        kind = part["kind"]
        if kind == "text" and part["size"] < 0.3:
            return
        if "sides" in part:
            part["sides"] = max(6, part["sides"] // 2)
        if "levels" in part:
            part["levels"] = min(part["levels"], 1)
        if kind == "cyl" and detail and part["r"] < 0.04:
            return
        if kind == "box" and detail:
            (x0, y0, z0), (x1, y1, z1) = part["min"], part["max"]
            if max(x1 - x0, y1 - y0, z1 - z0) < 0.3:
                return
        if kind == "hull":
            pts = part["points"]
            span = max(max(p[i] for p in pts) - min(p[i] for p in pts) for i in range(3))
            if detail and span < 0.15:
                return
            if len(pts) > 24:
                part["points"] = pts[::2]
        super()._add(part, detail)


class Materials(B.Materials):
    """Slamcity's folding, plus the looks only Saffron has (saffron_looks.py)."""

    def resolve(self, look: str):
        special = SL.resolve_special(look)
        if special is None:
            return super().resolve(look)
        self.used.add(special[0])
        return special

    def _material(self, name: str) -> str | None:
        return SL.special_material(name) or super()._material(name)


def geometry(part) -> B.Geo:
    """`part_geo`, plus the masonry kit's meshes (tools/saffron_masonry.py):
    explicit faces, with a tint and wear per vertex. Wear (how broken the
    plaster is, how much dust lies there) goes in the first UV set, which the
    world shaders leave alone."""
    if part["kind"] != "mesh":
        return B.part_geo(part)
    geo = B.Geo()
    faces = part["faces"]
    wear = part.get("wear")
    uvs = [[wear[i] for i in f] for f in faces] if wear else None
    mix = part.get("mix")
    geo.add(part["look"], part["verts"], faces, part.get("smooth", False), uvs, ("mix", mix) if mix else None)
    return geo


def lit(chunk: str) -> bool:
    """Whether a chunk is baked into the lightmap."""
    return not chunk.endswith(("_detail", "_shadow")) and not chunk.startswith("far")


def main():
    B.RECTS = B.atlas_rects()
    M.RECTS = B.RECTS
    L.build()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    accs: dict[tuple[str, str], B.Acc] = {}
    mats = Materials()

    pieces: dict[tuple[str, str], list] = {}

    def shade(default, mix):
        """Per-vertex colours for a `shaded` part: the look's tint (and its
        roughness in alpha) blended toward each vertex's colour by its weight."""
        out = []
        for r, g, b, w, rough in mix:
            target = (B.linear(r), B.linear(g), B.linear(b))
            out.append(tuple(d + (t - d) * w for d, t in zip(default[:3], target))
                       + (default[3] * (1.0 + (rough - 1.0) * w),))
        return out

    def emit(geo: B.Geo, chunk: str):
        for look, verts, faces, smooth, uvs, color in geo.pieces:
            if not faces:
                continue
            if look in SL.SHADOW_ONLY:
                accs.setdefault((chunk + "_shadow", "shadow_proxy"), B.Acc()).add(verts, faces)
                continue
            name, default = mats.resolve(look)
            if isinstance(color, tuple) and color and color[0] == "mix":
                color = shade(default, color[1])
            accs.setdefault((chunk, name), B.Acc()).add(verts, faces, smooth, uvs, color or default)
            if lit(chunk):
                pieces.setdefault((chunk, name), []).append((verts, faces))
            # Shadow proxies: the opaque pieces at least SHADOW_MIN across.
            if not lit(chunk) or look in SL.SEE_THROUGH or name in SL.SEE_THROUGH:
                continue
            spans = [max(v[i] for v in verts) - min(v[i] for v in verts) for i in range(3)]
            if max(spans) >= SHADOW_MIN and (min(spans) >= SHADOW_THIN or len(faces) > 6):
                accs.setdefault((chunk + "_shadow", "shadow_proxy"), B.Acc()).add(verts, faces)

    log(f"{len(L.PARTS)} parts, {len(L.PLACED)} placed models")
    for part in L.PARTS:
        geo = geometry(part)
        emit(geo, chunk_of(B.centre_of(geo), part))

    missing = set()
    model_cache: dict = {}
    placements = []
    for placed in L.PLACED:
        name = placed["model"]
        builder = M.MODELS.get(name)
        if builder is None:
            missing.add(name)
            continue
        args = dict(placed["params"])
        if "to" in args:
            args["to"] = tuple(t - p for t, p in zip(args["to"], placed["pos"]))
        far = chunk_of(placed["pos"], {"chunk": placed.get("chunk")}).startswith("far")
        key = (name, json.dumps(args, sort_keys=True), far)
        if key not in model_cache:
            model = (FarModel if far else M.Model)(B.part_geo)
            model.lite = args.pop("lite", False)
            builder(model, **args)
            model_cache[key] = model
        placements.append((placed, key))
    if missing:
        raise SystemExit(f"missing models: {', '.join(sorted(missing))}")

    for placed, key in placements:
        model = model_cache[key]
        mat = B.yaw_matrix(placed["pos"], placed["yaw"], placed["scale"], placed.get("pitch", 0.0))
        for detail, geo in ((False, model.main), (True, model.detail)):
            world = B.Geo()
            world.extend(geo, mat)
            if not world.pieces:
                continue
            hint = {"detail": detail or placed["detail"]}
            if placed.get("chunk"):
                hint["chunk"] = placed["chunk"]
            emit(world, chunk_of(placed["pos"], hint))

    mats.used.add("shadow_proxy")

    by_chunk: dict[str, list] = {}
    for (chunk, look), acc in accs.items():
        by_chunk.setdefault(chunk, []).append((look, acc))
    materials = {}
    sizes = {}
    total = 0
    for chunk, items in sorted(by_chunk.items()):
        verts, colors, faces, smooth, mat_index, uv_faces = [], [], [], [], [], []
        mesh = bpy.data.meshes.new(chunk)
        for look, acc in sorted(items):
            if look not in materials:
                materials[look] = bpy.data.materials.new(look)
            mesh.materials.append(materials[look])
            slot = len(mesh.materials) - 1
            base = len(verts)
            verts.extend(acc.verts)
            # Godot stores a vertex colour in eight bits a channel, and a tint
            # over 1 wraps round to nothing.
            colors.extend(tuple(min(1.0, max(0.0, c)) for c in color) for color in acc.colors)
            for face, sm, uv in zip(acc.faces, acc.smooth, acc.uvs):
                faces.append(tuple(base + i for i in face))
                smooth.append(sm)
                mat_index.append(slot)
                uv_faces.append(uv)
        centre = [(min(v[i] for v in verts) + max(v[i] for v in verts)) / 2 for i in range(3)]
        cx, cy, cz = centre
        mesh.from_pydata([(x - cx, -(z - cz), y - cy) for x, y, z in verts], [], faces)
        # A shadow proxy needs positions only: smooth, its corners stay shared
        # (a quarter of the vertices), and it carries no UVs and no colour.
        proxy = chunk.endswith("_shadow")
        mesh.polygons.foreach_set("use_smooth", [True] * len(smooth) if proxy else smooth)
        mesh.polygons.foreach_set("material_index", mat_index)
        if not proxy:
            data = mesh.uv_layers.new(name="UVMap").data
            for poly, uv in zip(mesh.polygons, uv_faces):
                for k in range(poly.loop_total):
                    u, v = uv[k] if uv else (0.0, 0.0)
                    data[poly.loop_start + k].uv = (u, 1.0 - v)
        if lit(chunk):
            # Same order as the loop above: by material, then piece by piece.
            unwrapped, sizes[chunk] = U.unwrap([p for look, _ in sorted(items) for p in pieces[(chunk, look)]])
            corners = [uv for piece in unwrapped for face in piece for uv in face]
            layer = mesh.uv_layers.new(name="Lightmap").data
            layer.foreach_set("uv", [c for u, v in corners for c in (u, 1.0 - v)])
        if not proxy:
            attr = mesh.color_attributes.new("Color", "FLOAT_COLOR", "POINT")
            attr.data.foreach_set("color", [c for col in colors for c in col])
        mesh.update()
        obj = bpy.data.objects.new(chunk, mesh)
        obj.location = (cx, -cz, cy)
        bpy.context.scene.collection.objects.link(obj)
        tris = sum(len(p.vertices) - 2 for p in mesh.polygons)
        total += tris
        log(f"  {chunk}: {len(items)} materials, {tris} triangles, lightmap {sizes.get(chunk)}")
    log(f"total {total} triangles, {len(materials)} materials")
    mats.write()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(OUT),
        export_format="GLTF_SEPARATE",
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_vertex_color="ACTIVE",
        export_apply=False,
        export_yup=True,
    )
    # Godot imports again only when the .gltf itself changes, and new paint or
    # lightmap coordinates alone change just the .bin: carry its hash.
    gltf = json.loads(OUT.read_text())
    gltf["asset"]["extras"] = {"bin": hashlib.sha256(OUT.with_suffix(".bin").read_bytes()).hexdigest()[:16]}
    OUT.write_text(json.dumps(gltf, separators=(",", ":")))
    SIZES.write_text(json.dumps(sizes, indent=1, sort_keys=True) + "\n")
    C.MESH_HASH.write_text(C.mesh_hash() + "\n")
    log(f"wrote {OUT.relative_to(REPO)}")


if __name__ == "__main__":
    main()
