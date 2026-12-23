#!/usr/bin/env python3
"""Grade a picture of a map into the menus' backdrop (`backdrop` in
godot/scripts/maps.gd), godot/assets/ui/title_backdrop.jpg for Breakwater: the title page, Join Server, the soldier's
set (`ui/hero_stage.gd`), and the winners' line-up (`net/lineup_stage.gd`).

    # From the repository, with a GPU and a display:
    CAPTURE_VIEWS="title:-12.5,1.6,-10,-1.7,0.1" CAPTURE_NAMES=title \\
      CAPTURE_ONLY=breakwater CAPTURE_PRESET=high CAPTURE_DIR=/tmp/title \\
      godot --path godot --resolution 1600x900 --audio-driver Dummy \\
      --script res://tests/capture_maps.gd
    python3 tools/build_title_backdrop.py /tmp/title/breakwater_high_title.png
    # Another map, into title_backdrop_<map>.jpg:
    python3 tools/build_title_backdrop.py /tmp/title/saffron_high_title.png saffron

The picture is thrown a little out of focus, as a lens on the soldier would
throw it, and darkened toward the left and the edges, where the menu is.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

OUT = Path(__file__).resolve().parent.parent / "godot/assets/ui"
SIZE = (1920, 1080)
FOCUS = 2.4
LIGHT = 1.0
COOL = (0.93, 0.99, 1.06)
WARM = (1.05, 1.0, 0.92)
RICH = 1.35


def grade(picture: Image.Image, cast=COOL) -> Image.Image:
    picture = picture.convert("RGB")
    wide = SIZE[0] / SIZE[1]
    w, h = picture.size
    cw, ch = min(w, h * wide), min(h, w / wide)
    box = ((w - cw) / 2, (h - ch) / 2, (w + cw) / 2, (h + ch) / 2)
    picture = picture.resize(SIZE, Image.LANCZOS, box=box).filter(ImageFilter.GaussianBlur(FOCUS))
    c = (np.asarray(picture, np.float32) / 255.0) ** 2.2
    x = np.linspace(0, 1, SIZE[0], dtype=np.float32)[None, :]
    y = np.linspace(0, 1, SIZE[1], dtype=np.float32)[:, None]
    left = 0.3 + 0.7 * np.clip((x - 0.05) / 0.45, 0, 1) ** 1.3
    edge = 1.0 - 0.55 * np.clip(np.hypot((x - 0.6) / 0.75, (y - 0.42) / 0.75), 0, 1) ** 2.2
    c = c * (left * edge * LIGHT)[..., None] * np.array(cast, np.float32)
    grey = c.mean(-1, keepdims=True)
    c = np.clip(grey + (c - grey) * RICH, 0, None)
    # Deepen the shadows: the soldier in front is lit, the harbour is not.
    c = c * (0.55 + 0.45 * np.clip(grey / 0.2, 0, 1))
    return Image.fromarray((np.clip(c, 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8))


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        raise SystemExit(__doc__)
    name = sys.argv[2] if len(sys.argv) == 3 else "breakwater"
    out = OUT / ("title_backdrop.jpg" if name == "breakwater" else f"title_backdrop_{name}.jpg")
    grade(Image.open(sys.argv[1]), WARM if name == "saffron" else COOL).save(out, quality=90, subsampling=0)
    print(out)
