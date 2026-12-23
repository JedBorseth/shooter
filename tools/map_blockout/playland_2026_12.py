"""Playland: a modern roller coaster park, evacuated in the middle of its season,
under a bright midday sun. Nothing is twinned: the west is the visitors' side, the
east is the staff's, balanced by walking times and sightlines.

What it takes from Call of Duty, as structure (no map's layout copied):
- Raid (BO2): a round court with loops about it, and high ground that looks into it.
- Standoff (BO2): a stepped outline, buildings a little askew, lanes that bend.
- Carnival (MW2): walks that curve between round rides, not streets in a grid.

The lines are cut by where the rides and buildings stand and how the walks bend.
Cover is what a park has there anyway, against an edge.

    uv run --with numpy --with matplotlib tools/map_blockout/blockout.py tools/map_blockout/playland_2026_12.py
"""
import carve as _c
from carve import Building, arc, box, disc, path, shape

X0, X1, Z0, Z1 = -44, 44, -38, 38


def stair(a, b):
    _c.stair(a, b, twin=False)


def label(x, z, text, color="#1f2937", size=8.5):
    _c.label(x, z, text, color=color, size=size)


# ---- Open ground: walks between the rides ---------------------------------------------------------
shape([(-42, -16), (-36, -16), (-34.5, -9), (-35, -2), (-37, 3), (-42, 3)])                 # the main gate's plaza
shape([(37, -3), (42.5, -3), (43.5, 17), (37.5, 17), (35, 12), (35, 6)])                              # the service yard
path([(-39, -13), (-38, -20), (-29.5, -30.5), (-19, -31.5), (-9, -23.5), (3, -22.5), (12, -29), (24, -29),
      (33, -23), (35.7, -14), (39, -3)], 6)                                        # Lakeside, round the tower's bay
path([(-35, -5), (-26, -10.5), (-16.5, -2.5), (-9, 0)], 6)                                 # Main Street
path([(10, 7), (17, 2.5), (27, 2.3), (36, 9)], 5.5)                                         # Service Road
path([(40.5, 14), (40, 20), (31.5, 29.5), (23, 30), (14, 24), (6, 24), (-5, 30.5), (-15, 31.3), (-27, 28)], 6)  # the Midway
disc(-31, 22, 9.5, "open")                                                               # the swing ride's circle
path([(-29.7, 15), (-29, 9.5), (-39.5, 0)], 5)
disc(1, 1, 11.2, "open")                                                                    # Carousel Court
path([(5.2, -9), (2.6, -21)], 6)                                                          # Court to Lakeside
shape([(-7.5, 10), (0.6, 10), (0.6, 26), (-3, 29), (-7.5, 29)])                              # the food terrace, down to the Midway

# ---- The rides and buildings --------------------------------------------------------------------------
bumpers = Building(-20.5, -20, 8.5, 6.5, 0.2)
arcade = Building(-17.5, 13, 9.5, 8.5, 0.08)
station = Building(21.5, -14.5, 11, 7, -0.1)
workshop = Building(24, 15.5, 9.5, 7.5, 0.1)

# Bumper cars: an open-sided floor under a big roof; its cars stand where they stopped.
bumpers.door("n", -3, 8, 2); bumpers.door("s", 2.5, 7, 3); bumpers.door("w", 1, 3.5, 4)
for x, z in ((-5.5, -3.4), (-1.5, 1.8), (3.2, -3.6), (5.6, 4.4), (-5.4, 3.8)):
    bumpers.put(x - .9, x + .9, z - .6, z + .6, "low")
label(-20.5, -19, "BUMPER CARS")

# Arcade: two floors; the clown's mouth is the door from the gate; a balcony over the court.
arcade.door("w", -4, 3.4, 3); arcade.door("n", 0.5, 3, 6); arcade.door("e", 3, 3, 3); arcade.door("s", -6, 3, 6)
arcade.put(-3, -2.4, -8, 1.5); arcade.put(-3, -2.4, 5, 8)                              # machine rows, back to back
arcade.put(-9, -7.4, 1, 5)                                                               # prize counter
arcade.stair((8, 7), (0.5, 7))
arcade.high(-2.4, 9, -8, 8)
arcade.high(9.5, 12.2, -8.5, 8.5, "Arcade balcony")                                      # outside, over the food terrace
stair(arcade.point(10.9, 14), arcade.point(10.9, 8.5))                                   # up from the Midway
stair(arcade.point(11.5, -8), (-5.3, 4.2))                                               # footbridge to the carousel's top deck
label(-17, 11, "ARCADE\n2F")

# Comet's entrance: an open deck 3 m up, under the coaster. You climb it from every side.
station.put(-11, 11, -7, 7, "deck")
for side, at, width, out in (("w", -0.5, 4.5, 5), ("s", 5, 4, 9), ("n", -4, 4, 5), ("e", -3, 4, 5)):
    station.door(side, at, width, out, "deck")
station.put(-6, 6.5, -1, 1)                                                              # the train, in the platform
station.high(-11, 11, -7, 7, "Comet deck")
station.stair((-16, -0.5), (-11, -0.5)); station.stair((5, 16), (5, 7))
station.stair((-4, -12), (-4, -7)); station.stair((16, -3), (11, -3))
label(21, -18, "COMET DECK")

# Flume Rock: the log flume's hill. Paths climb it from Lakeside and from the Court.
path([(-11, -21), (-9.5, -15), (-5, -11.5), (-4, -7.5)], 4, "deck")
disc(-8, -14.5, 3.6, "deck")
_c.HIGH.append(([(-8 + 3.6 * _c.math.cos(k * .4), -14.5 + 3.6 * _c.math.sin(k * .4)) for k in range(16)], "Flume Rock"))
stair((-11, -20.5), (-9.8, -16.5)); stair((-4, -7.5), (-5.6, -12))
label(-8, -14.5, "FLUME ROCK", size=7)

# Bumper car workshop, where the cars are mended and painted: wide doors, and a crane gantry outside, over the Service Road.
workshop.door("n", -3, 4.5, 5); workshop.door("e", -3.5, 3.5, 5); workshop.door("s", 3, 3.5, 6)
workshop.put(-3.5, 2.5, -1, 1.2)                                                         # a bumper car on the lift
workshop.put(-9, -7.8, 3.2, 7, "low")                                                 # cars waiting for paint
workshop.high(-9.5, 5, -10, -7.5, "Workshop gantry")
workshop.stair((8.2, -1), (8.2, -7)); workshop.stair((-14, -8.8), (-9.5, -8.8))
label(24, 14.5, "BUMPER CAR\nWORKSHOP")

# ---- Carousel Court ------------------------------------------------------------------------------------------
disc(1, 1, 3.2)                                                                           # its drum and stair
for a in (20, 110, 200, 290):
    arc(1, 1, 5.4, 6.9, a, a + 48, "low")                                                 # horses, four ways between them
_c.HIGH.append(([(1 + 7.2 * _c.math.cos(k * .3), 1 + 7.2 * _c.math.sin(k * .3)) for k in range(21)], "Carousel top deck"))
label(1, 1, "CAROUSEL", color="#7c2d12")
label(-22, -6.5, "MAIN STREET"); label(23, 0, "SERVICE ROAD")
label(-2.5, 17, "FOOD TERRACE", size=7)

# The bandstand: a stage 1 m up on the Midway's far side, low enough to see over.
box(8, 29, 7, 2.6, 0, "open")
box(1, 29.3, 0.6, 3, 0); box(15, 29.3, 0.6, 3, 0)                        # the shell's wings
_c.HIGH.append(([(1, 26.8), (15, 26.8), (15, 31.6), (1, 31.6)], "Bandstand"))
label(8, 29.4, "BANDSTAND", size=7)

# ---- Things that stand outside ------------------------------------------------------------------------------------
disc(-32.5, 22.3, 3.6, "low"); disc(-32.5, 22.3, 1.6)                                            # the swing ride and its mast
label(-32.5, 22, "SWINGS", color="#7c2d12")
label(-3, -30, "DROP\nTOWER", color="#e5e7eb", size=8)
label(7, 17.5, "TOP DOG", color="#e5e7eb", size=8)
label(-23, -31.5, "LAKESIDE"); label(24, -28.5, "LAKESIDE"); label(24, 30, "THE MIDWAY"); label(-16, 30.5, "THE MIDWAY")
label(-37, -10.5, "BLUE\nSPAWN", color="#1d4ed8"); label(39, 11.5, "RED\nSPAWN", color="#b91c1c")

SPAWN_B, SPAWN_R = (-36.5, -6.5), (39, 8)


def in_spawn(x, z):
    return (x < -31 and -16 < z < 3) or (x > 34 and -1 < z < 17)


ROUTES = {"north": [(-20, -31), (0, -22), (24, -29)], "mid": [(-9, 0), (1, 11), (10, 7)],
          "south": [(-28, 27), (6, 24), (24, 30)]}
# Objectives. Hardpoint goes round the carousel; Red defends the sites.
HILLS = {"Carousel": (1, 7), "Bumper Cars": (-21, -20), "Comet Deck": (14, -17), "Workshop": (20, 11.5), "Arcade": (-23.5, 13)}
FLAGS = {"A": (-25, -9.5), "B": (0.5, 10), "C": (26, 2.3)}
SITES = {"A": (22, -29), "B": (9.5, 24)}
THEMES = {(-27, -0.5): "CANDY SHOP", (-32.5, -14.5): "TICKETS", (18.5, -3.2): "GIFT SHOP", (33, -3): "PHOTO\nBOOTH",
          (-14.5, 24.5): "TEDDY PRIZES", (7.5, 16.5): "TOP DOG\nHOT DOGS", (-1.5, -15): "LOG FLUME"}
PROBES = {"carousel west": (-9, 1), "carousel east": (11, 1), "carousel north": (1, -9), "carousel south": (1, 11),
          "bumpers": (-21, -19), "station": (20, -18), "arcade": (-15, 12), "workshop": (24, 11),
          "tower": (0, -22), "midway": (3, 26)}
LANES = {"north": [(-39, -13), (-38, -20), (-29.5, -30.5), (-19, -31.5), (-9, -23.5), (3, -22.5), (12, -29), (24, -29), (33, -23), (35.7, -14), (39, -3)],
         "mid": [(-35, -5), (-26, -10.5), (-16.5, -2.5), (-9, 0), (-5, 7), (1, 10), (10, 7), (17, 2.5), (27, 2.3), (36, 9)],
         "south": [(-39.5, 0), (-29, 9.5), (-29.7, 15), (-27.5, 21), (-29, 27), (-27, 28.5), (-15, 31.3), (-5, 30.5), (6, 24), (14, 24), (23, 30), (31.5, 29.5), (40, 19), (40.5, 11)]}
