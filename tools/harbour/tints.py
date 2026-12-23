"""Paint for the harbour: looks that are a harbour material times a colour.

They cost nothing extra: the colour goes in the vertex colour, so every tint of
a look draws with the look's one material, and the rust, bare brick or stains
that show through its paint keep their own colour. Name -> (look, colour), the
colour as linear albedo; `rough` scales the look's roughness.
"""

from __future__ import annotations


def _of(look, colour, mean=0.5, rough=1.0):
    """`colour` in linear albedo over a look whose own mean albedo is `mean`. A
    channel over `mean` is cut off there, which turns a warm colour green."""
    return {"special": "harbour", "of": look, "tint": tuple(c / mean for c in colour), "rough": rough}


TINTS: dict[str, dict] = {
    # Painted steel, over `steel_painted` (a white coat, rust under it).
    "paint_blue": _of("steel_painted", (0.020, 0.110, 0.290)),
    "paint_navy": _of("steel_painted", (0.012, 0.034, 0.090)),
    "paint_red": _of("steel_painted", (0.260, 0.020, 0.013)),
    "paint_oxide": _of("steel_painted", (0.160, 0.030, 0.018)),
    "paint_orange": _of("steel_painted", (0.420, 0.085, 0.010)),
    "paint_yellow": _of("steel_painted", (0.560, 0.290, 0.022)),
    "paint_crane": _of("steel_painted", (0.400, 0.200, 0.020)),
    "paint_green": _of("steel_painted", (0.016, 0.130, 0.062)),
    "paint_teal": _of("steel_painted", (0.016, 0.170, 0.165)),
    "paint_grey": _of("steel_painted", (0.170, 0.180, 0.185)),
    "paint_white": _of("steel_painted", (0.480, 0.480, 0.455)),
    "paint_cream": _of("steel_painted", (0.520, 0.420, 0.230)),
    "paint_black": _of("steel_painted", (0.020, 0.021, 0.023)),
    # Painted brick and render for the street's fronts.
    "brick_cream": _of("brick_painted", (0.360, 0.243, 0.140), 0.29),
    "brick_blue": _of("brick_painted", (0.075, 0.150, 0.225), 0.29),
    "brick_green": _of("brick_painted", (0.075, 0.150, 0.095), 0.29),
    "brick_ochre": _of("brick_painted", (0.270, 0.158, 0.055), 0.29),
    "brick_teal": _of("brick_painted", (0.050, 0.112, 0.106), 0.29),
    "render_ochre": _of("render_white", (0.340, 0.190, 0.060), 0.29),
    "render_pink": _of("render_white", (0.330, 0.150, 0.105), 0.29),
    "render_cream": _of("render_white", (0.290, 0.212, 0.140), 0.29),
    "render_sea": _of("render_white", (0.095, 0.170, 0.190), 0.29),
    "render_grey": _of("render_white", (0.170, 0.172, 0.165), 0.29),
    # Clay pantiles, for the town on the hill.
    "roof_pantile": _of("roof_slate", (0.150, 0.048, 0.026), 0.10),
    "roof_pantile_x": _of("roof_slate_x", (0.150, 0.048, 0.026), 0.10),
    # Painted joinery: smooth paint, chipped to a grey ground (the blue planks'
    # own look, timber_painted_blue, is for boarding).
    "timber_painted_green": _of("plaster_painted_light", (0.010, 0.080, 0.042), 0.42, 0.75),
    "timber_painted_white": _of("plaster_painted_light", (0.360, 0.350, 0.310), 0.42, 0.8),
    "timber_painted_red": _of("plaster_painted_light", (0.190, 0.016, 0.011), 0.42, 0.75),
    "timber_painted_black": _of("plaster_painted_light", (0.012, 0.012, 0.013), 0.42, 0.7),
    "timber_painted_navy": _of("plaster_painted_light", (0.012, 0.036, 0.085), 0.42, 0.75),
    "timber_painted_cream": _of("plaster_painted_light", (0.330, 0.280, 0.180), 0.42, 0.8),
    "timber_painted_grey": _of("plaster_painted_light", (0.110, 0.120, 0.120), 0.42, 0.8),
    # Marking paint on the ground (ground.py): chalky, flattened by wheels.
    "marking_white": _of("plaster_painted_light", (0.330, 0.320, 0.290), 0.42, 0.9),
    "marking_yellow": _of("plaster_painted_light", (0.400, 0.215, 0.022), 0.42, 0.9),
    # A bar's walls after eighty years of pipes.
    "plaster_smoked": _of("plaster_painted_light", (0.215, 0.168, 0.100), 0.42, 0.9),
    "timber_oxblood": _of("plaster_painted_light", (0.048, 0.012, 0.010), 0.42, 0.7),
    # Boards under cover, never painted.
    "boards_bare": _of("timber_weathered", (0.190, 0.130, 0.078), 0.08),
    "timber_tarred": _of("timber_weathered", (0.020, 0.018, 0.016), 0.08),
    "timber_weedy": _of("timber_weathered", (0.022, 0.034, 0.012), 0.08, 0.6),
}
