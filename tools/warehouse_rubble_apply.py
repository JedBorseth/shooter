#!/usr/bin/env python3
"""Put the rebuilt rubble (tools/warehouse_rubble.py) into Warehouse.

    blender -b --python tools/warehouse_rubble.py
    godot --headless --path godot --import
    godot --headless --path godot --script ../tools/warehouse_rubble_meshes.gd
    python3 tools/warehouse_rubble_apply.py

The photo pass scattered its rubble as multimeshes (one per mesh of
rubble_scatter.gltf, the meshes copied into the scene). This points those
multimeshes at the rebuilt meshes in
assets/props/warehouse_photo/rubble_scatter_meshes/ and drops the old copies
and any material only they used. Running it again changes nothing.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCENE = ROOT / "godot/scenes/warehouse.tscn"
MESHES = "res://assets/props/warehouse_photo/rubble_scatter_meshes/"
# The old embedded mesh's name -> the rebuilt mesh's file.
SCATTER = {
    "rubble_scatter_Debris": "debris.tres",
    "rubble_scatter_Debris_001": "debris_001.tres",
    "rubble_scatter_Debris_004": "debris_004.tres",
    "rubble_scatter_Debris_008": "debris_008.tres",
    "rubble_scatter_Foil scrap": "foil_scrap.tres",
}


def blocks(text: str) -> list[str]:
    """The scene split into its bracketed sections (each with its body)."""
    return re.split(r"\n(?=\[)", text)


def main() -> None:
    text = SCENE.read_text()
    parts = blocks(text)
    replaced: dict[str, str] = {}
    keep = []
    for part in parts:
        m = re.match(r'\[sub_resource type="ArrayMesh" id="([^"]+)"\]\nresource_name = "([^"]+)"', part)
        if m and m.group(2) in SCATTER:
            replaced[m.group(1)] = SCATTER[m.group(2)]
            continue
        keep.append(part)
    if not replaced:
        print("rubble: scene already uses the rebuilt scatter meshes")
        return
    text = "\n".join(keep)
    # External references for the rebuilt meshes, after the last ext_resource.
    ext_ids = {}
    lines = []
    for name in sorted(set(replaced.values())):
        ext_id = "rubble_" + name.removesuffix(".tres")
        ext_ids[name] = ext_id
        lines.append(f'[ext_resource type="ArrayMesh" path="{MESHES}{name}" id="{ext_id}"]')
    last = list(re.finditer(r"^\[ext_resource [^\n]*\]$", text, re.M))[-1]
    text = text[: last.end()] + "\n" + "\n".join(lines) + text[last.end():]
    for sub_id, name in replaced.items():
        text = text.replace(f'mesh = SubResource("{sub_id}")', f'mesh = ExtResource("{ext_ids[name]}")')
    # Drop sub-resources nothing references any more (the old meshes' materials).
    while True:
        parts = blocks(text)
        dropped = False
        out = []
        for part in parts:
            m = re.match(r'\[sub_resource type="[^"]+" id="([^"]+)"\]', part)
            if m and f'SubResource("{m.group(1)}")' not in text:
                dropped = True
                continue
            out.append(part)
        text = "\n".join(out)
        if not dropped:
            break
    SCENE.write_text(text)
    print(f"rubble: {len(replaced)} scatter meshes replaced")


if __name__ == "__main__":
    main()
