#!/usr/bin/env python3
# /// script
# dependencies = ["pillow>=11", "numpy>=2"]
# ///
"""Estimate OpenGL tangent-space normals from an albedo's luminance.

Usage: python3 tools/derive_normals.py path/to/name_albedo.png [--tile]
This is a luminance proxy for height, so painted marks can affect the relief.
"""

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter


def derive_normal(albedo, *, tile=False, strength=3.0, detail_only=False):
    """Return the RGB normal texture for the supplied PIL image."""
    height = albedo.convert("L")
    if tile:
        width, height_px = height.size
        wrapped = Image.new("L", (width * 3, height_px * 3))
        for y in range(3):
            for x in range(3):
                wrapped.paste(height, (x * width, y * height_px))
        height = wrapped.filter(ImageFilter.GaussianBlur(1.4)).crop(
            (width, height_px, width * 2, height_px * 2)
        )
    else:
        height = height.filter(ImageFilter.GaussianBlur(1.4))
    heights = np.asarray(height, dtype=np.float32) / 255
    if detail_only:
        heights -= np.asarray(height.filter(ImageFilter.GaussianBlur(7)), dtype=np.float32) / 255
    if tile:
        dx = (np.roll(heights, -1, axis=1) - np.roll(heights, 1, axis=1)) / 2
        dy = (np.roll(heights, -1, axis=0) - np.roll(heights, 1, axis=0)) / 2
    else:
        dy, dx = np.gradient(heights)
    normals = np.stack((-strength * dx, strength * dy, np.ones_like(dx)), axis=-1)
    normals /= np.linalg.norm(normals, axis=-1, keepdims=True)
    return Image.fromarray(np.rint((normals + 1) * 127.5).astype(np.uint8))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("albedo", type=Path)
    parser.add_argument("--tile", action="store_true", help="wrap gradients at the edges")
    args = parser.parse_args()
    if not args.albedo.name.endswith("_albedo.png"):
        parser.error("expected a file ending in _albedo.png")
    target = args.albedo.with_name(args.albedo.name.replace("_albedo.png", "_normal.png"))
    with Image.open(args.albedo) as albedo:
        derive_normal(albedo, tile=args.tile).save(target, optimize=True)


if __name__ == "__main__":
    main()
