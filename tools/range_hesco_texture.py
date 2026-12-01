# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=2", "pillow>=11"]
# ///
"""Paint the texture set for the Testing Area's HESCO-type bastions.

    uv run tools/range_hesco_texture.py

A bastion cell is non-woven geotextile filled with sand, held in a welded
galvanised mesh of 4 mm wire on a 76 mm square pitch. The fill presses out
between the wires, so every square of mesh is a small pillow. This writes one
tile of eight pitches (0.6096 m) to `godot/assets/textures/range/hesco_*.jpg`:

- albedo: the canvas scan (`assets/textures/canvas`, ambientCG Fabric061) as
  the fabric's grain, tinted to weathered khaki geotextile, darker in the
  creases along the wires and dusty on the pillows' crowns; the wires pale
  zinc grey with a dark line of grime under each.
- normal (OpenGL): the pillows and the round wires, from a height field.
- orm: R occlusion in the creases, G roughness (fabric 0.95, zinc 0.45),
  B metalness (the wires).

The bastions project it in world space (world_extras.gdshader, object_space),
so the tile is 0.6096 m.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "godot/assets/textures/range"
CANVAS = ROOT / "godot/assets/textures/canvas"
SIZE = 1024
PITCHES = 8
WIRE = 0.004 / 0.0762  # wire width as a share of a pitch


def main() -> int:
    # Fabric grain: the canvas scan at its own scale across the tile (felted
    # non-woven fabric shows no weave at this size), plus blotchy noise.
    canvas = Image.open(CANVAS / "albedo.jpg").convert("L").resize((SIZE, SIZE), Image.LANCZOS)
    grain = np.asarray(canvas, dtype=np.float32) / 255.0
    grain = (grain - grain.mean()) / (grain.std() + 1e-6)
    cn = np.asarray(Image.open(CANVAS / "normal.jpg").convert("RGB").resize((SIZE, SIZE), Image.LANCZOS),
                    dtype=np.float32) / 127.5 - 1.0
    rng = np.random.default_rng(7)
    blot = np.zeros((SIZE, SIZE), dtype=np.float32)
    for octave, amp in ((8, 1.0), (16, 0.6), (32, 0.35), (64, 0.2)):
        small = rng.random((octave, octave)).astype(np.float32)
        small = np.pad(small, 1, mode="wrap")
        img = Image.fromarray((small * 255).astype(np.uint8)).resize(
            (SIZE + 2 * SIZE // octave, SIZE + 2 * SIZE // octave), Image.BICUBIC)
        arr = np.asarray(img, dtype=np.float32)[SIZE // octave:SIZE // octave + SIZE, SIZE // octave:SIZE // octave + SIZE] / 255.0
        blot += amp * (arr - 0.5)

    i = (np.arange(SIZE) + 0.5) / SIZE * PITCHES
    u, v = np.meshgrid(i, i)
    fu, fv = u - np.floor(u), v - np.floor(v)
    # Distance to the nearest wire, in pitches.
    du = np.minimum(fu, 1.0 - fu)
    dv = np.minimum(fv, 1.0 - fv)
    d = np.minimum(du, dv)
    half = WIRE / 2
    wire = np.clip((half + 0.004 - d) / 0.008, 0.0, 1.0)
    # The pillow between the wires: highest at the square's middle.
    pillow = np.sin(np.pi * fu) * np.sin(np.pi * fv)
    pillow = pillow ** 0.45
    # The round wire's own profile across it.
    wire_h = np.sqrt(np.clip(1.0 - (d / (half + 1e-6)) ** 2, 0.0, 1.0))
    height = 0.3 * pillow + 0.012 * grain + np.where(d < half, 0.75 + 0.25 * wire_h, 0.0)

    # Normal from the height field (tile metres: one pitch is 76 mm).
    px = 0.6096 / SIZE
    scale = 0.004  # metres of relief per unit of height
    gy, gx = np.gradient(height * scale / px)
    n = np.dstack([-gx, gy, np.ones_like(gx)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    # The weave's own normal over the fabric, lightly.
    fabric = 1.0 - wire
    n[..., 0] += cn[..., 0] * 0.35 * fabric
    n[..., 1] += cn[..., 1] * 0.35 * fabric
    n /= np.linalg.norm(n, axis=2, keepdims=True)

    # Albedo.
    khaki = np.array([0.55, 0.51, 0.43])
    crease = np.clip(1.0 - pillow * 1.6, 0.0, 1.0)
    shade = 1.0 + 0.025 * grain + 0.14 * blot - 0.035 * crease
    col = khaki[None, None, :] * shade[..., None]
    # Dust on the crowns, paler and warmer.
    col = col + (np.array([0.03, 0.025, 0.02]) * np.clip(pillow - 0.7, 0.0, 1.0)[..., None] * 2.0)
    # Weathered galvanising (dull white-rust grey, near the fabric's own
    # value), rusting in places. Darker, near-mirror wires drew the mesh as a
    # black grid that read as bathroom tiles from across the range.
    rust = np.clip((blot - 0.24) * 3.0, 0.0, 0.7)[..., None]
    zinc = np.array([0.5, 0.505, 0.49]) * (0.88 + 0.12 * wire_h)[..., None]
    zinc = zinc * (1.0 - rust) + np.array([0.38, 0.22, 0.13]) * rust
    col = col * (1.0 - wire[..., None]) + zinc * wire[..., None]
    # Grime in the line under each horizontal wire (rain runs it down).
    below = np.clip(1.0 - np.abs(fv - (half + 0.03)) / 0.04, 0.0, 1.0) * (dv < 0.1)
    col *= (1.0 - 0.08 * below * (1.0 - wire))[..., None]

    ao = np.clip(1.0 - 0.2 * crease * fabric, 0.0, 1.0)
    rough = 0.95 * fabric + 0.6 * wire
    metal = wire * 0.3

    OUT.mkdir(parents=True, exist_ok=True)

    def save(arr, name):
        Image.fromarray(np.round(np.clip(arr, 0.0, 1.0) * 255).astype(np.uint8)).save(OUT / name, quality=92)

    save(col, "hesco_albedo.jpg")
    save(n * 0.5 + 0.5, "hesco_normal.jpg")
    save(np.dstack([ao, rough, metal]), "hesco_orm.jpg")
    print(f"wrote {OUT.relative_to(ROOT)}/hesco_{{albedo,normal,orm}}.jpg")
    return 0


if __name__ == "__main__":
    sys.exit(main())
