# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=2", "pillow>=11"]
# ///
"""Builds the tiling skin micro-detail map the character shader lays over
bare skin (godot/shaders/character.gdshader, `skin_detail`):

    uv run tools/build_skin_detail.py

`godot/assets/characters/skin_detail.png` is one 1024 px tile of 5 cm
of facial skin, made procedurally (no scan or generated image): pores (small
pits, about one per square millimetre, a little larger and denser in a few
patches), the fine criss-cross creases of the skin's surface, and soft
undulation. Red and green hold the tangent-space normal's X and Y (Z is
rebuilt in the shader); blue holds cavity (1 on open skin, darker in the pores
and creases). It is periodic, so it tiles without seams.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "godot" / "assets" / "characters" / "skin_detail.png"

SIZE = 1024
TILE_MM = 50.0
PX_PER_MM = SIZE / TILE_MM


def band_noise(rng, lo_mm: float, hi_mm: float, aniso: tuple[float, float] | None = None) -> np.ndarray:
    """Periodic noise with features between `lo_mm` and `hi_mm` across (random
    phases in that frequency band). `aniso` (angle, stretch) elongates it."""
    f = np.fft.fftfreq(SIZE) * PX_PER_MM  # cycles per mm
    fx, fy = np.meshgrid(f, f)
    if aniso is not None:
        a, s = aniso
        fx, fy = fx * np.cos(a) + fy * np.sin(a), (-fx * np.sin(a) + fy * np.cos(a)) * s
    r = np.hypot(fx, fy)
    band = (r > 1 / hi_mm) & (r < 1 / lo_mm)
    spec = band * np.exp(2j * np.pi * rng.random((SIZE, SIZE)))
    out = np.real(np.fft.ifft2(spec))
    return out / (np.abs(out).max() + 1e-12)


def periodic_blur(img: np.ndarray, sigma_px: float) -> np.ndarray:
    f = np.fft.fftfreq(SIZE)
    fx, fy = np.meshgrid(f, f)
    kernel = np.exp(-2 * (np.pi * sigma_px) ** 2 * (fx ** 2 + fy ** 2))
    return np.real(np.fft.ifft2(np.fft.fft2(img) * kernel))


def main() -> None:
    rng = np.random.default_rng(20261128)
    # Pores: about one per square millimetre, denser in patches (as over the
    # nose and cheeks), each a soft pit 0.1 to 0.2 mm across.
    density = 0.6 + 0.8 * (band_noise(rng, 4.0, 12.0) * 0.5 + 0.5)
    count = int(TILE_MM * TILE_MM * 2.6)
    xs = rng.random(count) * SIZE
    ys = rng.random(count) * SIZE
    keep = rng.random(count) < density[ys.astype(int), xs.astype(int)] / 1.4
    impulses = np.zeros((SIZE, SIZE))
    depth = 0.6 + 0.4 * rng.random(keep.sum())
    np.add.at(impulses, (ys[keep].astype(int), xs[keep].astype(int)), depth)
    pores = periodic_blur(impulses, 0.075 * PX_PER_MM)
    pores /= pores.max()
    # Creases: two families of fine lines crossing at about 70 degrees, as
    # the skin's surface is criss-crossed, 0.3 to 0.8 mm apart.
    creases = np.zeros((SIZE, SIZE))
    for angle in (0.6, -0.6):
        lines = band_noise(rng, 0.4, 1.2, aniso=(angle, 4.0))
        creases += np.clip(1.0 - np.abs(lines) * 3.0, 0.0, 1.0) ** 2
    creases = creases / creases.max()
    soft = band_noise(rng, 1.5, 6.0)
    height = soft * 0.3 - pores * 1.0 - creases * 0.25
    # Normal from the height's slope (wrapping), in units of the pixel.
    gx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5
    gy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5
    strength = 1.6
    n = np.dstack([-gx * strength, gy * strength, np.ones_like(gx)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    cavity = np.clip(1.0 - pores * 0.8 - creases * 0.25, 0.0, 1.0)
    rgb = np.dstack([n[..., 0] * 0.5 + 0.5, n[..., 1] * 0.5 + 0.5, cavity])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray((np.clip(rgb, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB").save(OUT)
    print(f"wrote {OUT.relative_to(ROOT)}: {keep.sum()} pores over {TILE_MM:.0f} mm")


if __name__ == "__main__":
    main()
