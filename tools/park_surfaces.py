"""Playland's texture sets, for tools/build_textures.py: recipes in the form of
surface_recipes.py, for surfaces that take their whole colour from the mesh.

So every albedo here is pale and nearly without colour, to be multiplied: fresh,
clean and well kept, since the park was open an hour ago. Wear is faint and
broad; what makes a surface read is its joints, grain, and relief. On
`park_brick` the ORM's blue channel marks the mortar, which stays pale whatever
colour the bricks take (world_detail.CHIPPED).

Scans: ambientCG and Poly Haven, all CC0 (godot/assets/CREDITS.md). Paint,
tiles, shingles, and clapboard are drawn here.
"""

from __future__ import annotations

import numpy as np

from surface_recipes import Canvas, detail_of, grey, mix, rgb, step


def _white(tone: np.ndarray, warmth: np.ndarray | None = None) -> np.ndarray:
    """A brightness as a colour; `warmth` (about 0) tips it to yellow or blue."""
    out = np.repeat(tone[..., None], 3, 2)
    if warmth is not None:
        out = out * (1 + warmth[..., None] * np.array([0.02, 0.0, -0.05], np.float32))
    return out


def _hue(c: Canvas, asset: str, keep: float, repeat: int = 1) -> np.ndarray:
    """A scan's own shifts of colour about its mean, `keep` of them left."""
    a = c.load(asset, "color", repeat)
    tint = a / np.maximum(grey(a), 0.02)[..., None]
    return 1 + (tint / tint.reshape(-1, 3).mean(0) - 1) * keep


def pavers(c: Canvas) -> dict:
    """Hexagonal concrete pavers, about 20 cm, swept joints."""
    lum = grey(c.load("hexagonal_concrete_paving", "color"))
    fine = detail_of(c, lum, 260)
    return {"color": _white(np.clip(fine, 0.3, 1.2) ** 0.8, c.noise(5, 201, 3) - 0.5),
            "slope": c.slope("hexagonal_concrete_paving"), "ao": c.load("hexagonal_concrete_paving", "ao"),
            "rough": c.load("hexagonal_concrete_paving", "rough")}


def herringbone(c: Canvas) -> dict:
    """Clay block paving laid in a herringbone, each block its own shade."""
    lum = grey(c.load("herringbone_pavement_03", "color"))
    fine = detail_of(c, lum, 200)
    return {"color": _white(np.clip(fine, 0.35, 1.3) ** 0.85), "slope": c.slope("herringbone_pavement_03"),
            "ao": c.load("herringbone_pavement_03", "ao"), "rough": c.load("herringbone_pavement_03", "rough")}


def resin(c: Canvas) -> dict:
    """Resin-bound paving: fine rounded grit, all one colour, no joints."""
    fine = np.clip(detail_of(c, grey(c.load("granular_concrete", "color")), 24), 0.55, 1.35)
    broad = c.noise(4, 211, 4) - 0.5
    return {"color": _white(fine**0.55 * (1 + broad * 0.05), broad * 0.4),
            "slope": c.slope("granular_concrete") * 0.8, "ao": c.load("granular_concrete", "ao"),
            "rough": 0.8 + (1 - fine) * 0.15}


def asphalt(c: Canvas) -> dict:
    """New asphalt: open stone, dark binder between."""
    fine = np.clip(detail_of(c, grey(c.load("asphalt_track", "color")), 24), 0.45, 1.7)
    broad = c.noise(4, 221, 4) - 0.5
    return {"color": _white(fine**0.7 * (1 + broad * 0.07)), "slope": c.slope("asphalt_track"),
            "ao": c.load("asphalt_track", "ao"), "rough": 0.84 + (1 - fine) * 0.1}


def concrete(c: Canvas) -> dict:
    """Trowelled concrete, sealed: faint clouds and pores."""
    lum = grey(c.load("concrete_floor_worn_001", "color"))
    cloud = np.clip(detail_of(c, lum, 160), 0.7, 1.2)
    pore = step(0.55, 0.3, detail_of(c, grey(c.load("gravel_concrete_03", "color", 2)), 12)) * 0.12
    return {"color": _white(cloud**0.4 * (1 - pore), c.noise(4, 231, 3) - 0.5), "slope": c.slope("concrete_floor_worn_001") * 0.6,
            "ao": c.load("concrete_floor_worn_001", "ao"), "rough": 0.72 + (1 - cloud) * 0.3}


def plaster(c: Canvas) -> dict:
    """Painted exterior render with a fine sand texture."""
    fine = np.clip(detail_of(c, grey(c.load("white_stucco", "color")), 60), 0.8, 1.1)
    rain = step(0.55, 1.0, c.noise(5, 241, 4, (7, 1))) * 0.03
    return {"color": _white(fine * (1 - rain) * (1 + (c.noise(4, 242, 3) - 0.5) * 0.03)), "slope": c.slope("white_stucco") * 1.1,
            "ao": c.load("white_stucco", "ao"), "rough": 0.78 + rain}


def brick(c: Canvas) -> dict:
    """Clean facing brick with pale mortar. Eight courses to 600 mm at a 2.4 m tile."""
    v, u = np.meshgrid(*(np.arange(c.size, dtype=np.float32) / c.size,) * 2, indexing="ij")
    rows, across = 32, 11
    wave = (c.noise(40, 252, 2) - 0.5) * 0.0009
    y = (v + wave) * rows
    row = np.floor(y).astype(int) % rows
    x = (u + wave) * across + 0.5 * (row % 2)
    col = np.floor(x).astype(int) % across
    # Distance to the block's edge, in metres.
    edge = np.minimum(np.minimum(x % 1, 1 - x % 1) * 2.4 / across, np.minimum(y % 1, 1 - y % 1) * 2.4 / rows)
    face = step(0.0045, 0.0085, edge)
    rng = np.random.default_rng(251)
    shade, warm = rng.normal(1, 0.085, (rows, across)), rng.uniform(-0.3, 1.2, (rows, across))
    burnt = rng.random((rows, across)) < 0.07
    shade = np.where(burnt, 0.82, np.clip(shade, 0.8, 1.14)).astype(np.float32)
    scan = np.clip(detail_of(c, grey(c.load("rough_plasterbrick_05", "color", 2)), 14), 0.7, 1.25)
    tone = shade[row, col] * scan**0.6
    color = mix(rgb(222, 214, 200) * (scan**0.5)[..., None], _white(tone, warm[row, col].astype(np.float32)), face)
    height = step(0.004, 0.012, edge) + (scan - 1) * 0.35
    return {"color": color, "slope": c.bump(height, 4.0), "ao": 0.72 + 0.28 * step(0.0, 0.016, edge),
            "rough": 0.8 + (1 - face) * 0.1, "bare": 1 - face}


def boards(c: Canvas) -> dict:
    """Painted clapboard: 15 cm boards lapped one over the next, at a 2.4 m tile."""
    rows = 16
    v = np.arange(c.size, dtype=np.float32)[:, None] / c.size * rows
    y = np.broadcast_to(v % 1, (c.size, c.size))            # 0 at a board's top, under the lap; 1 at its butt
    row = np.floor(np.broadcast_to(v, y.shape)).astype(int) % rows
    u = np.broadcast_to(np.arange(c.size, dtype=np.float32)[None, :] / c.size, y.shape)
    rng = np.random.default_rng(261)
    joint = np.abs((u - rng.random(rows).astype(np.float32)[row] + 0.5) % 1 - 0.5) * 2.4
    gap = step(0.0035, 0.001, joint)
    grain = np.clip(detail_of(c, grey(c.load("hinoki_planks", "color", 2)), 9), 0.8, 1.15)
    shadow = step(0.16, 0.0, y) * 0.34 + step(0.03, 0.0, y) * 0.35
    lip = step(0.97, 1.0, y) * 0.06
    tone = (1 + rng.normal(0, 0.012, rows).astype(np.float32)[row]) * grain**0.22 * (1 - shadow) * (1 - gap * 0.5) * (1 + lip)
    height = y * 1.0 + (grain - 1) * 0.1
    slope = c.bump(height, 1.0)
    slope[..., 1] = np.clip(slope[..., 1], -0.9, 0.12) * 0.9
    return {"color": _white(tone), "slope": slope, "ao": 1 - shadow * 0.8, "rough": 0.5 + (1 - grain) * 0.3}


def sheet(c: Canvas) -> dict:
    """Painted box-profile sheet, new: ribs and rows of fixings."""
    scan = "box_profile_metal_sheet"
    marks = np.clip(detail_of(c, grey(c.load(scan, "color")), 40), 0.75, 1.2)
    n = c.slope(scan)
    height = -np.cumsum(np.clip(n[..., 0], -3, 3).mean(0))
    height = height - np.linspace(height[0], height[-1], c.size)
    height = (height - height.min()) / max(float(np.ptp(height)), 1e-6)
    across = np.tile(height.astype(np.float32), (c.size, 1))
    return {"color": _white(marks**0.6 * mix(0.8, 1.0, across)), "slope": n, "ao": mix(0.6, 1.0, across),
            "rough": 0.42 + (c.noise(5, 271, 3) - 0.5) * 0.08}


def roofing(c: Canvas) -> dict:
    """Painted metal diamond shingles, 30 cm corner to corner at a 2.4 m tile. A
    diamond has no grain, so it reads right whichever way a roof falls."""
    n = 8
    t = np.arange(c.size, dtype=np.float32) / c.size * n
    p, q = t[None, :] + t[:, None], t[None, :] - t[:, None]
    a, b = p % 1, q % 1
    i, j = np.floor(p).astype(int) % n, np.floor(q).astype(int) % n
    shade = np.random.default_rng(281).normal(1, 0.035, (n, n)).astype(np.float32)[i, j]
    edge = np.minimum(np.minimum(a, 1 - a), np.minimum(b, 1 - b))
    lap = step(0.055, 0.0, np.minimum(a, 1 - b))            # the upper shingles' shadow on this one's upper edges
    fold = step(0.0, 0.03, edge) * step(0.09, 0.05, edge)
    tone = shade * (1 - lap * 0.5) * (1 + fold * 0.05)
    height = step(0.0, 0.05, edge) * 0.6 + fold * 0.25 + (c.noise(20, 282, 2) - 0.5) * 0.12
    return {"color": _white(tone), "slope": c.bump(height, 5.0), "ao": 1 - lap * 0.5, "rough": 0.42 + (c.noise(6, 283, 3) - 0.5) * 0.1}


def paint(c: Canvas) -> dict:
    """Gloss paint on steel or fibreglass: a faint orange peel, a few smudges."""
    peel = c.noise(110, 291, 2)
    smudge = step(0.6, 1.0, c.noise(5, 292, 4))
    return {"color": _white(1 - smudge * 0.01), "slope": c.bump(c.blur(peel, 3), 0.5),
            "ao": np.ones((c.size, c.size), np.float32), "rough": 0.3 + smudge * 0.05}


def planks(c: Canvas) -> dict:
    """Clean oiled decking: 13 boards to a 1.9 m tile, with open joints."""
    lum = grey(c.load("hinoki_planks", "color"))
    fine = np.clip(detail_of(c, lum, 120), 0.3, 1.25)
    # The scan's boards touch: open the joints between them.
    line = lum.mean(1)
    dark = np.clip((np.convolve(np.r_[line[-20:], line, line[:20]], np.ones(41) / 41, "valid") - line) * 9, 0, 1)
    gap = np.clip(c.blur(np.repeat(dark[:, None], c.size, 1).astype(np.float32), 2) * 1.6, 0, 1)
    row = np.cumsum((gap[:, 0] > 0.35) & (np.roll(gap[:, 0], 1) <= 0.35))
    shade = np.random.default_rng(301).normal(1, 0.035, int(row.max()) + 1).astype(np.float32)[row][:, None]
    return {"color": _white(fine**0.8 * shade * (1 - gap * 0.62)) * _hue(c, "hinoki_planks", 0.35),
            "slope": c.slope("hinoki_planks") * 1.2 + c.bump(-gap, 2.5), "ao": 1 - gap * 0.55, "rough": 0.68 + (1 - fine) * 0.25}


def canvas(c: Canvas) -> dict:
    """Awning cloth: a close weave with soft folds."""
    fine = np.clip(detail_of(c, grey(c.load("rough_linen", "color", 2)), 20), 0.7, 1.25)
    return {"color": _white(fine**0.6), "slope": c.slope("rough_linen", 2) * 0.8 + c.bump(c.noise(5, 311, 3), 5.0),
            "ao": c.load("rough_linen", "ao", 2), "rough": 0.86 + (1 - fine) * 0.1}


def carpet(c: Canvas) -> dict:
    """Short loop pile, clean."""
    fine = np.clip(detail_of(c, grey(c.load("dirty_carpet", "color", 2)), 10), 0.45, 1.6)
    return {"color": _white(fine**0.6 * (1 + (c.noise(4, 321, 3) - 0.5) * 0.06)), "slope": c.slope("dirty_carpet", 2) * 0.8,
            "ao": c.load("dirty_carpet", "ao", 2), "rough": np.full((c.size, c.size), 0.95, np.float32)}


def tiles(c: Canvas) -> dict:
    """Glazed 15 cm tiles in pale grout, at a 1.2 m tile, each a hair off true."""
    n = 8
    t = np.arange(c.size, dtype=np.float32) / c.size * n
    x, y = np.meshgrid(t % 1, t % 1)
    i = np.floor(t).astype(int) % n
    rng = np.random.default_rng(331)
    edge = np.minimum(np.minimum(x, 1 - x), np.minimum(y, 1 - y))
    face = step(0.012, 0.024, edge)
    shade = rng.normal(1, 0.02, (n, n)).astype(np.float32)[np.ix_(i, i)]
    tip = np.stack([rng.normal(0, 0.012, (n, n)).astype(np.float32)[np.ix_(i, i)] for _ in range(2)], -1)
    glaze = c.noise(24, 332, 2)
    return {"color": _white(mix(0.8, shade, face)), "slope": c.bump(step(0.008, 0.045, edge) + glaze * 0.02, 5.0) + tip * face[..., None],
            "ao": 0.75 + 0.25 * step(0.0, 0.04, edge), "rough": mix(0.85, 0.2 + glaze * 0.08, face)}


def soil(c: Canvas) -> dict:
    """Bed mulch: chipped bark over dark earth."""
    lum = grey(c.load("wood_chip_path", "color"))
    fine = np.clip(detail_of(c, lum, 45), 0.3, 1.9)
    return {"color": _white(fine) * _hue(c, "wood_chip_path", 0.4), "slope": c.slope("wood_chip_path") * 1.4,
            "ao": c.load("wood_chip_path", "ao"), "rough": 0.92 + (1 - fine) * 0.05}


def rock(c: Canvas) -> dict:
    """Weathered rock: broad cracked faces with a gritty grain."""
    lum = grey(c.load("rock_face_03", "color"))
    fine = np.clip(detail_of(c, lum, 170), 0.35, 1.6)
    grit = np.clip(detail_of(c, grey(c.load("rock_boulder_dry", "color", 2)), 40), 0.6, 1.4)
    return {"color": _white(fine * grit**0.6) * _hue(c, "rock_face_03", 0.5), "slope": c.slope("rock_face_03") * 1.3 + c.slope("rock_boulder_dry", 2) * 0.35,
            "ao": c.load("rock_face_03", "ao"), "rough": 0.86 + (1 - fine) * 0.1}


def grass(c: Canvas) -> dict:
    """Mown lawn: blades and the shade between them."""
    lum = grey(c.load("Grass004", "color"))
    fine = np.clip(detail_of(c, lum, 70), 0.25, 2.0)
    return {"color": _white(fine**0.85) * _hue(c, "Grass004", 0.55), "slope": c.slope("Grass004") * 0.9,
            "ao": c.load("Grass004", "ao"), "rough": 0.88 + (1 - fine) * 0.05}


# set -> (recipe, size, mean sRGB colour, (mean roughness, its least and greatest)).
PARK = {
    "park_pavers": (pavers, 2048, (222, 221, 218), (0.78, 0.5, 0.95)),
    "park_herringbone": (herringbone, 2048, (216, 215, 213), (0.8, 0.5, 0.95)),
    "park_resin": (resin, 2048, (228, 228, 227), (0.8, 0.6, 0.95)),
    "park_asphalt": (asphalt, 2048, (218, 218, 218), (0.86, 0.65, 0.97)),
    "park_concrete": (concrete, 2048, (226, 225, 222), (0.74, 0.5, 0.92)),
    "park_plaster": (plaster, 2048, (234, 234, 233), (0.78, 0.6, 0.92)),
    "park_brick": (brick, 2048, None, (0.82, 0.6, 0.95)),
    "park_boards": (boards, 2048, (228, 228, 227), (0.5, 0.34, 0.8)),
    "park_sheet": (sheet, 1024, (222, 222, 221), (0.42, 0.28, 0.7)),
    "park_roofing": (roofing, 1024, (222, 222, 221), (0.55, 0.4, 0.8)),
    "park_paint": (paint, 1024, (240, 240, 239), (0.3, 0.2, 0.55)),
    "park_planks": (planks, 2048, (216, 214, 210), (0.7, 0.45, 0.92)),
    "park_canvas": (canvas, 1024, (228, 228, 227), (0.88, 0.7, 0.97)),
    "park_carpet": (carpet, 1024, (216, 216, 216), (0.95, 0.85, 1.0)),
    "park_tiles": (tiles, 1024, (232, 232, 231), (0.28, 0.12, 0.9)),
    "park_soil": (soil, 1024, (200, 198, 194), (0.93, 0.8, 1.0)),
    "park_rock": (rock, 2048, (212, 210, 206), (0.87, 0.65, 0.97)),
    "park_grass": (grass, 2048, (206, 206, 204), (0.9, 0.7, 0.97)),
}
