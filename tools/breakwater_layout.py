"""Breakwater: the map's layout, and the markers every mode reads.

A working harbour in late-morning rain that has been shelled: the quay along the
north, a trawler shored up in a sunken dock in the middle, Harbour Street along
the south. The plan, its levels, and its craters are in tools/harbour/plan.py;
each area's walls, floors, stairs, fittings, collision and lamps are in a module
of its own beside it. This file calls them and holds the gameplay markers.

The two halves are different places, balanced by walking times and sightlines
(tools/breakwater_competitive.py measures them, tools/breakwater_checks.py sets
the limits), so nothing is twinned. Dressing (props, plants, decals) is placed by
eye in the editor, in godot/scenes/breakwater/dressing_*.tscn, not here.

No dependencies, so Blender's Python can import it.
"""

from __future__ import annotations

import math

from harbour import (
    anchor, backdrop, boat_shed, cold_store, dock, fish_market, hard, harbour_office, lanes, net_loft, quay, street, terrain,
    yards,
)
from harbour.plan import *  # noqa: F401,F403 (the plan's levels and footprints are this module's API)
from harbour.plan import BOUNDS, GALLERY, PI, STREET, TRAWLER, UPPER, WALK
from slamcity_layout import (  # noqa: F401 (what the builders and checks read)
    COLLIDERS, DECALS, EFFECTS, LIGHTS, PARTS, PLACED, PROPS, SIGHT, line_clear, segment_hits, t3, tp,
)

NAME = "breakwater"
AREAS = (terrain, quay, fish_market, harbour_office, cold_store, dock, hard, lanes, net_loft, boat_shed, anchor, yards, street,
         backdrop)


def build(only=None):
    """Fill COLLIDERS, PARTS, PLACED, PROPS, SIGHT, DECALS, and LIGHTS (once).
    `only` names the area modules to build, for a quick look at one of them."""
    if COLLIDERS or PARTS:
        return
    for area in AREAS:
        if not only or area.__name__.rpartition(".")[2] in only:
            area.build()
    draw_bands()


# --- Markers ---------------------------------------------------------------------------
# Spawn areas (server: spawn_area::Director) of each side. A team spawns in one
# area at a time and moves only for a reason, so the areas sit at the edges, out
# of every hill's sight, at least 10 m from any fight worth having. Each point
# is (x, z, heading): the heading a player faces, in degrees from east toward
# south, down an open way out (check_spawn_areas). The first area's first four
# are a team's start positions: a line abreast, each man with his own way out
# (check_start_spawns).
SPAWN_AREAS = {
    "west": {
        "forecourt": [(-37.3, -2.8, 0), (-37.3, -5.0, -105), (-37.3, -0.6, -30), (-37.3, 1.6, 90),
                      (-34.9, 1.7, -105), (-35.0, -0.4, 105), (-33.8, -1.6, -65), (-39.6, -2.0, -15)],
        "quay": [(-40.4, -31.6, 60), (-40.4, -30.1, 45), (-40.4, -28.0, 15), (-38.3, -32.2, 75), (-38.3, -30.4, 75),
                 (-36.2, -32.2, 90), (-36.2, -30.1, 90)],
        "street": [(-38.6, 22.0, 0), (-33.0, 21.8, 0), (-36.9, 21.4, -90), (-36.9, 23.4, -90), (-35.0, 22.0, 0),
                   (-38.7, 24.2, -45), (-36.9, 25.1, -90), (-34.0, 25.0, -100)],
    },
    "east": {
        "gate": [(35.2, -1.7, 180), (36.9, -3.2, 180), (36.5, -0.1, -170), (36.6, 2.0, 90),
                 (35.3, -3.2, 90), (33.4, -5.7, 180), (34.2, -7.4, 75), (35.6, -5.9, 75)],
        "quay": [(39.3, -30.2, 90), (40.4, -29.2, 90), (39.3, -28.2, 90), (40.4, -27.2, 90), (39.3, -26.2, 90),
                 (32.6, -26.6, -165),
                 (40.6, -30.8, 90)],
        "street": [(36.9, 20.9, -90), (35.4, 21.9, -90), (36.8, 23.7, -90),
                   (33.6, 21.2, 180), (39.0, 23.0, -165), (34.6, 23.6, -75), (33.0, 24.4, -15)],
    },
}
SIDES = ("west", "east")  # team 0 (Blue), team 1 (Red)


def spawn_points(team=0):
    """Every spawn point of a team as (x, y, z) feet positions."""
    return [(x, STREET, z) for points in SPAWN_AREAS[SIDES[team]].values() for x, z, _ in points]


def spawn_marks(team=0):
    """(area, x, z, yaw) of a team's points: yaw in radians, 0 facing north (-Z)."""
    return [(area, x, z, -PI / 2 - math.radians(heading))
            for area, points in SPAWN_AREAS[SIDES[team]].items() for x, z, heading in points]


# Each team's flag, in its own yard by the way to the middle.
FLAGS = [(-35.4, -3.4), (36.2, -1.2)]
# Lanes for bots, from Blue's spawn (west) to Red's (east).
BOT_LANES = [
    ("North", [(-37, -4), (-39.6, -14), (-37, -26), (-30, -28), (-24.5, -27.6), (-16.5, -28.2), (-15.5, -31), (-6, -31),
               (1.0, -30), (7.5, -29), (12, -28.8), (17, -27.6), (24, -28.6), (30.5, -30), (38, -26.5), (39.5, -22),
               (39.5, -12), (37, -5)]),
    ("Middle", [(-36, 0), (-34, -3.6), (-28, -6.5), (-21, -7.2), (-14, -5), (-12.6, 0), (-11, 6), (-5, 7.6),
                (4, 7.6), (9.8, 6.5), (10.3, 0), (13, -1), (20, -2.2), (28, -2.2), (34, -2), (37, -5)]),
    ("South", [(-36.5, 6), (-35.4, 12), (-36.6, 21), (-30, 21), (-22.6, 22), (-15, 24.6), (-9, 27.4), (-5, 31.5),
               (1.6, 32), (7, 28), (10.4, 26), (14.5, 22.4), (22, 24), (29, 20.2), (35, 21), (37, 16), (37, 6), (37, -2)]),
]
# Practice targets for offline play (Red's half): name, position, yaw, weapon, extra.
TARGETS = [
    ("Deck", (1.2, TRAWLER, 1.2), PI / 2, "m4", {}),
    ("Dock", (5.4, -1.2, -6.0), PI / 2, "m870", {"crouching": "true"}),
    ("FreightLane", (28.6, STREET, -1.6), PI / 2, "ak47", {"crouching": "true"}),
    ("Office", (6.5, UPPER, -18.0), PI / 2, "m40", {}),
    ("FreightQuay", (28.0, STREET, -29.6), PI / 2, "m4", {"crouching": "true"}),
    ("ColdStore", (31.0, WALK, -8.0), PI / 2, "m4", {}),
    ("Shed", (22.0, GALLERY, 4.6), PI / 2, "m1911", {}),
    ("Smokehouse", (28.0, STREET, 20.0), PI / 2, "pdw9", {}),
]
# Rooms with their own reverb: name, centre, size, room_size, damping, wet, predelay.
REVERB_ROOMS = [
    ("FishMarket", (-28.3, 2.9, -17.5), (12.7, 5.5, 16.3), 0.65, 0.2, 0.32, 18.0),
    ("ColdRooms", (-18.3, 2.9, -17.5), (5.9, 5.5, 16.3), 0.45, 0.45, 0.24, 12.0),
    ("OfficeDown", (0.0, 1.9, -21.5), (19.3, 3.4, 12.3), 0.4, 0.55, 0.2, 10.0),
    ("OfficeUp", (0.0, 5.6, -21.5), (19.3, 3.5, 12.3), 0.4, 0.6, 0.18, 10.0),
    ("ColdStore", (24.0, 2.8, -14.0), (19.3, 5.2, 19.3), 0.6, 0.3, 0.28, 16.0),
    ("LoftDown", (-24.0, 1.9, 8.5), (17.3, 3.4, 20.3), 0.45, 0.5, 0.22, 12.0),
    ("LoftUp", (-24.0, 5.7, 8.5), (17.3, 3.7, 20.3), 0.5, 0.55, 0.2, 14.0),
    ("Shed", (24.5, 3.5, 10.5), (18.3, 6.6, 14.3), 0.7, 0.25, 0.3, 20.0),
    ("AnchorBar", (4.5, 1.8, 17.0), (10.3, 3.2, 13.3), 0.35, 0.65, 0.18, 8.0),
    ("AnchorSnug", (-5.2, 1.8, 17.0), (8.8, 3.2, 13.3), 0.35, 0.65, 0.18, 8.0),
]
# Search and Destroy's charge sites (server: map_charge_sites), on the defenders'
# (Red's, east) half, one to each flank: A on the freight quay by the containers,
# B on the bend of the street between The Anchor and the boat shed. Each: name,
# label, the plant zone's centre and size, and the marker crate's feet position
# and yaw (gear_models.charge_site_a and _b).
CHARGE_SITES = [
    ("SiteA", "A", (13.0, 1.6, -28.2), (6.6, 3.6, 4.6), (12.2, STREET, -29.6), PI / 2),
    ("SiteB", "B", (12.6, 1.6, 20.6), (5.0, 3.6, 5.6), (14.0, STREET, 20.4), 0.0),
]
# The marker crate's collision box: size and centre height above its feet.
CHARGE_CRATE = ((1.16, 0.89, 0.76), 0.445)
# Domination's flags (server: map_dom_points): name, letter, the circle's floor
# centre, and radius.
DOM_FLAGS = [
    ("FlagA", "A", (-29.0, STREET, -5.0), 3.0),
    ("FlagB", "B", (-1.4, STREET, 7.2), 3.0),
    ("FlagC", "C", (28.0, STREET, -1.6), 3.0),
]
# Hardpoint zones in rotation order: name, HUD label, centre, size. The first is
# in the middle, so both sides reach it together; the others alternate between
# the halves. The boxes reach 0.3 m under the floor.
HARDPOINTS = [
    ("P1_Hard", "The Hard", (-1.4, 1.4, 7.2), (12.0, 3.4, 5.6)),
    ("P2_Office", "Harbour Office", (4.6, 1.7, -21.5), (10.4, 3.6, 12.2)),
    ("P3_Loft", "Net Loft", (-18.9, 1.7, 14.1), (7.2, 3.6, 9.2)),
    ("P4_Shed", "Boat Shed", (15.6, 1.5, 13.6), (8.6, 3.2, 8.0)),
    ("P5_Ice", "Ice House", (-15.2, 1.5, -19.4), (10.8, 3.2, 12.4)),
]
