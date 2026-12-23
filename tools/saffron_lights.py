"""Saffron's lamps: every one is a fitting you can see and the light it throws,
baked into the lightmap (the game removes the lights themselves).

Rooms get a warm lamp near each way in, so nobody steps out of low sun into a
black hole, and a dimmer one deeper in; streets stay daylight. No dependencies.
"""

from __future__ import annotations

import math

import saffron_masonry as S
from slamcity_layout import deco, light, tube

BULB = (1.0, 0.76, 0.48)
TUBE = (0.86, 0.95, 1.0)
UPPER = 3.8


def lathe(look, x, y, z, profile, sides, two_sided=False):
    """A turned shape: `profile` is (radius, height) from the top down."""
    sheet = S.Sheet(look, None, detail=True, smooth=True)
    ring = [(math.cos(2 * math.pi * i / sides), math.sin(2 * math.pi * i / sides)) for i in range(sides + 1)]
    for (r0, y0), (r1, y1) in zip(profile, profile[1:]):
        for (cx, cz), (dx, dz) in zip(ring, ring[1:]):
            quad = [(x + r0 * cx, y + y0, z + r0 * cz), (x + r0 * dx, y + y0, z + r0 * dz),
                    (x + r1 * dx, y + y1, z + r1 * dz), (x + r1 * cx, y + y1, z + r1 * cz)]
            nr, ny = y0 - y1, r1 - r0
            normal = (nr * (cx + dx) / 2, ny, nr * (cz + dz) / 2)
            sheet.face(quad, normal)
            if two_sided:
                sheet.face([(px, py - 0.004, pz) for px, py, pz in quad], tuple(-n for n in normal), 1)
    sheet.emit()


def pendant(x, ceiling, z, drop=0.7, energy=2.6, rng=8.5, shade="st_green"):
    """An enamelled tin shade on a flex, a bulb under it."""
    y = ceiling - drop
    tube([(x, ceiling, z), (x, y + 0.13, z)], 0.008, "cable_black", sides=4)
    lathe(shade, x, y, z, ((0.02, 0.15), (0.045, 0.13), (0.06, 0.09), (0.2, 0.0), (0.205, -0.012)), 14, True)
    lathe("gl_bulb", x, y - 0.01, z, ((0.012, 0.03), (0.04, -0.025), (0.035, -0.055), (0.006, -0.075)), 8)
    lit(x, y - 0.12, z, energy, rng, BULB)


def batten(x, ceiling, z, axis="x", length=1.2, energy=2.4, rng=8.5):
    """A fluorescent tube on the ceiling."""
    dx, dz = (length / 2, 0.05) if axis == "x" else (0.05, length / 2)
    deco(x - dx, x + dx, ceiling - 0.07, ceiling, z - dz, z + dz, "enamel", detail=True)
    gx, gz = (dx - 0.05, 0.016) if axis == "x" else (0.016, dz - 0.05)
    deco(x - gx, x + gx, ceiling - 0.105, ceiling - 0.07, z - gz, z + gz, "gl_tube", detail=True)
    lit(x, ceiling - 0.3, z, energy, rng, TUBE)


def lit(x, y, z, energy, rng, color):
    """Most of it down in a wide cone, and a weak unshadowed fill that lights
    the ceiling round the fitting."""
    light(x, y, z, energy * 1.15, color, rng, kind="spot", angle=66.0, size=0.35)
    light(x, y + 0.05, z, energy * 0.42, color, rng * 0.75, shadow=False)


def build():
    # Hotel: lobby, lounge, and the two rooms over them.
    for x, z in ((-31.0, -20.5), (-26.0, -26.0), (-32.0, -8.0), (-24.2, -13.0), (-24.5, -7.0)):
        pendant(x, UPPER - 0.25, z, 0.6, shade="gl_saffron")
    for x, z in ((-31.5, -21.0), (-26.0, -21.0), (-32.0, -10.0), (-24.5, -10.0)):
        pendant(x, 7.05, z, 0.75, 2.4, shade="gl_saffron")
    # The police post.
    for x, z in ((24.0, 6.6), (31.0, 8.0), (24.5, 13.4), (31.5, 13.4), (28.5, 20.5), (32.5, 18.0), (23.6, 18.2)):
        batten(x, UPPER - 0.25, z)
    for x, z in ((25.0, 9.5), (31.5, 9.5), (25.5, 20.5), (31.5, 20.5)):
        batten(x, 6.9, z)
    # The trades.
    for x, z in ((-7.0, -16.8), (-3.6, -19.4), (2.6, -15.4), (6.4, -17.6)):
        pendant(x, 3.9, z, 0.75)
    for x, z in ((-10.6, -17.0), (11.0, -16.0)):
        pendant(x, 3.0, z, 0.35, 1.8, 5.5)
    for x, z in ((-10.6, -32.2), (-7.4, -30.0), (-1.6, -32.4), (2.0, -31.6), (8.0, -32.4)):
        pendant(x, 4.0, z, 0.8, shade="brass_old")
    for x, z in ((-29.5, 6.2), (-23.0, 7.0), (-23.0, 11.8), (-29.5, 12.2)):
        batten(x, 4.1, z)
    for x, z in ((-29.0, 18.6), (-25.0, 16.0), (-21.0, 18.6), (-24.0, 21.8)):
        pendant(x, 3.8, z, 0.7, shade="tin_rust")
    for x, z in ((-9.6, 18.4), (-3.0, 18.6), (-9.4, 23.4), (-2.6, 22.6), (-5.6, 26.8), (-0.4, 26.8)):
        pendant(x, 3.8, z, 0.7, shade="gl_teal")
    for x, z in ((4.6, 18.4), (9.8, 18.2), (12.6, 21.4), (4.8, 22.8)):
        pendant(x, 3.7, z, 0.65, shade="enamel")
    # The cinema: work lights high in the hall, a brighter foyer.
    for x, z in ((20.6, -25.2), (20.6, -18.6), (26.2, -24.8), (32.4, -18.6), (32.0, -24.6), (25.4, -17.4)):
        pendant(x, 6.6, z, 1.5, 4.2, 11.0, shade="st_iron")
    for x, z in ((22.0, -12.4), (27.4, -12.0), (32.4, -11.6), (26.6, -6.4), (32.2, -6.6), (21.8, -5.8)):
        pendant(x, 4.4, z, 0.7, 2.8, shade="gl_white")
    pendant(15.2, 3.0, -24.0, 0.3, 1.8, 5.5)


__all__ = ["build", "pendant", "batten", "S"]
