"""Models the RL-4 shoulder-fired rocket launcher and its rocket in Blender,
from real dimensions. Imported by tools/build_weapons.py, which paints it
(tools/weapon_finish.py) and exports it like the other weapons.

Black Ops 2's RPG is a reusable shoulder tube that fires a rocket whose
warhead stands out of the muzzle, wider than the tube. This is one of that
family, of its own design:

- a 40 mm steel tube in black enamel, 1.05 m long, flaring at the back into a venturi that
  stands out behind the shoulder;
- two lacquered walnut heat guards round the middle, where the hands and
  the cheek go, each held by bolts through its bands;
- a rounded pistol grip with finger swells, its trigger and guard under
  the rear guard; the support hand holds the front guard from below;
- a flip-up aperture rear sight and a post front sight on the tube's top,
  their line 82 mm over the bore (clear of the heat guard under the eye);
- the rocket (`Magazine`): an 85 mm warhead with a nose probe ahead of the
  muzzle, its motor and folded fins inside the tube. The same node flies as
  the rocket (`scenes/equipment/rocket.tscn` shows only it).

Gun space: metres, +Y toward the muzzle, the bore along the Y axis at
x = z = 0, the muzzle at `MUZZLE_Y`. The view's origin is the rear sight's
aperture (`EYE`), its sight line level.

Nodes: `Body`, `Magazine` (the loaded rocket), `MagazineSpare` (the next
one, for the reload), and `Trigger`.
"""

from __future__ import annotations

import bpy
import numpy as np
from mathutils import Matrix, Vector

from weapon_m870 import rounded
from weapon_shapes import bevel, box, cut, cut_detail, detail, group, grooves, join, lathe, pin, screw, side_profile

# Built twice: the game mesh and a high-detail twin baked onto it (see
# weapon_shapes `HIGH`).
HIGH_DETAIL = True

TUBE_R = 0.0215
TUBE_INNER = 0.0195
REAR_Y = -0.42
MUZZLE_Y = 0.63
# Heat guards: (start, end) along the tube.
GUARDS = ((-0.12, 0.12), (0.17, 0.36))
GUARD_R = 0.034
# Sight line height over the bore, and the sights along it.
SIGHT_Z = 0.082
REAR_SIGHT_Y = 0.02
FRONT_SIGHT_Y = 0.50
EYE = (REAR_SIGHT_Y, SIGHT_Z)
# The rocket: where the warhead's widest point sits, and its parts.
WARHEAD_R = 0.0425
WARHEAD_BACK = MUZZLE_Y + 0.02
GRIP_Y = 0.10
FORE_GRIP_Y = 0.27


def view_matrix() -> Matrix:
    """Gun space to view space: the rear aperture at the origin, the line
    over the front post level."""
    return Matrix.Translation(-Vector((0.0, EYE[0], EYE[1])))


def tube() -> list:
    # The tube with its bore, and the venturi flaring behind.
    outline = [
        (REAR_Y - 0.14, 0.046), (REAR_Y - 0.13, 0.048), (REAR_Y - 0.05, 0.032),
        (REAR_Y, TUBE_R + 0.004), (REAR_Y + 0.01, TUBE_R), (MUZZLE_Y - 0.012, TUBE_R),
        (MUZZLE_Y - 0.01, TUBE_R + 0.003), (MUZZLE_Y, TUBE_R + 0.003), (MUZZLE_Y, TUBE_INNER),
        (REAR_Y + 0.01, TUBE_INNER), (REAR_Y - 0.05, 0.029), (REAR_Y - 0.13, 0.044),
    ]
    body = lathe("Tube", outline, 72, "Y")
    group(body, "tube_enamel")
    parts = [body]
    # The venturi's throat and cone are sooted black by every launch: a
    # thin liner just inside them.
    soot = lathe("Soot", [
        (REAR_Y - 0.1305, 0.0436), (REAR_Y - 0.05, 0.0286), (REAR_Y + 0.01, TUBE_INNER - 0.0003),
        (REAR_Y + 0.06, TUBE_INNER - 0.0003), (REAR_Y + 0.06, TUBE_INNER - 0.0008), (REAR_Y + 0.01, TUBE_INNER - 0.0008),
        (REAR_Y - 0.05, 0.0281), (REAR_Y - 0.1305, 0.0431),
    ], 72, "Y")
    parts.append(group(soot, "scorched"))
    # The optic bracket on the tube's left, a dovetail rail on two lugs,
    # its rivets.
    bracket = side_profile("Bracket", [(0.035, -0.006), (0.115, -0.006), (0.115, 0.012), (0.035, 0.012)],
                           -TUBE_R - 0.0075, -TUBE_R + 0.003)
    bevel(bracket, 0.0012, 2)
    bracket = cut(bracket, [box(f"Dovetail{k}", (-TUBE_R - 0.009, 0.033, z0), (-TUBE_R - 0.0055, 0.117, z1))
                            for k, (z0, z1) in enumerate(((-0.0075, -0.003), (0.0075, 0.0135)))])
    parts.append(group(bracket, "enamel"))
    parts += [group(p, "enamel") for p in detail(lambda: [
        pin(f"BracketRivet{y}", (-TUBE_R - 0.0075, y, 0.003), "-X", 0.0022, 0.0004) for y in (0.045, 0.105)])]
    # Bands at either end of each guard.
    for y0, y1 in GUARDS:
        for y in (y0 - 0.006, y1):
            band = lathe(f"Band{y}", [(y, 0.0), (y, GUARD_R + 0.002), (y + 0.006, GUARD_R + 0.002),
                                      (y + 0.006, 0.0)], 64, "Y")
            bevel(band, 0.0006, 1)
            group(band, "enamel")
            parts.append(band)
            # Two bolt heads through each band, either side.
            for side in (-1.0, 1.0):
                bolt = lathe(f"Bolt{y}{side}", [(0.0, 0.0), (0.0, 0.0032), (0.0016, 0.0032), (0.0024, 0.0024),
                                                (0.0024, 0.0)], 12, "X", (side * (GUARD_R + 0.0015), y + 0.003, 0.0))
                if side < 0:
                    bolt.data.transform(Matrix.Translation((side * (GUARD_R + 0.0015), y + 0.003, 0.0))
                                        @ Matrix.Rotation(np.pi, 4, "Z")
                                        @ Matrix.Translation((-side * (GUARD_R + 0.0015), -(y + 0.003), 0.0)))
                group(bolt, "bolt")
                parts.append(bolt)
        # Barrel-shaped: a little fuller in the middle, as turned guards are.
        mid = (y0 + y1) / 2
        guard = lathe(f"Guard{y0}", [(y0, TUBE_R), (y0, GUARD_R - 0.003), (y0 + 0.01, GUARD_R - 0.0008),
                                     (mid, GUARD_R + 0.0012), (y1 - 0.01, GUARD_R - 0.0008), (y1, GUARD_R - 0.003),
                                     (y1, TUBE_R)], 64, "Y")
        bevel(guard, 0.0015, 2)
        group(guard, "walnut")
        parts.append(guard)
    return parts


def front_profile(name: str, outline, y0: float, y1: float):
    """An outline of (x, z) points extruded along the tube from y0 to y1."""
    obj = side_profile(name, [(-x, z) for x, z in outline], y0, y1)
    # side_profile extrudes along X: turn it a quarter round Z.
    obj.data.transform(Matrix.Rotation(np.pi / 2, 4, "Z"))
    return obj


def sights() -> list:
    """A flip-up aperture leaf on a hinge, and a post inside a protector,
    each on a base clamped to the tube's top, as a launcher's battle sights
    are: pressed and machined steel plates, not wires."""
    parts = []
    # The rear sight stands on the rear heat guard: a steel clamp band round
    # the guard carries its saddle, so nothing comes up through the wood.
    floor = {REAR_SIGHT_Y: GUARD_R + 0.003, FRONT_SIGHT_Y: TUBE_R}
    clamp = lathe("RearClamp", [(REAR_SIGHT_Y - 0.013, GUARD_R - 0.002), (REAR_SIGHT_Y - 0.013, GUARD_R + 0.0032),
                                (REAR_SIGHT_Y - 0.011, GUARD_R + 0.0042), (REAR_SIGHT_Y + 0.011, GUARD_R + 0.0042),
                                (REAR_SIGHT_Y + 0.013, GUARD_R + 0.0032), (REAR_SIGHT_Y + 0.013, GUARD_R - 0.002)],
                  64, "Y")
    bevel(clamp, 0.0006, 1)
    group(clamp, "enamel")
    parts.append(clamp)
    # The clamp closes under the guard with a pinch bolt through two ears.
    ears = side_profile("ClampEars", rounded([
        (REAR_SIGHT_Y - 0.010, -GUARD_R + 0.002, 0.0), (REAR_SIGHT_Y + 0.010, -GUARD_R + 0.002, 0.0),
        (REAR_SIGHT_Y + 0.010, -GUARD_R - 0.010, 0.003), (REAR_SIGHT_Y - 0.010, -GUARD_R - 0.010, 0.003),
    ], 0.0, steps=3), -0.006, 0.006)
    ears = cut(ears, [box("ClampSlot", (-0.0012, REAR_SIGHT_Y - 0.012, -GUARD_R - 0.012),
                          (0.0012, REAR_SIGHT_Y + 0.012, -GUARD_R + 0.004))])
    bevel(ears, 0.0008, 2)
    parts.append(group(ears, "enamel"))
    parts += [group(p, "bolt") for p in detail(lambda: [
        screw("ClampBolt", (0.006, REAR_SIGHT_Y, -GUARD_R - 0.0055), "X", 0.0028, 0.0012),
        screw("ClampNut", (-0.006, REAR_SIGHT_Y, -GUARD_R - 0.0055), "-X", 0.0028, 0.0018)])]
    for y, length in ((REAR_SIGHT_Y, 0.014), (FRONT_SIGHT_Y, 0.018)):
        # A saddle with sloped ends, wider than the parts on it, and its
        # clamp screws either side.
        z0 = floor[y]
        base = side_profile(f"SightBase{y}", rounded([
            (y - length, z0 - 0.003, 0.0), (y + length, z0 - 0.003, 0.0),
            (y + length - 0.004, z0 + 0.008, 0.002), (y - length + 0.004, z0 + 0.008, 0.002),
        ], 0.0, steps=3), -0.0105, 0.0105)
        bevel(base, 0.0012, 2)
        group(base, "enamel")
        parts.append(base)
        parts += [group(p, "bolt") for p in detail(lambda: [
            screw(f"SightScrew{y}{s}", (s * 0.0105, y + d, z0 + 0.0025), "X" if s > 0 else "-X", 0.0018, 0.0004)
            for s in (-1.0, 1.0) for d in (-length * 0.55, length * 0.55)])]
    # Rear: a hinge barrel across the base, and a leaf 14 mm wide at its foot
    # tapering to the aperture ring, a window cut through its middle.
    hinge = lathe("RearHinge", [(-0.0085, 0.0), (-0.0085, 0.0032), (0.0085, 0.0032), (0.0085, 0.0)], 24, "X",
                  (0.0, REAR_SIGHT_Y + 0.003, GUARD_R + 0.013))
    bevel(hinge, 0.0005, 1)
    group(hinge, "sight")
    parts.append(hinge)
    top = SIGHT_Z - 0.0072
    leaf = front_profile("RearLeaf", rounded([
        (-0.007, GUARD_R + 0.012, 0.001), (0.007, GUARD_R + 0.012, 0.001), (0.0042, top, 0.0015),
        (-0.0042, top, 0.0015),
    ], 0.0, steps=3), REAR_SIGHT_Y - 0.0012, REAR_SIGHT_Y + 0.0012)
    window = front_profile("LeafWindow", rounded([
        (-0.0026, GUARD_R + 0.020, 0.001), (0.0026, GUARD_R + 0.020, 0.001), (0.0016, top - 0.008, 0.001),
        (-0.0016, top - 0.008, 0.001),
    ], 0.0, steps=3), REAR_SIGHT_Y - 0.004, REAR_SIGHT_Y + 0.004)
    leaf = cut(leaf, [window])
    # Range marks pressed into its rear face either side of the window.
    leaf = cut_detail(leaf, lambda: [
        box(f"RangeMark{k}{s}", (s * 0.0045 - 0.0011, REAR_SIGHT_Y - 0.0016, GUARD_R + 0.022 + k * 0.006),
            (s * 0.0045 + 0.0011, REAR_SIGHT_Y - 0.0008, GUARD_R + 0.0225 + k * 0.006))
        for k in range(3) for s in (-1.0, 1.0)])
    ring = lathe("RearRing", [(-0.002, 0.0034), (-0.002, 0.0078), (0.002, 0.0078), (0.002, 0.0034)], 40, "Y",
                 (0.0, REAR_SIGHT_Y, SIGHT_Z))
    # Front: a tapered post whose tip is the sight line, inside a U-shaped
    # protector with rounded ears.
    post = front_profile("FrontPost", [
        (-0.0018, TUBE_R + 0.008), (0.0018, TUBE_R + 0.008), (0.0011, SIGHT_Z), (-0.0011, SIGHT_Z),
    ], FRONT_SIGHT_Y - 0.0015, FRONT_SIGHT_Y + 0.0015)
    outer = [(-0.0095, TUBE_R + 0.008, 0.0), (0.0095, TUBE_R + 0.008, 0.0), (0.0095, SIGHT_Z + 0.002, 0.003),
             (0.0062, SIGHT_Z + 0.002, 0.0012), (0.0062, TUBE_R + 0.014, 0.003), (-0.0062, TUBE_R + 0.014, 0.003),
             (-0.0062, SIGHT_Z + 0.002, 0.0012), (-0.0095, SIGHT_Z + 0.002, 0.003)]
    protector = front_profile("Protector", rounded(outer, 0.0, steps=4), FRONT_SIGHT_Y - 0.0035,
                              FRONT_SIGHT_Y + 0.0035)
    for p in (leaf, ring, post, protector):
        bevel(p, 0.0004, 1)
        group(p, "sight")
        parts.append(p)
    return parts


def grips() -> tuple[list, object]:
    """The pistol grip with its guard and trigger."""
    # The grip's outline with rounded corners and three finger swells down
    # its front.
    front = [(GRIP_Y + 0.008 - 0.004 * k, -0.06 - 0.02 * k, 0.008) for k in range(4)]
    swells = []
    for (y0, z0, r0), (y1, z1, r1) in zip(front, front[1:]):
        swells += [(y0, z0, r0), ((y0 + y1) / 2 + 0.003, (z0 + z1) / 2, 0.006)]
    grip = side_profile("Grip", rounded([
        (GRIP_Y + 0.012, -TUBE_R + 0.002, 0.0), (GRIP_Y - 0.018, -TUBE_R + 0.002, 0.004),
        (GRIP_Y - 0.038, -0.125, 0.008), (GRIP_Y - 0.030, -0.135, 0.008), (GRIP_Y + 0.002, -0.133, 0.008),
        (GRIP_Y + 0.008, -0.122, 0.006), *reversed(swells),
    ], 0.0, steps=6), -0.0145, 0.0145)
    bevel(grip, 0.005, 4)
    group(grip, "polymer")
    guard = side_profile("TriggerGuard", [
        (GRIP_Y + 0.010, -0.040), (GRIP_Y + 0.080, -0.040), (GRIP_Y + 0.080, -0.048),
        (GRIP_Y + 0.066, -0.066), (GRIP_Y + 0.014, -0.066), (GRIP_Y + 0.010, -0.058),
    ], -0.006, 0.006)
    hole = side_profile("GuardHole", [
        (GRIP_Y + 0.018, -0.044), (GRIP_Y + 0.074, -0.044), (GRIP_Y + 0.074, -0.049),
        (GRIP_Y + 0.064, -0.061), (GRIP_Y + 0.018, -0.061),
    ], -0.02, 0.02)
    from weapon_shapes import boolean
    guard = boolean(guard, hole, "DIFFERENCE")
    bevel(guard, 0.0012, 2)
    group(guard, "enamel")
    # The firing mechanism: a cast housing under the tube, sloped at both
    # ends, its hammer's spur standing out behind, a cross-bolt safety, and
    # the pins that hold it together.
    housing = side_profile("TriggerHousing", rounded([
        (GRIP_Y - 0.022, -TUBE_R + 0.004, 0.0), (GRIP_Y + 0.094, -TUBE_R + 0.004, 0.0),
        (GRIP_Y + 0.082, -0.044, 0.004), (GRIP_Y - 0.008, -0.044, 0.004), (GRIP_Y - 0.022, -0.032, 0.004),
    ], 0.0, steps=4), -0.0125, 0.0125)
    bevel(housing, 0.0016, 2)
    group(housing, "enamel")
    hammer = side_profile("Hammer", rounded([(GRIP_Y - 0.020, -0.027, 0.0), (GRIP_Y - 0.032, -0.020, 0.002),
                                             (GRIP_Y - 0.036, -0.024, 0.002), (GRIP_Y - 0.022, -0.034, 0.0)],
                                            0.0, steps=3), -0.004, 0.004)
    bevel(hammer, 0.0006, 1)
    hammer = cut_detail(hammer, lambda: grooves("HammerSerr", 4, (0.0, GRIP_Y - 0.033, -0.0222), (-0.0012, 0.0, 0.0012),
                                                (0.02, 0.0006, 0.0006)))
    group(hammer, "enamel")
    safety = lathe("Safety", [(-0.0145, 0.0), (-0.0145, 0.0032), (0.0145, 0.0032), (0.0145, 0.0)], 20, "X",
                   (0.0, GRIP_Y + 0.066, -0.034))
    bevel(safety, 0.0005, 1)
    group(safety, "enamel")
    housing_pins = [group(p, "enamel") for p in detail(lambda: [
        pin(f"MechPin{s}{y}", (s * 0.0125, y, -0.030), "X" if s > 0 else "-X", 0.0018, 0.0002)
        for s in (-1.0, 1.0) for y in (GRIP_Y + 0.010, GRIP_Y + 0.040)])]
    trigger = side_profile("TriggerBlade", [
        (GRIP_Y + 0.044, -0.043), (GRIP_Y + 0.050, -0.043), (GRIP_Y + 0.048, -0.052),
        (GRIP_Y + 0.043, -0.060), (GRIP_Y + 0.038, -0.061), (GRIP_Y + 0.041, -0.052),
    ], -0.0028, 0.0028)
    bevel(trigger, 0.0008, 2)
    group(trigger, "enamel")
    return [grip, guard, housing, hammer, safety] + housing_pins, trigger


def rocket(name: str) -> object:
    """The rocket as loaded: its warhead ahead of the muzzle, a nose probe
    with its fuze, and the motor with its folded fins inside the tube."""
    w0 = WARHEAD_BACK
    # Its body: a short ogive up from the tube, an 85 mm cylinder with the
    # seam where the halves join, then a hard break into a straight cone.
    head = lathe(f"{name}Warhead", [
        (w0 - 0.04, 0.0), (w0 - 0.04, TUBE_INNER - 0.001), (w0, TUBE_INNER - 0.001),
        (w0 + 0.006, 0.029), (w0 + 0.022, 0.039), (w0 + 0.036, WARHEAD_R), (w0 + 0.105, WARHEAD_R),
        (w0 + 0.108, WARHEAD_R - 0.0012), (w0 + 0.250, 0.0115), (w0 + 0.255, 0.0),
    ], 64, "Y")
    bevel(head, 0.0008, 1)
    head = cut_detail(head, lambda: [lathe(f"{name}Seam", [(w0 + 0.066, WARHEAD_R - 0.0005), (w0 + 0.066, WARHEAD_R + 0.002),
                                                            (w0 + 0.0675, WARHEAD_R + 0.002), (w0 + 0.0675, WARHEAD_R - 0.0005)],
                                           64, "Y")])
    group(head, "warhead")
    # The crimp band where the cone is rolled onto the body, a steel collar
    # round the fuze's foot at the cone's tip, and the screws holding the
    # body's base ring.
    band = lathe(f"{name}Band", [(w0 + 0.100, WARHEAD_R - 0.001), (w0 + 0.100, WARHEAD_R + 0.0008),
                                 (w0 + 0.109, WARHEAD_R + 0.0008), (w0 + 0.111, WARHEAD_R - 0.0016),
                                 (w0 + 0.111, WARHEAD_R - 0.004)], 64, "Y")
    group(band, "warhead")
    base_ring = lathe(f"{name}BaseRing", [(w0 + 0.034, WARHEAD_R - 0.004), (w0 + 0.034, WARHEAD_R + 0.0006),
                                          (w0 + 0.043, WARHEAD_R + 0.0006), (w0 + 0.044, WARHEAD_R - 0.001)],
                      64, "Y")
    group(base_ring, "warhead")
    collar = lathe(f"{name}Collar", [(w0 + 0.236, 0.0), (w0 + 0.236, 0.0128), (w0 + 0.252, 0.0108),
                                     (w0 + 0.256, 0.0092), (w0 + 0.256, 0.0)], 32, "Y")
    bevel(collar, 0.0005, 1)
    group(collar, "steel")

    def base_screws() -> list:
        out = []
        for k in range(6):
            sc = screw(f"{name}BaseScrew{k}", (0.0, w0 + 0.0385, WARHEAD_R + 0.0006), "Z", 0.0017, 0.0004,
                       slot="slot")
            sc.data.transform(Matrix.Rotation(2.0 * np.pi * k / 6 + 0.3, 4, "Y"))
            out.append(group(sc, "steel"))
        return out
    extras = [band, base_ring, collar] + detail(base_screws)
    probe = lathe(f"{name}Probe", [
        (w0 + 0.25, 0.0), (w0 + 0.25, 0.0085), (w0 + 0.33, 0.0060), (w0 + 0.34, 0.0068),
        (w0 + 0.355, 0.0068), (w0 + 0.36, 0.0),
    ], 24, "Y")

    def knurl() -> list:
        out = []
        for k in range(18):
            g = box(f"{name}Knurl{k}", (-0.0004, w0 + 0.341, 0.0062), (0.0004, w0 + 0.354, 0.0080))
            g.data.transform(Matrix.Rotation(2.0 * np.pi * k / 18, 4, "Y"))
            out.append(g)
        return out
    probe = cut_detail(probe, knurl)
    group(probe, "enamel")
    motor = lathe(f"{name}Motor", [
        (w0 - 0.36, 0.0), (w0 - 0.36, 0.015), (w0 - 0.35, TUBE_INNER - 0.0015),
        (w0 - 0.04, TUBE_INNER - 0.0015), (w0 - 0.04, 0.0),
    ], 24, "Y")
    group(motor, "enamel")
    fins = []
    for k in range(4):
        a = np.pi / 4 + k * np.pi / 2
        fin = box(f"{name}Fin{k}", (-0.0008, w0 - 0.35, 0.004), (0.0008, w0 - 0.30, TUBE_INNER - 0.002))
        fin.data.transform(Matrix.Rotation(a, 4, "Y"))
        group(fin, "enamel")
        fins.append(fin)
    return join(name, [head, probe, motor] + fins + extras)


def build() -> tuple[dict, dict]:
    """The nodes (in view space, each with its pivot as its origin) and the
    markers (Blender view space)."""
    guard_parts, blade = grips()
    view = view_matrix()
    nodes = {
        "Body": join("Body", tube() + sights() + guard_parts),
        "Magazine": rocket("Magazine"),
        "MagazineSpare": rocket("MagazineSpare"),
        "Trigger": join("Trigger", [blade]),
    }
    pivots = {"Trigger": Vector((0.0, GRIP_Y + 0.046, -0.043))}
    origins = {}
    for path, obj in nodes.items():
        obj.data.transform(view)
        if path == "Body":
            origin = Vector()
        elif path in pivots:
            origin = view @ pivots[path]
        else:
            co = [v.co for v in obj.data.vertices]
            origin = (Vector([min(c[i] for c in co) for i in range(3)])
                      + Vector([max(c[i] for c in co) for i in range(3)])) * 0.5
        obj.data.transform(Matrix.Translation(-origin))
        obj.location = origin
        origins[path] = origin
    markers = {
        # The flash comes out of the muzzle (the backblast is an effect).
        "Muzzle": view @ Vector((0.0, MUZZLE_Y, 0.0)),
        # No case comes out; the marker sits at the venturi.
        "Ejection": view @ Vector((0.0, REAR_Y - 0.1, 0.0)),
        "GripRight": view @ Vector((0.0, GRIP_Y - 0.020, -0.085)),
        # Under the front heat guard, the palm on its underside.
        "GripLeft": view @ Vector((0.0, FORE_GRIP_Y, -GUARD_R + 0.004)),
    }
    return nodes, markers


# Where hands hold it (`weapon_finish` `handled`): the firing hand on the
# grip and trigger, the support hand under the front heat guard.
HANDLED = {"GripRight": 0.07, "GripLeft": 0.1}
# Where it rubs (`rubbed`): the tube's front lip.
RUBBED = {"Muzzle": 0.06}

FINISH = {
    "default": "enamel",
    "unwrap": True,
    # The next rocket wears the loaded one's texels, and the loaded
    # rocket (its stencils, seen at the hip and every reload) gets twice
    # the tube's density.
    "same_uvs": {"MagazineSpare": "Magazine"},
    "density": {"eye": (0.0, 0.0, 0.0), "near": 10.0, "floor": 1.0, "under": 0.7, "parts": {"Magazine": 2.0}},
    "scans": True,
    "wear_gain": 2.2,
    "seam_fix": "edges",
    "wear_radius": 0.0032,
    "scratch_depth": 0.15,
    "zones": [
        {"zone": z, "parts": [z]}
        for z in ("enamel", "tube_enamel", "steel", "polymer", "fibreglass", "sight", "warhead", "walnut", "bolt", "scorched")
    ],
    "markings": [
        {"text": "RL-4  40 MM", "at": (0.43, 0.0), "size": 0.0062},
    ],
    # The guards' grain runs straight along the tube (no stock to follow).
    "wood_stock_y": -10.0,
    # The warhead's stencil, yellow on olive, on its top and left (view
    # space: the bore is 82 mm under the eye, the warhead's middle 0.7 m
    # ahead of it).
    "stencils": [
        {"text": "HE  85 MM\nLOT 11-27", "around": "y", "axis": (0.0, -SIGHT_Z), "angle": a,
         "z": WARHEAD_BACK + 0.075 - EYE[0], "size": 0.0085, "color": (0.72, 0.6, 0.16), "zones": ["warhead"]}
        for a in (100.0, 190.0)
    ],
}
