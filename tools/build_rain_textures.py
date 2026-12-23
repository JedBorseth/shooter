#!/usr/bin/env python3
"""Draw the ripples raindrops leave on standing water, and beads on a gun.

    python3 tools/build_rain_textures.py    # numpy and Pillow; about 10 s

Writes godot/assets/textures/rain/ripples.png: 64 frames of 256 x 256 in an
8 x 8 sheet, imported as a texture array. Red and green are the water's slope
along x and z (0.5 is level), blue how freshly a drop has struck. The tile is
TILE metres across, wraps at its edges, and plays at 30 frames a second, so
every puddle, crater, and the sea share one cheap read. Each ring is a short
packet of waves spreading at about 25 cm a second and dying within half a
second, as small gravity-capillary ripples do.

Also writes beads.png, the drops standing on the first-person weapon
(shaders/viewmodel.gdshader): 256 x 256 over 5 cm of the gun, tiling, red and
green the beads' slope, blue where they lie. Both are drawn from scratch.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

OUT = Path(__file__).resolve().parent.parent / "godot/assets/textures/rain/ripples.png"
SIZE, GRID, RATE = 256, 8, 30.0
TILE = 1.1  # metres (RIPPLE_TILE in godot/shaders/rain.gdshaderinc)
DROPS = 78  # strikes per loop on the tile
SPEED, WAVE, LIFE = 0.24, 0.026, 0.55  # m/s, m, s


def beads() -> None:
    rng = np.random.default_rng(21)
    slope = np.zeros((SIZE, SIZE, 2))
    cover = np.zeros((SIZE, SIZE))
    axis = np.arange(SIZE) + 0.5
    placed: list[tuple[float, float, float]] = []
    for r in sorted(rng.uniform(2.2, 9.5, 400) ** 1.0, reverse=True):
        r = 1.8 + (r / 9.5) ** 4 * 5.0  # radii of 0.35 to 1.3 mm
        x, z = rng.random(2) * SIZE
        gap = [np.hypot((x - a + 128) % 256 - 128, (z - b + 128) % 256 - 128) - c for a, b, c in placed]
        if (gap and min(gap) < r + 1.5) or len(placed) > 95:
            continue
        placed.append((x, z, r))
        dx, dz = np.meshgrid((axis - x + 128) % 256 - 128, (axis - z + 128) % 256 - 128)
        d = np.hypot(dx, dz) / r
        inside = np.clip((1 - d) * r, 0, 1)
        slope += (np.stack([dx, dz], -1) / r) * inside[..., None]
        cover += inside
    out = np.dstack([np.clip(slope * 0.5 + 0.5, 0, 1), np.clip(cover, 0, 1)])
    path = OUT.with_name("beads.png")
    Image.fromarray(np.round(out * 255).astype(np.uint8)).save(path, optimize=True)
    print(f"wrote {path} ({len(placed)} beads)")


def main() -> None:
    beads()
    rng = np.random.default_rng(5)
    frames = GRID * GRID
    loop = frames / RATE
    axis = (np.arange(SIZE) + 0.5) / SIZE * TILE
    sheet = np.zeros((GRID * SIZE, GRID * SIZE, 3))
    slope = np.zeros((frames, SIZE, SIZE, 2))
    fresh = np.zeros((frames, SIZE, SIZE))
    for _ in range(DROPS):
        x, z = rng.random(2) * TILE
        start, force = rng.random() * loop, rng.uniform(0.45, 1.0)
        dx = (axis - x + TILE / 2) % TILE - TILE / 2
        dz = (axis - z + TILE / 2) % TILE - TILE / 2
        dx, dz = np.meshgrid(dx, dz)
        r = np.hypot(dx, dz) + 1e-6
        for i in range(frames):
            age = (i / RATE - start) % loop
            if age > LIFE:
                continue
            front = 0.006 + SPEED * age
            behind = (r - front) / (0.016 + 0.03 * age / LIFE)
            fade = (1 - age / LIFE) ** 1.5 * force
            ring = np.sin((r - front) * 2 * np.pi / WAVE) * np.exp(-behind * behind) * fade
            slope[i, ..., 0] += ring * dx / r
            slope[i, ..., 1] += ring * dz / r
            fresh[i] += np.exp(-((r / 0.012) ** 2)) * max(0.0, 1 - age / 0.1) * force
    for i in range(frames):
        row, col = divmod(i, GRID)
        at = np.s_[row * SIZE:(row + 1) * SIZE, col * SIZE:(col + 1) * SIZE]
        sheet[at][..., :2] = np.clip(slope[i] * 0.5 + 0.5, 0, 1)
        sheet[at][..., 2] = np.clip(fresh[i], 0, 1)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.round(sheet * 255).astype(np.uint8)).save(OUT, optimize=True)
    print(f"wrote {OUT} ({OUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
