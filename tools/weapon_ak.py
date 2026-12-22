"""Models the AK-47 and the KR-12 in Blender from real dimensions. Imported by
tools/build_weapons.py, which paints them (tools/weapon_finish.py) and
exports them like the other weapons. They replace a source pack's rifle whose
receivers were flat plates under cloudy white patches and whose rear sight
was a block that filled the aimed picture.

One Kalashnikov action, two rifles (our own furniture and markings):

- `ak47`: a milled receiver in worn black paint with laminated wood
  furniture, a ribbed steel magazine and a slant brake;
- `kr12`: the modernised battle rifle: the same action with a vented polymer
  handguard, a ribbed polymer grip, a skeleton stock with a rubber pad, a
  polymer magazine with window ribs, and a ported brake.

Both have the ribbed dust cover, the tangent rear sight, the gas tube and
block, the cleaning rod, the hooded front sight, the safety lever and the
carrier with its handle showing in the port.

The rear sight's leaf narrows to a small notched head with sloped shoulders:
in the aimed picture only the notch and the post stand on the line, and the
target is clear to both sides of them.

Each part is built twice (see weapon_shapes `HIGH`): the game mesh, and a
high-detail twin baked onto it.

View space: metres; the rear notch at the origin, +Y toward the muzzle, the
front post's tip level with it. The sight line, the muzzle, the port and the
grips are where the earlier models had them, so aiming, recoil, the hands and
the soldiers' hit zones did not move.

Nodes: `Body`, `Magazine` with `Magazine/Rounds`, the spare magazine,
`ChargingHandle` (the carrier with its handle), `Selector`, `Trigger`,
`MagRelease` and `OpticRail` (shown under an optic).
"""

from __future__ import annotations

import bpy
import numpy as np
from mathutils import Matrix, Vector

from weapon_m870 import rounded
from weapon_sg12 import picatinny, prism
from weapon_shapes import (bevel, boolean, box, cut, cut_detail, detail, group, grooves, join, lathe, loft, pin, screw,
                           side_profile, superellipse)

HIGH_DETAIL = True

BORE_Z = -0.0412
FRONT_Y = 0.3884
MUZZLE_Y = 0.4295
# The receiver: rear, front, half width, the top of its walls, its bottom.
RECEIVER = (-0.2460, 0.0180)
HALF = 0.0157
WALL_TOP = -0.0420
FLOOR = -0.0775
# The dust cover's top, where the aimed eye looks along it.
COVER_TOP = -0.0150
PORT = (-0.0640, 0.0100)
# The lower handguard, and its half width.
GUARD = (0.0190, 0.1620)
GAS_Z = -0.0205
GAS_BLOCK = (0.2560, 0.2900)
GRIP_AT = (-0.1718, -0.1305)
GRIP_RAKE = np.radians(25.0)
MAG_TOP = (-0.0440, -0.0545)
MAG_HALF = 0.0128
MAG_DEPTH = 0.0335
TRIGGER_PIVOT = (-0.1222, -0.0782)
SELECTOR_PIVOT = (-0.1545, -0.0560)
RELEASE_PIVOT = (-0.0840, -0.0820)
BUTT_Y = -0.4510


def view_matrix() -> Matrix:
    return Matrix.Identity(4)


def _span(s: float, a: float, b: float) -> tuple[float, float]:
    return tuple(sorted((s * a, s * b)))


def _axis(s: float) -> str:
    return "X" if s > 0 else "-X"


def _bar(name: str, y0: float, y1: float, z0: float, z1: float, x0: float, x1: float, soft: float = 0.0006):
    return bevel(box(name, (min(x0, x1), y0, z0), (max(x0, x1), y1, z1)), soft, 2)


def _rivet(name: str, y: float, z: float, s: float, r: float = 0.0030):
    head = lathe(name, [(-0.0006, 0.0), (-0.0006, r), (0.0003, r), (0.0010, r * 0.75), (0.0013, 0.0)], 20, "X")
    head.data.transform(Matrix.Translation((s * HALF, y, z)) @ Matrix.Scale(s, 4, (1.0, 0.0, 0.0)))
    if s < 0:
        head.data.flip_normals()
    return head


# --- The receiver -------------------------------------------------------------


def receiver(kr: bool) -> list:
    y0, y1 = RECEIVER
    body = side_profile("Receiver", rounded([
        (y0, WALL_TOP, 0.002), (y1, WALL_TOP, 0.0), (y1, FLOOR + 0.006, 0.003), (0.0050, FLOOR, 0.003),
        (-0.1640, FLOOR, 0.0), (-0.2280, -0.0790, 0.004), (y0, -0.0730, 0.005)], 0.0, steps=4), -HALF, HALF)
    bevel(body, 0.0011, 2)
    well = box("Well", (-MAG_HALF - 0.0012, MAG_TOP[0] - 0.0360, -0.09), (MAG_HALF + 0.0012, MAG_TOP[0] + 0.0390, -0.0535))
    port = box("PortCut", (0.0040, PORT[0], -0.0505), (0.03, PORT[1], -0.03))
    body = cut(body, [well, port])
    # The milled lightening pocket over the magazine on each side (the
    # AK-47's), or a stamped wall's dimple (the KR-12's).
    pockets = []
    for s in (-1.0, 1.0):
        x0, x1 = _span(s, HALF - 0.0011, HALF + 0.01)
        a, b = (-0.0720, -0.0060) if not kr else (-0.0560, -0.0260)
        pockets.append(bevel(box(f"Pocket{s}", (x0, a, -0.0725), (x1, b, -0.0585)), 0.0015, 3))
    body = cut(body, pockets)

    def lines() -> list:
        out = []
        for s in (-1.0, 1.0):
            x0, x1 = _span(s, HALF - 0.0003, HALF + 0.001)
            out.append(box(f"Step{s}", (x0, y0 + 0.004, -0.0462), (x1, y1 - 0.004, -0.0458)))
            out.append(box(f"Trunnion{s}", (x0, -0.2250, -0.0760), (x1, -0.2246, -0.0470)))
        return out

    body = cut_detail(body, lines)
    parts = [group(body, "ak_paint")]
    # The top rails the cover sits on.
    for s in (-1.0, 1.0):
        rail = _bar(f"TopRail{s}", y0 + 0.002, y1, WALL_TOP - 0.0015, WALL_TOP + 0.0022, s * (HALF - 0.0040), s * (HALF - 0.0002), 0.0006)
        if s > 0:
            rail = cut(rail, [box("RailPort", (0.0, PORT[0], -0.05), (0.03, PORT[1], -0.03))])
        parts.append(group(rail, "ak_paint"))
    # Rivets and pins: trunnions, trigger group, stop.
    rivets = [(0.0060, -0.0530), (0.0060, -0.0660), (-0.2340, -0.0540), (-0.2340, -0.0650)]
    if kr:
        rivets += [(-0.0140, -0.0530), (-0.2120, -0.0600)]
    for s in (-1.0, 1.0):
        for k, (y, z) in enumerate(rivets):
            parts.append(group(_rivet(f"Rivet{s}{k}", y, z, s), "ak_paint"))
        for k, (y, z, r) in enumerate(((-0.1222, -0.0655, 0.0026), (-0.1405, -0.0590, 0.0026), (-0.1000, -0.0560, 0.0020))):
            parts += [group(p, "ak_steel") for p in detail(lambda: [pin(f"Axis{s}{k}", (s * HALF, y, z), _axis(s), r, 0.0005)])]
    # The scope-rail plate's place on the left is bare on both; the selector's
    # stops on the right are stamped dimples.
    parts += [group(p, "ak_steel") for p in detail(lambda: [
        lathe("LeverStop", [(-0.0005, 0.0), (-0.0005, 0.0016), (0.0006, 0.0012), (0.0008, 0.0)], 14, "X", (HALF, -0.0560, -0.0690))])]
    return parts


def dust_cover(kr: bool) -> list:
    """The pressed cover: a slim arch with its reinforcing ribs, stepped down
    at the front, and the recoil guide's button through its rear."""
    y0, y1 = RECEIVER[0] + 0.0010, -0.0230

    def arch(half: float, top: float, y: float, base: float = WALL_TOP + 0.0004) -> list:
        n = 22 if not _high() else 44
        out = []
        for k in range(n + 1):
            a = np.pi * k / n
            c, s = np.cos(a), np.sin(a)
            out.append((half * np.sign(c) * abs(c) ** (2.0 / 2.7), y, base + (top - base) * abs(s) ** (2.0 / 2.3)))
        return out

    half = HALF + 0.0004
    rings = [arch(half - 0.0016, COVER_TOP - 0.0080, y0), arch(half - 0.0004, COVER_TOP - 0.0026, y0 + 0.0030),
             arch(half, COVER_TOP - 0.0006, y0 + 0.0090), arch(half, COVER_TOP, y0 + 0.0170), arch(half, COVER_TOP, y1)]
    cover = loft("Cover", rings)
    port = box("CoverPort", (0.0060, PORT[0] - 0.0010, -0.06), (0.03, 0.02, -0.0290))
    bevel(port, 0.0016, 2)
    cover = cut(cover, [port])
    parts = [group(cover, "ak_cover")]
    # Raised ribs pressed across it (a KR-12's cover is smooth but for two).
    places = (-0.1960, -0.1560, -0.1160, -0.0800) if not kr else (-0.1960, -0.0860)
    for k, y in enumerate(places):
        rib = loft(f"CoverRib{k}", [arch(half, COVER_TOP, y - 0.0052), arch(half + 0.0008, COVER_TOP + 0.0008, y - 0.0026),
                                    arch(half + 0.0008, COVER_TOP + 0.0008, y + 0.0026), arch(half, COVER_TOP, y + 0.0052)])
        if y > PORT[0] - 0.01:
            rib = cut(rib, [box("RibPort", (0.0060, PORT[0] - 0.0010, -0.06), (0.03, 0.02, -0.0290))])
        parts.append(group(rib, "ak_cover"))
    button = lathe("GuideButton", [(-0.0040, 0.0), (-0.0040, 0.0040), (0.004, 0.0040), (0.004, 0.0)], 24, "Y", (0.0, y0, -0.0335))
    bevel(button, 0.0005, 1)
    button = cut_detail(button, lambda: grooves("ButtonSerr", 4, (0.0, y0 - 0.0040, -0.0359), (0.0, 0.0, 0.0016), (0.01, 0.0010, 0.0006)))
    parts.append(group(button, "ak_steel"))
    return parts


def _high() -> bool:
    import weapon_shapes

    return weapon_shapes.HIGH


def rear_sight(kr: bool) -> list:
    """The sight block over the chamber and the tangent leaf on it."""
    block = side_profile("SightBlock", rounded([
        (-0.0230, -0.0440, 0.0), (0.0350, -0.0440, 0.0), (0.0350, -0.0190, 0.003), (0.0260, -0.0150, 0.004), (0.0120, -0.0150, 0.004),
        (-0.0060, -0.0195, 0.004), (-0.0230, -0.0195, 0.002)], 0.0, steps=5), -0.0128, 0.0128)
    bevel(block, 0.0014, 2)
    # The trough the leaf's spring lies in.
    block = cut(block, [bevel(box("Trough", (-0.0052, -0.03, -0.0225), (0.0052, 0.0245, -0.01)), 0.0005, 1)])
    parts = [group(block, "ak_paint")]
    for s in (-1.0, 1.0):
        x0, x1 = _span(s, 0.0062, 0.0102)
        cheek = side_profile(f"LeafCheek{s}", rounded([(0.0240, -0.0180, 0.0), (0.0350, -0.0180, 0.0), (0.0350, -0.0100, 0.0040), (0.0262, -0.0088, 0.0040)],
                                                       0.0, steps=5), x0, x1)
        bevel(cheek, 0.0006, 2)
        parts.append(group(cheek, "ak_paint"))
    # The leaf: a ramp from its hinge up to a small head at the notch.
    leaf = side_profile("Leaf", [(0.0310, -0.0150), (0.0310, -0.0118), (0.0060, -0.0052), (0.0012, -0.0050), (0.0012, -0.0098), (0.0060, -0.0098)],
                        -0.0050, 0.0050)
    bevel(leaf, 0.0004, 1)
    leaf = cut_detail(leaf, lambda: [_tilt(box(f"Range{k}", (-0.02 if k % 2 else 0.0010, 0.0085 + k * 0.0027, -0.0004), (0.02 if not k % 2 else -0.0010, 0.0089 + k * 0.0027, 0.004)))
                                     for k in range(8)])
    slider = _bar("Slider", 0.0110, 0.0180, -0.0148, -0.0075, -0.0074, 0.0074, 0.0008)
    slider = cut_detail(slider, lambda: grooves("SliderSerrL", 4, (-0.0076, 0.0122, -0.0110), (0.0, 0.0015, 0.0), (0.0012, 0.0006, 0.02))
                        + grooves("SliderSerrR", 4, (0.0076, 0.0122, -0.0110), (0.0, 0.0015, 0.0), (0.0012, 0.0006, 0.02)))
    # Its head, seen from behind: a low plate with sloped shoulders, the
    # notch cut in the middle.
    outline = rounded([(-0.0078, -0.0098, 0.001), (0.0078, -0.0098, 0.001), (0.0078, -0.0052, 0.0016), (0.0040, 0.0004, 0.0014),
                       (0.0017, 0.0004, 0.0), (0.0017, -0.0016, 0.0016), (0.0, -0.0028, 0.0010), (-0.0017, -0.0016, 0.0016), (-0.0017, 0.0004, 0.0),
                       (-0.0040, 0.0004, 0.0014), (-0.0078, -0.0052, 0.0016)], 0.0, steps=5)
    head = prism("LeafHead", outline, -0.0016, 0.0016)
    bevel(head, 0.0002, 1)
    hinge = lathe("LeafHinge", [(-0.0106, 0.0), (-0.0106, 0.0019), (0.0106, 0.0019), (0.0106, 0.0)], 18, "X", (0.0, 0.0305, -0.0134))
    parts += [group(p, "sight_steel") for p in (leaf, slider, head, hinge)]
    return parts


def _tilt(obj):
    """Lies a range mark on the leaf's sloping top."""
    a = np.arctan2(-0.0118 + 0.0052, 0.0310 - 0.0060)
    obj.data.transform(Matrix.Translation((0.0, 0.0060, -0.0052)) @ Matrix.Rotation(a, 4, "X") @ Matrix.Translation((0.0, -0.0060, 0.0)))
    return obj


# --- Barrel, gas system, front sight ------------------------------------------


def barrel(kr: bool) -> list:
    tube = lathe("Barrel", [(0.0150, 0.0), (0.0150, 0.0105), (GUARD[1] + 0.018, 0.0105), (GUARD[1] + 0.020, 0.0077), (0.4080, 0.0077), (0.4080, 0.0)],
                 32, "Y", (0.0, 0.0, BORE_Z))
    parts = [group(tube, "ak_steel")]
    gas = lathe("GasTube", [(GUARD[1] + 0.006, 0.0), (GUARD[1] + 0.006, 0.0086), (GUARD[1] + 0.012, 0.0086), (GUARD[1] + 0.014, 0.0076),
                            (GAS_BLOCK[0] - 0.010, 0.0076), (GAS_BLOCK[0] - 0.008, 0.0088), (GAS_BLOCK[0] + 0.004, 0.0088), (GAS_BLOCK[0] + 0.004, 0.0)],
                32, "Y", (0.0, 0.0, GAS_Z))
    # Flutes pressed in the tube, and its vent holes.
    gas = cut_detail(gas, lambda: [lathe(f"GasVent{s}{k}", [(0.0, 0.0), (0.0, 0.0018), (0.02, 0.0018), (0.02, 0.0)], 14, "X",
                                         (0.0 if s > 0 else -0.02, GAS_BLOCK[0] - 0.024 - k * 0.0085, GAS_Z)) for s in (-1.0, 1.0) for k in range(3)])
    parts.append(group(gas, "ak_steel"))
    y0, y1 = GAS_BLOCK
    block = side_profile("GasBlock", rounded([
        (y0, BORE_Z - 0.0115, 0.002), (y1 - 0.006, BORE_Z - 0.0115, 0.002), (y1 - 0.006, BORE_Z + 0.0050, 0.003), (y1, GAS_Z - 0.006, 0.003),
        (y1, GAS_Z + 0.0080, 0.004), (y0 + 0.002, GAS_Z + 0.0088, 0.003), (y0, BORE_Z + 0.010, 0.004)], 0.0, steps=5), -0.0102, 0.0102)
    bevel(block, 0.0022, 3)
    parts.append(group(block, "ak_paint"))
    plug = lathe("GasPlug", [(y1 - 0.002, 0.0), (y1 - 0.002, 0.0058), (y1 + 0.0025, 0.0058), (y1 + 0.0032, 0.0048), (y1 + 0.0032, 0.0)], 20, "Y",
                 (0.0, 0.0, GAS_Z + 0.0004))
    parts.append(group(plug, "ak_steel"))
    parts += [group(p, "ak_steel") for p in detail(lambda: [pin(f"GasPin{s}{k}", (s * 0.0102, y, BORE_Z - 0.0010 + k * 0.0), _axis(s), 0.0017, 0.0004)
                                                            for s in (-1.0, 1.0) for k, y in enumerate((y0 + 0.007, y1 - 0.013))])]
    # The sling loop on the block's left and the cleaning rod underneath.
    loop = _bar("SlingLoop", y0 + 0.006, y0 + 0.022, BORE_Z - 0.0200, BORE_Z - 0.0100, -0.0115, -0.0090, 0.0008)
    loop = cut(loop, [bevel(box("LoopHole", (-0.02, y0 + 0.0085, BORE_Z - 0.0178), (0.0, y0 + 0.0195, BORE_Z - 0.0122)), 0.0010, 2)])
    parts.append(group(loop, "ak_steel"))
    rod = lathe("CleaningRod", [(GUARD[1], 0.0), (GUARD[1], 0.0022), (0.3990, 0.0022), (0.3990, 0.0030), (0.4060, 0.0030), (0.4068, 0.0020), (0.4068, 0.0)],
                14, "Y", (0.0, 0.0, BORE_Z - 0.0152))
    parts.append(group(rod, "ak_steel"))
    parts += brake(kr)
    return parts


def brake(kr: bool) -> list:
    z = BORE_Z
    if kr:
        # A ported brake: two chambers, open at the sides.
        r = 0.0118
        shell = lathe("Brake", [(0.4010, 0.0), (0.4010, r - 0.0010), (0.4020, r), (MUZZLE_Y - 0.0012, r), (MUZZLE_Y, r - 0.0012), (MUZZLE_Y, 0.0050),
                                (0.4120, 0.0050), (0.4120, 0.0)], 36, "Y", (0.0, 0.0, z))
        ports = [bevel(box(f"BrakePort{k}", (-0.02, a, z - 0.0052), (0.02, a + 0.0062, z + 0.0060)), 0.0012, 2) for k, a in enumerate((0.4085, 0.4185))]
        shell = cut(shell, ports)
        shell = cut_detail(shell, lambda: [lathe(f"BrakeTop{k}", [(0.003, 0.0), (0.003, 0.0013), (0.02, 0.0013), (0.02, 0.0)], 14, "Z", (dx, a, z))
                                           for k, (dx, a) in enumerate(((0.0, 0.4115), (0.0, 0.4215)))])
        return [group(shell, "muzzle")]
    # The slant brake: a collar cut across at an angle, its lower lip long.
    r = 0.0106
    shell = lathe("Brake", [(0.4030, 0.0), (0.4030, r - 0.0008), (0.4040, r), (0.4290, r), (MUZZLE_Y, r - 0.0004), (MUZZLE_Y, 0.0072), (0.4120, 0.0072),
                            (0.4100, 0.0042), (0.4100, 0.0)], 36, "Y", (0.0, 0.0, z))
    slant = box("Slant", (-0.03, 0.0, -0.03), (0.03, 0.04, 0.03))
    slant.data.transform(Matrix.Translation((0.0, 0.4205, z)) @ Matrix.Rotation(np.radians(34.0), 4, "X") @ Matrix.Translation((0.0, 0.0010, 0.0)))
    shell = cut(shell, [slant])
    shell = cut_detail(shell, lambda: [box("DetentSlot", (-0.0014, 0.4020, z - 0.02), (0.0014, 0.4070, z - r + 0.0010))])
    return [group(shell, "muzzle")]


def front_sight() -> list:
    """The front sight block on the barrel: a neck up to the post between
    two ears that curve in over it, open at the top."""
    y = FRONT_Y
    z = BORE_Z
    band = lathe("FrontBand", [(y - 0.0145, 0.0), (y - 0.0145, 0.0112), (y + 0.0120, 0.0112), (y + 0.0120, 0.0)], 32, "Y", (0.0, 0.0, z))
    bevel(band, 0.0010, 2)
    neck = side_profile("FrontNeck", rounded([(y - 0.0125, z + 0.0050, 0.0), (y + 0.0100, z + 0.0050, 0.0), (y + 0.0062, -0.0150, 0.005), (y + 0.0062, -0.0090, 0.001),
                                               (y - 0.0062, -0.0090, 0.001), (y - 0.0062, -0.0150, 0.005)], 0.0, steps=5), -0.0052, 0.0052)
    bevel(neck, 0.0012, 2)
    rodhole = _bar("RodLug", y - 0.0130, y + 0.0040, z - 0.0190, z - 0.0090, -0.0046, 0.0046, 0.0012)
    parts = [band, neck, rodhole]
    for s in (-1.0, 1.0):
        pts_out, pts_in = [], []
        for t in np.linspace(np.radians(208.0), np.radians(388.0) - np.radians(62.0), 13 if not _high() else 25):
            # A quarter ring round the post's axis, its middle 1.5 mm under the tip.
            c, d = np.cos(t), np.sin(t)
            pts_out.append((0.0088 * -c, -0.0012 + 0.0092 * d))
            pts_in.append((0.0066 * -c, -0.0012 + 0.0070 * d))
        ring = []
        for a, b in zip(np.linspace(-np.pi / 2 + 0.42, np.radians(62.0), 13), range(13)):
            ring.append((np.cos(a), np.sin(a)))
        outer = [(s * 0.0090 * c, -0.0012 + 0.0086 * d) for c, d in ring]
        inner = [(s * 0.0068 * c, -0.0012 + 0.0066 * d) for c, d in ring]
        ear = prism(f"FrontEar{s}", outer + list(reversed(inner)), y - 0.0056, y + 0.0056)
        bevel(ear, 0.0004, 1)
        parts.append(ear)
    drum = lathe("PostDrum", [(-0.0100, 0.0), (-0.0100, 0.0036), (-0.0066, 0.0036), (-0.0060, 0.0030), (-0.0060, 0.0)], 20, "Z", (0.0, y, 0.0))
    post = lathe("Post", [(-0.0070, 0.0), (-0.0070, 0.0014), (0.0, 0.0014), (0.0, 0.0)], 16, "Z", (0.0, y, 0.0))
    parts += [drum, post]
    parts += detail(lambda: [pin(f"FrontPin{s}{k}", (s * 0.0108, a, z), _axis(s), 0.0016, 0.0004) for s in (-1.0, 1.0) for k, a in enumerate((y - 0.0085, y + 0.0060))])
    return [group(p, "sight_steel") for p in parts]


# --- Furniture ------------------------------------------------------------------


def handguards(kr: bool) -> list:
    y0, y1 = GUARD
    zone = "polymer_guard" if kr else "laminate"
    count = 40

    def lower(y: float) -> list:
        t = (y - y0) / (y1 - y0)
        # The issue handguard's swell a third of the way along (a KR-12's
        # sides run straight).
        swell = np.exp(-(((t - 0.36) / 0.22) ** 2))
        half = (0.0196 + 0.0030 * swell + 0.0012 * t) if not kr else 0.0230
        bottom = (-0.0688 - 0.0032 * np.exp(-(((t - 0.22) / 0.25) ** 2)) - 0.0004 * t) if not kr else (-0.0717 + 0.0018 * t)
        top = -0.0314
        out = []
        for x, z in superellipse(0.0, (top + bottom) / 2, half, (top - bottom) / 2, count, 3.0 if not kr else 4.2):
            out.append((x, y, z))
        return out

    ys = np.linspace(y0, y1, 26)
    body = loft("LowerGuard", [lower(y) for y in ys], organic=True)
    # The channel along its top where the gas tube and barrel lie.
    body = cut(body, [box("GuardChannel", (-0.0118, y0 - 0.01, BORE_Z), (0.0118, y1 + 0.01, 0.0))])
    if kr:
        slots = [bevel(box(f"GuardSlot{s}{k}", (_span(s, 0.0188, 0.04)[0], y0 + 0.020 + k * 0.0205, -0.0560), (_span(s, 0.0188, 0.04)[1], y0 + 0.0335 + k * 0.0205, -0.0500)),
                       0.0022, 3) for s in (-1.0, 1.0) for k in range(6)]
        body = cut(body, slots)
        body = cut_detail(body, lambda: [box(f"GuardRib{k}", (-0.0150, y0 + 0.012 + k * 0.0058, -0.09), (0.0150, y0 + 0.0142 + k * 0.0058, _bottom(kr, y0 + 0.013 + k * 0.0058) + 0.0010))
                                         for k in range(22)])
    else:
        # The finger groove milled along each side.
        flutes = []
        for s in (-1.0, 1.0):
            f = lathe(f"Flute{s}", [(y0 + 0.034, 0.0), (y0 + 0.036, 0.0030), (y1 - 0.034, 0.0030), (y1 - 0.032, 0.0)], 20, "Y", (s * 0.0238, 0.0, -0.0465))
            flutes.append(f)
        body = cut(body, flutes)
    parts = [group(body, zone)]
    # The upper guard on the gas tube, with its vent between the two.
    half = 0.0152
    rings = []
    for y in np.linspace(y0 + 0.0200, y1 + 0.0010, 10):
        rings.append([(x, y, z) for x, z in _arch(half, -0.0065 if not kr else -0.0075, GAS_Z - 0.0085, 2.3 if not kr else 3.0)])
    upper = loft("UpperGuard", rings, organic=True)
    if kr:
        upper = cut_detail(upper, lambda: [bevel(box(f"UpperVent{s}{k}", (_span(s, 0.0090, 0.03)[0], y0 + 0.034 + k * 0.021, -0.0135), (_span(s, 0.0090, 0.03)[1], y0 + 0.047 + k * 0.021, -0.0100)),
                                                 0.0014, 2) for s in (-1.0, 1.0) for k in range(5)])
    # Three windows clear through, over the barrel. The middle one is where a
    # third-person soldier's support hand is measured (support_sections_test):
    # the hand holds the lower guard alone there.
    vents = [bevel(box(f"Vent{k}", (-0.04, a, -0.0360), (0.04, a + 0.0250, -0.0243)), 0.0026, 3)
             for k, a in enumerate((0.0345, 0.0655, 0.0965))]
    upper = cut(upper, vents)
    parts.append(group(upper, zone))
    # Ferrules: the front retainer with its lever, the band on the tube.
    cap = prism("Retainer", superellipse(0.0, -0.0500, 0.0212, 0.0190, 36, 3.2), y1 - 0.0010, y1 + 0.0130)
    bevel(cap, 0.0010, 2)
    parts.append(group(cap, "ak_paint"))
    lever = _bar("RetainerLever", y1 + 0.0010, y1 + 0.0100, -0.0600, -0.0360, 0.0205, 0.0232, 0.0008)
    parts.append(group(lever, "ak_steel"))
    band = prism("TubeBand", _arch(half + 0.0006, -0.0060, GAS_Z - 0.0085, 2.4), y1 + 0.0002, y1 + 0.0070)
    bevel(band, 0.0006, 1)
    parts.append(group(band, "ak_paint"))
    rear = prism("TubeFerrule", _arch(half - 0.0010, -0.0095, GAS_Z - 0.0085, 2.4), y0 + 0.0145, y0 + 0.0202)
    bevel(rear, 0.0006, 1)
    parts.append(group(rear, "ak_paint"))
    return parts


def _bottom(kr: bool, y: float) -> float:
    t = (y - GUARD[0]) / (GUARD[1] - GUARD[0])
    return -0.0717 + 0.0018 * t


def _arch(half: float, top: float, base: float, power: float) -> list:
    n = 22 if not _high() else 44
    out = []
    for k in range(n + 1):
        a = np.pi * k / n
        c, s = np.cos(a), np.sin(a)
        out.append((half * np.sign(c) * abs(c) ** (2.0 / power), base + (top - base) * abs(s) ** (2.0 / power)))
    return out


def pistol_grip(kr: bool) -> list:
    axis = Vector((0.0, -np.sin(GRIP_RAKE), -np.cos(GRIP_RAKE)))
    fwd = Vector((0.0, np.cos(GRIP_RAKE), -np.sin(GRIP_RAKE)))
    top = Vector((0.0, *GRIP_AT)) - axis * 0.0580
    length = 0.1120
    rings = []
    count = 36
    for t in np.linspace(0.0, 1.0, 34):
        half_x = 0.0125 + 0.0028 * np.sin(np.pi * min(t / 0.85, 1.0)) + 0.0006 * t
        back = 0.0190 + 0.0030 * np.sin(np.pi * min(t / 0.85, 1.0)) + 0.0020 * t
        front = 0.0178 + 0.0016 * np.sin(np.pi * min(t / 0.8, 1.0)) + 0.0026 * t
        if kr and 0.16 < t < 0.9:
            front += 0.0016 * abs(np.sin(np.pi * (t - 0.16) / 0.247))
        if t > 0.95:
            k = (t - 0.95) / 0.05
            half_x *= 1.0 - 0.2 * k * k
            back *= 1.0 - 0.1 * k * k
            front *= 1.0 - 0.1 * k * k
        c = top + axis * (t * length)
        rings.append([tuple(c + Vector((x, 0.0, 0.0)) + fwd * (front * u if u > 0 else back * u))
                      for x, u in superellipse(0.0, 0.0, half_x, 1.0, count, 2.6)])
    grip = loft("Grip", rings, organic=True)
    turn = Matrix.Translation(top) @ Matrix.Rotation(-GRIP_RAKE, 4, "X")

    def texture() -> list:
        out = []
        if kr:
            for s in (-1.0, 1.0):
                for k in range(17):
                    x0, x1 = _span(s, 0.0140, 0.03)
                    out.append(box(f"GripBar{s}{k}", (x0, -0.0120, -0.028 - k * 0.0044), (x1, 0.0110, -0.0263 - k * 0.0044)))
            for k in range(14):
                out.append(box(f"GripBack{k}", (-0.0070, -0.035, -0.024 - k * 0.0055), (0.0070, -0.0200, -0.0220 - k * 0.0055)))
        else:
            # Chequered panels: fine grooves both ways on each side.
            for s in (-1.0, 1.0):
                for k in range(13):
                    for turned in (-1.0, 1.0):
                        x0, x1 = _span(s, 0.0143, 0.03)
                        g = box(f"Cheq{s}{k}{turned}", (x0, -0.00025, -0.028), (x1, 0.00025, 0.028))
                        g.data.transform(Matrix.Translation((0.0, -0.0010 + (k - 6) * 0.0030 * 1.0, -0.066)) @ Matrix.Rotation(turned * np.radians(32.0), 4, "X"))
                        out.append(g)
        for o in out:
            o.data.transform(turn)
        return out

    grip = cut_detail(grip, texture)
    return [group(grip, "polymer_guard" if kr else "laminate")]


def stock(kr: bool) -> list:
    y0 = RECEIVER[0]
    tang = _bar("Tang", y0 - 0.034, y0 + 0.004, -0.0480, -0.0440, -0.0060, 0.0060, 0.0008)
    parts = [group(tang, "ak_paint")]
    parts += [group(p, "ak_steel") for p in detail(lambda: [screw(f"TangScrew{k}", (0.0, y0 - 0.010 - k * 0.016, -0.0440), "Z", 0.0032, 0.0005, slot="slot", turn=0.4 + k)
                                                            for k in range(2)])]
    if kr:
        # A side-folding polymer skeleton: a spine, a strut and the butt.
        hinge = _bar("StockHinge", y0 - 0.0200, y0 + 0.0006, -0.0770, -0.0450, -0.0150, 0.0150, 0.0020)
        spine = side_profile("StockBody", rounded([(y0 - 0.018, -0.0480, 0.003), (BUTT_Y + 0.016, -0.0560, 0.004), (BUTT_Y + 0.016, -0.1720, 0.006),
                                                    (BUTT_Y + 0.046, -0.1720, 0.012), (y0 - 0.060, -0.0880, 0.012), (y0 - 0.018, -0.0780, 0.004)], 0.0, steps=6), -0.0145, 0.0145)
        bevel(spine, 0.0036, 3)
        window = side_profile("StockWindow", rounded([(y0 - 0.074, -0.0750, 0.004), (BUTT_Y + 0.036, -0.0780, 0.005), (BUTT_Y + 0.036, -0.1480, 0.005),
                                                       (BUTT_Y + 0.052, -0.1480, 0.008)], 0.0, steps=6), -0.03, 0.03)
        spine = cut(spine, [window])
        flutes = [bevel(box(f"StockFlute{s}", (_span(s, 0.0135, 0.03)[0], BUTT_Y + 0.050, -0.0680), (_span(s, 0.0135, 0.03)[1], y0 - 0.045, -0.0610)), 0.0020, 2) for s in (-1.0, 1.0)]
        spine = cut(spine, flutes)
        pad = _pad(0.0160, -0.0535, -0.1750, BUTT_Y + 0.0165)
        return parts + [group(hinge, "ak_paint"), group(spine, "polymer_guard"), group(pad, "rubber")]
    rings = []
    y1 = BUTT_Y + 0.004
    for y in np.linspace(y0 + 0.001, y1, 30):
        t = (y0 + 0.001 - y) / (y0 + 0.001 - y1)
        top = -0.0475 - 0.0110 * t
        bottom = -0.0745 - 0.0100 * min(t / 0.12, 1.0) - 0.0820 * max(0.0, (t - 0.12) / 0.88) ** 1.05
        half = 0.0138 + 0.0058 * min(t / 0.35, 1.0)
        rings.append([(x, y, z) for x, z in superellipse(0.0, (top + bottom) / 2, half, (top - bottom) / 2, 36, 2.8)])
    body = loft("Stock", rings, organic=True)
    parts.append(group(body, "laminate"))
    plate = prism("ButtPlate", superellipse(0.0, (-0.0585 - 0.1665) / 2, 0.0200, (0.1665 - 0.0585) / 2 + 0.0006, 36, 3.0), BUTT_Y, y1 + 0.0004)
    bevel(plate, 0.0010, 2)
    plate = cut_detail(plate, lambda: grooves("ButtSerr", 16, (0.0, BUTT_Y, -0.156), (0.0, 0.0, 0.0058), (0.024, 0.0012, 0.0016)))
    parts.append(group(plate, "ak_steel"))
    return parts


def _pad(half: float, top: float, bottom: float, y: float):
    rings = []
    for yy, grow in ((y, 0.0), (y - 0.006, 0.0008), (BUTT_Y + 0.003, 0.0006), (BUTT_Y, -0.0020)):
        rings.append([(x, yy, z) for x, z in superellipse(0.0, (top + bottom) / 2, half + grow, (top - bottom) / 2 + grow, 36, 4.0)])
    pad = loft("Pad", rings, organic=True)
    return cut_detail(pad, lambda: grooves("PadGroove", 12, (0.0, BUTT_Y - 0.001, bottom + 0.010), (0.0, 0.0, 0.0092), (0.06, 0.0035, 0.0030)))


# --- Controls and moving parts ---------------------------------------------------


def trigger_guard() -> list:
    guard = side_profile("Guard", rounded([(-0.1500, FLOOR + 0.001, 0.0), (-0.0760, FLOOR + 0.001, 0.0), (-0.0760, -0.0880, 0.002), (-0.0880, -0.1120, 0.007),
                                            (-0.1380, -0.1150, 0.008), (-0.1500, -0.1060, 0.006)], 0.0, steps=7), -0.0055, 0.0055)
    bevel(guard, 0.0008, 2)
    hole = side_profile("GuardHole", rounded([(-0.1476, FLOOR - 0.0012, 0.001), (-0.0785, FLOOR - 0.0012, 0.001), (-0.0785, -0.0875, 0.002), (-0.0895, -0.1100, 0.006),
                                               (-0.1370, -0.1128, 0.007), (-0.1476, -0.1048, 0.005)], 0.0, steps=7), -0.02, 0.02)
    guard = boolean(guard, hole, "DIFFERENCE")
    return [group(guard, "ak_steel")]


def trigger() -> object:
    blade = side_profile("Blade", rounded([(-0.1285, -0.0760, 0.0), (-0.1195, -0.0760, 0.0), (-0.1205, -0.0870, 0.006), (-0.1245, -0.0965, 0.006), (-0.1230, -0.1040, 0.0015),
                                            (-0.1260, -0.1050, 0.0015), (-0.1295, -0.0960, 0.006), (-0.1265, -0.0860, 0.005)], 0.0, steps=5), -0.0038, 0.0038)
    bevel(blade, 0.0010, 2)
    return join("Trigger", [group(blade, "ak_steel")])


def mag_release() -> object:
    paddle = side_profile("Paddle", rounded([(-0.0800, -0.0790, 0.001), (-0.0772, -0.0800, 0.001), (-0.0785, -0.0980, 0.004), (-0.0880, -0.1135, 0.002), (-0.0908, -0.1120, 0.002),
                                              (-0.0830, -0.0970, 0.004)], 0.0, steps=5), -0.0058, 0.0058)
    bevel(paddle, 0.0006, 2)
    paddle = cut_detail(paddle, lambda: [_moved(box(f"PaddleSerr{k}", (-0.02, -0.0060, -0.0003), (0.02, 0.0004, 0.0003)), (0.0, -0.0815 - k * 0.0016, -0.1025 - k * 0.0027), -58.0)
                                         for k in range(4)])
    return join("MagRelease", [group(paddle, "ak_steel")])


def _moved(obj, at, degrees: float):
    obj.data.transform(Matrix.Translation(at) @ Matrix.Rotation(np.radians(degrees), 4, "X"))
    return obj


def selector() -> object:
    """The long safety lever on the right, down at fire."""
    x0, x1 = HALF + 0.0008, HALF + 0.0024
    lever = side_profile("Safety", rounded([(-0.1625, -0.0500, 0.004), (-0.1480, -0.0500, 0.004), (-0.0750, -0.0610, 0.002), (-0.0580, -0.0600, 0.003), (-0.0575, -0.0672, 0.002),
                                             (-0.0750, -0.0685, 0.002), (-0.1470, -0.0610, 0.004), (-0.1625, -0.0620, 0.004)], 0.0, steps=4), x0, x1)
    bevel(lever, 0.0004, 1)
    ridge = side_profile("SafetyRidge", rounded([(-0.1420, -0.0535, 0.001), (-0.0800, -0.0628, 0.001), (-0.0800, -0.0660, 0.001), (-0.1420, -0.0580, 0.001)], 0.0, steps=3), x1 - 0.0004, x1 + 0.0008)
    bevel(ridge, 0.0005, 1)
    tab = _bar("SafetyTab", -0.0672, -0.0580, -0.0668, -0.0625, x1 - 0.0004, x1 + 0.0032, 0.0008)
    hub = lathe("SafetyHub", [(x0, 0.0), (x0, 0.0062), (x1 + 0.0006, 0.0062), (x1 + 0.0010, 0.0045), (x1 + 0.0010, 0.0)], 24, "X", (0.0, *SELECTOR_PIVOT))
    return join("Selector", [group(p, "ak_steel") for p in (lever, ridge, tab, hub)])


def charging_handle() -> object:
    """The bolt carrier in the port, polished where it runs, with its
    curved handle."""
    carrier = prism("Carrier", rounded([(0.0, -0.0490, 0.001), (0.0146, -0.0490, 0.001), (0.0146, -0.0350, 0.003), (0.0110, -0.0290, 0.003), (0.0, -0.0285, 0.001)], 0.0, steps=4),
                    PORT[0] - 0.007, 0.0115)
    bevel(carrier, 0.0008, 2)
    carrier = cut(carrier, [box("CarrierNotch", (0.0100, -0.0520, -0.0520), (0.03, -0.0250, -0.0440))])
    bolt = lathe("Bolt", [(-0.0540, 0.0), (-0.0540, 0.0060), (-0.0180, 0.0060), (-0.0180, 0.0)], 24, "Y", (0.0085, 0.0, -0.0470))
    stem = side_profile("HandleStem", rounded([(0.0010, -0.0425, 0.002), (0.0132, -0.0425, 0.002), (0.0132, -0.0325, 0.002), (0.0010, -0.0325, 0.002)], 0.0), 0.0130, 0.0270)
    bevel(stem, 0.0010, 2)
    knob = lathe("HandleKnob", [(0.0245, 0.0), (0.0245, 0.0050), (0.0300, 0.0058), (0.0390, 0.0062), (0.0415, 0.0050), (0.0422, 0.0)], 24, "X", (0.0, 0.0072, -0.0373))
    knob = cut_detail(knob, lambda: [box(f"KnobRib{k}", (0.0290 + k * 0.0026, -0.01, -0.06), (0.0298 + k * 0.0026, 0.03, -0.0425)) for k in range(4)])
    return join("ChargingHandle", [group(carrier, "bolt"), group(bolt, "bolt"), group(stem, "ak_steel"), group(knob, "ak_steel")])


def optic_rail() -> object:
    """The rail that carries an optic over the cover, on two clamps."""
    rail = picatinny("OpticRailTop", -0.0850, 0.0080, -0.0060 - 0.0094)
    foot = [_bar(f"RailFoot{k}", a, a + 0.010, -0.0180, -0.0145, -0.0115, 0.0115, 0.0005) for k, a in enumerate((-0.080, -0.007))]
    return join("OpticRail", [group(p, "guard") for p in [rail] + foot])


def _mag_axis(d: float) -> tuple[float, float, float]:
    """The magazine's centre and lean `d` metres down it: a steady curve
    forward, as a tapered case needs."""
    y, z, lean = MAG_TOP[0], MAG_TOP[1], np.radians(4.0)
    s, step = 0.0, 0.001
    while s < d - 1e-9:
        ds = min(step, d - s)
        lean += ds * (3.55 if s > 0.030 else 1.0)
        y += np.sin(lean) * ds
        z -= np.cos(lean) * ds
        s += ds
    return y, z, lean


def magazine(kr: bool) -> tuple[object, object]:
    length = 0.2030
    zone = "polymer_guard" if kr else "ak_steel"

    def at(d: float, v: float, x: float) -> tuple:
        cy, cz, lean = _mag_axis(d)
        return x, cy + np.cos(lean) * v, cz + np.sin(lean) * v

    def ring(d: float, grow: float = 0.0) -> list:
        return [at(d, u * (MAG_DEPTH + grow), x) for x, u in superellipse(0.0, 0.0, MAG_HALF + grow - 0.0010, 1.0, 28, 9.0)]

    ds = [0.0] + list(np.linspace(0.030, length, 13))
    body = loft("MagazineBody", list(reversed([ring(d) for d in ds])))
    bevel(body, 0.0009, 1)
    body = cut(body, [box("MagMouth", (-0.0080, MAG_TOP[0] - 0.0290, MAG_TOP[1] - 0.0110), (0.0080, MAG_TOP[0] + 0.0290, MAG_TOP[1] + 0.01))])
    parts = [body]
    for s in (-1.0, 1.0):
        out, base = MAG_HALF + 0.0006, MAG_HALF - 0.0016
        if kr:
            # A frame of raised bars across a polymer body.
            for k in range(6):
                a = 0.040 + k * 0.0245
                rows = [[at(a + dd, v, s * x) for x, dd in ((base, 0.0), (out, 0.0012), (out, 0.0058), (base, 0.0070))] for v in (-0.0270, 0.0270)]
                parts.append(loft(f"MagBar{s}{k}", rows))
        else:
            # Pressed ribs along the curve: two broad, one narrow.
            for k, (v, w) in enumerate(((-0.0190, 0.0050), (-0.0010, 0.0050), (0.0160, 0.0044))):
                rows = [[at(d, v + dv, s * x) for x, dv in ((base, -w), (out, -w * 0.62), (out, w * 0.62), (base, w))] for d in np.linspace(0.036, length - 0.010, 12)]
                parts.append(loft(f"MagRib{s}{k}", rows))
    # The spine rib down the back, the floor plate and the locking lugs.
    spine = loft("MagSpine", [[at(d, v, x) for x, v in ((-0.0045, -MAG_DEPTH + 0.0010), (-0.0036, -MAG_DEPTH - 0.0016), (0.0036, -MAG_DEPTH - 0.0016), (0.0045, -MAG_DEPTH + 0.0010))]
                              for d in np.linspace(0.026, length - 0.004, 12)])
    floor = loft("MagFloor", list(reversed([ring(length - 0.0004, 0.0012), ring(length + 0.0050, 0.0012)])))
    bevel(floor, 0.0008, 1)
    front = _bar("MagFrontLug", MAG_TOP[0] + 0.0320, MAG_TOP[0] + 0.0372, MAG_TOP[1] - 0.0090, MAG_TOP[1] - 0.0030, -0.0060, 0.0060, 0.0008)
    rear = _bar("MagRearLug", MAG_TOP[0] - 0.0372, MAG_TOP[0] - 0.0320, MAG_TOP[1] - 0.0290, MAG_TOP[1] - 0.0230, -0.0055, 0.0055, 0.0008)
    parts += [spine, floor, front, rear]
    for p in parts:
        group(p, zone)
    rounds = []
    for k, (x, z) in enumerate(((0.0030, MAG_TOP[1] - 0.0014), (-0.0030, MAG_TOP[1] - 0.0100))):
        a = MAG_TOP[0] - 0.0272
        case = lathe(f"Case{k}", [(a, 0.0), (a, 0.0054), (a + 0.0014, 0.0056), (a + 0.0019, 0.0048), (a + 0.0032, 0.0056), (a + 0.0300, 0.0050), (a + 0.0335, 0.0043),
                                  (a + 0.0386, 0.0043), (a + 0.0386, 0.0)], 20, "Y", (x, 0.0, z))
        bullet = lathe(f"Bullet{k}", [(a + 0.0380, 0.0), (a + 0.0380, 0.0039), (a + 0.0440, 0.0036), (a + 0.0515, 0.0018), (a + 0.0545, 0.0)], 18, "Y", (x, 0.0, z))
        rounds += [group(case, "lacquer"), group(bullet, "copper")]
    return join("Magazine", parts), join("Rounds", rounds)


# --- Assembly -----------------------------------------------------------------


def _build(kr: bool) -> tuple[dict, dict]:
    body = (receiver(kr) + dust_cover(kr) + rear_sight(kr) + barrel(kr) + front_sight() + handguards(kr) + pistol_grip(kr) + stock(kr) + trigger_guard())
    mag, rounds = magazine(kr)
    nodes = {
        "Body": join("Body", body),
        "Magazine": mag,
        "Magazine/Rounds": rounds,
        "ChargingHandle": charging_handle(),
        "Selector": selector(),
        "Trigger": trigger(),
        "MagRelease": mag_release(),
        "OpticRail": optic_rail(),
    }
    pivots = {
        "Trigger": Vector((0.0, *TRIGGER_PIVOT)),
        "Selector": Vector((HALF, *SELECTOR_PIVOT)),
        "MagRelease": Vector((0.0, *RELEASE_PIVOT)),
    }
    origins = {}
    for path, obj in nodes.items():
        name = path.split("/")[-1]
        if path == "Body":
            origin = Vector()
        elif name in pivots:
            origin = pivots[name]
        else:
            co = [v.co for v in obj.data.vertices]
            origin = (Vector([min(c[i] for c in co) for i in range(3)]) + Vector([max(c[i] for c in co) for i in range(3)])) * 0.5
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
    # Where the earlier models had them.
    markers = {
        "Muzzle": Vector((0.0, 0.4129, -0.0412)),
        "Ejection": Vector((0.0120, -0.0579, -0.0305)),
        "OpticMount": Vector((0.0, -0.0424, -0.0060)),
        "GripRight": Vector((0.0, *GRIP_AT)),
        "GripLeft": Vector((0.0, 0.1475, -0.0607)),
        "ChargingHandle": Vector((0.0409, 0.0072, -0.0373)),
    }
    return nodes, markers


HANDLED = {"GripRight": 0.066, "GripLeft": 0.09, "ChargingHandle": 0.025}
RUBBED = {"Muzzle": 0.045}


def rub_points() -> dict:
    return {
        "MagWell": (Vector((0.0, MAG_TOP[0], FLOOR)), 0.030),
        "MagFloor": (Vector((0.0, 0.030, -0.2350)), 0.040),
        "Guard": (Vector((0.0, -0.1150, -0.1150)), 0.028),
        "Lever": (Vector((HALF + 0.008, -0.1000, -0.0600)), 0.022),
        "FrontSight": (Vector((0.0, FRONT_Y, 0.0050)), 0.014),
        "Toe": (Vector((0.0, BUTT_Y, -0.1650)), 0.035),
        "Heel": (Vector((0.0, BUTT_Y, -0.0600)), 0.028),
    }


BASE_FINISH = {
    "default": "ak_paint",
    "unwrap": True,
    "seam_fix": "edges",
    "uv_margin": 4.0,
    "scans": True,
    "wear_radius": 0.0026,
    "wear_gain": 2.2,
    "edge_blur": 2,
    "scratch_depth": 0.15,
    "breakup": {"ak_paint": 0.2, "ak_cover": 0.16, "sight_steel": 0.03},
    "bake_apart": ("laminate", "polymer_guard", "rubber"),
    "wood_stock_y": -0.12,
    # More texels where the player looks: the cover, the sight block and the
    # receiver's left side; the stock is under the cheek.
    "density": {"eye": (0.0, -0.14, 0.0), "near": 0.20, "floor": 0.5, "under": 0.7, "behind": (-0.25, 0.4)},
    "zones": [
        {"zone": z, "parts": [z]}
        for z in ("ak_paint", "ak_cover", "ak_steel", "sight_steel", "laminate", "polymer_guard", "muzzle", "bolt", "guard", "rubber",
                  "lacquer", "copper")
    ],
}


class Rifle:
    """One of the two rifles, as build_weapons' MODELLED tools look."""

    HIGH_DETAIL = True
    HANDLED = HANDLED
    RUBBED = RUBBED
    rub_points = staticmethod(rub_points)
    view_matrix = staticmethod(view_matrix)

    def __init__(self, kr: bool, markings: list):
        self.kr = kr
        self.FINISH = dict(BASE_FINISH, markings=markings)

    def build(self):
        return _build(self.kr)


AK47 = Rifle(False, [
    {"text": "SN 2611-7406", "at": (-0.1950, -0.0560), "size": 0.0050},
    {"text": "7.62 x 39", "at": (-0.1950, -0.0660), "size": 0.0040},
])
KR12 = Rifle(True, [
    {"text": "KR-12", "at": (-0.1900, -0.0560), "size": 0.0078},
    {"text": "7.62 MM   SN 2611-1208", "at": (-0.1900, -0.0665), "size": 0.0036},
])
