"""Paint for the harbour: looks that are a harbour material times a colour.

They cost nothing extra: the colour goes in the vertex colour, so every tint of
a look draws with the look's one material, and the rust, bare brick or stains
that show through its paint keep their own colour. Name -> (look, colour), the
colour as linear albedo; `rough` scales the look's roughness.
"""

from __future__ import annotations


def _of(look, colour, mean=0.5, rough=1.0):
    """`colour` in linear albedo over a look whose own mean albedo is `mean`."""
    return {"special": "harbour", "of": look, "tint": tuple(c / mean for c in colour), "rough": rough}


TINTS: dict[str, dict] = {
    # Painted steel, over `steel_painted` (a white coat, rust under it).
    "paint_blue": _of("steel_painted", (0.030, 0.085, 0.165)),
    "paint_navy": _of("steel_painted", (0.018, 0.030, 0.060)),
    "paint_red": _of("steel_painted", (0.160, 0.018, 0.012)),
    "paint_oxide": _of("steel_painted", (0.092, 0.022, 0.014)),
    "paint_orange": _of("steel_painted", (0.230, 0.052, 0.010)),
    "paint_yellow": _of("steel_painted", (0.420, 0.225, 0.030)),
    "paint_green": _of("steel_painted", (0.030, 0.085, 0.050)),
    "paint_teal": _of("steel_painted", (0.030, 0.115, 0.110)),
    "paint_grey": _of("steel_painted", (0.170, 0.180, 0.185)),
    "paint_white": _of("steel_painted", (0.480, 0.480, 0.455)),
    "paint_cream": _of("steel_painted", (0.470, 0.400, 0.260)),
    "paint_black": _of("steel_painted", (0.020, 0.021, 0.023)),
    # Painted brick and render for the street's fronts.
    "brick_cream": _of("brick_painted", (0.275, 0.243, 0.178), 0.29),
    "brick_blue": _of("brick_painted", (0.135, 0.165, 0.182), 0.29),
    "brick_green": _of("brick_painted", (0.118, 0.145, 0.118), 0.29),
    "render_ochre": _of("render_white", (0.245, 0.178, 0.100), 0.29),
    "render_pink": _of("render_white", (0.250, 0.176, 0.150), 0.29),
    "render_grey": _of("render_white", (0.170, 0.172, 0.165), 0.29),
    # Painted joinery: smooth paint, chipped to a grey ground (the blue planks'
    # own look, timber_painted_blue, is for boarding).
    "timber_painted_green": _of("plaster_painted_light", (0.014, 0.050, 0.030), 0.42, 0.75),
    "timber_painted_white": _of("plaster_painted_light", (0.360, 0.350, 0.310), 0.42, 0.8),
    "timber_painted_red": _of("plaster_painted_light", (0.110, 0.014, 0.011), 0.42, 0.75),
    "timber_painted_black": _of("plaster_painted_light", (0.012, 0.012, 0.013), 0.42, 0.7),
    "timber_painted_navy": _of("plaster_painted_light", (0.016, 0.030, 0.055), 0.42, 0.75),
    "timber_painted_cream": _of("plaster_painted_light", (0.330, 0.280, 0.180), 0.42, 0.8),
    "timber_painted_grey": _of("plaster_painted_light", (0.110, 0.120, 0.120), 0.42, 0.8),
    # A bar's walls after eighty years of pipes.
    "plaster_smoked": _of("plaster_painted_light", (0.215, 0.168, 0.100), 0.42, 0.9),
    "timber_oxblood": _of("plaster_painted_light", (0.048, 0.012, 0.010), 0.42, 0.7),
    "timber_tarred": _of("timber_weathered", (0.020, 0.018, 0.016), 0.08),
}
