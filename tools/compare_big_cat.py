#!/usr/bin/env python3
# /// script
# dependencies = ["pillow>=11"]
# ///
"""Make a local Big Cat/owner-photo comparison; never writes into the repo.

    python3 tools/compare_big_cat.py --photo /path/to/private.jpg \
        --render /tmp/big_cat_renders/pass1/face.png \
        --out /tmp/big_cat_renders/pass1/private-comparison.png
"""

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--photo", type=Path, required=True)
    parser.add_argument("--render", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    canvas = Image.new("RGB", (1360, 884), "#172128")
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.load_default(size=26)
    draw.text((45, 17), "Owner's cat (private reference)", fill="#ecf0ee", font=font)
    draw.text((693, 17), "The Big Cat - undead boss", fill="#ecf0ee", font=font)
    for image_path, x in ((args.photo, 45), (args.render, 693)):
        with Image.open(image_path) as image:
            fitted = ImageOps.contain(image.convert("RGB"), (600, 798), Image.Resampling.LANCZOS)
            canvas.paste(fitted, (x + (600 - fitted.width) // 2, 64 + (798 - fitted.height) // 2))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(args.out, optimize=True)


if __name__ == "__main__":
    main()
