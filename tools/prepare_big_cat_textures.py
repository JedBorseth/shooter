#!/usr/bin/env python3
# /// script
# dependencies = ["pillow>=11", "numpy>=2"]
# ///
"""Pack The Big Cat's generated swatches for build_big_cat.py.

Run with python3 (Pillow and NumPy installed) or uv run. The source and
derived textures stay under generated/; Blender embeds the runtime maps.
"""

from pathlib import Path

from PIL import (
    Image,
    ImageChops,
    ImageDraw,
    ImageEnhance,
    ImageFilter,
    ImageOps,
)

from derive_normals import derive_normal

TEXTURES = Path(__file__).resolve().parents[1] / "godot/assets/characters/big_cat/generated"
TILE = 512
GUTTER = 8
# Columns and rows counted from the top left, matching the Blender UV table.
SWATCHES = (
    ("coat", "matted", "face", "point"),
    ("nose", "ear", "mouth", "ivory"),
    ("skin", "wound", "blood_fur"),
)


def periodic(image):
    """Stagger a half-offset copy over the repeat seams, retaining the grain."""
    shifted = ImageChops.offset(image, TILE // 2, TILE // 2)
    mask = Image.new("L", image.size)
    mask.paste(255, (42, 42, TILE - 42, TILE - 42))
    return Image.composite(image, shifted, mask.filter(ImageFilter.GaussianBlur(20)))


def atlas(swatches, *, normal=False):
    packed = Image.new("RGB", (4 * TILE, 4 * TILE))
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


def composite_decal(image, decal, box, opacity=1.0, angle=0):
    """Composite a ChatGPT decal; only masks, recolouring and layering are used."""
    decal = decal.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)
    decal = decal.resize((box[2] - box[0], box[3] - box[1]), Image.Resampling.LANCZOS)
    if opacity != 1.0:
        decal.putalpha(decal.getchannel("A").point(lambda value: round(value * opacity)))
    image.paste(decal, box[:2], decal)
    return image


def soft_mask(size, box, feather):
    mask = Image.new("L", size)
    ImageDraw.Draw(mask).rectangle(box, fill=255)
    return mask.filter(ImageFilter.GaussianBlur(feather))


def main():
    def source(name):
        with Image.open(TEXTURES / f"{name}.png") as image:
            return image.convert("RGB")

    def decal(name):
        with Image.open(TEXTURES / f"{name}.png") as image:
            return image.convert("RGBA")

    def square(image, size=TILE):
        return image.resize((size, size), Image.Resampling.LANCZOS)

    coat = periodic(square(source("fur")))
    coat = ImageEnhance.Color(coat).enhance(0.70)
    coat = ImageEnhance.Brightness(coat).enhance(0.80)
    composite_decal(coat, decal("grime_wall_decal_1"), (0, 0, TILE, TILE), 0.40)

    # Blend damage into the middle of the same periodic coat. Borders match
    # cleaner charts exactly, so both swatches can share a vertex seam.
    dirt = square(source("fur_matted"))
    dirt = ImageEnhance.Color(dirt).enhance(0.82)
    dirt = ImageEnhance.Brightness(dirt).enhance(0.68)
    composite_decal(dirt, decal("grime_wall_decal_1"), (0, 0, TILE, TILE), 0.64)
    composite_decal(dirt, decal("blood_smear_decal_2"), (20, 115, 500, 405), 0.85, -8)
    damage_mask = soft_mask(dirt.size, (82, 42, TILE - 76, TILE - 55), 20)
    matted = Image.composite(dirt, coat, damage_mask)

    # Cool the silver-grey fur while protecting the existing caramel pixels.
    original_face = square(source("face"))
    red, green, _ = original_face.split()
    warm = ImageChops.subtract(red, green).point(lambda value: min(255, value * 4))
    warm = ImageChops.multiply(warm, soft_mask(original_face.size, (135, 175, 380, 465), 44))
    caramel_mask = Image.new("L", original_face.size)
    ImageDraw.Draw(caramel_mask).ellipse((145, 225, 367, 455), fill=218)
    caramel_mask = caramel_mask.filter(ImageFilter.GaussianBlur(32))
    warm = ImageChops.lighter(warm, caramel_mask)
    caramel = ImageOps.colorize(ImageOps.grayscale(original_face), "#35251b", "#c69a61")
    silver = ImageOps.colorize(ImageOps.grayscale(original_face), "#20262b", "#aeb6b8")
    silver = Image.blend(original_face, silver, 0.72)
    face = Image.composite(caramel, silver, warm)
    face = ImageEnhance.Brightness(face).enhance(0.76)
    face = Image.composite(ImageEnhance.Brightness(caramel).enhance(0.91), face, warm)
    # Match the rear skull tint where the two charts meet around the temples.
    mask = Image.new("L", face.size)
    ImageDraw.Draw(mask).ellipse((41, 41, TILE - 41, TILE - 41), fill=255)
    face = Image.composite(face, Image.new("RGB", face.size, (86, 91, 93)),
                           mask.filter(ImageFilter.GaussianBlur(21)))
    # Dried gore belongs around the mouth, not over the identifying forehead M.
    blood = soft_mask(face.size, (72, 330, 442, 510), 22)
    blood_layer = Image.new("RGB", face.size)
    composite_decal(blood_layer, decal("blood_smear_decal_2"), (55, 330, 457, 510), 1.0, 4)
    face = Image.composite(Image.blend(face, blood_layer, 0.84), face, blood)

    # Every colour/detail swatch is still derived from ChatGPT source pixels.
    point = Image.blend(ImageOps.colorize(ImageOps.grayscale(coat), "#171b1e", "#838d91"), coat, 0.10)
    details = source("details")
    half = details.width // 2
    nose = square(details.crop((5, 5, half - 5, half - 5)))
    ear = square(details.crop((half + 5, 5, details.width - 5, half - 5)))
    mouth = square(details.crop((5, half + 5, half - 5, details.height - 5)))
    tuft = square(details.crop((half, half, details.width, details.height)))
    alpha = ImageOps.grayscale(tuft).point(lambda value: max(0, min(255, (value - 10) * 3.4)))
    ear = Image.blend(ear, ImageOps.colorize(ImageOps.grayscale(ear), "#25282a", "#8a8580"), 0.66)
    mouth = ImageEnhance.Brightness(ImageEnhance.Color(mouth).enhance(1.16)).enhance(0.69)
    nose = ImageEnhance.Brightness(ImageEnhance.Color(nose).enhance(0.63)).enhance(0.75)
    # Keep the card edges transparent, including where the source tuft reaches
    # the crop boundary. The geometry overlaps at the feathered roots.
    alpha = ImageChops.multiply(alpha, soft_mask(tuft.size, (19, 28, TILE - 19, TILE - 26), 8))
    # Dilate naturally dark root tones into transparent strand edges.
    tuft_rgb = ImageEnhance.Color(tuft).enhance(0.62)
    tuft_rgb = ImageEnhance.Brightness(tuft_rgb).enhance(0.78)
    tuft_rgb = Image.composite(tuft_rgb, Image.new("RGB", tuft.size, (93, 86, 74)), alpha)
    tuft_rgb.putalpha(alpha)
    tuft = tuft_rgb

    skin = periodic(square(source("mangy_skin")))
    blood_fur = periodic(square(source("coagulated_fur")))
    wound = ImageEnhance.Brightness(mouth).enhance(0.73)
    composite_decal(wound, decal("rib_wound"), (0, 0, TILE, TILE))

    swatches = {
        "coat": coat, "matted": matted, "face": face, "point": point,
        "nose": nose, "ear": ear, "mouth": mouth,
        "skin": skin, "wound": wound, "blood_fur": blood_fur,
        "ivory": Image.blend(point, Image.new("RGB", point.size, (224, 202, 137)), 0.84),
    }
    atlas(swatches).save(TEXTURES / "coat_albedo.png", optimize=True)
    atlas(swatches, normal=True).save(TEXTURES / "coat_normal.png", optimize=True)
    coagulated_tuft = Image.blend(blood_fur, tuft.convert("RGB"), 0.17)
    coagulated_tuft.putalpha(alpha)
    cards = Image.new("RGBA", (2 * TILE, TILE))
    cards.paste(tuft, (0, 0))
    cards.paste(coagulated_tuft, (TILE, 0))
    cards.save(TEXTURES / "tuft_alpha.png", optimize=True)
    iris = ImageOps.colorize(ImageOps.grayscale(square(source("eye"), 256)), "#041326", "#3cbcff")
    iris = Image.blend(square(source("eye"), 256), iris, 0.86)
    iris.save(TEXTURES / "iris_albedo.png", optimize=True)


if __name__ == "__main__":
    main()
