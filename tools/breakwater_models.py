"""Breakwater's look table, and the few procedural models it still places
(switchgear, cable trays, light battens, shelving, the far tanks), built with
Slamcity's model API (tools/slamcity_models.py). Importing this module
registers them in slamcity_models.MODELS beside Slamcity's own and the boats
(tools/harbour_boats.py).

Local space: y up, the model's front faces +z, origin at its footprint's
centre on the ground. `detail` geometry casts no shadow and fades out at a
distance.

LOOKS is Slamcity's looks (tools/world_looks.py), the harbour's materials
(tools/harbour_looks.py), the paint over them (tools/harbour/tints.py), and
what is below.
"""

from __future__ import annotations

import math
import random

import harbour_looks as H
from harbour.tints import TINTS
import world_looks as W
from slamcity_models import Model, loft, model

PI = math.pi


def _t(set_, size, tint, **kw):
    return {"set": set_, "size": size, "tint": tint, **kw}


def _p(color, rough=0.6, metal=0):
    return {"color": color, "rough": rough, "metal": metal}


def _g(color, glow):
    return {"color": color, "glow": glow}


LOOKS: dict[str, dict] = {
    **W.SLAMCITY_LOOKS,
    # The harbour's own surfaces, a material each (tools/harbour_looks.py).
    **{name: {"special": "harbour"} for name in H.LOOKS},
    **TINTS,
    # Roofs, tanks, and pipes, near and beyond the boundary.
    "quay_edge": _t("concrete_smooth", 2.0, (0.72, 0.71, 0.68), grime=0.2),
    "roof_sheet": _t("corrugated", 2.0, (0.66, 0.67, 0.68), metal=0.6, grime=0.0),
    "tank_white": _p((0.72, 0.72, 0.7), 0.6),
    "tank_roof": _t("painted_metal", 2.0, (0.28, 0.28, 0.27), metal=0.1, rough=1.8, grime=0.0),
    "pipe_grey": _p((0.58, 0.59, 0.58), 0.55, 0.3),
    "pipe_silver": _p((0.72, 0.74, 0.75), 0.4, 0.8),
    "insulation": _t("painted_metal", 1.5, (0.8, 0.81, 0.8), metal=0.9, grime=0.0),
    "hazard_red": _p((0.75, 0.1, 0.06), 0.6),
    # Painted steel keeps its paint dielectric: metallic paint lost its diffuse
    # light in baked shade with no reflection probes. A bare metal window frame
    # mirrored the sky and read as flat pale bars through the openings.
    "window_steel": _p((0.22, 0.23, 0.24), 0.6),
    "steel_grey": _t("painted_metal", 2.0, (0.56, 0.58, 0.58), metal=0.12, rough=0.85, grime=0.2),
    "steel_dark": _t("painted_metal", 2.0, (0.25, 0.26, 0.27), metal=0.15, rough=0.85, grime=0.1),
    "door_steel": _t("painted_metal", 1.5, (0.5, 0.54, 0.56), metal=0.2, rough=0.8, grime=0.25),
    "louvre_paint": _t("painted_metal", 2.0, (0.78, 0.8, 0.8), metal=0.0, rough=0.8, grime=0.1),
    "alu_brushed": _p((0.74, 0.75, 0.76), 0.35, 1),
    # Rooms: worktops, papers, screens, stores, and light fittings.
    "counter_top": _t("plaster", 14.0, (0.6, 0.6, 0.58), rough=0.9, grime=0.0, normal=0.0),
    "screen_process": _g((0.16, 0.2, 0.22), 0.8),
    "screen_header": _g((0.5, 0.55, 0.6), 0.9),
    "screen_line": _g((0.3, 0.75, 0.45), 1.0),
    "screen_level": _g((0.35, 0.6, 0.85), 1.0),
    "paper_white": _p((0.88, 0.88, 0.85), 0.8),
    "paper_sheet": _p((0.76, 0.76, 0.73), 0.9),
    "sign_blue": _p((0.12, 0.28, 0.58), 0.5),
    "soffit": _p((0.84, 0.85, 0.84), 0.65),
    "fitting_white": _p((0.84, 0.85, 0.84), 0.45),
    "fitting_grey": _p((0.42, 0.43, 0.44), 0.5),
    "bin_blue": _p((0.14, 0.22, 0.36), 0.55),
    "bin_red": _p((0.4, 0.09, 0.07), 0.55),
    "label_white": _p((0.82, 0.82, 0.78), 0.8),
    "goods_green": _p((0.1, 0.3, 0.13), 0.45),
    "rope_tan": _p((0.55, 0.45, 0.3), 0.9),
    "boat_orange": _p((0.95, 0.4, 0.06), 0.45),
    "cable_orange": _p((0.8, 0.35, 0.08), 0.6),
    "lamp_day": _g((1.0, 0.95, 0.85), 1.5),
    "diffuser_lit": _g((0.95, 0.97, 1.0), 3.2),
    "led_board": _g((0.86, 0.9, 0.95), 0.45),
    # Real glass: the inside shows through.
    "glass_cab": {"special": "glass", "color": (0.05, 0.07, 0.075), "alpha": 0.4},
    "glass_wired": {"special": "glass", "color": (0.55, 0.64, 0.62), "alpha": 0.2},
    # The sea: its own shader (shaders/sea.gdshader), and the foam and churned
    # water along the walls it meets (layout `shore`).
    "sea": {"special": "sea"},
    "sea_shore": {"special": "sea_shore"},
    # Ground stains: multiply the lit ground by the vertex colour (layout `stain`).
    "stain_mul": {"special": "stain_mul"},
}


@model
def switch_panel(b: Model, length=3.0, look="steel_grey", seed=0):
    """A row of switchgear cabinets 2.2 m tall, facing +z. Each cabinet's
    front differs: some carry an LCD and indicator lamps, some analogue
    meters and a selector switch."""
    hl = length / 2
    rng = random.Random(seed * 31 + int(length * 10))
    b.box(-hl, hl, 0.0, 2.2, -0.3, 0.3, look, bevel=0.01)
    n = max(1, int(length / 0.8))
    for k in range(n):
        x = -hl + (k + 0.5) * length / n
        b.box(x - 0.36, x + 0.36, 0.1, 2.1, 0.3, 0.32, look, detail=True)
        if rng.random() < 0.55:
            # A dim LCD with a few lit readouts, and indicator lamps.
            b.box(x - 0.12, x + 0.12, 1.5, 1.7, 0.32, 0.34, "screen_process", detail=True)
            for j, (y, lk) in enumerate(((1.66, "screen_header"), (1.6, "screen_line"), (1.55, "screen_level"))):
                w = rng.uniform(0.08, 0.2)
                b.box(x - 0.1, x - 0.1 + w, y - 0.008, y + 0.008, 0.34, 0.343, lk, detail=True)
            lamps = rng.sample(["led_amber", "signal_red", "signal_walk", "lamp_day"], 3)
        else:
            # Two analogue meters (white dials with a needle) over a selector.
            for j, xx in enumerate((x - 0.13, x + 0.13)):
                b.box(xx - 0.09, xx + 0.09, 1.52, 1.7, 0.32, 0.335, "trim_black", detail=True)
                b.box(xx - 0.075, xx + 0.075, 1.535, 1.685, 0.335, 0.338, "sign_white", detail=True)
                b.box(xx - 0.003, xx + 0.003, 1.56, 1.66, 0.338, 0.341, "trim_black", detail=True)
            b.cyl("z", 0.32, 0.37, (x, 1.42), 0.035, "trim_black", sides=8, detail=True)
            lamps = rng.sample(["led_amber", "signal_red", "signal_walk"], 2) + ["trim_black"]
        b.box(x + 0.25, x + 0.29, 0.9, 1.2, 0.32, 0.36, "trim_black", detail=True)
        for j in range(3):
            b.cyl("z", 0.32, 0.36, (x - 0.15 + j * 0.15, 1.3), 0.025, lamps[j], sides=6, detail=True)
        b.box(x - 0.3, x - 0.12, 1.85, 1.92, 0.32, 0.323, "sign_white", detail=True)
        b.box(x - 0.29, x - 0.13, 1.88, 1.89, 0.323, 0.325, "trim_black", detail=True)
        # The back: bolted rear covers with vent louvres and a rating plate.
        b.box(x - 0.36, x + 0.36, 0.1, 2.1, -0.32, -0.3, look, detail=True)
        for j in range(5):
            y = 0.3 + j * 0.06
            b.box(x - 0.2, x + 0.2, y, y + 0.025, -0.335, -0.32, "steel_dark", detail=True)
            b.box(x - 0.2, x + 0.2, y + 1.5, y + 1.525, -0.335, -0.32, "steel_dark", detail=True)
        b.box(x - 0.08, x + 0.08, 1.2, 1.3, -0.33, -0.32, "sign_white", detail=True)


@model
def batten(b: Model, length=1.5):
    """A twin-tube fluorescent batten on the ceiling (hung from y = 0, its
    length along x): a pressed-steel tray with end caps and an opal
    diffuser, lit."""
    hl = length / 2
    b.box(-hl, hl, -0.07, 0.0, -0.09, 0.09, "fitting_white", bevel=0.012)
    for x in (-hl - 0.01, hl - 0.03):
        b.box(x, x + 0.04, -0.075, -0.005, -0.095, 0.095, "fitting_grey", bevel=0.006)
    b.cyl("x", -hl + 0.04, hl - 0.04, (-0.07, 0.0), 0.075, "diffuser_lit", sides=10)
    for x in (-hl * 0.6, hl * 0.6):
        b.cyl("y", -0.01, 0.0, (x, 0.0), 0.03, "fitting_grey", sides=8, detail=True)


@model
def cable_tray(b: Model, length=4.0, drops=()):
    """A galvanised ladder cable tray on wall brackets (its length along x,
    the wall at z = 0, the tray's floor at y = 0), loaded with cables, and
    cables dropping from it at the x positions in `drops` down `drop` metres."""
    hl = length / 2
    for z in (0.08, 0.38):
        b.box(-hl, hl, 0.0, 0.08, z - 0.01, z + 0.01, "steel_galv")
    for k in range(int(length / 0.3) + 1):
        x = -hl + k * length / int(length / 0.3)
        b.box(x - 0.012, x + 0.012, 0.0, 0.015, 0.08, 0.38, "steel_galv", detail=True)
    for k in range(int(length / 1.2) + 1):
        x = -hl + 0.1 + k * (length - 0.2) / int(length / 1.2)
        b.box(x - 0.02, x + 0.02, -0.05, 0.0, 0.0, 0.4, "steel_galv")
        b.box(x - 0.02, x + 0.02, -0.25, 0.0, 0.0, 0.03, "steel_galv")
    for j, (z, r, look) in enumerate(((0.13, 0.022, "cable"), (0.18, 0.018, "cable"), (0.225, 0.026, "pipe_grey"),
                                      (0.275, 0.016, "cable"), (0.32, 0.02, "cable_orange"))):
        b.cyl("x", -hl + 0.02, hl - 0.02, (0.018 + r, z), r, look, sides=6)
    for x, drop in drops:
        b.tube([(x, 0.03, 0.2), (x, 0.03, 0.06), (x, -drop, 0.06)], 0.02, "cable", sides=5, detail=True)


@model
def workshop_shelf(b: Model):
    """A workshop wall (back at z = -0.25, 2.4 m along x): an open steel shelf
    unit with bins, boxes, paint tins and spools, and a pegboard of hand
    tools above a bench-height shelf."""
    rng = random.Random(23)
    for x in (-1.2, -0.05):
        for z in (-0.22, 0.18):
            b.box(x - 0.02, x + 0.02, 0.0, 2.0, z - 0.02, z + 0.02, "steel_grey")
    b.box(1.15, 1.19, 0.0, 2.0, -0.24, 0.2, "steel_grey")
    for y in (0.08, 0.6, 1.1, 1.6, 2.0):
        b.box(-1.2, -0.05, y - 0.03, y, -0.22, 0.2, "steel_grey")
        if y < 1.9:
            x = -1.15
            while x < -0.15:
                w = rng.uniform(0.18, 0.32)
                kind = rng.random()
                h = rng.uniform(0.15, 0.32)
                if kind < 0.4:
                    # A parts bin: open, with a raised back and a lip
                    # under a white label at the front.
                    look = rng.choice(["bin_blue", "bin_red", "steel_dark"])
                    hb = min(h, 0.18)
                    b.hull([(xx, yy, zz) for xx in (x, x + w - 0.03)
                            for yy, zz in ((y, -0.18), (y, 0.14), (y + hb * 0.55, 0.16), (y + hb, -0.18))],
                           look, detail=True)
                    b.box(x + 0.03, x + w - 0.06, y + hb * 0.3, y + hb * 0.5, 0.15, 0.156, "label_white",
                          detail=True)
                elif kind < 0.7:
                    # A cardboard box, taped, with its label.
                    b.box(x, x + w - 0.03, y, y + h, -0.18, 0.12, "paper_brown", bevel=0.005, detail=True)
                    b.box(x + (w - 0.03) * 0.42, x + (w - 0.03) * 0.58, y + h, y + h + 0.002, -0.18, 0.12,
                          "paper_litter", detail=True)
                    b.box(x + 0.03, x + 0.03 + min(0.12, w * 0.4), y + h * 0.5, y + h * 0.5 + 0.06, 0.12, 0.123,
                          "label_white", detail=True)
                else:
                    # Tins: zinc, a coloured label band, a lid.
                    for k in range(int(w / 0.1)):
                        cx = x + 0.05 + k * 0.1
                        b.cyl("y", y, y + 0.14, (cx, 0.0), 0.045, "steel_galv", sides=12, detail=True)
                        b.cyl("y", y + 0.03, y + 0.1, (cx, 0.0), 0.0465,
                              rng.choice(["hazard_red", "sign_blue", "label_white"]), sides=12, detail=True)
                x += w
    # The pegboard with tools, over a shelf at bench height.
    b.box(0.0, 1.15, 0.8, 0.84, -0.22, 0.12, "booth_wood")
    b.box(0.0, 1.15, 1.0, 2.0, -0.25, -0.23, "plywood")
    for k in range(12):
        x = 0.1 + (k % 6) * 0.18
        y = 1.2 + (k // 6) * 0.42
        look = rng.choice(["trim_black", "hazard_red", "steel_galv", "pipe_yellow"])
        b.box(x - 0.015, x + 0.015, y - 0.15, y + 0.12, -0.23, -0.2, "steel_galv", detail=True)
        b.box(x - 0.025, x + 0.025, y - 0.15, y - 0.05, -0.23, -0.19, look, detail=True)
    for k in range(4):
        b.cyl("y", 0.84, 0.95, (0.15 + k * 0.28, -0.05), 0.05, rng.choice(["hazard_red", "steel_galv"]), sides=10,
              detail=True)


@model
def far_tank(b: Model, r=12.0, h=14.0, look="tank_white"):
    """A big storage tank in the far tank farm, seen from 40 m and more: the
    shell in 2.4 m courses of plates each a shade apart (it read as one flat
    white cylinder), course seams, the wind girder, a cone roof with its edge
    rail, vents and a landing, a spiral stair's stringer and handrail up the
    shell, and the foundation ring."""
    sides = 32
    rng = random.Random(round(r * 10 + h * 7))
    courses = [k * 2.4 for k in range(int(h / 2.4) + 1)] + [h]
    nseam = max(6, round(2 * PI * r / 9.0))
    seg = max(2, sides // nseam)
    for k in range(len(courses) - 1):
        y0, y1 = courses[k], min(courses[k + 1], h)
        if y1 - y0 < 0.05:
            continue
        for i in range(nseam):
            t0 = 2 * PI * (i + 0.5 * (k % 2)) / nseam
            tone = rng.uniform(0.0, 0.12)
            verts, mix, faces = [], [], []
            for j in range(seg + 1):
                t = t0 + (2 * PI / nseam) * j / seg
                for y in (y0, y1):
                    verts.append((math.cos(t) * r, y, math.sin(t) * r))
                    dirt = 0.35 * max(0.0, 1.0 - y / 2.5)
                    w = max(dirt, tone)
                    col = (0.42, 0.39, 0.33) if dirt > tone else (0.6, 0.61, 0.6)
                    mix.append((*col, w, 1.0 + dirt * 0.5))
            for j in range(seg):
                faces.append((2 * j, 2 * j + 1, 2 * j + 3, 2 * j + 2))
            b._add({"kind": "shaded", "look": look, "verts": verts, "faces": faces, "mix": mix, "smooth": True},
                   False)
        if k > 0:
            b.cyl("y", y0 - 0.03, y0 + 0.03, (0.0, 0.0), r + 0.02, look, sides=sides, detail=True, cap=False)
    rise = r * 0.15
    # The cone roof in sketch plates a shade apart, darker toward the rim (as
    # storage_tank's): one flat-shaded cone in a single grey read as a flat
    # near-white disc in the sun from overhead.
    re = r + 0.05
    for d0, d1, n in ((0.0, re * 0.45, 8), (re * 0.45, re, 24)):
        for i in range(n):
            ta, tb = 2 * PI * (i + 0.37 * (n > 8)) / n, 2 * PI * (i + 1 + 0.37 * (n > 8)) / n
            tone = rng.uniform(0.0, 0.2)
            verts, mix, faces = [], [], []
            m_ = max(2, int((tb - ta) / (2 * PI / 48)) + 1)
            for j in range(m_ + 1):
                t = ta + (tb - ta) * j / m_
                for d in (d0, d1):
                    verts.append((math.cos(t) * d, h + rise * (1.0 - d / re), math.sin(t) * d))
                    rim = 0.3 * (d / re) ** 2
                    w = max(tone, rim)
                    col = (0.34, 0.3, 0.26) if rim > tone else (0.5, 0.51, 0.5)
                    mix.append((*col, w, 1.0 + w))
            for j in range(m_):
                faces.append((2 * j, 2 * j + 1, 2 * j + 3, 2 * j + 2))
            b._add({"kind": "shaded", "look": "tank_roof", "verts": verts, "faces": faces, "mix": mix,
                    "smooth": True}, False)
    b.cyl("y", h - 0.15, h + 0.05, (0.0, 0.0), r + 0.1, "steel_grey", sides=sides)
    b.cyl("y", h * 0.7, h * 0.7 + 0.2, (0.0, 0.0), r + 0.45, "steel_grey", sides=sides)
    b.cyl("y", 0.0, 1.2, (0.0, 0.0), r + 3.0, "quay_edge", sides=sides, cap=True)
    # The roof's edge rail and its posts.
    rd = r - 0.15
    b.tube([(math.cos(2 * PI * i / sides) * rd, h + 1.05, math.sin(2 * PI * i / sides) * rd)
            for i in range(sides + 1)], 0.04, "pipe_silver", sides=3, detail=True)
    for i in range(0, sides, 2):
        t = 2 * PI * i / sides
        b.cyl("y", h, h + 1.05, (math.cos(t) * rd, math.sin(t) * rd), 0.03, "pipe_silver", sides=4, detail=True)
    # Roof vents and the gauging platform near the rim.
    for d, t, rr in ((0.0, 0.0, 0.5), (r * 0.5, 1.1, 0.35), (r * 0.45, 3.6, 0.3)):
        x, z = math.cos(t) * d, math.sin(t) * d
        y = h + rise * (1 - d / r)
        b.cyl("y", y - 0.1, y + 0.7, (x, z), rr, "steel_grey", sides=8, detail=True)
        b.cyl("y", y + 0.7, y + 0.85, (x, z), rr * 1.5, "steel_grey", sides=8, detail=True)
    # The spiral stair: its outer stringer and handrail, a full third of a
    # turn up the shell, with brackets back to it.
    turns, ro = 0.33, r + 0.9
    helix, rail = [], []
    n = 12
    for k in range(n + 1):
        f = k / n
        t = 1.2 + f * 2 * PI * turns
        y = f * h
        helix.append((math.cos(t) * ro, y, math.sin(t) * ro))
        rail.append((math.cos(t) * ro, y + 1.0, math.sin(t) * ro))
        if k % 2 == 0:
            b.tube([(math.cos(t) * (r + 0.02), max(0.0, y - 0.3), math.sin(t) * (r + 0.02)),
                    (math.cos(t) * ro, y, math.sin(t) * ro)], 0.06, "steel_dark", sides=4, detail=True)
            b.tube([(math.cos(t) * ro, y, math.sin(t) * ro), (math.cos(t) * ro, y + 1.0, math.sin(t) * ro)], 0.03,
                   "pipe_silver", sides=4, detail=True)
    b.tube(helix, 0.1, "steel_dark", sides=4, detail=False)
    b.tube(rail, 0.04, "pipe_silver", sides=3, detail=False)


# The boats live in their own module; importing it registers them.
import harbour_boats  # noqa: E402,F401
