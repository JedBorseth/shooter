#!/usr/bin/env python3
# /// script
# dependencies = ["pillow>=11", "numpy>=2"]
# ///
"""Finish generated Zombies assets from a JSON manifest of source PNGs.

Each entry has path (relative to the repo), source, prompt, and alpha.
Optionally specify a source crop as [left, top, right, bottom].
Run from the repository root with Pillow and NumPy installed.
"""

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageOps

from derive_normals import derive_normal

ROOT = Path("godot/assets/textures/zombies")
SHEET = Path("docs/media/zombies-generated-art.png")
MODEL = "OpenAI `gpt-image` via the built-in ChatGPT image_gen tool"
DATE = "2026-11-28"


def blend_horizontal_seam(image):
    """Feather the rows immediately above and below a centered seam."""
    midpoint = image.height // 2
    band = min(32, midpoint)
    upper = image.crop((0, midpoint - band, image.width, midpoint))
    lower = image.crop((0, midpoint, image.width, midpoint + band))
    lower_reversed = ImageOps.flip(lower)
    average = Image.blend(upper, lower_reversed, 0.5)
    mask = Image.new("L", (1, band))
    mask.putdata([round(index * 255 / (band - 1)) for index in range(band)])
    mask = mask.resize(upper.size, Image.Resampling.NEAREST)
    image.paste(Image.composite(average, upper, mask), (0, midpoint - band))
    image.paste(ImageOps.flip(Image.composite(average, lower_reversed, mask)), (0, midpoint))
    return image


def match_edges(image):
    """Offset the wrap seams to the center, blend, then undo the offset."""
    shift_x, shift_y = image.width // 2, image.height // 2
    shifted = ImageChops.offset(image, shift_x, shift_y)
    shifted = blend_horizontal_seam(shifted).transpose(Image.Transpose.TRANSPOSE)
    shifted = blend_horizontal_seam(shifted).transpose(Image.Transpose.TRANSPOSE)
    result = ImageChops.offset(shifted, -shift_x, -shift_y)
    pixels = np.asarray(result)
    if not np.array_equal(pixels[0], pixels[-1]) or not np.array_equal(pixels[:, 0], pixels[:, -1]):
        raise ValueError("The board texture has an edge discontinuity")
    return result

def dimensions(path):
    if path.name == "round_digits.png":
        return (2560, 256)
    if path.stem.endswith("_header"):
        return (1024, 256)
    if "ui" in path.parts or path.stem == "crate_duck":
        return (256, 256)
    return (1024, 1024)


def fit_alpha(image, target):
    alpha = image.getchannel("A")
    bounds = alpha.point(lambda value: 255 if value >= 8 else 0).getbbox()
    if bounds is None or alpha.getextrema()[0] > 0:
        raise ValueError("Expected an image with visible content and transparent background")
    image = image.crop(bounds)
    bounds = tuple(round(size * 0.88) for size in target)
    resized = ImageOps.contain(image, bounds, Image.Resampling.LANCZOS)
    result = Image.new("RGBA", target)
    result.paste(resized, tuple((size - length) // 2 for size, length in zip(target, resized.size)))
    return result



def pack_digits(image, size):
    """Place ten generated glyphs on a common baseline in fixed-width cells."""
    alpha = np.asarray(image.getchannel("A"))
    occupied = (alpha > 100).sum(axis=0) > 8
    runs = np.flatnonzero(np.diff(np.r_[False, occupied, False])).reshape(-1, 2)
    if len(runs) != 10:
        raise ValueError("Expected ten separate round digits")
    gaps = [(right + left) // 2 for right, left in zip(runs[:-1, 1], runs[1:, 0])]
    edges = [0, *gaps, image.width]
    result = Image.new("RGBA", size)
    cell = size[0] // 10
    for digit, (left, right) in enumerate(zip(edges, edges[1:])):
        glyph = image.crop((left, 0, right, image.height))
        glyph = ImageOps.contain(glyph, (cell, round(size[1] * 0.88)), Image.Resampling.LANCZOS)
        result.paste(glyph, (digit * cell + (cell - glyph.width) // 2,
                             (size[1] - glyph.height) // 2))
    return result


def finish(entry):
    path = Path(entry["path"])
    size = dimensions(path)
    with Image.open(entry["source"]) as source:
        image = source.convert("RGBA" if entry["alpha"] else "RGB")
    notes = []
    if "crop" in entry:
        image = image.crop(entry["crop"])
        notes.append(f"source crop {entry['crop']}")
    if path.name == "round_digits.png":
        result = pack_digits(image, size)
        notes.append("proportionally resized and packed the generated glyphs into ten equal 256-pixel cells")
    elif entry["alpha"]:
        result = fit_alpha(image, size)
        notes.append("cropped to visible alpha, proportionally resized and centered on transparent canvas")
    elif path.stem.endswith("_header") and "crop" in entry:
        result = image.resize(size, Image.Resampling.LANCZOS)
        notes.append("resized the isolated sign to the target aspect")
    else:
        result = ImageOps.fit(image, size, Image.Resampling.LANCZOS)
        notes.append("center crop to target aspect and Lanczos resize")
    if path.name == "barrier_boards_albedo.png":
        result = match_edges(result)
        notes.append("offset in Pillow, feathered 32-pixel strips, restored alignment and verified exact RGB edge equality")
    notes.append(f"exported {size[0]}×{size[1]} {result.mode} PNG")
    path.parent.mkdir(parents=True, exist_ok=True)
    result.save(path, optimize=True)
    with Image.open(path) as saved:
        if saved.size != size or saved.mode != result.mode:
            raise ValueError(f"Invalid PNG dimensions or mode for {path}")
        saved.verify()
    return path, ", ".join(notes)


def contact_sheet(paths):
    columns, cell_width, cell_height = 5, 248, 215
    rows = (len(paths) + columns - 1) // columns
    sheet = Image.new("RGB", (columns * cell_width, rows * cell_height), (24, 26, 28))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default(size=15)
    for index, path in enumerate(paths):
        row, column = divmod(index, columns)
        x, y = column * cell_width, row * cell_height
        with Image.open(path) as source:
            image = source.convert("RGBA")
        thumbnail = ImageOps.contain(image, (224, 164), Image.Resampling.LANCZOS)
        sheet.paste(thumbnail, (x + (cell_width - thumbnail.width) // 2,
                               y + (174 - thumbnail.height) // 2), thumbnail)
        if path.parent.name in ("perks", "powerups"):
            icon = image.resize((48, 48), Image.Resampling.LANCZOS)
            sheet.paste(icon, (x + cell_width - 52, y + 126), icon)
        draw.text((x + 10, y + 180), path.stem, fill="white", font=font)
    SHEET.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(SHEET, optimize=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text())
    records = []
    for entry in manifest:
        path, notes = finish(entry)
        records.append((path, notes, entry["prompt"]))
        if path.stem.endswith("_albedo"):
            normal = path.with_name(path.stem.replace("_albedo", "_normal") + ".png")
            with Image.open(path) as albedo:
                tile = path.stem == "barrier_boards_albedo"
                derive_normal(albedo, tile=tile).save(normal, optimize=True)
            edges = " with wrapped sampling" if tile else ""
            records.append((normal, f"Derived from `{path.name}` using smoothed luminance gradients"
                             f"{edges}, encoded as a 1024×1024 RGB OpenGL tangent-space normal.",
                             entry["prompt"]))

    contact_sheet([path for path, _, _ in records])
    with (ROOT / "PROMPTS.md").open("w", encoding="utf-8") as doc:
        doc.write("# Warehouse Zombies artwork prompts\n\n")
        doc.write(f"**Model** {MODEL}\n\n**Generation date** {DATE}\n\n")
        doc.write("The visual reference is Treyarch's Black Ops II and III Zombies presentation. "
                  "Bold symbols, colored vending signs, and green pickup highlights establish the "
                  "visual hierarchy. The emblems, chalk marks, signage, and material treatments "
                  "are original to Warehouse. [Black Ops III Zombies Chronicles]"
                  "(https://www.callofduty.com/zombieschronicles)\n\n")
        for path, notes, prompt in records:
            doc.write(f"## `{path}`\n\n")
            doc.write(f"**Post-processing** {notes}\n\n")
            doc.write(f"**Exact source prompt**\n\n```text\n{prompt}\n```\n\n")
        doc.write(f"## `{SHEET}`\n\n"
                  "Pillow assembled the finished PNGs above into one labeled grid. "
                  "The perk and power-up cells include actual-size 48 px previews. "
                  "Each image uses the model, date, and source prompt listed above.\n")


if __name__ == "__main__":
    main()
