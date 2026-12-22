"""Paints a weapon's surface finish from its geometry, for a source whose own
maps are flat (the M4A1's colour map is one uniform grey and its normal map
is almost empty). Imported by tools/build_weapons.py and run inside Blender.

A weapon opts in with a `finish` entry in its WEAPONS spec:

    "finish": {
        "default": "aluminium",          # zone for faces no rule claims
        "unwrap": True,                  # new UVs instead of the source's
        "bore": (x, z),                  # the barrel's axis in source space
        "zones": [                       # first matching rule wins
            {"zone": "polymer", "source_metal_below": 0.5},
            {"zone": "steel", "parts": ["Barrel"], "bore_radius_below": 0.012},
            ...
        ],
        "font": path,                    # a TrueType font for the markings
        "wear_radius": 0.0018,           # optional: width of the edge wear
        "edge_blur": 1,                  # optional: soften the edge mask (texels) first
        "scratch_depth": 0.25,           # optional: SCRATCH_DEPTH
        "breakup": 0.14,                 # optional: BREAKUP, the broad roughness swing
        "scan_gain": 1.0,                # optional: how strongly the scans show
                                         # (each a number, or {finish: number})
        "rub_flat": 0.45,                # optional: RUB_FLAT, how far a rubbed flat
                                         # wears through (a grenade's enamel: more)
        "markings": [                    # engraved text on the receiver
            {"text": "SAFE", "at": (y, z), "side": "-x", "size": 0.0052},
            ...
        ],
        "handled": [                     # optional: where hands hold it
            ((x, y, z), 0.06),           # a point (placed parts' space)
            ...                          # and the hand's reach round it
        ],
    }

Rules match on the source bone or object a face belongs to (`parts`), its
centre in source space (`y_below`, `y_above`, `z_below`, `z_above`), its
distance from the bore (`bore_radius_above`, `bore_radius_below`), and the
source's own metallic map (`source_metal_below`: the pack's polymer parts)
or colour map (`source_wood`: warm wood furniture to refinish).

How the maps are made:

1. `assign_zones` stores each face's zone (FINISHES) as a face attribute on
   the source mesh, so it follows the faces through the split into parts.
2. `bake` (Cycles, after the parts are placed together, so the magazine
   shades its well) bakes, on fresh even UVs (`unwrap`) or the source's:
   - ambient occlusion within 30 mm,
   - the tangent-space normal map: edges rounded by a bevel shader (real
     machined edges catch light; the low-poly source's are knife sharp),
     with a stippled grip, anodising grain, and fine scratches as bumps,
   - masks: edge sharpness, how far a face points up (dust settles there),
     the zone, three seamless 3D noises (grain, blotches, scratches),
   - the surface's position, from which `_markings` finds the texels
     under each marking's letters and `compose` finds where hands hold
     the weapon (`handled`).
3. `compose` mixes each zone's finish (FINISHES) with those masks in numpy:
   coatings wear through to bare metal on exposed edges, carbon and grime
   gather in crevices, dust on top faces, and the markings show bare
   aluminium through the anodising. Where hands hold it, edges wear
   through sooner, coatings polish smoother, flats rub thin, and wood and
   leather darken with hand oil.

All of it is deterministic: the noise is procedural and Cycles bakes with a
fixed seed.
"""

from __future__ import annotations

import os
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

ZONE_ATTRIBUTE = "finish_zone"

# Each zone's finish, in sRGB colour, roughness, and metallic, and how it
# wears. `wear` is how readily its edges wear through to `bare` (colour,
# roughness, metallic); `grime` how much dirt its crevices collect; `bump`
# the height of its surface texture in metres; `tint` how far its colour
# wanders between blotches.
# Under a grenade's enamel (the frag, the spoons, the cans): a pale grey
# phosphate primer, then bright pressed steel (scuffed, so it reads light
# from any side rather than mirroring the dark ground). A chip shows a
# rim of primer round the bare steel; a thinner rub, only the primer.
# (At the weapons' 0.4 the bare steel read as dark as the olive enamel.)
GRENADE_STEEL = ((0.5, 0.495, 0.475), 0.46, 1.0)
GRENADE_PRIMER = ((0.34, 0.345, 0.32), 0.75)

FINISHES = {
    # Hard-anodised (type III) aluminium: the receivers, rail, charging
    # handle, and buffer tube. A matte dark grey oxide that wears to bright
    # aluminium on edges and where hands and slings rub.
    "aluminium": {
        "id": 1,
        "color": (0.135, 0.137, 0.142),
        "roughness": 0.52,
        "metallic": 0.2,
        "bare": ((0.5, 0.51, 0.52), 0.36, 1.0),
        "wear": 1.0,
        "grime": 0.8,
        "bump": 0.00003,
        "tint": 0.012,
    },
    # Manganese-phosphated (parkerised) steel: the barrel, front sight, pins,
    # dust cover, trigger, and selector. Greyer, rougher, slightly green.
    "steel": {
        "id": 2,
        "color": (0.165, 0.170, 0.160),
        "roughness": 0.68,
        "metallic": 0.3,
        "bare": ((0.46, 0.46, 0.47), 0.36, 1.0),
        "wear": 0.8,
        "grime": 1.0,
        "bump": 0.00004,
        "tint": 0.015,
    },
    # Iron sights' phosphated steel (the SG-12's ghost ring, its wings and
    # the front post's ears): the same black as `steel` but even, with no
    # scan, little grime and a little wear on the very edges. Sized for a
    # barrel, `steel`'s blotches and grime read as granite on parts this
    # small, right under the aimed eye.
    "sight_steel": {
        "id": 33,
        "color": (0.15, 0.155, 0.148),
        "roughness": 0.64,
        "metallic": 0.3,
        "bare": ((0.42, 0.42, 0.43), 0.38, 1.0),
        "wear": 0.45,
        "grime": 0.25,
        "bump": 0.00001,
        "tint": 0.004,
    },
    # Glass-filled nylon: the pistol grip and the stock. Near black, with a
    # fine stipple; it never shows metal, it only polishes where handled.
    "polymer": {
        "id": 3,
        "color": (0.088, 0.088, 0.085),
        "roughness": 0.66,
        "metallic": 0.0,
        "bare": ((0.13, 0.13, 0.127), 0.42, 0.0),
        "wear": 1.0,
        "grime": 0.6,
        "bump": 0.00012,
        # Moulded glass-filled nylon is not one flat black: the fill and
        # handling leave it mottled.
        "tint": 0.03,
    },
    # A GI aluminium magazine: a lighter, grey-green dry-film coat that
    # scuffs on every edge from being dropped and stuffed in pouches.
    "magazine": {
        "id": 4,
        "color": (0.165, 0.166, 0.158),
        "roughness": 0.7,
        "metallic": 0.1,
        "bare": ((0.58, 0.59, 0.6), 0.38, 1.0),
        "wear": 1.25,
        "grime": 0.6,
        "bump": 0.00003,
        "tint": 0.008,
    },
    # The bolt carrier seen through the ejection port: oily steel with
    # carbon fouling.
    "bolt": {
        "id": 5,
        "color": (0.25, 0.25, 0.25),
        "roughness": 0.42,
        "metallic": 0.85,
        "bare": ((0.5, 0.5, 0.5), 0.34, 1.0),
        "wear": 1.0,
        "grime": 1.6,
        "bump": 0.00002,
        "tint": 0.03,
    },
    # Sights: matte black so they never glint in the sight picture, and
    # thin enough that edge wear would cover them, so they barely wear.
    "sight": {
        "id": 6,
        "color": (0.105, 0.105, 0.105),
        "roughness": 0.74,
        "metallic": 0.15,
        "bare": ((0.4, 0.4, 0.41), 0.4, 1.0),
        "wear": 0.3,
        "grime": 0.5,
        "bump": 0.00003,
        "tint": 0.005,
    },
    # Rubber: an optic's eye guard and buttons. Matte black with a fine
    # grain rather than a grip's stipple (it is seen magnified, aimed).
    "rubber": {
        "id": 7,
        "color": (0.07, 0.07, 0.07),
        "roughness": 0.86,
        "metallic": 0.0,
        "bare": ((0.09, 0.09, 0.09), 0.7, 0.0),
        "wear": 0.4,
        "grime": 0.5,
        "bump": 0.00002,
        "tint": 0.004,
    },
    # Glass-fibre sniper stock: moulded olive drab with a darker sprayed
    # web (`mottle`: colour, and where the blotch noise passes it).
    "fibreglass": {
        "id": 9,
        "color": (0.27, 0.285, 0.215),
        "roughness": 0.74,
        "metallic": 0.0,
        "bare": ((0.33, 0.34, 0.27), 0.6, 0.0),
        "wear": 0.5,
        "grime": 0.8,
        # The sprayed finish leaves a light pebble.
        "bump": 0.0001,
        "tint": 0.012,
        "mottle": ((0.19, 0.2, 0.155), 0.58),
    },
    # A sniper rifle's moulded stock: one drab olive gel coat with a fine
    # pebble. Its sprayed web stays within a shade of it: a stronger one read
    # as moss at arm's length, and as noise beside the scope.
    "stock": {
        "id": 45,
        "color": (0.262, 0.262, 0.205),
        "roughness": 0.72,
        "metallic": 0.0,
        "bare": ((0.34, 0.335, 0.27), 0.6, 0.0),
        "wear": 0.6,
        "grime": 1.0,
        "bump": 0.00014,
        "tint": 0.014,
        "mottle": ((0.236, 0.237, 0.186), 0.58),
    },
    # A bolt rifle's barrel and action: phosphated near black, satin, with
    # the same warm cast as the carbine's receivers.
    "rifle_steel": {
        "id": 46,
        "color": (0.132, 0.128, 0.121),
        "roughness": 0.55,
        "metallic": 0.3,
        "bare": ((0.46, 0.46, 0.455), 0.36, 1.0),
        "wear": 0.8,
        "grime": 0.9,
        "bump": 0.00002,
        "tint": 0.012,
    },
    # A shotgun shell's hull: red moulded plastic, waxy, scuffed pale where
    # it rubs the magazine's lips.
    "hull": {
        "id": 10,
        "color": (0.42, 0.06, 0.045),
        "roughness": 0.5,
        "metallic": 0.0,
        "bare": ((0.5, 0.2, 0.17), 0.45, 0.0),
        "wear": 0.3,
        "grime": 0.3,
        "bump": 0.00001,
        "tint": 0.02,
    },
    # A rocket's warhead: olive drab paint over steel, chipped on its rim
    # and nose from the tube and the bag.
    "warhead": {
        "id": 11,
        "color": (0.205, 0.215, 0.15),
        "roughness": 0.62,
        "metallic": 0.1,
        "bare": ((0.45, 0.45, 0.43), 0.38, 1.0),
        "wear": 0.6,
        "grime": 0.5,
        "bump": 0.00002,
        "tint": 0.012,
    },
    # Brass: a shotgun's bead. Polished by handling, never coated.
    "brass": {
        "id": 8,
        "color": (0.62, 0.46, 0.2),
        "roughness": 0.34,
        "metallic": 1.0,
        "bare": ((0.66, 0.5, 0.24), 0.32, 1.0),
        "wear": 0.0,
        "grime": 0.3,
        "bump": 0.00001,
        "tint": 0.01,
    },
    # --- The knife (tools/build_knife.py) and the grenades
    # (tools/build_grenade.py). ---
    # A blackened blade: a baked epoxy coat over carbon steel, matte, that
    # wears through to grey steel along the spine and the grind line.
    "coating": {
        "id": 12,
        "color": (0.085, 0.085, 0.09),
        "roughness": 0.6,
        "metallic": 0.0,
        "bare": ((0.44, 0.45, 0.46), 0.34, 1.0),
        "wear": 0.9,
        "grime": 0.4,
        "bump": 0.00002,
        "tint": 0.01,
    },
    # The sharpened edge: honed steel with the stone's fine lines along it.
    "honed": {
        "id": 13,
        "color": (0.56, 0.57, 0.59),
        # Satin from the stone, not a mirror: a mirror bevel broke into
        # dashes, each facet catching the sky on its own.
        "roughness": 0.44,
        "metallic": 1.0,
        "bare": ((0.6, 0.61, 0.63), 0.26, 1.0),
        "wear": 0.0,
        "grime": 0.2,
        "bump": 0.00001,
        "tint": 0.02,
    },
    # Stacked leather washers, lacquered: tan to brown from washer to
    # washer, darkened by hand oil in the grooves and polished on the
    # ridges.
    "leather": {
        "id": 14,
        "color": (0.3, 0.195, 0.125),
        "roughness": 0.56,
        "metallic": 0.0,
        "bare": ((0.44, 0.29, 0.18), 0.42, 0.0),
        "wear": 0.6,
        "grime": 1.2,
        "bump": 0.00008,
        "tint": 0.06,
    },
    # Olive drab enamel over a steel body (the frag, the spoons, the smoke
    # can): flat, chipped to steel on edges and where it rolls on the ground.
    "od_paint": {
        "id": 15,
        "color": (0.235, 0.245, 0.185),
        "roughness": 0.62,
        "metallic": 0.0,
        "bare": GRENADE_STEEL,
        "primer": GRENADE_PRIMER,
        "wear": 0.75,
        "grime": 0.7,
        "bump": 0.00003,
        "tint": 0.018,
    },
    # The yellow band a high-explosive filling is marked with.
    "yellow_paint": {
        "id": 16,
        "color": (0.7, 0.56, 0.1),
        "roughness": 0.6,
        "metallic": 0.0,
        "bare": ((0.4, 0.4, 0.39), 0.42, 1.0),
        "wear": 0.6,
        "grime": 0.5,
        "bump": 0.00003,
        "tint": 0.02,
    },
    # Pale paint: a flashbang's band, a smoke can's top.
    "pale_paint": {
        "id": 17,
        "color": (0.6, 0.585, 0.52),
        "roughness": 0.62,
        "metallic": 0.0,
        "bare": GRENADE_STEEL,
        "primer": GRENADE_PRIMER,
        "wear": 0.6,
        "grime": 0.6,
        "bump": 0.00003,
        "tint": 0.02,
    },
    # A fuse body: zinc-plated steel gone dull grey-olive.
    "zinc": {
        "id": 18,
        "color": (0.34, 0.34, 0.3),
        "roughness": 0.6,
        "metallic": 0.65,
        "bare": ((0.52, 0.52, 0.5), 0.38, 1.0),
        "wear": 0.5,
        "grime": 1.0,
        "bump": 0.00002,
        "tint": 0.025,
    },
    # A pull ring and pin: bright spring steel.
    "ring": {
        "id": 19,
        "color": (0.55, 0.55, 0.54),
        "roughness": 0.36,
        "metallic": 1.0,
        "bare": ((0.6, 0.6, 0.59), 0.3, 1.0),
        "wear": 0.0,
        "grime": 0.4,
        "bump": 0.00001,
        "tint": 0.02,
    },
    # A flashbang's body: grey enamel over a steel tube.
    "grey_paint": {
        "id": 20,
        "color": (0.33, 0.34, 0.31),
        "roughness": 0.58,
        "metallic": 0.0,
        "bare": GRENADE_STEEL,
        "primer": GRENADE_PRIMER,
        "wear": 0.8,
        "grime": 0.8,
        "bump": 0.00003,
        "tint": 0.016,
    },
    # Oiled walnut furniture (the M870's stock and forend): warm brown with
    # dark grain lines along the gun and a slow figure across the blank,
    # paler and smoother where hands wear the oil off its edges.
    "walnut": {
        "id": 21,
        "color": (0.225, 0.14, 0.088),
        "roughness": 0.5,
        "metallic": 0.0,
        "bare": ((0.36, 0.24, 0.15), 0.42, 0.0),
        "wear": 0.35,
        "grime": 0.7,
        # Open-pored walnut: the oil leaves its pores as a fine texture.
        "bump": 0.00005,
        "tint": 0.02,
        "wood": True,
    },
    # A suppressor's high-temperature ceramic coat: flat dark grey, worn to
    # steel on its flats and grooves' edges.
    "cerakote": {
        "id": 22,
        "color": (0.165, 0.165, 0.163),
        "roughness": 0.64,
        "metallic": 0.0,
        "bare": ((0.45, 0.45, 0.46), 0.36, 1.0),
        "wear": 0.6,
        "grime": 0.9,
        "bump": 0.00004,
        "tint": 0.014,
    },
    # Its front cap, baked by the gas: carbon-browned coat, sooty in its
    # grooves.
    "scorched": {
        "id": 23,
        "color": (0.135, 0.12, 0.105),
        "roughness": 0.72,
        "metallic": 0.0,
        "bare": ((0.42, 0.38, 0.33), 0.4, 1.0),
        "wear": 0.5,
        "grime": 1.4,
        "bump": 0.00005,
        "tint": 0.03,
    },
    # Black enamel over stamped steel: a drum magazine.
    # Hard-anodised aluminium in a mid grey (rails and handguards that are
    # not the receiver's black): it parts the rails from a black gun.
    "anodised_grey": {
        "id": 25,
        "color": (0.2, 0.2, 0.205),
        "roughness": 0.5,
        "metallic": 0.25,
        "bare": ((0.52, 0.53, 0.54), 0.34, 1.0),
        "wear": 1.0,
        "grime": 0.8,
        "bump": 0.00003,
        "tint": 0.012,
    },
    # The M4A1's forged receivers: type III anodising, near black with a warm
    # cast, so the sky's reflection in it reads as black metal and not as blue
    # plastic. It rubs through at its corners.
    "receiver": {
        "id": 34,
        "color": (0.128, 0.124, 0.118),
        "roughness": 0.56,
        "metallic": 0.2,
        "bare": ((0.5, 0.5, 0.5), 0.34, 1.0),
        "wear": 0.9,
        "grime": 0.9,
        "bump": 0.00003,
        "tint": 0.014,
    },
    # Its extruded handguard, from another anodising bath: a shade greyer.
    "guard": {
        "id": 35,
        "color": (0.15, 0.148, 0.144),
        "roughness": 0.5,
        "metallic": 0.25,
        "bare": ((0.52, 0.52, 0.52), 0.34, 1.0),
        "wear": 0.9,
        "grime": 1.0,
        "bump": 0.00003,
        "tint": 0.012,
    },
    # Rail covers and grip: dark moulded polymer that polishes, never bright.
    "cover": {
        "id": 36,
        "color": (0.092, 0.09, 0.084),
        "roughness": 0.8,
        "metallic": 0.0,
        "bare": ((0.15, 0.147, 0.138), 0.55, 0.0),
        "wear": 0.8,
        "grime": 0.9,
        "bump": 0.00006,
        "tint": 0.02,
    },
    "grip": {
        "id": 37,
        "color": (0.084, 0.082, 0.078),
        "roughness": 0.76,
        "metallic": 0.0,
        "bare": ((0.125, 0.122, 0.116), 0.46, 0.0),
        "wear": 0.9,
        "grime": 0.7,
        "bump": 0.0001,
        "tint": 0.02,
    },
    # A flash hider: phosphated steel burnt matte by its own blast.
    "muzzle": {
        "id": 38,
        "color": (0.13, 0.122, 0.112),
        "roughness": 0.78,
        "metallic": 0.35,
        "bare": ((0.4, 0.39, 0.38), 0.44, 1.0),
        "wear": 0.8,
        "grime": 1.4,
        "bump": 0.00004,
        "tint": 0.03,
    },
    # The Kalashnikovs' receivers, sight blocks and bands: black paint baked
    # over phosphated steel, thin on every corner, a warm black.
    "ak_paint": {
        "id": 40,
        "color": (0.105, 0.101, 0.096),
        "roughness": 0.52,
        "metallic": 0.15,
        "bare": ((0.44, 0.435, 0.43), 0.34, 1.0),
        "wear": 1.1,
        "grime": 1.0,
        "bump": 0.00003,
        "tint": 0.016,
    },
    # Their dust covers: blued sheet steel. The aimed eye looks along it, so
    # it is matte, even and dark, and never a sheet of glare under the target.
    "ak_cover": {
        "id": 41,
        "color": (0.098, 0.096, 0.094),
        "roughness": 0.66,
        "metallic": 0.35,
        "bare": ((0.34, 0.335, 0.33), 0.42, 1.0),
        "wear": 0.6,
        "grime": 0.6,
        "bump": 0.00002,
        "tint": 0.01,
    },
    # Birch laminate under red-brown shellac: the AK-47's furniture.
    "laminate": {
        "id": 42,
        "color": (0.37, 0.185, 0.09),
        "roughness": 0.46,
        "metallic": 0.0,
        "bare": ((0.52, 0.35, 0.2), 0.6, 0.0),
        "wear": 0.55,
        "grime": 1.0,
        "bump": 0.00003,
        "tint": 0.03,
        "wood": True,
    },
    # Glass-filled furniture and magazines, a dark grey a step off the black
    # steel round it, so the parts separate in shade.
    "polymer_guard": {
        "id": 43,
        "color": (0.118, 0.117, 0.112),
        "roughness": 0.74,
        "metallic": 0.0,
        "bare": ((0.2, 0.198, 0.19), 0.52, 0.0),
        "wear": 0.8,
        "grime": 0.9,
        "bump": 0.00008,
        "tint": 0.02,
    },
    # A lacquered steel case, grey-green.
    "lacquer": {
        "id": 44,
        "color": (0.36, 0.36, 0.29),
        "roughness": 0.36,
        "metallic": 0.6,
        "bare": ((0.5, 0.5, 0.48), 0.32, 1.0),
        "wear": 0.5,
        "grime": 0.3,
        "bump": 0.00001,
        "tint": 0.02,
    },
    # A bullet's gilding-metal jacket.
    "copper": {
        "id": 39,
        "color": (0.66, 0.4, 0.27),
        "roughness": 0.36,
        "metallic": 1.0,
        "bare": ((0.7, 0.45, 0.32), 0.32, 1.0),
        "wear": 0.3,
        "grime": 0.3,
        "bump": 0.00001,
        "tint": 0.01,
    },
    # Hot-salt blued steel (a service pump's receiver, barrel and magazine
    # tube): blue-black, satin, a crisp highlight along every curve, worn
    # to bright steel on edges and where hands rub.
    "blued": {
        "id": 27,
        "color": (0.058, 0.062, 0.072),
        "roughness": 0.36,
        "metallic": 0.85,
        "bare": ((0.5, 0.5, 0.52), 0.3, 1.0),
        "wear": 1.0,
        "grime": 0.8,
        "bump": 0.00002,
        "tint": 0.01,
    },
    # Baked black enamel over a phosphated receiver (a Kalashnikov's): a
    # deeper black than polymer and glossier, worn to grey steel on edges.
    "enamel": {
        "id": 26,
        "color": (0.072, 0.072, 0.075),
        "roughness": 0.4,
        "metallic": 0.0,
        "bare": ((0.42, 0.42, 0.43), 0.34, 1.0),
        "wear": 1.25,
        "grime": 0.8,
        "bump": 0.00003,
        "tint": 0.012,
    },
    # A launcher tube's stoved enamel (the RL-4's): the same black as
    # `enamel` but smoother, so a long tube carries a sheen along its top
    # instead of reading as matte paint.
    "tube_enamel": {
        "id": 30,
        "color": (0.068, 0.068, 0.072),
        "roughness": 0.29,
        "metallic": 0.0,
        "bare": ((0.42, 0.42, 0.43), 0.34, 1.0),
        "wear": 1.25,
        "grime": 0.8,
        "bump": 0.00002,
        "tint": 0.01,
    },
    # An optic's fibre-optic light pipe: clear red plastic that gathers
    # daylight, so it reads bright and saturated even in shade.
    "fibre": {
        "id": 29,
        "color": (0.86, 0.16, 0.07),
        "roughness": 0.22,
        "metallic": 0.0,
        "bare": ((0.86, 0.16, 0.07), 0.22, 0.0),
        "wear": 0.0,
        "grime": 0.2,
        "bump": 0.0,
        "tint": 0.02,
    },
    # A Kalashnikov's dust cover, rear sight block and leaf: stamped and
    # milled steel, blued to a blue-black satin. It wears grey on the edges
    # less readily than a pump's receiver (nothing rubs the sight's rims),
    # and a little lighter than `blued` so it sits with the source's own
    # worn receiver beside it.
    "ak_steel": {
        "id": 28,
        "color": (0.1, 0.102, 0.11),
        "roughness": 0.56,
        "metallic": 0.8,
        "bare": ((0.36, 0.36, 0.37), 0.34, 1.0),
        "wear": 0.6,
        "grime": 0.9,
        "bump": 0.00002,
        "tint": 0.012,
    },
    "black_paint": {
        "id": 24,
        "color": (0.1, 0.1, 0.1),
        "roughness": 0.56,
        "metallic": 0.0,
        "bare": ((0.44, 0.44, 0.45), 0.36, 1.0),
        "wear": 1.0,
        "grime": 0.8,
        "bump": 0.00004,
        "tint": 0.012,
    },
}
# Moulded or tanned: no scratches are cut into these.
SOFT = ("polymer", "leather", "cover", "grip", "polymer_guard", "stock")
ZONE_NAMES = {f["id"]: name for name, f in FINISHES.items()}

# Real surfaces under a finish (`finish["scans"]` True): ambientCG scans
# (CC0, fetched by tools/fetch_weapon_sources.py), box-projected in world
# space over each zone, `tile` metres a repeat. Each gives the finish its
# scan's colour variation (`tint`: how far the colour follows the scan's
# brightness, as a share), its roughness variation (`rough`: added roughness
# per unit of the scan's), and its height as a bump (`bump`, metres).
SCAN_DIR = Path.home() / ".cache/shooter-weapons/sources"
SCANS = {
    # Powder coat / enamel: orange peel, a cloudy sheen.
    "enamel": {"set": "Metal028", "tile": 0.22, "tint": 0.3, "rough": 0.45, "bump": 0.00003},
    "tube_enamel": {"set": "Metal028", "tile": 0.22, "tint": 0.2, "rough": 0.22, "bump": 0.00002},
    "black_paint": {"set": "Metal028", "tile": 0.22, "tint": 0.3, "rough": 0.5, "bump": 0.00003},
    # Glass-filled nylon: handling scuffs and fine scratches in the sheen.
    "polymer": {"set": "Plastic012B", "tile": 0.30, "tint": 0.45, "rough": 0.8, "bump": 0.00002},
    # Phosphated steel: blotchy, oily, dirty.
    "steel": {"set": "Metal046B", "tile": 0.18, "tint": 0.4, "rough": 0.65, "bump": 0.00002},
    "bolt": {"set": "Metal046B", "tile": 0.18, "tint": 0.3, "rough": 0.55, "bump": 0.00002},
    # Blued steel: fine scratches and polishing marks in the sheen.
    # (Gently: a stronger roughness swing and bump sparkled as white
    # speckle on the AK's dust cover at the hip.)
    "ak_steel": {"set": "Metal038", "tile": 0.25, "tint": 0.15, "rough": 0.2, "bump": 0.000004},
    # (Its roughness follows the scan only gently: a bigger swing sparkled
    # as grain in the sun.)
    "blued": {"set": "Metal038", "tile": 0.25, "tint": 0.12, "rough": 0.22, "bump": 0.000006},
    # Anodised aluminium: scratches through the oxide's sheen.
    "aluminium": {"set": "Metal038", "tile": 0.25, "tint": 0.25, "rough": 0.6, "bump": 0.00002},
    "anodised_grey": {"set": "Metal038", "tile": 0.25, "tint": 0.25, "rough": 0.6, "bump": 0.00002},
    "receiver": {"set": "Metal038", "tile": 0.25, "tint": 0.22, "rough": 0.5, "bump": 0.00001},
    "rifle_steel": {"set": "Metal038", "tile": 0.25, "tint": 0.22, "rough": 0.5, "bump": 0.00001},
    "stock": {"set": "Plastic012B", "tile": 0.30, "tint": 0.3, "rough": 0.6, "bump": 0.00002},
    "guard": {"set": "Metal038", "tile": 0.25, "tint": 0.22, "rough": 0.5, "bump": 0.00001},
    "cover": {"set": "Plastic012B", "tile": 0.30, "tint": 0.4, "rough": 0.6, "bump": 0.00002},
    "grip": {"set": "Plastic012B", "tile": 0.30, "tint": 0.4, "rough": 0.7, "bump": 0.00002},
    "muzzle": {"set": "Metal046B", "tile": 0.18, "tint": 0.4, "rough": 0.6, "bump": 0.00002},
    "ak_paint": {"set": "Metal028", "tile": 0.22, "tint": 0.35, "rough": 0.5, "bump": 0.00002},
    "ak_cover": {"set": "Metal038", "tile": 0.25, "tint": 0.15, "rough": 0.2, "bump": 0.000004},
    "polymer_guard": {"set": "Plastic012B", "tile": 0.30, "tint": 0.45, "rough": 0.6, "bump": 0.00002},
    "laminate": {"set": "Wood051", "tile": 0.35, "tint": 0.35, "rough": 0.3, "bump": 0.00003},
    "cerakote": {"set": "Metal028", "tile": 0.18, "tint": 0.3, "rough": 0.5, "bump": 0.00003},
    "walnut": {"set": "Wood051", "tile": 0.35, "tint": 0.3, "rough": 0.3, "bump": 0.00004},
}


def _scan_path(name: str, kind: str) -> Path:
    return SCAN_DIR / f"{name}_1K-JPG" / f"{name}_1K-JPG_{kind}.jpg"

# Zone ids are baked as a fraction of this into a float image (so up to 63
# zones).
ZONE_SCALE = 64.0

# Engraved into anodising, letters show the bare aluminium under it.
MARKING_FINISH = ((0.42, 0.43, 0.44), 0.45, 0.8)
CARBON = (0.075, 0.07, 0.065)
DUST = (0.36, 0.33, 0.28)

AO_DISTANCE = 0.03
# Radius of the rounded edges in the normal map, and the wider band over
# which edges wear.
BEVEL_RADIUS = 0.0007
WEAR_RADIUS = 0.0018
# Depth of the fine scratches in the normal map, in tenths of a millimetre.
# Modelled parts with dense texels (the optics) want them shallower.
SCRATCH_DEPTH = 0.25
BAKE_MARGIN = 16
# Texels between islands of a fresh unwrap.
UV_MARGIN = 3.0


def log(*args):
    print("[weapon_finish]", *args, flush=True)


# --- 1. Zones ---------------------------------------------------------------


def _sample(pixels: np.ndarray, uv) -> float:
    h, w = pixels.shape[:2]
    x = min(max(int(uv[0] % 1.0 * w), 0), w - 1)
    y = min(max(int(uv[1] % 1.0 * h), 0), h - 1)
    return float(pixels[y, x])


def is_wood(rgb) -> bool:
    """Whether a source colour is wood: warm, red over blue."""
    r, g, b = rgb[0], rgb[1], rgb[2]
    return r - b > 0.06 and r >= g


def _rule_matches(rule: dict, part: str, centre: Vector, bore_r: float, metal: float, wood: bool) -> bool:
    if "parts" in rule and part not in rule["parts"]:
        return False
    if "source_metal_below" in rule and not metal < rule["source_metal_below"]:
        return False
    if "source_wood" in rule and wood != rule["source_wood"]:
        return False
    for key, axis, below in (
        ("y_below", 1, True), ("y_above", 1, False), ("z_below", 2, True), ("z_above", 2, False),
    ):
        if key in rule and (centre[axis] >= rule[key] if below else centre[axis] <= rule[key]):
            return False
    if "bore_radius_above" in rule and not bore_r > rule["bore_radius_above"]:
        return False
    if "bore_radius_below" in rule and not bore_r < rule["bore_radius_below"]:
        return False
    return True


def assign_zones(obj, finish: dict, metallic: np.ndarray | None, color: np.ndarray | None = None):
    """Stores each face's finish zone as the face attribute ZONE_ATTRIBUTE.
    `metallic` and `color` are the source's metallic and colour maps (rows
    from the bottom), if any."""
    mesh = obj.data
    names = {g.index: g.name for g in obj.vertex_groups}
    vertex_bone = []
    for v in mesh.vertices:
        vertex_bone.append(names[max(v.groups, key=lambda g: g.weight).group] if v.groups else "<none>")
    uv = mesh.uv_layers.active
    bx, bz = finish.get("bore", (0.0, 0.0))
    default = FINISHES[finish["default"]]["id"]
    rules = finish["zones"]
    zones = []
    counts: dict[str, int] = {}
    for poly in mesh.polygons:
        votes: dict[str, int] = {}
        for i in poly.vertices:
            votes[vertex_bone[i]] = votes.get(vertex_bone[i], 0) + 1
        part = max(votes, key=votes.get)
        centre = poly.center
        bore_r = float(np.hypot(centre.x - bx, centre.z - bz))
        metal = 1.0
        if metallic is not None and uv is not None:
            samples = [_sample(metallic, uv.data[i].uv) for i in poly.loop_indices]
            metal = float(np.median(samples))
        wood = False
        if color is not None and uv is not None:
            mid = np.mean([uv.data[i].uv[:] for i in poly.loop_indices], axis=0)
            h, w = color.shape[:2]
            wood = is_wood(color[min(int(mid[1] % 1.0 * h), h - 1), min(int(mid[0] % 1.0 * w), w - 1)])
        zone = default
        for rule in rules:
            if _rule_matches(rule, part, centre, bore_r, metal, wood):
                zone = FINISHES[rule["zone"]]["id"]
                break
        zones.append(zone)
        counts[ZONE_NAMES[zone]] = counts.get(ZONE_NAMES[zone], 0) + 1
    attr = mesh.attributes.get(ZONE_ATTRIBUTE) or mesh.attributes.new(ZONE_ATTRIBUTE, "INT", "FACE")
    attr.data.foreach_set("value", zones)
    if os.environ.get("WEAPON_ZONES_DEBUG"):
        np.savez_compressed(os.environ["WEAPON_ZONES_DEBUG"], zones=np.array(zones),
                            centre=np.array([p.center[:] for p in mesh.polygons]),
                            normal=np.array([p.normal[:] for p in mesh.polygons]))
    log("  zones (faces):", ", ".join(f"{k} {v}" for k, v in sorted(counts.items())))


def assign_zones_by_part(obj, finish: dict):
    """`assign_zones` for a modelled weapon, whose rules name only parts
    (vertex groups) and whose faces each lie in one part: fast enough for a
    high-detail mesh of a million faces."""
    mesh = obj.data
    by_part = {}
    for rule in finish["zones"]:
        for part in rule.get("parts", ()):
            by_part.setdefault(part, FINISHES[rule["zone"]]["id"])
    default = FINISHES[finish["default"]]["id"]
    group_zone = {g.index: by_part.get(g.name, default) for g in obj.vertex_groups}
    vertex_zone = np.array([
        group_zone[max(v.groups, key=lambda g: g.weight).group] if v.groups else default
        for v in mesh.vertices
    ], np.int32)
    loop_start = np.zeros(len(mesh.polygons), np.int32)
    mesh.polygons.foreach_get("loop_start", loop_start)
    loop_vertex = np.zeros(len(mesh.loops), np.int32)
    mesh.loops.foreach_get("vertex_index", loop_vertex)
    zones = vertex_zone[loop_vertex[loop_start]]
    attr = mesh.attributes.get(ZONE_ATTRIBUTE) or mesh.attributes.new(ZONE_ATTRIBUTE, "INT", "FACE")
    attr.data.foreach_set("value", zones.tolist())


# --- 2. Bakes ---------------------------------------------------------------


class Nodes:
    """A small helper for building shader node graphs."""

    def __init__(self, material):
        material.use_nodes = True
        self.tree = material.node_tree
        self.tree.nodes.clear()
        self.out = self.tree.nodes.new("ShaderNodeOutputMaterial")

    def new(self, kind: str, **inputs):
        node = self.tree.nodes.new(kind)
        for name, value in inputs.items():
            if name.startswith("_"):
                setattr(node, name[1:], value)
            elif isinstance(value, bpy.types.NodeSocket):
                self.tree.links.new(value, node.inputs[name])
            else:
                node.inputs[name].default_value = value
        return node

    def math(self, op: str, a, b=0.0, clamp=False):
        node = self.tree.nodes.new("ShaderNodeMath")
        node.operation = op
        node.use_clamp = clamp
        for i, v in enumerate((a, b)):
            if isinstance(v, bpy.types.NodeSocket):
                self.tree.links.new(v, node.inputs[i])
            else:
                node.inputs[i].default_value = v
        return node.outputs[0]

    def link(self, a, b):
        self.tree.links.new(a, b)


def _position(n: Nodes, scale):
    """World position scaled per axis (the parts sit together, so the noise
    runs on across them)."""
    geo = n.new("ShaderNodeNewGeometry")
    mapping = n.new("ShaderNodeMapping", Vector=geo.outputs["Position"], Scale=scale)
    return mapping.outputs[0]


def _noise(n: Nodes, scale, detail=2.0, roughness=0.5, w=0.0):
    tex = n.new("ShaderNodeTexNoise", Vector=_position(n, scale), Scale=1.0, Detail=detail, Roughness=roughness)
    tex.noise_dimensions = "4D"
    tex.inputs["W"].default_value = w
    return tex.outputs["Fac"]


def _ridge(n: Nodes, value, sharpness=10.0):
    """Thin bright lines where a noise crosses its middle: scratches."""
    d = n.math("ABSOLUTE", n.math("SUBTRACT", value, 0.5))
    return n.math("POWER", n.math("SUBTRACT", 1.0, n.math("MULTIPLY", d, 2.0), clamp=True), sharpness)


def _scratches(n: Nodes):
    """Fine scratches, mostly along the weapon (from sliding in and out of
    holsters, racks, and hands), some across it."""
    along = _ridge(n, _noise(n, (900.0, 25.0, 900.0), detail=1.0, w=1.3), 80.0)
    across = _ridge(n, _noise(n, (35.0, 700.0, 700.0), detail=1.0, w=7.1), 120.0)
    patch = n.math("GREATER_THAN", _noise(n, (40.0, 40.0, 40.0), detail=0.0, w=3.7), 0.6)
    return n.math("MULTIPLY", n.math("MAXIMUM", along, n.math("MULTIPLY", across, 0.6)), patch)


def _zone_value(n: Nodes):
    attr = n.new("ShaderNodeAttribute", _attribute_name=ZONE_ATTRIBUTE)
    attr.attribute_type = "GEOMETRY"
    return attr.outputs["Fac"]


def _zone_is(n: Nodes, zone_id: int):
    """1 on faces of the zone, 0 elsewhere."""
    return n.math("LESS_THAN", n.math("ABSOLUTE", n.math("SUBTRACT", _zone_value(n), float(zone_id))), 0.5)


def _emit(n: Nodes, rgb):
    combine = n.new("ShaderNodeCombineColor")
    for i, value in enumerate(rgb):
        if isinstance(value, bpy.types.NodeSocket):
            n.link(value, combine.inputs[i])
        else:
            combine.inputs[i].default_value = value
    emission = n.new("ShaderNodeEmission", Color=combine.outputs[0], Strength=1.0)
    n.link(emission.outputs[0], n.out.inputs["Surface"])


def _scan(n: Nodes, name: str, kind: str, tile: float):
    """A scan's map (`kind`: Color, Roughness or Displacement), box-projected
    on the world position, its value 0..1."""
    key = f"{name}_{kind}"
    image = bpy.data.images.get(key)
    if image is None:
        image = bpy.data.images.load(str(_scan_path(name, kind)))
        image.name = key
        image.colorspace_settings.name = "Non-Color"
    geo = n.new("ShaderNodeNewGeometry")
    mapping = n.new("ShaderNodeMapping", Vector=geo.outputs["Position"], Scale=(1.0 / tile,) * 3)
    tex = n.new("ShaderNodeTexImage", Vector=mapping.outputs[0])
    tex.image = image
    tex.projection = "BOX"
    tex.projection_blend = 0.3
    tex.interpolation = "Cubic"
    if kind == "Color":
        return n.new("ShaderNodeRGBToBW", Color=tex.outputs["Color"]).outputs[0]
    return tex.outputs["Color"]


def _scan_material(n: Nodes):
    """R: the scan's brightness, G: its roughness, each zone its own scan."""
    lum = rough = 0.0
    for zone, spec in SCANS.items():
        mask = _zone_is(n, FINISHES[zone]["id"])
        a = n.math("MULTIPLY", _scan(n, spec["set"], "Color", spec["tile"]), mask)
        b = n.math("MULTIPLY", _scan(n, spec["set"], "Roughness", spec["tile"]), mask)
        lum = a if lum == 0.0 else n.math("ADD", lum, a)
        rough = b if rough == 0.0 else n.math("ADD", rough, b)
    _emit(n, (lum, rough, 0.0))


def _normal_material(n: Nodes, scratch_depth: float, stock_y: float = -0.07, radius: float = BEVEL_RADIUS,
                     scans: bool = False):
    """Rounded edges plus each zone's surface texture as bumps (and its
    scan's height, with `scans`)."""
    bevel = n.new("ShaderNodeBevel", Radius=radius)
    bevel.samples = 16
    grain = _noise(n, (1400.0, 1400.0, 1400.0), detail=3.0, w=0.4)
    stipple = n.new("ShaderNodeTexVoronoi", Vector=_position(n, (2600.0, 2600.0, 2600.0)), Scale=1.0)
    stipple.feature = "SMOOTH_F1"
    height = 0.0
    for name, finish in FINISHES.items():
        texture = stipple.outputs["Distance"] if name == "polymer" else grain
        mask = _zone_is(n, finish["id"])
        term = n.math("MULTIPLY", n.math("MULTIPLY", texture, mask), finish["bump"] / 0.0001)
        height = term if height == 0.0 else n.math("ADD", height, term)
    # Scratches cut into every coated metal surface a little.
    # Walnut: open pores, short streaks along the grain at random (pores
    # that followed the regular bands read as a woven hatch).
    walnut = n.math("ADD", _zone_is(n, FINISHES["walnut"]["id"]), _zone_is(n, FINISHES["laminate"]["id"]))
    streaks = _ridge(n, _noise(n, (1300.0, 35.0, 1300.0), detail=1.0, w=4.4), 12.0)
    pores = n.math("MULTIPLY", streaks, n.math("MULTIPLY", walnut, -FINISHES["walnut"]["bump"] / 0.0001))
    height = n.math("ADD", height, pores)
    # (Not into moulded polymer or leather.)
    soft = 0.0
    for name in SOFT:
        soft = n.math("ADD", soft, _zone_is(n, FINISHES[name]["id"]))
    cut = n.math("MULTIPLY", n.math("MULTIPLY", _scratches(n), n.math("SUBTRACT", 1.0, soft)), -scratch_depth)
    height = n.math("ADD", height, cut)
    if scans:
        for zone, spec in SCANS.items():
            disp = _scan(n, spec["set"], "Displacement", spec["tile"])
            term = n.math("MULTIPLY", n.math("MULTIPLY", n.math("SUBTRACT", disp, 0.5), _zone_is(n, FINISHES[zone]["id"])),
                          spec["bump"] / 0.0001)
            height = n.math("ADD", height, term)
    bump = n.new("ShaderNodeBump", Height=height, Normal=bevel.outputs[0], Strength=1.0, Distance=0.0001)
    bsdf = n.new("ShaderNodeBsdfPrincipled", Normal=bump.outputs[0])
    n.link(bsdf.outputs[0], n.out.inputs["Surface"])


def _edge_material(n: Nodes, radius: float):
    """R: how sharply the surface turns within `radius` (an edge or a
    corner), G: how far the shading normal points up, B: the zone."""
    bevel = n.new("ShaderNodeBevel", Radius=radius)
    bevel.samples = 16
    geo = n.new("ShaderNodeNewGeometry")
    dot = n.new("ShaderNodeVectorMath", _operation="DOT_PRODUCT")
    n.link(bevel.outputs[0], dot.inputs[0])
    n.link(geo.outputs["Normal"], dot.inputs[1])
    edge = n.math("SUBTRACT", 1.0, dot.outputs["Value"], clamp=True)
    sep = n.new("ShaderNodeSeparateXYZ", Vector=geo.outputs["Normal"])
    up = n.math("ADD", n.math("MULTIPLY", sep.outputs["Z"], 0.5), 0.5)
    zone = n.math("DIVIDE", _zone_value(n), 16.0)
    _emit(n, (edge, up, zone))


def _noise_material(n: Nodes):
    """R: fine grain (a millimetre), G: blotches (a few centimetres),
    B: scratches."""
    grain = _noise(n, (900.0, 900.0, 900.0), detail=2.0, w=2.2)
    blotch = _noise(n, (28.0, 28.0, 28.0), detail=4.0, roughness=0.6, w=5.5)
    _emit(n, (grain, blotch, _scratches(n)))


# Walnut grain runs along the blank. The forend lies along the gun (+Y); a
# stock, behind `WOOD_STOCK_Y` in view space (a finish's `wood_stock_y`;
# far behind the gun for one with no stock), slopes down to its butt, so
# its grain is turned by `WOOD_STOCK_PITCH` (radians about X) to follow it;
# grain crossing a face at a steep angle read as tiger stripes.
WOOD_STOCK_Y = -0.07
WOOD_STOCK_PITCH = -0.245
# Late-wood lines fade by up to `WOOD_GRAZE_FADE` where the surface lies
# along the bands (`_wood_graze` from the first to the second value): a band
# 1.2 mm apart crossing a face at 15 degrees is drawn 4.6 mm wide.
WOOD_GRAZE = (0.8, 0.97)
WOOD_GRAZE_FADE = 0.85


def _wood_wave(n: Nodes, pitch: float):
    geo = n.new("ShaderNodeNewGeometry")
    turned = n.new("ShaderNodeMapping", Vector=geo.outputs["Position"], Rotation=(pitch, 0.0, 0.0))
    scaled = n.new("ShaderNodeMapping", Vector=turned.outputs[0], Scale=(60.0, 25.0, 260.0))
    wave = n.new("ShaderNodeTexWave", Vector=scaled.outputs[0], Scale=1.0, Distortion=4.0,
                 Detail=3.0, **{"Detail Scale": 1.2})
    wave.wave_type = "BANDS"
    wave.bands_direction = "Z"
    wave.wave_profile = "SIN"
    return wave.outputs["Fac"]


def _wood_bands(n: Nodes, stock_y: float = -0.07):
    """Walnut's grain: bands a few millimetres apart along the blank,
    gently warped."""
    geo = n.new("ShaderNodeNewGeometry")
    y = n.new("ShaderNodeSeparateXYZ", Vector=geo.outputs["Position"]).outputs["Y"]
    stock = n.math("LESS_THAN", y, stock_y)
    forend = _wood_wave(n, 0.0)
    butt = _wood_wave(n, WOOD_STOCK_PITCH)
    return n.math("ADD", n.math("MULTIPLY", forend, n.math("SUBTRACT", 1.0, stock)), n.math("MULTIPLY", butt, stock))


def _wood_graze(n: Nodes, stock_y: float = -0.07):
    """How nearly the surface lies along the grain's bands: 1 where its
    normal is the bands' (the bands then cross it far apart, each late-wood
    line drawn out wide), 0 where it cuts across them."""
    geo = n.new("ShaderNodeNewGeometry")
    y = n.new("ShaderNodeSeparateXYZ", Vector=geo.outputs["Position"]).outputs["Y"]
    stock = n.math("LESS_THAN", y, stock_y)
    out = []
    for pitch in (0.0, WOOD_STOCK_PITCH):
        turned = n.new("ShaderNodeMapping", Vector=geo.outputs["Normal"], Rotation=(pitch, 0.0, 0.0),
                       _vector_type="VECTOR")
        z = n.new("ShaderNodeSeparateXYZ", Vector=turned.outputs[0]).outputs["Z"]
        out.append(n.math("ABSOLUTE", z))
    return n.math("ADD", n.math("MULTIPLY", out[0], n.math("SUBTRACT", 1.0, stock)), n.math("MULTIPLY", out[1], stock))


def _wood_material(n: Nodes, stock_y: float = -0.07):
    """R: the grain (`_wood_bands`), G: the figure, slow light and dark
    across the blank, B: how nearly the surface lies along the bands
    (`_wood_graze`)."""
    figure = _noise(n, (35.0, 9.0, 35.0), detail=3.0, roughness=0.55, w=9.1)
    _emit(n, (_wood_bands(n, stock_y), figure, _wood_graze(n, stock_y)))


def _new_image(name: str, size: int, fill=(0.0, 0.0, 0.0, 1.0)):
    image = bpy.data.images.new(name, size, size, alpha=False, float_buffer=True)
    image.colorspace_settings.name = "Non-Color"
    image.generated_color = fill
    return image


def _pixels(image) -> np.ndarray:
    w, h = image.size
    data = np.empty(w * h * 4, np.float32)
    image.pixels.foreach_get(data)
    return data.reshape(h, w, 4)


# The high-detail bake: rays start this far out along the game mesh's
# normal and look this far for the high-detail surface (screw heads stand
# up to a millimetre proud; cut grooves go a millimetre or two in).
HIGH_CAGE = 0.0022
HIGH_RAY = 0.0045
# The high-detail mesh's real rounded edges replace most of the bevel
# shader's; it only softens what is left (booleans' knife edges).
HIGH_BEVEL_RADIUS = 0.00025

# Set by `bake` for a weapon built with a high-detail twin: (game, high)
# object pairs.
_PAIRS: list = []
# Set by `bake` for a finish with `bake_apart` (zone names): each pair's
# twin split in two, (game, twin's faces in those zones or None, the rest),
# and which texels' own game faces are in those zones. Parts joined into one
# node (a walnut stock butted into a steel receiver) each bake from their own
# surface only: a ray from a receiver texel by the joint starts inside the
# stock and would find the wood, fraying the seam with wood texels.
_SPLIT: list = []
_APART: np.ndarray | None = None


def _bake(objects: list, material, image, kind: str, samples: int, margin: int = BAKE_MARGIN, **kwargs):
    """Bakes `kind` into `image` from every object's `material` faces, or,
    with high-detail pairs, from each game part's high-detail twin."""
    tree = material.node_tree
    target = tree.nodes.new("ShaderNodeTexImage")
    target.image = image
    tree.nodes.active = target
    scene = bpy.context.scene
    scene.cycles.samples = samples
    if not _PAIRS:
        bpy.ops.object.select_all(action="DESELECT")
        for obj in objects:
            obj.select_set(True)
        bpy.context.view_layer.objects.active = objects[0]
        bpy.ops.object.bake(type=kind, margin=margin, margin_type="EXTEND", use_clear=True, **kwargs)
        return _pixels(image)
    if not _SPLIT:
        return _bake_pairs([(low, high) for low, high in _PAIRS], image, kind, **kwargs)
    # Twice: the apart zones' texels from those zones' faces only, the rest
    # from the rest. Rays find only the selected twin, but every twin still
    # shades, so the stock still darkens the receiver's AO by the joint.
    apart = _bake_pairs([(low, inside) for low, inside, _ in _SPLIT if inside is not None], image, kind, **kwargs)
    rest = _bake_pairs([(low, outside) for low, _, outside in _SPLIT], image, kind, **kwargs)
    return np.where(_APART[..., None], apart, rest)


def _bake_pairs(pairs: list, image, kind: str, **kwargs) -> np.ndarray:
    """One part at a time, each from its own twin only (a magazine's rays
    must not find the receiver round it), with no margin: a margin would
    paint over the parts baked before. `_fill_misses` grows them after."""
    twins = [h for _, h in _PAIRS] + [h for _, h, _ in _SPLIT if h is not None]
    for k, (low, high) in enumerate(pairs):
        # A spare part (a spare magazine) sits on its live twin: each one
        # is baked with the other out of the scene, or each shades the other
        # black.
        spare = "Spare" in high.name
        _hide_from_rays([h for h in twins if ("Spare" in h.name) != spare], True)
        _hide_from_rays([h for h in twins if ("Spare" in h.name) == spare], False)
        bpy.ops.object.select_all(action="DESELECT")
        low.select_set(True)
        high.select_set(True)
        bpy.context.view_layer.objects.active = low
        bpy.ops.object.bake(type=kind, margin=0, use_clear=k == 0, use_selected_to_active=True,
                            cage_extrusion=HIGH_CAGE, max_ray_distance=HIGH_RAY, **kwargs)
    return _pixels(image)


def _split_twins(targets: list, names, material, size: int):
    """Splits each twin by zone (`bake_apart`) and bakes which texels'
    own game faces lie in those zones (see `_SPLIT`)."""
    global _SPLIT, _APART
    ids = {FINISHES[name]["id"] for name in names}
    split = []
    for low, high in _PAIRS:
        zones = np.zeros(len(high.data.polygons), np.int32)
        high.data.attributes[ZONE_ATTRIBUTE].data.foreach_get("value", zones)
        inside = np.isin(zones, list(ids))
        twin = None
        if inside.any():
            twin = high.copy()
            twin.data = high.data.copy()
            twin.name = high.name + "Apart"
            bpy.context.scene.collection.objects.link(twin)
            for obj, drop in ((twin, ~inside), (high, inside)):
                bm = bmesh.new()
                bm.from_mesh(obj.data)
                bm.faces.ensure_lookup_table()
                bmesh.ops.delete(bm, geom=[bm.faces[i] for i in np.flatnonzero(drop)], context="FACES")
                bm.to_mesh(obj.data)
                bm.free()
        split.append((low, twin, high))
    # The game faces' own zones, straight from the game mesh.
    n = Nodes(material)
    _emit(n, (n.math("DIVIDE", _zone_value(n), ZONE_SCALE), 0.0, 0.0))
    tree = material.node_tree
    target = tree.nodes.new("ShaderNodeTexImage")
    target.image = _new_image("OwnZones", size)
    tree.nodes.active = target
    bpy.context.scene.cycles.samples = 1
    bpy.ops.object.select_all(action="DESELECT")
    for obj in targets:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = targets[0]
    # (A part hidden from camera rays bakes black.)
    _hide_from_rays(targets, False)
    bpy.ops.object.bake(type="EMIT", margin=0, use_clear=True, use_selected_to_active=False)
    _hide_from_rays(targets, True)
    own = np.rint(_pixels(target.image)[..., 0] * ZONE_SCALE).astype(np.int32)
    bpy.data.images.remove(target.image)
    _APART = np.isin(_grow_labels(own, BAKE_MARGIN), list(ids))
    _SPLIT = split


def _fill_misses(values: np.ndarray, hit: np.ndarray) -> np.ndarray:
    """Grows each island's baked texels over the ones no ray found the
    high-detail surface from, and out into the margin round it."""
    return _refill_seams(values, hit, 0)


def _hide_from_rays(objects: list, hidden: bool):
    for obj in objects:
        for name in ("visible_camera", "visible_diffuse", "visible_glossy", "visible_transmission",
                     "visible_volume_scatter", "visible_shadow"):
            setattr(obj, name, not hidden)


def _position_material(n: Nodes):
    """The surface's position (metres, offset by 1 so it stays positive)."""
    geo = n.new("ShaderNodeNewGeometry")
    offset = n.new("ShaderNodeVectorMath", _operation="ADD")
    n.link(geo.outputs["Position"], offset.inputs[0])
    offset.inputs[1].default_value = (1.0, 1.0, 1.0)
    emission = n.new("ShaderNodeEmission", Color=offset.outputs[0], Strength=1.0)
    n.link(emission.outputs[0], n.out.inputs["Surface"])


def _text_mesh(mark: dict, font, location: Vector, side: float):
    """The marking's letters as a flat mesh standing on the side wall at
    `location`, upright and reading the way a rollmark does (toward the
    stock on the left side, toward the muzzle on the right)."""
    curve = bpy.data.curves.new("Marking", "FONT")
    curve.body = mark["text"]
    curve.size = mark["size"]
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.space_line = mark.get("line", 1.2)
    if font is not None:
        curve.font = font
    obj = bpy.data.objects.new("Marking", curve)
    bpy.context.scene.collection.objects.link(obj)
    axes = Matrix(((0.0, 0.0, side), (side, 0.0, 0.0), (0.0, 1.0, 0.0)))
    obj.matrix_world = Matrix.Translation(location) @ axes.to_4x4()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    mesh = obj.evaluated_get(depsgraph).to_mesh()
    verts = [obj.matrix_world @ v.co for v in mesh.vertices]
    polys = [tuple(p.vertices) for p in mesh.polygons]
    tree = BVHTree.FromPolygons(verts, polys)
    obj.evaluated_get(depsgraph).to_mesh_clear()
    bpy.data.objects.remove(obj)
    bpy.data.curves.remove(curve)
    return tree


def _markings(objects: dict, finish: dict, view_matrix, position: np.ndarray, covered: np.ndarray):
    """Engraved text: each marking's letters stand on the side wall where a
    ray from that side first meets the receiver, and every texel within a
    millimetre and a half of that wall is tested against the letters by a
    ray straight across, at four points inside the texel. Returns a mask
    (1 in the letters).

    (A selected-to-active bake would cast along the low-poly's smoothed
    normals, which lean far off the true surface on this kind of source,
    and smears the letters across whole faces.)"""
    marks = finish.get("markings", [])
    if not marks:
        return None
    body = objects["Body"]
    depsgraph = bpy.context.evaluated_depsgraph_get()
    surface = BVHTree.FromObject(body, depsgraph)
    font = bpy.data.fonts.load(str(finish["font"])) if "font" in finish else None
    # Positions a quarter texel either way, from the neighbours' positions
    # (only where the neighbours are on the same surface).
    du = (np.roll(position, -1, 1) - np.roll(position, 1, 1)) * 0.5
    dv = (np.roll(position, -1, 0) - np.roll(position, 1, 0)) * 0.5
    du[np.linalg.norm(du, axis=2) > 0.002] = 0.0
    dv[np.linalg.norm(dv, axis=2) > 0.002] = 0.0
    # The surface's facing, from the same differences: letters go only on
    # faces turned to the marking's side, not on ribs and steps beside it.
    facing = np.cross(du, dv)
    facing_x = np.abs(facing[..., 0]) / np.maximum(np.linalg.norm(facing, axis=2), 1e-12)
    mask = np.zeros(covered.shape, np.float32)
    for mark in marks:
        y, z = mark["at"]
        side = 1.0 if mark.get("side", "-x") == "+x" else -1.0
        point = view_matrix @ Vector((0.0, y, z)) - body.location
        hit, _, _, _ = surface.ray_cast(point + Vector((side * 0.1, 0.0, 0.0)), Vector((-side, 0.0, 0.0)))
        if hit is None:
            raise SystemExit(f"marking {mark['text']!r}: no surface at {mark['at']}")
        wall = body.location + hit
        letters = _text_mesh(mark, font, wall + Vector((side * 0.0005, 0.0, 0.0)), side)
        reach = mark["size"] * (2.0 + 0.4 * len(mark["text"]))
        near = (
            covered
            & (facing_x > 0.8)
            & (np.abs(position[..., 0] - wall.x) < 0.0015)
            & (np.abs(position[..., 1] - wall.y) < reach)
            & (np.abs(position[..., 2] - wall.z) < reach)
        )
        ys, xs = np.nonzero(near)
        hits = 0
        for py, px in zip(ys, xs):
            p, a, b = position[py, px], du[py, px], dv[py, px]
            inside = 0
            for su, sv in ((-0.25, -0.25), (0.25, -0.25), (-0.25, 0.25), (0.25, 0.25)):
                q = p + a * su + b * sv
                start = Vector((wall.x + side * 0.003, q[1], q[2]))
                if letters.ray_cast(start, Vector((-side, 0.0, 0.0)), 0.006)[0] is not None:
                    inside += 1
            if inside:
                mask[py, px] = inside / 4.0
                hits += 1
        log(f"  marking {mark['text'].splitlines()[0]!r}: {hits} of {len(ys)} texels near it")
    return mask


def _stencils(finish: dict, position: np.ndarray, covered: np.ndarray, zones: np.ndarray):
    """Painted text wrapped round a round body (a grenade's lot number and
    name). Each stencil lies on the surface of a cylinder round a vertical
    axis: `axis` (x, y) in metres, its middle `angle` degrees round from +X
    (toward +Y), `z` the height of its middle, `size` its letters' height,
    and `color` its sRGB paint, on texels of the zones in `zones` only.
    Every texel is unrolled to (distance round the axis, height) and tested
    against the letters laid flat, at four points inside the texel.
    Returns RGBA (A: how much of the texel the paint covers)."""
    marks = finish.get("stencils", [])
    if not marks:
        return None
    font = bpy.data.fonts.load(str(finish["font"])) if "font" in finish else None
    out = np.zeros(covered.shape + (4,), np.float32)
    for mark in marks:
        allowed = np.isin(zones, [FINISHES[z]["id"] for z in mark["zones"]])
        cx, cy = mark.get("axis", (0.0, 0.0))
        if mark.get("around", "z") == "y":
            # Round a body lying along +Y (a rocket): `axis` is its (x, z),
            # the angle runs from +X toward +Z, `z` is where along Y the
            # text's middle sits, and the text runs along the body.
            dx, dy = position[..., 0] - cx, position[..., 2] - cy
            radius = np.hypot(dx, dy)
            turn = np.angle(np.exp(1j * (np.arctan2(dy, dx) - np.radians(mark["angle"]))))
            arc = position[..., 1] - mark["z"]
            height = turn * radius
        else:
            dx, dy = position[..., 0] - cx, position[..., 1] - cy
            radius = np.hypot(dx, dy)
            turn = np.angle(np.exp(1j * (np.arctan2(dy, dx) - np.radians(mark["angle"]))))
            # Distance round the surface; seen from outside, with +Z up,
            # the angle grows to the right, so letters read along it.
            arc = turn * radius
            height = position[..., 2] - mark["z"]
        reach = mark["size"] * (1.5 + 0.4 * max(len(line) for line in mark["text"].splitlines()))
        near = covered & allowed & (np.abs(arc) < reach) & (np.abs(height) < reach) & (radius > 0.002)
        curve = bpy.data.curves.new("Stencil", "FONT")
        curve.body = mark["text"]
        curve.size = mark["size"]
        curve.align_x = "CENTER"
        curve.align_y = "CENTER"
        curve.space_line = mark.get("line", 1.25)
        if font is not None:
            curve.font = font
        obj = bpy.data.objects.new("Stencil", curve)
        bpy.context.scene.collection.objects.link(obj)
        depsgraph = bpy.context.evaluated_depsgraph_get()
        mesh = obj.evaluated_get(depsgraph).to_mesh()
        letters = BVHTree.FromPolygons([v.co.copy() for v in mesh.vertices], [tuple(p.vertices) for p in mesh.polygons])
        obj.evaluated_get(depsgraph).to_mesh_clear()
        bpy.data.objects.remove(obj)
        bpy.data.curves.remove(curve)
        # Neighbouring texels' unrolled positions give each texel's extent.
        flat = np.stack([arc, height], axis=2)
        du = (np.roll(flat, -1, 1) - np.roll(flat, 1, 1)) * 0.5
        dv = (np.roll(flat, -1, 0) - np.roll(flat, 1, 0)) * 0.5
        du[np.linalg.norm(du, axis=2) > 0.002] = 0.0
        dv[np.linalg.norm(dv, axis=2) > 0.002] = 0.0
        ys, xs = np.nonzero(near)
        color = np.asarray(mark["color"], np.float32)
        hits = 0
        for py, px in zip(ys, xs):
            p, a, b = flat[py, px], du[py, px], dv[py, px]
            inside = 0
            for su, sv in ((-0.25, -0.25), (0.25, -0.25), (-0.25, 0.25), (0.25, 0.25)):
                q = p + a * su + b * sv
                if letters.ray_cast(Vector((q[0], q[1], 0.01)), Vector((0.0, 0.0, -1.0)), 0.02)[0] is not None:
                    inside += 1
            if inside:
                k = inside / 4.0
                out[py, px, :3] = color
                out[py, px, 3] = max(out[py, px, 3], k)
                hits += 1
        log(f"  stencil {mark['text'].splitlines()[0]!r}: {hits} of {len(ys)} texels near it")
    return out


def scale_islands(obj, density):
    """Scales each UV island of `obj` about its middle by `density(centre,
    normal)` (world space, area-weighted over the island): more texels where
    the eye is close, fewer underneath."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uv = bm.loops.layers.uv.active
    bm.faces.ensure_lookup_table()
    parent = list(range(len(bm.faces)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for edge in bm.edges:
        if len(edge.link_faces) != 2:
            continue
        a, b = edge.link_faces
        la = {l.vert: l[uv].uv for l in a.loops if l.vert in edge.verts}
        lb = {l.vert: l[uv].uv for l in b.loops if l.vert in edge.verts}
        if all((la[v] - lb[v]).length < 1e-6 for v in edge.verts):
            parent[find(a.index)] = find(b.index)
    islands: dict = {}
    for f in bm.faces:
        islands.setdefault(find(f.index), []).append(f)
    world = obj.matrix_world
    turn = world.to_3x3()
    for faces in islands.values():
        area = sum(f.calc_area() for f in faces) or 1.0
        normal = sum((f.normal * f.calc_area() for f in faces), Vector()) / area
        centre = sum((f.calc_center_median() * f.calc_area() for f in faces), Vector()) / area
        factor = density(world @ centre, (turn @ normal).normalized(), obj.name)
        loops = [l for f in faces for l in f.loops]
        mid = sum((l[uv].uv for l in loops), Vector((0.0, 0.0))) / len(loops)
        for l in loops:
            l[uv].uv = mid + (l[uv].uv - mid) * factor
    bm.to_mesh(obj.data)
    bm.free()


def eye_density(spec: dict):
    """`finish["density"]`: islands near `eye` (placed space, metres) keep
    full density, falling off as `near / distance` down to `floor`; those
    whose middle lies behind `behind[0]` along the gun (a stock under the
    cheek, a launcher's tail over the shoulder) at most `behind[1]`; those
    within a `boost` band along the gun (y from, y to, gain) or of a node
    named in `parts` (name: gain) more; faces
    looking down get `under` of that."""
    eye, near, floor, under = Vector(spec["eye"]), spec["near"], spec.get("floor", 0.35), spec.get("under", 0.6)
    behind_y, behind = spec.get("behind", (-1e9, 1.0))

    def density(centre, normal, name=""):
        k = min(max(near / max((centre - eye).length, 1e-4), floor), 1.0)
        k *= spec.get("parts", {}).get(name, 1.0)
        if centre.y < behind_y:
            k = min(k, behind)
        for y0, y1, gain in spec.get("boost", []):
            if y0 <= centre.y <= y1:
                k *= gain
        return k * (under if normal.z < -0.5 else 1.0)

    return density


def unwrap(targets: list, size: int, margin: float = UV_MARGIN, density=None):
    """New UVs at an even texel density: the source's are sheared in places
    (the M4A1's magazine well squeezes text to stripes), and nothing of its
    own maps is kept. Angle-based islands, packed with rotation. With
    `density` (`eye_density`), each island is scaled by it first."""
    bpy.ops.object.select_all(action="DESELECT")
    for obj in targets:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = targets[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    # A hard-surface source unwraps to a thousand small islands: a wide
    # margin round each wastes most of the texture (8 texels: 35% used,
    # 3 texels: 51%).
    bpy.ops.uv.smart_project(angle_limit=np.radians(60.0), island_margin=0.0, area_weight=0.0,
                             correct_aspect=True, scale_to_bounds=False)
    if density is not None:
        bpy.ops.object.mode_set(mode="OBJECT")
        for obj in targets:
            scale_islands(obj, density)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(udim_source="CLOSEST_UDIM", rotate=True, rotate_method="ANY",
                            margin_method="FRACTION", margin=margin / size, shape_method="CONCAVE")
    bpy.ops.object.mode_set(mode="OBJECT")
    area = uv_area = 0.0
    for obj in targets:
        uv = obj.data.uv_layers.active
        for poly in obj.data.polygons:
            area += poly.area
            pts = [uv.data[i].uv for i in poly.loop_indices]
            for k in range(1, len(pts) - 1):
                a, b = pts[k] - pts[0], pts[k + 1] - pts[0]
                uv_area += abs(a.x * b.y - a.y * b.x) * 0.5
    log(f"  unwrapped: {uv_area:.0%} of the texture used, {np.sqrt(uv_area * size * size / (area * 1e6)):.2f} texels/mm")


def _grow_labels(labels: np.ndarray, steps: int) -> np.ndarray:
    """Grows the non-zero labels `steps` texels into the zeros round them,
    each empty texel taking a neighbour's label as it is (never a mix)."""
    out = labels.copy()
    for _ in range(steps):
        empty = out == 0
        if not empty.any():
            break
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            shifted = np.roll(np.roll(out, dy, 0), dx, 1)
            take = empty & (shifted != 0)
            out[take] = shifted[take]
            empty &= ~take
    return out


def _refill_seams(edges: np.ndarray, covered: np.ndarray, steps: int = 2) -> np.ndarray:
    """The bevel shader reads a texel on an island's border from a point
    off its face, and finds an edge where a smooth surface is only cut by a
    UV seam (bare-metal chips along every seam of a sphere). Drops the
    values on the outer `steps` texels of every island and grows the
    interior's back over them (and into the gaps). `finish["seam_fix"]`
    True does this to the edge mask, the normal map, and the finished
    colours; "edges" to the edge mask only."""
    inside = covered.copy()
    for _ in range(steps):
        shrunk = inside.copy()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            shrunk &= np.roll(np.roll(inside, dy, 0), dx, 1)
        inside = shrunk
    out = edges.copy()
    filled = inside.copy()
    for _ in range(steps + BAKE_MARGIN):
        total = np.zeros_like(out)
        count = np.zeros(filled.shape, np.float32)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            n = np.roll(np.roll(filled, dy, 0), dx, 1)
            total += np.roll(np.roll(out, dy, 0), dx, 1) * n[..., None]
            count += n
        grow = ~filled & (count > 0)
        out[grow] = total[grow] / count[grow][:, None]
        filled |= grow
    return out


def bake(objects: dict, finish: dict, view_matrix, size: int, high: dict | None = None) -> dict[str, np.ndarray]:
    """Bakes the masks the finish is composed from, from the placed parts'
    "Weapon" faces, or, given `high` (a high-detail twin for each node
    path, placed the same), from the twins' surfaces onto the game parts.
    Returns float arrays (rows from the bottom)."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.seed = 1
    scene.cycles.use_denoising = False
    scene.render.bake.use_selected_to_active = False
    if scene.world is None:
        scene.world = bpy.data.worlds.new("BakeWorld")
    scene.world.light_settings.distance = AO_DISTANCE
    material = bpy.data.materials["Weapon"]
    # Only parts made wholly of the weapon's own material bake; the rest
    # (rounds, glow dots) still shade them.
    targets = [
        obj for obj in objects.values()
        if obj.type == "MESH" and obj.data.materials and all(m == material for m in obj.data.materials)
    ]
    global _PAIRS, _SPLIT, _APART
    _PAIRS = []
    _SPLIT = []
    _APART = None
    if high:
        # Bake and export the same triangles: a quad split one way in the
        # bake and the other in the glTF fans its normal map out in streaks.
        for obj in targets:
            bm = bmesh.new()
            bm.from_mesh(obj.data)
            bmesh.ops.triangulate(bm, faces=bm.faces, quad_method="FIXED", ngon_method="BEAUTY")
            bm.to_mesh(obj.data)
            bm.free()
    # A copy of another part (a launcher's next rocket) takes that part's
    # UVs and texels instead of islands of its own (`same_uvs`): it neither
    # unwraps nor bakes.
    copies = {objects[a]: objects[b] for a, b in finish.get("same_uvs", {}).items() if a in objects and b in objects}
    targets = [obj for obj in targets if obj not in copies]
    if finish.get("unwrap"):
        unwrap(targets, size, finish.get("uv_margin", UV_MARGIN),
               eye_density(finish["density"]) if "density" in finish else None)
        for copy, source in copies.items():
            assert len(copy.data.loops) == len(source.data.loops), copy.name
            values = np.zeros(len(source.data.loops) * 2, np.float32)
            source.data.uv_layers.active.data.foreach_get("uv", values)
            layer = copy.data.uv_layers.active or copy.data.uv_layers.new(name=source.data.uv_layers.active.name)
            layer.data.foreach_set("uv", values)
    if high:
        path_of = {obj: path for path, obj in objects.items()}
        _PAIRS = [(obj, high[path_of[obj]]) for obj in targets]
        for _, twin in _PAIRS:
            twin.hide_render = False
        # Only the twins shade and shadow: the game parts are only where
        # the rays start from.
        _hide_from_rays(targets, True)
        _hide_from_rays([o for o in objects.values() if o not in targets], True)
        if finish.get("bake_apart"):
            _split_twins(targets, finish["bake_apart"], material, size)
    n = Nodes(material)
    _edge_material(n, finish.get("wear_radius", WEAR_RADIUS))
    edges = _bake(targets, material, _new_image("Edges", size), "EMIT", 1)
    # The zones again, without a margin: a margin blends neighbouring
    # islands, and the blend of two zones' numbers is a third zone. Each
    # island's label is grown into the gap round it instead.
    n = Nodes(material)
    _emit(n, (n.math("DIVIDE", _zone_value(n), ZONE_SCALE), 0.0, 0.0))
    labels = _bake(targets, material, _new_image("Zones", size), "EMIT", 1, margin=0)
    own = np.rint(labels[..., 0] * ZONE_SCALE).astype(np.int32)
    zones = _grow_labels(own, BAKE_MARGIN)
    hit = own > 0
    fill = (lambda a: _fill_misses(a, hit)) if _PAIRS else (lambda a: a)
    if _PAIRS:
        log(f"  high-detail bake: {hit.mean():.1%} of the texture found its twin")
        if _SPLIT:
            log(f"  baked apart ({', '.join(finish['bake_apart'])}): {_APART.mean():.1%} of the texture")
        edges = fill(edges)
    if finish.get("seam_fix"):
        edges = _refill_seams(edges, own > 0)
    n = Nodes(material)
    _noise_material(n)
    noise = fill(_bake(targets, material, _new_image("Noise", size), "EMIT", 1))
    wood = None
    if any(f.get("wood") and (zones == f["id"]).any() for f in FINISHES.values()):
        n = Nodes(material)
        _wood_material(n, finish.get("wood_stock_y", WOOD_STOCK_Y))
        wood = fill(_bake(targets, material, _new_image("Wood", size), "EMIT", 1))[..., :3]
    scan = None
    if finish.get("scans"):
        n = Nodes(material)
        _scan_material(n)
        scan = fill(_bake(targets, material, _new_image("Scan", size), "EMIT", 4))[..., :2]
    n = Nodes(material)
    n.link(n.new("ShaderNodeBsdfPrincipled").outputs[0], n.out.inputs["Surface"])
    ao = fill(_bake(targets, material, _new_image("AO", size, (1, 1, 1, 1)), "AO", 64))
    n = Nodes(material)
    _normal_material(n, finish.get("scratch_depth", SCRATCH_DEPTH), finish.get("wood_stock_y", WOOD_STOCK_Y),
                     HIGH_BEVEL_RADIUS if _PAIRS else BEVEL_RADIUS, bool(finish.get("scans")))
    normal = fill(_bake(targets, material, _new_image("Normal", size, (0.5, 0.5, 1, 1)), "NORMAL", 16,
                        normal_space="TANGENT"))
    # `seam_fix: "edges"` (hard-edged guns, whose seams are mostly real
    # edges) keeps the normal map's bevels at island borders; only rounded
    # models, whose seams cut smooth surfaces, refill them.
    if finish.get("seam_fix") and finish.get("seam_fix") != "edges":
        normal = _refill_seams(normal, own > 0)
    markings = stencils = handled = rubbed = heat = None
    if finish.get("markings") or finish.get("stencils") or finish.get("handled") or finish.get("rubbed") or finish.get("heat"):
        n = Nodes(material)
        _position_material(n)
        position = _bake(targets, material, _new_image("Position", size), "EMIT", 1)
        if _PAIRS:
            position[~hit] = 0.0
        covered = position[..., 3] > 0.5
        covered &= position[..., :3].sum(axis=2) > 0.5
        if finish.get("markings"):
            markings = _markings(objects, finish, view_matrix, position[..., :3] - 1.0, covered)
        stencils = _stencils(finish, position[..., :3] - 1.0, covered, zones)
        if finish.get("heat"):
            # Heat discolouration along the part (`heat`: from, to along +Y,
            # colour, strength), ramping up toward the hot end.
            y0, y1 = finish["heat"]["y"]
            heat = _smoothstep(y0, y1, position[..., 1] - 1.0) * covered
        if finish.get("handled"):
            handled = _handled(finish["handled"], position[..., :3] - 1.0, covered)
            log(f"  handled: {float((handled > 0.5).sum()) / max(int(covered.sum()), 1):.1%} of the surface")
        if finish.get("rubbed"):
            # Where it rubs against kit, slings and holsters (`rubbed`, as
            # `handled`): edges wear through far sooner.
            rubbed = _handled(finish["rubbed"], position[..., :3] - 1.0, covered)
            log(f"  rubbed: {float((rubbed > 0.5).sum()) / max(int(covered.sum()), 1):.1%} of the surface")
    if _PAIRS:
        _hide_from_rays(list(objects.values()), False)
        for _, twin in _PAIRS:
            bpy.data.objects.remove(twin)
        for _, twin, _ in _SPLIT:
            if twin is not None:
                bpy.data.objects.remove(twin)
        _PAIRS = []
        _SPLIT.clear()
    # Leave the material bare for the glTF export (its maps live in the .tres).
    material.node_tree.nodes.clear()
    material.use_nodes = False
    for image in list(bpy.data.images):
        if image.name in ("Edges", "Noise", "AO", "Normal", "Position", "Zones", "Wood", "Scan") or "_1K-JPG" in image.filepath:
            bpy.data.images.remove(image)
    maps = {
        "edge": edges[..., 0],
        "up": edges[..., 1],
        "zone": zones,
        "grain": noise[..., 0],
        "blotch": noise[..., 1],
        "scratch": noise[..., 2],
        "ao": ao[..., 0],
        "normal": normal[..., :3],
        "markings": markings,
        "stencils": stencils,
        "handled": handled,
        "rubbed": rubbed,
        "heat": heat,
        "heat_spec": finish.get("heat"),
        "wood": wood,
        "scan": scan,
        "wear_gain": finish.get("wear_gain", 1.0),
        "edge_blur": finish.get("edge_blur", 0),
        "rough_shift": finish.get("rough_shift", 0.0),
        "rub_flat": finish.get("rub_flat", RUB_FLAT),
        "breakup": finish.get("breakup", BREAKUP),
        "scan_gain": finish.get("scan_gain", 1.0),
        "covered": (own > 0) if finish.get("seam_fix") and finish.get("seam_fix") != "edges" else None,
    }
    # WEAPON_FINISH_DEBUG=<dir> keeps the baked masks, to tune `compose`
    # without baking again.
    debug = os.environ.get("WEAPON_FINISH_DEBUG")
    if debug:
        np.savez_compressed(Path(debug) / "finish_maps.npz", **{k: v for k, v in maps.items() if v is not None})
    return maps


def _handled(holds: list, position: np.ndarray, covered: np.ndarray) -> np.ndarray:
    """How much each texel is handled, 0..1: full within half a hold's reach
    of its point, fading out to the reach (a palm and fingers round a grip
    or a forend)."""
    out = np.zeros(position.shape[:2], np.float32)
    for point, reach in holds:
        d = np.linalg.norm(position - np.asarray(point, np.float32), axis=2)
        out = np.maximum(out, 1.0 - _smoothstep(0.5 * reach, reach, d))
    return out * covered


# --- 3. Composition ---------------------------------------------------------


# Where hands hold a weapon (`handled`): how much sooner edges wear through,
# how far the flats rub through in patches, how much smoother it polishes,
# and how much darker wood goes with hand oil.
HELD_EDGE = 2.5
HELD_RUB = 0.35
HELD_POLISH = 0.2
HELD_OIL = 0.22
# Where it rubs (`rubbed`): how much sooner edges wear through, and how far
# the flats rub thin in patches.
RUB_EDGE = 3.0
RUB_FLAT = 0.45
# Oily smudges and fingerprints where it is held: smoother and a touch
# darker, in blobs (the blotch noise broken by the grain).
SMUDGE_ROUGH = 0.16
SMUDGE_DARK = 0.05
# Broad roughness breakup on hard finishes (peak to peak), on top of each
# finish's own, so highlights break up instead of sliding over one sheen.
BREAKUP = 0.14


def _smoothstep(lo: float, hi: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - lo) / (hi - lo), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _blur(values: np.ndarray, mask: np.ndarray, radius: int) -> np.ndarray:
    """Box blur of `values` over the texels in `mask` only."""
    weight = mask.astype(np.float32)
    total = values * weight
    for axis in (0, 1):
        t, w = np.zeros_like(total), np.zeros_like(weight)
        for d in range(-radius, radius + 1):
            t += np.roll(total, d, axis)
            w += np.roll(weight, d, axis)
        total, weight = t, w
    return np.where(weight > 0, total / np.maximum(weight, 1e-6), values)


def _per_finish(value, name: str, default: float) -> float:
    """A finish knob given for every finish (a number) or per finish (a
    dict of finish name to number; the rest take `default`)."""
    return value.get(name, default) if isinstance(value, dict) else value


def compose(maps: dict) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Mixes each zone's finish with the baked masks. Returns sRGB colour,
    the normal map, and ORM (occlusion, roughness, metallic)."""
    zone = maps["zone"]
    shape = zone.shape
    # The AO bake is noisy at its sample count; soften it within islands.
    ao = _blur(np.clip(maps["ao"], 0.0, 1.0), zone > 0, 2)
    grain, blotch, scratch = maps["grain"], maps["blotch"], maps["scratch"]
    edge = maps["edge"]
    if maps.get("edge_blur", 0):
        # The bevel bake's edge mask is streaky at its sample count on thin
        # islands (rails, rivets, a guard's rim); thresholded into wear, the
        # streaks came out as rows of single bright texels: speckle, not
        # chips. Softened within the islands first (`edge_blur` texels).
        edge = _blur(edge, zone > 0, int(maps["edge_blur"]))
    edge = np.clip(edge * 4.0 * maps.get("wear_gain", 1.0), 0.0, 1.0)
    held = maps["handled"] if maps.get("handled") is not None else np.zeros(shape, np.float32)
    rubbed = maps["rubbed"] if maps.get("rubbed") is not None else np.zeros(shape, np.float32)
    up = maps["up"] * 2.0 - 1.0
    color = np.zeros(shape + (3,), np.float32)
    rough = np.full(shape, 0.6, np.float32)
    metal = np.zeros(shape, np.float32)
    wear = np.zeros(shape, np.float32)
    grime = np.zeros(shape, np.float32)
    bare_color = np.zeros(shape + (3,), np.float32)
    bare_rough = np.zeros(shape, np.float32)
    bare_metal = np.zeros(shape, np.float32)
    # Exposed: convex edges sit in the open; concave ones (crevices) are
    # shadowed by their own walls and never rub.
    exposed = _smoothstep(0.55, 0.85, ao)
    cavity = _smoothstep(0.3, 0.85, 1.0 - ao)
    for name, f in FINISHES.items():
        m = zone == f["id"]
        if not m.any():
            continue
        tint = (blotch[m] - 0.5) * 2.0 * f["tint"] + (grain[m] - 0.5) * 0.6 * f["tint"]
        color[m] = np.asarray(f["color"], np.float32) + tint[:, None]
        if "mottle" in f:
            # A sprayed web: blobs from the blotch noise, their edges broken
            # into overspray speckle by the grain (a spray gun leaves a
            # crisp core and a freckled fringe, not a blur).
            web_color, threshold = f["mottle"]
            web = _smoothstep(threshold - 0.006, threshold + 0.006, blotch[m] + (grain[m] - 0.5) * 0.16)
            color[m] = color[m] * (1.0 - web[:, None]) + np.asarray(web_color, np.float32) * web[:, None]
        if f.get("wood") and maps.get("wood") is not None:
            # Dark late-wood lines where the bands peak, and the figure.
            # Where the surface lies along the bands (a rounded stock's
            # comb and wrist, a forend's crown), one line is drawn out into
            # a wide dark ring: those fade (a real blank's grain there
            # spreads into soft cathedral figure, not a stain).
            bands, figure = maps["wood"][..., 0][m], maps["wood"][..., 1][m]
            lines = _smoothstep(0.6, 0.97, bands)
            if maps["wood"].shape[-1] > 2:
                lines *= 1.0 - WOOD_GRAZE_FADE * _smoothstep(*WOOD_GRAZE, maps["wood"][..., 2][m])
            shade = (1.0 - 0.24 * lines) * (0.86 + 0.3 * figure)
            color[m] = color[m] * shade[:, None] * np.asarray((1.0, 0.97, 0.93), np.float32) ** lines[:, None]
        rough[m] = f["roughness"] + (grain[m] - 0.5) * 0.08 + (blotch[m] - 0.5) * 0.08
        if maps.get("scan") is not None and name in SCANS:
            # The scan's own variation round its mean over the zone: the
            # finish keeps its colour and roughness on average.
            spec = SCANS[name]
            lum, sr = maps["scan"][..., 0][m], maps["scan"][..., 1][m]
            lum_rel = np.clip(lum / max(float(lum.mean()), 1e-4) - 1.0, -1.0, 1.0)
            gain = _per_finish(maps.get("scan_gain", 1.0), name, 1.0)
            color[m] *= (1.0 + gain * spec["tint"] * lum_rel)[:, None]
            rough[m] += gain * spec["rough"] * (sr - float(sr.mean()))
        metal[m] = f["metallic"]
        # Wear: the edge mask broken up by blotches so it is patchy, not a
        # uniform outline.
        # Where hands hold it the edges wear through sooner, and the flats
        # rub thin in patches (a pump's receiver sides, a grip's palm swell).
        h = held[m]
        r = rubbed[m]
        wear[m] = _smoothstep(0.4, 0.8, edge[m] * (0.25 + 1.3 * blotch[m]) * f["wear"]
                              * (1.0 + HELD_EDGE * h + RUB_EDGE * r)) * exposed[m]
        wear[m] = np.maximum(wear[m], HELD_RUB * h * f["wear"] * _smoothstep(0.5, 0.9, blotch[m]))
        wear[m] = np.maximum(wear[m], maps.get("rub_flat", RUB_FLAT) * r * f["wear"] * _smoothstep(0.45, 0.85, blotch[m]))
        # Fine scratches only burnish the coating: they show in reflections
        # (smoother, a touch lighter), not as bare metal.
        if name not in SOFT and name not in ("rubber", "walnut", "laminate"):
            rough[m] -= 0.14 * scratch[m]
            color[m] += 0.025 * scratch[m][:, None]
        grime[m] = cavity[m] * f["grime"] * (0.55 + 0.6 * blotch[m])
        # Hands polish what they hold; wood and leather also darken with
        # hand oil.
        rough[m] -= HELD_POLISH * h
        smudge = _smoothstep(0.6, 0.7, blotch[m] + (grain[m] - 0.5) * 0.35) * np.clip(h * 1.3, 0.0, 1.0)
        rough[m] -= SMUDGE_ROUGH * smudge
        color[m] *= (1.0 - SMUDGE_DARK * smudge)[:, None]
        if not f.get("wood") and name not in ("rubber", "leather"):
            rough[m] += (blotch[m] - 0.5) * _per_finish(maps.get("breakup", BREAKUP), name, BREAKUP)
        if f.get("wood") or name == "leather":
            # In patches, not a clean disc: a sphere's edge read as a dark
            # ring on the M870's wrist, right under the aimed eye.
            oil = h * (0.35 + 0.9 * blotch[m])
            color[m] *= (1.0 - HELD_OIL * np.clip(oil, 0.0, 1.0))[:, None]
        bc, br, bm = f["bare"]
        bare_color[m] = np.asarray(bc, np.float32) * (0.9 + 0.2 * grain[m])[:, None]
        bare_rough[m] = br
        bare_metal[m] = bm
    # A coat with a primer under it (`primer`) wears through in two steps:
    # the primer shows as soon as the coat thins, the bare metal only where
    # it is worn through.
    primed = np.zeros(shape, bool)
    # How far the coat (and the stencils painted on it) is worn away.
    chipped = None
    for f in FINISHES.values():
        if "primer" in f:
            primed |= zone == f["id"]
    if primed.any():
        # Enamel chips: crisp edges, made ragged by the grain, not a soft
        # cloud.
        ragged = wear + (grain - 0.5) * 0.14
        p = _smoothstep(0.16, 0.2, ragged) * primed
        for f in FINISHES.values():
            if "primer" in f:
                m = zone == f["id"]
                pc, pr = f["primer"]
                color[m] = color[m] * (1.0 - p[m][:, None]) + np.asarray(pc, np.float32) * ((0.92 + 0.16 * grain[m]) * p[m])[:, None]
                rough[m] = rough[m] * (1.0 - p[m]) + pr * p[m]
        wear = np.where(primed, _smoothstep(0.5, 0.56, ragged), wear)
        # A stencil is in the paint: it goes wherever the primer shows.
        chipped = np.maximum(wear, p)
    w = wear[..., None]
    color = color * (1.0 - w) + bare_color * w
    rough = rough * (1.0 - wear) + bare_rough * wear
    metal = metal * (1.0 - wear) + bare_metal * wear
    # Grime: carbon and dirt in the crevices, dull and dark.
    g = np.clip(grime, 0.0, 0.65)
    color = color * (1.0 - g[..., None]) + np.asarray(CARBON, np.float32) * g[..., None]
    rough = rough * (1.0 - g) + 0.82 * g
    metal = metal * (1.0 - 0.6 * g)
    if maps.get("heat") is not None:
        # Heat from firing browns and dulls the coat toward the hot end,
        # in clouds rather than a band (the blotch noise), as a used
        # suppressor's coat discolours.
        spec = maps["heat_spec"]
        k = np.clip(maps["heat"] * (0.55 + 0.9 * blotch) * spec["strength"], 0.0, 1.0)
        k *= 1.0 - np.clip(wear * 2.0, 0.0, 1.0)
        color = color * (1.0 - k[..., None]) + np.asarray(spec["color"], np.float32) * k[..., None]
        rough = rough + 0.1 * k
    # A part's own sheen (`rough_shift`): a riflescope's hard anodising is
    # satin, not the receiver's matte.
    rough = rough + maps.get("rough_shift", 0.0) * (1.0 - wear) * (1.0 - g)
    # Dust settles on faces that point up, thickest in the corners.
    dust = np.clip(up, 0.0, 1.0) ** 2 * _smoothstep(0.5, 0.85, blotch) * 0.12 * exposed
    color = color * (1.0 - dust[..., None]) + np.asarray(DUST, np.float32) * dust[..., None]
    rough = np.maximum(rough, rough * (1.0 - dust) + 0.9 * dust)
    if maps["markings"] is not None:
        k = np.clip(maps["markings"], 0.0, 1.0) * (zone != FINISHES["polymer"]["id"])
        mc, mr, mm = MARKING_FINISH
        color = color * (1.0 - k[..., None]) + np.asarray(mc, np.float32) * k[..., None]
        rough = rough * (1.0 - k) + mr * k
        metal = metal * (1.0 - k) + mm * k
    if maps.get("stencils") is not None:
        # Paint over the coat: it chips with the coat on worn edges and
        # takes the crevices' grime, but flatter and a touch rougher.
        st = maps["stencils"]
        k = st[..., 3] * (1.0 - np.clip((wear if chipped is None else chipped) * 1.5, 0.0, 1.0)) * (1.0 - 0.5 * g)
        color = color * (1.0 - k[..., None]) + st[..., :3] * (0.92 + 0.16 * grain[..., None]) * k[..., None]
        rough = rough * (1.0 - k) + 0.66 * k
        metal = metal * (1.0 - k)
    unused = zone == 0
    color[unused] = 0.15
    rough[unused] = 0.6
    occlusion = 0.35 + 0.65 * ao
    orm = np.stack([occlusion, np.clip(rough, 0.05, 1.0), np.clip(metal, 0.0, 1.0)], axis=2)
    for name, f in FINISHES.items():
        m = zone == f["id"]
        if m.any():
            log(f"  {name}: {int(m.sum())} texels, worn {float(wear[m].mean()):.3f}, grime {float(g[m].mean()):.3f}")
    normal = maps["normal"]
    if maps.get("covered") is not None:
        # Each island's own finish grown out over the gaps round it, so a
        # mipmap or a filtered seam never takes a neighbour's.
        color, orm, normal = (_refill_seams(a, maps["covered"], 0) for a in (color, orm, normal))
    return np.clip(color, 0.0, 1.0), np.clip(normal, 0.0, 1.0), orm


def paint(objects: dict, spec: dict, view_matrix, size: int, high: dict | None = None):
    """Bakes and composes the finish (from `high`, the high-detail twins,
    if given). Returns (colour, normal, ORM)."""
    maps = bake(objects, spec["finish"], view_matrix, size, high)
    return compose(maps)
