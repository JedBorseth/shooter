"""Playland: a modern roller coaster park, evacuated in the middle of its season,
under a bright midday sun. Its second plan, drawn from the owner's notes on the first
(2026-12-23): too narrow, walls too tall, a maze by the bumper cars, no way into the park
at Red's spawn, Blue too strong on the carousel, the middle hidden from the Comet deck.

So it is one open park with a few buildings standing apart in it, not walks cut between
masses. Every way is 6 m or wider and most are 9 or more; the edge is a low fence you see
over or through; what breaks the long lines is the rides themselves.

What it takes from Call of Duty, as structure (no map's layout copied):
- Raid (BO2): a round court with loops about it, and high ground that looks into it.
- Standoff (BO2): a stepped outline, buildings a little askew, lanes that bend.
- Carnival (MW2): open ground curving between round rides, not streets in a grid.

    uv run --with numpy --with matplotlib tools/map_blockout/blockout.py tools/map_blockout/playland_2026_12.py
"""
import carve as _c
from carve import Building, arc, box, disc, shape

X0, X1, Z0, Z1 = -54, 54, -42, 42


def stair(a, b):
    _c.stair(a, b, twin=False)


def label(x, z, text, color="#1f2937", size=8.5):
    _c.label(x, z, text, color=color, size=size)


# ---- The park's ground, all of it open ------------------------------------------------------------
OUTLINE = [(-46, -12), (-41, -14), (-42.5, -27), (-35, -35), (-19, -34.5), (-12, -33), (9, -34), (15, -38.5), (32, -38),
           (42, -31), (43.5, -10), (46, -7), (46, 10.5), (42, 14), (42, 27), (35, 36), (17, 37), (11, 38.5), (-5, 38.5),
           (-10, 37), (-30, 40), (-41.5, 36), (-42.5, 11), (-46, 7.5)]
shape(OUTLINE)

# ---- The rides and buildings that stand in it --------------------------------------------------------
bumpers = Building(-23.5, -20, 8.5, 6.5, 0.14)
arcade = Building(-23.5, 17.5, 9, 7.5, 0.07)
station = Building(22, -20.5, 9, 6, -0.12)
workshop = Building(25.5, 18.5, 9, 6.5, 0.1)

# Bumper cars: a roof on posts, open on all four sides.
for side, at, width in (("s", 0, 14), ("n", 0, 12), ("e", 0, 10), ("w", 0, 9)):
    bumpers.door(side, at, width)
for x, z in ((-5.2, -3.6), (3.6, 3.4), (5.4, -3.4)):
    bumpers.put(x - .9, x + .9, z - .6, z + .6, "low")
label(-24, -21, "BUMPER CARS")

# Arcade: two floors. From Blue's gate a broad stair goes straight up to the balcony, which wraps the
# north and east sides; the clown's mouth is the door below it. Another stair drops to the Midway.
arcade.door("w", -3, 3.4); arcade.door("n", 4, 3.4); arcade.door("e", 2.5, 4); arcade.door("s", -2, 3.4)
arcade.put(-2.6, -1.9, -2, 4)                                                              # machines, back to back
arcade.high(-2, 11.8, -10.2, -7.5, "Arcade balcony"); arcade.high(9, 11.8, -7.5, 7.5); arcade.high(0, 9, -7.5, 7.5)
arcade.stair((-8.6, -8.9), (-2, -8.9)); arcade.stair((10.4, 13.2), (10.4, 7.5)); arcade.stair((7.6, 6.6), (7.6, 0.4))
label(-26, 18, "ARCADE\n2F")

# Comet's entrance: an open deck 3 m up that looks straight at the carousel.
station.put(-9, 9, -6, 6, "deck")
station.high(-9, 9, -6, 6, "Comet deck")
station.put(-5, 6, -3.4, -1.6)                                                              # the train, at the platform's back
station.stair((14.5, 1.5), (9, 1.5)); station.stair((-5.5, 11.5), (-5.5, 6)); station.stair((3, -11.5), (3, -6))
label(23, -18, "COMET DECK")

# Bumper car workshop: a door in every wall, the lift the only thing in the middle.
workshop.door("n", -2, 5); workshop.door("e", -1, 4.5); workshop.door("s", 2, 4.5); workshop.door("w", 0, 4)
workshop.put(-3, 2, -1.2, .8, "low")
label(26, 21, "BUMPER CAR\nWORKSHOP")

# Gift shop: half indoors, half out. A small room open on three sides, and its roof carried on over a terrace of
# stands toward the carousel.
gifts = Building(28.5, -2.4, 4.6, 3.6, -0.12)
gifts.door("w", 0, 5.2); gifts.door("n", 1, 3.4); gifts.door("s", -1, 3.4)
gifts.put(2.7, 3.3, -1.6, 1.6, "low")                                                       # the till
label(28.5, -2.4, "GIFTS", size=7)

# Flume Rock: a broad hill between the lake and the court, walked over from either end.
ROCK = [(-8.5, -23.5), (-7.5, -20), (-2, -18), (4, -18.4), (8.2, -21), (8.6, -24.6), (4.5, -27.4), (-3.5, -27.8), (-7.2, -26.4)]
shape(ROCK, "deck")
shape([(-3.5, -27.2), (3.5, -27), (2.5, -24.8), (-2.5, -25)])                                # the flume's drop: below, the splash pool
shape([(-3.5, -27.2), (3.5, -27), (2.5, -24.8), (-2.5, -25)], "solid")
_c.HIGH.append((ROCK, "Flume Rock"))
stair((-12.5, -22.4), (-7.6, -21.9)); stair((12.2, -21.4), (7.6, -22)); stair((0.5, -13.5), (0.8, -18.6))
label(0, -21, "FLUME ROCK", size=7)

# ---- Carousel Court --------------------------------------------------------------------------------------
disc(0, 0, 3.3)                                                                          # the drum
for a, b in ((38, 82), (100, 150), (228, 262), (288, 338)):
    arc(0, 0, 5.2, 6.7, a, b, "low")                                                       # horses, wide ways between them
_c.HIGH.append(([(7.2 * _c.math.cos(k * .3), 7.2 * _c.math.sin(k * .3)) for k in range(21)], "Carousel top deck"))
stair((14, 1.6), (7.2, 0.6)); stair((-9.2, -10.4), (-5, -5.2))                              # up from Red's side, and from Blue's
label(0, 0, "CAROUSEL", color="#7c2d12")

# Garden hedges, 1.7 m tall, ring the court with 5.5 m or more between them.
HEDGES = ((30, 56), (128, 160), (183, 204), (244, 257), (318, 341))                       # degrees, 0 east, 90 south
for a, b in HEDGES:
    arc(0, 0, 12.2, 13.2, a, b)

# ---- Small buildings nobody goes into, each with its own trade: centre, half size, turn -----------------
KIOSKS = {
    "tickets": (-34.5, -5.5, 1.4, 3.8, 0.1), "candy": (-22.5, -4.5, 4.2, 2.5, 0.18),
    "top_dog": (2.5, 20.5, 5, 2.8, 0.12), "boats": (-14.5, -30.8, 2.2, 1.6, 0.05), "photos": (11.8, -32.8, 2.2, 1.4, -0.6),
    "lockers": (41.2, -15, 1.1, 2.2, 0.06), "check_in": (35.8, 8, 1.4, 2.4, -0.2),
    "prizes": (-6.8, 28.6, 2.4, 2, -0.1), "ice_cream": (21, 33, 2.2, 1.7, 0.1)}
for spot in KIOSKS.values():
    box(*spot, "wall")
bumpers.put(-3, 0.6, -5.6, -4.2)                                                            # the cars' control booth
STAGE = (3, 36.5, 7, 2)
box(*STAGE, 0, "deck")                                                                     # the bandstand, 0.9 m up
SWINGS = (-36.3, 32)
disc(*SWINGS, 3.4, "low"); disc(*SWINGS, 1.2)                                                   # the chair swings and their mast
for x, z, hx, hz, yaw in ((13, -8.6, 2, .8, .5), 
                          (-35.5, -22, .8, 2.2, .3), (35, 25, 2, .8, -.8), (-8.8, 17.5, .8, .8, 0),
                          (-8.4, 22, .8, .8, 0), (-8, 14, .6, .6, 0)):
    box(x, z, hx, hz, yaw, "low")                                                           # flower beds, carts, tables
label(-22.5, -4.5, "CANDY", color="#e5e7eb", size=7); label(-34.5, -5.5, "TICKETS", color="#e5e7eb", size=7); label(2.5, 20.5, "TOP DOG", color="#e5e7eb", size=8)
label(-6.8, 28.6, "PRIZES", color="#e5e7eb", size=6); label(3, 36.5, "BANDSTAND", size=7); label(-36.3, 32, "SWINGS", color="#7c2d12")
label(-22, -9.5, "MAIN STREET"); label(22, 4.5, "EAST WALK"); label(-9, 9, "FOOD\nTERRACE", size=7)
label(-28, -33, "LAKESIDE"); label(26, -33, "LAKESIDE"); label(27, 31.5, "THE MIDWAY"); label(-22, 32.5, "THE MIDWAY")
label(-44, -8, "MAIN GATE\nBLUE SPAWN", color="#1d4ed8"); label(43.5, 6, "HOTEL GATE\nRED SPAWN", color="#b91c1c")

SPAWN_B, SPAWN_R = (-41, -2.5), (41.5, 2.5)


def in_spawn(x, z):
    return (x < -40 and -14 < z < 9) or (x > 40 and -9 < z < 14)


ROUTES = {"north": [(-30, -32), (0, -30.5), (26, -33)], "mid": [(-10, 0), (0, 10.5), (10, 4)],
          "south": [(-28, 33), (2, 29), (27, 31)]}
# Objectives. Hardpoint goes round the carousel; Red defends the sites.
HILLS = {"Carousel": (0, 8), "Bumper Cars": (-24, -21.5), "Comet Deck": (18, -18), "Workshop": (26, 15.5), "Arcade": (-28, 18)}
FLAGS = {"A": (-28, -9.5), "B": (0, 10.5), "C": (22, 5)}
SITES = {"A": (27, -32), "B": (10, 27)}
THEMES = {}
PROBES = {"carousel west": (-9, 0), "carousel east": (9, 1), "carousel top, west stair": (-9.8, -10.4), "carousel top, east stair": (14.2, 1.6), "carousel south": (0, 11),
          "bumpers": (-24, -20), "comet, east stair": (37.6, -22.5), "comet, south stair": (16.5, -9), "arcade stair": (-33.4, 7.6), "workshop": (26, 15),
          "rock": (0, -20.5), "stage": (2, 30)}
LANES = {"north": [(-45, -4), (-40, -14), (-39, -28), (-28, -32), (-10, -30.5), (12, -30), (26, -33), (38, -28), (39.5, -10), (45, 0)],
         "mid": [(-45, -2), (-30, -9), (-14, -4), (-9, 3), (0, 9.5), (9, 4), (18, 3), (34, 1), (45, 2)],
         "south": [(-45, 0), (-39, 10), (-38, 22), (-29, 31), (-14, 33), (3, 31), (17, 30), (35, 30), (39.5, 20), (40, 9), (45, 4)]}
