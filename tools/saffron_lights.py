"""Saffron's lamps: every one is a fitting you can see and the light it throws,
baked into the lightmap (the game removes the lights themselves).

Rooms get a warm lamp near each way in, so nobody steps out of low sun into a
black hole, and a dimmer one deeper in; streets stay daylight. No dependencies.
"""

from __future__ import annotations

import math

from slamcity_layout import light, place

BULB = (1.0, 0.83, 0.62)
# Whiter: it stands in for the light off a sunlit yard.
DAY = (1.0, 0.95, 0.87)
TUBE = (0.86, 0.95, 1.0)
UPPER = 3.8


# How far below the cord's end each kind of lamp lights the room from: just
# under its glass, so its own shade does not hide it from the lightmapper.
UNDER = {"enamel": 0.2, "globe": 0.27, "brass": 0.24, "pierced": 0.66, "cage": 0.22}


def pendant(x, ceiling, z, drop=0.7, energy=2.6, rng=8.5, kind="enamel", color=BULB):
    """A hanging lamp of the library (saf_pendant) and its light."""
    place("saf_pendant", x, ceiling, z, 0.3 * (x + z), kind=kind, drop=drop, seed=int(abs(x * 3 + z)) % 7)
    lit(x, ceiling - (0.0 if kind == "cage" else drop) - UNDER[kind], z, energy, rng, color)


def batten(x, ceiling, z, axis="x", length=1.25, energy=2.4, rng=8.5):
    """A fluorescent tube on the ceiling."""
    place("saf_tube_light", x, ceiling, z, 0.0 if axis == "x" else math.pi / 2, w=length, seed=int(abs(x * 3 + z)) % 5)
    lit(x, ceiling - 0.3, z, energy, rng, TUBE)


def lit(x, y, z, energy, rng, color):
    """Most of it down in a wide cone, and a weak unshadowed fill that lights
    the ceiling round the fitting."""
    light(x, y, z, energy * 1.15, color, rng, kind="spot", angle=66.0, size=0.35)
    light(x, y + 0.05, z, energy * 0.42, color, rng * 0.75, shadow=False)


def shade_lamps():
    """Lanterns lit under the caravanserai's arcades and at the back of the
    souk's stands: the darkest places a player can stand, so an enemy there
    can be made out from across the street."""
    import saffron_layout as L
    for x in (-9.0, 9.0):
        for z in (-8.6, -4.6, -0.6, 3.4, 7.4):
            pendant(x, L.UPPER - 0.3, z, 0.12, 2.3, 7.0, kind="pierced", color=DAY)
    for name, (rect, h, _s, y) in L.COVER.items():
        if name.endswith(" stall") and h > 2.0 or name in ("court ne", "court sw"):
            x0, x1, z0, z1 = rect
            along = x1 - x0 >= z1 - z0
            w, d = (x1 - x0, z1 - z0) if along else (z1 - z0, x1 - x0)
            for k in range(max(1, round(w / 1.8))):
                a = -w / 2 + w * (k + 0.5) / max(1, round(w / 1.8))
                for s in (-1, 1):
                    dx, dz = (a, s * d * 0.3) if along else (s * d * 0.3, a)
                    light((x0 + x1) / 2 + dx, y + h - 0.35, (z0 + z1) / 2 + dz, 2.2, BULB, 4.2)
    # Inside the two kiosks' hatches.
    for name in ("tea kiosk", "newsstand"):
        (x0, x1, z0, z1), h, _s, y = L.COVER[name]
        for z in (z0 + 0.7, z1 - 0.7):
            light(x0 + 0.75, y + h - 0.65, z, 0.9, BULB, 2.6)


def fills():
    """A weak light without shadows near each corner of a room, at the height
    of a table: what reaches the backs of shelves and the sides of cupboards,
    which the baker leaves black."""
    import saffron_layout as L
    for name, (x, y, z), (w, h, d), *_ in L.REVERB_ROOMS:
        if name == "Courtyard":
            continue
        color = TUBE if name in ("Police", "PoliceUp", "Garage") else BULB
        for sx in (-1, 1):
            for sz in (-1, 1):
                light(x + sx * (w / 2 - 1.2), y - h / 2 + 1.3, z + sz * (d / 2 - 1.2), 0.3, color, max(w, d) * 0.8, shadow=False)


def build():
    shade_lamps()
    fills()
    # Hotel: lobby, lounge, and the two rooms over them.
    for x, z, kind in ((-31.0, -20.5, "brass"), (-26.0, -26.0, "globe"), (-32.0, -8.0, "globe"), (-24.2, -13.0, "globe"), (-24.5, -7.0, "globe"),
                       (-24.0, -18.6, "globe"), (-32.6, -25.6, "globe"), (-30.6, -12.6, "brass")):
        pendant(x, UPPER - 0.25, z, 0.5, 3.6, kind=kind)
    for x, z in ((-32.0, -22.0), (-26.4, -23.4), (-26.4, -18.0), (-32.0, -12.6), (-32.0, -7.0), (-26.6, -12.6), (-26.6, -7.0), (-22.2, -12.0),
                 (-22.2, -6.4)):
        pendant(x, 7.05, z, 0.55, 3.4, kind="globe")
    # The police post.
    for x, z in ((24.0, 6.6), (31.0, 8.0), (24.5, 13.4), (31.5, 13.4), (28.5, 20.5), (32.5, 18.0), (23.6, 18.2)):
        batten(x, UPPER - 0.25, z)
    for x, z in ((22.8, 7.2), (26.8, 9.6), (22.8, 12.8), (27.0, 13.8), (32.2, 7.6), (32.2, 13.0), (24.4, 18.2), (25.6, 22.4), (31.6, 18.2),
                 (31.6, 22.6)):
        batten(x, 6.9, z, energy=3.2)
    # The trades.
    for x, z in ((-7.0, -16.8), (-3.6, -19.4), (2.6, -15.4), (6.4, -17.6)):
        pendant(x, 3.9, z, 0.75, 3.8)
    for x, z in ((-10.6, -17.0), (11.0, -16.0)):
        pendant(x, 3.0, z, 0.35, 1.8, 5.5)
    for x, z in ((-10.6, -32.2), (-7.4, -30.0), (-1.6, -32.4), (2.0, -31.6), (8.0, -32.4)):
        pendant(x, 4.0, z, 0.35, kind="pierced")
    for x, z in ((-29.5, 6.2), (-23.0, 7.0), (-23.0, 11.8), (-29.5, 12.2)):
        batten(x, 4.1, z)
    for x, z in ((-29.0, 18.6), (-25.0, 16.0), (-21.0, 18.6), (-24.0, 21.8)):
        pendant(x, 3.8, z, 0.7)
    for x, z in ((-9.6, 18.4), (-3.0, 18.6), (-9.4, 23.4), (-2.6, 22.6), (-5.6, 26.8), (-0.4, 26.8)):
        pendant(x, 3.8, z, 0.3, kind="pierced")
    for x, z in ((4.6, 18.4), (9.8, 18.2), (12.6, 21.4), (4.8, 22.8)):
        pendant(x, 3.7, z, 0.65)
    # The cinema: work lights high in the hall, a brighter foyer.
    for x, z in ((20.6, -25.2), (20.6, -18.6), (26.2, -24.8), (32.4, -18.6), (32.0, -24.6), (25.4, -17.4)):
        pendant(x, 6.6, z, 1.5, 6.0, 12.0)
    for x, z in ((22.0, -12.4), (27.4, -12.0), (32.4, -11.6), (26.6, -6.4), (32.2, -6.6), (21.8, -5.8)):
        pendant(x, 4.4, z, 0.7, 4.0, kind="globe")
    pendant(15.2, 3.0, -24.0, 0.3, 1.8, 5.5)


__all__ = ["build", "pendant", "batten"]
