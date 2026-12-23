"""The gate plaza Blue starts in, Main Street, and the bumper cars."""

import random


from playland.common import *  # noqa: F403
from playland.common import kit, place, plan  # noqa: F401

rng = random.Random(7)


def bumper_cars():
    hx, hz = plan.bumpers.half
    f, side = bumpers, "#17a5a0"
    for s, o in (("n", [(-3, 8, 0, 2.9)]), ("s", [(2.5, 7, 0, 2.9)]), ("w", [(1, 3.5, 0, 2.9)]), ("e", [])):
        wall(f, s, (hx, hz), 0, 3.6, side, o, band=YELLOW)
    roof = f.area(-hx - .7, hx + .7, -hz - .7, hz + .7)
    kit.extrude(roof, 3.6, 4.25, RED, "paint", (WHITE, "canvas"), "metal", under=True)
    for k in range(9):                                       # stripes over the roof, and bulbs along its edge
        x = -hx - .7 + (2 * hx + 1.4) * (k + .25) / 9
        kit.flat(f.area(x, x + .95, -hz - .7, hz + .7), 4.26, RED, "canvas")
    for s, z in ((-1, -hz - .74), (1, hz + .74)):
        for k in range(23):
            kit.ball(f.at(-hx + 2 * hx * k / 22, 3.92, z), .09, "#fff2b8", "glow", 6, 4)
    sign("BUMPER CARS", f.at(2.5, 4.9, hz + .5), f.way(0, 1)[[0, 2]], .85, WHITE, BLUE)
    sign("BUMPER CARS", f.at(-3, 4.9, -hz - .5), f.way(0, -1)[[0, 2]], .85, WHITE, BLUE)
    for k, (x, z) in enumerate(((-5.5, -3.4), (-1.5, 1.8), (3.2, -3.6), (5.6, 4.4), (-5.4, 3.8))):
        yaw = (.4, -.7, 2.6, .2, 1.1)[k]
        c = bumper_car(f, x, z, yaw, (RED, YELLOW, BLUE, PINK, GREEN)[k])
        kit.tube(c.at(-.7, .9, 0), c.at(-.7, 3.6, 0), .03, colour=STEEL, sides=6)


def gate():
    """The gate people came in by."""
    # The gate people came in by, and the staff's behind Red.
    for z in (-13.5, 1.5):
        kit.tube((-41.8, 0, z), (-41.8, 7.2, z), .35, colour=YELLOW, sides=14)
        kit.ball((-41.8, 7.4, z), .6, RED)
    sign("PLAYLAND", (-41.8, 5.6, -6.0), (1, 0), 2.1, YELLOW, RED, .5)


def build():
    gate()
    bumper_cars()
    shop((-27, -0.5), "CANDY SHOP", "#ff9ec4", WHITE, 5.4)
    shop((-12.3, 3.5), None, "#7fc4e8", WHITE, 4.8)
    shop((-32.5, -14.5), "TICKETS", "#3f9be0", YELLOW, 4.9)
    cart((-14.2, 2.0), -.65, "POPCORN", RED)
    bunting([((-28, -5.2), (-20.5, -12.2)), ((-20.5, -1.5), (-14.5, -8.2)), ((-35, -30), (-28.5, -25))])
