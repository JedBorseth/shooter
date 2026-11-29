"""Models the suppressor and the vertical foregrip in Blender. Imported by
tools/build_weapons.py (`build_attachment`), which paints them
(tools/weapon_finish.py) from a high-detail twin like the modelled guns.

Blender view space, metres: +Y toward the muzzle, +Z up. Each returns one
node, `Body`, with its origin where it mounts:

- the suppressor: its rear face on the bore axis, the can extending along
  +Y. A 172 mm, 38 mm can of the modern pattern: a ratchet collar that
  locks it onto the muzzle device (a knurled band and the latch's tab), a
  chamfer up to the tube, a weld bead where the tube meets each end cap,
  and a front cap with three spanner holes round a 9 mm bore. Its coat
  browns toward the muzzle (the `scorched` zone, ahead of SCORCH_Y).
- the foregrip: its clamp's top on the rail, the grip hanging along -Z. A
  rail clamp with a cross bolt and its thumb wheel, a tapered 32 mm grip
  95 mm long with three finger grooves and stippled panels, and an end cap
  that unscrews (its seam and grip ribs).
"""

from __future__ import annotations

import numpy as np
from mathutils import Matrix

from weapon_shapes import bevel, box, cut, cut_detail, detail, group, grooves, join, lathe

# The suppressor's coat browns from here forward.
SCORCH_Y = 0.1495
CAN_R = 0.019


def suppressor() -> dict:
    r = CAN_R
    can = lathe("Can", [
        (0.0, 0.0045), (0.0, 0.0125), (0.003, 0.0128), (0.0115, 0.0128), (0.013, 0.0138), (0.014, 0.0138),
        (0.018, r - 0.0004), (0.0195, r), (0.1675, r), (0.1695, r - 0.0011), (0.172, 0.0150),
        # The front cap: a counterbore round the exit, stepping down a cone
        # (the blast baffle's face, seen through it) to the 9 mm bore.
        (0.172, 0.0098), (0.1712, 0.0092), (0.1688, 0.0088), (0.1684, 0.0080), (0.1650, 0.0050),
        (0.1645, 0.0045),
    ], 48, "Y")
    bevel(can, 0.0004, 1)
    # The collar's wrench flats.
    can = cut(can, [box(f"Flat{s}", (min(s * 0.0118, s * 0.02), 0.0015, -0.008), (max(s * 0.0118, s * 0.02), 0.0105, 0.008))
                    for s in (-1.0, 1.0)])
    # Three spanner holes in the front cap round the bore, and its
    # chamfered rim; knurling round the collar's band; the latch's slot.
    def front() -> list:
        holes = []
        for k in range(3):
            a = 2.0 * np.pi * k / 3 + np.pi / 6
            h = lathe(f"Spanner{k}", [(0.168, 0.0), (0.168, 0.0016), (0.175, 0.0016), (0.175, 0.0)], 16, "Y",
                      (0.0105 * np.cos(a), 0.0, 0.0105 * np.sin(a)))
            holes.append(h)
        knurl = []
        for k in range(36):
            g = box(f"Knurl{k}", (-0.0005, 0.0032, 0.0122), (0.0005, 0.0108, 0.0140))
            g.data.transform(Matrix.Rotation(2.0 * np.pi * k / 36, 4, "Y"))
            knurl.append(g)
        # Two shallow ring grooves turned into the tube behind each cap,
        # and the seam where the front cap screws onto it.
        rings = [lathe(f"Ring{y}", [(y - 0.0006, r - 0.0004), (y - 0.0006, r + 0.001), (y + 0.0006, r + 0.001),
                                     (y + 0.0006, r - 0.0004)], 48, "Y")
                 for y in (0.030, 0.034, 0.150, 0.154)]
        seam = [lathe("CapSeam", [(0.1608, r - 0.00025), (0.1608, r + 0.001), (0.1614, r + 0.001),
                                   (0.1614, r - 0.00025)], 48, "Y")]
        return holes + knurl + rings + seam
    can = cut_detail(can, front)
    group(can, "cerakote")
    parts = [can]
    # Weld beads where the tube meets the rear and front caps.
    for p in detail(lambda: [
        lathe(f"Weld{y}", [(y - 0.0012, r - 0.0002), (y, r + 0.00035), (y + 0.0012, r - 0.0002)], 48, "Y")
        for y in (0.0215, 0.1655)
    ]):
        parts.append(group(p, "cerakote"))
    # The latch: a tab on the collar's left, its pivot pin.
    latch = box("Latch", (-0.0160, 0.004, -0.0028), (-0.0128, 0.016, 0.0028))
    bevel(latch, 0.0006, 2)
    latch = cut_detail(latch, lambda: grooves("LatchSerr", 4, (-0.0160, 0.0075, 0.0), (0.0, 0.0018, 0.0),
                                              (0.0008, 0.0008, 0.006)))
    parts.append(group(latch, "steel"))
    body = join("Body", parts)
    return {"Body": body}


def foregrip() -> dict:
    clamp = box("Clamp", (-0.0115, -0.025, -0.012), (0.0115, 0.025, 0.0))
    bevel(clamp, 0.0015, 2)
    # The rail's slot the clamp straddles, and the jaw's relief cuts.
    clamp = cut(clamp, [box("RailSlot", (-0.0106, -0.03, -0.0035), (0.0106, 0.03, 0.001))])
    clamp = cut_detail(clamp, lambda: grooves("ClampRelief", 5, (0.0, -0.016, -0.0115), (0.0, 0.008, 0.0),
                                              (0.03, 0.0012, 0.0012)))
    group(clamp, "polymer")
    parts = [clamp]
    # The cross bolt: a slotted head on the left, a thumb wheel on the right.
    bolt = lathe("Bolt", [(-0.0130, 0.0), (-0.0130, 0.0038), (-0.0115, 0.0038), (-0.0115, 0.0)], 20, "X",
                 (0.0, 0.004, -0.0062))
    wheel = lathe("Wheel", [(0.0115, 0.0), (0.0115, 0.0068), (0.0150, 0.0068), (0.0156, 0.0058), (0.0156, 0.0)],
                  32, "X", (0.0, 0.004, -0.0062))
    bevel(bolt, 0.0003, 1)
    bevel(wheel, 0.0003, 1)
    bolt = cut_detail(bolt, lambda: [box("BoltSlot", (-0.0134, 0.004 - 0.0026, -0.0068), (-0.0126, 0.004 + 0.0026, -0.0056))])

    def wheel_ribs() -> list:
        out = []
        for k in range(20):
            g = box(f"WheelRib{k}", (0.0118, -0.0005, 0.0060), (0.0160, 0.0005, 0.0075))
            g.data.transform(Matrix.Translation((0.0, 0.004, -0.0062)) @ Matrix.Rotation(2.0 * np.pi * k / 20, 4, "X"))
            out.append(g)
        return out
    wheel = cut_detail(wheel, wheel_ribs)
    parts += [group(bolt, "steel"), group(wheel, "polymer")]
    # The grip: tapered, three finger grooves, an end cap that unscrews.
    profile = [(0.0, 0.0), (0.0, 0.0145), (0.012, 0.0150)]
    y = 0.022
    for _ in range(3):
        profile += [(y, 0.0158), (y + 0.006, 0.0146), (y + 0.012, 0.0158)]
        y += 0.016
    profile += [(0.084, 0.0162), (0.0848, 0.0154), (0.0856, 0.0166), (0.088, 0.0172), (0.095, 0.0172),
                (0.0975, 0.014), (0.0985, 0.0)]
    grip = lathe("Grip", profile, 36, "Y")
    # Grip ribs round the end cap, and stippled panels down the front and
    # back (pockets the stipple bump fills).
    def cap_ribs() -> list:
        out = []
        for k in range(24):
            g = box(f"CapRib{k}", (-0.0005, 0.0862, 0.0166), (0.0005, 0.0948, 0.020))
            g.data.transform(Matrix.Rotation(2.0 * np.pi * k / 24, 4, "Y"))
            out.append(g)
        return out
    grip = cut_detail(grip, cap_ribs)
    grip.data.transform(Matrix.Translation((0.0, 0.0, -0.010)) @ Matrix.Rotation(-np.pi / 2, 4, "X"))
    group(grip, "polymer")
    parts.append(grip)
    return {"Body": join("Body", parts)}


BUILDERS = {"suppressor": suppressor, "foregrip": foregrip}
