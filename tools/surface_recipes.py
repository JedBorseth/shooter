"""World texture sets composed from several CC0 scans, for tools/build_textures.py.

A set in world_looks.SETS is one scan, packed as it comes. The sets here are the
surfaces players stand against all match, and one scan does not carry them: it
is too clean, repeats too plainly, or has its colour baked in where the game
tints it. Each recipe layers scans (ambientCG and Poly Haven, all CC0): a base,
its wear, its dirt, and its relief, and writes the same three images.

What every recipe holds to:

- **It tiles.** Layers are only scaled by whole repeats and rolled, and the
  noise that places the wear is periodic.
- **Its mean colour is set, not inherited** (`mean`, sRGB 0-255). The maps' tints
  and the light their lightmaps bounced were tuned against the old means, so a
  new scan keeps the brightness of the one it replaces.
- **Its roughness is set too** (`rough`, the mean and the spread). Scans disagree
  wildly: the old concretes averaged 0.52 and the old painted steel 0.2, which
  under a sun read as wet stone and crumpled foil. Measured concrete is about
  0.8, exterior paint 0.45 to 0.6.
- **Paint chips to what is under it.** For the tintable sets in
  world_detail.CHIPPED, the ORM's blue channel is the bare mask: 0 where the
  paint holds, 1 where it has gone. The world shader leaves the bare part untinted (`chips`), so blue
  cladding chips to grey primer and rust rather than to darker blue, and only
  there lets the material be metal. It costs no texture read.

Set `size` to 2048 only for what fills the screen at arm's length; the import
is block-compressed, so a 2K set is about 11 MB of video memory and 1K about 3.
"""

from __future__ import annotations

import io
import json
import urllib.request
import zipfile
from pathlib import Path
from typing import Callable

import numpy as np
from PIL import Image

CACHE = Path.home() / ".cache/shooter-textures"
USER_AGENT = "shooter-asset-pipeline"
MAPS = {"color": ("Color", "diff", "Diffuse"), "normal": ("NormalGL", "nor_gl", "nor_gl"),
        "rough": ("Roughness", "rough", "Rough"), "ao": ("AmbientOcclusion", "ao", "AO"),
        "metal": ("Metalness", "metal", "Metal")}

# --- Scans -------------------------------------------------------------------------
def _get(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=180) as response:
        return response.read()


def _file(asset: str, kind: str) -> Image.Image | None:
    """A 2K map of a scan. ambientCG ids are capitalised, Poly Haven's are not."""
    acg, short, api = MAPS[kind]
    if asset[0].isupper():
        path = CACHE / f"{asset}_2K-JPG.zip"
        if not path.exists():
            CACHE.mkdir(parents=True, exist_ok=True)
            path.write_bytes(_get(f"https://ambientcg.com/get?file={asset}_2K-JPG.zip"))
        archive = zipfile.ZipFile(path)
        for name in archive.namelist():
            if name.endswith(f"_{acg}.jpg"):
                return Image.open(io.BytesIO(archive.read(name)))
        return None
    path = CACHE / "polyhaven" / asset / f"{short}_2k.jpg"
    if not path.exists():
        files = json.loads(_get(f"https://api.polyhaven.com/files/{asset}"))
        if api not in files:
            return None
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(_get(files[api]["2k"]["jpg"]["url"]))
    return Image.open(path)


class Canvas:
    """Loads scans at one size, as float arrays 0 to 1."""

    def __init__(self, size: int):
        self.size = size

    def load(self, asset: str, kind: str, repeat: int = 1, roll: tuple[float, float] = (0, 0),
             default: float = 1.0) -> np.ndarray:
        """A scan's map, `repeat` whole times across the tile, shifted by a
        fraction of it. Single-channel for everything but colour and normal."""
        image = _file(asset, kind)
        channels = 3 if kind in ("color", "normal") else 1
        if image is None:
            return np.full((self.size, self.size) + ((3,) if channels == 3 else ()), default, np.float32)
        image = image.convert("RGB" if channels == 3 else "L")
        part = self.size // repeat
        image = image.resize((part, part), Image.LANCZOS)
        a = np.asarray(image, np.float32) / 255.0
        a = np.tile(a, (repeat, repeat) + ((1,) if channels == 3 else ()))
        a = a[: self.size, : self.size]
        return np.roll(a, (int(roll[1] * self.size), int(roll[0] * self.size)), (0, 1))

    def slope(self, asset: str, repeat: int = 1, roll: tuple[float, float] = (0, 0)) -> np.ndarray:
        """A scan's normal map as x and y slopes, which add when layers stack."""
        n = self.load(asset, "normal", repeat, roll, 0.5) * 2.0 - 1.0
        return n[..., :2] / np.maximum(n[..., 2:3], 0.25)

    def noise(self, cells: int, seed: int, octaves: int = 4, stretch: tuple[int, int] = (1, 1)) -> np.ndarray:
        """Periodic fractal value noise, 0 to 1 with a mean near 0.5.
        `stretch` multiplies the cells across and down (streaks: (8, 1))."""
        rng = np.random.default_rng(seed)
        total = np.zeros((self.size, self.size), np.float32)
        weight = 0.0
        for o in range(octaves):
            cx, cy = cells * stretch[0] * 2**o, cells * stretch[1] * 2**o
            if max(cx, cy) > self.size // 2:
                break
            grid = rng.random((cy, cx)).astype(np.float32)
            total += _smooth_grid(grid, self.size) * 0.5**o
            weight += 0.5**o
        total /= weight
        # Value noise bunches round its mean: stretch it back out.
        return np.clip((total - 0.5) * 1.9 + 0.5, 0.0, 1.0)

    def blur(self, a: np.ndarray, radius: float) -> np.ndarray:
        """A Gaussian blur that wraps, `radius` in texels at 2K."""
        radius *= self.size / 2048
        f = np.fft.rfftfreq(self.size), np.fft.fftfreq(self.size)
        k = np.exp(-2.0 * (np.pi * radius) ** 2 * (f[0][None, :] ** 2 + f[1][:, None] ** 2))
        if a.ndim == 3:
            return np.stack([self.blur(a[..., i], radius * 2048 / self.size) for i in range(a.shape[2])], -1)
        return np.fft.irfft2(np.fft.rfft2(a) * k, s=a.shape).astype(np.float32)

    def bump(self, height: np.ndarray, strength: float) -> np.ndarray:
        """Slopes of a height field (white is high), OpenGL style: +y is up."""
        strength *= self.size / 2048
        dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * 0.5
        dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * 0.5
        return np.stack((-dx, dy), -1) * strength

    def grid(self, count: int, width: float, wobble: float = 0.0, seed: int = 0) -> np.ndarray:
        """1 on `count` evenly spaced lines each way (one on the tile's edge),
        falling to 0 over `width` (a fraction of the tile)."""
        t = np.arange(self.size, dtype=np.float32) / self.size
        d = np.abs((t * count + 0.5) % 1.0 - 0.5) / count
        shift = (self.noise(24, seed, 3) - 0.5) * wobble if wobble else 0.0
        near = np.minimum(d[None, :], d[:, None]) + np.abs(shift)
        return np.clip(1.0 - near / width, 0.0, 1.0)


def _smooth_grid(grid: np.ndarray, size: int) -> np.ndarray:
    """A small periodic grid of values, smoothly interpolated up to size."""
    def axis(n):
        t = np.arange(size) / size * n
        i = t.astype(int) % n
        f = (t - np.floor(t)).astype(np.float32)
        return i, (i + 1) % n, f * f * (3 - 2 * f)
    y0, y1, fy = axis(grid.shape[0])
    x0, x1, fx = axis(grid.shape[1])
    top = grid[np.ix_(y0, x0)] * (1 - fx) + grid[np.ix_(y0, x1)] * fx
    bottom = grid[np.ix_(y1, x0)] * (1 - fx) + grid[np.ix_(y1, x1)] * fx
    return top * (1 - fy[:, None]) + bottom * fy[:, None]


def step(lo: float, hi: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - lo) / (hi - lo), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    if np.ndim(t) == 2 and (np.ndim(a) == 3 or np.ndim(b) in (1, 3)):
        t = t[..., None]
    return a * (1 - t) + b * t


def grey(color: np.ndarray) -> np.ndarray:
    return color @ np.array([0.2126, 0.7152, 0.0722], np.float32)


def rgb(*values: float) -> np.ndarray:
    """An sRGB colour, 0 to 255."""
    return np.array(values, np.float32) / 255.0


def detail_of(c: Canvas, a: np.ndarray, radius: float) -> np.ndarray:
    """What a layer has finer than `radius`, centred on 1: multiply it in."""
    base = np.maximum(c.blur(a, radius), 0.02)
    return a / (base[..., None] if a.ndim == 3 and base.ndim == 2 else base)


# --- Recipes ------------------------------------------------------------------------
# Each returns {color, slope, ao, rough, bare}; `finish` packs it.
def asphalt(c: Canvas) -> dict:
    """Worn road surface: open aggregate, its binder polished off the stones,
    two sealed cracks a tile, and old oil."""
    color = c.load("asphalt_02", "color")
    lum = grey(color)
    # The scan's cracks are black gashes that would repeat every 4 m: keep
    # them as shallow, dusty lines.
    crack = step(0.2, 0.08, c.blur(lum, 5))
    even = detail_of(c, lum, 60)
    stones = np.clip((even - 1.0) * 0.8 + 1.0, 0.35, 1.9)
    # Faint and broad: strong patches read as camouflage under a player's feet.
    oil = step(0.5, 1.0, c.noise(3, 3, 3)) * 0.1
    dust = step(0.4, 1.0, c.noise(3, 9, 3)) * 0.12
    out = rgb(120, 119, 115)[None, None] * stones[..., None]
    out = mix(out, rgb(60, 58, 55), crack * 0.5)
    out = mix(out, rgb(150, 143, 130), dust)
    out = out * (1 - oil[..., None])
    rough = 0.86 - (even - 1.0) * 0.12 - oil * 0.7
    return {"color": out, "slope": c.slope("asphalt_02") * 1.35, "rough": rough,
            "ao": c.load("asphalt_02", "ao") * (1 - crack * 0.4)}


def concrete_floor(c: Canvas, joints: bool = True) -> dict:
    """The yard: 2 m precast slabs in steel edges, as European quays and
    terminals are laid (without `joints`, one plain pour, for floors whose
    slabs are modelled). The joints sit on half repeats, so the shader's shifted
    sample (`anti_tile`, half a repeat each way) lands joint on joint and only
    swaps the slabs."""
    fine = detail_of(c, grey(c.load("gravel_concrete_03", "color", 2)), 40)
    scratched = detail_of(c, grey(c.load("concrete_floor_worn_001", "color", 1)), 120)
    blotch = c.blur(grey(c.load("concrete_floor_02", "color")), 9)
    blotch = (blotch - blotch.mean()) / blotch.std()
    # Every slab was cast on another day: a shade apart, some warmer.
    shade = np.array([[0.02, -0.05], [-0.015, 0.045]], np.float32)
    warm = np.array([[0.0, 0.5], [1.0, 0.2]], np.float32)
    cell = np.repeat(np.repeat(np.arange(4).reshape(2, 2), c.size // 2, 0), c.size // 2, 1)
    tone = 1.0 + shade.ravel()[cell] + blotch * 0.05
    out = mix(rgb(147, 146, 141), rgb(153, 146, 131), warm.ravel()[cell] * 0.8)
    out = out * (tone * fine**0.8 * scratched**1.1)[..., None]
    if not joints:
        out = rgb(150, 146, 136) * ((1.0 + blotch * 0.02) * fine**0.8 * scratched**0.8)[..., None]
    # Oil and tyre rubber near the middle, silt caught along the joints.
    oil = step(0.6, 1.0, c.noise(4, 21)) * 0.2 * joints
    out = out * (1 - oil[..., None] * np.array([0.9, 1.0, 1.08], np.float32))
    silt = c.grid(2, 0.03, 0.02, 5) * step(0.25, 0.7, c.noise(16, 31)) * joints
    out = mix(out, rgb(104, 95, 80), silt * 0.55)
    # The steel angle round each slab, 12 mm, and the open joint between.
    steel = step(0.0, 0.25, c.grid(2, 0.0048)) * joints
    gap = step(0.0, 0.5, c.grid(2, 0.0018)) * joints
    rust = c.load("Rust009", "color", 2)
    out = mix(out, mix(rgb(96, 88, 80), rust * 0.75, 0.55), steel * 0.85)
    out = mix(out, rgb(30, 28, 26), gap)
    # Spalled corners and edges, where wheels have broken the arris.
    chip = step(0.6, 0.72, c.noise(40, 8, 3)) * c.grid(2, 0.014) * joints
    out = mix(out, rgb(120, 114, 104), step(0.1, 0.4, chip) * (1 - gap) * 0.7)
    slope = c.slope("gravel_concrete_03", 2) * 1.1 + c.slope("concrete_floor_worn_001") * 1.4
    slope = slope + c.bump(-c.blur(gap, 2) * 1.0 - c.blur(chip, 3) * 0.5, 7.0)
    rough = 0.8 - (fine - 1.0) * 0.2 - oil * 0.8 + silt * 0.12 - steel * 0.18
    ao = c.load("gravel_concrete_03", "ao", 2) * (1 - 0.6 * c.blur(gap, 6))
    return {"color": out, "slope": slope, "rough": rough, "ao": ao}


def concrete_stained(c: Canvas) -> dict:
    """Cast in place and weathered: pores, trowel marks, rust and water stains,
    hairline cracks. Quays, plinths, yard walls."""
    base = grey(c.load("dirty_concrete", "color"))
    trowel = grey(c.load("Concrete017", "color"))
    pores = detail_of(c, grey(c.load("gravel_concrete_03", "color", 2, (0.3, 0.6))), 30)
    broad = c.blur(base, 30)
    tone = 1.0 + (base - broad) * 0.55 + (c.blur(trowel, 3) - trowel.mean()) * 0.35
    out = rgb(152, 149, 141) * (tone * pores**0.8)[..., None]
    # The scan's dark patches as thin brown stains, not holes.
    stain = step(0.42, 0.26, c.blur(base, 4)) * 0.4
    out = mix(out, out * rgb(205, 180, 150), stain)
    pale = step(0.6, 0.85, c.noise(6, 14)) * 0.16
    out = mix(out, rgb(186, 184, 178), pale)
    crack = step(0.3, 0.12, grey(c.load("cracked_concrete_02", "color")))
    crack = step(0.35, 0.8, c.blur(crack, 2)) * step(0.4, 0.6, c.noise(3, 77))
    out = mix(out, rgb(70, 64, 56), crack * 0.6)
    slope = c.slope("dirty_concrete") * 0.6 + c.slope("Concrete017") * 0.8
    slope = slope + c.slope("gravel_concrete_03", 2, (0.3, 0.6)) + c.bump(-c.blur(crack, 2), 5.0)
    return {"color": out, "slope": slope, "rough": 0.84 - (pores - 1) * 0.2 - pale * 0.3,
            "ao": c.load("dirty_concrete", "ao") * (1 - crack * 0.4)}


def concrete_panels(c: Canvas) -> dict:
    """Shuttered concrete: 1 m panels at a 3 m tile, tie holes at their
    corners, rain-washed from the joints down."""
    base = grey(c.load("Concrete008", "color"))
    pores = detail_of(c, grey(c.load("Concrete042A", "color", 2)), 40)
    streak = c.noise(3, 41, 5, (10, 1))
    wash = c.noise(3, 42, 4, (3, 1))
    tone = (base / base.mean()) ** 1.25 * pores**0.7
    tone = tone * (1 - 0.24 * step(0.5, 0.95, streak) * step(0.3, 0.8, wash)) * (1 + (wash - 0.5) * 0.18)
    out = mix(rgb(104, 104, 101), rgb(108, 101, 90), step(0.45, 0.9, streak) * 0.6) * tone[..., None]
    slope = c.slope("Concrete008") * 1.3 + c.slope("Concrete042A", 2) * 0.7
    return {"color": out, "slope": slope, "rough": 0.82 - (tone - tone.mean()) * 0.25,
            "ao": c.load("Concrete008", "ao")}


def _paint_wear(c: Canvas, seed: int, cover: float, fine: np.ndarray | None = None, cells: int = 48) -> np.ndarray:
    """Where paint has gone: ragged chips about a `cells`th of the tile across,
    a little thicker in patches, about `cover` of the surface."""
    patch = c.noise(5, seed, 3)
    rag = c.noise(cells, seed + 1, 5)
    field = patch * 0.22 + rag * 0.78 + (0 if fine is None else (fine - 0.5) * 0.3)
    edge = float(np.quantile(field, 1 - cover))
    return step(edge - 0.008, edge + 0.012, field)


def concrete_smooth(c: Canvas) -> dict:
    """Painted render, tinted by the look: walls, kerbs, plinths, road paint.
    Roller texture, hairline cracks, rain streaks, and small chips to the
    cement under it."""
    roller = grey(c.load("plastered_wall", "color", 2))
    roller = detail_of(c, roller, 40)
    broad = c.noise(4, 5, 4)
    streak = step(0.55, 1.0, c.noise(4, 6, 5, (9, 1))) * 0.1
    tone = (1 + (broad - 0.5) * 0.07) * roller**0.6 * (1 - streak)
    out = np.repeat((tone * 0.78)[..., None], 3, 2)
    bare = _paint_wear(c, 61, 0.011, grey(c.load("plastered_wall", "color", 1)))
    crack = grey(c.load("painted_concrete", "color"))
    crack = step(0.17, 0.1, c.blur(crack, 1)) * step(0.45, 0.6, c.noise(3, 19))
    cement = rgb(140, 135, 126) * detail_of(c, grey(c.load("gravel_concrete_03", "color", 2)), 30)[..., None]
    # A chip's lip catches dirt.
    lip = np.clip(c.blur(bare, 5) * 2.2, 0, 1) * (1 - bare)
    out = out * (1 - lip * 0.16)[..., None]
    out = mix(out, cement, bare)
    out = mix(out, out * 0.62, np.clip(crack, 0, 1) * 0.6)
    slope = c.slope("plastered_wall", 2) * 0.9 + c.bump(-c.blur(bare, 1.5), 2.2)
    return {"color": out, "slope": slope, "rough": 0.66 + (1 - roller) * 0.3 + bare * 0.2 + streak * 0.8,
            "ao": c.load("plastered_wall", "ao", 2), "bare": bare}


def concrete_plain(c: Canvas) -> dict:
    """`concrete_floor` as one plain pour: the Testing Area's modelled slabs."""
    return concrete_floor(c, joints=False)


def concrete_cast(c: Canvas) -> dict:
    """Bare cast concrete, tinted by the look: moulded blocks, copings, and
    culverts. Pores, form marks, and faint runs, with no paint to chip."""
    form = grey(c.load("Concrete017", "color"))
    pores = detail_of(c, grey(c.load("gravel_concrete_03", "color", 2)), 30)
    streak = step(0.55, 1.0, c.noise(4, 26, 5, (9, 1))) * 0.07
    tone = (1 + (c.noise(4, 25, 4) - 0.5) * 0.1 + (c.blur(form, 3) - form.mean()) * 0.3) * pores**0.8 * (1 - streak)
    return {"color": np.repeat((tone * 0.78)[..., None], 3, 2),
            "slope": c.slope("Concrete017") * 0.8 + c.slope("gravel_concrete_03", 2) * 0.9,
            "rough": 0.8 - (pores - 1) * 0.2, "ao": c.load("gravel_concrete_03", "ao", 2)}


def painted_block(c: Canvas) -> dict:
    """Painted concrete blockwork, tinted by the look. At a 3 m tile the scan's
    courses are the standard block, 440 x 215 mm with 10 mm joints."""
    scan = c.load("plaster_brick_pattern", "color")
    lum = grey(scan)
    soft = c.blur(lum, 3)
    # The scan's mortar is paler than its blocks; under paint it only shades.
    joint = step(1.035, 1.1, soft / np.maximum(c.blur(lum, 60), 0.02))
    pores = detail_of(c, grey(c.load("gravel_concrete_03", "color", 2)), 24)
    broad = c.noise(4, 15, 4)
    streak = step(0.55, 1.0, c.noise(4, 16, 5, (9, 1))) * 0.12
    tone = (1 + (broad - 0.5) * 0.08) * pores**0.35 * (1 - streak) * (1 - joint * 0.13)
    out = np.repeat((tone * 0.78)[..., None], 3, 2)
    bare = _paint_wear(c, 67, 0.009, pores * 0.5)
    cement = rgb(146, 141, 131) * (pores**0.9)[..., None]
    lip = np.clip(c.blur(bare, 5) * 2.2, 0, 1) * (1 - bare)
    out = mix(out * (1 - lip * 0.16)[..., None], cement, bare)
    slope = c.slope("plaster_brick_pattern") * 1.2 + c.slope("gravel_concrete_03", 2) * 0.7
    slope = slope + c.bump(-c.blur(joint, 3), 6.0) + c.bump(-c.blur(bare, 1.5), 3.0)
    return {"color": out, "slope": slope, "rough": 0.68 + bare * 0.18 + streak * 0.8 + joint * 0.08,
            "ao": c.load("plaster_brick_pattern", "ao") * (1 - joint * 0.3), "bare": bare}


def plaster(c: Canvas) -> dict:
    """Interior walls and ceilings: rolled emulsion, close to even."""
    roller = detail_of(c, grey(c.load("painted_plaster_wall", "color", 2)), 60)
    broad = c.noise(4, 25, 4)
    tone = roller**0.8 * (1 + (broad - 0.5) * 0.05)
    slope = c.slope("painted_plaster_wall", 2) * 1.1
    return {"color": np.repeat((tone * 0.78)[..., None], 3, 2), "slope": slope,
            "rough": 0.8 + (1 - roller) * 0.3, "ao": c.load("painted_plaster_wall", "ao", 2)}


def _rusted(c: Canvas, bare: np.ndarray, seed: int, rusty: float) -> np.ndarray:
    """What shows where the paint has gone: rust at the heart of a chip and
    grey primer round it, `rusty` the share of rust."""
    rust = c.load("Rust009", "color", 2) * 0.95
    primer = rgb(104, 100, 95) * detail_of(c, grey(c.load("green_metal_rust", "color")), 30)[..., None]
    heart = np.clip(c.blur(bare, 4) * 1.15, 0, 1) * mix(0.6, 1.25, c.noise(8, seed))
    return mix(primer, rust, step(0.85 - rusty * 0.6, 1.05 - rusty * 0.6, heart))


def _bleed(c: Canvas, bare: np.ndarray, length: int, seed: int) -> np.ndarray:
    """Rust washed straight down from each chip, fading over `length` texels."""
    length = max(8, length * c.size // 2048)
    streak = np.zeros_like(bare)
    k = np.exp(-np.arange(length * 2) / (length * 0.5)).astype(np.float32)
    f = np.fft.rfft(bare, axis=0) * np.fft.rfft(np.pad(k / k.sum(), (0, c.size - len(k))))[:, None]
    streak = np.fft.irfft(f, n=c.size, axis=0).astype(np.float32)
    return np.clip(streak * 4.0, 0, 1) * step(0.25, 0.8, c.noise(6, seed, 5, (12, 1)))


def painted_metal(c: Canvas) -> dict:
    """Painted steel plate, tinted by the look: even brushed-on paint,
    scratches to primer, chips that have started to rust."""
    scan = grey(c.load("green_metal_rust", "color"))
    # Its pale halos round old weld spots would read as spots of light: keep
    # the scan's dark marks, not its bright ones.
    brush = np.clip(detail_of(c, scan, 50), 0.7, 1.05)
    broad = c.noise(4, 35, 4)
    scratch = 1 - step(0.32, 0.5, c.load("PaintedMetal004", "color", 1, (0.2, 0.4))[..., 0]
                       - c.load("PaintedMetal004", "color", 1, (0.2, 0.4))[..., 1] + 0.05)
    # Only its fine lines: what survives a blur is a patch, which would show
    # the 1.5 m repeat across a whole wall.
    scratch = scratch * (1 - step(0.25, 0.55, c.blur(scratch, 9))) * step(0.42, 0.6, c.noise(3, 37, 3))
    bare = np.maximum(_paint_wear(c, 71, 0.0035, c.noise(90, 72, 2), 72), scratch * 0.55)
    lip = np.clip(c.blur(bare, 6) * 2.4, 0, 1) * (1 - bare)
    tone = (1 + (broad - 0.5) * 0.08) * brush**0.5 * (1 - lip * 0.14)
    out = np.repeat((tone * 0.78)[..., None], 3, 2)
    bleed = _bleed(c, bare, 150, 73) * (1 - bare)
    out = mix(out, _rusted(c, bare, 74, 0.55), bare)
    # Runs go in the bare mask too, faintly: a tint would turn them purple on blue.
    out = mix(out, rgb(134, 92, 62), bleed * 0.3)
    # Paint is a fifth of a millimetre thick: more relief than this reads as pits.
    slope = c.slope("green_metal_rust") * 0.35 + c.bump(-c.blur(bare, 2.0), 0.7)
    return {"color": out, "slope": slope, "rough": 0.5 + (1 - brush) * 0.3 + bare * 0.28 + bleed * 0.15
            + (broad - 0.5) * 0.1, "ao": 1 - lip * 0.2, "bare": np.maximum(bare, bleed * 0.3)}


def _sheet(c: Canvas, scan: str, seed: int, cover: float, relief: float, rusty: float, bleed_len: int) -> dict:
    """Painted ribbed sheet: the scan's ribs and fixings, chipped along the
    crowns, with rust run down from the chips."""
    lum = grey(c.load(scan, "color"))
    marks = np.clip(detail_of(c, lum, 70), 0.55, 1.35)
    n = c.slope(scan)
    # Rib flanks face sideways: paint goes first where they turn into a crown.
    flank = np.clip(np.abs(n[..., 0]), 0, 1)
    arris = np.clip(c.blur(flank, 6) * (1 - flank) * 3, 0, 1)
    broad = c.noise(4, seed, 4, (2, 1))
    field = c.noise(5, seed + 1, 3) * 0.2 + c.noise(56, seed + 2, 5) * 0.6 + arris * 0.2
    edge = float(np.quantile(field, 1 - cover))
    bare = step(edge - 0.008, edge + 0.012, field)
    lip = np.clip(c.blur(bare, 6) * 2.4, 0, 1) * (1 - bare)
    dirt = step(0.5, 1.0, c.noise(5, seed + 3, 5, (8, 1))) * 0.07
    tone = (1 + (broad - 0.5) * 0.09) * marks**0.8 * (1 - lip * 0.14) * (1 - dirt)
    out = np.repeat((tone * 0.78)[..., None], 3, 2)
    bleed = _bleed(c, bare, bleed_len, seed + 4) * (1 - bare)
    out = mix(out, _rusted(c, bare, seed + 5, rusty), bare)
    out = mix(out, rgb(134, 92, 62), bleed * 0.34)
    # The troughs see less sky than the crowns. In shade that is all that
    # draws the ribs, and the scans' own occlusion is nearly even: work the
    # height across the sheet out of its slopes, and shade by it.
    height = -np.cumsum(np.clip(n[..., 0], -3, 3).mean(0))
    height = height - np.linspace(height[0], height[-1], c.size)
    height = (height - height.min()) / max(float(np.ptp(height)), 1e-6)
    across = np.tile(height.astype(np.float32), (c.size, 1))
    ao = c.load(scan, "ao") * mix(0.5, 1.0, across)
    out = mix(out * mix(0.84, 1.0, across)[..., None], out, bare)
    return {"color": out, "slope": n * relief + c.bump(-c.blur(bare, 2.0), 1.0),
            "rough": 0.48 + dirt * 0.8 + bare * 0.3 + bleed * 0.15 + (broad - 0.5) * 0.1,
            "ao": ao * (1 - lip * 0.15), "bare": np.maximum(bare, bleed * 0.34)}


def container(c: Canvas) -> dict:
    """A shipping container's side: deep trapezoid ribs, knocked about."""
    return _sheet(c, "container_side", 81, 0.022, 1.0, 0.75, 260)


def corrugated(c: Canvas) -> dict:
    """Box-profile cladding on the sheds: narrow ribs, fixings in rows."""
    return _sheet(c, "box_profile_metal_sheet", 91, 0.005, 1.0, 0.5, 200)


def tread_plate(c: Canvas) -> dict:
    """Durbar plate: lugs worn bright by boots, dirt packed round them."""
    scan = c.load("DiamondPlate008C", "color")
    lum = grey(scan)
    n = c.slope("DiamondPlate008C")
    lug = np.clip(c.blur(np.hypot(n[..., 0], n[..., 1]), 7) * 2.2, 0, 1)
    dirt = step(0.2, 1.0, c.noise(4, 51, 3)) * (1 - lug) * 0.7
    tone = (lum / c.blur(lum, 80)) ** 0.9 * (1 + lug * 0.24) * (1 - dirt * 0.2)
    out = rgb(110, 111, 114) * tone[..., None]
    out = mix(out, rgb(92, 80, 64), dirt * 0.3)
    return {"color": out, "slope": n * 1.1, "rough": 0.52 - lug * 0.14 + dirt * 0.25,
            "ao": c.load("DiamondPlate008C", "ao"), "bare": np.clip(0.95 - dirt * 0.5, 0, 1)}


def planks(c: Canvas) -> dict:
    """Rough-sawn softwood: pallets, dunnage, hoardings. Boards from pale to
    weathered, no varnish."""
    a = c.load("raw_plank_wall", "color")
    lum = grey(a)[..., None]
    out = mix(lum * rgb(255, 236, 208), a, 0.5)
    weather = step(0.35, 0.8, c.noise(4, 55, 4, (1, 3)))
    out = mix(out, lum * rgb(232, 226, 214) * 0.86, weather * 0.6)
    return {"color": out, "slope": c.slope("raw_plank_wall") * 1.3, "rough": 0.84 - (lum[..., 0] - lum.mean()) * 0.2,
            "ao": c.load("raw_plank_wall", "ao")}


def gravel(c: Canvas) -> dict:
    """Crushed stone, angular and mixed: bunds, roofs, ballast."""
    a = c.load("Gravel022", "color")
    lum = grey(a)[..., None]
    out = mix(lum * rgb(255, 252, 244), a, 0.45)
    return {"color": out, "slope": c.slope("Gravel022"), "rough": 0.8 - (lum[..., 0] - lum.mean()) * 0.15,
            "ao": c.load("Gravel022", "ao")}


# set -> (recipe, size, mean sRGB colour or None to keep the recipe's grey
# 0.78, (mean roughness, its least and greatest)).
RECIPES: dict[str, tuple[Callable[[Canvas], dict], int, tuple | None, tuple]] = {
    "asphalt": (asphalt, 2048, (66, 66, 64), (0.84, 0.5, 0.97)),
    "concrete_floor": (concrete_floor, 2048, (134, 130, 120), (0.8, 0.42, 0.97)),
    "concrete_plain": (concrete_plain, 1024, (134, 130, 120), (0.8, 0.42, 0.97)),
    "concrete_cast": (concrete_cast, 1024, (198, 198, 197), (0.76, 0.5, 0.95)),
    "concrete_stained": (concrete_stained, 2048, (140, 136, 127), (0.83, 0.5, 0.97)),
    "concrete_panels": (concrete_panels, 2048, (102, 100, 95), (0.82, 0.5, 0.97)),
    "concrete_smooth": (concrete_smooth, 2048, (198, 198, 197), (0.68, 0.45, 0.95)),
    "painted_block": (painted_block, 2048, (198, 198, 197), (0.7, 0.48, 0.95)),
    "plaster": (plaster, 1024, (198, 198, 198), (0.8, 0.6, 0.97)),
    "painted_metal": (painted_metal, 2048, (196, 195, 193), (0.52, 0.3, 0.92)),
    "container": (container, 2048, (192, 190, 187), (0.54, 0.32, 0.92)),
    "corrugated": (corrugated, 2048, (165, 165, 164), (0.52, 0.32, 0.92)),
    "tread_plate": (tread_plate, 1024, (109, 109, 110), (0.54, 0.3, 0.9)),
    "planks": (planks, 1024, (116, 100, 82), (0.84, 0.6, 0.97)),
    "gravel": (gravel, 1024, (146, 142, 134), (0.82, 0.55, 0.97)),
}


def finish(layers: dict, mean: tuple | None, rough: tuple) -> tuple[Image.Image, Image.Image, Image.Image]:
    """The recipe's layers as the albedo, normal, and ORM images."""
    color = np.clip(layers["color"], 0.0, None)
    if mean:
        # A gain per channel, repeated because the clip at white moves it.
        for _ in range(4):
            got = np.clip(color, 0, 1).reshape(-1, 3).mean(0)
            color = color * (np.array(mean, np.float32) / 255.0 / np.maximum(got, 1e-3))
    # Nothing outdoors is darker than coal or whiter than fresh plaster.
    color = np.clip(color, 0.06, 0.96)
    slope = layers["slope"]
    length = np.sqrt((slope**2).sum(-1) + 1.0)
    normal = np.stack((slope[..., 0] / length, slope[..., 1] / length, 1.0 / length), -1)
    r = layers["rough"]
    r = np.clip(r + (rough[0] - r.mean()), rough[1], rough[2])
    orm = np.stack((np.clip(layers.get("ao", np.ones_like(r)), 0.25, 1), r,
                    np.clip(layers.get("bare", np.zeros_like(r)), 0, 1)), -1)

    def image(a):
        return Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB")
    return image(color), image(normal * 0.5 + 0.5), image(orm)


def build(name: str, out: Path) -> None:
    """Compose one set into `out`."""
    recipe, size, mean, rough = RECIPES[name]
    albedo, normal, orm = finish(recipe(Canvas(size)), mean, rough)
    out.mkdir(parents=True, exist_ok=True)
    albedo.save(out / "albedo.jpg", quality=92, optimize=True)
    # Chroma subsampling would halve a normal map's x and y resolution.
    normal.save(out / "normal.jpg", quality=92, subsampling=0)
    orm.save(out / "orm.jpg", quality=90, subsampling=0)
