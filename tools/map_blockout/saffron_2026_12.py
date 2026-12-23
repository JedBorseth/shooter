"""Saffron, the December 2026 plan: a sun-baked market town on a dry riverbed,
evacuated an hour ago. The two halves are drawn on their own (`twin=False`):
balance comes from walking times and sightlines, not from a turned copy.

What it takes from Call of Duty, as structure (no map's layout copied):
- CoD4's city blocks (Crash, Strike, Backlot): two-storey buildings you can
  enter, streets cut between them that jog so no line runs the map, one team's
  high ground across the map diagonal from the other's.
- BO2's compact loops (Raid, Standoff): a central landmark with a way in from
  each side, and every lane about the same length spawn to spawn.
- A lane each for close, middle, and long range: the souk (north, stalls under
  canvas), the caravanserai (middle, a courtyard with a gallery), and the
  river road (south, wrecks on open tarmac).

    uv run --with numpy --with matplotlib tools/map_blockout/blockout.py tools/map_blockout/saffron_2026_12.py
"""
import carve
from carve import *  # noqa: F403

X0, X1, Z0, Z1 = -42, 42, -37, 37


def S(*r): carve.street(*r, twin=False)
def R(*r): carve.room(*r, twin=False)
def D(*r): carve.door(*r, twin=False)
def W(*r): carve.window(*r, twin=False)
def B(*r): carve.solid(*r, twin=False)
def L(*r): carve.low(*r, twin=False)
def H(*r): carve.high(*r, twin=False)
def ST(a, b): carve.stair(a, b, twin=False)
def T(x, z, s, **k): carve.label(x, z, s, **k)


# ---- Blue spawn: the bus depot, west --------------------------------------------------
S(-41, -32, -6, 12)
B(-40.6, -38, -4, 6)                         # parked coach
B(-36, -33.6, 8.5, 11.5)                     # ticket kiosk
L(-34.6, -33.4, -5.5, -3.5)
B(-41, -37.8, -8, -6); B(-38, -35, 12, 14)        # gate piers: no line down the depot's side lanes
T(-36.5, 2, "BLUE\nSPAWN", color="#1d4ed8")
# ---- Red spawn: the school yard, east --------------------------------------------------
S(32, 41, -12, 6)
B(38, 40.6, -7, 1)                           # bus shelter / wall
B(35.0, 36.7, -11.6, -9)                     # generator hut
L(33.2, 34.6, 3.4, 5.4)
B(35, 38.2, -14, -12); B(37.8, 41, 6, 8)          # gate piers
T(36.5, -2, "RED\nSPAWN", color="#b91c1c")
# ---- North lane: the souk ------------------------------------------------------------
S(-41, -35, -28, -6)                         # hotel lane
B(-38.4, -36, -19, -15)                      # delivery van
L(-41, -39.4, -25.5, -23.5)
S(-41, -13, -35, -28)                        # upper souk
L(-33, -29.5, -32.6, -31); L(-26, -22.5, -31.6, -30); B(-19.5, -17, -35, -31.8)
L(-37.5, -35.5, -34.6, -33.2)
S(-19, 13, -28, -21)                         # middle souk (jogs south)
B(-15.5, -12.6, -28, -25); B(-7, -4.4, -25, -22.6); L(-1.5, 2, -24.6, -23); B(6.5, 9, -28, -25)
S(10, 41, -35.5, -28)                        # lower souk (jogs north)
B(14.6, 17, -33, -30.4); L(20.5, 24, -31.4, -29.8); B(28.5, 31, -35.5, -32.6); L(34, 35.6, -31, -29)
S(35, 41, -28, -12)                          # school lane
B(36.6, 38.8, -22.5, -18.5)                  # burnt car on its side / truck
L(39.4, 41, -15.5, -13.5)
T(-27, -34, "UPPER SOUK"); T(-3, -27, "SOUK"); T(24, -34, "LOWER SOUK")
# ---- Spice store: a way round the souk's jog -------------------------------------------
R(-13, 0, -36, -28); R(0, 10, -36, -28)
D(-13.6, -12.4, -33.2, -30.8); D(-0.6, 0.6, -31.7, -29.3); D(9.4, 10.6, -34.7, -32.3); D(-7.2, -4.8, -28.6, -27.4); D(2.8, 5.2, -28.6, -27.4)
B(-9.5, -6, -33.4, -31.6); B(3.5, 6.5, -33.6, -31.8)
W(-4, -1.5, -28.6, -27.4)
T(-1, -34.5, "SPICE STORE", size=8)
# ---- Hotel (2 storeys, Blue's high ground): souk <-> depot street ----------------------
R(-33, -20, -28, -16); R(-33, -20, -16, -4)
D(-29.2, -26.8, -28.6, -27.4); D(-28.5, -26, -16.6, -15.4); D(-31.2, -28.8, -4.6, -3.4); D(-20.6, -19.4, -12.2, -9.8); D(-35.6, -32.4, -24.2, -21.8)
S(-35.2, -33, -24, -22)
B(-25, -22, -24, -22); B(-28, -25.5, -11, -9)
W(-25.5, -22, -4.6, -3.4)
ST((-22, -17.5), (-22, -26)); H(-33, -20, -28, -4, "")
T(-27, -19.5, "HOTEL\n2F")
# ---- Depot street (Blue's main) and the fountain square -----------------------------------
S(-32, -20, -4, 4)
B(-27, -23, .6, 2.6)                         # taxi and barrow
B(-21, -19, -4, -2.2)                        # column / newsstand
S(-20, -11, -14, 13)                         # fountain square
B(-18, -14, -3, .8)                        # the dry fountain
L(-19.6, -18, 6, 8.5); B(-14.2, -11, 6, 8.6)
T(-26, -1.6, "DEPOT ST"); T(-15.5, -7, "FOUNTAIN\nSQUARE", size=8.5)
S(-16.5, -12.5, -22, -14)                        # dyers' alley: square <-> souk
L(-16.5, -15.2, -21, -19)
# ---- Garage and store (south-west block) ----------------------------------------------
R(-32, -20, 4, 14); R(-32, -17, 14, 23.5)
D(-28, -25, 3.4, 4.6); D(-20.6, -19.4, 8.8, 11.2); D(-24.2, -21.8, 13.4, 14.6); D(-17.6, -16.4, 19.3, 21.7); D(-30, -27, 22.9, 24.1)
D(-32.6, -31.4, 8.8, 11.2)
B(-29.5, -25.5, 8, 10.5); B(-27, -23, 17.5, 19.5); L(-31, -29.6, 15, 17)
T(-26, 6.5, "GARAGE"); T(-25, 21.3, "DATE STORE", size=8.5)
# ---- The caravanserai: courtyard, arcade, gallery -------------------------------------
R(-11, 11, -12, 11)
B(-6.5, -5, -7.5, -3); B(5, 6.5, 2, 6.5)     # arcade screens
B(-6.5, -3, -7.5, -6); B(3, 6.5, 5, 6.5)
B(-1.4, 1.4, -1.8, 1.0)                      # well house
B(4.8, 6.3, -7.3, -4.4); B(-6.3, -4.8, 3.2, 6.3)
D(-11.6, -10.4, -9.5, -6.8); D(10.4, 11.6, 5.6, 8.3); D(-3, 0, 10.4, 11.6); D(1, 3.6, -12.6, -11.4)
D(-11.6, -10.4, 2.8, 5.2); D(10.4, 11.6, -5.7, -3.3)
ST((-9.5, 9), (-3, 9)); ST((9.5, -10), (3, -10)); H(-11, -7, -12, 11, ""); H(7, 11, -12, 11, "")
T(0, -3.4, "CARAVANSERAI", size=8.5)
# ---- Tailors' passage: caravanserai <-> souk -----------------------------------------
R(-9, 9, -21, -12)
D(-6.2, -3.8, -21.6, -20.4); D(4.8, 7.2, -21.6, -20.4); D(-11.6, -8.4, -18.2, -15.8); D(8.4, 13.6, -17.2, -14.8)
S(-13, -9, -18, -16)
D(1, 3.6, -13.2, -10.8)
B(-2, .4, -18.5, -14)
T(0, -19.6, "TAILORS", size=8)
# ---- Cinema street and Red's main -----------------------------------------------------
S(11, 20, -14, 14)
B(14, 17, -1, 2.6)                           # overturned truck
L(18, 19.6, -9, -6.5); B(11, 13.2, -9.6, -7)
S(20, 32, -4, 4)
B(23.4, 27.4, -2.8, -.8)                     # van
B(19.4, 21.2, 2.4, 4)
S(13, 17, -22, -14)                          # cinema alley: street <-> souk
L(15.6, 17, -19.5, -17.5)
T(15.5, 7, "CINEMA ST", size=8.5); T(26, 1.6, "SCHOOL ST")
# ---- Cinema (north-east block) ---------------------------------------------------------
R(17, 33, -28, -15); R(20, 33, -15, -4)
D(19.8, 22.2, -28.6, -27.4); D(16.4, 17.6, -25.2, -22.8); D(25, 27.5, -15.6, -14.4); D(19.4, 20.6, -12.2, -9.8); D(28, 30.5, -4.6, -3.4)
D(32.4, 35.6, -23.2, -20.8); S(33, 35.2, -23, -21)
B(21, 24, -23, -21.4); B(26, 29, -20.5, -18.9); B(24, 27, -10, -8)
T(26, -25.5, "CINEMA"); T(27, -12.5, "FOYER", size=8.5)
# ---- Police post (2 storeys, Red's high ground): school street <-> river road --------------
R(20, 33, 4, 16); R(20, 33, 16, 25)
D(28.8, 31.2, 3.4, 4.6); D(19.4, 20.6, 9.8, 12.2); D(26, 28.5, 15.4, 16.6); D(26.8, 29.2, 24.4, 25.6); D(32.4, 35.6, 19.3, 21.7)
S(33, 35.2, 19.5, 21.5)
B(23, 28, 8.4, 10.2); B(22, 25, 20, 22)
W(22, 25.5, 3.4, 4.6)
ST((22, 17.5), (22, 24)); H(20, 33, 4, 25, "")
T(27, 13.3, "POLICE\n2F")
# ---- South lane: the river road --------------------------------------------------------
S(-41, -35, 12, 26)                          # depot ramp
B(-39.2, -36.8, 16.5, 20.5)
S(-41, -11, 23, 30.5)                        # river road, west
B(-35.2, -32.6, 23, 27.4); B(-27.5, -21, 26.6, 29); B(-16.8, -14.6, 23, 26)
S(-16, 14, 29, 36)                           # the crossing (jogs south)
B(-9.5, -7, 29, 33); L(0, 1.6, 29, 32); B(6, 8.6, 32.4, 36)
S(9, 41, 25, 32)                             # river road, east
B(13.4, 15.8, 25, 28.4); B(19.5, 26, 27.6, 30); B(31.6, 34.2, 28, 32)
S(35, 41, 6, 25)                             # school ramp
B(36.8, 39.2, 13.5, 17.5)
T(-29, 25.6, "RIVER ROAD"); T(0, 34.6, "CROSSING", size=8.5); T(29, 27, "RIVER ROAD")
# ---- Tea house and the back lanes (south of the caravanserai) -------------------------------
S(-17, 20, 11, 16)                           # potters' lane
B(-7, -4.6, 13.2, 16); B(6, 8.4, 11, 13.6)
L(12, 14, 14, 15.4)
S(-17, -12, 13, 24)                          # west cut
L(-13.6, -12, 18, 20); B(-17, -14.8, 13, 14.6)
S(15, 20, 14, 26)                            # east cut
B(15, 17, 17, 19); B(18, 20, 22.6, 24.4)
R(-12, 2, 16, 29); R(2, 15, 16, 25)
D(-3.2, -0.8, 15.4, 16.6); D(-12.6, -11.4, 20.8, 23.2); D(1.4, 2.6, 18.8, 21.2); D(8.8, 11.2, 15.4, 16.6); D(-4.2, -1.8, 28.4, 29.6); D(14.4, 15.6, 20.8, 23.2); D(4.8, 7.2, 24.4, 25.6)
S(2, 9, 25, 29.2)
B(-8, -5, 20, 21.6); B(7, 9.6, 19.4, 21)
T(-5, 24.6, "TEA HOUSE", size=8.5); T(8.5, 23.2, "BAKERY", size=8)

SPAWN_B, SPAWN_R = (-35, -1.5), (36.5, -4.5)


def in_spawn(x, z):
    return (x < -32 and -6 < z < 12) or (x > 32 and -12 < z < 6)


ROUTES = {"north": [(-16.5, -24), (11.5, -24)], "mid": [(-9, -8), (9, 7)], "south": [(-4, 31), (10, 29.5)]}
PROBES = {"courtyard": (0, -4), "spice store": (-1, -30), "tea house": (-3, 18.5), "bakery": (4, 18), "crossing": (0, 33.5),
          "souk mid": (0, -22), "cinema": (25, -22), "date store": (-22, 21), "hotel": (-26, -13.5), "police": (26, 13)}
LANES = {
    "north": [(-36, -6), (-36, -27), (-21, -29), (-17, -25), (0, -22), (11, -26), (18, -29), (33, -30), (36, -24), (36, -12)],
    "mid": [(-34, 0), (-22, -1), (-18, -7), (-9, -8), (0, -4), (9, 7), (17, 4), (22, 1), (34, -2)],
    "south": [(-36, 12), (-36, 24), (-18, 27), (-3, 30), (10, 30), (18, 27), (36, 24), (36, 6)],
}
