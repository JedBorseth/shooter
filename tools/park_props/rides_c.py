"""Playland's smaller ride pieces, on an atlas of their own: a chair off the swings, a teacup, and the
paint shop's tins and spray gun. The swing seat's origin is the middle of its two chain eyes, 0.44 m
apart, with the seat 0.5 m under them."""

from __future__ import annotations

import math

import numpy as np

from lived_in import looks
from lived_in import shapes as s
from park_props import palette as p
from park_props.rides_b import smooth

TAU = 2 * math.pi


# The swings' chair ---------------------------------------------------------


def swing_seat():
    seat, steel, pad = p.gloss("swing", p.RED, rough=.25), p.steel(.3), p.plastic("swing_bar", (.95, .52, .03))

    def pan(u, v, under=0.0):
        """A moulded bucket, from its front lip back and up."""
        x = 2 * u - 1
        line = ((-.21, -.520), (-.19, -.495), (-.10, -.492), (.02, -.505), (.10, -.490), (.15, -.42), (.175, -.31), (.185, -.20), (.195, -.175))
        y, z = line[round(v * 8)]
        rise = abs(x) ** 4 * .055
        half = .235 - .02 * smooth(v, .6, 1)
        return np.array([half * x, y - (rise * .9 if v > .55 else 0) + (under if v > .5 else 0), z + (rise if v < .7 else -rise * .4 * (v == 1)) - (under if v <= .62 else under * .3)])

    parts = [s.sheet(seat, pan, 10, 8, (.47, .75), angle=60), s.sheet(seat, lambda u, v: pan(1 - u, v, .016), 8, 8, (.47, .75), weight=.7, angle=60)]
    edge = [pan(0, v, .008) for v in np.linspace(0, 1, 9)] + [pan(u, 1, .008) for u in (.25, .5, .75)] + [pan(1, v, .008) for v in np.linspace(1, 0, 9)] + [pan(u, 0, .008) for u in (.75, .5, .25)]
    parts.append(s.rope(seat, edge, .024, 5, closed=True))
    link = lambda a, b: s.rope(steel, [a, b], .012, 4, ends=False)  # noqa: E731
    for side in (-1, 1):
        eye = np.array([side * .22, 0, 0])
        arm = [np.array([side * .245, y, -.335]) for y in (-.17, .15)]
        parts.append(s.rope(steel, arm, .022, 6))
        parts += [link(eye, arm[0]), link(eye, arm[1])]
        parts += [link(arm[0], (side * .235, -.17, -.485)), link(arm[1], (side * .225, .15, -.40))]
        parts.append(s.rope(steel, [eye + .018 * np.array([0, math.cos(a), math.sin(a)]) for a in np.linspace(0, TAU, 9)[:-1]], .010, 4, closed=True))
    parts.append(s.rope(pad, [(-.25, -.17, -.335), (.25, -.17, -.335)], .032, 7))
    parts.append(s.box(p.vinyl("black", (.035, .035, .040)), (.034, .007, .165), (0, -.172, -.498)))
    return parts


# The teacup ----------------------------------------------------------------


def teacup():
    china, inside, gold = (looks.look("teacup", None, (.86, .82, .74), rough=.14, patchy=.03, patch=.3, wear=0, dirt=.35, prn="teacup", prn_wear=.01, prn_rough=.14),
                           p.gloss("cup_in", (.95, .42, .55), rough=.2, wear=.05), p.gloss("cup_gold", (.86, .52, .10), rough=.2, wear=.05))
    saucer = looks.look("saucer", None, (.86, .82, .74), rough=.16, patchy=.03, patch=.3, wear=.05, dirt=.5, prn="saucer", prn_wear=.02, prn_rough=.16)
    teal, seat, chrome, steel = p.gloss("cup_teal", p.TEAL, rough=.2), p.vinyl("cream", (.80, .74, .62)), p.chrome(), p.steel(.3)
    gap = .34  # half the doorway, in radians, to the front
    outer = [(.40, .17), (.47, .19), (.60, .27), (.70, .40), (.755, .56), (.775, .74), (.80, .90)]
    inner = [(.752, .895), (.728, .74), (.705, .56), (.655, .42), (.60, .30)]

    def at(r, z, u):
        a = gap + (TAU - 2 * gap) * u - math.pi / 2
        return np.array([r * math.cos(a), r * math.sin(a), z])

    def scallop(u):
        return .018 * abs(math.sin(u * math.pi * 14))

    parts = [s.sheet(china, lambda u, v: at(*outer[round(v * 6)], u) + (0, 0, scallop(u) * (v == 1)), 56, 6, (4.2, .95), prn=True)]
    parts.append(s.sheet(inside, lambda u, v: at(*inner[round((1 - v) * 4)], 1 - u) + (0, 0, scallop(1 - u) * (v == 1)), 42, 4, (3.8, .8), weight=.6))
    parts.append(s.rope(gold, [at(.776, .903 + scallop(u), u) for u in np.linspace(0, 1, 57)], .058, 6))
    for u in (0, 1):  # the doorway's cut ends
        a, b = [at(r, z, u) for r, z in outer], [at(r, z, u) for r, z in ((.38, .30), (.45, .30), (.58, .30), *inner[::-1][1:])]
        order = (lambda i: i) if u == 0 else (lambda i: 1 - i)
        parts.append(s.sheet(china, lambda i, v, a=a, b=b, o=order: (b, a)[round(o(i))][round(v * 6)], 1, 6, (.06, .9)))
        parts.append(s.rope(gold, [(p0 + p1) / 2 for p0, p1 in zip(a, b)][1:], .062, 6))
    # the saucer it turns on, and its foot
    dish = [(0, .10), (.52, .10), (.80, .135), (.95, .205), (.945, .222), (.79, .160), (.52, .135), (0, .135)]
    top = [(.95, .205), (.945, .222), (.79, .160), (.52, .135), (.36, .135)]
    parts.append(s.sheet(saucer, lambda u, v: np.array([top[round(v * 4)][0] * math.cos(TAU * u), top[round(v * 4)][0] * math.sin(TAU * u), top[round(v * 4)][1]]), 40, 4, (5.0, .65), prn=True))
    parts.append(s.turned(teal, dish[1:4], 40, weight=.4))
    parts.append(s.turned(steel, [(.30, 0), (.30, .06), (.36, .08), (.36, .11)], 24, weight=.5))
    parts.append(s.turned(teal, [(.44, .15), (.46, .17), (.44, .195)], 28))
    # floor, a round bench with its back to the wall, open at the door
    parts.append(s.turned(steel, [(.62, .30), (0, .302)], 28, weight=.5))

    def bench(u, v):
        r, z = ((.44, .30), (.43, .50), (.46, .535), (.60, .535), (.66, .55), (.688, .60), (.712, .80), (.728, .83))[round(v * 7)]
        w = .1 + .8 * u
        puff = .010 * abs(math.sin(u * math.pi * 11)) ** .5
        q = at(r - (puff if v > .6 else 0), z + (puff if .2 < v < .6 else 0), w)
        return q

    parts.append(s.sheet(seat, lambda u, v: bench(1 - u, v), 44, 7, (3.0, .8), angle=60, weight=.8))
    for u in (0, 1):
        ring = [bench(u, v) for v in np.linspace(0, 1, 8)]
        wall = [at(.60 + .128 * t, .30 + .53 * t, .1 + .8 * u) for t in np.linspace(0, 1, 8)]
        order = (lambda i: i) if u == 0 else (lambda i: 1 - i)
        parts.append(s.sheet(teal, lambda i, v, a=ring, b=wall, o=order: (a, b)[round(o(i))][round(v * 7)], 1, 7, (.2, .5)))
    # the wheel that spins it
    parts.append(s.turned(teal, [(.14, .30), (.13, .33), (.055, .37), (.045, .62), (.075, .66), (.075, .68), (0, .69)], 16))
    parts.append(s.turned(gold, [(.215, .705), (.235, .690), (.245, .705), (.235, .722), (.215, .705)], 24))
    parts.append(s.turned(chrome, [(.222, .698), (.222, .708), (.06, .724), (.03, .745), (0, .75)], 24))
    # the handle, at the back
    parts.append(s.rope(china, s.curve([(0, .74, .80), (0, .90, .83), (0, .985, .70), (0, .945, .50), (0, .80, .385), (0, .67, .40)], count=17), .085, 9, flat=.75, taper=np.interp(np.linspace(0, 1, 17), [0, .15, .5, .9, 1], [1.3, .95, 1, .9, 1.2])))
    return parts


def print_teacup(folder):
    from PIL import Image, ImageDraw

    cream, teal, pink, deep, leaf, gold = (244, 236, 218), (26, 150, 138), (246, 120, 150), (206, 40, 86), (70, 150, 70), (214, 150, 40)

    def rose(d, x, y, r):
        for k in range(3):
            a = .6 + k * 2.1
            d.ellipse((x + math.cos(a) * r * 1.25 - r * .55, y + math.sin(a) * r * 1.0 - r * .3, x + math.cos(a) * r * 1.25 + r * .55, y + math.sin(a) * r * 1.0 + r * .3), fill=leaf)
        for k in range(6):
            a = TAU * k / 6
            d.ellipse((x + math.cos(a) * r * .55 - r * .5, y + math.sin(a) * r * .55 - r * .5, x + math.cos(a) * r * .55 + r * .5, y + math.sin(a) * r * .55 + r * .5), fill=pink)
        d.ellipse((x - r * .62, y - r * .62, x + r * .62, y + r * .62), fill=deep)
        d.arc((x - r * .42, y - r * .42, x + r * .42, y + r * .42), 20, 300, fill=pink, width=max(2, int(r * .16)))
        d.ellipse((x - r * .16, y - r * .16, x + r * .16, y + r * .16), fill=pink)

    w, h = 3072, 700
    im = Image.new("RGBA", (w, h), (*cream, 255))
    d = ImageDraw.Draw(im)
    for k in range(14):  # hanging swags in teal under the scallops
        x = (k + .5) * w / 14
        d.pieslice((x - w / 28, -110, x + w / 28, 110), 0, 180, fill=teal)
        d.arc((x - w / 28 + 6, -84, x + w / 28 - 6, 136), 0, 180, fill=gold, width=9)
        d.ellipse((x - 14, 124, x + 14, 152), fill=deep)
    for k in range(7):
        rose(d, (k + .5) * w / 7, 330, 74)
        x = (k + 1) * w / 7
        rose(d, x, 262, 34)
        d.ellipse((x - 12, 340, x + 12, 364), fill=gold)
    d.rectangle((0, 470, w, 482), fill=gold)
    d.rectangle((0, 500, w, h), fill=teal)
    for k in range(56):
        x = (k + .5) * w / 56
        d.ellipse((x - 11, 530, x + 11, 552), fill=cream)
    im.save(folder / "teacup.png")
    im = Image.new("RGBA", (3072, 420), (*cream, 255))  # from the rim (its foot) in
    d = ImageDraw.Draw(im)
    d.rectangle((0, 380, 3072, 420), fill=gold)
    d.rectangle((0, 290, 3072, 372), fill=teal)
    for k in range(40):
        x = (k + .5) * 3072 / 40
        d.ellipse((x - 20, 311, x + 20, 351), fill=cream)
    for k in range(20):
        rose(d, (k + .5) * 3072 / 20, 215, 30)
    d.rectangle((0, 110, 3072, 120), fill=gold)
    im.save(folder / "saucer.png")


# The paint shop's things ---------------------------------------------------


def tin(open_=False):
    """A two-litre tin: its label pale, to be dyed by the clone; the paint inside too."""
    metal = p.steel(.35)
    label = looks.look("tin_label", None, (.84, .84, .83), rough=.4, patchy=.04, wear=.1, worn=(.6, .6, .6), dirt=.4, prn="paint_tin", prn_wear=.05, prn_rough=.4)
    body = [s.turned(label, [(.0805, .012), (.0805, .178)], 18, prn=(.012, .178, 1.0))]
    ends = [s.turned(metal, [(.078, .004), (.083, 0), (.084, .006), (.081, .012)], 18), s.turned(metal, [(.081, .178), (.085, .184), (.084, .191), (.074, .192), (.070, .184)], 18)]
    ends.append(s.rope(metal, s.curve([(-.084, 0, .165), (-.080, -.045, .125), (-.045, -.088, .085), (.045, -.088, .085), (.080, -.045, .125), (.084, 0, .165)], count=13), .005, 4))
    for side in (-1, 1):
        ends.append(s.turned(metal, [(.011, 0), (.009, .005), (0, .006)], 7, (side * .080, 0, .165), (0, 90 * side, 0)))
    if not open_:
        ends.append(s.turned(metal, [(.070, .184), (.066, .180), (.060, .186), (.030, .186), (0, .186)], 18))
    return body, ends


def paint_tins(kit):
    wet = p.gloss("wet", (.86, .86, .86), rough=.07, wear=0)
    body, ends = tin()
    kit.piece("_tin_label", body)
    kit.piece("_tin", ends)
    _, open_ends = tin(True)
    # the paint in the open one, down its side, and a puddle round its foot
    run = [s.turned(wet, [(.071, .160), (.05, .1605), (0, .1605)], 16)]
    run.append(s.turned(p.steel(.35), [(.071, .186), (.071, .158)], 16))
    for a, low, wide in ((-1.9, .035, .020), (-1.62, .10, .013), (-1.35, .065, .016)):
        d = np.array([math.cos(a), math.sin(a), 0])
        run.append(s.rope(wet, [d * .080 + (0, 0, .191), d * .0865 + (0, 0, .184), d * .084 + (0, 0, (.184 + low) / 2), d * .084 + (0, 0, low), d * .083 + (0, 0, low - .010)], wide, 6, flat=.45, taper=[.8, 1, .8, 1.15, .5]))
    rng = np.random.default_rng(3)
    blob = [(.052 * (1 + .35 * rng.random()) * math.cos(TAU * k / 18), .036 * (1 + .4 * rng.random()) * math.sin(TAU * k / 18)) for k in range(18)]
    run.append(s.plate(wet, blob, .003, (.02, -.135, 0)))
    kit.piece("_tin_wet", run)
    stick = p.wood("stick", (.60, .42, .22))
    brush = [s.box(p.wood("brush", (.62, .30, .10)), (.030, .016, .13), (.0, 0, .075), bevel=.004), s.box(p.steel(.35), (.052, .018, .035), (0, 0, .045), bevel=.002),
             s.box(looks.look("bristle", None, (.86, .86, .86), rough=.35, patchy=.2, patch=.01, dirt=.2), (.050, .015, .050), (0, 0, 0), taper=.6)]
    lid = s.turned(p.steel(.35), [(.066, 0), (.070, .004), (.066, .008), (.058, .003), (0, .003)], 18, (.21, -.10, .001))
    pool = s.plate(wet, [(.045 * (1 + .25 * rng.random()) * math.cos(TAU * k / 14), .042 * (1 + .25 * rng.random()) * math.sin(TAU * k / 14)) for k in range(14)], .002, (.21, -.10, .005))
    kit.piece("_brush_tip", [brush[2]])
    parts = [*(s.move(o, (-.02, -.02, 0)) for o in open_ends), s.box(stick, (.022, .004, .30), (-.045, -.005, .045), (10, 16, 0)), *brush[:2], lid]
    for o in brush[:2]:  # laid across the lid
        s.move(o, turn=(-86, 0, 0))
        s.move(o, (.16, -.17, .022), (0, 0, 58))
    kit.piece("_pool", [pool])
    drop = lambda c: tuple(v / .86 for v in c)  # noqa: E731
    yellow, blue, pink, red, white = drop(p.YELLOW), drop(p.BLUE), drop(p.PINK), drop(p.RED), drop(p.WHITE)
    one = (1, 1, 1)
    clones = [("_tin_label", (-.02, -.02, 0), 200, pink), ("_tin_wet", (-.02, -.02, 0), 0, pink), ("_pool", (0, 0, 0), 0, pink), ("_brush_tip", (.16, -.17, .022), (-86, 0, 58), pink)]
    for at, turn, colour in (((-.22, .06, 0), 25, yellow), ((-.05, .165, 0), -12, blue), ((.145, .12, 0), 40, red), ((-.135, .11, .193), 8, white)):
        clones += [("_tin_label", at, turn, colour), ("_tin", at, turn, one)]
    kit.piece("paint_tins", parts, clones)


def print_tin(folder):
    from PIL import Image, ImageDraw

    from lived_in import prints

    im = Image.new("RGBA", (1536, 512), (255, 255, 255, 0))
    d = ImageDraw.Draw(im)
    for x in (768, 0, 1536):
        d.rounded_rectangle((x - 250, 60, x + 250, 452), 40, fill=(248, 246, 238, 255))
        d.rounded_rectangle((x - 236, 74, x + 236, 438), 30, outline=(26, 30, 48, 255), width=7)
    for x in (768,):
        prints.words(im, (x, 160), "DOLLOP", "slab", 110, (26, 30, 48, 255), width=420)
        prints.words(im, (x, 255), "RIDE ENAMEL", "slab", 54, (26, 30, 48, 255), width=380)
        prints.words(im, (x, 325), "DRIES EVENTUALLY", "typed", 40, (26, 30, 48, 255), width=390)
        prints.words(im, (x, 390), "2 LITRES", "slab", 40, (26, 30, 48, 255), width=180)
    im.save(folder / "paint_tin.png")


def spray_gun():
    """The gun, dropped on its own coil of air hose."""
    hose, metal, black = p.plastic("hose", (.70, .05, .03), rough=.4), p.steel(.25), p.plastic("black", (.022, .022, .025))
    brass, cup = p.gloss("cup_gold", (.86, .52, .10), rough=.2, wear=.05), p.steel(.4)
    rng = np.random.default_rng(8)
    path = []
    for k in range(66):  # four loose turns and a tail to the wall
        a = TAU * k / 16
        r = .205 + .018 * math.sin(a * .37 + 1) + .012 * rng.random()
        path.append((r * math.cos(a) * 1.08, r * math.sin(a), .010 + .017 * (k // 16) * .8 + .008 * math.sin(a * 2.3) ** 2))
    path += [(.33, .16, .011), (.40, .30, .010), (.36, .42, .010)]
    run = s.curve(path, count=111)
    parts = [s.rope(hose, run[k:k + 12], .019, 6) for k in range(0, 110, 11)]  # in lengths: one long strip would shrink the whole atlas
    parts.append(s.turned(brass, [(.012, 0), (.014, .01), (.014, .035), (.010, .04), (.010, .055), (0, .055)], 8, (.36, .42, .012), (-90, 0, 14)))
    gun = [s.rope(metal, [(0, -.085, .11), (0, .05, .11)], .034, 9)]                                                        # the barrel
    gun.append(s.turned(metal, [(.017, 0), (.026, .004), (.026, .022), (.018, .026), (.008, .034), (0, .034)], 12, (0, -.085, .11), (90, 0, 0)))
    for side in (-1, 1):                                                                                                    # the air cap's horns
        gun.append(s.box(metal, (.010, .016, .020), (side * .019, -.116, .100), bevel=.003))
    gun.append(s.rope(black, s.curve([(0, .035, .105), (0, .050, .060), (0, .062, .010), (0, .066, -.030)], count=7), .034, 8, flat=1.25, taper=[.9, 1, 1.05, 1, 1.05, 1, .85]))
    gun.append(s.rope(metal, s.curve([(0, -.012, .098), (0, -.004, .060), (0, .012, .028)], count=5), .012, 5))              # the trigger
    gun.append(s.turned(brass, [(.011, 0), (.013, .004), (.013, .018), (.009, .022), (0, .023)], 9, (0, .050, .115), (-90, 0, 0)))
    gun.append(s.turned(brass, [(.010, 0), (.012, .003), (.012, .018), (0, .022)], 9, (.016, .02, .10), (0, 90, 0)))
    gun.append(s.turned(cup, [(.010, .120), (.012, .150), (.046, .185), (.048, .19), (.048, .265), (.044, .272), (.018, .280), (0, .282)], 16, (0, -.035, 0)))
    gun.append(s.turned(p.gloss("wetpink", p.PINK, rough=.08, wear=0), [(.0488, .205), (.0488, .222)], 16, (0, -.035, 0)))    # what ran down it
    gun.append(s.rope(brass, [(0, .066, -.030), (0, .068, -.055)], .020, 7))
    for part in gun:  # laid on its side across the coil
        s.move(part, (0, 0, -.11))
        s.move(part, (.02, .0, .105), (0, 82, 32))
    parts += gun
    end = np.array(s.points(gun[-1])[-8:]).mean(0)
    parts.append(s.rope(hose, s.curve([end, end + (-.04, .06, -.02), (path[0][0] + .02, path[0][1] + .10, .05), path[0]], count=10), .019, 6))
    return parts


def prints(folder):
    print_teacup(folder)
    print_tin(folder)


CLOSE = {"teacup": .8, "_tin_label": 1.8, "_tin": 1.4, "_tin_wet": 1.4, "paint_tins": 1.4, "spray_gun_hose": 1.5}


def fill(kit, want):
    if want("swing_seat"):
        kit.piece("swing_seat", swing_seat())
    if want("teacup"):
        kit.piece("teacup", teacup())
    if want("paint_tins"):
        paint_tins(kit)
    if want("spray_gun_hose"):
        kit.piece("spray_gun_hose", spray_gun())
