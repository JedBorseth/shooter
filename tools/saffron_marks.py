"""What the fighting and the years left on Saffron's walls and roads: bullet
pocks, shrapnel, cracks, soot, tyre marks, oil, and rubble at a wall's foot,
as decals from the shared catalogue (tools/decal_library.py).

Runs last, so a mark never lands on a sign or a window. Each is a decal, not
geometry, so it needs no bake. No dependencies.
"""

from __future__ import annotations

import math
import random

import saffron_facades as F
import saffron_outside as O
from slamcity_layout import decal, prop

# The catalogue's bare render is a northern grey; the town's is sand and lime.
LIME = (1.0, 0.86, 0.66, 1.0)
SOOT = (1.0, 1.0, 1.0, 0.85)
# name: (width, height, tint, lowest centre, highest centre)
WALL_MARKS = {
    "shrapnel_burst": (2.0, 2.0, LIME, 1.3, 2.6),
    "shrapnel_sweep": (2.1, 1.4, LIME, 0.9, 2.2),
    "spall_render": (1.2, 1.0, LIME, 1.0, 2.4),
    "crack_diagonal": (1.1, 1.7, LIME, 1.4, 4.6),
    "crack_branching": (1.5, 1.5, LIME, 1.6, 4.6),
    "soot_burst": (2.0, 2.0, SOOT, 1.2, 2.2),
}
ORDER = ("spall_render", "crack_diagonal", "shrapnel_sweep", "spall_render", "crack_branching", "shrapnel_burst", "spall_render",
         "soot_burst")
# Walls fought over: more marks than the rest.
STRUCK = {"hotel", "police", "caravanserai", "foyer", "tailors", "tea house", "bakery", "garage"}


def on_wall(b, side, c, y, name, size, tint, spin=0.0):
    wall = b.walls[side]
    x, y, z = wall.p(c, y)
    decal(name, x, y, z, (size[0], 0.36, size[1]), yaw=F.YAW[(wall.axis, wall.out)] + spin, pitch=math.pi / 2, modulate=tint)


def walls():
    k = 0
    for b in F.BUILDINGS:
        rng = random.Random(b.seed * 31 + 7)
        for side in b.walls:
            a0, a1 = b.span(side)
            want = max(1, round((a1 - a0) / (7.0 if b.key in STRUCK else 13.0)))
            for _ in range(want):
                name = ORDER[k % len(ORDER)]
                w, h, tint, low, high = WALL_MARKS[name]
                for _try in range(24):
                    c, y = rng.uniform(a0 + 1.2, a1 - 1.2), rng.uniform(low, min(high, b.top - h / 2 - 0.4))
                    s = rng.uniform(0.8, 1.1)
                    if O.free(b, side, c, w * s * 0.42, y - h * s * 0.42, y + h * s * 0.42, pad=0.0):
                        on_wall(b, side, c, y, name, (w * s, h * s), tint)
                        b.taken.setdefault(side, []).append((c - w / 2, c + w / 2, y - h / 2, y + h / 2))
                        k += 1
                        break


def flat(name, x, z, w, d, turn=0.0, tint=(1, 1, 1, 1)):
    decal(name, x, 0.0, z, (w, 0.4, d), yaw=turn, modulate=tint)


def roads():
    # Where rounds and a mortar landed.
    for x, z, s in ((-14.6, 3.6, 3.2), (17.4, 8.6, 3.0), (-2.0, 33.2, 3.4), (30.4, -30.6, 2.8)):
        flat("scorch_ring_large", x, z, s, s, x, (1, 1, 1, 0.8))
    # Braked hard, or left in a hurry.
    for x, z, turn in ((-27.0, 0.8, 1.45), (27.6, 1.7, 1.66), (15.2, 1.8, 0.12), (-31.0, 26.2, 1.5), (16.0, 27.4, 1.72), (33.0, 26.8, 1.6)):
        flat("tyre_skid_pair", x, z, 2.0, 5.0, turn, (1, 1, 1, 0.75))
    for x, z in ((-21.2, 27.9), (19.6, 28.6), (25.6, -2.4), (-37.9, 6.6), (15.4, -1.2), (-25.6, 5.0)):
        flat("oil_drips", x, z, 1.3, 1.3, x)
    for x, z, turn in ((-24.0, 28.9, 0.2), (17.2, 29.3, 1.3)):
        flat("oil_spill_old", x, z, 2.0, 1.1, turn)
    for x, z, turn in ((-28.6, -1.8, 0.3), (13.4, 9.6, 1.2), (24.0, 2.4, 0.1), (-34.0, 29.4, 0.2), (4.0, 34.0, 0.4), (34.0, 30.0, 0.9)):
        flat("tar_crack_seal", x, z, 2.3, 1.2, turn, (1, 1, 1, 0.8))
    for x, z, s in ((-22.4, 2.0, 3.0), (16.4, -10.8, 2.8), (-9.0, 33.0, 3.2), (12.8, 26.8, 2.6)):
        flat("ground_crack_wide", x, z, s, s, z)
    # Brick and lime under what was hit: the strip's thick edge to the wall.
    for x, z, turn, w in ((-19.45, -9.0, -math.pi / 2, 2.8), (19.45, 9.4, math.pi / 2, 2.8), (-6.4, 15.45, math.pi, 2.6),
                          (-27.6, -3.45, 0.0, 2.8), (25.4, 3.45, math.pi, 2.8), (-13.0, -21.5, math.pi, 2.2)):
        flat("rubble_wall_foot", x, z, w, 1.0, turn, (1.0, 0.92, 0.8, 1.0))
    for x, z in ((-13.8, 4.4), (17.9, 7.4), (-1.0, 32.2)):
        flat("rubble_brick", x, z, 2.2, 2.2, x)


def things():
    """Real things among the modelled ones, where a player stands close."""
    for model, x, y, z, yaw in (
        ("manhole_cover", -23.6, 0.0, 3.0, 0.4), ("manhole_cover", 14.6, 0.0, 5.2, 1.1), ("manhole_cover", -9.4, 0.0, 29.9, 0.0),
        ("bicycle_leaning", -13.05, 0.0, -9.6, -math.pi / 2),
        ("dry_grass_08", -36.2, 0.0, 14.4, 0.5), ("dry_grass_05", 35.9, 0.0, 20.6, 1.0), ("dry_grass_11", -40.2, 0.0, 28.6, 2.0),
        ("dry_grass_05", 16.4, 0.0, 23.2, 0.2), ("dry_grass_08", 40.2, 0.0, 9.4, 3.0),
    ):
        prop(model, x, y, z, yaw)


def build():
    walls()
    roads()
    things()


__all__ = ["build"]
