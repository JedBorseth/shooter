"""Playland's planting, as entries of the prop library (tools/build_park_plants.py grows them)."""

from __future__ import annotations

from prop_library import PROPS, Prop

_GROUND = "Origin on the ground in its middle, any way round."


def _plant(asset, tris, *tags, joins=_GROUND):
    return Prop(asset, tris=tris, tags=("park", "plant", *tags), kit="park_plants", origin="joint", joins=joins, generator="build_park_plants")


PLANTS = {
    "park_tree_round": _plant("LeafSet014", 4000, "tree", "ground"),
    "park_tree_tall": _plant("LeafSet010", 4500, "tree", "ground"),
    "park_tree_blossom": _plant("LeafSet014", 4000, "tree", "ground"),
    "topiary_ball": _plant("LeafSet014", 1800, "ground"),
    "topiary_cone": _plant("LeafSet014", 2200, "ground"),
    "hedge_clipped": _plant("LeafSet014", 2200, "ground", joins="1.5 m along x, 0.5 m deep, 0.8 m tall; repeats every 1.45 m."),
    "shrub_round": _plant("LeafSet014", 1400, "ground"),
    **{f"bedding_{c}": _plant("LeafSet014", 900, "ground") for c in ("red", "yellow", "pink", "purple", "white", "orange")},
}
PROPS.update(PLANTS)
