"""Breakwater, the December 2026 rewrite: a working harbour. Drawn without
twins: each half is its own place, balanced by walking times and sightlines.

What it takes from Call of Duty, as structure (no map's layout copied):
- Crash and Backlot (CoD4): medium buildings you can enter, a landmark wreck in
  an open middle, two-storey corners over the streets.
- Standoff and Raid (BO2): a stepped, rounded outline instead of a box; a clear
  centre with loops round it; every route about the same length.
- Lanes with their own range: the quay is mid-long with the sea on one side,
  the slipway mid range round the trawler, Harbour Street close and jogging.

    uv run --with numpy --with matplotlib tools/map_blockout/blockout.py tools/map_blockout/breakwater_2026_12.py
"""
import functools

import carve as _c
from carve import *  # noqa: F403

street, room, door, window, solid, low, turned, high, stair, tank = (
    functools.partial(f, twin=False)
    for f in (_c.street, _c.room, _c.door, _c.window, _c.solid, _c.low, _c.turned, _c.high, _c.stair, _c.tank))
X0, X1, Z0, Z1 = -42, 42, -37, 37

# ---- Blue spawn: the fish market's forecourt, west --------------------------------
street(-41, -33, -5, 11)
solid(-41, -38.2, 0, 7.5)                     # refrigerated lorry, backed in
low(-35, -33.3, 9, 10.5)                      # fish boxes
label(-36.5, -3, "BLUE\nSPAWN", color="#1d4ed8")
# ---- Red spawn: the freight gate, east ----------------------------------------------
street(34, 41, -11, 5)
solid(38.2, 41, -7.5, 0)                      # flatbed at the gate
low(34.3, 36, -10.5, -9)
label(36.5, 3, "RED\nSPAWN", color="#b91c1c")

# ---- The quay (north) ------------------------------------------------------------------
street(-41, -35, -27, -5)                     # market road up to the quay
solid(-38, -35, -14, -10)                     # weigh office
solid(-41, -37.8, -23.5, -20)                 # smoke kilns
street(-41, -9, -33, -26)
street(-13, 13, -36, -28)                     # the pier head, steps out past the office
street(9, 41, -31, -24)
street(36, 41, -25, -11)                      # freight road up to the quay
solid(36, 38.3, -20, -16)                     # gate cabin
solid(-28, -23.5, -33, -29.3)                 # quay crane's pedestal
solid(-14, -9, -29.5, -26)                    # ice plant's chute tower
solid(9.5, 15.5, -36, -29.8)                  # containers at the pier's root
solid(23, 29, -28, -24)                       # containers against the cold store
low(-35, -32.5, -29, -27.5); low(-19, -16.8, -32, -30.5); solid(-3, 0, -34.5, -32)                      # harbour light
solid(17.5, 20, -31, -28.6)                   # reach stacker; low(34.5, 36.5, -30, -28.5)
label(-20, -28, "QUAY"); label(21, -25.8, "FREIGHT QUAY", size=8)
# ---- Fish market (open hall, one tall storey) ----------------------------------------------
room(-35, -16, -26, -9)
door(-32, -29.5, -27, -25); door(-21, -18.5, -27, -25)    # quay doors
door(-35.7, -34.3, -18.5, -16)                              # to the market road
door(-27, -24.5, -10, -8)                                   # to Market Lane
door(-17, -15, -17, -14.5)                                  # to the ice passage
low(-33, -31.5, -18, -12.5); low(-29, -27.5, -22.5, -16)  # auction slabs, in rows
low(-24.5, -23, -22.5, -16)
solid(-21.5, -21, -25.5, -20); solid(-21.5, -21, -17.5, -9.5)   # cold rooms' partition
label(-27.5, -14, "FISH\nMARKET")
# ---- Harbour office (two storeys) between quay and slipway --------------------------------------
room(-9, 9, -28, -16)
door(1.5, 3.5, -29, -27); door(6, 8, -17, -15); door(-10, -8, -20, -18); door(8, 10, -26, -24)
solid(-1, -0.5, -27.5, -24); solid(-1, -0.5, -22, -16.5)  # its middle wall, a way through it
stair((-7.5, -26.5), (-2, -26.5))
window(-7.5, -4.5, -17, -15)
high(-9, 9, -28, -16, "")
label(-0, -21.5, "HARBOUR\nOFFICE 2F")
# ---- Cold store (east of the office) ---------------------------------------------------------------
room(14, 33, -24, -7)
door(17, 19, -25, -23); door(13, 15, -14, -11.5); door(24.5, 27, -8, -3.5); door(32, 34, -14, -11.5)
door(35, 37, -14, -11.5); street(33, 36, -14, -11.5)
solid(22, 22.5, -23.5, -18.5); solid(22, 22.5, -15.5, -7.5)
solid(22.5, 28, -17.5, -17)
low(16.5, 18, -21, -17); low(26, 29, -14.5, -13); low(26, 29, -21.5, -20)
label(27, -11, "COLD\nSTORE")
# ---- Passages from the quay to the yard ------------------------------------------------------------
street(-15, -10, -27, -12)
low(-14.5, -12.8, -21.5, -19.5)
street(10, 14, -30, -12)
solid(12, 14, -21.5, -19)                     # transformer kiosk
# ---- The hard standing and the trawler -------------------------------------------------------------------
street(-15, 14, -15, 10)
turned(0, -2.5, 2.6, 8.7, 0.22)               # trawler on its keel blocks, north to south
high(-2.4, 2.4, -10, 5, "")
turned(-4.5, -8.2, 0.8, 2.0, 0.22, kind="low")  # Blue's scaffold stair
turned(4.5, 3.2, 0.8, 2.0, 0.22, kind="low")    # Red's scaffold stair
stair((-4.9, -10.4), (-3.9, -6)); stair((4.9, 5.4), (3.9, 1))
solid(-15, -10, 0.5, 4)                       # winch house
solid(8.8, 14, -9.5, -5.5)                    # a yacht shored up
low(-8.5, -6.5, 6, 7.5); solid(6, 8.2, -13, -11.5); low(-9, -7.4, -4, -1.5); low(7.4, 9, 0, 2.5)
label(-6, 2, "THE HARD", size=8)
# ---- Market Lane and Freight Lane: spawn to slipway -----------------------------------------------------
street(-33, -15, -9, -2)
turned(-24, -4.2, 2.3, 1.0, 0.3)              # van, skewed
solid(-19, -17, -9, -6.5)                     # the market's plant room
low(-31.5, -30, -8.5, -6.8)
street(14, 33, -4, 3)
turned(24, 0.4, 2.3, 1.0, 0.3)                # forklift and pallets
solid(17, 19, 0.5, 3)                         # shed's compressor house
low(30, 31.5, 0.9, 2.6)
street(33, 34, -4, 3)
label(-27, -3, "MARKET LANE", size=8); label(27, -2.6, "FREIGHT LANE", size=8)
# ---- Net loft (brick, two storeys) ------------------------------------------------------------------------
room(-32, -15, -2, 18)
door(-28.5, -26.5, -3, -1); door(-33, -31, 6, 8); door(-16, -14, 11, 13); door(-20, -18, 17, 19)
solid(-31.5, -26, 9.3, 9.8); solid(-23.5, -15.5, 9.3, 9.8)
solid(-23, -22.5, -1.5, 4)
stair((-30.5, 10.8), (-30.5, 16.5))
high(-32, -15, -2, 18, "")
street(-33, -32, 5, 9)
low(-21, -18.5, 11.5, 13); low(-27, -25, 13.5, 15)
label(-24.5, 6.5, "NET LOFT\n2F")
# ---- Boat shed (steel, tall, gantry crane) ------------------------------------------------------------------
room(15, 34, 3, 18)
door(14, 16, 5, 9)                       # the big sliding door onto the hard
door(21, 23, 2, 4); door(33, 35, 13.5, 15.5); door(27, 30, 17, 19)
street(34, 37, 13.5, 15.5)
turned(25.5, 10.8, 4.6, 1.5, 0.12)            # hull in build, down the shed's length
high(15.5, 33.5, 3.5, 6, "")                  # gallery along the north wall
stair((32.5, 11.5), (32.5, 6.5))
low(18, 19.5, 13.5, 16.5)
label(25, 14.8, "BOAT\nSHED")
# ---- Harbour Street (south) ---------------------------------------------------------------------------------------
street(-41, -36, 11, 26)
street(-38, -33, 9, 14)
street(-41, -10, 19, 26)
street(-13, 13, 24, 33)
street(10, 41, 18, 25)
street(36, 41, 5, 19)
solid(-41, -38.5, 11, 15)                     # net store
solid(38.4, 41, 8, 12)                        # fuel tank and pump
turned(-29.5, 23.8, 2.3, 1.0, 0.1)            # parked car
solid(-24, -21.5, 18.5, 21.2)                 # net loft's hoist porch
solid(-19, -16.8, 23.2, 26)                   # skip; low(-39.5, -38, 19.5, 21.5)
solid(-14, -10, 19, 23.2)                       # terrace end, the street bends round it
solid(11.2, 13.4, 22.8, 25)                   # bus shelter on the bend
turned(30, 23.2, 2.4, 1.0, -0.15)             # flat-bed van
solid(20, 23, 18, 20.8)                       # smokehouse stair
solid(2.5, 5, 28.5, 31); solid(-7.5, -4, 24, 26.3)                     # parked van; low(37.5, 39.5, 20.5, 22)
label(-29, 21, "HARBOUR STREET", size=8); label(29, 20, "SMOKEHOUSE ROW", size=8)
# ---- The Anchor (pub, south centre) between slipway and street --------------------------------------------------------
room(-9, 9, 10, 24)
door(-3.8, -2, 9, 11); door(5.5, 7.5, 23, 25); door(-10, -8, 15, 17); door(8, 10, 13, 15)
solid(-1, -0.5, 10.5, 13.5); solid(-1, -0.5, 16.5, 23.5)
low(1.5, 6.5, 17.8, 19)                       # the bar
window(1, 4, 9, 11)
label(0.5, 21, "THE\nANCHOR")
street(-15, -10, 5, 20)                       # Net Yard: loft to pub
low(-14.5, -12.8, 15, 17)
street(10, 15, 9, 20)                         # shed yard
solid(12.5, 15, 13.5, 16)

SPAWN_B, SPAWN_R = (-36.5, 2.5), (36.5, -2.5)


def in_spawn(x, z):
    return (x < -33 and -5 < z < 11) or (x > 34 and -11 < z < 5)


ROUTES = {"north": [(-18, -29.5), (3, -31), (18, -27)], "mid": [(-12, -3), (0, 8), (12, 1)],
          "south": [(-14, 24.5), (0, 28), (16, 22)]}
PROBES = {"hard west": (-6, 0), "hard east": (6, 0), "bow": (0, -13), "stern": (0, 8), "office": (3, -21),
          "the anchor": (-3, 15), "fish market": (-26, -18), "cold store": (24, -13), "net loft": (-21, 7),
          "boat shed": (22, 14.5), "pier head": (0, -31), "street": (0, 28)}
LANES = {
    "north": [(-37, -4), (-39.7, -14), (-39, -28), (-30, -28), (-19, -29), (-15, -31), (3, -31.5), (8.5, -29),
              (18, -26.5), (32, -29), (39.5, -25), (39.7, -17), (37, -4)],
    "mid": [(-36, 0), (-31, -4), (-22, -7), (-14, -4), (-6, 7), (0, 8), (6, 6.5), (12, 2), (20, -2.5), (32, -2), (36, -4)],
    "south": [(-36, 6), (-35, 13), (-37, 22), (-20, 22.5), (-11, 24.7), (0, 29), (9, 25), (18, 22.5), (37, 22), (37.5, 8),
              (36.5, 2)],
}
