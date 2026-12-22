"""Models the M4A1 in Blender from real dimensions. Imported by
tools/build_weapons.py, which paints it (tools/weapon_finish.py) and exports
it like the other weapons. It replaces a source pack's carbine whose
receivers were smooth shells and whose sights were loose blocks.

A 14.5-inch carbine of the issue pattern with a railed handguard (our own
furniture and markings):

- a forged flat-top upper with its rail, ejection port, brass deflector,
  forward assist and dust cover, and the bolt behind the port;
- a lower with a flared magazine well, trigger guard, pivot and takedown
  pins, hammer and trigger pins, bolt catch, magazine release in its fence,
  and the selector;
- a charging handle with serrated wings and its latch;
- a quad-rail handguard with ladder covers on its sides and bottom, the
  delta ring behind it;
- a government-profile barrel with its launcher cut, a front sight base with
  open ears, bayonet lug and sling loop, and a birdcage flash hider;
- a ribbed pistol grip, a six-position buffer tube with its castle nut, and
  a collapsible stock with a rubber pad;
- a curved 30-round aluminium magazine with its pressed ribs.

The rear sight is a folding ring on a slim stem. Its wings stop below the
ring, so the aimed eye sees a thin ring and the post in it, and not a block:
the aimed picture's clear area is what a player buys with a sight.

Each part is built twice (see weapon_shapes `HIGH`): the game mesh, and a
high-detail twin with round bevels, pins, screws, serrations and engraved
seams, baked onto it by tools/weapon_finish.py.

Gun space: metres; the bore's axis at x = z = 0, y = 0 at the rear sight,
+Y toward the muzzle. The view's origin is the rear aperture's centre, 62.8
mm over the bore. That line, the front post's tip, the muzzle and the grip
markers are where the earlier model had them, so aiming, recoil and the
hands' holds did not move with the new model.

Nodes: `Body`, `Magazine` with `Magazine/Rounds`, the spare magazine,
`BoltCarrier`, `ChargingHandle`, `DustCover`, `Selector`, `Trigger` and
`RearSight` (which folds under an optic).
"""

from __future__ import annotations

import bpy
import numpy as np
from mathutils import Matrix, Vector

from weapon_m870 import rounded
from weapon_sg12 import _left, picatinny, prism
from weapon_shapes import (bevel, boolean, box, cut, cut_detail, detail, group, grooves, join, lathe, loft, pin,
                           screw, side_profile, superellipse)

HIGH_DETAIL = True

# The sight line over the bore, the rear aperture's radius, the front post.
EYE_Z = 0.0628
APERTURE_R = 0.0042
FRONT_Y = 0.4045
# The flat top: the rail's top over the bore, its base.
RAIL_TOP = 0.0361
RAIL_BASE = RAIL_TOP - 0.0094
# The upper, front and rear, and the receivers' half widths.
UPPER = (-0.030, 0.168)
UPPER_HALF = 0.0127
LOWER_HALF = 0.0112
WELL_HALF = 0.0142
SPLIT_Z = -0.0125
PORT = (0.0715, 0.1425, -0.0095, 0.0085)
# The handguard: the tube and the rails on its four faces. Its outside is the
# earlier model's where the support hand holds it: the soldiers' hit zones
# carry the arm to that surface (`section` in m4.ron).
GUARD = (0.186, 0.378)
GUARD_Z = 0.00715
GUARD_TUBE = (0.0171, 0.0195)
GUARD_FACE = (0.0265, 0.02895)
MUZZLE_Y = 0.590
HIDER_Y = 0.546
# The pistol grip: where its axis passes the hand's marker, and its rake.
GRIP_AT = (-0.0275, -0.0817)
GRIP_RAKE = np.radians(22.0)
# The magazine: half width and depth, its top, and its curve.
MAG_HALF = 0.0106
MAG_DEPTH = 0.0300
MAG_TOP = (0.1185, -0.0085)
TUBE_R = 0.0148
STOCK = (-0.098, -0.236)
BUTT_Y = -0.248
REAR_HINGE = (-0.0003, 0.0424)
TRIGGER_PIVOT = (0.0434, -0.0440)
SELECTOR_AT = (0.0077, -0.0272)


def view_matrix() -> Matrix:
    """Gun space to view space: the rear aperture at the origin, level."""
    return Matrix.Translation((0.0, 0.0, -EYE_Z))


def _span(s: float, a: float, b: float) -> tuple[float, float]:
    """x from `a` to `b` out on side `s`, low to high."""
    return tuple(sorted((s * a, s * b)))


def _axis(s: float) -> str:
    return "X" if s > 0 else "-X"


def _bar(name: str, y0: float, y1: float, z0: float, z1: float, x0: float, x1: float, soft: float = 0.0006):
    return bevel(box(name, (min(x0, x1), y0, z0), (max(x0, x1), y1, z1)), soft, 2)


# --- The upper receiver -------------------------------------------------------


def upper() -> list:
    y0, y1 = UPPER
    # The forging's section: flat sides, shoulders in to the rail's neck.
    half = [(0.0112, SPLIT_Z, 0.001), (UPPER_HALF, SPLIT_Z + 0.004, 0.003), (UPPER_HALF, 0.0095, 0.004),
            (0.0088, 0.0205, 0.004), (0.0084, RAIL_BASE + 0.001, 0.0)]
    section = rounded(half + [(-x, z, r) for x, z, r in reversed(half)], 0.0, steps=5)
    body = prism("Upper", section, y0, y1)
    bevel(body, 0.0009, 2)
    (py0, py1, pz0, pz1) = PORT
    port = box("Port", (0.0015, py0, pz0), (0.03, py1, pz1))
    bevel(port, 0.0014, 2)
    # The channel the charging handle's shaft rides in, open at the back.
    channel = box("HandleChannel", (-0.0062, y0 - 0.01, 0.0155), (0.0062, y0 + 0.004, 0.0245))
    # The dust cover's recess round the port.
    recess = box("CoverRecess", (UPPER_HALF - 0.0012, py0 - 0.004, pz0 - 0.004), (0.03, py1 + 0.004, pz1 + 0.0035))
    body = cut(body, [port, channel, recess])

    def lines() -> list:
        # The forging's parting line down each side, milled flat.
        out = []
        for s in (-1.0, 1.0):
            x0, x1 = _span(s, UPPER_HALF - 0.00025, UPPER_HALF + 0.001)
            out.append(box(f"UpperLine{s}", (x0, y0 + 0.006, -0.0068), (x1, 0.060 if s > 0 else y1 - 0.004, -0.0064)))
        return out

    body = cut_detail(body, lines)
    group(body, "receiver")
    parts = [body]
    rail = picatinny("TopRail", y0 + 0.003, y1 + 0.001, RAIL_BASE, sink=0.002)
    parts.append(group(rail, "receiver"))
    # The barrel nut's ring and the spring-loaded delta ring ahead of it.
    ring = lathe("UpperFlange", [(0.158, 0.0), (0.158, 0.0132), (0.160, 0.0155), (y1, 0.0155), (y1, 0.0)], 32, "Y")
    bevel(ring, 0.0005, 1)
    parts.append(group(ring, "receiver"))
    delta = lathe("DeltaRing", [(y1, 0.0), (y1, 0.0165), (y1 + 0.004, 0.0192), (y1 + 0.013, 0.0192),
                                (y1 + 0.0165, 0.0180), (y1 + 0.0165, 0.0)], 40, "Y")
    bevel(delta, 0.0006, 2)
    delta = cut_detail(delta, lambda: [
        _spun(box(f"DeltaKnurl{k}", (-0.0011, y1 + 0.0045, 0.0186), (0.0011, y1 + 0.0125, 0.0230)), k, 26)
        for k in range(26)])
    parts.append(group(delta, "receiver"))
    # The brass deflector behind the port: a wedge standing off the right.
    deflector = loft("Deflector", [
        _wedge(0.0445, 0.0005), _wedge(0.0560, 0.0062), _wedge(0.0660, 0.0074),
        _wedge(0.0672, 0.0060)])
    bevel(deflector, 0.0008, 2)
    parts.append(group(deflector, "receiver"))
    # The forward assist: its tube runs out and back, a serrated button on
    # the end.
    turn = Matrix.Translation((0.0085, 0.044, 0.0035)) @ Matrix.Rotation(np.radians(-157.0), 4, "Z")
    tube = lathe("AssistTube", [(-0.006, 0.0), (-0.006, 0.0088), (0.026, 0.0088), (0.0275, 0.0078), (0.0275, 0.0)], 28, "Y")
    bevel(tube, 0.0006, 1)
    button = lathe("AssistButton", [(0.0270, 0.0), (0.0270, 0.0052), (0.0315, 0.0052), (0.0318, 0.0070),
                                    (0.0368, 0.0070), (0.0378, 0.0058), (0.0378, 0.0)], 24, "Y")
    bevel(button, 0.0004, 1)
    button = cut_detail(button, lambda: grooves("AssistSerr", 6, (0.0, 0.0380, -0.0050), (0.0, 0.0, 0.0020),
                                                (0.02, 0.0012, 0.0009)))
    pin_ = detail(lambda: [lathe("AssistPin", [(-0.0096, 0.0), (-0.0096, 0.0012), (0.0096, 0.0012), (0.0096, 0.0)], 14, "Z",
                                 (0.0, 0.018, 0.0))])
    for p, zone in [(tube, "receiver"), (button, "steel")] + [(p, "steel") for p in pin_]:
        p.data.transform(turn)
        parts.append(group(p, zone))
    return parts


def _wedge(y: float, out: float) -> list:
    """The deflector's section at `y`, standing `out` from the wall."""
    x0, x1 = 0.0110, UPPER_HALF + out
    return [(x0, y, -0.0070), (x1 - 0.002, y, -0.0050), (x1, y, 0.0000), (x1 - 0.0006, y, 0.0052), (x0, y, 0.0125)]


def _spun(obj, k: int, count: int):
    """`obj`, built over the bore, turned to the `k`th of `count` places round it."""
    obj.data.transform(Matrix.Rotation(2.0 * np.pi * k / count, 4, "Y"))
    return obj


def dust_cover() -> object:
    """The port's cover, closed: a pressed plate with its stiffening bulge
    and latch, hinged along its lower edge."""
    py0, py1, pz0, pz1 = PORT
    x = UPPER_HALF - 0.0006
    plate = _bar("CoverPlate", py0 - 0.0030, py1 + 0.0030, pz0 - 0.0008, pz1 + 0.0026, x, x + 0.0013, 0.0004)
    bulge = _bar("CoverBulge", py0 + 0.004, py1 - 0.004, pz0 + 0.0040, pz1 - 0.0030, x + 0.0006, x + 0.0026, 0.0010)
    latch = _bar("CoverLatch", 0.102, 0.112, pz1 - 0.0028, pz1 + 0.0012, x + 0.0006, x + 0.0024, 0.0005)
    rod = lathe("CoverHinge", [(py0 - 0.0035, 0.0), (py0 - 0.0035, 0.0017), (py1 + 0.0035, 0.0017), (py1 + 0.0035, 0.0)],
                14, "Y", (x + 0.0010, 0.0, pz0 - 0.0014))
    parts = [plate, bulge, latch, rod]
    rod_cuts = detail(lambda: [box(f"Knuckle{k}", (x - 0.01, y, pz0 - 0.004), (x + 0.01, y + 0.0004, pz0 + 0.0004))
                               for k, y in enumerate((0.082, 0.096, 0.118, 0.132))])
    if rod_cuts:
        parts[3] = cut(rod, rod_cuts)
    return join("DustCover", [group(p, "steel") for p in parts])


def bolt_carrier() -> object:
    """The carrier and the bolt's head, seen through the port."""
    carrier = lathe("Carrier", [(0.0720, 0.0), (0.0720, 0.0101), (0.1310, 0.0101), (0.1320, 0.0092), (0.1320, 0.0)], 32, "Y")
    bevel(carrier, 0.0004, 1)
    carrier = cut(carrier, [box("CarrierFlat", (0.0086, 0.090, -0.0040), (0.02, 0.126, 0.0020))])
    carrier = cut_detail(carrier, lambda: grooves("CarrierSerr", 9, (0.0101, 0.0775, -0.0035), (0.0, 0.0022, 0.0),
                                                  (0.0016, 0.0009, 0.008)) + [
        # The gas vents.
        lathe(f"GasVent{k}", [(0.006, 0.0), (0.006, 0.0014), (0.02, 0.0014), (0.02, 0.0)], 14, "X", (0.0, y, 0.0052))
        for k, y in enumerate((0.106, 0.113))])
    head = lathe("BoltHead", [(0.1318, 0.0), (0.1318, 0.0066), (0.1385, 0.0066), (0.1385, 0.0092), (0.1424, 0.0092),
                              (0.1424, 0.0)], 32, "Y")
    head = cut(head, [_spun(box(f"Lug{k}", (-0.0011, 0.1380, 0.0068), (0.0011, 0.15, 0.02)), k, 8) for k in range(8)])
    return join("BoltCarrier", [group(p, "bolt") for p in (carrier, head)])


def charging_handle() -> object:
    """The T-shaped handle at the back of the upper: its serrated wings, the
    latch on the left one, and the shaft under the rail."""
    z0, z1 = 0.0170, 0.0246
    outline = [(-0.0060, -0.0300, 0.001), (0.0060, -0.0300, 0.001), (0.0066, -0.0318, 0.001), (0.0176, -0.0318, 0.0018),
               (0.0190, -0.0355, 0.0018), (0.0172, -0.0400, 0.0020), (0.0060, -0.0412, 0.002), (-0.0060, -0.0412, 0.002),
               (-0.0172, -0.0400, 0.0020), (-0.0190, -0.0355, 0.0018), (-0.0176, -0.0318, 0.0018), (-0.0066, -0.0318, 0.001)]
    pts = rounded(outline, 0.0, steps=4)
    wings = loft("Wings", [[(x, y, z0) for x, y in pts], [(x, y, z1) for x, y in pts]])
    bevel(wings, 0.0008, 2)
    serrations = [box(f"WingSerr{s}{k}", (*_xy(s, 0.0092 + k * 0.0021), z0 - 0.002),
                      (_xy(s, 0.0092 + k * 0.0021)[0] + 0.0009, -0.0385, z1 + 0.002))
                  for s in (-1.0, 1.0) for k in range(5)]
    wings = cut(wings, serrations)
    shaft = _bar("HandleShaft", -0.031, 0.060, 0.0172, 0.0236, -0.0056, 0.0056, 0.0006)
    latch = side_profile("Latch", rounded([(-0.0408, z0 + 0.0008, 0.001), (-0.0335, z0 + 0.0008, 0.001),
                                            (-0.0335, z1 - 0.0008, 0.001), (-0.0408, z1 - 0.0008, 0.001)], 0.0),
                         -0.0205, -0.0125)
    bevel(latch, 0.0007, 2)
    latch = cut_detail(latch, lambda: grooves("LatchSerr", 4, (-0.0205, -0.0395, 0.0208), (0.0, 0.0017, 0.0),
                                              (0.0014, 0.0008, 0.02)))
    parts = [wings, shaft, latch]
    parts += detail(lambda: [pin("LatchPin", (-0.0090, -0.0352, z1), "Z", 0.0014, 0.0003)])
    return join("ChargingHandle", [group(p, "receiver") for p in parts])


def _xy(s: float, x: float) -> tuple[float, float]:
    return (s * x - (0.0009 if s < 0 else 0.0), -0.0430)


# --- The lower receiver -------------------------------------------------------


def lower() -> list:
    # The fire-control housing and the tower round the buffer tube's threads.
    housing = side_profile("Lower", rounded([
        (-0.0400, 0.0060, 0.004), (-0.0310, 0.0060, 0.002), (-0.0290, SPLIT_Z - 0.0002, 0.002),
        (0.0800, SPLIT_Z - 0.0002, 0.0), (0.0800, -0.0420, 0.0), (0.0200, -0.0420, 0.002), (0.0100, -0.0400, 0.004),
        (-0.0230, -0.0370, 0.006), (-0.0370, -0.0240, 0.008), (-0.0400, -0.0120, 0.004),
    ], 0.0, steps=5), -LOWER_HALF, LOWER_HALF)
    bevel(housing, 0.0010, 2)
    tower = lathe("TubeTower", [(-0.0405, 0.0), (-0.0405, 0.0166), (-0.0315, 0.0166), (-0.0305, 0.0155), (-0.0305, 0.0)], 36, "Y",
                  (0.0, 0.0, 0.0))
    bevel(tower, 0.0006, 1)
    # The magazine well: broader than the housing, flared at its mouth, cut
    # on a slant, with the pivot pin's lug ahead of it.
    rings = []
    count = 28
    for z, grow, tilt in ((SPLIT_Z - 0.0002, 0.0, 0.0), (-0.0500, 0.0, 0.0), (-0.0610, 0.0008, 0.0010), (-0.0668, 0.0022, 0.0022)):
        ring = []
        for x, y in superellipse(0.0, 0.1190, WELL_HALF - 0.0006 + grow, 0.0378 + grow, count, 9.0):
            # The mouth slants up toward the front.
            ring.append((x, y, z + tilt * (y - 0.119) / 0.0378))
        rings.append(ring)
    well = loft("MagWell", list(reversed(rings)))
    bevel(well, 0.0006, 1)
    mouth = loft("WellMouth", [
        [(x, y, -0.09) for x, y in superellipse(0.0, 0.1190, MAG_HALF + 0.0014, MAG_DEPTH + 0.0014 + 0.002, count, 12.0)],
        [(x, y, -0.0200) for x, y in superellipse(0.0, 0.1190, MAG_HALF + 0.0009, MAG_DEPTH + 0.0014, count, 12.0)]])
    well = cut(well, [mouth])
    lug = side_profile("PivotLug", rounded([(0.150, SPLIT_Z - 0.0002, 0.0), (0.1680, SPLIT_Z - 0.0002, 0.001),
                                            (0.1680, -0.0215, 0.005), (0.1590, -0.0270, 0.004), (0.150, -0.0290, 0.0)],
                                           0.0, steps=4), -0.0098, 0.0098)
    bevel(lug, 0.0008, 2)
    # The guard under the trigger: a strap from the well back to the grip.
    guard = side_profile("Guard", rounded([(0.0130, -0.0405, 0.0), (0.0860, -0.0405, 0.0), (0.0860, -0.0600, 0.004),
                                            (0.0780, -0.0705, 0.006), (0.0220, -0.0730, 0.006), (0.0130, -0.0640, 0.005)],
                                           0.0, steps=6), -0.0062, 0.0062)
    bevel(guard, 0.0010, 2)
    hole = side_profile("GuardHole", rounded([(0.0180, -0.0425, 0.002), (0.0805, -0.0425, 0.002), (0.0805, -0.0590, 0.004),
                                               (0.0745, -0.0675, 0.005), (0.0250, -0.0697, 0.006), (0.0180, -0.0625, 0.005)],
                                              0.0, steps=6), -0.02, 0.02)
    guard = boolean(guard, hole, "DIFFERENCE")

    def lines() -> list:
        out = []
        for s in (-1.0, 1.0):
            x0, x1 = _span(s, LOWER_HALF - 0.0003, LOWER_HALF + 0.001)
            out.append(box(f"Relief{s}", (x0, -0.024, -0.0166), (x1, 0.079, -0.0163)))
        return out

    housing = cut_detail(housing, lines)
    # Milled panels on the well's sides, broken by a raised rib.
    well = cut(well, [bevel(box(f"WellPanel{s}{k}", (_span(s, WELL_HALF - 0.0010, 0.03)[0], a, -0.0560),
                                (_span(s, WELL_HALF - 0.0010, 0.03)[1], b, -0.0225)), 0.0012, 2)
                      for s in (-1.0, 1.0) for k, (a, b) in enumerate(((0.0890, 0.1160), (0.1190, 0.1480)))
                      if not (s < 0 and k == 0)])
    parts = [group(p, "receiver") for p in (housing, tower, well, lug, guard)]
    parts += controls()
    return parts


def controls() -> list:
    """The lower's pins and hand controls."""
    parts = []
    # Takedown and pivot pins: a broad head on the left, the detent end on
    # the right.
    for name, y, z, half, r in (("Pivot", 0.1605, -0.0195, 0.0098, 0.0040), ("Takedown", -0.0210, -0.0180, LOWER_HALF, 0.0040)):
        head = lathe(f"{name}Head", [(0.0, 0.0), (0.0, r), (0.0011, r), (0.0019, r * 0.8), (0.0021, 0.0)], 24, "X")
        parts.append(_left(head, (-half + 0.0002, y, z)))
        parts.append(lathe(f"{name}End", [(half - 0.0002, 0.0), (half - 0.0002, r * 0.72), (half + 0.0009, r * 0.72),
                                          (half + 0.0013, r * 0.5), (half + 0.0013, 0.0)], 20, "X", (0.0, y, z)))
    for k, (y, z) in enumerate(((0.0290, -0.0232), (0.0515, -0.0330))):
        parts += detail(lambda: [pin(f"FirePin{k}{s}", (s * LOWER_HALF, y, z), _axis(s), 0.0021, 0.0004) for s in (-1.0, 1.0)])
    # The bolt catch on the left: a paddle in its boss over the well's back.
    boss = _bar("CatchBoss", 0.0760, 0.0860, -0.0245, -0.0150, -LOWER_HALF + 0.001, -LOWER_HALF - 0.0040, 0.0010)
    parts.append(boss)
    paddle = side_profile("CatchPaddle", rounded([(0.0740, -0.0145, 0.002), (0.0960, -0.0145, 0.002), (0.0960, -0.0215, 0.003),
                                                   (0.0880, -0.0235, 0.002), (0.0880, -0.0370, 0.003), (0.0745, -0.0370, 0.003)],
                                                  0.0, steps=4), -0.0178, -0.0150)
    bevel(paddle, 0.0006, 2)
    paddle = cut_detail(paddle, lambda: grooves("CatchSerr", 6, (-0.0178, 0.0812, -0.0352), (0.0, 0.0, 0.0019),
                                                (0.0012, 0.0110, 0.0008)))
    parts.append(paddle)
    parts += detail(lambda: [pin("CatchPin", (-0.0152, 0.0810, -0.0196), "-X", 0.0012, 0.0003)])
    # The magazine release on the right: a checkered button in its fence.
    fence = lathe("ReleaseFence", [(LOWER_HALF - 0.001, 0.0058), (LOWER_HALF - 0.001, 0.0076), (LOWER_HALF + 0.0030, 0.0076),
                                   (LOWER_HALF + 0.0030, 0.0058)], 28, "X", (0.0, 0.0745, -0.0310))
    bevel(fence, 0.0005, 1)
    button = lathe("ReleaseButton", [(LOWER_HALF - 0.001, 0.0), (LOWER_HALF - 0.001, 0.0050), (LOWER_HALF + 0.0034, 0.0050),
                                     (LOWER_HALF + 0.0040, 0.0044), (LOWER_HALF + 0.0040, 0.0)], 24, "X",
                   (0.0, 0.0745, -0.0310))
    button = cut_detail(button, lambda: grooves("ReleaseSerrA", 5, (LOWER_HALF + 0.0041, 0.0709, -0.0310), (0.0, 0.0018, 0.0),
                                                (0.0010, 0.0006, 0.02)) +
                        grooves("ReleaseSerrB", 5, (LOWER_HALF + 0.0041, 0.0745, -0.0346), (0.0, 0.0, 0.0018),
                                (0.0010, 0.02, 0.0006)))
    parts += [group(fence, "receiver"), button]
    out = []
    for p in parts:
        if p.vertex_groups.get("receiver") is None:
            group(p, "receiver" if p is boss else "steel")
        out.append(p)
    return out


def selector() -> object:
    """The safety selector on the left: a drum and its lever, on semi."""
    y, z = SELECTOR_AT
    drum = lathe("SelectorDrum", [(0.0, 0.0), (0.0, 0.0060), (0.0026, 0.0060), (0.0032, 0.0050), (0.0032, 0.0)], 28, "X")
    drum = _left(drum, (-LOWER_HALF + 0.0004, y, z))
    lever = side_profile("SelectorLever", rounded([(y - 0.0034, z - 0.0030, 0.002), (y + 0.0034, z - 0.0030, 0.002),
                                                    (y + 0.0026, z + 0.0170, 0.0022), (y - 0.0026, z + 0.0170, 0.0022)], 0.0,
                                                   steps=4), -LOWER_HALF - 0.0052, -LOWER_HALF - 0.0022)
    bevel(lever, 0.0008, 2)
    lever = cut_detail(lever, lambda: grooves("SelectorSerr", 6, (-LOWER_HALF - 0.0052, y, z + 0.0050), (0.0, 0.0, 0.0019),
                                              (0.0012, 0.02, 0.0008)))
    return join("Selector", [group(p, "steel") for p in (drum, lever)])


def trigger() -> object:
    blade = side_profile("Blade", rounded([
        (0.0385, -0.0400, 0.0), (0.0480, -0.0400, 0.0), (0.0470, -0.0500, 0.005), (0.0445, -0.0580, 0.006),
        (0.0465, -0.0660, 0.0015), (0.0435, -0.0672, 0.0015), (0.0400, -0.0580, 0.006), (0.0405, -0.0480, 0.004),
    ], 0.0, steps=5), -0.0032, 0.0032)
    bevel(blade, 0.0009, 2)
    blade = cut_detail(blade, lambda: grooves("BladeSerr", 5, (0.0, 0.0462, -0.0500), (0.0, -0.0004, -0.0025),
                                              (0.004, 0.0012, 0.0007)))
    return join("Trigger", [group(blade, "steel")])


def pistol_grip() -> list:
    """A raked polymer grip with a beavertail, a palm swell and moulded ribs
    down its front and back straps."""
    axis = Vector((0.0, -np.sin(GRIP_RAKE), -np.cos(GRIP_RAKE)))
    fwd = Vector((0.0, np.cos(GRIP_RAKE), -np.sin(GRIP_RAKE)))
    mark = Vector((0.0, *GRIP_AT))
    top = mark - axis * 0.0490
    length = 0.1080
    rings = []
    count = 36
    steps = 40
    for t in np.linspace(0.0, 1.0, steps):
        half_x = 0.0126 + 0.0020 * np.sin(np.pi * min(t / 0.75, 1.0)) + 0.0006 * t
        back = 0.0200 + 0.0030 * np.sin(np.pi * min(t / 0.8, 1.0)) + 0.0040 * max(0.0, 1.0 - t / 0.10) ** 2
        front = 0.0190 + 0.0012 * np.sin(np.pi * min(t / 0.8, 1.0)) + 0.0016 * t
        if t > 0.955:
            k = (t - 0.955) / 0.045
            half_x *= 1.0 - 0.2 * k * k
            back *= 1.0 - 0.1 * k * k
            front *= 1.0 - 0.1 * k * k
        c = top + axis * (t * length)
        ring = []
        for x, u in superellipse(0.0, 0.0, half_x, 1.0, count, 2.8):
            p = c + Vector((x, 0.0, 0.0)) + fwd * (front * u if u > 0 else back * u)
            ring.append(tuple(p))
        rings.append(ring)
    grip = loft("Grip", rings, organic=True)
    turn = Matrix.Translation(top) @ Matrix.Rotation(-GRIP_RAKE, 4, "X")

    # Ribs moulded into the front and back straps, and a framed panel of
    # shallow bars on each side: cut round the grip's own surface.
    def ribs() -> list:
        out = []
        for k in range(15):
            z = -0.018 - k * 0.0052
            for y0, y1 in ((0.0168, 0.03), (-0.035, -0.0205)):
                out.append(box(f"Strap{k}{y0}", (-0.0075, y0, z), (0.0075, y1, z + 0.0018)))
        for s in (-1.0, 1.0):
            for k in range(20):
                z = -0.020 - k * 0.0038
                x0, x1 = _span(s, 0.0137, 0.03)
                out.append(box(f"Side{s}{k}", (x0, -0.0125, z), (x1, 0.0110, z + 0.0015)))
        for o in out:
            o.data.transform(turn)
        return out

    grip = cut_detail(grip, ribs)
    return [group(grip, "grip")]


# --- Barrel, handguard, front sight ------------------------------------------


def barrel() -> list:
    tube = lathe("Barrel", [(0.168, 0.0), (0.168, 0.0125), (GUARD[1] + 0.004, 0.0125), (GUARD[1] + 0.006, 0.0094),
                            (0.4500, 0.0094), (0.4510, 0.0078), (0.4760, 0.0078), (0.4770, 0.0094), (HIDER_Y - 0.004, 0.0094),
                            (HIDER_Y - 0.004, 0.0)], 32, "Y")
    group(tube, "steel")
    gas = lathe("GasTube", [(GUARD[1] - 0.010, 0.0), (GUARD[1] - 0.010, 0.0024), (0.394, 0.0024), (0.394, 0.0)], 14, "Y",
                (0.0, 0.0, 0.0172))
    group(gas, "steel")
    washer = lathe("CrushWasher", [(HIDER_Y - 0.0040, 0.0), (HIDER_Y - 0.0040, 0.0106), (HIDER_Y - 0.0024, 0.0114),
                                   (HIDER_Y - 0.0004, 0.0106), (HIDER_Y - 0.0004, 0.0)], 32, "Y")
    group(washer, "steel")
    # The birdcage: slots all round but underneath, wrench flats behind.
    r = 0.0110
    cage = lathe("FlashHider", [(HIDER_Y, 0.0), (HIDER_Y, r - 0.0006), (HIDER_Y + 0.0008, r), (MUZZLE_Y - 0.0016, r),
                                (MUZZLE_Y, r - 0.0014), (MUZZLE_Y, 0.0062), (HIDER_Y + 0.016, 0.0062), (HIDER_Y + 0.013, 0.0032),
                                (HIDER_Y + 0.013, 0.0)], 40, "Y")
    slots = []
    for k in range(-2, 3):
        slot = lathe(f"CageSlot{k}", [(0.0, 0.0), (0.0, 0.0017), (0.02, 0.0017), (0.02, 0.0)], 14, "Z",
                     (0.0, HIDER_Y + 0.0200, 0.0))
        body = box(f"CageCut{k}", (-0.0017, HIDER_Y + 0.0200, 0.004), (0.0017, MUZZLE_Y - 0.0062, 0.02))
        end = lathe(f"CageEnd{k}", [(0.004, 0.0), (0.004, 0.0017), (0.02, 0.0017), (0.02, 0.0)], 14, "Z",
                    (0.0, MUZZLE_Y - 0.0062, 0.0))
        for o in (slot, body, end):
            o.data.transform(Matrix.Rotation(k * np.radians(52.0), 4, "Y"))
            slots.append(o)
    cage = cut(cage, slots)
    cage = cut(cage, [box(f"Wrench{s}", (min(s * 0.0098, s * 0.02), HIDER_Y - 0.002, -0.02),
                          (max(s * 0.0098, s * 0.02), HIDER_Y + 0.0105, 0.02)) for s in (-1.0, 1.0)])
    group(cage, "muzzle")
    return [tube, gas, washer, cage]


def handguard() -> list:
    """The quad rail: a tube with a Picatinny rail on each face, vents
    between them, and ladder covers where the hand goes."""
    y0, y1 = GUARD
    tx, tz = GUARD_TUBE
    body = prism("Handguard", superellipse(0.0, GUARD_Z, tx, tz, 32, 5.5), y0, y1)
    bevel(body, 0.0010, 2)
    ends = [lathe(f"GuardEnd{k}", [(y - 0.006, 0.0), (y - 0.006, 0.0150), (y + 0.006, 0.0150), (y + 0.006, 0.0)], 32, "Y",
                  (0.0, 0.0, 0.0018)) for k, y in enumerate((y0, y1))]
    vents = []
    for sx in (-1.0, 1.0):
        for sz in (-1.0, 1.0):
            for j in range(6):
                y = y0 + 0.016 + j * 0.0278
                v = box(f"Vent{sx}{sz}{j}", (-0.0024, y, 0.0165), (0.0024, y + 0.0170, 0.04))
                bevel(v, 0.0016, 3)
                a = np.arctan2(sx * tx, sz * tz)
                v.data.transform(Matrix.Translation((0.0, 0.0, GUARD_Z)) @ Matrix.Rotation(a, 4, "Y"))
                vents.append(v)
    body = cut(body, ends + vents)
    parts = [group(body, "guard")]
    faces = ((0.0, GUARD_FACE[1]), (np.pi / 2, GUARD_FACE[0]), (np.pi, GUARD_FACE[1]), (-np.pi / 2, GUARD_FACE[0]))
    # Under its ladder cover a rail is not made: nothing sees it.
    cover_from, cover_to = y0 + 0.0315, y1 - 0.0415
    for k, (turn, out) in enumerate(faces):
        for j, (a, b) in enumerate(((y0 + 0.002, y1 - 0.002),) if k == 0 else ((y0 + 0.002, cover_from + 0.002), (cover_to - 0.002, y1 - 0.002))):
            rail = picatinny(f"GuardRail{k}{j}", a, b, GUARD_Z + out - 0.0094, turn, (0.0, GUARD_Z), sink=0.0012)
            parts.append(group(rail, "guard"))
    # Ladder covers snapped over the side and bottom rails, their tops level
    # with the rails' own (what the support hand closes on).
    for k, (turn, out) in enumerate(faces[1:]):
        a, b = cover_from, cover_to
        top = GUARD_Z + out + 0.0004
        base = top - 0.0078
        cover = prism(f"Ladder{k}", rounded([(-0.0130, base, 0.0004), (0.0130, base, 0.0004), (0.0130, top - 0.0030, 0.003),
                                              (0.0098, top, 0.002), (-0.0098, top, 0.002), (-0.0130, top - 0.0030, 0.003)],
                                             0.0, steps=4), a, b)
        bevel(cover, 0.0007, 2)
        rungs = [bevel(box(f"Rung{k}{j}", (-0.0072, a + 0.0062 + j * 0.0100, top - 0.0016),
                           (0.0072, a + 0.0118 + j * 0.0100, top + 0.004)), 0.0008, 2)
                 for j in range(int((b - a - 0.012) / 0.0100))]
        cover = cut(cover, rungs)
        cover.data.transform(Matrix.Translation((0.0, 0.0, GUARD_Z)) @ Matrix.Rotation(turn, 4, "Y")
                             @ Matrix.Translation((0.0, 0.0, -GUARD_Z)))
        parts.append(group(cover, "cover"))
    # The front cap that carries the barrel, and the halves' cross screws.
    cap = lathe("GuardCap", [(y1 - 0.001, 0.0), (y1 - 0.001, 0.0152), (y1 + 0.0030, 0.0152), (y1 + 0.0042, 0.0138), (y1 + 0.0042, 0.0)],
                32, "Y", (0.0, 0.0, 0.0018))
    parts.append(group(cap, "steel"))
    for s in (-1.0, 1.0):
        for y in (y0 + 0.0085, y1 - 0.0085):
            parts += [group(p, "steel") for p in detail(lambda: [
                screw(f"GuardScrew{s}{y}", (s * (tx - 0.0004), y, GUARD_Z - 0.0135), _axis(s), 0.0020, 0.0005)])]
    return parts


def front_sight() -> list:
    """The front sight base: two barrel bands and a pierced tower carrying
    the post between open ears, the bayonet lug and sling loop beneath."""
    y = FRONT_Y
    tip = EYE_Z
    bands = [lathe(f"Band{k}", [(a, 0.0), (a, 0.0122), (b, 0.0122), (b, 0.0)], 32, "Y")
             for k, (a, b) in enumerate(((0.3890, 0.4000), (0.4130, 0.4250)))]
    for b in bands:
        bevel(b, 0.0008, 2)
    tower = side_profile("Tower", rounded([
        (0.3895, 0.0060, 0.0), (0.4245, 0.0060, 0.0), (0.4235, 0.0170, 0.004), (y + 0.0085, tip - 0.0165, 0.004),
        (y + 0.0085, tip - 0.0115, 0.002), (y - 0.0085, tip - 0.0115, 0.002), (y - 0.0085, tip - 0.0165, 0.004),
        (0.3895, 0.0230, 0.004)], 0.0, steps=5), -0.0052, 0.0052)
    bevel(tower, 0.0010, 2)
    window = side_profile("TowerWindow", rounded([(0.3990, 0.0165, 0.002), (0.4165, 0.0165, 0.002), (y + 0.0042, tip - 0.0200, 0.002),
                                                   (y - 0.0042, tip - 0.0200, 0.002)], 0.0, steps=4), -0.02, 0.02)
    tower = cut(tower, [window])
    parts = bands + [tower]
    for s in (-1.0, 1.0):
        # Each ear leans out from the tower and stands 4 mm over the post,
        # clear of it by more than its width.
        lo, hi = tip - 0.0145, tip + 0.0042
        ear = loft(f"Ear{s}", [
            [(s * x, y + dy, z) for x, dy in pts]
            for z, pts in ((lo, _ear(0.0034, 0.0064, 0.0078)), (tip - 0.0080, _ear(0.0060, 0.0086, 0.0072)),
                           (tip - 0.0010, _ear(0.0074, 0.0098, 0.0058)), (hi, _ear(0.0078, 0.0098, 0.0034)))])
        bevel(ear, 0.0005, 2)
        parts.append(ear)
    base = lathe("PostBase", [(tip - 0.0125, 0.0), (tip - 0.0125, 0.0032), (tip - 0.0088, 0.0032), (tip - 0.0084, 0.0028),
                              (tip - 0.0084, 0.0)], 20, "Z", (0.0, y, 0.0))
    post = side_profile("Post", [(y - 0.0012, tip - 0.0100), (y + 0.0012, tip - 0.0100), (y + 0.0010, tip), (y - 0.0010, tip)],
                        -0.0012, 0.0012)
    bevel(post, 0.0002, 1)
    parts += [base, post]
    lug = side_profile("BayonetLug", rounded([(0.4130, -0.0110, 0.0), (0.4330, -0.0110, 0.0), (0.4330, -0.0190, 0.002),
                                               (0.4130, -0.0190, 0.002)], 0.0), -0.0046, 0.0046)
    lug = cut(lug, [box(f"LugSlot{s}", (min(s * 0.003, s * 0.02), 0.41, -0.0160), (max(s * 0.003, s * 0.02), 0.44, -0.0134))
                    for s in (-1.0, 1.0)])
    bevel(lug, 0.0005, 1)
    loop = side_profile("SlingLoop", rounded([(0.3880, -0.0105, 0.0), (0.4010, -0.0105, 0.0), (0.4010, -0.0245, 0.004),
                                               (0.3880, -0.0245, 0.004)], 0.0, steps=4), -0.0020, 0.0020)
    loop = cut(loop, [side_profile("LoopHole", rounded([(0.3915, -0.0130, 0.001), (0.3975, -0.0130, 0.001),
                                                         (0.3975, -0.0212, 0.002), (0.3915, -0.0212, 0.002)], 0.0), -0.01, 0.01)])
    bevel(loop, 0.0006, 1)
    parts += [lug, loop]
    parts += detail(lambda: [pin(f"TaperPin{k}{s}", (s * 0.0118, a, -0.0030), _axis(s), 0.0014, 0.0004)
                             for s in (-1.0, 1.0) for k, a in enumerate((0.3945, 0.4190))])
    return [group(p, "sight_steel") for p in parts]


def _ear(x0: float, x1: float, half_y: float) -> list:
    return [(x0, -half_y), (x1, -half_y), (x1, half_y), (x0, half_y)]


def rear_sight() -> tuple[list, list]:
    """The folding rear sight. The base stays on the rail; the ring, its
    stem and the hinge fold flat under an optic (`RearSight`)."""
    y0, y1 = -0.0135, 0.0165
    base = side_profile("SightBase", rounded([
        (y0, RAIL_TOP - 0.0046, 0.0), (y1, RAIL_TOP - 0.0046, 0.0), (y1, RAIL_TOP + 0.0022, 0.002),
        (y1 - 0.0050, RAIL_TOP + 0.0044, 0.002), (y0, RAIL_TOP + 0.0044, 0.002)], 0.0, steps=4), -0.0116, 0.0116)
    bevel(base, 0.0008, 2)
    base = cut(base, [box("BaseChannel", (-0.0106, y0 - 0.01, RAIL_TOP - 0.006), (0.0106, y1 + 0.01, RAIL_TOP + 0.0002)),
                      bevel(box("LeafWell", (-0.0052, -0.0045, RAIL_TOP + 0.0014), (0.0052, y1 + 0.01, RAIL_TOP + 0.02)), 0.0005, 1)])
    fixed = [base]
    # The hinge's two cheeks, low beside the stem.
    for s in (-1.0, 1.0):
        x0, x1 = _span(s, 0.0054, 0.0088)
        cheek = side_profile(f"Cheek{s}", rounded([(-0.0068, RAIL_TOP + 0.0030, 0.0), (0.0068, RAIL_TOP + 0.0030, 0.0),
                                                    (0.0046, REAR_HINGE[1] + 0.0042, 0.003), (-0.0046, REAR_HINGE[1] + 0.0042, 0.003)],
                                                   0.0, steps=5), x0, x1)
        bevel(cheek, 0.0006, 2)
        fixed.append(cheek)
    fixed += detail(lambda: [screw("ClampScrew", (0.0116, 0.0105, RAIL_TOP - 0.0006), "X", 0.0024, 0.0006, slot="slot", turn=0.5),
                             screw("ClampNut", (-0.0116, 0.0105, RAIL_TOP - 0.0006), "-X", 0.0024, 0.0006)])
    hinge = lathe("Hinge", [(-0.0094, 0.0), (-0.0094, 0.0016), (0.0094, 0.0016), (0.0094, 0.0)], 18, "X",
                  (0.0, REAR_HINGE[0], REAR_HINGE[1]))
    knob = lathe("Windage", [(0.0092, 0.0), (0.0092, 0.0028), (0.0113, 0.0028), (0.0117, 0.0024), (0.0117, 0.0)], 24, "X",
                 (0.0, REAR_HINGE[0], REAR_HINGE[1]))
    knob = cut_detail(knob, lambda: [_flute(k, 14) for k in range(14)])
    t = 0.0013
    outer = APERTURE_R + 0.0012
    ring = lathe("Ring", [(-t - 0.0004, APERTURE_R), (-t - 0.0004, outer - 0.0004), (-t, outer), (t, outer),
                          (t + 0.0004, outer - 0.0004), (t + 0.0004, APERTURE_R)], 48, "Y", (0.0, REAR_HINGE[0], EYE_Z))
    bevel(ring, 0.0002, 1)
    stem = prism("Stem", rounded([(-0.0037, REAR_HINGE[1] - 0.0028, 0.001), (0.0037, REAR_HINGE[1] - 0.0028, 0.001),
                                  (0.0037, REAR_HINGE[1] + 0.0040, 0.002), (0.0019, EYE_Z - outer - 0.0010, 0.003),
                                  (0.0019, EYE_Z - APERTURE_R - 0.0006, 0.0), (-0.0019, EYE_Z - APERTURE_R - 0.0006, 0.0),
                                  (-0.0019, EYE_Z - outer - 0.0010, 0.003), (-0.0037, REAR_HINGE[1] + 0.0040, 0.002)],
                                 0.0, steps=4), REAR_HINGE[0] - t, REAR_HINGE[0] + t)
    bevel(stem, 0.0004, 1)
    leaf = [hinge, knob, ring, stem]
    return [group(p, "sight_steel") for p in fixed], [group(p, "sight_steel") for p in leaf]


def _flute(k: int, count: int):
    f = box(f"KnobFlute{k}", (0.0096, -0.0003, 0.0026), (0.02, 0.0003, 0.006))
    f.data.transform(Matrix.Translation((0.0, REAR_HINGE[0], REAR_HINGE[1])) @ Matrix.Rotation(2.0 * np.pi * k / count, 4, "X"))
    return f


# --- Stock and magazine -------------------------------------------------------


def stock() -> list:
    """The buffer tube with its positions, the castle nut and end plate, and
    a collapsible stock: a sleeve round the tube with a slim web down to the
    toe, a rubber pad and the adjustment lever."""
    tube = lathe("Tube", [(STOCK[1] + 0.03, 0.0), (STOCK[1] + 0.03, TUBE_R - 0.001), (STOCK[1] + 0.031, TUBE_R), (-0.038, TUBE_R),
                          (-0.038, 0.0)], 36, "Y")
    rail = _bar("TubeRail", STOCK[1] + 0.03, -0.055, -TUBE_R - 0.0050, -TUBE_R + 0.004, -0.0048, 0.0048, 0.0008)
    rail = cut_detail(rail, lambda: [lathe(f"Position{k}", [(-0.03, 0.0), (-0.03, 0.0023), (0.0, 0.0023), (0.0, 0.0)], 14, "Z",
                                           (0.0, -0.066 - k * 0.012, -TUBE_R + 0.001)) for k in range(3)])
    nut = lathe("CastleNut", [(-0.0525, 0.0), (-0.0525, 0.0176), (-0.0455, 0.0176), (-0.0445, 0.0166), (-0.0445, 0.0)], 40, "Y")
    bevel(nut, 0.0004, 1)
    nut = cut(nut, [_spun(box(f"Notch{k}", (-0.0026, -0.0560, 0.0152), (0.0026, -0.0490, 0.025)), k + 0.5, 4) for k in range(4)])
    plate = prism("EndPlate", superellipse(0.0, -0.0030, 0.0160, 0.0200, 32, 3.0), -0.0440, -0.0400)
    bevel(plate, 0.0005, 1)
    parts = [group(tube, "receiver"), group(rail, "receiver"), group(nut, "steel"), group(plate, "steel")]
    y0, y1 = STOCK
    sleeve = prism("StockSleeve", superellipse(0.0, 0.0005, 0.0196, 0.0215, 36, 3.4), y1, y0)
    bevel(sleeve, 0.0016, 3)
    web = side_profile("StockWeb", rounded([(y0 - 0.004, -0.0120, 0.0), (y0 - 0.004, -0.0290, 0.004), (y0 - 0.050, -0.0340, 0.012),
                                             (y1 + 0.032, -0.0920, 0.012), (y1 + 0.006, -0.1060, 0.004), (y1, -0.1060, 0.0),
                                             (y1, -0.0120, 0.0)], 0.0, steps=6), -0.0128, 0.0128)
    bevel(web, 0.0030, 3)
    window = side_profile("StockWindow", rounded([(y0 - 0.070, -0.0330, 0.004), (y1 + 0.014, -0.0330, 0.004),
                                                   (y1 + 0.014, -0.0800, 0.004), (y1 + 0.028, -0.0790, 0.005)], 0.0, steps=5),
                          -0.03, 0.03)
    web = cut(web, [window])
    web = cut_detail(web, lambda: [box(f"WebLine{s}{k}", (_span(s, 0.0122, 0.03)[0], y1 + 0.004, -0.100 + k * 0.004),
                                       (_span(s, 0.0122, 0.03)[1], y1 + 0.012, -0.0984 + k * 0.004)) for s in (-1.0, 1.0) for k in range(16)])
    lever = side_profile("StockLever", rounded([(y0 - 0.002, -0.0255, 0.0), (y0 - 0.034, -0.0290, 0.002), (y0 - 0.034, -0.0350, 0.002),
                                                 (y0 - 0.002, -0.0330, 0.003)], 0.0, steps=3), -0.0060, 0.0060)
    bevel(lever, 0.0008, 2)
    pad_rings = []
    for y, grow in ((y1 + 0.0004, 0.0004), (y1 - 0.0070, 0.0010), (BUTT_Y + 0.0030, 0.0008), (BUTT_Y, -0.0020)):
        pad_rings.append([(x, y, z) for x, z in superellipse(0.0, -0.0425, 0.0196 + grow, 0.0650 + grow, 40, 4.5)])
    pad = loft("Pad", pad_rings, organic=True)
    pad = cut_detail(pad, lambda: grooves("PadGroove", 13, (0.0, BUTT_Y - 0.001, -0.098), (0.0, 0.0, 0.0092), (0.06, 0.0035, 0.0030)))
    # The butt plate that joins the sleeve and the web to the pad.
    plate2 = prism("ButtPlate", superellipse(0.0, -0.0425, 0.0190, 0.0642, 40, 4.5), y1 - 0.0005, y1 + 0.0060)
    bevel(plate2, 0.0010, 2)
    parts += [group(p, "polymer") for p in (sleeve, web, plate2)] + [group(lever, "steel"), group(pad, "rubber")]
    return parts


def _mag_axis(d: float) -> tuple[float, float, float]:
    """The magazine's centre (y, z) and lean `d` metres down it: straight in
    the well, then curving forward."""
    y, z, lean = MAG_TOP[0], MAG_TOP[1], np.radians(3.0)
    step = 0.001
    s = 0.0
    while s < d - 1e-9:
        ds = min(step, d - s)
        if s > 0.052:
            lean += ds * 3.1
        y += np.sin(lean) * ds
        z -= np.cos(lean) * ds
        s += ds
    return y, z, lean


def magazine() -> tuple[object, object]:
    """A 30-round aluminium magazine: a box straight in the well and curved
    below it, pressed ribs down its sides, the floor plate, and the top
    rounds between its lips."""
    length = 0.1790

    def ring(d: float, grow: float = 0.0, half: float = MAG_HALF, y_from: float = -1.0, y_to: float = 1.0) -> list:
        cy, cz, lean = _mag_axis(d)
        out = []
        for x, u in superellipse(0.0, 0.0, half + grow, 1.0, 28, 10.0):
            u = y_from + (u + 1.0) / 2.0 * (y_to - y_from)
            v = u * (MAG_DEPTH + grow)
            out.append((x, cy + np.cos(lean) * v, cz + np.sin(lean) * v))
        return out

    ds = [0.0, 0.052] + list(np.linspace(0.066, length, 9))
    body = loft("MagazineBody", list(reversed([ring(d) for d in ds])))
    bevel(body, 0.0007, 1)
    # The mouth, open on the top rounds.
    body = cut(body, [box("MagMouth", (-0.0072, MAG_TOP[0] - 0.0265, MAG_TOP[1] - 0.0100), (0.0072, MAG_TOP[0] + 0.0270, MAG_TOP[1] + 0.01))])
    parts = [body]
    # Pressed ribs along each side, following the curve.
    for s in (-1.0, 1.0):
        for k, (u, d0, d1) in enumerate(((-0.52, 0.060, length - 0.010), (0.02, 0.060, length - 0.010), (0.56, 0.060, length - 0.010))):
            rows = []
            for d in np.linspace(d0, d1, 9):
                cy, cz, lean = _mag_axis(d)
                row = []
                for x, w in ((MAG_HALF - 0.0006, -0.0040), (MAG_HALF + 0.0009, -0.0024), (MAG_HALF + 0.0009, 0.0024), (MAG_HALF - 0.0006, 0.0040)):
                    v = u * MAG_DEPTH + w
                    row.append((s * x, cy + np.cos(lean) * v, cz + np.sin(lean) * v))
                rows.append(row)
            rib = loft(f"MagRib{s}{k}", rows)
            parts.append(rib)
    floor = loft("MagFloor", list(reversed([ring(length - 0.0004, 0.0012), ring(length + 0.0044, 0.0012)])))
    bevel(floor, 0.0007, 1)
    parts.append(floor)
    for p in parts:
        group(p, "magazine")
    # The top two rounds, staggered.
    rounds = []
    for k, (x, z) in enumerate(((0.0022, MAG_TOP[1] + 0.0010), (-0.0022, MAG_TOP[1] - 0.0062))):
        a = MAG_TOP[0] - 0.0262
        case = lathe(f"Case{k}", [(a, 0.0), (a, 0.0044), (a + 0.0012, 0.0047), (a + 0.0016, 0.0040), (a + 0.0028, 0.0047),
                                  (a + 0.0360, 0.0044), (a + 0.0400, 0.0032), (a + 0.0445, 0.0031), (a + 0.0445, 0.0)], 20, "Y", (x, 0.0, z))
        bullet = lathe(f"Bullet{k}", [(a + 0.0440, 0.0), (a + 0.0440, 0.0028), (a + 0.0480, 0.0026), (a + 0.0525, 0.0014), (a + 0.0545, 0.0)],
                       16, "Y", (x, 0.0, z))
        rounds += [group(case, "brass"), group(bullet, "copper")]
    return join("Magazine", parts), join("Rounds", rounds)


# --- Assembly -----------------------------------------------------------------


def build() -> tuple[dict, dict]:
    """The nodes (in view space, each with its pivot as its origin) and the
    markers (Blender view space)."""
    fixed, leaf = rear_sight()
    body = upper() + lower() + pistol_grip() + barrel() + handguard() + front_sight() + fixed + stock()
    mag, rounds = magazine()
    view = view_matrix()
    nodes = {
        "Body": join("Body", body),
        "Magazine": mag,
        "Magazine/Rounds": rounds,
        "BoltCarrier": bolt_carrier(),
        "ChargingHandle": charging_handle(),
        "DustCover": dust_cover(),
        "Selector": selector(),
        "Trigger": trigger(),
        "RearSight": join("RearSight", leaf),
    }
    pivots = {
        "Trigger": Vector((0.0, *TRIGGER_PIVOT)),
        "Selector": Vector((-LOWER_HALF, *SELECTOR_AT)),
        "RearSight": Vector((0.0, *REAR_HINGE)),
    }
    origins = {}
    for path, obj in nodes.items():
        obj.data.transform(view)
        name = path.split("/")[-1]
        if path == "Body":
            origin = Vector()
        elif name in pivots:
            origin = view @ pivots[name]
        else:
            co = [v.co for v in obj.data.vertices]
            origin = (Vector([min(c[i] for c in co) for i in range(3)])
                      + Vector([max(c[i] for c in co) for i in range(3)])) * 0.5
        obj.data.transform(Matrix.Translation(-origin))
        origins[path] = origin
    for path, obj in nodes.items():
        if "/" in path:
            parent = path.rsplit("/", 1)[0]
            obj.parent = nodes[parent]
            obj.location = origins[path] - origins[parent]
        else:
            obj.location = origins[path]
    spare = nodes["Magazine"].copy()
    spare.data = nodes["Magazine"].data.copy()
    spare.name = "MagazineSpare"
    bpy.context.scene.collection.objects.link(spare)
    spare_rounds = nodes["Magazine/Rounds"].copy()
    spare_rounds.data = nodes["Magazine/Rounds"].data.copy()
    spare_rounds.name = "RoundsSpare"
    bpy.context.scene.collection.objects.link(spare_rounds)
    spare_rounds.parent = spare
    nodes["MagazineSpare"] = spare
    nodes["MagazineSpare/RoundsSpare"] = spare_rounds
    # Where the earlier model had them (view space).
    markers = {
        "Muzzle": Vector((0.0, 0.5899, -0.0628)),
        "Ejection": Vector((0.0164, 0.0728, -0.0511)),
        "OpticMount": Vector((0.0, 0.0868, -0.0267)),
        "GripRight": Vector((0.0, -0.0275, -0.1445)),
        "GripLeft": Vector((0.0, 0.2619, -0.0741)),
        "ChargingHandle": Vector((0.0, -0.0380, -0.0340)),
    }
    return nodes, markers


# Where hands hold it (`weapon_finish` `handled`) and where it rubs.
HANDLED = {"GripRight": 0.062, "GripLeft": 0.09, "ChargingHandle": 0.028}
RUBBED = {"Muzzle": 0.05}


def rub_points() -> dict:
    """More places it rubs, in view space: the magazine well's lips, the
    magazine's floor, the trigger guard, the deflector (struck by every
    case), and the stock's toe and heel."""
    view = view_matrix()
    return {
        "MagWell": (view @ Vector((0.0, 0.119, -0.067)), 0.032),
        "MagFloor": (view @ Vector((0.0, 0.150, -0.185)), 0.040),
        "Guard": (view @ Vector((0.0, 0.050, -0.073)), 0.028),
        "Deflector": (view @ Vector((0.021, 0.066, 0.002)), 0.012),
        "Toe": (view @ Vector((0.0, BUTT_Y, -0.105)), 0.035),
    }


FINISH = {
    "default": "receiver",
    "unwrap": True,
    "seam_fix": "edges",
    "uv_margin": 4.0,
    "scans": True,
    "wear_radius": 0.0022,
    "wear_gain": 2.0,
    "edge_blur": 2,
    "scratch_depth": 0.15,
    "scan_gain": {"steel": 0.35, "muzzle": 0.6},
    "breakup": {"receiver": 0.2, "guard": 0.2, "sight_steel": 0.03},
    # More texels where the player looks: from the eye along the receivers.
    "density": {"eye": (0.0, -0.09, 0.0), "near": 0.22, "floor": 0.55, "under": 0.75, "behind": (-0.11, 0.45)},
    "zones": [
        {"zone": z, "parts": [z]}
        for z in ("receiver", "guard", "cover", "grip", "steel", "muzzle", "sight_steel", "polymer", "rubber", "bolt",
                  "magazine", "brass", "copper")
    ],
    "markings": [
        {"text": "SAFE", "at": (0.0300, -0.0195), "size": 0.0032},
        {"text": "SEMI", "at": (0.0077, -0.0085), "size": 0.0032},
        {"text": "AUTO", "at": (-0.0120, -0.0290), "size": 0.0032},
        {"text": "M4A1 CARBINE\nCAL 5.56 MM", "at": (0.1050, -0.0350), "size": 0.0062},
        {"text": "SN 2611-0312", "at": (0.1050, -0.0500), "size": 0.0040},
    ],
}
