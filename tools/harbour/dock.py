"""The trawler shored up in the sunken dock.

The vessel is tools/harbour_boats.py's `trawler`; its collision here follows the
same lines (`breadth`, `stem`): a prism up to head height, which also takes in
the shores beside the keel, the flare above it up to the deck, and the bulwark,
open where the two ways aboard land (hard.py builds them).
"""

from __future__ import annotations

import harbour_boats as boats

from .plan import COLLIDERS, DOCK, SHIP, SIGHT, TRAWLER, light, local, oriented, place

HEAD = 1.95  # over the dock's floor: under this the hull's sides stand straight


def _outline(y, wide=0.0):
    """The hull's plan at height y over the dock's floor, clockwise from the
    stem, at least `wide` amidships."""
    z0 = boats.stem(y)
    stations = [z0 + (boats.STERN - z0) * f for f in (0.0, 0.03, 0.08, 0.16, 0.27, 0.4, 0.55, 0.75, 0.9, 1.0)]
    half = []
    for z in stations:
        w = boats.breadth(z, max(y, boats.under(z) + 0.3))
        half.append((max(w, wide * min(1.0, (z - z0) / 2.2, (boats.STERN + 1.2 - z) / 1.6), 0.05), z))
    return half + [(-w, z) for w, z in reversed(half)]


def _convex(rings, surface="metal"):
    """A convex piece through (y, outline) rings in the ship's space."""
    x, z, _, _, yaw = SHIP
    COLLIDERS.append(("convex", surface, [_at(x, z, yaw, lx, lz, y) for y, ring in rings for lx, lz in ring]))


def _at(x, z, yaw, lx, lz, y):
    wx, wz = local(x, z, yaw, lx, lz)
    return (round(wx, 4), round(DOCK + y, 4), round(wz, 4))


def _on_deck(x0, x1, z0, z1, h, sight=True):
    """A box standing on the deck, in the ship's space."""
    x, z, _, _, yaw = SHIP
    cx, cz = local(x, z, yaw, (x0 + x1) / 2, (z0 + z1) / 2)
    oriented(cx, cz, (x1 - x0) / 2, (z1 - z0) / 2, yaw, TRAWLER, TRAWLER + h, surface="metal")
    if not sight:
        SIGHT.pop()


def _hull():
    x, z, half, beam, yaw = SHIP
    low, deck = _outline(HEAD, beam), _outline(boats.MAIN)
    _convex([(0.0, low), (HEAD, low)])
    _convex([(HEAD, low), (boats.MAIN, deck)])
    # What sight checks see of it: boxes inside the plan.
    for hx, z0, z1 in ((beam, -4.6, 5.0), (1.9, -5.8, half), (1.1, -6.9, -5.8)):
        cx, cz = local(x, z, yaw, 0.0, (z0 + z1) / 2)
        SIGHT.append(("turned", cx, cz, hx, (z1 - z0) / 2, yaw, DOCK, TRAWLER))
    # The bulwark, open at the gangways, and what is bolted to the deck.
    for side in (-1, 1):
        cuts = [(a, b) for s, a, b in boats.GAPS if s == side]
        zs = sorted({-7.3, -7.0, -6.5, -5.6, -4.4, -2.5, 1.0, 4.4, boats.STERN} | {v for c in cuts for v in c})
        for a, e in zip(zs, zs[1:]):
            if any(c0 <= a and e <= c1 for c0, c1 in cuts):
                continue
            ring = []
            for q in (a, e):
                w = boats.breadth(q, 4.2)
                ring += [(side * max(0.0, w - 0.08), q), (side * (w + 0.03), q)]
            _convex([(boats.MAIN, ring), (boats.rail((a + e) / 2) + 0.05, ring)])
    w = boats.breadth(boats.STERN, 4.2)
    _on_deck(-w, w, boats.STERN - 0.02, boats.STERN + 0.16, 0.98, sight=False)
    hx0, hx1, hz0, hz1 = boats.HATCH
    _on_deck(hx0, hx1, hz0, hz1, 0.66)
    _on_deck(-0.95, 0.95, boats.WINCH_Z - 0.32, boats.WINCH_Z + 0.32, 0.8)
    _on_deck(-0.86, 0.86, boats.DRUM_Z - 0.4, boats.DRUM_Z + 0.4, 0.88)
    _on_deck(-0.02, 0.86, -6.17, -5.7, 0.45, sight=False)  # the windlass
    _on_deck(-0.12, 0.12, boats.MAST_Z - 0.12, boats.MAST_Z + 0.12, 3.9, sight=False)


def build():
    x, z, half, beam, yaw = SHIP
    place("trawler", x, DOCK, z, yaw)
    place("dock_shores", x, DOCK, z, yaw)
    for side, along in boats.LEAD_LAMPS:
        lx, ly, lz = boats.lead_lamp(side, along)
        wx, wz = local(x, z, yaw, lx, lz)
        light(wx, DOCK + ly, wz, 0.9, (1.0, 0.86, 0.66), 5.0)
    _hull()
    oriented(x + 0.72, z + 3.3, 1.35, 1.9, yaw, TRAWLER, TRAWLER + 2.6, surface="metal")  # its wheelhouse, aft
