"""What the small things are made of: CC0 scans from Poly Haven, balanced to a
colour, with worn edges, grime in the corners and prints. tools/lived_in/bake.py
bakes them into the atlases. Colours are linear."""

from __future__ import annotations

import os
import json
import urllib.request
from pathlib import Path

import bpy
import numpy as np

CACHE = Path.home() / ".cache/shooter-props"
PRINTS = CACHE / "lived_in_prints"
USER_AGENT = "shooter-asset-pipeline"
SHARED = ("rope", "net", "net_heap", "glass")  # not baked: their own tiling sheets
_made: dict = {}


def fetch(url: str, path: Path) -> Path:
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        print("  downloading", url, flush=True)
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(request, timeout=300) as response:
            part = path.with_suffix(f".{os.getpid()}.part")  # two builds may want it at once
            part.write_bytes(response.read())
            part.replace(path)
    return path


def scan(asset: str, kind: str):
    """A Poly Haven texture's 1K map ("Diffuse", "Rough", "nor_gl")."""
    folder = CACHE / "textures" / asset
    info = json.loads(fetch(f"https://api.polyhaven.com/files/{asset}", folder / "files.json").read_text())
    # A few fabrics come in several dyes instead of one "Diffuse".
    found = next(k for k in ((kind, "col1", "col_01", "col_1") if kind == "Diffuse" else (kind,)) if k in info)
    url = info[found]["1k"]["jpg"]["url"]
    image = bpy.data.images.load(str(fetch(url, folder / Path(url).name)), check_existing=True)
    image.colorspace_settings.name = "sRGB" if kind == "Diffuse" else "Non-Color"
    return image


def mean(image) -> np.ndarray:
    """Its mean linear colour."""
    pixels = np.empty(image.size[0] * image.size[1] * 4, np.float32)
    image.pixels.foreach_get(pixels)
    rgb = pixels.reshape(-1, 4)[::7, :3]
    if image.colorspace_settings.name == "sRGB":
        rgb = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    return np.maximum(rgb.mean(0), 1e-3)


class Nodes:
    def __init__(self, material):
        material.use_nodes = True
        self.tree = material.node_tree
        self.tree.nodes.clear()

    def add(self, kind, inputs=None, **settings):
        node = self.tree.nodes.new(kind)
        for key, value in settings.items():
            setattr(node, key, value)
        for key, value in (inputs or {}).items():
            self.set(node.inputs[key], value)
        return node

    def set(self, socket, value):
        if isinstance(value, bpy.types.NodeSocket):
            self.tree.links.new(value, socket)
        elif isinstance(value, (tuple, list)) and socket.type == "RGBA" and len(value) == 3:
            socket.default_value = (*value, 1.0)
        else:
            socket.default_value = value

    def math(self, op, a, b=0.0, clamp=False):
        return self.add("ShaderNodeMath", {0: a, 1: b}, operation=op, use_clamp=clamp).outputs[0]

    def mix(self, factor, a, b, blend="MIX"):
        return self.add("ShaderNodeMixRGB", {0: factor, 1: a, 2: b}, blend_type=blend).outputs[0]

    def blend(self, factor, a, b):
        """Between two numbers."""
        return self.add("ShaderNodeMix", {0: factor, 2: a, 3: b}, data_type="FLOAT").outputs[0]

    def ramp(self, value, lo, hi):
        return self.add("ShaderNodeMapRange", {0: value, 1: lo, 2: hi, 3: 0.0, 4: 1.0}, interpolation_type="SMOOTHSTEP").outputs[0]

    def noise(self, wave, detail=4.0, rough=0.6):
        place = self.add("ShaderNodeNewGeometry").outputs["Position"]
        return self.add("ShaderNodeTexNoise", {"Vector": place, "Scale": 1.0 / wave, "Detail": detail, "Roughness": rough}).outputs[0]


def look(name, asset=None, colour=None, chroma=1.0, contrast=1.0, size=1.0, turn=0.0, rough=None, metal=0.0, bump=1.0,
         worn=None, wear=0.5, wear_at=0.004, worn_metal=0.0, worn_rough=0.6, grime=(0.03, 0.025, 0.02), dirt=0.5, dirt_at=0.06,
         patchy=0.25, patch=0.12, spots=None, spot=0.4, spot_wave=0.05, spot_rough=0.85, spot_metal=0.0,
         soft=0.0015, prn=None, prn_wear=0.35, prn_rough=None, foot=None,
         wrinkle=0.0):
    """A look. `asset` is the scan, `colour` the mean it is balanced to, `size`
    the metres its picture covers. `worn` shows on edges (`wear` how much, up to
    `wear_at` metres in), `grime` in the corners, `spots` in patches (rust);
    `soft` rounds the edges in the baked relief; `prn` is a picture laid over
    the printed face; `foot` = (height, amount) darkens the bottom; `wrinkle`
    creases cloth, mostly up and down."""
    if name in _made:
        return _made[name]
    material = bpy.data.materials.new(name)
    n = Nodes(material)
    normal = None
    base = colour or (0.5, 0.5, 0.5)
    roughness = 0.6 if rough is None else rough
    if asset:
        uv = n.add("ShaderNodeUVMap", uv_map="src").outputs[0]
        at = n.add("ShaderNodeMapping", {0: uv, 3: (1 / size, 1 / size, 1.0), 2: (0, 0, turn)}).outputs[0]
        picture = scan(asset, "Diffuse")
        base = n.add("ShaderNodeTexImage", {0: at}, image=picture).outputs[0]
        average = mean(picture)
        if chroma < 1.0:
            grey = float(average @ np.array([0.2126, 0.7152, 0.0722]))
            average = grey + (average - grey) * chroma
        if chroma != 1.0 or contrast != 1.0:
            base = n.add("ShaderNodeHueSaturation", {"Saturation": chroma, "Color": base}).outputs[0]
        if contrast != 1.0:
            base = n.mix(1.0 - contrast, base, tuple(float(c) for c in average))
        if colour:
            factor = [float(c / a) for c, a in zip(colour, average)]
            base = n.add("ShaderNodeVectorMath", {0: base, 1: factor}, operation="MULTIPLY").outputs[0]
        rough_map = scan(asset, "Rough")
        found = n.add("ShaderNodeTexImage", {0: at}, image=rough_map).outputs[0]
        roughness = found if rough is None else n.math("MULTIPLY", found, rough / float(mean(rough_map)[0]), clamp=True)
        relief = n.add("ShaderNodeTexImage", {0: at}, image=scan(asset, "nor_gl")).outputs[0]
        normal = n.add("ShaderNodeNormalMap", {0: bump, 1: relief}, uv_map="src").outputs[0]
    metallic = metal
    if patchy:
        shade = n.math("ADD", n.math("MULTIPLY", n.noise(patch), 2 * patchy), 1 - patchy)
        base = n.add("ShaderNodeVectorMath", {0: base, "Scale": shade}, operation="SCALE").outputs[0]
        roughness = n.math("ADD", roughness, n.math("MULTIPLY", n.math("SUBTRACT", n.noise(patch * 0.6), 0.5), 0.5 * patchy), clamp=True)
    if prn:
        uv = n.add("ShaderNodeUVMap", uv_map="prn").outputs[0]
        picture = bpy.data.images.load(str(PRINTS / f"{prn}.png"), check_existing=True)
        picture.alpha_mode = "CHANNEL_PACKED"
        node = n.add("ShaderNodeTexImage", {0: uv}, image=picture, extension="CLIP", interpolation="Cubic")
        faded = n.math("SUBTRACT", 1.0, n.math("MULTIPLY", n.ramp(n.noise(0.012, 6.0), 0.45, 0.62), prn_wear))
        ink = n.math("MULTIPLY", node.outputs[1], faded)
        base = n.mix(ink, base, node.outputs[0])
        if prn_rough is not None:
            roughness = n.blend(ink, roughness, prn_rough)
    if spots:
        mask = n.ramp(n.noise(spot_wave, 8.0, 0.65), 0.72 - spot * 0.4, 0.76 - spot * 0.36)
        base = n.mix(mask, base, n.mix(n.noise(0.008), tuple(c * 0.5 for c in spots), tuple(c * 1.5 for c in spots)))
        roughness = n.blend(mask, roughness, spot_rough)
        metallic = n.blend(mask, metallic, spot_metal)
    if worn:
        inside = n.add("ShaderNodeAmbientOcclusion", {"Distance": wear_at}, inside=True, samples=8, only_local=True).outputs["AO"]
        edge = n.math("ADD", n.math("SUBTRACT", 1.0, inside), n.math("MULTIPLY", n.math("SUBTRACT", n.noise(0.02, 6.0), 0.5), 0.9))
        mask = n.ramp(edge, 0.62 - wear * 0.5, 0.74 - wear * 0.5)
        base = n.mix(mask, base, n.mix(n.noise(0.006), tuple(c * 0.75 for c in worn), tuple(c * 1.25 for c in worn)))
        roughness = n.blend(mask, roughness, worn_rough)
        metallic = n.blend(mask, metallic, worn_metal)
    if dirt:
        open_ = n.add("ShaderNodeAmbientOcclusion", {"Distance": dirt_at}, samples=8).outputs["AO"]
        amount = n.math("MULTIPLY", n.math("SUBTRACT", 1.0, open_), n.math("ADD", n.noise(0.03, 6.0), 0.6))
        amount = n.math("MULTIPLY", amount, dirt * 1.3, clamp=True)
        base = n.mix(amount, base, grime)
        roughness = n.blend(amount, roughness, 0.9)
    if foot:
        height = n.add("ShaderNodeSeparateXYZ", {0: n.add("ShaderNodeNewGeometry").outputs["Position"]}).outputs[2]
        up = n.math("ADD", height, n.math("MULTIPLY", n.math("SUBTRACT", n.noise(0.03, 6.0), 0.5), foot[0]))
        base = n.mix(n.math("MULTIPLY", n.math("SUBTRACT", 1.0, n.ramp(up, 0.0, foot[0])), foot[1]), base, grime)
    if wrinkle:
        place = n.add("ShaderNodeNewGeometry").outputs["Position"]
        stretched = n.add("ShaderNodeVectorMath", {0: place, 1: (1.0, 1.0, 0.3)}, operation="MULTIPLY").outputs[0]
        warp = n.add("ShaderNodeTexNoise", {"Vector": stretched, "Scale": 9.0, "Detail": 3.0, "Roughness": 0.55, "Distortion": 1.2}).outputs[0]
        crease = n.math("ABSOLUTE", n.math("SUBTRACT", warp, 0.5))
        height = n.math("MULTIPLY", n.math("POWER", crease, 0.7), 0.03)
        normal = n.add("ShaderNodeBump", {"Strength": wrinkle, "Distance": 1.0, "Height": height, **({"Normal": normal} if normal else {})}).outputs[0]
    if soft:
        normal = n.add("ShaderNodeBevel", {"Radius": soft, **({"Normal": normal} if normal else {})}, samples=6).outputs[0]
    n.add("ShaderNodeOutputMaterial", {0: n.add(
        "ShaderNodeBsdfPrincipled",
        {"Base Color": base, "Roughness": roughness, "Metallic": metallic, **({"Normal": normal} if normal else {})},
    ).outputs[0]})
    _made[name] = material
    return material


def shared(name):
    """One of the tiling sheets' materials, a stand-in while modelling."""
    if name not in _made:
        assert name in SHARED
        _made[name] = bpy.data.materials.new(name)
    return _made[name]
