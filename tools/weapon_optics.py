"""Models the optic attachments' housings in Blender: the red dot and the
ACOG-style 2.5x prism sight. Imported by tools/build_weapons.py.

Each housing is built in metres in the optic's own frame, the frame
`IronSights` (rust/game/src/sights.rs) builds its glass and reticle in at
`size` 1: the sight line is the Y axis (Blender view space: +Y toward the
muzzle, +X right, +Z up), and the origin is the optic's `rear_z`. The game
scales the model by the optic's size and keeps drawing the parts that must
line up exactly in code: the lens, the dot, and the chevron and its post.

Nodes, each with the weapon material ("Weapon"), its parts in vertex groups
that `weapon_finish` zones by (`housing`, `rubber`, `bolt`):

Both also export `World`, the whole housing decimated, for other players'
optics.

    acog.glb     Body       everything ahead of the eyepiece's rim: the
                            prism housing (bored out to the reticle, so the
                            chevron shows through the eyepiece while aiming
                            in), turrets, objective bell, and the mount with
                            its cross bolts and thumb nuts. Hidden at full
                            ADS (`SightBody`).
                 Eyepiece   the rubber eye guard, whose flared rim frames
                            the sight picture; its bore opens toward the
                            front so its wall stays out of the picture.
    reddot.glb   Body       base, body, the hooded window round the lens,
                            the emitter, the button pod, adjustment screws,
                            and the cross bolt.

The dimensions follow the procedural optics they replace (the bore, the
eyepiece, the lens, and the reticle planes are the constants in sights.rs),
so the sight pictures do not move.
"""

from __future__ import annotations

import bmesh
import bpy
import numpy as np
from weapon_shapes import (
    bevel,
    boolean,
    box,
    cut_detail,
    decimated_copy,
    detail,
    group,
    grooves,
    join,
    lathe,
    ribs,
    screw,
    side_profile,
)

# Share of the triangles `World` keeps.
WORLD_DECIMATE = 0.3

# Must match sights.rs (Godot -Z is Blender +Y here).
ACOG_BORE = 0.0105
ACOG_EYEPIECE = 0.034
ACOG_RETICLE = 0.012
# The light pipe on the ACOG's top: from, to along the sight line, its
# radius, and its channel's width.
FIBRE_Y = (0.031, 0.0462)
FIBRE_R = 0.0015
FIBRE_W = 0.0038
REFLEX_LENS = 0.0118
# Where each housing's foot meets the rail, below the sight line at size 1;
# the game adds a riser under it when the rail sits lower.
ACOG_FOOT = -0.025
REFLEX_FOOT = -0.018

# --- The ACOG-style prism sight ---------------------------------------------


def acog() -> dict[str, bpy.types.Object]:
    eye = -ACOG_EYEPIECE
    rim = eye + 0.003
    housing = []
    # Rubber eye guard: a flared lip round the bore, its bore widening toward
    # the front at the angle the eye sees it from (45 mm of relief), so its
    # wall never crosses the picture.
    flare = ACOG_BORE * (0.045 + 0.003) / 0.045
    # Its face toward the eye is moulded, not flat: both lips rounded over,
    # so aimed the ring shades from its inner edge to its outer one instead
    # of reading as a flat black donut.
    guard = lathe("Guard", [
        (eye + 0.0014, ACOG_BORE), (eye + 0.0005, ACOG_BORE + 0.0004), (eye + 0.0001, ACOG_BORE + 0.0011),
        (eye, ACOG_BORE + 0.0019), (eye, 0.0139), (eye + 0.0002, 0.0147), (eye + 0.0007, 0.0154),
        (eye + 0.0014, 0.0158), (rim - 0.0004, 0.0158), (rim, 0.0153), (rim, flare),
    ], 64)
    group(guard, "rubber")

    # Eyepiece housing: a tube from the guard to the prism, bored out.
    tube = lathe("Tube", [
        (rim, flare), (rim, 0.0146), (-0.019, 0.0146), (-0.017, 0.0150), (-0.015, 0.0150),
        (-0.015, ACOG_BORE),
    ], 48)
    bevel(tube, 0.0004)
    housing.append(tube)
    # A knurled grip band round the eyepiece housing.
    housing += ribs("EyeKnurl", 36, 0.0146, (rim + 0.002, -0.0215), 0.0008, 0.00035, "Y", (0.0, 0.0, 0.0))

    # The prism housing: a round top over a squared foot, with a raised rib
    # along the rear of the top.
    top = lathe("Top", [(-0.016, 0.0), (-0.016, 0.0148), (0.049, 0.0148), (0.049, 0.0)], 48)
    foot = box("Foot", (-0.0145, -0.016, -0.0175), (0.0145, 0.049, -0.001))
    rib = side_profile("Rib", [(-0.013, 0.012), (0.009, 0.012), (0.009, 0.0168), (-0.009, 0.0168),
                               (-0.013, 0.0152)], -0.0055, 0.0055)
    for part, width in ((top, 0.0008), (foot, 0.0016), (rib, 0.0008)):
        bevel(part, width)
    prism = top
    for part in (foot, rib):
        prism = boolean(prism, part, "UNION")
    # Bored from the eyepiece to just ahead of the reticle, so the chevron
    # shows through the eyepiece as the sight comes up.
    bore = lathe("Bore", [(-0.04, 0.0), (-0.04, ACOG_BORE), (-ACOG_RETICLE + 0.006, ACOG_BORE),
                          (-ACOG_RETICLE + 0.006, 0.0)], 48)
    prism = boolean(prism, bore, "DIFFERENCE")
    # Machining: the light-pipe channel along the top ahead of the
    # elevation turret, a lightening groove along each side of the foot,
    # and the parting line where the forged top meets the foot.
    channel = box("Channel", (-FIBRE_W / 2, FIBRE_Y[0] - 0.0012, 0.0128), (FIBRE_W / 2, FIBRE_Y[1] + 0.0012, 0.0175))
    bevel(channel, 0.0003, 1)
    prism = boolean(prism, channel, "DIFFERENCE")
    prism = cut_detail(prism, lambda: [
        box(f"SideGroove{side}", (side * 0.0145 - 0.0007, -0.011, -0.0152), (side * 0.0145 + 0.0007, 0.043, -0.0132))
        for side in (-1.0, 1.0)
    ] + [box("Parting", (-0.02, -0.0162, -0.0013), (0.02, 0.0475, -0.0009))])
    housing.append(prism)
    # The fibre-optic light pipe in its channel, held by two clips: it
    # gathers daylight to light the chevron, and glows its colour.
    fibre = lathe("Fibre", [(FIBRE_Y[0], 0.0), (FIBRE_Y[0], FIBRE_R), (FIBRE_Y[1], FIBRE_R), (FIBRE_Y[1], 0.0)], 16,
                  "Y", (0.0, 0.0, 0.0142))
    group(fibre, "fibre")
    clips = []
    for y in (FIBRE_Y[0] + 0.003, FIBRE_Y[1] - 0.003):
        clip = box(f"Clip{y}", (-FIBRE_W / 2 - 0.0006, y - 0.0012, 0.0136), (FIBRE_W / 2 + 0.0006, y + 0.0012, 0.0160))
        clip = boolean(clip, lathe(f"ClipBore{y}", [(y - 0.003, 0.0), (y - 0.003, FIBRE_R + 0.0001),
                                                     (y + 0.003, FIBRE_R + 0.0001), (y + 0.003, 0.0)], 16, "Y",
                                    (0.0, 0.0, 0.0142)), "DIFFERENCE")
        bevel(clip, 0.0003, 1)
        group(clip, "bolt")
        clips.append(clip)
    housing += [fibre] + clips

    # Objective bell, with a recessed front lens face and a sunshade lip.
    bell = lathe("Bell", [
        (0.047, 0.0), (0.047, 0.0146), (0.055, 0.0178), (0.0805, 0.0178), (0.082, 0.0171),
        (0.082, 0.0153), (0.0745, 0.0150), (0.0745, 0.0),
    ], 48)
    bevel(bell, 0.0005)
    housing.append(bell)

    # Adjustment turrets, elevation on top and windage on the right, with
    # ribbed caps.
    for axis, at in (("Z", (0.0, 0.020, 0.0128)), ("X", (0.0128, 0.020, 0.0))):
        base = lathe(f"Turret{axis}", [(0.0, 0.0), (0.0, 0.0068), (0.0035, 0.0068), (0.0035, 0.0)],
                     40, axis, at)
        cap = lathe(f"Cap{axis}", [(0.0035, 0.0), (0.0035, 0.0060), (0.0085, 0.0060),
                                   (0.0095, 0.0050), (0.0095, 0.0)], 40, axis, at)
        bevel(base, 0.0004)
        bevel(cap, 0.0004)
        housing += [base, cap]
        housing += ribs(f"Knurl{axis}", 16, 0.0060, (0.0040, 0.0080), 0.0008, 0.0004, axis, at)

    # The mount: a clamp block on the rail, a jaw on the left, and two cross
    # bolts with thumb nuts.
    block = box("Block", (-0.0125, -0.026, ACOG_FOOT), (0.0125, 0.036, -0.0170))
    jaw = box("Jaw", (-0.0150, -0.022, ACOG_FOOT - 0.0004), (-0.0118, 0.032, -0.0180))
    bevel(block, 0.0010)
    bevel(jaw, 0.0007)
    housing += [block, jaw]
    bolts = []
    for y in (-0.012, 0.022):
        shaft = lathe(f"Bolt{y}", [(-0.0175, 0.0), (-0.0175, 0.0028), (0.0140, 0.0028), (0.0140, 0.0)],
                      16, "X", (0.0, y, -0.0215))
        nut = lathe(f"Nut{y}", [(-0.0225, 0.0), (-0.0225, 0.0058), (-0.0218, 0.0064), (-0.0157, 0.0064),
                                (-0.0150, 0.0058), (-0.0150, 0.0)], 10, "X", (0.0, y, -0.0215))
        head = lathe(f"Head{y}", [(0.0125, 0.0), (0.0125, 0.0042), (0.0150, 0.0042), (0.0150, 0.0)],
                     6, "X", (0.0, y, -0.0215), turn=np.pi / 6)
        for part in (shaft, nut, head):
            bevel(part, 0.0003, 1)
            group(part, "bolt")
        bolts += [shaft, nut, head]
    # Two screws holding the rib, and the housing's seam behind the bell.
    bolts += [group(p, "bolt") for p in detail(lambda: [
        screw(f"RibScrew{y}", (0.0, y, 0.0168), "Z", 0.0018, 0.0003) for y in (-0.008, 0.004)])]
    for part in housing:
        if not part.vertex_groups:
            group(part, "housing")
    body = join("Body", housing + bolts)
    eyepiece = join("Eyepiece", [guard])
    return {"Body": body, "Eyepiece": eyepiece}


# --- The red dot ------------------------------------------------------------


def reddot() -> dict[str, bpy.types.Object]:
    parts = []
    # Base plate on the rail and the body over it.
    base = box("Base", (-0.0118, -0.0165, REFLEX_FOOT), (0.0118, 0.0160, -0.0128))
    body = side_profile("Shell", [
        (-0.0150, -0.0135), (0.0125, -0.0135), (0.0125, -0.0112), (0.0100, -0.0098),
        (-0.0120, -0.0098), (-0.0150, -0.0110),
    ], -0.0128, 0.0128)
    bevel(base, 0.0008)
    bevel(body, 0.0010)
    parts += [base, body]
    # The hood: an arch round the window, thicker at its foot, its front
    # face raked forward. Cut off level with the body's top.
    hood = lathe("Hood", [
        (-0.0045, REFLEX_LENS), (-0.0045, 0.0137), (-0.0030, 0.0142), (0.0090, 0.0145),
        (0.0115, 0.0137), (0.0115, REFLEX_LENS),
    ], 72)
    bm = bmesh.new()
    bm.from_mesh(hood.data)
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, -0.0108),
                           plane_no=(0, 0, -1), clear_outer=True)
    bm.to_mesh(hood.data)
    bm.free()
    bevel(hood, 0.0004)
    parts.append(hood)
    # Feet of the hood blending into the body on each side.
    for side in (-1.0, 1.0):
        foot = box(f"HoodFoot{side}", (side * 0.0145 - 0.0020, -0.0045, -0.0125),
                   (side * 0.0145 + 0.0004, 0.0115, -0.0090))
        bevel(foot, 0.0006)
        parts.append(foot)
    # The emitter at the rear, aimed at the window.
    emitter = box("Emitter", (-0.0030, -0.0140, -0.0102), (0.0030, -0.0085, -0.0080))
    bevel(emitter, 0.0005)
    parts.append(emitter)
    # The button pod on the right, with two rubber buttons.
    pod = box("Pod", (0.0115, -0.0100, -0.0168), (0.0150, 0.0040, -0.0085))
    bevel(pod, 0.0008)
    parts.append(pod)
    buttons = []
    for z0, z1 in ((-0.0152, -0.0130), (-0.0120, -0.0098)):
        button = box(f"Button{z0}", (0.0146, -0.0068, z0), (0.0157, -0.0006, z1))
        bevel(button, 0.0004)
        group(button, "rubber")
        buttons.append(button)
    # Adjustment screws: elevation on top behind the hood, windage on the
    # left; the cross bolt through the base with a slotted head.
    screws = [
        lathe("Elevation", [(0.0, 0.0), (0.0, 0.0022), (0.0012, 0.0022), (0.0012, 0.0)], 16, "Z",
              (0.0065, -0.0080, -0.0099)),
        lathe("Windage", [(0.0, 0.0), (0.0, 0.0020), (0.0010, 0.0020), (0.0010, 0.0)], 16, "X",
              (-0.0137, -0.0110, -0.0118)),
        lathe("CrossBolt", [(-0.0140, 0.0), (-0.0140, 0.0024), (0.0128, 0.0024), (0.0128, 0.0)], 16, "X",
              (0.0, 0.0040, -0.0158)),
        lathe("BoltHead", [(-0.0152, 0.0), (-0.0152, 0.0040), (-0.0122, 0.0040), (-0.0122, 0.0)], 20,
              "X", (0.0, 0.0040, -0.0158)),
    ]
    for part in screws:
        bevel(part, 0.0002, 1)
        group(part, "bolt")
    # The hood's two screws on each side, and the slot across the cross
    # bolt's head.
    screws += [group(p, "bolt") for p in detail(lambda: [
        screw(f"HoodScrew{s}{y}", (s * 0.0146, y, -0.0110), "X" if s > 0 else "-X", 0.0013, 0.0002)
        for s in (-1.0, 1.0) for y in (-0.0015, 0.0085)])]
    for part in parts:
        group(part, "housing")
    return {"Body": join("Body", parts + buttons + screws)}


BUILDERS = {"acog": acog, "reddot": reddot}

# Finishes (tools/weapon_finish.py): hard-anodised housings, rubber eye
# guard and buttons, steel bolts and screws.
# Their edges are modelled round already, so wear is looked for over a
# moderate band (one as wide as a ring's own rounding, 3.5 mm, wore the
# whole ring into speckle; 1.2 mm left no wear at all); and their texels are four times as dense as a rifle's, so
# the scratches are cut shallower.
FINISH = {
    "default": "aluminium",
    "unwrap": True,
    "scans": True,
    "wear_radius": 0.002,
    "scratch_depth": 0.06,
    # Baked from the high-detail twin, the normal map is right up to every
    # seam; only the edge mask is refilled there (weapon_finish
    # `_refill_seams`), and islands sit apart.
    "seam_fix": "edges",
    "uv_margin": 6.0,
    "zones": [
        {"zone": "rubber", "parts": ["rubber"]},
        {"zone": "steel", "parts": ["bolt"]},
        {"zone": "fibre", "parts": ["fibre"]},
    ],
}
# Per-optic changes to FINISH. The red dot's hood ring faces the eye aimed,
# and its full wear read as grey speckle round the window: keep its edges
# barely worn.
FINISH_EXTRA = {"acog": {}, "reddot": {"wear_gain": 0.45}}
MARKINGS = {
    # The magnification on the left of the prism housing.
    "acog": [{"text": "2.5X", "at": (0.022, -0.0085), "size": 0.0050}],
    # The dot's size on the left of the body, under the hood.
    "reddot": [{"text": "2 MOA", "at": (-0.002, -0.0117), "size": 0.0024}],
}


def world(objects: dict) -> bpy.types.Object:
    """Every node merged and decimated, for other players' optics."""
    return decimated_copy("World", list(objects.values()), WORLD_DECIMATE)
