"""The lanes from the spawn yards to the dock, and the yards' own things.

West, Market Lane: old setts between the market's back and the net loft, a stone
bank under a timber hoist bridge, nets and washing across it, the market's van.
East, Freight Lane: patched asphalt under a corrugated conveyor on steel trestles,
a heaved road slab, a big old forklift, pallets, the gate and a flatbed trailer.
The two bridges also stop the trawler's deck looking down the lanes into the yards.
"""

from __future__ import annotations

import math
import random

from .containers import Local, _sheet
from .fish_market import (
    BLUE, GREY, ICE, WHITE, YELLOW, bar, box_stack, fish_box, frustum, lamp_shade, lump, slab_of, vent,
)
from .kit import Face, rubble
from .plan import (
    COLLIDERS, OIL, PARTS, PI, RUST, STREET, band, blocker, clip, cyl, deco, light, oriented, road_paint, shaded, solid,
    stain, streak, tube,
)
from .plan import text as _text
from .tints import TINTS

# The painted-steel tints, as colours for parts with their own vertices.
CREAM, NAVY, WHITE_P, YARD, OXIDE = (TINTS[f"paint_{k}"]["tint"] for k in ("cream", "navy", "white", "yellow", "oxide"))
CAB = (0.055, 0.125, 0.19)
CLOTH = (0.030, 0.050, 0.038)  # tarpaulin
DARK = (0.05, 0.05, 0.055)
PAINT = "steel_painted"


class Rig(Local):
    """A vehicle or machine drawn in its own frame: x across, y up, z forward."""

    def side(self, profile, x0, x1, colour, look=PAINT, rough=1.0, detail=False):
        """A side view [(z, y), ...] extruded across x."""
        n = len(profile)
        v = [self((x, y, z)) for x in (x0, x1) for z, y in profile]
        f = [tuple(range(n)), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
        lump(v, f, look, colour, rough, detail)

    def block(self, x0, x1, y0, y1, z0, z1, colour, look=PAINT, rough=1.0, detail=None):
        if detail is None:
            detail = max(x1 - x0, y1 - y0, z1 - z0) < 0.7
        self.side([(z0, y0), (z1, y0), (z1, y1), (z0, y1)], x0, x1, colour, look, rough, detail)

    def along(self, section, z0, z1, colour, look=PAINT, rough=1.0, inset=0.0):
        """A cross-section [(x, y), ...] run from z0 to z1, smaller by `inset` at z1."""
        n = len(section)
        mid = sum(y for _, y in section) / n
        v = [self((x, y, z0)) for x, y in section] + [self((x * (1 - inset), mid + (y - mid) * (1 - inset), z1)) for x, y in section]
        f = [tuple(range(n)), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
        lump(v, f, look, colour, rough)

    def rod(self, points, r, look, sides=8, detail=True):
        tube([self(p) for p in points], r, look, sides=sides, detail=detail)

    def wheel(self, x, y, z, r, w, hub=(0.3, 0.3, 0.29), flat=0.0):
        s = 1 if x > 0 else -1
        y -= flat
        self.rod([(x - w / 2, y, z), (x + w / 2, y, z)], r, "rubber", 20, False)
        self.rod([(x + s * (w / 2 - 0.02), y, z), (x + s * (w / 2 + 0.006), y, z)], r * 0.62, "steel_painted_dark", 16)
        self.rod([(x + s * (w / 2 - 0.02), y, z), (x + s * (w / 2 + 0.03), y, z)], r * 0.3, "rust_heavy", 10)
        for k in range(6):
            t = 2 * PI * k / 6
            self.rod([(x + s * (w / 2), y + 0.44 * r * math.sin(t), z + 0.44 * r * math.cos(t)),
                      (x + s * (w / 2 + 0.018), y + 0.44 * r * math.sin(t), z + 0.44 * r * math.cos(t))], r * 0.05, "steel_galv", 5)

    def text(self, body, x, y, z, side, size, look):
        """Lettering on the side facing `side` (+1/-1 along x; 0 the back, 2 the front)."""
        turn = {1: PI / 2, -1: -PI / 2, 0: PI, 2: 0.0}[side]
        px, py, pz = self((x, y, z))
        _text(body, px, py, pz, self.yaw + turn, size, look, depth=0.004)

    def rust(self, x, y, z, side, width, length, colour=RUST, w=0.6, seed=0, look="paint_white"):
        px, py, pz = self((x, y, z))
        streak(px, py, pz, self.yaw + (PI / 2 if side > 0 else -PI / 2), width, length, look, False, color=colour, w=w, seed=seed)


# --- Vehicles -----------------------------------------------------------------------
def van():
    """The market's delivery van: ribbed sides, a snub nose, a tyre down."""
    x, z, yaw = -24.0, -4.2, -0.3
    oriented(x, z, 2.3, 1.0, yaw, STREET, 2.1)
    v = Rig(x, STREET, z, yaw + PI / 2)
    rng = random.Random(2)
    # Load body: a rounded roof on ribbed panels, the lower half blue.
    roof = [(-0.97, 1.5), (0.97, 1.5), (0.97, 1.84), (0.9, 1.98), (0.74, 2.06), (0.0, 2.11), (-0.74, 2.06), (-0.9, 1.98), (-0.97, 1.84)]
    v.along(roof, -2.24, 0.55, CREAM)
    v.block(-0.86, 0.86, 0.42, 1.52, -2.22, 0.55, CREAM)
    v.block(-0.975, 0.975, 0.40, 0.46, -2.24, 0.55, NAVY, detail=False)
    for a, b in ((-2.25, -2.17), (0.47, 0.56)):
        v.block(-0.985, 0.985, 0.42, 1.52, a, b, CREAM, detail=False)
    for s in (-1, 1):
        _sheet(v, rng, "paint_cream", -2.2, 0.5, 1.02, 1.8, lambda u, y, d, s=s: (s * (0.985 - d), y, u), (s, 0, 0), pitch=0.135, depth=0.014, rust=0.35, dented=False)
        _sheet(v, rng, "paint_navy", -2.2, 0.5, 0.44, 0.98, lambda u, y, d, s=s: (s * (0.985 - d), y, u), (s, 0, 0), pitch=0.135, depth=0.014, rust=0.8, dented=False)
        v.block(*sorted((s * 0.965, s * 0.995)), 0.97, 1.04, -2.24, 2.0, CREAM, detail=False)
        # Wheel arches and wheels.
        for wz, flat in ((-1.45, 0.0), (1.42, 0.05 if s < 0 else 0.0)):
            arch = [(wz + 0.45 * math.cos(PI * k / 8), 0.36 + 0.45 * math.sin(PI * k / 8)) for k in range(9)]
            v.side(arch, *sorted((s * 0.72, s * 0.992)), DARK, "plate", 0.9)
            v.wheel(s * 0.86, 0.33, wz, 0.33, 0.19, flat=flat)
            v.rod([(s * 0.985, y, zz) for zz, y in arch], 0.018, "paint_navy", 6)
        # Cab side: door line, glass, handle, mirror.
        v.side([(0.55, 0.42), (1.0, 0.42), (1.0, 0.9), (1.74, 0.9), (1.74, 1.18), (0.55, 1.18)], *sorted((s * 0.94, s * 0.975)), NAVY)
        v.side([(0.62, 1.22), (1.5, 1.22), (1.2, 1.86), (0.62, 1.88)], *sorted((s * 0.93, s * 0.952)), (0.012, 0.016, 0.018), "plate", 0.12)
        for p in (((0.58, 1.18), (0.66, 1.18), (0.66, 1.96), (0.58, 1.96)), ((1.46, 1.18), (1.62, 1.18), (1.26, 1.96), (1.16, 1.96)),
                  ((0.58, 1.86), (1.26, 1.86), (1.22, 1.97), (0.58, 1.97))):
            v.side(list(p), *sorted((s * 0.93, s * 0.972)), CREAM)
        v.block(*sorted((s * 0.975, s * 1.0)), 1.05, 1.08, 0.68, 0.84, (0.5, 0.5, 0.5), "steel_galv")
        v.block(*sorted((s * 0.6, s * 0.95)), 0.3, 0.42, -0.95, 0.9, DARK, "plate", 0.9)
        # The name on a flat board screwed over the ribs.
        v.block(*sorted((s * 0.96, s * 1.004)), 1.24, 1.76, -2.0, 0.3, CREAM, detail=False)
        v.block(*sorted((s * 0.96, s * 1.002)), 1.035, 1.24, -2.2, 0.5, CREAM, detail=False)
        v.text("HARBOUR FISH MARKET", s * 1.004, 1.46, -0.85, s, 0.2, "paint_navy")
        v.text("FRESH EVERY MORNING", s * 1.004, 1.27, -0.85, s, 0.11, "paint_navy")
        for k, zz in enumerate((-1.9, -0.6, 0.3)):
            v.rust(s * 0.996, 0.96, zz, s, 0.1, 0.4, seed=k, look="paint_navy")
    # Nose: a sloping bonnet, slatted grille, round lamps standing on the wings.
    v.along([(-0.95, 0.42), (0.95, 0.42), (0.95, 1.18), (0.55, 1.33), (-0.55, 1.33), (-0.95, 1.18)], 0.55, 1.5, CREAM)
    v.side([(1.45, 0.5), (2.12, 0.5), (2.16, 0.98), (2.02, 1.14), (1.45, 1.33)], -0.52, 0.52, CREAM)
    for s in (-1, 1):
        v.side([(1.45, 0.62), (2.08, 0.5), (2.1, 0.82), (1.92, 0.95), (1.45, 1.02)], *sorted((s * 0.52, s * 0.96)), NAVY)
        v.rod([(s * 0.72, 0.98, 1.86), (s * 0.72, 0.98, 2.1)], 0.105, "paint_cream", 14, False)
        v.rod([(s * 0.72, 0.98, 2.09), (s * 0.72, 0.98, 2.115)], 0.112, "steel_galv", 14)
        v.rod([(s * 0.72, 0.98, 2.1), (s * 0.72, 0.98, 2.122)], 0.092, "light_lens", 14)
        v.block(*sorted((s * 0.72, s * 0.86)), 0.6, 0.66, 2.06, 2.11, (0.5, 0.2, 0.02), "plate", 0.3)
        v.rod([(s * 0.95, 1.4, 1.42), (s * 1.1, 1.45, 1.46), (s * 1.1, 1.62, 1.46)], 0.012, "steel_painted_dark", 5)
        v.block(*sorted((s * 1.02, s * 1.16)), 1.5, 1.72, 1.44, 1.47, DARK, "plate")
    for k in range(8):
        y = 0.56 + k * 0.05
        v.block(-0.44, 0.44, y, y + 0.022, 2.12, 2.175, (0.55, 0.56, 0.56), "steel_galv", detail=True)
    v.block(-0.95, 0.95, 0.34, 0.46, 2.12, 2.24, (0.6, 0.6, 0.6), "steel_galv", detail=False)
    v.block(-0.26, 0.26, 0.46, 0.57, 2.2, 2.215, (0.62, 0.62, 0.58), "plate")
    v.text("BKW 227", 0.0, 0.475, 2.216, 2, 0.1, "paint_black")
    # Windscreen: two panes in a raked frame, one of them starred by a stone.
    v.side([(1.5, 1.3), (1.58, 1.3), (1.24, 1.98), (1.16, 1.98)], -0.93, 0.93, CREAM)
    for a, b in ((-0.86, -0.03), (0.03, 0.86)):
        v.side([(1.545, 1.38), (1.555, 1.38), (1.285, 1.92), (1.27, 1.92)], a, b, (0.012, 0.016, 0.018), "plate", 0.12)
    for a in (-0.4, 0.45):
        v.rod([(a, 1.36, 1.57), (a + 0.28, 1.66, 1.43)], 0.008, "paint_black", 4)
    v.along([(-0.95, 1.94), (0.95, 1.94), (0.74, 2.06), (0.0, 2.11), (-0.74, 2.06)], 0.5, 1.28, CREAM)
    # Tail: two doors, one a hand's width open on a stack of boxes.
    v.block(-0.93, -0.01, 0.5, 1.96, -2.29, -2.25, CREAM, detail=False)
    v.block(0.01, 0.93, 0.5, 1.96, -2.29, -2.25, CREAM, detail=False)
    for a in (-0.72, 0.2):
        v.block(a, a + 0.52, 1.45, 1.8, -2.3, -2.285, (0.012, 0.016, 0.018), "plate", 0.15)
    v.block(-0.95, 0.95, 0.34, 0.45, -2.32, -2.22, (0.5, 0.5, 0.5), "steel_galv", detail=False)
    v.rod([(0.05, 0.6, -2.31), (0.05, 1.9, -2.31)], 0.012, "steel_galv", 6)
    v.text("NO FISH LEFT IN VAN OVERNIGHT", 0.0, 1.2, -2.292, 0, 0.075, "paint_navy")
    for s in (-1, 1):
        v.block(s * 0.82 - 0.05, s * 0.82 + 0.05, 0.62, 0.78, -2.31, -2.285, (0.25, 0.01, 0.01), "plate", 0.25)


def lorry():
    """A refrigerated lorry backed into the forecourt: a white insulated body, its
    unit over the cab, a splinter pattern across one side."""
    blocker(-41.0, -38.2, STREET, 3.8, 0.0, 7.5)
    v = Rig(-39.6, STREET, 3.75, PI)
    hw = 1.36
    # Body, its frame, ribs, doors at the tail.
    v.block(-hw, hw, 1.12, 3.78, -3.68, 1.42, WHITE_P, detail=False)
    for s in (-1, 1):
        for y0, y1 in ((1.06, 1.24), (3.66, 3.82)):
            v.block(*sorted((s * (hw - 0.02), s * (hw + 0.025))), y0, y1, -3.72, 1.46, (0.75, 0.77, 0.78), "steel_galv", detail=False)
        for zz in (-3.72, 1.4):
            v.block(*sorted((s * (hw - 0.03), s * (hw + 0.028))), 1.06, 3.82, zz, zz + 0.07, (0.75, 0.77, 0.78), "steel_galv", detail=False)
        for k in range(1, 9):
            zz = -3.68 + k * 0.567
            v.block(*sorted((s * hw, s * (hw + 0.006))), 1.24, 3.66, zz - 0.012, zz + 0.012, (0.6, 0.62, 0.62), detail=True)
        for a, b in ((-0.55, 0.45), (0.6, 0.82)):
            v.side([(a, 1.26), (b, 1.26), (b + 0.55, 3.64), (a + 0.55, 3.64)], *sorted((s * hw, s * (hw + 0.008))), CAB)
        v.text("NORTHWAY", s * (hw + 0.008), 2.62, -2.05, s, 0.56, "paint_navy")
        v.text("CHILLED DISTRIBUTION", s * (hw + 0.008), 2.28, -2.05, s, 0.2, "paint_navy")
        for k, zz in enumerate((-3.2, -2.1, -0.4, 0.9)):
            v.rust(s * (hw + 0.006), 3.62, zz, s, 0.3, 1.4, colour=(0.45, 0.45, 0.38), w=0.5, seed=k)
        rng = random.Random(8 + s)
        if s < 0:
            for _ in range(16):  # splinters
                y, zz, r = rng.uniform(1.5, 3.1), rng.gauss(-0.4, 0.7), rng.uniform(0.012, 0.04)
                v.rod([(s * hw, y, zz), (s * (hw + 0.008), y, zz)], r, "paint_black", 7)
                v.rod([(s * hw, y, zz), (s * (hw + 0.005), y, zz)], r * 1.9, "steel_galv", 7)
        # Chassis side: guards, tanks, wheels.
        for zz in (-2.7, -1.65, 2.55):
            v.wheel(s * 1.12, 0.5, zz, 0.5, 0.42 if zz < 0 else 0.3)
        for zz in (-2.7, -1.65):
            v.side([(zz - 0.56, 0.98), (zz + 0.56, 0.98), (zz + 0.56, 1.02), (zz - 0.56, 1.02)], *sorted((s * 0.86, s * 1.35)), DARK, "plate")
        v.block(*sorted((s * 0.75, s * 1.32)), 0.46, 0.98, -0.75, 0.5, (0.55, 0.57, 0.58) if s > 0 else OXIDE, "steel_galv" if s > 0 else PAINT, detail=False)
        for y in (0.55, 0.85):
            v.block(*sorted((s * 1.3, s * 1.34)), y, y + 0.09, -1.0, 1.3, (0.7, 0.7, 0.7), "steel_galv", detail=False)
        v.block(*sorted((s * 1.12, s * 1.3)), 0.42, 0.62, -3.72, -3.6, (0.3, 0.012, 0.01), "plate", 0.3)
    for s in (-0.45, 0.45):
        v.block(s - 0.05, s + 0.05, 0.7, 1.06, -3.6, 3.2, DARK, "plate", detail=False)
    for zz in (-2.7, -1.65, 2.55):
        v.rod([(-1.0, 0.5, zz), (1.0, 0.5, zz)], 0.07, "steel_painted_dark", 8, False)
    v.block(-0.01, 0.01, 1.2, 3.68, -3.7, -3.675, DARK, "plate")
    for s in (-1, 1):
        for u in (0.25, 1.0):
            v.rod([(s * u, 1.2, -3.73), (s * u, 3.7, -3.73)], 0.018, "steel_galv", 6)
            v.block(s * u - 0.03, s * u + 0.03, 2.0, 2.1, -3.76, -3.68, (0.6, 0.6, 0.6), "steel_galv")
    v.block(-1.3, 1.3, 0.5, 0.62, -3.74, -3.64, (0.6, 0.05, 0.03), detail=False)
    # Cab: a flat-fronted cab-over with its glass, grille and step.
    cab = [(1.5, 0.78), (3.62, 0.78), (3.68, 1.75), (3.44, 2.86), (3.2, 2.98), (1.5, 2.98)]
    v.side(cab, -1.22, 1.22, CAB)
    v.side([(3.695, 1.83), (3.705, 1.83), (3.485, 2.77), (3.47, 2.77)], -1.12, 1.12, (0.012, 0.016, 0.018), "plate", 0.1)
    for s in (-1, 1):
        v.side([(2.35, 1.8), (3.5, 1.8), (3.3, 2.66), (2.35, 2.66)], *sorted((s * 1.2, s * 1.232)), (0.012, 0.016, 0.018), "plate", 0.12)
        v.rod([(s * 1.228, y, zz) for zz, y in ((2.25, 0.95), (2.25, 2.72), (3.34, 2.72), (3.58, 1.75), (3.54, 0.95), (2.25, 0.95))], 0.008, "paint_black", 4)
        v.block(*sorted((s * 1.225, s * 1.25)), 1.6, 1.64, 2.35, 2.52, DARK, "plate")
        v.rod([(s * 1.2, 2.6, 3.45), (s * 1.32, 2.6, 3.6), (s * 1.32, 2.0, 3.62), (s * 1.2, 2.0, 3.6)], 0.014, "paint_black", 5)
        v.block(*sorted((s * 1.22, s * 1.4)), 2.05, 2.52, 3.58, 3.64, DARK, "plate", detail=True)
        arch = [(2.55 + 0.64 * math.cos(PI * k / 8), 0.5 + 0.64 * math.sin(PI * k / 8)) for k in range(9)]
        v.side(arch, *sorted((s * 0.9, s * 1.235)), DARK, "plate", 0.9)
        v.block(*sorted((s * 0.8, s * 1.12)), 0.82, 1.02, 3.62, 3.7, (0.7, 0.7, 0.66), "plate", 0.12)
        v.block(*sorted((s * 1.02, s * 1.25)), 0.36, 0.42, 1.9, 3.1, DARK, "plate", detail=True)
    v.block(-1.25, 1.25, 0.46, 0.8, 3.5, 3.73, DARK, "plate", 0.8, detail=False)
    for k in range(6):
        v.block(-0.72, 0.72, 0.98 + k * 0.105, 1.04 + k * 0.105, 3.62, 3.725, DARK, "plate", 0.6, detail=True)
    v.text("NORTHWAY", 0.0, 1.66, 3.705, 2, 0.16, "paint_white")
    v.block(-0.3, 0.3, 0.56, 0.68, 3.73, 3.742, (0.62, 0.62, 0.58), "plate")
    v.text("NW 61 RFR", 0.0, 0.575, 3.743, 2, 0.1, "paint_black")
    for a in (-0.7, 0.2):
        v.rod([(a, 1.78, 3.72), (a + 0.55, 2.2, 3.63)], 0.01, "paint_black", 4)
    # The refrigeration unit on the bulkhead, above the cab's roof.
    v.side([(1.42, 3.02), (2.1, 3.02), (2.2, 3.2), (2.1, 3.7), (1.42, 3.72)], -0.95, 0.95, WHITE_P)
    for k in range(5):
        v.block(-0.8, 0.8, 3.16 + k * 0.09, 3.2 + k * 0.09, 2.08, 2.215, DARK, "plate", detail=True)
    px, _, pz = v((0.6, 0, 2.6))
    stain(px, pz, 0.7, "asphalt_worn", False, color=OIL, w=0.4, seed=4)


def trailer():
    """A flatbed trailer standing at the gate, a lift of steel and timber still
    strapped to it."""
    blocker(38.2, 41.0, STREET, 1.7, -7.5, 0.0)
    v = Rig(39.6, STREET, -3.75, 0.0)
    hw = 1.32
    for s in (-1, 1):
        v.side([(-3.7, 0.98), (-2.0, 0.78), (2.4, 0.78), (3.0, 0.95), (3.7, 0.95), (3.7, 1.12), (-3.7, 1.12)], *sorted((s * 0.42, s * 0.52)), OXIDE)
        v.block(*sorted((s * (hw - 0.07), s * hw)), 1.02, 1.2, -3.7, 3.7, OXIDE, detail=False)
        for zz in (-2.75, -1.65):
            v.wheel(s * 1.05, 0.46, zz, 0.46, 0.44, flat=0.04 if s > 0 and zz < -2 else 0)
            v.side([(zz - 0.52, 0.9), (zz + 0.52, 0.9), (zz + 0.52, 0.93), (zz - 0.52, 0.93)], *sorted((s * 0.8, s * 1.3)), DARK, "plate")
        v.block(s * 0.75 - 0.06, s * 0.75 + 0.06, 0.12, 1.02, 2.3, 2.42, OXIDE, detail=False)  # landing legs
        v.block(s * 0.75 - 0.16, s * 0.75 + 0.16, 0.0, 0.05, 2.2, 2.52, DARK, "plate")
        v.block(*sorted((s * 0.86, s * 0.94)), 0.68, 1.1, -3.7, -3.62, OXIDE)
        v.block(*sorted((s * 0.99, s * 1.23)), 0.74, 0.88, -3.735, -3.69, (0.3, 0.012, 0.01), "plate", 0.3)
        for k in range(12):
            v.block(*sorted((s * hw, s * (hw + 0.006))), 1.07, 1.12, -3.5 + k * 0.6, -3.3 + k * 0.6, (0.6, 0.05, 0.03) if k % 2 else (0.75, 0.75, 0.7), "plate", 0.4)
        for zz in (-2.4, -0.4, 1.6, 3.1):  # rope hooks
            v.rod([(s * (hw - 0.02), 1.04, zz), (s * (hw + 0.03), 0.98, zz), (s * (hw + 0.03), 1.06, zz)], 0.01, "rust_heavy", 5)
    v.block(-1.28, 1.28, 0.68, 0.94, -3.69, -3.64, OXIDE, detail=False)
    v.rod([(0.0, 0.62, 2.42), (0.7, 0.62, 2.36), (-0.7, 0.62, 2.36)], 0.03, "rust_heavy", 6)
    for zz in (-3.2, -1.4, 0.4, 2.2):
        v.block(-hw + 0.05, hw - 0.05, 0.95, 1.12, zz - 0.04, zz + 0.04, OXIDE, detail=False)
    rng = random.Random(6)
    for k in range(9):  # deck boards, one gone
        a = -hw + 0.08 + k * 0.276
        if k == 6:
            v.block(a, a + 0.262, 1.12, 1.2, -3.68, -0.6, (0.9, 0.85, 0.8), "timber_weathered", detail=False)
            continue
        q = rng.uniform(0.7, 1.0)
        v.block(a, a + 0.262, 1.12, 1.2, -3.68, 3.68, (q, q * 0.96, q * 0.9), "timber_weathered", detail=False)
    v.block(-hw, hw, 1.12, 1.72, 3.6, 3.7, OXIDE, detail=False)  # headboard
    for a in (-0.9, 0.0, 0.9):
        v.block(a - 0.04, a + 0.04, 1.2, 1.74, 3.54, 3.6, OXIDE)
    # The load: bundled channel on bearers, two baulks, ratchet straps.
    for zz in (-2.6, -0.2, 2.2):
        v.block(-1.15, 1.15, 1.2, 1.28, zz - 0.05, zz + 0.05, (1, 0.95, 0.85), "timber_weathered", detail=False)
    for j in range(2):
        for k in range(6 - j):
            a = -1.12 + k * 0.21 + j * 0.105
            v.block(a, a + 0.19, 1.28 + j * 0.13, 1.4 + j * 0.13, -3.2 + rng.uniform(-0.15, 0.15), 2.9 + rng.uniform(-0.2, 0.2), (1, 1, 1), "rust_heavy", detail=False)
    for k in range(3):
        a = 0.28 + k * 0.3
        v.block(a, a + 0.27, 1.28, 1.55, -2.9 + 0.2 * k, 3.1 - 0.35 * k, (0.95, 0.85, 0.7), "timber_weathered", detail=False)
    for k in range(2):
        a = 0.42 + k * 0.3
        v.block(a, a + 0.27, 1.55, 1.7, -2.4 + 0.2 * k, 2.4 - 0.35 * k, (0.8, 0.72, 0.6), "timber_weathered", detail=False)
    for zz in (-2.0, 0.6, 2.0):
        v.rod([(-1.31, 1.05, zz), (-1.16, 1.44, zz), (-0.98, 1.56, zz), (0.36, 1.72, zz), (1.0, 1.72, zz), (1.2, 1.5, zz), (1.31, 1.05, zz)], 0.02, "paint_yellow", 4)


def forklift():
    """The cold store's heavy forklift, stopped with a crate still on its forks."""
    x, z, yaw = 24.0, 0.4, -0.3
    oriented(x, z, 2.3, 1.0, yaw, STREET, 2.1)
    v = Rig(x, STREET, z, yaw + PI / 2)
    # Counterweight, engine cover, frame.
    v.side([(-2.28, 0.36), (-1.2, 0.36), (-1.2, 1.12), (-1.95, 1.14), (-2.22, 0.98), (-2.3, 0.7)], -0.86, 0.86, YARD)
    v.side([(-1.25, 1.1), (-0.7, 1.1), (-0.7, 1.18), (-1.9, 1.2), (-1.95, 1.12)], -0.62, 0.62, DARK, "plate", 0.8)
    v.side([(-1.25, 0.34), (0.3, 0.34), (0.3, 0.72), (-0.35, 0.78), (-0.35, 1.05), (-1.25, 1.12)], -0.8, 0.8, YARD)
    for k in range(5):
        v.block(-0.5, 0.5, 0.5 + k * 0.09, 0.55 + k * 0.09, -2.31, -2.26, DARK, "plate", detail=True)
    for s in (-1, 1):
        v.wheel(s * 0.78, 0.42, 0.22, 0.42, 0.34)
        v.wheel(s * 0.76, 0.32, -1.6, 0.32, 0.26)
        v.side([(0.22 + 0.52 * math.cos(PI * k / 8), 0.42 + 0.5 * math.sin(PI * k / 8)) for k in range(9)], *sorted((s * 0.58, s * 0.98)), YARD)
        v.block(*sorted((s * 0.62, s * 0.86)), 0.3, 0.36, -0.95, -0.35, DARK, "plate")
        # Overhead guard.
        v.rod([(s * 0.66, 0.75, 0.32), (s * 0.66, 1.5, 0.2), (s * 0.62, 2.02, 0.0), (s * 0.62, 2.06, -1.1), (s * 0.66, 1.12, -1.42)], 0.04, "paint_black", 8, False)
        v.block(*sorted((s * 0.55, s * 0.7)), 1.62, 1.76, 0.14, 0.22, (0.7, 0.68, 0.55), "plate", 0.15)
        v.text("CS 3", s * 0.862, 0.78, -1.7, s, 0.2, "paint_black")
        v.rust(s * 0.803, 1.0, -0.9, s, 0.35, 0.5, seed=3, look="paint_yellow")
        # Hazard stripes round the counterweight.
        for k in range(4):
            v.side([(-1.35 - k * 0.2, 0.38), (-1.45 - k * 0.2, 0.38), (-1.52 - k * 0.2, 0.56), (-1.42 - k * 0.2, 0.56)], *sorted((s * 0.86, s * 0.865)), DARK, "plate")
    for k in range(8):
        v.block(-0.62, 0.62, 2.03, 2.07, -1.05 + k * 0.145, -1.0 + k * 0.145, DARK, "plate", detail=True)
    # Seat, wheel, levers.
    v.block(-0.27, 0.27, 1.14, 1.26, -1.15, -0.62, DARK, "plate", 0.8, detail=False)
    v.side([(-1.2, 1.26), (-1.08, 1.26), (-1.2, 1.72), (-1.29, 1.72)], -0.26, 0.26, DARK, "plate", 0.8)
    v.rod([(0.0, 0.75, 0.05), (0.0, 1.25, -0.22)], 0.03, "paint_black", 6)
    v.rod([(0.17 * math.cos(2 * PI * k / 12), 1.27 + 0.08 * math.sin(2 * PI * k / 12), -0.23 + 0.15 * math.sin(2 * PI * k / 12)) for k in range(13)], 0.014, "paint_black", 5)
    for k in range(3):
        v.rod([(0.3 + k * 0.07, 0.8, 0.05), (0.3 + k * 0.07, 1.12, -0.02)], 0.009, "steel_galv", 4)
    # The mast, its rams, carriage, backrest and forks.
    for s in (-1, 1):
        v.block(*sorted((s * 0.42, s * 0.54)), 0.1, 2.12, 0.42, 0.56, DARK, detail=False)
        v.block(*sorted((s * 0.32, s * 0.42)), 0.14, 2.06, 0.5, 0.62, DARK, detail=False)
        v.rod([(s * 0.2, 0.2, 0.48), (s * 0.2, 1.2, 0.48)], 0.045, "steel_painted_dark", 8, False)
        v.rod([(s * 0.2, 1.2, 0.48), (s * 0.2, 2.0, 0.48)], 0.028, "steel_galv", 8)
        v.block(s * 0.34 - 0.07, s * 0.34 + 0.07, 0.12, 0.72, 0.68, 0.73, DARK, detail=False)
        v.block(s * 0.34 - 0.07, s * 0.34 + 0.07, 0.12, 0.17, 0.68, 1.95, DARK, detail=False)
    for y in (0.35, 0.66):
        v.block(-0.62, 0.62, y, y + 0.1, 0.62, 0.68, DARK, detail=False)
    for a in range(6):
        v.block(-0.6 + a * 0.232, -0.56 + a * 0.232, 0.76, 1.25, 0.63, 0.67, DARK, detail=True)
    v.block(-0.6, 0.6, 1.25, 1.3, 0.63, 0.67, DARK)
    for y in (0.2, 1.98):
        v.block(-0.5, 0.5, y, y + 0.1, 0.44, 0.56, DARK, detail=False)
    # The load: a crate of tubs on a pallet, wrapped and sheeted.
    pallet(v, 0.0, 0.17, 1.52, 1.9, 1.45)
    rng = random.Random(12)
    v.block(-0.9, 0.9, 0.31, 1.25, 0.86, 2.2, (0.9, 0.82, 0.66), "timber_weathered", detail=False)
    crate_face(v, -0.9, 0.9, 0.31, 1.25, 0.86, 2.2)
    for r in range(3):
        for c in range(2):
            fx, _, fz = v((-0.6 + r * 0.6, 0, 1.2 + c * 0.66))
            for k in range(rng.choice((2, 3, 4))):
                fish_box(fx, 1.25 + k * 0.2, fz, v.yaw + PI / 2 + rng.uniform(-0.06, 0.06), rng.choice((GREY, GREY, BLUE)), r + c, l=0.64, w=0.55)
    px, _, pz = v((0.0, 0, -0.9))
    stain(px, pz, 0.9, "asphalt_worn", False, color=OIL, w=0.55, seed=1)


def crate_face(v, x0, x1, y0, y1, z0, z1, look="timber_weathered", colour=(1.0, 0.93, 0.8)):
    """Battens round a boarded crate: corners, rails, a brace on each side."""
    t, w = 0.03, 0.1
    for s, x in ((-1, x0), (1, x1)):
        a, b = sorted((x, x + s * t))
        for zz in (z0, (z0 + z1) / 2 - w / 2, z1 - w):
            v.block(a, b, y0, y1, zz, zz + w, colour, look, detail=False)
        for y in (y0, y1 - w):
            v.block(a, b, y, y + w, z0, z1, colour, look, detail=False)
        v.side([(z0 + w, y0 + w), (z0 + w + 0.12, y0 + w), ((z0 + z1) / 2, y1 - w), ((z0 + z1) / 2 - 0.12, y1 - w)], a, b, colour, look)
    for s, zz in ((-1, z0), (1, z1)):
        a, b = sorted((zz, zz + s * t))
        for x in (x0, (x0 + x1) / 2 - w / 2, x1 - w):
            v.block(x, x + w, y0, y1, a, b, colour, look, detail=False)
        for y in (y0, y1 - w):
            v.block(x0, x1, y, y + w, a, b, colour, look, detail=False)


def pallet(v, x, y, z, l, w, seed=0, turn=False, detail=False):
    """A pallet, `l` across x and `w` along z, 0.14 m high."""
    rng = random.Random(seed)
    if turn:
        def put(a0, a1, y0, y1, b0, b1, c):
            v.block(x + b0, x + b1, y + y0, y + y1, z + a0, z + a1, c, "timber_weathered", 1.1, detail)
        l, w = w, l
    else:
        def put(a0, a1, y0, y1, b0, b1, c):
            v.block(x + a0, x + a1, y + y0, y + y1, z + b0, z + b1, c, "timber_weathered", 1.1, detail)
    tone = lambda: tuple(q * k for q in (rng.uniform(0.7, 1.0),) for k in (1.0, 0.95, 0.86))  # noqa: E731
    for b in (-w / 2, -0.045, w / 2 - 0.09):
        put(-l / 2, l / 2, 0.02, 0.115, b, b + 0.09, tone())
    n = 6
    for k in range(n):
        a = -l / 2 + k * (l - 0.1) / (n - 1)
        put(a, a + 0.1, 0.115, 0.137, -w / 2, w / 2, tone())
    for a in (-l / 2, l / 2 - 0.1):
        put(a, a + 0.1, 0.0, 0.02, -w / 2, w / 2, tone())


# --- The west: Market Lane and the forecourt ----------------------------------------------
def hoist_bridge():
    """The net loft's hoist bridge: tarred boards on two joists, a pantile of slate,
    a pair of doors over the bank with the chain still hanging from its beam."""
    x0, x1, y0, y1, z0, z1 = -16.8, -15.05, 2.7, 5.2, -9.0, -2.0
    clip(x0, x1, y0, y1, z0, z1, "wood")
    deco(x0 + 0.05, x1 - 0.05, y0 + 0.02, y1, z0, z1, "timber_tarred")
    rng = random.Random(19)
    doors = (-4.6, -3.1)
    for face, out in ((Face("z", x0 + 0.05, -1), -1), (Face("z", x1 - 0.05, 1), 1)):
        a = z0 + 0.01
        k = 0
        while a < z1 - 0.02:
            w = min(rng.uniform(0.16, 0.22), z1 - a)
            k += 1
            if out < 0 and doors[0] - 0.1 < a + w / 2 < doors[1] + 0.1:
                a += w
                continue
            lo = y0 - rng.uniform(0.0, 0.07)
            q = rng.uniform(0.5, 1.0)
            if k % 11 != 7:
                slab_of(face, [(a, lo), (a + w - 0.008, lo + rng.uniform(-0.02, 0.02)), (a + w - 0.008, y1), (a, y1)], 0.0, 0.028 + 0.012 * (k % 2),
                        "timber_weathered", (0.42 * q, 0.38 * q, 0.34 * q), detail=False)
            a += w
        # Small blind lights, whitewashed inside.
        for c in ((-7.6, -6.4) if out < 0 else (-7.4, -5.6, -3.7)):
            face.box(c - 0.36, c + 0.36, 3.75, 4.45, 0.0, 0.05, "timber_painted_white", detail=False)
            face.box(c - 0.3, c + 0.3, 3.81, 4.39, 0.05, 0.056, "glass_dark", detail=False)
            for b in ((c - 0.012, c + 0.012, 3.8, 4.4), (c - 0.3, c + 0.3, 4.09, 4.114)):
                face.box(*b, 0.05, 0.066, "timber_painted_white")
        face.box(z0, z1, y1 - 0.16, y1 + 0.02, 0.0, 0.06, "timber_tarred", detail=False)
        face.gutter(z0, z1, y1 + 0.02, d=0.12, look="rust_heavy" if out > 0 else "steel_painted_dark")
    w = Face("z", x0 + 0.05, -1)
    w.boarded_door(doors[0], (doors[0] + doors[1]) / 2 - 0.01, 2.85, 4.75, d=0.0, look="timber_painted_green")
    w.boarded_door((doors[0] + doors[1]) / 2 + 0.01, doors[1], 2.85, 4.75, d=0.0, look="timber_painted_green")
    w.frame(doors[0] - 0.12, doors[1] + 0.12, 2.75, 4.86, "timber_tarred", w=0.11, d=0.07, back=0.0)
    # The hoist: a joist out over the bank, trolley, chain and hook.
    m = (doors[0] + doors[1]) / 2
    w.box(m - 0.06, m + 0.06, 4.94, 5.0, 0.0, 1.35, "steel_painted_dark", detail=False)
    w.box(m - 0.015, m + 0.015, 5.0, 5.12, 0.0, 1.35, "steel_painted_dark", detail=False)
    w.box(m - 0.06, m + 0.06, 5.12, 5.17, 0.0, 1.35, "steel_painted_dark", detail=False)
    w.tube([(m, 5.0, 0.1), (m, 4.45, 0.02)], 0.03, "steel_painted_dark")
    w.box(m - 0.1, m + 0.1, 4.62, 4.94, 0.95, 1.15, "paint_yellow", bevel=0.02)
    chain((-17.8, 4.62, m), (-17.8, 2.95, m))
    hook(-17.8, 2.95, m)
    chain((-17.72, 4.62, m + 0.06), (-17.72, 3.5, m + 0.06), r=0.006)
    chain((-17.72, 4.62, m - 0.06), (-17.72, 3.5, m - 0.06), r=0.006)
    # Joists and boards underneath, the bearings in the two walls.
    for x in (x0 + 0.25, x1 - 0.25):
        deco(x - 0.09, x + 0.09, y0 - 0.2, y0, z0, z1, "rust_heavy")
        deco(x - 0.02, x + 0.02, y0 - 0.2, y0, z0, z1, "rust_heavy")
        for z, s in ((z0, 1), (z1, -1)):
            deco(x - 0.2, x + 0.2, y0 - 0.42, y0 - 0.2, *sorted((z, z + s * 0.24)), "sandstone_trim", bevel=0.02)
            bar((x, y0 - 0.95, z + s * 0.06), (x, y0 - 0.15, z + s * 0.85), 0.12, 0.14, "timber_tarred")
    # Roof: slate to each side of a ridge, a lead cap.
    mid, ridge = (x0 + x1) / 2, y1 + 0.62
    for s, x in ((-1, x0), (1, x1)):
        PARTS.append({"kind": "hull", "look": "roof_slate", "points": [
            (px, py, z) for z in (z0 + 0.12, z1 - 0.0) for px, py in ((x + s * 0.2, y1 - 0.06), (mid, ridge), (mid, ridge + 0.07), (x + s * 0.2, y1 + 0.01))]})
    PARTS.append({"kind": "hull", "look": "timber_tarred", "points": [(px, py, z) for z in (z0 + 0.14, z1 - 0.02) for px, py in ((x0, y1 - 0.02), (x1, y1 - 0.02), (mid, ridge - 0.02))]})
    COLLIDERS.append(("convex", "wood", [(px, py, z) for z in (z0, z1) for px, py in ((x0 - 0.1, y1), (x1 + 0.1, y1), (mid, ridge + 0.05))]))
    deco(mid - 0.1, mid + 0.1, ridge + 0.03, ridge + 0.09, z0 + 0.1, z1, "steel_galv")
    # A lamp under it, for the bank.
    lamp_shade(-16.0, 2.36, -5.4, 2.7, 0.16)
    light(-16.0, 2.3, -5.4, 1.5, (1.0, 0.82, 0.58), 7.0, kind="spot", angle=66.0, size=0.2)


def chain(a, b, r=0.011, look="rust_heavy"):
    """A hanging chain: links by turns face-on and edge-on."""
    d = math.dist(a, b)
    n = max(2, round(d / (r * 6.5)))
    for k in range(n):
        p, q = [tuple(u + (v - u) * t for u, v in zip(a, b)) for t in ((k - 0.12) / n, (k + 1.12) / n)]
        w = r * 1.7
        ox, oz = (w, 0.0) if k % 2 else (0.0, w)
        for s in (-1, 1):
            tube([(p[0] + s * ox * 0.4, p[1], p[2] + s * oz * 0.4), (p[0] + s * ox, (p[1] * 3 + q[1]) / 4, p[2] + s * oz),
                  (q[0] + s * ox, (p[1] + q[1] * 3) / 4, q[2] + s * oz), (q[0] + s * ox * 0.4, q[1], q[2] + s * oz * 0.4)], r * 0.55, look, sides=3)


def hook(x, y, z, look="rust_heavy"):
    cyl(x, y - 0.12, y, z, 0.045, look, sides=10, detail=True)
    tube([(x, y - 0.1, z), (x, y - 0.2, z)] + [(x, y - 0.29 + 0.09 * math.cos(t), z + 0.09 * math.sin(t)) for t in (0.2, 0.9, 1.6, 2.4, 3.2, 4.0, 4.6)], 0.02, look, sides=7)


def bank():
    """The stone loading bank under the hoist, a step at its end."""
    x0, x1, z0, z1, top = -20.6, -17.05, -3.1, -2.0, 0.9
    clip(x0, x1, STREET, top, z0, z1, "concrete")
    clip(x0 - 0.45, x0, STREET, 0.45, z0 + 0.1, z1, "concrete")
    rng = random.Random(4)
    for row, (y0, y1) in enumerate(((0.0, 0.36), (0.36, 0.68))):
        a = x0 - (0.3 if row else 0.0)
        while a < x1:
            w = rng.uniform(0.6, 0.95)
            p, q = max(x0, a), min(x1, a + w)
            if q - p > 0.08:
                deco(p + 0.005, q - 0.005, y0, y1 - 0.006, z0 + 0.03 + rng.uniform(0, 0.02), z1, "sandstone_trim", bevel=0.02)
            a += w
    n = 4
    for k in range(n):
        a, b = x0 + (x1 - x0) * k / n, x0 + (x1 - x0) * (k + 1) / n
        deco(a + 0.004, b - 0.004, 0.68, top + rng.uniform(-0.012, 0.0), z0 - 0.04, z1, "kerb_stone", bevel=0.025)
    deco(x0 - 0.45, x0, 0.0, 0.45, z0 + 0.1, z1, "kerb_stone", bevel=0.03)
    for x in (-19.7, -18.2):  # an iron ring and a timber fender
        deco(x - 0.09, x + 0.09, 0.02, 0.8, z0 - 0.1, z0 + 0.03, "timber_tarred", bevel=0.02)
    tube([(-18.95 + 0.08 * math.cos(t), 0.5 + 0.08 * math.sin(t), z0 - 0.02) for t in [k * PI / 6 for k in range(13)]], 0.012, "rust_heavy", sides=5)
    band((x0, z0 + 0.03), (x1, z0 + 0.03), PI, 0.0, 0.5, "sandstone_trim", False, color=(0.45, 0.6, 0.3), w=0.7, seed=2)
    # What came down on the hoist last: a coil of warp, its end over the edge.
    pts = []
    for j in range(8 * 14 + 1):
        t = 2 * PI * j / 14
        r = 0.27 + 0.045 * math.sin(t * 0.37) - 0.012 * (j // 14)
        pts.append((-17.6 + r * math.cos(t), top + 0.02 + 0.034 * (j / 14) + 0.012 * math.sin(j * 1.7), -2.5 + r * 0.94 * math.sin(t)))
    tube(pts, 0.019, "timber_weathered", sides=5)
    tube([pts[-1], (-17.95, top + 0.12, -2.7), (-18.2, top + 0.02, -2.95), (-18.3, top - 0.3, -3.17), (-18.28, top - 0.62, -3.17)], 0.019, "timber_weathered", sides=5)


def plant_room():
    """The market's refrigeration plant, in a block shed against its back wall."""
    x0, x1, z0, z1, top = -19.0, -17.0, -9.0, -6.5, 3.0
    clip(x0, x1, STREET, top, z0, z1, "concrete")
    s, w, e = Face("x", z1, 1), Face("z", x0, -1), Face("z", x1, 1)
    tint = (0.78, 0.82, 0.70)
    v = Rig((x0 + x1) / 2, 0.0, (z0 + z1) / 2, 0.0)
    v.block(-1.0, 1.0, 0.0, top - 0.12, -1.25, 1.25, tint, "blockwork_painted", detail=False)
    deco(x0 - 0.03, x1 + 0.03, STREET, 0.2, z0, z1 + 0.03, "concrete_wall", bevel=0.01)
    # A sheet roof falling to the lane, on timber, weighted with stones.
    PARTS.append({"kind": "hull", "look": "corrugated_rusty", "points": [(x, y + e, z) for x in (x0 - 0.18, x1 + 0.18) for y, z in ((top + 0.42, z0), (top - 0.08, z1 + 0.22)) for e in (0.0, 0.03)]})
    PARTS.append({"kind": "hull", "look": "blockwork_painted", "points": [(x, y, z) for x in (x0, x1) for y, z in ((top - 0.13, z0), (top + 0.4, z0), (top - 0.13, z1), (top - 0.04, z1))]})
    COLLIDERS.append(("convex", "metal", [(x, y, z) for x in (x0 - 0.1, x1 + 0.1) for y, z in ((top, z0), (top + 0.45, z0), (top, z1))]))
    for x, z in ((-18.6, -8.2), (-17.5, -7.3), (-17.9, -8.5)):
        frustum(x, z, top + 0.42 - 0.2 * (z + 9.0) + 0.0, top + 0.56 - 0.2 * (z + 9.0), 0.15, 0.09, "sandstone_trim", 7, True)
    # Louvred steel doors to the west, a fan in the lane side, pipes up the wall.
    for a0, a1 in ((-8.45, -7.72), (-7.7, -6.97)):
        w.box(a0, a1, 0.2, 2.3, -0.01, 0.045, "paint_green", bevel=0.008, detail=False)
        vent(w, (a0 + a1) / 2, 1.5, 0.5, 0.6)
        vent(w, (a0 + a1) / 2, 0.35, 0.5, 0.3)
        w.tube([(a1 - 0.1 if a1 < -7.5 else a0 + 0.1, 1.0, 0.07), (a1 - 0.1 if a1 < -7.5 else a0 + 0.1, 1.25, 0.07)], 0.014, "steel_galv")
    w.box(-7.95, -7.5, 2.36, 2.62, 0.0, 0.012, "paint_yellow")
    w.text("DANGER 415 V", -7.71, 2.44, 0.012, 0.1, "paint_black", depth=0.002, detail=True)
    s.box(-18.55, -17.45, 1.0, 2.1, 0.0, 0.16, "steel_galv", bevel=0.02, detail=False)
    for r in (0.12, 0.24, 0.36, 0.45):
        s.tube([(-18.0 + r * math.cos(t), 1.55 + r * math.sin(t), 0.19) for t in [k * PI / 8 for k in range(17)]], 0.006, "steel_galv", sides=4)
    ring = [(-18.0 + 0.46 * math.cos(k * PI / 9), 1.55 + 0.46 * math.sin(k * PI / 9)) for k in range(18)]
    s.hull([(a, y, d) for a, y in ring for d in (0.155, 0.165)], "paint_black")
    for k in range(4):
        t = k * PI / 2 + 0.5
        s.hull([(-18.0 + q * math.cos(t + dt), 1.55 + q * math.sin(t + dt), d) for q in (0.08, 0.4) for dt in (-0.25, 0.25) for d in (0.168, 0.176)], "steel_galv")
    streak(-18.3, 1.0, z1, 0.0, 0.3, 0.9, "blockwork_painted", False, w=0.6, seed=3)
    streak(-17.25, 2.9, z1, 0.0, 0.5, 2.0, "blockwork_painted", False, color=(0.45, 0.55, 0.32), w=0.6, seed=4)
    band((x0, z1), (x1, z1), 0.0, 0.2, 0.9, "blockwork_painted", False, color=(0.42, 0.58, 0.3), w=0.75, seed=5)
    band((x0, z0), (x0, z1), -PI / 2, 0.2, 0.7, "blockwork_painted", False, color=(0.42, 0.58, 0.3), w=0.7, seed=6)
    for k, a in enumerate((-8.72, -8.6)):
        w.tube([(a, 2.6, 0.0), (a, 2.6, 0.1 + k * 0.02), (a, 4.4 + k * 0.1, 0.1 + k * 0.02)], 0.03, "rust_heavy" if k else "render_white", sides=8)
    e.tube([(-7.0, 0.2, 0.06), (-7.0, 2.8, 0.06)], 0.03, "steel_galv", sides=8)


def lean_to():
    """The porters' lean-to against the market's back: posts, rafters, old sheet."""
    x0, x1, z0, z1 = -33.3, -28.5, -9.0, -6.75
    hi, lo = 3.45, 2.75
    at = lambda z: hi + (lo - hi) * (z - z0) / (z1 - z0)  # noqa: E731
    for x in (x0 + 0.15, x1 - 0.15):
        z = z1 + 0.05 - 0.15
        deco(x - 0.07, x + 0.07, STREET, lo - 0.12, z - 0.07, z + 0.07, "timber_tarred", bevel=0.01)
        deco(x - 0.13, x + 0.13, STREET, 0.14, z - 0.13, z + 0.13, "kerb_stone", bevel=0.02)
        clip(x - 0.08, x + 0.08, STREET, lo, z - 0.08, z + 0.08, "wood")
        for s in (-1, 1):
            if x0 < x + s * 0.6 < x1:
                bar((x, lo - 0.75, z), (x + s * 0.6, lo - 0.15, z), 0.07, 0.09, "timber_tarred")
    deco(x0, x1, lo - 0.17, lo - 0.02, z1 - 0.17, z1 - 0.03, "timber_tarred")
    deco(x0, x1, hi - 0.2, hi - 0.06, z0, z0 + 0.08, "timber_tarred")
    n = 6
    for k in range(n + 1):
        x = x0 + 0.05 + (x1 - x0 - 0.1) * k / n
        bar((x, hi - 0.07, z0 + 0.02), (x, lo - 0.05, z1 + 0.05), 0.06, 0.1, "timber_tarred")
    rng = random.Random(5)
    sheets = 7
    for k in range(sheets):
        a, b = x0 - 0.1 + (x1 - x0 + 0.2) * k / sheets, x0 - 0.1 + (x1 - x0 + 0.2) * (k + 1) / sheets + 0.05
        if k == 5:
            continue  # one blown away
        o = rng.uniform(0.05, 0.25)
        d = 0.012 * (k % 2)
        PARTS.append({"kind": "hull", "look": "corrugated_rusty", "points": [
            (x, at(z) + d + e, z) for x in (a, b) for z in (z0 + 0.01, z1 + o) for e in (0.0, 0.012)]})
    COLLIDERS.append(("convex", "metal", [(x, y + e, z) for x in (x0, x1) for y, z in ((hi, z0), (lo, z1)) for e in (0.0, 0.05)]))
    deco(x0 - 0.1, x1 + 0.1, hi - 0.0, hi + 0.1, z0 - 0.0, z0 + 0.05, "steel_galv")
    # The boxes it was built for.
    blocker(-31.5, -30.0, STREET, 1.1, -8.5, -6.8, surface="wood")
    v = Rig(-30.75, STREET, -7.65, 0.0)
    pallet(v, 0.0, 0.0, 0.0, 1.5, 1.7, 3)
    for i in range(3):
        for j in range(2):
            box_stack(-31.24 + i * 0.49, -8.07 + j * 0.84, 0.14, (5, 5, 4, 5, 4, 5)[i * 2 + j], PI / 2, (BLUE, WHITE, YELLOW, BLUE), seed=i * 3 + j, fill=ICE if i == 1 else None)
    # A kerb where the setts end at the forecourt.
    deco(-35.0, -33.0, -0.05, 0.012, -5.08, -4.92, "kerb_stone", detail=False)
    # A bench along the wall with a gutting board and a tap over it.
    blocker(-33.2, -31.95, STREET, 0.9, -8.98, -8.4, surface="wood")
    deco(-33.2, -31.95, 0.84, 0.9, -8.98, -8.4, "timber_weathered", bevel=0.01)
    for x in (-33.12, -32.05):
        for z in (-8.88, -8.5):
            deco(x - 0.04, x + 0.04, STREET, 0.84, z - 0.04, z + 0.04, "timber_tarred")
    deco(-33.1, -32.0, 0.2, 0.24, -8.94, -8.46, "timber_weathered")
    s = Face("x", -9.0, 1)
    s.tube([(-32.6, 0.0, 0.05), (-32.6, 1.35, 0.05), (-32.6, 1.38, 0.18), (-32.6, 1.28, 0.2)], 0.016, "steel_galv", sides=6)


def creels(x0, z0, nx, nz, ny):
    """Lobster creels stacked by the net loft: laths, hoops, tarred netting."""
    rng = random.Random(31)
    lx, lz, h = 1.7 / nx, 1.5 / nz, 0.37
    for i in range(nx):
        for j in range(nz):
            for k in range(ny):
                if k == ny - 1 and (i, j) == (0, 1):
                    continue
                v = Rig(x0 + (i + 0.5) * lx + rng.uniform(-0.015, 0.015), k * h, z0 + (j + 0.5) * lz + rng.uniform(-0.02, 0.02), rng.uniform(-0.05, 0.05))
                hw, hl = lx / 2 - 0.015, lz / 2 - 0.02
                arc = [(hw * math.cos(PI * q / 6), 0.05 + (h - 0.05) * math.sin(PI * q / 6)) for q in range(7)]
                for zz in (-hl, 0.0, hl):
                    v.rod([(a, b, zz) for a, b in arc], 0.012, "timber_weathered", 5)
                for a in (-hw, 0.0, hw):
                    v.block(a - 0.03, a + 0.03, 0.0, 0.035, -hl, hl, (0.9, 0.85, 0.75), "timber_weathered", detail=True)
                for q in (1, 3, 5):
                    a, b = arc[q]
                    v.rod([(a, b, -hl), (a, b, hl)], 0.012, "timber_weathered", 4)
                tone = rng.choice(((0.010, 0.024, 0.019), (0.013, 0.016, 0.022), (0.026, 0.019, 0.010)))
                v.along([(a * 0.95, 0.03 + (b - 0.05) * 0.95) for a, b in arc], -hl + 0.02, hl - 0.02, tone, "plate", 0.95)


def net_across():
    """Between the market and the net loft: a drying net on a slack rope, and
    somebody's washing further up the lane."""
    a, b = (-26.4, 5.35, -8.95), (-25.2, 5.75, -2.0)
    at = lambda t, drop=0.0: (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t - 0.55 * 4 * t * (1 - t) - drop, a[2] + (b[2] - a[2]) * t)  # noqa: E731
    tube([at(t / 14) for t in range(15)], 0.014, "rope_tan", sides=5)
    look, n, t0, t1 = "paint_teal", 26, 0.2, 0.72
    deep = lambda t: 1.35 * (0.55 + 0.45 * math.sin(PI * (t - t0) / (t1 - t0)) ** 0.5) * (1 - 0.3 * math.exp(-((t - 0.6) / 0.05) ** 2))  # noqa: E731
    for k in range(n + 1):
        t = t0 + (t1 - t0) * k / n
        gather = 0.02 * math.sin(k * 1.9)
        pts = []
        for q in range(5):
            p = at(t, deep(t) * q / 4)
            pts.append((p[0] + gather * q + 0.05 * math.sin(q * 1.3 + k * 0.5), p[1], p[2] + 0.02 * math.sin(q * 2.1 + k)))
        tube(pts, 0.004, look, sides=3)
    for q in range(1, 9):
        row = []
        for k in range(0, n + 1, 2):
            t = t0 + (t1 - t0) * k / n
            p = at(t, deep(t) * q / 8)
            row.append((p[0] + 0.02 * math.sin(k * 1.9) * q / 2 + 0.04 * math.sin(q * 0.65 + k * 0.5), p[1], p[2]))
        tube(row, 0.004, look, sides=3)
    for k in range(9):  # corks along the head rope
        p = at(t0 + (t1 - t0) * k / 8, 0.02)
        cyl(p[0], p[1] - 0.05, p[1] + 0.05, p[2], 0.04, "boat_orange" if k % 3 else "rope_tan", sides=8, detail=True)
    # Washing: oilskins and jerseys pegged on a line.
    c, d = (-31.3, 5.0, -8.95), (-31.7, 5.4, -2.0)
    on = lambda t: (c[0] + (d[0] - c[0]) * t, c[1] + (d[1] - c[1]) * t - 0.35 * 4 * t * (1 - t), c[2] + (d[2] - c[2]) * t)  # noqa: E731
    tube([on(t / 12) for t in range(13)], 0.007, "rope_tan", sides=4)
    for t, w, h, colour in ((0.30, 0.62, 0.85, (0.32, 0.20, 0.03)), (0.42, 0.55, 0.6, (0.03, 0.045, 0.09)), (0.54, 0.7, 0.5, (0.36, 0.35, 0.32)),
                            (0.66, 0.6, 0.65, (0.16, 0.03, 0.03))):
        p = on(t)
        shape = [(-w / 2, 0), (w / 2, 0), (w / 2 + 0.16, -h * 0.4), (w / 2 + 0.05, -h * 0.45), (w / 2 - 0.05, -h * 0.25), (w / 2 - 0.06, -h),
                 (-w / 2 + 0.06, -h), (-w / 2 + 0.05, -h * 0.25), (-w / 2 - 0.05, -h * 0.45), (-w / 2 - 0.16, -h * 0.4)]
        if h == 0.5:
            shape = [(-w / 2, 0), (w / 2, 0), (w / 2 - 0.02, -h), (-w / 2 + 0.02, -h - 0.03)]
        f = Face("z", p[0], 1)
        slab_of(f, [(p[2] + u, p[1] + y) for u, y in shape], -0.012, 0.012, "plate", colour, 0.85)
        for u in (-w / 2 + 0.05, w / 2 - 0.05):
            deco(p[0] - 0.012, p[0] + 0.012, p[1] - 0.05, p[1] + 0.03, p[2] + u - 0.008, p[2] + u + 0.008, "timber_weathered", detail=True)


def setts_dressing():
    """The lane's floor: a dished granite channel, gullies, a coal plate."""
    for x0, x1 in ((-33.0, -28.75), (-28.7, -23.4), (-23.35, -19.1)):
        n = round((x1 - x0) / 0.9)
        for k in range(n):
            a, b = x0 + (x1 - x0) * k / n, x0 + (x1 - x0) * (k + 1) / n
            for z0, z1, h in ((-6.33, -6.22, 0.012), (-6.22, -6.10, 0.004), (-6.10, -5.99, 0.012)):
                deco(a + 0.004, b - 0.004, STREET - 0.02, h, z0, z1, "kerb_stone", faces="top")
    for x in (-28.72, -19.4, -34.4):
        z = -6.16
        deco(x - 0.24, x + 0.24, STREET, 0.014, z - 0.2, z + 0.2, "rust_heavy", faces="top")
        for k in range(6):
            deco(x - 0.2, x + 0.2, 0.014, 0.016, z - 0.16 + k * 0.058, z - 0.13 + k * 0.058, "paint_black", detail=True, faces="top")
    stain(-20.1, -8.4, 1.0, "setts", False, color=(0.3, 0.36, 0.22), w=0.4, seed=2)


# --- The east: Freight Lane and the gate -------------------------------------------------------
def conveyor_bridge():
    """The cold store's conveyor to the boat shed: sheeted, on lattice trestles,
    its return belt showing underneath."""
    x0, x1, y0, y1, z0, z1 = 15.1, 17.0, 2.7, 5.2, -4.0, 3.0
    clip(x0, x1, y0, y1, z0, z1, "metal")
    deco(x0 + 0.1, x1 - 0.1, y0 + 0.05, y1 - 0.08, z0, z1, "steel_painted_dark")
    rng = random.Random(14)
    frame = "paint_grey"
    for face, out in ((Face("z", x0 + 0.1, -1), -1), (Face("z", x1 - 0.1, 1), 1)):
        n = 8
        for k in range(n):  # sheets, each hung a little differently, two gone
            a, b = z0 + (z1 - z0) * k / n, z0 + (z1 - z0) * (k + 1) / n + 0.04
            lo = 3.12 + rng.uniform(-0.03, 0.03)
            if (k, out) in ((2, 1), (5, -1)):
                lo = 4.3
            lean = rng.uniform(-0.015, 0.015) + (0.05 if (k, out) == (6, 1) else 0)
            look = "corrugated_rusty" if (k * 5 + out) % 4 else "cladding_grey"
            d = 0.02 + 0.012 * (k % 2)
            face.hull([(p + (lean if y < 4 else 0), y, q) for p in (a, min(b, z1)) for y in (lo, y1 - 0.06) for q in (d, d + 0.01)], look, detail=False)
        # The lattice outside it.
        for y in (y0 + 0.06, 3.05, y1 - 0.12):
            face.box(z0, z1, y - 0.06, y + 0.06, 0.02, 0.1, frame, detail=False)
        m = 5
        for k in range(m + 1):
            a = z0 + 0.06 + (z1 - z0 - 0.12) * k / m
            face.box(a - 0.04, a + 0.04, y0, y1 - 0.06, 0.045, 0.1, frame, detail=False)
            if k < m:
                b = z0 + 0.06 + (z1 - z0 - 0.12) * (k + 1) / m
                p, q = (3.1, y1 - 0.18) if k % 2 else (y1 - 0.18, 3.1)
                bar(face.point(a, p, 0.075), face.point(b, q, 0.075), 0.05, 0.05, frame)
        # A height board across the way.
        face.box(-1.9, 0.9, 2.62, 3.0, 0.1, 0.13, "paint_yellow", detail=False)
        for k in range(8):
            a = -1.85 + k * 0.36
            if 2 <= k <= 5:
                continue
            face.hull([(a + u, y, d) for u, y in ((0, 2.64), (0.16, 2.64), (0.3, 2.98), (0.14, 2.98)) for d in (0.13, 0.135)], "paint_black")
        face.text("2.6 M", -0.5, 2.71, 0.131, 0.24, "paint_black", depth=0.004)
    # The sheet roof, a pitch to the west, and the head pulley's housing.
    PARTS.append({"kind": "hull", "look": "corrugated_rusty", "points": [(x, y + e, z) for x, y in ((x0 - 0.12, y1 - 0.02), (x1 + 0.12, y1 + 0.22)) for z in (z0, z1) for e in (0.0, 0.03)]})
    PARTS.append({"kind": "hull", "look": "steel_painted_dark", "points": [(x, y, z) for x, y in ((x0, y1 - 0.1), (x1, y1 - 0.1), (x1, y1 + 0.2)) for z in (z0, z1)]})
    COLLIDERS.append(("convex", "metal", [(x, y, z) for x, y in ((x0, y1), (x1, y1), (x1, y1 + 0.25)) for z in (z0, z1)]))
    # Belt and rollers underneath.
    mid = (x0 + x1) / 2
    deco(mid - 0.42, mid + 0.42, y0 - 0.055, y0 - 0.045, z0, z1, "rubber")
    for k in range(8):
        z = z0 + 0.5 + k * 0.86
        tube([(mid - 0.56, y0 - 0.1, z), (mid + 0.56, y0 - 0.1, z)], 0.045, "steel_galv", sides=8)
        for s in (-1, 1):
            deco(mid + s * 0.6 - 0.02, mid + s * 0.6 + 0.02, y0 - 0.17, y0 + 0.05, z - 0.05, z + 0.05, "rust_heavy", detail=True)
    for k in range(4):  # spilled ice melt and a rag of belt
        z = -2.7 + k * 1.5
        bar((x0 + 0.1, y0 - 0.02, z), (x1 - 0.1, y0 - 0.02, z), 0.08, 0.1, frame)
    PARTS.append({"kind": "hull", "look": "rubber", "points": [(mid + dx, y0 - 0.05 - e, 1.6 + 0.06 * e + g) for dx in (-0.4, -0.1) for e in (0.0, 0.4) for g in (0.0, 0.012)]})
    # Trestles: two legs a side, laced, on concrete pads.
    for z in (z0 + 0.3, z1 - 0.3):
        for x in (x0 + 0.2, x1 - 0.2):
            deco(x - 0.09, x + 0.09, 0.2, y0, z - 0.02, z + 0.02, frame)
            for s in (-1, 1):
                deco(x + s * 0.09 - 0.012, x + s * 0.09 + 0.012, 0.2, y0, z - 0.09, z + 0.09, frame)
            deco(x - 0.22, x + 0.22, STREET, 0.2, z - 0.2, z + 0.2, "concrete_wall", bevel=0.03)
            clip(x - 0.12, x + 0.12, STREET, y0, z - 0.1, z + 0.1, "metal")
        for p, q in ((0.35, 1.45), (1.45, 0.35), (1.5, 2.6), (2.6, 1.5)):
            bar((x0 + 0.2, p, z), (x1 - 0.2, q, z), 0.045, 0.045, frame)
        deco(x0 + 0.2, x1 - 0.2, 1.43, 1.52, z - 0.03, z + 0.03, frame)
        for k in range(3):
            deco(x1 - 0.3, x1 - 0.1, 0.22 + k * 0.3, 0.37 + k * 0.3, z - 0.095, z + 0.095, "paint_yellow", detail=True) if k % 2 == 0 else None
    # A strip light under it.
    deco(mid + 0.66, mid + 0.76, y0 - 0.12, y0 - 0.04, -1.2, 0.3, "steel_galv")
    deco(mid + 0.67, mid + 0.75, y0 - 0.15, y0 - 0.12, -1.15, 0.25, "diffuser_lit", detail=True)
    light(mid + 0.7, y0 - 0.25, -0.45, 1.5, (0.90, 0.96, 1.0), 7.5, kind="spot", angle=68.0, size=0.5)


def heaved_slab():
    """A road plate the shell lifted at the crater's lip: you walk up it from the
    boat shed's side and look down into the hole."""
    x0, x1, z0, z1, h = 19.25, 21.0, -0.75, 1.75, 0.76  # high at z0
    COLLIDERS.append(("convex", "concrete", [(x, y, z) for x in (x0, x1) for z, y in ((z1, 0.0), (z0, 0.0), (z0, h), (z1, 0.02))]))
    up = lambda z: h * (z1 - z) / (z1 - z0)  # noqa: E731
    edge = [(x0, z1), (x1 - 0.04, z1), (x1, 0.5), (x1 - 0.1, z0 + 0.15), (x1 - 0.55, z0), (x0 + 0.75, z0 + 0.2), (x0 + 0.3, z0 + 0.02), (x0 + 0.03, z0 + 0.12)]
    top = [(x, up(z) + 0.012, z) for x, z in edge]
    low = [(x, max(-0.05, up(z) - 0.2), z) for x, z in edge]
    n = len(edge)
    lump(top + low, [tuple(reversed(range(n))), tuple(range(n, 2 * n))] + [((i + 1) % n, i, i + n, (i + 1) % n + n) for i in range(n)], "quay_concrete", (1.0, 1.0, 1.0))
    PARTS.append({"kind": "hull", "look": "crater_rubble", "points": [(x, y, z) for x, z in ((x0 + 0.1, 0.9), (x1 - 0.12, 0.9), (x1 - 0.3, z0 + 0.3), (x0 + 0.2, z0 + 0.32))
                                                                      for y in (-0.05, up(z) - 0.17)]})
    rng = random.Random(3)
    for k in range(6):
        x = x0 + 0.25 + k * 0.25
        l = rng.uniform(0.2, 0.5)
        tube([(x, up(z0 + 0.3) - 0.1, z0 + 0.35), (x, up(z0) - 0.08, z0), (x + rng.uniform(-0.12, 0.12), up(z0) - 0.05 + rng.uniform(-0.2, 0.12), z0 - l * 0.7)], 0.009, "rust_heavy", sides=5)
    rubble(20.1, z0 - 0.22, 0.4, 0.16, look="concrete_wall", seed=6, chunks=16, collide=False)
    rubble(x1 + 0.12, 0.2, 0.32, 0.12, look="concrete_wall", seed=7, chunks=10, collide=False)


def pallets():
    """Pallets stacked at the shed's corner, higher than a man can see over."""
    blocker(29.6, 31.6, STREET, 2.3, 0.7, 2.7, surface="wood")
    rng = random.Random(22)
    for i, x in enumerate((30.1, 31.1)):
        for j, z in enumerate((1.2, 2.2)):
            for k in range((17, 16, 15, 17)[i * 2 + j]):
                v = Rig(x + rng.uniform(-0.02, 0.02), k * 0.137, z + rng.uniform(-0.02, 0.02), rng.uniform(-0.03, 0.03))
                pallet(v, 0.0, 0.0, 0.0, 0.98, 0.98, i * 100 + j * 50 + k, turn=rng.random() < 0.3)


def crated_engine():
    """A marine engine in its shipping crate, dropped off a lorry and never collected:
    boards off one corner show the block inside."""
    blocker(34.2, 37.6, STREET, 2.3, -10.8, -9.0, surface="wood")
    v = Rig(35.9, STREET, -9.9, PI / 2)  # z runs east
    for x in (-0.7, 0.62):
        v.block(x, x + 0.14, 0.0, 0.16, -1.68, 1.68, (0.8, 0.7, 0.55), "timber_weathered", detail=False)
    v.block(-0.86, 0.86, 0.16, 0.26, -1.66, 1.66, (0.9, 0.82, 0.68), "timber_weathered", detail=False)
    rng = random.Random(17)
    # The engine: a green six, seen where the boards are off.
    green = (0.05, 0.13, 0.09)
    v.block(-0.42, 0.42, 0.3, 1.2, -1.45, 1.2, green, detail=False)
    v.block(-0.3, 0.3, 1.2, 1.75, -1.35, 1.0, green, detail=False)
    for k in range(6):
        z = -1.18 + k * 0.38
        v.block(-0.24, 0.24, 1.75, 1.9, z - 0.13, z + 0.13, (0.3, 0.3, 0.29), "steel_galv")
        v.rod([(0.3, 1.5, z), (0.5, 1.45, z), (0.56, 1.3, z)], 0.045, "rust_heavy", 8)
        v.rod([(-0.3, 1.62, z), (-0.45, 1.5, z), (-0.45, 1.0, z)], 0.012, "steel_galv", 5)
    v.rod([(0.56, 1.3, -1.3), (0.56, 1.3, 1.1)], 0.07, "rust_heavy", 10, False)
    v.rod([(0.0, 0.75, 1.2), (0.0, 0.75, 1.38)], 0.42, "steel_painted_dark", 20, False)
    # Boards on the frame, off at the south-west corner (toward the lane).
    boards = 11
    for s in (-1, 1):
        for k in range(boards):
            y = 0.28 + k * 0.182
            z0_ = -0.62 + rng.uniform(-0.2, 0.25) if s < 0 and 3 <= k <= 8 else -1.66
            q = rng.uniform(0.7, 1.0)
            v.block(*sorted((s * 0.84, s * 0.862)), y, y + 0.174, z0_, 1.66, (q, q * 0.9, q * 0.74), "timber_weathered", detail=False)
    for s in (-1, 1):
        for k in range(boards):
            y = 0.28 + k * 0.182
            if s < 0 and 4 <= k <= 7:
                continue
            q = rng.uniform(0.7, 1.0)
            v.block(-0.84, 0.84, y, y + 0.174, *sorted((s * 1.64, s * 1.662)), (q, q * 0.9, q * 0.74), "timber_weathered", detail=False)
    crate_face(v, -0.862, 0.862, 0.26, 2.27, -1.662, 1.662)
    v.block(-0.88, 0.88, 2.27, 2.3, -1.69, 1.69, (0.85, 0.78, 0.64), "timber_weathered", detail=False)
    v.text("MARINE DIESEL", 0.866, 1.5, 0.75, 1, 0.2, "paint_black")
    v.text("THIS SIDE UP", 0.866, 1.2, 0.75, 1, 0.14, "paint_black")
    v.text("BREAKWATER DOCK CO.", -0.866, 0.52, 0.8, -1, 0.13, "paint_black")
    # A tarpaulin thrown over half of it, roped.
    for pts in (((-0.93, 2.33), (0.93, 2.33), (0.96, 2.3), (-0.96, 2.3)),):
        v.along(list(pts), 0.35, 1.72, CLOTH, "plate", 0.8)
    for s in (-1, 1):
        edge = [(0.35, 2.32), (1.72, 2.32), (1.74, 1.55), (1.4, 1.42), (1.1, 1.5), (0.8, 1.3), (0.5, 1.42), (0.36, 1.36)]
        v.side(edge, *sorted((s * 0.905, s * 0.925)), CLOTH, "plate", 0.8)
    v.side([(1.7, 2.32), (1.73, 2.32), (1.75, 1.5), (1.72, 1.5)], -0.93, 0.93, CLOTH, "plate", 0.8)
    for zz in (0.6, 1.5):
        v.rod([(-0.94, 0.3, zz), (-0.95, 2.34, zz), (0.95, 2.34, zz), (0.94, 0.3, zz)], 0.01, "rope_tan", 5)


def cradles():
    """Boat cradles stacked on their sides' bearers, sails and covers stowed between."""
    x0, x1, z0, z1 = 34.2, 35.9, 6.0, 8.6
    blocker(x0, x1, STREET, 2.2, z0, z1, surface="wood")
    rng = random.Random(9)
    v = Rig((x0 + x1) / 2, STREET, (z0 + z1) / 2, 0.0)
    y = 0.0
    for k in range(4):
        shift = rng.uniform(-0.04, 0.04)
        tone = OXIDE if k % 2 else (0.06, 0.11, 0.17)
        for x in (-0.62, 0.62):
            v.block(x - 0.06 + shift, x + 0.06 + shift, y, y + 0.13, -1.28, 1.28, tone, detail=False)
        for z in (-1.0, 0.05, 1.0):
            v.block(-0.82, 0.82, y + 0.13, y + 0.25, z - 0.06, z + 0.06, tone, detail=False)
            for s in (-1, 1):  # the V arms and their pads
                bar(v((s * 0.2, y + 0.25, z)), v((s * 0.78, y + 0.52, z)), 0.07, 0.07, "paint_oxide" if k % 2 else "paint_blue")
                v.block(*sorted((s * 0.6, s * 0.82)), y + 0.44, y + 0.52, z - 0.11, z + 0.11, (0.9, 0.8, 0.65), "timber_weathered")
        # A rolled cover lying in the V.
        c = ((0.060, 0.056, 0.045), (0.018, 0.032, 0.05), (0.075, 0.024, 0.016), (0.04, 0.05, 0.036))[k]
        ring = [(0.36 * math.cos(2 * PI * q / 10), y + 0.4 + 0.13 * math.sin(2 * PI * q / 10)) for q in range(10)]
        v.along(ring, -1.15 + rng.uniform(-0.05, 0.1), 1.15 + rng.uniform(-0.1, 0.05), c, "plate", 0.95, inset=0.12)
        for z in (-0.6, 0.5):
            v.rod([(a * 1.02, b + 0.004, z) for a, b in ring + ring[:1]], 0.008, "rope_tan", 4)
        y += 0.54
    for x in (-0.55, 0.0, 0.5):  # odd planks on top
        v.block(x, x + 0.22, y, y + 0.045, -1.2, 1.25 - abs(x) * 0.5, (0.85, 0.78, 0.65), "timber_weathered", detail=False)


def gate():
    """The gate barrier, up since the last lorry left, and its keeper's box."""
    x, z = 40.55, 1.2
    solid(x - 0.2, x + 0.2, STREET, 1.05, z - 0.28, z + 0.28, "paint_yellow", "metal", bevel=0.02)
    deco(x - 0.26, x + 0.26, STREET, 0.12, z - 0.34, z + 0.34, "concrete_wall", bevel=0.02)
    deco(x - 0.21, x - 0.2, 0.3, 0.75, z - 0.14, z + 0.14, "steel_painted_dark", detail=True)
    v = Rig(x - 0.26, 0.92, z, 0.0)
    ang = 1.25
    c, s = math.cos(ang), math.sin(ang)
    for k in range(9):
        p, q = k * 0.5, (k + 1) * 0.5
        w0, w1 = 0.07 - 0.003 * k, 0.07 - 0.003 * (k + 1)
        v.side([(p * c + s * w0, p * s - c * w0), (q * c + s * w1, q * s - c * w1), (q * c - s * w1, q * s + c * w1), (p * c - s * w0, p * s + c * w0)], -0.02, 0.02,
               (0.75, 0.75, 0.72) if k % 2 else (0.55, 0.03, 0.02), "plate", 0.5)
    v.block(-0.05, 0.05, -0.35, 0.1, -0.5, -0.12, DARK, detail=False)


def track(points, width=0.34, w=0.22, gauge=0.0):
    """A tyre's wet track along a path: a soft-edged dark ribbon."""
    for off in ((-gauge / 2, gauge / 2) if gauge else (0.0,)):
        verts, mix = [], []
        n = len(points)
        for i, (x, z) in enumerate(points):
            p, q = points[max(0, i - 1)], points[min(n - 1, i + 1)]
            d = math.dist(p, q) or 1.0
            nx, nz = -(q[1] - p[1]) / d, (q[0] - p[0]) / d
            fade = min(1.0, i / 1.5, (n - 1 - i) / 1.5)
            for u, k in ((-0.5, 0.0), (-0.32, 1.0), (0.0, 0.72), (0.32, 1.0), (0.5, 0.0)):
                verts.append((x + nx * (off + u * width), 0.0065, z + nz * (off + u * width)))
                mix.append((0.02, 0.02, 0.02, w * k * fade, 0.6))
        faces = [(i * 5 + j, i * 5 + j + 1, (i + 1) * 5 + j + 1, (i + 1) * 5 + j) for i in range(n - 1) for j in range(4)]
        shaded("stain_mul", verts, faces, mix, (0.0, 1.0, 0.0), False)


def curve(*knots, step=0.6):
    """A smooth path through the knots (Catmull-Rom)."""
    pts = []
    k = [knots[0], *knots, knots[-1]]
    for i in range(1, len(k) - 2):
        a, b, c, d = k[i - 1:i + 3]
        n = max(2, round(math.dist(b, c) / step))
        for j in range(n):
            t = j / n
            pts.append(tuple(0.5 * (2 * q + (r - p) * t + (2 * p - 5 * q + 4 * r - s) * t * t + (3 * q - p - 3 * r + s) * t ** 3)
                             for p, q, r, s in zip(a, b, c, d)))
    return pts + [knots[-1]]


def road_marks():
    """Freight Lane's floor: worn lines, a hatched box under the conveyor, tracks."""
    rng = random.Random(1)
    for z in (-3.45, 2.35):
        x = 21.8 if z < 0 else 21.6
        while x < 33.4:
            l = rng.uniform(0.5, 1.6)
            if rng.random() < 0.72 and not (z > 0 and 28.8 < x < 32):
                road_paint(x, min(33.6, x + l), z - 0.05, z + 0.05, "paint_cream")
            x += l + rng.uniform(0.02, 0.35)
    for k in range(9):  # keep clear: hatching between the trestles
        a = -2.9 + k * 0.66
        PARTS.append({"kind": "hull", "look": "paint_yellow", "points": [(x, y, z) for x, z in ((15.25, a), (15.25, a + 0.12), (16.85, a + 0.72), (16.85, a + 0.6)) for y in (0.0, 0.004)]})
    track(curve((40.0, 3.4), (36.5, 1.6), (32.0, -0.9), (27.0, -1.4), (23.0, -3.0), (17.5, -1.2)), gauge=1.7)
    track(curve((36.6, 4.6), (36.2, -1.0), (34.6, -2.6), (29.5, -2.4), (26.4, -0.3)), gauge=1.15, width=0.26)
    track(curve((-34.0, 12.0), (-36.4, 6.0), (-36.0, 0.5), (-32.5, -4.6), (-26.4, -5.0)), gauge=1.55, width=0.22, w=0.16)
    stain(28.9, -2.7, 0.8, "asphalt_worn", False, color=OIL, w=0.35, seed=7)
    stain(38.0, 1.8, 1.0, "asphalt_worn", False, color=OIL, w=0.3, seed=8)


def furniture():
    """What stands under the dressing (dressing_lanes.tscn)."""
    blocker(-29.35, -28.7, STREET, 1.3, -8.95, -8.35)  # hand truck
    blocker(-20.4, -19.15, STREET, 0.9, -8.95, -8.35)  # bin and gas bottle
    blocker(-19.2, -18.3, 0.9, 1.3, -2.6, -2.1, surface="wood")  # chest on the bank
    blocker(27.9, 29.15, STREET, 0.9, 2.35, 3.0)  # bin and bag
    blocker(25.7, 27.45, STREET, 0.9, 2.35, 3.0)  # drums


def build():
    furniture()
    lorry()
    van()
    blocker(-35.0, -33.3, STREET, 1.1, 9.0, 10.5, surface="wood")
    creels(-35.0, 9.0, 4, 2, 3)
    plant_room()
    lean_to()
    bank()
    hoist_bridge()
    net_across()
    setts_dressing()
    trailer()
    crated_engine()
    forklift()
    cradles()
    pallets()
    conveyor_bridge()
    heaved_slab()
    gate()
    road_marks()
