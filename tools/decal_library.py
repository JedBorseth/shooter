"""Source, footprint and tags for each decal in the texture library."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Decal:
    asset: str | None
    size: tuple[float, float]
    tags: tuple[str, ...]
    grey: bool = False
    orm: bool = False
    # Atlas crop (left, top, right, bottom), in thousandths of the source image.
    crop: tuple[int, int, int, int] | None = None
    # Harbour decals (tools/harbour_decals.py): the final picture in pixels, the
    # CC0 scans it is cut from, and whether it has relief of its own. A stain has
    # none: a decal's normal replaces the wall's, so a flat one would iron out
    # the brick beneath it.
    px: tuple[int, int] | None = None
    scans: tuple[str, ...] = ()
    normal: bool = True

    @property
    def maps(self) -> tuple[str, ...]:
        return ("albedo", *(("normal",) if self.normal else ()), *(("orm",) if self.orm else ()))


# Footprints are source measurements where available and placement estimates elsewhere.
LEGACY_DECALS = {
    "crosswalk": Decal("RoadLines020C", (4, 4), ("floor", "road", "marking"), grey=True),
    "lane_dashes": Decal("RoadLines028C", (4, 4), ("floor", "road", "marking"), grey=True),
    "edge_lines": Decal("RoadLines023C", (4, 4), ("floor", "road", "marking"), grey=True),
    "asphalt_damage": Decal("AsphaltDamage001", (1.2, 1.2), ("floor", "road", "damage", "crack")),
    "manhole": Decal("ManholeCover010", (1, 1), ("floor", "road", "manhole")),
    "drips": Decal("Leaking016B", (1, 1), ("wall", "grime", "water")),
    "parking_lines": Decal("RoadLines019B", (4, 4), ("floor", "road", "marking"), grey=True),
    "bullet_hole": Decal(None, (0.18, 0.18), ("wall", "floor", "damage", "impact")),
    "puddle": Decal(None, (2.4, 1.6), ("floor", "road", "water"), orm=True),
    "oil_stain": Decal(None, (2, 1.6), ("floor", "road", "grime", "oil"), orm=True),
}


def _source(asset, size, tags, *, grey=False, crop=None):
    return Decal(asset, size, tuple(tags.split()), grey=grey, orm=True, crop=crop)


# Each crop isolates one piece of the provider's atlas, using the same box on every map.
SURFACE_DECALS = {
    "utility_hatch": _source("ManholeCover011", (0.9, 0.9), "floor road manhole metal rust"),
    "rusted_drain": _source("ManholeCover009", (0.9, 0.9), "floor road drain metal rust"),
    "twin_utility_hatch": _source("ManholeCover007", (1.4, 0.7), "floor road manhole concrete"),
    "cracked_manhole": _source("ManholeCover008", (0.9, 0.9), "floor road manhole concrete damage crack"),
    "perforated_drain": _source("ManholeCover005", (0.8, 0.8), "floor road drain metal"),
    "recessed_manhole": _source("ManholeCover006", (0.8, 0.8), "floor road manhole metal"),
    "stone_paving_edge": _source("PavingEdge002", (2.6, 0.081), "floor road paving stone"),
    "brick_gutter": _source("PavingEdge001", (0.5, 2), "floor road paving brick drain"),
    "dirt_tyre_tracks": _source("TireTracks001", (1.8, 0.45), "floor dirt tyre tracks"),
    "brown_runoff": _source("Leaking006", (0.4, 1.6), "wall grime water stain"),
    "worn_road_stripe": _source("RoadLines003", (0.35, 1.4), "floor road marking paint", grey=True),
    "worn_cycle_symbol": _source("RoadLines005", (1.55, 1.55), "floor road marking paint bicycle", grey=True),
    "asphalt_spalled_seam": _source("AsphaltDamageSet001", (2, 0.5), "floor road damage asphalt",
                                   crop=(0, 0, 1000, 246)),
    "asphalt_hairline_cracks": _source("AsphaltDamageSet001", (2, 0.5), "floor road damage asphalt crack",
                                     crop=(0, 258, 1000, 485)),
    "asphalt_failed_patch": _source("AsphaltDamageSet001", (2, 0.48), "floor road damage asphalt crack",
                                   crop=(0, 490, 1000, 731)),
    "asphalt_broken_joint": _source("AsphaltDamageSet001", (2, 0.5), "floor road damage asphalt crack",
                                   crop=(0, 741, 1000, 1000)),
    "dirt_round_patch": _source("AsphaltDamageSet002", (0.65, 0.65), "floor road dirt grime scuff",
                                crop=(63, 35, 464, 430)),
    "dirt_scattered_patch": _source("AsphaltDamageSet002", (0.8, 0.8), "floor road dirt grime gravel",
                                    crop=(537, 0, 994, 440)),
    "dirt_swept_patch": _source("AsphaltDamageSet002", (0.71, 0.87), "floor road dirt grime scuff",
                                crop=(70, 509, 467, 998)),
    "dirt_litter_patch": _source("AsphaltDamageSet002", (0.64, 0.6), "floor road dirt grime litter",
                                 crop=(589, 584, 936, 909)),
    "graffiti_angular_tag": _source("GraffitiSet001", (0.72, 0.68), "wall graffiti paint",
                                    crop=(0, 0, 250, 242)),
    "graffiti_blue_bubble": _source("GraffitiSet001", (0.75, 0.73), "wall graffiti paint",
                                    crop=(749, 0, 1000, 245)),
    "graffiti_orange_letters": _source("GraffitiSet001", (0.85, 0.8), "wall graffiti paint",
                                       crop=(748, 252, 1000, 488)),
    "graffiti_yellow_outline": _source("GraffitiSet001", (0.75, 0.68), "wall graffiti paint",
                                       crop=(499, 507, 747, 731)),
    "graffiti_pink_script": _source("GraffitiSet001", (0.8, 0.51), "wall graffiti paint",
                                    crop=(500, 760, 748, 925)),
    "cardboard_taped_scrap": _source("CardboardSet001", (0.38, 0.46), "floor warehouse litter cardboard",
                                     crop=(34, 0, 244, 256)),
    "cardboard_printed_scrap": _source("CardboardSet001", (0.43, 0.42), "floor warehouse litter cardboard",
                                       crop=(0, 260, 244, 491)),
    "cardboard_torn_corner": _source("CardboardSet001", (0.45, 0.47), "floor warehouse litter cardboard",
                                     crop=(0, 499, 247, 747)),
    "cardboard_folded_flap": _source("CardboardSet001", (0.42, 0.53), "floor warehouse litter cardboard",
                                     crop=(787, 751, 979, 1000)),
}


def _stain(size, px, tags, *scans, orm=False):
    """A film over the surface: it has no normal map, so the surface keeps its relief."""
    return Decal(None, size, tuple(tags.split()), orm=orm, px=px, scans=scans, normal=False)


def _relief(size, px, tags, *scans, orm=True):
    return Decal(None, size, tuple(tags.split()), orm=orm, px=px, scans=scans)


_DUST, _RENDER, _BRICK, _RUST = "concrete_debris", "rough_plasterbrick_05", "red_bricks_04", "rust_coarse_01"

# Breakwater's decals. On a wall the picture's top is up; "open:top" means its top
# edge belongs under a sill, coping or fitting, "open:bottom" on the ground line or
# on an opening's head, so place that edge exactly there.
HARBOUR_DECALS = {
    # Wall weathering
    "rust_streak_bolt": _stain((0.3, 1.4), (192, 896), "wall weathering rust", _RUST),
    "rust_streak_bracket": _stain((0.6, 2.0), (308, 1024), "wall weathering rust", _RUST),
    "rust_streak_rail": _stain((2.4, 1.6), (1024, 688), "wall weathering rust", _RUST),
    "rust_wash_gutter": _stain((1.2, 2.4), (512, 1024), "wall weathering rust", _RUST),
    "water_run_sill": _stain((1.6, 1.2), (688, 512), "wall weathering water open:top", "Leaking001"),
    "water_run_parapet": _stain((3.2, 1.8), (1024, 576), "wall weathering water open:top", "Leaking005"),
    "algae_run_parapet": _stain((2.6, 1.6), (1024, 624), "wall weathering water algae open:top", "Leaking003"),
    "algae_run_downpipe": _stain((0.9, 2.8), (328, 1024), "wall weathering water algae"),
    "grime_patch": _stain((2.0, 2.0), (1024, 1024), "wall weathering algae grime", "worn_mossy_plasterwall"),
    "salt_bloom_patch": _stain((1.6, 1.2), (768, 576), "wall weathering salt"),
    "salt_bloom_tideline": _stain((2.4, 0.9), (1024, 384), "wall weathering salt"),
    "rising_damp_mossy": _stain((4.0, 1.0), (1024, 256), "wall weathering damp algae open:bottom", "Leaking007"),
    "rising_damp_dark": _stain((4.0, 1.2), (1024, 312), "wall weathering damp open:bottom", "Leaking008"),
    "soot_plume": _stain((1.8, 2.2), (624, 768), "wall soot damage open:bottom"),
    "soot_burst": _stain((2.4, 2.4), (768, 768), "wall soot damage"),
    "soot_ground_flash": _stain((2.6, 1.6), (832, 512), "wall soot damage open:bottom"),
    # Wall damage
    "plaster_fall_wide": _relief((1.5, 1.15), (1024, 784), "wall damage plaster brick", _RENDER, _BRICK),
    "plaster_fall_tall": _relief((0.9, 1.5), (608, 1024), "wall damage plaster brick", _RENDER, _BRICK),
    "plaster_fall_foot": _relief((2.2, 0.9), (1024, 416), "wall damage plaster brick open:bottom", _RENDER, _BRICK),
    "plaster_fall_small": _relief((0.65, 0.5), (512, 392), "wall damage plaster brick", _RENDER, _BRICK),
    "crack_diagonal": _relief((1.1, 1.7), (664, 1024), "wall damage crack", _RENDER, orm=False),
    "crack_vertical": _relief((0.5, 2.4), (208, 1024), "wall damage crack", _RENDER, orm=False),
    "crack_branching": _relief((1.5, 1.5), (1024, 1024), "wall damage crack", _RENDER, orm=False),
    "crack_crazing": _relief((1.3, 1.1), (904, 768), "wall damage crack", _RENDER, orm=False),
    "spall_render": _relief((1.2, 1.0), (768, 640), "wall damage bullet plaster", _RENDER, _BRICK),
    "spall_brick": _relief((0.9, 0.9), (640, 640), "wall damage bullet brick", _RUST),
    "spall_concrete": _relief((1.8, 0.7), (1024, 400), "wall damage bullet concrete", _DUST),
    "shrapnel_burst": _relief((2.2, 2.2), (1024, 1024), "wall damage shrapnel", _RENDER, orm=False),
    "shrapnel_sweep": _relief((2.4, 1.6), (1024, 688), "wall damage shrapnel", _RENDER, orm=False),
    "blast_hole": _relief((3.0, 3.0), (1024, 1024), "wall damage blast brick crack soot", _BRICK, _DUST, _RUST),
    # Paint, paper and enamel on walls
    "ghost_sign_chandler": _stain((4.5, 1.6), (1024, 368), "wall print sign ghost"),
    "ghost_sign_cold_store": _stain((4.2, 1.4), (1024, 344), "wall print sign ghost"),
    "ghost_sign_anchor": _stain((1.9, 2.4), (608, 768), "wall print sign ghost pub"),
    "stencil_bay_4": _stain((0.8, 0.8), (512, 512), "wall print stencil"),
    "stencil_no_lights": _stain((1.4, 0.7), (768, 384), "wall print stencil warning"),
    "stencil_keep_clear": _stain((1.8, 0.6), (768, 256), "wall print stencil warning"),
    "stencil_shed_2": _stain((0.85, 1.05), (512, 632), "wall print stencil"),
    "poster_dance": _relief((0.52, 0.72), (512, 712), "wall print paper poster", orm=False),
    "poster_regatta": _relief((0.6, 0.85), (512, 728), "wall print paper poster", orm=False),
    "poster_remnants": _relief((1.2, 1.0), (1024, 856), "wall print paper poster torn", orm=False),
    "notice_tides": _relief((0.31, 0.44), (432, 616), "wall print paper notice", orm=False),
    "notice_auction": _relief((0.42, 0.6), (448, 640), "wall print paper notice", orm=False),
    "notice_evacuation": _relief((0.44, 0.62), (512, 720), "wall print paper notice", orm=False),
    "notice_crew": _relief((0.3, 0.34), (344, 392), "wall print paper notice", orm=False),
    "sign_deep_water": _relief((0.45, 0.58), (400, 512), "wall print sign safety metal"),
    "sign_hard_hats": _relief((0.36, 0.42), (344, 400), "wall print sign safety metal"),
    "sign_no_mooring": _relief((0.7, 0.28), (640, 256), "wall print sign safety metal"),
    # Ground
    "scorch_ring_large": _stain((5.0, 5.0), (1024, 1024), "floor ground crater soot blast", _DUST),
    "scorch_ring_small": _stain((3.0, 3.0), (768, 768), "floor ground crater soot blast", _DUST),
    "scorch_ring_oval": _stain((4.8, 3.6), (1024, 768), "floor ground crater soot blast", _DUST),
    "rubble_brick": _relief((2.4, 2.4), (1024, 1024), "floor ground rubble debris brick", _DUST, _RUST, _RENDER, "cracked_concrete_wall", "burned_ground_01"),
    "rubble_concrete": _relief((2.4, 2.0), (1024, 856), "floor ground rubble debris concrete", _DUST, _RUST, _RENDER, "cracked_concrete_wall"),
    "rubble_wall_foot": _relief((3.0, 1.0), (1024, 344), "floor ground rubble debris plaster open:top", _DUST, _RUST, _RENDER, "cracked_concrete_wall"),
    "ground_crack_star": _relief((2.6, 2.6), (1024, 1024), "floor ground damage crack crater", _DUST, _RENDER, orm=False),
    "ground_crack_wide": _relief((3.6, 3.6), (1024, 1024), "floor ground damage crack crater", _DUST, _RENDER, orm=False),
    "ground_crack_corner": _relief((2.0, 2.0), (832, 832), "floor ground damage crack crater", _DUST, _RENDER, orm=False),
    "tyre_skid_pair": _stain((2.2, 5.0), (448, 1024), "floor ground road tyre"),
    "tyre_mud_track": _relief((0.5, 3.0), (168, 1024), "floor ground road tyre dirt", "brown_mud", orm=False),
    "oil_drips": _stain((1.3, 1.3), (640, 640), "floor ground road oil", orm=True),
    "oil_spill_old": _stain((1.8, 1.0), (768, 424), "floor ground road oil", orm=True),
    "puddle_margin": _relief((2.6, 1.7), (768, 504), "floor ground water puddle"),
    "fish_wash": _stain((3.2, 1.5), (1024, 480), "floor ground water stain market", orm=True),
    "fish_box_marks": _stain((1.7, 1.4), (704, 576), "floor ground water stain market", orm=True),
    "asphalt_patch_square": _relief((1.6, 1.15), (1024, 736), "floor ground road asphalt patch", "asphalt_04"),
    "asphalt_patch_trench": _relief((3.0, 0.7), (1024, 240), "floor ground road asphalt patch", "asphalt_04"),
    "tar_crack_seal": _relief((2.3, 1.2), (1024, 536), "floor ground road asphalt patch crack"),
    "moss_joint": _relief((2.4, 0.18), (1024, 76), "floor ground moss joint", "mossy_brick", orm=False),
    "moss_wall_foot": _relief((2.0, 0.4), (1024, 208), "floor ground moss open:top", "mossy_brick", orm=False),
    "marking_double_yellow": _stain((0.4, 4.0), (104, 1024), "floor ground road marking paint"),
    "marking_keep_clear": _stain((2.2, 1.6), (768, 560), "floor ground road marking paint"),
}

DECALS = LEGACY_DECALS | SURFACE_DECALS | HARBOUR_DECALS
