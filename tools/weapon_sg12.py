"""Models the SG-12 semi-automatic shotgun in Blender from real dimensions.
Imported by tools/build_weapons.py, which paints it (tools/weapon_finish.py)
and exports it like the other weapons.

Black Ops 2's S12 is a Saiga-12K: a box-fed, gas-operated 12 gauge on the
Kalashnikov action, with a railed handguard, a big muzzle brake, a
collapsible stock, and drum-and-post sights. This one is built on that
pattern (our own furniture and markings):

- a stamped receiver with its trunnion rivets, trigger and hammer pins,
  magazine-well dimples, a side optics rail on the left, and the long
  safety lever on the right over a cut ejection port;
- a railed dust cover with the recoil spring's button at its rear;
- a quad-rail handguard with rail covers on its sides and bottom, its
  retainer band behind it;
- a 400 mm barrel with the gas tube over it, a gas block with its two-way
  regulator and the front sight tower (open ears round the post), and a
  ported muzzle brake;
- a stamped trigger guard with the paddle magazine release at its front, a
  raked pistol grip with finger swells, and a collapsible stock on a buffer
  tube with its castle nut, adjustment lever and rubber butt pad;
- an eight-round polymer box magazine, its top shell between the lips.

The sights themselves (a ghost ring at the rail's rear and a fibre-optic
blade between the ears) are built by the view scene's IronSights node
(style `shotgun`) on the sight line this tool sets: 20 mm over the rail's
top, level.

Each part is built twice (see weapon_shapes `HIGH`): the game mesh, and a
high-detail twin with round bevels, rivets, pins, screws, serrations, rail
slots and engraved seams, baked onto it by tools/weapon_finish.py.

Gun space: metres; the receiver's top-rear corner at the origin, the top
of its side walls at z = 0, +Y toward the muzzle. The view's origin is the
rear sight (`EYE`).

Nodes: `Body`, `Magazine` with `Magazine/Rounds` (the top shell), the
spare magazine, `BoltCarrier` (the carrier in the port), `ChargingHandle`
(its handle, on the right), and `Trigger`.
"""

from __future__ import annotations

import bpy
import numpy as np
from mathutils import Matrix, Vector

from weapon_m870 import rounded
from weapon_shapes import (bevel, boolean, box, cut, cut_detail, detail, group, grooves, join, lathe, loft, pin,
                           screw, side_profile, sides, superellipse)

HIGH_DETAIL = True

# The receiver.
RECEIVER_LENGTH = 0.250
RECEIVER_HALF = 0.0170
RECEIVER_BOTTOM = -0.040
# Barrel: 400 mm of 22.6 mm tube, its axis 12 mm under the receiver's top.
BORE_Z = -0.012
BARREL_R = 0.0113
BARREL_END = RECEIVER_LENGTH + 0.405
BRAKE = (BARREL_END, BARREL_END + 0.080)
MUZZLE_Y = BRAKE[1]
# The dust cover's top and the Picatinny rail on it.
COVER_TOP = 0.0108
RAIL_TOP = 0.0205
RAIL_HEIGHT = 0.0094
# The quad-rail handguard: centred over the bore (the gas tube rides above
# the barrel), its top rail level with the cover's.
GUARD = (RECEIVER_LENGTH + 0.013, RECEIVER_LENGTH + 0.232)
GUARD_Z = RAIL_TOP - 0.0285
GUARD_HALF = 0.0205
# Gas block and the front sight on it.
GAS = (GUARD[1] + 0.014, GUARD[1] + 0.052)
FRONT_Y = GAS[0] + 0.019
# The magazine (rear top, front top, front bottom, rear bottom), canted
# forward as a Kalashnikov magazine is.
MAG_OUTLINE = [(0.142, -0.016, 0.004), (0.230, -0.016, 0.004), (0.247, -0.183, 0.010), (0.162, -0.188, 0.010)]
MAG_HALF = 0.0155
# A 12 gauge shell: 20.5 mm across, 70 mm long.
SHELL_R = 0.01025
SHELL_LENGTH = 0.070
# The pistol grip: the top of its axis, its rake back from vertical, and its
# length.
GRIP_TOP = (0.026, RECEIVER_BOTTOM)
GRIP_RAKE = np.radians(22.0)
GRIP_LENGTH = 0.110
# The buffer tube and the stock on it.
TUBE_Z = -0.019
TUBE_R = 0.0148
STOCK = (-0.080, -0.262)
BUTT_Y = -0.277
# The sight line: the ghost ring over the rail's rear, 20 mm up; the
# blade at the same height.
SIGHT_HEIGHT = 0.020
EYE = (0.020, RAIL_TOP + SIGHT_HEIGHT)


def view_matrix() -> Matrix:
    """Gun space to view space: the rear sight at the origin; the line to the
    front blade's tip is level, so no pitch."""
    return Matrix.Translation(-Vector((0.0, EYE[0], EYE[1])))


# --- Shape helpers -----------------------------------------------------------


def prism(name: str, outline_xz, y0: float, y1: float):
    """An outline of (x, z) points (anticlockwise seen from +y) extruded
    along the gun from y0 to y1."""
    return loft(name, [[(x, y0, z) for x, z in outline_xz], [(x, y1, z) for x, z in outline_xz]])


def picatinny(name: str, y0: float, y1: float, base: float, turn: float = 0.0, at=(0.0, 0.0), sink: float = 0.0):
    """A MIL-STD-1913 rail from y0 to y1 standing up from `base` (its top
    RAIL_HEIGHT higher), with its cross slots every 10 mm, turned `turn`
    radians about the gun's axis round `at` (x, z) for the side and bottom
    rails."""
    top = base + RAIL_HEIGHT
    profile = [(-0.0078, base - sink), (0.0078, base - sink), (0.0078, top - 0.0045), (0.0106, top - 0.0027),
               (0.0106, top - 0.0014), (0.0092, top), (-0.0092, top), (-0.0106, top - 0.0014),
               (-0.0106, top - 0.0027), (-0.0078, top - 0.0045)]
    rail = prism(name, profile, y0, y1)
    bevel(rail, 0.0004, 1)
    count = int((y1 - y0 - 0.006) / 0.010)
    start = y0 + (y1 - y0 - (count - 1) * 0.010) / 2.0
    slots = grooves(name + "Slot", count, (0.0, start, top), (0.0, 0.010, 0.0), (0.03, 0.0053, 0.0062))
    for s in slots:
        bevel(s, 0.0003, 1)
    rail = cut(rail, slots)
    if turn:
        rail.data.transform(Matrix.Translation((at[0], 0.0, at[1])) @ Matrix.Rotation(turn, 4, "Y")
                            @ Matrix.Translation((-at[0], 0.0, -at[1])))
    return rail


def rivet(name: str, y: float, z: float, side: float, radius: float = 0.0021):
    """A domed rivet head on a receiver wall (side -1 the left, +1 the right)."""
    head = lathe(name, [(-0.0005, 0.0), (-0.0005, radius), (0.0002, radius), (0.0006, radius * 0.75),
                        (0.0008, 0.0)], 20, "X")
    if side > 0:
        head.data.transform(Matrix.Translation((RECEIVER_HALF, y, z)))
        return head
    return _left(head, (-RECEIVER_HALF, y, z))


def _left(obj, at):
    """Mirrors a part built facing +X to face -X and moves it to `at`."""
    obj.data.transform(Matrix.Translation(Vector(at)) @ Matrix.Scale(-1.0, 4, (1.0, 0.0, 0.0)))
    obj.data.flip_normals()
    return obj


def both_sides(make) -> list:
    """`make(side)` for the left (-1) and the right (+1)."""
    return make(-1.0) + make(1.0)


# --- The receiver ----------------------------------------------------------


def receiver() -> list:
    outline = rounded([
        (0.000, 0.000, 0.0), (RECEIVER_LENGTH, 0.000, 0.0), (RECEIVER_LENGTH, RECEIVER_BOTTOM, 0.003),
        (0.000, RECEIVER_BOTTOM, 0.004),
    ], 0.0, steps=4)
    body = side_profile("Receiver", outline, -RECEIVER_HALF, RECEIVER_HALF)
    bevel(body, 0.0016, 3)
    # The magazine well, the ejection port (on the right, under the cover),
    # and the slot the charging handle rides in ahead of it.
    (y0, _, _), (y1, _, _) = MAG_OUTLINE[0], MAG_OUTLINE[1]
    well = box("Well", (-MAG_HALF - 0.0002, y0 - 0.001, RECEIVER_BOTTOM - 0.01), (MAG_HALF + 0.0002, y1 + 0.002, -0.0155))
    port = box("Port", (0.0, 0.110, -0.026), (0.03, 0.198, 0.002))
    bevel(port, 0.0012, 2)
    slot = box("HandleSlot", (0.008, 0.190, -0.0135), (0.03, 0.214, -0.0055))
    body = cut(body, [well, port, slot])
    # Stamped dimples over the magazine well that guide it in, and the seam
    # where the rear trunnion's tang meets the wall.
    def stamping() -> list:
        out = [_dimple(f"Dimple{s}", 0.186, -0.027, s) for s in (-1.0, 1.0)]
        for s in (-1.0, 1.0):
            x0, x1 = sorted((s * (RECEIVER_HALF - 0.0003), s * (RECEIVER_HALF + 0.001)))
            out.append(box(f"Seam{s}", (x0, 0.030, -0.039), (x1, 0.0305, -0.002)))
        return out

    body = cut_detail(body, stamping)
    group(body, "enamel")
    parts = [body]

    # Rivets: the rear trunnion's, the front trunnion's, and the trigger
    # guard's; the trigger and hammer pins between.
    def heads() -> list:
        out = []
        for s in (-1.0, 1.0):
            for k, (y, z) in enumerate([(0.008, -0.009), (0.008, -0.030), (0.020, -0.020), (0.232, -0.008),
                                        (0.242, -0.008), (0.237, -0.030), (0.242, -0.031), (0.050, -0.036),
                                        (0.128, -0.036)]):
                out.append(rivet(f"Rivet{s}{k}", y, z, s))
            for y in (0.064, 0.090):
                out.append(pin(f"Pin{s}{y}", (s * RECEIVER_HALF, y, -0.031), "X" if s > 0 else "-X", 0.0024, 0.0003))
        return out

    parts += [group(p, "enamel") for p in detail(heads)]
    return parts


def _dimple(name: str, y: float, z: float, side: float):
    """A shallow oval dimple pressed into a wall."""
    d = lathe(name, [(-0.003, 0.0)] + [(-0.003 + 0.003 * (1 - np.cos(a)), 0.006 * np.sin(a))
                                        for a in np.linspace(0.2, np.pi - 0.2, 6)] + [(0.003, 0.0)], 24, "X")
    d.data.transform(Matrix.Translation((side * (RECEIVER_HALF + 0.0026), y, z)) @ Matrix.Diagonal((1.0, 1.9, 1.0, 1.0)))
    return d


def dust_cover() -> list:
    """The railed cover over the action, its rail, and the recoil spring
    guide's button through its rear."""
    half = RECEIVER_HALF + 0.0006

    def section(top: float) -> list:
        # The upper half of a rounded box over the receiver's top, closed
        # along the bottom at its lip.
        pts = []
        n = sides(20)
        for k in range(n + 1):
            a = np.pi * k / n
            c, s = np.cos(a), np.sin(a)
            pts.append((half * np.sign(c) * abs(c) ** (2.0 / 3.2), -0.006 + (top + 0.006) * abs(s) ** (2.0 / 3.2)))
        return pts

    rings = []
    for y, top in ((0.003, 0.004), (0.008, COVER_TOP - 0.0015), (0.014, COVER_TOP), (RECEIVER_LENGTH + 0.002, COVER_TOP)):
        rings.append([(x, y, z) for x, z in section(top)])
    cover = loft("Cover", rings)
    bevel(cover, 0.0008, 2)
    # Stiffening ribs pressed across its sides, as on a stamped cover.
    cover = cut_detail(cover, lambda: [
        box(f"CoverRib{s}{k}", (min(s * (half - 0.0004), s * (half + 0.002)), y, -0.0045),
            (max(s * (half - 0.0004), s * (half + 0.002)), y + 0.0016, 0.004))
        for s in (-1.0, 1.0) for k, y in enumerate((0.022, 0.030))])
    group(cover, "enamel")
    rail = picatinny("CoverRail", 0.026, 0.240, RAIL_TOP - RAIL_HEIGHT, sink=0.002)
    group(rail, "anodised_grey")
    button = lathe("SpringButton", [(-0.004, 0.0), (-0.004, 0.0038), (0.004, 0.0038), (0.0045, 0.003),
                                    (0.0045, 0.0)], 24, "Y", (0.0, 0.0, -0.0005))
    bevel(button, 0.0005, 1)
    group(button, "steel")
    parts = [cover, rail, button]
    # The rail's clamp screws, two each side at its ends.
    for s in (-1.0, 1.0):
        for y in (0.034, 0.232):
            parts += [group(p, "steel") for p in detail(lambda: [
                screw(f"RailScrew{s}{y}", (s * (half - 0.0004), y, 0.002), "X" if s > 0 else "-X", 0.0022, 0.0005)])]
    return parts


REAR_HINGE = (EYE[0], RAIL_TOP + 0.006)


def rear_sight() -> tuple[list, list]:
    """A ghost-ring rear sight on the cover's rail: a clamp base, two wings
    standing round the ring, and the ring itself, 5.8 mm across inside and
    thin, as a ghost ring is (the eye centres the post in it without
    seeing its edge)."""
    y0, y1 = EYE[0] - 0.014, EYE[0] + 0.016
    base = side_profile("RearBase", rounded([(y0, RAIL_TOP - 0.004, 0.0), (y1, RAIL_TOP - 0.004, 0.0),
                                             (y1, RAIL_TOP + 0.004, 0.003), (y1 - 0.006, RAIL_TOP + 0.007, 0.002),
                                             (y0, RAIL_TOP + 0.007, 0.002)], 0.0, steps=4), -0.0118, 0.0118)
    bevel(base, 0.0008, 2)
    base = cut(base, [box("RearChannel", (-0.0106, y0 - 0.01, RAIL_TOP - 0.006), (0.0106, y1 + 0.01, RAIL_TOP + 0.0002))])
    # The base stays on the rail; everything above its hinge folds flat
    # forward under an optic (the `RearSight` node), wings and all, so none
    # of it stands in a red dot's window.
    hinge = lathe("RearHinge", [(-0.0105, 0.0), (-0.0105, 0.0022), (0.0105, 0.0022), (0.0105, 0.0)], 20, "X",
                  (0.0, REAR_HINGE[0], REAR_HINGE[1]))
    fixed = [base]
    parts = [hinge]
    for s in (-1.0, 1.0):
        x0, x1 = sorted((s * 0.0075, s * 0.0105))
        wing = side_profile(f"Wing{s}", rounded([(EYE[0] - 0.008, RAIL_TOP + 0.0045, 0.0), (EYE[0] + 0.008, RAIL_TOP + 0.0045, 0.0),
                                                 (EYE[0] + 0.004, EYE[1] + 0.0065, 0.003),
                                                 (EYE[0] - 0.006, EYE[1] + 0.0065, 0.003)], 0.0, steps=5), x0, x1)
        bevel(wing, 0.0005, 2)
        parts.append(wing)
    ring = lathe("GhostRing", [(EYE[0] - 0.0015, 0.0029), (EYE[0] - 0.0015, 0.0056), (EYE[0] + 0.0015, 0.0056),
                               (EYE[0] + 0.0015, 0.0029)], 40, "Y", (0.0, 0.0, EYE[1]))
    bevel(ring, 0.0004, 2)
    stem = box("RingStem", (-0.0040, EYE[0] - 0.0014, RAIL_TOP + 0.005), (0.0040, EYE[0] + 0.0014, EYE[1] - 0.0052))
    bevel(stem, 0.0004, 1)
    # The windage screw through the base, and the elevation drum's flutes.
    parts += [ring, stem]
    fixed += detail(lambda: [screw("WindageScrew", (0.0118, EYE[0] + 0.009, RAIL_TOP + 0.001), "X", 0.0022, 0.0004,
                                   slot="slot")])
    for p in fixed + parts:
        group(p, "sight_steel")
    return fixed, parts


def fibre() -> object:
    """The front post's fibre-optic rod, in its groove: its end toward the
    eye glows (the shared tritium material)."""
    rod = lathe("Fibre", [(FRONT_Y - 0.0035, 0.0), (FRONT_Y - 0.0035, 0.0008), (FRONT_Y + 0.0015, 0.0008),
                          (FRONT_Y + 0.0015, 0.0)], 16, "Y", (0.0, 0.0, EYE[1] - 0.0009))
    obj = join("SightGlow", [rod])
    import bpy
    glow = bpy.data.materials.get("Glow") or bpy.data.materials.new("Glow")
    obj.data.materials.clear()
    obj.data.materials.append(glow)
    return obj


def side_rail() -> list:
    """The Kalashnikov side mount: a dovetail plate riveted to the left
    wall, its three lightening cuts and its rivets."""
    x0, x1 = -RECEIVER_HALF - 0.0028, -RECEIVER_HALF + 0.0002
    plate = side_profile("SideRail", rounded([(0.034, -0.025, 0.0015), (0.138, -0.025, 0.0015), (0.138, -0.008, 0.0015),
                                               (0.034, -0.008, 0.0015)], 0.0), x0, x1)
    bevel(plate, 0.0007, 2)
    holes = [box(f"SideHole{k}", (x0 - 0.001, y, -0.0195), (x0 + 0.0015, y + 0.016, -0.0135))
             for k, y in enumerate((0.058, 0.082, 0.106))]
    for h in holes:
        bevel(h, 0.0008, 1)
    plate = cut(plate, holes)
    group(plate, "enamel")
    parts = [plate]
    for k, y in enumerate(detail(lambda: [0.043, 0.128])):
        r = lathe(f"SideRivet{k}", [(-0.0005, 0.0), (-0.0005, 0.0018), (0.0001, 0.0018), (0.0005, 0.0012),
                                     (0.0006, 0.0)], 16, "X", (0.0, 0.0, 0.0))
        _left(r, (x0, y, -0.0165))
        parts.append(group(r, "enamel"))
    return parts


def safety_lever() -> list:
    """The long safety lever on the right, down at fire, over the port's
    rear; its pivot at the receiver's rear."""
    x0, x1 = RECEIVER_HALF - 0.0002, RECEIVER_HALF + 0.0016
    lever = side_profile("Safety", rounded([
        (0.010, -0.007, 0.004), (0.024, -0.008, 0.002), (0.120, -0.019, 0.001), (0.150, -0.022, 0.003),
        (0.152, -0.030, 0.002), (0.138, -0.029, 0.001), (0.024, -0.020, 0.003), (0.010, -0.019, 0.004),
    ], 0.0, steps=3), x0, x1)
    bevel(lever, 0.0004, 1)
    tab = box("SafetyTab", (x1 - 0.0004, 0.140, -0.030), (x1 + 0.0035, 0.152, -0.0255))
    bevel(tab, 0.0006, 2)
    # Serrations on the tab's face, where the finger pushes it.
    tab = cut_detail(tab, lambda: grooves("TabSerr", 5, (x1 + 0.0035, 0.1415, -0.028), (0.0, 0.002, 0.0),
                                          (0.0012, 0.0008, 0.008)))
    hub = lathe("SafetyHub", [(x0, 0.0), (x0, 0.0062), (x1 + 0.0006, 0.0062), (x1 + 0.0009, 0.004),
                              (x1 + 0.0009, 0.0)], 24, "X", (0.0, 0.016, -0.013))
    parts = [lever, tab, hub]
    for p in parts:
        group(p, "steel")
    # Serrations on the tab's face, where the finger pushes it.
    return parts


# --- Trigger group, grip ------------------------------------------------------


def trigger_group() -> tuple[list, object]:
    # A stamped guard: a flat strip from the grip forward under the
    # trigger and up to the receiver ahead of it.
    outer = rounded([(0.036, RECEIVER_BOTTOM + 0.001, 0.0), (0.138, RECEIVER_BOTTOM + 0.001, 0.0),
                     (0.138, -0.050, 0.004), (0.122, -0.071, 0.012), (0.056, -0.073, 0.014),
                     (0.036, -0.062, 0.006)], 0.0, steps=8)
    guard = side_profile("Guard", outer, -0.0052, 0.0052)
    bevel(guard, 0.0012, 2)
    hole = side_profile("GuardHole", rounded([(0.042, -0.043, 0.002), (0.131, -0.043, 0.002), (0.131, -0.050, 0.003),
                                              (0.118, -0.068, 0.009), (0.060, -0.069, 0.011),
                                              (0.042, -0.060, 0.004)], 0.0, steps=8), -0.02, 0.02)
    guard = boolean(guard, hole, "DIFFERENCE")
    group(guard, "enamel")
    # The paddle magazine release ahead of the guard.
    release = side_profile("Release", rounded([(0.136, RECEIVER_BOTTOM, 0.0), (0.141, RECEIVER_BOTTOM, 0.0),
                                                (0.141, -0.055, 0.002), (0.133, -0.062, 0.002),
                                                (0.128, -0.061, 0.001), (0.136, -0.054, 0.002)], 0.0, steps=3),
                           -0.006, 0.006)
    bevel(release, 0.0005, 1)
    release = cut_detail(release, lambda: grooves("ReleaseSerr", 4, (0.0, 0.1325, -0.0605), (0.0, 0.0015, 0.0),
                                                  (0.02, 0.0006, 0.0018)))
    group(release, "steel")
    trigger = side_profile("TriggerBlade", rounded([
        (0.084, RECEIVER_BOTTOM + 0.002, 0.0), (0.094, RECEIVER_BOTTOM + 0.002, 0.0), (0.093, -0.050, 0.004),
        (0.088, -0.061, 0.004), (0.080, -0.066, 0.0015), (0.077, -0.064, 0.0015), (0.084, -0.054, 0.004),
    ], 0.0, steps=5), -0.0028, 0.0028)
    bevel(trigger, 0.0007, 2)
    trigger = cut_detail(trigger, lambda: grooves("TriggerSerr", 5, (0.0, 0.0885, -0.0555), (0.0, -0.0012, -0.0019),
                                                  (0.01, 0.0006, 0.0006)))
    group(trigger, "steel")
    return [guard, release], trigger


def pistol_grip() -> list:
    """A raked polymer grip, full in the palm, with three finger swells
    down its front and a grip screw up through its base."""
    top = Vector((0.0, GRIP_TOP[0], GRIP_TOP[1] + 0.004))
    axis = Vector((0.0, -np.sin(GRIP_RAKE), -np.cos(GRIP_RAKE)))
    fwd = Vector((0.0, np.cos(GRIP_RAKE), -np.sin(GRIP_RAKE)))
    rings = []
    count = 36
    for t in np.linspace(0.0, 1.0, 34):
        d = t * GRIP_LENGTH
        half_x = 0.0128 + 0.0022 * np.sin(np.pi * min(t / 0.8, 1.0))
        back = 0.0205 + 0.003 * np.sin(np.pi * min(t / 0.85, 1.0))
        front = 0.0205 + 0.0015 * np.sin(np.pi * min(t / 0.85, 1.0))
        # Finger swells: three bumps down the front.
        swell = 0.0018 * abs(np.sin(np.pi * (t - 0.12) / 0.26)) if 0.12 < t < 0.9 else 0.0
        if t > 0.96:
            k = (t - 0.96) / 0.04
            half_x *= 1.0 - 0.25 * k * k
            back *= 1.0 - 0.12 * k * k
            front *= 1.0 - 0.12 * k * k
        c = top + axis * d
        ring = []
        for x, u in superellipse(0.0, 0.0, half_x, 1.0, count, 2.6):
            depth = (front + swell) * u if u > 0 else back * u
            p = c + Vector((x, 0.0, 0.0)) + fwd * depth
            ring.append(tuple(p))
        rings.append(ring)
    grip = loft("Grip", rings, organic=True)
    group(grip, "polymer")
    return [grip]


# --- Barrel, handguard, gas block, brake -------------------------------------


def barrel() -> list:
    tube = lathe("Barrel", [(RECEIVER_LENGTH, 0.0), (RECEIVER_LENGTH, BARREL_R), (BARREL_END, BARREL_R),
                            (BARREL_END, 0.0)], 32, "Y", (0.0, 0.0, BORE_Z))
    group(tube, "steel")
    gas_tube = lathe("GasTube", [(GUARD[1] - 0.010, 0.0), (GUARD[1] - 0.010, 0.0068), (GAS[0] + 0.004, 0.0068),
                                 (GAS[0] + 0.004, 0.0)], 24, "Y", (0.0, 0.0, BORE_Z + 0.0165))
    group(gas_tube, "steel")
    return [tube, gas_tube]


def gas_block() -> list:
    """The gas block clamped round the barrel and the tube, the regulator
    at its front, and the front sight tower on top: a post between two
    open ears (IronSights draws the post)."""
    y0, y1 = GAS
    front_base = EYE[1] - 0.0222
    block = side_profile("GasBlock", rounded([
        (y0, BORE_Z - BARREL_R - 0.0045, 0.003), (y1 - 0.010, BORE_Z - BARREL_R - 0.0045, 0.006),
        (y1, BORE_Z - 0.004, 0.004), (y1, BORE_Z + 0.022, 0.004), (y0 + 0.008, BORE_Z + 0.025, 0.004),
        (y0, BORE_Z + 0.024, 0.003),
    ], 0.0, steps=4), -0.0125, 0.0125)
    bevel(block, 0.0012, 2)
    # Lightening flutes along its sides, as on a cast block.
    block = cut(block, [box(f"Flute{s}", (min(s * 0.0115, s * 0.02), y0 + 0.006, BORE_Z - 0.010),
                            (max(s * 0.0115, s * 0.02), y1 - 0.014, BORE_Z - 0.004)) for s in (-1.0, 1.0)])
    # The barrel and tube go through it: their holes face out of its ends.
    group(block, "steel")
    tower = side_profile("Tower", rounded([
        (FRONT_Y - 0.010, BORE_Z + 0.020, 0.0), (FRONT_Y + 0.010, BORE_Z + 0.020, 0.0),
        (FRONT_Y + 0.0075, front_base, 0.002), (FRONT_Y - 0.0075, front_base, 0.002),
    ], 0.0, steps=3), -0.0058, 0.0058)
    bevel(tower, 0.0008, 2)
    group(tower, "sight_steel")
    collar = lathe("BarrelBand", [(y0 - 0.010, 0.0), (y0 - 0.010, BARREL_R + 0.0022), (y0 - 0.001, BARREL_R + 0.0022),
                                  (y0 - 0.001, 0.0)], 32, "Y", (0.0, 0.0, BORE_Z))
    bevel(collar, 0.0006, 2)
    group(collar, "steel")
    parts = [block, tower, collar]
    for s in (-1.0, 1.0):
        x0, x1 = sorted((s * 0.0042, s * 0.0078))
        ear = side_profile(f"Ear{s}", rounded([
            (FRONT_Y - 0.0065, front_base - 0.001, 0.0), (FRONT_Y + 0.0065, front_base - 0.001, 0.0),
            (FRONT_Y + 0.004, EYE[1] + 0.0025, 0.0025), (FRONT_Y - 0.004, EYE[1] + 0.0025, 0.0025),
        ], 0.0, steps=4), x0, x1)
        bevel(ear, 0.0005, 2)
        parts.append(group(ear, "sight_steel"))
    # The post: a 2.4 mm blade from the tower to the sight line, its top
    # grooved for the fibre (`SightGlow`, built by `fibre`).
    post = side_profile("Post", [
        (FRONT_Y - 0.0035, front_base - 0.001), (FRONT_Y + 0.0045, front_base - 0.001),
        (FRONT_Y + 0.0015, EYE[1]), (FRONT_Y - 0.0035, EYE[1]),
    ], -0.0012, 0.0012)
    post = cut(post, [box("FibreGroove", (-0.0008, FRONT_Y - 0.004, EYE[1] - 0.0018), (0.0008, FRONT_Y + 0.002, EYE[1] + 0.001))])
    bevel(post, 0.0002, 1)
    parts.append(group(post, "sight_steel"))
    regulator = lathe("Regulator", [(y1, 0.0), (y1, 0.0062), (y1 + 0.006, 0.0062), (y1 + 0.007, 0.005),
                                    (y1 + 0.007, 0.0)], 24, "Y", (0.0, 0.0, BORE_Z + 0.0165))
    bevel(regulator, 0.0004, 1)
    regulator = cut_detail(regulator, lambda: [box("RegSlot", (-0.0062, y1 + 0.005, BORE_Z + 0.0158),
                                                   (0.0062, y1 + 0.008, BORE_Z + 0.0172))])
    parts.append(group(regulator, "steel"))
    # The block's cross pins.
    for k, y in enumerate((y0 + 0.008, y1 - 0.008)):
        parts += [group(p, "steel") for p in detail(lambda: [
            pin(f"GasPin{k}{s}", (s * 0.0125, y, BORE_Z - 0.003), "X" if s > 0 else "-X", 0.0018, 0.0002)
            for s in (-1.0, 1.0)])]
    return parts


def brake() -> list:
    """A ported brake: three side ports each side and vents on top."""
    y0, y1 = BRAKE
    r = 0.0158
    shell = lathe("Brake", [(y0, 0.0104), (y0, r - 0.001), (y0 + 0.002, r), (y1 - 0.003, r), (y1, r - 0.003),
                            (y1, 0.0098)], 40, "Y", (0.0, 0.0, BORE_Z))
    bevel(shell, 0.0005, 1)
    ports = [box(f"Port{k}", (-0.03, y0 + 0.018 + k * 0.019, BORE_Z - 0.0042),
                 (0.03, y0 + 0.029 + k * 0.019, BORE_Z + 0.0042)) for k in range(3)]
    for p in ports:
        bevel(p, 0.0015, 2)
    shell = cut(shell, ports)
    shell = cut_detail(shell, lambda: [lathe(f"Vent{k}", [(-0.003, 0.0), (-0.003, 0.0022), (0.03, 0.0022), (0.03, 0.0)],
                                             16, "Z", (0.0, y0 + 0.022 + k * 0.019, BORE_Z))
                                       for k in range(3)] + [
        # The wrench flats behind the ports.
        box(f"Flat{s}", (min(s * 0.0148, s * 0.03), y0 + 0.003, BORE_Z - 0.02),
            (max(s * 0.0148, s * 0.03), y0 + 0.012, BORE_Z + 0.02)) for s in (-1.0, 1.0)])
    group(shell, "steel")
    return [shell]


def handguard() -> list:
    """The quad rail: a rounded square tube, a Picatinny rail on each face,
    polymer ladder covers on the bottom and sides where the hand goes, and
    the retainer band behind it."""
    y0, y1 = GUARD
    pts = superellipse(0.0, GUARD_Z, GUARD_HALF, GUARD_HALF, 32, 5.0)
    body = prism("Handguard", pts, y0, y1)
    bevel(body, 0.0012, 2)
    # Hollow ends round the barrel.
    ends = [lathe(f"GuardEnd{k}", [(y - 0.004, 0.0), (y - 0.004, 0.0165), (y + 0.004, 0.0165), (y + 0.004, 0.0)],
                  32, "Y", (0.0, 0.0, GUARD_Z)) for k, y in enumerate((y0, y1))]
    # Vents on the four corner chamfers between the rails.
    vents = []
    for k in range(4):
        a = np.pi / 4 + k * np.pi / 2
        for j in range(5):
            y = y0 + 0.040 + j * 0.034
            v = box(f"Vent{k}{j}", (-0.0026, y, 0.0205), (0.0026, y + 0.018, 0.03))
            bevel(v, 0.0012, 2)
            v.data.transform(Matrix.Translation((0.0, 0.0, GUARD_Z)) @ Matrix.Rotation(a, 4, "Y"))
            vents.append(v)
    body = cut(body, ends + vents)
    group(body, "anodised_grey")
    parts = [body]
    base = GUARD_Z + 0.0285 - RAIL_HEIGHT
    for k, turn in enumerate((0.0, np.pi / 2, np.pi, -np.pi / 2)):
        rail = picatinny(f"GuardRail{k}", y0 + 0.004, y1 - 0.004, base, turn, (0.0, GUARD_Z))
        parts.append(group(rail, "anodised_grey"))
    # Ladder covers: bottom (y 0.290-0.420) and both sides (0.300-0.400).
    for k, (turn, a, b) in enumerate(((np.pi, y0 + 0.024, y0 + 0.160), (np.pi / 2, y0 + 0.034, y0 + 0.140),
                                      (-np.pi / 2, y0 + 0.034, y0 + 0.140))):
        top = base + RAIL_HEIGHT + 0.0015
        cover = prism(f"RailCover{k}", rounded([(-0.0128, base + 0.0005, 0.0), (0.0128, base + 0.0005, 0.0),
                                                 (0.0128, top - 0.002, 0.002), (0.0105, top, 0.002),
                                                 (-0.0105, top, 0.002), (-0.0128, top - 0.002, 0.002)],
                                                0.0, steps=3), a, b)
        bevel(cover, 0.0008, 2)
        # Its grip ribs across.
        ribs = [box(f"CoverRib{k}{j}", (-0.02, a + 0.006 + j * 0.0082, top - 0.0011), (0.02, a + 0.0095 + j * 0.0082, top + 0.002))
                for j in range(int((b - a - 0.010) / 0.0082))]
        cover = cut(cover, ribs)
        cover.data.transform(Matrix.Translation((0.0, 0.0, GUARD_Z)) @ Matrix.Rotation(turn, 4, "Y")
                             @ Matrix.Translation((0.0, 0.0, -GUARD_Z)))
        parts.append(group(cover, "polymer"))
    # Cross screws at the guard's ends, on its sides.
    for s in (-1.0, 1.0):
        for y in (y0 + 0.012, y1 - 0.012):
            parts += [group(p, "steel") for p in detail(lambda: [
                screw(f"GuardScrew{s}{y}", (s * (GUARD_HALF - 0.0002), y, GUARD_Z - 0.0135), "X" if s > 0 else "-X",
                      0.0024, 0.0005)])]
    # The retainer band between the receiver and the guard, with its lever.
    band = prism("Retainer", superellipse(0.0, BORE_Z - 0.002, 0.0175, 0.0215, 28, 4.0), RECEIVER_LENGTH - 0.001, y0)
    bevel(band, 0.0008, 2)
    parts.append(group(band, "enamel"))
    lever = box("RetainerLever", (0.0168, RECEIVER_LENGTH + 0.002, -0.026), (0.0195, RECEIVER_LENGTH + 0.011, 0.004))
    bevel(lever, 0.0006, 2)
    parts.append(group(lever, "steel"))
    return parts


# --- Stock --------------------------------------------------------------------


def stock() -> list:
    """The buffer tube on its adapter, the castle nut, and a collapsible
    polymer stock with a rubber butt pad, a sling slot, and the adjustment
    lever under its front."""
    adapter = side_profile("Adapter", rounded([(-0.016, -0.001, 0.004), (0.002, -0.001, 0.0),
                                                (0.002, RECEIVER_BOTTOM + 0.002, 0.0),
                                                (-0.006, RECEIVER_BOTTOM + 0.002, 0.006), (-0.016, -0.036, 0.006)],
                                               0.0, steps=4), -RECEIVER_HALF + 0.0008, RECEIVER_HALF - 0.0008)
    bevel(adapter, 0.0012, 2)
    group(adapter, "enamel")
    tube = lathe("Tube", [(STOCK[1] + 0.02, 0.0), (STOCK[1] + 0.02, TUBE_R), (-0.016, TUBE_R), (-0.016, 0.0)],
                 32, "Y", (0.0, 0.0, TUBE_Z))
    # The detent holes along the tube's underside.
    tube = cut(tube, [lathe(f"Detent{k}", [(-0.03, 0.0), (-0.03, 0.0021), (0.0, 0.0021), (0.0, 0.0)], 12, "Z",
                            (0.0, -0.028 - k * 0.0095, TUBE_Z - TUBE_R + 0.0015)) for k in range(4)])
    group(tube, "aluminium")
    nut = lathe("CastleNut", [(-0.026, 0.0), (-0.026, 0.0172), (-0.0185, 0.0172), (-0.0175, 0.0162), (-0.0175, 0.0)],
                40, "Y", (0.0, 0.0, TUBE_Z))
    bevel(nut, 0.0004, 1)
    notches = []
    for k in range(3):
        n = box(f"Notch{k}", (-0.0026, -0.0295, 0.0145), (0.0026, -0.0215, 0.025))
        n.data.transform(Matrix.Translation((0.0, 0.0, TUBE_Z)) @ Matrix.Rotation(np.pi / 3 + k * 2 * np.pi / 3, 4, "Y"))
        notches.append(n)
    nut = cut(nut, notches)
    group(nut, "steel")
    plate = lathe("EndPlate", [(-0.0285, 0.0), (-0.0285, 0.0182), (-0.026, 0.0182), (-0.026, 0.0)], 40, "Y",
                  (0.0, 0.0, TUBE_Z))
    group(plate, "steel")

    # The stock: (y, top, bottom, half-width) along it.
    def at(y: float) -> tuple[float, float, float]:
        t = (STOCK[0] - y) / (STOCK[0] - STOCK[1])
        top = TUBE_Z + TUBE_R + 0.0042 + 0.0012 * min(t / 0.18, 1.0)
        knee = 0.22
        bottom = TUBE_Z - TUBE_R - 0.0065 - (0.0 if t < knee else (t - knee) / (1 - knee) * 0.064)
        half = 0.0188 + 0.0025 * t
        return top, bottom, half

    rings = []
    ys = list(np.linspace(STOCK[0], STOCK[1], 40))
    for k, y in enumerate(ys):
        top, bottom, half = at(y)
        if k == 0:
            top, bottom, half = top - 0.003, bottom + 0.003, half - 0.003
        mid, h = (top + bottom) / 2.0, (top - bottom) / 2.0
        rings.append([(x, y, z) for x, z in superellipse(0.0, mid, half, h, 40, 3.6)])
    body = loft("Stock", rings, organic=True)
    # The sling slot through the toe, and the cut under the comb's front
    # where the thumb goes.
    slot = box("SlingSlot", (-0.03, STOCK[1] + 0.010, at(STOCK[1] + 0.02)[1] + 0.006),
               (0.03, STOCK[1] + 0.034, at(STOCK[1] + 0.02)[1] + 0.017))
    bevel(slot, 0.003, 3)
    body = cut(body, [slot])
    group(body, "polymer")
    lever = side_profile("StockLever", rounded([(STOCK[0] - 0.008, TUBE_Z - TUBE_R - 0.004, 0.0),
                                                 (STOCK[0] - 0.040, TUBE_Z - TUBE_R - 0.0055, 0.002),
                                                 (STOCK[0] - 0.040, TUBE_Z - TUBE_R - 0.0115, 0.002),
                                                 (STOCK[0] - 0.012, TUBE_Z - TUBE_R - 0.0105, 0.003)], 0.0, steps=3),
                         -0.0055, 0.0055)
    bevel(lever, 0.0006, 2)
    lever = cut_detail(lever, lambda: grooves("LeverSerr", 6, (0.0, STOCK[0] - 0.036, TUBE_Z - TUBE_R - 0.0118),
                                              (0.0, 0.004, 0.0), (0.02, 0.0012, 0.0014)))
    group(lever, "polymer")
    # The pad: the butt's section a little proud, 15 mm deep, its back
    # rounded, with grip grooves across it.
    top, bottom, half = at(STOCK[1])
    pad_rings = []
    for y, grow in ((STOCK[1] + 0.0005, 0.0006), (STOCK[1] - 0.006, 0.0012), (BUTT_Y + 0.003, 0.001), (BUTT_Y, -0.002)):
        mid, h = (top + bottom) / 2.0, (top - bottom) / 2.0 + grow
        pad_rings.append([(x, y, z) for x, z in superellipse(0.0, mid, half + grow, h, 40, 3.6)])
    pad = loft("Pad", pad_rings, organic=True)
    pad = cut_detail(pad, lambda: grooves("PadGroove", 9, (0.0, BUTT_Y - 0.001, bottom + 0.008), (0.0, 0.0, 0.0105),
                                          (0.06, 0.0035, 0.0028)))
    group(pad, "rubber")
    return [adapter, tube, nut, plate, body, lever, pad]


# --- Moving parts -------------------------------------------------------------


def magazine() -> tuple[object, object]:
    """The eight-round polymer magazine and the shell at its top."""
    outline = rounded(MAG_OUTLINE, 0.0, steps=5)
    body = side_profile("Magazine", outline, -MAG_HALF, MAG_HALF)
    bevel(body, 0.0016, 2)
    (y0, z0, _), (y1, _, _) = MAG_OUTLINE[0], MAG_OUTLINE[1]
    mouth = box("Mouth", (-SHELL_R - 0.0004, y0 + 0.008, z0 - 0.012), (SHELL_R + 0.0004, y1 - 0.008, z0 + 0.01))
    body = cut(body, [mouth])
    parts = [body]
    # Raised reinforcing ribs on each side: a frame round a panel and two
    # across it; the front locking lug and the rear catch lug.
    for s in (-1.0, 1.0):
        x0, x1 = sorted((s * (MAG_HALF - 0.0003), s * (MAG_HALF + 0.0011)))
        for k, z in enumerate((-0.060, -0.102, -0.144)):
            ya = y0 + 0.010 + (z - z0) / (MAG_OUTLINE[3][1] - z0) * 0.020
            rib = box(f"MagRib{s}{k}", (x0, ya, z), (x1, ya + 0.070, z + 0.0045))
            bevel(rib, 0.0005, 1)
            parts.append(rib)
    lug = box("FrontLug", (-0.006, y1 - 0.001, z0 - 0.009), (0.006, y1 + 0.0055, z0 - 0.002))
    catch = box("RearLug", (-0.0055, y0 - 0.0045, z0 - 0.028), (0.0055, y0 + 0.001, z0 - 0.022))
    plate = side_profile("Floorplate", rounded([(0.160, -0.183, 0.002), (0.249, -0.178, 0.002), (0.250, -0.186, 0.002),
                                                 (0.160, -0.192, 0.002)], 0.0, steps=2),
                         -MAG_HALF - 0.0012, MAG_HALF + 0.0012)
    for p in (lug, catch, plate):
        bevel(p, 0.0008, 2)
        parts.append(p)
    for p in parts:
        group(p, "polymer")
    # Witness numbers moulded on the right: dots, high-detail only.
    for p in detail(lambda: [lathe(f"Witness{k}", [(-0.0008, 0.0), (-0.0008, 0.0012), (0.0003, 0.0012), (0.0003, 0.0)],
                                   12, "X", (MAG_HALF + 0.0003, 0.200 + k * 0.001, -0.040 - k * 0.020)) for k in range(5)]):
        parts.append(group(p, "polymer"))
    shell_y = y0 + 0.010
    shell_z = z0 - SHELL_R + 0.0005
    head = lathe("ShellHead", [(shell_y, 0.0), (shell_y, SHELL_R + 0.0006), (shell_y + 0.002, SHELL_R + 0.0006),
                               (shell_y + 0.002, SHELL_R), (shell_y + 0.012, SHELL_R), (shell_y + 0.012, 0.0)],
                 32, "Y", (0.0, 0.0, shell_z))
    group(head, "brass")
    hull = lathe("ShellHull", [(shell_y + 0.012, 0.0), (shell_y + 0.012, SHELL_R - 0.0002),
                               (shell_y + SHELL_LENGTH - 0.002, SHELL_R - 0.0002),
                               (shell_y + SHELL_LENGTH, SHELL_R - 0.002), (shell_y + SHELL_LENGTH, 0.0)],
                 32, "Y", (0.0, 0.0, shell_z))
    group(hull, "hull")
    return join("Magazine", parts), join("Rounds", [head, hull])


def bolt_carrier() -> object:
    """The carrier and the bolt's head, seen through the port."""
    carrier = box("Carrier", (0.001, 0.106, -0.0245), (0.0148, 0.206, -0.002))
    bevel(carrier, 0.0012, 2)
    carrier = cut(carrier, [box("CarrierCut", (0.008, 0.116, -0.0105), (0.02, 0.180, -0.0062))])
    head = lathe("BoltHead", [(0.150, 0.0), (0.150, 0.0085), (0.200, 0.0085), (0.200, 0.0)], 24, "Y",
                 (0.006, 0.0, -0.0135))
    parts = [carrier, head]
    for p in parts:
        group(p, "bolt")
    return join("BoltCarrier", parts)


def charging_handle() -> object:
    """The Kalashnikov handle: a stem off the carrier's right and a ribbed
    knob."""
    stem = side_profile("HandleStem", rounded([(0.193, -0.0128, 0.001), (0.207, -0.0128, 0.001), (0.207, -0.006, 0.001),
                                               (0.193, -0.006, 0.001)], 0.0), RECEIVER_HALF - 0.003, RECEIVER_HALF + 0.016)
    knob = lathe("HandleKnob", [(RECEIVER_HALF + 0.013, 0.0), (RECEIVER_HALF + 0.013, 0.0058),
                                (RECEIVER_HALF + 0.026, 0.0062), (RECEIVER_HALF + 0.028, 0.0048),
                                (RECEIVER_HALF + 0.028, 0.0)], 24, "X", (0.0, 0.200, -0.0094))
    bevel(stem, 0.0006, 1)
    bevel(knob, 0.0006, 1)
    knob = cut_detail(knob, lambda: [box(f"KnobRib{k}", (RECEIVER_HALF + 0.0155 + k * 0.0026, 0.19, -0.02),
                                         (RECEIVER_HALF + 0.0163 + k * 0.0026, 0.21, 0.0)) for k in range(4)])
    for p in (stem, knob):
        group(p, "steel")
    return join("ChargingHandle", [stem, knob])


def build() -> tuple[dict, dict]:
    """The nodes (in view space, each with its pivot as its origin) and the
    markers (Blender view space)."""
    guard_parts, blade = trigger_group()
    rear_fixed, rear_leaf = rear_sight()
    body_parts = (receiver() + dust_cover() + rear_fixed + side_rail() + safety_lever() + guard_parts + pistol_grip()
                  + barrel() + gas_block() + brake() + handguard() + stock())
    mag, rounds = magazine()
    view = view_matrix()
    nodes = {
        "Body": join("Body", body_parts),
        "Magazine": mag,
        "Magazine/Rounds": rounds,
        "BoltCarrier": bolt_carrier(),
        "ChargingHandle": charging_handle(),
        "Trigger": join("Trigger", [blade]),
        "RearSight": join("RearSight", rear_leaf),
        "SightGlow": fibre(),
    }
    pivots = {"Trigger": Vector((0.0, 0.089, RECEIVER_BOTTOM)),
              "RearSight": Vector((0.0, REAR_HINGE[0], REAR_HINGE[1]))}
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
    # A spare magazine with its shell, for reloads that bring a fresh one up.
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
    markers = {
        "Muzzle": view @ Vector((0.0, MUZZLE_Y, BORE_Z)),
        # The port's rear edge, on the right.
        "Ejection": view @ Vector((RECEIVER_HALF, 0.116, -0.014)),
        # In the palm on the pistol grip, a third of the way down it.
        "GripRight": view @ Vector((0.0, GRIP_TOP[0] - 0.045 * np.tan(GRIP_RAKE), RECEIVER_BOTTOM - 0.045)),
        # Under the handguard's rear half, on the bottom rail's cover.
        "GripLeft": view @ Vector((0.0, GUARD[0] + 0.072, GUARD_Z - GUARD_HALF - 0.011)),
        # The cover rail's top, ahead of the ghost ring, for a red dot.
        "OpticMount": view @ Vector((0.0, 0.110, RAIL_TOP)),
        "ChargingHandle": view @ Vector((RECEIVER_HALF + 0.028, 0.200, -0.0094)),
    }
    return nodes, markers


# Where hands hold it (`weapon_finish` `handled`): the firing hand on the
# pistol grip, the support hand under the handguard, the charging handle;
# and where it rubs (`rubbed`): the brake.
HANDLED = {"GripRight": 0.065, "GripLeft": 0.1, "ChargingHandle": 0.03}
RUBBED = {"Muzzle": 0.055}


def rub_points() -> dict:
    """More places it rubs (`RUBBED`'s points that are not markers), in view
    space: the magazine well's lips and the magazine's floor and front,
    where it is rocked in and dropped; the trigger guard and the paddle
    release; the long safety lever; and the stock's toe and heel, which
    ride on the shoulder and the ground. Each reaches less than the
    receiver's width: through it, a wider one wore the far side's rail
    edges into a dotted line."""
    view = view_matrix()
    mag_mid = (MAG_OUTLINE[0][0] + MAG_OUTLINE[1][0]) / 2
    return {
        "MagWell": (view @ Vector((0.0, mag_mid, RECEIVER_BOTTOM - 0.006)), 0.03),
        "MagFloor": (view @ Vector((0.0, MAG_OUTLINE[2][0] - 0.04, MAG_OUTLINE[2][1])), 0.045),
        "Guard": (view @ Vector((0.0, mag_mid - 0.03, RECEIVER_BOTTOM - 0.022)), 0.03),
        # Out on the right, so it never reaches the left side's rail.
        "Safety": (view @ Vector((RECEIVER_HALF + 0.012, 0.10, -0.012)), 0.025),
        "Toe": (view @ Vector((0.0, BUTT_Y, TUBE_Z - 0.065)), 0.04),
        "Heel": (view @ Vector((0.0, BUTT_Y, TUBE_Z + 0.03)), 0.03),
    }


# Rounded edges meet at UV seams (see weapon_finish `_refill_seams`), but the
# receiver's are hard: only the edge mask is refilled.
FINISH = {
    "default": "enamel",
    "unwrap": True,
    "seam_fix": "edges",
    "uv_margin": 4.0,
    "scans": True,
    "wear_radius": 0.003,
    "wear_gain": 2.6,
    # Its edge mask was streaky on the rails, rivets and the guard's rim, and
    # the wear came out as rows of single bright texels (speckle along the
    # receiver's and the guard's edges): soften it first.
    "edge_blur": 2,
    "scratch_depth": 0.15,
    # It read flat: one even sheen over every black part. Its enamel's
    # orange peel and cloudy sheen (the scans) show more, and the broad
    # roughness swing is wider on the enamel and the rail, so a highlight
    # breaks up as it crosses the receiver and the guard. (On every finish,
    # the phosphated steel's scan blotched the ghost ring's wings pale,
    # right under the aimed eye, as did weighting its texels toward the
    # eye, which sharpened that steel's blotches into pale chips.)
    # The phosphated steel's scan (Metal046B's tint and roughness swing) is
    # sized for a barrel: on the small ghost ring and its ears it read as
    # granite speckle in the aimed picture, so the steel takes a third of it.
    "scan_gain": {"enamel": 1.7, "steel": 0.3},
    # The sights (`sight_steel`: the ghost ring, its wings, the front ears
    # and post) are still mottled at a third of the scan: they take an
    # even finish of their own with almost no breakup.
    "breakup": {"enamel": 0.26, "anodised_grey": 0.22, "sight_steel": 0.03},
    "zones": [
        {"zone": z, "parts": [z]}
        for z in ("enamel", "steel", "sight_steel", "aluminium", "anodised_grey", "polymer", "rubber", "bolt", "brass",
                  "hull")
    ],
    "markings": [
        # The left of the receiver, the side the player sees, below the
        # side rail; the serial ahead of the magazine well.
        {"text": "SG-12   12 GA", "at": (0.086, -0.0325), "size": 0.0068},
        {"text": "SN 2611-0457", "at": (0.205, -0.034), "size": 0.0045},
    ],
}
