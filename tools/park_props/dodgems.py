"""Playland's bumper cars, for tools/park_props/rides.py: one glossy fibreglass body in two tones and its
chrome, rubber ring and seat, dyed five ways and numbered; the same body in primer; the bare chassis."""

from __future__ import annotations

import math

import numpy as np

from lived_in import looks
from lived_in import shapes as s
from park_props import palette as p

TAU = 2 * math.pi
AROUND = 44  # faces round the body


def egg(a, long, wide, power=2.6):
    """The plan's outline at angle `a`: 0 is the nose (-y), a quarter turn the car's left (+x)."""
    c, d = math.cos(a), math.sin(a)
    r = (abs(c / long) ** power + abs(d / wide) ** power) ** (-1 / power)
    return np.array([r * d, -r * c])


def turn(u):
    """The angle `u` (0 to 1) of the way round, by length: a third of it is in the long sides."""
    if not _even:
        fine = np.linspace(0, TAU, 721)
        at = np.array([egg(a, .845, .515) for a in fine])
        run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(at, axis=0), axis=1))])
        _even.append((run / run[-1], fine))
    return float(np.interp(u % 1.0 if u != 1 else 1.0, *_even[0]))


_even: list = []


def rim(a):
    """The cockpit's edge: over the dash, down past the elbows, up round the seat back."""
    c = math.cos(a)
    front, back = max(0.0, c) ** 2.2, max(0.0, -c) ** 1.6
    x, y = egg(a, .43, .345, 2.8)
    y += .24 + .06 * front
    return np.array([x, y, .60 + .15 * front + .36 * back])


def body(a, v, out=0.0):
    """The shell at angle `a`, from its foot (v 0) up over the shoulder to the cockpit's edge (v 1)."""
    c = math.cos(a)
    foot = egg(a, .845, .515)
    top = rim(a)
    t = v * math.pi / 2
    power = .82 + .5 * max(0.0, c) ** 2
    spread = 1 - math.cos(t) ** power if v < 1 else 1.0
    q = np.array([*(foot + (top[:2] - foot) * spread), .27 + (top[2] - .27) * math.sin(t) ** (.92 if c < .2 else .92 + .1 * c)])
    # a raised spine down the bonnet, and tail fins
    if c > 0:
        q[2] += .030 * math.exp(-(q[0] / .13) ** 2) * math.sin(math.pi * min(1, v * 1.05)) * c
    q[2] += .035 * math.exp(-((abs(math.degrees(math.remainder(a, TAU))) - 128) / 13) ** 2) * math.sin(math.pi * v) ** .6
    if out:
        e = .01
        du = body(a + e, v) - body(a - e, v)
        dv = body(a, min(1, v + e)) - body(a, max(0, v - e))
        n = np.cross(du, dv)
        q = q + n / max(np.linalg.norm(n), 1e-9) * out
    return q


def swoosh(a):
    """Where the second colour starts: low at the nose, a kick at the elbow, high over the tail."""
    d = abs(math.degrees(math.remainder(a, TAU)))
    return .34 + .20 * math.sin(math.radians(min(180, d * 1.15))) - .13 * math.exp(-((d - 118) / 30) ** 2) + .06 * (d / 180)


def lip(u, v):
    """The cockpit's rolled edge, over and down inside."""
    t = rim(turn(u))
    d = np.array([*(t[:2] - (0, .24)), 0])
    d /= np.linalg.norm(d)
    return t + d * (-.030 * math.sin(v * math.pi / 2)) + np.array([0, 0, .012 * math.sin(v * math.pi) - .10 * max(0, v - .5)])


def shell(look_a, look_b, weight=1.0):
    """The body in its two tones, meeting under a chrome strip."""
    ring = [turn(k / AROUND) for k in range(AROUND + 1)]

    def lower(u, v):
        a = turn(u)
        return body(a, v * swoosh(a))

    def upper(u, v):
        a = turn(u)
        m = swoosh(a)
        return body(a, m + (1 - m) * v)

    one = s.sheet(look_a, lower, AROUND, 5, (4.2, .3), weight=weight)
    two = s.sheet(look_b, upper, AROUND, 7, (3.4, .5), weight=weight)
    edge = s.sheet(look_b, lip, AROUND, 4, (2.4, .1), weight=weight * .8)
    strip = [body(a, swoosh(a), .003) for a in ring[:-1]]
    return [one], [two, edge], strip


def tub(look, weight=.6):
    """Inside the cockpit, down to the floor."""
    def place(u, v):
        t = lip(u, 1)
        low = egg(turn(u), .40, .32, 3.2) + (0, .25)
        q = t[:2]
        k = min(1, v / .8)
        w = (1 - k) * q + k * low
        if v > .99:
            w = np.array([0, .25]) + (low - (0, .25)) * .02
        return np.array([w[0], w[1], t[2] * (1 - k) + .20 * k])

    return s.sheet(look, place, 44, 3, (2.4, .8), weight=weight)


def rubber_ring(z=.115, weight=.9):
    """The fat tyre round it all: 1.9 x 1.2 m."""
    section = [(-.045, .0), (-.005, -.012), (.040, .004), (.062, .035), (.066, .075), (.058, .092), (.066, .108), (.062, .148), (.040, .180), (-.005, .196), (-.045, .184)]

    def place(u, v):
        out, up = section[round(v * (len(section) - 1))]
        a = turn(u)
        q = egg(a, .885, .535)
        d = q / np.linalg.norm(q)
        return np.array([*(q + d * out), z + up])

    return s.sheet(p.rubber("tyre", (0.028, 0.028, 0.031)), place, 40, len(section) - 1, (4.6, .4), weight=weight, angle=48, wrap=False)


def wheel(look, at, r, wide, turn=0.0, sides=12):
    hub = s.turned(look, [(0, -wide / 2), (r * .82, -wide / 2), (r, -wide * .3), (r, wide * .3), (r * .82, wide / 2), (0, wide / 2)], sides, turn=(0, 90, turn))
    return s.move(hub, at)


def disc(look, find, size, weight=1.2):
    """A round or oval of the shell carrying a print: `find` gives the shell at (x, y) of it, each -1 to 1,
    x to the reader's right."""
    round_ = lambda x, y: (x * math.sqrt(1 - y * y / 2), y * math.sqrt(1 - x * x / 2))  # noqa: E731
    obj = s.sheet(look, lambda u, v: find(*round_(2 * u - 1, 2 * v - 1)), 8, 8, size, weight=weight, prn=True)
    for c in obj.data.uv_layers["prn"].data:
        x, y = round_(2 * c.uv[0] - 1, 2 * c.uv[1] - 1)
        c.uv = (.5 + .5 * x, .5 + .5 * y)
    return obj


def flank(side, y, z):
    """The shell's side at (y, z)."""
    a, v = side * 1.6, .3
    for _ in range(30):  # walk to it
        q = body(a, v)
        a += side * (y - q[1]) * 1.2
        v = min(.98, max(.02, v + (z - q[2]) * 1.0))
    return body(a, v, .004)


def fittings():
    """Everything all five cars share."""
    chrome, black, dark = p.chrome(), p.plastic("black", (.022, .022, .025)), p.powder("under", (.05, .052, .06))
    vinyl = p.vinyl("cream", (.80, .74, .62))
    parts = [rubber_ring(), tub(p.plastic("tub", (.055, .057, .065)))]
    # the chrome band the ring is bolted to, and the strip between the tones
    parts.append(s.rope(chrome, [np.array([*egg(turn(k / 40), .862, .528), .318]) for k in range(40)], .022, 5, closed=True))
    parts.append(s.sheet(dark, lambda u, v: np.array([*(egg(turn(u), .82, .49) * (1 - v)), .085]), 20, 1, (4, 1), weight=.35))
    parts[-1].data.flip_normals()
    parts.append(s.sheet(dark, lambda u, v: np.array([*egg(turn(u), .82 + .05 * v, .49 + .03 * v), .085 + .13 * v]), 28, 1, (4, .1), weight=.35))
    for at in ((0, -.55, .06), (-.33, .52, .06), (.33, .52, .06)):
        parts.append(wheel(black, at, .06, .05, sides=8))
    # the seat: a deep bench with a pleated back
    def back(u, v):
        x = (u - .5) * 2
        pleat = .012 * abs(math.sin(u * math.pi * 6)) ** .6
        lean = .13 * v
        wide = .305 - .02 * v ** 3
        return np.array([x * wide, .545 + lean - .10 * abs(x) ** 3 * (1 - .3 * v) - pleat - .03 * math.sin(v * math.pi), .40 + .47 * v - .05 * v * abs(x) ** 3])

    def cushion(u, v):
        x = (u - .5) * 2
        pleat = .010 * abs(math.sin(u * math.pi * 6)) ** .6
        front = max(0.0, (.22 - v) / .22)
        return np.array([x * .31, .13 + .44 * v - .02 * abs(x) ** 3 + .015 * front, .41 + pleat + .015 * math.sin(v * math.pi) - .16 * front ** 2 - .015 * v])

    parts += [s.sheet(vinyl, back, 24, 6, (.7, .5), angle=60), s.sheet(vinyl, cushion, 24, 7, (.7, .5), angle=60)]
    parts.append(s.rope(black, s.curve([back(u, 1) + (0, .012, .004) for u in np.linspace(0, 1, 9)], count=13), .030, 6))
    # the dash, column and wheel
    parts.append(s.box(black, (.46, .05, .14), (0, -.075, .52), (24, 0, 0), bevel=.012))
    parts.append(s.turned(chrome, [(.032, 0), (.032, .008), (0, .010)], 12, (-.13, -.095, .60), (114, 0, 0)))
    parts.append(s.box(p.gloss("coin", RED_LIGHT, wear=0), (.05, .012, .035), (.13, -.103, .59), (24, 0, 0), bevel=.004))
    hub, axis = np.array([0, .085, .705]), np.array([0, math.cos(math.radians(52)), math.sin(math.radians(52))])
    right, up = np.array([1.0, 0, 0]), np.cross([1.0, 0, 0], axis)
    parts.append(s.rope(chrome, [np.array([0, -.10, .565]), hub], .032, 8))
    parts.append(s.rope(black, [hub + .135 * (math.cos(a) * right + math.sin(a) * up) + axis * .012 for a in np.linspace(0, TAU, 21)[:-1]], .026, 6, closed=True))
    for a in (90, 210, 330):
        t = math.radians(a)
        parts.append(s.rope(chrome, [hub, hub + .13 * (math.cos(t) * right + math.sin(t) * up) + axis * .012], .020, 5, flat=.5))
    parts.append(s.move(s.turned(p.gloss("horn", (.75, .03, .03), wear=0), [(.034, 0), (.034, .012), (.024, .024), (0, .028)], 12, turn=(-38, 0, 0)), tuple(hub)))
    # headlights in chrome bells, a grille between them
    lamp = p.gloss("lens", (.93, .88, .70), rough=.08, wear=0)
    for side in (-1, 1):
        q = body(side * math.radians(36), .50)
        parts.append(s.move(s.turned(chrome, [(.064, .012), (.066, .004), (.076, 0), (.080, .008), (.076, .05), (.058, .11), (.030, .14), (0, .145)], 14, turn=(-90, 0, 0)), (q[0], q[1] - .045, q[2] + .035)))
        parts.append(s.move(s.turned(lamp, [(0, -.017), (.026, -.014), (.050, -.006), (.066, .010)], 14, turn=(-90, 0, 0)), (q[0], q[1] - .045, q[2] + .035)))
    # turned() profiles run up; laid over they look ahead (-y)
    def cheek(v):
        return .36 * (1 - ((v - .10) / .46) ** 3) + .02

    for k in range(5):
        v = .165 + .072 * k
        parts.append(s.rope(chrome, [body(a, v, .016) for a in np.linspace(-cheek(v), cheek(v), 9)], .014, 5))
    edge = [(cheek(v), v) for v in np.linspace(.10, .54, 7)]
    parts.append(s.rope(chrome, [body(a, v, .013) for a, v in [(-a, v) for a, v in edge] + edge[::-1] + [(.2, .10), (0, .10), (-.2, .10)]], .020, 6, closed=True))
    parts.append(s.sheet(black, lambda u, v: body((u - .5) * 2 * cheek(.10 + .44 * v), .10 + .44 * v, .013), 12, 6, (.4, .3)))
    # an enamel badge on each flank
    badge = looks.look("wallop", None, (.86, .85, .82), rough=.2, patchy=0, wear=0, dirt=.2, prn="dodgem_wallop", prn_wear=0, prn_rough=.2)
    for side in (-1, 1):
        parts.append(disc(badge, lambda x, y: flank(side, .10 + side * x * .20, .455 + .062 * y), (.40, .124)))
    # the grab rail over the seat back, tail lamps, and the pole's socket
    parts.append(s.rope(chrome, s.curve([body(math.radians(-151), .80), body(math.radians(-153), .74, .05) + (0, 0, .09), (-.13, .755, 1.0), (.13, .755, 1.0), body(math.radians(153), .74, .05) + (0, 0, .09), body(math.radians(151), .80)], count=15), .024, 6))
    red = p.gloss("tail", (.62, .015, .012), rough=.1, wear=0)
    for side in (-1, 1):
        a = side * math.radians(152)
        q = body(a, .42)
        d = np.array([*(q[:2] / np.linalg.norm(q[:2])), 0])
        angle = math.degrees(math.atan2(d[0], -d[1]))
        parts.append(s.turned(chrome, [(.040, -.02), (.044, .010), (.036, .014)], 12, tuple(q), (90, 0, angle)))
        parts.append(s.turned(red, [(.036, .010), (.028, .022), (0, .028)], 12, tuple(q), (90, 0, angle)))
    parts.append(s.turned(chrome, [(.062, .60), (.062, .64), (.034, .66), (.030, .82), (.034, .83), (.024, .83), (.022, .70), (0, .70)], 12, (0, .705, .02)))
    return parts


RED_LIGHT = (.80, .10, .04)


def numbers(number):
    """The car's number on its bonnet and tail, laid on the shell."""
    look = looks.look(f"number_{number}", None, (.86, .85, .82), rough=.22, patchy=.03, wear=0, dirt=.3, prn=f"dodgem_{number}", prn_wear=0, prn_rough=.22)

    def bonnet(x, y):
        v = .775 + .125 * y
        # find the angle whose x is right at this height
        lo, hi = -1.2, 1.2
        for _ in range(24):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if body(mid, v)[0] < x * .125 else (lo, mid)
        return body(lo, v, .004)

    def tail(x, y):
        z = .60 + .085 * y
        lo, hi = 0.0, 1.0
        a = math.pi + x * .165
        for _ in range(20):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if body(a, mid)[2] < z else (lo, mid)
        return body(a, lo, .004)

    return [disc(look, bonnet, (.25, .25), 1.25), disc(look, tail, (.17, .17), 1.25)]


def print_numbers(folder):
    from PIL import Image, ImageDraw

    from lived_in import prints

    for number, ink in NUMBERS.values():
        im = Image.new("RGBA", (512, 512), (246, 243, 234, 255))
        d = ImageDraw.Draw(im)
        d.ellipse((6, 6, 506, 506), fill=(28, 30, 36, 255))
        d.ellipse((30, 30, 482, 482), fill=(248, 246, 238, 255))
        d.ellipse((44, 44, 468, 468), outline=(*ink, 255), width=14)
        prints.words(im, (256, 250), str(number), "slab", 250 if number > 9 else 300, (*ink, 255), width=330 if number > 9 else 210)
        im.save(folder / f"dodgem_{number}.png")
    im = Image.new("RGBA", (1024, 320), (250, 196, 40, 255))
    d = ImageDraw.Draw(im)
    d.ellipse((4, 4, 1020, 316), fill=(20, 24, 44, 255))
    d.ellipse((22, 18, 1002, 302), fill=(250, 196, 40, 255))
    d.ellipse((38, 32, 986, 288), fill=(24, 40, 110, 255))
    prints.words(im, (520, 160), "Wallop!", "fat", 190, (252, 246, 230, 255), width=640, angle=4)
    for x in (120, 904):
        d.polygon([(x + math.cos(math.pi * k / 5 - math.pi / 2) * (44 if k % 2 == 0 else 19), 160 + math.sin(math.pi * k / 5 - math.pi / 2) * (44 if k % 2 == 0 else 19)) for k in range(10)], fill=(250, 196, 40, 255))
    im.save(folder / "dodgem_wallop.png")


NUMBERS = {"red": (7, (178, 14, 18)), "blue": (23, (16, 52, 160)), "yellow": (41, (20, 22, 28)), "green": (88, (10, 104, 50)), "pink": (5, (190, 24, 110))}
TONES = {"red": (p.RED, (.93, .90, .82)), "blue": ((.018, .15, .74), (.93, .60, .05)), "yellow": ((.96, .55, .02), (.76, .03, .028)),
         "green": ((.03, .42, .10), (.93, .90, .82)), "pink": ((.95, .10, .34), (.05, .62, .66))}


def chassis():
    """The frame under a car: tube, floor, battery-black motor on its steered wheel, the pole's foot."""
    frame, floor, steel = p.powder("frame", (.72, .30, .03)), p.steel(.42), p.steel(.3)
    black, copper = p.plastic("black", (.022, .022, .025)), looks.look("winding", None, (.50, .17, .05), rough=.35, metal=.8, patchy=.2, patch=.02, dirt=.7)
    motor = p.powder("motor", (.025, .14, .20))
    parts = [s.rope(frame, [np.array([*egg(turn(k / 32), .80, .47), .20]) for k in range(32)], .040, 6, closed=True)]
    parts.append(s.rope(frame, [np.array([*egg(turn(k / 32), .78, .45), .115]) for k in range(32)], .030, 6, closed=True))
    for k in range(10):
        q = egg(TAU * (k + .5) / 10, .80, .47)
        parts.append(s.box(frame, (.03, .03, .09), (*q * .985, .11), (0, 0, math.degrees(math.atan2(q[1], q[0])))))
    for y in (-.28, .16, .62):
        half = egg(math.acos(max(-1, min(1, -y / .80))), .80, .47)[0]
        parts.append(s.box(frame, (2 * half, .05, .04), (0, y, .17), bevel=.004))
    parts.append(s.plate(floor, [(-.40, -.24), (.40, -.24), (.38, .58), (-.38, .58)], .006, (0, 0, .212)))
    for x in (-.2, .2):  # seat runners
        parts.append(s.box(steel, (.035, .36, .16), (x, .34, .218), bevel=.004))
        parts.append(s.box(steel, (.05, .40, .012), (x, .34, .378)))
    # the motor over the drive wheel, in its turning ring
    parts.append(s.turned(steel, [(.17, .17), (.17, .20), (.13, .20), (.13, .17)], 18, (0, -.50, .0)))
    parts.append(s.turned(motor, [(.115, 0), (.115, .015), (.105, .02), (.105, .15), (.115, .155), (.115, .17), (.09, .20), (.05, .21), (0, .21)], 16, (0, -.50, .215)))
    for k in range(10):  # cooling ribs
        a = TAU * k / 10
        parts.append(s.box(motor, (.012, .02, .12), (.111 * math.cos(a), -.50 + .111 * math.sin(a), .24), (0, 0, math.degrees(a) + 90)))
    parts.append(s.turned(copper, [(.045, 0), (.045, .03), (.03, .04), (0, .04)], 12, (0, -.50, .42)))
    parts.append(wheel(p.rubber("drive", (.03, .03, .032)), (0, -.50, .085), .085, .06, sides=16))
    parts.append(s.turned(steel, [(.04, -.036), (.04, .036), (0, .036)], 10, (0, -.50, .085), (0, 90, 0)))
    for side in (-1, 1):
        parts.append(s.box(steel, (.01, .06, .15), (side * .045, -.50, .06), bevel=.003))
        parts.append(wheel(p.rubber("drive", (.03, .03, .032)), (side * .33, .50, .055), .055, .04, sides=12))
        parts.append(s.box(steel, (.07, .05, .06), (side * .33, .50, .115), bevel=.004))
    # steering: the column, its wheel, and the chain sprocket
    foot, hub = np.array([0, -.30, .30]), np.array([0, .06, .70])
    axis = (hub - foot) / np.linalg.norm(hub - foot)
    up = np.cross([1.0, 0, 0], axis)
    parts.append(s.rope(steel, [foot, hub], .030, 8))
    parts.append(s.rope(black, [hub + .135 * (math.cos(a) * np.array([1.0, 0, 0]) + math.sin(a) * up) for a in np.linspace(0, TAU, 21)[:-1]], .024, 6, closed=True))
    for a in (90, 210, 330):
        t = math.radians(a)
        parts.append(s.rope(steel, [hub, hub + .13 * (math.cos(t) * np.array([1.0, 0, 0]) + math.sin(t) * up)], .018, 5, flat=.5))
    for side in (-1, 1):
        parts.append(s.rope(frame, [(side * .24, -.27, .20), (side * .05, -.20, .42)], .025, 6))
    # the pole's socket, and the cables from it to the motor
    parts.append(s.turned(steel, [(.07, 0), (.07, .012), (.036, .02), (.034, .60), (.040, .60), (.040, .63), (.026, .63), (.024, .50), (0, .50)], 14, (0, .705, .19)))
    for x, tint in ((-.05, (.55, .02, .02)), (.05, (.03, .03, .035))):
        cable = p.plastic(f"cable{x}", tint)
        parts.append(s.rope(cable, s.curve([(x * .5, .67, .26), (x * 1.5, .45, .235), (x * 5, .10, .232), (x * 4, -.22, .25), (x * 1.6, -.40, .37), (x * .4, -.47, .43)], count=16), .014, 5))
    parts.append(s.box(p.plastic("box", (.62, .62, .60)), (.16, .10, .09), (.25, -.12, .219), bevel=.008))
    parts.append(s.box(p.gloss("pedal", (.75, .03, .03)), (.09, .012, .13), (.16, -.225, .225), (-28, 0, 0), bevel=.004))
    return parts


def primer_car():
    """The body back from the filler: flat grey primer, tape round the edges, paper over the lamps."""
    grey = looks.look("primer", None, (.36, .365, .37), rough=.85, patchy=.10, patch=.25, spots=(.52, .44, .33), spot=.30, spot_wave=.16, spot_rough=.9, worn=(.62, .58, .5), wear=.12, dirt=.25)
    tape = looks.look("tape", None, (.80, .60, .26), rough=.75, patchy=.12, patch=.03, dirt=.2, wear=0)
    paper = looks.look("masking", None, (.62, .47, .30), rough=.9, patchy=.1, patch=.1, dirt=.2, wear=0, wrinkle=.25)
    one, two, strip = shell(grey, grey, .72)
    parts = [*one, *two, tub(p.plastic("tub", (.055, .057, .065)), .4)]

    def band(path, wide):
        at = [body(a, v, .0025) for a, v in path]
        spots = []
        for (a, v), q in zip(path, at):
            n = body(a, v, .01) - body(a, v)
            spots.append((q, n / max(np.linalg.norm(n), 1e-9)))
        from park_props.horses import ribbon

        return ribbon(tape, spots, wide, .0015)

    ring = np.linspace(-math.pi * .98, math.pi * .98, 49)
    parts.append(band([(a, swoosh(a)) for a in ring], .034))
    parts.append(band([(a, .97) for a in np.linspace(-2.2, 2.2, 31)], .030))
    for side in (-1, 1):  # paper squares taped over where the lamps go
        a0 = side * math.radians(36)
        parts.append(s.sheet(paper, lambda u, v: body(a0 + (u - .5) * .42, .30 + .38 * v, .006), 6, 5, (.25, .25)))
        parts += [band([(a0 + t, v) for t in np.linspace(-.25, .25, 6)], .024) for v in (.30, .68)]
        parts += [band([(a0 + t, v) for v in np.linspace(.27, .71, 6)], .024) for t in (-.21, .21)]
    parts.append(band([(-.10 + .20 * t, .74 + .18 * t) for t in np.linspace(0, 1, 5)], .024))  # an X to find the number by
    parts.append(band([(.10 - .20 * t, .74 + .18 * t) for t in np.linspace(0, 1, 5)], .024))
    return parts


def cars(kit, want):
    names = [n for n in ("red", "blue", "yellow", "green", "pink") if want(f"bumper_car_{n}")]
    if names:
        one, two, strip = shell(p.gloss("shell_a", (.84, .84, .84), wear=.08, rough=.16), p.gloss("shell_b", (.841, .84, .84), wear=.08, rough=.16))
        kit.piece("_shell_a", one)
        kit.piece("_shell_b", two)
        kit.piece("_fittings", [*fittings(), s.rope(p.chrome(), strip, .016, 5, closed=True)])
    over = lambda c: tuple(v / .84 for v in c)  # noqa: E731
    for name in names:
        kit.piece(f"_number_{name}", numbers(NUMBERS[name][0]))
        a, b = TONES[name]
        kit.piece(f"bumper_car_{name}", [], [("_shell_a", (0, 0, 0), 0, over(a)), ("_shell_b", (0, 0, 0), 0, over(b)),
                                              ("_fittings", (0, 0, 0), 0, (1, 1, 1)), (f"_number_{name}", (0, 0, 0), 0, (1, 1, 1))])
    if want("bumper_chassis") or want("bumper_car_primer"):
        kit.piece("bumper_chassis", chassis())
    if want("bumper_car_primer"):
        kit.piece("_primer", primer_car())
        kit.piece("bumper_car_primer", [], [("_primer", (0, 0, 0), 0, (1, 1, 1)), ("bumper_chassis", (0, 0, 0), 0, (1, 1, 1))])
    if want("bumper_ring"):
        kit.piece("bumper_ring", [rubber_ring(.012)])
