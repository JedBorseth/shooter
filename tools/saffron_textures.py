# /// script
# requires-python = ">=3.11"
# dependencies = ["pillow>=11", "numpy>=2"]
# ///
"""Build the textures only Saffron uses: scanned CC0 sets, generated tile
sets, the decal and sign atlas, and the foliage atlas.

    uv run --python 3.11 --with pillow --with numpy python tools/saffron_textures.py [--only NAME ...]
    godot --editor --path godot --import
    uv run ... python tools/saffron_textures.py --fix-imports     (then import again)

Writes godot/assets/textures/<set>/{albedo,normal,orm}.jpg for each set in
saffron_looks.SETS (named `saf_*`, so they never clash with the shared
library's), and godot/assets/textures/saffron/{atlas,foliage}.png from
tools/saffron_atlas.py. Scans are 1K and cached in ~/.cache/shooter-textures;
every one is CC0 and credited in godot/assets/CREDITS.md. The zellige and
cement-tile sets are drawn here from fixed seeds (original, CC0).
"""

from __future__ import annotations

import argparse
import io
import json
import math
import sys
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from saffron_looks import SETS  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
TEXTURES = REPO / "godot/assets/textures"
CACHE = Path.home() / ".cache/shooter-textures"
SIZE = 1024


def fetch(url: str, path: Path) -> bytes:
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        print("  downloading", url)
        request = urllib.request.Request(url, headers={"User-Agent": "shooter-asset-pipeline"})
        with urllib.request.urlopen(request, timeout=180) as response:
            path.write_bytes(response.read())
    return path.read_bytes()


def scan(source: str, asset: str) -> dict[str, Image.Image]:
    """The colour, normal (OpenGL), roughness and occlusion maps of a scan."""
    out = {}
    if source == "ph":
        info = json.loads(fetch(f"https://api.polyhaven.com/files/{asset}", CACHE / f"{asset}.files.json"))
        for key, name in (("Diffuse", "color"), ("nor_gl", "normal"), ("Rough", "rough"), ("AO", "ao")):
            if key in info:
                url = info[key]["1k"]["jpg"]["url"]
                out[name] = Image.open(io.BytesIO(fetch(url, CACHE / "polyhaven" / url.rsplit("/", 1)[1])))
    else:
        data = fetch(f"https://ambientcg.com/get?file={asset}_1K-JPG.zip", CACHE / f"{asset}_1K-JPG.zip")
        archive = zipfile.ZipFile(io.BytesIO(data))
        for key, name in (("Color", "color"), ("NormalGL", "normal"), ("Roughness", "rough"), ("AmbientOcclusion", "ao")):
            for entry in archive.namelist():
                if entry.endswith(f"_{key}.jpg"):
                    out[name] = Image.open(io.BytesIO(archive.read(entry)))
    return {k: v.convert("RGB").resize((SIZE, SIZE), Image.LANCZOS) for k, v in out.items()}


def save_set(name: str, albedo: Image.Image, normal: Image.Image, orm: Image.Image) -> None:
    out = TEXTURES / name
    out.mkdir(parents=True, exist_ok=True)
    albedo.save(out / "albedo.jpg", quality=90, optimize=True)
    normal.save(out / "normal.jpg", quality=93, optimize=True)
    orm.save(out / "orm.jpg", quality=90, optimize=True)


def build_scan(name: str, spec: dict) -> None:
    maps = scan(spec["source"], spec["asset"])
    color = np.asarray(maps["color"], dtype=np.float32)
    if spec.get("grey"):
        # Brightness only, normalised so a tint reads as that colour of paint.
        lum = np.asarray(maps["color"].convert("L"), dtype=np.float32)
        lum = (lum - lum.mean()) * spec.get("contrast", 1.0) + 0.78 * 255.0
        color = np.repeat(lum[..., None], 3, axis=2)
    elif spec.get("mean"):
        # Scans are shot under different light: bring the average to `mean`.
        target = np.array(spec["mean"], dtype=np.float32) * 255.0
        color = color * (target / np.maximum(color.reshape(-1, 3).mean(0), 1.0))
    albedo = Image.fromarray(np.clip(color, 0, 255).astype(np.uint8))
    grey = Image.new("L", (SIZE, SIZE), 255)
    rough = maps["rough"].convert("L") if "rough" in maps else Image.new("L", (SIZE, SIZE), 215)
    if spec.get("rough_floor"):
        rough = rough.point(lambda v: max(v, int(spec["rough_floor"] * 255)))
    ao = maps["ao"].convert("L") if "ao" in maps else grey
    normal = maps["normal"]
    if spec.get("turn"):
        # A quarter turn anticlockwise: right becomes up, so the normals turn too.
        albedo, rough, ao = (im.transpose(Image.ROTATE_90) for im in (albedo, rough, ao))
        r, g, b = normal.transpose(Image.ROTATE_90).split()
        normal = Image.merge("RGB", (g.point(lambda v: 255 - v), r, b))
    save_set(name, albedo, normal, Image.merge("RGB", (ao, rough, Image.new("L", (SIZE, SIZE), 0))))


# --- Generated tile sets --------------------------------------------------------------
def tiled_noise(rng, cells: int, size: int = SIZE) -> np.ndarray:
    grid = rng.random((cells, cells))
    t = np.arange(size) / size * cells
    i = t.astype(int)
    f = t - i
    f = f * f * (3 - 2 * f)
    j = (i + 1) % cells
    a = grid[i][:, i] * (1 - f) + grid[i][:, j] * f
    b = grid[j][:, i] * (1 - f) + grid[j][:, j] * f
    return a * (1 - f[:, None]) + b * f[:, None]


def normal_from(height: np.ndarray, strength: float) -> Image.Image:
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * strength
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * strength
    n = np.dstack([-dx, dy, np.ones_like(dx)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return Image.fromarray(((n * 0.5 + 0.5) * 255).astype(np.uint8))


def tile_canvas(big: int):
    """A colour layer and an id layer (one id per tile), both drawn 3 x 3 so
    pieces that cross the edge wrap."""
    return Image.new("RGB", (big, big), (176, 164, 142)), Image.new("I", (big, big), 0)


def zellige() -> None:
    """Cut-tile mosaic: eight-pointed stars and pointed crosses, each piece
    cut by hand, so its colour, tilt and gap vary. One repeat holds 2 x 2
    stars, their hearts and kites separate pieces."""
    rng = np.random.default_rng(41)
    ss = 2
    big = SIZE * ss
    cell = big / 2
    color, ids = tile_canvas(big)
    dc, di = ImageDraw.Draw(color), ImageDraw.Draw(ids)
    palette = {"teal": (24, 126, 130), "blue": (22, 56, 126), "white": (230, 220, 198), "saffron": (222, 148, 34),
               "green": (38, 100, 72)}
    count = [0]
    gap = 4.5 * ss

    def piece(points, key):
        """Draws one tile, pulled in from its neighbours by a ragged gap."""
        count[0] += 1
        base = np.array(palette[key], dtype=float) * (0.82 + 0.32 * rng.random()) + rng.normal(0, 5, 3)
        fill = tuple(int(np.clip(v, 0, 255)) for v in base)
        cx = sum(p[0] for p in points) / len(points)
        cy = sum(p[1] for p in points) / len(points)
        cut = []
        for x, y in points:
            d = math.hypot(x - cx, y - cy)
            k = (d - gap * (0.85 + 0.4 * rng.random())) / d
            cut.append((cx + (x - cx) * k, cy + (y - cy) * k))
        for ox in (-big, 0, big):
            for oy in (-big, 0, big):
                shifted = [(x + ox, y + oy) for x, y in cut]
                dc.polygon(shifted, fill=fill)
                di.polygon(shifted, fill=count[0])

    outer = cell / 2
    inner = outer * math.cos(math.pi / 4) / math.cos(math.pi / 8)
    for gy in range(2):
        for gx in range(2):
            cx, cy = (gx + 0.5) * cell, (gy + 0.5) * cell

            def at(k, radius, cx=cx, cy=cy):
                a = math.pi / 8 * k
                return cx + math.cos(a) * radius, cy + math.sin(a) * radius

            main = "teal" if (gx + gy) % 2 == 0 else "blue"
            for k in range(0, 16, 2):
                # A kite from the heart out to each point of the star.
                piece([at(k, outer), at(k + 1, inner), at(k, inner * 0.50), at(k - 1, inner)],
                      main if k % 4 == 0 else "white")
            for k in range(1, 16, 2):
                piece([at(k, inner * 0.97), at(k + 1, inner * 0.52), at(k, inner * 0.36), at(k - 1, inner * 0.52)],
                      "saffron" if main == "teal" else "teal")
            piece([at(k, inner * (0.38 if k % 2 == 0 else 0.30)) for k in range(16)], "white" if main == "blue" else "blue")
            # The cross about this cell's corner: a centre and four arms.
            ox, oy = gx * cell, gy * cell
            h = cell * (0.5 - math.sqrt(0.125))
            far = cell * 0.5 - inner * math.sin(math.pi / 8)
            piece([(ox - h, oy - h), (ox + h, oy - h), (ox + h, oy + h), (ox - h, oy + h)], "saffron")
            for q in range(4):
                c, s_ = math.cos(math.pi / 2 * q), math.sin(math.pi / 2 * q)
                arm = [(-h, h), (h, h), (h, far), (0, cell / 2), (-h, far)]
                piece([(ox + x * c - y * s_, oy + x * s_ + y * c) for x, y in arm], "white" if q % 2 else "green")
    finish_tiles("saf_zellige", color, ids, rng, glaze=0.2, chip=0.3)


def cement_tile() -> None:
    """Encaustic cement floor tiles, 200 mm square, four to a pattern: a
    petalled medallion in saffron, chalk, and slate blue, worn by feet."""
    rng = np.random.default_rng(17)
    ss = 2
    big = SIZE * ss
    n = 4
    s = big / n
    color, ids = tile_canvas(big)
    dc, di = ImageDraw.Draw(color), ImageDraw.Draw(ids)
    ground, dark, warm, pale = (204, 192, 164), (62, 78, 92), (190, 124, 52), (228, 220, 200)
    for ty in range(n):
        for tx in range(n):
            tile = Image.new("RGB", (int(s) * 2, int(s) * 2), ground)
            d = ImageDraw.Draw(tile)
            e = int(s) * 2
            # Quarter medallion about one corner; tiles turn so four meet.
            for radius, fill in ((0.94, dark), (0.86, pale), (0.62, warm), (0.55, ground), (0.26, dark), (0.17, pale)):
                r = radius * e
                d.ellipse([-r, -r, r, r], fill=fill)
            for k in range(3):
                a = math.radians(15 + 30 * k)
                pts = []
                for u in np.linspace(0, 1, 14):
                    w = math.sin(math.pi * u) * 0.075
                    rad = 0.28 + 0.26 * u
                    pts.append((e * (math.cos(a) * rad - math.sin(a) * w), e * (math.sin(a) * rad + math.cos(a) * w)))
                for u in np.linspace(1, 0, 14):
                    w = -math.sin(math.pi * u) * 0.075
                    rad = 0.28 + 0.26 * u
                    pts.append((e * (math.cos(a) * rad - math.sin(a) * w), e * (math.sin(a) * rad + math.cos(a) * w)))
                d.polygon(pts, fill=dark)
            d.polygon([(e, e), (e * 0.72, e), (e, e * 0.72)], fill=warm)
            turn = {(0, 0): 180, (1, 0): 90, (0, 1): 270, (1, 1): 0}[(tx % 2, ty % 2)]
            tile = tile.rotate(turn)
            tile = tile.resize((int(s) - 5, int(s) - 5), Image.LANCZOS)
            shade = 0.88 + 0.2 * rng.random()
            tile = tile.point(lambda v, k=shade: int(min(255, v * k)))
            color.paste(tile, (int(tx * s) + 2, int(ty * s) + 2))
            di.rectangle([tx * s + 2, ty * s + 2, (tx + 1) * s - 4, (ty + 1) * s - 4], fill=ty * n + tx + 1)
    del dc
    finish_tiles("saf_cementtile", color, ids, rng, glaze=0.55, chip=0.35, wear=0.35, tilt=0.4)


def finish_tiles(name, color, ids, rng, glaze, chip, wear=0.12, tilt=1.0):
    """Grout, chips, crazing and a slight tilt per tile, from the id map."""
    big = color.width
    ids_a = np.asarray(ids)
    mask = Image.fromarray(((ids_a > 0) * 255).astype(np.uint8))
    soft = np.asarray(mask.filter(ImageFilter.GaussianBlur(3.5)).resize((SIZE, SIZE), Image.LANCZOS), dtype=np.float32)
    soft = np.clip((soft / 255 - 0.35) / 0.6, 0, 1)
    col = np.asarray(color.resize((SIZE, SIZE), Image.LANCZOS), dtype=np.float32)
    near = ids_a[:: big // SIZE, :: big // SIZE]
    count = int(near.max()) + 1
    fine, mid, broad = tiled_noise(rng, 128), tiled_noise(rng, 32), tiled_noise(rng, 6)
    # Chips: glaze lost at the edges of tiles where the noise runs high.
    edge = np.asarray(mask.filter(ImageFilter.GaussianBlur(14)).resize((SIZE, SIZE), Image.LANCZOS), dtype=np.float32) / 255
    chips = ((1 - edge) * 1.3 + mid * 0.8 + fine * 0.35 > 1.5 - chip * 0.6) & (near > 0)
    chips = np.asarray(Image.fromarray((chips * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8)),
                       dtype=np.float32)[..., None] / 255
    body = np.array([188, 156, 118], dtype=np.float32) * (0.85 + 0.3 * fine[..., None])
    col = col * (1 - chips) + body * chips
    grout = np.array([150, 136, 112], dtype=np.float32) * (0.8 + 0.4 * fine[..., None])
    col = grout * (1 - soft[..., None]) + col * soft[..., None]
    dirt = np.clip(broad * 1.3 - 0.35, 0, 1)[..., None] * wear
    col = col * (1 - dirt) + np.array([170, 146, 108], dtype=np.float32) * dirt
    col *= 0.94 + 0.12 * mid[..., None]
    # Each tile leans a little: that is what makes zellige glitter.
    lean = rng.normal(0, 1, (count, 2)) * tilt * 0.0022
    yy, xx = np.mgrid[0:SIZE, 0:SIZE]
    height = soft * 1.0 - chips[..., 0] * 0.35 + fine * 0.03 + mid * 0.05
    normal = np.asarray(normal_from(height, 1.3), dtype=np.float32) / 127.5 - 1
    normal[..., 0] += lean[near, 0] * 40
    normal[..., 1] += lean[near, 1] * 40
    del yy, xx
    normal /= np.linalg.norm(normal, axis=2, keepdims=True)
    rough = glaze + 0.12 * mid + dirt[..., 0] * 0.5
    rough = rough * (1 - chips[..., 0]) + 0.85 * chips[..., 0]
    rough = 0.9 * (1 - soft) + rough * soft
    ao = 0.55 + 0.45 * soft
    orm = np.dstack([ao, rough, np.zeros_like(ao)])
    save_set(name, Image.fromarray(np.clip(col, 0, 255).astype(np.uint8)),
             Image.fromarray(((normal * 0.5 + 0.5) * 255).clip(0, 255).astype(np.uint8)),
             Image.fromarray((orm * 255).clip(0, 255).astype(np.uint8)))


def glaze() -> None:
    """Small glazed tiles in broken courses, grey for tinting: every tile its
    own depth of glaze and its own lean, so light scatters over them."""
    rng = np.random.default_rng(23)
    ss = 2
    big = SIZE * ss
    n = 8
    s = big / n
    color, ids = tile_canvas(big)
    dc, di = ImageDraw.Draw(color), ImageDraw.Draw(ids)
    for j in range(n):
        for i in range(n):
            v = 200 * (1 + rng.normal(0, 0.055))
            fill = tuple(int(np.clip(v + rng.normal(0, 4), 0, 255)) for _ in range(3))
            x0 = (i + 0.5 * (j % 2)) * s
            q = [rng.uniform(2.5, 6.0) * ss * 0.8 for _ in range(4)]
            for ox in (0, -big):
                box = [x0 + ox + q[0], j * s + q[1], x0 + ox + s - q[2], (j + 1) * s - q[3]]
                dc.rounded_rectangle(box, 7 * ss, fill=fill)
                di.rounded_rectangle(box, 7 * ss, fill=j * n + i + 1)
    finish_tiles("saf_glaze", color, ids, rng, glaze=0.30, chip=0.16, wear=0.18, tilt=0.8)


GENERATED = {"saf_glaze": glaze, "saf_zellige": zellige, "saf_cementtile": cement_tile}


def fix_imports() -> None:
    """VRAM compression, mipmaps, and two-channel normals for these sets."""
    count = 0
    for folder in [*SETS, *GENERATED, "saffron"]:
        for path in sorted((TEXTURES / folder).glob("*.import")):
            text = new = path.read_text()
            normal = path.name.startswith("normal")
            for old, rep in {"compress/mode=0": "compress/mode=2", "compress/mode=1": "compress/mode=2",
                             "mipmaps/generate=false": "mipmaps/generate=true",
                             "detect_3d/compress_to=1": "detect_3d/compress_to=0"}.items():
                new = new.replace(old, rep)
            new = new.replace("compress/normal_map=%d" % (0 if normal else 1),
                              "compress/normal_map=%d" % (1 if normal else 0))
            if new != text:
                path.write_text(new)
                count += 1
    print(f"updated {count} import files")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--only", nargs="*")
    parser.add_argument("--fix-imports", action="store_true")
    args = parser.parse_args()
    if args.fix_imports:
        fix_imports()
        return
    for name, spec in SETS.items():
        if args.only and name not in args.only:
            continue
        print(name)
        if name in GENERATED:
            GENERATED[name]()
        else:
            build_scan(name, spec)
    if not args.only or "atlas" in args.only or "foliage" in args.only:
        import saffron_atlas  # noqa: PLC0415

        saffron_atlas.build(only=args.only)


if __name__ == "__main__":
    main()
