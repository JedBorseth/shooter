"""Playland's arcade: three cabinets, a racer, a claw machine, pinball, air hockey, an alley roller, the
change machine and the prize counter. Every game on them is invented here, its screen drawn as it plays."""

from __future__ import annotations

import math
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from lived_in import looks
from lived_in import shapes as s
from lived_in.looks import look
from park_props import games as g
from park_props import palette as p
from park_props.games import INK, TAU, Art, blob, lit, loft, no_back, quad, ring, rod, stamp, tube

CLOSE = {"_coin_door": 1.2, "_button": 1.5, "_stick": 1.4, "skee_ball": 0.72, "air_hockey": 0.72, "prize_counter": 0.7, "arcade_racer": 0.85, "claw_machine": 0.8,
         "pinball": 1.0, "change_machine": 0.9, "_ball_wood": 1.0}
WHITE = (1, 1, 1)


def black(name="black", rough=0.5):
    return look(f"cab_{name}", None, (0.022, 0.022, 0.026), rough=rough, patchy=0.12, patch=0.1, worn=(0.12, 0.10, 0.09), wear=0.2, dirt=0.4)


def trim(name, colour):
    """The soft edging let into a cabinet's sides."""
    return look(f"trim_{name}", None, colour, rough=0.4, patchy=0.05, dirt=0.4)


def flank(look_, outline, x, out, rect, weight=1.0, thick=0.02):
    """A cabinet's side. Its picture reads the right way from outside: the front edge is at the picture's
    left on the right side (out = 1) and at its right on the left one."""
    obj = g.side(look_, outline, x, thick, out, rect, weight)
    if out < 0:
        for loop in obj.data.uv_layers["prn"].data:
            if loop.uv[0] > -5:
                loop.uv = (1 - loop.uv[0], loop.uv[1])
    return obj


def body(outline, w, sides, edge, faces, rect, side_weight=0.5):
    """A cabinet: two cut sides, a coloured edge round each, and `faces` between them from the front foot
    up and over: (look, (y, z), (y, z), print, weight)."""
    parts = []
    for out, look_ in zip((1, -1), sides):
        parts.append(flank(look_, outline, out * w / 2, out, rect, side_weight))
        parts.append(s.rope(edge, [(out * (w / 2 - 0.010), y, z) for y, z in outline], 0.028, 4, closed=True, weight=0.5))
    x = w / 2 - 0.019
    for look_, (y0, z0), (y1, z1), prn, weight in faces:
        parts.append(quad(look_, (-x, y0, z0), (x, y0, z0), (x, y1, z1), (-x, y1, z1), prn, weight))
    return parts


def screen(name, y0, z0, y1, z1, w, h, up=0.5, bulge=0.012, out=0.004, surround=0.035):
    """A lit picture let into the face from (y0, z0) to (y1, z1), `w` by `h`, in a black surround."""
    a, b = np.array((0, y0, z0)), np.array((0, y1, z1))
    way = (b - a) / np.linalg.norm(b - a)
    front = np.array((0, -way[2], way[1]))
    middle = a + (b - a) * up + front * out
    x = np.array((1.0, 0, 0))

    def corner(sx, sz, grow=0.0, lift=0.0):
        return middle + x * sx * (w / 2 + grow) + way * sz * (h / 2 + grow) + front * lift

    corners = [corner(-1, -1), corner(1, -1), corner(1, 1), corner(-1, 1)]
    parts = [quad(lit(name, prn=name, rough=0.08), *corners, True, 2.6, n=(4, 3), bulge=bulge)]
    edge = black("bezel", 0.35)
    if surround:
        ring_ = [corner(sx, sz, surround, 0.022) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for i in range(4):
            j = (i + 1) % 4
            parts.append(quad(edge, ring_[i], ring_[j], corners[j], corners[i], weight=0.5))
    return parts


# Small parts --------------------------------------------------------------------


def coin_door():
    """Its back at y = 0, its foot at its origin."""
    parts = [s.box(p.powder("coin", (0.035, 0.035, 0.04)), (0.26, 0.016, 0.32), (0, -0.008, 0), bevel=0.004), s.box(black(), (0.225, 0.008, 0.10), (0, -0.018, 0.025), bevel=0.002)]
    for sx in (-1, 1):
        parts.append(s.box(p.steel(), (0.075, 0.014, 0.095), (sx * 0.055, -0.020, 0.175), bevel=0.004))
        parts.append(quad(lit("coin", prn="coin_slot"), (sx * 0.055 - 0.026, -0.0275, 0.184), (sx * 0.055 + 0.026, -0.0275, 0.184), (sx * 0.055 + 0.026, -0.0275, 0.262), (sx * 0.055 - 0.026, -0.0275, 0.262), True, 1.6))
        parts.append(s.box(p.chrome(), (0.045, 0.004, 0.05), (sx * 0.055, -0.024, 0.04), bevel=0.001))
    parts.append(s.turned(p.chrome(), [(0.011, 0), (0.011, 0.010), (0, 0.011)], 8, (0, -0.016, 0.150), (90, 0, 0)))
    return parts


def button():
    return [s.turned(p.plastic("button", (0.85, 0.85, 0.85), rough=0.25), [(0.0185, 0.0), (0.0180, 0.006), (0.0125, 0.010), (0, 0.0105)], 8, angle=60)]


def stick():
    return [s.turned(black(), [(0.030, 0.0), (0.026, 0.005), (0, 0.006)], 10), rod(p.chrome(), (0, 0, 0.004), (0.004, -0.004, 0.066), 0.010, 6),
            blob(p.plastic("button", (0.85, 0.85, 0.85), rough=0.25), (0.0185,) * 3, (0.005, -0.005, 0.078), n=(9, 6))]


def controls(place, tilt, inks, players=2):
    """Clones of sticks and buttons on a deck: `place(x, t)` is the point `t` of the way up it."""
    out = []
    for k in range(players):
        x = (-0.21, 0.09)[k] if players == 2 else -0.17
        out.append(("_stick", place(x, 0.45), (tilt, 0, 0), inks[k]))
        for i in range(6):
            out.append(("_button", place(x + 0.085 + 0.040 * (i % 3), (0.34 if i < 3 else 0.62) + 0.06 * (i % 3 == 1)), (tilt, 0, 0), inks[k] if i < 3 else inks[(k + 1) % 2]))
        out.append(("_button", place(x + 0.02, 0.88), (tilt, 0, 0), (1, 1, 1)))
    return out


def on(a, b):
    """The point `t` of the way up a face from a to b, both (y, z), at x."""
    return lambda x, t: (x, a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def slope(a, b):
    return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))


# Cabinets -----------------------------------------------------------------------

A = [(-0.31, 0.0), (-0.31, 0.66), (-0.42, 0.79), (-0.42, 0.91), (-0.15, 0.985), (0.03, 1.46), (-0.25, 1.53), (-0.29, 1.79), (0.36, 1.79), (0.41, 1.70), (0.41, 0.0)]
DECK_A = ((-0.408, 0.898), (-0.135, 0.972))


def cabinet_a():
    """MEGA GULL ATTACK: the upright everyone grew up with."""
    dark, red = black(), p.gloss("cab_red", (0.70, 0.03, 0.02))
    faces = [(dark, (-0.29, 0.0), (-0.29, 0.10), None, 0.4), (p.gloss("cab_front_a", (0.03, 0.03, 0.05), "front_gull"), (-0.297, 0.10), (-0.297, 0.655), True, 0.9),
             (red, (-0.297, 0.655), (-0.405, 0.785), None, 0.5), (red, (-0.405, 0.785), DECK_A[0], None, 0.6), (p.gloss("deck_a", (0.03, 0.03, 0.05), "deck_gull"), *DECK_A, True, 1.3),
             (p.gloss("bezel_a", (0.02, 0.02, 0.025), "bezel_gull"), (-0.135, 0.972), (0.042, 1.445), True, 0.9), (dark, (0.042, 1.445), (-0.235, 1.515), None, 0.5),
             (lit("marquee_gull", prn="marquee_gull"), (-0.235, 1.515), (-0.274, 1.775), True, 2.0), (dark, (-0.274, 1.775), (0.35, 1.775), None, 0.3), (dark, (0.395, 1.70), (0.395, 0.0), None, 0.2)]
    parts = body(A, 0.73, [p.gloss(f"side_a{q}", (0.80, 0.78, 0.72), f"side_gull_{q}") for q in "rl"], trim("yellow", (0.90, 0.55, 0.02)), faces, (-0.42, 0.0, 0.41, 1.79))
    parts += screen("screen_gull", -0.135, 0.972, 0.042, 1.445, 0.50, 0.375, 0.52)
    for sx in (-1, 1):
        parts.append(s.turned(black("grille"), [(0.045, 0.0), (0.040, 0.004), (0, 0.002)], 12, (sx * 0.19, -0.10, 1.478), (166, 0, 0)))
        parts.append(rod(p.chrome(), (sx * 0.355, -0.2425, 1.518), (sx * 0.355, -0.2815, 1.772), 0.012, 4, weight=0.5))
    return parts


B = [(-0.25, 0.0), (-0.27, 0.58), (-0.40, 0.69), (-0.42, 0.76), (-0.40, 0.80), (-0.18, 0.86), (0.00, 1.52), (-0.04, 1.62), (0.02, 1.67), (0.26, 1.67), (0.37, 1.30), (0.41, 0.70), (0.33, 0.0)]
DECK_B = ((-0.390, 0.792), (-0.165, 0.852))


def cabinet_b():
    """NOODLE NINJA: a pale moulded sit-at cabinet with a big leaning screen and a lit sign on top."""
    shell, pink, dark = p.gloss("shell", (0.80, 0.80, 0.82)), p.gloss("shell_pink", (0.95, 0.16, 0.40)), black()
    faces = [(dark, (-0.232, 0.0), (-0.234, 0.07), None, 0.4), (shell, (-0.236, 0.07), (-0.253, 0.57), None, 0.5), (pink, (-0.253, 0.57), (-0.390, 0.692), None, 0.5), (pink, (-0.390, 0.692), DECK_B[0], None, 0.6),
             (p.gloss("deck_b", (0.80, 0.80, 0.82), "deck_noodle"), *DECK_B, True, 1.3), (dark, (-0.165, 0.852), (0.014, 1.515), None, 0.5), (pink, (0.014, 1.515), (-0.025, 1.615), None, 0.6), (shell, (-0.025, 1.615), (0.022, 1.655), None, 0.5),
             (shell, (0.022, 1.655), (0.25, 1.655), None, 0.4), (shell, (0.25, 1.655), (0.355, 1.30), None, 0.25), (shell, (0.355, 1.30), (0.395, 0.70), None, 0.25), (shell, (0.395, 0.70), (0.315, 0.0), None, 0.2)]
    parts = body(B, 0.73, [p.gloss(f"side_b{q}", (0.80, 0.80, 0.82), f"side_noodle_{q}") for q in "rl"], trim("cyan", (0.02, 0.62, 0.75)), faces, (-0.42, 0.0, 0.41, 1.67))
    parts += screen("screen_noodle", -0.165, 0.852, 0.014, 1.515, 0.60, 0.50, 0.50, surround=0.045)
    sign = s.box(p.gloss("shell_pink", (0.95, 0.16, 0.40)), (0.70, 0.12, 0.17), (0, 0.10, 1.65), (0, 0, 0), 0.02, 2)
    parts += [sign, quad(lit("marquee_noodle", prn="marquee_noodle"), (-0.325, 0.038, 1.668), (0.325, 0.038, 1.668), (0.325, 0.038, 1.803), (-0.325, 0.038, 1.803), True, 2.0)]
    return parts


C = [(-0.41, 0.0), (-0.41, 0.10), (-0.24, 0.16), (-0.24, 0.70), (-0.38, 0.80), (-0.38, 1.00), (-0.16, 1.05), (-0.04, 1.50), (-0.34, 1.55), (-0.41, 1.79), (0.41, 1.79), (0.41, 0.0)]
DECK_C = ((-0.367, 0.988), (-0.145, 1.038))


def cabinet_c():
    """ZOMBIE BRUNCH: a light-gun game, two plastic guns in their holsters and a step to stand on."""
    dark, green = black(), p.gloss("cab_green", (0.10, 0.55, 0.06))
    faces = [(dark, (-0.397, 0.0), (-0.397, 0.095), None, 0.5), (p.gloss("tread", (0.05, 0.05, 0.05), "tread"), (-0.397, 0.095), (-0.228, 0.155), True, 0.9), (p.gloss("cab_front_c", (0.10, 0.03, 0.20), "front_brunch"), (-0.228, 0.155), (-0.228, 0.695), True, 0.9),
             (green, (-0.228, 0.695), (-0.367, 0.795), None, 0.5), (p.gloss("gun_front", (0.10, 0.03, 0.20), "gun_front"), (-0.367, 0.795), DECK_C[0], True, 1.0), (green, *DECK_C, None, 0.8),
             (p.gloss("bezel_c", (0.02, 0.02, 0.025), "bezel_brunch"), (-0.145, 1.038), (-0.028, 1.488), True, 0.9), (dark, (-0.028, 1.488), (-0.327, 1.538), None, 0.5), (lit("marquee_brunch", prn="marquee_brunch"), (-0.327, 1.538), (-0.396, 1.776), True, 2.0),
             (dark, (-0.396, 1.776), (0.40, 1.776), None, 0.25), (dark, (0.397, 1.776), (0.397, 0.0), None, 0.2)]
    parts = body(C, 0.75, [p.gloss(f"side_c{q}", (0.10, 0.03, 0.20), f"side_brunch_{q}") for q in "rl"], trim("green", (0.12, 0.70, 0.05)), faces, (-0.41, 0.0, 0.41, 1.79))
    parts += screen("screen_brunch", -0.145, 1.038, -0.028, 1.488, 0.56, 0.37, 0.52)
    for sx, colour in ((-1, (0.95, 0.24, 0.01)), (1, (0.01, 0.28, 0.90))):
        toy = p.gloss("gun_l" if sx < 0 else "gun_r", colour)
        shape = [(-0.115, 0.030), (0.045, 0.030), (0.050, 0.012), (0.066, -0.020), (0.074, -0.088), (0.036, -0.094), (0.022, -0.028), (0.000, -0.034), (-0.022, -0.014), (-0.115, -0.010)]
        gun = [s.plate(toy, shape, 0.036, (0, 0.018, 0), (90, 0, 0), bevel=0.006), s.turned(dark, [(0.016, 0), (0.016, 0.022), (0.009, 0.022), (0.009, 0.012), (0, 0.012)], 9, (-0.112, 0, 0.010), (0, -90, 0)),
               s.box(dark, (0.12, 0.014, 0.012), (-0.035, 0, 0.029)), s.plate(dark, [(-0.018, -0.016), (-0.004, -0.018), (-0.008, -0.040)], 0.010, (0, 0.005, 0), (90, 0, 0))]
        for q in gun:
            parts.append(s.move(q, (sx * 0.185, -0.405, 0.905), (0, 52, 0) if sx > 0 else (0, 48, 0)))
        parts.append(s.box(dark, (0.10, 0.045, 0.10), (sx * 0.185 - 0.035, -0.388, 0.80), bevel=0.006))
        cable = s.curve([(sx * 0.185 + 0.03, -0.405, 0.82), (sx * 0.20 + 0.05, -0.43, 0.62), (sx * 0.17, -0.38, 0.50), (sx * 0.10, -0.235, 0.56)], count=9)
        parts.append(s.rope(p.rubber(), cable, 0.013, 5))
    return parts


R = [(0.10, 0.09), (0.12, 0.60), (0.00, 0.72), (0.00, 0.86), (0.20, 0.94), (0.33, 1.50), (0.14, 1.56), (0.09, 1.87), (0.78, 1.87), (0.84, 1.70), (0.84, 0.09)]


def racer():
    """TROLLEY DASH: a bucket seat on its deck before a big screen."""
    dark, red, teal = black(), p.gloss("racer_red", p.RED), p.gloss("racer_teal", p.TEAL)
    parts = [s.box(dark, (0.86, 1.70, 0.075), (0, 0, 0), bevel=0.010, weight=0.45), s.box(p.gloss("tread_r", (0.05, 0.05, 0.05), "tread"), (0.62, 0.60, 0.012), (0, -0.14, 0.074), prn="top", weight=0.7)]
    for sx in (-1, 1):
        parts.append(s.box(red, (0.075, 1.68, 0.05), (sx * 0.385, 0, 0.07), bevel=0.012, seg=2, weight=0.6))
    faces = [(p.gloss("front_r", (0.03, 0.03, 0.05), "front_trolley"), (0.113, 0.09), (0.133, 0.595), True, 0.8), (teal, (0.133, 0.595), (0.014, 0.715), None, 0.5), (teal, (0.014, 0.715), (0.014, 0.85), None, 0.6), (dark, (0.014, 0.85), (0.212, 0.928), None, 0.6),
             (p.gloss("bezel_r", (0.02, 0.02, 0.025), "bezel_trolley"), (0.212, 0.928), (0.344, 1.488), True, 0.7), (dark, (0.344, 1.488), (0.155, 1.546), None, 0.4), (lit("marquee_trolley", prn="marquee_trolley"), (0.155, 1.546), (0.105, 1.856), True, 1.9),
             (dark, (0.105, 1.856), (0.77, 1.856), None, 0.25), (dark, (0.826, 1.70), (0.826, 0.09), None, 0.2)]
    parts += body(R, 0.86, [p.gloss(f"side_r{q}", (0.01, 0.30, 0.26), f"side_trolley_{q}") for q in "rl"], trim("yellow", (0.90, 0.55, 0.02)), faces, (0.0, 0.09, 0.84, 1.87))
    parts += screen("screen_trolley", 0.212, 0.928, 0.344, 1.488, 0.66, 0.46, 0.52)
    # Wheel, column, gear stick, pedals.
    grip, spoke = p.rubber("grip", (0.03, 0.03, 0.032)), p.steel()
    wheel = [s.rope(grip, ring((0, 0, 0), 0.152, n=20), 0.030, 7, closed=True), s.turned(red, [(0.050, -0.010), (0.052, 0.010), (0.040, 0.022), (0, 0.024)], 14)]
    for a in (90, 210, 330):
        c, d = math.cos(math.radians(a)), math.sin(math.radians(a))
        wheel.append(rod(spoke, (0.04 * c, 0.04 * d, 0), (0.148 * c, 0.148 * d, 0), 0.026, 6, flat=0.35))
    parts += [s.move(q, (0, -0.125, 0.885), (58, 0, 0)) for q in wheel]
    parts.append(rod(dark, (0, -0.115, 0.880), (0, 0.06, 0.775), 0.055, 8))
    parts += [s.box(dark, (0.09, 0.16, 0.05), (0.31, 0.06, 0.86), (20, 0, 0), bevel=0.01), rod(p.chrome(), (0.31, 0.04, 0.90), (0.31, 0.015, 1.02), 0.012, 6), blob(p.gloss("racer_red", p.RED), (0.026, 0.026, 0.030), (0.31, 0.012, 1.035), n=(9, 6))]
    for x, w in ((-0.09, 0.10), (0.09, 0.07)):
        parts += [s.box(p.steel(), (w, 0.012, 0.15), (x, 0.06, 0.12), (-28, 0, 0), bevel=0.003), rod(dark, (x, 0.09, 0.17), (x, 0.13, 0.20), 0.02, 5)]
    # The seat.
    hide, stripe = p.vinyl("racer", (0.035, 0.035, 0.04)), p.vinyl("racer_red", (0.72, 0.03, 0.03))
    parts += [s.box(dark, (0.34, 0.36, 0.20), (0, -0.52, 0.07), bevel=0.012, weight=0.5), s.box(p.gloss("racer_red", p.RED), (0.52, 0.52, 0.05), (0, -0.52, 0.255), bevel=0.018, seg=2, weight=0.7)]
    parts.append(blob(hide, (0.225, 0.235, 0.075), (0, -0.50, 0.335), n=(16, 8), bumps=[((0, 0, 1), -0.35, 3)]))
    back = [blob(hide, (0.215, 0.075, 0.345), (0, 0, 0.33), n=(16, 10), bumps=[((0, -1, 0), -0.30, 3)]), blob(stripe, (0.120, 0.045, 0.085), (0, -0.028, 0.735), n=(12, 7)),
            s.box(p.gloss("racer_red", p.RED), (0.40, 0.035, 0.66), (0, 0.045, 0.02), bevel=0.016, seg=2, weight=0.6)]
    for sx in (-1, 1):
        back.append(tube(stripe, [(sx * 0.175, -0.02, 0.06), (sx * 0.225, -0.055, 0.24), (sx * 0.215, -0.045, 0.46), (sx * 0.145, -0.02, 0.63)], 0.070, [0.6, 1, 1.05, 1.05, 1, 0.9, 0.5], 8))
        parts.append(tube(stripe, [(sx * 0.19, -0.70, 0.37), (sx * 0.235, -0.56, 0.385), (sx * 0.225, -0.38, 0.375), (sx * 0.17, -0.28, 0.35)], 0.072, [0.6, 1, 1.05, 1, 0.9, 0.5], 8))
    parts += [s.move(q, (0, -0.70, 0.32), (12, 0, 0)) for q in back]
    return parts


# Prizes behind glass ------------------------------------------------------------


def glass():
    return looks.shared("glass")


def pane(a, b, c, d):
    return quad(glass(), a, b, c, d)


def claw():
    """GRABBY CRAB: toys heaped behind glass on three sides, and the claw over them."""
    body_, frame, dark = p.gloss("claw_base", (0.95, 0.20, 0.42)), p.gloss("claw_frame", (0.80, 0.78, 0.74)), black()
    w, y0, y1, lo, hi = 0.93, -0.30, 0.465, 0.86, 1.70
    front, back = -0.465, 0.465
    parts = [quad(p.gloss("claw_front", (0.95, 0.20, 0.42), "claw_front"), (-w / 2, front, 0.05), (w / 2, front, 0.05), (w / 2, front, 0.74), (-w / 2, front, 0.74), True, 1.1)]
    for q, sx in (("r", 1), ("l", -1)):
        a, b = ((sx * w / 2, front, 0.05), (sx * w / 2, back, 0.05)) if sx > 0 else ((sx * w / 2, back, 0.05), (sx * w / 2, front, 0.05))
        art = p.gloss("claw_side", (0.95, 0.20, 0.42), "claw_side")
        parts.append(quad(art, a, b, (*b[:2], lo - 0.04), (*a[:2], lo - 0.04), True, 0.7))
        a, b = ((sx * w / 2, y0, lo - 0.04), (sx * w / 2, back, lo - 0.04)) if sx > 0 else ((sx * w / 2, back, lo - 0.04), (sx * w / 2, y0, lo - 0.04))
        parts.append(quad(frame, a, b, (*b[:2], lo), (*a[:2], lo), None, 0.6))
        parts.append(pane((*a[:2], lo), (*b[:2], lo), (*b[:2], hi), (*a[:2], hi)))
    parts += [quad(body_, (w / 2, back, 0.0), (-w / 2, back, 0.0), (-w / 2, back, 1.98), (w / 2, back, 1.98), None, 0.18), s.box(dark, (0.88, 0.88, 0.055), (0, 0, 0), weight=0.4)]
    # The desk: stick, button, token slot.
    parts.append(quad(p.gloss("claw_desk", (0.03, 0.03, 0.05), "claw_desk"), (-w / 2, front, 0.74), (w / 2, front, 0.74), (w / 2, y0, 0.82), (-w / 2, y0, 0.82), True, 1.3))
    parts.append(quad(frame, (-w / 2, y0, 0.82), (w / 2, y0, 0.82), (w / 2, y0, lo), (-w / 2, y0, lo), None, 0.6))
    parts.append(pane((-w / 2, y0, lo), (w / 2, y0, lo), (w / 2, y0, hi), (-w / 2, y0, hi)))
    # The prize flap, and the walled chute over it.
    parts += [s.box(p.chrome(), (0.30, 0.02, 0.25), (-0.24, front - 0.006, 0.17), bevel=0.006, weight=0.7), s.box(dark, (0.25, 0.012, 0.20), (-0.24, front - 0.018, 0.19), (4, 0, 0), bevel=0.004)]
    for a, b in (((-0.10, y0 + 0.01), (-0.10, y0 + 0.30)), ((-0.10, y0 + 0.30), (-0.45, y0 + 0.30))):
        parts.append(pane((*a, lo), (*b, lo), (*b, lo + 0.26), (*a, lo + 0.26)))
        parts.append(rod(p.chrome(), (*a, lo + 0.262), (*b, lo + 0.262), 0.012, 4, weight=0.5))
    parts.append(quad(dark, (-0.45, y0 + 0.01, lo + 0.004), (-0.10, y0 + 0.01, lo + 0.004), (-0.10, y0 + 0.30, lo + 0.004), (-0.45, y0 + 0.30, lo + 0.004), None, 0.4))
    parts.append(quad(p.gloss("claw_floor", (0.25, 0.75, 0.90)), (-w / 2, y0, lo), (w / 2, y0, lo), (w / 2, y1, lo), (-w / 2, y1, lo), None, 0.4))
    parts.append(quad(p.gloss("claw_back", (0.30, 0.70, 0.95), "claw_back"), (-w / 2 + 0.01, back - 0.012, lo), (w / 2 - 0.01, back - 0.012, lo), (w / 2 - 0.01, back - 0.012, hi), (-w / 2 + 0.01, back - 0.012, hi), True, 0.7))
    for sx in (-1, 1):
        for y in (y0 + 0.012, back - 0.02):
            parts.append(s.box(frame, (0.035, 0.035, hi - lo + 0.02), (sx * (w / 2 - 0.016), y, lo - 0.01), bevel=0.004, weight=0.7))
        parts.append(quad(lit("tube_white", (1.0, 0.92, 0.95)), (sx * 0.43 - 0.012, y0 + 0.031, lo + 0.02), (sx * 0.43 + 0.012, y0 + 0.031, lo + 0.02), (sx * 0.43 + 0.012, y0 + 0.031, hi - 0.02), (sx * 0.43 - 0.012, y0 + 0.031, hi - 0.02), None, 0.4))
        parts[-1].data.flip_normals()
    # The head: lit all round.
    top = [(y0 - 0.045, hi - 0.01), (y0 - 0.075, 1.985)]
    lamp = lit("marquee_crab", prn="marquee_crab")
    parts.append(quad(lamp, (-w / 2, *top[0]), (w / 2, *top[0]), (w / 2, *top[1]), (-w / 2, *top[1]), True, 1.8))
    parts.append(quad(lit("ceiling", (1.0, 0.80, 0.88)), (-w / 2, back, hi - 0.011), (w / 2, back, hi - 0.011), (w / 2, top[0][0], hi - 0.011), (-w / 2, top[0][0], hi - 0.011), None, 0.25))
    parts.append(quad(dark, (-w / 2, top[1][0], 1.985), (w / 2, top[1][0], 1.985), (w / 2, back, 1.985), (-w / 2, back, 1.985), None, 0.3))
    for sx in (-1, 1):
        parts.append(g.side(p.gloss("claw_base", (0.95, 0.20, 0.42)), [top[0], top[1], (back, 1.985), (back, hi - 0.01)], sx * w / 2, 0.012, sx, None, 0.5))
        parts.append(rod(p.gloss("claw_gold", p.GOLD), (sx * w / 2, *top[0]), (sx * w / 2, *top[1]), 0.026, 6, weight=0.6))
    for z, y in ((top[0][1], top[0][0]), (1.985, top[1][0])):
        parts.append(rod(p.gloss("claw_gold", p.GOLD), (-w / 2, y, z), (w / 2, y, z), 0.026, 6, weight=0.6))
    # The gantry and the claw.
    cx, cy, cz = 0.10, 0.10, 1.36
    for sx in (-1, 1):
        parts.append(s.box(p.steel(), (0.025, 0.72, 0.03), (sx * 0.42, 0.08, 1.645), weight=0.5))
    parts += [s.box(p.steel(), (0.84, 0.05, 0.022), (0, cy, 1.640), weight=0.6), s.box(p.gloss("claw_gold", p.GOLD), (0.12, 0.11, 0.06), (cx, cy, 1.585), bevel=0.008), rod(dark, (cx, cy, 1.59), (cx, cy, cz + 0.09), 0.012, 6),
              s.turned(p.chrome(), [(0.022, 0.0), (0.045, 0.012), (0.048, 0.055), (0.030, 0.085), (0, 0.095)], 12, (cx, cy, cz))]
    for k in range(3):
        a = TAU * k / 3 + 0.5
        c, d = math.cos(a), math.sin(a)
        prong = s.curve([(cx + 0.030 * c, cy + 0.030 * d, cz + 0.02), (cx + 0.105 * c, cy + 0.105 * d, cz - 0.02), (cx + 0.115 * c, cy + 0.115 * d, cz - 0.10), (cx + 0.055 * c, cy + 0.055 * d, cz - 0.165)], count=8)
        parts.append(s.rope(p.chrome(), prong, 0.020, 5, flat=0.6, taper=[1, 1, 1, 1, 1, 0.95, 0.85, 0.5]))
    return parts


def heap():
    """The toys in the claw machine, as they fell."""
    t, rng, out = g.TOY_INK, random.Random(21), []
    spots = [("_ted_small", 0.26, -0.12, 0.00, "pink"), ("_octopus", 0.05, -0.18, 0.00, "teal"), ("_bunny", 0.36, 0.08, 0.03, "blue"), ("_ball_small", 0.13, 0.02, 0.01, None), ("_penguin", 0.26, 0.24, 0.05, "purple"),
             ("_ball", 0.02, 0.22, 0.0, None), ("_octopus", -0.18, 0.16, 0.02, "orange"), ("_ball_small", -0.34, 0.12, 0.00, None), ("_bunny", -0.34, 0.32, 0.03, "yellow"), ("_duck_7", 0.33, -0.22, 0.00, None),
             ("_banana", -0.12, 0.34, 0.04, None), ("_duck_13", -0.05, 0.03, 0.01, None), ("_ted_small", 0.38, 0.36, 0.06, "green"), ("_octopus", 0.17, 0.12, 0.13, "red"), ("_ball_small", 0.10, 0.37, 0.08, None), ("_penguin", 0.02, -0.06, 0.02, "blue")]
    for name, x, y, z, ink in spots:
        out.append((name, (x, y, 0.862 + z), (rng.uniform(-24, 18), rng.uniform(-26, 26), rng.uniform(-50, 50)), t[ink] if ink else WHITE))
    return out


def claw_clones():
    a, b = (-0.465, 0.74), (-0.30, 0.82)
    tilt = slope(a, b)
    return heap() + [("_stick", on(a, b)(0.02, 0.5), (tilt, 0, 0), (1, 0.05, 0.05)), ("_button", on(a, b)(0.13, 0.5), (tilt, 0, 0), (1, 0.75, 0.05)), ("_coin_door", (0.23, -0.465, 0.16), 0, WHITE)]


def change():
    """The change machine: notes in, tokens out."""
    shell, dark = p.gloss("change", (0.02, 0.10, 0.42)), black()
    parts = [quad(p.gloss("change_front", (0.02, 0.10, 0.42), "change_front"), (-0.29, -0.215, 0.08), (0.29, -0.215, 0.08), (0.29, -0.215, 1.34), (-0.29, -0.215, 1.34), True, 1.3), s.box(dark, (0.56, 0.41, 0.085), (0, 0, 0), weight=0.4),
             quad(lit("marquee_change", prn="marquee_change"), (-0.29, -0.215, 1.34), (0.29, -0.215, 1.34), (0.29, -0.175, 1.58), (-0.29, -0.175, 1.58), True, 1.9), quad(shell, (-0.29, -0.175, 1.58), (0.29, -0.175, 1.58), (0.29, 0.215, 1.60), (-0.29, 0.215, 1.60), None, 0.4),
             quad(shell, (0.29, 0.215, 0.0), (-0.29, 0.215, 0.0), (-0.29, 0.215, 1.60), (0.29, 0.215, 1.60), None, 0.2)]
    for sx in (-1, 1):
        parts.append(g.side(shell, [(-0.22, 0.08), (-0.22, 1.34), (-0.18, 1.59), (0.215, 1.605), (0.215, 0.08)], sx * 0.302, 0.013, sx, None, 0.4))
        parts.append(rod(p.chrome(), (sx * 0.297, -0.218, 0.08), (sx * 0.297, -0.218, 1.34), 0.014, 5, weight=0.5))
        parts.append(rod(p.chrome(), (sx * 0.297, -0.218, 1.34), (sx * 0.297, -0.178, 1.585), 0.014, 5, weight=0.5))
    parts += [s.box(p.steel(), (0.17, 0.035, 0.12), (-0.12, -0.232, 0.98), bevel=0.006), s.box(lit("slot_green", (0.10, 1.0, 0.25)), (0.10, 0.010, 0.018), (-0.12, -0.252, 1.035), weight=0.8), s.box(p.steel(), (0.17, 0.035, 0.12), (0.12, -0.232, 0.98), bevel=0.006),
              s.box(lit("slot_green", (0.10, 1.0, 0.25)), (0.10, 0.010, 0.018), (0.12, -0.252, 1.035), weight=0.8)]
    # The cup, with somebody's tokens left in it.
    parts += [s.box(p.steel(), (0.30, 0.10, 0.02), (0, -0.262, 0.60), bevel=0.004), s.box(p.steel(), (0.30, 0.014, 0.075), (0, -0.305, 0.605), bevel=0.004), quad(dark, (-0.14, -0.2165, 0.62), (0.14, -0.2165, 0.62), (0.14, -0.2165, 0.78), (-0.14, -0.2165, 0.78), None, 0.6)]
    for sx in (-1, 1):
        parts.append(s.box(p.steel(), (0.014, 0.10, 0.075), (sx * 0.143, -0.262, 0.605), bevel=0.003))
    gold, rng = look("token", None, (0.80, 0.52, 0.14), rough=0.25, metal=1.0, patchy=0.2, patch=0.01, dirt=0.3), random.Random(2)
    for k in range(7):
        parts.append(s.turned(gold, [(0.013, 0.0), (0.013, 0.0025), (0, 0.0025)], 8, (rng.uniform(-0.10, 0.10), rng.uniform(-0.29, -0.235), 0.622 + 0.002 * (k % 3)), (rng.uniform(-14, 14), rng.uniform(-14, 14), 0)))
    return parts


# Tables and lanes ---------------------------------------------------------------


def rrect(w, d, r, n=5):
    """A rectangle with round corners, counter-clockwise from the middle of its back."""
    pts = [(0.0, d / 2)]
    for cx, cy, a0 in ((-w / 2 + r, d / 2 - r, 90), (-w / 2 + r, -d / 2 + r, 180), (w / 2 - r, -d / 2 + r, 270), (w / 2 - r, d / 2 - r, 0)):
        pts += [(cx + r * math.cos(math.radians(a0 + 90 * t)), cy + r * math.sin(math.radians(a0 + 90 * t))) for t in np.linspace(0, 1, n)]
        if a0 == 180:
            pts.append((0.0, -d / 2))
    return np.array(pts)


def hockey():
    """PUCK DUCK. Long side to the front."""
    out_ = rrect(2.24, 1.19, 0.16)
    dark, rail = black(), p.gloss("rail", (0.95, 0.42, 0.02))
    parts = [loft(p.gloss("hockey_skirt", (0.02, 0.10, 0.42), "hockey_skirt"), out_, [(-0.05, 0.30), (0.0, 0.70)], prn=True), loft(rail, out_, [(0.0, 0.69), (0.022, 0.705), (0.030, 0.745), (0.022, 0.785), (0.0, 0.800), (-0.050, 0.800), (-0.062, 0.790), (-0.064, 0.735)], weight=0.8),
             s.plate(dark, [tuple(q) for q in out_ * 0.93], 0.02, (0, 0, 0.30), weight=0.2)]
    top = s.plate(p.gloss("ice", (0.80, 0.82, 0.84), "hockey_ice", rough=0.12, wear=0.0), [tuple(q) for q in rrect(2.13, 1.08, 0.11)], 0.01, (0, 0, 0.735), weight=0.95)
    parts.append(stamp(top, (-1.065, -0.54, 1.065, 0.54), "top", 0.9))
    for sx in (-1, 1):
        parts.append(s.box(dark, (0.012, 0.36, 0.030), (sx * 1.052, 0, 0.7452), weight=0.6))
        parts.append(s.box(dark, (0.03, 0.30, 0.11), (sx * 1.095, 0, 0.48), (0, sx * 7, 0), bevel=0.005, weight=0.5))
        for sy in (-1, 1):
            parts.append(s.box(p.powder("hockey_leg", (0.03, 0.03, 0.035)), (0.13, 0.13, 0.31), (sx * 0.86, sy * 0.38, 0), bevel=0.010, weight=0.5, taper=0.8))
            parts.append(s.turned(p.rubber(), [(0.045, 0), (0.045, 0.02), (0, 0.021)], 8, (sx * 0.86, sy * 0.38, 0), weight=0.5))
    parts.append(quad(lit("hockey_score", prn="hockey_score"), (-0.13, -0.5835, 0.545), (0.13, -0.5835, 0.545), (0.13, -0.5915, 0.625), (-0.13, -0.5915, 0.625), True, 1.8))
    puck = s.turned(p.plastic("puck", (0.90, 0.05, 0.05), rough=0.3), [(0.036, 0.0), (0.038, 0.003), (0.036, 0.008), (0, 0.008)], 16, (0.22, -0.13, 0.7455))
    return [*parts, puck]


def striker_mallet():
    return [s.turned(p.plastic("button", (0.85, 0.85, 0.85), rough=0.25), [(0.048, 0.0), (0.051, 0.006), (0.050, 0.022), (0.036, 0.026), (0.018, 0.028), (0.016, 0.050), (0.022, 0.066), (0.014, 0.076), (0, 0.078)], 14, weight=1.2)]


S = [(-1.48, 0.0), (-1.48, 0.54), (-1.42, 0.60), (0.36, 0.68), (0.44, 0.76), (0.48, 1.52), (0.36, 1.60), (0.36, 2.08), (1.48, 2.08), (1.48, 0.0)]


def alley():
    """ALLEY ROLLER: a lane, a hump, and rings to drop the ball in."""
    dark, red, w = black(), p.gloss("alley_red", p.RED), 0.90
    x = w / 2 - 0.025
    faces = [(p.gloss("alley_front", (0.02, 0.10, 0.42), "alley_front"), (-1.468, 0.0), (-1.468, 0.535), True, 0.9), (dark, (0.348, 1.594), (0.348, 1.60), None, 0.4), (lit("marquee_alley", prn="marquee_alley"), (0.372, 1.60), (0.372, 2.065), True, 1.7),
             (dark, (0.372, 2.065), (1.47, 2.065), None, 0.2), (dark, (1.468, 2.07), (1.468, 0.0), None, 0.12), (dark, (1.45, 1.605), (0.372, 1.605), None, 0.2)]
    parts = body(S, w, [p.gloss(f"side_s{q}", (0.02, 0.10, 0.42), f"side_alley_{q}") for q in "rl"], trim("yellow", (0.90, 0.55, 0.02)), faces, (-1.48, 0.0, 1.48, 2.08), 0.5)
    boards = look("lane", "stained_pine", (0.62, 0.36, 0.13), chroma=0.6, size=0.7, rough=0.22, bump=0.2, dirt=0.4, prn="lane", prn_wear=0.15, prn_rough=0.25)
    xs = x - 0.11

    def lane(u, v):
        y = -1.22 + 1.58 * v
        z = 0.500 + 0.02 * v + (0.17 * ((v - 0.78) / 0.22) ** 2 if v > 0.78 else 0)
        return ((u - 0.5) * 2 * xs + 0.055, y, z)

    parts.append(s.sheet(boards, lane, 1, 14, (2 * xs, 1.6), prn=True, uv=lambda u, v: (v * 1.6, u * 0.7), weight=0.8, angle=60))
    # The gutter the balls come home by, and their tray.
    parts += [quad(dark, (-x, -1.22, 0.455), (-x + 0.11, -1.22, 0.455), (-x + 0.11, 0.36, 0.52), (-x, 0.36, 0.52), None, 0.4), s.box(red, (0.018, 1.60, 0.055), (-x + 0.118, -0.43, 0.476), (0.9, 0, 0), weight=0.5),
              quad(dark, (-x, -1.45, 0.45), (x, -1.45, 0.45), (x, -1.22, 0.45), (-x, -1.22, 0.45), None, 0.5), quad(red, (-x, -1.22, 0.45), (x, -1.22, 0.45), (x, -1.22, 0.503), (-x, -1.22, 0.503), None, 0.6),
              s.box(red, (2 * x, 0.03, 0.10), (0, -1.455, 0.45), bevel=0.008, weight=0.7)]
    # The target: a board leaning back, its rings standing off it.
    a, b = np.array((0.42, 0.62)), np.array((1.30, 1.27))
    way = (b - a) / np.linalg.norm(b - a)
    tilt, long = slope(a, b), float(np.linalg.norm(b - a))
    parts.append(quad(p.gloss("target", (0.80, 0.78, 0.70), "target", wear=0.0), (-x, *a), (x, *a), (x, *b), (-x, *b), True, 1.0))
    parts.append(quad(p.gloss("target_back", (0.02, 0.10, 0.42), "target_back"), (-x, *b), (x, *b), (x, 1.44, 1.605), (-x, 1.44, 1.605), True, 0.8))
    parts.append(quad(dark, (-x, 0.36, 0.48), (x, 0.36, 0.48), (x, 0.42, 0.62), (-x, 0.42, 0.62), None, 0.4))

    def at(u, v, lift=0.0):
        """`u` from the middle, `v` up the board."""
        q = a + way * v
        return (u, q[0] - way[1] * lift, q[1] + way[0] * lift)

    white, hole = p.gloss("target_ring", (0.82, 0.80, 0.74), wear=0.5), black("hole", 0.9)
    for u, v, r, h in ((0, 0.42, 0.335, 0.075), (0, 0.50, 0.215, 0.075), (0, 0.62, 0.105, 0.085), (0, 0.845, 0.085, 0.085), (-0.335, 0.96, 0.070, 0.08), (0.335, 0.96, 0.070, 0.08)):
        n = 26 if r > 0.2 else 14
        parts.append(s.turned(white, [(r + 0.007, 0.0), (r + 0.007, h), (r - 0.007, h), (r - 0.007, 0.0)], n, at(u, v), (tilt, 0, 0), weight=0.8, angle=40))
    for u, v, r in ((0, 0.17, 0.058), (0, 0.352, 0.055), (0, 0.62, 0.062), (0, 0.845, 0.060), (-0.335, 0.96, 0.052), (0.335, 0.96, 0.052)):
        parts.append(s.turned(hole, [(r, 0.002), (0, 0.002)], 14, at(u, v), (tilt, 0, 0), weight=0.6))
    parts.append(s.box(lit("tube_white", (1.0, 0.92, 0.95)), (0.70, 0.03, 0.02), (0, 0.50, 1.58), weight=0.4))
    # Netting over the hump, so nobody throws.
    cord = look("net_cord", None, (0.72, 0.70, 0.64), rough=0.95, patchy=0.2, patch=0.02, dirt=0.2)
    for k in range(9):
        for way_ in (-1, 1):
            u0 = -x + 2 * x * k / 8
            u1 = u0 + way_ * 0.24
            t = 1.0 if abs(u1) <= x else (x - abs(u0)) / (abs(u1) - abs(u0))
            if t > 0.05:
                parts.append(rod(cord, (u0, 0.385, 1.595), (u0 + (u1 - u0) * t, 0.415, 1.595 - 0.26 * t), 0.006, 3, weight=0.4))
    parts.append(rod(p.chrome(), (-x, 0.415, 1.335), (x, 0.415, 1.335), 0.012, 5, weight=0.5))
    return parts


def alley_clones():
    out = [("_ball_wood", (x, y, 0.45), k * 77, WHITE) for k, (x, y) in enumerate(((-0.35, -1.38), (-0.26, -1.36), (-0.17, -1.39), (-0.36, -1.28), (0.02, -1.34)))]
    return out + [("_ball_wood", (0.14, -0.45, 0.510), 30, WHITE), ("_coin_door", (0, -1.468, 0.045), 0, WHITE)]


def wooden_ball():
    return [blob(look("ball_wood", "stained_pine", (0.52, 0.27, 0.10), chroma=0.7, size=0.3, rough=0.35, bump=0.3, dirt=0.3), (0.041,) * 3, (0, 0, 0.041), n=(12, 7))]


P = [(-0.69, 0.60), (-0.69, 0.875), (-0.66, 0.905), (0.40, 1.075), (0.58, 1.10), (0.58, 0.60)]


def pinball():
    """TACO VOLCANO."""
    dark, steel, chrome, w = black(), p.steel(), p.chrome(), 0.62
    x = w / 2 - 0.020
    faces = [(p.gloss("pin_front", (0.55, 0.03, 0.02), "pin_front"), (-0.678, 0.60), (-0.678, 0.875), True, 1.2), (dark, (0.57, 1.09), (0.57, 0.60), None, 0.2), (dark, (0.57, 0.605), (-0.678, 0.605), None, 0.2)]
    parts = body(P, w, [p.gloss(f"side_p{q}", (0.55, 0.03, 0.02), f"side_taco_{q}") for q in "rl"], black("edge"), faces, (-0.69, 0.60, 0.58, 1.10), 0.8)
    for sx in (-1, 1):
        for y, top, lean in ((-0.655, 0.80, -0.03), (0.52, 0.86, 0.03)):
            parts.append(rod(steel, (sx * 0.290, y, top), (sx * 0.325, y + lean, 0.03), 0.042, 4, weight=0.6, twist=0))
            parts.append(s.turned(p.rubber(), [(0.024, 0), (0.024, 0.012), (0.010, 0.016), (0.010, 0.04)], 8, (sx * 0.325, y + lean, 0), weight=0.6))
        parts.append(rod(chrome, (sx * 0.300, -0.665, 0.905), (sx * 0.300, 0.40, 1.078), 0.026, 6, weight=0.6))
        parts.append(s.turned(p.gloss("racer_red", p.RED), [(0.014, 0), (0.013, 0.010), (0, 0.012)], 8, (sx * 0.310, -0.56, 0.83), (0, sx * 90, 0)))
    parts += [s.box(chrome, (0.62, 0.055, 0.045), (0, -0.675, 0.872), bevel=0.012, seg=2, weight=0.8), rod(chrome, (0.235, -0.685, 0.80), (0.235, -0.745, 0.80), 0.012, 6), blob(p.gloss("racer_red", p.RED), (0.022, 0.018, 0.022), (0.235, -0.755, 0.80), n=(9, 6))]
    a, b = np.array((-0.64, 0.815)), np.array((0.40, 0.985))
    way = (b - a) / np.linalg.norm(b - a)
    tilt = slope(a, b)

    def at(u, t, lift=0.0):
        q = a + (b - a) * t
        return np.array((u, q[0] - way[1] * lift, q[1] + way[0] * lift))

    parts.append(quad(lit("dim_playfield", prn="playfield", rough=0.12), (-x, *a), (x, *a), (x, *b), (-x, *b), True, 1.7))
    parts.append(quad(p.gloss("pin_back", (0.02, 0.02, 0.03)), (-x, *b), (x, *b), (x, 0.40, 1.078), (-x, 0.40, 1.078), None, 0.5))
    parts.append(quad(glass(), (-x, -0.655, 0.898), (x, -0.655, 0.898), (x, 0.40, 1.072), (-x, 0.40, 1.072)))
    red, white, yellow = p.gloss("racer_red", p.RED), p.plastic("pin_white", (0.82, 0.80, 0.76), rough=0.25), p.gloss("pin_yellow", p.YELLOW)
    for u, t in ((-0.11, 0.70), (0.09, 0.74), (0.0, 0.60)):
        parts += [s.turned(white, [(0.036, 0.0), (0.036, 0.012), (0.022, 0.016), (0.022, 0.030)], 12, at(u, t), (tilt, 0, 0)), s.turned(lit("bumper", prn="bumper"), [(0.036, 0.030), (0.038, 0.036), (0, 0.044)], 12, (0, 0, 0))]
        cap = parts[-1]
        stamp(cap, (-0.038, -0.038, 0.038, 0.038), "top", 0.2)
        s.move(cap, tuple(at(u, t)), (tilt, 0, 0))
    for sx in (-1, 1):
        flip = s.plate(yellow, [(-0.011, -0.011), (0.060, -0.006), (0.066, 0.0), (0.060, 0.006), (-0.011, 0.011), (-0.015, 0)], 0.018, bevel=0.002)
        s.move(flip, turn=(0, 0, -24 if sx < 0 else 180 + 24))
        parts.append(s.move(flip, tuple(at(sx * 0.085 - 0.02, 0.135, 0.006)), (tilt, 0, 0)))
        sling = s.plate(red, [(0, 0), (sx * 0.055, 0.045), (sx * 0.055, 0.125)] if sx > 0 else [(0, 0), (sx * 0.055, 0.125), (sx * 0.055, 0.045)], 0.022, bevel=0.003)
        parts.append(s.move(sling, tuple(at(sx * 0.125 - 0.02, 0.20)), (tilt, 0, 0)))
        guide = [at(sx * 0.215 - 0.02, 0.42, 0.012), at(sx * 0.215 - 0.02, 0.20, 0.012), at(sx * 0.095 - 0.02, 0.135, 0.012)]
        parts.append(s.rope(chrome, guide, 0.007, 4))
    for k in range(4):  # the wire run the ball rides, and a bank of targets
        parts.append(s.box(yellow if k % 2 else red, (0.026, 0.006, 0.028), tuple(at(-0.235, 0.52 + 0.035 * k)), (tilt, 0, 68), bevel=0.002))
    for off in (-0.010, 0.010):
        run = [at(0.17 + off, 0.45, 0.012), at(0.19 + off, 0.62, 0.05), at(0.17 + off, 0.80, 0.062), at(0.05, 0.90 + off, 0.064), at(-0.12, 0.90 + off, 0.060), at(-0.21 - off, 0.78, 0.05), at(-0.22 - off, 0.62, 0.030)]
        parts.append(s.rope(chrome, s.curve(run, count=18), 0.005, 4))
    parts += [quad(white, at(0.232, 0.05, 0.022), at(0.240, 0.05, 0.022), at(0.240, 0.86, 0.022), at(0.232, 0.86, 0.022), None, 0.5), blob(chrome, (0.0135,) * 3, tuple(at(0.262, 0.10, 0.0135)), n=(10, 6)), blob(chrome, (0.0135,) * 3, tuple(at(-0.02, 0.40, 0.0135)), n=(10, 6))]
    cone = s.turned(p.gloss("volcano", (0.36, 0.13, 0.04)), [(0.075, 0.0), (0.050, 0.030), (0.028, 0.060), (0.020, 0.058), (0, 0.045)], 12, tuple(at(-0.02, 0.885)), (tilt, 0, 0))
    parts.append(cone)
    # The backbox.
    parts += [s.box(dark, (0.68, 0.22, 0.70), (0, 0.555, 1.09), bevel=0.008, weight=0.4), quad(lit("backglass", prn="backglass"), (-0.315, 0.4435, 1.27), (0.315, 0.4435, 1.27), (0.315, 0.4435, 1.765), (-0.315, 0.4435, 1.765), True, 1.7),
              quad(lit("dots", prn="dots"), (-0.20, 0.4435, 1.125), (0.20, 0.4435, 1.125), (0.20, 0.4435, 1.235), (-0.20, 0.4435, 1.235), True, 2.0)]
    for sx in (-1, 1):
        parts.append(s.box(chrome, (0.012, 0.012, 0.50), (sx * 0.322, 0.440, 1.268), weight=0.5))
        parts.append(s.turned(black("grille"), [(0.042, 0.0), (0.038, 0.004), (0, 0.002)], 10, (sx * 0.265, 0.445, 1.18), (90, 0, 0)))
    return parts


def counter():
    """The prize counter: a lit case, its prizes on two levels, and what your tickets buy."""
    shell, dark, frame = p.gloss("counter", (0.26, 0.08, 0.62)), black(), p.gloss("counter_gold", p.GOLD)
    w, front, back, lo, hi = 2.40, -0.34, 0.34, 0.36, 0.93
    parts = [s.box(dark, (2.30, 0.60, 0.07), (0, 0.01, 0), weight=0.3), quad(p.gloss("counter_front", (0.26, 0.08, 0.62), "counter_front"), (-w / 2, front, 0.07), (w / 2, front, 0.07), (w / 2, front, lo), (-w / 2, front, lo), True, 1.1),
             s.box(p.gloss("counter_top", (0.80, 0.78, 0.74)), (w + 0.0, 0.70, 0.045), (0, 0, hi + 0.015), bevel=0.012, seg=2, weight=0.6), pane((-w / 2 + 0.03, front + 0.004, lo), (w / 2 - 0.03, front + 0.004, lo), (w / 2 - 0.03, front + 0.004, hi), (-w / 2 + 0.03, front + 0.004, hi)),
             quad(p.gloss("counter_floor", (0.80, 0.78, 0.74)), (-w / 2, front, lo), (w / 2, front, lo), (w / 2, back, lo), (-w / 2, back, lo), None, 0.4), quad(p.gloss("counter_in", (0.80, 0.78, 0.74), "counter_in"), (-w / 2, 0.20, lo), (w / 2, 0.20, lo), (w / 2, 0.20, hi), (-w / 2, 0.20, hi), True, 0.6),
             quad(shell, (w / 2, back, 0.0), (-w / 2, back, 0.0), (-w / 2, back, hi + 0.02), (w / 2, back, hi + 0.02), None, 0.4), s.box(p.gloss("counter_floor", (0.80, 0.78, 0.74)), (w - 0.06, 0.24, 0.014), (0, 0.08, 0.655), weight=0.5),
             s.box(lit("tube_white", (1.0, 0.92, 0.95)), (w - 0.10, 0.018, 0.012), (0, front + 0.035, hi - 0.004), weight=0.4)]
    for sx in (-1, 1):
        parts.append(g.side(shell, [(front, 0.07), (front, hi + 0.018), (back, hi + 0.018), (back, 0.07)], sx * w / 2, 0.02, sx, None, 0.5))
    for x in (-w / 2 + 0.015, -0.40, 0.40, w / 2 - 0.015):
        parts.append(s.box(frame, (0.022, 0.022, hi - lo + 0.02), (x, front + 0.006, lo - 0.01), weight=0.6))
    for z in (lo, hi):
        parts.append(s.box(frame, (w, 0.024, 0.024), (0, front + 0.006, z - 0.012), weight=0.6))
    card = p.printed("price_cards", 0.5)
    for k, x in enumerate((-0.98, -0.60, -0.16, 0.22, 0.62, 1.00)):
        c = k % 6
        parts.append(quad(card, (x - 0.042, front + 0.035, lo + 0.002), (x + 0.042, front + 0.035, lo + 0.002), (x + 0.042, front + 0.055, lo + 0.052), (x - 0.042, front + 0.055, lo + 0.052), (c / 6, 0.0, (c + 1) / 6, 1.0), 1.5))
    # On top: the bell, a strip of tickets somebody is still counting.
    parts += [s.turned(p.chrome(), [(0.040, 0.0), (0.042, 0.006), (0.036, 0.024), (0.018, 0.036), (0.005, 0.038), (0.005, 0.046), (0, 0.047)], 14, (0.55, -0.08, hi + 0.06)),
              s.sheet(p.printed("tickets", 0.7), lambda u, v: (-0.70 + 0.66 * u, -0.16 + 0.10 * math.sin(3.4 * u) + 0.036 * v, hi + 0.062 + 0.010 * abs(math.sin(9 * u))), 22, 1, (0.66, 0.036), prn=True)]
    return parts


def counter_clones():
    t, lo, up = g.TOY_INK, 0.362, 0.670
    low = [("_ted_small", -1.00, "pink", 8), ("_octopus", -0.72, "green", -8), ("_box_dino", -0.42, None, 10), ("_penguin", -0.14, "blue", -6), ("_ball_small", 0.08, None, 40), ("_ted_small", 0.32, "yellow", -12), ("_octopus", 0.62, "purple", 14), ("_bunny_short", 0.86, "teal", 0), ("_ball_small", 1.05, None, 100)]
    high = [("_duck_7", -1.06, None, 14), ("_duck_13", -0.93, None, -10), ("_duck_42", -0.80, None, 22), ("_box_dino", -0.52, None, -6), ("_ball_small", -0.26, None, 10), ("_octopus", -0.02, "red", 4), ("_duck_13", 0.24, None, 8), ("_duck_7", 0.37, None, -20), ("_ball_small", 0.60, None, 200), ("_octopus", 0.86, "blue", -10), ("_duck_42", 1.07, None, 0)]
    out = [(name, (x, -0.10 + 0.02 * (k % 2), lo), turn, t[ink] if ink else WHITE) for k, (name, x, ink, turn) in enumerate(low) if name != "_bunny_short"]
    return out + [(name, (x, 0.07, up), turn, t[ink] if ink else WHITE) for name, x, ink, turn in high]


def fill(kit, want):
    g.shining(kit, 1.8)
    shop = g.Shop(kit, want)
    g.toys(shop, 0.55)
    for number in (7, 13, 42):
        shop.add(f"_duck_{number}", lambda number=number: g.scaled(g.rubber_duck(number), 1.0, 1.1))
    shop.add("_coin_door", coin_door)
    shop.add("_button", button)
    shop.add("_stick", stick)
    shop.add("_mallet", striker_mallet)
    shop.add("_ball_wood", wooden_ball)
    red, blue, yellow, pink, cyan = (1, 0.05, 0.05), (0.04, 0.25, 1), (1, 0.70, 0.03), (1, 0.18, 0.45), (0.03, 0.75, 0.9)
    shop.add("arcade_cabinet_a", cabinet_a, controls(on(*DECK_A), slope(*DECK_A), (red, blue)) + [("_coin_door", (0, -0.297, 0.13), 0, WHITE)])
    shop.add("arcade_cabinet_b", cabinet_b, controls(on(*DECK_B), slope(*DECK_B), (pink, cyan)) + [("_coin_door", (0, -0.243, 0.15), (2, 0, 0), WHITE)])
    shop.add("arcade_cabinet_c", cabinet_c, [("_button", on(*DECK_C)(x, 0.45), (slope(*DECK_C), 0, 0), ink) for x, ink in ((-0.20, red), (0.20, blue))] + [("_coin_door", (0, -0.228, 0.20), 0, WHITE)])
    shop.add("arcade_racer", racer, [("_button", (x, 0.09, 0.880), (22, 0, 0), ink) for x, ink in ((-0.32, yellow), (-0.26, red), (-0.20, cyan))])
    shop.add("claw_machine", claw, claw_clones())
    shop.add("change_machine", change)
    shop.add("air_hockey", hockey, [("_mallet", (-0.72, 0.16, 0.7455), 0, red), ("_mallet", (0.80, -0.22, 0.7455), 0, yellow)])
    shop.add("skee_ball", alley, alley_clones())
    shop.add("pinball", pinball)
    shop.add("prize_counter", counter, counter_clones())


# Prints -------------------------------------------------------------------------


def gull(a, x, y, r, line=INK):
    """An angry gull the size of a tower block, wings up, looking left."""
    w = r * 0.045
    for sx, tip in ((-1, (-1.75, -0.95)), (1, (1.75, -1.05))):
        wing = [(sx * 0.45, 0.10), (sx * 0.75, -0.62), (tip[0] * 0.75, tip[1] - 0.25), tip, (tip[0] * 0.98, tip[1] + 0.38), (sx * 1.38, -0.18), (sx * 1.05, 0.22), (sx * 0.6, 0.52)]
        a.poly([(x + p_[0] * r, y + p_[1] * r) for p_ in wing], "#aeb9cc", line, w)
        end = [(tip[0] * 0.80, tip[1] - 0.20), tip, (tip[0] * 0.98, tip[1] + 0.38), (tip[0] * 0.84, tip[1] + 0.28)]
        a.poly([(x + p_[0] * r, y + p_[1] * r) for p_ in end], "#20232e", line, w)
    a.oval(x, y + r * 0.35, r * 0.62, r * 0.80, "#ffffff", line, w)
    a.oval(x - r * 0.12, y - r * 0.55, r * 0.50, r * 0.46, "#ffffff", line, w)
    a.oval(x - r * 0.05, y - r * 0.18, r * 0.40, r * 0.30, "#ffffff")
    a.poly([(x - r * 0.40, y - r * 0.72), (x - r * 1.06, y - r * 0.60), (x - r * 1.12, y - r * 0.40), (x - r * 0.56, y - r * 0.44)], "#ffb21f", line, w)
    a.poly([(x - r * 0.56, y - r * 0.44), (x - r * 0.94, y - r * 0.20), (x - r * 0.40, y - r * 0.26)], "#ff8f1a", line, w)
    a.oval(x - r * 0.88, y - r * 0.50, r * 0.06, r * 0.05, "#e2263a")
    for dx in (-0.30, 0.10):
        a.oval(x + dx * r, y - r * 0.68, r * 0.12, r * 0.13, "#ffe14a", line, w)
        a.oval(x + (dx - 0.03) * r, y - r * 0.66, r * 0.05, r * 0.06, line)
    a.line([(x - r * 0.46, y - r * 0.92), (x - r * 0.18, y - r * 0.76)], line, w * 2)
    a.line([(x + r * 0.28, y - r * 0.92), (x - r * 0.02, y - r * 0.76)], line, w * 2)
    for sx in (-0.26, 0.26):
        a.line([(x + sx * r, y + r * 1.10), (x + sx * r, y + r * 1.36)], "#ff8f1a", w * 3)
        a.poly([(x + (sx - 0.22) * r, y + r * 1.46), (x + sx * r, y + r * 1.28), (x + (sx + 0.20) * r, y + r * 1.46)], "#ff8f1a", line, w)


def ninja(a, x, y, r, line=INK):
    """A ninja with a noodle headband, in mid-leap."""
    w = r * 0.06
    a.line([(x + r * 0.2, y + r * 0.7), (x + r * 0.9, y + r * 1.0), (x + r * 1.3, y + r * 0.7)], line, r * 0.44)
    a.line([(x + r * 0.2, y + r * 0.7), (x + r * 0.9, y + r * 1.0), (x + r * 1.3, y + r * 0.7)], "#2b3a8c", r * 0.32)
    a.line([(x - r * 0.1, y + r * 0.8), (x - r * 0.6, y + r * 1.25), (x - r * 0.3, y + r * 1.65)], line, r * 0.44)
    a.line([(x - r * 0.1, y + r * 0.8), (x - r * 0.6, y + r * 1.25), (x - r * 0.3, y + r * 1.65)], "#2b3a8c", r * 0.32)
    a.oval(x, y + r * 0.45, r * 0.46, r * 0.56, "#2b3a8c", line, w)
    a.line([(x - r * 0.42, y + r * 0.62), (x + r * 0.42, y + r * 0.70)], "#ff4f93", r * 0.16)
    a.line([(x - r * 0.35, y + r * 0.25), (x - r * 0.95, y + r * 0.05), (x - r * 1.35, y - r * 0.35)], line, r * 0.36)
    a.line([(x - r * 0.35, y + r * 0.25), (x - r * 0.95, y + r * 0.05), (x - r * 1.35, y - r * 0.35)], "#2b3a8c", r * 0.25)
    for d in (-0.06, 0.06):
        a.line([(x - r * (1.35 + d), y - r * 0.30), (x - r * (1.75 + 2 * d), y - r * 1.05)], "#c8742a", r * 0.07)
    a.oval(x, y - r * 0.40, r * 0.58, r * 0.52, "#2b3a8c", line, w)
    a.oval(x - r * 0.08, y - r * 0.38, r * 0.44, r * 0.18, "#ffd9b0", line, w)
    for dx in (-0.26, 0.10):
        a.oval(x + dx * r, y - r * 0.38, r * 0.08, r * 0.11, line)
    for k in range(3):
        pts = [(x + r * (0.45 + 0.95 * t), y - r * (0.62 + 0.10 * k) + r * 0.16 * math.sin(7 * t + k)) for t in np.linspace(0, 1, 14)]
        a.line(pts, "#ffe07a", r * 0.07)
    a.line([(x - r * 0.54, y - r * 0.62), (x + r * 0.54, y - r * 0.66)], "#ffe07a", r * 0.13)


def bowl(a, x, y, r, line=INK):
    w = r * 0.05
    for k in range(5):
        a.line([(x - r * 0.7 + k * r * 0.35, y), (x - r * 0.62 + k * r * 0.35, y - r * 0.28), (x - r * 0.45 + k * r * 0.35, y)], "#ffe07a", r * 0.12)
    a.oval(x + r * 0.35, y - r * 0.12, r * 0.24, r * 0.18, "#ffffff", line, w)
    a.oval(x + r * 0.35, y - r * 0.12, r * 0.11, r * 0.09, "#ffb21f")
    a.poly([(x - r, y), (x + r, y), (x + r * 0.62, y + r * 0.72), (x - r * 0.62, y + r * 0.72)], "#e2263a", line, w)
    a.line([(x - r * 0.86, y + r * 0.24), (x + r * 0.86, y + r * 0.24)], "#ffffff", r * 0.08)


def zombie(a, x, y, r, line=INK, toast=True):
    """A brunch zombie: green, hungry, in a waiter's bow tie."""
    w = r * 0.05
    a.poly([(x - r * 0.9, y + r * 2.0), (x - r * 0.7, y + r * 0.85), (x + r * 0.7, y + r * 0.85), (x + r * 0.9, y + r * 2.0)], "#3a2f56", line, w)
    a.poly([(x - r * 0.25, y + r * 0.85), (x + r * 0.25, y + r * 0.85), (x, y + r * 1.6)], "#ffffff", line, w)
    a.poly([(x - r * 0.32, y + r * 0.86), (x, y + r * 1.0), (x - r * 0.32, y + r * 1.14)], "#e2263a", line, w)
    a.poly([(x + r * 0.32, y + r * 0.86), (x, y + r * 1.0), (x + r * 0.32, y + r * 1.14)], "#e2263a", line, w)
    a.oval(x, y, r * 0.82, r * 0.95, "#8fce4a", line, w)
    a.oval(x - r * 0.32, y - r * 0.12, r * 0.25, r * 0.28, "#fff7c8", line, w)
    a.oval(x + r * 0.32, y - r * 0.16, r * 0.19, r * 0.21, "#fff7c8", line, w)
    a.oval(x - r * 0.28, y - r * 0.08, r * 0.07, r * 0.09, "#c21820")
    a.oval(x + r * 0.30, y - r * 0.12, r * 0.06, r * 0.08, "#c21820")
    a.poly([(x - r * 0.45, y + r * 0.34), (x + r * 0.42, y + r * 0.28), (x + r * 0.30, y + r * 0.66), (x - r * 0.32, y + r * 0.68)], "#4a1020", line, w)
    for k in range(4):
        a.box(x - r * 0.34 + k * r * 0.18, y + r * 0.33, x - r * 0.24 + k * r * 0.18, y + r * 0.45, "#fff7c8")
    a.poly([(x - r * 0.6, y - r * 0.66), (x - r * 0.5, y - r * 1.12), (x - r * 0.2, y - r * 0.88), (x + r * 0.05, y - r * 1.20), (x + r * 0.25, y - r * 0.86), (x + r * 0.58, y - r * 1.04), (x + r * 0.56, y - r * 0.62)], "#2c2238", line, w)
    if toast:
        a.line([(x + r * 0.75, y + r * 1.1), (x + r * 1.25, y + r * 0.75), (x + r * 1.30, y + r * 0.30)], line, r * 0.34)
        a.line([(x + r * 0.75, y + r * 1.1), (x + r * 1.25, y + r * 0.75), (x + r * 1.30, y + r * 0.30)], "#8fce4a", r * 0.22)
        a.oval(x + r * 1.30, y + r * 0.10, r * 0.62, r * 0.14, "#ffffff", line, w)
        a.oval(x + r * 1.18, y - r * 0.02, r * 0.30, r * 0.14, "#ffffff", line, w)
        a.oval(x + r * 1.18, y - r * 0.05, r * 0.13, r * 0.09, "#ffb21f", line, w * 0.6)


def trolley(a, x, y, r, line=INK, body_="#e2263a"):
    """A shopping trolley at speed, side on, flames behind."""
    w = r * 0.06
    for k, c in enumerate(("#ff4a1a", "#ff9a1f", "#ffe14a")):
        f = 1 - 0.27 * k
        a.poly([(x + r * 0.7, y - r * 0.35 * f), (x + r * (0.9 + 1.1 * f), y - r * 0.45 * f), (x + r * (0.9 + 0.55 * f), y - r * 0.05), (x + r * (0.9 + 1.0 * f), y + r * 0.25 * f), (x + r * 0.7, y + r * 0.35 * f)], c)
    a.poly([(x - r, y - r * 0.55), (x + r * 0.95, y - r * 0.75), (x + r * 0.72, y + r * 0.32), (x - r * 0.72, y + r * 0.32)], "#dfe6ee", line, w)
    for k in range(6):
        t = k / 6
        a.line([(x - r + 1.95 * r * t + r * 0.1, y - r * (0.56 + 0.18 * t)), (x - r * 0.68 + 1.4 * r * t, y + r * 0.30)], "#75808f", w * 0.8)
    for k in range(3):
        a.line([(x - r * (0.93 - 0.07 * k), y - r * (0.35 - 0.22 * k)), (x + r * (0.90 - 0.06 * k), y - r * (0.50 - 0.25 * k))], "#75808f", w * 0.8)
    a.line([(x + r * 0.95, y - r * 0.75), (x + r * 1.18, y - r * 0.98)], body_, w * 2.6)
    a.line([(x + r * 0.72, y + r * 0.32), (x + r * 0.62, y + r * 0.62), (x - r * 0.72, y + r * 0.62)], line, w * 1.4)
    for dx in (-0.62, 0.52):
        a.oval(x + dx * r, y + r * 0.80, r * 0.22, r * 0.22, line)
        a.oval(x + dx * r, y + r * 0.80, r * 0.09, r * 0.09, "#dfe6ee")
    g.bear_face(a, x - r * 0.05, y - r * 0.92, r * 0.46)
    a.box(x - r * 0.52, y - r * 1.38, x + r * 0.42, y - r * 1.10, body_, line, w, r * 0.12)
    a.box(x - r * 0.46, y - r * 1.04, x + r * 0.36, y - r * 0.86, "#223", line, w * 0.6, r * 0.05)


def crab(a, x, y, r, line=INK, shell="#ff5a36"):
    w = r * 0.05
    for sx in (-1, 1):
        for k in range(3):
            a.line([(x + sx * r * 0.7, y + r * (0.15 + 0.14 * k)), (x + sx * r * (1.15 - 0.05 * k), y + r * (0.30 + 0.18 * k)), (x + sx * r * (1.10 - 0.12 * k), y + r * (0.62 + 0.10 * k))], line, r * 0.10)
        a.line([(x + sx * r * 0.7, y - r * 0.15), (x + sx * r * 1.15, y - r * 0.50)], line, r * 0.24)
        a.line([(x + sx * r * 0.7, y - r * 0.15), (x + sx * r * 1.15, y - r * 0.50)], shell, r * 0.15)
        a.oval(x + sx * r * 1.30, y - r * 0.92, r * 0.42, r * 0.46, shell, line, w)
        a.poly([(x + sx * r * 1.30, y - r * 0.90), (x + sx * r * 1.08, y - r * 1.52), (x + sx * r * 1.44, y - r * 1.52)], "#ffd23c")
        a.line([(x + sx * r * 0.25, y - r * 0.45), (x + sx * r * 0.28, y - r * 0.85)], line, r * 0.13)
    a.oval(x, y, r * 0.92, r * 0.62, shell, line, w)
    for sx in (-1, 1):
        a.oval(x + sx * r * 0.28, y - r * 0.95, r * 0.20, r * 0.22, "#ffffff", line, w)
        a.oval(x + sx * r * 0.24, y - r * 0.92, r * 0.09, r * 0.11, line)
    a.poly([(x - r * 0.42, y + r * 0.02), (x + r * 0.42, y + r * 0.02), (x + r * 0.22, y + r * 0.34), (x - r * 0.22, y + r * 0.34)], "#5a0f16", line, w)
    a.box(x - r * 0.30, y + r * 0.03, x + r * 0.30, y + r * 0.12, "#ffffff")


def taco(a, x, y, r, line=INK):
    """A volcano that throws tacos."""
    w = r * 0.04
    for k, c in enumerate(("#ff3b1a", "#ff8a1f", "#ffe14a")):
        f = 1 - 0.28 * k
        a.poly([(x - r * 0.28 * f, y - r * 0.35), (x - r * 0.52 * f, y - r * (0.35 + 0.85 * f)), (x - r * 0.18 * f, y - r * (0.35 + 0.55 * f)), (x, y - r * (0.35 + 1.15 * f)), (x + r * 0.20 * f, y - r * (0.35 + 0.55 * f)), (x + r * 0.55 * f, y - r * (0.35 + 0.90 * f)), (x + r * 0.28 * f, y - r * 0.35)], c)
    a.poly([(x - r * 1.25, y + r), (x - r * 0.36, y - r * 0.42), (x + r * 0.36, y - r * 0.42), (x + r * 1.25, y + r)], "#7a3f24", line, w)
    a.poly([(x - r * 0.36, y - r * 0.42), (x + r * 0.36, y - r * 0.42), (x + r * 0.42, y + r * 0.10), (x + r * 0.16, y - r * 0.10), (x + r * 0.05, y + r * 0.45), (x - r * 0.14, y - r * 0.05), (x - r * 0.34, y + r * 0.25)], "#ff5a1f", line, w)
    for dx, dy, turn in ((-1.0, -1.05, -0.5), (0.95, -1.15, 0.5), (-0.62, -1.75, -0.2), (0.55, -1.85, 0.3)):
        shell_taco(a, x + dx * r, y + dy * r, r * 0.42, turn)


def shell_taco(a, x, y, r, turn=0.0, line=INK):
    def q(u, v):
        return x + r * (u * math.cos(turn) - v * math.sin(turn)), y + r * (u * math.sin(turn) + v * math.cos(turn))

    w = r * 0.08
    for u, c in ((-0.62, "#46b64a"), (-0.30, "#e2263a"), (0.02, "#46b64a"), (0.34, "#ffd23c"), (0.62, "#46b64a")):
        a.oval(*q(u, -0.62 + 0.5 * u * u), r * 0.26, r * 0.24, c, line, w * 0.6)
    a.poly([q(math.cos(t), 0.45 - 0.98 * math.sin(t)) for t in np.linspace(0, math.pi, 18)], "#ffc24a", line, w)
    for dx in (-0.28, 0.28):
        a.oval(*q(dx, 0.0), r * 0.08, r * 0.11, line)
    a.line([q(-0.2, 0.22), q(0, 0.30), q(0.2, 0.22)], line, w)


class Pixels:
    """A game's own screen, 320 wide, drawn dot by dot and shown through scan lines."""

    def __init__(self, w=320, h=240, back="#000000"):
        self.w, self.h = w, h
        self.im = Image.new("RGB", (w, h), back)
        self.pen = ImageDraw.Draw(self.im)
        self.face = ImageFont.load_default_imagefont()

    def text(self, x, y, words, fill="#ffffff", k=1, shade="#000000", middle=True):
        b = self.face.getbbox(words)
        m = Image.new("L", (b[2], b[3]), 0)
        ImageDraw.Draw(m).text((0, 0), words, 255, self.face)
        m = m.resize((m.width * k, m.height * k), Image.NEAREST)
        x = x - m.width // 2 if middle else x
        for dx, dy, c in ((k, k, shade), (0, 0, fill)):
            if c:
                self.im.paste(Image.new("RGB", m.size, c), (int(x + dx), int(y + dy)), m)

    def paste(self, draw, x, y, w, h, colours=24):
        """One of the cartoons, made into a sprite."""
        a = Art(w, h)
        draw(a)
        im = a.im.resize((w, h), Image.LANCZOS)
        mask = im.getchannel("A").point(lambda v: 255 if v > 120 else 0)
        flat = im.convert("RGB").quantize(colours).convert("RGB")
        self.im.paste(flat, (int(x), int(y)), mask)

    def save(self, name, k=3, lines=0.80, glow=0.10):
        im = self.im.resize((self.w * k, self.h * k), Image.NEAREST)
        a = np.asarray(im).astype(np.float32)
        a[k - 1::k] *= lines
        y, x = np.mgrid[-1:1:a.shape[0] * 1j, -1:1:a.shape[1] * 1j]
        a *= (1.0 - 0.28 * np.clip(x**2 + y**2 - 0.55, 0, 1.4))[..., None]
        a += glow * 60 * np.clip(1 - np.hypot(x + 0.45, y + 0.55) * 1.4, 0, 1)[..., None]
        g.keep(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA"), name)


def dusk(px, bands):
    n = len(bands)
    for k, c in enumerate(bands):
        px.pen.rectangle((0, k * px.h // n, px.w, (k + 1) * px.h // n), fill=c)


def screens():
    rng = random.Random(6)
    # MEGA GULL ATTACK: the gull over the town, your little tanks below.
    px = Pixels()
    dusk(px, ("#22104a", "#3a1566", "#5c1c7a", "#8a2784", "#c23a7c", "#ec5a62", "#ff8a4a", "#ffbf52", "#ffe07a"))
    for _ in range(50):
        px.pen.point((rng.randrange(320), rng.randrange(90)), "#ffffff")
    for layer, (base, tint, lamp) in enumerate(((165, "#4a2268", "#7a3a86"), (190, "#24123e", "#ffcf4a"))):
        x = -5
        while x < 320:
            w, h = rng.randrange(18, 38), rng.randrange(18, 76 - 22 * layer)
            px.pen.rectangle((x, base - h, x + w, 240), fill=tint)
            for wy in range(base - h + 4, 212, 7):
                for wx in range(x + 3, x + w - 3, 6):
                    if rng.random() < 0.55:
                        px.pen.rectangle((wx, wy, wx + 2, wy + 3), fill=lamp)
            x += w + rng.randrange(0, 5)
    px.pen.rectangle((0, 212, 320, 240), fill="#3b3f52")
    for x in range(0, 320, 24):
        px.pen.rectangle((x, 224, x + 12, 226), fill="#ffe07a")
    px.paste(lambda a: gull(a, 110, 78, 54), 62, 38, 220, 164)
    for x, c in ((40, "#46d65a"), (262, "#4ab8ff")):
        px.pen.rectangle((x, 208, x + 26, 217), fill=c)
        px.pen.rectangle((x + 7, 201, x + 18, 208), fill=c)
        px.pen.line((x + 13, 203, x + (26 if x < 100 else 0), 190), fill="#ffffff", width=2)
    for x, y in ((80, 170), (92, 152), (238, 164), (228, 148)):
        px.pen.rectangle((x, y, x + 4, y + 4), fill="#fff14a")
    for x, y, r in ((116, 122, 13), (208, 172, 17)):
        for c, f in (("#ff3b1a", 1), ("#ffb21f", 0.66), ("#ffffff", 0.33)):
            px.pen.ellipse((x - r * f, y - r * f, x + r * f, y + r * f), fill=c)
    px.text(6, 4, "1UP 042700", "#ffffff", middle=False)
    px.text(160, 4, "HI 990000", "#ff5a5a")
    px.text(314 - 60, 4, "2UP 018150", "#4ab8ff", middle=False)
    px.text(160, 18, "CHIPS LEFT: 3", "#ffe14a")
    px.save("screen_gull")
    # NOODLE NINJA.
    px = Pixels(320, 266)
    dusk(px, ("#2fc4e8", "#55d2ec", "#7fe0f0", "#a9ecf2", "#d4f6ee", "#fff3d0", "#ffdcc0", "#ffc4c4"))
    px.pen.polygon([(30, 190), (120, 70), (210, 190)], fill="#6a7fd0")
    px.pen.polygon([(95, 104), (120, 70), (146, 104), (130, 98), (120, 110), (108, 98)], fill="#ffffff")
    px.pen.polygon([(170, 200), (260, 110), (340, 200)], fill="#8a97de")
    for x in range(-10, 330, 26):
        px.pen.ellipse((x, 176, x + 44, 226), fill="#ff9cc0")
        px.pen.ellipse((x + 8, 182, x + 26, 202), fill="#ffc4da")
    for x0, x1, y in ((0, 320, 236), (14, 110, 168), (196, 312, 146), (120, 176, 104)):
        px.pen.rectangle((x0, y, x1, y + (30 if y > 200 else 12)), fill="#a3562a")
        px.pen.rectangle((x0, y, x1, y + 5), fill="#46c65a")
        for x in range(x0, x1, 12):
            px.pen.line((x, y + 6, x, y + 11), fill="#6e3416")
    px.paste(lambda a: ninja(a, 62, 44, 28), 108, 118, 112, 96)
    for x, y in ((40, 142), (222, 120), (270, 120), (132, 78)):
        px.paste(lambda a: bowl(a, 17, 11, 14), x, y, 34, 26, 12)
    for x, y in ((84, 40), (252, 62)):
        for dx, r in ((0, 12), (14, 16), (30, 11)):
            px.pen.ellipse((x + dx - r, y - r, x + dx + r, y + r), fill="#ffffff")
    px.paste(lambda a: zombie_blob(a, 20, 22, 15), 262, 204, 40, 40, 12)
    px.pen.rectangle((0, 0, 320, 18), fill="#1b1f5c")
    px.text(6, 4, "SLURPS 0086", "#ffe07a", middle=False)
    px.text(170, 4, "STAGE 3-2", "#ffffff")
    px.text(258, 4, "TIME 214", "#ff7ab0", middle=False)
    px.text(160, 34, "SPICY COMBO x7", "#ffffff", 2, "#e2263a")
    px.save("screen_noodle")
    # ZOMBIE BRUNCH: the diner, the queue.
    px = Pixels(320, 212, "#2a1840")
    px.pen.polygon([(0, 0), (320, 0), (236, 70), (84, 70)], fill="#3a2458")
    px.pen.rectangle((84, 70, 236, 128), fill="#c2476a")
    px.pen.polygon([(0, 0), (84, 70), (84, 128), (0, 212)], fill="#8a2f5a")
    px.pen.polygon([(320, 0), (236, 70), (236, 128), (320, 212)], fill="#8a2f5a")
    for j in range(7):
        y0, y1 = 128 + 84 * (j / 7) ** 1.6, 128 + 84 * ((j + 1) / 7) ** 1.6
        for i in range(10):
            f0, f1 = (y0 - 128) / 84, (y1 - 128) / 84
            xs = [(84 - 84 * f) + (152 + 168 * f) * k / 10 for f, k in ((f0, i), (f0, i + 1), (f1, i + 1), (f1, i))]
            px.pen.polygon([(xs[0], y0), (xs[1], y0), (xs[2], y1), (xs[3], y1)], fill="#f2efe0" if (i + j) % 2 else "#38b0a8")
    for x in (102, 150, 198):
        px.pen.rectangle((x, 80, x + 24, 104), fill="#ffe9a0")
        px.pen.line((x + 12, 80, x + 12, 104), fill="#8a2f5a", width=2)
    px.text(160, 108, "BRUNCH ALL DAY", "#ffe14a")
    for x, y, r in ((62, 72, 22), (196, 84, 17), (128, 66, 33)):
        px.paste(lambda a, r=r: zombie(a, r * 1.1, r * 1.3, r), x, y, int(r * 3.4), int(r * 3.4))
    for x, y, c in ((166, 98, "#ff8a1f"), (232, 60, "#4ab8ff")):
        px.pen.ellipse((x - 12, y - 12, x + 12, y + 12), outline=c, width=2)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            px.pen.line((x + 7 * dx, y + 7 * dy, x + 18 * dx, y + 18 * dy), fill=c, width=2)
    px.text(160, 6, "WAVE 4: THE BUFFET", "#ffffff", 1)
    for k in range(6):
        px.pen.rectangle((10 + 9 * k, 190, 15 + 9 * k, 204), fill="#ff8a1f" if k < 4 else "#5a3a2a")
        px.pen.rectangle((256 + 9 * k, 190, 261 + 9 * k, 204), fill="#4ab8ff" if k < 5 else "#2a3a5a")
    px.text(160, 190, "NO TIP! 07350", "#ffe14a")
    px.text(212, 34, "RELOAD!", "#ff4a4a", 2)
    px.save("screen_brunch")
    # TROLLEY DASH: down the cereal aisle.
    px = Pixels(320, 224, "#bfe8f4")
    dusk(px, ("#f4fbff", "#e2f3fa", "#cfeaf5", "#bfe0ee", "#bfe0ee"))
    for k in range(7):
        t = (k / 7) ** 1.7
        x = 160 - 60 - 240 * t
        px.pen.line((160 - 300 * t, 90 - 88 * t, 160 + 300 * t, 90 - 88 * t), fill="#ffffff", width=1 + int(5 * t))
    for sx in (-1, 1):
        edge = [(160 + sx * 26, 84), (160 + sx * 26, 104), (160 + sx * 230, 250), (160 + sx * 230, -60)]
        px.pen.polygon(edge, fill="#8a5a34")
        cols = ["#e2263a", "#ffc928", "#1f62e8", "#46b64a", "#ff7a1a", "#ff4f93", "#ffffff"]
        for shelf_ in range(4):
            for k in range(15):
                f0, f1 = (k / 15) ** 1.9, ((k + 0.86) / 15) ** 1.9
                xa, xb = 160 + sx * (28 + 200 * f0), 160 + sx * (28 + 200 * f1)

                def yy(f, r):
                    return (84 - 144 * f) + r * (20 + 290 * f)

                r0, r1 = shelf_ / 4 + 0.03, shelf_ / 4 + 0.21
                px.pen.polygon([(xa, yy(f0, r0)), (xb, yy(f1, r0)), (xb, yy(f1, r1)), (xa, yy(f0, r1))], fill=cols[(k * 3 + shelf_ * 2 + (sx > 0)) % 7])
    px.pen.polygon([(134, 104), (186, 104), (390, 224), (-70, 224)], fill="#e9e2d0")
    for k in range(9):
        t0, t1 = (k / 9) ** 1.8, ((k + 0.5) / 9) ** 1.8
        px.pen.polygon([(160 - 2 - 6 * t0, 104 + 120 * t0), (160 + 2 + 6 * t0, 104 + 120 * t0), (160 + 2 + 6 * t1, 104 + 120 * t1), (160 - 2 - 6 * t1, 104 + 120 * t1)], fill="#ff9a1f")
    for x, y, r, c in ((186, 104, 11, "#1f62e8"), (118, 112, 17, "#46b64a")):
        px.paste(lambda a, r=r, c=c: rear_trolley(a, r * 1.4, r * 1.5, r, c), x, y, int(r * 2.8), int(r * 3))
    px.paste(lambda a: rear_trolley(a, 52, 54, 37, "#e2263a"), 108, 116, 104, 108)
    px.text(48, 6, "LAP 2/3", "#ffffff", 1)
    px.text(160, 6, "AISLE 7: CEREAL", "#ffe14a", 1)
    px.text(272, 6, "0:47:21", "#ffffff", 1)
    px.text(40, 188, "3rd", "#ffe14a", 3)
    px.text(284, 198, "88 kph", "#ffffff", 1)
    px.pen.rectangle((254, 212, 314, 218), fill="#223")
    px.pen.rectangle((255, 213, 300, 217), fill="#ff5a1f")
    px.save("screen_trolley")


def zombie_blob(a, x, y, r):
    a.oval(x, y, r, r * 0.9, "#7a35d0", INK, 2)
    for dx in (-0.35, 0.35):
        a.oval(x + dx * r, y - 0.15 * r, r * 0.25, r * 0.3, "#ffffff")
        a.oval(x + dx * r, y - 0.1 * r, r * 0.12, r * 0.15, INK)


def rear_trolley(a, x, y, r, c):
    """A rival, from behind: a bear at the bar."""
    w = r * 0.07
    a.poly([(x - r, y - r * 0.1), (x + r, y - r * 0.1), (x + r * 0.76, y + r * 0.85), (x - r * 0.76, y + r * 0.85)], "#dfe6ee", INK, w)
    for k in range(1, 7):
        t = -1 + 2 * k / 7
        a.line([(x + t * r, y - r * 0.08), (x + t * r * 0.76, y + r * 0.83)], "#75808f", w * 0.8)
    for k in range(1, 4):
        a.line([(x - r * (1 - 0.07 * k), y - r * 0.1 + r * 0.24 * k), (x + r * (1 - 0.07 * k), y - r * 0.1 + r * 0.24 * k)], "#75808f", w * 0.8)
    for sx in (-1, 1):
        a.oval(x + sx * r * 0.62, y + r * 1.08, r * 0.15, r * 0.24, INK)
        a.oval(x + sx * r * 0.42, y - r * 1.15, r * 0.20, r * 0.20, "#c98544", INK, w)
    a.oval(x, y - r * 0.75, r * 0.58, r * 0.54, "#c98544", INK, w)
    a.box(x - r * 0.60, y - r * 1.0, x + r * 0.60, y - r * 0.72, c, INK, w, r * 0.1)
    a.line([(x - r * 1.1, y - r * 0.14), (x + r * 1.1, y - r * 0.14)], c, r * 0.20)


def sides(name, draw, words, back, shape=(420, 900)):
    """A cabinet's two sides: the picture turned over for the left one, its words not."""
    w, h = shape
    for q in "rl":
        a = Art(w, h)
        back(a)
        draw(a)
        if q == "l":
            a.im = a.im.transpose(Image.FLIP_LEFT_RIGHT)
            a.pen = ImageDraw.Draw(a.im)
        words(a, 1 if q == "r" else -1)
        a.save(f"side_{name}_{q}")


def cabinet_prints():
    w, h = 420, 900
    # Gull.
    def back(a):
        a.fade(0, 0, w, h, "#ffcf4a", "#e2263a")
        a.rays(210, 420, 16, "#ff8f3a")
        a.box(0, 690, w, h, "#1b1140")
        for x, y in ((0, 600), (56, 640), (110, 570), (168, 650), (226, 610), (286, 560), (340, 630), (392, 590)):
            a.box(x, y, x + 50, h, "#1b1140")
            for k in range(3):
                a.box(x + 9, y + 16 + 40 * k, x + 18, y + 32 + 40 * k, "#ffcf4a")
                a.box(x + 30, y + 16 + 40 * k, x + 39, y + 32 + 40 * k, "#ffcf4a")

    sides("gull", lambda a: gull(a, 220, 440, 118), lambda a, f: (a.text(210, 730, "MEGA", 92, "#ffffff", line=INK, width=7, wide=270, angle=6), a.text(210, 822, "GULL!", 108, "#ffd23c", line=INK, width=7, wide=330, angle=6)), back)
    a = Art(1000, 370)
    a.fade(0, 0, 1000, 370, "#3a1580", "#ff3b4a")
    a.rays(500, 200, 22, "#ff6a3a")
    gull(a, 142, 190, 76)
    a.text(634, 130, "MEGA GULL", 160, "#ffe14a", line=INK, width=11, wide=660, shadow="#5a0a2e", drop=9)
    a.text(620, 276, "ATTACK", 142, "#ffffff", line=INK, width=11, wide=520, shadow="#5a0a2e", drop=9)
    a.save("marquee_gull")
    a = Art(1000, 400, "#14102e")
    a.rays(500, 500, 20, "#241a52")
    for x, c in ((150, "#e2263a"), (590, "#1f62e8")):
        a.box(x - 60, 60, x + 330, 330, None, c, 9, 40)
        a.text(x + 140, 356, "PLAYER 1" if x < 300 else "PLAYER 2", 36, c, wide=170)
    a.text(500, 30, "MOVE   ·   PECK   ·   SQUAWK   ·   STEAL CHIPS", 32, "#ffe14a", wide=760)
    a.save("deck_gull")
    a = Art(1000, 720, "#0c0a18")
    for k in range(16):
        a.poly([(k * 70 - 60, 0), (k * 70 - 24, 0), (k * 70 - 64, 720), (k * 70 - 100, 720)], "#1c1440")
    a.text(500, 36, "HOW MANY CHIPS CAN ONE GULL EAT?", 34, "#ffe14a", wide=620)
    a.text(500, 690, "ALL OF THEM.", 34, "#ff5a5a", wide=230)
    a.save("bezel_gull")
    a = Art(700, 560, "#e2263a")
    a.rays(350, 300, 18, "#c01828")
    for x, y, r in ((90, 440, 50), (610, 430, 54), (100, 120, 40), (604, 110, 44)):
        a.poly([(x - r * 0.5, y - r), (x + r * 0.5, y - r), (x + r * 0.36, y + r), (x - r * 0.36, y + r)], "#ffffff", INK, 5)
        for k in range(4):
            a.box(x - r * 0.42 + k * r * 0.22, y - r * 1.6 + 6 * (k % 2), x - r * 0.28 + k * r * 0.22, y - r * 0.9, "#ffd23c", INK, 3)
    a.save("front_gull")

    # Noodle ninja.
    def back2(a):
        a.fade(0, 0, w, h, "#fbfbff", "#f2eef8")
        for k, c in enumerate(("#ff4f93", "#ffffff", "#2fc4e8", "#ffe07a")):
            pts = [(x, 500 + 58 * k + 60 * math.sin(x / 90 + 0.4)) for x in range(-10, w + 20, 10)]
            a.line(pts, c, 44)

    sides("noodle", lambda a: (ninja(a, 215, 330, 104), bowl(a, 210, 740, 104)), lambda a, f: (a.text(210, 100, "NOODLE", 80, "#ff4f93", line="#1b1f5c", width=5, wide=300), a.text(210, 176, "NINJA", 80, "#2b3a8c", line="#ffffff", width=5, wide=260)), back2)
    a = Art(1000, 208, "#ffffff")
    a.rays(500, 104, 26, "#ffe3ee")
    bowl(a, 100, 90, 74)
    ninja(a, 905, 70, 42)
    a.text(490, 108, "NOODLE NINJA", 136, "#ff3f88", line="#1b1f5c", width=8, wide=680, shadow="#7fe0f0", drop=7)
    a.save("marquee_noodle")
    a = Art(1000, 330, "#fbfbff")
    for k, c in enumerate(("#ff4f93", "#2fc4e8", "#ffe07a")):
        a.line([(x, 60 + 34 * k + 34 * math.sin(x / 120)) for x in range(-20, 1040, 20)], c, 24)
    a.text(500, 300, "SLURP · CHOP · FLIP", 36, "#1b1f5c", wide=360)
    a.save("deck_noodle")

    # Zombie brunch.
    def back3(a):
        a.fade(0, 0, w, h, "#2a1048", "#7a2a86")
        a.rays(210, 420, 14, "#4a1a6a")
        for x in range(0, w, 60):
            for y in range(760, h, 60):
                if (x + y) // 60 % 2:
                    a.box(x, y, x + 60, y + 60, "#46d65a")

    sides("brunch", lambda a: zombie(a, 180, 400, 122), lambda a, f: (a.text(210, 90, "ZOMBIE", 104, "#8fe04a", line=INK, width=8, wide=330, angle=4 * f), a.text(210, 186, "BRUNCH", 104, "#ffe14a", line=INK, width=8, wide=350, angle=4 * f)), back3)
    a = Art(1000, 360, "#2a1048")
    a.rays(500, 180, 24, "#5a1f86")
    zombie(a, 110, 150, 82, toast=False)
    zombie(a, 860, 130, 70)
    a.text(490, 124, "ZOMBIE", 160, "#8fe04a", line=INK, width=11, wide=500, shadow="#12041f", drop=9)
    a.text(490, 264, "BRUNCH", 150, "#ffe14a", line=INK, width=11, wide=520, shadow="#12041f", drop=9)
    a.save("marquee_brunch")
    a = Art(1000, 640, "#120a1e")
    for k in range(30):
        a.oval((k * 377) % 1000, (k * 211) % 640, 24, 18, "#2a1048")
        a.oval((k * 377) % 1000, (k * 211) % 640, 9, 8, "#8fe04a")
    a.text(500, 28, "THEY WANT EGGS. GIVE THEM NONE.", 32, "#8fe04a", wide=600)
    a.save("bezel_brunch")
    a = Art(700, 540, "#46b64a")
    a.rays(350, 250, 18, "#3a9a40")
    for x, y in ((90, 110), (612, 120), (96, 430), (606, 436)):
        a.oval(x, y, 70, 54, "#ffffff", INK, 5)
        a.oval(x + 6, y - 4, 27, 24, "#ffb21f", INK, 4)
    a.save("front_brunch")
    a = Art(1000, 270, "#2a1048")
    a.text(500, 60, "AIM HIGH  ·  SHOOT OFF SCREEN TO RELOAD", 40, "#ffe14a", wide=620)
    a.text(500, 200, "NO REAL WAITERS WERE HARMED", 30, "#8fe04a", wide=430)
    a.save("gun_front")
    a = Art(600, 600, "#26262b")
    for i in range(16):
        for j in range(16):
            x, y, t = 19 + 37.5 * i, 19 + 37.5 * j, 1 if (i + j) % 2 else -1
            a.line([(x - 9, y - 9 * t), (x + 9, y + 9 * t)], "#6a6a74", 5)
    a.save("tread")

    # Trolley dash.
    def back4(a):
        a.fade(0, 0, 420, 880, "#12b5a5", "#0b5a78")
        for k in range(9):
            a.poly([(0, 700 - 86 * k), (420, 560 - 86 * k), (420, 580 - 86 * k), (0, 736 - 86 * k)], "#1fd0bb")
        for x in range(0, 420, 42):
            for y in (800, 842):
                a.box(x, y, x + 42, y + 42, "#ffffff" if (x // 42 + y // 42) % 2 else "#14141c")

    sides("trolley", lambda a: trolley(a, 190, 520, 122), lambda a, f: (a.text(210, 90, "TROLLEY", 88, "#ffffff", line=INK, width=7, wide=340, angle=7 * f), a.text(214, 184, "DASH", 116, "#ffd23c", line=INK, width=8, wide=290, angle=7 * f), a.text(210, 742, "WIPE CLEAN ONLY", 34, "#ffffff", wide=260)), back4, (420, 890))
    a = Art(1000, 380, "#0ba08f")
    for k in range(14):
        a.poly([(k * 90 - 120, 380), (k * 90 - 80, 380), (k * 90 + 60, 0), (k * 90 + 20, 0)], "#1fd0bb")
    trolley(a, 168, 220, 104)
    a.text(650, 124, "TROLLEY", 150, "#ffffff", line=INK, width=11, wide=580, angle=3, shadow="#063a40", drop=9)
    a.text(660, 272, "DASH", 170, "#ffd23c", line=INK, width=11, wide=470, angle=3, shadow="#063a40", drop=9)
    a.save("marquee_trolley")
    a = Art(1000, 690, "#0a1418")
    for x in range(0, 1000, 50):
        for y in (0, 640):
            a.box(x, y, x + 50, y + 50, "#ffffff" if (x // 50 + (y > 0)) % 2 else "#14141c")
    a.save("bezel_trolley")
    a = Art(800, 480, "#0b5a78")
    a.rays(400, 480, 22, "#0ba08f")
    a.text(400, 120, "BUCKLE UP. PAY LATER.", 56, "#ffd23c", line=INK, width=5, wide=520)
    a.save("front_trolley")


def machine_prints():
    a = Art(160, 240, "#c81a10")
    a.box(10, 10, 150, 230, "#ff4a22", "#ffd0a0", 6, 14)
    a.box(70, 40, 90, 150, "#2a0604", r=6)
    a.text(80, 196, "1 TOKEN", 30, "#ffffff", wide=120)
    a.save("coin_slot")
    # The claw machine.
    a = Art(1000, 330, "#0a86c8")
    a.rays(500, 340, 24, "#17a8e6")
    crab(a, 146, 212, 96)
    crab(a, 860, 212, 90, shell="#ff4f93")
    a.text(500, 116, "GRABBY", 146, "#ffe14a", line=INK, width=10, wide=460, shadow="#063a5a", drop=9)
    a.text(500, 246, "CRAB", 140, "#ffffff", line=INK, width=10, wide=340, shadow="#063a5a", drop=9)
    a.save("marquee_crab")
    a = Art(1000, 740, "#ff4f86")
    for k in range(13):
        a.box(k * 80, 0, k * 80 + 40, 740, "#ff6f9e")
    a.box(0, 0, 1000, 26, "#ffe14a")
    a.text(260, 90, "PRIZES", 74, "#ffffff", line=INK, width=6, wide=290)
    a.poly([(210, 140), (310, 140), (260, 186)], "#ffe14a", INK, 5)
    a.text(750, 90, "TOKENS", 74, "#ffffff", line=INK, width=6, wide=290)
    a.text(500, 692, "ONE CLAW. NO REFUNDS. MANY FEELINGS.", 46, "#ffffff", line=INK, width=4, wide=780)
    a.save("claw_front")
    a = Art(900, 740, "#ff4f86")
    for k in range(12):
        a.box(k * 80, 0, k * 80 + 40, 740, "#ff6f9e")
    a.box(0, 0, 900, 26, "#ffe14a")
    a.oval(450, 390, 300, 280, "#2fc4e8", INK, 8)
    crab(a, 450, 470, 160)
    a.save("claw_side")
    a = Art(1000, 200, "#1b1140")
    a.text(230, 100, "GRABBY SAYS: THE BLUE ONE!", 40, "#ffe14a", wide=400)
    a.box(470, 24, 680, 176, None, "#2fc4e8", 6, 30)
    a.text(815, 70, "MOVE, THEN PRESS", 34, "#ffffff", wide=260)
    a.text(815, 126, "THEN HOPE", 34, "#ff7ab0", wide=170)
    a.save("claw_desk")
    a = Art(900, 840)
    a.fade(0, 0, 900, 840, "#aee9ff", "#3aa8e8")
    a.rays(450, 840, 20, "#7fd8f8")
    for x, y, r in ((160, 200, 60), (700, 140, 74), (450, 320, 52)):
        for dx, f in ((-0.9, 0.7), (0, 1), (0.95, 0.75)):
            a.oval(x + dx * r, y, r * f, r * f * 0.8, "#ffffff")
    for x, y in ((90, 420), (300, 90), (560, 480), (820, 380), (420, 180)):
        a.star(x, y, 34, "#ffe14a", line=INK, width=4)
    a.save("claw_back")
    # Change.
    a = Art(580, 1260, "#1c49c8")
    for k in range(9):
        a.poly([(0, 180 * k - 100), (580, 180 * k - 330), (580, 180 * k - 250), (0, 180 * k - 20)], "#255ae6")
    a.box(40, 40, 540, 230, "#fff3d6", INK, 7, 26)
    a.text(290, 100, "NOTES IN,", 62, "#d61f28", wide=360)
    a.text(290, 172, "TOKENS OUT", 62, "#1c49c8", wide=400)
    a.text(170, 420, "5", 90, "#ffd23c", line=INK, width=6)
    a.text(410, 420, "10", 90, "#ffd23c", line=INK, width=6)
    for x, n in ((170, "10 TOKENS"), (410, "22 TOKENS")):
        a.text(x, 486, n, 34, "#ffffff", wide=190)
    a.oval(290, 1010, 190, 170, "#ffd23c", INK, 8)
    a.oval(290, 1010, 156, 138, None, "#c8841a", 7)
    a.star(290, 1010, 96, "#fff3d6", line=INK, width=6)
    a.text(290, 1220, "TAKES ALL NOTES. GIVES NO ADVICE.", 28, "#ffffff", wide=460)
    a.save("change_front")
    a = Art(580, 240, "#ffd23c")
    a.rays(290, 120, 20, "#ffe680")
    a.text(290, 96, "CHANGE", 132, "#d61f28", line=INK, width=8, wide=460)
    a.text(290, 194, "O-MATIC", 62, "#1c49c8", line="#ffffff", width=4, wide=260)
    a.save("marquee_change")


def table_prints():
    # Air hockey: the ice, then the skirt from the middle of the back round by the left.
    w, h = 1420, 720
    a = Art(w, h, "#f4fbff")
    for i in range(48):
        for j in range(24):
            a.oval(15 + 29.6 * i, 15 + 30 * j, 2.2, 2.2, "#8fb0c4")
    a.box(w / 2 - 7, 0, w / 2 + 7, h, "#e2263a")
    a.oval(w / 2, h / 2, 150, 150, "#f4fbff", "#1f62e8", 10)
    g.duck_face(a, w / 2, h / 2 - 4, 82)
    for x in (0, w):
        a.oval(x, h / 2, 190, 190, None, "#e2263a", 10)
        for y in (150, h - 150):
            a.oval(abs(x - 330), y, 60, 60, None, "#1f62e8", 8)
            a.oval(abs(x - 330), y, 9, 9, "#1f62e8")
    for x, t in ((270, 90), (w - 270, -90)):
        a.text(x, h / 2, "PUCK DUCK", 62, "#1f62e8", wide=330, angle=-t)
    a.save("hockey_ice")
    long = 2 * (2.24 + 1.19) - 0.16 * (8 - TAU)
    w, h = 3300, 200
    a = Art(w, h, "#123a9c", 1)
    k_ = w / long
    for i in range(34):
        a.poly([(i * 100, h), (i * 100 + 40, h), (i * 100 + 100, 0), (i * 100 + 60, 0)], "#1c4cc4")
    a.box(0, 0, w, 14, "#ffd23c")
    for x in (w / 2 - 0.70 * k_, w / 2 + 0.70 * k_):
        a.text(x, 104, "PUCK DUCK", 104, "#ffffff", line=INK, width=8, wide=330)
    for x in (30, w - 30 - 330):
        a.text(x + 165, 104, "PUCK DUCK", 104, "#ffd23c", line=INK, width=8, wide=330)
    a.save("hockey_skirt")
    a = Art(520, 160, "#140404")
    a.text(150, 80, "5", 120, "#ff3a1a", "slab")
    a.text(370, 80, "4", 120, "#ff3a1a", "slab")
    a.box(250, 50, 270, 70, "#ff3a1a")
    a.box(250, 92, 270, 112, "#ff3a1a")
    a.save("hockey_score")
    # The alley.
    a = Art(500, 1160)
    for k in range(3):
        y = 560 - 150 * k
        a.poly([(250, y - 60), (330, y + 40), (290, y + 40), (250, y - 10), (210, y + 40), (170, y + 40)], "#8a2a10")
    a.line([(30, 0), (30, 1160)], "#e2b04a", 5)
    a.line([(470, 0), (470, 1160)], "#e2b04a", 5)
    a.save("lane")
    w, h = 850, 1094
    a = Art(w, h, "#1c3fae")
    a.rays(w / 2, h * 0.62, 22, "#2450d0")
    px = h / 1.094

    def spot(u, v):
        return w / 2 + u * px, h - v * px

    for u, v, r, c in ((0, 0.42, 0.335, "#d61f28"), (0, 0.50, 0.215, "#ffc928"), (0, 0.62, 0.105, "#fff3d6"), (0, 0.845, 0.085, "#17a35b"), (-0.335, 0.96, 0.070, "#ff4f93"), (0.335, 0.96, 0.070, "#ff4f93")):
        a.oval(*spot(u, v), r * px, r * px, c)
    for u, v, n, c in ((0.17, 0.17, "10", "#ffffff"), (0.13, 0.31, "20", "#ffffff"), (0.155, 0.50, "30", INK), (0.0, 0.70, "40", INK), (0.13, 0.845, "50", "#ffffff"), (-0.335, 0.86, "100", "#ffffff"), (0.335, 0.86, "100", "#ffffff"), (-0.13, 0.31, "20", "#ffffff"), (-0.155, 0.50, "30", INK)):
        a.text(*spot(u, v), n, 50, c, line=None if c == INK else INK, width=0 if c == INK else 5)
    a.save("target")
    a = Art(850, 370, "#d61f28")
    a.rays(425, 400, 22, "#ee4a3a")
    a.text(425, 180, "ROLL IT!", 170, "#ffd23c", line=INK, width=10, wide=640)
    a.text(425, 320, "DON'T BOWL IT", 50, "#ffffff", line=INK, width=4, wide=330)
    a.save("target_back")
    a = Art(860, 530, "#1c3fae")
    a.rays(430, 560, 20, "#2450d0")
    a.text(430, 124, "9 BALLS · 1 TOKEN", 70, "#ffd23c", line=INK, width=5, wide=620)
    a.save("alley_front")
    a = Art(860, 465, "#14102e")
    a.box(0, 0, 860, 290, "#d61f28")
    a.rays(430, 150, 22, "#ee4a3a")
    a.box(0, 290, 860, 465, "#14102e")
    a.text(430, 88, "ALLEY", 130, "#ffd23c", line=INK, width=9, wide=520)
    a.text(430, 212, "ROLLER", 130, "#ffffff", line=INK, width=9, wide=600)
    for x, words, n in ((230, "SCORE", "270"), (630, "BALLS LEFT", "3")):
        a.box(x - 170, 306, x + 170, 452, "#240604", "#ffd23c", 5, 14)
        a.text(x, 330, words, 24, "#ffd23c", wide=130)
        a.text(x, 398, n, 90, "#ff3a1a")
    a.save("marquee_alley")

    def back(a):
        a.fade(0, 0, 1480, 1040, "#d61f28", "#1c3fae")
        for k in range(18):
            a.poly([(k * 110 - 300, 1040), (k * 110 - 260, 1040), (k * 110 + 90, 0), (k * 110 + 50, 0)], "#c8203a" if k % 2 else "#2a4fc8")

    def words(a, f):
        x = 740 + f * 450
        a.oval(x, 420, 210, 210, "#fff3d6", INK, 10)
        a.oval(x, 420, 140, 140, "#ffc928", INK, 8)
        a.oval(x, 420, 62, 62, "#d61f28", INK, 8)
        a.text(740 - f * 260, 880, "ALLEY ROLLER", 120, "#ffd23c", line=INK, width=9, wide=780)

    sides("alley", lambda a: None, words, back, (1480, 1040))


def pinball_prints():
    a = Art(1000, 790)
    a.fade(0, 0, 1000, 790, "#1a0a4a", "#ff4a2a")
    a.rays(500, 460, 26, "#ff7a2a")
    taco(a, 500, 560, 220)
    a.text(500, 100, "TACO", 190, "#ffe14a", line=INK, width=13, wide=520, shadow="#4a0a10", drop=10)
    a.text(500, 700, "VOLCANO", 170, "#ffffff", line=INK, width=13, wide=800, shadow="#4a0a10", drop=10)
    a.save("backglass")
    px = Pixels(128, 35, "#180600")
    px.text(64, 0, "TACO TIME!", "#ff8a1f", 1, None)
    px.text(64, 12, "12,480,050", "#ffb24a", 1, None)
    px.text(64, 23, "BALL 2  EXTRA CHEESE", "#ff8a1f", 1, None)
    im = np.asarray(px.im.resize((128 * 6, 35 * 6), Image.NEAREST)).astype(np.float32)
    y, x = np.mgrid[0:im.shape[0], 0:im.shape[1]]
    im *= np.where(np.hypot(x % 6 - 2.5, y % 6 - 2.5) < 2.9, 1.0, 0.25)[..., None]
    g.keep(Image.fromarray(im.astype(np.uint8)).convert("RGBA"), "dots")
    a = Art(200, 200, "#e2263a")
    a.oval(100, 100, 92, 92, "#ffe14a", "#ffffff", 8)
    a.star(100, 100, 66, "#e2263a", 8, 0.55)
    a.text(100, 100, "100", 44, "#ffffff", line=INK, width=4)
    a.save("bumper")
    # The playfield, foot to the player.
    w, h = 580, 1054
    a = Art(w, h)
    a.fade(0, 0, w, h, "#3a1580", "#e2443a")
    a.rays(w / 2 - 20, 300, 24, "#6a2496")
    for x, y, r in ((60, 640, 90), (470, 700, 110), (420, 170, 70)):
        a.poly([(x - r, y + r), (x - r * 0.3, y - r * 0.6), (x + r * 0.3, y - r * 0.6), (x + r, y + r)], "#5a2030", INK, 5)
        a.poly([(x - r * 0.3, y - r * 0.6), (x + r * 0.3, y - r * 0.6), (x + r * 0.1, y + r * 0.2), (x - r * 0.1, y - r * 0.1)], "#ff8a1f")
    shell_taco(a, 270, 640, 112)
    a.text(270, 770, "TACO VOLCANO", 56, "#ffe14a", line=INK, width=6, wide=310)
    for k, (word, c) in enumerate((("T", "#ff5a5a"), ("A", "#ffd23c"), ("C", "#46d65a"), ("O", "#4ab8ff"))):
        x = 148 + 82 * k
        a.oval(x, 850, 31, 31, c, "#ffffff", 5)
        a.text(x, 850, word, 40, "#ffffff", line=INK, width=4)
    for k in range(5):
        a.poly([(442, 560 - 44 * k), (466, 592 - 44 * k), (418, 592 - 44 * k)], "#fff6b0" if k < 3 else "#ff9a3a", INK, 3)
        a.poly([(92, 520 - 44 * k), (114, 550 - 44 * k), (70, 550 - 44 * k)], "#a0ffd0" if k < 2 else "#2fa87a", INK, 3)
    for x, y, r in ((165, 316, 52), (357, 274, 52), (270, 421, 52)):
        a.star(x, y, r * 1.45, "#ffe14a", 12, 0.72, INK, 4)
    a.box(508, 60, 580, h, "#241046")
    for k in range(9):
        a.poly([(544, 200 + 90 * k), (562, 226 + 90 * k), (526, 226 + 90 * k)], "#ffd23c")
    a.poly([(0, h), (0, 930), (180, 1010), (330, 1010), (508, 930), (508, h)], "#14102e", "#ffd23c", 5)
    a.text(254, 1032, "SHOOT AGAIN, AMIGO", 30, "#ffd23c", wide=250)
    a.save("playfield")
    a = Art(620, 275, "#a81820")
    a.rays(310, 300, 20, "#d63030")
    a.box(170, 60, 400, 262, "#26262b", "#c8ced8", 6, 10)
    for x in (230, 340):
        a.box(x - 34, 84, x + 34, 170, "#ff4a22", "#ffd0a0", 4, 8)
        a.box(x - 5, 96, x + 5, 144, "#2a0604", r=3)
    a.box(205, 196, 365, 244, "#101014", r=6)
    a.text(90, 130, "START", 34, "#ffffff", wide=100)
    a.save("pin_front")

    def back(a):
        a.fade(0, 0, 1270, 500, "#3a1580", "#ff4a2a")
        a.rays(420, 500, 22, "#ff7a2a")

    def draw(a):
        taco(a, 330, 390, 130)
        shell_taco(a, 1090, 200, 90, 0.4)

    sides("taco", draw, lambda a, f: a.text(635 + f * 110, 330, "TACO VOLCANO", 108, "#ffe14a", line=INK, width=9, wide=600, shadow="#4a0a10", drop=8), back, (1270, 500))


def counter_prints():
    a = Art(2400, 290, "#4a1a9c")
    for k in range(25):
        a.poly([(k * 100 - 20, 0), (k * 100 + 30, 0), (k * 100 + 5, 60)], "#ffd23c" if k % 2 else "#ff4f93")
    a.text(1200, 170, "PRIZE COUNTER", 150, "#ffd23c", line=INK, width=10, wide=1050, shadow="#1a0640", drop=8)
    for x in (300, 2100):
        a.text(x, 140, "TICKETS HERE", 56, "#ffffff", line=INK, width=5, wide=400)
        a.text(x, 214, "TEARS OVER THERE", 34, "#ff9cc0", wide=330)
    a.save("counter_front")
    a = Art(1200, 285, "#bfeaf6", 1)
    for k in range(20):
        a.box(k * 60, 0, k * 60 + 30, 285, "#ffe3ee")
    a.save("counter_in")
    a = Art(1200, 120, "#fff14a")
    for k, n in enumerate(("40", "75", "120", "250", "900", "9999")):
        a.box(k * 200 + 6, 6, k * 200 + 194, 114, "#fff14a" if k % 2 else "#ffffff", "#e2263a", 8, 10)
        a.text(k * 200 + 100, 46, n, 58, INK, wide=min(150, 48 * len(n)))
        a.text(k * 200 + 100, 92, "TICKETS", 22, "#e2263a", wide=110)
    a.save("price_cards")
    a = Art(1800, 100, "#ffb84a")
    for k in range(12):
        a.box(k * 150 + 8, 10, k * 150 + 142, 90, None, "#a8321a", 5)
        a.text(k * 150 + 75, 50, "TICKET", 30, "#a8321a", wide=96)
        a.line([(k * 150, 0), (k * 150, 100)], "#7a4a1a", 3)
    a.save("tickets")


def prints(folder):
    g.faces()
    g.seams()
    g.boxes()
    screens()
    cabinet_prints()
    machine_prints()
    table_prints()
    pinball_prints()
    counter_prints()
