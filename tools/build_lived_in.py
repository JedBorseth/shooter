"""Build the lived-in props: nets, creels, ropes, chairs, bottles, coats, a
stove, gulls, and the rest of what people leave where they used it. Runs
inside Blender:

    blender -b --python tools/build_lived_in.py [-- a b]
    blender -b --python tools/build_lived_in.py -- --preview kettle stool

The pieces are modelled in tools/lived_in/pieces_a.py and pieces_b.py from
boards, turned shapes, ropes and settled cloth (tools/lived_in/shapes.py), and
a few cut Poly Haven models, dressed in CC0 scans (looks.py, palette.py) and
this game's own prints (prints.py). A batch (`a`, `b`) is baked onto one 2K
atlas (bake.py), so a whole batch is one set of textures and one material;
ropes and nets repeat along two small sheets every batch shares (strips.py).

Writes godot/assets/props/harbour_life/ for the entries of
tools/prop_library.py with generator "build_lived_in". A batch is always built
whole, as its atlas is packed afresh; --preview builds the named pieces only,
small, into the folder $LIVED_IN_OUT, and --model only models them. Then import, run
`uv run tools/build_textures.py --fix-imports`, and
`python3 tools/prop_catalog.py --write`. Needs Blender 4.2+; about two minutes
a batch. Everything is seeded.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lived_in import bake, prints, strips  # noqa: E402


def main():
    args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    preview = args[:1] in (["--preview"], ["--model"])
    names = args[1:] if preview else []
    if os.environ.get("LIVED_IN_OUT"):
        bake.OUT = Path(os.environ["LIVED_IN_OUT"])
    prints.write()
    strips.write(bake.OUT)
    for batch in ("a", "b", "c") if preview or not args else args:
        module = __import__(f"lived_in.pieces_{batch}", fromlist=["fill"])
        bpy.ops.wm.read_factory_settings(use_empty=True)
        from lived_in import looks

        looks._made.clear()
        kit = bake.Kit(f"life_{batch}")
        module.fill(kit, (lambda n: n in names) if preview else (lambda n: True))
        if kit.pieces and args[:1] != ["--model"]:
            kit.bake(preview)
            kit.export()


main()
