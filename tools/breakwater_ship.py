"""The moored product tanker's accommodation, bridge, funnel and lifesaving
kit (tools/breakwater_models.py `tanker_ship` calls `accommodation`).

After a 15,000 dwt product tanker's aft house: four accommodation tiers
stepped back from the front, each with framed windows, a weathertight door
on each side behind a coaming, an open deck round it with railings, and
inclined ladders down the sides; the wheelhouse on top with raked front
windows under a visor, bridge wings out to the ship's sides behind
bulwarks; the monkey island over it with the radar mast, satellite domes,
whip aerials, the magnetic compass and the horn; the funnel with its
louvres, ladder and band; the freefall lifeboat on its launching ramp over
the stern, the rescue boat under its davit crane on the quay side, and
liferaft canisters in cradles on both sides.

Ship space: x along the ship (bow at +x), y up from the waterline, z
across it (+z faces the quay). The house is seen from 40 to 70 m away, so
what matters is what reads at that range: the stepped tiers and their deck
edges, windows with frames, the boats' orange, the rails' lines.
"""

from __future__ import annotations

import math

from slamcity_models import Model, loft

PI = math.pi
TIER = 2.9


def _pane(b: Model, corners, normal, look="window_dark"):
    b._add({"kind": "pane", "look": look, "corners": corners, "normal": normal}, False)


def _window_x(b: Model, x, zc, y0, w, h, out, frame="window_frame"):
    """A window in a wall facing +x (out = 1) or -x: a pane with a room behind
    and a frame round it."""
    xf = x + out * 0.02
    _pane(b, [(xf, y0, zc - w / 2), (xf, y0, zc + w / 2), (xf, y0 + h, zc + w / 2), (xf, y0 + h, zc - w / 2)],
          (out, 0.0, 0.0))
    t0, t1 = sorted((x, x + out * 0.05))
    for z0, z1, a, c in ((zc - w / 2 - 0.06, zc + w / 2 + 0.06, y0 - 0.06, y0), (zc - w / 2 - 0.06, zc + w / 2 + 0.06,
                         y0 + h, y0 + h + 0.06), (zc - w / 2 - 0.06, zc - w / 2, y0, y0 + h),
                         (zc + w / 2, zc + w / 2 + 0.06, y0, y0 + h)):
        b.box(t0, t1, a, c, z0, z1, frame, detail=True)


def _window_z(b: Model, xc, z, y0, w, h, out, frame="window_frame"):
    """A window in a wall facing +z (out = 1) or -z."""
    zf = z + out * 0.02
    _pane(b, [(xc - w / 2, y0, zf), (xc + w / 2, y0, zf), (xc + w / 2, y0 + h, zf), (xc - w / 2, y0 + h, zf)],
          (0.0, 0.0, out))
    t0, t1 = sorted((z, z + out * 0.05))
    for x0, x1, a, c in ((xc - w / 2 - 0.06, xc + w / 2 + 0.06, y0 - 0.06, y0), (xc - w / 2 - 0.06, xc + w / 2 + 0.06,
                         y0 + h, y0 + h + 0.06), (xc - w / 2 - 0.06, xc - w / 2, y0, y0 + h),
                         (xc + w / 2, xc + w / 2 + 0.06, y0, y0 + h)):
        b.box(x0, x1, a, c, t0, t1, frame, detail=True)


def _rail(b: Model, pts, y, posts=1.5, detail_posts=True):
    """A ship's railing along the polyline pts (on deck at height y): top and
    knee rails, stanchions every `posts` metres."""
    top = [(x, y + 1.0, z) for x, z in pts]
    knee = [(x, y + 0.5, z) for x, z in pts]
    b.tube(top, 0.028, "ship_white", sides=5, detail=False)
    b.tube(knee, 0.02, "ship_white", sides=4, detail=True)
    for (x0, z0), (x1, z1) in zip(pts, pts[1:]):
        ln = math.hypot(x1 - x0, z1 - z0)
        n = max(1, round(ln / posts))
        for k in range(n + 1):
            if k == 0 and (x0, z0) != pts[0]:
                continue
            f = k / n
            x, z = x0 + (x1 - x0) * f, z0 + (z1 - z0) * f
            b.cyl("y", y, y + 1.0, (x, z), 0.022, "ship_white", sides=4, detail=detail_posts)


def _ladder(b: Model, a, e, z, y0, y1):
    """An inclined ship's ladder from (a, y0) to (e, y1) along x at z: two
    stringers, treads, and handrails both sides."""
    n = int((y1 - y0) / 0.24)
    for side in (-0.36, 0.36):
        b.tube([(a, y0, z + side), (e, y1, z + side)], 0.03, "steel_grey", sides=4, detail=False)
        b.tube([(a, y0 + 0.9, z + side), (e, y1 + 0.9, z + side)], 0.02, "ship_white", sides=4, detail=True)
        for f in (0.0, 1.0):
            x, y = a + (e - a) * f, y0 + (y1 - y0) * f
            b.cyl("y", y, y + 0.9, (x, z + side), 0.018, "ship_white", sides=4, detail=True)
    for k in range(1, n):
        f = k / n
        x, y = a + (e - a) * f, y0 + (y1 - y0) * f
        b.box(x - 0.11, x + 0.11, y - 0.025, y, z - 0.34, z + 0.34, "grate", detail=True)


def _sphere(b: Model, c, r, look, levels=1):
    pts = []
    for i in range(3):
        lat = -PI / 2 + PI * (i + 0.5) / 3
        for j in range(6):
            lon = 2 * PI * (j + 0.5 * (i % 2)) / 6
            pts.append((c[0] + math.cos(lat) * math.cos(lon) * r, c[1] + math.sin(lat) * r,
                        c[2] + math.cos(lat) * math.sin(lon) * r))
    pts += [(c[0], c[1] + r, c[2]), (c[0], c[1] - r, c[2])]
    b.smooth_hull(pts, look, levels=levels)


def _liferaft(b: Model, x, y, z, out):
    """A liferaft canister (white GRP, banded) in its cradle, tilted toward
    the ship's side (out = +1 or -1 on z), with its hydrostatic release."""
    rings = []
    for f, k in ((-0.7, 0.55), (-0.62, 0.92), (-0.5, 1.0), (0.5, 1.0), (0.62, 0.92), (0.7, 0.55)):
        rings.append([(x + f, y + 0.4 + math.cos(2 * PI * i / 12) * 0.3 * k,
                       z + math.sin(2 * PI * i / 12) * 0.3 * k) for i in range(12)])
    verts, faces = loft(rings)
    b.smooth(verts, faces, "plastic_white", levels=1)
    for f in (-0.35, 0.0, 0.35):
        b.cyl("x", x + f - 0.02, x + f + 0.02, (y + 0.4, z), 0.305, "trim_black", sides=12, detail=True)
    b.box(x - 0.55, x + 0.55, y, y + 0.12, z - 0.32, z + 0.32, "steel_grey")
    for f in (-0.45, 0.45):
        b.box(x + f - 0.03, x + f + 0.03, y, y + 0.3, z - 0.3, z + 0.3, "steel_grey", detail=True)
    b.box(x - 0.08, x + 0.08, y + 0.05, y + 0.2, z + out * 0.34, z + out * 0.4, "valve_red", detail=True)


def _tier(b: Model, k, xa, front, half, y0, out_doors=True):
    """One accommodation tier: the block, windows front and sides, a door
    each side, the deck over it with railings round its edge."""
    y1 = y0 + TIER
    b.box(xa, front, y0, y1, -half, half, "ship_white")
    # The deck above overhangs the front and sides: an open deck round the
    # tier over it, with its edge and railing.
    b.box(xa - 0.1, front + 0.95, y1 - 0.16, y1, -half - 0.9, half + 0.9, "ship_white")
    b.box(xa - 0.1, front + 0.95, y1 - 0.2, y1 - 0.16, -half - 0.9, half + 0.9, "steel_grey", detail=True)
    _rail(b, [(xa, -half - 0.85), (front + 0.9, -half - 0.85), (front + 0.9, half + 0.85), (xa, half + 0.85)], y1)
    # Windows: a row across the front, rows along the sides (a gap for the
    # door and the ladder).
    n = int((2 * half - 1.2) / 1.65)
    for j in range(n):
        zc = -half + 0.6 + (j + 0.5) * (2 * half - 1.2) / n
        _window_x(b, front, zc, y0 + 1.05, 1.0, 0.95, 1)
    for s in (-1, 1):
        z = s * half
        x = front - 3.0
        while x > xa + 1.5:
            _window_z(b, x, z, y0 + 1.1, 0.9, 0.85, s)
            x -= 2.1
        # The weathertight door near the front: the leaf on its coaming,
        # the frame, dogs, a small window.
        dx = front - 1.4
        zf = z + s * 0.03
        t0, t1 = sorted((z, zf))
        b.box(dx - 0.5, dx + 0.5, y0 + 0.35, y0 + 2.2, t0, t1, "door_steel", detail=False)
        b.box(dx - 0.55, dx + 0.55, y0, y0 + 0.35, *sorted((z, z + s * 0.08)), "ship_white", detail=True)
        for yy in (y0 + 0.7, y0 + 1.9):
            b.box(dx + 0.38, dx + 0.46, yy - 0.03, yy + 0.03, *sorted((zf, zf + s * 0.04)), "steel_dark", detail=True)
        if out_doors:
            _window_z(b, dx, zf, y0 + 1.45, 0.35, 0.45, s, frame="steel_grey")


def accommodation(b: Model, hl: float, hb: float, free: float):
    xa, xb = -hl + 3.0, -hl + 18.0
    halves = []
    for k in range(4):
        y0 = free + k * TIER
        front = xb - k * 0.6
        half = hb - 1.5 - k * 0.3
        halves.append((front, half))
        _tier(b, k, xa, front, half, y0)
        # Ladders up the sides on the open deck to the tier above.
        for s in (-1, 1):
            _ladder(b, xa + 1.2, xa + 4.2, s * (half + 0.45), y0, y0 + TIER)
        # Mushroom vents and a life ring on the front rail.
        for s in (-1, 1):
            b.cyl("y", y0 + TIER, y0 + TIER + 0.6, (front - 1.0, s * (half - 1.2)), 0.12, "ship_white", sides=10,
                  detail=True)
            b.cyl("y", y0 + TIER + 0.6, y0 + TIER + 0.75, (front - 1.0, s * (half - 1.2)), 0.26, "ship_white",
                  sides=12, detail=True)
            ring = [(front + 0.93, y0 + TIER + 0.62 + math.sin(2 * PI * i / 16) * 0.3,
                     s * (half - 0.6) + math.cos(2 * PI * i / 16) * 0.3) for i in range(17)]
            b.tube(ring, 0.05, "boat_orange", sides=6, detail=False)
    # The wheelhouse: raked front windows under a visor, side windows, the
    # wings out to the ship's sides behind bulwarks, the roof.
    yb = free + 4 * TIER
    wf = xb - 2.6  # its front
    wh = hb - 2.6
    b.box(xa + 1.5, wf, yb, yb + TIER, -wh, wh, "ship_white")
    n = 9
    for j in range(n):
        z0 = -wh + 0.4 + j * (2 * wh - 0.8) / n
        z1 = z0 + (2 * wh - 0.8) / n - 0.12
        y0, y1 = yb + 1.0, yb + 2.45
        _pane(b, [(wf + 0.02, y0, z0), (wf + 0.02, y0, z1), (wf + 0.28, y1, z1), (wf + 0.28, y1, z0)],
              (1.0, 0.18, 0.0))
    b.hull([(x, y, z) for z in (-wh - 0.02, wh + 0.02) for x, y in ((wf, yb + 0.95), (wf + 0.06, yb + 0.95),
            (wf, yb + 2.5), (wf + 0.32, yb + 2.5))], "ship_white")
    for j in range(n + 1):
        z = -wh + 0.4 + j * (2 * wh - 0.8) / n - 0.06
        b.hull([(x, y, zz) for zz in (z, z + 0.1) for x, y in ((wf, yb + 0.98), (wf + 0.07, yb + 0.98),
                (wf + 0.26, yb + 2.47), (wf + 0.33, yb + 2.47))], "ship_white")
    b.box(wf - 0.1, wf + 0.95, yb + 2.5, yb + 2.6, -wh - 0.1, wh + 0.1, "ship_white")
    for s in (-1, 1):
        x = wf - 1.6
        while x > xa + 2.5:
            _window_z(b, x, s * wh, yb + 1.1, 1.0, 1.1, s)
            x -= 2.0
        # The wing: its deck, the bulwark round it, windows in the front
        # bulwark, the wing console.
        zi, zo = s * wh, s * (hb - 0.1)
        z0, z1 = sorted((zi, zo))
        b.box(wf - 3.2, wf + 0.4, yb - 0.18, yb, z0, z1, "ship_white")
        b.box(wf + 0.34, wf + 0.4, yb, yb + 1.15, z0, z1, "ship_white")
        b.box(wf - 3.2, wf + 0.4, yb, yb + 1.15, *sorted((zo, zo - s * 0.06)), "ship_white")
        b.box(wf - 3.2, wf + 0.4, yb + 1.15, yb + 1.22, *sorted((zo + s * 0.04, zo - s * 0.1)), "steel_grey",
              detail=True)
        b.box(wf - 0.2, wf + 0.34, yb + 1.15, yb + 1.22, z0, z1, "steel_grey", detail=True)
        b.box(wf - 1.2, wf - 0.4, yb, yb + 1.05, *sorted((zo - s * 0.1, zo - s * 0.7)), "steel_grey", bevel=0.03)
        # Wing roof over its inner half, and a navigation light on its end.
        b.box(wf - 2.0, wf + 0.4, yb + 2.5, yb + 2.6, *sorted((zi, zi + s * 2.5)), "ship_white")
        b.box(wf - 0.3, wf + 0.05, yb + 1.22, yb + 1.45, *sorted((zo - s * 0.05, zo - s * 0.3)),
              "signal_walk" if s > 0 else "signal_red", detail=True)
    # The roof (the monkey island): its railing, the radar mast with its two
    # scanners, satellite domes on pedestals, the compass, the horn, whips.
    yr = yb + TIER
    b.box(xa + 1.3, wf + 0.2, yr - 0.15, yr, -wh - 0.2, wh + 0.2, "ship_white")
    _rail(b, [(xa + 1.4, -wh - 0.1), (wf + 0.1, -wh - 0.1), (wf + 0.1, wh + 0.1), (xa + 1.4, wh + 0.1),
              (xa + 1.4, -wh - 0.1)], yr)
    mx = wf - 2.5
    for dz in (-0.9, 0.9):
        b.tube([(mx - 0.7, yr, dz), (mx, yr + 4.5, 0.0)], 0.09, "ship_white", sides=8, detail=False)
    b.tube([(mx + 0.9, yr, 0.0), (mx, yr + 4.5, 0.0)], 0.09, "ship_white", sides=8, detail=False)
    for y, w in ((yr + 2.2, 2.6), (yr + 4.6, 3.6)):
        b.box(mx - 0.35, mx + 0.35, y, y + 0.14, -0.5, 0.5, "ship_white", detail=False)
        b.box(mx - 0.3, mx + 0.3, y + 0.14, y + 0.3, -0.25, 0.25, "steel_grey", detail=True)
        b.hull([(mx + dx, y + dy, z) for z in (-w / 2, w / 2) for dx, dy in ((-0.06, 0.32), (0.06, 0.32),
                (-0.03, 0.5), (0.03, 0.5))], "trim_black", detail=False)
    b.box(mx - 0.4, mx + 0.4, yr + 4.45, yr + 4.55, -1.2, 1.2, "ship_white", detail=False)
    b.cyl("y", yr + 4.5, yr + 7.0, (mx, 0.0), 0.07, "ship_white", sides=8)
    b.cyl("y", yr + 7.0, yr + 7.25, (mx, 0.0), 0.09, "light_lens", sides=8, detail=True)
    for z in (-0.6, 0.6):
        b.cyl("y", yr + 4.55, yr + 6.3, (mx - 0.3, z), 0.02, "steel_dark", sides=4, detail=True)
    for x, z, r in ((mx - 3.0, -wh + 1.4, 0.55), (mx - 3.0, wh - 1.4, 0.55), (xa + 3.0, -2.0, 0.4)):
        b.cyl("y", yr, yr + 1.0, (x, z), 0.1, "ship_white", sides=8)
        _sphere(b, (x, yr + 1.0 + r * 0.8, z), r, "appliance_white")
    b.cyl("y", yr, yr + 1.3, (wf - 0.6, 0.0), 0.16, "ship_white", sides=12)
    b.cyl("y", yr + 1.3, yr + 1.5, (wf - 0.6, 0.0), 0.22, "trim_black", sides=12)
    for x, z in ((xa + 2.0, wh - 0.4), (xa + 2.4, -wh + 0.4), (wf - 0.4, wh - 0.3), (wf - 0.4, -wh + 0.3)):
        b.cyl("y", yr, yr + 3.5, (x, z), 0.015, "trim_black", sides=4, detail=True)
    b.tube([(wf - 1.6, yr + 0.9, 1.6), (wf - 1.0, yr + 1.0, 1.6)], 0.09, "steel_grey", sides=8, detail=True)
    # The funnel: tapered, the owner's band with an emblem, a black top,
    # exhausts, louvres on its sides, a ladder up its back.
    fx0, fx1 = xa + 0.5, xa + 5.0
    b.hull([(fx0, yb, -1.8), (fx0, yb, 1.8), (fx1, yb, -2.0), (fx1, yb, 2.0),
            (fx0 - 0.6, yb + 6.5, -1.6), (fx0 - 0.6, yb + 6.5, 1.6), (fx1 - 1.2, yb + 6.5, -1.7),
            (fx1 - 1.2, yb + 6.5, 1.7)], "ship_white")
    b.hull([(fx0 - 0.42, yb + 4.2, -1.69), (fx0 - 0.42, yb + 4.2, 1.69), (fx1 - 0.79, yb + 4.2, -1.81),
            (fx1 - 0.79, yb + 4.2, 1.81), (fx0 - 0.5, yb + 5.4, -1.67), (fx0 - 0.5, yb + 5.4, 1.67),
            (fx1 - 0.96, yb + 5.4, -1.77), (fx1 - 0.96, yb + 5.4, 1.77)], "steel_blue")
    b.hull([(fx0 - 0.56, yb + 6.1, -1.62), (fx0 - 0.56, yb + 6.1, 1.62), (fx1 - 1.12, yb + 6.1, -1.71),
            (fx1 - 1.12, yb + 6.1, 1.71), (fx0 - 0.6, yb + 6.55, -1.61), (fx0 - 0.6, yb + 6.55, 1.61),
            (fx1 - 1.2, yb + 6.55, -1.7), (fx1 - 1.2, yb + 6.55, 1.7)], "trim_black")
    for s in (-1, 1):
        zc = s * 1.79
        b.hull([(xx, yy, zc + s * dz) for xx in (fx0 + 1.2, fx0 + 2.4) for yy in (yb + 4.55, yb + 5.05)
                for dz in (0.0, 0.03)], "appliance_white", detail=False)
        for j in range(6):
            y = yb + 1.2 + j * 0.28
            b.hull([(xx, y + dy, s * (1.88 - (y - yb) * 0.03) + s * dz) for xx in (fx0 + 0.8, fx0 + 2.8)
                    for dy, dz in ((0.0, 0.0), (0.12, 0.0), (0.0, 0.05))], "trim_black", detail=True)
    for z in (-0.6, 0.6):
        b.cyl("y", yb + 6.0, yb + 7.4, (fx0 + 1.0, z), 0.22, "steel_dark", sides=12)
        b.cyl("y", yb + 7.4, yb + 7.5, (fx0 + 1.0, z), 0.26, "steel_dark", sides=12, detail=True)
    b.cyl("y", yb + 6.0, yb + 7.0, (fx0 + 1.9, 0.0), 0.1, "steel_dark", sides=8)
    for k in range(20):
        y = yb + 0.4 + k * 0.3
        xl = fx0 - 0.02 - (y - yb) * (0.6 / 6.5) - 0.12
        b.box(xl - 0.02, xl + 0.02, y, y + 0.025, -0.22, 0.22, "steel_grey", detail=True)
    for z in (-0.22, 0.22):
        b.tube([(fx0 - 0.12, yb + 0.3, z), (fx0 - 0.72, yb + 6.4, z)], 0.02, "steel_grey", sides=4, detail=True)
    # The freefall lifeboat on its launching ramp over the stern: the ramp's
    # rails and A-frame, the boat's canopy, windows and hatch.
    for z in (-0.9, 0.9):
        b.tube([(-hl + 0.3, free + 4.9, z), (xa, free + 7.5, z)], 0.07, "steel_grey", sides=6, detail=False)
    b.hull([(-hl + 0.5, free + 5.0, -1.2), (-hl + 0.5, free + 5.0, 1.2), (xa, free + 7.6, -1.2),
            (xa, free + 7.6, 1.2), (-hl + 0.5, free + 4.85, -1.2), (xa, free + 7.45, 1.2)], "steel_grey")
    for z in (-1.4, 1.4):
        b.tube([(xa - 0.5, free + 7.3, z), (xa - 3.5, free + 11.0, z * 0.2)], 0.1, "ship_white", sides=6,
               detail=False)
    b.tube([(xa - 3.5, free + 11.0, -0.3), (xa - 3.5, free + 11.0, 0.3)], 0.1, "ship_white", sides=6)
    rings = []
    for t, w, hgt in ((0.0, 0.05, 0.4), (0.08, 0.55, 0.95), (0.3, 1.0, 1.2), (0.7, 1.0, 1.25), (0.92, 0.8, 1.15),
                      (1.0, 0.45, 0.9)):
        bx = -hl + 0.2 + t * 7.2
        by = free + 5.4 + t * 2.6
        rings.append([(bx, by - hgt * 0.3, -w * 1.25 * 0.2), (bx, by - hgt * 0.3, w * 1.25 * 0.2),
                      (bx, by + hgt * 0.4, w * 1.25), (bx, by + hgt, w * 0.9), (bx, by + hgt, -w * 0.9),
                      (bx, by + hgt * 0.4, -w * 1.25)])
    verts, faces = loft(rings)
    b.smooth(verts, faces, "boat_orange", levels=2)
    for s in (-1, 1):
        for j in range(5):
            t = 0.3 + j * 0.1
            bx, by = -hl + 0.2 + t * 7.2, free + 5.4 + t * 2.6
            b.box(bx - 0.18, bx + 0.18, by + 0.75, by + 0.92, *sorted((s * 1.08, s * 1.16)), "glass_car",
                  detail=True)
    b.cyl("y", free + 5.4 + 0.75 * 2.6 + 1.1, free + 5.4 + 0.75 * 2.6 + 1.35, (-hl + 0.2 + 0.75 * 7.2, 0.0), 0.32,
          "boat_orange", sides=12)
    # The rescue boat on the main deck ahead of the house on the quay side,
    # under its davit crane: an open boat
    # with its orange collar on a cradle, the crane's pedestal and jib.
    zr = hb - 1.7
    rx = xb + 7.2
    rings = []
    for t, w, hgt in ((0.0, 0.1, 0.4), (0.15, 0.75, 0.75), (0.5, 1.0, 0.85), (0.85, 0.95, 0.85), (1.0, 0.85, 0.8)):
        bx = rx - 2.0 + t * 4.2
        rings.append([(bx, free + 1.0, zr - w * 0.35), (bx, free + 1.0, zr + w * 0.35),
                      (bx, free + 1.0 + hgt, zr + w * 0.95), (bx, free + 1.0 + hgt, zr - w * 0.95)])
    verts, faces = loft(rings)
    b.smooth(verts, faces, "boat_orange", levels=2)
    b.box(rx - 1.5, rx + 1.5, free, free + 1.0, zr - 0.5, zr + 0.5, "steel_grey")
    b.cyl("y", free, free + 3.2, (rx + 2.8, zr - 1.2), 0.25, "ship_white", sides=12)
    b.tube([(rx + 2.8, free + 3.1, zr - 1.2), (rx + 0.2, free + 4.4, zr)], 0.16, "ship_white", sides=8,
           detail=False)
    b.tube([(rx + 0.2, free + 4.4, zr), (rx + 0.2, free + 2.0, zr)], 0.012, "cable", sides=3, detail=True)
    # Liferaft canisters in their cradles on both sides of the poop deck.
    for s in (-1, 1):
        for j in range(2):
            _liferaft(b, xa + 10.5 + j * 1.6, free + 2 * TIER, s * (halves[2][1] + 0.5), s)
