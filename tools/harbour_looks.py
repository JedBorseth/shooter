"""The harbour texture sets and surface looks (Breakwater), as plain data.

tools/build_harbour_materials.py downloads the sets from Poly Haven (CC0),
repacks them into godot/assets/textures/harbour/<set>/, and writes one
ShaderMaterial per look to godot/materials/harbour/<look>.tres. No
dependencies, so Blender's Python can import it.

Colours are linear albedo (0.05 dark asphalt to 0.75 fresh white paint).
"""

from __future__ import annotations

# Texture sets: name -> options.
#   asset     Poly Haven asset id.
#   size      Metres per repeat: the scan's real size (Poly Haven's
#             `dimensions`), unless `scale_note` says why it differs.
#   mean      Mean linear albedo the colour map is balanced to. Sets that serve
#             several colours keep a neutral mean and take the looks' tint.
#   chroma    How much of the scan's own colour variation is kept (0 = grey).
#   contrast  Exponent on the brightness around the mean (1 = as scanned).
#   flatten   How much of the broad light and dark patches is removed, so a
#             big wall does not show the repeat (0 to 1).
#   even      How far local contrast (colour and relief) is evened out, so
#             damage gathered in one spot does not show the repeat (0 to 1).
#   unstripe  Take a corrugated scan's waves out, for flat sheet of the same metal.
#   rough     Mean roughness; the scan's variation is kept around it.
#   rough_contrast  Scales that variation (default 1).
#   metal     Mean metalness; 0 for paint, stone and wood.
#   px        Edge length of the colour and normal maps (ORM is at most 1024).
#   rotate    Turn the maps a quarter, for roofs that fall along x.
#   align     (axis, count): the scan has this many courses (axis 0) or ribs
#             (axis 1); roll it so they line up with other sets of that spacing.
#   repeat    Lay the scan out this many times each way before the joints go
#             in, so cells differ over a bigger area.
#   boards    Rebuild the image from `across` times its boards, shuffled and slid
#             along their length: {boards in the scan, across, axis}.
#   relief_of Another set of the same scan: only a colour map is made, and the
#             looks take that set's normal and ORM maps.
#   colour_from  Another asset's colour, shaded by this scan's own brightness.
#   joints    Bake a grid of joints into every map:
#             cell (w, h) in metres, width and depth in metres (a negative
#             depth stands proud), bevel in metres, shade (albedo multiplier in
#             the joint), tone (brightness spread between cells), bond (offset
#             of every second row, as a fraction of a cell).
SETS: dict[str, dict] = {
    # Walls
    "brick_red": {"asset": "red_bricks_04", "size": 3.15,
                  "scale_note": "42 courses of 75 mm; the scan's 2.5 m would make them 60 mm", "align": (0, 42),
                  "mean": (0.088, 0.054, 0.046), "chroma": 0.32,
                  "contrast": 0.75, "even": 0.8, "flatten": 0.95, "rough": 0.86, "px": 2048},
    "brick_dark": {"asset": "brick_wall_10", "size": 1.65, "align": (0, 22),
                   "scale_note": "22 courses of 75 mm; the scan's 1.9 m would make them 86 mm",
                   "mean": (0.058, 0.044, 0.040), "chroma": 0.45, "contrast": 0.7, "flatten": 0.9, "even": 0.5,
                   "rough": 0.84, "px": 1024},
    "brick_limewash": {"asset": "red_bricks_04", "size": 3.15, "align": (0, 42), "relief_of": "brick_red",
                       "mean": (0.300, 0.295, 0.268), "chroma": 0.05, "contrast": 0.28, "flatten": 0.95, "even": 0.6,
                       "px": 2048},
    "render_stained": {"asset": "worn_mossy_plasterwall", "size": 1.8, "mean": (0.165, 0.163, 0.142), "chroma": 0.45,
                       "contrast": 0.9, "flatten": 0.5, "even": 0.4, "rough": 0.9, "px": 1024},
    "render": {"asset": "painted_plaster_wall", "size": 2.0, "mean": (0.300, 0.298, 0.280), "chroma": 0.5,
               "contrast": 2.2, "flatten": 0.3, "rough": 0.88, "px": 2048},
    "blockwork": {"asset": "gravel_concrete", "size": 3.6, "scale_note": "sixteen 225 mm courses per repeat", "repeat": 2,
                  "mean": (0.31, 0.31, 0.292), "chroma": 0.25, "contrast": 0.55, "flatten": 0.7, "rough": 0.62,
                  "px": 2048,
                  "joints": {"cell": (0.45, 0.225), "width": 0.010, "depth": 0.004, "bevel": 0.004,
                             "shade": 0.78, "tone": 0.035, "bond": 0.5}},
    "blockwork_bare": {"asset": "gravel_concrete", "size": 3.6, "repeat": 2, "relief_of": "blockwork",
                       "mean": (0.130, 0.128, 0.122), "chroma": 0.5, "contrast": 1.0, "flatten": 0.5, "px": 1024,
                       "joints": {"cell": (0.45, 0.225), "width": 0.010, "depth": 0.004, "bevel": 0.004,
                                  "shade": 1.15, "tone": 0.09, "bond": 0.5}},
    "concrete_cast": {"asset": "concrete_wall_008", "size": 2.71, "mean": (0.135, 0.134, 0.128), "chroma": 0.5,
                      "contrast": 1.4, "flatten": 0.2, "rough": 0.84, "px": 2048},
    "concrete_stained": {"asset": "concrete_wall_006", "size": 2.0, "mean": (0.080, 0.075, 0.067), "chroma": 0.45,
                         "contrast": 1.0, "flatten": 0.6, "even": 0.4, "rough": 0.88, "px": 1024},
    "box_profile": {"asset": "box_profile_metal_sheet", "size": 2.0, "mean": (0.5, 0.5, 0.5), "chroma": 0.0,
                    "contrast": 0.8, "flatten": 0.5, "rough": 0.62, "rough_contrast": 0.6, "metal": 0.0, "px": 2048},
    "box_profile_rust": {"asset": "box_profile_metal_sheet", "size": 2.0, "relief_of": "box_profile",
                         "colour_from": "rust_coarse_01", "mean": (0.070, 0.036, 0.023), "chroma": 0.8,
                         "contrast": 1.0, "flatten": 0.5, "px": 1024},
    "corrugated_rust": {"asset": "rusty_corrugated_iron", "size": 4.636, "align": (1, 61),
                        "scale_note": "76 mm corrugations; the scan's 2 m would make them 33 mm",
                        "mean": (0.074, 0.041, 0.030), "chroma": 0.25, "contrast": 0.5, "even": 0.6, "flatten": 0.7,
                        "rough": 0.85, "metal": 0.0, "px": 2048},
    # Ground
    "quay": {"asset": "concrete_floor_damaged_01", "size": 5.0, "mean": (0.118, 0.118, 0.112), "chroma": 0.4,
             "contrast": 0.6, "even": 0.4, "flatten": 0.6, "rough": 0.86, "px": 2048,
             "joints": {"cell": (2.5, 2.5), "width": 0.012, "depth": 0.006, "bevel": 0.006, "shade": 0.42,
                        "tone": 0.05, "bond": 0.0}},
    "concrete_cracked": {"asset": "cracked_concrete", "size": 2.5,
                         "scale_note": "one bay of the quay, so the joints of the two run on; the scan is 2 m",
                         "mean": (0.088, 0.086, 0.079), "chroma": 0.4, "contrast": 0.85, "flatten": 0.6,
                         "rough": 0.9, "px": 2048,
                         "joints": {"cell": (2.5, 2.5), "width": 0.012, "depth": 0.006, "bevel": 0.006,
                                    "shade": 0.42, "tone": 0.0, "bond": 0.0}},
    "asphalt": {"asset": "asphalt_04", "size": 4.04, "mean": (0.048, 0.048, 0.048), "chroma": 0.5,
                "contrast": 1.0, "flatten": 0.7, "rough": 0.9, "px": 2048},
    "asphalt_cracked": {"asset": "asphalt_02", "size": 3.0, "mean": (0.066, 0.066, 0.065), "chroma": 0.4,
                        "contrast": 0.9, "flatten": 0.7, "even": 0.3, "rough": 0.93, "px": 2048},
    "aggregate": {"asset": "gravel_stones", "size": 2.0, "mean": (0.062, 0.061, 0.058), "chroma": 0.7,
                  "contrast": 1.2, "flatten": 0.7, "rough": 0.92, "px": 1024},
    "soil_wet": {"asset": "brown_mud_03", "size": 2.2, "scale_note": "the scan's 1.3 m showed its few lumps over and over",
                 "mean": (0.030, 0.024, 0.019), "chroma": 0.7,
                 "contrast": 0.7, "flatten": 0.9, "even": 0.9, "rough": 0.62, "px": 2048},
    "rubble": {"asset": "concrete_debris", "size": 2.0, "mean": (0.120, 0.113, 0.102), "chroma": 0.8,
               "contrast": 1.1, "flatten": 0.6, "rough": 0.93, "px": 2048},
    "setts": {"asset": "cobblestone_square", "size": 1.7,
              "scale_note": "140 mm granite setts; the scan's nominal 1 m would make them 80 mm",
              "mean": (0.082, 0.082, 0.080), "chroma": 0.7, "contrast": 0.95, "even": 0.3, "flatten": 0.4, "rough": 0.78, "px": 2048},
    "gravel": {"asset": "gravel_ground_01", "size": 3.0, "mean": (0.100, 0.096, 0.086), "chroma": 0.45,
               "contrast": 0.95, "even": 0.5, "flatten": 0.75, "rough": 0.93, "px": 2048},
    "slipway": {"asset": "concrete_moss", "size": 3.0, "mean": (0.058, 0.060, 0.050), "chroma": 0.16,
                "contrast": 1.05, "even": 0.5, "flatten": 0.65, "rough": 0.42, "px": 1024},
    "granite": {"asset": "granite_tile_03", "size": 2.7,
                "scale_note": "900 mm kerb stones; the scan's 1.8 m has 600 mm slabs",
                "mean": (0.112, 0.112, 0.112), "chroma": 0.3, "contrast": 0.7, "flatten": 0.2, "rough": 0.8, "px": 1024},
    # Interior
    "floor_sealed": {"asset": "concrete_floor_worn_001", "size": 3.0, "mean": (0.115, 0.117, 0.114), "chroma": 0.6,
                     "contrast": 1.2, "flatten": 0.2, "rough": 0.48, "px": 2048},
    "floor_worn": {"asset": "concrete_floor_02", "size": 2.0, "mean": (0.085, 0.083, 0.076), "chroma": 0.4,
                   "contrast": 0.8, "flatten": 0.7, "even": 0.4, "rough": 0.85, "px": 1024},
    "vinyl": {"asset": "linoleum_brown", "size": 3.66, "scale_note": "305 mm tiles, twelve per repeat", "repeat": 2,
              "mean": (0.145, 0.150, 0.138), "chroma": 0.25, "contrast": 0.8, "flatten": 0.5, "rough": 0.42, "px": 2048,
              "joints": {"cell": (0.305, 0.305), "width": 0.0025, "depth": 0.0006, "bevel": 0.002, "shade": 0.55,
                         "tone": 0.07, "bond": 0.0}},
    "floorboards": {"asset": "old_wood_floor", "size": 3.0, "mean": (0.092, 0.069, 0.051), "chroma": 0.6,
                    "contrast": 0.7, "flatten": 0.7, "even": 0.8, "rough": 0.72, "px": 2048},
    "plaster_paint": {"asset": "plastered_wall_04", "size": 3.2, "mean": (0.42, 0.42, 0.42), "chroma": 0.3,
                      "contrast": 0.8, "flatten": 0.35, "rough": 0.68, "px": 1024},
    "ceiling": {"asset": "white_stucco", "size": 4.8, "scale_note": "600 mm ceiling tiles, eight per repeat", "repeat": 2,
                "mean": (0.68, 0.675, 0.65), "chroma": 0.5, "contrast": 1.2, "flatten": 0.3, "rough": 0.9, "px": 2048,
                "joints": {"cell": (0.6, 0.6), "width": 0.022, "depth": -0.004, "bevel": 0.004, "shade": 0.9,
                           "tone": 0.04, "bond": 0.0}},
    "tiles_white": {"asset": "plastered_wall_04", "size": 3.6,
                    "scale_note": "150 x 75 mm glazed tiles; the scan is only the staining",
                    "mean": (0.42, 0.415, 0.385), "chroma": 0.4, "contrast": 1.0, "flatten": 0.3, "rough": 0.2,
                    "px": 2048,
                    "joints": {"cell": (0.15, 0.075), "width": 0.003, "depth": 0.0012, "bevel": 0.003,
                               "shade": 0.5, "tone": 0.045, "bond": 0.5}},
    # Trim and roofs
    "steel_paint": {"asset": "green_metal_rust", "size": 1.6,
                    "scale_note": "a plain coat with no features to measure; larger, so its scratches repeat less",
                    "mean": (0.5, 0.5, 0.5), "chroma": 0.0,
                    "contrast": 0.4, "even": 0.7, "flatten": 0.5, "rough": 0.52, "metal": 0.0, "px": 1024},
    "steel_galv": {"asset": "corrugated_iron", "size": 1.12, "mean": (0.105, 0.120, 0.138), "chroma": 0.15,
                   "contrast": 0.7, "unstripe": True, "flatten": 0.8, "rough": 0.5, "metal": 0.45, "px": 1024},
    "rust": {"asset": "rust_coarse_01", "size": 2.2, "mean": (0.066, 0.033, 0.021), "chroma": 0.7,
             "contrast": 1.1, "even": 0.7, "flatten": 0.85, "rough": 0.9, "metal": 0.0, "px": 1024},
    "timber_grey": {"asset": "wood_planks_grey", "size": 2.0, "boards": {"boards": 5, "across": 2, "axis": 1},
                    "scale_note": "200 mm boards; ten per repeat, shuffled",
                    "mean": (0.083, 0.081, 0.077), "chroma": 0.7, "contrast": 0.9, "even": 0.3, "flatten": 0.85, "rough": 0.88,
                    "px": 2048},
    "timber_blue": {"asset": "blue_painted_planks", "size": 2.0, "boards": {"boards": 6, "across": 2, "axis": 0},
                    "scale_note": "165 mm boards, twelve per repeat, shuffled", "mean": (0.048, 0.072, 0.093), "chroma": 0.8,
                    "contrast": 0.85, "flatten": 0.3, "rough": 0.7, "px": 2048},
    "roof_sheet": {"asset": "corrugated_iron_03", "size": 4.636, "align": (1, 61),
                   "scale_note": "76 mm corrugations; the scan's 2 m would make them 33 mm",
                   "mean": (0.088, 0.093, 0.095), "chroma": 0.7, "contrast": 1.1, "flatten": 0.2, "rough": 0.68,
                   "metal": 0.0, "px": 2048},
    "roof_slate": {"asset": "grey_roof_tiles_02", "size": 2.0,
                   "scale_note": "180 mm slate gauge; the scan's 1.5 m would make it 136 mm",
                   "mean": (0.070, 0.073, 0.078), "chroma": 0.8, "contrast": 0.85, "flatten": 0.4, "rough": 0.68,
                   "px": 2048},
    "roof_felt": {"asset": "tarred_gravel", "size": 2.2, "mean": (0.043, 0.043, 0.043), "chroma": 0.5,
                  "contrast": 0.8, "flatten": 0.5, "rough": 0.93, "px": 1024},
    "sandstone": {"asset": "sandstone_blocks_04", "size": 3.0, "mean": (0.150, 0.132, 0.106), "chroma": 0.55,
                  "contrast": 1.1, "even": 0.6, "flatten": 0.8, "rough": 0.9, "px": 1024},
    # Bedrock: the scans are brown; the coast here is cool grey granite.
    "rock": {"asset": "rock_face_03", "size": 2.7, "mean": (0.057, 0.063, 0.071), "chroma": 0.12, "contrast": 1.0,
             "flatten": 0.7, "even": 0.4, "rough": 0.84, "px": 2048},
    "rock_lichen": {"asset": "mossy_rock", "size": 3.0, "mean": (0.064, 0.071, 0.067), "chroma": 0.3, "contrast": 0.9,
                    "flatten": 0.6, "even": 0.4, "rough": 0.9, "px": 2048},
    "rock_broken": {"asset": "gray_rocks", "size": 1.8, "mean": (0.062, 0.067, 0.073), "chroma": 0.1, "contrast": 0.95,
                    "flatten": 0.7, "even": 0.4, "rough": 0.9, "px": 2048},
}
# The same roofs turned a quarter: the shader lays a roof's texture out along
# world x and z, so ribs and courses only follow a slope that falls along z.
for _name in ("roof_sheet", "roof_slate", "corrugated_rust"):
    SETS[f"{_name}_x"] = {**SETS[_name], "rotate": True, "px": 1024}

# The Poly Haven revision of each asset (`files_hash` in its /info entry). The
# tool stops when a source has changed, so a rebuild gives the same textures.
PINS: dict[str, str] = {
    "asphalt_02": "2839a331f389f6ad1e30a78f24db58369d92f742",
    "asphalt_04": "26e1e0e364666ffa6d5c90795fb911eefa08ea57",
    "blue_painted_planks": "fccf84d698f324f14855fa76ffe42707316a4ef2",
    "box_profile_metal_sheet": "f57400cd2f30b0b2ed4a54c1fd645fe835eb60f2",
    "brick_wall_10": "77ea84f0866a0135635f05756b83588206e4082c",
    "brown_mud_03": "37e114425efff8997b4046a3d77a1477e0375b14",
    "cobblestone_square": "74c13bc8bb403beac42187ed50abc2435162c2f6",
    "concrete_debris": "5d84bb0ab4e9ed647dbcbb1d12a44a8db6ca32e2",
    "concrete_floor_02": "b047f5c1c115638de280913cdfb646c35048e503",
    "concrete_floor_damaged_01": "d42173ff173e53a23dd46d6b5235761ae39981ed",
    "concrete_floor_worn_001": "e3d93fd423c3db5bbc000a930cc8b9d770187ce4",
    "concrete_moss": "06e150cbaace0460740cf8a174c2133fddb509f8",
    "concrete_wall_006": "a385d018de460aaa340cf2dff49b1651c69273b8",
    "concrete_wall_008": "d77307121f21d7ce51b194dcc7456117afe03dd4",
    "corrugated_iron": "32412884f4522418b4598d9631610b2331e8ca58",
    "corrugated_iron_03": "a4cea9517f13893e33d55a868f722ccc189f2b19",
    "cracked_concrete": "208c5ab7dd2547d92418ebf73cca1efed0e4a338",
    "gray_rocks": "85e11fb6423b057327317b25bd4cc631d3d6d292",
    "granite_tile_03": "08d41e4cbee63de142b19caa392247f0e441baa3",
    "gravel_concrete": "b29a9c8ae6f9b70d7ee7d774c1952ca11cf63c5b",
    "gravel_ground_01": "1172e523db8f69e48d18c399dd8d9eac9be73c17",
    "gravel_stones": "ae0f7dde221a2d90d24f41188912bef9ca21e8bd",
    "green_metal_rust": "fd6cc162a0eb0eb8e0e2fb4d7f1b977dda4626b3",
    "grey_roof_tiles_02": "0d58629280076ff11838d7a458bcb24f2c105590",
    "linoleum_brown": "d597a7e2c52e7bf11f849a60367e355fc9bb354a",
    "mossy_rock": "75980c1e8b690dab1cad640407c18eac16307869",
    "old_wood_floor": "fd59ad577af8185aa6702142c57265b3bfff8aa4",
    "painted_plaster_wall": "77e9d68a3359a2815a60a62fd3f0eba0f2f41994",
    "plastered_wall_04": "6d3a95313563598622a45bdfe02137a3e590cc30",
    "red_bricks_04": "d014230a431d9cd4cb59000dc50e6da35144054c",
    "rock_face_03": "d48f9ea2b7ecd038fa76a01c54309b8aa1e80d1e",
    "rust_coarse_01": "c20faac0db66a29d5b52f5c45a4ca333e5d6471d",
    "rusty_corrugated_iron": "97bc0d11ea7e5d919b47f2c287639afd5332ce69",
    "sandstone_blocks_04": "9f7a07ce2305d23e0773f9fd18b66e2a9c1279db",
    "tarred_gravel": "f8fbbd04eceae75ea479312c8d8eb7ba84d72202",
    "white_stucco": "6130f832c1ced67099984a28a99031483624ce44",
    "wood_planks_grey": "957dc541af3903b0c3f586ddf67fc3899bed42f5",
    "worn_mossy_plasterwall": "5c1c8f3f56a7a815a748a452761d0fe377faadd6",
}

# How the second layer of a two-layer look shows (world_blend.gdshader's
# `blend_` uniforms, in world.gdshaderinc) unless the look says otherwise.
BLEND: dict[str, float] = {
    "amount": 0.3, "scale": 1.5, "stretch": 1.0, "ragged": 0.7, "relief": -0.2, "soft": 0.05, "edge": 0.2,
    "low": 0.0, "low_height": 1.2, "top": 0.0, "top_height": 6.0, "top_reach": 2.0,
}

# Surface looks: name -> parameters for shaders/world.gdshader.
#   set, tint (linear multiplier), size (default: the set's), normal, rough
#   (multiplier), specular, grime, variation, anti_tile, detail (world.gdshaderinc).
#   b         A second layer that shows through in patches: its set, tint, normal,
#             rough, vertex_tint (0 when the building's vertex colour is only on
#             the coat above it), and any of BLEND. It takes anti_tile's place.
LOOKS: dict[str, dict] = {
    # Walls
    "brick_warehouse": {"set": "brick_red", "tint": (1.35, 0.96, 0.80), "variation": 0.22, "detail": 0.45,
                        "b": {"set": "brick_dark", "amount": 0.3, "scale": 1.6, "ragged": 0.9, "soft": 0.25,
                              "edge": 0.0, "relief": 0.15, "low": 0.35, "top": 0.4}},
    "brick_painted": {"set": "brick_limewash", "normal": 0.8, "rough": 0.85, "variation": 0.14, "grime": 0.45,
                      "detail": 0.3,
                      "b": {"set": "brick_red", "amount": 0.16, "scale": 1.0, "ragged": 1.1, "soft": 0.03,
                            "edge": 0.35, "relief": 0.5, "vertex_tint": 0.0, "low": 0.45, "top": 0.2}},
    "render_white": {"set": "render", "normal": 0.6, "variation": 0.16, "grime": 0.5, "detail": 0.5,
                     "b": {"set": "render_stained", "tint": (1.25, 1.24, 1.2), "normal": 0.7, "amount": 0.2,
                           "scale": 1.8, "ragged": 1.0, "soft": 0.5, "edge": 0.0, "low": 0.55, "top": 0.5}},
    "blockwork_painted": {"set": "blockwork", "normal": 0.8, "variation": 0.08, "grime": 0.3, "detail": 0.35,
                          "b": {"set": "blockwork_bare", "normal": 0.9, "rough": 1.35, "amount": 0.03, "scale": 0.7,
                                "ragged": 1.1, "soft": 0.03, "edge": 0.25, "vertex_tint": 0.0, "low": 0.45}},
    "concrete_wall": {"set": "concrete_cast", "variation": 0.2, "grime": 0.45, "detail": 0.7,
                      "b": {"set": "concrete_stained", "tint": (1.15, 1.17, 1.2), "amount": 0.24, "scale": 1.6, "ragged": 0.9, "soft": 0.5,
                            "edge": 0.0, "low": 0.4, "top": 0.6}},
    **{f"cladding_{colour}": {"set": "box_profile", "tint": tint, "normal": 0.9, "variation": 0.16, "grime": 0.45,
                              "detail": 0.1,
                              "b": {"set": "box_profile_rust", "normal": 0.9, "rough": 1.4, "amount": 0.02,
                                    "scale": 0.55, "stretch": 3.5, "ragged": 1.3, "soft": 0.2, "edge": 0.1, "vertex_tint": 0.0,
                                    "tint": rust,
                                    "low": 0.5, "low_height": 0.8, "top": 0.2}}
       for colour, tint, rust in (("sage", (0.095, 0.185, 0.125), (1.0, 1.0, 1.0)),
                                  ("oxide", (0.235, 0.048, 0.030), (0.95, 0.70, 0.62)),
                            ("grey", (0.330, 0.345, 0.350), (1.0, 1.0, 1.0)))},
    "corrugated_rusty": {"set": "corrugated_rust", "variation": 0.2, "detail": 0.2,
                         "b": {"set": "roof_sheet", "tint": (0.86, 0.68, 0.55), "amount": 0.2, "scale": 0.8, "stretch": 2.5, "ragged": 1.2, "soft": 0.45,
                               "edge": 0.0}},
    # Ground
    "quay_concrete": {"set": "quay", "tint": (1.08, 1.0, 0.86), "variation": 0.18, "grime": 0.0, "detail": 0.9,
                      "b": {"set": "concrete_cracked", "amount": 0.27, "scale": 2.4, "ragged": 0.8, "soft": 0.06,
                            "edge": 0.15}},
    "asphalt_worn": {"set": "asphalt", "variation": 0.2, "grime": 0.0, "detail": 0.9,
                     "b": {"set": "asphalt_cracked", "amount": 0.38, "scale": 2.6, "ragged": 0.8, "soft": 0.08,
                           "edge": 0.1}},
    "setts": {"set": "setts", "variation": 0.2, "grime": 0.0, "detail": 0.4,
              "b": {"set": "asphalt", "amount": 0.2, "scale": 2.6, "ragged": 0.6, "relief": -0.35, "soft": 0.05,
                    "edge": 0.2}},
    "gravel_yard": {"set": "gravel", "variation": 0.2, "grime": 0.0, "detail": 0.5,
                    "b": {"set": "soil_wet", "tint": (1.7, 1.7, 1.7), "amount": 0.27, "scale": 2.0, "ragged": 0.9,
                          "relief": -0.3, "soft": 0.3, "edge": 0.0}},
    "slipway_concrete": {"set": "slipway", "tint": (0.60, 0.545, 0.46), "variation": 0.22, "grime": 0.0, "detail": 0.6,
                         "b": {"set": "floor_worn", "rough": 0.55, "amount": 0.45, "scale": 1.8, "ragged": 1.0,
                               "relief": 0.3, "soft": 0.12, "edge": 0.0}},
    "kerb_stone": {"set": "granite", "tint": (1.06, 1.0, 0.9), "variation": 0.12, "grime": 0.2, "detail": 0.5},
    # Craters and broken ground
    "crater_soil": {"set": "soil_wet", "variation": 0.2, "grime": 0.0, "detail": 0.5,
                    "b": {"set": "rubble", "tint": (0.42, 0.38, 0.34), "amount": 0.46, "scale": 0.5, "ragged": 1.5,
                          "relief": 0.3, "soft": 0.12, "edge": 0.2}},
    "crater_rubble": {"set": "rubble", "variation": 0.2, "grime": 0.0, "detail": 0.5,
                      "b": {"set": "soil_wet", "tint": (1.5, 1.5, 1.5), "amount": 0.32, "scale": 0.7, "ragged": 1.2, "relief": -0.4,
                            "soft": 0.35, "edge": 0.05}},
    "asphalt_broken": {"set": "asphalt_cracked", "variation": 0.2, "grime": 0.0, "detail": 0.8,
                       "b": {"set": "aggregate", "amount": 0.45, "scale": 0.9, "ragged": 1.2, "relief": -0.3,
                             "soft": 0.04, "edge": 0.4}},
    "concrete_cracked": {"set": "concrete_cracked", "variation": 0.2, "grime": 0.0, "detail": 0.9,
                         "b": {"set": "rubble", "tint": (0.8, 0.8, 0.8), "amount": 0.22, "scale": 0.9, "ragged": 1.2,
                               "relief": -0.4, "soft": 0.05, "edge": 0.35}},
    # Bedrock and boulders: dry with lichen, wet with algae towards the ground, and
    # the loose stone between them (props to match: tag `rock` in the catalog).
    "rock_shore": {"set": "rock", "tint": (1.12, 1.0, 0.84), "variation": 0.22, "grime": 0.0, "detail": 0.8,
                   "b": {"set": "rock_lichen", "amount": 0.34, "scale": 1.4, "ragged": 1.1, "relief": 0.15,
                         "soft": 0.22, "edge": 0.0}},
    "rock_wet": {"set": "rock", "tint": (0.55, 0.56, 0.57), "rough": 0.52, "variation": 0.2, "grime": 0.0,
                 "detail": 0.5,
                 "b": {"set": "rock_lichen", "tint": (0.38, 0.45, 0.25), "rough": 0.6, "amount": 0.22, "scale": 1.1,
                       "ragged": 1.2, "relief": -0.1, "soft": 0.25, "edge": 0.0, "low": 0.55, "low_height": 1.4}},
    "rock_rubble": {"set": "rock_broken", "tint": (1.15, 0.98, 0.78), "variation": 0.2, "grime": 0.0, "detail": 0.5,
                    "b": {"set": "rubble", "tint": (0.95, 0.82, 0.66), "amount": 0.42, "scale": 0.9, "ragged": 1.2,
                          "relief": -0.3, "soft": 0.12, "edge": 0.15}},
    # Interior
    "floor_concrete_sealed": {"set": "floor_sealed", "variation": 0.12, "grime": 0.0, "detail": 0.2,
                              "b": {"set": "floor_worn", "amount": 0.24, "scale": 1.6, "ragged": 1.1, "soft": 0.05,
                                    "edge": 0.1}},
    "floor_vinyl": {"set": "vinyl", "variation": 0.1, "grime": 0.0, "detail": 0.0},
    "floor_timber": {"set": "floorboards", "variation": 0.16, "grime": 0.0, "detail": 0.3},
    "plaster_painted_light": {"set": "plaster_paint", "tint": (0.98, 0.96, 0.89), "normal": 0.5, "variation": 0.07,
                              "grime": 0.2, "detail": 0.25,
                              "b": {"set": "render", "tint": (1.0, 0.95, 0.85), "normal": 0.6, "rough": 1.0,
                                    "amount": 0.2, "scale": 1.5, "ragged": 0.9, "soft": 0.2, "edge": 0.0,
                                    "low": 0.2}},
    "plaster_dado": {"set": "plaster_paint", "tint": (0.32, 0.375, 0.305), "normal": 0.5, "rough": 0.75,
                     "variation": 0.08, "grime": 0.3, "detail": 0.15,
                     "b": {"set": "render", "tint": (0.68, 0.66, 0.60), "normal": 0.6, "amount": 0.07, "scale": 0.7,
                           "ragged": 1.3, "soft": 0.03, "edge": 0.25, "vertex_tint": 0.0, "low": 0.35,
                           "low_height": 0.6}},
    "ceiling_panel": {"set": "ceiling", "normal": 0.5, "variation": 0.06, "grime": 0.0, "detail": 0.3},
    "tiles_white": {"set": "tiles_white", "normal": 0.7, "variation": 0.07, "grime": 0.35, "detail": 0.0},
    # Trim, metal, timber, roofs
    **{f"steel_painted{colour}": {"set": "steel_paint", "tint": tint, "normal": 0.6, "variation": 0.12,
                                   "grime": 0.3, "detail": 0.1,
                                   "b": {"set": "rust", "tint": (2.7, 2.35, 2.0), "amount": 0.02, "scale": 0.35, "ragged": 1.5,
                                         "relief": 0.6, "soft": 0.08, "edge": 0.15, "vertex_tint": 0.0, "low": 0.35,
                                         "low_height": 0.5}}
       for colour, tint in (("_dark", (0.085, 0.092, 0.100)), ("_yellow", (0.29, 0.172, 0.045)),
                            # White: tools/harbour/tints.py colours it per piece, in the vertex colour.
                            ("", (1.0, 1.0, 1.0)))},
    # Zinc with its dull, chalky bloom: the patches are what tells it from paint.
    "steel_galv": {"set": "steel_galv", "normal": 0.0, "variation": 0.2, "grime": 0.3, "detail": 0.0,
                   "b": {"set": "steel_galv", "tint": (1.20, 1.18, 1.14), "normal": 0.0, "rough": 1.25, "amount": 0.45,
                         "scale": 0.4, "stretch": 1.5, "ragged": 1.4, "relief": 0.0, "soft": 0.5, "edge": 0.0,
                         "low": 0.3, "low_height": 0.6}},
    "rust_heavy": {"set": "rust", "variation": 0.2, "grime": 0.2, "detail": 0.6,
                   "b": {"set": "concrete_stained", "tint": (0.62, 0.40, 0.30), "amount": 0.4, "scale": 0.7,
                         "ragged": 1.2, "soft": 0.2, "edge": 0.0}},
    "timber_weathered": {"set": "timber_grey", "tint": (1.18, 1.0, 0.8), "variation": 0.2, "grime": 0.3, "detail": 0.3},
    "timber_painted_blue": {"set": "timber_blue", "variation": 0.16, "grime": 0.35, "detail": 0.3},
    **{f"roof_sheet{turned}": {"set": f"roof_sheet{turned}", "variation": 0.18, "grime": 0.0, "detail": 0.1,
                               "b": {"set": f"corrugated_rust{turned}", "amount": 0.16, "scale": 1.6, "ragged": 1.3,
                                     "soft": 0.4, "edge": 0.0}} for turned in ("", "_x")},
    **{f"roof_slate{turned}": {"set": f"roof_slate{turned}", "variation": 0.2, "grime": 0.0, "detail": 0.2}
       for turned in ("", "_x")},
    "roof_felt": {"set": "roof_felt", "variation": 0.2, "grime": 0.0, "detail": 0.7,
                  "b": {"set": "aggregate", "tint": (0.85, 0.85, 0.85), "amount": 0.3, "scale": 1.8, "ragged": 1.0,
                        "soft": 0.2, "edge": 0.0}},
    "sandstone_trim": {"set": "sandstone", "normal": 0.7, "variation": 0.16, "grime": 0.35, "detail": 0.5},
}
