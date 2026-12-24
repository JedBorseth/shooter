"""The plan in plain shapes, to walk and judge before it is dressed: `tools/build_playland.py plain`."""

from playland.common import *  # noqa: F403
from playland.common import kit, plan, lamp
import traceback


def reuse(module, *names):
    """A finished piece from its own module, if it still builds."""
    import importlib
    try:
        m = importlib.import_module(f"playland.{module}")
        for name in names:
            getattr(m, name)()
    except Exception:
        traceback.print_exc()
    kit.chunk = None


def hotel_gate():
    """Red's way in: the gate from the park's hotel, its doors open."""
    g = Frame(46.0, 2.0, math.pi / 2)                          # x south, z out of the park
    for s in (-1, 1):
        for x, r, high in ((3.6, .55, 5.2), (7.0, .8, 6.4)):
            for k in range(8):
                kit.tube(g.at(s * x, high * k / 8, 0), g.at(s * x, high * (k + 1) / 8, 0), r, colour=(TEAL, WHITE)[k % 2], sides=16, caps=False)
            kit.tube(g.at(s * x, high, 0), g.at(s * x, high + .3, 0), r + .15, colour=YELLOW, sides=16)
            kit.cone(g.at(s * x, 0, 0)[[0, 2]], high + .3, high + 2.2, r + .25, .03, (ORANGE, PINK), sides=16)
            kit.solid(Point(*g.at(s * x, 0, 0)[[0, 2]]).buffer(r, 4), 0, high, "concrete")
        for x in np.arange(4.3, 6.3, .3):
            kit.tube(g.at(s * x, 0, 0), g.at(s * x, 2.4, 0), .03, colour=TEAL, sides=5)
        # the gate itself, shut behind the last guests
        for k in range(10):
            q = g.at(s * (.12 + .3 * k), 0, 0)
            kit.tube(q, q + UP * (2.7 - .06 * k), .03, colour=YELLOW, sides=5)
        for h in (.2, 1.1, 2.0):
            kit.tube(g.at(s * .1, h, 0), g.at(s * 3.0, h, 0), .035, colour=YELLOW, sides=5)
    for z, way, text in ((-.35, -1, "PLAYLAND HOTEL"), (.35, 1, "PLAYLAND")):
        sign(text, g.at(0, 4.55, z), g.way(0, way)[[0, 2]], .85, "#fff6d8", TEAL, .3)
    for x in (-1.6, 0, 1.6):
        kit.block(g, x - .16, x + .16, 0, .95, -1.4, -.4, "#dfe4e7", "paint", "metal")


def deck_rails():
    """Railings round every high floor, open at its stairs."""
    def open_at(p, ways):
        return any(np.hypot(p[0] - w[0], p[1] - w[1]) < 1.9 for w in ways)

    def run(points, y, ways, colour=WHITE):
        for a, b in zip(points, points[1:]):
            a, b = np.array(a, float), np.array(b, float)
            n = max(1, round(np.linalg.norm(b - a) / .8))
            for k in range(n):
                p, q = a + (b - a) * k / n, a + (b - a) * (k + 1) / n
                if not open_at((p + q) / 2, ways):
                    rail([tuple(p), tuple(q)], y, colour)

    flat = lambda f, pts: [tuple(f.at(x, 0, z)[[0, 2]]) for x, z in pts]  # noqa: E731
    head = lambda *names: [(STAIRS[n][1][0], STAIRS[n][1][2]) for n in names]  # noqa: E731
    run(flat(arcade, [(-2, -7.6), (-2, -10.1), (11.7, -10.1), (11.7, 7.4), (9, 7.4)]), UPPER, head("arcade_front", "arcade_midway"), YELLOW)
    run(flat(station, [(-9, -6), (9, -6), (9, 6), (-9, 6), (-9, -6)]), DECK, head("comet_east", "comet_south", "comet_north"))
    run([(7.05 * math.cos(math.tau * k / 40), 7.05 * math.sin(math.tau * k / 40)) for k in range(41)], UPPER, head("carousel_east", "carousel_west"), RED)
    ways = [(-7.6, -21.9), (7.6, -22), (0.8, -18.6)]
    ring = [*plan.ROCK, plan.ROCK[0]]
    run(ring, ROCK, [*ways, *[(w[0], w[1] - .6) for w in ways]], "#8a5a34")


def inside_arcade():
    f = arcade
    kit.block(f, -2.6, -1.9, 0, 2, -2, 4, NAVY, "paint", "metal")
    for z in np.arange(-1.6, 4, .85):
        for s in (-1, 1):
            kit.block(f, -2.25 + s * .36, -2.25 + s * .4, 1.0, 1.6, z - .3, z + .3, (PINK, TEAL, YELLOW)[int(z * 7) % 3], "glow")
    kit.flat(area["room"].intersection(arcade_box), .005, "#4b3a8c", "carpet")
    for x, z in ((-6, -4), (-6, 4), (3, -4), (3, 4)):
        lamp("arcade", f.at(x, 2.8, z), "#ffd0f0", 2.4, 9)
        lamp("arcade", f.at(x, 5.6, z), "#ffe2b0", 2.4, 9)


def fence(side, high=2.1):
    """The park's edge, plain: a low wall you see over, and a railing on it."""
    for a, b in edge(side):
        f, length = edge_frame(a, b, (0, 0))
        kit.solid(f.area(-length / 2 - .1, length / 2 + .1, 0, .3), 0, 12, "body")
        if side in ("west", "east") and abs(a[0]) > 45.5 and abs(b[0]) > 45.5:
            m, half = ((-2.5, 6.6) if side == "west" else (2.0, 7.0))        # the gate stands here
            pieces = [(z0, z1) for z0, z1 in ((min(a[1], b[1]), m - half), (m + half, max(a[1], b[1]))) if z1 - z0 > .2]
        else:
            pieces = None
        for a, b in [((a[0], z0), (b[0], z1)) for z0, z1 in pieces] if pieces is not None else [(a, b)]:
            railing(a, b, high)


def railing(a, b, high):
    f, length = edge_frame(a, b, (0, 0))
    kit.block(f, -length / 2, length / 2, 0, .5, 0, .3, CREAM, "plaster", "concrete")
    for y in (.6, high):
        kit.tube(f.at(-length / 2, y, .15), f.at(length / 2, y, .15), .035, colour=TEAL, sides=6)
    for k in range(int(length / .5) + 1):
        x = -length / 2 + .5 * k
        kit.tube(f.at(x, .5, .15), f.at(x, high, .15), .018, colour=TEAL, sides=4, caps=False)


SHOPS = {"tickets": (CREAM, RED, 0, "TICKETS"), "candy": (PINK, TEAL, 0, "CANDY SHOP"), "gifts": ("#5cc9b8", ORANGE, 0, "GIFT SHOP"), "top_dog": ("#ffd35c", RED, 0, "TOP DOG"),
         "boats": ("#7fc4e8", NAVY, 0, "BOATS"), "photos": ("#c9a5ee", PURPLE, 0, "PHOTOS"), "lockers": ("#9ad0a0", GREEN, 0, "LOCKERS"),
         "check_in": (CREAM, TEAL, 0, "WELCOME"), "prizes": ("#ff9f6b", BLUE, 0, "PRIZES"), "ice_cream": ("#ffd9e6", PINK, 0, "ICE CREAM")}


def build():
    reuse("beyond", "build")
    reuse("gate", "gate")
    reuse("comet", "coaster", "train")
    reuse("lakeside", "drop_tower")
    reuse("midway", "swings")
    hotel_gate()
    deck_rails()
    inside_arcade()
    try:
        from playland.clown import clown
        clown(arcade, -plan.arcade.half[0], -3)
    except Exception:
        traceback.print_exc()
    kit.chunk = None
    for x, z, k in ((-5.2, -3.6, "red"), (3.6, 3.4, "blue"), (5.4, -3.4, "yellow")):
        place("bumpers", f"bumper_car_{k}", bumpers.at(x, 0, z), 40 * x, "metal")
    place("workshop", "bumper_car_primer", workshop.at(-.5, 0, -.2), 80, "metal")
    for side in ("north", "south", "east", "west"):
        fence(side)
    for n, (hx, hz) in kiosk_half.items():
        shape = kiosk[n].area(-hx, hx, -hz, hz)
        colour, trim, z, name = SHOPS[n]
        before = len(kit.colliders)
        shop(kiosk[n].at(0, 0, 0)[[0, 2]], None, colour, trim, 3.3)
        kit.colliders[before:] = [c for c in kit.colliders[before:] if c[0] != "body"]      # grenades fly over a low roof
        long = hx >= hz
        for s in (-1, 1):
            u, v = (0, s * (hz - .1)) if long else (s * (hx - .1), 0)
            sign(name, kiosk[n].at(u, 3.72, v), kiosk[n].way(*((0, s) if long else (s, 0)))[[0, 2]], min(.62, 3.4 * max(hx, hz) / len(name)), WHITE, trim if trim not in (WHITE, YELLOW) else NAVY, .12)
    for h in hedges:
        kit.extrude(h, 0, 1.7, GREEN, "grass", (GREEN, "grass"), "wood")
    for f, half, c, high in ((arcade, plan.arcade.half, PURPLE, 6.2), (workshop, plan.workshop.half, BLUE, 4.6)):
        hx, hz = half
        doors = {"arcade": {"w": [(-3, 3.4, 0, 2.8), (3.6, 4, .9, 2.5)], "n": [(4, 3.4, 0, 2.8), (-5.5, 3, .9, 2.5), (3, 5, 3.4, 5.6), (-5.5, 3, 4, 5.5)], "e": [(2.5, 4, 0, 2.8), (0, 5, 3.4, 5.6)], "s": [(-2, 3.4, 0, 2.8), (-6.2, 2.6, .9, 2.5), (4, 4, .9, 2.5), (-5, 4, 4, 5.5), (3, 5, 4, 5.5)]},
                 "workshop": {"n": [(-2, 5, 0, 3.4), (5, 3.6, 1.1, 2.7)], "e": [(-1, 4.5, 0, 3.4)], "s": [(2, 4.5, 0, 3.4), (-5, 4, 1.1, 2.7)], "w": [(0, 4, 0, 3.4)]}}["arcade" if f is arcade else "workshop"]
        for side in "nsew":
            wall(f, side, half, 0, high, c, doors[side])
        kit.extrude(f.area(-hx, hx, -hz, hz), high, high + .2, WHITE, "roofing", under=True)
    for x0, x1, z0, z1 in ((-2, 11.8, -10.2, -7.5), (9, 11.8, -7.5, 7.5), (0, 9, -7.1, -1), (0, 6, -1, 7.1)):
        kit.extrude(arcade.area(x0, x1, z0, z1), UPPER - .25, UPPER, CREAM, "planks", surface="wood", under=True)
    kit.extrude(station.area(-9, 9, -6, 6), 0, DECK, TEAL, "plaster", (CREAM, "planks"), "concrete")
    kit.extrude(carousel, UPPER - .25, UPPER, CREAM, "planks", surface="wood", under=True)
    kit.extrude(Point(0, 0).buffer(3.3), 0, UPPER, CREAM, "paint", surface="metal")
    for k in range(12):
        t = math.tau * k / 12
        kit.tube((3.32 * math.cos(t), 1.6, 3.32 * math.sin(t)), (3.4 * math.cos(t), 1.6, 3.4 * math.sin(t)), .7, colour=(YELLOW, TEAL, PINK)[k % 3], sides=16)
    reuse("court", "platform", "crown", "horses")
    for x in (-7.7, 7.7):
        for z in (-5.7, 0, 5.7):
            kit.tube(bumpers.at(x, 0, z), bumpers.at(x, 3.4, z), .15, colour=RED)
    kit.extrude(bumpers_box, 3.4, 3.8, BLUE, "roofing", under=True)
    kit.flat(bumpers_box, .006, "#4a525c", "paint")
    for s in (-1, 1):
        sign("BUMPER CARS", bumpers.at(0, 4.15, s * 6.4), bumpers.way(0, s)[[0, 2]], .9, WHITE, RED)
        sign("COMET", station.at(3.5 * s, 1.3, s * 6.12), station.way(0, s)[[0, 2]], 1.2, YELLOW, NAVY)
        sign("BUMPER CAR WORKSHOP", workshop.at(0, 5.2, s * 6.4), workshop.way(0, s)[[0, 2]], .7, WHITE, RED)
    sign("PENNY ARCADE", arcade.at(0, 6.9, -7.4), arcade.way(0, -1)[[0, 2]], 1.0, YELLOW, RED)
    sign("ARCADE", arcade.at(9.1, 6.9, 0), arcade.way(1, 0)[[0, 2]], 1.0, YELLOW, RED)
    kit.extrude(rock, 0, ROCK, "#b98a63", "rock", surface="concrete")
    kit.extrude(stage, 0, .9, BLUE, "paint", (CREAM, "planks"), "wood")
    b = Frame(3, 38.3)
    for x in (-2.4, 8.4):
        stairs((x, 33.1), (x, 34.5), 2.4, 0, .9, rails=(0, 0))
    for k in range(14):
        kit.block(b, -7 + k, -6 + k, .9, 3.0 + 1.6 * math.sin(math.pi * (k + .5) / 14), -.1, .1, (YELLOW, ORANGE)[k % 2], "paint", "wood")
    for name, (a, b) in STAIRS.items():
        stairs((a[0], a[2]), (b[0], b[2]), 3.2, 0, DECK if "comet" in name else UPPER)
    for a, b in (((-12.5, -22.4), (-7.6, -21.9)), ((12.2, -21.4), (7.6, -22)), ((0.5, -13.5), (0.8, -18.6))):
        stairs(a, b, 4, 0, ROCK, "#d9b98c", "#c79a70", (0, 0), "#a87a55")
