"""Playland's coaster train, the Comet's: a lead car with a nose, and the car that follows it.

y = 0 is the middle of the rails (1 m apart, 0.13 m thick): the road wheels stand on them, the
upstop wheels hold on from beneath."""

from __future__ import annotations

import math

import numpy as np

from lived_in import looks
from lived_in import shapes as s
from park_props import palette as p

TAU = 2 * math.pi


def smooth(x, a, b):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


# The Comet's train ---------------------------------------------------------


class Hull:
    """A car's outside: front end at y = `nose`, open tub behind."""

    def __init__(self, lead):
        self.lead, self.nose, self.tail = lead, -1.30 if lead else -1.08, 1.06

    def wide(self, y):
        if self.lead:
            t = smooth(y, self.nose - .16, -.45)
            return .13 + .87 * t ** .62
        return 1 - .10 * (1 - smooth(y, self.nose, -.70)) - .06 * smooth(y, .80, self.tail)

    def sill(self, y):
        """The top edge: low beside each row to step over, swept up behind it."""
        base = .66 + .20 * smooth(y, -.35, .0) * (1 - smooth(y, .08, .34)) + .30 * smooth(y, .52, .92)
        front = .16 * (1 - smooth(y, -.86, -.62))
        drop = .34 * (1 - smooth(y, self.nose - .05, -.72)) ** 1.4 if self.lead else .05 * (1 - smooth(y, self.nose, -.85))
        return base + front - drop

    def keel(self, y):
        return .27 + (.09 * (1 - smooth(y, self.nose, -.80)) if self.lead else 0)

    def side(self, side, y, t):
        x = .42 + .26 * math.sin(t * math.pi * .60)
        z = self.keel(y) + (self.sill(y) - self.keel(y)) * t ** 1.08
        return np.array([side * x * self.wide(y), y, z])


def train_print(name, prn):
    return looks.look(f"livery_{name}", None, p.RED, rough=.16, patchy=.04, patch=.3, worn=(.7, .4, .3), wear=.06, dirt=.35, dirt_at=.06, prn=prn, prn_wear=.02, prn_rough=.16)


def car(lead):
    h = Hull(lead)
    kind = "lead" if lead else "car"
    chrome, black, dark = p.chrome(), p.plastic("black", (.022, .022, .025)), p.powder("under", (.05, .052, .06))
    red, white, yellow = p.gloss("train", p.RED, rough=.16, wear=.05), p.gloss("white", (.86, .85, .82), rough=.18, wear=.05), p.gloss("yellow", p.YELLOW, rough=.18, wear=.05)
    parts = []
    long = h.tail - h.nose
    for side in (-1, 1):
        # u runs to the reader's right: back along the car's left side, forward along its right
        def flank(u, v, side=side):
            t = u if side > 0 else 1 - u
            return h.side(side, h.nose + long * t, v)

        shell = s.sheet(train_print(f"{kind}{side}", f"comet_{kind}_{'l' if side > 0 else 'r'}"), flank, 26, 8, (long, .6), weight=1.35, prn=True)
        for loop, c in zip(shell.data.loops, shell.data.uv_layers["prn"].data):  # straight, whatever the sill does
            c.uv = (c.uv[0], min(.999, max(.001, (shell.data.vertices[loop.vertex_index].co.z - .27) / .72)))
        parts.append(shell)

        def lining(u, v, side=side):  # the sill's roll and down inside
            t = u if side > 0 else 1 - u
            y = max(h.nose + long * t, -.80)
            top = h.side(side, y, 1)
            k = [(0, 0), (.012, .014), (.040, .016), (.056, .002), (.062, -.10), (.075, .30 - top[2])][round(v * 5)]
            across = min(abs(top[0]) - k[0], .40 * h.wide(y)) if v == 1 else abs(top[0]) - k[0]
            return np.array([side * across, y, top[2] + k[1]])

        parts.append(s.sheet(yellow, lambda u, v, f=lining: f(u, v * .6), 22, 3, (long, .1), weight=.7))
        parts.append(s.sheet(black, lambda u, v, f=lining: f(u, .6 + v * .4), 18, 2, (long, .4), weight=.3))
    # the bonnet: over from sill to sill, back to the front row's knees
    back = -.80
    def bonnet(u, v):
        y = h.nose + (back - h.nose) * v
        half = h.side(1, y, 1)
        x = (2 * u - 1)
        crown = (.13 if lead else .06) * math.sin(math.pi * min(1, .25 + .6 * v))
        return np.array([half[0] * x, y - (.10 if lead else .05) * (1 - v) ** 2 * (1 - x * x), half[2] + crown * (1 - abs(x) ** 2.4)])

    parts.append(s.sheet(train_print(f"bonnet_{kind}", f"comet_bonnet_{kind}"), bonnet, 14, 8, (1.3, .5), weight=1.15, prn=True))
    # its back edge: a padded cowl the front row holds on to, and the kick panel under it
    cowl = [bonnet(u, 1) + (0, .012, -.004) for u in np.linspace(.03, .97, 13)]
    parts.append(s.rope(black, cowl, .045, 6))
    parts.append(s.sheet(dark, lambda u, v: bonnet(u, 1) * (1 - .45 * v, 1, 1 - v) + np.array([0, .06 * v, .30 * v]), 8, 2, (1.2, .4), weight=.35))
    # the front, under the bonnet
    def front(u, v):
        x = 2 * u - 1
        q = h.side(1, h.nose, v)
        bulge = (.10 if lead else .05) * (1 - x * x) * (v ** .5 + .45 * math.sin(math.pi * v))
        top = bonnet(u, 0)
        z = q[2] + (top[2] - h.side(1, h.nose, 1)[2]) * v
        return np.array([q[0] * x, h.nose - bulge, z])

    parts.append(s.sheet(white if lead else red, front, 10, 5, (1, .4)))
    parts.append(s.sheet(dark, lambda u, v: np.array([h.side(1, h.nose + long * v, 0)[0] * (1 - 2 * u), h.nose + long * v, h.keel(h.nose + long * v)]), 2, 12, (.9, long), weight=.2))
    # the tail panel, with its lamps
    def tail(u, v):
        x = 1 - 2 * u
        q = h.side(1, h.tail, v)
        return np.array([q[0] * x, h.tail + .05 * (1 - x * x), q[2] + .03 * (1 - x * x) * v])

    parts.append(s.sheet(train_print("tail", "comet_tail"), tail, 10, 6, (1.3, .7), weight=1.2, prn=True))
    parts.append(s.sheet(dark, lambda u, v: tail(u, 1) * (.97 - .45 * v, 1, 1 - v) + np.array([0, -.05 - .06 * v, .30 * v]), 6, 2, (1.2, .6), weight=.35))
    parts.append(s.rope(yellow, [tail(u, 1) + (0, -.022, .004) for u in np.linspace(0, 1, 11)], .055, 6))
    lamp = p.gloss("tail", (.62, .015, .012), rough=.1, wear=0)
    for side in (-1, 1):
        parts.append(s.turned(chrome, [(.050, -.02), (.054, .012), (.044, .018), (.042, .010)], 14, (side * .46, h.tail + .035, .62), (-90, 0, 0)))
        parts.append(s.turned(lamp, [(.044, .010), (.034, .024), (0, .030)], 14, (side * .46, h.tail + .035, .62), (-90, 0, 0)))
    # floor and a step of tread plate for each row
    parts.append(s.box(dark, (.80, 1.86, .02), (0, .10, .285), weight=.35))
    # chassis: a spine, a cross beam at each bogie, and the drawbar
    parts.append(s.box(dark, (.20, 2.0, .10), (0, 0, .16), bevel=.01, weight=.5))
    for y in (h.nose + (.55 if lead else .28), .80):
        parts.append(s.box(dark, (.92, .12, .07), (0, y, .195), bevel=.008, weight=.5))
    parts.append(s.box(p.steel(), (.05, .24, .035), (0, 1.12, .185), bevel=.006))
    parts.append(s.turned(p.steel(), [(.05, 0), (.05, .06), (0, .06)], 10, (0, 1.22, .172)))
    if lead:  # two slit headlamps and a chrome comet on the nose
        glow = p.gloss("lens", (.93, .88, .70), rough=.08, wear=0)
        for side in (-1, 1):
            u0 = .5 + side * .30
            path = [bonnet(u0 + side * .13 * t, .10 + .26 * t) + (0, -.004, .006) for t in np.linspace(0, 1, 6)]
            parts.append(s.rope(chrome, path, .060, 6, flat=.5, taper=[.45, .85, 1, 1, .85, .45]))
            parts.append(s.rope(glow, [q + (0, -.010, .010) for q in path], .040, 6, flat=.5, taper=[.3, .85, 1, 1, .85, .3]))
        parts.append(s.rope(chrome, [front(u, .42) + (0, -.004, 0) for u in np.linspace(0, 1, 11)], .018, 5))
    else:
        parts.append(s.turned(p.steel(), [(.06, 0), (.06, .02), (.03, .02), (.03, .10), (0, .10)], 10, (0, h.nose - .03, .185), (90, 0, 0)))
    return parts


def bucket():
    """One sculpted seat, its hip at the origin on the car's floor, back toward +y."""
    pad, back_ = p.vinyl("black", (.035, .035, .040)), p.gloss("white", (.86, .85, .82), rough=.18, wear=.05)
    path = s.curve([(0, -.36, .250), (0, -.345, .335), (0, -.27, .365), (0, -.09, .340), (0, .06, .350), (0, .135, .43), (0, .185, .64), (0, .225, .86), (0, .258, 1.05), (0, .285, 1.20), (0, .310, 1.29)], count=15)
    n = len(path) - 1
    lines = np.gradient(path, axis=0)
    lines /= np.linalg.norm(lines, axis=1)[:, None]

    def face(u, v, back=0.0):
        z = path[round(v * n)][2] if v > .35 else 0
        x = 2 * u - 1
        half = .250 - .075 * smooth(z, .93, 1.05) - .06 * smooth(z, 1.17, 1.30) ** 2 - .03 * (1 - smooth(v, 0, .12))
        reach = .030 + .060 * smooth(z, .40, .60) * (1 - smooth(z, .84, 1.04)) + .05 * smooth(z, 1.0, 1.10) * (1 - smooth(z, 1.2, 1.30))
        t = lines[round(v * n)]
        up = np.array([0, -t[2], t[1]])  # out of the pad: up from the cushion, forward from the back
        shape = reach * abs(x) ** 2.2 + .014 * (1 - x * x) - .012 * math.exp(-((abs(x) - .5) / .12) ** 2)
        if back:
            shape = shape - .012 * (1 - .8 * smooth(v, .86, 1)) - back * (1 - abs(x) ** 6) * smooth(v, 0, .1) * (1 - smooth(v, .86, 1))
        return path[round(v * n)] + np.array([half * x, 0, 0]) + up * shape

    centre = p.vinyl("red", (.55, .022, .022))
    parts = [s.sheet(pad, lambda u, v: face(.25 * u, v), 3, n, (.13, 1.4), angle=60), s.sheet(pad, lambda u, v: face(.75 + .25 * u, v), 3, n, (.13, 1.4), angle=60),
             s.sheet(centre, lambda u, v: face(.25 + .5 * u, v), 5, n, (.25, 1.4), angle=60), s.sheet(back_, lambda u, v: face(1 - u, v, .055), 6, n, (.5, 1.4), weight=.7, angle=60)]
    rim = [face(0, v, .001) for v in np.linspace(0, 1, n + 1)] + [face(u, 1, .001) for u in (.25, .5, .75)] + [face(1, v, .001) for v in np.linspace(1, 0, n + 1)] + [face(u, 0, .001) for u in (.75, .5, .25)]
    parts.append(s.rope(p.plastic("piping", (.95, .52, .03)), rim, .024, 5, closed=True))
    parts.append(s.box(p.powder("under", (.05, .052, .06)), (.36, .30, .24), (0, -.10, .08), bevel=.01, weight=.4))
    parts.append(s.rope(p.powder("under", (.05, .052, .06)), [(0, .10, .10), (0, .215, .60)], .07, 6, weight=.5))
    return parts


def lap_bar():
    """A row's own bar: its pivot at the origin by the floor, the pad over a rider's lap."""
    steel, pad = p.steel(.3), p.rubber("pad", (.028, .028, .032))
    yellow = p.plastic("grip", (.95, .52, .03))
    parts = [s.rope(steel, s.curve([(0, 0, 0), (0, -.03, .16), (0, .03, .30), (0, .10, .37)], count=6), .040, 6)]
    parts.append(s.rope(pad, s.curve([(-.17, .085, .372), (-.10, .105, .372), (0, .11, .372), (.10, .105, .372), (.17, .085, .372)], count=7), .085, 7, taper=[.6, .95, 1, 1, 1, .95, .6]))
    for side in (-1, 1):
        parts.append(s.rope(steel, s.curve([(side * .13, .09, .372), (side * .17, .02, .40), (side * .165, -.03, .47)], count=5), .024, 5))
        parts.append(s.rope(yellow, [(side * .1655, -.018, .452), (side * .160, -.055, .525)], .036, 7))
    parts.append(s.turned(steel, [(0, -.05), (.035, -.05), (.035, .05), (0, .05)], 10, turn=(0, 90, 0)))
    return parts


def bogie():
    """The wheels at one side of one axle, about the rail's own middle, +x outward."""
    tread, hub, frame = p.plastic("tread", (.10, .30, .34), rough=.5), p.steel(.35), p.powder("under", (.05, .052, .06))
    outline = [(-.215, .115), (-.215, .185), (-.17, .225), (.17, .225), (.215, .185), (.215, .115), (.11, .02), (.10, -.105), (-.10, -.105), (-.11, .02)]
    parts = [s.move(s.plate(frame, [(y, z) for y, z in outline], .020, bevel=.004), (.085, 0, 0), (90, 0, 90))]

    def roller(at, r, wide, turn):
        parts.append(s.turned(tread, [(r * .62, -wide / 2), (r * .92, -wide / 2), (r, -wide * .32), (r, wide * .32), (r * .92, wide / 2), (r * .62, wide / 2)], 12, at, turn))
        parts.append(s.turned(hub, [(0, -wide * .30), (r * .64, -wide * .38), (r * .64, wide * .38), (r * .30, wide * .30), (0, wide * .56)], 8, at, turn))

    for y in (-.13, .13):
        roller((0, y, .160), .092, .055, (0, 90, 0))
    for y in (-.06, .06):
        roller((.030, y, -.094), .028, .05, (0, 90, 0))
    parts.append(s.rope(hub, [(-.03, -.13, .160), (.125, -.13, .160)], .030, 6))
    parts.append(s.rope(hub, [(-.03, .13, .160), (.125, .13, .160)], .030, 6))
    return parts


def train(kit, want):
    if not (want("coaster_lead") or want("coaster_car")):
        return
    one = (1, 1, 1)
    kit.piece("_bucket", bucket())
    kit.piece("_bar", lap_bar())
    kit.piece("_bogie", bogie())
    for name, lead in (("coaster_lead", True), ("coaster_car", False)):
        axles = (-.75, .80) if lead else (-.80, .80)
        clones = [("_bogie", (.5 * side, y, 0), 0 if side > 0 else 180, one) for side in (-1, 1) for y in axles]
        for row, y in enumerate((-.29, .60)):
            for side in (-1, 1):
                clones.append(("_bucket", (.30 * side, y, .30), 0, one))
                up = (row, side) in ((0, 1), (1, -1)) if lead else (row, side) != (1, 1)  # most were thrown up in the rush
                clones.append(("_bar", (.30 * side, y - .34, .36), (24 if up else -8, 0, 0), one))
        kit.piece(name, car(lead), clones)


def print_train(folder):
    from PIL import Image, ImageDraw

    from lived_in import prints

    red, yellow, white, navy, orange = (212, 28, 26), (250, 188, 30), (250, 246, 236), (18, 28, 66), (244, 112, 24)

    def star(d, x, y, r, fill, turn=-math.pi / 2, n=5, inner=.42):
        d.polygon([(x + math.cos(turn + math.pi * k / n) * r * (1 if k % 2 == 0 else inner), y + math.sin(turn + math.pi * k / n) * r * (1 if k % 2 == 0 else inner)) for k in range(2 * n)], fill=fill)

    def streaks(d, w, h, head, x1, colours, y0, spread, thick):
        """A comet's tail from `head` back to x1, fanning out."""
        for k, c in enumerate(colours):
            t = k - (len(colours) - 1) / 2
            top, low = [], []
            for i in range(41):
                f = i / 40
                x = head[0] + (x1 - head[0]) * f
                y = head[1] + (y0 - head[1]) * f ** 1.5 + t * spread * f ** 1.2 + math.sin(f * 5 + k) * 8 * f
                r = thick * (.35 + .65 * f)
                top.append((x, y - r))
                low.append((x, y + r))
            d.polygon(top + low[::-1], fill=c)

    for kind in ("lead", "car"):
        for hand in "lr":
            w, h = 2048, 512
            im = Image.new("RGBA", (w, h), (*red, 255))
            d = ImageDraw.Draw(im)
            d.rectangle((0, h - 92, w, h), fill=navy)
            d.rectangle((0, h - 106, w, h - 92), fill=yellow)
            head = (400 if kind == "lead" else 250, 330)
            streaks(d, w, h, head, w + 40, (yellow, white, orange, white, yellow), 150, 58, 23)
            star(d, *head, 92, yellow, -math.pi / 2 - .25)
            star(d, *head, 66, white, -math.pi / 2 - .25)
            if hand == "r":
                im = im.transpose(Image.FLIP_LEFT_RIGHT)
            x = 1120 if hand == "l" else w - 1120
            word = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            for off in ((-7, 7), (7, 7), (-7, -7), (7, -7), (0, 10)):
                prints.words(word, (x + off[0], 318 + off[1]), "COMET", "slab", 150, (*navy, 255), width=640)
            prints.words(word, (x, 318), "COMET", "slab", 150, (*white, 255), width=640)
            im.alpha_composite(word)
            im.save(folder / f"comet_{kind}_{hand}.png")
        im = Image.new("RGBA", (1024, 512), (*red, 255))  # the bonnet: its front is the picture's foot
        d = ImageDraw.Draw(im)
        d.polygon([(400, 0), (624, 0), (560, 512), (464, 512)], fill=white)
        d.polygon([(436, 0), (588, 0), (540, 512), (484, 512)], fill=navy)
        for side in (-1, 1):
            d.polygon([(512 + side * 130, 0), (512 + side * 170, 0), (512 + side * 84, 512), (512 + side * 66, 512)], fill=yellow)
        star(d, 512, 250, 118, yellow, math.pi / 2)
        star(d, 512, 250, 84, white, math.pi / 2)
        im.save(folder / f"comet_bonnet_{kind}.png")
    im = Image.new("RGBA", (1024, 512), (*red, 255))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 420, 1024, 512), fill=navy)
    d.rectangle((0, 406, 1024, 420), fill=yellow)
    d.rectangle((0, 150, 1024, 164), fill=yellow)
    prints.words(im, (512, 95), "EAT MY STARDUST", "slab", 84, (*white, 255), width=760)
    for k in range(3):
        star(d, 432 + 80 * k, 285, 40 if k == 1 else 28, yellow if k == 1 else white)
    im.save(folder / "comet_tail.png")


def prints(folder):
    print_train(folder)


CLOSE = {"_bucket": .8, "_bar": .8, "_bogie": .8}


def fill(kit, want):
    train(kit, want)
