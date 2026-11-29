#!/usr/bin/env python3
# /// script
# dependencies = ["pillow>=11", "numpy>=2"]
# ///
"""Pack The Big Cat's generated swatches for build_big_cat.py.

Run with python3 (Pillow and NumPy installed) or uv run. The source and
derived textures stay under generated/; Blender embeds the runtime maps.
"""

from pathlib import Path

from PIL import Image, ImageChops, ImageEnhance, ImageFilter, ImageOps

from derive_normals import derive_normal

TEXTURES = Path(__file__).resolve().parents[1] / "godot/assets/characters/big_cat/generated"
TILE = 512
GUTTER = 8
# Columns and rows counted from the top left, matching the Blender UV table.
SWATCHES = (
    ("coat", "matted", "face", "point"),
    ("nose", "ear", "mouth", "ivory"),
)


def periodic(image):
    """Stagger a half-offset copy over the repeat seams, retaining the grain."""
    shifted = ImageChops.offset(image, TILE // 2, TILE // 2)
    mask = Image.new("L", image.size)
    mask.paste(255, (42, 42, TILE - 42, TILE - 42))
    return Image.composite(image, shifted, mask.filter(ImageFilter.GaussianBlur(20)))


def atlas(swatches, *, normal=False):
    packed = Image.new("RGB", (4 * TILE, 2 * TILE))
    for row, names in enumerate(SWATCHES):
        for column, name in enumerate(names):
            tile = swatches[name]
            if normal:
                tile = derive_normal(
                    tile, tile=name in ("coat", "matted", "point"), strength=9.0,
                    detail_only=name in ("coat", "matted", "face", "point"),
                )
            tile = tile.resize((TILE - 2 * GUTTER,) * 2, Image.Resampling.LANCZOS)
            w = tile.width
            tile = ImageOps.expand(tile, border=GUTTER)
            # Dilate the nearest texels through the gutter to protect the mips.
            for box, size, position in (
                ((GUTTER, GUTTER, GUTTER + 1, GUTTER + w), (GUTTER, w), (0, GUTTER)),
                ((GUTTER + w - 1, GUTTER, GUTTER + w, GUTTER + w), (GUTTER, w), (GUTTER + w, GUTTER)),
                ((0, GUTTER, TILE, GUTTER + 1), (TILE, GUTTER), (0, 0)),
                ((0, GUTTER + w - 1, TILE, GUTTER + w), (TILE, GUTTER), (0, GUTTER + w)),
            ):
                tile.paste(tile.crop(box).resize(size, Image.Resampling.NEAREST), position)
            packed.paste(tile, (column * TILE, row * TILE))
    return packed


def main():
    def source(name):
        with Image.open(TEXTURES / f"{name}.png") as image:
            return image.convert("RGB")

    def square(image, size=TILE):
        return image.resize((size, size), Image.Resampling.LANCZOS)

    coat = periodic(square(source("fur")))
    # Blend damage into the middle of the same periodic coat. Borders match
    # clean charts exactly, so both swatches can share a vertex seam.
    dirt = square(source("fur_matted"))
    dirt = ImageEnhance.Color(dirt).enhance(1.55)
    damage_mask = Image.new("L", dirt.size)
    damage_mask.paste(255, (99, 49, TILE - 95, TILE - 68))
    damage_mask = damage_mask.filter(ImageFilter.GaussianBlur(20))
    matted = Image.composite(dirt, coat, damage_mask)
    # The tabby extremities are a cooler, lower-value version of the clean coat.
    point = Image.blend(ImageOps.colorize(ImageOps.grayscale(coat), "#211d1c", "#b0a79b"), coat, 0.16)
    details = source("details")
    half = details.width // 2
    nose = square(details.crop((5, 5, half - 5, half - 5)))
    ear = square(details.crop((half + 5, 5, details.width - 5, half - 5)))
    mouth = square(details.crop((5, half + 5, half - 5, details.height - 5)))
    tuft = square(details.crop((half, half, details.width, details.height)))
    alpha = ImageOps.grayscale(tuft).point(lambda value: max(0, min(255, (value - 10) * 3.4)))
    # Dilate naturally dark root tones into transparent strand edges.
    tuft = Image.composite(tuft, Image.new("RGB", tuft.size, (180, 162, 140)), alpha)
    tuft.putalpha(alpha)

    swatches = {
        "coat": coat, "matted": matted, "face": square(source("face")), "point": point,
        "nose": ImageEnhance.Color(nose).enhance(0.72), "ear": ear, "mouth": mouth,
        "ivory": Image.blend(coat, Image.new("RGB", coat.size, (250, 243, 227)), 0.84),
    }
    atlas(swatches).save(TEXTURES / "coat_albedo.png", optimize=True)
    atlas(swatches, normal=True).save(TEXTURES / "coat_normal.png", optimize=True)
    tuft.save(TEXTURES / "tuft_alpha.png", optimize=True)
    square(source("eye"), 256).save(TEXTURES / "iris_albedo.png", optimize=True)


if __name__ == "__main__":
    main()
