"""Saffron's surface looks and the texture sets only Saffron uses, as plain
data (no dependencies: Blender's Python and the texture tool both import it).

LOOKS extends the shared table (tools/world_looks.py SLAMCITY_LOOKS) with the
town's plasters, stone, painted timber, tile, cloth, and foliage. A map
builder folds it into materials the way tools/build_slamcity_city.py does; the
looks whose material that code does not know (`special` of "cloth", "ground",
"plaster", "foliage", "decal", or "clear") get theirs from `special_material` below, so a builder's
`_material` needs only:

    text = saffron_looks.special_material(name)
    if text is not None:
        return text

Rules a builder must follow:

- `resolve` first asks `resolve_special(look)`; None means the shared code
  handles that look.
- Vertex colours: every piece of a Saffron model carries a list of RGBA, one
  per vertex, with the look's own colour (and roughness in alpha) and the
  baked dirt, dust, wear and occlusion already in it, so
  `acc.add(..., color or default)` is all it takes. The alpha of `cloth` and
  `leaf` is how far that vertex sways in the wind.
- SEE_THROUGH looks stay out of the shadow proxy.
- SHADOW_ONLY pieces go into the shadow proxy and nowhere else (the solid
  stand-ins that throw a palm's shadow).
"""

from __future__ import annotations

import world_looks as W

# Texture sets built by tools/saffron_textures.py: `source` is "ph" (Poly
# Haven) or "acg" (ambientCG). `grey` keeps brightness only, so a tint makes
# it any colour of paint; `mean` rebalances a colour scan to that average.
SETS: dict[str, dict] = {
    "saf_plaster": {"source": "ph", "asset": "yellow_plaster", "grey": True, "contrast": 1.15},
    "saf_stone": {"source": "ph", "asset": "beige_wall_002", "grey": True, "contrast": 1.0},
    "saf_ashlar": {"source": "ph", "asset": "sandstone_blocks_08", "mean": (0.70, 0.58, 0.42)},
    "saf_brick": {"source": "ph", "asset": "white_sandstone_bricks_03", "mean": (0.62, 0.47, 0.33)},
    "saf_fieldstone": {"source": "ph", "asset": "plaster_stone_wall_02", "mean": (0.60, 0.49, 0.37)},
    "saf_paving": {"source": "ph", "asset": "red_sandstone_pavement", "mean": (0.60, 0.51, 0.41)},
    "saf_sand": {"source": "ph", "asset": "sandy_gravel_02", "mean": (0.64, 0.52, 0.38)},
    "saf_wadi": {"source": "ph", "asset": "mud_cracked_dry_riverbed_002", "mean": (0.62, 0.52, 0.40)},
    "saf_rubble": {"source": "ph", "asset": "rubble", "mean": (0.58, 0.50, 0.41)},
    "saf_rooftile": {"source": "ph", "asset": "clay_roof_tiles_02", "mean": (0.56, 0.31, 0.19)},
    # Timber's grain runs up the picture; `saf_timber_h` is the same scan
    # turned, for beams and boards that lie flat.
    "saf_timber": {"source": "acg", "asset": "PaintedWood009C", "grey": True, "contrast": 1.25, "turn": True},
    "saf_timber_h": {"source": "acg", "asset": "PaintedWood009C", "grey": True, "contrast": 1.25},
    "saf_wicker": {"source": "acg", "asset": "Wicker007A", "grey": True, "contrast": 1.2},
    "saf_cloth": {"source": "ph", "asset": "rough_linen", "grey": True, "contrast": 0.8},
    # Drawn by tools/saffron_textures.py.
    "saf_zellige": {"generated": True},
    "saf_cementtile": {"generated": True},
    "saf_glaze": {"generated": True},
}

# Sets with no courses or grid may break up their tiling (world.gdshaderinc).
ANTI_TILE = {"saf_plaster": 0.7, "saf_stone": 0.6, "saf_sand": 0.8, "saf_wadi": 0.0, "saf_rubble": 0.5}
W.ANTI_TILE.update(ANTI_TILE)


def _t(set_, size, tint, **kw):
    return {"set": set_, "size": size, "tint": tint, **kw}


def _p(color, rough=0.6, metal=0):
    return {"color": color, "rough": rough, "metal": metal}


def _g(color, glow):
    return {"color": color, "glow": glow}


def _paint(color, rough=0.3):
    return {"special": "vpaint", "color": color, "rough": rough}


def _plaster(tint, rough=1.0):
    """Limewash over render over mud brick (shaders/world_plaster.gdshader):
    one material, the tint in the vertex colour, and the vertex wear says
    where the coats have come away."""
    return {**_t("saf_plaster", 3.0, tint, grime=0.25, normal=0.6, rough=rough), "special": "plaster"}


def _far(tint):
    return _t("saf_plaster", 3.0, tint, grime=0.25, normal=0.6)


def _timber(tint, **kw):
    return _t("saf_timber", 1.1, tint, grime=0.1, **kw)


def _ground(base, tint):
    return {"special": "ground", "base": base, "color": tint}


def _cloth(color, rough=0.9):
    return {"special": "cloth", "color": color, "rough": rough}


LOOKS: dict[str, dict] = {
    **W.SLAMCITY_LOOKS,
    # --- Walls. Limewash over rough plaster; one material, the tint in the
    # vertex colour. `_low` is the darker painted dado many of these walls have.
    "pl_ochre": _plaster((0.85, 0.63, 0.36)),
    "pl_saffron": _plaster((0.93, 0.64, 0.24)),
    "pl_terracotta": _plaster((0.75, 0.47, 0.33)),
    "pl_rose": _plaster((0.83, 0.62, 0.51)),
    "pl_sand": _plaster((0.86, 0.73, 0.54)),
    "pl_chalk": _plaster((0.90, 0.86, 0.77)),
    "pl_blue": _plaster((0.34, 0.54, 0.66)),
    "pl_indigo": _plaster((0.18, 0.30, 0.52)),
    "pl_mint": _plaster((0.56, 0.72, 0.62)),
    "pl_mud": _plaster((0.66, 0.50, 0.35)),
    "pl_grey": _plaster((0.66, 0.62, 0.56)),
    "pl_scorched": _plaster((0.20, 0.17, 0.15)),
    # The render coat and brick under fallen plaster.
    "render_coat": _t("saf_stone", 1.6, (0.66, 0.57, 0.46), grime=0.2),
    "brick_mud": _t("saf_brick", 1.7, (1.0, 0.96, 0.92), grime=0.2),
    "brick_burnt": _t("saf_brick", 1.7, (0.82, 0.58, 0.46), grime=0.2),
    "fieldstone": _t("saf_fieldstone", 2.2, (1.0, 0.97, 0.93), grime=0.2),
    # Cut stone.
    "ashlar": _t("saf_ashlar", 2.4, (1.06, 1.02, 0.96), grime=0.25),
    "ashlar_dark": _t("saf_ashlar", 2.4, (0.80, 0.74, 0.68), grime=0.25),
    "stone": _t("saf_stone", 1.6, (0.84, 0.72, 0.54), grime=0.2),
    "stone_pale": _t("saf_stone", 1.6, (0.90, 0.83, 0.70), grime=0.2, rough=1.25),
    "stone_rose": _t("saf_stone", 1.6, (0.78, 0.55, 0.42), grime=0.2),
    "stone_worn": _t("saf_stone", 1.6, (0.72, 0.62, 0.48), grime=0.2),
    # Tile.
    "zellige": _t("saf_zellige", 0.6, (1.0, 1.0, 1.0), grime=0.15),
    # Glazed tile in courses of 12 cm, any colour: domes, dados, counters.
    "glaze_teal": _t("saf_glaze", 1.0, (0.13, 0.50, 0.50), grime=0.2), "glaze_blue": _t("saf_glaze", 1.0, (0.10, 0.22, 0.46), grime=0.2),
    "glaze_white": _t("saf_glaze", 1.0, (0.90, 0.86, 0.77), grime=0.2), "glaze_green": _t("saf_glaze", 1.0, (0.16, 0.42, 0.30), grime=0.2),
    "cement_tile": _t("saf_cementtile", 0.8, (1.0, 0.98, 0.95), grime=0.0),
    "cement_tile_rose": _t("saf_cementtile", 0.8, (1.0, 0.84, 0.74), grime=0.0),
    "gl_teal": _p((0.07, 0.42, 0.44), 0.22), "gl_blue": _p((0.05, 0.16, 0.40), 0.22),
    "gl_white": _p((0.84, 0.80, 0.71), 0.25), "gl_saffron": _p((0.82, 0.50, 0.08), 0.25),
    "gl_green": _p((0.10, 0.32, 0.20), 0.25),
    # Ground.
    # Streets: the base set with sand blown over it (shaders/saffron_ground.gdshader).
    "flags": _ground("flags", (1.0, 0.98, 0.94)), "flags_dark": _ground("flags", (0.80, 0.77, 0.74)),
    "dust_ground": _t("saf_sand", 3.0, (1.0, 0.98, 0.95), grime=0.0),
    "wadi_bed": _t("saf_wadi", 4.0, (1.0, 0.98, 0.94), grime=0.0),
    "rubble_bed": _t("saf_rubble", 2.0, (1.0, 0.98, 0.94), grime=0.0),
    "tarmac_dusty": _ground("road", (1.0, 0.96, 0.90)), "asphalt_new": _ground("road", (0.72, 0.70, 0.67)),
    "roof_earth": _t("saf_sand", 3.0, (0.94, 0.90, 0.84), grime=0.0),
    "roof_tile": _t("saf_rooftile", 1.8, (1.0, 1.0, 1.0), grime=0.0),
    # --- Timber: one grain scan, painted or bare.
    "tb_turquoise": _timber((0.20, 0.52, 0.51)), "tb_blue": _timber((0.18, 0.31, 0.50)),
    "tb_deepblue": _timber((0.08, 0.17, 0.36)), "tb_green": _timber((0.20, 0.42, 0.31)),
    "tb_white": _timber((0.86, 0.83, 0.75)), "tb_red": _timber((0.52, 0.17, 0.12)),
    "tb_bare": _timber((0.60, 0.45, 0.31)), "tb_grey": _timber((0.56, 0.50, 0.42)),
    "tb_dark": _timber((0.34, 0.23, 0.15)), "tb_walnut": _timber((0.42, 0.26, 0.15), rough=0.75),
    "tb_pale": _timber((0.78, 0.62, 0.42)), "tb_char": _timber((0.10, 0.09, 0.08)),
    "tb_yellow": _timber((0.86, 0.60, 0.18)),
    # --- Metal. Painted steel is a dielectric (metal 0): see art-direction.md.
    "st_shutter": _t("painted_metal", 1.5, (0.62, 0.62, 0.58), metal=0.0, rough=0.9, grime=0.4),
    "st_shutter_blue": _t("painted_metal", 1.5, (0.24, 0.38, 0.49), metal=0.0, rough=0.9, grime=0.4),
    "st_shutter_green": _t("painted_metal", 1.5, (0.31, 0.43, 0.35), metal=0.0, rough=0.9, grime=0.4),
    "st_shutter_red": _t("painted_metal", 1.5, (0.52, 0.25, 0.18), metal=0.0, rough=0.9, grime=0.4),
    "st_iron": _t("painted_metal", 1.0, (0.15, 0.14, 0.13), metal=0.0, rough=0.95, grime=0.1),
    "st_ironrust": _t("painted_metal", 1.0, (0.42, 0.27, 0.18), metal=0.0, rough=1.0, grime=0.1),
    "st_grey": _t("painted_metal", 2.0, (0.52, 0.53, 0.51), metal=0.0, rough=0.9, grime=0.2),
    "st_white": _t("painted_metal", 2.0, (0.84, 0.82, 0.76), metal=0.0, rough=0.85, grime=0.25),
    "st_green": _t("painted_metal", 2.0, (0.20, 0.34, 0.26), metal=0.0, rough=0.85, grime=0.25),
    "st_blue": _t("painted_metal", 2.0, (0.16, 0.32, 0.50), metal=0.0, rough=0.85, grime=0.25),
    "st_yellow": _t("painted_metal", 2.0, (0.88, 0.62, 0.14), metal=0.0, rough=0.85, grime=0.25),
    "st_red": _t("painted_metal", 2.0, (0.62, 0.15, 0.10), metal=0.0, rough=0.85, grime=0.25),
    "burnt": _p((0.13, 0.105, 0.09), 0.88),
    "tin": _t("corrugated", 1.6, (0.62, 0.60, 0.56), metal=0.5, grime=0.1),
    "tin_rust": _t("corrugated", 1.6, (0.56, 0.38, 0.27), metal=0.0, rough=1.2, grime=0.1),
    "brass_bright": _p((0.80, 0.64, 0.31), 0.28, 1), "brass_old": _p((0.52, 0.41, 0.21), 0.42, 1),
    "copper": _p((0.72, 0.36, 0.20), 0.34, 1), "nail_iron": _p((0.20, 0.18, 0.16), 0.55),
    "galv": _p((0.58, 0.59, 0.58), 0.5), "alu": _p((0.74, 0.75, 0.75), 0.38, 1),
    # --- Vehicles.
    "vp_cream": _paint((0.80, 0.74, 0.60), 0.42), "vp_turq": _paint((0.12, 0.44, 0.46), 0.4),
    "vp_taxi": _paint((0.86, 0.56, 0.08), 0.38), "vp_white": _paint((0.80, 0.79, 0.74), 0.45),
    "vp_blue": _paint((0.12, 0.26, 0.46), 0.42), "vp_red": _paint((0.50, 0.12, 0.09), 0.42),
    "vp_green": _paint((0.22, 0.34, 0.24), 0.45), "vp_sand": _paint((0.66, 0.54, 0.38), 0.5),
    "vp_orange": _paint((0.76, 0.32, 0.08), 0.42), "vp_grey": _paint((0.42, 0.42, 0.41), 0.42),
    "v_glass": {"special": "clear", "color": (0.10, 0.13, 0.13), "alpha": 0.62},
    "v_dark": _p((0.045, 0.043, 0.04), 0.85), "v_trim": _p((0.06, 0.06, 0.06), 0.6),
    "v_seat": _p((0.24, 0.16, 0.11), 0.8), "v_seat_grey": _p((0.20, 0.20, 0.20), 0.85),
    "v_tyre": _p((0.045, 0.043, 0.041), 0.92), "v_rim": _p((0.50, 0.50, 0.49), 0.45),
    "v_chrome": _p((0.80, 0.80, 0.79), 0.2, 1), "v_lamp": _p((0.86, 0.86, 0.82), 0.12),
    "v_tail": _p((0.50, 0.03, 0.02), 0.15), "v_amber": _p((0.80, 0.36, 0.04), 0.15),
    "v_plate": _p((0.80, 0.78, 0.70), 0.5), "v_rubberbed": _p((0.10, 0.09, 0.085), 0.9),
    # --- Cloth: thin, two-sided, lit through (shaders/saffron_cloth.gdshader).
    "cl_red": _cloth((0.62, 0.13, 0.09)), "cl_saffron": _cloth((0.88, 0.52, 0.08)),
    "cl_white": _cloth((0.86, 0.81, 0.70)), "cl_sand": _cloth((0.70, 0.57, 0.39)),
    "cl_blue": _cloth((0.12, 0.27, 0.48)), "cl_teal": _cloth((0.09, 0.42, 0.43)),
    "cl_green": _cloth((0.18, 0.36, 0.22)), "cl_rust": _cloth((0.56, 0.27, 0.12)),
    "cl_plum": _cloth((0.36, 0.10, 0.18)), "cl_pink": _cloth((0.78, 0.38, 0.38)),
    "cl_black": _cloth((0.07, 0.065, 0.065)), "cl_grey": _cloth((0.35, 0.375, 0.39)),
    "cl_mat": _cloth((0.62, 0.48, 0.28)),
    "mirror": _p((0.80, 0.82, 0.81), 0.06, 1),
    # Solid soft goods in the world shader (cushions, sacks, bedding).
    "sack": _t("canvas", 0.6, (0.72, 0.58, 0.38), grime=0.0), "sack_pale": _t("canvas", 0.6, (0.84, 0.76, 0.60), grime=0.0),
    "sandbag": _t("canvas", 0.8, (0.66, 0.57, 0.42), grime=0.2),
    "cushion_red": _t("canvas", 0.6, (0.56, 0.14, 0.11), grime=0.0),
    "cushion_teal": _t("canvas", 0.6, (0.12, 0.38, 0.40), grime=0.0),
    "cushion_saffron": _t("canvas", 0.6, (0.84, 0.52, 0.14), grime=0.0),
    "bed_linen": _t("canvas", 0.8, (0.86, 0.83, 0.76), grime=0.0),
    "carpet_red": _t("canvas", 0.5, (0.22, 0.08, 0.065), rough=1.1, grime=0.0),
    "velvet_red": _t("canvas", 0.5, (0.42, 0.06, 0.06), rough=1.1, grime=0.0),
    "wicker": _t("saf_wicker", 0.35, (0.72, 0.52, 0.30), grime=0.0),
    "wicker_dark": _t("saf_wicker", 0.35, (0.46, 0.30, 0.17), grime=0.0),
    # --- Goods.
    "sp_saffron": _p((0.88, 0.42, 0.02), 0.95), "sp_turmeric": _p((0.86, 0.58, 0.05), 0.95),
    "sp_paprika": _p((0.58, 0.10, 0.03), 0.95), "sp_cumin": _p((0.42, 0.29, 0.14), 0.95),
    "sp_sumac": _p((0.36, 0.05, 0.08), 0.95), "sp_mint": _p((0.24, 0.34, 0.14), 0.95),
    "sp_salt": _p((0.86, 0.84, 0.79), 0.9), "sp_indigo": _p((0.07, 0.12, 0.42), 0.95),
    "fr_orange": _p((0.88, 0.38, 0.03), 0.5), "fr_lemon": _p((0.88, 0.72, 0.10), 0.5),
    "date_brown": _p((0.34, 0.19, 0.09), 0.95), "date_gold": _p((0.52, 0.33, 0.13), 0.95),
    "fr_date": _p((0.20, 0.09, 0.04), 0.4), "fr_melon": _p((0.24, 0.38, 0.13), 0.5),
    "fr_tomato": _p((0.68, 0.09, 0.04), 0.32), "fr_pomegranate": _p((0.54, 0.11, 0.10), 0.45),
    "fr_aubergine": _p((0.11, 0.04, 0.10), 0.25), "fr_green": _p((0.26, 0.44, 0.12), 0.5),
    "bread": _p((0.62, 0.43, 0.25), 0.95), "bread_dark": _p((0.44, 0.27, 0.14), 0.95),
    "clay": _t("saf_stone", 1.2, (0.74, 0.40, 0.25), grime=0.1), "clay_pale": _t("saf_stone", 1.2, (0.84, 0.62, 0.44), grime=0.1),
    "rope": _p((0.55, 0.43, 0.27), 0.95), "leather": _p((0.36, 0.19, 0.10), 0.6),
    "leather_dark": _p((0.15, 0.09, 0.06), 0.55), "plastic_blue": _p((0.10, 0.28, 0.58), 0.45),
    "plastic_red": _p((0.62, 0.10, 0.07), 0.45), "plastic_green": _p((0.12, 0.40, 0.22), 0.45),
    "plastic_white": _p((0.82, 0.81, 0.76), 0.4), "plastic_black": _p((0.05, 0.05, 0.05), 0.5),
    "cable_black": _p((0.035, 0.034, 0.033), 0.7), "ceramic": _p((0.86, 0.85, 0.80), 0.2),
    "insulator": _p((0.36, 0.17, 0.10), 0.25), "enamel": _p((0.80, 0.80, 0.76), 0.28),
    "paper": _p((0.80, 0.76, 0.66), 0.95), "card": _p((0.56, 0.42, 0.27), 0.95),
    "book_red": _p((0.40, 0.09, 0.07), 0.7), "book_green": _p((0.10, 0.25, 0.17), 0.7), "ledger": _p((0.10, 0.14, 0.24), 0.7),
    "ash": _p((0.24, 0.22, 0.20), 1.0), "char": _p((0.045, 0.04, 0.038), 0.95),
    "stain_rust": _p((0.36, 0.18, 0.08), 0.9), "stain_damp": _p((0.34, 0.27, 0.19), 0.9),
    # --- Plants (shaders/saffron_foliage.gdshader, textures/saffron/foliage.png).
    "leaf": {"special": "foliage"},
    "palm_bark": _t("saf_wicker", 0.5, (0.50, 0.38, 0.26), grime=0.1),
    "palm_boot": _p((0.42, 0.31, 0.19), 0.95), "bark_olive": _t("planks", 0.9, (0.62, 0.55, 0.46), grime=0.0),
    # --- Pictures: signs, posters, rugs (textures/saffron/atlas.png), UV-mapped.
    "decal": {"special": "decal"},
    # Rain and rust runs down walls: multiplies what is behind it by the vertex
    # colour (shaders/stain_mul.gdshader). Models keep it in their `detail`
    # part, which takes no lightmap and casts nothing.
    "stain": {"special": "stain"},
    # --- Lamps.
    "gl_lantern": _g((1.0, 0.66, 0.28), 5.0), "gl_bulb": _g((1.0, 0.80, 0.52), 7.0),
    "gl_tube": _g((0.86, 0.95, 1.0), 3.0), "gl_marquee": _g((1.0, 0.74, 0.36), 4.0),
    "gl_neonred": _g((1.0, 0.16, 0.08), 9.0), "gl_neonteal": _g((0.10, 0.90, 0.80), 7.0),
    "gl_ember": _g((1.0, 0.30, 0.06), 3.5), "gl_fire": _g((1.0, 0.45, 0.10), 9.0),
    "glass_red": {"special": "clear", "color": (0.70, 0.06, 0.04), "alpha": 0.7},
    "glass_shop": {"special": "clear", "color": (0.42, 0.50, 0.48), "alpha": 0.22},
    # The far town (seen from 60 m and more).
    "far_wall": _far((0.80, 0.66, 0.47)), "far_wall_pale": _far((0.88, 0.80, 0.66)),
    "far_wall_rose": _far((0.74, 0.52, 0.38)), "far_window": _p((0.10, 0.095, 0.09), 0.5),
    "far_hill": _t("saf_sand", 14.0, (0.86, 0.78, 0.68), grime=0.0),
    # In the shadow proxy only: never drawn.
    "shadow_only": _p((0.0, 0.0, 0.0), 1.0),
}

# A `_h` twin of every timber look, with its grain lying flat.
LOOKS.update({k + "_h": {**v, "set": "saf_timber_h"} for k, v in list(LOOKS.items()) if v.get("set") == "saf_timber"})

SEE_THROUGH = {"glow", "leaf"} | {k for k, v in LOOKS.items() if v.get("special") in (
    "glass", "clear", "chainlink", "leaves", "beacon", "foliage", "decal", "stain")}
SHADOW_ONLY = {"shadow_only"}

_TEX = "res://assets/textures/"


def special_material(name: str) -> str | None:
    """The .tres text of the materials only Saffron has, or None. All the cloth
    looks share `cloth` (see `resolve`); so do foliage and decals theirs."""
    if name == "cloth":
        return "\n".join([
            '[gd_resource type="ShaderMaterial" format=3]', "",
            '[ext_resource type="Shader" path="res://shaders/saffron_cloth.gdshader" id="1_shader"]',
            f'[ext_resource type="Texture2D" path="{_TEX}saf_cloth/albedo.jpg" id="2_albedo"]',
            f'[ext_resource type="Texture2D" path="{_TEX}saf_cloth/normal.jpg" id="3_normal"]', "", "[resource]",
            'shader = ExtResource("1_shader")', 'shader_parameter/albedo_tex = ExtResource("2_albedo")',
            'shader_parameter/normal_tex = ExtResource("3_normal")']) + "\n"
    if name.startswith("ground_"):
        base, size, gain = {"ground_road": ("asphalt", 4, 1.9), "ground_flags": ("saf_paving", 3, 1)}[name]
        files = (base + "/albedo", base + "/normal", base + "/orm", "saf_sand/albedo", "saf_sand/normal")
        names = ("albedo_tex", "normal_tex", "orm_tex", "sand_albedo", "sand_normal")
        return "\n".join([
            '[gd_resource type="ShaderMaterial" format=3]', "",
            '[ext_resource type="Shader" path="res://shaders/saffron_ground.gdshader" id="1_shader"]',
            *(f'[ext_resource type="Texture2D" path="{_TEX}{f}.jpg" id="{i}_tex"]' for i, f in enumerate(files, 2)), "", "[resource]",
            'shader = ExtResource("1_shader")', *(f'shader_parameter/{n} = ExtResource("{i}_tex")' for i, n in enumerate(names, 2)),
            f"shader_parameter/tile_size = {size}", f"shader_parameter/base_gain = {gain}"]) + "\n"
    if name == "plaster":
        files = ("saf_plaster/albedo", "saf_plaster/normal", "saf_plaster/orm", "saf_brick/albedo", "saf_brick/normal")
        names = ("albedo_tex", "normal_tex", "orm_tex", "brick_albedo", "brick_normal")
        return "\n".join([
            '[gd_resource type="ShaderMaterial" format=3]', "",
            '[ext_resource type="Shader" path="res://shaders/world_plaster.gdshader" id="1_shader"]',
            *(f'[ext_resource type="Texture2D" path="{_TEX}{f}.jpg" id="{i}_tex"]' for i, f in enumerate(files, 2)), "", "[resource]",
            'shader = ExtResource("1_shader")', *(f'shader_parameter/{n} = ExtResource("{i}_tex")' for i, n in enumerate(names, 2)),
            "shader_parameter/tile_size = 3", "shader_parameter/brick_size = 1.7", "shader_parameter/use_vertex_color = true",
            "shader_parameter/grime = 0.25", "shader_parameter/normal_strength = 0.6",
            f"shader_parameter/anti_tile = {ANTI_TILE['saf_plaster']}", "shader_parameter/specular = 0.16"]) + "\n"
    if name == "leaf":
        return "\n".join([
            '[gd_resource type="ShaderMaterial" format=3]', "",
            '[ext_resource type="Shader" path="res://shaders/saffron_foliage.gdshader" id="1_shader"]',
            f'[ext_resource type="Texture2D" path="{_TEX}saffron/foliage.png" id="2_tex"]', "", "[resource]",
            'shader = ExtResource("1_shader")', 'shader_parameter/albedo_tex = ExtResource("2_tex")']) + "\n"
    if name == "decal":
        return "\n".join([
            '[gd_resource type="StandardMaterial3D" format=3]', "",
            f'[ext_resource type="Texture2D" path="{_TEX}saffron/atlas.png" id="1_tex"]', "", "[resource]",
            "transparency = 2", "alpha_scissor_threshold = 0.5", "vertex_color_use_as_albedo = true",
            'albedo_texture = ExtResource("1_tex")', "roughness = 0.82", "metallic_specular = 0.35",
            "cull_mode = 2", "texture_filter = 5"]) + "\n"
    if name == "saf_paint":
        # Vehicle paint. The dust and road dirt are in the vertex colours, so
        # the shader's own stay low.
        return "\n".join([
            '[gd_resource type="ShaderMaterial" format=3]', "",
            '[ext_resource type="Shader" path="res://shaders/world.gdshader" id="1_shader"]', "", "[resource]",
            'shader = ExtResource("1_shader")', "shader_parameter/textured = false",
            "shader_parameter/use_vertex_color = true", "shader_parameter/vertex_roughness = true",
            "shader_parameter/metallic_scale = 0.2", "shader_parameter/specular = 0.6",
            "shader_parameter/variation = 0.05", "shader_parameter/wear = 0.3", "shader_parameter/grime = 0.12"]) + "\n"
    if name == "stain":
        return "\n".join([
            '[gd_resource type="ShaderMaterial" format=3]', "",
            '[ext_resource type="Shader" path="res://shaders/stain_mul.gdshader" id="1_shader"]', "", "[resource]",
            "render_priority = 1", 'shader = ExtResource("1_shader")']) + "\n"
    spec = LOOKS.get(name, {})
    if spec.get("special") == "clear":
        r, g, b = spec["color"]
        return "\n".join([
            '[gd_resource type="StandardMaterial3D" format=3]', "", "[resource]", "transparency = 1",
            f"albedo_color = Color({r:g}, {g:g}, {b:g}, {spec['alpha']:g})", "roughness = 0.08",
            "metallic_specular = 0.55"]) + "\n"
    return None


def linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def resolve_special(look: str):
    """(material name, vertex colour) for the looks that share one of
    `special_material`'s materials, or None. The colour's alpha is how far the
    vertex sways in the wind (0 fixed), so it is 0 unless a model says so."""
    spec = LOOKS.get(look, {})
    kind = spec.get("special")
    if kind == "cloth":
        return "cloth", tuple(linear(c) for c in spec["color"]) + (0.0,)
    if kind == "ground":
        return "ground_" + spec["base"], tuple(linear(c) for c in spec["color"]) + (0.5,)
    if kind == "plaster":
        return "plaster", tuple(linear(c) for c in spec["tint"]) + (spec["rough"] / 2,)
    if kind == "vpaint":
        return "saf_paint", tuple(linear(c) for c in spec["color"]) + (spec["rough"],)
    if kind == "foliage":
        return "leaf", (1.0, 1.0, 1.0, 0.0)
    if kind == "decal":
        return "decal", (1.0, 1.0, 1.0, 1.0)
    if kind == "stain":
        return "stain", (1.0, 1.0, 1.0, 1.0)
    return None
