"""Breakwater's road tanker (tools/breakwater_models.py imports this module,
which registers `tanker_truck` in slamcity_models.MODELS).

A rigid three-axle (6x2) fuel distribution tanker after the European kind
that delivers to forecourts: a day cab over the engine, an elliptical
aluminium barrel in five compartments, the bottom-loading cabinet behind the
cab, and the ADR kit a dangerous-goods vehicle carries. 10.25 m long and
2.5 m wide; its front faces +z and its origin is the centre of its
footprint on the ground (x is the truck's left: its driver sits on +x).

Proportions follow real trucks of the class: a 2.0 m deep day cab with its
floor over the front axle, a 1.0 m deep windscreen raked about 8 degrees,
315/80 R22.5 tyres (1.07 m across) on ten-stud steel disc wheels, frame rails
86 cm apart, a D-section fuel tank on the driver's side, air tanks, battery
box and AdBlue tank on the other, air bags on the rear axles, a front
underrun bar, side guards, rear underrun with ECE 70 marker plates, and red
contour tape along the barrel.

Built from the Model API's parts: lofted cages smoothed by subdivision for
the cab, bumper, tyres, tanks and barrel; bevelled boxes and tubes for the
rest. The glass is real glass (transparent), so the dash, wheel, seats and
headrests show through it.
"""

from __future__ import annotations

import math

from slamcity_models import Model, loft, model

PI = math.pi

HW = 1.245  # cab half-width (2.49 m)
CAB_Z0, CAB_ZF = 2.72, 4.98  # the cab's back and its front face
CAB_BOT, BELT, SCREEN_TOP, ROOF = 1.12, 1.98, 2.93, 3.2
RAKE = 0.15  # the windscreen's top sits this far behind its foot
WHEEL_R = 0.535
FRONT_AXLE, REAR_AXLES = 3.85, (-2.8, -4.05)


def _arc(cx, cz, r, a0, a1, n):
    return [(cx + math.cos(a0 + (a1 - a0) * i / n) * r, cz + math.sin(a0 + (a1 - a0) * i / n) * r)
            for i in range(n + 1)]


def _plan(y, hw, z0, z1, rf, rb, n=4, bulge=0.0):
    """A horizontal ring at height y: a rounded rectangle from z0 (back) to z1
    (front), half-width hw, front corners of radius rf and back corners rb,
    the front face bowed forward by `bulge` at the middle. Always the same
    number of points, in the same order (for loft)."""
    pts = []
    # Front: from the right front corner (-x) to the left (+x), bowed.
    for i in range(5):
        x = -hw + rf + (2 * hw - 2 * rf) * i / 4
        pts.append((x, z1 + bulge * (1 - (x / (hw - rf + 1e-6)) ** 2)))
    pts += _arc(hw - rf, z1 - rf, rf, PI / 2, 0.0, n)[1:]
    pts += [(hw, z1 - rf - (z1 - rf - z0 - rb) * t) for t in (0.33, 0.66)]
    pts += _arc(hw - rb, z0 + rb, rb, 0.0, -PI / 2, n)
    pts += [(hw - rb - (2 * hw - 2 * rb) * t, z0) for t in (0.5,)]
    pts += _arc(-hw + rb, z0 + rb, rb, -PI / 2, -PI, n)
    pts += [(-hw, z0 + rb + (z1 - rf - z0 - rb) * t) for t in (0.33, 0.66)]
    pts += _arc(-hw + rf, z1 - rf, rf, PI, PI / 2, n)[:-1]
    return [(x, y, z) for x, z in pts]


def _quad_hull(b: Model, corners, thick, look, detail=False, normal=None):
    """A thin slab through four corners (a pane, a panel), `thick` deep along
    `normal` (default: the corners' own normal, both ways)."""
    if normal is None:
        a, c, d = corners[0], corners[1], corners[3]
        u = [c[i] - a[i] for i in range(3)]
        v = [d[i] - a[i] for i in range(3)]
        n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
        ln = math.sqrt(sum(k * k for k in n)) or 1.0
        normal = tuple(k / ln for k in n)
    pts = [tuple(p[i] + normal[i] * off for i in range(3)) for p in corners for off in (-thick / 2, thick / 2)]
    b.hull(pts, look, detail)


def _ring_yz(x, cy, cz, r, n):
    return [(x, cy + math.cos(2 * PI * i / n) * r, cz + math.sin(2 * PI * i / n) * r) for i in range(n)]


def wheel(b: Model, x, z, w, dual=False, front=False):
    """A 315/80 R22.5 tyre on a ten-stud steel disc wheel, axle across x,
    centred at (x, WHEEL_R, z): a lathed tyre with a rounded shoulder and
    tread blocks, the disc with its hand holes, the nut ring, and the hub (a
    cap on the steered axle, the axle's end on the driven ones). `dual` adds
    the inner tyre."""
    r = WHEEL_R
    out = 1 if x > 0 else -1
    y = r
    coarse = getattr(b, "coarse", False)
    for k in range(2 if dual else 1):
        xc = x - out * k * (w + 0.025)
        if coarse:
            b.cyl("x", xc - w / 2, xc + w / 2, (y, z), r, "rubber", sides=20)
            continue
        # The tyre's section, outside to in: bead, sidewall bulge, shoulder
        # and crown, and the same back again.
        # The beads sit 6 cm inside the sidewalls, so the loft's end caps
        # hide behind the wheel's disc.
        prof = [(-0.5 + 0.06 / w, 0.6), (-0.5, 0.7), (-0.47, 0.88), (-0.4, 0.985), (0.4, 0.985), (0.47, 0.88),
                (0.5, 0.7), (0.5 - 0.06 / w, 0.6)]
        # 28 sides, not subdivided: the profile's eight rings round the
        # shoulder (a smoothed cage cost three times the triangles, and every
        # tyre is drawn again into the sun's shadow).
        rings = [_ring_yz(xc + f * w, y, z, r * k_, 28) for f, k_ in prof]
        verts, faces = loft(rings)
        b.smooth(verts, faces, "rubber", levels=0)
        # Tread: low blocks across the crown in two staggered rows.
        for i in range(18):
            t = 2 * PI * (i + 0.5) / 18
            for side, st in ((-1, 0.0), (1, PI / 18)):
                tt = t + st
                ny, nz = math.cos(tt), math.sin(tt)
                x0, x1 = xc + side * 0.012, xc + side * (w * 0.4)
                pts = []
                for xx in (x0, x1):
                    for dt in (-0.075, 0.075):
                        for h in (-0.006, 0.006):
                            pts.append((xx, y + ny * (r * 0.985 + h) - nz * dt, z + nz * (r * 0.985 + h) + ny * dt))
                b.hull(pts, "rubber", detail=True)
    face = x + out * w / 2
    # The disc: a dished face set into the tyre, its rim lip, hand holes.
    b.cyl("x", *sorted((face - out * 0.09, face - out * 0.03)), (y, z), r * 0.64, "steel_grey", sides=24,
          detail=False)
    b.cyl("x", *sorted((face - out * 0.035, face - out * 0.015)), (y, z), r * 0.61, "steel_grey", sides=24,
          detail=True, cap=False)
    b.cyl("x", *sorted((face - out * 0.06, face - out * 0.045)), (y, z), r * 0.42, "steel_grey", sides=20,
          detail=True)
    for i in range(10):
        t = 2 * PI * (i + 0.5) / 10
        cy_, cz_ = y + math.cos(t) * r * 0.5, z + math.sin(t) * r * 0.5
        b.cyl("x", *sorted((face - out * 0.031, face - out * 0.027)), (cy_, cz_), 0.03, "trim_black", sides=6,
              detail=True)
    # Nuts on their studs round the hub, and the hub itself.
    for i in range(10):
        t = 2 * PI * i / 10
        b.cyl("x", *sorted((face - out * 0.045, face - out * 0.02)), (y + math.cos(t) * 0.1425, z + math.sin(t) * 0.1425),
              0.016, "steel_galv", sides=6, detail=True)
    if front:
        b.cyl("x", *sorted((face - out * 0.045, face + out * 0.01)), (y, z), 0.1, "steel_galv", sides=14,
              detail=True)
        b.cyl("x", *sorted((face + out * 0.01, face + out * 0.02)), (y, z), 0.07, "steel_galv", sides=12,
              detail=True)
    else:
        b.cyl("x", *sorted((face - out * 0.045, face + out * 0.05)), (y, z), 0.085, "steel_dark", sides=12,
              detail=True)
        b.cyl("x", *sorted((face + out * 0.05, face + out * 0.065)), (y, z), 0.105, "steel_dark", sides=12,
              detail=True)
    # The valve stem.
    b.cyl("x", *sorted((face - out * 0.06, face - out * 0.02)), (y + r * 0.56, z), 0.006, "chrome", sides=4,
          detail=True)


def _interior(b: Model, zs0, zs1):
    """The cab's inside, seen through its glass: the dash and its binnacle,
    the wheel on its column, two seats with headrests, the back wall's trim,
    the roof lining and the sun visors."""
    z0 = CAB_Z0
    b.box(-HW + 0.1, HW - 0.1, BELT - 0.05, BELT + 0.16, zs0 - 0.6, zs0 - 0.05, "cab_trim", bevel=0.03)
    b.box(0.25, HW - 0.15, BELT + 0.16, BELT + 0.24, zs0 - 0.55, zs0 - 0.25, "cab_trim", bevel=0.02)
    drv = 0.62
    wheel_c = (drv, BELT + 0.32, zs0 - 0.72)
    rim = []
    for i in range(17):
        t = 2 * PI * i / 16
        rim.append((drv + math.cos(t) * 0.24, wheel_c[1] + math.sin(t) * 0.24 * 0.9, wheel_c[2] + math.sin(t) * 0.1))
    b.tube(rim, 0.018, "trim_black", sides=6)
    b.tube([wheel_c, (drv, BELT + 0.1, zs0 - 0.45)], 0.04, "trim_black", sides=8)
    for sx in (drv, -drv):
        zb_ = z0 + 0.45
        b.smooth_hull([(sx + dx, y, zb_ + dz) for dx in (-0.25, 0.25) for y, dz in ((BELT - 0.05, 0.05),
                       (BELT + 0.6, -0.04), (BELT + 0.62, 0.05))] + [(sx, BELT + 0.3, zb_ + 0.12)], "seat_cab",
                      levels=1)
        b.smooth_hull([(sx + dx, y, zb_ + dz) for dx in (-0.14, 0.14) for y, dz in ((BELT + 0.68, -0.06),
                       (BELT + 0.86, -0.07), (BELT + 0.7, 0.04), (BELT + 0.85, 0.03))], "seat_cab", levels=1)
        b.box(sx - 0.25, sx + 0.25, BELT - 0.05, BELT + 0.06, zb_ + 0.05, zb_ + 0.55, "seat_cab", bevel=0.03)
    b.box(-HW + 0.1, HW - 0.1, BELT - 0.01, SCREEN_TOP, z0 + 0.06, z0 + 0.1, "cab_trim")
    b.box(-HW + 0.12, HW - 0.12, SCREEN_TOP - 0.03, SCREEN_TOP + 0.01, z0 + 0.06, zs1 - 0.05, "cab_lining")
    for sx in (drv, -drv):
        b.box(sx - 0.3, sx + 0.3, SCREEN_TOP - 0.08, SCREEN_TOP - 0.03, zs1 - 0.32, zs1 - 0.06, "cab_trim")


def _cab(b: Model, paint):
    """The day cab: a lower body lofted in horizontal rings (rounded front
    corners, the grille's face bowed forward), the glasshouse on it (A-pillars,
    rear quarters, roof, glass), the interior seen through the glass, the
    grille, the bumper with its lamps, the steps, the wheel arches, mirrors,
    visor, and the roof kit."""
    z0, zf = CAB_Z0, CAB_ZF
    glass = "glass_car" if getattr(b, "coarse", False) else "glass_cab"
    # Lower body, from the cab's bottom edge to the belt line.
    rings = [_plan(CAB_BOT, HW - 0.03, z0 + 0.02, zf - 0.03, 0.2, 0.06),
             _plan(CAB_BOT + 0.04, HW, z0, zf, 0.22, 0.07, bulge=0.02),
             _plan(1.55, HW, z0, zf, 0.22, 0.07, bulge=0.03),
             _plan(BELT - 0.04, HW, z0, zf - 0.01, 0.22, 0.07, bulge=0.02),
             _plan(BELT, HW - 0.01, z0, zf - 0.02, 0.21, 0.07, bulge=0.015)]
    verts, faces = loft(rings)
    b.smooth(verts, faces, paint, levels=1)
    # The glasshouse: the windscreen's foot is at the belt just inside the
    # front face; its head RAKE further back. Pillars and the rear quarters
    # in the paint; the roof a lofted cap.
    zs0, zs1 = zf - 0.04, zf - 0.04 - RAKE  # the screen's foot and head (z)
    def screen_z(y):
        return zs0 + (zs1 - zs0) * (y - BELT) / (SCREEN_TOP - BELT)
    # A-pillars: the front corners, following the rake.
    for s in (-1, 1):
        pts = []
        for y in (BELT, SCREEN_TOP + 0.02):
            zc = screen_z(y)
            for dx, dz in ((0.14, -0.02), (0.06, -0.06), (0.005, -0.16), (0.005, -0.3), (0.09, -0.3), (0.16, -0.08)):
                pts.append((s * (HW - dx), y, zc + dz))
        b.hull(pts, paint)
    # Rear quarters (behind the doors' glass) and the back wall.
    zq = z0 + 0.32
    for s in (-1, 1):
        b.box(*sorted((s * (HW - 0.01), s * (HW - 0.09))), BELT - 0.01, SCREEN_TOP + 0.02, z0 + 0.04, zq, paint,
              bevel=0.02)
    b.box(-HW + 0.06, HW - 0.06, BELT - 0.01, SCREEN_TOP + 0.02, z0, z0 + 0.06, paint)
    # Door frames over the glass: the top rail runs under the roof.
    for s in (-1, 1):
        b.box(*sorted((s * (HW - 0.012), s * (HW - 0.06))), SCREEN_TOP - 0.05, SCREEN_TOP + 0.02, zq,
              screen_z(SCREEN_TOP) - 0.12, paint)
    # The roof: a shallow dome, its front edge over the screen's head.
    rf = [_plan(SCREEN_TOP + 0.01, HW - 0.01, z0, zs1 + 0.02, 0.2, 0.07),
          _plan(SCREEN_TOP + 0.08, HW - 0.02, z0 + 0.01, zs1 + 0.01, 0.2, 0.07),
          _plan(ROOF - 0.05, HW - 0.07, z0 + 0.05, zs1 - 0.05, 0.18, 0.06),
          _plan(ROOF, HW - 0.2, z0 + 0.16, zs1 - 0.18, 0.12, 0.05)]
    verts, faces = loft(rf)
    b.smooth(verts, faces, paint, levels=1)
    # Glass. The windscreen: one curved pane in a black gasket.
    xs = [-HW + 0.1 + (2 * HW - 0.2) * i / 6 for i in range(7)]
    wrap = lambda x: -0.05 * (x / (HW - 0.1)) ** 2  # noqa: E731 (its corners wrap back)
    for look, inset, proud, thick in (("trim_black", 0.0, 0.0, 0.02), (glass, 0.05, 0.01, 0.008)):
        pts = []
        for x in xs:
            xx = x * (1 - inset / HW * 1.2)
            for y in (BELT + 0.02 + inset, SCREEN_TOP - 0.02 - inset):
                for off in (-thick / 2, thick / 2):
                    pts.append((xx, y, screen_z(y) + wrap(xx) + proud + off))
        b.hull(pts, look)
    # Door glass in a black gasket, its front edge following the A-pillar.
    for s in (-1, 1):
        for look, x, inset, thick in (("trim_black", s * (HW - 0.03), 0.0, 0.012),
                                      (glass, s * (HW - 0.022), 0.025, 0.006)):
            y0, y1 = BELT + 0.005 + inset, SCREEN_TOP - 0.05 - inset
            za = zq + inset
            _quad_hull(b, [(x, y0, za), (x, y0, screen_z(y0) - 0.29 - inset), (x, y1, screen_z(y1) - 0.29 - inset),
                           (x, y1, za)], thick, look, normal=(1.0, 0.0, 0.0))
    # The interior, as seen through the glass: dash, wheel, seats with
    # headrests, the back wall's grey trim, the roof lining, visors. (Not on
    # the far lorry park's trucks: their glass is opaque.)
    if not getattr(b, "coarse", False):
        _interior(b, zs0, zs1)
    # The grille: a black field with three bars across and the badge plate.
    b.box(-0.86, 0.86, 1.2, 1.88, zf - 0.05, zf + 0.022, "trim_black", bevel=0.015)
    for k, y in enumerate((1.33, 1.5, 1.67)):
        b.box(-0.82, 0.82, y - 0.035, y + 0.035, zf + 0.02, zf + 0.045, "cab_bar", bevel=0.01)
    b.box(-0.82, 0.82, 1.79, 1.83, zf + 0.022, zf + 0.04, "chrome", detail=True)
    b.box(-0.16, 0.16, 1.62, 1.72, zf + 0.045, zf + 0.055, "chrome", bevel=0.01)
    # The bumper: a moulding round the front corners, from the cab's foot down.
    brings = [_plan(y, HW - 0.005 + d, zf - 0.42, zf + 0.13 + d, 0.3, 0.02, bulge=0.02) for y, d in
              ((0.6, -0.03), (0.64, 0.0), (1.08, 0.0), (1.12, -0.02))]
    verts, faces = loft(brings)
    b.smooth(verts, faces, "bumper_grey", levels=1)
    bf = zf + 0.15  # the bumper's face
    # Headlamps in the bumper's corners: a black recess, the reflector, two
    # projector lenses, a DRL strip, and the indicator outboard.
    for s in (-1, 1):
        xc = s * (HW - 0.42)
        b.box(xc - 0.27, xc + 0.27, 0.86, 1.08, bf - 0.04, bf + 0.004, "trim_black", bevel=0.01)
        b.box(xc - 0.25, xc + 0.25, 0.88, 1.06, bf - 0.03, bf - 0.01, "chrome")
        for dx in (-0.1, 0.07):
            b.cyl("z", bf - 0.02, bf + 0.0, (xc + s * dx, 0.97), 0.052, "light_lens", sides=14, detail=True)
            b.cyl("z", bf - 0.025, bf - 0.015, (xc + s * dx, 0.97), 0.035, "trim_black", sides=12, detail=True)
        b.box(xc - 0.22, xc + 0.22, 1.035, 1.05, bf - 0.012, bf + 0.002, "lamp_day")
        b.box(xc + s * 0.17, xc + s * 0.25, 0.9, 1.0, bf - 0.012, bf + 0.004, "lens_amber", detail=True)
        # Fog lamp, the corner step, and the tow-eye cover.
        b.cyl("z", bf - 0.03, bf + 0.002, (xc + s * 0.05, 0.72), 0.06, "trim_black", sides=12)
        b.cyl("z", bf - 0.01, bf + 0.004, (xc + s * 0.05, 0.72), 0.045, "light_lens", sides=12, detail=True)
        b.box(s * (HW - 0.2) - 0.12, s * (HW - 0.2) + 0.12, 0.6, 0.66, bf - 0.25, bf - 0.03, "tread_plate",
              detail=True)
    # The lower intake, the number plate, the underrun bar below.
    b.box(-0.55, 0.55, 0.72, 0.82, bf - 0.03, bf + 0.003, "trim_black", bevel=0.01)
    for k in range(3):
        b.box(-0.53, 0.53, 0.735 + k * 0.03, 0.745 + k * 0.03, bf - 0.02, bf + 0.004, "bumper_grey", detail=True)
    b.box(-0.26, 0.26, 0.86, 0.97, bf + 0.002, bf + 0.01, "plate", detail=True)
    b.text("BW 4417", 0.0, 0.885, bf + 0.01, 0.0, 0.075, "trim_black", depth=0.002)
    b.box(-HW + 0.1, HW - 0.1, 0.38, 0.5, zf - 0.02, zf + 0.1, "steel_dark", bevel=0.02)
    for s in (-1, 1):
        b.box(s * 0.43 - 0.05, s * 0.43 + 0.05, 0.45, 0.72, zf - 0.25, zf, "steel_dark")
    # The cab's sides: wheel arches, the steps behind them, door shut lines,
    # handles, grab rails, side repeaters.
    for s in (-1, 1):
        x = s * HW
        # The arch: a black moulding over the front wheel, open below.
        arch = []
        for i in range(9):
            a = PI * (0.05 + 0.9 * i / 8)
            for rr in (WHEEL_R + 0.06, WHEEL_R + 0.12):
                for xx in (x - s * 0.02, x - s * 0.5):
                    arch.append((xx, WHEEL_R + math.sin(a) * rr, FRONT_AXLE + math.cos(a) * rr))
        for i in range(8):
            seg = arch[i * 4:i * 4 + 8]
            b.hull(seg, "trim_black")
        # Skirt panels ahead of and behind the arch, down to the step line.
        b.box(*sorted((x, x - s * 0.06)), 0.62, CAB_BOT + 0.02, FRONT_AXLE + WHEEL_R + 0.12, zf - 0.38, paint,
              bevel=0.02)
        b.box(*sorted((x, x - s * 0.06)), 0.95, CAB_BOT + 0.02, z0 + 0.02, FRONT_AXLE - WHEEL_R - 0.12, paint,
              bevel=0.02)
        # The stepwell behind the arch: two treads in a black recess.
        zs_a, zs_b = z0 + 0.06, FRONT_AXLE - WHEEL_R - 0.14
        b.box(*sorted((x - s * 0.02, x - s * 0.34)), 0.42, 0.95, zs_a, zs_b, "trim_black")
        for y in (0.45, 0.72):
            b.box(*sorted((x + s * 0.005, x - s * 0.3)), y - 0.03, y, zs_a + 0.03, zs_b - 0.03, "tread_plate",
                  bevel=0.005)
        # Door: the shut lines, the handle in its recess, the lock.
        zd0, zd1 = z0 + 0.36, zs0 - 0.34
        xo = x + s * 0.002
        for zz in (zd0, zd1):
            b.box(xo - 0.003, xo + 0.003, 0.95, SCREEN_TOP - 0.02, zz - 0.004, zz + 0.004, "trim_black",
                  detail=True)
        b.box(xo - 0.003, xo + 0.003, 0.95, 0.958, zd0, zd1, "trim_black", detail=True)
        b.box(*sorted((xo, xo - s * 0.01)), 1.68, 1.76, zd0 + 0.08, zd0 + 0.3, "trim_black", detail=True)
        b.box(*sorted((xo, xo + s * 0.014)), 1.7, 1.735, zd0 + 0.1, zd0 + 0.28, "cab_bar", detail=True)
        # A grab rail up the cab's back corner, and the side repeater.
        b.tube([(x + s * 0.04, 1.1, z0 + 0.15), (x + s * 0.06, 1.15, z0 + 0.18), (x + s * 0.06, 2.35, z0 + 0.18),
                (x + s * 0.04, 2.4, z0 + 0.15)], 0.016, "cab_bar", sides=6, detail=False)
        b.box(*sorted((xo, xo + s * 0.015)), 1.4, 1.46, zf - 0.55, zf - 0.47, "lens_amber", detail=True)
        # Mirrors on a two-arm bracket off the A-pillar: the main mirror and
        # the wide-angle one under it; the kerb mirror over the passenger
        # door and the front mirror over the passenger's screen.
        mx, mz = s * (HW + 0.3), zf - 0.32
        b.tube([(s * (HW - 0.02), 2.55, zf - 0.2), (s * (HW + 0.18), 2.62, zf - 0.28), (mx, 2.55, mz)], 0.017,
               "trim_black", sides=6, detail=False)
        b.tube([(s * (HW - 0.02), 2.02, zf - 0.22), (s * (HW + 0.2), 1.98, zf - 0.3), (mx, 1.95, mz)], 0.017,
               "trim_black", sides=6, detail=False)
        b.box(mx - 0.11, mx + 0.11, 2.07, 2.55, mz - 0.05, mz + 0.06, "trim_black", bevel=0.025)
        b.box(mx - 0.095, mx + 0.095, 2.09, 2.53, mz - 0.058, mz - 0.05, "mirror_glass", detail=True)
        b.box(mx - 0.1, mx + 0.1, 1.75, 1.96, mz - 0.04, mz + 0.06, "trim_black", bevel=0.02)
        b.box(mx - 0.085, mx + 0.085, 1.765, 1.945, mz - 0.048, mz - 0.04, "mirror_glass", detail=True)
    pas = -1  # the passenger's side
    b.tube([(pas * (HW - 0.1), SCREEN_TOP + 0.02, zf - 0.6), (pas * (HW + 0.12), SCREEN_TOP + 0.1, zf - 0.52)], 0.015,
           "trim_black", sides=5)
    b.box(pas * (HW + 0.12) - 0.08, pas * (HW + 0.12) + 0.08, SCREEN_TOP - 0.05, SCREEN_TOP + 0.1, zf - 0.6, zf - 0.48,
          "trim_black", bevel=0.02)
    b.tube([(pas * 0.7, ROOF - 0.02, zs1 - 0.1), (pas * 0.7, ROOF + 0.05, zs1 + 0.12)], 0.015, "trim_black",
           sides=5)
    b.box(pas * 0.7 - 0.1, pas * 0.7 + 0.1, SCREEN_TOP - 0.02, ROOF + 0.06, zs1 + 0.1, zs1 + 0.2, "trim_black",
          bevel=0.02)
    # The visor over the screen with five marker lamps, the wipers parked
    # along the foot of the screen.
    vz0, vz1 = zs1 - 0.12, zs1 + 0.16
    b.hull([(x, y, z) for x in (-HW + 0.06, HW - 0.06) for y, z in ((ROOF - 0.03, vz0), (ROOF + 0.01, vz0),
            (ROOF - 0.08, vz1), (ROOF - 0.05, vz1))], paint)
    for k in range(5):
        x = -0.6 + k * 0.3
        b.box(x - 0.04, x + 0.04, ROOF - 0.1, ROOF - 0.075, vz1 - 0.06, vz1 - 0.02, "lens_amber", detail=True)
    for x in (-0.62, 0.3):
        b.tube([(x, BELT + 0.05, screen_z(BELT + 0.05) + 0.03), (x + 0.68, BELT + 0.1, screen_z(BELT + 0.1) + 0.03)],
               0.011, "trim_black", sides=4)
    # The roof: a beacon bar with two amber beacons, air horns, an aerial.
    rz = z0 + 0.45
    b.box(-0.6, 0.6, ROOF - 0.04, ROOF + 0.05, rz - 0.08, rz + 0.08, "trim_black", bevel=0.015)
    for x in (-0.5, 0.5):
        b.cyl("y", ROOF + 0.05, ROOF + 0.09, (x, rz), 0.085, "trim_black", sides=12)
        b.cyl("y", ROOF + 0.09, ROOF + 0.22, (x, rz), 0.075, "lens_amber", sides=12)
        b.cyl("y", ROOF + 0.22, ROOF + 0.235, (x, rz), 0.07, "trim_black", sides=12, detail=True)
    for x, ln in ((-0.18, 0.34), (-0.06, 0.26)):
        b.tube([(x, ROOF - 0.02, rz + 0.25), (x, ROOF + 0.06, rz + 0.3), (x, ROOF + 0.06, rz + 0.3 + ln)], 0.02,
               "chrome", sides=8)
        b.cyl("z", rz + 0.3 + ln, rz + 0.33 + ln, (x, ROOF + 0.06), 0.045, "chrome", sides=10, detail=True)
    b.cyl("y", ROOF - 0.02, ROOF + 0.55, (0.35, z0 + 0.2), 0.006, "trim_black", sides=4)
    # The air intake up the back of the cab on the passenger's side.
    b.box(pas * (HW - 0.25) - 0.13, pas * (HW - 0.25) + 0.13, 1.1, ROOF - 0.25, z0 - 0.2, z0 - 0.02, "trim_black",
          bevel=0.03)
    b.box(pas * (HW - 0.25) - 0.15, pas * (HW - 0.25) + 0.15, ROOF - 0.25, ROOF - 0.1, z0 - 0.24, z0, "trim_black",
          bevel=0.03)


def _chassis(b: Model):
    """Frame rails, the front axle on its leaf springs, the propshaft, the
    drive and tag axles on air bags, the fuel tank, AdBlue tank, battery box,
    air tanks, the silencer and tailpipe, side guards and mudguards. Far off
    (`coarse`), only what shows past 40 m: rails, axles, tanks as blocks."""
    coarse = getattr(b, "coarse", False)
    for s in (-1, 1):
        x = s * 0.43
        # C-section rails: the web and its flanges, open to the inside.
        b.box(x - 0.006, x + 0.006, 0.72, 1.0, -4.98, 4.72, "steel_dark")
        for y in (0.72, 0.988):
            b.box(*sorted((x, x - s * 0.08)), y, y + 0.012, -4.98, 4.72, "steel_dark")
    for z in (-4.6, -3.45, -2.2, -1.0, 0.4, 1.6, 2.9):
        b.box(-0.42, 0.42, 0.76, 0.96, z - 0.04, z + 0.04, "steel_dark", detail=True)
    if coarse:
        b.box(-0.95, 0.95, WHEEL_R - 0.06, WHEEL_R + 0.06, FRONT_AXLE - 0.05, FRONT_AXLE + 0.05, "steel_dark")
        for z in REAR_AXLES:
            b.box(-0.95, 0.95, WHEEL_R - 0.07, WHEEL_R + 0.07, z - 0.07, z + 0.07, "steel_dark")
        b.box(HW - 0.66, HW - 0.04, 0.52, 1.12, 1.35, 2.45, "alu_brushed")
        b.box(-HW + 0.04, -HW + 0.54, 0.55, 1.1, 1.05, 2.4, "trim_black")
        for s in (-1, 1):
            zm0, zm1 = REAR_AXLES[1] - WHEEL_R - 0.15, REAR_AXLES[0] + WHEEL_R + 0.15
            b.box(*sorted((s * (HW + 0.02), s * (HW - 0.62))), 1.12, 1.16, zm0, zm1, "trim_black")
            b.box(*sorted((s * (HW - 0.02), s * (HW - 0.58))), 0.22, 0.9, zm0 - 0.012, zm0 + 0.012, "rubber")
            b.box(*sorted((s * (HW - 0.05), s * (HW - 0.09))), 0.45, 0.9, -2.25, -1.62, "alu_brushed")
        return
    # The engine's sump and gearbox under the cab, and the propshaft aft.
    b.box(-0.38, 0.38, 0.62, 1.05, 3.2, 4.65, "steel_dark", bevel=0.05)
    b.box(-0.26, 0.26, 0.6, 0.95, 2.3, 3.2, "steel_dark", bevel=0.05)
    b.tube([(0.0, 0.66, 2.3), (0.0, 0.6, -2.55)], 0.055, "steel_grey", sides=10, detail=False)
    for z in (2.25, -0.2, -2.55):
        b.cyl("z", z - 0.05, z + 0.05, (0.0, 0.64), 0.085, "steel_dark", sides=10, detail=True)
    # Front axle: the beam, the leaf springs, the steering arm and drag link.
    b.box(-0.95, 0.95, WHEEL_R - 0.06, WHEEL_R + 0.06, FRONT_AXLE - 0.05, FRONT_AXLE + 0.05, "steel_dark",
          bevel=0.015)
    for s in (-1, 1):
        x = s * 0.43
        for k in range(3):
            y = WHEEL_R + 0.08 + k * 0.022
            pts = [(x, y + 0.05 * ((zz - FRONT_AXLE) / 0.75) ** 2 - k * 0.004, zz) for zz in
                   (FRONT_AXLE - 0.75 + 0.04 * k, FRONT_AXLE - 0.35, FRONT_AXLE, FRONT_AXLE + 0.35,
                    FRONT_AXLE + 0.75 - 0.04 * k)]
            for p0, p1 in zip(pts, pts[1:]):
                hull = []
                for xx in (x - 0.045, x + 0.045):
                    for py, pz in ((p0[1], p0[2]), (p1[1], p1[2])):
                        hull += [(xx, py, pz), (xx, py + 0.018, pz)]
                b.hull(hull, "steel_dark")
        b.cyl("y", WHEEL_R + 0.06, 0.95, (x, FRONT_AXLE + 0.25), 0.03, "steel_grey", sides=8, detail=True)
    b.tube([(0.85, WHEEL_R + 0.12, FRONT_AXLE - 0.15), (0.5, 0.85, 3.25)], 0.025, "steel_dark", sides=6)
    # Rear axles: the drive axle's housing and the tag axle's beam, each on
    # trailing arms with air bags and dampers.
    for z in REAR_AXLES:
        b.cyl("x", -0.95, 0.95, (WHEEL_R, z), 0.075, "steel_dark", sides=12)
        if z == REAR_AXLES[0]:
            b.smooth_hull([(dx, WHEEL_R + dy, z + dz) for dx in (-0.22, 0.22) for dy in (-0.22, 0.2)
                           for dz in (-0.2, 0.22)], "steel_dark", levels=1)
        for s in (-1, 1):
            x = s * 0.43
            b.box(x - 0.05, x + 0.05, WHEEL_R - 0.08, WHEEL_R + 0.02, z - 0.55, z + 0.25, "steel_dark", bevel=0.01)
            b.cyl("y", WHEEL_R + 0.02, 0.72, (x, z - 0.38), 0.14, "rubber", sides=14)
            b.cyl("y", WHEEL_R - 0.0, WHEEL_R + 0.03, (x, z - 0.38), 0.15, "steel_dark", sides=14, detail=True)
            b.tube([(x + s * 0.02, WHEEL_R + 0.02, z + 0.18), (x + s * 0.02, 0.9, z + 0.32)], 0.028, "steel_galv",
                   sides=6, detail=True)
    # The fuel tank on the driver's side (+x): an aluminium D-section on
    # straps, the filler neck and cap, the breather.
    fx, fz0, fz1 = HW - 0.33, 1.35, 2.45
    rings = []
    for zz in (fz0, fz0 + 0.04, fz1 - 0.04, fz1):
        k = 0.96 if zz in (fz0, fz1) else 1.0
        sec = [(0.0, -0.3), (0.2, -0.3), (0.3, -0.2), (0.33, 0.0), (0.3, 0.2), (0.2, 0.3), (0.0, 0.3), (-0.02, 0.0)]
        rings.append([(fx - 0.15 + dx * k, 0.82 + dy * k, zz) for dx, dy in sec])
    verts, faces = loft(rings)
    b.smooth(verts, faces, "alu_brushed", levels=1)
    for zz in (fz0 + 0.2, fz1 - 0.2):
        strap = [(fx - 0.15 + 0.35 * math.sin(t), 0.82 + 0.33 * math.cos(t), zz) for t in
                 [PI * i / 8 for i in range(9)]]
        b.tube(strap, 0.012, "steel_dark", sides=4, detail=True)
        b.box(0.43, fx - 0.15, 0.78, 0.86, zz - 0.03, zz + 0.03, "steel_dark")
    b.cyl("y", 1.05, 1.16, (fx + 0.05, fz1 - 0.3), 0.05, "alu_brushed", sides=10)
    b.cyl("y", 1.16, 1.2, (fx + 0.05, fz1 - 0.3), 0.065, "trim_black", sides=12, detail=True)
    # The passenger's side: the AdBlue tank, the battery box, two air tanks.
    ax = -(HW - 0.32)
    b.box(ax - 0.2, ax + 0.2, 0.55, 1.1, 1.85, 2.4, "plastic_white", bevel=0.05)
    b.cyl("y", 1.1, 1.16, (ax + 0.05, 2.25), 0.06, "cap_blue", sides=10)
    b.box(ax - 0.22, ax + 0.2, 0.55, 1.05, 1.05, 1.75, "trim_black", bevel=0.03)
    b.box(ax - 0.23, ax + 0.21, 1.03, 1.08, 1.03, 1.77, "trim_black", bevel=0.01)
    for z in (0.05, -0.9):
        b.cyl("z", z - 0.38, z + 0.38, (-0.72, 0.82), 0.13, "steel_grey", sides=14)
        for dz in (-0.38, 0.38):
            b.smooth_hull([(-0.72 + math.cos(t) * 0.13, 0.82 + math.sin(t) * 0.13, z + dz) for t in
                           [2 * PI * i / 8 for i in range(8)]] + [(-0.72, 0.82, z + dz + (0.06 if dz > 0 else -0.06))],
                          "steel_grey", levels=1)
        for dz in (-0.2, 0.2):
            b.box(-0.6, -0.43, 0.75, 0.9, z + dz - 0.02, z + dz + 0.02, "steel_dark", detail=True)
    # The silencer under the passenger's side and its tailpipe out ahead of
    # the drive axle, pointing down and out.
    b.box(-0.95, -0.45, 0.45, 0.85, -0.2, 0.75, "steel_galv", bevel=0.05)
    b.tube([(-0.9, 0.5, -0.25), (-1.05, 0.42, -0.6), (-1.12, 0.36, -0.75)], 0.05, "steel_galv", sides=10)
    # Side guards between the cabinet and the rear wheels; the tandem's
    # mudguards (wide, flat-topped), and the mudflaps.
    for s in (-1, 1):
        x = s * (HW - 0.05)
        for y in (0.5, 0.85):
            b.box(*sorted((x, x - s * 0.04)), y - 0.05, y + 0.05, -2.25, -1.62, "alu_brushed", bevel=0.01)
        for z in (-2.2, -1.68):
            b.box(*sorted((x - s * 0.04, x - s * 0.36)), 0.82, 0.88, z - 0.02, z + 0.02, "steel_dark", detail=True)
        zm0, zm1 = REAR_AXLES[1] - WHEEL_R - 0.15, REAR_AXLES[0] + WHEEL_R + 0.15
        b.box(*sorted((s * (HW + 0.02), s * (HW - 0.62))), 1.12, 1.16, zm0, zm1, "trim_black", bevel=0.01)
        for zz in (zm0, zm1):
            b.box(*sorted((s * (HW + 0.02), s * (HW - 0.62))), 0.9, 1.16, zz - 0.02, zz + 0.02, "trim_black",
                  bevel=0.005)
        for zz, flap in ((zm0, -1), (FRONT_AXLE - WHEEL_R - 0.1, -1)):
            b.box(*sorted((s * (HW - 0.02), s * (HW - 0.58))), 0.22, 0.9, zz - 0.012, zz + 0.012, "rubber")
            for k in range(4):
                b.box(*sorted((s * (HW - 0.06), s * (HW - 0.54))), 0.3 + k * 0.12, 0.32 + k * 0.12,
                      zz + flap * 0.012, zz + flap * 0.02, "rubber", detail=True)


def _barrel(b: Model, barrel):
    """The elliptical barrel in five compartments: its shell and dished heads,
    the subframe saddles, compartment bands, the walkway between rollover
    rails, the manlids with their vents, the vapour line, contour tape, the
    bottom-loading cabinet with API couplers, the hose tubes, the ADR
    extinguisher boxes, the rear frame with lamps, ladder, underrun bar and
    marker plates."""
    cy, bh, hw = 2.3, 0.98, HW + 0.005

    n_ring = 20 if getattr(b, "coarse", False) else 32

    def ring(z, k, square=0.55, n=n_ring):
        pts = []
        for i in range(n):
            t = 2 * PI * (i + 0.5) / n
            c, s = math.cos(t), math.sin(t)
            e = 1.0 - square * 0.5
            pts.append((math.copysign(abs(c) ** e, c) * hw * k, cy + math.copysign(abs(s) ** e, s) * bh * k, z))
        return pts

    # Dished heads: rings down to a small cap at each end, so a mirror
    # finish shows no fan of normals round one big subdivided cap.
    rings = [ring(z, k) for z, k in ((-5.035, 0.08), (-5.03, 0.3), (-5.015, 0.55), (-4.97, 0.8), (-4.89, 0.95),
                                     (-4.79, 1.0), (2.18, 1.0), (2.28, 0.95), (2.36, 0.8), (2.405, 0.55),
                                     (2.42, 0.3), (2.425, 0.08))]
    verts, faces = loft(rings)
    b.smooth(verts, faces, barrel, levels=1)
    coarse = getattr(b, "coarse", False)
    # Bands where the baffles sit inside, the head rings.
    for z in (() if coarse else (-3.4, -2.0, -0.6, 0.8)):
        rv, rf = loft([ring(z + dz, 1.012) for dz in (-0.025, 0.025)])
        b.smooth(rv, rf, "steel_galv", levels=1, detail=True)
    for z in (() if coarse else (-4.8, 2.19)):
        rv, rf = loft([ring(z + dz, 1.008) for dz in (-0.015, 0.015)])
        b.smooth(rv, rf, "alu_brushed", levels=1, detail=True)
    # Saddles: cradles from the rails up under the barrel.
    for z in (-4.3, -2.7, -1.3, 0.1, 1.7):
        b.box(-0.55, 0.55, 1.0, 1.38, z - 0.06, z + 0.06, "steel_dark", bevel=0.01)
        b.box(-0.48, 0.48, 1.0, 1.06, z - 0.18, z + 0.18, "steel_dark", detail=True)
    # Contour tape low on each side, red, in 30 cm pieces.
    for s in (-1, 1):
        for k in range(22):
            z = -4.65 + k * 0.31
            if z > 2.0:
                break
            b.box(*sorted((s * hw * 0.975, s * hw * 0.9885)), cy - 0.3, cy - 0.25, z, z + 0.24, "tape_red",
                  detail=True)
    # Top: the walkway between rollover rails, the manlids, the vapour line.
    top = cy + bh
    b.box(-0.3, 0.3, top - 0.02, top + 0.03, -4.55, 2.0, "tread_plate")
    for s in (-1, 1):
        b.box(s * 0.72 - 0.02, s * 0.72 + 0.02, top - 0.08, top + 0.16, -4.75, 2.12, "alu_brushed", bevel=0.008)
        for z in (-4.4, -2.7, -1.3, 0.1, 1.5):
            b.cyl("x", *sorted((s * 0.72, s * 0.9)), (top + 0.0, z), 0.03, "alu_brushed", sides=6, detail=True)
    for z in (-4.1, -2.7, -1.3, 0.1, 1.5):
        b.cyl("y", top + 0.03, top + 0.1, (0.0, z), 0.3, "alu_brushed", sides=20)
        if coarse:
            continue
        b.smooth_hull([(math.cos(2 * PI * i / 12) * 0.27, top + 0.1, z + math.sin(2 * PI * i / 12) * 0.27)
                       for i in range(12)] + [(0.0, top + 0.17, z)], "alu_brushed", levels=1)
        for k in range(6):
            t = 2 * PI * k / 6
            b.cyl("y", top + 0.09, top + 0.16, (math.cos(t) * 0.25, z + math.sin(t) * 0.25), 0.018, "steel_dark",
                  sides=6, detail=True)
        b.cyl("y", top + 0.14, top + 0.26, (0.12, z - 0.08), 0.045, "steel_grey", sides=10, detail=True)
        b.cyl("y", top + 0.26, top + 0.3, (0.12, z - 0.08), 0.06, "trim_black", sides=10, detail=True)
        b.cyl("y", top + 0.1, top + 0.2, (-0.14, z + 0.06), 0.025, "safety_yellow", sides=8, detail=True)
    b.tube([(0.48, top - 0.01, -4.7), (0.48, top - 0.01, 2.05)], 0.05, "alu_brushed", sides=10, detail=False)
    for s in (-1, 1):
        b.tube([(s * 0.62, top + 0.22, -4.6), (s * 0.62, top + 0.32, -4.5), (s * 0.62, top + 0.32, 1.9),
                (s * 0.62, top + 0.22, 2.0)], 0.02, "safety_yellow", sides=6, detail=False)
        for z in (-3.5, -1.5, 0.5):
            b.tube([(s * 0.62, top - 0.02, z), (s * 0.62, top + 0.32, z)], 0.016, "safety_yellow", sides=5,
                   detail=True)
    # The bottom-loading cabinet behind the cab on each side: its folding
    # doors open, the API couplers in a row with coloured dust caps, the
    # vapour coupler, the earth socket.
    for s in (-1, 1):
        x = s * hw
        b.box(*sorted((x, x - s * 0.5)), 0.6, 1.38, -1.6, 1.2, "steel_grey", bevel=0.02)
        b.box(*sorted((x - s * 0.01, x - s * 0.08)), 0.66, 1.32, -1.52, 1.12, "trim_black")
        for k in range(5):
            z = -1.3 + k * 0.5
            b.cyl("x", *sorted((x - s * 0.08, x + s * 0.03)), (0.88, z), 0.055, "alu_brushed", sides=14)
            b.cyl("x", *sorted((x + s * 0.03, x + s * 0.07)), (0.88, z), 0.065,
                  ("cap_blue", "valve_red", "cap_green", "cap_yellow", "trim_black")[k], sides=14, detail=True)
            b.cyl("y", 0.94, 1.15, (x - s * 0.03, z), 0.02, "steel_dark", sides=6, detail=True)
            b.box(*sorted((x - s * 0.06, x)), 1.15, 1.2, z - 0.06, z + 0.06, "safety_yellow", detail=True)
        b.cyl("x", *sorted((x - s * 0.08, x + s * 0.05)), (1.25, -1.35), 0.07, "alu_brushed", sides=14)
        b.cyl("x", *sorted((x + s * 0.05, x + s * 0.08)), (1.25, -1.35), 0.08, "valve_red", sides=14, detail=True)
        b.box(*sorted((x, x + s * 0.01)), 1.4, 1.43, -1.62, 1.22, "steel_grey", bevel=0.005)
        # Hose tubes along the sides under the barrel, capped.
        b.cyl("z", -4.6, -1.8, (s * (hw - 0.16), 1.2), 0.11, "alu_brushed", sides=14)
        b.cyl("z", -1.82, -1.74, (s * (hw - 0.16), 1.2), 0.125, "trim_black", sides=14, detail=True)
        b.cyl("z", -4.66, -4.6, (s * (hw - 0.16), 1.2), 0.125, "trim_black", sides=14, detail=True)
        # The ADR extinguisher box under the barrel's front.
        b.box(*sorted((x - s * 0.02, x - s * 0.3)), 0.75, 1.3, 1.4, 1.95, "plastic_white", bevel=0.03)
        b.box(*sorted((x - s * 0.015, x - s * 0.3)), 1.1, 1.16, 1.45, 1.9, "valve_red", detail=True)
        # Marker lamps along the side.
        for z in (-4.4, -2.0, 0.4, 2.0):
            b.box(*sorted((x, x + s * 0.02)), 1.3, 1.36, z - 0.05, z + 0.05, "lens_amber", detail=True)
    # The rear: bumper and underrun bar on brackets, lamp clusters, ECE 70
    # marker plates, the ladder with its hoops, the plate and ADR plate.
    b.box(-HW + 0.1, HW - 0.1, 0.42, 0.55, -5.17, -5.03, "steel_dark", bevel=0.02)
    for x in (-0.75, 0.75):
        b.box(x - 0.05, x + 0.05, 0.5, 0.98, -5.1, -4.95, "steel_dark", detail=True)
    b.box(-HW + 0.03, HW - 0.03, 0.58, 0.68, -5.12, -4.98, "steel_dark", bevel=0.02)
    for s in (-1, 1):
        x = s * (HW - 0.3)
        b.box(x - 0.26, x + 0.26, 0.7, 0.9, -5.1, -4.98, "trim_black", bevel=0.015)
        for k, lk in enumerate(("tail_lens", "lens_amber", "light_lens", "tail_lens")):
            b.box(x - 0.24 + k * 0.12, x - 0.13 + k * 0.12, 0.72, 0.88, -5.115, -5.1, lk, detail=True)
        px = s * (HW - 0.52)
        b.box(px - 0.25, px + 0.25, 0.43, 0.54, -5.18, -5.17, "valve_red", detail=True)
        b.box(px - 0.23, px + 0.23, 0.445, 0.525, -5.185, -5.18, "safety_yellow", detail=True)
    for s in (-1, 1):
        b.box(s * 0.27 - 0.022, s * 0.27 + 0.022, 0.68, top + 0.95, -5.12, -5.07, "alu_brushed")
    for k in range(int((top + 0.3 - 0.8) / 0.3)):
        y = 0.85 + k * 0.3
        b.cyl("x", -0.25, 0.25, (y, -5.095), 0.017, "alu_brushed", sides=8, detail=True)
    hoop = [(math.cos(t) * 0.35, top + 0.95 + math.sin(t) * 0.2, -5.095) for t in [PI * i / 8 for i in range(9)]]
    b.tube(hoop, 0.02, "alu_brushed", sides=6, detail=False)
    b.box(-0.26, 0.26, 0.3, 0.41, -5.14, -5.13, "plate", detail=True)
    b.text("BW 4417", 0.0, 0.325, -5.145, PI, 0.075, "trim_black", depth=0.002)


def _adr_plate(b: Model, z, facing, y=1.5, upper="33", lower="1203"):
    """An orange ADR hazard plate (Kemler code over UN number) in a frame."""
    b.box(-0.21, 0.21, y - 0.16, y + 0.16, *sorted((z, z - facing * 0.012)), "steel_dark", detail=True)
    b.box(-0.2, 0.2, y - 0.15, y + 0.15, *sorted((z, z + facing * 0.004)), "adr_orange", detail=True)
    b.box(-0.2, 0.2, y - 0.005, y + 0.005, *sorted((z, z + facing * 0.008)), "trim_black", detail=True)
    yaw = 0.0 if facing > 0 else PI
    for body, yy in ((upper, y + 0.03), (lower, y - 0.12)):
        if body:
            b.text(body, 0.0, yy, z + facing * 0.008, yaw, 0.09, "trim_black", depth=0.002)


@model
def tanker_truck(b: Model, livery=0):
    """The road tanker: the day cab in the livery's colour, its chassis, and
    the barrel (aluminium, or painted white on livery 1)."""
    paint = ("truck_white", "car_red", "car_blue")[livery % 3]
    barrel = "tank_alu" if livery != 1 else "truck_white"
    _chassis(b)
    _cab(b, paint)
    _barrel(b, barrel)
    for x in (-HW + 0.18, HW - 0.18):
        wheel(b, x, FRONT_AXLE, 0.3, front=True)
    for z in REAR_AXLES:
        for x in (-HW + 0.17, HW - 0.17):
            wheel(b, x, z, 0.28, dual=True)
    _adr_plate(b, -5.19, -1, y=1.08)
    _adr_plate(b, CAB_ZF + 0.16, 1, y=0.42 + 0.12, upper="", lower="")
