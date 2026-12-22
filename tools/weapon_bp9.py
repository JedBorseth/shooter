"""Models the BP-9 burst pistol in Blender from real dimensions. Imported by
tools/build_weapons.py, which paints it (tools/weapon_finish.py) and exports
it like the other weapons. It replaces a source pack's pistol that shipped
only a colour map: a smooth lump of a rear cap under the aimed eye, and
crumpled bright steel where the derived normals guessed at its catches.

A machine pistol on a tube receiver (our own shapes and markings): a turned
steel tube with a knurled end cap, a ventilated barrel shroud, a moulded
polymer frame with a panelled grip and a square magazine housing ahead of the
trigger guard, and a turned cocking knob that runs in a slot on the upper
left. The view scene's IronSights node builds its sights on the tube.

Each part is built twice (see weapon_shapes `HIGH`): the game mesh, and a
high-detail twin baked onto it.

View space: metres; the rear sight at the origin, +Y toward the muzzle. The
tube's top, the muzzle, the port and the grips are where the earlier model
had them, so aiming, the hands and the soldiers' hit zones did not move.

Nodes: `Body`, `Magazine` with `Magazine/Rounds`, the spare magazine,
`ChargingHandle` (the bolt with its knob), `Trigger` and `MagRelease`.
"""

from __future__ import annotations

import bpy
import numpy as np
from mathutils import Matrix, Vector

from weapon_m870 import rounded
from weapon_sg12 import prism
from weapon_shapes import (bevel, boolean, box, cut, cut_detail, detail, group, grooves, join, lathe, loft, pin, screw,
                           side_profile, superellipse)

HIGH_DETAIL = True

AXIS_Z = -0.0329
RADIUS = 0.0207
TUBE = (-0.0330, 0.2676)
SHROUD_Y = 0.2010
MUZZLE_Y = 0.2768
# The polymer frame: rear and front, half width, its bottom rail.
FRAME = (-0.0405, 0.1800)
HALF = 0.0214
FLOOR = -0.0700
PORT = (0.0900, 0.1400)
# The knob's slot, turned to the upper left (degrees from straight up).
SLOT = (0.0300, 0.1280)
SLOT_TURN = np.radians(-53.0)
KNOB_Y = 0.1195
GRIP_RAKE = np.radians(20.5)
MAG_Y = 0.1226
MAG_TOP = -0.0560
MAG_HALF = (0.0100, 0.0178)
TRIGGER_PIVOT = (0.0650, -0.0684)
RELEASE_PIVOT = (0.0968, -0.1141)


def view_matrix() -> Matrix:
    return Matrix.Identity(4)


def _span(s: float, a: float, b: float) -> tuple[float, float]:
    return tuple(sorted((s * a, s * b)))


def _axis(s: float) -> str:
    return "X" if s > 0 else "-X"


def _bar(name: str, y0: float, y1: float, z0: float, z1: float, x0: float, x1: float, soft: float = 0.0006):
    return bevel(box(name, (min(x0, x1), y0, z0), (max(x0, x1), y1, z1)), soft, 2)


def _around(obj, angle: float):
    """Turns a part built straight above the tube's axis round it."""
    obj.data.transform(Matrix.Translation((0.0, 0.0, AXIS_Z)) @ Matrix.Rotation(angle, 4, "Y") @ Matrix.Translation((0.0, 0.0, -AXIS_Z)))
    return obj


# --- The tube -------------------------------------------------------------------


def tube() -> list:
    y0, y1 = TUBE
    at = (0.0, 0.0, AXIS_Z)
    r = RADIUS
    shell = lathe("Tube", [(y0, 0.0), (y0, r), (y1 - 0.0010, r), (y1, r - 0.0010), (y1, 0.0186), (SHROUD_Y, 0.0186), (SHROUD_Y, 0.0)], 48, "Y", at)
    port = _bar("PortCut", *PORT, -0.0440, -0.0190, 0.0070, 0.04, 0.0025)
    slot = box("SlotCut", (-0.0032, SLOT[0], AXIS_Z + 0.0060), (0.0032, SLOT[1], 0.03))
    bevel(slot, 0.0028, 3)
    shell = cut(shell, [port, _around(slot, SLOT_TURN)])
    # The shroud's cooling holes: four rows of four, staggered. The rows
    # clear the top, where the front sight stands, and the frame's lip.
    holes = []
    for row, a in enumerate((-105.0, -62.0, 62.0, 105.0)):
        for k in range(4):
            y = 0.2130 + k * 0.0135 + (0.0 if row in (0, 3) else 0.0050)
            hole = lathe(f"Hole{row}{k}", [(0.0, 0.0), (0.0, 0.0044), (0.04, 0.0044), (0.04, 0.0)], 18, "Z", (0.0, y, AXIS_Z))
            holes.append(_around(hole, np.radians(a)))
    shell = cut(shell, holes)

    def lines() -> list:
        # Turning marks where the shroud meets the receiver, and at the end.
        return [lathe(f"TurnLine{k}", [(y, r - 0.0003), (y, r + 0.002), (y + 0.0005, r + 0.002), (y + 0.0005, r - 0.0003)], 64, "Y", at)
                for k, y in enumerate((0.2035, 0.2050, 0.2632))]

    shell = cut_detail(shell, lines)
    parts = [group(shell, "rifle_steel")]
    # The end cap fills the lower half of the screen in the aimed view: a
    # knurled rim screwed into the tube, a step in, and a turned boss proud of
    # it. Phosphated grey, not blued: dished and blued, it read as an open pipe.
    cap = lathe("EndCap", [(y0 + 0.002, 0.0), (y0 + 0.002, r + 0.0004), (y0 - 0.0052, r + 0.0004), (y0 - 0.0062, r - 0.0006), (y0 - 0.0062, 0.0156),
                           (y0 - 0.0048, 0.0150), (y0 - 0.0048, 0.0126), (y0 - 0.0082, 0.0108), (y0 - 0.0090, 0.0098), (y0 - 0.0090, 0.0)], 48, "Y", at)

    def knurl() -> list:
        out = []
        for k in range(44):
            g = box(f"Knurl{k}", (-0.0005, y0 - 0.0050, AXIS_Z + r - 0.0002), (0.0005, y0 + 0.0008, AXIS_Z + r + 0.004))
            out.append(_around(g, 2.0 * np.pi * k / 44))
        for k in range(2):
            g = lathe(f"Spanner{k}", [(0.0, 0.0), (0.0, 0.0016), (0.01, 0.0016), (0.01, 0.0)], 14, "Y",
                      ((k * 2 - 1) * 0.0062, y0 - 0.0170, AXIS_Z))
            out.append(g)
        # Turning marks across the boss and the step.
        for k, rr in enumerate((0.0034, 0.0089, 0.0138)):
            y = y0 - (0.0048 if rr > 0.012 else 0.0090)
            out.append(lathe(f"CapLine{k}", [(y - 0.002, rr), (y - 0.002, rr + 0.0004), (y + 0.0003, rr + 0.0004), (y + 0.0003, rr)], 48, "Y", at))
        return out

    parts.append(group(cut_detail(cap, knurl), "steel"))
    # The barrel in the shroud, threaded at the muzzle, with its bush.
    barrel = lathe("Barrel", [(0.1400, 0.0), (0.1400, 0.0078), (0.2560, 0.0078), (0.2570, 0.0068), (MUZZLE_Y - 0.0008, 0.0068), (MUZZLE_Y, 0.0060),
                              (MUZZLE_Y, 0.0046), (MUZZLE_Y - 0.012, 0.0045), (MUZZLE_Y - 0.012, 0.0)], 28, "Y", at)
    barrel = cut_detail(barrel, lambda: [lathe(f"Thread{k}", [(y, 0.0064), (y + 0.0005, 0.009), (y + 0.0006, 0.009), (y + 0.0008, 0.0064)], 48, "Y", at)
                                         for k, y in enumerate(np.arange(0.2660, MUZZLE_Y - 0.0015, 0.0011))])
    bush = lathe("Bush", [(0.2560, 0.0060), (0.2560, 0.0192), (0.2610, 0.0192), (0.2620, 0.0100), (0.2620, 0.0060)], 36, "Y", at)
    parts += [group(barrel, "muzzle"), group(bush, "ak_steel")]
    # The front sight's pad on the shroud.
    pad = _bar("SightPad", 0.2440, 0.2610, -0.0140, -0.0116, -0.0042, 0.0042, 0.0007)
    parts.append(group(pad, "rifle_steel"))
    return parts


# --- The frame ---------------------------------------------------------------------


def frame() -> list:
    y0, y1 = FRAME
    # The trough the tube lies in: square walls with a broad chamfer below.
    section = rounded([(-HALF, -0.0370, 0.0012), (-HALF, -0.0610, 0.0030), (-0.0168, FLOOR, 0.0030), (0.0168, FLOOR, 0.0030), (HALF, -0.0610, 0.0030),
                       (HALF, -0.0370, 0.0012)], 0.0, steps=4)
    body = prism("Frame", section, y0, y1)
    bevel(body, 0.0012, 2)
    # The rear block, square round the end cap: chamfered, stepped in where
    # it meets the frame, and low enough to leave the sights alone.
    block = prism("RearBlock", rounded([(-0.0232, -0.0262, 0.0040), (-0.0232, -0.0590, 0.0040), (-0.0176, -0.0672, 0.0030), (0.0176, -0.0672, 0.0030),
                                         (0.0232, -0.0590, 0.0040), (0.0232, -0.0262, 0.0040)], 0.0, steps=4), y0 - 0.0010, y0 + 0.0290)
    bevel(block, 0.0016, 3)
    trough = lathe("Trough", [(-0.10, 0.0), (-0.10, RADIUS - 0.0003), (0.30, RADIUS - 0.0003), (0.30, 0.0)], 48, "Y", (0.0, 0.0, AXIS_Z))
    rear = lathe("RearTrough", [(-0.0368, 0.0), (-0.0368, RADIUS + 0.0009), (0.0, RADIUS + 0.0009), (0.0, 0.0)], 48, "Y", (0.0, 0.0, AXIS_Z))
    block = cut(block, [trough, rear])
    # A panel sunk in its rear face, with the sling loop's slot through it.
    panel = bevel(box("RearPanel", (-0.0150, y0 - 0.02, -0.0632), (0.0150, y0 + 0.0010, -0.0562)), 0.0010, 2)
    block = cut(block, [panel])
    block = cut_detail(block, lambda: grooves("RearRib", 6, (-0.0125, y0 + 0.0008, -0.0597), (0.0050, 0.0, 0.0), (0.0014, 0.0014, 0.0048)))
    trough2 = lathe("Trough2", [(-0.10, 0.0), (-0.10, RADIUS - 0.0003), (0.30, RADIUS - 0.0003), (0.30, 0.0)], 48, "Y", (0.0, 0.0, AXIS_Z))
    well = box("FrameWell", (-0.0108, MAG_Y - 0.0186, -0.09), (0.0108, MAG_Y + 0.0186, -0.0480))
    # The frame drops away under the port, on the right.
    dip = _bar("PortDip", PORT[0] - 0.0030, PORT[1] + 0.0030, -0.0460, -0.02, 0.0120, 0.04, 0.0020)
    body = cut(body, [trough2, well, dip])

    def lines() -> list:
        out = []
        for s in (-1.0, 1.0):
            x0, x1 = _span(s, HALF - 0.0006, HALF + 0.004)
            # Moulded relief along the frame's sides, over the trigger.
            out.append(bevel(box(f"SidePanel{s}", (x0, 0.0080, -0.0588), (x1, 0.0780, -0.0474)), 0.0008, 2))
            out += grooves(f"NoseRib{s}", 6, (s * HALF, 0.1520, -0.0510), (0.0, 0.0042, 0.0), (0.0016, 0.0018, 0.0200))
        return out

    body = cut_detail(body, lines)
    parts = [group(body, "polymer_guard"), group(block, "polymer_guard")]
    # The lip along the tube, and the takedown pins.
    for s in (-1.0, 1.0):
        lip = _bar(f"Lip{s}", y0 + 0.0290, y1 - 0.0020, -0.0420, -0.0366, s * (RADIUS - 0.0002), s * 0.0236, 0.0012)
        if s > 0:
            lip = cut(lip, [box("LipPort", (0.0, PORT[0] - 0.0030, -0.06), (0.04, PORT[1] + 0.0030, 0.0))])
        parts.append(group(lip, "polymer_guard"))
        for k, (y, z, r) in enumerate(((0.1700, -0.0590, 0.0030), (0.0850, -0.0560, 0.0026), (-0.0060, -0.0530, 0.0026))):
            parts += [group(p, "ak_steel") for p in detail(lambda: [pin(f"FramePin{s}{k}", (s * (HALF - 0.0002), y, z), _axis(s), r, 0.0005)])]
    parts.append(group(_bar("NosePlate", y1 - 0.0012, y1 + 0.0030, -0.0660, -0.0530, -0.0120, 0.0120, 0.0010), "ak_steel"))
    parts += [group(p, "ak_steel") for p in detail(lambda: [screw("NoseScrew", (0.0, y1 + 0.0030, -0.0600), "Y", 0.0030, 0.0004)])]
    # The sling loop: a bent wire standing at the rear block's left.
    loop = _bar("SlingLoop", y0 + 0.0040, y0 + 0.0220, -0.0560, -0.0440, -0.0262, -0.0228, 0.0008)
    loop = cut(loop, [bevel(box("LoopHole", (-0.04, y0 + 0.0065, -0.0538), (0.0, y0 + 0.0195, -0.0462)), 0.0010, 2)])
    parts.append(group(loop, "ak_steel"))
    return parts


def grip() -> list:
    """The pistol grip: an upright oval, raked, with stippled side panels in
    a raised frame, grooves front and back, and a flared heel."""
    top = Vector((0.0, 0.0215, -0.0640))
    axis = Vector((0.0, -np.sin(GRIP_RAKE), -np.cos(GRIP_RAKE)))
    fwd = Vector((0.0, np.cos(GRIP_RAKE), -np.sin(GRIP_RAKE)))
    length = 0.1130
    rings = []
    for t in np.linspace(0.0, 1.0, 30):
        half_x = 0.0156 + 0.0008 * np.sin(np.pi * min(t / 0.85, 1.0))
        back = 0.0262 - 0.0010 * t + 0.0016 * np.exp(-(((t - 0.45) / 0.22) ** 2)) - 0.0036 * np.exp(-(((t - 0.10) / 0.10) ** 2))
        front = 0.0275 - 0.0020 * t
        if t > 0.93:
            k = (t - 0.93) / 0.07
            half_x += 0.0008 * k
            back += 0.0016 * k
            front += 0.0010 * k
        c = top + axis * (t * length)
        rings.append([tuple(c + Vector((x, 0.0, 0.0)) + fwd * (front * u if u > 0 else back * u))
                      for x, u in superellipse(0.0, 0.0, half_x, 1.0, 36, 3.2)])
    body = loft("Grip", rings, organic=True)
    turn = Matrix.Translation(top) @ Matrix.Rotation(-GRIP_RAKE, 4, "X")

    def panels() -> list:
        out = []
        for s in (-1.0, 1.0):
            x0, x1 = _span(s, 0.0148, 0.03)
            for k in range(22):
                out.append(box(f"GripBar{s}{k}", (x0, -0.0170, -0.0280 - k * 0.0034), (x1, 0.0180, -0.0265 - k * 0.0034)))
            for k in range(9):
                out.append(box(f"GripCross{s}{k}", (x0, -0.0150 + k * 0.0036, -0.0995), (x1, -0.0138 + k * 0.0036, -0.0262)))
        for k in range(15):
            out.append(box(f"GripBack{k}", (-0.0080, -0.040, -0.0300 - k * 0.0050), (0.0080, -0.0246, -0.0280 - k * 0.0050)))
            out.append(box(f"GripFront{k}", (-0.0080, 0.0245, -0.0300 - k * 0.0050), (0.0080, 0.040, -0.0280 - k * 0.0050)))
        for o in out:
            o.data.transform(turn)
        return out

    body = cut_detail(body, panels)
    parts = [group(body, "polymer_guard")]
    plate = _bar("GripPlate", -0.0240, 0.0240, -length - 0.0030, -length + 0.0004, -0.0150, 0.0150, 0.0012)
    plate.data.transform(turn)
    parts.append(group(plate, "ak_steel"))
    return parts


def housing() -> list:
    """The magazine housing and the trigger guard between it and the grip."""
    shell = prism("Housing", rounded([(-0.0178, 0.0, 0.004), (0.0178, 0.0, 0.004), (0.0178, 0.0538, 0.004), (-0.0178, 0.0538, 0.004)], 0.0, steps=4), 0.0, 0.0480)
    # Built along +Y: stand it up, its long side along the gun.
    shell.data.transform(Matrix.Translation((0.0, 0.0932, -0.1142)) @ Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, 1, 0, 0), (0, 0, 0, 1))))
    shell.data.flip_normals()
    bevel(shell, 0.0012, 2)
    shell = cut(shell, [box("HousingWell", (-0.0108, MAG_Y - 0.0186, -0.13), (0.0108, MAG_Y + 0.0186, -0.04))])

    def ribs() -> list:
        out = []
        for s in (-1.0, 1.0):
            x0, x1 = _span(s, 0.0170, 0.03)
            out.append(bevel(box(f"HousingPanel{s}", (x0, 0.1000, -0.1050), (x1, 0.1410, -0.0790)), 0.0010, 2))
        out += grooves("HousingFront", 7, (0.0, 0.1470, -0.0800), (0.0, 0.0, -0.0046), (0.0200, 0.0014, 0.0020))
        return out

    shell = cut_detail(shell, ribs)
    parts = [group(shell, "polymer_guard")]
    parts += [group(p, "polymer_guard") for p in detail(lambda: [_bar(f"HousingRib{s}{k}", 0.1035, 0.1375, -0.1012 + k * 0.0060, -0.0986 + k * 0.0060,
                                                                      s * 0.0166, s * 0.0177, 0.0005) for s in (-1.0, 1.0) for k in range(4)])]
    guard = side_profile("Guard", rounded([(0.0380, FLOOR + 0.002, 0.0), (0.0960, FLOOR + 0.002, 0.0), (0.0960, -0.1080, 0.004), (0.0280, -0.1080, 0.004),
                                            (0.0300, -0.0860, 0.004)], 0.0, steps=5), -0.0070, 0.0070)
    bevel(guard, 0.0014, 2)
    hole = side_profile("GuardHole", rounded([(0.0405, FLOOR - 0.0006, 0.004), (0.0935, FLOOR - 0.0006, 0.004), (0.0935, -0.1020, 0.008), (0.0300, -0.1020, 0.008)],
                                             0.0, steps=6), -0.02, 0.02)
    guard = boolean(guard, hole, "DIFFERENCE")
    parts.append(group(guard, "polymer_guard"))
    return parts


# --- Moving parts --------------------------------------------------------------------


def charging_handle() -> object:
    """The bolt in the tube, seen in the port, with its turned knob."""
    at = (0.0, 0.0, AXIS_Z)
    bolt = lathe("Bolt", [(0.0530, 0.0), (0.0530, 0.0160), (0.0540, 0.0172), (0.1370, 0.0172), (0.1384, 0.0158), (0.1384, 0.0)], 32, "Y", at)
    bolt = cut(bolt, [box("ExtractorCut", (0.0120, 0.1080, -0.0360), (0.03, 0.15, -0.0300))])
    bolt = cut_detail(bolt, lambda: [lathe(f"BoltLine{k}", [(y, 0.0168), (y, 0.03), (y + 0.0008, 0.03), (y + 0.0008, 0.0168)], 64, "Y", at)
                                     for k, y in enumerate((0.0960, 0.0985, 0.1010))])
    extractor = _bar("Extractor", 0.1085, 0.1375, -0.0355, -0.0305, 0.0110, 0.0164, 0.0006)
    stem = lathe("KnobStem", [(0.0100, 0.0), (0.0100, 0.0030), (0.0230, 0.0030), (0.0230, 0.0)], 18, "Z", (0.0, KNOB_Y, AXIS_Z))
    knob = lathe("Knob", [(0.0216, 0.0), (0.0216, 0.0050), (0.0226, 0.0060), (0.0246, 0.0060), (0.0262, 0.0046), (0.0292, 0.0044), (0.0312, 0.0062), (0.0340, 0.0066),
                          (0.0352, 0.0056), (0.0354, 0.0)], 28, "Z", (0.0, KNOB_Y, AXIS_Z))

    def knurl() -> list:
        out = []
        for k in range(20):
            g = box(f"KnobKnurl{k}", (-0.0004, 0.0061, AXIS_Z + 0.0308), (0.0004, 0.01, AXIS_Z + 0.0346))
            g.data.transform(Matrix.Translation((0.0, KNOB_Y, 0.0)) @ Matrix.Rotation(2.0 * np.pi * k / 20, 4, "Z"))
            out.append(g)
        return out

    knob = cut_detail(knob, knurl)
    _around(stem, SLOT_TURN)
    _around(knob, SLOT_TURN)
    return join("ChargingHandle", [group(bolt, "bolt"), group(extractor, "ak_steel"), group(stem, "ak_steel"), group(knob, "ak_steel")])


def trigger() -> object:
    blade = side_profile("Blade", rounded([(0.0600, -0.0686, 0.0), (0.0710, -0.0686, 0.0), (0.0690, -0.0780, 0.006), (0.0716, -0.0860, 0.006), (0.0790, -0.0908, 0.0012),
                                            (0.0776, -0.0930, 0.0012), (0.0672, -0.0890, 0.006), (0.0630, -0.0790, 0.006)], 0.0, steps=5), -0.0036, 0.0036)
    bevel(blade, 0.0009, 2)
    blade = cut_detail(blade, lambda: grooves("BladeRib", 3, (-0.0018, 0.0700, -0.0790), (0.0018, 0.0, 0.0), (0.0005, 0.0030, 0.0140)))
    return join("Trigger", [group(blade, "ak_steel")])


def mag_release() -> object:
    paddle = side_profile("Paddle", rounded([(0.0925, -0.1120, 0.0010), (0.1000, -0.1120, 0.0010), (0.0998, -0.1165, 0.0020), (0.0950, -0.1256, 0.0014), (0.0920, -0.1244, 0.0014),
                                              (0.0938, -0.1170, 0.0020)], 0.0, steps=4), -0.0052, 0.0052)
    bevel(paddle, 0.0006, 2)
    return join("MagRelease", [group(paddle, "ak_steel")])


def magazine() -> tuple[object, object]:
    bottom = -0.2560
    hx, hy = MAG_HALF

    def ring(z: float, grow: float = 0.0) -> list:
        return [(x, y, z) for x, y in superellipse(0.0, MAG_Y, hx + grow, hy + grow, 28, 8.0)]

    body = loft("MagazineBody", [ring(z) for z in (bottom, -0.2000, -0.1300, MAG_TOP)])
    bevel(body, 0.0009, 2)
    body = cut(body, [box("MagMouth", (-0.0066, MAG_Y - 0.0150, MAG_TOP - 0.0140), (0.0066, MAG_Y + 0.0152, MAG_TOP + 0.01))])
    # A pressed rib down each side and witness holes at the back.
    ribs = []
    for s in (-1.0, 1.0):
        rib = _bar(f"MagRib{s}", MAG_Y - 0.0040, MAG_Y + 0.0060, bottom + 0.012, -0.1220, s * (hx - 0.0010), s * (hx + 0.0006), 0.0005)
        ribs.append(rib)
    body = cut_detail(body, lambda: [lathe(f"Witness{s}{k}", [(0.0, 0.0), (0.0, 0.0016), (0.02, 0.0016), (0.02, 0.0)], 14, "X",
                                           (0.0 if s > 0 else -0.02, MAG_Y - 0.0100, -0.1360 - k * 0.0220)) for s in (-1.0, 1.0) for k in range(5)])
    floor = loft("MagFloor", [ring(bottom - 0.0036, 0.0010), ring(bottom + 0.0022, 0.0010)])
    bevel(floor, 0.0008, 2)
    parts = [group(p, "ak_steel") for p in [body, floor] + ribs]
    rounds = []
    for k, (x, z) in enumerate(((0.0018, MAG_TOP - 0.0002), (-0.0018, MAG_TOP - 0.0086))):
        a = MAG_Y - 0.0143
        case = lathe(f"Case{k}", [(a, 0.0), (a, 0.0046), (a + 0.0012, 0.00497), (a + 0.0016, 0.0042), (a + 0.0026, 0.0049), (a + 0.0192, 0.00483), (a + 0.0192, 0.0)],
                     20, "Y", (x, 0.0, z))
        bullet = lathe(f"Bullet{k}", [(a + 0.0188, 0.0), (a + 0.0188, 0.0045), (a + 0.0230, 0.0042), (a + 0.0266, 0.0029), (a + 0.0286, 0.0012), (a + 0.0289, 0.0)],
                       20, "Y", (x, 0.0, z))
        rounds += [group(case, "brass"), group(bullet, "copper")]
    return join("Magazine", parts), join("Rounds", rounds)


# --- Assembly -----------------------------------------------------------------


def build() -> tuple[dict, dict]:
    mag, rounds = magazine()
    nodes = {
        "Body": join("Body", tube() + frame() + grip() + housing()),
        "Magazine": mag,
        "Magazine/Rounds": rounds,
        "ChargingHandle": charging_handle(),
        "Trigger": trigger(),
        "MagRelease": mag_release(),
    }
    pivots = {"Trigger": Vector((0.0, *TRIGGER_PIVOT)), "MagRelease": Vector((0.0, *RELEASE_PIVOT))}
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
    # Where the earlier model had them.
    markers = {
        "Muzzle": Vector((0.0, 0.2768, -0.0327)),
        "Ejection": Vector((0.0120, 0.1159, -0.0277)),
        "OpticMount": Vector((0.0, 0.1141, -0.0039)),
        "GripRight": Vector((0.0, -0.0400, -0.1505)),
        "GripLeft": Vector((0.0, 0.1230, -0.1255)),
        "ChargingHandle": Vector((-0.0272, 0.1195, -0.0124)),
    }
    return nodes, markers


HANDLED = {"GripRight": 0.066, "GripLeft": 0.06, "ChargingHandle": 0.018}
RUBBED = {"Muzzle": 0.03}


def rub_points() -> dict:
    return {
        "MagWell": (Vector((0.0, MAG_Y, -0.1140)), 0.022),
        "MagFloor": (Vector((0.0, MAG_Y, -0.2560)), 0.026),
        "Guard": (Vector((0.0, 0.0650, -0.1060)), 0.028),
        "RearBlock": (Vector((0.0, FRAME[0], -0.0450)), 0.026),
        "Shroud": (Vector((0.0, TUBE[1], AXIS_Z)), 0.026),
    }


FINISH = {
    "default": "rifle_steel",
    "unwrap": True,
    "seam_fix": "edges",
    "uv_margin": 4.0,
    "scans": True,
    "wear_radius": 0.0022,
    "wear_gain": 2.0,
    "edge_blur": 2,
    "scratch_depth": 0.12,
    "breakup": {"rifle_steel": 0.18, "ak_steel": 0.12},
    "bake_apart": ("polymer_guard",),
    # The tube's top and the rear block sit under the aimed eye.
    "density": {"eye": (0.0, -0.12, 0.0), "near": 0.16, "floor": 0.55, "under": 0.75},
    "markings": [
        {"text": "BP-9", "at": (0.0340, -0.0530), "size": 0.0072},
        {"text": "9 x 19   SN 2611-0387", "at": (0.0340, -0.0615), "size": 0.0030},
    ],
    "zones": [{"zone": z, "parts": [z]} for z in ("rifle_steel", "ak_steel", "polymer_guard", "muzzle", "bolt", "brass", "copper")],
}
