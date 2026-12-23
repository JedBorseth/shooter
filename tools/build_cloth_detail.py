# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=2", "pillow>=11"]
# ///
"""Builds the tiling cloth detail map the character shader lays over the
soldier's cloth and nylon (godot/shaders/character.gdshader, `cloth_detail`):

    uv run tools/build_cloth_detail.py

`godot/assets/characters/cloth_detail.png` is one 512 px tile of 6 cm of worn
ripstop twill, made procedurally (no scan or generated image): the twill's
diagonal rows, the heavier reinforcing threads every 6 mm, uneven yarn, and
the fine crumple of cloth that has been washed and slept in. The soldier's
atlas holds folds, seams, and dirt at about 1.5 mm a texel, too coarse for
any of this. Red and green hold the tangent-space normal's X and Y (Z is
rebuilt in the shader); blue holds shade (0.5 is neutral). It is periodic, so
it tiles without seams.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "godot" / "assets" / "characters" / "cloth_detail.png"

SIZE = 512
TILE_MM = 60.0
PX_PER_MM = SIZE / TILE_MM


def band_noise(rng, lo_mm: float, hi_mm: float) -> np.ndarray:
    """Periodic noise with features between `lo_mm` and `hi_mm` across, with
    a standard deviation of 1."""
    f = np.fft.fftfreq(SIZE) * PX_PER_MM
    r = np.hypot(*np.meshgrid(f, f))
    band = (r > 1 / hi_mm) & (r < 1 / lo_mm)
    out = np.real(np.fft.ifft2(band / np.maximum(r, 1e-6) * np.exp(2j * np.pi * rng.random((SIZE, SIZE)))))
    return out / out.std()


def main() -> None:
    rng = np.random.default_rng(20261222)
    x, y = np.meshgrid(np.arange(SIZE) / SIZE, np.arange(SIZE) / SIZE)
    wobble = band_noise(rng, 3.0, 20.0)
    # Twill: 48 diagonal rows a tile (1.25 mm), a little uneven.
    twill = np.sin(2 * np.pi * 48 * (x + y) + 0.35 * wobble)
    # Ripstop: a doubled thread every 6 mm each way.
    grid = np.zeros_like(x)
    for q in (x, y):
        d = np.abs((q * 10 + 0.02 * wobble) % 1.0 - 0.5) * 6.0
        grid = np.maximum(grid, np.exp(-((d / 0.42) ** 2)))
    yarn = band_noise(rng, 0.4, 2.0)
    # Crumple: ridges between flat facets, not soft hills.
    crumple = np.abs(band_noise(rng, 7.0, 30.0)) ** 0.7 + 0.5 * np.abs(band_noise(rng, 3.0, 10.0)) ** 0.7
    crumple -= crumple.mean()
    height = 0.05 * twill * (1 - grid) + 0.11 * grid + 0.018 * yarn - 0.42 * crumple  # mm
    gx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5 * PX_PER_MM
    gy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5 * PX_PER_MM
    n = np.dstack([-gx, gy, np.ones_like(gx)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    shade = 0.5 + 0.035 * twill * (1 - grid) + 0.05 * grid + 0.03 * yarn - 0.075 * crumple + 0.045 * band_noise(rng, 8.0, 60.0)
    rgb = np.dstack([n[..., 0] * 0.5 + 0.5, n[..., 1] * 0.5 + 0.5, shade - shade.mean() + 0.5])
    Image.fromarray((np.clip(rgb, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB").save(OUT, optimize=True)
    print(f"wrote {OUT.relative_to(ROOT)}: slopes up to {np.abs(gx).max():.2f}, mean {np.abs(gx).mean():.2f}")


if __name__ == "__main__":
    main()
