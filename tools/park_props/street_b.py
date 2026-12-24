"""Playland's street furniture: benches, bins, lamps, queue rails, the ticket booth, the park map, the
direction sign, the photo board, balloons, a pushchair, and a tub of flowers. The food is street.py, whose
helpers this shares; the prints are in street_prints.py."""

from __future__ import annotations

import math
import random

import bmesh
import numpy as np

from lived_in import shapes as s
from lived_in.looks import look
from lived_in.pieces_b import rod
from park_props import palette as p
from park_props import street_prints
from park_props.street import TAU, Set, ball, brushed, circle, cloth, cutout, face, glass, mesh

CLOSE = {"_bloom": 1.6, "_leaf": 1.3, "_balloon": 0.8, "park_map": 1.1, "_shell": 0.8, "pushchair": 0.9}


def prints(folder):
    street_prints.write(folder, street_prints.STREET)


def park_bench():
    """1.8 m long, 0.62 deep, 0.86 tall: slats in the park's colours on cast ends, and Gran's plaque."""
    cast, brass, parts = p.gloss("teal", p.TEAL, rough=0.32), look("plaque", None, (0.55, 0.36, 0.10), rough=0.3, metal=0.4, prn="plaque", prn_wear=0.05), []
    # An end, side on: front leg, arm with a curl, back leaning, an oval let into it. (y forwards, z up)
    side = [(-0.30, 0), (-0.22, 0), (-0.205, 0.06), (-0.17, 0.30), (0.02, 0.34), (0.16, 0.28), (0.21, 0.05), (0.23, 0), (0.31, 0), (0.30, 0.05), (0.245, 0.36), (0.262, 0.58), (0.315, 0.84),
            (0.285, 0.87), (0.245, 0.855), (0.195, 0.66), (0.10, 0.645), (-0.18, 0.645), (-0.27, 0.665), (-0.315, 0.64), (-0.32, 0.59), (-0.285, 0.565), (-0.255, 0.575), (-0.26, 0.40), (-0.285, 0.12)]
    hole = [(-0.205, 0.42), (0.0, 0.40), (0.185, 0.42), (0.20, 0.50), (0.185, 0.595), (-0.20, 0.595)]
    for x in (-0.80, 0.0, 0.80):
        if x:
            q = cutout(cast, side, 0.05, (hole,), weight=0.8)
            parts.append(s.move(s.move(q, (0, 0.025, 0)), (x, 0, 0), (0, 0, 90)))
            parts.append(s.rope(cast, [(x, 0.2 * math.sin(a) * 0.55, 0.49 + 0.055 * math.cos(a)) for a in np.linspace(0, TAU, 12, endpoint=False)], 0.022, 5, closed=True, weight=0.5))
        else:  # the middle leg, plain
            parts.append(s.box(cast, (0.045, 0.40, 0.035), (0, 0, 0.385), weight=0.5))
            parts.append(s.box(cast, (0.045, 0.045, 0.40), (0, -0.14, 0), (-8, 0, 0), weight=0.5))
            parts.append(s.box(cast, (0.045, 0.045, 0.86), (0, 0.19, 0), (-7, 0, 0), weight=0.5))
    slats = (p.RED, p.YELLOW, p.CREAM, p.YELLOW, p.RED)
    names = ("red", "yellow", "cream", "yellow", "red")
    for k in range(5):
        parts.append(s.box(p.wood(names[k], slats[k]), (1.72, 0.082, 0.032), (0, -0.215 + k * 0.094, 0.425 - 0.006 * k), (-2, 0, 0), bevel=0.008, weight=0.9))
    for k in range(4):
        c = ("red", "yellow", "cream", "red")[k]
        parts.append(s.box(p.wood(c, {"red": p.RED, "yellow": p.YELLOW, "cream": p.CREAM}[c]), (1.72, 0.030, 0.082), (0, 0.205 + k * 0.0235, 0.49 + k * 0.094), (-14, 0, 0), bevel=0.008, weight=0.9))
    parts.append(s.box(brass, (0.24, 0.006, 0.07), (0.30, 0.2125, 0.591), (-14, 0, 0), prn="front", weight=3.0))
    return parts


def bin_shell():
    """The bin's body and dome, pale, for dyeing. 0.56 m square."""
    pale = p.powder("pale", (0.92, 0.92, 0.92))
    parts = [s.box(pale, (0.52, 0.52, 0.80), (0, 0, 0.08), bevel=0.05, seg=2, weight=0.9), s.box(pale, (0.50, 0.50, 0.22), (0, 0, 0.93), bevel=0.05, seg=2, weight=0.9)]
    parts.append(s.turned(pale, [(0.335, 1.12), (0.30, 1.19), (0.17, 1.27), (0, 1.295)], 16, weight=0.8, squash=(0.80, 0.80)))
    return parts


def park_bin(colour, name):
    """1.33 m tall; the flap on the front swings in, and today it has not swung back."""

    def make():
        gold, dark, steel, parts = p.powder("yellow", p.YELLOW), p.powder("black", p.BLACK), brushed(), []
        parts.append(s.box(dark, (0.46, 0.46, 0.08), (0, 0, 0), weight=0.4))
        for z in (0.875,):
            parts.append(s.box(gold, (0.56, 0.56, 0.055), (0, 0, z), bevel=0.012, seg=2, weight=0.6))
        parts.append(s.box(gold, (0.55, 0.55, 0.035), (0, 0, 0.075), bevel=0.010, weight=0.5))
        parts.append(face(f"bin_{name}", 0.40, 0.467, (0, -0.264, 0.27), weight=2.4, thick=0.010))
        for sx in (-1, 1):  # the mouth's cheeks and the flap, pushed in at the foot
            parts.append(s.box(gold, (0.025, 0.02, 0.18), (sx * 0.19, -0.256, 0.945), weight=0.5))
        parts.append(s.box(dark, (0.36, 0.008, 0.18), (0, -0.252, 0.945), weight=0.3))
        parts.append(s.box(gold, (0.40, 0.02, 0.02), (0, -0.258, 1.115), weight=0.5))
        parts.append(s.box(steel, (0.35, 0.010, 0.165), (0, -0.300, 0.957), (-16, 0, 0), bevel=0.003, weight=0.8))
        parts.append(rod(steel, (-0.18, -0.262, 1.118), (0.18, -0.262, 1.118), 0.014, 6, weight=0.4))
        parts.append(ball(gold, 0.032, (0, 0, 1.31), 10, 6, weight=0.6))
        parts.append(s.box(steel, (0.03, 0.012, 0.05), (0.262, 0.10, 0.62), (0, 0, 90), weight=0.5))
        return parts, [("_shell", (0, 0, 0), 0, colour)]

    return make


def park_lamp():
    """3.4 m: one globe up top and two on scrolls below it, and the park's banner on one side."""
    teal, gold, red, parts = p.powder("teal", p.TEAL), p.gloss("yellow", p.YELLOW), p.powder("red", p.RED), []
    milk = look("globe", None, (0.90, 0.87, 0.78), rough=0.22, patchy=0.03, dirt=0.25, soft=0.0)
    parts.append(s.turned(teal, [(0.17, 0), (0.17, 0.05), (0.13, 0.10), (0.12, 0.42), (0.085, 0.50), (0.07, 0.56), (0.048, 0.64), (0.040, 2.90), (0, 2.90)], 14, weight=0.7))
    for z, r in ((0.075, 0.172), (0.46, 0.112), (0.62, 0.068), (2.32, 0.060), (2.88, 0.058)):
        parts.append(s.turned(gold, [(r * 0.75, z - 0.022), (r, z - 0.010), (r, z + 0.010), (r * 0.75, z + 0.022)], 14, weight=0.6))
    for k in range(6):  # red barber's rings up the post
        z = 0.86 + k * 0.10
        parts.append(s.turned(red, [(0.046, z), (0.054, z + 0.004), (0.054, z + 0.054), (0.046, z + 0.058)], 12, weight=0.5))
    globes = [(0, 0, 3.20, 0.17)]
    for x in (-1, 1):
        parts.append(s.rope(teal, s.curve([(0.03 * x, 0, 2.30), (0.22 * x, 0, 2.24), (0.40 * x, 0, 2.36), (0.40 * x, 0, 2.52)], count=10), 0.034, 7, weight=0.6))
        parts.append(s.rope(gold, s.curve([(0.04 * x, 0, 2.52), (0.16 * x, 0, 2.47), (0.20 * x, 0, 2.36), (0.13 * x, 0, 2.31), (0.10 * x, 0, 2.38)], count=9), 0.018, 5, weight=0.5))
        globes.append((0.40 * x, 0, 2.68, 0.135))
    for x, y, z, r in globes:
        parts.append(s.turned(gold, [(0.03, -r - 0.05), (r * 0.55, -r * 0.93), (r * 0.60, -r * 0.80), (r * 0.52, -r * 0.80)], 12, (x, y, z), weight=0.6))
        parts.append(ball(milk, r, (x, y, z), 16, 9, weight=0.8))
        parts.append(s.turned(gold, [(r * 0.36, r * 0.93), (r * 0.30, r * 1.02), (0.012, r * 1.10), (0.012, r * 1.28), (0, r * 1.30)], 10, (x, y, z), weight=0.5))
    for z in (2.10, 1.30):
        parts.append(rod(gold, (0.03, 0, z), (0.47, 0, z), 0.016, 6, weight=0.5))
        parts.append(ball(gold, 0.018, (0.475, 0, z), 7, 4, weight=0.4))
    for turn in (0, 180):
        flag = s.box(p.printed("lamp_banner", 0.7), (0.31, 0.003, 0.775), (0.265, -0.0016 if turn == 0 else 0.0016, 1.312), (0, 0, turn), prn="front", weight=1.6)
        parts.append(flag)
    return parts


def queue_rail():
    """A hoop of tube 1.96 m long and 1.0 m tall on two plates; set them end to end every 2 m."""
    blue, yellow, steel, parts = p.powder("blue", p.BLUE), p.powder("yellow", p.YELLOW), brushed(), []
    top = [(-0.95, 0, 0.0), (-0.95, 0, 0.5), (-0.95, 0, 0.86), (-0.935, 0, 0.93), (-0.88, 0, 0.98), (-0.80, 0, 0.995), (0, 0, 0.995), (0.80, 0, 0.995), (0.88, 0, 0.98), (0.935, 0, 0.93), (0.95, 0, 0.86), (0.95, 0, 0.5), (0.95, 0, 0.0)]
    parts.append(s.rope(steel, top, 0.048, 10, weight=0.8))
    parts.append(rod(steel, (-0.95, 0, 0.55), (0.95, 0, 0.55), 0.034, 8, weight=0.6))
    parts.append(rod(steel, (-0.95, 0, 0.20), (0.95, 0, 0.20), 0.034, 8, weight=0.6))
    for x in (-0.95, 0.95):
        parts.append(s.turned(yellow, [(0.095, 0), (0.095, 0.012), (0.036, 0.03), (0.030, 0.075), (0, 0.075)], 14, (x, 0, 0), weight=0.7))
        parts.append(rod(blue, (x, 0, 0.60), (x, 0, 0.84), 0.056, 10, weight=0.6))
        for k in range(4):
            a = TAU * (k + 0.5) / 4
            parts.append(s.turned(steel, [(0.011, 0.012), (0.009, 0.022), (0, 0.022)], 6, (x + 0.073 * math.cos(a), 0.073 * math.sin(a), 0), weight=0.4))
    parts.append(s.box(blue, (0.42, 0.010, 0.20), (0, -0.002, 0.655), bevel=0.003, weight=0.6))
    for turn in (0, 180):
        parts.append(face("rail_plate", 0.40, 0.18, (0, -0.007 if turn == 0 else 0.009, 0.665), turn, weight=2.2, thick=0.004))
    for x in (-0.15, 0.15):
        for a, b in ((0.56, 0.66), (0.85, 0.99)):
            parts.append(rod(steel, (x, 0, a), (x, 0, b), 0.012, 5, weight=0.4))
    return parts


def queue_post():
    """1.12 m, a striped post with a gold ball and rings on two sides for a rope or a chain."""
    red, white, gold, steel, parts = p.gloss("red", p.RED), p.gloss("white", p.WHITE), p.gloss("yellow", p.YELLOW), brushed(), []
    parts.append(s.turned(p.powder("black", p.BLACK), [(0.17, 0), (0.17, 0.022), (0.05, 0.05), (0.05, 0.06), (0, 0.06)], 16, weight=0.7))
    for k in range(7):
        parts.append(s.turned(red if k % 2 == 0 else white, [(0.036, 0.055 + k * 0.137), (0.036, 0.055 + (k + 1) * 0.137)], 12, weight=0.7))
    parts.append(s.turned(gold, [(0.036, 1.005), (0.05, 1.01), (0.05, 1.03), (0.03, 1.035)], 12, weight=0.6))
    parts.append(ball(gold, 0.052, (0, 0, 1.075), 14, 8, weight=0.9))
    for x in (-1, 1):
        parts.append(s.rope(steel, [(x * 0.062 + 0.024 * math.cos(a), 0, 0.92 + 0.024 * math.sin(a)) for a in np.linspace(0, TAU, 9, endpoint=False)], 0.009, 5, closed=True, weight=0.5))
    return parts


def ticket_booth():
    """Eight sides, 1.8 m across, 2.95 m to its ball. Glass on five sides, the seller's door behind; the
    counter sticks out 0.16 m in front."""
    red, cream, gold, navy = p.powder("red", p.RED), p.powder("cream", p.CREAM), p.gloss("yellow", p.YELLOW), p.powder("navy", p.NAVY)
    dark, steel, parts, r = p.wood("brown", (0.24, 0.10, 0.04)), brushed(), [], 0.83
    apothem, side = r * math.cos(TAU / 16), 2 * r * math.sin(TAU / 16)
    ring8 = lambda q, z: [(q * math.cos(TAU * (k + 0.5) / 8), q * math.sin(TAU * (k + 0.5) / 8), z) for k in range(8)]  # noqa: E731

    def deck(look_, q, z, thick, weight=0.6):
        return s.plate(look_, [(x, y) for x, y, _ in ring8(q, 0)], thick, (0, 0, z), bevel=0.01, weight=weight)

    parts += [deck(navy, r + 0.06, 0.0, 0.10), deck(dark, r - 0.02, 0.10, 0.012, 0.6), deck(cream, r + 0.05, 2.16, 0.05, 0.5)]
    for x, y, _ in ring8(r - 0.01, 0):
        a = math.degrees(math.atan2(y, x))
        parts.append(s.box(gold, (0.07, 0.07, 2.08), (x, y, 0.09), (0, 0, a), bevel=0.012, weight=0.5))
    for k in range(8):
        a = 45.0 * k  # degrees the side is turned from the front (-y)
        t = math.radians(a) - math.pi / 2
        n = np.array([math.cos(t), math.sin(t)])
        at = lambda out, z: (*(n * (apothem + out)), z)  # noqa: B023, E731
        door = k == 4
        if door:
            parts.append(s.box(red, (side - 0.08, 0.04, 2.02), at(-0.02, 0.10), (0, 0, a), bevel=0.006, weight=0.6))
            for z, tall in ((0.22, 0.68), (1.06, 0.92)):
                parts.append(s.box(cream, (side - 0.20, 0.012, tall), at(0.005, z), (0, 0, a), bevel=0.004, weight=0.5))
            parts.append(s.move(ball(steel, 0.028, (0.22, 0, 0), 8, 5, weight=0.5), at(0.035, 0.98), (0, 0, a)))
            continue
        parts.append(face("booth_belt", side - 0.05, 0.80, at(-0.006, 0.12), a, weight=1.0 if k in (0, 1, 7) else 0.7, thick=0.03, rough=0.45))
        parts.append(s.box(dark, (side - 0.05, 0.02, 0.80), at(-0.035, 0.12), (0, 0, a), weight=0.3))
        parts.append(s.box(gold, (side, 0.07, 0.05), at(-0.005, 0.93), (0, 0, a), bevel=0.01, weight=0.5))
        if k in (3, 5):  # boarded beside the door
            parts.append(s.box(red, (side - 0.05, 0.04, 1.16), at(-0.01, 0.98), (0, 0, a), weight=0.6))
            parts.append(s.box(cream, (side - 0.17, 0.012, 1.0), at(0.012, 1.06), (0, 0, a), bevel=0.004, weight=0.5))
            continue
        low = 1.12 if k == 0 else 0.98
        parts.append(s.box(glass(), (side - 0.08, 0.006, 2.12 - low), at(-0.01, low), (0, 0, a)))
        parts.append(s.box(gold, (side - 0.05, 0.04, 0.03), at(-0.01, 1.80), (0, 0, a), weight=0.4))
        if k == 0:
            parts.append(s.box(steel, (side - 0.08, 0.025, 0.02), at(-0.01, 1.11), (0, 0, a), weight=0.5))
    # The counter, its till roll, the bell; inside, a stool, a lamp, a board of keys.
    parts.append(s.box(dark, (side + 0.10, 0.34, 0.035), (0, -apothem - 0.02, 0.965), bevel=0.008, weight=0.8))
    for x in (-0.24, 0.24):
        parts.append(s.box(gold, (0.03, 0.13, 0.13), (x, -apothem - 0.09, 0.83), weight=0.4))
    parts.append(s.turned(p.plastic("roll", p.ORANGE), [(0.02, -0.02), (0.055, -0.02), (0.055, 0.02), (0.02, 0.02)], 14, (0.17, -apothem + 0.10, 1.056), (90, 0, 14), weight=0.7))
    parts.append(s.sheet(cloth("ticket", p.ORANGE), lambda u, v: (0.15 + 0.035 * u - 0.05 * v, -apothem + 0.05 - 0.21 * v, 1.004 + 0.018 * abs(math.sin(9 * v)) * (1 - v)), 1, 8, (0.035, 0.24), weight=1.0))
    parts.append(s.turned(steel, [(0.045, 1.0), (0.045, 1.01), (0.036, 1.03), (0.015, 1.045), (0.006, 1.048), (0.006, 1.058), (0, 1.06)], 12, (-0.18, -apothem - 0.07, 0), weight=0.7))
    parts += [s.turned(p.vinyl("red", p.RED), [(0.15, 0.62), (0.16, 0.64), (0.15, 0.67), (0, 0.68)], 12, (0.05, 0.15, 0), weight=0.5), rod(steel, (0.05, 0.15, 0.11), (0.05, 0.15, 0.62), 0.04, 6, weight=0.3)]
    parts.append(face("tickets_prices", 0.42, 0.52, (0, apothem - 0.055, 1.30), 0, weight=1.2))
    parts.append(s.box(p.gloss("cream", p.CREAM), (0.20, 0.16, 0.13), (-0.13, -apothem + 0.24, 1.0), bevel=0.02, weight=0.5))  # the till
    parts.append(s.box(dark, (0.62, 0.36, 0.03), (0, -apothem + 0.24, 0.97), weight=0.5))
    parts.append(s.turned(gold, [(0, 1.975), (0.125, 1.90), (0.13, 1.90), (0.02, 1.98), (0.02, 2.16)], 12, weight=0.4))
    parts.append(ball(look("bulb", None, (0.95, 0.85, 0.60), rough=0.2, dirt=0.0), 0.04, (0, 0, 1.92), 8, 5, weight=0.4))
    # The prices in the window beside the counter, on its left.
    a = 45.0 * 7
    t = math.radians(a) - math.pi / 2
    parts.append(face("tickets_prices", 0.42, 0.52, (math.cos(t) * (apothem + 0.012), math.sin(t) * (apothem + 0.012), 1.10), a, weight=2.2, thick=0.012, back=True))
    # The roof: a fascia of scallops, bulbs, a tent of eight stripes, the sign over the window.
    for k in range(8):
        a, b = (TAU * (k + q + 0.5) / 8 for q in (0, 1))
        c = p.gloss("red", p.RED) if k % 2 == 0 else p.gloss("cream", p.CREAM)
        levels = [(0.98, 2.205), (0.80, 2.32), (0.50, 2.46), (0.26, 2.63), (0.13, 2.80)]

        def lap(u, v, a=a, b=b, levels=levels):
            i = min(3, int(v * 4))
            q, z = (levels[i][n_] + (levels[i + 1][n_] - levels[i][n_]) * (v * 4 - i) for n_ in (0, 1))
            return q * ((1 - u) * math.cos(a) + u * math.cos(b)), q * ((1 - u) * math.sin(a) + u * math.sin(b)), z

        parts.append(s.sheet(c, lap, 1, 4, (0.7, 1.0), weight=0.7, angle=25))
        drop = lambda u, v, a=a, b=b: (0.985 * ((1 - u) * math.cos(a) + u * math.cos(b)), 0.985 * ((1 - u) * math.sin(a) + u * math.sin(b)), 2.215 - v * (0.07 + 0.075 * abs(math.sin(math.pi * u * 3))))  # noqa: E731
        parts.append(s.sheet(cloth("fascia" if k % 2 else "fascia2", p.CREAM if k % 2 == 0 else p.RED), drop, 12, 1, (0.75, 0.15), weight=0.8))
        parts.append(s.rope(gold, [(0.99 * math.cos(q), 0.99 * math.sin(q), 2.21) for q in (a, b)], 0.03, 5, weight=0.4))
        for q in (0.2, 0.5, 0.8):
            parts.append(ball(look("bulb", None, (0.95, 0.85, 0.60), rough=0.2, dirt=0.0), 0.022, (1.0 * ((1 - q) * math.cos(a) + q * math.cos(b)), 1.0 * ((1 - q) * math.sin(a) + q * math.sin(b)), 2.235), 6, 4, weight=0.3))
    parts.append(deck(navy, 0.97, 2.195, 0.008, 0.4))
    parts.append(s.turned(gold, [(0.135, 2.79), (0.14, 2.82), (0.05, 2.84), (0.03, 2.86)], 10, weight=0.5))
    parts.append(ball(p.gloss("red", p.RED), 0.075, (0, 0, 2.92), 14, 8, weight=0.7))
    parts.append(face("tickets_sign", 0.98, 0.25, (0, -0.95, 2.22), weight=2.2, thick=0.035, back=True, bevel=0.0))
    for x in (-0.3, 0.3):
        parts.append(rod(gold, (x, -0.94, 2.40), (x, -0.62, 2.40), 0.02, 5, weight=0.3))
    return parts


def park_map():
    """The big map, 1.98 m wide and 2.16 tall on two posts, under a little scalloped hood."""
    purple, gold, teal, parts = p.powder("purple", p.PURPLE), p.gloss("yellow", p.YELLOW), p.powder("teal", p.TEAL), []
    for x in (-0.94, 0.94):
        parts.append(rod(teal, (x, 0, 0), (x, 0, 2.02), 0.075, 12, weight=0.5))
        parts.append(s.turned(gold, [(0.12, 0), (0.12, 0.02), (0.05, 0.07), (0.0385, 0.09)], 12, (x, 0, 0), weight=0.5))
        parts.append(ball(gold, 0.065, (x, 0, 2.075), 12, 7, weight=0.6))
    parts.append(s.box(purple, (1.80, 0.05, 1.24), (0, 0, 0.66), bevel=0.01, weight=0.5))
    parts.append(face("park_map", 1.68, 1.12, (0, -0.030, 0.72), weight=2.6, thick=0.012))
    for z in (0.655, 1.845):
        parts.append(s.box(gold, (1.82, 0.075, 0.055), (0, 0, z), bevel=0.010, weight=0.5))
    for x in (-0.875, 0.875):
        parts.append(s.box(gold, (0.05, 0.07, 1.15), (x, 0, 0.70), bevel=0.010, weight=0.5))
    for z in (0.76, 1.75):
        for x in (-0.905, 0.905):
            parts.append(s.box(teal, (0.05, 0.05, 0.05), (x, 0, z), weight=0.4))
    for k in range(9):
        a, b = -1.0 + 2.0 * k / 9, -1.0 + 2.0 * (k + 1) / 9
        c = cloth("mapred", p.RED) if k % 2 == 0 else cloth("mapcream", p.CREAM)
        parts.append(s.sheet(c, lambda u, v, a=a, b=b: (a + (b - a) * u, 0.12 - 0.28 * v, 2.17 - 0.14 * v), 1, 2, (0.22, 0.4), weight=0.8))
        parts.append(s.sheet(c, lambda u, v, a=a, b=b: (a + (b - a) * u, -0.16, 2.03 - 0.08 * v * (0.35 + 0.65 * math.sin(math.pi * u))), 6, 1, (0.22, 0.09), weight=0.8))
    for x in (-0.94, 0.94):
        parts.append(rod(teal, (x, 0.09, 2.13), (x, -0.14, 2.02), 0.022, 5, weight=0.4))
    return parts


# The way each arm points, degrees clockwise from north, from (-11, -2.5), where Main Street meets the court.
WAYS = ((69, 2.44), (14, 2.24), (106, 2.04), (201, 1.84), (155, 1.64), (276, 1.44))


def direction_sign():
    """2.9 m. Its six arms point the right way when it stands at the court's end of Main Street, about
    (-11, -2.5), at yaw 0."""
    post, gold, white, parts = p.gloss("red", p.RED), p.gloss("yellow", p.YELLOW), p.gloss("white", p.WHITE), []
    parts.append(s.turned(p.powder("navy", p.NAVY), [(0.19, 0), (0.19, 0.03), (0.11, 0.09), (0.08, 0.30), (0.055, 0.34)], 14, weight=0.6))
    n = 13
    for k in range(n):  # a barber's pole
        z0, z1 = 0.32 + k * 0.18, 0.32 + (k + 1) * 0.18
        parts.append(s.turned(post if k % 2 == 0 else white, [(0.047, z0), (0.047, z1)], 12, weight=0.5))
    parts.append(s.turned(gold, [(0.047, 2.65), (0.075, 2.66), (0.075, 2.69), (0.03, 2.71)], 12, weight=0.6))
    parts.append(ball(gold, 0.09, (0, 0, 2.79), 16, 9, weight=0.8))
    w, h = 0.90, 0.20
    shape = [(0.0, 0.0), (w - 0.10, 0.0), (w, h / 2), (w - 0.10, h), (0.0, h), (0.05, h / 2)]
    for k, (way, z) in enumerate(WAYS):
        q = cutout(p.printed(f"arm_{k}"), shape, 0.028, weight=2.0, printed=(0, 0, w, h), both=True)
        # Along +x is east, a bearing of 90; Blender's +y is north.
        parts.append(s.move(s.move(q, (0.030, 0.014, 0)), (0, 0, z - h / 2), (0, 0, 90 - way)))
        parts.append(s.turned(gold, [(0.050, z - 0.115), (0.060, z - 0.110), (0.060, z - 0.095), (0.050, z - 0.09)], 12, weight=0.5))
    return parts


def photo_board():
    """A painted board 1.5 x 1.85 m with two faces cut out, propped from behind on two struts and a step."""
    w, h, pine, parts = 1.50, 1.85, p.wood("back", (0.42, 0.27, 0.13)), []
    holes = [circle(0.108, 18, (u * w - w / 2, v * h), 1.18) for u, v in street_prints.PHOTO_HOLES]
    top = [(w / 2, 0), (w / 2, h - 0.12), (w / 2 - 0.12, h), (-w / 2 + 0.12, h), (-w / 2, h - 0.12), (-w / 2, 0)]
    board = cutout(p.printed("photo_scene", 0.5), top, 0.03, holes, weight=2.0, printed=(-w / 2, 0, w / 2, h))
    rear = s.copy(board)
    for part, front in ((board, True), (rear, False)):  # the plain back apart, to take less of the atlas
        bm = bmesh.new()
        bm.from_mesh(part.data)
        bm.normal_update()
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if (f.normal.y > 0.9) == front], context="FACES")
        bm.to_mesh(part.data)
        bm.free()
    rear.data.materials[0], rear["weight"] = pine, 0.45
    parts += [s.move(q, (0, 0, 0.05)) for q in (board, rear)]
    for x in (-0.68, 0.68):
        parts.append(s.box(pine, (0.07, 0.045, 1.75), (x, 0.022, 0.05), weight=0.5))
        parts.append(s.rope(pine, [(x, 0.03, 1.40), (x, 0.55, 0.03)], 0.05, 4, weight=0.5))
        parts.append(s.box(pine, (0.055, 0.64, 0.05), (x, 0.28, 0.0), weight=0.5))
    for z in (0.12, 0.72, 1.62):
        parts.append(s.box(pine, (1.42, 0.03, 0.07), (0, 0.016, z), weight=0.5))
    parts.append(s.box(p.wood("teal", p.TEAL), (0.62, 0.26, 0.20), (0.32, 0.24, 0), bevel=0.006, weight=0.7))  # for the short
    return parts


def balloon():
    """Pale, for dyeing: 0.30 m across, its knot at the origin."""
    pale = look("balloon", None, (0.95, 0.95, 0.95), rough=0.16, patchy=0.04, patch=0.2, dirt=0.0, soft=0.0)
    shape = [(0.0, 0.0), (0.014, 0.002), (0.008, 0.016), (0.030, 0.035), (0.085, 0.10), (0.128, 0.18), (0.145, 0.255), (0.128, 0.325), (0.075, 0.372), (0, 0.388)]
    return [s.turned(pale, shape, 12, angle=70)]


BRIGHT = ((0.80, 0.03, 0.03), (1.0, 0.55, 0.03), (0.03, 0.22, 0.85), (0.02, 0.52, 0.42), (1.0, 0.16, 0.42), (0.95, 0.27, 0.03), (0.28, 0.08, 0.70), (0.10, 0.50, 0.08))


def balloon_bunch():
    """Eleven balloons on strings to a sandbag painted as a star's weight. 1.1 m across, 2.6 tall; the
    lowest balloon is 1.35 m up."""
    parts, clones, rng = [], [], random.Random(14)
    parts.append(s.turned(p.vinyl("navy", (0.02, 0.05, 0.16)), [(0.10, 0), (0.125, 0.02), (0.13, 0.07), (0.10, 0.12), (0.035, 0.15), (0.03, 0.17), (0.05, 0.20), (0, 0.19)], 12, weight=1.0))
    parts.append(s.turned(p.gloss("yellow", p.YELLOW), [(0.034, 0.150), (0.042, 0.158), (0.034, 0.168)], 10, weight=0.6))
    string = p.plastic("string", (0.75, 0.74, 0.70))
    spots = [(0, 0, 2.16)] + [(0.27 * math.cos(a), 0.27 * math.sin(a), 1.93) for a in np.linspace(0.3, 0.3 + TAU, 4, endpoint=False)] + [(0.40 * math.cos(a), 0.40 * math.sin(a), 1.56) for a in np.linspace(0.9, 0.9 + TAU, 6, endpoint=False)]
    for k, (x, y, z) in enumerate(spots):
        x, y, z = x + rng.uniform(-0.03, 0.03), y + rng.uniform(-0.03, 0.03), z + rng.uniform(-0.12, 0.10)
        out = math.hypot(x, y)
        lean = math.degrees(math.atan2(out, 1.3))
        way = math.degrees(math.atan2(y, x)) if out else 0
        clones.append(("_balloon", (x, y, z), (0, lean, way), BRIGHT[(k * 3) % 8]))
        parts.append(s.rope(string, s.curve([(0.01, 0, 0.18), (x * 0.40, y * 0.40, z * 0.55), (x, y, z + 0.004)], count=5), 0.005, 3, weight=0.4, ends=False))
    return parts, clones


def pushchair():
    """Folded out and left: 0.52 wide, 0.95 long, 1.05 tall, a rabbit still in the seat."""
    frame, wheel_, grip, parts = p.powder("grey", (0.30, 0.31, 0.33)), p.rubber(), p.rubber("grip", (0.05, 0.05, 0.055)), []
    fabric = look("cloth_pram", "hessian_380", (0.02, 0.34, 0.46), chroma=0.0, contrast=0.4, size=0.2, rough=0.85, bump=0.6, patchy=0.08, dirt=0.5, soft=0.0)
    lining = look("cloth_pramdots", None, (0.90, 0.62, 0.10), rough=0.85, patchy=0.1, dirt=0.5, soft=0.0)
    hub = p.plastic("hub", p.YELLOW)
    for x in (-0.235, 0.235):
        parts.append(s.rope(frame, s.curve([(x, -0.40, 0.13), (x, -0.10, 0.42), (x, 0.24, 0.78), (x, 0.42, 1.00)], count=7), 0.024, 7, weight=0.5))
        parts.append(s.rope(frame, [(x, 0.30, 0.13), (x, 0.02, 0.54)], 0.024, 7, weight=0.5))
        parts.append(s.rope(frame, [(x, -0.16, 0.36), (x, 0.18, 0.36)], 0.018, 6, weight=0.4))
        for y, r in ((-0.42, 0.095), (0.31, 0.12)):
            for side in (-0.022, 0.022) if y < 0 else (0,):
                parts += [s.rope(wheel_, [(x + side, y + (r - 0.014) * math.cos(a), r + (r - 0.014) * math.sin(a)) for a in np.linspace(0, TAU, 14, endpoint=False)], 0.028, 5, closed=True, weight=0.5),
                          s.turned(hub, [(0, -0.008), (r - 0.024, -0.008), (r - 0.024, 0.008), (0, 0.008)], 12, (x + side, y, r), (0, 90, 0), weight=0.5)]
    parts.append(s.rope(grip, s.curve([(-0.235, 0.41, 0.99), (-0.20, 0.46, 1.035), (0, 0.47, 1.045), (0.20, 0.46, 1.035), (0.235, 0.41, 0.99)], count=9), 0.034, 8, weight=0.6))
    for y, z in ((-0.40, 0.13), (0.30, 0.13)):
        parts.append(rod(frame, (-0.235, y, z), (0.235, y, z), 0.018, 6, weight=0.4))
    # The seat: one length of cloth from the footrest up over the edge and up the back, with sides.
    line = np.array(s.curve([(0, -0.36, 0.17), (0, -0.30, 0.33), (0, -0.235, 0.43), (0, -0.05, 0.41), (0, 0.08, 0.42), (0, 0.20, 0.62), (0, 0.31, 0.88)], count=13))
    parts.append(s.sheet(lining, lambda u, v: (lambda c: (0.43 * (u - 0.5), c[1], c[2] - 0.035 * math.sin(math.pi * u)))(line[round(v * 12)]), 6, 12, (0.43, 1.1), weight=0.9, angle=70))
    for x in (-0.22, 0.22):
        parts.append(mesh(fabric, [(x, -0.22, 0.42), (x, 0.07, 0.40), (x, 0.31, 0.88), (x, 0.24, 0.80), (x, 0.06, 0.62), (x, -0.16, 0.56)], [(0, 1, 2, 3, 4, 5)], 0.8))
    # The hood, three bows of it, and a bar across.
    pivot = np.array([0, 0.24, 0.80])

    def hood(u, v):
        a = math.radians(38 + 112 * u)
        b = math.pi * v
        n = np.array([-0.235 * math.cos(b), 0, 0]) + 0.34 * math.sin(b) ** 0.7 * np.array([0, math.cos(a), math.sin(a)])
        puff = 1 + 0.03 * abs(math.sin(math.pi * u * 3))
        return tuple(pivot + n * np.array([1, puff, puff]))

    parts.append(s.sheet(fabric, hood, 9, 10, (0.7, 0.8), weight=0.9, angle=40))
    parts.append(s.rope(p.plastic("trim", p.YELLOW), [hood(1.0, v) for v in np.linspace(0, 1, 11)], 0.014, 5, weight=0.5))
    parts.append(s.rope(grip, s.curve([(-0.225, -0.05, 0.60), (-0.20, -0.22, 0.62), (0, -0.27, 0.625), (0.20, -0.22, 0.62), (0.225, -0.05, 0.60)], count=9), 0.026, 6, weight=0.5))
    # The basket and the bag in it.
    parts.append(s.sheet(fabric, lambda u, v: (0.42 * (u - 0.5), -0.20 + 0.42 * v, 0.29 - 0.12 * (math.sin(math.pi * u) * math.sin(math.pi * v)) ** 0.4), 6, 6, (0.42, 0.42), weight=0.7))
    parts.append(s.move(s.box(p.plush("bag", (0.70, 0.10, 0.16)), (0.24, 0.20, 0.13), bevel=0.04, seg=2, weight=0.7), (0.03, 0.02, 0.18), (0, 0, 12)))
    # The rabbit: slumped to one side, one ear down.
    fur, inner = p.plush("rabbit", (0.62, 0.55, 0.50)), p.plush("rabbitpink", (0.80, 0.34, 0.40))
    at = np.array([0.03, -0.02, 0.42])
    parts += [s.turned(fur, [(0, 0), (0.055, 0.01), (0.066, 0.05), (0.05, 0.10), (0.02, 0.125), (0, 0.125)], 10, tuple(at), (-12, 8, 0), weight=1.2, angle=80), ball(fur, 0.052, tuple(at + (0.02, 0.022, 0.165)), 10, 7, weight=1.3)]
    for x, tip in ((-1, (0.0, 0.03, 0.14)), (1, (0.075, -0.02, 0.03))):
        base = at + (0.02 + 0.024 * x, 0.025, 0.205)
        parts.append(s.rope(fur, s.curve([base, base + np.array(tip) * 0.55 + (0, 0, 0.02), base + np.array(tip)], count=5), 0.034, 6, taper=[0.7, 1, 1.05, 0.9, 0.4], flat=0.5, weight=1.0))
        parts.append(s.rope(fur, [at + (0.05 * x, -0.01, 0.10), at + (0.10 * x, -0.05, 0.045)], 0.032, 6, weight=1.0))
        parts.append(s.rope(fur, [at + (0.03 * x, -0.03, 0.025), at + (0.05 * x, -0.13, 0.03)], 0.038, 6, weight=1.0))
        parts.append(ball(p.plastic("eye", p.BLACK), 0.007, tuple(at + (0.02 + 0.020 * x, -0.028, 0.175)), 6, 4, weight=0.5))
    parts.append(ball(inner, 0.009, tuple(at + (0.02, -0.030, 0.160)), 6, 4, weight=0.6))
    return parts


def bloom():
    """An open flower 0.12 m across, pale, for dyeing; its stalk's top at the origin."""
    petal, eye, verts, faces = cloth("petal", (0.95, 0.95, 0.95), rough=0.6), p.plastic("eyeyellow", (0.90, 0.50, 0.04)), [], []
    for k in range(6):
        a = TAU * k / 6
        c, n = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
        i = len(verts)
        for out, wide, z in ((0.004, 0.0, 0.002), (0.036, 0.024, 0.020), (0.036, -0.024, 0.017), (0.062, 0.0, 0.014)):
            verts.append((*(c * out + n * wide), z))
        faces += [(i, i + 3, i + 1), (i, i + 2, i + 3)]
    return [mesh(petal, verts, faces, 1.0, angle=0, smart=True), s.turned(eye, [(0.016, 0.006), (0.011, 0.020), (0, 0.025)], 6, weight=0.6)]


def leaf():
    """Three leaves from one stalk, 0.13 m."""
    green = look("cloth_leaf", None, (0.085, 0.26, 0.04), rough=0.5, patchy=0.35, patch=0.05, dirt=0.2, soft=0.0)
    verts, faces = [], []
    for a, l, up in ((0.1, 0.13, 0.06), (2.3, 0.11, 0.05), (4.3, 0.12, 0.075)):
        c, n, i = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)]), len(verts)
        for t, w, z in ((0, 0.003, 0), (0.5, 0.042, up), (0.5, -0.042, up), (0.55, 0, up * 0.72), (1, 0, up * 0.6)):
            verts.append((*(c * l * t + n * w), z))
        faces += [(i, i + 3, i + 1), (i, i + 2, i + 3), (i + 1, i + 3, i + 4), (i + 3, i + 2, i + 4)]
    return [mesh(green, verts, faces, 1.0, angle=60)]


def flower_tub():
    """A striped fibreglass tub 1.1 m across at its lip with this month's bedding spilling out of it; 0.95 m to
    the tallest bloom."""
    parts, clones, rng = [], [], random.Random(31)
    bands = ((0.36, 0.05, 0.40, 0.14, p.PURPLE, "purple"), (0.40, 0.14, 0.455, 0.27, p.CREAM, "cream"), (0.455, 0.27, 0.50, 0.40, p.PURPLE, "purple"))
    parts.append(s.turned(p.powder("black", p.BLACK), [(0.33, 0), (0.33, 0.05)], 20, weight=0.4))
    for r0, z0, r1, z1, c, name in bands:
        parts.append(s.turned(p.gloss(name, c), [(r0, z0), (r1, z1)], 24, weight=0.8))
    parts.append(s.turned(p.gloss("yellow", p.YELLOW), [(0.50, 0.40), (0.54, 0.41), (0.55, 0.44), (0.54, 0.47), (0.48, 0.475), (0.47, 0.44)], 24, weight=0.8))
    soil = look("tubsoil", None, (0.05, 0.03, 0.018), rough=0.95, patchy=0.4, patch=0.02, dirt=0.4)
    parts.append(s.turned(soil, [(0.48, 0.44), (0.30, 0.49), (0, 0.52)], 16, weight=0.4))
    high = lambda q: 0.50 + 0.26 * math.cos(min(1.0, q / 0.56) * math.pi / 2) ** 0.8  # noqa: E731
    for k in range(64):  # leaves: a mound, thick at the rim
        q, a = 0.56 * math.sqrt((k + 0.5) / 64), k * 2.39996
        z = high(q) - 0.10 - (0.09 if q > 0.5 else 0)
        clones.append(("_leaf", (q * math.cos(a), q * math.sin(a), z + rng.uniform(-0.03, 0.02)), (rng.uniform(-12, 12), 10 + 62 * (q / 0.56) ** 2, math.degrees(a) + rng.uniform(-15, 15)), (rng.uniform(0.8, 1.25), rng.uniform(0.85, 1.2), 0.9)))
    colours = ((0.85, 0.03, 0.06), (1.0, 0.18, 0.45), (1.0, 0.55, 0.04), (0.95, 0.93, 0.86), (0.45, 0.10, 0.75))
    for k in range(96):
        q, a = 0.58 * math.sqrt((k + 0.4) / 96), k * 2.39996 + 0.7
        patch = int((math.degrees(a) % 360) / 72 + 1.3 * math.sin(q * 9)) % 5
        tall = 0.10 * max(0.0, 1 - q / 0.22)
        z = high(q) + 0.012 + tall - (0.10 * ((q - 0.47) / 0.11) if q > 0.47 else 0)
        if k % 9 == 4 and q > 0.45:  # a trailing one
            q, z = q + 0.02, 0.36 + rng.uniform(-0.05, 0.05)
        c = colours[patch] if q > 0.2 else colours[2]
        tone = rng.uniform(0.8, 1.05)
        clones.append(("_bloom", (q * math.cos(a), q * math.sin(a), z), (rng.uniform(-14, 14), 8 + 66 * (q / 0.6) ** 1.6, math.degrees(a)), tuple(min(1.0, v * tone) for v in c)))
    return parts, clones


def fill(kit, want):
    add = Set(kit, want)
    add("_shell", bin_shell)
    add("_balloon", balloon)
    add("_bloom", bloom)
    add("_leaf", leaf)
    for name, make in (("park_bench", park_bench), ("park_bin_red", park_bin((0.80, 0.045, 0.04), "red")), ("park_bin_blue", park_bin((0.035, 0.22, 0.82), "blue")), ("park_lamp", park_lamp),
                       ("queue_rail", queue_rail), ("queue_post", queue_post), ("ticket_booth", ticket_booth), ("park_map", park_map), ("direction_sign", direction_sign), ("photo_board", photo_board),
                       ("balloon_bunch", balloon_bunch), ("pushchair", pushchair), ("flower_tub", flower_tub)):
        add(name, make)
