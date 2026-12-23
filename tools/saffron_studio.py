"""Build Saffron's models one by one for looking at (runs inside Blender):

    blender -b --python tools/saffron_studio.py -- OUT_DIR [--only name,name] [--street]

Writes OUT_DIR/models/<name>_<n>.glb for every sample in
saffron_models.SAMPLES, their materials to OUT_DIR/materials/, and
OUT_DIR/index.json (parameters, size, triangles). Then
godot/tests/capture_saffron_models.gd photographs them in the map's light.
With no --only it also rewrites the catalogue table in
tools/saffron_models.py. Nothing here goes into the game.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import bpy

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))

import world_looks as W  # noqa: E402

import saffron_looks as SL  # noqa: E402

W.SLAMCITY_LOOKS = SL.LOOKS
import build_slamcity_city as B  # noqa: E402
import slamcity_models as M  # noqa: E402

import saffron_models as SM  # noqa: E402


class Materials(B.Materials):
    """The shared material folding plus Saffron's own materials."""

    def resolve(self, look):
        own = SL.resolve_special(look)
        if own is None:
            return super().resolve(look)
        self.used.add(own[0])
        return own

    def _material(self, name):
        return SL.special_material(name) or super()._material(name)


class Coarse(M.Model):
    coarse = True


def mesh_of(name, geos, mats):
    accs = {}
    for geo in geos:
        for look, verts, faces, smooth, uvs, color in geo.pieces:
            if look in SL.SHADOW_ONLY:
                continue
            mat, default = mats.resolve(look)
            accs.setdefault(mat, B.Acc()).add(verts, faces, smooth, uvs, color or default)
    verts, colors, faces, smooth, slots, uvs = [], [], [], [], [], []
    mesh = bpy.data.meshes.new(name)
    for look, acc in sorted(accs.items()):
        mesh.materials.append(bpy.data.materials.get(look) or bpy.data.materials.new(look))
        base = len(verts)
        verts += acc.verts
        colors += acc.colors
        for f, sm, uv in zip(acc.faces, acc.smooth, acc.uvs):
            faces.append(tuple(base + i for i in f))
            smooth.append(sm)
            slots.append(len(mesh.materials) - 1)
            uvs.append(uv)
    mesh.from_pydata([(x, -z, y) for x, y, z in verts], [], faces)
    mesh.polygons.foreach_set("use_smooth", smooth)
    mesh.polygons.foreach_set("material_index", slots)
    layer = mesh.uv_layers.new(name="UVMap").data
    for poly, uv in zip(mesh.polygons, uvs):
        for k in range(poly.loop_total):
            u, v = uv[k] if uv else (0.0, 0.0)
            layer[poly.loop_start + k].uv = (u, 1.0 - v)
    attr = mesh.color_attributes.new("Color", "FLOAT_COLOR", "POINT")
    attr.data.foreach_set("color", [c for col in colors for c in col])
    mesh.validate(clean_customdata=False)
    mesh.update()
    size = [[round(min(v[i] for v in verts), 2), round(max(v[i] for v in verts), 2)] for i in range(3)]
    return mesh, size, sum(len(f) - 2 for f in faces)


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    out = Path(args[0]).resolve()
    only = args[args.index("--only") + 1].split(",") if "--only" in args else None
    (out / "models").mkdir(parents=True, exist_ok=True)
    B.MATERIALS = out / "materials"
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = Materials()
    index_path = out / "index.json"
    index = json.loads(index_path.read_text()) if index_path.exists() and only else {}
    jobs = []
    for name, samples in SM.SAMPLES.items():
        if only and name not in only:
            continue
        jobs += [(name, i, params) for i, params in enumerate(samples)]
    if not only or "street" in only:
        jobs.append(("street", 0, None))
    for name, i, params in jobs:
        key = f"{name}_{i}"
        model = M.Model(B.part_geo)
        if name == "street":
            SM.street(model, M.MODELS)
        else:
            M.MODELS["saf_" + name](model, **params)
        mesh, size, tris = mesh_of(key, (model.main, model.detail), mats)
        obj = bpy.data.objects.new(key, mesh)
        bpy.context.scene.collection.objects.link(obj)
        for o in bpy.context.scene.objects:
            o.select_set(o is obj)
        bpy.ops.export_scene.gltf(filepath=str(out / "models" / f"{key}.glb"), export_format="GLB", use_selection=True, export_normals=True,
                                  export_materials="EXPORT", export_vertex_color="ACTIVE", export_yup=True)
        bpy.data.objects.remove(obj)
        far = None
        if params is not None:
            coarse_model = Coarse(B.part_geo)
            M.MODELS["saf_" + name](coarse_model, **params)
            far = sum(len(f) - 2 for g in (coarse_model.main, coarse_model.detail) for p in g.pieces for f in p[2])
        index[key] = {"name": name, "params": params or {}, "size": size, "triangles": tris, "coarse": far}
        print(f"[studio] {key}: {tris} triangles (far {far}), {size}", flush=True)
    # `write` empties its folder first: keep the materials of earlier runs.
    kept = {p.name: p.read_text() for p in B.MATERIALS.glob("*.tres")} if only else {}
    mats.write()
    for file, text in kept.items():
        if not (B.MATERIALS / file).exists():
            (B.MATERIALS / file).write_text(text)
    index_path.write_text(json.dumps(index, indent=1))
    if not only:
        SM.write_catalogue(index)


if __name__ == "__main__":
    main()
