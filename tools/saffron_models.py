"""Saffron's models."""
from __future__ import annotations

import saffron_arch  # noqa: F401
import saffron_houses  # noqa: F401

SAMPLES: dict[str, list[dict]] = {
    "arch": [{"kind": "horseshoe_pointed", "w": 2.0, "h": 2.9}, {"kind": "pointed", "w": 1.6, "h": 2.6, "stones": "plain", "seed": 1},
             {"kind": "round", "w": 1.8, "h": 2.4, "stones": "brick", "seed": 2, "look": "pl_blue"}, {"kind": "multifoil", "w": 2.4, "h": 3.0, "top": 3.9, "seed": 3, "tiles": True}],
    "window": [{"state": "ajar", "color": "tb_turquoise"}, {"kind": "horseshoe_pointed", "w": 0.9, "h": 1.6, "state": "closed", "color": "tb_blue", "seed": 1},
               {"state": "broken", "color": "tb_green", "seed": 2, "surround": "timber"}, {"state": "open", "style": "board", "color": "tb_deepblue", "surround": "band", "seed": 3},
               {"state": "none", "grille": "belly", "kind": "flat", "seed": 4, "surround": "tile"}, {"state": "open", "style": "panel", "grille": "lattice", "hood": True, "seed": 5}],
    "door": [{"style": "studded", "kind": "horseshoe_pointed", "w": 1.8, "h": 2.9, "color": "tb_turquoise"}, {"style": "panel", "color": "tb_blue", "seed": 1, "state": "ajar", "w": 1.5},
             {"style": "plank", "color": "tb_grey", "seed": 2, "surround": "timber", "state": "closed"}, {"style": "steel", "color": "st_green", "seed": 3, "surround": "band"},
             {"style": "studded", "state": "open", "w": 1.6, "h": 2.6, "surround": "tile", "seed": 4, "color": "tb_deepblue"}],
    "roll_shutter": [{"state": "closed"}, {"state": "half", "color": "st_shutter_blue", "seed": 1}, {"state": "bent", "color": "st_shutter_green", "seed": 2, "surround": "stone"}, {"state": "low", "seed": 3}],
    "shopfront": [{"color": "tb_turquoise"}, {"color": "tb_red", "state": "glazed", "door_at": "right", "seed": 1}],
    "mashrabiya": [{}, {"w": 1.5, "h": 2.5, "d": 0.7, "color": "tb_turquoise", "seed": 1}],
    "iron_balcony": [{}],
    "cornice": [{"dentils": True, "tiles": True}, {"profile": "cavetto", "seed": 1}, {"profile": "string", "seed": 2}],
    "parapet": [{"kind": "step"}, {"kind": "crenel", "seed": 1}, {"kind": "pierced", "seed": 2, "look": "pl_chalk"}, {"kind": "wave", "seed": 3}],
    "buttress": [{}], "vigas": [{}], "rain_spout": [{}, {"kind": "clay", "seed": 1}, {"kind": "stone", "seed": 2}],
    "brick_patch": [{}, {"under": "fieldstone", "w": 2.0, "seed": 1, "look": "pl_blue"}], "corner_strip": [{}, {"stones": "mixed", "seed": 1}],
    "stairs": [{}, {"tiles": True, "rise": 1.5, "run": 2.4, "seed": 1}], "tile_dado": [{}],
    "column": [{}, {"style": "twist", "seed": 1}, {"style": "octagon", "seed": 2, "rad": 0.2}],
    "arcade": [{}], "gate_portal": [{}], "tiled_dome": [{}], "clock_tower": [{}], "ruined_wall": [{}, {"under": "fieldstone", "look": "pl_blue", "seed": 1}], "rubble_pile": [{}],
    "wall_skin": [{"holes": [[1.0, 0.0, 1.4, 2.3]], "low": "pl_blue"}],
    "facade": [{"w": 9.0, "h": 7.0, "openings": [{"type": "shop", "x": -2.6, "y": 0, "w": 3.2, "h": 2.8}, {"type": "arch", "x": 1.4, "y": 0, "w": 2.0, "h": 2.9},
                {"type": "window", "x": -2.6, "y": 4.2, "w": 1.0, "h": 1.5}, {"type": "window", "x": 1.4, "y": 4.2, "w": 1.0, "h": 1.5, "state": "open", "kind": "horseshoe_pointed"}],
                "course": [3.3], "parapet": "step", "corners": "quoins", "stones": "mixed", "low": "pl_terracotta"}],
    "house_front": [{"seed": i, "w": 8.0 + i % 3} for i in range(6)],
    "town_house": [{"seed": 1}, {"seed": 2, "floors": 3, "w": 6, "d": 6}],
}


def write_catalogue(index):
    pass


def street(b, models):
    models["saf_arch"](b)
