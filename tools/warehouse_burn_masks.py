# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=2", "pillow>=11"]
# ///
"""Paint the fires' scorch into Warehouse's floor and wall masks.

    uv run tools/warehouse_burn_masks.py

The slab, yard, and tilt-up wall shaders read two map-wide masks
(`godot/assets/textures/warehouse/floor_layout_{a,b}.png`, 10 px a metre over
`layout_rect` -36, -38, 82 x 82 m): layout_b's green is soot (black and matte
on the slab and yard, and climbing any wall from its foot). This adds, for
each fire in tools/warehouse_apocalypse_layout.py, a scorched patch that is
darkest at the fire and breaks up with noise toward its edge (wider under a
burning wreck than a drum), and the char of burning debris that fell through
the roof's breach. Each pixel keeps the higher of its old value and the new
one, so running it again changes nothing.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from warehouse_apocalypse_layout import FIRES  # noqa: E402

MASKS = ROOT / "godot/assets/textures/warehouse"
RECT = (-36.0, -38.0, 82.0, 82.0)
# How far a fire's scorch reaches (metres), by kind; the roof's and the
# distant ones leave none on the map's floor.
REACH = {"barrel": 1.3, "debris": 3.2, "vehicle": 4.0}
# Burning roof that fell through the breach: char across the slab under it.
BREACH = (13.0, 3.5)
BREACH_RADIUS = 4.5


def grid(size: int) -> tuple[np.ndarray, np.ndarray]:
    i = (np.arange(size) + 0.5) / size
    x = RECT[0] + i * RECT[2]
    z = RECT[1] + i * RECT[3]
    return np.meshgrid(x, z)


def value_noise(x: np.ndarray, z: np.ndarray, scale: float, seed: int) -> np.ndarray:
    """Smooth noise in 0..1 at world positions, from a hashed lattice."""
    rng = np.random.default_rng(seed)
    lattice = rng.random((257, 257))
    u, v = x / scale, z / scale
    i0, j0 = np.floor(u).astype(int), np.floor(v).astype(int)
    fu, fv = u - i0, v - j0
    fu, fv = fu * fu * (3 - 2 * fu), fv * fv * (3 - 2 * fv)
    i0 %= 256
    j0 %= 256
    a = lattice[j0, i0]
    b = lattice[j0, i0 + 1]
    c = lattice[j0 + 1, i0]
    d = lattice[j0 + 1, i0 + 1]
    return (a * (1 - fu) + b * fu) * (1 - fv) + (c * (1 - fu) + d * fu) * fv


def fbm(x, z, scale, seed, octaves=4) -> np.ndarray:
    total, amp, norm = 0.0, 0.5, 0.0
    for o in range(octaves):
        total = total + amp * value_noise(x, z, scale / 2**o, seed + o)
        norm += amp
        amp *= 0.5
    return total / norm


def scorch(x, z) -> np.ndarray:
    out = np.zeros_like(x)
    fires = [(f[1], f[2], f[4]) for f in FIRES if f[1] in REACH]
    fires.append(("debris", BREACH[0], BREACH[1]))
    for n, (kind, fx, fz) in enumerate(fires):
        reach = BREACH_RADIUS if (fx, fz) == BREACH else REACH[kind]
        d = np.hypot(x - fx, z - fz)
        ragged = fbm(x, z, 1.6, 100 + n) - 0.5
        a = np.clip(1.0 - (d + ragged * reach * 0.9) / reach, 0.0, 1.0)
        out = np.maximum(out, a ** 0.7)
    return out


def paint(name: str, channel: int, value: np.ndarray) -> None:
    path = MASKS / name
    img = np.asarray(Image.open(path).convert("RGBA")).copy()
    new = np.round(np.clip(value, 0.0, 1.0) * 255.0).astype(np.uint8)
    before = img[..., channel].copy()
    img[..., channel] = np.maximum(img[..., channel], new)
    changed = int((img[..., channel] != before).sum())
    Image.fromarray(img, "RGBA").save(path, optimize=True)
    print(f"{name}: channel {channel}, {changed} pixels raised")


def main() -> None:
    size = Image.open(MASKS / "floor_layout_b.png").size[0]
    x, z = grid(size)
    paint("floor_layout_b.png", 1, scorch(x, z))


if __name__ == "__main__":
    main()
