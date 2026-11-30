# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=2", "pillow>=11", "scipy>=1.14"]
# ///
"""Dead, fire-dried versions of the Field's CC0 foliage textures for Warehouse
Zombies (godot/scripts/warehouse_apocalypse.gd swaps them in, drawn by
godot/shaders/warehouse_dead_foliage.gdshader).

    uv run tools/warehouse_dead_foliage.py

Multiplying the green Poly Haven leaves by a brown tint left them near black
at night, and the first dried versions (a flat tan ramp over each photo) read
as grey crystals under the moon: big, flat, evenly lit cards with a leaf's
clean outline. Leaves killed by heat and drought are not like that. They
shrink and curl, their edges brown first and break up, holes open between the
veins, and the colour goes from straw to rust to scorched black in patches.
For each photo this keeps its own veins and writes:

- `<name>_dead.png`: the leaf shrunk back from its outline by a ragged amount,
  holes eaten into it, a ramp from straw through rust brown to scorch (per
  leaf patch, darker toward the curled edges and the tip), the photo's veins
  laid back over it;
- `<name>_dead_normal.png` (OpenGL, +Y up; leaves only): the crinkle of a dried leaf, its
  veins raised, its edges rolled under, so the moon and the fires catch it
  in streaks instead of lighting the whole card one tone.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

TEXTURES = Path(__file__).resolve().parent.parent / "godot/assets/props/warehouse_field/textures"

# name: (source file, shrink in px at 512 px, hole amount). Grass blades are
# only a few pixels wide: they keep their outline and only change colour.
SOURCES = {
    "weed_plant_02": ("weed_plant_02_diff-weed_plant_02_alpha_cutout.png", 7.0, 0.55),
    "grass_medium_01": ("grass_medium_01_diff-grass_medium_01_alpha_cutout.png", 0.0, 0.0),
    "shrub_sorrel_01": ("shrub_sorrel_01_diff-shrub_sorrel_01_alpha_cutout.png", 9.0, 0.45),
}

# The dry ramp (linear-ish sRGB 0..1): straw, rust-brown dock, scorched.
STRAW = np.array([0.60, 0.50, 0.33])
RUST = np.array([0.40, 0.25, 0.13])
SCORCH = np.array([0.12, 0.085, 0.06])


def noise(shape, scale, seed):
    """Smooth value noise in 0..1 with features about `scale` px across."""
    rng = np.random.default_rng(seed)
    small = rng.random((max(2, int(shape[0] / scale)) + 2, max(2, int(shape[1] / scale)) + 2))
    big = ndimage.zoom(small, (shape[0] / (small.shape[0] - 2), shape[1] / (small.shape[1] - 2)), order=3)
    big = big[: shape[0], : shape[1]]
    return (big - big.min()) / max(1e-6, big.max() - big.min())


def fbm(shape, scale, seed, octaves=4):
    out = np.zeros(shape)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        out += amp * noise(shape, max(1.5, scale / 2**o), seed + o * 17)
        tot += amp
        amp *= 0.5
    return out / tot


def build(name: str, src: str, shrink: float, holes: float) -> None:
    im = np.asarray(Image.open(TEXTURES / src).convert("RGBA")).astype(np.float64) / 255.0
    h, w = im.shape[:2]
    k = w / 512.0
    rgb, alpha = im[..., :3], im[..., 3]
    lum = rgb @ np.array([0.299, 0.587, 0.114])
    leaf = alpha > 0.5
    # Distance in px inside the leaf from its outline.
    inside = ndimage.distance_transform_edt(leaf)

    seed = sum(map(ord, name))
    # Shrivel: the outline pulls in by a ragged amount, more at some edges.
    ragged = fbm((h, w), 40 * k, seed) * 0.7 + fbm((h, w), 6 * k, seed + 5) * 0.3
    cut = shrink * k * (0.35 + 1.3 * ragged)
    keep = (inside > cut) & leaf
    # Holes eaten between the veins (not on them: veins are the photo's light lines).
    vein = np.clip((lum - ndimage.gaussian_filter(lum, 3 * k)) * 6.0, 0.0, 1.0)
    pits = fbm((h, w), 14 * k, seed + 9) * 0.75 + fbm((h, w), 3 * k, seed + 13) * 0.25
    keep &= ~((pits > 1.0 - 0.2 * holes) & (vein < 0.3) & (inside > 4 * k))
    if shrink > 0.0:
        # Remove crumbs the cuts left floating.
        keep = ndimage.binary_opening(keep, iterations=1)
    new_alpha = keep.astype(np.float64)

    # Colour: per-patch ramp position, darker toward the curled edges.
    edge = np.clip(1.0 - (inside - cut) / (10.0 * k), 0.0, 1.0)
    patch = fbm((h, w), 70 * k, seed + 21)
    t = np.clip(0.15 + 0.85 * patch + 0.45 * edge, 0.0, 1.3)
    col = np.where(t[..., None] < 0.6,
                   STRAW + (RUST - STRAW) * (t[..., None] / 0.6),
                   RUST + (SCORCH - RUST) * np.clip((t[..., None] - 0.6) / 0.7, 0.0, 1.0))
    # The photo's own light and shade (veins, folds) over the ramp.
    detail = np.clip(0.55 + 0.9 * (lum - ndimage.gaussian_filter(lum, 12 * k)) / max(1e-3, lum[leaf].std() * 2.5),
                     0.35, 1.45)
    col = col * detail[..., None]
    col *= (0.85 + 0.3 * fbm((h, w), 3 * k, seed + 33))[..., None]
    col = np.clip(col, 0.0, 1.0)

    # Bleed colour past the new outline so mips don't pull in black.
    if (~keep).any():
        idx = ndimage.distance_transform_edt(~keep, return_distances=False, return_indices=True)
        col = col[idx[0], idx[1]]
    out = np.dstack([col, new_alpha])
    Image.fromarray((out * 255 + 0.5).astype(np.uint8), "RGBA").save(TEXTURES / f"{name}_dead.png")

    if shrink <= 0.0:
        # Grass blades are too thin for a crinkle to show; skip the map.
        print("wrote", name)
        return
    # Height: veins raised, crinkle between them, edges rolled under.
    crinkle = fbm((h, w), 9 * k, seed + 41) - 0.5
    roll = -np.clip(1.0 - (inside - cut) / (14.0 * k), 0.0, 1.0) ** 2
    height = 1.2 * vein + 0.9 * crinkle + 1.4 * roll
    height = ndimage.gaussian_filter(height, 0.8 * k)
    gy, gx = np.gradient(height)
    strength = 3.0
    n = np.dstack([-gx * strength, gy * strength, np.ones_like(height)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    Image.fromarray(((n * 0.5 + 0.5) * 255 + 0.5).astype(np.uint8), "RGB").save(TEXTURES / f"{name}_dead_normal.png")
    print("wrote", name, f"kept {new_alpha.mean() / max(1e-6, leaf.mean()):.0%} of the leaf")


def main() -> None:
    for name, (src, shrink, holes) in SOURCES.items():
        build(name, src, shrink, holes)


if __name__ == "__main__":
    main()
