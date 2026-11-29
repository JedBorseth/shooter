#!/usr/bin/env python3
"""Dead, fire-dried versions of the Field's CC0 foliage textures for Warehouse
Zombies (godot/scripts/warehouse_apocalypse.gd swaps them in).

Multiplying the green Poly Haven leaves by a brown tint left them near black at
night. These keep each photo's own veins, holes and alpha, and remap its
brightness onto a dry tan ramp, the colour of weeds killed by heat and drought.

    python3 tools/warehouse_dead_foliage.py   (needs ImageMagick's `convert`)
"""

from pathlib import Path
import subprocess

TEXTURES = Path(__file__).resolve().parent.parent / "godot/assets/props/warehouse_field/textures"
# Shadow and highlight of the ramp (sRGB): scorched stem to bleached leaf.
DARK, LIGHT = "rgb(38,30,22)", "rgb(176,148,112)"


def main() -> None:
    for name in ("weed_plant_02", "grass_medium_01"):
        src = TEXTURES / f"{name}_diff-{name}_alpha_cutout.png"
        out = TEXTURES / f"{name}_dead.png"
        subprocess.run(
            ["convert", str(src), "(", "+clone", "-alpha", "off", "-colorspace", "gray",
             "-level", "5%,85%", "+level-colors", f"{DARK},{LIGHT}", ")",
             "+swap", "-compose", "CopyOpacity", "-composite", str(out)],
            check=True,
        )
        print("wrote", out)


if __name__ == "__main__":
    main()
