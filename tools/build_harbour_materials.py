# /// script
# requires-python = ">=3.11"
# dependencies = ["pillow>=11", "numpy>=2"]
# ///
"""Build the harbour texture sets and surface materials (Breakwater).

Downloads the pinned CC0 sets in tools/harbour_looks.py from Poly Haven,
balances each to a plausible albedo, and writes:

    godot/assets/textures/harbour/<set>/albedo.jpg   colour
    godot/assets/textures/harbour/<set>/normal.jpg   OpenGL-style normal map
    godot/assets/textures/harbour/<set>/orm.jpg      R: ambient occlusion, G: roughness, B: metallic
    godot/materials/harbour/<look>.tres              res://shaders/world.gdshader with a set and its tuning,
                                                     or world_blend.gdshader for a look of two layers

Run it from the repository root, then let Godot import the images. New images
get their .import settings (VRAM compression, mipmaps) before the first import,
so one import is enough:

    uv run tools/build_harbour_materials.py
    godot --headless --path godot --import

--looks writes only the materials, --only builds only some sets, --fix-imports
only corrects the .import files. Downloads are cached in
~/.cache/harbour-textures. Credit new sets in godot/assets/CREDITS.md.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
import urllib.request
import zlib
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harbour_looks import BLEND, LOOKS, PINS, SETS  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
TEXTURES = REPO / "godot/assets/textures/harbour"
MATERIALS = REPO / "godot/materials/harbour"
CACHE = Path.home() / ".cache/harbour-textures"
API = "https://api.polyhaven.com"
USER_AGENT = "asset-fetcher/1.0"
RESOLUTION = "2k"
ORM_SIZE = 1024
# Full-chroma noise at quality 90 outgrows the encoder's default buffer.
ImageFile.MAXBLOCK = 1 << 25
# No surface is brighter than fresh white paint, or darker than soot.
ALBEDO_MAX = 0.75
ALBEDO_MIN = 0.012
# Older assets have no packed `arm` map (occlusion, roughness, metalness), only
# the separate ones; a missing map takes the value here.
MAPS = {"diffuse": "Diffuse", "normal": "nor_gl", "arm": "arm"}
SEPARATE = {"AO": 255, "Rough": 200, "Metal": 0}

IMPORT_PARAMS = """[remap]

importer="texture"
type="CompressedTexture2D"

[params]

compress/mode=2
compress/high_quality=false
compress/lossy_quality=0.7
compress/hdr_compression=1
compress/normal_map={normal}
compress/channel_pack=0
mipmaps/generate=true
mipmaps/limit=-1
roughness/mode=0
roughness/src_normal=""
process/fix_alpha_border=true
process/premult_alpha=false
process/normal_map_invert_y=false
process/hdr_as_srgb=false
process/hdr_clamp_exposure=false
process/size_limit=0
detect_3d/compress_to=0
"""


def fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=120) as response:
        return response.read()


def fetch_map(files: dict, key: str) -> bytes:
    entry = files[key][RESOLUTION]["jpg"]
    data = fetch(entry["url"])
    if hashlib.md5(data).hexdigest() != entry["md5"]:
        sys.exit(f"{key} does not match its checksum: {entry['url']}")
    return data


def pack_arm(files: dict) -> bytes:
    size = Image.open(io.BytesIO(fetch_map(files, "Diffuse"))).size
    bands = [
        Image.open(io.BytesIO(fetch_map(files, key))).convert("L") if key in files else Image.new("L", size, value)
        for key, value in SEPARATE.items()
    ]
    out = io.BytesIO()
    Image.merge("RGB", bands).save(out, "JPEG", quality=95, subsampling=0)
    return out.getvalue()


def download(asset: str) -> None:
    """Fetch an asset's maps into the cache, checking its pinned revision."""
    folder = CACHE / asset
    paths = {name: folder / f"{name}_{RESOLUTION}.jpg" for name in MAPS}
    stamp = folder / "files_hash"
    if stamp.exists() and all(path.exists() for path in paths.values()):
        revision = stamp.read_text().strip()
    else:
        revision = json.loads(fetch(f"{API}/info/{asset}"))["files_hash"]
    if asset not in PINS:
        print(f'  not pinned: "{asset}": "{revision}",')
    elif PINS[asset] != revision:
        sys.exit(f"{asset} changed on Poly Haven: {revision}, pinned {PINS[asset]}")
    if stamp.exists() and all(path.exists() for path in paths.values()):
        return
    folder.mkdir(parents=True, exist_ok=True)
    files = json.loads(fetch(f"{API}/files/{asset}"))
    for name, path in paths.items():
        path.write_bytes(fetch_map(files, MAPS[name]) if MAPS[name] in files else pack_arm(files))
    stamp.write_text(revision + "\n")


def load(asset: str, name: str, size: int) -> np.ndarray:
    image = Image.open(CACHE / asset / f"{name}_{RESOLUTION}.jpg").convert("RGB")
    if image.size != (size, size):
        image = image.resize((size, size), Image.LANCZOS)
    return np.asarray(image, dtype=np.float32) / 255.0


def to_linear(c: np.ndarray) -> np.ndarray:
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def to_srgb(c: np.ndarray) -> np.ndarray:
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.maximum(c, 1e-6) ** (1 / 2.4) - 0.055)


def save(data: np.ndarray, path: Path, quality: int) -> None:
    pixels = (np.clip(data, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8)
    # Full-resolution chroma: these channels are data, not a picture.
    Image.fromarray(pixels).save(path, quality=quality, optimize=True, subsampling=0)


def broad(lum: np.ndarray, sigma: float) -> np.ndarray:
    """A tiling Gaussian blur; sigma is a fraction of the image."""
    f = np.fft.fftfreq(lum.shape[0]) * lum.shape[0]
    g = np.exp(-2.0 * (np.pi * sigma * f) ** 2)
    return np.fft.ifft2(np.fft.fft2(lum) * g[:, None] * g[None, :]).real.astype(np.float32)


def local_gain(detail: np.ndarray, amount: float) -> np.ndarray:
    """What brings `detail` to an even strength across the image."""
    strength = np.sqrt(np.maximum(broad(detail * detail, 0.045), 1e-8))
    return np.clip(np.sqrt((detail * detail).mean()) / strength, 0.25, 2.0) ** amount


def smoothstep(a: float, b: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def joint_grid(size: int, metres: float, joints: dict, seed: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The joint mask (1 in a joint), the height in metres, and each cell's tone."""
    cell_w, cell_h = joints["cell"]
    cols, rows = round(metres / cell_w), round(metres / cell_h)
    at = (np.arange(size, dtype=np.float32) + 0.5) / size * metres
    y = at[:, None] / cell_h
    row = np.floor(y).astype(int)
    x = at[None, :] / cell_w + joints["bond"] * (row % 2)
    col = np.floor(x).astype(int) % cols
    dx = np.abs(x - np.round(x)) * cell_w
    dy = np.abs(y - np.round(y)) * cell_h
    distance = np.minimum(dx, np.broadcast_to(dy, dx.shape))
    half = joints["width"] / 2.0
    mask = 1.0 - smoothstep(half, half + joints["bevel"], distance)
    tones = 1.0 + np.random.default_rng(seed).uniform(-1.0, 1.0, (rows, cols)) * joints["tone"]
    return mask, -joints["depth"] * mask, tones[np.broadcast_to(row, col.shape), col]


def turn(data: np.ndarray) -> np.ndarray:
    return np.rot90(data).copy()


def finish(name: str, colour: np.ndarray, out: Path, kinds: tuple[str, ...]) -> str:
    """Give the new images their import settings and describe the set."""
    for kind in kinds:
        path = out / f"{kind}.jpg.import"
        # Godot marks an image it could not read; start such a file afresh.
        if not path.exists() or "valid=false" in path.read_text():
            path.write_text(IMPORT_PARAMS.format(normal=1 if kind == "normal" else 0))
    lum = colour @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    mean = colour.mean((0, 1))
    megabytes = sum((out / f"{kind}.jpg").stat().st_size for kind in kinds) / 1e6
    return (
        f"{name}: {SETS[name]['asset']}, albedo {mean[0]:.3f} {mean[1]:.3f} {mean[2]:.3f}, "
        f"1-99% {np.percentile(lum, 1):.3f}-{np.percentile(lum, 99):.3f}, {megabytes:.1f} MB"
    )


def shuffle_boards(data: np.ndarray, boards: int, across: int, axis: int, seed: int) -> np.ndarray:
    """A square of `across` times the scan's boards: each one a random board of
    the scan, slid along its length. `axis` is the way the boards lie side by side: 0 down the image, 1 across it."""
    rng = np.random.default_rng(seed)
    if axis == 0:
        data = data.swapaxes(0, 1)
    size = data.shape[1]
    edges = np.round(np.arange(boards + 1) * size / boards).astype(int)
    strips = []
    last = -1
    for i in range(boards * across):
        width = edges[i % boards + 1] - edges[i % boards]
        pick = int(rng.integers(boards))
        while pick == last:
            pick = int(rng.integers(boards))
        last = pick
        start = min(edges[pick], size - width)
        strip = np.roll(data[:, start : start + width], int(rng.integers(data.shape[0])), axis=0)
        strips.append(strip)
    out = np.tile(np.concatenate(strips, axis=1), (across, 1, 1))
    return out.swapaxes(0, 1) if axis == 0 else out


def phase(profile: np.ndarray, count: int) -> float:
    """Where the first of `count` evenly spaced courses lies, in pixels."""
    turn_ = np.angle(np.fft.rfft(profile - profile.mean())[count])
    return -float(turn_) / (2.0 * np.pi) * len(profile) / count


def arrange(data: np.ndarray, options: dict, size: int, seed: int) -> np.ndarray:
    """The scan laid out as the set wants it: courses or ribs lined up with the
    other sets of their kind, repeated, or its boards shuffled."""
    if "align" in options:
        axis, count = options["align"]
        slope = load(options["asset"], "normal", data.shape[0])[..., 1 if axis == 0 else 0]
        data = np.roll(data, -round(phase(slope.mean(1 - axis), count)), axis=axis)
    if "boards" in options:
        data = shuffle_boards(data, **options["boards"], seed=seed)
    elif options.get("repeat", 1) > 1:
        data = np.tile(data, (options["repeat"], options["repeat"], 1))
    if data.shape[0] != size:
        planes = [
            np.asarray(Image.fromarray(data[..., i]).resize((size, size), Image.LANCZOS)) for i in range(data.shape[2])
        ]
        data = np.stack(planes, axis=2)
    return np.clip(data, 0.0, 1.0)


def build_set(name: str) -> str:
    options = SETS[name]
    asset, size = options["asset"], options["px"]
    out = TEXTURES / name
    out.mkdir(parents=True, exist_ok=True)
    seed = zlib.crc32(name.encode())
    joints = options.get("joints")

    def scan(kind: str, pixels: int, source: str = asset) -> np.ndarray:
        # Arranged at the scan's own resolution, so a repeat keeps its detail.
        return arrange(load(source, kind, 2048 if "align" in options else pixels), options, pixels, seed)

    colour = to_linear(scan("diffuse", size))
    weights = np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    # Per channel, so patches of another hue go as well as light and dark ones.
    for i in range(3):
        band = np.maximum(broad(colour[..., i], 0.045) / colour[..., i].mean(), 0.05)
        colour[..., i] /= band ** options.get("flatten", 0.0)
    lum = np.maximum(colour @ weights, 1e-4)
    if "colour_from" in options:
        # Another scan's colour over this one's shape: the ribs keep their shade.
        shape = lum / lum.mean()
        colour = to_linear(load(options["colour_from"], "diffuse", size)) * shape[..., None]
        lum = np.maximum(colour @ weights, 1e-4)
    chroma = options.get("chroma", 1.0)
    ratio = colour / lum[..., None]
    grey = colour.mean((0, 1)) / lum.mean()
    ratio = grey + (ratio - grey) * chroma
    if options.get("unstripe"):
        lum *= lum.mean() / lum.mean(axis=0, keepdims=True)
    even = options.get("even", 0.0)
    if even:
        # Damage and stains gathered in one spot give the repeat away: bring
        # every part of the scan to the same local contrast.
        log = np.log(lum)
        low = broad(log, 0.045)
        lum = np.exp(low + (log - low) * local_gain(log - low, even))
    lum = (lum / lum.mean()) ** options.get("contrast", 1.0)
    if joints:
        mask, height, tone = joint_grid(size, options["size"], joints, seed)
        lum = lum * tone * (1.0 - mask * (1.0 - joints["shade"]))
    colour = ratio * lum[..., None]
    target = np.array(options["mean"], dtype=np.float32)
    # Clipping the brightest grains lowers the mean a little: balance twice.
    for _ in range(3):
        colour = np.clip(colour * target / colour.mean((0, 1)), ALBEDO_MIN, ALBEDO_MAX)

    kinds = ("albedo",) if "relief_of" in options else ("albedo", "normal", "orm")
    if "relief_of" in options:
        save(to_srgb(colour), out / "albedo.jpg", 90)
        return finish(name, colour, out, kinds)

    normal = scan("normal", size) * 2.0 - 1.0
    # Some scans lean to one side, which would shade the whole surface as if it
    # were tilted: take the mean slope out.
    slope = normal[..., :2] / np.maximum(normal[..., 2:3], 0.15)
    slope -= slope.mean((0, 1))
    if even:
        slope *= local_gain(np.linalg.norm(slope, axis=2), even)[..., None]
    if joints:
        pitch = options["size"] / size
        slope[..., 0] -= (np.roll(height, -1, 1) - np.roll(height, 1, 1)) / (2.0 * pitch)
        slope[..., 1] += (np.roll(height, -1, 0) - np.roll(height, 1, 0)) / (2.0 * pitch)
    normal = np.concatenate([slope, np.ones_like(slope[..., :1])], axis=2)
    normal /= np.linalg.norm(normal, axis=2, keepdims=True)

    orm_size = min(size, ORM_SIZE)
    arm = scan("arm", orm_size)
    ao, rough, metal = arm[..., 0], arm[..., 1], arm[..., 2]
    # Open surface is unoccluded, whatever level the scan was exported at.
    ao = np.minimum(ao / np.percentile(ao, 85), 1.0)
    rough = options["rough"] + (rough - rough.mean()) * options.get("rough_contrast", 1.0)
    if options.get("unstripe"):
        # Flat sheet from a corrugated scan: only its grain, none of its waves.
        ao, metal = np.ones_like(ao), np.ones_like(metal)
        rough = rough - rough.mean(axis=0, keepdims=True) + options["rough"]
    metal_mean = options.get("metal", 0.0)
    metal = metal * metal_mean / max(float(metal.mean()), 1e-3) if metal_mean else np.zeros_like(metal)
    if joints:
        mask = joint_grid(orm_size, options["size"], joints, seed)[0]
        if joints["depth"] > 0.0:
            ao = ao * (1.0 - 0.45 * mask)
        rough = rough + (0.9 - rough) * mask * 0.6
    orm = np.stack([ao, np.clip(rough, 0.05, 1.0), np.clip(metal, 0.0, 1.0)], axis=2)

    if options.get("rotate"):
        colour, normal, orm = turn(colour), turn(normal), turn(orm)
        normal = np.stack([-normal[..., 1], normal[..., 0], normal[..., 2]], axis=2)

    save(to_srgb(colour), out / "albedo.jpg", 90)
    save(normal * 0.5 + 0.5, out / "normal.jpg", 91)
    save(orm, out / "orm.jpg", 90)
    return finish(name, colour, out, kinds)


def fix_imports() -> None:
    """Compress the harbour textures for the GPU with mipmaps, as
    tools/build_textures.py does for the other world sets."""
    count = 0
    for path in sorted(TEXTURES.glob("*/*.jpg.import")):
        text = path.read_text()
        replacements = {
            "compress/mode=0": "compress/mode=2",
            "compress/mode=1": "compress/mode=2",
            "mipmaps/generate=false": "mipmaps/generate=true",
            "detect_3d/compress_to=1": "detect_3d/compress_to=0",
        }
        if path.name.startswith("normal"):
            replacements["compress/normal_map=0"] = "compress/normal_map=1"
        else:
            replacements["compress/normal_map=1"] = "compress/normal_map=0"
        new = text
        for old, rep in replacements.items():
            new = new.replace(old, rep)
        if new != text:
            path.write_text(new)
            count += 1
    print(f"updated {count} import files")


def set_path(name: str, kind: str) -> str:
    folder = SETS[name].get("relief_of", name) if kind != "albedo" else name
    return f"res://assets/textures/harbour/{folder}/{kind}.jpg"


def tint_of(look: dict) -> str:
    """The shader's tint is a colour (sRGB); the table's is a linear multiplier."""
    tint = to_srgb(np.array(look.get("tint", (1.0, 1.0, 1.0)), dtype=np.float64))
    return "Color(%s, 1)" % ", ".join(f"{c:.4g}" for c in tint)


def write_look(name: str, look: dict) -> None:
    texture_set = look["set"]
    second = look.get("b")
    shader = "world_blend" if second else "world"
    images = [("", kind, set_path(texture_set, kind)) for kind in ("albedo", "normal", "orm")]
    if second:
        images += [("_b", kind, set_path(second["set"], kind)) for kind in ("albedo", "normal", "orm")]
    lines = [
        '[gd_resource type="ShaderMaterial" format=3]',
        "",
        f'[ext_resource type="Shader" path="res://shaders/{shader}.gdshader" id="1_shader"]',
    ]
    values = {"tint": tint_of(look), "textured": "true"}
    for i, (suffix, kind, path) in enumerate(images, start=2):
        lines.append(f'[ext_resource type="Texture2D" path="{path}" id="{i}_{kind}{suffix}"]')
        values[f"{kind}{suffix}_tex"] = f'ExtResource("{i}_{kind}{suffix}")'
    options = SETS[texture_set]
    values |= {
        "tile_size": f"{options['size']:g}",
        "normal_strength": f"{look.get('normal', 1.0):g}",
        "roughness_scale": f"{look.get('rough', 1.0):g}",
        "metallic_scale": "1" if options.get("metal") else "0",
        "specular": f"{look.get('specular', 0.5):g}",
        "variation": f"{look.get('variation', 0.12):g}",
        "grime": f"{look.get('grime', 0.3):g}",
        "detail": f"{look.get('detail', 1.0):g}",
    }
    if second:
        values |= {
            "tint_b": tint_of(second),
            "tile_size_b": f"{SETS[second['set']]['size']:g}",
            "normal_strength_b": f"{second.get('normal', 1.0) / max(look.get('normal', 1.0), 0.01):g}",
            "roughness_scale_b": f"{second.get('rough', 1.0) / look.get('rough', 1.0):g}",
            "vertex_tint_b": f"{second.get('vertex_tint', 1.0):g}",
            "blend_key": f"{np.dot(options['mean'], (0.2126, 0.7152, 0.0722)):.3g}",
        }
        for key, default in BLEND.items():
            values[f"blend_{key}"] = f"{second.get(key, default):g}"
    else:
        values["anti_tile"] = f"{look.get('anti_tile', 0.0):g}"
    lines += ["", "[resource]", 'shader = ExtResource("1_shader")']
    lines += [f"shader_parameter/{key} = {value}" for key, value in values.items()]
    (MATERIALS / f"{name}.tres").write_text("\n".join(lines) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--fix-imports", action="store_true", help="only patch .import files")
    parser.add_argument("--only", nargs="*", help="build only these sets")
    parser.add_argument("--looks", action="store_true", help="only write the materials (sets already built)")
    args = parser.parse_args()
    if args.fix_imports:
        fix_imports()
        return
    names = [name for name in SETS if not args.looks and (not args.only or name in args.only)]
    if names:
        with ThreadPoolExecutor(4) as pool:
            assets = {SETS[name][key] for name in names for key in ("asset", "colour_from") if key in SETS[name]}
            list(pool.map(download, sorted(assets)))
        with ProcessPoolExecutor(4) as pool:
            for line in pool.map(build_set, names):
                print(line)
    MATERIALS.mkdir(parents=True, exist_ok=True)
    for name, look in LOOKS.items():
        write_look(name, look)
    print(f"wrote {len(LOOKS)} materials to {MATERIALS.relative_to(REPO)}")


if __name__ == "__main__":
    main()
