#!/usr/bin/env python3
"""Apocalyptic fire, burned dressing, blood, warnings, and baked fire lights
for Warehouse Zombies. Called by tools/warehouse_zombies_layout.py so the
entire Warehouse scene stays idempotent and reproducible.

All gameplay nodes (zones, doors, windows, spawns, machines, prices) remain
untouched; everything emitted here lives under ZombiesLayout/Apocalypse and
ZombiesLayout/BakedFireLights.
"""

from __future__ import annotations

import math

APOC_PROPS = "res://assets/props/warehouse_apocalypse/"
CAT_PROPS = "res://assets/props/"
FIELD_PROPS = "res://assets/props/warehouse_field/"
PHOTO_PROPS = "res://assets/props/warehouse_photo/"

# ---------------------------------------------------------------------------
# Fires: (name, kind, x, y, z, use_light, energy_scale, keep_on_low, baked_energy, baked_range)
# Strict live light budget: 8 shadowless flickering OmniLights total (5 on Low).
# Every non-distant fire also gets a BakedFireLight (freed at runtime) so warm
# fire bounce reads in the baked LightmapGI. A fire with a live light bakes
# only its bounce (dynamic); one without bakes its direct light too (static),
# so it still throws a warm pool on the floor round it.
# ---------------------------------------------------------------------------
FIRES = [
    # Shift Office (start room)
    ("StartBarrel", "barrel", 33.2, 0.85, -18.2, True, 1.0, True, 5.5, 11.5),
    ("StartDebris", "debris", 21.2, 0.12, -16.5, True, 0.95, False, 6.5, 13.0),
    # Substation Pad (outside the 4 start-room boarded windows)
    ("PadBarrel", "barrel", 23.0, 0.85, -30.5, True, 1.05, True, 6.0, 12.0),
    ("PadDebris", "debris", 33.2, 0.12, -31.8, False, 0.0, False, 6.0, 12.0),
    # Production
    ("ProdBarrel", "barrel", -9.0, 0.85, -18.5, True, 1.0, True, 6.0, 12.5),
    ("ProdForklift", "debris", -15.05, 0.78, -8.7, False, 0.0, False, 5.5, 11.0),
    # Stock Hall & collapsed roof breach
    ("BreachCore", "debris", 10.4, 0.22, 2.8, True, 1.15, True, 9.0, 16.5),
    # The roof still burning round the breach, on the hole's torn rim (x 7.5
    # and 19.5, z -2.5; the deck's top is at 9.55). Set 0.5 m back on the
    # deck, the deck cut every flame off in a straight line seen from the
    # floor (lit rectangles). The scene turns West and East 90 degrees about
    # Y so their spawn boxes (warehouse_fire.gd) run along the rim; this tool
    # has no rotation field, so keep that by hand when patching the scene.
    ("BreachRoofNorth", "roof_breach", 13.2, 9.4, -2.35, False, 0.0, False, 7.5, 15.0),
    ("BreachRoofWest", "roof_breach", 7.65, 9.4, 3.8, False, 0.0, False, 7.0, 14.5),
    ("BreachRoofEast", "roof_breach", 19.35, 9.4, 4.5, False, 0.0, False, 6.5, 14.0),
    ("HallBarrel", "barrel", 29.8, 0.85, 19.5, True, 1.0, False, 6.5, 13.0),
    # Docks (outside south). The barrel stands clear of the blue container's
    # south end: its live light has no shadow, and set just behind the
    # container (z 38.2) it lit a streak on the wet apron in front of it.
    ("DockBarrel", "barrel", 10.5, -0.40, 35.3, True, 1.05, True, 6.5, 13.0),
    ("DockDebris", "debris", -11.8, -1.12, 38.8, False, 0.0, False, 6.0, 12.0),
    # The Field (outside north-west)
    ("FieldSedan", "vehicle", -8.5, 0.55, -35.8, True, 1.15, True, 8.5, 16.0),
    ("FieldPowerBarrel", "barrel", -29.8, 0.90, -24.8, True, 1.1, False, 6.5, 13.0),
    ("FieldTruck", "vehicle", -23.2, 0.85, -11.75, False, 0.0, False, 7.5, 15.0),
    ("FieldTyres", "debris", -31.0, 0.55, -31.1, False, 0.0, False, 6.5, 13.5),
    # Distant wasteland fires beyond the perimeter fence (visual only, no lights)
    ("DistantNW", "distant", -56.0, 0.0, -58.0, False, 0.0, False, 0.0, 0.0),
    ("DistantNE", "distant", 68.0, 0.0, -52.0, False, 0.0, False, 0.0, 0.0),
    ("DistantSW", "distant", -42.0, -1.25, 68.0, False, 0.0, False, 0.0, 0.0),
]

# ---------------------------------------------------------------------------
# Props: (name, scene_path, x, y, z, rx_deg, ry_deg, rz_deg, scale)
# All cosmetic (no solid collision that could block players/zombies).
# ---------------------------------------------------------------------------
PROPS = [
    # --- Burning fire barrels (under each barrel fire) ---
    ("FireBarrelStart", CAT_PROPS + "fire_barrel/fire_barrel.gltf", 33.2, 0.0, -18.2, 0, 25, 0, 1.05),
    ("FireBarrelPad", CAT_PROPS + "fire_barrel/fire_barrel.gltf", 23.0, 0.0, -30.5, 0, 110, 0, 1.05),
    ("FireBarrelProd", CAT_PROPS + "fire_barrel/fire_barrel.gltf", -9.0, 0.0, -18.5, 0, -40, 0, 1.05),
    ("FireBarrelHall", CAT_PROPS + "fire_barrel/fire_barrel.gltf", 29.8, 0.0, 19.5, 0, 70, 0, 1.05),
    ("FireBarrelDock", CAT_PROPS + "fire_barrel/fire_barrel.gltf", 10.5, -1.25, 35.3, 0, 160, 0, 1.05),
    ("FireBarrelFieldPower", CAT_PROPS + "fire_barrel/fire_barrel.gltf", -29.8, 0.05, -24.8, 0, 32, 0, 1.05),
    # --- Rusted / tipped barrels ---
    ("RustedBarrel01", CAT_PROPS + "barrel_steel/barrel_steel.gltf", 32.3, 0.0, -17.7, 0, 15, 0, 1.0),
    ("RustedBarrel02", CAT_PROPS + "barrel_red/barrel_red.gltf", 34.1, 0.30, -17.4, 88, 38, 0, 1.0),
    ("RustedBarrel03", CAT_PROPS + "barrel_steel/barrel_steel.gltf", -9.9, 0.30, -18.0, 90, -22, 0, 1.0),
    ("RustedBarrel04", CAT_PROPS + "barrel_steel/barrel_steel.gltf", 28.9, 0.0, 20.1, 0, 50, 0, 1.0),
    ("RustedBarrel05", CAT_PROPS + "barrel_red/barrel_red.gltf", 9.6, -0.95, 38.8, 88, 125, 0, 1.0),
    ("RustedBarrel06", CAT_PROPS + "fire_barrel/fire_barrel.gltf", -28.0, 0.05, -24.5, 0, 14, 0, 1.0),
    # --- Collapsed roof sections & fallen charred steel beams ---
    ("CharredBeamBreach01", APOC_PROPS + "charred_beam.gltf", 11.4, 0.9, 2.2, 18, 32, -22, 1.15),
    ("CharredBeamBreach02", APOC_PROPS + "charred_beam.gltf", 9.2, 0.18, 4.4, 4, -58, 8, 1.1),
    ("CharredBeamRoof01", APOC_PROPS + "charred_beam.gltf", 12.6, 8.2, -1.5, 24, 15, -18, 1.25),
    ("CharredBeamRoof02", APOC_PROPS + "charred_beam.gltf", 8.4, 8.1, 4.0, -20, 78, 16, 1.2),
    ("CharredBeamProd", APOC_PROPS + "charred_beam.gltf", -14.2, 0.2, -9.8, 6, 48, 4, 0.95),
    ("CollapsedRoof01", APOC_PROPS + "collapsed_roof_panel.gltf", 11.6, 0.15, 3.8, 8, 22, -14, 1.1),
    ("CollapsedRoof02", APOC_PROPS + "collapsed_roof_panel.gltf", 8.8, 0.12, 1.2, -6, 130, 10, 1.0),
    ("CollapsedRoof03", APOC_PROPS + "collapsed_roof_panel.gltf", 14.5, 8.5, -2.0, 32, 12, -15, 1.15),
    ("CollapsedRoof04", APOC_PROPS + "collapsed_roof_panel.gltf", 7.5, 8.5, 3.2, -26, 95, 18, 1.1),
    ("CollapsedRoofProd", APOC_PROPS + "collapsed_roof_panel.gltf", -14.4, 0.12, -7.2, 5, -40, 8, 0.9),
    # --- Burnt pallets & charred stock crates ---
    ("BurntPallet01", APOC_PROPS + "burnt_pallet.gltf", 21.0, 0.0, -16.4, 0, 18, 0, 1.05),
    ("BurntPallet02", APOC_PROPS + "burnt_pallet.gltf", 21.5, 0.14, -16.8, 12, 65, -8, 1.0),
    ("BurntPallet03", APOC_PROPS + "burnt_pallet.gltf", 10.6, 0.08, 2.6, 8, 42, 6, 1.1),
    ("BurntPallet04", APOC_PROPS + "burnt_pallet.gltf", 33.4, 0.0, -31.8, 0, -25, 0, 1.05),
    ("BurntPallet05", APOC_PROPS + "burnt_pallet.gltf", -11.6, -1.25, 38.7, 0, 30, 0, 1.05),
    ("BurntPallet06", APOC_PROPS + "burnt_pallet.gltf", -11.2, -1.12, 39.2, 14, -18, 10, 1.0),
    ("BurntPallet07", APOC_PROPS + "burnt_pallet.gltf", 30.6, 0.0, 18.8, 0, 115, 0, 1.0),
    ("BurntPallet08", APOC_PROPS + "burnt_pallet.gltf", -8.2, 0.0, -19.2, 5, 72, 0, 1.0),
    ("BurntCrate01", APOC_PROPS + "burnt_crate.gltf", 21.9, 0.0, -15.7, 0, -28, 0, 0.95),
    ("BurntCrate02", APOC_PROPS + "burnt_crate.gltf", 10.0, 0.0, 1.7, 0, 52, 0, 1.05),
    ("BurntCrate03", APOC_PROPS + "burnt_crate.gltf", 32.5, 0.0, -32.2, 0, 18, 0, 1.0),
    ("BurntCrate04", APOC_PROPS + "burnt_crate.gltf", -12.3, -1.25, 38.2, 0, 74, 0, 1.0),
    ("BurntCrate05", APOC_PROPS + "burnt_crate.gltf", -10.5, 0.05, -35.2, 0, 12, 0, 0.95),
    ("BurntCrate06", APOC_PROPS + "burnt_crate.gltf", 30.5, 0.0, 20.6, 0, -35, 0, 0.95),
    # --- Ash piles ---
    ("AshPileBreach1", APOC_PROPS + "ash_pile.gltf", 10.4, 0.0, 2.8, 0, 15, 0, 1.45),
    ("AshPileBreach2", APOC_PROPS + "ash_pile.gltf", 12.2, 0.0, 4.4, 0, 105, 0, 1.15),
    ("AshPileStart1", APOC_PROPS + "ash_pile.gltf", 21.2, 0.0, -16.5, 0, 40, 0, 1.1),
    ("AshPileStart2", APOC_PROPS + "ash_pile.gltf", 33.2, 0.0, -18.2, 0, 82, 0, 0.85),
    ("AshPilePad", APOC_PROPS + "ash_pile.gltf", 33.2, 0.0, -31.8, 0, 190, 0, 1.15),
    ("AshPileProd", APOC_PROPS + "ash_pile.gltf", -9.0, 0.0, -18.5, 0, -55, 0, 0.9),
    ("AshPileDock", APOC_PROPS + "ash_pile.gltf", -11.8, -1.25, 38.8, 0, 25, 0, 1.2),
    ("AshPileSedan", APOC_PROPS + "ash_pile.gltf", -8.5, 0.05, -35.0, 0, 60, 0, 1.35),
    ("AshPileTyres", APOC_PROPS + "ash_pile.gltf", -30.6, 0.05, -30.5, 0, 145, 0, 1.25),
    # --- Overturned shelving ---
    ("OverturnedRackStart", CAT_PROPS + "metal_rack/metal_rack.gltf", 39.8, 0.30, -3.4, 88, 28, 0, 1.0),
    ("OverturnedRackProd", CAT_PROPS + "steel_shelves/steel_shelves.gltf", 12.2, 0.22, -23.6, 89, -62, 0, 1.0),
    ("OverturnedRackHall", CAT_PROPS + "metal_rack/metal_rack.gltf", 21.5, 0.30, 26.8, 88, 142, 0, 1.0),
    ("OverturnedRackField", CAT_PROPS + "steel_shelves/steel_shelves.gltf", -22.5, 0.25, -34.2, 87, 44, 0, 1.0),
    # --- Broken hanging lights (dead crooked high-bays & caged lamps) ---
    ("BrokenFixture01", PHOTO_PROPS + "high_bay_led.gltf", 32.0, 6.9, -11.5, 42, 18, 16, 1.0),
    ("BrokenRod01", PHOTO_PROPS + "hanger_rod.gltf", 32.0, 7.1, -11.5, 14, 18, 8, 2.2),
    ("BrokenFixture02", PHOTO_PROPS + "high_bay_led.gltf", 11.8, 6.4, 1.5, -52, 40, -22, 1.0),
    ("BrokenRod02", PHOTO_PROPS + "hanger_rod.gltf", 11.8, 6.6, 1.5, -18, 40, -10, 2.6),
    ("BrokenFixture03", PHOTO_PROPS + "high_bay_led.gltf", 26.0, 6.8, 21.0, 36, -30, 24, 1.0),
    ("BrokenRod03", PHOTO_PROPS + "hanger_rod.gltf", 26.0, 7.0, 21.0, 12, -30, 10, 2.3),
    ("BrokenCaged01", CAT_PROPS + "caged_light/caged_light.gltf", 39.2, 6.7, -14.5, 34, 10, -28, 1.0),
    ("BrokenCaged02", CAT_PROPS + "caged_light/caged_light.gltf", -6.5, 6.6, -16.0, -38, 65, 18, 1.0),
    # --- Barricades (concrete jersey barriers & stacked cement bags at perimeter / flanks) ---
    ("BarricadeField1", CAT_PROPS + "barrier/barrier.gltf", -15.5, 0.05, -35.8, 0, 14, 0, 1.0),
    ("BarricadeField2", CAT_PROPS + "barrier_b/barrier_b.gltf", -17.3, 0.05, -35.3, 0, -8, 0, 1.0),
    ("BarricadeField3", CAT_PROPS + "barrier/barrier.gltf", -28.8, 0.05, -20.5, 0, 82, 0, 1.0),
    ("BarricadeDock1", CAT_PROPS + "barrier_b/barrier_b.gltf", 22.0, -1.25, 41.2, 0, -16, 0, 1.0),
    ("BarricadeDock2", CAT_PROPS + "barrier/barrier.gltf", 23.8, -1.25, 41.5, 0, 8, 0, 1.0),
    ("BarricadePad1", CAT_PROPS + "barrier/barrier.gltf", 29.0, 0.0, -30.8, 0, 12, 0, 1.0),
    ("BarricadeBags1", CAT_PROPS + "cement_bag/cement_bag.gltf", 28.4, 0.0, -30.1, 0, 45, 0, 1.2),
    ("BarricadeBags2", CAT_PROPS + "cement_bag/cement_bag.gltf", 28.6, 0.22, -30.2, 6, 15, 0, 1.2),
    # --- Second burnt-out vehicle (outside south-east Docks fence for exterior silhouette) ---
    ("BurntSedanSouth", FIELD_PROPS + "field_burnt_sedan.gltf", 38.5, -1.25, 46.2, 0, 118, 0, 1.0),
    # --- Covered bodies (draped canvas corpses, paired with blood pools) ---
    ("CoveredBodyStart", APOC_PROPS + "covered_body.gltf", 35.8, 0.0, -19.2, 0, 32, 0, 1.0),
    ("CoveredBodyProd", APOC_PROPS + "covered_body.gltf", -14.2, 0.0, -23.6, 0, -48, 0, 1.0),
    ("CoveredBodyHall", APOC_PROPS + "covered_body.gltf", 15.2, 0.0, 7.0, 0, 125, 0, 1.0),
    ("CoveredBodyDock", APOC_PROPS + "covered_body.gltf", -12.6, -1.25, 40.9, 0, 18, 0, 1.0),
    ("CoveredBodyField", APOC_PROPS + "covered_body.gltf", -2.6, 0.05, -35.0, 0, -72, 0, 1.0),
]

# ---------------------------------------------------------------------------
# Direct decals using Warehouse art (scorch, blood pools, blood smears,
# soot stains). Compact & shallow (depth 0.38 m) with distance fade for perf.
# Format: (name, albedo_res, normal_res, orm_res, x, y, z, facing, sx, sz, yaw_deg, modulate_rgba)
# ---------------------------------------------------------------------------
ART = "res://assets/textures/zombies/"
SCORCH_ROUND = ART + "scorch_decal_1.png"
SCORCH_LONG = ART + "scorch_decal_2.png"
SOOT_PLUME = ART + "soot_plume_wall_decal_1.png"
BLOOD_POOL = ART + "blood_pool_decal_1.png"
# The soft, round soot of a burn (tools/build_combat_fx.py, CC0), laid under
# every ash pile so the pile's charcoal rim settles into soot rather than
# ending at a line on the floor.
ASH_SCORCH = "res://assets/textures/effects/scorch_albedo.png"
ZOMB_BLOOD = [f"res://assets/textures/zombies/blood_smear_decal_{i}.png" for i in (1, 2, 3)]

DIRECT_DECALS = [
    # --- Floor scorch marks under fires ---
    ("ScorchStartBarrel", SCORCH_ROUND, "", "", 33.2, 0.0, -18.2, "down", 2.4, 2.4, 15, (1.0, 1.0, 1.0, 0.9)),
    ("ScorchStartDebris", SCORCH_LONG, "", "", 21.2, 0.0, -16.5, "down", 3.4, 3.0, 48, (1.0, 1.0, 1.0, 0.9)),
    ("ScorchPadBarrel", SCORCH_ROUND, "", "", 23.0, 0.0, -30.5, "down", 2.6, 2.6, 95, (1.0, 1.0, 1.0, 0.9)),
    ("ScorchPadDebris", SCORCH_LONG, "", "", 33.2, 0.0, -31.8, "down", 3.2, 2.8, 12, (1.0, 1.0, 1.0, 0.9)),
    ("ScorchProdBarrel", SCORCH_ROUND, "", "", -9.0, 0.0, -18.5, "down", 2.5, 2.5, 130, (1.0, 1.0, 1.0, 0.9)),
    ("ScorchProdForklift", SCORCH_LONG, "", "", -15.0, 0.0, -8.6, "down", 3.6, 3.4, 22, (1.0, 1.0, 1.0, 0.9)),
    ("ScorchBreach2", SCORCH_LONG, "", "", 12.6, 0.0, 4.5, "down", 3.8, 3.4, 75, (1.0, 1.0, 1.0, 0.9)),
    ("ScorchHallBarrel", SCORCH_ROUND, "", "", 29.8, 0.0, 19.5, "down", 2.6, 2.6, -40, (1.0, 1.0, 1.0, 0.9)),
    ("ScorchDockBarrel", SCORCH_ROUND, "", "", 10.5, -1.25, 35.3, "down", 2.8, 2.8, 60, (1.0, 1.0, 1.0, 0.9)),
    ("ScorchDockDebris", SCORCH_LONG, "", "", -11.8, -1.25, 38.8, "down", 3.4, 3.0, 110, (1.0, 1.0, 1.0, 0.9)),
    ("ScorchFieldSedan", SCORCH_LONG, "", "", -8.5, 0.05, -35.8, "down", 4.6, 3.8, 0, (1.0, 1.0, 1.0, 0.9)),
    ("ScorchFieldPower", SCORCH_ROUND, "", "", -29.8, 0.05, -24.8, "down", 2.6, 2.6, 42, (1.0, 1.0, 1.0, 0.9)),
    # --- Soft soot under each ash pile (4.4 m a unit of the pile's scale) ---
    ("AshScorchBreach1", ASH_SCORCH, "", "", 10.4, 0.0, 2.8, "down", 6.4, 5.6, 15, (1.0, 1.0, 1.0, 0.95)),
    ("AshScorchBreach2", ASH_SCORCH, "", "", 12.2, 0.0, 4.4, "down", 5.0, 4.4, 105, (1.0, 1.0, 1.0, 0.95)),
    ("AshScorchStart1", ASH_SCORCH, "", "", 21.2, 0.0, -16.5, "down", 4.8, 4.2, 40, (1.0, 1.0, 1.0, 0.95)),
    ("AshScorchStart2", ASH_SCORCH, "", "", 33.2, 0.0, -18.2, "down", 3.7, 3.3, 82, (1.0, 1.0, 1.0, 0.95)),
    ("AshScorchPad", ASH_SCORCH, "", "", 33.2, 0.0, -31.8, "down", 5.0, 4.4, 190, (1.0, 1.0, 1.0, 0.95)),
    ("AshScorchProd", ASH_SCORCH, "", "", -9.0, 0.0, -18.5, "down", 4.0, 3.5, -55, (1.0, 1.0, 1.0, 0.95)),
    ("AshScorchDock", ASH_SCORCH, "", "", -11.8, -1.25, 38.8, "down", 5.3, 4.6, 25, (1.0, 1.0, 1.0, 0.95)),
    ("AshScorchSedan", ASH_SCORCH, "", "", -8.5, 0.05, -35.0, "down", 5.9, 5.2, 60, (1.0, 1.0, 1.0, 0.95)),
    ("AshScorchTyres", ASH_SCORCH, "", "", -30.6, 0.05, -30.5, "down", 5.5, 4.8, 145, (1.0, 1.0, 1.0, 0.95)),
    # --- Rising soot & fire-stain decals on walls ---
    ("SootWallStartN1", SOOT_PLUME, "", "", 21.8, 2.4, -26.0, "-z", 3.4, 3.6, 0, (1.0, 1.0, 1.0, 0.9)),
    ("SootWallStartN2", SOOT_PLUME, "", "", 32.8, 2.8, -26.0, "-z", 3.6, 3.4, 0, (1.0, 1.0, 1.0, 0.9)),
    ("SootWallStartE", SOOT_PLUME, "", "", 43.9, 2.6, -16.5, "+x", 3.2, 3.4, 0, (1.0, 1.0, 1.0, 0.9)),
    ("SootWallProdN", SOOT_PLUME, "", "", -9.0, 2.6, -26.0, "-z", 3.8, 3.6, 0, (1.0, 1.0, 1.0, 0.9)),
    ("SootWallHallW", SOOT_PLUME, "", "", -16.8, 2.5, 11.5, "-x", 3.6, 3.4, 0, (1.0, 1.0, 1.0, 0.9)),
    ("SootWallHallE", SOOT_PLUME, "", "", 43.9, 2.8, 19.5, "+x", 3.8, 3.8, 0, (1.0, 1.0, 1.0, 0.9)),
    ("SootWallDockS", SOOT_PLUME, "", "", 10.5, 0.9, 33.4, "-z", 3.6, 3.2, 0, (1.0, 1.0, 1.0, 0.9)),
    ("SootWallFieldN", SOOT_PLUME, "", "", -7.5, 2.4, -26.4, "+z", 4.2, 3.8, 0, (1.0, 1.0, 1.0, 0.9)),
    # --- Blood pools under covered bodies & key combat spots ---
    ("BloodPoolStart", BLOOD_POOL, "", "", 35.8, 0.0, -19.2, "down", 1.9, 1.6, 25, (1.0, 1.0, 1.0, 0.9)),
    ("BloodPoolProd", BLOOD_POOL, "", "", -14.2, 0.0, -23.6, "down", 1.8, 1.7, 70, (1.0, 1.0, 1.0, 0.9)),
    ("BloodPoolHall", BLOOD_POOL, "", "", 15.2, 0.0, 7.0, "down", 2.0, 1.8, 140, (1.0, 1.0, 1.0, 0.9)),
    ("BloodPoolDock", BLOOD_POOL, "", "", -12.6, -1.25, 40.9, "down", 1.9, 1.6, 15, (1.0, 1.0, 1.0, 0.9)),
    ("BloodPoolField", BLOOD_POOL, "", "", -2.6, 0.05, -35.0, "down", 1.8, 1.5, -50, (1.0, 1.0, 1.0, 0.9)),
    ("BloodPoolStartWin", BLOOD_POOL, "", "", 26.8, 0.0, -24.5, "down", 1.4, 1.4, 30, (1.0, 1.0, 1.0, 0.9)),
    ("BloodPoolDockRamp", BLOOD_POOL, "", "", 18.5, 0.0, 31.6, "down", 1.6, 1.4, 85, (1.0, 1.0, 1.0, 0.9)),
    # --- Blood smears, drag trails, and claw-streak proxies around ALL 9 windows & doors ---
    ("BloodDragPadWest", ZOMB_BLOOD[0], "", "", 19.0, 0.0, -24.3, "down", 1.8, 1.4, 75, (0.72, 0.16, 0.14, 0.95)),
    ("BloodWallPadStair", ZOMB_BLOOD[2], "", "", 25.5, 1.5, -26.0, "-z", 1.4, 1.3, 0, (0.75, 0.15, 0.12, 0.95)),
    ("BloodDragPadMid", ZOMB_BLOOD[1], "", "", 30.6, 0.0, -24.4, "down", 1.9, 1.1, 88, (0.70, 0.15, 0.12, 0.95)),
    ("BloodWallPadEast", ZOMB_BLOOD[2], "", "", 35.5, 1.4, -26.0, "-z", 1.5, 1.3, 0, (0.75, 0.15, 0.12, 0.95)),
    ("BloodDragPadEast", ZOMB_BLOOD[0], "", "", 34.2, 0.0, -24.2, "down", 1.7, 1.3, 105, (0.70, 0.15, 0.12, 0.92)),
    ("BloodWallReceiving", ZOMB_BLOOD[2], "", "", -10.2, 1.5, -26.0, "-z", 1.5, 1.3, 0, (0.74, 0.15, 0.12, 0.95)),
    ("BloodDragWestPers", ZOMB_BLOOD[1], "", "", -15.3, 0.0, -21.5, "down", 1.8, 1.1, 5, (0.70, 0.15, 0.12, 0.95)),
    ("BloodWallWestPers", ZOMB_BLOOD[2], "", "", -16.8, 1.6, -19.6, "-x", 1.5, 1.3, 0, (0.74, 0.15, 0.12, 0.95)),
    ("BloodDragBayOne", ZOMB_BLOOD[0], "", "", -13.2, 0.0, 31.3, "down", 1.8, 1.3, -80, (0.72, 0.15, 0.12, 0.95)),
    ("BloodDragTrailWest", ZOMB_BLOOD[1], "", "", -4.25, 0.0, 31.2, "down", 1.9, 1.1, -92, (0.72, 0.15, 0.12, 0.95)),
    ("BloodWallTrailEast", ZOMB_BLOOD[2], "", "", 32.4, 1.5, 33.0, "+z", 1.5, 1.3, 0, (0.75, 0.15, 0.12, 0.95)),
    ("BloodDoorOffice", ZOMB_BLOOD[1], "", "", 18.6, 0.0, -7.6, "down", 1.7, 1.0, 12, (0.72, 0.15, 0.12, 0.90)),
    ("BloodDoorDispatch", ZOMB_BLOOD[0], "", "", 36.0, 0.0, -2.0, "down", 1.8, 1.3, 82, (0.72, 0.15, 0.12, 0.90)),
    ("BloodDoorFieldGate", ZOMB_BLOOD[2], "", "", 11.0, 0.0, -24.5, "down", 1.8, 1.4, 15, (0.72, 0.15, 0.12, 0.90)),
    ("BloodDoorTruckBreach", ZOMB_BLOOD[1], "", "", -15.4, 0.0, -13.8, "down", 1.7, 1.0, -6, (0.72, 0.15, 0.12, 0.90)),
]

# ---------------------------------------------------------------------------
# Optional ChatGPT texture decal hooks (scripts/zombies_art_decal.gd).
# Loaded by art name through the existing Zombies decal script.
# Format: (name, art, x, y, z, facing, size)
# ---------------------------------------------------------------------------
OPTIONAL_ART_DECALS = [
    # On the maintenance room's east face: at 25.4 on the north wall the decal
    # also caught that room's side and smeared across it.
    ("HandprintsPadStair", "blood_handprints_decal_1", 25.6, 1.35, -24.2, "-x", 1.1),
    ("HandprintsPadEast", "blood_handprints_decal_2", 35.6, 1.3, -26.0, "-z", 1.1),
    ("HandprintsDoorOffice", "blood_handprints_decal_1", 43.9, 1.4, -10.5, "+x", 1.2),
    ("ClawMarksPadWest", "claw_marks_decal_1", 20.3, 1.6, -26.0, "-z", 1.1),
    ("ClawMarksPadMid", "claw_marks_decal_2", 29.3, 1.5, -26.0, "-z", 1.0),
    ("ClawMarksReceiving", "claw_marks_decal_1", -13.7, 1.5, -26.0, "-z", 1.1),
    ("ClawMarksBayOne", "claw_marks_decal_2", -11.7, 1.5, 33.0, "+z", 1.1),
    ("ScorchArtBreach", "scorch_decal_1", 10.4, 0.0, 2.8, "down", 4.5),
    ("SootArtProd", "soot_plume_wall_decal_1", -16.8, 3.0, -8.8, "-x", 3.6),
    ("GraffitiArt1", "graffiti_warning_1", 28.6, 2.23, -26.0, "-z", 2.0),
    ("GraffitiArt2", "graffiti_warning_2", 43.9, 2.0, -4.5, "+x", 2.2),
    ("GraffitiArt3", "graffiti_warning_3", -4.5, 2.25, -26.44, "+z", 2.4),
]

# ---------------------------------------------------------------------------
# Original scrawled wall warnings (never anything from Call of Duty!).
# Rendered cleanly via shaded Label3D using repo BarlowCondensed-ExtraBold font.
# Format: (name, text, x, y, z, yaw_deg, tilt_deg, pixel_size, color_rgba)
# Note: Label3D text faces its local +Z axis.
# ---------------------------------------------------------------------------
WARNINGS = [
    ("WarnPower", "POWER OUT WEST ->", 13.8, 2.1, -25.96, 0.0, 1.8, 0.0046, (0.74, 0.68, 0.58, 0.86)),
    ("WarnFires", "KEEP THE FIRES LIT", -16.76, 2.15, 5.2, 90.0, -2.0, 0.0050, (0.72, 0.11, 0.09, 0.92)),
]


def _fmt(v: float) -> str:
    if abs(v) < 5e-7:
        v = 0.0
    s = f"{v:.6f}".rstrip("0").rstrip(".")
    return s if s not in ("-0", "") else "0"


def _euler_transform(x: float, y: float, z: float, rx_deg: float, ry_deg: float, rz_deg: float, sc: float = 1.0) -> str:
    """Build a Godot Transform3D from XYZ Euler angles (degrees) and uniform scale."""
    rx, ry, rz = math.radians(rx_deg), math.radians(ry_deg), math.radians(rz_deg)
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    # R = Ry * Rx * Rz (Godot YXZ order)
    r00 = (cy * cz + sy * sx * sz) * sc
    r01 = (-cy * sz + sy * sx * cz) * sc
    r02 = (sy * cx) * sc
    r10 = (cx * sz) * sc
    r11 = (cx * cz) * sc
    r12 = (-sx) * sc
    r20 = (-sy * cz + cy * sx * sz) * sc
    r21 = (sy * sz + cy * sx * cz) * sc
    r22 = (cy * cx) * sc
    vals = [r00, r01, r02, r10, r11, r12, r20, r21, r22, x, y, z]
    return "Transform3D(" + ", ".join(_fmt(v) for v in vals) + ")"


# Transform3D serializes basis rows. Local +X is screen right, +Z is
# down, and -Y projects into the wall.
_WALL_DECAL_BASES = {
    "-z": (1, 0, 0, 0, 0, -1, 0, 1, 0),
    "+z": (-1, 0, 0, 0, 0, -1, 0, -1, 0),
    "+x": (0, -1, 0, 0, 0, -1, 1, 0, 0),
    "-x": (0, 1, 0, 0, 0, -1, -1, 0, 0),
}


def _decal_basis(facing: str, yaw_deg: float) -> tuple[float, ...]:
    """Basis rows for a Godot Decal (projects down local -Y) with optional in-plane twist."""
    a = math.radians(yaw_deg)
    c, s = math.cos(a), math.sin(a)
    if facing == "down":
        return (c, 0.0, s, 0.0, 1.0, 0.0, -s, 0.0, c)
    if facing == "-z":
        return (c, -s, 0.0, 0.0, 0.0, -1.0, s, c, 0.0)
    if facing == "+z":
        return (-c, -s, 0.0, 0.0, 0.0, 1.0, -s, c, 0.0)
    if facing == "+x":
        return (0.0, -1.0, 0.0, c, 0.0, -s, s, 0.0, c)
    if facing == "-x":
        return (0.0, 1.0, 0.0, -c, 0.0, s, s, 0.0, c)
    raise ValueError(f"unknown decal facing: {facing}")


def emit(b, root: str, art_decal_id: str, report: list[str]) -> None:
    """Append apocalyptic atmosphere, fires, baked fire lights, props, decals, and warnings."""
    apoc = f"{root}/Apocalypse"
    apoc_script = b.ext("Script", "res://scripts/warehouse_apocalypse.gd")
    b.node("Apocalypse", root, "Node3D", props=[f'script = ExtResource("{apoc_script}")'])

    # --- Fires (live flames, smoke, embers, High-only heat haze, strict OmniLights) ---
    fire_script = b.ext("Script", "res://scripts/warehouse_fire.gd")
    b.node("Fires", apoc, "Node3D")
    baked_script = b.ext("Script", "res://scripts/baked_lights.gd")
    b.node("BakedFireLights", root, "Node3D", props=[f'script = ExtResource("{baked_script}")'])
    live_lights = 0
    baked_lights = 0
    for name, kind, x, y, z, use_light, escale, keep_low, b_energy, b_range in FIRES:
        props = [
            f"transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, {_fmt(x)}, {_fmt(y)}, {_fmt(z)})",
            f'script = ExtResource("{fire_script}")',
            f'kind = "{kind}"',
            f"use_light = {'true' if use_light else 'false'}",
            f"light_energy_scale = {_fmt(escale)}",
            f"keep_light_on_low = {'true' if keep_low else 'false'}",
        ]
        b.node(name, f"{apoc}/Fires", "Node3D", props=props)
        if use_light:
            live_lights += 1
        if b_energy > 0.0:
            baked_lights += 1
            # A roof fire's glow comes in under the deck's torn edge.
            glow_y = 8.6 if kind == "roof_breach" else y + 0.75
            b.node(
                f"Baked{name}",
                f"{root}/BakedFireLights",
                "OmniLight3D",
                props=[
                    f"transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, {_fmt(x)}, {_fmt(glow_y)}, {_fmt(z)})",
                    "light_color = Color(1, 0.44, 0.14, 1)",
                    f"light_energy = {_fmt(b_energy)}",
                    "light_indirect_energy = 1.6",
                    # A fire with a live light bakes only its bounce (the live
                    # light draws its glow); one without bakes its glow too,
                    # with the shadows, for nothing at runtime.
                    f"light_bake_mode = {2 if use_light else 1}",
                    f"shadow_enabled = {'false' if use_light else 'true'}",
                    f"omni_range = {_fmt(b_range)}",
                    "omni_attenuation = 1.35",
                ],
            )

    # --- The breach's plume: the stockpile's smoke pouring out of the roof ---
    fx = b.ext("Script", "res://scripts/warehouse_fx.gd")
    b.node("BreachPlume", apoc, "Node3D", props=[
        "transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 13.5, 9.2, 3.5)",
        f'script = ExtResource("{fx}")',
        'kind = "plume"',
    ])

    # --- Props (collapsed roof, charred beams, burnt pallets/crates, ash, shelving, barrels, bodies) ---
    b.node("Props", apoc, "Node3D")
    for name, path, x, y, z, rx, ry, rz, sc in PROPS:
        ext = b.ext("PackedScene", path)
        b.node(
            name,
            f"{apoc}/Props",
            instance=ext,
            props=[f"transform = {_euler_transform(x, y, z, rx, ry, rz, sc)}"],
        )

    # --- Direct decals (scorch, soot, blood pools, blood smears/drag trails) ---
    b.node("Decals", apoc, "Node3D")
    for name, alb, nrm, orm, x, y, z, facing, sx, sz, yaw, mod in DIRECT_DECALS:
        basis = _WALL_DECAL_BASES[facing] if alb == SOOT_PLUME else _decal_basis(facing, yaw)
        tf = "Transform3D(" + ", ".join(_fmt(v) for v in (*basis, x, y, z)) + ")"
        props = [
            f"transform = {tf}",
            f"size = Vector3({_fmt(sx)}, 0.42, {_fmt(sz)})",
            f'texture_albedo = ExtResource("{b.ext("Texture2D", alb)}")',
            f"modulate = Color({_fmt(mod[0])}, {_fmt(mod[1])}, {_fmt(mod[2])}, {_fmt(mod[3])})",
            # Fade out on faces turned away from the projection, so a decal
            # never smears along a perpendicular wall, box side or step.
            "normal_fade = 0.5",
            "distance_fade_enabled = true",
            "distance_fade_begin = 18.0",
            "distance_fade_length = 6.0",
        ]
        # Skip normal/ORM fetches on matte soot/blood decals to keep Forward+ clustered
        # decal evaluation cheap on Medium.
        b.node(name, f"{apoc}/Decals", "Decal", props=props)

    # --- Optional art decal hooks (activate automatically once ChatGPT PNGs land) ---
    for name, art, x, y, z, facing, size in OPTIONAL_ART_DECALS:
        basis = _decal_basis(facing, 0.0) if facing == "down" else _WALL_DECAL_BASES[facing]
        height = size * 0.5 if art.startswith("graffiti_") else size
        tf = "Transform3D(" + ", ".join(_fmt(v) for v in (*basis, x, y, z)) + ")"
        b.node(
            name,
            f"{apoc}/Decals",
            "Decal",
            props=[
                f"transform = {tf}",
                "visible = false",
                f"size = Vector3({_fmt(size)}, 0.45, {_fmt(height)})",
                "normal_fade = 0.5",
                "distance_fade_enabled = true",
                "distance_fade_begin = 26.0",
                "distance_fade_length = 6.0",
                f'script = ExtResource("{art_decal_id}")',
                f'art = "{art}"',
            ],
        )

    # --- Original scrawled warnings (Label3D with repo BarlowCondensed font) ---
    font_id = b.ext("FontFile", "res://assets/fonts/BarlowCondensed-ExtraBold.ttf")
    b.node("Warnings", apoc, "Node3D")
    for name, text, x, y, z, yaw, tilt, psize, col in WARNINGS:
        b.node(
            name,
            f"{apoc}/Warnings",
            "Label3D",
            props=[
                f"transform = {_euler_transform(x, y, z, 0.0, yaw, tilt, 1.0)}",
                f"pixel_size = {_fmt(psize)}",
                "shaded = true",
                "double_sided = false",
                "no_depth_test = false",
                f"modulate = Color({_fmt(col[0])}, {_fmt(col[1])}, {_fmt(col[2])}, {_fmt(col[3])})",
                "outline_modulate = Color(0.05, 0.01, 0.01, 0.75)",
                "outline_size = 6",
                f'text = "{text}"',
                f'font = ExtResource("{font_id}")',
                "font_size = 64",
            ],
        )

    report.append(
        f"apocalypse: {len(FIRES)} fires ({live_lights} live OmniLights, {baked_lights} baked fire lights), "
        f"{len(PROPS)} props, {len(DIRECT_DECALS)} active decals (+{len(OPTIONAL_ART_DECALS)} optional art hooks), "
        f"{len(WARNINGS)} scrawled warnings"
    )
