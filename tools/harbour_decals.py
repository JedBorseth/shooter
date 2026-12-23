"""Generators for the harbour (Breakwater) decals. tools/build_decals.py runs
them; tools/decal_library.py holds each one's size, tags and sources.

Every generator draws in metres at twice the final resolution and returns
linear colour, opacity, and, for damage with real depth, a height map in metres
that the normals and occlusion come from. Two rules keep them from reading as
stickers:

- A stain (rust, water, soot, damp, oil film) is a dark or tinted film of
  partial opacity with no normal map. A decal's normal replaces the surface's,
  so a flat one would iron the brick out from under the stain.
- Nothing ends at the picture's edge, except where the thing itself starts on a
  line (a run under a sill, damp at the foot of a wall): `finish` checks it.
"""

from __future__ import annotations

import io
import json
import urllib.request
import zipfile
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from scipy import ndimage
from scipy.spatial import cKDTree
from skimage.graph import route_through_array
from skimage.segmentation import watershed

CACHE = Path.home() / ".cache/shooter-textures"
AGENT = {"User-Agent": "asset-fetcher/1.0"}
SS = 2  # supersampling
# Real size in metres of the Poly Haven scans used here.
SCANS = {
    "burned_ground_01": 1.0, "concrete_debris": 2.0, "rubble": 2.0, "red_bricks_04": 2.5,
    "cracked_concrete_wall": 1.0, "rough_plasterbrick_05": 1.5, "worn_mossy_plasterwall": 1.8,
    "rust_coarse_01": 2.2, "mossy_brick": 1.45, "asphalt_04": 4.04, "brown_mud": 1.3,
}
LUMA = np.array([0.2126, 0.7152, 0.0722], np.float32)


# ---- Sources ---------------------------------------------------------------------

def download(url: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=180) as response:
        return response.read()


def to_linear(srgb: np.ndarray) -> np.ndarray:
    return np.where(srgb <= 0.04045, srgb / 12.92, ((srgb + 0.055) / 1.055) ** 2.4).astype(np.float32)


def to_srgb(linear: np.ndarray) -> np.ndarray:
    linear = np.clip(linear, 0, 1)
    return np.where(linear <= 0.0031308, linear * 12.92, 1.055 * linear ** (1 / 2.4) - 0.055)


@lru_cache(maxsize=6)
def scan(name: str, channel: str) -> np.ndarray:
    """A 2K Poly Haven map: `diff` as linear RGB, `disp` from 0 to 1."""
    suffix = "jpg" if channel == "diff" else "png"
    path = CACHE / "polyhaven" / f"{name}_{channel}_2k.{suffix}"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        files = json.loads(download(f"https://api.polyhaven.com/files/{name}"))
        key = {"diff": "Diffuse", "disp": "Displacement"}[channel]
        path.write_bytes(download(files[key]["2k"][suffix]["url"]))
    if channel == "diff":
        return to_linear(np.asarray(Image.open(path).convert("RGB"), np.float32) / 255)
    grey = cv2.imread(str(path), cv2.IMREAD_UNCHANGED).astype(np.float32)
    grey = grey[..., 0] if grey.ndim == 3 else grey
    low, high = np.percentile(grey, (0.5, 99.5))
    return np.clip((grey - low) / (high - low), 0, 1)


@lru_cache(maxsize=8)
def leak(name: str) -> tuple[np.ndarray, np.ndarray]:
    """An ambientCG leak decal: linear colour and opacity."""
    path = CACHE / f"{name}_1K-PNG.zip"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(download(f"https://ambientcg.com/get?file={path.name}"))
    with zipfile.ZipFile(path) as archive:
        def part(suffix: str, mode: str) -> np.ndarray:
            entry = next(n for n in archive.namelist() if n.endswith(f"_{suffix}.png"))
            return np.asarray(Image.open(io.BytesIO(archive.read(entry))).convert(mode), np.float32) / 255
        return to_linear(part("Color", "RGB")), part("Opacity", "L")


# ---- Canvas, noise and shapes -----------------------------------------------------

class Canvas:
    """A picture `size` metres wide and high, with x right and y down from its centre."""

    def __init__(self, size, px, seed):
        self.w, self.h = size
        self.shape = (px[1] * SS, px[0] * SS)
        self.ppm = self.shape[1] / self.w
        self.rng = np.random.default_rng(seed)
        rows, cols = self.shape
        self.x = ((np.arange(cols) + 0.5) / cols - 0.5)[None, :].astype(np.float32) * self.w
        self.y = ((np.arange(rows) + 0.5) / rows - 0.5)[:, None].astype(np.float32) * self.h
        self.x = np.repeat(self.x, rows, 0)
        self.y = np.repeat(self.y, cols, 1)

    def fbm(self, longest, shortest=0.0, slope=1.0, stretch=(1.0, 1.0)) -> np.ndarray:
        """Noise (mean 0, deviation 1) of wavelengths between the two, in metres.
        `stretch` lengthens it along x and y."""
        rows, cols = self.shape
        pad = (rows + rows // 4, cols + cols // 4)
        fy = np.fft.fftfreq(pad[0], 1 / self.ppm)[:, None] * stretch[1]
        fx = np.fft.rfftfreq(pad[1], 1 / self.ppm)[None, :] * stretch[0]
        f = np.hypot(fx, fy)
        gain = np.zeros_like(f)
        keep = f > 0.35 / longest
        gain[keep] = np.maximum(f[keep], 1 / longest) ** (-1 - slope)
        if shortest > 0:
            gain *= np.exp(-((f * shortest) ** 2))
        noise = np.fft.irfft2(np.fft.rfft2(self.rng.standard_normal(pad)) * gain, pad)[:rows, :cols]
        return ((noise - noise.mean()) / max(noise.std(), 1e-9)).astype(np.float32)

    def sample(self, name, channel, scale=1.0) -> np.ndarray:
        """A scan at its real size, from a random place on it."""
        image = scan(name, channel)
        side = max(8, round(SCANS[name] * scale * self.ppm))
        mode = cv2.INTER_AREA if side < image.shape[0] else cv2.INTER_CUBIC
        image = cv2.resize(image, (side, side), interpolation=mode)
        rows = (np.arange(self.shape[0]) + self.rng.integers(side)) % side
        cols = (np.arange(self.shape[1]) + self.rng.integers(side)) % side
        return image[rows][:, cols]

    def fade(self, left=0.0, right=0.0, top=0.0, bottom=0.0, rough=0.35) -> np.ndarray:
        """1 inside, falling to 0 over each named margin (metres) along a ragged line."""
        out = np.ones(self.shape, np.float32)
        ragged = self.fbm(0.5, 0.01, 0.9)
        for margin, distance in ((left, self.x + self.w / 2), (right, self.w / 2 - self.x),
                                 (top, self.y + self.h / 2), (bottom, self.h / 2 - self.y)):
            if margin:
                t = distance / margin
                out *= smooth(0.0, 1.0, t + rough * ragged * np.clip(t, 0, 1) * (1 - np.clip(t, 0, 1)) * 2)
                out *= smooth(0.0, 0.12, t)
        return out

    def blur(self, image, metres) -> np.ndarray:
        return cv2.GaussianBlur(image.astype(np.float32), (0, 0), max(metres * self.ppm, 0.3))

    def warp(self, image, amount, longest, shortest=0.004) -> np.ndarray:
        rows, cols = np.indices(self.shape, np.float32)
        dx = self.fbm(longest, shortest, 0.6) * amount * self.ppm
        dy = self.fbm(longest, shortest, 0.6) * amount * self.ppm
        return cv2.remap(image.astype(np.float32), cols + dx, rows + dy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

    def cells(self, spacing, warp=0.25) -> tuple[np.ndarray, np.ndarray]:
        """Fracture cells: each pixel's cell number, and the cells' centres in metres."""
        margin = spacing * 2
        nx, ny = int((self.w + 2 * margin) / spacing), int((self.h + 2 * margin) / spacing)
        gx, gy = np.meshgrid(np.arange(nx), np.arange(ny))
        points = np.stack([gx.ravel(), gy.ravel()], 1) + self.rng.uniform(-0.55, 0.55, (nx * ny, 2))
        points = points * spacing - np.array([self.w / 2 + margin, self.h / 2 + margin])
        amount = spacing * warp
        where = np.stack([self.x + self.fbm(spacing, 0.004, 0.4) * amount * 0.5,
                          self.y + self.fbm(spacing, 0.004, 0.4) * amount * 0.5], -1)
        _, index = cKDTree(points).query(where.reshape(-1, 2), workers=2)
        return index.reshape(self.shape), points

    def pick(self, field, points) -> np.ndarray:
        """A field's value at points given in metres."""
        cols = np.clip((points[:, 0] / self.w + 0.5) * self.shape[1], 0, self.shape[1] - 1).astype(int)
        rows = np.clip((points[:, 1] / self.h + 0.5) * self.shape[0], 0, self.shape[0] - 1).astype(int)
        return field[rows, cols]

    def inside(self, mask) -> np.ndarray:
        """Distance in metres into a mask."""
        return ndimage.distance_transform_edt(mask).astype(np.float32) / self.ppm


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    """Blend fields, or colours (arrays of three, or pictures) by a field."""
    if np.ndim(t) == 2 and any(np.ndim(v) in (1, 3) for v in (a, b)):
        t = t[..., None]
    return a * (1 - t) + b * t


def colour(*rgb) -> np.ndarray:
    return np.array(rgb, np.float32)


def grade(rgb, mean, chroma=1.0, contrast=1.0) -> np.ndarray:
    """Balance a scan to a mean linear colour, keeping its variation."""
    light = np.maximum(rgb @ LUMA, 1e-4)
    tint = rgb / light[..., None]
    tint = 1 + (tint / np.maximum(tint.mean((0, 1)), 1e-4) - 1) * chroma
    level = (light / light.mean()) ** contrast
    return (np.maximum(tint, 0.05) * (level / level.mean())[..., None] * colour(*mean)).astype(np.float32)


def over(canvas_rgb, canvas_a, rgb, a):
    """Lay a film over what is there (straight alpha)."""
    out = a + canvas_a * (1 - a)
    weight = np.where(out > 1e-5, a / np.maximum(out, 1e-5), 0)
    return mix(canvas_rgb, rgb, weight), out


# ---- Output ------------------------------------------------------------------------

def finish(c: Canvas, rgb, alpha, height=None, rough=None, metal=0.0, ao=None, edges="", slope=1.6) -> dict:
    """8-bit albedo, and normal and ORM where asked for, at final size.
    `edges` names the sides (l, r, t, b) that may carry opacity to the border."""
    rgb = np.broadcast_to(rgb, (*c.shape, 3)).astype(np.float32)
    # The harbour's sun and exposure put white render at 0.30 albedo
    # (tools/harbour_looks.py). Bring whites, papers and fresh breaks down to it
    # and leave the darks alone, or they burn out beside the walls.
    rgb = rgb / (1 + 1.35 * (rgb @ LUMA))[..., None]
    alpha = np.clip(alpha, 0, 1).astype(np.float32)
    rows, cols = c.shape[0] // SS, c.shape[1] // SS

    def small(image, premultiplied=True):
        weight = alpha if premultiplied else np.ones_like(alpha)
        full = weight[..., None] if image.ndim == 3 else weight
        # Colour spreads outward past the opacity, so filtering never finds a fringe.
        num = cv2.resize(image * full, (cols, rows), interpolation=cv2.INTER_AREA)
        den = cv2.resize(weight, (cols, rows), interpolation=cv2.INTER_AREA)
        out, have = num.copy(), den.copy()
        for sigma in (1.5, 5, 20, 80):
            more = cv2.GaussianBlur(num, (0, 0), sigma)
            much = cv2.GaussianBlur(den, (0, 0), sigma)
            lack = np.clip(1 - have / 0.02, 0, 1)
            out += more * (lack[..., None] if image.ndim == 3 else lack)
            have += much * lack
        have = np.maximum(have, 1e-6)
        return out / (have[..., None] if image.ndim == 3 else have)

    a = cv2.resize(alpha, (cols, rows), interpolation=cv2.INTER_AREA)
    sides = {"l": a[:, 0], "r": a[:, -1], "t": a[0], "b": a[-1]}
    for side, line in sides.items():
        if side not in edges and line.max() > 0.02:
            raise ValueError(f"opacity {line.max():.2f} reaches the {side} edge")
    # Nothing in the harbour is blacker than soot.
    out_rgb = np.clip(small(rgb), 0.012, 0.36)
    dither = np.random.default_rng(1).uniform(-0.5, 0.5, (rows, cols, 1))
    albedo = np.clip(np.concatenate([to_srgb(out_rgb), a[..., None]], 2) * 255 + dither, 0, 255)
    albedo[..., 3][a < 0.004] = 0
    result = {"albedo": np.round(albedo).astype(np.uint8)}
    if height is not None:
        dy, dx = np.gradient(cv2.GaussianBlur(height.astype(np.float32), (0, 0), 0.8), 1 / c.ppm)
        steep = np.maximum(np.hypot(dx, dy) / slope, 1e-6)
        limit = np.tanh(steep) / steep
        n = np.stack([-dx * limit, dy * limit, np.ones_like(dx)], 2)
        n = cv2.resize(n, (cols, rows), interpolation=cv2.INTER_AREA)
        n /= np.linalg.norm(n, axis=2, keepdims=True)
        result["normal"] = np.round((n * 0.5 + 0.5) * 255).astype(np.uint8)
    if rough is not None:
        rough = np.broadcast_to(np.float32(rough), c.shape)
        metal = np.broadcast_to(np.float32(metal), c.shape)
        ao = np.ones(c.shape, np.float32) if ao is None else ao
        orm = np.stack([small(ao), small(rough), small(metal)], 2)
        # Occlusion and roughness are broad: half size reads the same.
        orm = cv2.resize(orm, (cols // 2, rows // 2), interpolation=cv2.INTER_AREA)
        result["orm"] = np.round(np.clip(orm, 0, 1) * 255).astype(np.uint8)
    return result


def cavity(c: Canvas, height, reach=0.012, strength=60.0) -> np.ndarray:
    """Occlusion of a height map (metres): how far each point lies under its surroundings."""
    out = np.ones(c.shape, np.float32)
    for k in (1, 3):
        under = c.blur(height, reach * k) - height
        out *= 1 / (1 + np.clip(under, 0, None) * strength / k)
    return out


def overhang(c: Canvas, height, reach=0.03) -> np.ndarray:
    """Soft shade under an upper edge, as daylight from above leaves in a recess."""
    shade = np.zeros(c.shape, np.float32)
    steps = 10
    for k in range(1, steps + 1):
        shift = max(1, round(reach * k / steps * c.ppm))
        above = np.zeros_like(height)
        above[shift:] = height[:-shift]
        shade = np.maximum(shade, np.clip((above - height) / 0.010, 0, 1) * (1 - k / (steps + 1)))
    return c.blur(shade, 0.003)


# ---- Runs and stains ------------------------------------------------------------------

def runs(c: Canvas, sources, count, wander=0.5, spread=0.01, top=0.0) -> np.ndarray:
    """Water carrying dirt down a wall: thousands of drops from `sources`
    (x metres, strength, reach metres), following shared channels. Returns the
    deposit, about 1 where a run is well fed."""
    rows, cols = c.shape
    weights = np.array([s[1] for s in sources], float)
    pick = c.rng.choice(len(sources), count, p=weights / weights.sum())
    at = np.array([s[0] for s in sources])[pick]
    x = (at + c.rng.normal(0, spread, count) + c.w / 2) * c.ppm
    reach = np.array([s[2] for s in sources])[pick] * c.rng.beta(1.3, 1.6, count) * c.ppm
    drift = c.fbm(0.18, 0.006, 1.0, stretch=(0.35, 1.6))
    own = np.zeros(count)
    out = np.zeros(c.shape, np.float32)
    start = int(top * c.ppm)
    for row in range(start, rows):
        live = row - start < reach
        if not live.any():
            break
        col = np.clip(x, 0, cols - 1).astype(int)
        own = own * 0.985 + c.rng.normal(0, 0.05, count)
        x += (drift[row, col] * 0.35 + own * 0.6) * wander
        left = 1 - (row - start) / np.maximum(reach, 1)
        np.add.at(out[row], col[live], (0.35 + 0.65 * left[live]))
    out = c.blur(out, 0.0012) + 0.35 * c.blur(out, 0.006)
    return 1 - np.exp(-out / np.percentile(out[out > out.max() * 0.02], 88))


RUST_DENSE, RUST_THIN = colour(0.030, 0.0125, 0.0065), colour(0.128, 0.050, 0.012)


def rust(c: Canvas, sources, count=3500, wash=0.5, strength=0.92, spread=0.008):
    deposit = runs(c, sources, count, 0.55, spread, 0.01)
    broad = runs(c, [(x, s, r * 0.75) for x, s, r in sources], count // 2, 0.9, spread * 4, 0.01)
    broad = c.blur(broad, 0.014)
    # The film between the runs: thin vertical streaks, widest near the fitting.
    t = (c.y + c.h / 2)
    film = np.zeros(c.shape, np.float32)
    for x, weight, reach in sources:
        wide = spread * 2.2 + 0.030 + 0.020 * np.sqrt(np.clip(t, 0, None))
        film = np.maximum(film, weight * np.exp(-(((c.x - x) / wide) ** 2)) * smooth(reach * 0.95, 0.0, t))
    streaks = c.fbm(0.030, 0.0015, 0.5, stretch=(1, 14))
    film = film * smooth(-1.6, 1.3, streaks) * (0.85 + 0.15 * c.fbm(0.2, 0.01))
    grain = c.fbm(0.05, 0.002, 0.3)
    texture = c.sample("rust_coarse_01", "diff") @ LUMA
    texture = texture / texture.mean()
    density = np.clip(deposit * (0.50 + 0.14 * grain) + wash * 0.55 * broad + 0.85 * film, 0, 1)
    head = np.zeros(c.shape, np.float32)
    for x, s, _ in sources:
        d = np.hypot(c.x - x, (c.y + c.h / 2 - 0.022) * 0.8)
        head = np.maximum(head, smooth(0.020 + 0.012 * s, 0.004, d + c.fbm(0.02, 0.002, 0.5) * 0.002) * min(1, s))
    density = np.maximum(density, head * 0.95)
    rgb = mix(RUST_THIN, RUST_DENSE, smooth(0.35, 1.0, density)) * np.clip(texture, 0.6, 1.4)[..., None]
    alpha = density ** 0.9 * strength * c.fade(left=0.03, right=0.03, bottom=0.12)
    return finish(c, rgb, alpha * smooth(0.004, 0.014, c.y + c.h / 2))


def rust_bolt(c):
    return rust(c, [(-0.01, 1, 1.25)], 1300)


def rust_bracket(c):
    return rust(c, [(-0.17, 1, 1.5), (0.15, 0.8, 1.05), (0.19, 0.35, 1.8)], 2600)


def rust_rail(c):
    places = np.linspace(-1.05, 1.05, 8) + c.rng.uniform(-0.03, 0.03, 8)
    return rust(c, [(x, c.rng.uniform(0.25, 1), c.rng.uniform(0.35, 1.35)) for x in places], 7000, 0.4)


def rust_wash(c):
    """A broad stain under a rotten gutter joint."""
    places = np.clip(c.rng.normal(0, 0.17, 24), -0.42, 0.42)
    return rust(c, [(x, c.rng.uniform(0.15, 1) * np.exp(-(x / 0.30) ** 2), c.rng.uniform(0.5, 2.2) * np.exp(-(x / 0.55) ** 2))
                    for x in places], 11000, 0.8, 0.90, 0.012)


def leak_film(c, name, mean, chroma, strength, flip=False, cut=0.12, lengthen=0.0, crop=(0.0, 1.0)):
    """An ambientCG leak scan, spread over the canvas and given a ragged outline."""
    rgb, opacity = leak(name)
    lo, hi = (int(v * rgb.shape[1]) for v in crop)
    rgb, opacity = rgb[:, lo:hi], opacity[:, lo:hi]
    if flip:
        rgb, opacity = rgb[:, ::-1], opacity[:, ::-1]
    size = (c.shape[1], c.shape[0])
    rgb = np.maximum(cv2.resize(rgb, size, interpolation=cv2.INTER_CUBIC), 0.004)
    opacity = np.clip(cv2.resize(opacity, size, interpolation=cv2.INTER_CUBIC), 0, 1)
    # Uneven length across the width, so the lower edge is not one line.
    column = c.fbm(1.1, 0.12, 0.9, stretch=(1, 50))
    t = (c.y + c.h / 2) / c.h
    limit = np.clip(0.72 + lengthen + 0.2 * column, 0.25, 0.97)
    opacity = opacity * smooth(limit, limit * 0.45, t)
    grain = 1 + 0.12 * c.fbm(0.03, 0.002, 0.3)
    alpha = np.clip(opacity * grain, 0, 1) ** 0.85 * strength
    return grade(rgb, mean, chroma, 0.7), alpha * c.fade(left=cut, right=cut, bottom=0.05)


def water_run_sill(c):
    rgb, alpha = leak_film(c, "Leaking001", (0.034, 0.033, 0.029), 0.5, 0.85, cut=0.35, crop=(0.0, 0.62))
    return finish(c, rgb, alpha * smooth(0, 0.02, c.y + c.h / 2), edges="t")


def water_run_parapet(c):
    rgb, alpha = leak_film(c, "Leaking005", (0.030, 0.029, 0.026), 0.5, 1.5, True, 0.5, 0.1)
    fine = runs(c, [(x, c.rng.uniform(0.2, 1), c.rng.uniform(0.5, 1.7)) for x in np.sort(c.rng.uniform(-1.35, 1.35, 40))], 9000, 0.4)
    alpha = np.maximum(alpha, fine * 0.46 * c.fade(left=0.3, right=0.3, bottom=0.1))
    return finish(c, rgb, alpha * smooth(0, 0.02, c.y + c.h / 2), edges="t")


def algae_run_parapet(c):
    rgb, alpha = leak_film(c, "Leaking003", (0.040, 0.046, 0.022), 1.0, 0.66, cut=0.4, crop=(0.3, 1.0))
    return finish(c, rgb, alpha * smooth(0, 0.02, c.y + c.h / 2), edges="t")


def algae_run_downpipe(c):
    """A leaking downpipe: a wet green column with a dark core, spreading at the foot."""
    core = runs(c, [(0, 1, 2.6), (0.03, 0.6, 2.4), (-0.04, 0.5, 2.0)], 2600, 0.7, 0.012)
    broad = runs(c, [(x, 1, 2.6) for x in c.rng.normal(0, 0.075, 16)], 4200, 0.9, 0.02)
    t = (c.y + c.h / 2) / c.h
    patch = c.fbm(0.25, 0.004, 0.7, stretch=(1, 1.6))
    halo = np.exp(-((c.x + 0.03 * c.fbm(0.7, 0.1, stretch=(20, 1))) / (0.06 + 0.13 * t)) ** 2)
    green = np.clip(halo * (0.55 + 0.35 * patch), 0, 1) * smooth(0, 0.25, t + 0.1)
    rgb = mix(colour(0.052, 0.066, 0.020), colour(0.026, 0.027, 0.018), np.clip(core + 0.5 * broad, 0, 1))
    rgb = rgb * (1 + 0.18 * c.fbm(0.03, 0.002, 0.3))[..., None]
    alpha = 1 - (1 - 0.62 * green) * (1 - 0.6 * core) * (1 - 0.35 * broad)
    return finish(c, rgb, alpha * c.fade(left=0.08, right=0.08, bottom=0.22, top=0.03))


def grime_patch(c):
    """Black and green growth cut out of a scanned wall by its own colour."""
    rgb = c.sample("worn_mossy_plasterwall", "diff")
    light = rgb @ LUMA
    dark = smooth(0.92, 0.35, light / c.blur(light, 0.5))
    green = smooth(0.03, 0.22, (rgb[..., 1] - 0.5 * (rgb[..., 0] + rgb[..., 2])) / np.maximum(light, 1e-3))
    mask = np.clip(dark + 0.6 * green, 0, 1)
    blob = smooth(-0.55, 0.75, 1.15 - np.hypot(c.x / (c.w * 0.47), c.y / (c.h * 0.47)) * 1.5 + 0.42 * c.fbm(0.7, 0.02, 0.9))
    film = np.minimum(rgb * 0.42, 0.10)
    return finish(c, film, mask * blob * 0.78 * c.fade(0.15, 0.15, 0.15, 0.15))


def salt(c, tide):
    """Efflorescence: salts carried out of the wall, thickest where it dries."""
    if tide:
        line = 0.10 * c.fbm(0.9, 0.05, 1.0, stretch=(1, 30))
        band = np.exp(-((c.y + 0.12 + line) / 0.10) ** 2) + 0.55 * np.exp(-((c.y - 0.13 + line * 1.4) / 0.15) ** 2)
    else:
        d = np.hypot(c.x / (c.w * 0.42), c.y / (c.h * 0.42)) + 0.26 * c.fbm(0.6, 0.03, 0.9)
        band = np.exp(-((d - 0.68) / 0.20) ** 2) + 0.4 * smooth(0.9, 0.2, d)
    crust = smooth(-0.5, 1.5, 0.9 * c.fbm(0.16, 0.004, 0.55) + 0.7 * c.fbm(0.02, 0.0015, 0.2))
    down = smooth(-0.8, 1.6, c.fbm(0.12, 0.004, 0.6, stretch=(0.5, 3)))
    amount = np.clip(band * (0.25 + 0.95 * crust) * (0.45 + 0.75 * down), 0, 1)
    rgb = colour(0.46, 0.445, 0.40) * (1 + 0.10 * c.fbm(0.04, 0.002, 0.3))[..., None]
    return finish(c, rgb, amount * 0.54 * c.fade(0.2, 0.2, 0.1, 0.1))


def rising_damp(c, name, moss):
    """Ground water in the foot of a wall: a dark band under a wandering line, a
    dried salt edge on it, and growth along the ground."""
    up = c.h / 2 - c.y  # metres above the ground
    line = c.h * 0.52 + c.h * 0.055 * c.fbm(0.9, 0.03, 0.5, stretch=(1, 14)) + 0.020 * c.fbm(0.14, 0.004, 0.6)
    ends = c.fade(left=0.55, right=0.55)
    line = line * (0.55 + 0.45 * ends)
    wet = smooth(0.02, -0.10, up - line) * (0.72 + 0.12 * c.fbm(0.4, 0.004, 0.6) + 0.35 * smooth(0.35, 0.0, up))
    edge = np.exp(-((up - line - 0.012) / 0.022) ** 2) * smooth(-0.9, 1.2, c.fbm(0.18, 0.003, 0.5))
    _, growth = leak(name)
    growth = np.tile(growth, (1, 2))[:, :growth.shape[1] * 2]
    growth = cv2.resize(growth, (c.shape[1], round(c.shape[0] * 0.62)), interpolation=cv2.INTER_CUBIC)
    low = np.zeros(c.shape, np.float32)
    low[-growth.shape[0]:] = np.clip(growth, 0, 1)
    rgb = np.broadcast_to(colour(0.034, 0.030, 0.023), (*c.shape, 3))
    alpha = np.clip(wet, 0, 1) * 0.50 * ends
    rgb, alpha = over(rgb, alpha, colour(0.42, 0.40, 0.35), edge * 0.22 * ends)
    tint = colour(0.040, 0.050, 0.017) if moss else colour(0.032, 0.033, 0.020)
    rgb, alpha = over(rgb, alpha, tint * (1 + 0.3 * c.fbm(0.05, 0.002, 0.3))[..., None], low ** 0.8 * 0.8 * ends)
    return finish(c, rgb, alpha * smooth(0, 0.06, c.y + c.h / 2), edges="b")


# ---- Soot -------------------------------------------------------------------------------

SOOT = colour(0.017, 0.016, 0.015)


def polar(c, x0=0.0, y0=0.0):
    return np.hypot(c.x - x0, c.y - y0), np.arctan2(c.y - y0, c.x - x0)


def rays(c, x0, y0, around, along, slope=0.6) -> np.ndarray:
    """Noise streaked away from a point: `around` features to the circle,
    changing over `along` metres of radius."""
    r, angle = polar(c, x0, y0)
    size = 2048
    pad = np.random.default_rng(c.rng.integers(1 << 30)).standard_normal((512, size))
    fx = np.fft.rfftfreq(size, 1 / size)[None, :] / around
    reach = max(c.w, c.h) * 1.5
    fy = np.fft.fftfreq(512, reach / 512)[:, None] * along
    f = np.hypot(fx, fy)
    noise = np.fft.irfft2(np.fft.rfft2(pad) * np.maximum(f, 0.7) ** (-1 - slope) * (f > 0.05), pad.shape)
    noise = ((noise - noise.mean()) / noise.std()).astype(np.float32)
    # Smoke curls: let the streaks wander off straight lines, and wrap round.
    bend = 0.055 * c.fbm(0.9, 0.03, 0.8) + 0.02 * c.fbm(0.15, 0.01, 0.6)
    noise = np.concatenate([noise, noise[:, :4]], 1)
    u = (((angle + bend) / (2 * np.pi) + 0.5) % 1 * size).astype(np.float32)
    return cv2.remap(noise, u, (r / reach * 511).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def soot_plume(c):
    """Fire out of an opening, licking up the wall. The opening's head is the lower edge."""
    up = (c.h / 2 - c.y) / c.h
    sway = 0.10 * c.fbm(1.4, 0.2, stretch=(20, 1)) * up
    width = c.w * (0.36 + 0.07 * up) * (1 + 0.14 * c.fbm(0.8, 0.05, stretch=(20, 1)))
    across = np.abs(c.x - sway) / width
    tongue = c.fbm(0.35, 0.01, 0.8, stretch=(0.6, 3.5))
    body = smooth(1.12, 0.25, across + 0.16 * tongue) * smooth(1.02, 0.10, up + 0.10 * tongue + 0.22 * across ** 2)
    film = body * (0.90 + 0.05 * c.fbm(0.12, 0.003, 0.5))
    burnt = smooth(0.32, 0.0, up) * smooth(0.95, 0.3, across + 0.2 * tongue)
    rgb = mix(SOOT * 1.3, colour(0.050, 0.040, 0.032), burnt * smooth(0.2, 1.4, c.fbm(0.2, 0.004, 0.6)) * 0.6)
    return finish(c, rgb, np.clip(film, 0, 1) * 0.84 * c.fade(0.1, 0.1, 0.15), edges="b")


def soot_burst(c):
    """A shell burst against the wall: thrown soot round a scoured centre."""
    r, _ = polar(c)
    reach = c.w / 2
    streak = rays(c, 0, 0, 18, 1.2, 0.8) * 0.8 + rays(c, 0, 0, 60, 0.7) * 0.25
    d = r / reach + 0.045 * c.fbm(0.8, 0.01, 0.7)
    film = np.exp(-((d - 0.20) / 0.17) ** 2) * 0.95 + 0.35 * smooth(0.2, 0.0, d) + smooth(0.90, 0.22, d - 0.10 * streak) * (0.62 + 0.15 * streak) * smooth(0.08, 0.26, d)
    fleck = smooth(1.7, 2.6, c.fbm(0.02, 0.002, 0.2)) * smooth(1.0, 0.4, d)
    alpha = np.clip(film * (0.9 + 0.12 * c.fbm(0.05, 0.002, 0.3)), 0, 1) * 0.80 + 0.5 * fleck * smooth(1, 0.6, r / reach)
    return finish(c, SOOT * 1.2, np.clip(alpha, 0, 0.86) * smooth(1.0, 0.82, r / reach))


def soot_ground_flash(c):
    """A burst on the ground at the wall's foot: a low fan thrown up from the lower edge."""
    x0, y0 = -0.15, c.h / 2 + 0.05
    r, angle = polar(c, x0, y0)
    streak = rays(c, x0, y0, 20, 1.2, 0.8) * 0.8 + rays(c, x0, y0, 60, 0.6) * 0.22
    reach = c.h * (0.90 + 0.06 * np.cos(angle * 2 + 0.6))
    d = r / reach + 0.05 * c.fbm(0.7, 0.01, 0.7)
    film = smooth(0.98, 0.20, d - 0.10 * streak) * np.clip(0.88 + 0.13 * streak * smooth(0.05, 0.5, d), 0, 1)
    return finish(c, SOOT * 1.35, np.clip(film, 0, 1) * 0.80 * c.fade(0.12, 0.12, 0.12), edges="b")


# ---- Broken plaster, cracks and impacts ----------------------------------------------------

BRICK_MEAN = (0.104, 0.058, 0.044)
COAT_MEAN = (0.175, 0.162, 0.136)


def coat(c, mean=COAT_MEAN):
    return grade(c.sample("rough_plasterbrick_05", "diff"), mean, 0.6, 1.3)


def mortar(c, rgb, relief):
    """Balancing red brick to a mean turns its grey joints lilac: give them lime mortar's own colour."""
    light = rgb @ LUMA
    joint = smooth(0.62, 0.42, c.blur(relief, 0.0015)) * smooth(1.9, 1.35, rgb[..., 0] / np.maximum(rgb[..., 2], 1e-4))
    joint = np.maximum(joint, smooth(1.5, 1.15, rgb[..., 0] / np.maximum(rgb[..., 2], 1e-4)))
    return mix(rgb, colour(1.18, 0.98, 0.76) * light[..., None], joint)


def bricks(c):
    """The warehouse's brick, dusty from the plaster that keyed into it: colour and height."""
    # Same offset for colour and relief.
    state = c.rng.bit_generator.state
    rgb = grade(c.sample("red_bricks_04", "diff"), BRICK_MEAN, 0.55, 0.85)
    after = c.rng.bit_generator.state
    c.rng.bit_generator.state = state
    relief = c.sample("red_bricks_04", "disp")
    c.rng.bit_generator.state = after
    rgb = mortar(c, rgb, relief)
    dust = smooth(-0.1, 1.7, c.fbm(0.22, 0.004, 0.6)) * 0.55 + smooth(0.55, 0.2, relief) * 0.25
    return mix(rgb, coat(c, (0.23, 0.205, 0.17)), np.clip(dust, 0, 0.8)), (relief - 1) * 0.009


def fractured(c, field, spacing, warp=0.3) -> np.ndarray:
    """A mask that follows whole fracture cells where `field` (at their centres) is positive."""
    index, points = c.cells(spacing, warp)
    return (c.pick(field, points) > 0)[index]


def plaster_fall(c, field, edges="", flakes=0.03):
    """Render off the wall: a broken outline, a step of base coat, and brick below."""
    field = np.where(c.fade(0.07, 0.07, 0 if "t" in edges else 0.07, 0 if "b" in edges else 0.07) > 0.9, field, -9)
    outer = fractured(c, field, 0.06, 0.16) | fractured(c, field - 0.03, 0.026, 0.16)
    wander = 0.16 + 0.10 * c.fbm(0.35, 0.05, 0.8)
    inner = (fractured(c, field - wander, 0.055, 0.18) | fractured(c, field - wander - 0.05, 0.024, 0.18)) & outer
    # Loose flakes just outside the edge.
    stray = fractured(c, field + 0.16 - 0.30 * (c.fbm(0.05, 0.02, 0.2) < 1.55), flakes, 0.5) & ~outer
    into, deep = c.inside(outer), c.inside(inner)
    thick = 0.007 + 0.002 * c.fbm(0.3, 0.05)
    base = coat(c)
    grit = c.sample("rough_plasterbrick_05", "disp")
    brick_rgb, brick_height = bricks(c)
    height = -thick * smooth(0, 0.007, into + 0.0015 * c.fbm(0.02, 0.002, 0.3))
    height += (grit - 0.5) * 0.004 * smooth(0, 0.01, into)
    step = smooth(0, 0.009, deep + 0.002 * c.fbm(0.02, 0.002, 0.3))
    height = height * (1 - step) + (-0.019 + brick_height) * step
    height = np.where(stray, -0.003 * smooth(0, 0.004, c.inside(stray)), height)
    rgb = mix(base, brick_rgb, step)
    # The broken edges are clean, paler material.
    rgb = mix(rgb, colour(0.36, 0.345, 0.31), 0.55 * smooth(0.007, 0.001, into) * outer)
    rgb = mix(rgb, colour(0.27, 0.25, 0.21), 0.45 * smooth(0.008, 0.001, deep) * inner)
    rgb = np.where(stray[..., None], coat(c, (0.25, 0.235, 0.205)), rgb)
    ao = cavity(c, height, 0.012, 45)
    shade = (0.55 + 0.45 * ao) * (1 - 0.42 * overhang(c, height, 0.022))
    mask = np.maximum(outer, stray).astype(np.float32)
    # Cracks and dust where the surviving coat has lifted.
    lifted = c.blur(outer.astype(np.float32), 0.03) * smooth(0.0, 1.8, c.fbm(0.12, 0.004, 0.5)) * 0.5
    film = np.clip(lifted, 0, 0.35) * (1 - mask) * c.fade(0.04, 0.04, 0.04, 0.04)
    rgb = np.where(mask[..., None] > 0, rgb * shade[..., None], colour(0.13, 0.12, 0.10))
    alpha = np.maximum(mask, film)
    return finish(c, rgb, alpha, height, 0.93, ao=ao, edges=edges)


def blob(c, parts, noise=0.3, longest=0.7):
    """A field, positive inside a union of ellipses (x, y, rx, ry in metres)."""
    out = np.full(c.shape, -9.0, np.float32)
    for x, y, rx, ry in parts:
        out = np.maximum(out, 1 - np.hypot((c.x - x) / rx, (c.y - y) / ry))
    return out + noise * c.fbm(longest, 0.03, 0.9)


def plaster_fall_wide(c):
    return plaster_fall(c, blob(c, [(-0.18, -0.05, 0.40, 0.36), (0.25, 0.08, 0.34, 0.26), (-0.05, 0.25, 0.22, 0.18)], 0.22))


def plaster_fall_tall(c):
    return plaster_fall(c, blob(c, [(0.02, -0.33, 0.26, 0.28), (-0.06, 0.05, 0.22, 0.42), (0.10, 0.36, 0.20, 0.22)], 0.2))


def plaster_fall_foot(c):
    """Render gone from the foot of a wall, where the damp gets it first."""
    up = c.h / 2 - c.y
    line = 0.42 * c.h * (1 - (np.abs(c.x) / (c.w * 0.49)) ** 3) + 0.17 * c.fbm(0.9, 0.03, 0.9, stretch=(1, 1.6))
    return plaster_fall(c, (line - up) / 0.5, edges="b")


def plaster_fall_small(c):
    return plaster_fall(c, blob(c, [(0, 0, 0.21, 0.15), (0.09, -0.07, 0.10, 0.09)], 0.22, 0.3), flakes=0.018)


class Cracks:
    """Cracks that find the weak way between points, as they do in real plaster."""

    def __init__(self, c: Canvas, contrast=1.3, longest=0.35):
        self.c = c
        self.step = 4  # canvas pixels per search cell
        rows, cols = (n // self.step for n in c.shape)
        noise = cv2.resize(c.fbm(longest, 0.012, 0.35), (cols, rows), interpolation=cv2.INTER_AREA)
        self.cost = np.exp(contrast * noise) + 0.05
        # Keep off the picture's edge.
        y, x = np.mgrid[0:rows, 0:cols] + 0.5
        rim = np.minimum(np.minimum(x, cols - x) / cols * c.w, np.minimum(y, rows - y) / rows * c.h)
        self.cost *= 1 + 30 * smooth(0.075, 0.03, rim)
        self.width = np.zeros(c.shape, np.float32)  # half-widths drawn, in metres
        self.mask = np.zeros(c.shape, np.uint8)
        self.paths = []

    def cell(self, x, y):
        c = self.c
        col = int(np.clip((x / c.w + 0.5) * self.cost.shape[1], 0, self.cost.shape[1] - 1))
        row = int(np.clip((y / c.h + 0.5) * self.cost.shape[0], 0, self.cost.shape[0] - 1))
        return row, col

    def run(self, start, end, wide, thin=0.0006, power=0.8):
        """From `start` to `end` (metres), `wide` metres across at its start."""
        path, _ = route_through_array(self.cost, self.cell(*start), self.cell(*end), True, True)
        path = np.array(path, float)
        if len(path) < 6:
            return []
        for axis in (0, 1):
            path[:, axis] = ndimage.gaussian_filter1d(path[:, axis], 0.8, mode="nearest")
        # Later cracks prefer to run into this one instead of beside it.
        self.cost[tuple(np.round(path).astype(int).T)] *= 0.75
        points = (path + 0.5) * self.step
        t = np.linspace(0, 1, len(points))
        swell = 1 + 0.35 * ndimage.gaussian_filter1d(self.c.rng.standard_normal(len(points)), 6) * 4
        across = np.maximum(thin, wide * (1 - t) ** power * np.clip(swell, 0.4, 1.8)) * self.c.ppm
        for a, b, width in zip(points[:-1], points[1:], across):
            p, q = ((round(v[1] * 16), round(v[0] * 16)) for v in (a, b))
            whole = max(1, int(width))
            level = int(255 * min(1.0, width / whole))
            layer_max = level
            cv2.line(self.mask, p, q, layer_max, whole, cv2.LINE_AA, 4)
        metres = np.stack([points[:, 1] / self.c.shape[1] * self.c.w - self.c.w / 2,
                           points[:, 0] / self.c.shape[0] * self.c.h - self.c.h / 2], 1)
        self.paths.append(metres)
        return metres

    def branch(self, path, count, length, wide, turn=1.0):
        rng = self.c.rng
        for _ in range(count):
            if len(path) < 20:
                return
            k = rng.integers(len(path) // 8, len(path) - len(path) // 8)
            ahead = path[min(k + 8, len(path) - 1)] - path[max(k - 8, 0)]
            angle = np.arctan2(ahead[1], ahead[0]) + rng.choice((-1, 1)) * rng.uniform(0.5, 1.2) * turn
            reach = length * rng.uniform(0.4, 1.0)
            end = path[k] + reach * np.array([np.cos(angle), np.sin(angle)])
            limit = np.array([self.c.w, self.c.h]) / 2 - 0.04
            end = np.clip(end, -limit, limit)
            self.run(path[k], end, wide * rng.uniform(0.5, 1.0))

    def draw(self, chips=0.5, fresh=(0.30, 0.285, 0.25), dark=(0.026, 0.023, 0.019), depth=0.006, halo=0.16):
        """Dark open cracks with chipped lips and a little dirt washed out of them."""
        c = self.c
        line = c.warp(self.mask.astype(np.float32) / 255, 0.0008, 0.012, 0.002)
        near = np.clip(c.blur(line, 0.006) * 5, 0, 1)
        chip = fractured(c, np.where((near > 0.25) & (c.fbm(0.07, 0.01, 0.5) > 1.55 - chips), 1.0, -1.0), 0.011, 0.6)
        lift = c.inside(chip)
        height = -depth * np.clip(c.blur(line, 0.0009) * 1.4, 0, 1) - 0.0035 * smooth(0, 0.004, lift)
        rgb = np.broadcast_to(colour(0.05, 0.044, 0.035), (*c.shape, 3)).copy()
        alpha = halo * np.clip(c.blur(line, 0.012) * 6, 0, 1) * smooth(-1.2, 1.0, c.fbm(0.1, 0.004, 0.5))
        rgb, alpha = over(rgb, alpha, coat(c, fresh), chip * 0.85)
        rgb, alpha = over(rgb, alpha, colour(*dark), np.clip(line * 1.15, 0, 1) * 0.94)
        ao = cavity(c, height, 0.004, 90)
        return rgb, alpha * c.fade(0.03, 0.03, 0.03, 0.03, 0.0), height, ao


def crack_diagonal(c):
    k = Cracks(c)
    main = k.run((-0.42, 0.76), (0.40, -0.76), 0.006, power=0.6)
    k.branch(main, 6, 0.45, 0.003)
    rgb, alpha, height, ao = k.draw(0.45)
    return finish(c, rgb, alpha, height, 0.95, ao=ao)


def crack_vertical(c):
    k = Cracks(c, 0.8)
    main = k.run((0.02, -1.14), (-0.04, 1.12), 0.0055, power=0.5)
    k.branch(main, 5, 0.22, 0.0025, 0.7)
    rgb, alpha, height, ao = k.draw(0.25)
    return finish(c, rgb, alpha, height, 0.95, ao=ao)


def crack_branching(c):
    k = Cracks(c, 0.75)
    hub = (0.08, -0.05)
    for angle in (0.35, 1.75, 2.9, 4.1, 5.3):
        end = np.clip((hub[0] + 0.95 * np.cos(angle), hub[1] + 0.95 * np.sin(angle)), -0.69, 0.69)
        path = k.run(hub, end, 0.005 * c.rng.uniform(0.6, 1.2), power=0.7)
        k.branch(path, 3, 0.4, 0.0028)
    rgb, alpha, height, ao = k.draw(0.7)
    return finish(c, rgb, alpha, height, 0.95, ao=ao)


def crack_crazing(c):
    """Fine map cracking in old render, fading out with no outline."""
    index, _ = c.cells(0.10, 0.22)
    edge = np.zeros(c.shape, np.float32)
    edge[:-1] = np.maximum(edge[:-1], index[:-1] != index[1:])
    edge[:, :-1] = np.maximum(edge[:, :-1], index[:, :-1] != index[:, 1:])
    keep = smooth(-0.5, 0.7, c.fbm(0.25, 0.03, 0.7)) * smooth(1.0, 0.35, np.hypot(c.x / (c.w / 2), c.y / (c.h / 2)) + 0.16 * c.fbm(0.5, 0.04))
    line = np.clip(c.blur(edge, 0.0011) * 2.4, 0, 1) * keep
    k = Cracks(c)
    path = k.run((-0.4, -0.3), (0.42, 0.25), 0.0035)
    k.branch(path, 5, 0.3, 0.002)
    k.mask = np.maximum(k.mask, (line * 235).astype(np.uint8))
    rgb, alpha, height, ao = k.draw(-0.2, halo=0.07, depth=0.003)
    return finish(c, rgb, alpha * 0.9, height, 0.95, ao=ao)


class Pits:
    """Spalls: fragments of wall knocked out by bullets and steel."""

    def __init__(self, c: Canvas):
        self.c = c
        self.height = np.zeros(c.shape, np.float32)
        self.mask = np.zeros(c.shape, np.float32)
        self.core = np.zeros(c.shape, np.float32)

    def hit(self, x, y, radius, depth, hole=0.0, stretch=1.0, angle=0.0, facets=8, jag=0.045):
        c, rng = self.c, self.c.rng
        reach = radius * max(1, stretch) * 1.5
        col = slice(*(int(np.clip((v / c.w + 0.5) * c.shape[1], 0, c.shape[1])) for v in (x - reach, x + reach)))
        row = slice(*(int(np.clip((v / c.h + 0.5) * c.shape[0], 0, c.shape[0])) for v in (y - reach, y + reach)))
        if col.stop - col.start < 3 or row.stop - row.start < 3:
            return
        dx, dy = c.x[row, col] - x, c.y[row, col] - y
        u = (dx * np.cos(angle) + dy * np.sin(angle)) / (radius * stretch)
        v = (-dx * np.sin(angle) + dy * np.cos(angle)) / radius
        # A polygon of fracture planes, roughened, not a circle.
        turns = np.sort(rng.uniform(0, 2 * np.pi, facets))
        d = np.zeros_like(u)
        for turn in turns:
            d = np.maximum(d, (u * np.cos(turn) + v * np.sin(turn)) / rng.uniform(0.55, 1.05))
        d = 0.65 * d + 0.35 * np.hypot(u, v) + jag * self.rough[row, col]
        dish = np.clip(1 - d, 0, 1)
        shape = -depth * (0.55 * smooth(0, 0.18, dish) + 0.45 * dish)
        if hole:
            shape -= depth * 1.6 * smooth(1.25, 0.6, np.hypot(dx, dy) / hole + 0.12 * self.rough[row, col])
            self.core[row, col] = np.maximum(self.core[row, col], smooth(1.35, 0.7, np.hypot(dx, dy) / hole))
        self.height[row, col] = np.minimum(self.height[row, col], shape)
        self.mask[row, col] = np.maximum(self.mask[row, col], smooth(0, 0.05, dish))

    def begin(self, longest=0.05):
        self.rough = self.c.fbm(longest, 0.003, 0.9)
        return self

    def draw(self, fresh, dust, dust_strength=0.30, texture="rough_plasterbrick_05", grit=0.004, under=None):
        c = self.c
        body = grade(c.sample(texture, "diff"), fresh, 0.5, 0.8)
        if under is not None:
            body = mix(body, under[0], smooth(0.010, 0.015, -self.height))
        height = self.height + (c.fbm(0.02, 0.002, 0.7) * grit * 0.16) * self.mask
        ao = cavity(c, height, 0.008, 60)
        rgb = body * (0.42 + 0.58 * ao)[..., None] * (1 - 0.35 * overhang(c, height, 0.014))[..., None]
        rgb = mix(rgb, colour(0.022, 0.020, 0.018), self.core * 0.9)
        rim = smooth(0.0, 0.5, self.mask) * smooth(1.0, 0.5, self.mask)
        rgb = mix(rgb, np.minimum(colour(*fresh) * 1.5, 0.6), rim * 0.5)
        spread = np.clip(c.blur(self.mask, 0.018) * 1.5, 0, 1) * smooth(-0.8, 1.4, c.fbm(0.08, 0.003, 0.5))
        out, alpha = over(np.broadcast_to(colour(*dust), (*c.shape, 3)), spread * dust_strength, rgb, np.clip(self.mask, 0, 1))
        return out, alpha * c.fade(0.02, 0.02, 0.02, 0.02, 0.0), height, ao


def burst(rng, count, sx, sy, slant=0.0, apart=0.05):
    """Hits of a burst: scattered, none on top of another."""
    points = []
    while len(points) < count:
        p = rng.normal(0, 1, 2) * (sx, sy)
        p[1] += p[0] * slant
        if abs(p[0]) < sx * 2.1 and abs(p[1]) < sy * 2.1 + abs(slant) * sx * 2 and all(np.hypot(*(p - q)) > apart for q in points):
            points.append(p)
    return points


def spall_render(c):
    pits = Pits(c).begin()
    for x, y in burst(c.rng, 13, 0.24, 0.18, apart=0.07):
        pits.hit(x, y, c.rng.uniform(0.022, 0.062), c.rng.uniform(0.008, 0.017), 0.006, c.rng.uniform(1, 1.3), c.rng.uniform(0, 3))
    under = bricks(c)
    rgb, alpha, height, ao = pits.draw((0.27, 0.255, 0.225), (0.40, 0.385, 0.35), under=under)
    return finish(c, rgb, alpha, height, 0.95, ao=ao)


def spall_brick(c):
    pits = Pits(c).begin()
    for x, y in burst(c.rng, 10, 0.17, 0.16, apart=0.065):
        pits.hit(x, y, c.rng.uniform(0.020, 0.052), c.rng.uniform(0.008, 0.016), 0.006, c.rng.uniform(1, 1.5), c.rng.choice((0, 0.1, 1.5)))
    rgb, alpha, height, ao = pits.draw((0.128, 0.062, 0.042), (0.15, 0.095, 0.07), 0.30, "rust_coarse_01")
    return finish(c, rgb, alpha, height, 0.95, ao=ao)


def spall_concrete(c):
    """A long burst walked along a wall."""
    pits = Pits(c).begin()
    x = -0.76
    while x < 0.78:
        y = 0.11 * np.sin(x * 2.2 + 0.6) - 0.05 * x + c.rng.normal(0, 0.035)
        pits.hit(x, y, c.rng.uniform(0.024, 0.068), c.rng.uniform(0.007, 0.015), 0.0055, c.rng.uniform(1, 1.35), c.rng.uniform(0, 3))
        x += c.rng.uniform(0.075, 0.19)
    rgb, alpha, height, ao = pits.draw((0.175, 0.170, 0.158), (0.21, 0.205, 0.19), texture="concrete_debris")
    return finish(c, rgb, alpha, height, 0.94, ao=ao)


def shrapnel(c, x0, y0, count, lean):
    """Steel from a burst at (x0, y0): many nicks, few gouges, stretched away from it."""
    pits = Pits(c).begin(0.02)
    placed = 0
    while placed < count:
        x, y = c.rng.uniform(-c.w / 2 + 0.06, c.w / 2 - 0.06), c.rng.uniform(-c.h / 2 + 0.06, c.h / 2 - 0.06)
        away = np.hypot(x - x0, y - y0)
        if c.rng.random() > np.exp(-(away / (c.w * 0.42)) ** 2) or np.hypot(x / c.w, y / c.h) > 0.47:
            continue
        radius = min(0.055, 0.0045 * c.rng.pareto(1.35) + 0.004)
        pits.hit(x, y, radius, 0.10 * radius + 0.0025 + 0.10 * radius * c.rng.random(), 0,
                 1 + lean * c.rng.uniform(0.3, 1.6) * min(1, away), np.arctan2(y - y0, x - x0), 7, 0.06)
        placed += 1
    rgb, alpha, height, ao = pits.draw((0.185, 0.172, 0.150), (0.09, 0.085, 0.075), 0.30)
    r, _ = polar(c, x0, y0)
    film = 0.20 * smooth(1.0, 0.15, r / (c.w * 0.5) - 0.10 * rays(c, x0, y0, 50, 1.2)) * c.fade(0.15, 0.15, 0.15, 0.15)
    pitted = np.clip(alpha * 1.0, 0, 1)
    rgb2, alpha2 = over(np.broadcast_to(SOOT * 1.5, rgb.shape), film, rgb, pitted)
    return finish(c, rgb2, alpha2, height, 0.94, ao=ao)


def shrapnel_burst(c):
    return shrapnel(c, 0.05, 0.0, 190, 0.7)


def shrapnel_sweep(c):
    return shrapnel(c, -1.05, 0.55, 150, 1.6)


def blast_hole(c):
    """The mouth of a shell hole in a brick wall: bricks knocked out round a dark
    core, plaster and faces stripped outside it, cracks and soot running away.
    It sits round a modelled hole, or alone on a wall that held."""
    state = c.rng.bit_generator.state
    rgb = grade(c.sample("red_bricks_04", "diff"), BRICK_MEAN, 0.6, 0.9)
    c.rng.bit_generator.state = state
    relief = c.sample("red_bricks_04", "disp")
    # Tell the bricks apart by the scan's own joints.
    rgb = mortar(c, rgb, relief)
    solid = c.blur(relief, 0.004) > c.blur(relief, 0.05) - 0.02
    middle = c.blur(ndimage.distance_transform_edt(solid), 0.007)
    peaks = (middle == ndimage.maximum_filter(middle, (round(0.05 * c.ppm), round(0.13 * c.ppm)))) & (middle > 0.008 * c.ppm)
    seeds, count = ndimage.label(peaks)
    brick = watershed(-c.blur(middle, 0.010), seeds)
    brick = cv2.medianBlur(brick.astype(np.uint16), 5).astype(int)
    brick = cv2.resize(cv2.medianBlur(cv2.resize(brick.astype(np.uint16), None, fx=0.25, fy=0.25, interpolation=cv2.INTER_NEAREST), 5), c.shape[::-1], interpolation=cv2.INTER_NEAREST).astype(int)
    centre = np.array(ndimage.center_of_mass(np.ones(c.shape), brick, np.arange(1, count + 1)))
    centre = np.concatenate([[[0, 0]], centre])
    cx, cy = centre[:, 1] / c.ppm - c.w / 2, centre[:, 0] / c.ppm - c.h / 2
    lump = 1 + 0.16 * np.sin(np.arctan2(cy, cx) * 3 + 1.0) + 0.12 * np.sin(np.arctan2(cy, cx) * 5 + 2.2)
    away = np.hypot(cx * 0.95, cy * 1.05) / lump
    dice = c.rng.uniform(-1, 1, count + 1)
    out1 = away + 0.13 * dice < 0.62  # one brick deep
    out2 = away + 0.10 * c.rng.uniform(-1, 1, count + 1) < 0.40  # through to the core
    broken = (away + 0.16 * c.rng.uniform(-1, 1, count + 1) < 0.86) & ~out1
    tilt = c.rng.uniform(-1, 1, (count + 1, 2)) * 0.05
    local_x = c.x - cx[brick]
    local_y = c.y - cy[brick]
    height = (relief - 1) * 0.009
    snapped = fractured(c, np.where(broken[brick], c.fbm(0.09, 0.01, 0.6) + 0.35, -1), 0.045, 0.2)
    height = height - 0.022 * snapped * smooth(0, 0.008, c.inside(snapped))
    lump_noise = c.fbm(0.12, 0.010, 1.1)
    chunk, spots = c.cells(0.055, 0.2)
    chunks = c.blur(c.rng.uniform(-1, 1, len(spots))[chunk], 0.003)
    second = -0.085 + (np.roll(relief, (int(0.037 * c.ppm), int(0.09 * c.ppm)), (0, 1)) - 1) * 0.012 + 0.006 * lump_noise
    core = -0.17 + 0.016 * lump_noise + 0.022 * chunks
    first_gone, second_gone = out1[brick], out2[brick]
    height = np.where(first_gone, second + tilt[brick, 0] * local_x + tilt[brick, 1] * local_y, height)
    height = np.where(second_gone, core, height)
    height = c.blur(height, 0.0022)
    raw = grade(c.sample("concrete_debris", "diff"), (0.16, 0.125, 0.095), 1.0, 1.2)
    fresh = grade(c.sample("rust_coarse_01", "diff"), (0.088, 0.048, 0.036), 0.5, 1.4)
    fresh = fresh * (1 + 0.45 * chunks)[..., None]
    rgb = np.where(snapped[..., None], fresh, rgb)
    behind = mix(np.roll(rgb, (int(0.037 * c.ppm), int(0.09 * c.ppm)), (0, 1)) * 0.62, raw * 0.7, 0.35 + 0.35 * smooth(-0.5, 1.2, lump_noise))
    rgb = np.where(first_gone[..., None], behind, rgb)
    rgb = np.where(second_gone[..., None], raw * 0.20 * (1 + 0.35 * chunks)[..., None], rgb)
    ao = cavity(c, height, 0.022, 16)
    shade = (0.35 + 0.65 * ao) * (1 - 0.6 * c.blur(overhang(c, height * 0.35, 0.07), 0.004))
    rgb = rgb * shade[..., None]
    mask = (snapped | first_gone).astype(np.float32)
    mask = c.warp(mask, 0.0012, 0.02)
    streak = rays(c, 0, 0, 34, 1.6) * 0.7 + rays(c, 0, 0, 110, 0.7) * 0.4
    r, _ = polar(c)
    film = smooth(1.42, 0.55, r - 0.13 * streak + 0.08 * c.fbm(0.7, 0.02)) * (0.62 + 0.18 * streak)
    k = Cracks(c, 1.2)
    for angle in np.arange(9) / 9 * 2 * np.pi + c.rng.uniform(-0.2, 0.2, 9):
        a, b = 0.62, c.rng.uniform(1.0, 1.38)
        path = k.run((a * np.cos(angle), a * np.sin(angle)), (b * np.cos(angle + 0.15), b * np.sin(angle + 0.15)), 0.009)
        k.branch(path, 1, 0.4, 0.004)
    lines = c.warp(k.mask.astype(np.float32) / 255, 0.0012, 0.02)
    out, alpha = over(np.broadcast_to(SOOT * 1.4, rgb.shape), np.clip(film, 0, 0.8), colour(0.02, 0.018, 0.016), lines * 0.93)
    out, alpha = over(out, alpha, mix(rgb, SOOT * 1.4, np.clip(film, 0, 1) * 0.42), np.clip(mask, 0, 1))
    height = np.where(mask > 0.02, height, -0.008 * c.blur(lines, 0.001))
    return finish(c, out, alpha * smooth(1.49, 1.38, r), height, 0.95, ao=ao, slope=2.0)


# ---- Ground ------------------------------------------------------------------------------------

def speckle(c, density, small, large, power=2.2):
    """Loose grit: hard-edged specks, sizes in metres. Returns (mask, shade per speck)."""
    rows, cols = c.shape
    mask, tone = np.zeros(c.shape, np.uint8), np.zeros(c.shape, np.uint8)
    total = int(c.w * c.h * density)
    size = np.minimum(large, small * (1 - c.rng.random(total)) ** (-1 / power))
    for s in size:
        x, y = c.rng.uniform(0, cols), c.rng.uniform(0, rows)
        turns = np.sort(c.rng.uniform(0, 2 * np.pi, c.rng.integers(4, 7)))
        reach = s * c.ppm / 2 * c.rng.uniform(0.6, 1.1, len(turns))
        points = np.stack([x + np.cos(turns) * reach, y + np.sin(turns) * reach], 1)
        box = np.round(points * 16).astype(np.int32)
        cv2.fillPoly(mask, [box], 255, cv2.LINE_AA, 4)
        cv2.fillPoly(tone, [box], int(c.rng.integers(60, 255)), cv2.LINE_8, 4)
    return mask.astype(np.float32) / 255, tone.astype(np.float32) / 255


def scorch(c, ring, reach, ash, around=30, lean=0.0):
    """The burn round a crater: pale pulverised centre, a black ring, thrown rays, grit."""
    r, angle = polar(c)
    scale = min(c.w, c.h) / 2
    r = r / scale * (1 + 0.12 * np.sin(angle * 2 + lean) + 0.08 * np.sin(angle * 3 + 1.7 + lean))
    if c.w != c.h:
        r = np.hypot(c.x / (c.w / 2), c.y / (c.h / 2)) * (1 + 0.08 * np.sin(angle * 3 + lean))
    streak = rays(c, 0, 0, around * 0.6, 1.6, 0.8) * 0.8 + rays(c, 0, 0, around * 2, 0.9) * 0.25
    blotch = c.fbm(1.0, 0.03, 0.9)
    d = r + 0.05 * blotch
    black = np.exp(-(np.clip(ring - d, 0, None) / (ring * 0.42)) ** 2) * smooth(reach * 0.95, ring * 0.95, d - 0.11 * streak)
    black *= 0.86 + 0.10 * streak + 0.05 * c.fbm(0.10, 0.005, 0.4) + 0.06 * blotch
    pale = smooth(ring * 1.05, ring * 0.35, d + 0.06 * streak)
    soil = grade(c.sample("concrete_debris", "diff"), ash, 0.7, 1.1)
    rgb = np.broadcast_to(SOOT * 1.35, (*c.shape, 3))
    alpha = np.clip(black, 0, 1) * 0.84
    rgb, alpha = over(rgb, alpha, soil, pale * 0.50 * smooth(-1.4, 0.8, c.fbm(0.3, 0.004, 0.6)))
    grit, tone = speckle(c, 420, 0.006, 0.035)
    near = smooth(reach * 1.02, ring * 0.7, d - 0.18 * streak)
    rgb, alpha = over(rgb, alpha, (colour(0.045, 0.042, 0.038) + colour(0.20, 0.18, 0.15) * (tone ** 2)[..., None]), grit * 0.85 * near)
    return finish(c, rgb, alpha * smooth(1.0, 0.9, np.maximum(np.abs(c.x) / (c.w / 2), np.abs(c.y) / (c.h / 2)) + 0.03 * np.abs(blotch)))


def scorch_ring_large(c):
    return scorch(c, 0.40, 0.98, (0.135, 0.125, 0.105))


def scorch_ring_small(c):
    return scorch(c, 0.34, 1.0, (0.115, 0.108, 0.095), 22, 2.0)


def scorch_ring_oval(c):
    return scorch(c, 0.42, 0.98, (0.125, 0.112, 0.092), 38, 4.1)


def ground_crack(c, spokes, rings, wide, reach):
    k = Cracks(c, 0.7, 0.45)
    r0, turn = c.rng.uniform(0, 1), 2 * np.pi / spokes
    ends = []
    for i in range(spokes):
        angle = (i + r0 + c.rng.uniform(-0.28, 0.28)) * turn
        far = reach * c.rng.uniform(0.62, 1.0)
        start = 0.16 * reach * np.array([np.cos(angle), np.sin(angle)])
        path = k.run(start, far * np.array([np.cos(angle), np.sin(angle)]), wide * c.rng.uniform(0.6, 1.2), power=0.75)
        ends.append((angle, path))
        k.branch(path, 2, 0.4 * reach, wide * 0.45)
    # Slabs break off along rings between the spokes.
    for level in rings:
        for (a, p), (b, q) in zip(ends, ends[1:] + ends[:1]):
            if c.rng.random() < 0.72 and len(p) and len(q):
                i, j = (min(len(s) - 1, int(len(s) * level * c.rng.uniform(0.8, 1.2))) for s in (p, q))
                k.run(p[i], q[j], wide * 0.55)
    rgb, alpha, height, ao = k.draw(0.55, (0.185, 0.18, 0.165), (0.022, 0.020, 0.018), 0.012, 0.22)
    dust = c.sample("concrete_debris", "diff")
    r, _ = polar(c)
    middle = smooth(0.34, 0.05, r / reach + 0.05 * c.fbm(0.3, 0.01)) * 0.75
    rgb, alpha = over(rgb, alpha, grade(dust, (0.15, 0.143, 0.128), 0.6, 1.1) * (0.6 + 0.4 * ao)[..., None], middle * (1 - np.clip(alpha, 0, 1) * 0.9))
    height = height + (c.fbm(0.03, 0.003, 0.4) * 0.0015) * middle
    return finish(c, rgb, alpha, height, 0.95, ao=ao)


def ground_crack_star(c):
    return ground_crack(c, 9, (0.35, 0.65), 0.012, 1.18)


def ground_crack_wide(c):
    return ground_crack(c, 12, (0.28, 0.5, 0.78), 0.014, 1.68)


def ground_crack_corner(c):
    return ground_crack(c, 6, (0.5,), 0.010, 0.88)


def rubble(c, name):
    """Brick and concrete modelled and seen from above (tools/render_decal_rubble.py)."""
    folder = CACHE / "rubble_renders"
    size = (c.shape[1], c.shape[0])
    def read(channel):
        path = folder / f"{name}_{channel}.png"
        if not path.exists():
            raise FileNotFoundError(f"{path}: run blender -b --python tools/render_decal_rubble.py first")
        image = cv2.imread(str(path), cv2.IMREAD_UNCHANGED).astype(np.float32) / 65535
        return cv2.resize(image, size, interpolation=cv2.INTER_AREA)
    picture = read("colour")
    solid = picture[..., 3]
    rgb = picture[..., 2::-1]
    height = read("height")
    height = (height[..., 0] if height.ndim == 3 else height) * 0.1
    ao = np.clip(cavity(c, height, 0.010, 40), 0, 1)
    rgb = rgb * (0.45 + 0.55 * ao)[..., None]
    fine, tone = speckle(c, 900, 0.004, 0.016)
    thick = np.clip(c.blur(solid, 0.10) * 1.7, 0, 1) * (0.75 + 0.22 * c.fbm(0.35, 0.01, 0.7))
    dust = grade(c.sample("concrete_debris", "diff"), (0.115, 0.100, 0.080), 0.8, 1.1)
    out = dust
    alpha = np.clip(thick, 0, 1) * 0.55 * smooth(-1.5, 0.6, c.fbm(0.2, 0.004, 0.5))
    grit = fine * np.clip(thick * 1.6, 0, 1)
    out, alpha = over(out, alpha, (rgb * 0 + colour(0.05, 0.042, 0.035) + colour(0.11, 0.088, 0.070) * tone[..., None]), grit * 0.9)
    contact = np.clip(c.blur(solid, 0.007) * 1.5, 0, 1) * (1 - solid)
    out, alpha = over(out, alpha, colour(0.022, 0.020, 0.018), contact * 0.62)
    out, alpha = over(out, alpha, rgb, solid)
    height = height + grit * 0.004 * (1 - solid)
    edges = "t" if name == "wall_foot" else ""
    fade = c.fade(0.06, 0.06, 0 if edges else 0.06, 0.06, 0.0)
    return finish(c, out, alpha * fade, height, 0.95, ao=0.3 + 0.7 * ao, edges=edges, slope=1.2)


def tyre_skid(c):
    """A pair of wheels locked, sliding a little sideways."""
    t = c.y / c.h + 0.5
    bend = 0.24 * (t - 0.5) ** 2 * 2 - 0.03
    alpha = np.zeros(c.shape, np.float32)
    for side, start, stop, weight in ((-0.74, 0.03, 0.90, 1.0), (0.74, 0.10, 0.97, 0.8)):
        u = (c.x - bend - side) / 0.10  # across the tread, -1 to 1
        ribs = 0.50 + 0.50 * smooth(-0.2, 0.7, np.cos(u * np.pi * 4.5))
        along = c.fbm(0.8, 0.004, 0.5, stretch=(0.10, 5))
        press = smooth(1.05, 0.88, np.abs(u) + 0.04 * c.fbm(0.05, 0.003)) * (0.75 + 0.35 * np.abs(np.clip(u, -1, 1)) ** 2)
        slide = smooth(start, start + 0.16, t) * smooth(stop, stop - 0.05, t)
        stone = smooth(-1.1, 0.7, c.fbm(0.014, 0.003, 0.1))
        alpha = np.maximum(alpha, weight * press * slide * ribs * np.clip(0.74 + 0.20 * along, 0, 1) * (0.45 + 0.55 * stone))
    return finish(c, colour(0.018, 0.018, 0.019), np.clip(alpha * 1.05, 0, 0.88))


def tyre_mud(c):
    """Mud off a lorry's drive wheel, dropped in the shape of its lugs."""
    t = c.y / c.h + 0.5
    u = (c.x - 0.035 * np.sin(t * 3 + 0.5)) / 0.145
    pitch = 0.072
    lug = np.zeros(c.shape, np.float32)
    for side in (-1, 1):
        phase = ((c.y + side * u * 0.030 + (0 if side < 0 else pitch / 2)) / pitch) % 1
        lug = np.maximum(lug, smooth(0.08, 0.2, phase) * smooth(0.72, 0.6, phase) * smooth(0.05, 0.13, side * u) * smooth(1.0, 0.92, side * u))
    keep = smooth(-0.9, 0.55, c.fbm(0.45, 0.004, 0.7, stretch=(1, 1.8)) + 1.25 - 1.9 * np.abs(t - 0.42))
    crumbs, _ = speckle(c, 700, 0.004, 0.02)
    crumbs = crumbs * smooth(1.45, 0.8, np.abs(u)) * keep
    solid = np.clip(c.warp(lug, 0.0018, 0.03) * keep * smooth(-1.6, 0.2, c.fbm(0.03, 0.003, 0.4)), 0, 1)
    film = smooth(1.25, 0.75, np.abs(u) + 0.07 * c.fbm(0.1, 0.004)) * keep * 0.34
    state = c.rng.bit_generator.state
    mud = grade(c.sample("brown_mud", "diff"), (0.080, 0.066, 0.049), 0.35, 0.8)
    c.rng.bit_generator.state = state
    relief = c.sample("brown_mud", "disp")
    height = (0.006 * solid + 0.004 * crumbs) * (0.7 + 0.5 * relief)
    ao = cavity(c, height, 0.006, 70)
    alpha = 1 - (1 - film) * (1 - solid * 0.92) * (1 - crumbs * 0.9)
    return finish(c, mud * (0.55 + 0.45 * ao)[..., None], alpha * smooth(0, 0.12, t) * smooth(1, 0.88, t), height, 0.95, ao=ao)


OIL = colour(0.016, 0.0145, 0.013)


def oil_drips(c):
    """Years of drips under a parked engine: spots over a soaked middle."""
    depth = np.zeros(c.shape, np.float32)
    for _ in range(95):
        x, y = c.rng.normal(0, 0.17, 2)
        s = min(0.075, 0.007 * (1 - c.rng.random()) ** -0.8)
        d = np.hypot(c.x - x, (c.y - y) * c.rng.uniform(0.85, 1.15)) / s
        depth += (smooth(1.08, 0.86, d) * 0.55 + 0.25 * np.exp(-(d / 1.7) ** 2)) * c.rng.uniform(0.45, 1)
    soak = np.exp(-((c.x / 0.30) ** 2 + (c.y / 0.24) ** 2)) * (0.34 + 0.14 * c.fbm(0.2, 0.004, 0.6))
    wet = np.clip(1 - np.exp(-(depth * 0.95 + soak)), 0, 1)
    alpha = wet * (0.88 + 0.10 * c.fbm(0.015, 0.003, 0.2)) * smooth(1.0, 0.75, np.hypot(c.x, c.y) / (c.w / 2))
    return finish(c, OIL, np.clip(alpha, 0, 0.88), rough=0.72 - 0.42 * smooth(0.45, 0.95, wet))


def oil_spill(c):
    """An old spill that ran with the fall of the ground, dried at its edges."""
    field = blob(c, [(-0.30, -0.10, 0.42, 0.33), (0.05, 0.05, 0.40, 0.22), (0.42, 0.16, 0.30, 0.11), (0.66, 0.20, 0.13, 0.055)], 0.20, 0.5)
    body = smooth(-0.05, 0.22, field + 0.03 * c.fbm(0.05, 0.003, 0.4))
    rim = np.exp(-((field - 0.05) / 0.05) ** 2)
    pool = smooth(0.18, 0.62, field + 0.06 * c.fbm(0.2, 0.004, 0.6))
    grain = c.fbm(0.012, 0.003, 0.2)
    alpha = body * (0.44 + 0.05 * grain) + 0.12 * rim * body + 0.42 * pool
    alpha *= smooth(-2.6, -0.4, c.fbm(0.25, 0.006, 0.6) + 1.4 * pool)
    return finish(c, OIL * 1.6 + 0.006 * (1 - pool)[..., None], np.clip(alpha, 0, 0.88) * c.fade(0.06, 0.06, 0.06, 0.06),
                  rough=0.74 - 0.50 * pool)


def puddle_margin(c):
    """A shrinking puddle: still water, dark wet ground round it, and rings of silt."""
    field = blob(c, [(-0.35, 0.02, 0.72, 0.50), (0.42, -0.08, 0.62, 0.42), (0.1, 0.25, 0.5, 0.30)], 0.17, 0.9)
    water = smooth(0.30, 0.335, field)
    damp = smooth(-0.02, 0.14, field)
    silt = sum(np.exp(-((field - level) / width) ** 2) * amount for level, width, amount in ((0.27, 0.018, 0.55), (0.17, 0.014, 0.35), (0.06, 0.012, 0.25)))
    silt = silt * smooth(-1.0, 1.0, c.fbm(0.12, 0.004, 0.5))
    rgb = np.broadcast_to(colour(0.028, 0.026, 0.022), (*c.shape, 3))
    alpha = damp * (0.50 + 0.04 * c.fbm(0.05, 0.003, 0.3))
    rgb, alpha = over(rgb, alpha, colour(0.150, 0.132, 0.102), silt * 0.55)
    rgb, alpha = over(rgb, alpha, colour(0.036, 0.034, 0.027), water * 0.66)
    rough = 0.62 - 0.56 * water
    ripple = c.fbm(0.35, 0.05, 1.0) * 0.00025
    # The normal blends in with opacity, so the damp ring keeps half the ground's own relief.
    return finish(c, rgb, alpha * c.fade(0.06, 0.06, 0.06, 0.06), ripple, rough)


def fish_wash(c):
    """Hose water and melt off the market floor: wet, streaky, scales left behind."""
    flow = c.fbm(0.5, 0.006, 0.7, stretch=(4.0, 0.7))
    field = blob(c, [(-0.75, 0, 0.75, 0.52), (0.1, 0.06, 0.95, 0.42), (0.85, 0.1, 0.60, 0.22)], 0.20, 0.8) + 0.10 * flow
    damp = smooth(0.0, 0.20, field)
    wet = smooth(0.34, 0.42, field + 0.12 * flow)
    edge = np.exp(-((field - 0.06) / 0.035) ** 2) * smooth(-0.8, 1.0, c.fbm(0.1, 0.004, 0.5))
    rgb = np.broadcast_to(colour(0.040, 0.030, 0.025), (*c.shape, 3)) * (1 + 0.12 * flow)[..., None]
    alpha = damp * (0.44 + 0.07 * flow)
    rgb, alpha = over(rgb, alpha, colour(0.085, 0.045, 0.036), smooth(0.6, 1.8, flow) * wet * 0.30)
    rgb, alpha = over(rgb, alpha, colour(0.21, 0.195, 0.16), edge * 0.32)
    flakes, tone = speckle(c, 330, 0.004, 0.010)
    rgb, alpha = over(rgb, alpha, colour(0.42, 0.42, 0.40), flakes * damp * smooth(-0.2, 1.0, c.fbm(0.4, 0.05)) * 0.75 * (tone > 0.4))
    return finish(c, rgb, np.clip(alpha, 0, 0.85) * c.fade(0.08, 0.08, 0.08, 0.08), rough=0.66 - 0.50 * wet)


def fish_box_marks(c):
    """Where dripping fish boxes stood: overlapping wet outlines and a trickle."""
    alpha = np.zeros(c.shape, np.float32)
    for x, y, turn, weight in ((-0.33, -0.16, 0.06, 1.0), (0.30, -0.20, -0.10, 0.75), (-0.05, 0.28, 0.35, 0.6)):
        u = (c.x - x) * np.cos(turn) + (c.y - y) * np.sin(turn)
        v = -(c.x - x) * np.sin(turn) + (c.y - y) * np.cos(turn)
        d = np.maximum(np.abs(u) - 0.36, np.abs(v) - 0.21) + 0.008 * c.fbm(0.12, 0.004, 0.6)
        line = np.exp(-(np.clip(d, 0, None) / 0.035) ** 2) * np.exp(-(np.clip(-d, 0, None) / 0.022) ** 2)
        fill = smooth(0.0, -0.03, d) * 0.28
        part = smooth(-1.1, 0.5, c.fbm(0.3, 0.01, 0.8))
        alpha = 1 - (1 - alpha) * (1 - weight * np.clip(line * (0.25 + 0.75 * part) + fill, 0, 1) * 0.62)
    trickle = np.exp(-((c.x - 0.10 - 0.06 * c.fbm(0.5, 0.05, stretch=(20, 1))) / 0.035) ** 2) * smooth(-0.1, 0.15, c.y) * smooth(0.62, 0.45, c.y)
    alpha = 1 - (1 - alpha) * (1 - trickle * 0.45)
    flakes, _ = speckle(c, 260, 0.004, 0.009)
    rgb, out = over(np.broadcast_to(colour(0.038, 0.031, 0.026), (*c.shape, 3)), alpha * (0.95 + 0.08 * c.fbm(0.03, 0.003, 0.3)),
                    colour(0.40, 0.40, 0.38), flakes * np.clip(alpha * 1.5, 0, 1) * 0.7)
    return finish(c, rgb, out * c.fade(0.05, 0.05, 0.05, 0.05), rough=0.62 - 0.35 * smooth(0.3, 0.6, alpha))


def asphalt_patch(c, corners):
    """A trench or pothole made good with newer asphalt, its edge sealed with bitumen."""
    outline = np.array([((x / c.w + 0.5) * c.shape[1], (y / c.h + 0.5) * c.shape[0]) for x, y in corners])
    area = np.zeros(c.shape, np.uint8)
    cv2.fillPoly(area, [np.round(outline).astype(np.int32)], 1)
    d = c.inside(area == 0) - c.inside(area == 1)
    d = d + 0.007 * c.fbm(0.4, 0.004, 0.8)
    inside = smooth(0.003, -0.003, d)
    state = c.rng.bit_generator.state
    top = grade(c.sample("asphalt_04", "diff", 0.8), (0.030, 0.030, 0.031), 0.4, 1.1)
    c.rng.bit_generator.state = state
    relief = c.sample("asphalt_04", "disp", 0.8)
    top = top * (1 + 0.10 * c.fbm(0.5, 0.01, 0.8))[..., None]
    run = 0.024 + 0.008 * c.fbm(0.25, 0.01, 0.8)
    seal = smooth(run, run * 0.6, np.abs(d - 0.004)) * smooth(-2.0, -0.9, c.fbm(0.3, 0.01, 0.6))
    height = 0.0025 * smooth(0.012, -0.012, d) + (relief - 0.5) * 0.005 * inside * (1 - seal) + 0.003 * seal
    worn = smooth(1.0, 2.2, c.fbm(0.14, 0.004, 0.5)) * smooth(-0.13, 0.0, d) * inside * (1 - seal)
    rgb, alpha = over(top, inside * (1 - 0.8 * worn) * 0.95, colour(0.0165, 0.016, 0.016), seal * 0.93)
    dirt = np.exp(-(np.clip(d - run, 0, None) / 0.03) ** 2) * (d > 0) * 0.30 * smooth(-1, 1, c.fbm(0.1, 0.004))
    rgb, alpha = over(colour(0.04, 0.036, 0.03), dirt, rgb, alpha)
    alpha = alpha * c.fade(0.03, 0.03, 0.03, 0.03, 0.0)
    return finish(c, rgb, alpha, height, 0.92 - 0.42 * seal)


def asphalt_patch_square(c):
    return asphalt_patch(c, [(-0.66, -0.43), (0.62, -0.46), (0.68, 0.40), (0.10, 0.44), (0.08, 0.47), (-0.69, 0.45)])


def asphalt_patch_trench(c):
    return asphalt_patch(c, [(-1.42, -0.23), (0.30, -0.27), (0.33, -0.22), (1.43, -0.25), (1.40, 0.24), (-0.40, 0.26), (-0.44, 0.22), (-1.40, 0.25)])


def tar_seal(c):
    """Cracks poured with bitumen: glossy ribbons that wander and cross."""
    k = Cracks(c, 0.8, 0.6)
    main = k.run((-1.05, 0.12), (1.05, -0.16), 0.004)
    k.run((-0.35, 0.05), (0.15, 0.50), 0.004)
    k.run((0.42, -0.10), (0.78, -0.50), 0.004)
    k.branch(main, 1, 0.5, 0.004)
    path = (k.mask > 60).astype(np.uint8)
    away = ndimage.distance_transform_edt(path == 0).astype(np.float32) / c.ppm
    width = 0.026 + 0.007 * c.fbm(0.3, 0.02, 0.8)
    ribbon = smooth(width, width - 0.005, away + 0.0015 * c.fbm(0.02, 0.003, 0.3))
    scuff = smooth(1.0, 2.4, c.fbm(0.2, 0.004, 0.4, stretch=(1, 2)))
    height = 0.004 * np.sqrt(np.clip(1 - (away / np.maximum(width, 1e-3)) ** 2, 0, 1)) + 0.0004 * c.fbm(0.05, 0.005, 0.6)
    return finish(c, colour(0.0165, 0.016, 0.0165), ribbon * (0.95 - 0.45 * scuff) * c.fade(0.05, 0.05, 0.05, 0.05, 0.0), height, 0.50 + 0.2 * scuff)


def moss_colours(c):
    rgb = c.sample("mossy_brick", "diff")
    green = smooth(0.02, 0.35, (rgb[..., 1] - 0.5 * (rgb[..., 0] + rgb[..., 2])) / np.maximum(rgb @ LUMA, 1e-3))
    tone = c.blur(rgb @ LUMA, 0.001)
    tone = np.clip(tone / np.maximum(c.blur(tone, 0.02), 1e-3), 0.6, 1.5) * (0.8 + 0.2 * green)
    mix_ = smooth(-1, 1.5, c.fbm(0.10, 0.004, 0.5))
    return mix(colour(0.034, 0.038, 0.014), colour(0.076, 0.080, 0.028), mix_) * tone[..., None]


def moss(c, field, edges="", dirt=0.45, **fade):
    """Cushions of moss where `field` is positive, in a skirt of dark dirt."""
    tuft = c.fbm(0.022, 0.003, 0.5)
    solid = smooth(0.0, 0.16, field + 0.12 * tuft)
    grain = c.fbm(0.006, 0.0015, 0.1)
    height = solid * (0.010 + 0.0035 * tuft + 0.0010 * grain)
    ao = cavity(c, height, 0.005, 70)
    skirt = smooth(-0.40, 0.20, field + 0.10 * c.fbm(0.05, 0.003, 0.4)) * dirt
    rgb, alpha = over(np.broadcast_to(colour(0.030, 0.027, 0.018), (*c.shape, 3)), skirt,
                      moss_colours(c) * ((0.5 + 0.5 * ao) * (1 + 0.14 * grain))[..., None], solid * 0.96)
    return finish(c, rgb, alpha * c.fade(**fade), height, 0.97, ao=ao, edges=edges, slope=1.1)


def moss_joint(c):
    centre = 0.006 * c.fbm(0.6, 0.03, stretch=(1, 20))
    width = 0.017 + 0.011 * c.fbm(0.28, 0.02, 0.6, stretch=(1, 12))
    field = 1 - np.abs(c.y - centre) / np.maximum(width, 0.003)
    field = np.clip(field, -1.5, 1) * 0.6 + 0.28 * c.fbm(0.22, 0.01, 0.6, stretch=(1.6, 1)) - 0.12
    return moss(c, field, left=0.15, right=0.15, top=0.03, bottom=0.03)


def moss_wall_foot(c):
    """Moss and dirt along the foot of a wall: the wall stands at the upper edge."""
    out = c.y + c.h / 2
    reach = 0.09 + 0.055 * c.fbm(0.45, 0.02, 0.8, stretch=(1, 8))
    field = (1 - out / np.maximum(reach, 0.01)) * 0.7 + 0.30 * c.fbm(0.12, 0.008, 0.6)
    field = np.maximum(field, 0.75 * c.fbm(0.10, 0.012, 0.6) - 1.25 - 1.5 * out / c.h)
    return moss(c, np.clip(field, -2, 1), "t", 0.55, left=0.2, right=0.2, bottom=0.08)


SURFACE = {
    "rust_streak_bolt": rust_bolt, "rust_streak_bracket": rust_bracket, "rust_streak_rail": rust_rail,
    "rust_wash_gutter": rust_wash,
    "water_run_sill": water_run_sill, "water_run_parapet": water_run_parapet,
    "algae_run_parapet": algae_run_parapet, "algae_run_downpipe": algae_run_downpipe, "grime_patch": grime_patch,
    "salt_bloom_patch": lambda c: salt(c, False), "salt_bloom_tideline": lambda c: salt(c, True),
    "rising_damp_mossy": lambda c: rising_damp(c, "Leaking007", True),
    "rising_damp_dark": lambda c: rising_damp(c, "Leaking008", False),
    "soot_plume": soot_plume, "soot_burst": soot_burst, "soot_ground_flash": soot_ground_flash,
    "plaster_fall_wide": plaster_fall_wide, "plaster_fall_tall": plaster_fall_tall,
    "plaster_fall_foot": plaster_fall_foot, "plaster_fall_small": plaster_fall_small,
    "crack_diagonal": crack_diagonal, "crack_vertical": crack_vertical, "crack_branching": crack_branching,
    "crack_crazing": crack_crazing,
    "spall_render": spall_render, "spall_brick": spall_brick, "spall_concrete": spall_concrete,
    "shrapnel_burst": shrapnel_burst, "shrapnel_sweep": shrapnel_sweep, "blast_hole": blast_hole,
    "scorch_ring_large": scorch_ring_large, "scorch_ring_small": scorch_ring_small,
    "scorch_ring_oval": scorch_ring_oval,
    "rubble_brick": lambda c: rubble(c, "brick"), "rubble_concrete": lambda c: rubble(c, "concrete"),
    "rubble_wall_foot": lambda c: rubble(c, "wall_foot"),
    "ground_crack_star": ground_crack_star, "ground_crack_wide": ground_crack_wide,
    "ground_crack_corner": ground_crack_corner,
    "tyre_skid_pair": tyre_skid, "tyre_mud_track": tyre_mud,
    "oil_drips": oil_drips, "oil_spill_old": oil_spill, "puddle_margin": puddle_margin,
    "fish_wash": fish_wash, "fish_box_marks": fish_box_marks,
    "asphalt_patch_square": asphalt_patch_square, "asphalt_patch_trench": asphalt_patch_trench,
    "tar_crack_seal": tar_seal,
    "moss_joint": moss_joint, "moss_wall_foot": moss_wall_foot,
}


def seed(name: str) -> int:
    return sum(ord(ch) * 31 ** (k % 5) for k, ch in enumerate(name))


def build(name: str, size, px, maps) -> dict:
    """The decal's maps, as 8-bit arrays by channel: those the library lists."""
    from harbour_prints import PRINTS
    built = (SURFACE | PRINTS)[name](Canvas(size, px, seed(name)))
    return {channel: built[channel] for channel in maps}
