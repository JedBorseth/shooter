"""Room kit for Breakwater's buildings (tools/breakwater_layout.py places it;
tools/breakwater_models.py imports this module, which registers the models
in slamcity_models.MODELS).

What a working terminal's rooms hold, as merged procedural models (they
add triangles to the room's chunk, not draw calls): task chairs, desk
setups with monitors, keyboards and phones, a printer, a plan chest, a
kitchenette (fridge, sink unit and wall cupboards, kettle and coffee
machine), a wall TV, first-aid and eyewash stations, framed notices, and
the workshop's pillar drill, bench grinder, vice and parts washer, a pallet
truck, a drum trolley and a spill kit.

Local space as every model's: y up, the front faces +z, origin on the floor
(or, for wall pieces, on the wall's face at the given height).
"""

from __future__ import annotations

import math

from slamcity_models import Model, model

PI = math.pi


@model
def office_chair(b: Model, turn=0.0):
    """A task chair: five castors on a star base, the gas lift, a padded seat
    and a backrest on its spine, armrests."""
    for k in range(5):
        t = turn + 2 * PI * k / 5
        c, s = math.cos(t), math.sin(t)
        b.tube([(0.0, 0.1, 0.0), (c * 0.3, 0.075, s * 0.3)], 0.022, "trim_black", sides=5)
        b.cyl("x", c * 0.3 - 0.02, c * 0.3 + 0.02, (0.03, s * 0.3), 0.03, "trim_black", sides=6, detail=True)
    b.cyl("y", 0.08, 0.3, (0.0, 0.0), 0.035, "trim_black", sides=8)
    b.cyl("y", 0.3, 0.42, (0.0, 0.0), 0.02, "chrome", sides=8, detail=True)
    b.smooth_hull([(x, y, z) for x in (-0.24, 0.24) for y in (0.42, 0.5) for z in (-0.22, 0.24)], "seat_fabric",
                  levels=1)
    b.box(-0.03, 0.03, 0.45, 0.62, -0.26, -0.2, "trim_black")
    b.smooth_hull([(x, y, z) for x in (-0.22, 0.22) for y in (0.6, 1.02) for z in (-0.26, -0.2)]
                  + [(0.0, 0.8, -0.18)], "seat_fabric", levels=1)
    for x in (-0.25, 0.25):
        b.box(x - 0.02, x + 0.02, 0.5, 0.66, -0.05, -0.01, "trim_black", detail=True)
        b.box(x - 0.035, x + 0.035, 0.66, 0.69, -0.14, 0.12, "trim_black", detail=True)


@model
def desk_setup(b: Model, screens=2, phone=True):
    """What sits on a desk (origin on the desktop, the user at +z): one or
    two monitors on stands showing dim work, a keyboard and mouse, a desk
    phone, a row of binders, papers and a mug."""
    for k in range(screens):
        x = (k - (screens - 1) / 2) * 0.58
        yaw = -0.2 * (k - (screens - 1) / 2)
        c, s = math.cos(yaw), math.sin(yaw)

        def p(lx, y, lz):
            return (x + lx * c + lz * s, y, -0.25 + -lx * s + lz * c)

        b.box(x - 0.11, x + 0.11, 0.0, 0.012, -0.34, -0.17, "trim_black")
        b.cyl("y", 0.01, 0.2, (x, -0.29), 0.018, "trim_black", sides=6)
        b.hull([p(lx, y, lz) for lx in (-0.27, 0.27) for y in (0.14, 0.47) for lz in (-0.04, -0.015)], "trim_black")
        b.hull([p(lx, y, lz) for lx in (-0.255, 0.255) for y in (0.155, 0.455) for lz in (-0.013, -0.012)],
               "screen_process", detail=True)
        for j, (yy, w, lk) in enumerate(((0.42, 0.3, "screen_header"), (0.37, 0.22, "screen_line"),
                                         (0.33, 0.25, "screen_level"))):
            b.hull([p(lx, y, lz) for lx in (-0.22, -0.22 + w) for y in (yy - 0.01, yy + 0.01)
                    for lz in (-0.011, -0.0105)], lk, detail=True)
    b.box(-0.23, 0.23, 0.0, 0.025, 0.02, 0.18, "key_grey", bevel=0.005)
    b.box(-0.22, 0.22, 0.025, 0.028, 0.03, 0.17, "trim_black", detail=True)
    b.box(0.3, 0.36, 0.0, 0.03, 0.06, 0.16, "trim_black", bevel=0.008, detail=True)
    if phone:
        b.box(-0.62, -0.42, 0.0, 0.07, -0.05, 0.15, "trim_black", bevel=0.015)
        b.box(-0.6, -0.44, 0.07, 0.1, -0.03, 0.02, "trim_black", bevel=0.01, detail=True)
    for k, col in enumerate(("bin_blue", "bin_red", "bin_blue", "label_white", "bin_blue")):
        b.box(0.48 + k * 0.055, 0.53 + k * 0.055, 0.0, 0.31, -0.38, -0.1, col, detail=True)
    b.box(0.08, 0.3, 0.0, 0.006, 0.08, 0.38, "paper_white", detail=True)
    b.cyl("y", 0.0, 0.1, (-0.3, 0.12), 0.04, "plastic_white", sides=10, detail=True)


@model
def printer(b: Model):
    """A floor-standing office printer: the body, its paper trays, the output
    tray and control panel."""
    b.box(-0.3, 0.3, 0.0, 0.95, -0.28, 0.28, "plastic_white", bevel=0.02)
    for k in range(3):
        b.box(-0.28, 0.28, 0.12 + k * 0.17, 0.14 + k * 0.17, 0.28, 0.285, "trim_black", detail=True)
    b.box(-0.28, 0.2, 0.95, 1.12, -0.26, 0.1, "plastic_white", bevel=0.015)
    b.box(-0.22, 0.18, 1.02, 1.03, 0.1, 0.26, "trim_black", detail=True)
    b.box(0.08, 0.28, 1.0, 1.06, 0.15, 0.27, "trim_black", bevel=0.01, detail=True)
    b.box(0.11, 0.24, 1.055, 1.062, 0.17, 0.25, "screen_process", detail=True)


@model
def plan_chest(b: Model, length=1.3):
    """A steel plan chest of shallow drawers with rolled drawings on top."""
    hl = length / 2
    b.box(-hl, hl, 0.0, 0.85, -0.45, 0.45, "locker_grey", bevel=0.01)
    for k in range(6):
        y = 0.08 + k * 0.13
        b.box(-hl + 0.03, hl - 0.03, y, y + 0.115, 0.45, 0.46, "locker_grey", detail=True)
        b.box(-0.12, 0.12, y + 0.08, y + 0.1, 0.46, 0.48, "chrome", detail=True)
    for k, (x, z) in enumerate(((-0.3, -0.2), (0.1, 0.05), (-0.05, 0.25))):
        b.cyl("x", x - 0.35, x + 0.35, (0.89 + 0.0 * k, z), 0.04, "paper_white", sides=8)


@model
def kitchenette(b: Model, length=2.4):
    """A wall kitchenette (its back to the wall at z = -0.32): base units with
    a worktop and a steel sink, wall cupboards over, a fridge at one end, a
    kettle and a coffee machine, mugs."""
    hl = length / 2
    b.box(-hl, hl - 0.65, 0.0, 0.86, -0.32, 0.28, "plastic_white", bevel=0.01)
    b.box(-hl, hl - 0.65, 0.86, 0.9, -0.32, 0.31, "worktop", bevel=0.005)
    n = int((length - 0.65) / 0.6)
    for k in range(n):
        x = -hl + 0.3 + k * 0.6
        b.box(x - 0.29, x + 0.29, 0.1, 0.84, 0.28, 0.29, "plastic_white", detail=True)
        b.box(x - 0.08, x + 0.08, 0.76, 0.78, 0.29, 0.31, "chrome", detail=True)
    b.box(-hl, hl - 0.65, 0.0, 0.1, 0.24, 0.27, "trim_black")
    # The sink: a steel bowl set in the worktop, the tap.
    sx = -hl + 0.55
    b.box(sx - 0.25, sx + 0.25, 0.895, 0.902, -0.2, 0.2, "chrome")
    b.box(sx - 0.2, sx + 0.2, 0.7, 0.9, -0.16, 0.16, "steel_dark")
    b.tube([(sx, 0.9, -0.25), (sx, 1.18, -0.25), (sx, 1.2, -0.08)], 0.015, "chrome", sides=6, detail=True)
    # Wall cupboards.
    b.box(-hl, hl - 0.65, 1.45, 2.15, -0.32, 0.02, "plastic_white", bevel=0.01)
    for k in range(n):
        x = -hl + 0.3 + k * 0.6
        b.box(x - 0.29, x + 0.29, 1.47, 2.13, 0.02, 0.03, "plastic_white", detail=True)
        b.box(x + 0.2, x + 0.24, 1.5, 1.56, 0.03, 0.05, "chrome", detail=True)
    # The fridge.
    fx = hl - 0.32
    b.box(fx - 0.3, fx + 0.3, 0.0, 1.75, -0.32, 0.3, "appliance_white", bevel=0.02)
    b.box(fx - 0.29, fx + 0.29, 1.15, 1.16, 0.3, 0.31, "trim_black", detail=True)
    b.box(fx + 0.2, fx + 0.23, 0.7, 1.05, 0.3, 0.34, "chrome", detail=True)
    b.box(fx + 0.2, fx + 0.23, 1.25, 1.5, 0.3, 0.34, "chrome", detail=True)
    # Kettle, coffee machine, mugs on the worktop.
    b.cyl("y", 0.9, 1.12, (sx + 0.6, 0.0), 0.08, "plastic_white", sides=10)
    b.box(sx + 0.66, sx + 0.7, 0.98, 1.08, -0.02, 0.02, "plastic_white", detail=True)
    cx = sx + 1.05
    b.box(cx - 0.15, cx + 0.15, 0.9, 1.3, -0.25, 0.1, "trim_black", bevel=0.02)
    b.box(cx - 0.12, cx + 0.12, 0.9, 1.05, 0.1, 0.18, "trim_black", detail=True)
    b.cyl("y", 0.92, 1.0, (cx, 0.12), 0.035, "paper_white", sides=8, detail=True)
    for k in range(3):
        b.cyl("y", 0.9, 0.99, (cx + 0.3 + k * 0.1, 0.15), 0.035, ("bin_blue", "plastic_white", "bin_red")[k],
              sides=8, detail=True)


@model
def wall_tv(b: Model):
    """A flat TV on a wall bracket (its back on the wall at z = 0), dark."""
    b.box(-0.08, 0.08, -0.15, 0.15, 0.0, 0.06, "trim_black")
    b.box(-0.55, 0.55, -0.33, 0.33, 0.06, 0.1, "trim_black", bevel=0.01)
    b.box(-0.53, 0.53, -0.31, 0.31, 0.1, 0.102, "glass_car", detail=True)


@model
def first_aid(b: Model, eyewash=False):
    """A green first-aid cabinet on the wall (back at z = 0, centred at its
    height), and with `eyewash` an eyewash station beside it: a bottle box,
    the sign over them."""
    b.box(-0.22, 0.22, -0.18, 0.18, 0.0, 0.12, "sign_green", bevel=0.01)
    b.box(-0.03, 0.03, -0.1, 0.1, 0.12, 0.125, "sign_white", detail=True)
    b.box(-0.1, 0.1, -0.03, 0.03, 0.12, 0.125, "sign_white", detail=True)
    b.box(-0.2, 0.2, 0.22, 0.34, 0.0, 0.006, "sign_green", detail=True)
    if eyewash:
        b.box(0.35, 0.65, -0.2, 0.2, 0.0, 0.1, "sign_green", bevel=0.01)
        for x in (0.43, 0.57):
            b.cyl("y", -0.14, 0.08, (x, 0.12), 0.045, "plastic_white", sides=8, detail=True)
            b.cyl("y", 0.08, 0.12, (x, 0.12), 0.02, "bin_blue", sides=6, detail=True)


@model
def notice(b: Model, w=0.42, h=0.6, look="sign_white"):
    """A framed notice or diagram on the wall (back at z = 0)."""
    b.box(-w / 2 - 0.02, w / 2 + 0.02, -h / 2 - 0.02, h / 2 + 0.02, 0.0, 0.015, "trim_black")
    b.box(-w / 2, w / 2, -h / 2, h / 2, 0.015, 0.018, look)
    for k in range(5):
        y = h / 2 - 0.08 - k * h / 7
        b.box(-w / 2 + 0.04, w / 2 - 0.04 - (k % 3) * 0.05, y - 0.006, y + 0.006, 0.018, 0.02, "trim_black",
              detail=True)


@model
def pillar_drill(b: Model):
    """A floor pillar drill: its base, the column, the table, the head with
    belt guard and motor, the quill and the feed handles."""
    b.box(-0.22, 0.22, 0.0, 0.08, -0.3, 0.2, "steel_green", bevel=0.01)
    b.cyl("y", 0.08, 1.6, (0.0, -0.18), 0.045, "chrome", sides=12)
    b.box(-0.18, 0.18, 0.85, 0.9, -0.1, 0.22, "steel_green", bevel=0.01)
    b.box(-0.15, 0.15, 1.35, 1.65, -0.28, 0.2, "steel_green", bevel=0.03)
    b.box(-0.14, 0.14, 1.65, 1.72, -0.26, 0.1, "steel_green", bevel=0.02)
    b.cyl("y", 1.55, 1.78, (0.0, -0.36), 0.1, "steel_green", sides=12)
    b.cyl("y", 1.18, 1.35, (0.0, 0.1), 0.025, "chrome", sides=8)
    for k in range(3):
        t = 2 * PI * k / 3
        b.tube([(0.15, 1.45, 0.0), (0.15 + math.cos(t) * 0.02, 1.45 + math.sin(t) * 0.18, math.cos(t) * 0.18 - 0.0)],
               0.008, "chrome", sides=4, detail=True)
    b.box(-0.06, 0.06, 1.5, 1.58, 0.2, 0.205, "safety_yellow", detail=True)


@model
def bench_grinder(b: Model):
    """A double-ended bench grinder on its pedestal: the motor, two wheels
    under guards, tool rests and spark screens."""
    b.box(-0.18, 0.18, 0.0, 0.03, -0.18, 0.18, "steel_dark")
    b.cyl("y", 0.03, 0.85, (0.0, 0.0), 0.05, "steel_grey", sides=10)
    b.box(-0.08, 0.08, 0.85, 0.88, -0.1, 0.1, "steel_grey")
    b.cyl("x", -0.14, 0.14, (0.98, 0.0), 0.08, "steel_grey", sides=12)
    for s in (-1, 1):
        b.cyl("x", *sorted((s * 0.15, s * 0.21)), (0.98, 0.0), 0.1, "steel_dark", sides=14)
        b.box(*sorted((s * 0.15, s * 0.22)), 0.9, 0.92, 0.06, 0.12, "steel_dark", detail=True)
        b.box(*sorted((s * 0.15, s * 0.22)), 1.05, 1.12, 0.07, 0.075, "glass_car", detail=True)


@model
def parts_washer(b: Model):
    """A parts washer: a red sink tank on a drum, its lid propped open, the
    brush hose."""
    b.cyl("y", 0.0, 0.85, (0.0, 0.0), 0.29, "steel_red", sides=14)
    b.box(-0.45, 0.45, 0.85, 1.05, -0.3, 0.3, "steel_red", bevel=0.02)
    b.box(-0.4, 0.4, 1.0, 1.06, -0.25, 0.25, "steel_dark", detail=True)
    b.hull([(x, y, z) for x in (-0.44, 0.44) for y, z in ((1.05, -0.3), (1.08, -0.3), (1.55, -0.45),
                                                          (1.57, -0.42))], "steel_red")
    b.tube([(0.3, 1.05, -0.2), (0.35, 1.3, -0.1), (0.2, 1.1, 0.1)], 0.012, "trim_black", sides=4, detail=True)


@model
def pallet_truck(b: Model):
    """A hand pallet truck: twin forks, the pump body and its tiller handle."""
    for x in (-0.25, 0.25):
        b.box(x - 0.08, x + 0.08, 0.04, 0.085, -0.6, 0.55, "steel_red", bevel=0.01)
        b.cyl("x", x - 0.03, x + 0.03, (0.04, -0.55), 0.04, "trim_black", sides=8, detail=True)
    b.box(-0.33, 0.33, 0.04, 0.2, 0.5, 0.65, "steel_red", bevel=0.02)
    b.cyl("y", 0.2, 0.42, (0.0, 0.6), 0.05, "steel_red", sides=10)
    b.cyl("x", -0.1, 0.1, (0.08, 0.68), 0.08, "trim_black", sides=10)
    b.tube([(0.0, 0.42, 0.62), (0.0, 1.15, 0.95)], 0.02, "steel_red", sides=6)
    b.tube([(-0.15, 1.18, 0.97), (0.15, 1.18, 0.97)], 0.022, "trim_black", sides=6)


@model
def drum_trolley(b: Model):
    """A drum trolley leaning on its wheels: the frame, cradle and handles."""
    for x in (-0.25, 0.25):
        b.tube([(x, 0.15, 0.0), (x, 1.35, -0.2)], 0.02, "steel_blue", sides=6)
        b.cyl("x", *sorted((x, x + (0.06 if x > 0 else -0.06))), (0.15, 0.05), 0.15, "trim_black", sides=12)
    for y in (0.4, 0.9):
        b.tube([(-0.25, y, -0.04 * (y - 0.15) / 0.6), (0.25, y, -0.04 * (y - 0.15) / 0.6)], 0.016, "steel_blue",
               sides=5)
    b.tube([(-0.32, 1.35, -0.2), (0.32, 1.35, -0.2)], 0.02, "trim_black", sides=6)
    b.box(-0.27, 0.27, 0.05, 0.08, 0.02, 0.2, "steel_blue")


@model
def spill_kit(b: Model):
    """A yellow wheelie bin spill kit with its label."""
    b.hull([(x, y, z) for x in (-0.3, 0.3) for y, z in ((0.03, -0.3), (0.03, 0.25), (0.95, -0.35), (0.95, 0.32))],
           "safety_yellow")
    b.box(-0.32, 0.32, 0.95, 1.0, -0.38, 0.36, "safety_yellow", bevel=0.01)
    b.box(-0.2, 0.2, 0.55, 0.8, 0.3, 0.305, "sign_white", detail=True)
    for x in (-0.25, 0.25):
        b.cyl("x", *sorted((x, x + (0.05 if x > 0 else -0.05))), (0.1, -0.3), 0.1, "trim_black", sides=10)


@model
def vending_machine(b: Model):
    """A drinks vending machine: the cabinet, a lit glass front showing rows
    of cans and bottles, the selection panel and the delivery flap."""
    b.box(-0.45, 0.45, 0.0, 1.83, -0.4, 0.38, "steel_red", bevel=0.02)
    b.box(-0.4, 0.15, 0.25, 1.75, 0.38, 0.385, "fridge_glow")
    for k in range(6):
        y = 0.35 + k * 0.24
        b.box(-0.39, 0.14, y - 0.01, y, 0.385, 0.39, "chrome", detail=True)
        for j in range(6):
            x = -0.36 + j * 0.085
            b.cyl("y", y, y + 0.12, (x, 0.33), 0.03, ("goods_green", "bin_blue", "valve_red", "plastic_white",
                  "goods_green", "safety_yellow")[(j + k) % 6], sides=6, detail=True)
    b.box(-0.41, 0.16, 0.24, 1.76, 0.39, 0.4, "glass_fridge")
    b.box(0.19, 0.42, 1.0, 1.55, 0.38, 0.39, "trim_black")
    for k in range(4):
        b.box(0.22, 0.39, 1.05 + k * 0.1, 1.1 + k * 0.1, 0.39, 0.395, "key_grey", detail=True)
    b.box(0.2, 0.4, 1.6, 1.68, 0.38, 0.39, "screen_line", detail=True)
    b.box(-0.35, 0.1, 0.08, 0.22, 0.38, 0.395, "trim_black", detail=True)


@model
def sofa(b: Model, length=2.0):
    """A two-seat staff-room sofa in dark vinyl: base, seat cushions, back,
    and arms (its back at -z)."""
    hl = length / 2
    b.box(-hl, hl, 0.08, 0.4, -0.42, 0.4, "seat_fabric", bevel=0.04)
    for x in (-hl / 2, hl / 2):
        b.smooth_hull([(x + dx, y, z) for dx in (-hl / 2 + 0.03, hl / 2 - 0.03) for y in (0.4, 0.5)
                       for z in (-0.25, 0.38)], "seat_fabric", levels=1)
    b.smooth_hull([(x, y, z) for x in (-hl + 0.1, hl - 0.1) for y, z in ((0.4, -0.42), (0.9, -0.42),
                   (0.4, -0.22), (0.85, -0.28))], "seat_fabric", levels=1)
    for x in (-hl, hl - 0.16):
        b.box(x, x + 0.16, 0.08, 0.62, -0.42, 0.4, "seat_fabric", bevel=0.04)
    for x in (-hl + 0.05, hl - 0.05):
        for z in (-0.35, 0.33):
            b.box(x - 0.03, x + 0.03, 0.0, 0.08, z - 0.03, z + 0.03, "trim_black", detail=True)


@model
def desk(b: Model, length=1.6, depth=0.8):
    """An office desk: a laminate top on steel legs, a modesty panel, and a
    drawer pedestal (the user at +z)."""
    hl, hd = length / 2, depth / 2
    b.box(-hl, hl, 0.72, 0.75, -hd, hd, "worktop", bevel=0.008)
    for x in (-hl + 0.04, hl - 0.04):
        b.box(x - 0.03, x + 0.03, 0.0, 0.72, -hd + 0.04, hd - 0.04, "steel_grey")
    b.box(-hl + 0.07, hl - 0.07, 0.3, 0.7, -hd + 0.03, -hd + 0.05, "steel_grey")
    b.box(hl - 0.5, hl - 0.08, 0.02, 0.68, -hd + 0.06, hd - 0.06, "locker_grey", bevel=0.01)
    for k in range(3):
        y = 0.08 + k * 0.2
        b.box(hl - 0.48, hl - 0.1, y, y + 0.18, hd - 0.06, hd - 0.055, "locker_grey", detail=True)
        b.box(hl - 0.34, hl - 0.24, y + 0.13, y + 0.15, hd - 0.055, hd - 0.04, "chrome", detail=True)


@model
def meeting_table(b: Model, length=2.4, depth=1.1):
    """A meeting table: a laminate top on two pedestal legs with feet."""
    hl, hd = length / 2, depth / 2
    b.box(-hl, hl, 0.71, 0.74, -hd, hd, "worktop", bevel=0.01)
    for x in (-hl * 0.55, hl * 0.55):
        b.box(x - 0.06, x + 0.06, 0.04, 0.71, -0.06, 0.06, "steel_grey")
        b.box(x - 0.05, x + 0.05, 0.0, 0.04, -hd + 0.12, hd - 0.12, "steel_grey", bevel=0.01)
    b.box(-hl * 0.55, hl * 0.55, 0.6, 0.66, -0.03, 0.03, "steel_grey", detail=True)
