"""The trawler shored up in the sunken dock.

The vessel is tools/harbour_boats.py's `trawler`; its collision here follows the
same lines (`breadth`, `stem`): her plating, keel blocks, shores and stern gear
stop a shot, a prism round them up to head height stops a body only ("body",
build_breakwater.py), and the bulwark is open where the two ways aboard land
(hard.py builds them).
"""

from __future__ import annotations

import math

import harbour_boats as boats

from .plan import COLLIDERS, DOCK, SHIP, SIGHT, TRAWLER, light, local, oriented, place

HEAD = 1.95  # over the dock's floor: under this the hull's sides stand straight


def _outline(y):
    """The hull's plan at height y over the dock's floor, clockwise from the stem."""
    z0 = boats.stem(y)
    stations = [z0 + (boats.STERN - z0) * f for f in (0.0, 0.03, 0.08, 0.16, 0.27, 0.4, 0.55, 0.75, 0.9, 1.0)]
    half = []
    for z in stations:
        w = boats.breadth(z, max(y, boats.under(z) + 0.3))
        half.append((max(w, 0.05), z))
    return half + [(-w, z) for w, z in reversed(half)]


def _shell(y):
    """Her plating at height y, back to where the counter lifts clear of it."""
    z0 = boats.stem(y)
    z1 = min(boats.STERN, 2.6 + 4.5 * ((y - boats.BASE) / 1.48) ** (1 / 1.35))
    half = [(max(0.05, boats.breadth(z, max(y, boats.under(z) + 0.02))), z) for z in (z0 + (z1 - z0) * f for f in (0.0, 0.03, 0.08, 0.16, 0.27, 0.4, 0.55, 0.75, 0.9, 1.0))]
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
    deck = _outline(boats.MAIN)
    # Nobody walks in among the shores, but a shot goes under her, as it looks.
    # No wider than bots keep from her plating anyway (0.4 m): their paths are
    # planned on what stops a bullet, so they must never lead into this.
    low = [(w + math.copysign(0.3, w), z) for w, z in _shell(1.85)]
    _convex([(0.0, low), (HEAD, low)], "body")
    rings = [(y, _shell(y)) for y in (0.62, 0.85, 1.3, HEAD, 2.7)] + [(boats.MAIN, deck)]
    for a, b in zip(rings, rings[1:]):
        _convex([a, b])
    for k in range(9):  # the keel blocks
        zb = -4.35 + 1.22 * k
        _convex([(y, [(-w, zb - 0.16), (w, zb - 0.16), (w, zb + 0.16), (-w, zb + 0.16)]) for y, w in ((0.0, 0.62), (0.45, 0.4))], "wood")
    _convex([(y, [(-0.07, 6.42), (0.07, 6.42), (0.07, 7.0), (-0.07, 7.0)]) for y in (0.5, 2.0)])  # the rudder
    _convex([(y, [(-w, 5.86), (w, 5.86), (w, 6.1), (-w, 6.1)]) for y, w in ((0.6, 0.18), (0.86, 0.42), (1.22, 0.42), (1.48, 0.18))])  # her screw
    _convex([(y, [(-0.07, 5.6), (0.07, 5.6), (0.07, 7.0), (-0.07, 7.0)]) for y in (0.0, 0.56)])  # and the shoe under it
    for _, _, foot, head, _ in boats.shores():
        COLLIDERS.append(("convex", "wood", [_at(x, z, yaw, p[0] + dx, p[2] + dz, p[1]) for p in (foot, head)
                                             for dx in (-0.075, 0.075) for dz in (-0.075, 0.075)]))
    # What sight checks see of it: boxes inside the plan.
    for hx, z0, z1 in ((beam, -4.6, 5.0), (1.9, -5.8, half), (1.1, -6.9, -5.8)):
        cx, cz = local(x, z, yaw, 0.0, (z0 + z1) / 2)
        SIGHT.append(("turned", cx, cz, hx, (z1 - z0) / 2, yaw, DOCK, TRAWLER))
    # The bulwark, open at the gangways, and what is bolted to the deck.
    for side in (-1, 1):
        cuts = [(a, b) for s, a, b in boats.GAPS if s == side]
        zs = sorted({-7.3, -7.0, -6.5, -5.6, -4.4, 1.0, 4.4, boats.STERN} | {v for c in cuts for v in c})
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
    _on_deck(*boats.HATCH, boats.HATCH_H, sight=False)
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
    hx, hz = local(x, z, yaw, 0.0, 3.38)
    oriented(hx, hz, 1.35, 1.9, yaw, TRAWLER, TRAWLER + 2.6, surface="metal")  # its wheelhouse, aft
