"""What the docks sound like, and where from: the `AmbientSound` nodes that
tools/build_breakwater.py writes under the map's Soundscape's parent, and the
bed under them.

As on Call of Duty's maps: one low, constant bed that never does anything, and
life placed over it, each sound carrying only a few metres (its looping
emitters run from 2.5 m to about 18 m) so walking the map changes what is heard.
All of it plays under the game: tools/build_harbour_audio.py makes the files,
and its `report` refuses a level that comes near an enemy's step.

Positions are metres: x east, y up, z south. No dependencies.
"""

from __future__ import annotations

from .plan import BOAT_SHED, BOUNDS, COLD_STORE, DOCK, FISH_MARKET, SHIP, TRAWLER, UPPER

BED = "harbour"
BED_DB = -16.0
INDOOR_DB = -18.0
#: The rain: in the open, and on a roof overhead, of sheet metal or anything else.
RAIN = "rain"
RAIN_DB = -19.5
RAIN_METAL_DB = -18.0
RAIN_ROOF_DB = -16.0

#: As in rust/game/src/ambience.rs: a sound fades evenly from its level at its
#: feet to nothing at its reach, the nearest LOOP_VOICES loops play, and
#: one-shots keep ONE_SHOT_GAP seconds from each other.
LOOP_VOICES = 8
ONE_SHOT_GAP = 2.5
#: How far (dB) a sound's loudest 20 ms stay under an enemy walking 12 m away, in
#: the band steps are heard in, before the 8 dB an enemy's step takes off the
#: Ambience bus: a loop is always there, a one-shot is brief and rare.
LOOP_UNDER_STEP_DB = 9.0
ONE_SHOT_UNDER_STEP_DB = 4.0

AMBIENT: list[dict] = []


def _under(rect, y0, y1):
    """(x, y, z, width, height, depth) of the room a roof covers."""
    x0, x1, z0, z1 = rect
    return (x0, y0, z0, x1 - x0, y1 - y0, z1 - z0)


#: Rooms under sheet metal whose roof's collision does not say so (its surface is
#: not "metal"): the rain drums there. Containers and the conveyor bridge are
#: tagged, so they need no entry.
METAL_ROOFS = [_under(BOAT_SHED, 0.0, 6.8), _under(COLD_STORE, 0.0, 5.4), _under(FISH_MARKET, 0.0, 6.0)]


def emitter(name, sound, at, level_db, reach):
    """A loop heard within `reach` metres."""
    AMBIENT.append({"name": name, "sound": sound, "at": at, "level_db": level_db, "reach": reach, "every": None,
                    "scatter": 0.0})


def now_and_then(name, sound, at, level_db, every, reach=0.0, scatter=0.0):
    """A one-shot, one of its takes every so many seconds (between the two of
    `every`), up to `scatter` metres to any side of `at`. With no `reach` it is
    heard over the whole map at one level: its distance is in the recording,
    and `at` gives its bearing. Those stand high, so roofs muffle them and the
    walls between a player and the sea do not."""
    AMBIENT.append({"name": name, "sound": sound, "at": at, "level_db": level_db, "reach": reach, "every": every,
                    "scatter": scatter})


# Water along the quay wall, a little over its lip.
for _i, (_x, _z) in enumerate(((-35.0, -33.6), (-20.5, -33.6), (-7.0, -36.6), (7.0, -36.6), (20.5, -31.6),
                               (35.0, -31.6))):
    emitter(f"QuayWater{_i}", f"harbour_lap_{_i % 2 + 1}", (_x, 0.3, _z), -22.0, 18.0)
# The sunken dock: water and drips either side of the hull.
emitter("DockWest", "harbour_dock", (-5.4, -0.8, -3.0), -22.5, 13.0)
emitter("DockEast", "harbour_dock", (5.4, -0.8, -8.5), -23.0, 12.0)
# Lines against masts: the trawler's, over its wheelhouse, and the quay's.
emitter("TrawlerHalyard", "harbour_halyard_1", (SHIP[0] - 0.3, TRAWLER + 5.0, SHIP[1] - 1.1), -17.5, 20.0)
emitter("QuayHalyard", "harbour_halyard_2", (-1.5, 7.0, -33.2), -17.5, 20.0)
# Canvas: a tarpaulin over the crated machinery, another on the fish boxes, a flag.
emitter("CrateTarp", "harbour_tarp", (35.9, 2.5, -9.9), -21.0, 13.0)
emitter("FishBoxTarp", "harbour_tarp", (-33.7, 2.6, -30.9), -22.0, 12.0)
emitter("OfficeFlag", "harbour_tarp", (5.0, 9.6, -28.0), -21.0, 16.0)
# Refrigeration: the cold store's plant by its gate, and the ice plant's.
emitter("ColdStorePlant", "harbour_compressor", (35.0, 2.4, -17.0), -19.0, 14.0)
emitter("IcePlant", "harbour_compressor", (-11.5, 2.4, -25.8), -21.0, 13.0)
# Rooms.
emitter("ShedHook", "harbour_hook", (24.0, 5.4, 9.0), -16.0, 14.0)
emitter("ColdStoreDrips", "harbour_drips", (27.0, 0.4, -14.0), -26.0, 13.0)
emitter("LoftWindNorth", "harbour_loft", (-23.7, UPPER + 1.7, -1.6), -17.0, 13.0)
emitter("LoftWindEast", "harbour_loft", (-15.4, UPPER + 1.7, 15.2), -18.0, 12.0)
emitter("OfficeRadio", "harbour_radio", (-7.6, UPPER + 1.0, -17.0), -22.0, 8.0)
emitter("OfficeLamp", "buzz", (4.5, 3.2, -18.5), -24.0, 5.0)

# Rain finding its way down: pipes at the corners people pass, the dock's standing
# water, and drops off the crane's load and the gangplanks.
for _i, (_x, _z) in enumerate(((-10.2, -14.8), (10.2, -14.8), (-14.8, -26.2), (-14.8, -8.8), (-14.8, -1.8),
                               (-14.8, 19.2), (-10.2, 9.8), (10.2, 9.8), (13.8, -3.8), (14.8, 18.2), (34.2, 18.2),
                               (-35.2, -9.0))):
    emitter(f"Downpipe{_i}", "rain_gutter", (_x, 0.4, _z), -23.0, 9.0)
emitter("DockPuddlesNorth", "rain_puddles", (-4.6, DOCK + 0.1, -9.5), -24.0, 11.0)
emitter("DockPuddlesSouth", "rain_puddles", (4.8, DOCK + 0.1, 0.5), -24.0, 11.0)
emitter("CraneDrips", "rain_drips", (-3.4, 3.4, -2.0), -23.0, 11.0)
emitter("GangplankDripsWest", "rain_drips", (-5.0, 0.6, -10.4), -23.0, 9.0)
emitter("GangplankDripsEast", "rain_drips", (5.8, 0.6, 2.6), -23.0, 9.0)

# Life beyond the map: a few gulls out in the rain, a ship, a bell buoy in the roads, the rest of the port.
now_and_then("Gulls", "harbour_gull", (0.0, 26.0, -26.0), -30.0, (80.0, 190.0), scatter=26.0)
now_and_then("GullsFar", "harbour_gull_far", (-20.0, 55.0, -140.0), -27.5, (50.0, 130.0), scatter=75.0)
now_and_then("ShipHorn", "harbour_horn", (70.0, 80.0, -230.0), -17.0, (110.0, 240.0), scatter=40.0)
now_and_then("BellBuoy", "harbour_buoy", (-80.0, 55.0, -170.0), -20.0, (28.0, 70.0))
now_and_then("PortDoor", "harbour_door", (-95.0, 40.0, -10.0), -20.0, (55.0, 130.0), scatter=12.0)
now_and_then("PortChain", "harbour_chain", (95.0, 40.0, -40.0), -20.0, (45.0, 110.0), scatter=12.0)
# The trawler's timbers and mooring lines, close to.
now_and_then("TrawlerTimbers", "harbour_timber", (-1.6, 1.0, -7.0), -18.0, (13.0, 36.0), reach=26.0)
now_and_then("QuayMooring", "harbour_timber", (-10.5, 0.4, -35.6), -18.0, (20.0, 52.0), reach=22.0)


def check():
    """The table's own mistakes: a name used twice, a loop that is nowhere on
    the map or carries too far, a one-shot that comes too often."""
    names = [s["name"] for s in AMBIENT]
    assert len(set(names)) == len(names), "an ambient sound's name is used twice"
    x0, x1, z0, z1 = BOUNDS
    for s in AMBIENT:
        x, _, z = s["at"]
        if s["every"] is None:
            assert 0.0 < s["reach"] <= 20.0, f"{s['name']} loops, so it needs a reach of up to 20 m"
        else:
            assert 10.0 <= s["every"][0] < s["every"][1], f"{s['name']} comes too often"
        if s["reach"]:
            assert x0 - 2 <= x <= x1 + 2 and z0 - 2 <= z <= z1 + 2, f"{s['name']} is off the map"
