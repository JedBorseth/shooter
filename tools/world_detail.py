"""What the world shader needs to know about each texture set, as plain data:
how strongly it takes the close-up detail normal on High (`detail`), and
whether its paint chips (`chips`, `metal_base`; tools/surface_recipes.py).

`surface_params` writes them into a material's text. The maps' and models'
materials are written by their Blender builds (tools/build_breakwater_city.py,
tools/build_models.py); run `build_textures.py --materials` after one to give
them these (tools/build_breakwater.py does, and CI fails when they are
missing: tools/test_build_textures.py). Kept apart from world_looks.py and the
builders, whose contents the mesh hashes cover. No dependencies, so Blender's Python can
import it.
"""

from __future__ import annotations

import re
from pathlib import Path

# How strongly each set takes the close-up detail normal on High
# (world.gdshaderinc's `detail`; 1 when not listed). Broad, rough surfaces
# (concrete, dirt, plaster, asphalt) take it fully; surfaces with their own
# strong relief or a smooth finish (brick courses, planks, paint, steel,
# tiles) take little or none, or they read as hammered foil.
DETAIL: dict[str, float] = {
    "asphalt": 1.0, "brick": 0.55, "brick_painted": 0.45, "brick_tan": 0.55, "canvas": 0.4,
    "cobble": 0.6, "concrete_cast": 0.8, "concrete_floor": 1.1, "concrete_panels": 1.0, "concrete_plain": 1.1, "concrete_smooth": 0.8,
    "concrete_stained": 1.1, "container": 0.25, "corrugated": 0.25, "dirt": 1.3, "gravel": 0.5,
    "metal_plates": 0.25, "painted_block": 0.7, "painted_metal": 0.25, "planks": 0.45, "plaster": 0.9, "rusty_paint": 0.6,
    "terrazzo": 0.3, "tiles_floor": 0.15, "tiles_green": 0.15, "tiles_subway": 0.1, "tread_plate": 0.0,
    "wood_floor": 0.3,
    # Playland's (tools/park_surfaces.py).
    "park_boards": 0.15, "park_brick": 0.4, "park_canvas": 0.2, "park_carpet": 0.0, "park_concrete": 0.7, "park_grass": 0.0,
    "park_herringbone": 0.5, "park_paint": 0.0, "park_pavers": 0.6, "park_planks": 0.3, "park_plaster": 0.6, "park_resin": 0.4,
    "park_roofing": 0.0, "park_sheet": 0.0, "park_tiles": 0.0,
}


def detail_for(texture_set: str | None) -> float:
    """The detail strength for a texture set (see DETAIL)."""
    return DETAIL.get(texture_set, 1.0) if texture_set else 1.0


# Sets whose ORM blue channel is a mask of where the paint has gone, not
# metalness (tools/surface_recipes.py). On steel a chip may be metal; under
# render and blockwork it is cement, and on Playland's brick the mortar.
CHIPPED = {"painted_metal", "container", "corrugated", "concrete_smooth", "painted_block", "park_brick"}
CEMENT = {"concrete_smooth", "painted_block", "park_brick"}

# Materials that take another set than their look names. (folder, material) ->
# (set, normal strength, or None to keep the look's).
SWAPS: dict[tuple[str, str], tuple[str, float | None]] = {
    # Breakwater's painted block walls (`block_white`, `block_sand`:
    # concrete_smooth at 3 m, normal 0.5) are blockwork, which had no scan when
    # the map's looks were written.
    ("breakwater", "concrete_smooth_1"): ("painted_block", 0.8),
    # The Testing Area models its own slabs, so a floor with joints in it drew
    # a second grid across them, and its cast blocks have no paint to chip.
    ("models", "range_slab"): ("concrete_plain", None),
    ("models", "concrete_smooth_0"): ("concrete_cast", None),
    ("world", "range_floor"): ("concrete_plain", None),
}

_SET = re.compile(r'path="res://assets/textures/([a-z_0-9]+)/albedo')


def _param(text: str, name: str, value: float | None) -> str:
    """Set a shader parameter in a material's text, or remove it (None)."""
    lines = [line for line in text.rstrip("\n").split("\n") if not line.startswith(f"shader_parameter/{name} =")]
    if value is not None:
        lines.append(f"shader_parameter/{name} = {value:g}")
    return "\n".join(lines) + "\n"


def surface_params(text: str, folder: str = "", material: str = "") -> str:
    """A world material's text with its texture set's parameters. Applying it
    twice changes nothing."""
    found = _SET.search(text)
    if found is None:
        return text
    name = found.group(1)
    if (folder, material) in SWAPS:
        name, normal = SWAPS[(folder, material)]
        text = text.replace(f"textures/{found.group(1)}/", f"textures/{name}/")
        if normal is not None:
            text = _param(text, "normal_strength", normal)
    if 'path="res://shaders/world' not in text:
        return text  # a shader of its own (range_floor.gdshader) has none of these
    strength = detail_for(name)
    text = _param(text, "detail", None if strength == 1.0 else strength)
    text = _param(text, "chips", 1.0 if name in CHIPPED else None)
    if name in CHIPPED:
        if name in CEMENT:
            text = _param(text, "metallic_scale", 0.0)
        else:
            metal = re.search(r"shader_parameter/metallic_scale = ([0-9.]+)", text)
            bare = metal is not None and float(metal.group(1)) >= 1.0
            text = _param(text, "metal_base", 1.0 if bare else None)
    return text


def apply_folder(folder: Path) -> int:
    """`surface_params` on every material in a folder; how many it changed."""
    changed = 0
    for path in sorted(folder.glob("*.tres")):
        text = path.read_text()
        new = surface_params(text, folder.name, path.stem)
        if new != text:
            path.write_text(new)
            changed += 1
    return changed
