"""The first-person weapons' tiling micro-detail (`shaders/viewmodel.gdshader`).

A weapon's 2K atlas holds 2 to 4.5 texels per millimetre, which smears once
a surface comes within a few centimetres of the eye (an AK's dust cover on
its irons). Like the detail maps on Modern Warfare's weapons, every weapon
material also samples one small tiling texture at about 20 texels per
millimetre: fine stipple in the normal and roughness, and faint scratches.

Two jobs, both run by tools/build_weapons.sh:

- `build_texture()` (in Blender, `blender -b -P tools/weapon_detail.py`)
  packs `godot/assets/weapons/shared/detail.png` from two pinned CC0
  ambientCG scans (tools/fetch_weapon_sources.py): R and G the stipple of
  Metal028's normal map (x and y, strengthened), B the roughness of
  Metal038's scratched steel, strengthened and centred on mid-grey.
- `repeat(glb, material)` (plain Python, also used by build_weapons'
  `write_material`): how many times a material's UV square repeats the tile,
  from the glb's UV area per surface area, so the tile spans `TILE_M` on
  every weapon whatever its atlas density. `python3 tools/weapon_detail.py
  --stamp` writes it into every weapon material (`metadata/detail_repeat`).
"""

from __future__ import annotations

import json
import re
import struct
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent.parent
WEAPONS_DIR = REPO / "godot/assets/weapons"
SOURCES = Path.home() / ".cache/shooter-weapons/sources"
OUT = WEAPONS_DIR / "shared/detail.png"
# The tile's size on the weapon (m): 1024 texels over 5 cm is about 20 texels
# per millimetre.
TILE_M = 0.05
# Metal028's normal map is very flat and Metal038's roughness varies little:
# both are strengthened this much.
NORMAL_GAIN = 4.0
ROUGH_GAIN = 6.0


def _load_glb(path: Path):
    data = path.read_bytes()
    length = struct.unpack("<I", data[12:16])[0]
    doc = json.loads(data[20 : 20 + length])
    offset = 20 + length
    size = struct.unpack("<I", data[offset : offset + 4])[0]
    return doc, data[offset + 8 : offset + 8 + size]


def _accessor(doc, blob, index):
    acc = doc["accessors"][index]
    view = doc["bufferViews"][acc["bufferView"]]
    width = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[acc["type"]]
    dtype = {5126: np.float32, 5125: np.uint32, 5123: np.uint16, 5121: np.uint8}[acc["componentType"]]
    start = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
    return np.frombuffer(blob, dtype=dtype, count=acc["count"] * width, offset=start).reshape(-1, width)


def _matrix(node) -> np.ndarray:
    if "matrix" in node:
        return np.array(node["matrix"], dtype=float).reshape(4, 4).T
    x, y, z, w = node.get("rotation", (0.0, 0.0, 0.0, 1.0))
    rotation = np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ])
    out = np.eye(4)
    out[:3, :3] = rotation * np.array(node.get("scale", (1.0, 1.0, 1.0)))
    out[:3, 3] = node.get("translation", (0.0, 0.0, 0.0))
    return out


def uv_per_metre(glb: Path, material: str) -> float:
    """Mean UV units per metre over a material's first-person surfaces (the
    `World*` nodes other players see are left out)."""
    doc, blob = _load_glb(glb)
    sums = [0.0, 0.0]

    def visit(index, parent):
        node = doc["nodes"][index]
        world = parent @ _matrix(node)
        if "mesh" in node and not node.get("name", "").startswith("World"):
            for prim in doc["meshes"][node["mesh"]]["primitives"]:
                attributes = prim["attributes"]
                if "TEXCOORD_0" not in attributes or "indices" not in prim or "material" not in prim:
                    continue
                if doc["materials"][prim["material"]].get("name") != material:
                    continue
                points = _accessor(doc, blob, attributes["POSITION"]).astype(float) @ world[:3, :3].T
                uv = _accessor(doc, blob, attributes["TEXCOORD_0"]).astype(float)
                tris = _accessor(doc, blob, prim["indices"]).reshape(-1, 3).astype(int)
                a, b, c = (points[tris[:, k]] for k in range(3))
                sums[1] += np.linalg.norm(np.cross(b - a, c - a), axis=1).sum() / 2
                e1, e2 = uv[tris[:, 1]] - uv[tris[:, 0]], uv[tris[:, 2]] - uv[tris[:, 0]]
                sums[0] += np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]).sum() / 2
        for child in node.get("children", []):
            visit(child, world)

    for root in doc["scenes"][doc.get("scene", 0)]["nodes"]:
        visit(root, np.eye(4))
    return float(np.sqrt(sums[0] / sums[1])) if sums[1] > 0 else 0.0


def repeat(glb: Path, material: str) -> float:
    """How many tiles span the material's UV square (0: no UVs to tile)."""
    density = uv_per_metre(glb, material)
    return round(1.0 / (density * TILE_M), 2) if density > 0 else 0.0


# Each weapon material file and the glb material it paints.
def _materials():
    for tres in sorted(WEAPONS_DIR.glob("*/*.tres")):
        if tres.parent.name == "shared":
            continue
        stem = tres.stem
        folder = tres.parent
        for suffix, material in (("_scope", "Scope"), ("_drum", "Drum"), ("_cover", "Cover")):
            if stem.endswith(suffix):
                yield tres, folder / f"{stem[: -len(suffix)]}.glb", material
                break
        else:
            yield tres, folder / f"{stem}.glb", "Weapon"


def stamp_line(value: float) -> str:
    return f"metadata/detail_repeat = {value}\n"


def stamp():
    for tres, glb, material in _materials():
        if not glb.exists():
            continue
        value = repeat(glb, material)
        text = re.sub(r"metadata/detail_repeat = .*\n", "", tres.read_text())
        if value > 0:
            text = text.rstrip("\n") + "\n" + stamp_line(value)
        tres.write_text(text)
        print(f"{tres.relative_to(REPO)}: {value}")


def build_texture():
    import bpy  # noqa: PLC0415 (only inside Blender)

    def load(path: Path) -> np.ndarray:
        image = bpy.data.images.load(str(path))
        image.colorspace_settings.name = "Non-Color"
        w, h = image.size
        pixels = np.empty(w * h * 4, dtype=np.float32)
        image.pixels.foreach_get(pixels)
        bpy.data.images.remove(image)
        return pixels.reshape(h, w, 4)

    normal = load(SOURCES / "Metal028_1K-JPG/Metal028_1K-JPG_NormalGL.jpg")
    rough = load(SOURCES / "Metal038_1K-JPG/Metal038_1K-JPG_Roughness.jpg")[..., 0]
    xy = np.clip((normal[..., :2] - 0.5) * NORMAL_GAIN + 0.5, 0.0, 1.0)
    rough = np.clip((rough - rough.mean()) * ROUGH_GAIN + 0.5, 0.0, 1.0)
    rgba = np.concatenate([xy, rough[..., None], np.ones_like(rough)[..., None]], axis=2)
    size = rgba.shape[0]
    image = bpy.data.images.new("detail_out", size, size, alpha=False)
    image.colorspace_settings.name = "Non-Color"
    image.pixels.foreach_set(rgba.astype(np.float32).ravel())
    image.filepath_raw = str(OUT)
    image.file_format = "PNG"
    image.save()
    bpy.data.images.remove(image)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    if "--stamp" in sys.argv:
        stamp()
    else:
        build_texture()
