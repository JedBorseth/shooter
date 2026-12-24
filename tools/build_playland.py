#!/usr/bin/env python3
"""Build Playland: godot/assets/maps/playland/park.gltf, its materials, and godot/scenes/playland.tscn.

    uv run --with numpy --with shapely --with mapbox-earcut --with matplotlib tools/build_playland.py

The walks, buildings, and markers come from the approved plan, tools/map_blockout/playland_2026_12.py.
Each part of the park is a module of tools/playland/ (AREAS below); a part that fails is reported and
left out (name parts to build only those), so several people can work at once. `tools/playland_look.py` builds, imports, and takes
pictures in one go.
"""

from __future__ import annotations

import importlib
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from playland import scene  # noqa: E402
from playland.common import CLEAR, REPO, Point, area, buildings, kit, lamps, masses, outline, plan, props, unary_union  # noqa: E402

AREAS = ("ground", "gate", "court", "arcade", "comet", "workshop", "midway", "lakeside", "edges", "beyond")


def main() -> int:
    failed = []
    for name in ("ground", *sys.argv[1:]) if sys.argv[1:] else AREAS:
        try:
            importlib.import_module(f"playland.{name}").build()
        except Exception:
            traceback.print_exc()
            failed.append(name)
        kit.chunk = None
    out = REPO / "godot/assets/maps/playland/park.gltf"
    count = kit.write(out)
    scene.write_materials()
    taken = unary_union([*masses, *CLEAR]).buffer(0.7)
    free = area["open"].intersection(outline.buffer(-0.7)).difference(taken).difference(buildings.buffer(0.7))
    scene.write(kit.colliders, plan, free, props, lamps)
    print(f"{out.relative_to(REPO)}: {count} triangles, {len(kit.meshes)} surfaces, {len(kit.colliders)} collision hulls, "
          f"{len(props)} props" + (f"; LEFT OUT, see above: {', '.join(failed)}" if failed else ""))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
