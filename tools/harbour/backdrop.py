"""Everything past the edge of the map, none of it reachable.

South: the far side of Harbour Street, thirteen fronts that share nothing but
the rain, and the town climbing the hill behind them. North: the roads, with a
coaster lying off the pier, the breakwater arm and its light, a headland. West
and east: the port going on behind walls, fences and gates.

The street's edge already stops players (terrain.py `_edges`), so nothing here
collides. Pieces outside plan.BOUNDS go into the `far` meshes by themselves.
"""

from __future__ import annotations

import math
import random

from . import fronts
from .anchor import shopfront
from .containers import Local, painted
from .kit import Block, Face, chimney, glaze, pitched_roof
from .plan import PARTS, PI, SEA, STREET, T, WALK, K, cyl, deco, place, shaded, text, tube

STONE = "sandstone_trim"
WHITE = "timber_painted_white"
TAR = "timber_tarred"
OLD = "timber_weathered"
IRON = "steel_painted_dark"


class Front(Block):
    """A building seen from the street only: kit.Block without collision."""

    def __init__(self, *args, **kw):
        super().__init__(*args, **kw)
        for wall in self.walls.values():
            wall.surface = None

    def emit(self, sides="NWE"):
        for side in sides:
            self.walls[side].emit()

    def door(self, side, a0, a1, h=2.1, look=TAR, steps=1, light=True, trim=STONE, surround=True):
        """A shut panelled door over its doorsteps, a fanlight above it."""
        wall, f = self.walls[side], self.face[side]
        y0 = self.base + 0.17 * steps
        y1 = y0 + h
        top = y1 + (0.38 if light else 0.0)
        wall.holes.append((a0, a1, y0, top, False))
        d = -0.16
        f.box(a0, a1, y0, y1, d - 0.05, d, look, detail=False)
        mid = (a0 + a1) / 2
        for b0, b1 in ((a0 + 0.1, mid - 0.05), (mid + 0.05, a1 - 0.1)):
            for c0, c1 in ((0.16, 0.72), (0.86, h - 0.14)):
                f.box(b0, b1, y0 + c0, y0 + c1, d, d + 0.022, look, bevel=0.01)
        f.box(mid - 0.12, mid + 0.12, y0 + 0.76, y0 + 0.81, d, d + 0.03, "paint_yellow")
        f.box(a1 - 0.13, a1 - 0.07, y0 + 0.98, y0 + 1.04, d, d + 0.07, "paint_yellow")
        if light:
            K.pane(a0, a1, y1 + 0.05, top, f.plane - f.out * 0.17, wall.axis, f.out, False, "window_dark")
            f.box(a0, a1, y1, y1 + 0.06, d - 0.03, d + 0.04, WHITE)
        for k in range(steps):
            y = self.base + 0.17 * k
            f.box(a0 - 0.12, a1 + 0.12, y - 0.02, y + 0.17, -0.2, 0.26 * (steps - k), "kerb_stone", bevel=0.015, detail=False)
        if surround:
            for a in (a0 - 0.09, a1 + 0.09):
                f.pilaster(a, 0.16, y0, top, 0.06, trim, base=0.18)
            f.box(a0 - 0.26, a1 + 0.26, top, top + 0.17, -0.01, 0.1, trim, bevel=0.015)
            f.course(a0 - 0.32, a1 + 0.32, top + 0.17, 0.06, 0.2, trim)

    def lancet(self, side, mid, w, y0, y1, trim=STONE, pane="window_dark"):
        """A pointed window: a hole of brick steps behind a stone arch."""
        wall, f = self.walls[side], self.face[side]
        a0, a1 = mid - w / 2, mid + w / 2
        n = 6
        rise = w * 0.9
        # The arch: two arcs struck from the opposite springing.
        def half(y):
            return math.sqrt(max(0.0, w * w - (y - y1) ** 2)) - w / 2
        wall.holes.append((a0, a1, y0, y1, False))
        for k in range(n):
            q0, q1 = y1 + rise * 0.96 * k / n, y1 + rise * 0.96 * (k + 1) / n
            h = max(0.03, half(q1))
            wall.holes.append((mid - h, mid + h, q0, q1, False))
        K.pane(a0, a1, y0, y1 + rise, f.plane - f.out * 0.18, wall.axis, f.out, False, pane)
        for s in (-1, 1):
            pts = [(mid + s * half(y1 + rise * t), y1 + rise * t) for t in (0.0, 0.25, 0.5, 0.75, 0.96)]
            pts = [(mid + s * w / 2, y0 + 0.02)] + pts
            for (p, q), (r, t) in zip(pts, pts[1:]):
                o = s * 0.14
                f.hull([(x, y, d) for x, y in ((p - s * 0.03, q), (p + o, q), (r - s * 0.03, t), (r + o, t)) for d in (-0.1, 0.045)], trim)
        f.hull([(mid + u, y1 + rise + v, d) for u, v in ((-0.12, -0.05), (0.12, -0.05), (0.09, 0.2), (-0.09, 0.2)) for d in (-0.1, 0.06)], trim)
        f.box(mid - 0.02, mid + 0.02, y0, y1 + rise * 0.8, -0.16, -0.12, IRON)
        for y in [y0 + (y1 - y0) * i / 4 for i in range(1, 5)]:
            f.box(a0, a1, y - 0.012, y + 0.012, -0.16, -0.125, IRON)
        f.sill(a0, a1, y0, trim, h=0.14, d=0.12)


def sash(f, a0, a1, y0, y1, pane="window_dark", bars=(2, 2), d=0.012, look=WHITE, dress=None):
    """A window on a wall's face, for walls nobody comes near: a room behind
    glass, a frame, glazing bars and a sill."""
    from .plan import K
    K.pane(a0, a1, y0, y1, f.plane + f.out * d, f.axis, f.out, False, "window_dark")
    glaze(f, a0, a1, y0, y1, d, dress, pane, bars=0.036)
    for i in range(1, bars[0]):
        a = a0 + (a1 - a0) * i / bars[0]
        f.box(a - 0.014, a + 0.014, y0, y1, d, d + 0.03, look)
    for i in range(1, bars[1]):
        y = y0 + (y1 - y0) * i / bars[1]
        f.box(a0, a1, y - 0.016, y + 0.016, d, d + 0.035, look)
    f.frame(a0, a1, y0, y1, look, back=-0.01)
    f.sill(a0 - 0.05, a1 + 0.05, y0)


def bracket_lamp(f, a, y, on=False, reach=0.55):
    """A swan-neck lamp over a sign or door."""
    f.tube([(a, y, 0.0), (a, y + 0.22, 0.12), (a, y + 0.24, reach * 0.7), (a, y + 0.05, reach)], 0.016, IRON, sides=6)
    f.hull([(a + r * math.cos(t), y + h, reach + r * math.sin(t)) for r, h in ((0.05, 0.08), (0.17, -0.07)) for t in
            [PI * k / 4 for k in range(8)]], "paint_green")
    if on:
        f.hull([(a + 0.1 * math.cos(t), y + h, reach + 0.1 * math.sin(t)) for h in (-0.1, -0.06) for t in
                [PI * k / 3 for k in range(6)]], "lamp_warm")
        from .plan import light
        x, yy, z = f.point(a, y - 0.2, reach)
        light(x, yy, z, 0.8, (1.0, 0.78, 0.5), 5.0, False, size=0.04)


def smoke_stain(f, a, y, w, h, look, seed=0):
    """Soot licked up a wall over an opening."""
    rng = random.Random(seed)
    cols = 6
    verts, mix = [], []
    for r, (fy, k) in enumerate(((0.0, 1.0), (0.35, 0.85), (0.7, 0.45), (1.0, 0.0))):
        for i in range(cols + 1):
            u = i / cols * 2 - 1
            spread = 1.0 + 0.25 * fy
            verts.append(f.point(a + u * w / 2 * spread, y + h * fy * rng.uniform(0.85, 1.1), 0.005))
            mix.append((0.02, 0.019, 0.018, 0.95 * k * max(0.0, 1 - abs(u) ** 3) * rng.uniform(0.8, 1.0), 1.1))
    faces = [(r * (cols + 1) + i, r * (cols + 1) + i + 1, (r + 1) * (cols + 1) + i + 1, (r + 1) * (cols + 1) + i)
             for r in range(3) for i in range(cols)]
    n = f.point(0, 0, 1.0)
    o = f.point(0, 0, 0.0)
    shaded(look, verts, faces, mix, tuple(p - q for p, q in zip(n, o)), False)


# --- The far side of Harbour Street ------------------------------------------------------
def kiln_house():
    """The end of the south lane: a tarred smokehouse, gable on, its louvred
    ridge vent and slatted gable black with a century of oak smoke."""
    x0, x1, z = -42.6, -35.4, 26.0
    b = Front(x0, x1, z, z + 10, 4.7, "brick_warehouse")
    f = b.face["N"]
    f.course(x0, x1, STREET, 0.45, 0.07, "kerb_stone", cuts=((-39.9, -37.7),))
    # Tall kiln doors, tarred, in a brick arch.
    wall = b.walls["N"]
    wall.holes.append((-39.9, -37.7, STREET, 2.75, False))
    f.arch(-39.9, -37.7, 2.75, rise=0.22)
    f.box(-39.9, -37.7, STREET, 2.75, -0.24, -0.2, TAR, detail=False)
    f.boarded_door(-39.88, -38.82, 0.06, 2.72, -0.2, TAR)
    f.boarded_door(-38.78, -37.72, 0.06, 2.72, -0.2, TAR)
    f.box(-39.3, -38.3, 1.28, 1.36, -0.15, -0.11, IRON)
    for a in (-41.6, -36.9):
        louvre(b, "N", a, a + 0.9, 2.5, 3.9)
    f.text("SMOKED  FISH", -38.8, 3.75, 0.014, 0.42, "paint_cream", depth=0.0)
    smoke_stain(f, -38.8, 2.85, 2.4, 1.7, "brick_warehouse", 3)
    b.emit("NE")
    pitched_roof(x0, x1, z, z + 10, 4.7, 8.6, "z", look="roof_slate", gable=TAR, verge=TAR, collide=False)
    # Slats across the boarded gable.
    for k in range(9):
        y = 5.1 + k * 0.3
        h = (8.6 - y) / 3.9 * 3.6 - 0.35
        if h > 0.2:
            f.hull([(-39.0 + u * h, y + v, d) for u in (-1, 1) for v, d in ((0.0, 0.1), (0.2, 0.01), (0.03, 0.12), (0.23, 0.03))], TAR)
    # The ridge vent, its own small roof over open louvres.
    for z0 in (27.2, 31.2):
        deco(-39.7, -38.3, 8.0, 8.75, z0, z0 + 2.6, TAR)
        for y in (8.85, 9.0, 9.15, 9.3):
            deco(-39.78, -38.22, y, y + 0.05, z0 - 0.05, z0 + 2.65, TAR)
        pitched_roof(-39.8, -38.2, z0, z0 + 2.6, 9.4, 9.95, "z", look="roof_slate", gable=TAR, verge=TAR, collide=False)


def louvre(b, side, a0, a1, y0, y1, frame=TAR, blade=TAR):
    wall, f = b.walls[side], b.face[side]
    wall.holes.append((a0, a1, y0, y1, False))
    f.box(a0, a1, y0, y1, -0.3, -0.26, "paint_black", detail=False)
    n = max(3, round((y1 - y0) / 0.16))
    for i in range(n):
        y = y0 + (y1 - y0) * i / n
        f.hull([(a, y + v, d) for a in (a0, a1) for v, d in ((0.0, 0.02), (0.02, 0.02), (0.15, -0.2), (0.17, -0.2))], blade)
    f.frame(a0, a1, y0, y1, frame, w=0.07, d=0.12, back=0.09)
    f.sill(a0, a1, y0, "kerb_stone")


def net_makers_house():
    """A two-up two-down in ochre render: a scrubbed doorstep, a boot scraper,
    lace in the window, somebody home upstairs."""
    x0, x1, z = -35.4, -30.2, 26.0
    b = Front(x0, x1, z, z + 8, 5.6, "render_ochre")
    b.door("N", -34.9, -34.0, look="timber_painted_green", steps=2)
    b.window("N", -33.1, -31.2, 0.95, 2.35, dress="nets", frame=WHITE, panes=(3, 4))
    b.window("N", -34.8, -33.9, 3.45, 4.95, dress="blind", frame=WHITE, panes=(2, 4))
    b.window("N", -32.4, -31.5, 3.45, 4.95, dress="lamp", frame=WHITE, panes=(2, 4))
    f = b.face["N"]
    f.course(x0, x1, STREET, 0.38, 0.035, "render_grey", cuts=((-35.05, -33.85),))
    f.gutter(x0, x1, 5.6)
    f.downpipe(x1 - 0.2, STREET, 5.5)
    # A window box, dead since the spring.
    f.box(-33.05, -31.25, 0.72, 0.92, 0.09, 0.3, "timber_painted_green", bevel=0.01)
    b.emit()
    pitched_roof(x0, x1, z, z + 8, 5.6, 8.3, "x", gable="render_ochre", verge=WHITE, collide=False)
    chimney(x0 + 0.35, z + 4, 7.6, 9.7, pots=4, l=1.5)


def bomb_gap():
    """What was number nine: hoarding across the gap, and over it the next
    houses' party walls with its fireplaces and wallpaper still on them."""
    x0, x1, z = -30.2, -24.6, 26.0
    rng = random.Random(9)
    f = Face("x", z, -1)
    # The stump of its front wall under the hoarding, then the hoarding: sheets on posts, one pulled aside.
    a = x0 + 0.02
    k = 0
    while a < x1 - 0.1:
        w = min(1.22, x1 - a)
        h = 2.44 + rng.uniform(-0.03, 0.05)
        tilt = rng.uniform(-0.03, 0.03)
        look = ("timber_painted_blue", "timber_weathered", "timber_painted_green", "timber_weathered", "timber_painted_blue")[k % 5]
        f.hull([(a + 0.01, 0.04, 0.0), (a + w - 0.01, 0.04 + tilt * 0.3, 0.0), (a + 0.01 + tilt, h, 0.02), (a + w - 0.01 + tilt, h + tilt, 0.02),
                (a + 0.01, 0.04, 0.02), (a + w - 0.01, 0.04 + tilt * 0.3, 0.02), (a + 0.01 + tilt, h, 0.04), (a + w - 0.01 + tilt, h + tilt, 0.04)], look, detail=False)
        f.box(a - 0.05, a + 0.05, 0.0, 2.6, -0.12, -0.02, "timber_weathered")
        a += w
        k += 1
    for y in (0.5, 1.9):
        f.box(x0, x1, y, y + 0.1, -0.1, -0.01, "timber_weathered", detail=False)
    # Behind: the plot, its rubble, the back wall standing to one storey.
    verts, mix = [], []
    nx, nz = 8, 9
    for j in range(nz + 1):
        for i in range(nx + 1):
            u, v = i / nx, j / nz
            h = 0.5 + 1.6 * v + 0.9 * math.sin(u * 5 + v * 3) * v + rng.uniform(-0.2, 0.2)
            verts.append((x0 + (x1 - x0) * u, h, z + 0.6 + 9.0 * v))
            mix.append((0.1, 0.11, 0.07, 0.5 * rng.random(), 1.0))
    faces = [(j * (nx + 1) + i, (j + 1) * (nx + 1) + i, (j + 1) * (nx + 1) + i + 1, j * (nx + 1) + i + 1) for j in range(nz) for i in range(nx)]
    shaded("crater_rubble", verts, faces, mix, (0, 1, 0), False)
    for k in range(9):
        a0 = x0 + (x1 - x0) * k / 9
        deco(a0, a0 + (x1 - x0) / 9, STREET, 3.2 + rng.uniform(-0.4, 1.9) * (1 if k not in (3, 4) else -0.6), z + 9.3, z + 9.6, "brick_warehouse")
    # The party walls: plaster in two colours, joist holes, a fireplace on each floor.
    for face, side in ((Face("z", x0, 1), 1), (Face("z", x1, -1), -1)):
        lo, hi = z + 0.4, z + 7.6
        face.box(lo, hi, 0.4, 2.9, 0.0, 0.03, "plaster_dado", detail=False)
        face.box(lo, hi - 0.8 * (side < 0), 3.15, 5.3, 0.0, 0.03, "render_pink" if side > 0 else "plaster_painted_light", detail=False)
        for i in range(9):
            q = lo + 0.3 + i * 0.8
            face.box(q, q + 0.09, 2.92, 3.12, 0.0, 0.34 * rng.random() ** 2 + 0.01, "timber_tarred")
        for y in (0.6, 3.2):
            face.box(z + 3.2, z + 4.9, y, y + (2.3 if y < 1 else 2.0), 0.0, 0.22, "brick_warehouse", detail=False)
            face.box(z + 3.6, z + 4.5, y, y + 0.85, 0.2, 0.225, "paint_black")
            face.box(z + 3.4, z + 4.7, y + 0.98, y + 1.06, 0.2, 0.36, WHITE, bevel=0.01)
    # Raking shores holding the neighbours up.
    from .hard import beam
    for a, b_ in (((x0 + 0.05, 5.0, z + 1.4), (x0 + 3.6, 0.9, z + 1.4)), ((x1 - 0.05, 4.6, z + 2.6), (x1 - 3.0, 1.0, z + 2.6)),
                  ((x0 + 0.1, 4.3, z + 0.9), (x1 - 0.1, 4.3, z + 0.9))):
        beam(a, b_, 0.22, 0.22, "timber_weathered")
    for x, y0, y1, q in ((x0 + 0.05, 3.4, 5.6, z + 0.9), (x1 - 0.05, 3.4, 5.6, z + 0.9), (x0 + 0.05, 4.2, 5.9, z + 1.4), (x1 - 0.05, 3.8, 5.4, z + 2.6)):
        deco(x - 0.05, x + 0.05, y0, y1, q - 0.16, q + 0.16, "timber_weathered")  # the wall plates they bear on


def mission():
    """The Fishermen's Mission: rock-faced sandstone, a bellcote, three lancets
    over a porch, and the high walk's steps up to it."""
    x0, x1, z = -13.0, -5.6, 33.0
    b = Front(x0, x1, z, z + 14, 5.4, STONE, looks={"N": STONE})
    f = b.face["N"]
    mid = (x0 + x1) / 2
    b.lancet("N", mid - 2.35, 0.62, 1.5, 3.3)
    b.lancet("N", mid + 2.35, 0.62, 1.5, 3.3)
    f.course(x0, x1, STREET, 0.75, 0.09, "kerb_stone", cuts=((mid - 1.35, mid + 1.35),))
    f.course(x0, x1, 4.55, 0.1, 0.06, "kerb_stone")
    f.quoins(x0, 1, 0.75, 5.4, "kerb_stone", seed=4)
    f.quoins(x1, -1, 0.75, 5.4, "kerb_stone", seed=7)
    for a in (x0 + 0.35, x1 - 0.35):  # buttresses with weathered offsets
        f.hull([(a + u, y, d) for u in (-0.26, 0.26) for y, d in ((0.0, 0.62), (2.2, 0.62), (2.6, 0.34), (4.2, 0.34), (4.6, 0.0), (0.0, 0.0))], STONE, detail=False)
    # The porch: a steep stone hood over double doors, an iron lamp.
    f.box(mid - 1.35, mid - 0.95, STREET, 2.75, 0.0, 0.5, "kerb_stone", detail=False)
    f.box(mid + 0.95, mid + 1.35, STREET, 2.75, 0.0, 0.5, "kerb_stone", detail=False)
    f.box(mid - 0.95, mid + 0.95, STREET, 2.95, 0.02, 0.06, TAR, detail=False)
    f.boarded_door(mid - 0.93, mid - 0.02, 0.45, 2.6, 0.06, "timber_painted_red")
    f.boarded_door(mid + 0.02, mid + 0.93, 0.45, 2.6, 0.06, "timber_painted_red")
    f.hull([(mid + u, y, d) for u, y in ((-1.55, 2.7), (1.55, 2.7), (0.0, 4.35)) for d in (0.0, 0.62)], "kerb_stone", detail=False)
    f.hull([(mid + u, y, d) for u, y in ((-1.1, 2.72), (1.1, 2.72), (0.0, 3.9)) for d in (0.6, 0.635)], STONE)
    f.text("1887", mid, 2.95, 0.65, 0.3, "kerb_stone", depth=0.02)
    f.text("FISHERMEN'S  MISSION", mid, 4.7, 0.022, 0.36, "paint_cream", depth=0.0)
    b.emit()
    pitched_roof(x0, x1, z, z + 14, 5.4, 10.4, "z", gable=STONE, verge="kerb_stone", collide=False)
    # Three stepped lancets and a quatrefoil in the gable; shutters up inside two of them.
    g = Face("x", z, -1)
    for a, h in ((mid - 0.75, 6.7), (mid, 7.4), (mid + 0.75, 6.7)):
        g.box(a - 0.26, a + 0.26, 5.5, h, 0.0, 0.02, "glass_dark", detail=False)
        g.hull([(a + u, y, d) for u, y in ((-0.26, h), (0.26, h), (0.0, h + 0.5)) for d in (0.0, 0.02)], "glass_dark")
        for s in (-1, 1):
            g.box(a + s * 0.3 - 0.06, a + s * 0.3 + 0.06, 5.45, h, 0.0, 0.06, "kerb_stone")
            g.hull([(a + s * u, y, d) for u, y in ((0.24, h), (0.38, h), (0.0, h + 0.48), (0.0, h + 0.68)) for d in (0.0, 0.06)], "kerb_stone")
        for y in (5.9, 6.3, 6.7):
            if y < h:
                g.box(a - 0.26, a + 0.26, y - 0.012, y + 0.012, 0.02, 0.03, IRON)
    g.box(mid - 1.2, mid + 1.2, 5.38, 5.48, 0.0, 0.12, "kerb_stone", bevel=0.02)
    # The bellcote.
    for s in (-1, 1):
        deco(mid + s * 0.48 - 0.15, mid + s * 0.48 + 0.15, 9.7, 11.7, z - 0.05, z + 0.55, "kerb_stone")
    deco(mid - 0.7, mid + 0.7, 9.6, 10.1, z - 0.1, z + 0.6, "kerb_stone", bevel=0.03)
    PARTS.append({"kind": "hull", "look": "kerb_stone", "points": [(mid + u, y, q) for u, y in ((-0.75, 11.7), (0.75, 11.7), (0.0, 12.7)) for q in (z - 0.12, z + 0.62)]})
    cyl(mid, 10.85, 11.3, z + 0.25, 0.24, "paint_green", sides=12)
    tube([(mid, 12.6, z + 0.25), (mid, 13.4, z + 0.25)], 0.03, IRON, detail=False)
    tube([(mid - 0.24, 13.15, z + 0.25), (mid + 0.24, 13.15, z + 0.25)], 0.03, IRON, detail=False)


def bakery():
    """A baker's in faded pink: a red front with its blind half down, flour
    sacks' chute, a tall oven chimney."""
    x0, x1, z = -5.6, 0.2, 33.0
    b = Front(x0, x1, z, z + 9, 6.9, "render_pink")
    f = b.face["N"]
    shopfront(f, x0 + 0.4, x1 - 1.35, 3, "timber_painted_red", "timber_painted_red", "HALLORAN  BAKER", "paint_cream",
              door=(-3.9, -2.75), dress=("notices", "bare", "blind"))
    f.box(-3.86, -2.84, WALK, 2.7, 0.0, 0.03, "timber_painted_red", detail=False)
    f.box(-3.66, -3.04, 1.05, 2.45, 0.03, 0.045, "glass_dark")
    f.box(-3.66, -3.04, 0.35, 0.9, 0.03, 0.05, "timber_painted_red", bevel=0.012)
    b.door("N", -0.98, -0.12, look="timber_painted_black", steps=1)
    for a in (-5.0, -3.1, -1.2):
        b.window("N", a, a + 0.95, 4.0, 5.75, dress={-5.0: "one", -3.1: "nets", -1.2: "crack"}[a], frame=WHITE, panes=(2, 2), lintel=None)
        # Moulded surrounds with keystones, as render fronts have.
        for s0, s1 in ((a - 0.13, a), (a + 0.95, a + 1.08)):
            f.box(s0, s1, 4.0, 5.87, 0.0, 0.035, "render_white")
        f.box(a - 0.13, a + 1.08, 5.75, 5.9, 0.0, 0.035, "render_white")
        f.hull([(a + 0.475 + u, y, d) for u, y in ((-0.08, 5.72), (0.08, 5.72), (-0.12, 6.0), (0.12, 6.0)) for d in (0.0, 0.07)], "render_white")
    f.course(x0, x1, 6.35, 0.1, 0.1, "render_white")
    f.course(x0, x1, 6.45, 0.12, 0.2, "render_white")
    f.box(x0, x1, 6.57, 7.25, -0.3, 0.0, "render_pink", detail=False)
    f.course(x0, x1, 7.25, 0.09, 0.05, STONE)
    f.downpipe(x0 + 0.14, WALK, 6.4)
    # The torn shop blind, on its arms.
    for a0, a1, drop in ((-5.15, -4.0, 0.0), (-4.0, -2.95, 0.1), (-2.95, -2.1, 0.42)):
        f.hull([(a, y, d) for a, k in ((a0, 0), (a1, 1)) for y, d in ((3.32, 0.32), (3.35, 0.32), (2.72 - drop * k, 1.05 - drop * 0.6 * k), (2.75 - drop * k, 1.05 - drop * 0.6 * k))],
               "timber_painted_white" if a0 != -4.0 else "timber_painted_red")
    for a in (-5.15, -2.1):
        f.tube([(a, 2.75, 0.05), (a, 2.75, 1.05)], 0.012, IRON, sides=5)
    b.emit()
    pitched_roof(x0, x1, z + 0.3, z + 9, 6.6, 9.0, "x", gable="render_pink", verge=WHITE, collide=False)
    chimney(x1 - 0.5, z + 5.5, 7.5, 12.4, look="brick_warehouse", w=0.9, l=0.9, pots=1)


def burnt_house():
    """Burnt out in the shelling: windows like eye sockets, the roof down to
    its rafters, the sky through the top floor."""
    x0, x1, z = 0.2, 6.2, 33.0
    b = Front(x0, x1, z, z + 9, 6.7, "brick_warehouse")
    f = b.face["N"]
    wall = b.walls["N"]
    holes = [(0.75, 1.75, 0.95, 2.6), (4.55, 5.65, 0.95, 2.6), (0.85, 1.75, 3.9, 5.5), (2.75, 3.65, 3.9, 5.5), (4.65, 5.55, 3.9, 5.5),
             (2.7, 3.7, 0.17, 2.75)]
    for i, (a0, a1, y0, y1) in enumerate(holes):
        wall.holes.append((a0, a1, y0, y1, False))
        if y0 > 0.5:
            f.sill(a0, a1, y0)
        f.lintel(a0, a1, y1, h=0.24)
        smoke_stain(f, (a0 + a1) / 2, y1 + 0.02, a1 - a0 + 0.5, 1.5 if y0 < 3 else 1.1, "brick_warehouse", 20 + i)
        # Charred frame ends still in the reveal.
        f.box(a0, a0 + 0.06, y0, y0 + (y1 - y0) * (0.4 + 0.12 * i), -0.2, -0.13, "paint_black")
        f.hull([(a0, y1 - 0.07, d) for d in (-0.2, -0.13)] + [(a0 + (a1 - a0) * 0.8, y1 - 0.3 - 0.1 * (i % 3), d) for d in (-0.2, -0.13)]
               + [(a0, y1, d) for d in (-0.2, -0.13)] + [(a0 + (a1 - a0) * 0.8, y1 - 0.24 - 0.1 * (i % 3), d) for d in (-0.2, -0.13)], "paint_black")
    # The parapet is gone over the right-hand window: brick steps against the sky.
    rng = random.Random(41)
    for i in range(12):
        a = 3.5 + i * 0.225
        drop = 0.15 + 1.1 * math.sin(PI * (i + 0.7) / 12.5) * rng.uniform(0.75, 1.1)
        wall.holes.append((a, min(a + 0.225, x1), 6.7 - round(drop / 0.075) * 0.075, 6.8, False))
    f.course(x0, 3.5, 6.1, 0.12, 0.08)
    f.course(x0, x1, 3.35, 0.12, 0.05)
    # Boards over the way in.
    f.boards(2.7, 3.7, 0.2, 2.6, seed=77, d=-0.05)
    f.box(2.75, 3.65, 0.17, 0.3, -0.3, 0.12, "kerb_stone", bevel=0.015)
    b.emit("NWE")
    # Inside: a black room, a floor half down, daylight above it.
    deco(x0 + T, x1 - T, STREET, 3.2, z + 3.4, z + 3.6, "timber_tarred")
    deco(x0 + T, x1 - T, STREET, 0.3, z + T, z + 3.4, "crater_rubble", faces="top")
    deco(x0 + T, x0 + 2.4, 3.2, 3.4, z + T, z + 3.6, "timber_tarred")
    deco(x0 + T, x1 - T, 3.4, 6.2, z + 8.4, z + 8.6, "brick_warehouse")
    from .hard import beam
    for i in range(5):
        a = x0 + 2.6 + i * 0.6
        beam((a, 3.3, z + 0.3), (a + rng.uniform(-0.3, 0.3), 3.3 - rng.uniform(0.0, 1.6), z + 3.2), 0.07, 0.2, "timber_tarred")
    # Rafters: some whole, some snapped, and the ridge between the two that hold it.
    for i in range(10):
        a = x0 + 0.35 + i * 0.6
        ridge = 9.2
        for s, foot in ((1, z + 0.2), (-1, z + 8.8)):
            t = 1.0 if i in (0, 1, 2, 7, 9) else rng.uniform(0.25, 0.75)
            if s > 0 and i in (5, 6):
                t = 0.18
            top = (a, 6.5 + (ridge - 6.5) * t, foot + s * 4.3 * t)
            beam((a, 6.5, foot), top, 0.06, 0.15, "timber_tarred")
    beam((x0 + 0.2, 9.25, z + 4.5), (x0 + 2.0, 9.22, z + 4.5), 0.06, 0.24, "timber_tarred")
    beam((x0 + 4.4, 9.2, z + 4.5), (x1 - 0.1, 9.25, z + 4.5), 0.06, 0.24, "timber_tarred")
    for y, zz in ((7.2, z + 1.35), (7.9, z + 2.45), (8.5, z + 3.4)):
        beam((x0 + 0.2, y, zz), (x0 + 2.2, y + 0.02, zz), 0.05, 0.05, "timber_tarred", True)
    chimney(x0 + 0.5, z + 4.4, 6.0, 10.6, pots=3, l=1.3)


def bank():
    """The savings bank, sold up and turned net shop: a carved stone front of
    four half-columns, its strong name over a painted board, nets for blinds."""
    x0, x1, z = 6.2, 13.0, 33.0
    b = Front(x0, x1, z, z + 9, 7.7, STONE)
    f = b.face["N"]
    f.course(x0, x1, STREET, 0.7, 0.16, "kerb_stone", cuts=((9.05, 10.15),))
    wall = b.walls["N"]
    for a0, a1 in ((6.95, 8.35), (10.85, 12.25)):
        b.window("N", a0, a1, 1.15, 3.35, dress="bare" if a0 < 9 else "blackout", frame="timber_painted_green", panes=(3, 2), lintel=None)
        f.arch(a0, a1, 3.35, rise=0.12, h=0.3, look="kerb_stone", d=0.05)
        f.box(a0, a1, 0.7, 1.05, 0.0, 0.05, "kerb_stone", detail=False)
    b.door("N", 9.12, 10.08, h=2.45, look="timber_painted_green", steps=2, trim="kerb_stone")
    for i, a in enumerate((6.62, 8.72, 10.48, 12.58)):  # half-columns on pedestals
        f.box(a - 0.27, a + 0.27, 0.0, 0.95, 0.0, 0.34, "kerb_stone", bevel=0.02)
        n = 10
        for y0, y1, r0, r1 in ((0.95, 1.08, 0.25, 0.25), (1.08, 5.1, 0.205, 0.175), (5.1, 5.22, 0.2, 0.22)):
            f.hull([(a + r * math.cos(PI * k / n), y, 0.02 + r * math.sin(PI * k / n)) for y, r in ((y0, r0), (y1, r1)) for k in range(n + 1)], STONE, detail=False)
        f.box(a - 0.27, a + 0.27, 5.22, 5.4, 0.0, 0.3, "kerb_stone", bevel=0.02)
        for s in (-1, 1):  # volutes
            f.tube([(a + s * 0.21, 5.2, 0.0), (a + s * 0.21, 5.2, 0.27)], 0.07, "kerb_stone", sides=10)
    f.course(x0, x1, 5.4, 0.22, 0.24, STONE)
    f.course(x0, x1, 5.62, 0.52, 0.18, STONE)
    f.text("HARBOUR  SAVINGS  BANK", (x0 + x1) / 2, 5.75, 0.196, 0.32, "paint_black", depth=0.0)
    f.course(x0 - 0.05, x1, 6.14, 0.1, 0.36, "kerb_stone")
    f.course(x0 - 0.08, x1, 6.24, 0.1, 0.46, "kerb_stone")
    f.box(x0, x1, 6.34, 7.7, -0.3, -0.02, STONE, detail=False)
    for i in range(9):  # the balustrade
        a = x0 + 0.5 + i * 0.72
        f.box(a - 0.09, a + 0.09, 6.42, 7.2, -0.02, 0.1, "kerb_stone", bevel=0.03)
    f.course(x0, x1, 7.2, 0.16, 0.18, "kerb_stone")
    f.box(9.0, 10.2, 7.36, 8.25, -0.3, 0.12, "kerb_stone", bevel=0.03, detail=False)
    f.text("1902", 9.6, 7.6, 0.14, 0.36, IRON, depth=0.0)
    # The new trade's board, hung crooked across the old stone, and floats and nets round the window.
    c = [(8.0, 3.98), (11.2, 4.06), (11.19, 4.6), (7.99, 4.52)]
    f.hull([(a, y, d) for a, y in c for d in (0.24, 0.28)], "timber_painted_blue", detail=False)
    f.text("NETS  LINES  TWINE", 9.6, 4.17, 0.292, 0.3, "paint_cream", depth=0.0)
    rng = random.Random(12)
    for k in range(13):
        a = 6.95 + 1.4 * k / 12
        f.tube([(a, 3.3, 0.02), (a + 0.05, 2.5 + 0.35 * math.sin(k * 1.3), 0.06), (a + rng.uniform(-0.1, 0.1), 1.95 + 0.4 * abs(k - 6) / 6, 0.07)], 0.007, "rope_tan", sides=3)
    for k in range(4):
        y = 2.2 + 0.28 * k
        f.tube([(6.95 + 1.4 * i / 8, y - 0.2 * math.sin(PI * i / 8) * (1 - k * 0.2), 0.055) for i in range(9)], 0.007, "rope_tan", sides=3)
    for a, y in ((7.1, 1.98), (7.45, 2.02), (7.85, 1.95), (8.2, 2.05)):
        f.hull([(a + 0.105 * math.sin(p) * math.cos(t), y + 0.105 * math.cos(p), 0.14 + 0.105 * math.sin(p) * math.sin(t))
                for p in (0.0, 0.6, 1.2, 1.94, 2.54, PI) for t in [2 * PI * i / 10 for i in range(10 if 0.0 < p < PI else 1)]], "paint_orange")
        PARTS[-1] |= {"kind": "smooth_hull", "levels": 0}
    b.emit()
    deco(x0, x1, 6.3, 6.4, z, z + 9, "roof_felt", faces="top")


def post_office():
    """The corner by the bus shelter: three storeys of grey render and
    sandstone, its front on the square, its side on Smokehouse Row."""
    x0, x1, z0, z1 = 13.0, 18.4, 25.0, 34.0
    b = Front(x0, x1, z0, z1, 9.2, "render_cream")
    w = b.face["W"]
    shopfront(w, 26.6, 31.9, 3, "timber_painted_black", "timber_painted_red", "POST  OFFICE", "paint_cream", door=(28.5, 30.0), dress=("notices", "bare", "tape"))
    w.box(28.62, 29.88, WALK, 2.7, 0.0, 0.03, "timber_painted_black", detail=False)
    for a0, a1 in ((28.72, 29.2), (29.3, 29.78)):
        w.box(a0, a1, 1.1, 2.4, 0.03, 0.045, "glass_dark")
        w.box(a0, a1, 0.35, 0.95, 0.03, 0.05, "timber_painted_black", bevel=0.012)
    for y0, y1, pane in ((4.1, 5.8, "window_curtain"), (6.7, 8.1, "window_dark")):
        for i, a in enumerate((26.3, 28.8, 31.2)):
            b.window("W", a, a + 1.0, y0, y1, pane=pane, dress="lamp" if (i, y0) == (2, 4.1) else None, frame=WHITE, panes=(2, 4))
    n = b.face["N"]
    b.window("N", 14.4, 16.6, 1.1, 2.7, pane="window_dark", frame="timber_painted_black", panes=(4, 2))
    for y0, y1 in ((4.1, 5.8), (6.7, 8.1)):
        for a in (13.9, 16.3):
            b.window("N", a, a + 1.0, y0, y1, pane="window_curtain", frame=WHITE, panes=(2, 4))
    for f, a0, a1 in ((w, z0, z1), (n, x0, x1)):
        f.course(a0, a1, STREET, 0.5, 0.06, "kerb_stone", cuts=((28.4, 30.1),) if f is w else ())
        f.course(a0, a1, 3.62, 0.14, 0.09)
        f.course(a0, a1, 8.6, 0.12, 0.12)
        f.course(a0, a1, 8.72, 0.14, 0.24)
        f.box(a0, a1, 8.86, 9.6, -0.3, 0.0, "render_cream", detail=False)
        f.course(a0, a1, 9.6, 0.1, 0.05)
    w.quoins(z0, 1, 0.5, 8.6, seed=8)
    n.quoins(x0, 1, 0.5, 8.6, seed=8)
    n.downpipe(x1 - 0.2, STREET, 8.6)
    # The clock, stopped at the time of the first shell.
    for a, y, r, d, look in ((25.72, 5.35, 0.42, 0.5, "paint_black"), (25.72, 5.35, 0.36, 0.52, "paint_cream")):
        w.hull([(a + r * math.cos(PI * k / 10), y + r * math.sin(PI * k / 10), dd) for k in range(20) for dd in (d - 0.2, d)], look)
    w.box(25.68, 25.76, 5.3, 5.4, 0.0, 0.32, IRON)
    for ang, ln in ((0.35, 0.26), (2.2, 0.19)):
        w.hull([(25.72 + s * 0.012 * math.cos(ang) + q * math.sin(ang), 5.35 - s * 0.012 * math.sin(ang) + q * math.cos(ang), d) for s in (-1, 1) for q in (-0.04, ln) for d in (0.522, 0.53)], "paint_black")
    b.emit("NWE")
    deco(x0, x1, 8.8, 8.9, z0, z1, "roof_felt", faces="top")
    chimney(x1 - 0.4, z0 + 4.5, 8.5, 11.4, pots=4, l=1.6)


def big_smokehouse():
    """Harker's: a long tarred-brick kipper works with a loading bank, five
    louvred kiln vents along the ridge and a stub of iron stack."""
    x0, x1, z = 18.4, 27.0, 25.0
    b = Front(x0, x1, z, z + 11, 5.1, "brick_warehouse")
    f = b.face["N"]
    wall = b.walls["N"]
    base = 0.42
    for i, (a0, a1) in enumerate(((19.0, 20.5), (21.5, 23.3))):
        wall.holes.append((a0, a1, STREET, 2.9, False))
        f.box(a0, a1, STREET, 2.9, -0.27, -0.23, "paint_black", detail=False)
        f.arch(a0, a1, 2.9)
    f.boarded_door(19.02, 20.48, base, 2.88, -0.23, "timber_painted_green")
    # The second door slid half back on its rail: dark, tenter rails and hooks inside.
    f.boarded_door(22.35, 23.95, base, 2.95, 0.03, "timber_painted_green")
    f.box(21.2, 24.3, 3.18, 3.26, 0.0, 0.09, IRON, detail=False)
    for y in (1.7, 2.05, 2.4):
        f.tube([(21.5, y, -0.18), (22.4, y, -0.18)], 0.018, "timber_weathered", sides=5)
        for k in range(6):
            a = 21.58 + k * 0.14
            f.hull([(a + u, y + v, d) for u, v in ((-0.025, -0.02), (0.025, -0.02), (0.035, -0.14), (-0.035, -0.14), (0.0, -0.27)) for d in (-0.19, -0.17)], "paint_yellow")
    for a in (24.7, 25.9):
        b.window("N", a, a + 0.85, 1.4, 2.6, pane="window_dark", frame=IRON, panes=(3, 4), lintel="arch")
    for a in (18.9, 21.0, 23.0, 25.0):
        louvre(b, "N", a, a + 1.1, 3.75, 4.55)
    f.text("J. HARKER", 24.9, 3.02, 0.014, 0.44, "paint_cream", depth=0.0)
    f.text("KIPPERS  AND  BLOATERS", 22.7, 4.76, 0.014, 0.24, "paint_cream", depth=0.0)
    f.course(x0, x1, 4.98, 0.13, 0.09, "brick_warehouse")
    f.downpipe(24.2, 0.0, 5.0)
    f.gutter(x0, x1, 5.1)
    for a in (19.4, 21.6, 23.6, 25.6):
        smoke_stain(f, a, 4.5, 1.5, 0.6, "brick_warehouse", round(a * 3))
    b.emit()
    pitched_roof(x0, x1, z, z + 11, 5.1, 8.8, "x", look="roof_sheet", gable="brick_warehouse", verge=TAR, collide=False)
    for i in range(5):
        a = x0 + 0.7 + i * 1.65
        deco(a, a + 0.95, 7.6, 9.0, z + 4.4, z + 6.6, TAR)
        for y in (9.08, 9.22, 9.36):
            deco(a - 0.05, a + 1.0, y, y + 0.05, z + 4.35, z + 6.65, TAR)
        pitched_roof(a - 0.1, a + 1.05, z + 4.3, z + 6.7, 9.5, 9.95, "z", look="roof_sheet", gable=TAR, verge=TAR, collide=False)
    cyl(x1 - 0.8, 6.0, 12.2, z + 2.2, 0.22, "rust_heavy", sides=12)
    for t in (0.3, 2.4, 4.5):
        tube([(x1 - 0.8, 11.0, z + 2.2), (x1 - 0.8 + 2.6 * math.cos(t), 7.0, z + 2.2 + 2.6 * math.sin(t))], 0.012, IRON, sides=4, detail=False)


def bay_houses():
    """A pair of captains' houses in green-washed brick, mirrored bays and
    doors side by side, one with its bay boarded."""
    x0, x1, z = 27.0, 34.4, 25.0
    b = Front(x0, x1, z, z + 9, 6.2, "brick_green")
    f = b.face["N"]
    mid = (x0 + x1) / 2
    b.door("N", mid - 1.15, mid - 0.25, look="timber_painted_blue", steps=2)
    b.door("N", mid + 0.25, mid + 1.15, look="timber_painted_black", steps=2)
    for i, a in enumerate((mid - 2.55, mid + 2.55)):  # canted bays
        d = 0.62
        plan = [(-0.95, 0.0), (-0.55, d), (0.55, d), (0.95, 0.0)]
        f.hull([(a + u, y, q) for u, q in plan for y in (STREET, 0.85)], "brick_green", detail=False)
        f.hull([(a + u * 1.05, y, q * 1.08) for u, q in plan for y in (0.85, 0.94)], STONE)
        f.hull([(a + u * 0.96, y, q * 0.94) for u, q in plan for y in (0.94, 2.55)], "paint_black" if i else "glass_dark", detail=False)
        f.hull([(a + u * 1.05, y, q * 1.08) for u, q in plan for y in (2.5, 2.72)], WHITE, detail=False)
        f.hull([(a + u * k, y, q * k) for u, q in plan for y, k in ((2.72, 1.1), (3.1, 0.72))], "roof_slate", detail=False)
        for u, q in plan[1:3]:
            f.box(a + u - 0.05, a + u + 0.05, 0.94, 2.55, q - 0.08, q + 0.01, WHITE)
        f.box(a - 0.03, a + 0.03, 0.94, 2.55, d - 0.05, d, WHITE)
        f.box(a - 0.55, a + 0.55, 1.72, 1.78, d - 0.05, d, WHITE)
        if i:
            f.boards(a - 0.5, a + 0.5, 1.0, 2.45, seed=61, d=d)
        else:
            # nets drawn at the front
            K.pane(a - 0.53, a + 0.53, 0.98, 2.5, f.plane + f.out * (d - 0.034), "x", f.out, False, "window_dark")
            glaze(f, a - 0.53, a + 0.53, 0.98, 2.5, d - 0.034, "nets")
        b.window("N", a - 0.55, a + 0.55, 3.75, 5.3, pane="window_curtain" if not i else "window_dark", frame=WHITE, panes=(2, 2), lintel="arch")
    b.window("N", mid - 0.9, mid - 0.2, 3.75, 5.3, pane="window_room", frame=WHITE, panes=(1, 2), lintel="arch")
    b.window("N", mid + 0.2, mid + 0.9, 3.75, 5.3, pane="window_dark", frame=WHITE, panes=(1, 2), lintel="arch")
    f.course(x0, x1, 5.85, 0.2, 0.08, STONE)
    for i in range(12):
        a = x0 + 0.3 + i * 0.62
        f.box(a, a + 0.1, 5.7, 5.85, 0.0, 0.14, STONE)
    f.gutter(x0, x1, 6.2)
    f.downpipe(mid, STREET, 6.1)
    b.emit()
    pitched_roof(x0, x1, z, z + 9, 6.2, 9.4, "x", gable="brick_green", verge=WHITE, collide=False)
    for a in (x0 + 0.3, x1 - 0.3):
        chimney(a, z + 4.5, 8.2, 11.0, pots=4, l=1.7)
    for a in (mid - 2.4, mid + 2.4):  # gabled dormers
        deco(a - 0.6, a + 0.6, 6.7, 7.95, z + 1.2, z + 3.6, WHITE)
        deco(a - 0.42, a + 0.42, 6.85, 7.8, z + 1.18, z + 1.2, "glass_dark")
        deco(a - 0.03, a + 0.03, 6.85, 7.8, z + 1.15, z + 1.2, WHITE)
        pitched_roof(a - 0.7, a + 0.7, z + 1.1, z + 4.0, 7.95, 8.6, "z", gable=WHITE, verge=WHITE, collide=False)


def sail_loft():
    """The last front on the row: a boarded sail loft over a cart arch, its
    hoist beam out over the street."""
    x0, x1, z = 34.4, 42.6, 25.0
    b = Front(x0, x1, z, z + 10, 3.3, "brick_painted")
    f = b.face["N"]
    wall = b.walls["N"]
    wall.holes.append((37.0, 40.0, STREET, 2.85, False))
    f.box(37.0, 40.0, STREET, 2.85, -0.3, -0.26, TAR, detail=False)
    f.boarded_door(37.04, 38.46, 0.08, 2.8, -0.22, "timber_painted_blue")
    f.boarded_door(38.54, 39.96, 0.08, 2.8, -0.22, "timber_painted_blue")
    f.arch(37.0, 40.0, 2.85, rise=0.2, look="brick_warehouse")
    for a in (36.86, 40.14):
        f.hull([(a + u, y, d) for u in (-0.13, 0.13) for y, d in ((0.0, 0.0), (0.0, 0.3), (0.42, 0.18), (0.55, 0.0))], "kerb_stone")
    b.window("N", 35.1, 36.2, 1.1, 2.3, pane="window_dark", frame=WHITE, panes=(2, 2), lintel="arch")
    f.text("SAILS  TENTS  COVERS", 38.5, 6.15, 0.06, 0.4, "paint_cream", depth=0.0)
    b.emit()
    # The upper storey, boards with cover strips, oversailing on corbels.
    deco(x0, x1, 3.3, 6.9, z - 0.02, z + 10, OLD)
    g = Face("x", z - 0.02, -1)
    n = 34
    for i in range(n + 1):
        a = x0 + (x1 - x0) * i / n
        g.box(a - 0.022, a + 0.022, 3.4, 6.88, 0.0, 0.028, OLD, detail=False)
    g.box(x0, x1, 3.26, 3.42, 0.0, 0.1, "timber_weathered", detail=False)
    for a0, a1 in ((35.0, 36.3), (40.7, 42.0)):
        g.box(a0, a1, 4.2, 5.7, 0.0, 0.035, "glass_dark", detail=False)
        g.frame(a0, a1, 4.2, 5.7, WHITE, w=0.07, d=0.06, back=-0.02)
        for k in range(1, 4):
            a = a0 + (a1 - a0) * k / 4
            g.box(a - 0.014, a + 0.014, 4.2, 5.7, 0.03, 0.05, WHITE)
        for y in (4.7, 5.2):
            g.box(a0, a1, y - 0.014, y + 0.014, 0.03, 0.05, WHITE)
    # The loading door, the hoist beam and its rope.
    g.box(37.9, 39.1, 3.6, 5.8, 0.0, 0.06, "timber_painted_blue", detail=False)
    g.box(38.48, 38.52, 3.6, 5.8, 0.06, 0.068, "paint_black")
    g.box(37.8, 39.2, 3.44, 3.56, 0.0, 0.55, "timber_weathered", bevel=0.01)
    pitched_roof(x0, x1, z, z + 10, 6.9, 10.2, "z", look="roof_slate", gable=OLD, verge="timber_painted_blue", collide=False)
    from .hard import beam
    beam((38.5, 7.4, z + 1.0), (38.5, 7.4, z - 1.25), 0.16, 0.22, "timber_weathered")
    tube([(38.5, 7.25, z - 1.05), (38.5, 5.2, z - 1.05)], 0.014, "rope_tan", sides=5)
    tube([(38.5, 7.16, z - 1.12), (38.5, 7.16, z - 0.98)], 0.11, IRON, sides=12)


def corner_house():
    """The house the skip is being filled from: tall, narrow, cream brick, its
    side to the square; a shell has opened its top corner."""
    x0, x1, z0, z1 = -17.9, -13.0, 26.0, 35.5
    b = Front(x0, x1, z0, z1, 7.9, "brick_cream")
    n, e = b.face["N"], b.face["E"]
    b.door("N", -14.4, -13.5, look="timber_painted_red", steps=1)
    b.window("N", -17.3, -15.2, 0.95, 2.45, pane="window_dark", frame=WHITE, panes=(3, 2))
    n.boards(-17.3, -15.2, 0.95, 2.45, seed=15, d=0.03)
    # The window the chute hangs from: the sash is out, the room beyond lit by a work lamp.
    wall = b.walls["N"]
    wall.holes.append((-17.45, -16.35, 3.7, 5.35, False))
    K.pane(-17.45, -16.35, 3.7, 5.35, z0 + 0.3, "x", -1, False, "window_dark")
    n.sill(-17.45, -16.35, 3.7)
    n.lintel(-17.45, -16.35, 5.35)
    b.window("N", -14.9, -14.0, 3.7, 5.35, pane="window_curtain", frame=WHITE, panes=(2, 4))
    b.window("N", -17.35, -16.45, 6.1, 7.3, pane="window_dark", frame=WHITE, panes=(2, 2))
    n.course(x0, x1, 3.1, 0.12, 0.05)
    n.quoins(x0, 1, 0.3, 7.8, seed=31)
    # The breach: the top corner on the square, floor joists showing.
    b.breach("E", 26.35, 28.6, 5.6, 8.4, seed=8)
    b.breach("N", -14.3, -13.0, 5.7, 8.4, seed=5)
    deco(x0 + T, x1 - 1.4, 5.5, 7.8, z0 + 1.9, z0 + 1.95, "render_pink")
    deco(x1 - 1.45, x1 - 1.4, 5.5, 7.8, z0 + T, z0 + 3.2, "plaster_dado")
    deco(x0 + T, x1 - 0.05, 5.38, 5.55, z0 + 0.05, z0 + 3.4, "floor_timber")
    for i in range(6):
        deco(x1 - 1.5, x1 + 0.25 - 0.35 * (i % 3), 5.2, 5.4, z0 + 0.5 + i * 0.42, z0 + 0.58 + i * 0.42, "timber_weathered")
    # Its side on the square: a blind gable wall with two windows and a ghost of paint.
    for a in (29.4, 32.0):
        b.window("E", a, a + 0.9, 3.7, 5.3, pane="window_dark", frame=WHITE, panes=(2, 4))
    b.window("E", 30.3, 31.7, 1.0, 2.4, pane="window_curtain", frame="timber_painted_red", panes=(3, 2))
    e.course(z0, z1, 3.1, 0.12, 0.05)
    e.downpipe(32.65, STREET, 7.7)
    e.course(z0, z1, STREET, 0.4, 0.05, "kerb_stone")
    b.emit("NWE")
    pitched_roof(x0, x1 - 1.3, z0 + 0.0, z1, 7.9, 10.0, "z", gable="brick_cream", verge=WHITE, collide=False)
    from .hard import beam
    for i in range(6):  # rafters where the slates have gone
        q = z0 + 0.4 + i * 0.5
        beam((x1 - 0.1, 7.75, q), (x1 - 1.9, 9.5, q), 0.06, 0.14, "timber_weathered")
    PARTS.append({"kind": "hull", "look": "roof_slate_x", "points": [(x, y + k, q) for x, y in ((x1 + 0.15, 7.75), (x1 - 2.0, 9.6)) for k in (0.0, 0.07) for q in (z0 + 3.5, z1)]})
    chimney(x0 + 0.4, z0 + 5.0, 8.4, 11.2, pots=2)


def low_shops():
    """Between the gap and the corner house: a fishmonger's slab under a long
    low roof, and a net-hung yard wall beside it."""
    x0, x1, z = -24.6, -17.9, 26.0
    b = Front(x0, x1, z, z + 7, 3.9, "brick_blue")
    f = b.face["N"]
    shopfront(f, x0 + 0.5, x1 - 2.1, 3, "timber_painted_white", "timber_painted_blue", "PRYDE  WET FISH", "paint_cream", dress=("bare", "bare", "tape"), top=2.6, stall=0.8)
    # The slab: marble on tiled brick, its shutter half down.
    f.box(x0 + 0.6, x1 - 2.2, WALK, 0.78, 0.05, 0.075, "tiles_white", detail=False)
    f.box(x0 + 2.05, x1 - 3.75, 1.75, 2.55, 0.03, 0.06, "steel_galv", detail=False)
    for k in range(7):
        f.box(x0 + 2.05, x1 - 3.75, 1.75 + 0.115 * k, 1.765 + 0.115 * k, 0.06, 0.07, IRON)
    b.door("N", x1 - 1.45, x1 - 0.55, h=2.05, look="timber_painted_blue", steps=1, light=False, surround=False)
    f.lintel(x1 - 1.45, x1 - 0.55, 2.24)
    f.gutter(x0, x1, 3.9)
    f.downpipe(x1 - 0.2, STREET, 3.8)
    b.emit()
    pitched_roof(x0, x1, z, z + 7, 3.9, 7.0, "x", look="roof_slate", gable="brick_blue", verge=WHITE, collide=False)
    for a in (-22.6, -19.9):  # rooflights
        PARTS.append({"kind": "hull", "look": "glass_dark", "points": [(x, 3.9 + (q - z) * 0.886 + k, q) for x in (a, a + 0.8) for q in (z + 1.1, z + 2.1) for k in (0.05, 0.11)]})
    chimney(x0 + 0.4, z + 3.5, 6.0, 8.4, pots=2)


# --- The town on the hill -----------------------------------------------------------------
def hill(x, z):
    """The hill's height south of the street."""
    t = max(0.0, z - 40.0)
    return 0.35 * t + 2.6 * math.sin(x * 0.031 + 1.0) * min(1.0, t / 40.0) + 1.5 * math.sin(x * 0.09 + z * 0.04) * min(1.0, t / 40.0)


def town():
    """Terraces up the hill, every house in its owner's paint: some gable on to
    the harbour, some under a long roof, slate or pantile, with trees in the
    gardens between the rows."""
    rng = random.Random(1887)
    # The ground.
    nx, nz = 26, 12
    verts, mix = [], []
    for j in range(nz + 1):
        for i in range(nx + 1):
            x, z = -200 + 400 * i / nx, 36.6 + 150 * (j / nz) ** 1.3
            verts.append((x, hill(x, z) - 0.4, z))
            mix.append((0.13, 0.16, 0.08, 0.6 + 0.3 * rng.random(), 1.0))
    faces = [(j * (nx + 1) + i, (j + 1) * (nx + 1) + i, (j + 1) * (nx + 1) + i + 1, j * (nx + 1) + i + 1) for j in range(nz) for i in range(nx)]
    shaded("rock_shore", verts, faces, mix, (0, 1, 0), False, chunk="far")
    walls = ("render_ochre", "brick_warehouse", "render_sea", "render_pink", "brick_cream", "brick_blue", "render_white", "brick_warehouse",
             "brick_ochre", "render_cream", "brick_teal", "render_pink", "brick_green", "render_ochre")
    far = {"chunk": "far"}
    z, row, last = 47.0, 0, None
    while z < 150.0:
        x = -104.0 + rng.uniform(0, 8)
        while x < 100.0:
            y = hill(x, z) - 0.8
            clay = rng.random() < 0.45  # a builder roofed his whole terrace alike
            for _ in range(rng.randint(2, 5)):  # a terrace: houses in step up the street
                w = rng.uniform(4.6, 6.6)
                look = rng.choice([k for k in walls if k != last])
                last = look
                d, h = 7.0, rng.uniform(5.2, 6.8)
                y = max(y, hill(x + w / 2, z) - 0.8)
                eave, ridge, mid = y + h, y + h + rng.uniform(2.0, 2.8), x + w / 2
                deco(x, x + w, y - 3.0, eave, z, z + d, look, faces=("x-", "x+", "z-"), **far)
                roof_ = "roof_pantile" if clay else "roof_slate"
                gabled = rng.random() < 0.36
                if gabled:  # gable on: the wall runs up to the ridge between two bargeboards
                    PARTS.append({"kind": "hull", "look": look, **far, "points": [(a, q, b) for b in (z, z + 0.3) for a, q in ((x, eave - 0.01), (x + w, eave - 0.01), (mid, ridge))]})
                    for s in (-1, 1):
                        foot = mid + s * (w / 2 + 0.2)
                        PARTS.append({"kind": "hull", "look": roof_ + "_x", **far, "points": [(a, q + k, b) for a, q in ((foot, eave - 0.18), (mid, ridge)) for k in (0.0, 0.12) for b in (z - 0.2, z + d + 0.1)]})
                        if row < 2:
                            PARTS.append({"kind": "hull", "look": WHITE, **far, "points": [(a, q + k, b) for a, q in ((foot, eave - 0.18), (mid, ridge)) for k in (-0.2, 0.02) for b in (z - 0.24, z - 0.2)]})
                else:
                    PARTS.append({"kind": "hull", "look": roof_, **far,
                                  "points": [(a, q, b) for a in (x - 0.1, x + w + 0.1) for b, q in ((z - 0.3, eave - 0.1), (z + d + 0.3, eave - 0.1), (z + d / 2, ridge))]})
                    if row < 4:
                        deco(x - 0.1, x + w + 0.1, eave - 0.24, eave - 0.08, z - 0.36, z - 0.28, IRON, faces=("z-", "y-"), **far)
                    if row < 4 and rng.random() < 0.35:  # a dormer
                        a, q = mid + rng.uniform(-0.6, 0.6), eave + 0.3
                        deco(a - 0.6, a + 0.6, q, q + 1.25, z + 0.35, z + 2.2, WHITE, faces=("x-", "x+", "z-"), **far)
                        deco(a - 0.42, a + 0.42, q + 0.2, q + 1.1, z + 0.31, z + 0.35, "glass_dark", faces=("z-",), **far)
                        PARTS.append({"kind": "hull", "look": roof_ + "_x", **far, "points": [(a + e, q + k, b) for b in (z + 0.2, z + 2.9) for e, k in ((-0.75, 1.2), (0.75, 1.2), (0.0, 1.8))]})
                spots = [(a, wy) for a in (x + 0.7, x + w - 1.65) for wy in ((y + 0.9, y + 3.4) if 1 < row < 4 else (y + 3.4,))]  # the street hides the nearest ground floors
                if gabled:
                    spots.append((mid - 0.4, eave + 0.05))
                for a, wy in spots:
                    b, t = a + (0.95 if wy < eave else 0.8), wy + (1.4 if wy < eave else 1.0)
                    if row < 3:  # near enough to see a frame
                        deco(a - 0.09, b + 0.09, wy - 0.12, t + 0.09, z - 0.02, z, WHITE, faces=("z-",), **far)
                    if row < 1:  # and its bars
                        deco((a + b) / 2 - 0.025, (a + b) / 2 + 0.025, wy, t, z - 0.05, z - 0.03, WHITE, faces=("z-",), **far)
                        deco(a, b, (wy + t) / 2 - 0.03, (wy + t) / 2 + 0.03, z - 0.05, z - 0.03, WHITE, faces=("z-",), **far)
                    deco(a, b, wy, t, z - 0.04, z, "glass_dark", faces=("z-",), **far)
                if rng.random() < 0.75:  # a stack on the party wall, its pots
                    top, q = ridge + rng.uniform(0.7, 1.4), z + d / 2
                    deco(x - 0.35, x + 0.35, ridge - 1.4, top, q - 0.6, q + 0.6, "brick_warehouse", faces=("x-", "x+", "z-"), **far)
                    deco(x - 0.42, x + 0.42, top, top + 0.12, q - 0.67, q + 0.67, "kerb_stone", faces=("x-", "x+", "z-", "y-", "top"), **far)
                    if row < 2:
                        for e in (-0.35, 0.05, 0.4):
                            deco(x - 0.11, x + 0.11, top + 0.1, top + 0.5, q + e - 0.11, q + e + 0.11, "roof_pantile", faces=("x-", "x+", "z-", "top"), **far)
                x += w
            gap = rng.uniform(3.0, 9.0)
            if gap > 4.5:
                tree(x + gap / 2, hill(x + gap / 2, z + 2.0) - 0.6, z + rng.uniform(0.0, 5.0), rng.uniform(5.5, 9.0), rng, 3 if row < 2 else 2)
            x += gap
        # Back gardens: a line of trees behind the roofs, thick here and gone there.
        for k in range(16):
            q = -100.0 + k * 12.5 + rng.uniform(-5.0, 5.0)
            if rng.random() < 0.5 and row < 6:
                b = z + 9.0 + rng.uniform(-0.5, 0.8)
                tree(q, hill(q, b) - 0.5, b, rng.uniform(6.0, 9.5), rng, 3 if row < 2 else 2)
        z += 12.5 + row * 0.9
        row += 1
    spire(34.0, 84.0)
    gasholder(-66.0, 62.0)


def tree(x, y, z, h, rng, masses=3):
    """A garden tree a long way off: a trunk and a few masses of leaf, light on
    top and dark beneath."""
    green = rng.choice(((0.075, 0.120, 0.035), (0.050, 0.090, 0.040), (0.120, 0.130, 0.035), (0.060, 0.105, 0.030), (0.190, 0.095, 0.022)))
    tube([(x, y - 0.5, z), (x + rng.uniform(-0.3, 0.3), y + h * 0.5, z)], 0.16, OLD, sides=4, detail=False)
    PARTS[-1]["chunk"] = "far"
    n, rings = 6, ((-0.85, 0.5), (-0.2, 1.0), (0.45, 0.85))
    verts, cols, faces = [], [], []
    for u, v, s in ((0.0, 0.7, 0.3), (-0.21, 0.52, 0.23), (0.22, 0.56, 0.22))[:masses]:
        cx, cy, cz, r = x + u * h, y + v * h, z + rng.uniform(-0.1, 0.1) * h, s * h
        k = len(verts)
        for t, w in rings:
            for i in range(n):
                q, e = 2 * PI * (i + 0.5 * (t > 0)) / n, rng.uniform(0.78, 1.18)
                verts.append((cx + r * w * e * math.cos(q), cy + r * (t + rng.uniform(-0.16, 0.16)) * 0.9, cz + r * w * e * math.sin(q)))
                m = (0.7 + 0.45 * t) * rng.uniform(0.75, 1.25)
                cols.append((*(c * m for c in green), 1.3))
        verts.append((cx, cy + r * rng.uniform(0.85, 1.05), cz))
        cols.append((*(c * 1.3 for c in green), 1.3))
        for j in range(2):
            faces += [(k + j * n + i, k + (j + 1) * n + i, k + (j + 1) * n + (i + 1) % n, k + j * n + (i + 1) % n) for i in range(n)]
        faces += [(k + 2 * n + i, k + 3 * n, k + 2 * n + (i + 1) % n) for i in range(n)]
    PARTS.append({"kind": "painted", "look": "canvas_tan", "verts": verts, "faces": faces, "colors": cols, "smooth": False, "chunk": "far"})


def spire(x, z):
    """The parish church, head and shoulders over the roofs."""
    y = hill(x, z) - 1.0
    far = {"chunk": "far"}
    deco(x - 3.2, x + 3.2, y, y + 21.0, z - 3.2, z + 3.2, STONE, **far)
    for sx in (-1, 1):
        for sz in (-1, 1):
            deco(x + sx * 3.2 - 0.6, x + sx * 3.2 + 0.6, y, y + 22.0, z + sz * 3.2 - 0.6, z + sz * 3.2 + 0.6, STONE, **far)
            PARTS.append({"kind": "hull", "look": STONE, **far, "points": [(x + sx * 3.2 + a, y + 22.0, z + sz * 3.2 + b) for a in (-0.6, 0.6) for b in (-0.6, 0.6)] + [(x + sx * 3.2, y + 25.0, z + sz * 3.2)]})
    for s in (-0.9, 0.9):
        deco(x + s - 0.55, x + s + 0.55, y + 14.5, y + 19.0, z - 3.26, z - 3.2, "paint_black", **far)
    deco(x - 3.5, x + 3.5, y + 20.4, y + 21.0, z - 3.5, z + 3.5, "kerb_stone", **far)
    PARTS.append({"kind": "hull", "look": "roof_slate", **far, "points": [(x + 3.0 * math.cos(PI * (k + 0.5) / 4), y + 21.0, z + 3.0 * math.sin(PI * (k + 0.5) / 4)) for k in range(8)] + [(x, y + 43.0, z)]})
    tube([(x, y + 42.5, z), (x, y + 45.0, z)], 0.09, IRON, sides=4, detail=False)
    PARTS[-1]["chunk"] = "far"
    PARTS.append({"kind": "hull", "look": "roof_slate", **far, "points": [(a, q, b) for b in (z + 3.0, z + 26.0) for a, q in ((x - 5.0, y + 9.0), (x + 5.0, y + 9.0), (x, y + 16.0))]})
    deco(x - 4.8, x + 4.8, y, y + 9.0, z + 3.0, z + 26.0, STONE, **far)


def gasholder(x, z):
    """The gasworks' holder in its guide frame, half full."""
    y, r, h = 2.0, 15.0, 25.0
    n = 14
    PARTS.append({"kind": "cyl", "axis": "y", "a0": y - 4, "a1": y + 13.0, "c": (x, z), "r": r - 1.2, "look": "paint_oxide", "sides": 40, "cap": True, "chunk": "far"})
    PARTS.append({"kind": "cyl", "axis": "y", "a0": y - 4, "a1": y + 6.0, "c": (x, z), "r": r - 0.7, "look": "paint_grey", "sides": 40, "cap": True, "chunk": "far"})
    at = [(x + r * math.cos(2 * PI * k / n), z + r * math.sin(2 * PI * k / n)) for k in range(n)]
    for k, (a, b) in enumerate(at):
        tube([(a, y - 4, b), (a, y + h, b)], 0.28, "paint_oxide", sides=5, detail=False)
        PARTS[-1]["chunk"] = "far"
        c, d = at[(k + 1) % n]
        for q in (0.36, 0.68, 1.0):
            tube([(a, y + h * q, b), (c, y + h * q, d)], 0.2, "paint_oxide", sides=4, detail=False)
            PARTS[-1]["chunk"] = "far"
        for q0, q1 in ((0.36, 0.68), (0.68, 1.0)):
            tube([(a, y + h * q0, b), (c, y + h * q1, d)], 0.05, IRON, sides=3, detail=False)
            PARTS[-1]["chunk"] = "far"


# --- The sea -------------------------------------------------------------------------------
def _mix(a, b, t):
    return tuple(p * (1 - t) + q * t for p, q in zip(a, b))


def coaster(x, z, yaw, length=56.0, beam=9.4):
    """The coaster Gunnhild, lying to two anchors off the pier: a black hull
    gone to rust, a buff house aft, derricks over two hatches."""
    at = Local(x, SEA, z, yaw)  # local z runs along her, bow at +z
    rng = random.Random(77)
    hl, hb = length / 2, beam / 2
    black, red, rust = (0.03, 0.033, 0.038), (0.085, 0.028, 0.022), (0.075, 0.036, 0.022)

    def deck(t):  # sheer: t runs -1 stern .. 1 bow
        return 3.1 + 0.9 * max(0.0, t) ** 2 + 0.35 * max(0.0, -t) ** 2 + (1.7 if t > 0.76 else 0.0) + (1.6 if t < -0.52 else 0.0)

    def half(t, h):  # breadth at height share h (0 water, 1 deck)
        bow = max(0.0, (t - 0.62) / 0.38)
        stern = max(0.0, (-t - 0.76) / 0.24)
        fine = 1.0 - bow ** (1.7 + 1.1 * h)
        return hb * fine * math.sqrt(max(0.0, 1.0 - stern ** 2.4 * (0.98 - 0.35 * h))) * (0.965 + 0.035 * h)

    ts = [-1.0, -0.985, -0.95, -0.9, -0.82, -0.72, -0.6, -0.525, -0.515] + [-0.45 + 0.1 * k for k in range(12)] + [0.75, 0.765, 0.82, 0.87, 0.91, 0.95, 0.98, 1.0]
    hs = [-0.35, 0.0, 0.1, 0.2, 0.4, 0.65, 0.88, 1.0]
    runs = [rng.random() ** 2 for _ in ts]
    for s in (-1, 1):
        verts, cols = [], []
        for i, t in enumerate(ts):
            for h in hs:
                y = deck(t) * h if h >= 0 else h * 4
                rake = max(0.0, (t - 0.7) / 0.3) * 1.9 * max(0.0, h)
                verts.append(at((s * max(0.02, half(t, max(0.0, h))), y, t * hl + rake)))
                base = red if h < 0.11 else black
                w = min(0.95, 0.22 * rng.random() + runs[i] ** 2 * (0.8 if h > 0.25 else 0.4) + (0.35 if 0.05 < h < 0.25 else 0.0))
                c = _mix(base, rust, w)
                k = rng.uniform(0.85, 1.15)
                cols.append((*(min(1.0, q * k / 0.5) for q in c), 1.2 + 0.4 * w))
        m = len(hs)
        faces = [(i * m + j, (i + 1) * m + j, (i + 1) * m + j + 1, i * m + j + 1) for i in range(len(ts) - 1) for j in range(m - 1)]
        o, n = at((0, 0, 0)), at((s, 0, 0))
        far_painted("steel_painted", verts, faces, cols, tuple(q - p for p, q in zip(o, n)))
    # Decks, bulwark rail, hatches, the well between forecastle and poop.
    for t0, t1, n in ((-1.0, -0.52, 5), (-0.52, 0.76, 8), (0.76, 1.0, 5)):
        verts, cols = [], []
        for i in range(n + 1):
            t = t0 + (t1 - t0) * i / n
            q = min(max(t, t0 + 1e-3), t1 - 1e-3)
            y = deck(q) - (0.95 if t0 == -0.52 else 0.1)
            for s in (-1, 1):
                rake = max(0.0, (t - 0.7) / 0.3) * 1.9
                verts.append(at((s * max(0.02, half(t, 1.0) - 0.05), y, t * hl + rake)))
                cols.append((*(c / 0.5 for c in _mix((0.07, 0.085, 0.075), rust, 0.3 + 0.4 * rng.random())), 1.2))
        far_painted("steel_painted", verts, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(n)], cols, (0, 1, 0))
    b = lambda *a, detail=False: far_box(at, *a, detail=detail)  # noqa: E731
    b(-hb + 0.2, hb - 0.2, 3.0, 4.6, -0.52 * hl - 0.1, -0.52 * hl + 0.05, "paint_cream")
    b(-hb + 0.6, hb - 0.6, 3.6, 5.4, 0.76 * hl - 0.1, 0.76 * hl + 0.05, "paint_black")
    for z0, z1 in ((-0.42 * hl, 0.08 * hl), (0.2 * hl, 0.68 * hl)):
        b(-2.9, 2.9, 2.2, 3.7, z0, z1, "paint_oxide")
        b(-3.0, 3.0, 3.7, 3.85, z0 - 0.1, z1 + 0.1, "timber_weathered")
        for k in range(8):
            q = z0 + (z1 - z0) * k / 7
            b(-3.05, 3.05, 3.85, 3.93, q - 0.06, q + 0.06, "steel_galv", detail=True)
    # The house aft: two tiers, the bridge with its wings, and the funnel.
    z0, z1 = -0.93 * hl, -0.56 * hl
    b(-3.7, 3.7, 4.9, 7.3, z0, z1, "paint_cream")
    b(-4.1, 4.1, 7.3, 7.42, z0 - 0.4, z1 + 0.5, "paint_oxide")
    b(-2.8, 2.8, 7.4, 9.8, z0 + 4.4, z1 - 0.3, "paint_cream")
    b(-4.5, 4.5, 7.42, 8.3, z1 - 1.8, z1 + 0.3, "paint_cream")
    b(-3.1, 3.1, 9.8, 9.93, z0 + 4.0, z1 + 0.1, "paint_grey")
    for i in range(6):
        b(-2.62 + i * 0.9, -1.9 + i * 0.9, 8.55, 9.4, z1 - 0.31, z1 - 0.27, "glass_dark")
    for s in (-1, 1):
        for i in range(6):
            q = z0 + 1.0 + i * 1.6
            b(*sorted((s * 3.7, s * 3.73)), 5.9, 6.4, q, q + 0.5, "glass_dark")
        for i in range(3):
            q = z0 + 5.0 + i * 1.5
            b(*sorted((s * 2.8, s * 2.83)), 8.5, 9.3, q, q + 0.8, "glass_dark")
        # A lifeboat in its davits.
        pts = [(s * 4.0 + 0.75 * w, y, z0 + 1.4 + q) for q, w, lo in ((-0.3, 0.05, 8.7), (0.6, 0.8, 8.3), (3.0, 0.9, 8.3), (4.2, 0.05, 8.7)) for w in (-w, w) for y in (lo, 9.2)]
        far_hull(at, pts, "paint_white")
        for q in (z0 + 1.6, z0 + 4.8):
            far_tube(at, [(s * 3.4, 7.4, q), (s * 3.5, 9.8, q), (s * 4.3, 10.0, q)], 0.07, "paint_white")
    far_tube(at, [(0.0, 7.4, z0 + 2.4), (0.0, 12.4, z0 + 2.2)], 1.05, "paint_black", 14)
    far_tube(at, [(0.0, 10.1, z0 + 2.29), (0.0, 11.2, z0 + 2.25)], 1.08, "paint_red", 14)
    # Masts, derricks, stays, rails.
    for zm, top in ((0.14 * hl, 16.5), (0.74 * hl, 13.5), (z1 - 2.0, 15.0)):
        far_tube(at, [(0.0, 3.0, zm), (0.0, top, zm)], 0.2, "paint_yellow", 8)
        b(-1.3, 1.3, top - 3.0, top - 2.85, zm - 0.12, zm + 0.12, "paint_yellow")
    for zm, tip in ((0.14 * hl, -0.32 * hl), (0.14 * hl, 0.6 * hl)):
        for s in (-1, 1):
            far_tube(at, [(s * 0.9, 4.2, zm), (s * 1.8, 8.4, tip)], 0.11, "paint_yellow", 6)
            far_tube(at, [(s * 1.8, 8.4, tip), (s * 0.4, 13.6, zm)], 0.025, IRON, 3)
    for zm, top, ends in ((0.14 * hl, 16.0, (-0.5 * hl, 0.76 * hl)), (0.74 * hl, 13.2, (0.985 * hl,)), (z1 - 2.0, 14.6, (z0,))):
        for q in ends:
            far_tube(at, [(0.0, top, zm), (0.0, 5.2, q)], 0.02, IRON, 3)
        for s in (-1, 1):
            far_tube(at, [(0.0, top - 3.0, zm), (s * (hb - 0.4), 3.4, zm - 1.6)], 0.02, IRON, 3)
    for t0, t1 in ((-0.97, -0.53), (0.78, 0.96)):
        for s in (-1, 1):
            for up in (0.55, 1.05):
                far_tube(at, [(s * max(0.1, half(t, 1.0) - 0.1), deck(t) + up, t * hl + max(0.0, (t - 0.7) / 0.3) * 1.9) for t in [t0 + (t1 - t0) * k / 6 for k in range(7)]], 0.03, "paint_white", 4)
            for k in range(9):
                t = t0 + (t1 - t0) * k / 8
                p = (s * max(0.1, half(t, 1.0) - 0.1), deck(t), t * hl + max(0.0, (t - 0.7) / 0.3) * 1.9)
                far_tube(at, [p, (p[0], p[1] + 1.05, p[2])], 0.03, "paint_white", 4, detail=True)
    for s in (-1, 1):  # her name, her port, her cable
        px, py, pz = at((s * (half(0.8, 0.8) + 0.12), 3.7, 0.79 * hl))
        text("GUNNHILD", px, py, pz, yaw + s * PI / 2 - s * 0.24, 0.8, "paint_cream", depth=0.12)
        PARTS[-1]["chunk"] = "far"
        far_tube(at, [(s * 1.0, 3.6, 0.93 * hl), (s * 3.4, -0.4, 1.18 * hl)], 0.07, "rust_heavy", 5)
    # A bed of rust and weed where the water meets her is in the paint; a boat lies under her ladder.
    far_tube(at, [(-hb - 0.12, 2.4, -0.2 * hl), (-hb - 0.35, 0.1, -0.2 * hl)], 0.03, "rope_tan", 4)


def far_painted(look, verts, faces, cols, out):
    painted(look, verts, faces, cols, out, smooth=True)
    PARTS[-1]["chunk"] = "far"


def far_hull(at, pts, look, detail=False):
    at.hull(pts, look, detail)
    PARTS[-1]["chunk"] = "far"


def far_box(at, x0, x1, y0, y1, z0, z1, look, detail=False):
    at.box(x0, x1, y0, y1, z0, z1, look, detail)
    PARTS[-1]["chunk"] = "far"


def far_tube(at, pts, r, look, sides=5, detail=False):
    tube([at(p) for p in pts], r, look, sides=sides, detail=detail)
    PARTS[-1]["chunk"] = "far"


def breakwater_arm():
    """The arm that gives the harbour its name: armour stone against a long
    concrete wall, one gap where the shelling cut it, the light at its end."""
    rng = random.Random(5)
    a, b = (-190.0, -118.0), (-34.0, -152.0)
    n = 44
    dx, dz = (b[0] - a[0]) / n, (b[1] - a[1]) / n
    ln = math.hypot(dx, dz)
    ux, uz = dx / ln, dz / ln
    for i in range(n):
        x, z = a[0] + dx * i, a[1] + dz * i
        broken = i in (27, 28, 29)
        top = 3.4 if not broken else rng.uniform(-1.2, 0.6)
        pts = [(x + ux * (ln * t) + uz * w, SEA + y, z + uz * (ln * t) - ux * w) for t in (0.0, 1.0) for w, y in ((-5.0, -1.0), (5.5, -1.0), (2.0, top - 1.0), (-1.8, top - 1.0), (1.6, top), (-1.5, top))]
        PARTS.append({"kind": "hull", "look": "concrete_wall", "points": pts, "chunk": "far"})
        for _ in range(5):  # armour stone along its foot
            w = rng.choice((-1, 1)) * rng.uniform(3.0, 6.5)
            t = rng.random() * ln
            cx, cz = x + ux * t + uz * w, z + uz * t - ux * w
            r = rng.uniform(0.8, 1.7)
            cy = SEA + (1.9 - abs(w) * 0.32)
            PARTS.append({"kind": "hull", "look": "rock_wet", "chunk": "far",
                          "points": [(cx + r * rng.uniform(-1, 1), cy + r * rng.uniform(-0.8, 0.8), cz + r * rng.uniform(-1, 1)) for _ in range(7)]})
    x, z = b
    PARTS.append({"kind": "cyl", "axis": "y", "a0": SEA - 2, "a1": SEA + 4.6, "c": (x, z), "r": 6.5, "look": "concrete_wall", "sides": 20, "cap": True, "chunk": "far"})
    for y0, y1, r0, r1, look in ((4.6, 7.8, 2.1, 1.95, "paint_white"), (7.8, 10.6, 1.95, 1.8, "paint_red"), (10.6, 13.6, 1.8, 1.65, "paint_white"), (13.6, 13.9, 2.4, 2.4, IRON), (15.6, 16.8, 1.35, 0.15, "paint_red")):
        PARTS.append({"kind": "hull", "look": look, "chunk": "far", "points": [(x + r * math.cos(PI * k / 8), SEA + y, z + r * math.sin(PI * k / 8)) for y, r in ((y0, r0), (y1, r1)) for k in range(16)]})
    PARTS.append({"kind": "cyl", "axis": "y", "a0": SEA + 13.9, "a1": SEA + 15.6, "c": (x, z), "r": 1.1, "look": "glass_dark", "sides": 12, "cap": True, "chunk": "far"})
    PARTS.append({"kind": "cyl", "axis": "y", "a0": SEA + 14.4, "a1": SEA + 15.1, "c": (x, z), "r": 1.14, "look": "lamp_warm", "sides": 12, "cap": True, "chunk": "far"})


def headland():
    """Two capes across the bay, one behind the other, the nearer with fields and a farm."""
    for seed, z, x0, x1, top, look in ((3, -330.0, -420.0, -40.0, 62.0, "rock_shore"), (8, -300.0, 95.0, 460.0, 46.0, "rock_shore")):
        rng = random.Random(seed)
        n = 34
        rows = ((0.0, 0.0), (6.0, 0.35), (40.0, 0.7), (90.0, 1.0))
        prof = []
        for i in range(n + 1):
            t = i / n
            q = t if x0 > 0 else 1 - t  # falls to the sea at its inner end
            prof.append(top * (min(1.0, q * 1.5) ** 1.4) * (0.82 + 0.18 * math.sin(t * 17 + seed)) + rng.uniform(-1.2, 1.2) + 1.0)
        verts, mix = [], []
        for back, share in rows:
            for i in range(n + 1):
                verts.append((x0 + (x1 - x0) * i / n, SEA - 1.0 + prof[i] * share, z - back + 4 * math.sin(i * 0.9)))
                mix.append((0.12, 0.16, 0.08, 0.15 if share < 0.4 else 0.8, 1.0))
        m = n + 1
        faces = [(j * m + i, j * m + i + 1, (j + 1) * m + i + 1, (j + 1) * m + i) for j in range(len(rows) - 1) for i in range(n)]
        shaded(look, verts, faces, mix, (0.0, 0.6, 1.0), False, chunk="far")
        PARTS[-1]["smooth"] = True


def old_jetty():
    """The timber jetty beside the freight quay, its outer end shelled away: the
    first bays still carry their deck, the next only a beam, then the stumps. A
    boat is still tied to it."""
    rng = random.Random(14)
    bents = [20.0 + i * 2.5 for i in range(8)]
    near, far = -39.0, -41.4
    stands = [0.2, 0.2, 0.2, 0.2, 0.2, -0.5, -1.1, -1.5]  # how high each pair is left
    for i, x in enumerate(bents):
        lean = 0.0 if i < 4 else rng.uniform(-0.1, 0.16)
        for z in (near, far):
            top = stands[i] - (rng.uniform(0.0, 0.5) if i > 4 else 0.0)
            tube([(x, SEA - 1.5, z), (x + lean, top, z)], 0.16, "timber_tarred", sides=8, detail=False)
            # Weed up to the tide line, which is what sits a pile in the water.
            tube([(x, SEA - 0.5, z), (x + lean * 0.4, SEA + 0.42, z)], 0.185, "timber_weedy", sides=8, detail=False)
        if i < 5:  # the cap across the pair, and a brace under it
            tube([(x + lean, 0.14, near + 0.45), (x + lean, 0.14, far - 0.45)], 0.13, "timber_tarred", sides=6, detail=False)
            tube([(x, SEA + 0.35, near), (x + lean, -0.1, far)], 0.07, "timber_tarred", sides=6, detail=False)
    for z in (near, far):  # the runners: whole to the third bent, then one end down in the water
        tube([(bents[0] - 0.3, 0.32, z), (bents[3] + 0.3, 0.32, z)], 0.11, "timber_tarred", sides=6, detail=False)
    tube([(bents[3], 0.32, near), (bents[4] + 0.9, 0.3, near)], 0.11, "timber_tarred", sides=6, detail=False)
    tube([(bents[4] + 0.1, 0.24, far), (bents[5] + 0.5, SEA - 0.3, far + 0.5)], 0.11, "timber_tarred", sides=6, detail=False)
    x = bents[0] - 0.25
    while x < bents[3]:  # the deck, boards going missing toward the broken end
        if rng.random() > 0.08 + 0.5 * ((x - bents[0]) / (bents[3] - bents[0])) ** 2:
            deco(x, x + 0.27, 0.42, 0.48, far - rng.uniform(0.25, 0.5), near + rng.uniform(0.25, 0.5), "timber_weathered")
        x += 0.31
    place("rowing_boat", 26.6, SEA - 0.24, -37.4, 0.5)
    place("rowing_boat", -19.6, SEA - 0.24, -37.2, -0.35, hue=1)


# --- The port to either side ----------------------------------------------------------------
def box_stack(x, z, rows, look_seed, along="z"):
    """Far containers: plain clad boxes with their frames."""
    rng = random.Random(look_seed)
    looks = ("cladding_oxide", "cladding_sage", "cladding_grey", "cladding_oxide", "corrugated_rusty", "cladding_sage", "paint_navy")
    for j, count in enumerate(rows):
        for k in range(count):
            y = STREET + k * 2.6
            a0, a1 = (z + j * 6.35, z + j * 6.35 + 6.06) if along == "z" else (x + j * 6.35, x + j * 6.35 + 6.06)
            look = rng.choice(looks)
            q = rng.uniform(-0.06, 0.06)
            if along == "z":
                deco(x + q, x + 2.44 + q, y, y + 2.58, a0, a1, look, chunk="far")
                for c in (a0 + 0.012, a1 - 0.152):  # short of the end face, or the two fight
                    deco(x + q - 0.02, x + 2.46 + q, y, y + 2.59, c, c + 0.14, IRON, chunk="far")
            else:
                deco(a0, a1, y, y + 2.58, z + q, z + 2.44 + q, look, chunk="far")
                for c in (a0 + 0.012, a1 - 0.152):  # short of the end face, or the two fight
                    deco(c, c + 0.14, y, y + 2.59, z + q - 0.02, z + 2.46 + q, IRON, chunk="far")


def shed(x0, x1, z0, z1, eave, ridge, along, look, roof_look="roof_sheet", gable=None):
    deco(x0, x1, STREET, eave, z0, z1, look, chunk="far")
    a = ((x0 - 0.2, x1 + 0.2, z0 - 0.3, z1 + 0.3) if along == "x" else (z0 - 0.2, z1 + 0.2, x0 - 0.3, x1 + 0.3))
    mid = (a[2] + a[3]) / 2
    pts = [(q, y, b) if along == "x" else (b, y, q) for q in a[:2] for b, y in ((a[2], eave), (a[3], eave), (mid, ridge))]
    PARTS.append({"kind": "hull", "look": roof_look if along == "x" else roof_look + "_x", "points": pts, "chunk": "far"})
    ends = (x0 - 0.21, x1 + 0.21) if along == "x" else (z0 - 0.21, z1 + 0.21)
    for q in ends:
        pts = [(q + d, y, b) if along == "x" else (b, y, q + d) for d in (-0.01, 0.01) for b, y in ((a[2] + 0.3, eave), (a[3] - 0.3, eave), (mid, ridge - 0.08))]
        PARTS.append({"kind": "hull", "look": gable or look, "points": pts, "chunk": "far"})


def level_crane(x, z, yaw, h=22.0, jib=20.0, look="paint_blue"):
    """A level-luffing quay crane, a silhouette with its bones showing."""
    at = Local(x, STREET, z, yaw)
    for sx in (-1, 1):
        for sz in (-1, 1):
            far_tube(at, [(sx * 3.2, 0.0, sz * 3.2), (sx * 1.6, h * 0.45, sz * 1.6)], 0.32, look, 4)
        far_tube(at, [(sx * 3.0, h * 0.06, -3.0), (sx * 3.0, h * 0.06, 3.0)], 0.25, look, 4)
        far_tube(at, [(sx * 2.9, 1.5, -2.9), (sx * 1.7, h * 0.4, 1.7)], 0.12, look, 4)
    far_box(at, -2.2, 2.2, h * 0.45, h * 0.47, -2.6, 2.6, IRON)
    far_box(at, -1.6, 1.6, h * 0.47, h * 0.62, -3.2, 1.8, look)
    far_box(at, 0.4, 1.7, h * 0.49, h * 0.6, 1.8, 2.8, "glass_dark")
    far_tube(at, [(-0.9, h * 0.62, -1.5), (0.0, h, -0.6), (0.9, h * 0.62, -1.5)], 0.18, look, 4)
    far_tube(at, [(0.0, h, -0.6), (0.0, h * 0.62, 1.6)], 0.18, look, 4)
    tip = (0.0, h * 1.18, jib)
    for s in (-1, 1):
        far_tube(at, [(s * 1.0, h * 0.55, 1.8), tip], 0.16, look, 4)
    far_tube(at, [(0.0, h * 0.62, 1.9), (0.0, h * 1.24, jib * 0.9), tip], 0.12, look, 4)
    for k in range(1, 8):
        t = k / 8
        far_tube(at, [(-1.0 * (1 - t), h * (0.55 + 0.63 * t), 1.8 + (jib - 1.8) * t), (1.0 * (1 - t), h * (0.55 + 0.63 * t), 1.8 + (jib - 1.8) * t)], 0.06, look, 3)
        far_tube(at, [((-1.0 if k % 2 else 1.0) * (1 - t), h * (0.55 + 0.63 * t), 1.8 + (jib - 1.8) * t), (0.0, h * (0.62 + 0.62 * min(1.0, t / 0.9)), 1.9 + (jib * 0.9 - 1.9) * min(1.0, t / 0.9))], 0.06, look, 3)
    far_tube(at, [(0.0, h, -0.6), tip], 0.04, IRON, 3)
    far_tube(at, [tip, (0.0, h * 0.42, jib)], 0.05, IRON, 3)
    far_box(at, -0.35, 0.35, h * 0.38, h * 0.42, jib - 0.3, jib + 0.3, "paint_yellow")


def rail_fence(x, z0, z1, side, plinth=0.45, h=2.7):
    """Railings on a concrete plinth: spiked iron pales between piers, the port behind them."""
    f = Face("z", x, side)
    f.box(z0, z1, STREET, plinth, -0.3, 0.0, "concrete_wall", detail=False)
    f.course(z0, z1, plinth, 0.08, 0.04, "kerb_stone")
    n = max(1, round((z1 - z0) / 3.2))
    for i in range(n + 1):
        a = z0 + (z1 - z0) * i / n
        f.box(a - 0.05, a + 0.05, plinth, h + 0.05, -0.2, -0.1, IRON, detail=False)
    for y in (plinth + 0.22, h - 0.3):
        f.box(z0, z1, y, y + 0.045, -0.17, -0.13, IRON, detail=False)
    k = round((z1 - z0) / 0.16)
    rng = random.Random(round(z0 * 9 + x))
    for i in range(k):
        a = z0 + (z1 - z0) * (i + 0.5) / k
        if rng.random() < 0.03:
            continue
        f.hull([(a + u, y, d) for u in (-0.012, 0.012) for y in (plinth + 0.08, h) for d in (-0.162, -0.138)] + [(a, h + 0.13, -0.15)], IRON)


def boundary_wall(x, z0, z1, side, h, look, cope="kerb_stone", piers=True, seed=0):
    """A yard wall with its piers and coping, uneven where it has settled."""
    rng = random.Random(seed)
    f = Face("z", x, side)
    n = max(1, round((z1 - z0) / 3.4))
    for i in range(n):
        a0, a1 = z0 + (z1 - z0) * i / n, z0 + (z1 - z0) * (i + 1) / n
        t = h + rng.uniform(-0.1, 0.1)
        f.box(a0, a1, STREET, t, -0.32, 0.0, look, detail=False)
        f.box(a0, a1, t, t + 0.1, -0.38, 0.06, cope, bevel=0.02, detail=False)
        if piers:
            f.box(a0 - 0.2, a0 + 0.2, STREET, t + 0.14, -0.36, 0.09, look, detail=False)
            f.box(a0 - 0.27, a0 + 0.27, t + 0.14, t + 0.28, -0.42, 0.16, cope, bevel=0.03, detail=False)
    return f


def gates(x, z0, z1, side, h, look, sign=None):
    """A pair of sheeted steel gates between piers, chained."""
    f = Face("z", x, side)
    mid = (z0 + z1) / 2
    for a in (z0, z1):
        f.box(a - 0.3, a + 0.3, STREET, h + 0.45, -0.5, 0.1, "brick_warehouse", detail=False)
        f.box(a - 0.38, a + 0.38, h + 0.45, h + 0.62, -0.58, 0.18, "kerb_stone", bevel=0.04, detail=False)
    for a0, a1 in ((z0 + 0.32, mid - 0.03), (mid + 0.03, z1 - 0.32)):
        f.box(a0, a1, 0.1, h, -0.2, -0.16, look, detail=False)
        for y in (0.12, h * 0.5, h - 0.12):
            f.box(a0, a1, y, y + 0.1, -0.16, -0.1, IRON, detail=False)
        for a in (a0, a1 - 0.1):
            f.box(a, a + 0.1, 0.1, h, -0.16, -0.1, IRON, detail=False)
        k = round((a1 - a0) / 0.22)
        for i in range(k):
            a = a0 + (a1 - a0) * (i + 0.5) / k
            f.hull([(a + u, h, d) for u in (-0.03, 0.03) for d in (-0.19, -0.13)] + [(a, h + 0.22, -0.16)], IRON)
    f.tube([(mid - 0.25, 1.25, -0.08), (mid, 1.1, -0.04), (mid + 0.25, 1.25, -0.08)], 0.02, "steel_galv", sides=5)
    if sign:
        f.box(mid - 1.5, mid + 1.5, h * 0.62, h * 0.62 + 0.5, -0.1, -0.07, "paint_cream")
        f.text(sign, mid, h * 0.62 + 0.13, -0.058, 0.27, "paint_black", depth=0.0)
    return f


def west_port():
    x = -41.0
    # The quay goes on: a gate across it, a transit shed, cranes in the rain.
    rail_fence(x, -32.8, -24.2, 1, h=2.6)
    shed(-66.0, -47.0, -27.0, -13.0, 6.5, 9.4, "x", "cladding_grey")
    for a in (-63.0, -57.0, -51.0):
        deco(a, a + 3.6, 0.1, 4.6, -27.08, -27.0, "cladding_oxide", chunk="far")
    # Behind the kilns, a warehouse gable; then the lorry park's railings.
    deco(-49.0, x, STREET, 5.6, -24.2, -18.6, "brick_warehouse")
    f = Face("z", x, 1)
    f.course(-24.2, -18.6, 5.4, 0.2, 0.1)
    rail_fence(x, -18.6, -7.6, 1)
    box_stack(-46.5, -17.8, (3, 2), 11)
    box_stack(-49.4, -17.0, (2, 3), 12)
    # The haulier's: the lorry backed in under its canopy.
    b = Front(-52.0, x, -7.6, 10.6, 6.4, "blockwork_painted", looks={"E": "blockwork_painted"})
    e, wall = b.face["E"], b.walls["E"]
    wall.holes.append((-0.6, 8.1, STREET, 4.4, False))
    deco(-46.0, -45.9, STREET, 4.4, -0.6, 8.1, "paint_black")
    deco(-46.0, x, STREET, 1.0, -0.6, 8.1, "concrete_wall")
    for q in (-0.62, 8.08):
        deco(-46.0, x - T, 1.0, 4.4, q, q + 0.04, "blockwork_painted")
    deco(-46.0, x, 4.4, 4.5, -0.6, 8.1, "timber_tarred")
    e.box(-0.75, 8.25, 4.4, 4.75, 0.0, 0.12, IRON, detail=False)
    for k in range(9):
        e.box(-0.6, 8.1, 3.75 + 0.075 * k, 3.79 + 0.075 * k, -0.2, -0.12, "steel_galv", detail=False)
    for a in (-0.95, 8.15):
        e.box(a, a + 0.3, 0.0, 1.1, 0.0, 0.3, "paint_yellow", bevel=0.03)
    b.window("E", -6.6, -4.9, 1.1, 2.5, frame=IRON, panes=(4, 4))
    b.window("E", -4.0, -2.3, 1.1, 2.5, frame=IRON, panes=(4, 4))
    e.text("TAIT  BROS  HAULAGE", 3.75, 5.2, 0.014, 0.72, "paint_navy", depth=0.0)
    e.course(-7.6, 10.6, 6.3, 0.16, 0.08, "kerb_stone")
    e.downpipe(9.6, STREET, 6.2)
    b.emit("NSE")
    deco(-52.0, x, 6.4, 6.46, -7.6, 10.6, "roof_felt", faces="top")
    # Down the lane: a stone yard wall, a doorway bricked up, the gasworks over it.
    f = boundary_wall(x, 14.6, 20.0, 1, 2.9, STONE, seed=2)
    f.box(16.6, 17.6, STREET, 2.2, 0.0, 0.03, "brick_warehouse", detail=False)
    f.lintel(16.6, 17.6, 2.2, "kerb_stone", d=0.06)
    deco(-44.0, x, STREET, 3.6, 10.6, 14.6, "brick_warehouse")
    # The foot of the street: the harbour railway's gate, its rails running under it.
    f = gates(x, 20.4, 25.4, 1, 3.0, "paint_green", "HARBOUR RAILWAY")
    shed(-58.0, -46.5, 17.0, 33.0, 5.2, 8.6, "z", "brick_warehouse", "roof_slate")
    box_stack(-46.0, 11.0, (1,), 13)
    box_stack(-72.0, -8.0, (3, 4, 2), 14)
    level_crane(-78.0, -29.5, 2.6, 24.0, 21.0, "paint_blue")
    level_crane(-112.0, -30.0, 2.1, 24.0, 21.0, "paint_grey")
    shed(-104.0, -76.0, -26.0, -10.0, 8.5, 12.5, "x", "brick_warehouse", "roof_slate")
    for a, b_, r, h in ((-92.0, 12.0, 7.5, 13.0), (-110.0, 20.0, 9.0, 11.0)):
        place("far_tank", a, STREET, b_, r=r, h=h, look="paint_grey", chunk="far")


def east_port():
    x = 41.0
    rail_fence(x, -30.8, -23.6, -1, h=2.6)
    # The oil jetty's pipes along a blockwork wall.
    f = boundary_wall(x, -23.6, -18.6, -1, 3.3, "blockwork_painted", cope="concrete_wall", seed=4)
    for y, r, look in ((1.9, 0.09, "paint_oxide"), (2.2, 0.06, "steel_galv"), (2.42, 0.06, "paint_yellow")):
        f.tube([(-23.6, y, 0.2), (-18.6, y, 0.2)], r, look, sides=8, detail=False)
    for a in (-22.8, -20.8):
        f.box(a, a + 0.06, 1.7, 2.6, 0.0, 0.3, IRON)
    gates(x, -13.7, -8.0, -1, 3.1, "paint_blue", "FREIGHT  ONLY")
    deco(x, 45.0, STREET, 3.4, -18.6, -13.9, "concrete_wall")
    rail_fence(x, -7.7, 5.0, -1)
    for a, b_, r, h, look in ((60.0, -8.0, 6.5, 10.0, "paint_grey"), (74.0, 2.0, 8.0, 12.0, "paint_grey"), (62.0, 9.0, 5.0, 8.0, "paint_grey"), (96.0, -14.0, 11.0, 14.0, "paint_grey")):
        place("far_tank", a, STREET, b_, r=r, h=h, look=look, chunk="far")
    box_stack(45.4, -6.8, (2, 1), 21)
    # The timber merchant's: a long corrugated shed hard on the yard, planks end-on under its lean-to.
    shed(41.3, 54.0, 5.2, 18.0, 5.6, 8.2, "x", "corrugated_rusty", "roof_sheet")
    f = Face("z", x, -1)
    f.box(5.0, 18.2, STREET, 0.6, -0.3, 0.02, "concrete_wall", detail=False)
    f.box(7.6, 11.4, 0.1, 3.9, -0.3, -0.18, "timber_tarred", detail=False)
    f.boarded_door(7.7, 11.3, 0.1, 3.8, -0.18, "timber_painted_green")
    f.box(7.2, 14.8, 3.95, 4.05, -0.3, -0.05, IRON, detail=False)
    sash(f, 13.4, 16.0, 1.4, 2.6, "window_office", (5, 2), d=-0.2, look="timber_painted_green")
    f.text("BALTIC  TIMBER  CO", 11.6, 4.55, -0.27, 0.62, "paint_cream", depth=0.0)
    # The end of Smokehouse Row: steps climbing out of the street between two houses, an iron gate across them.
    deco(x, 50.0, STREET, 6.8, 18.2, 20.1, "render_white")
    f = Face("z", x, -1)
    f.course(18.2, 20.1, STREET, 0.5, 0.05, "kerb_stone")
    sash(f, 18.7, 19.5, 3.7, 5.2, "window_curtain", (2, 4))
    sash(f, 18.75, 19.45, 1.0, 2.3, "window_dark", (2, 4))
    pitched_roof(x, 50.0, 18.2 - 3.0, 20.1, 6.8, 9.0, "x", gable="render_white", verge=WHITE, collide=False)
    deco(x, 52.0, STREET, 7.6, 23.6, 25.0, "brick_warehouse")
    sash(f, 23.95, 24.65, 3.8, 5.3, "window_dark", (2, 3))
    f.course(23.6, 25.0, 3.3, 0.12, 0.05)
    for k in range(26):
        q = x + 0.9 + k * 0.42
        deco(q, q + 0.46, STREET, 0.17 * (k + 1), 20.1, 23.6, "kerb_stone")
    tube([(x + 0.9, 0.95, 21.85), (x + 11.6, 5.3, 21.85)], 0.03, IRON, sides=6, detail=False)
    for k in range(6):
        q = x + 1.0 + k * 2.0
        tube([(q, 0.41 * (q - x - 0.9), 21.85), (q, 0.41 * (q - x - 0.9) + 0.92, 21.85)], 0.025, IRON, sides=6, detail=False)
    for i in range(23):
        a = 20.18 + i * 0.15
        f.hull([(a + u, y, d) for u in (-0.011, 0.011) for y in (0.06, 2.0 + 0.35 * math.sin(PI * (a - 20.1) / 3.5)) for d in (-0.16, -0.138)], IRON)
    for y in (0.25, 1.15, 1.95):
        f.box(20.1, 23.6, y, y + 0.05, -0.17, -0.13, IRON)
    deco(52.6, 60.0, 4.0, 12.0, 16.0, 27.0, "render_sea")
    pitched_roof(52.6, 60.0, 16.0, 27.0, 12.0, 14.6, "z", gable="render_sea", verge=WHITE, collide=False)
    h = Face("z", 52.6, -1)
    for a in (18.6, 21.3, 24.0):
        for y in (5.4, 8.6):
            sash(h, a, a + 1.0, y, y + 1.6, "window_room" if (a, y) in ((21.3, 8.6), (24.0, 5.4)) else "window_dark", (2, 4))
    level_crane(70.0, -26.5, 3.6, 24.0, 21.0, "paint_grey")
    shed(78.0, 112.0, -30.0, -18.0, 9.0, 13.0, "x", "cladding_oxide")
    box_stack(47.0, -22.0, (2, 3), 22)
    box_stack(56.0, 14.0, (1, 2), 23, "x")


def ground():
    # Under the fronts themselves, so no door shows daylight at its foot.
    for x0, x1, z0 in ((-46.0, -13.0, 25.9), (-13.0, 13.0, 32.9), (13.0, 46.0, 24.9)):
        deco(x0, x1, STREET - 0.06, STREET - 0.012, z0, 37.0, "asphalt_worn", faces="top")
    deco(-520.0, 520.0, SEA - 0.05, SEA, -640.0, -31.0, "sea", faces="top", chunk="far")
    for x0, x1, z in ((-160.0, -13.0, -33.0), (-13.0, 13.0, -36.0),
                      # Broken where the freight quay's edge lies in the sea (quay.py).
                      (13.0, 16.0, -31.0), (23.0, 26.5, -31.0), (32.0, 160.0, -31.0)):
        deco(x0, x1, SEA - 2.0, STREET, z - 0.6, z, "kerb_stone", chunk="far")
    for x0, x1 in ((-160.0, -41.0), (41.0, 160.0)):
        deco(x0, x1, STREET - 0.1, STREET - 0.03, -33.0 if x0 < 0 else -31.0, 40.0, "quay_concrete", faces="top", chunk="far")
    deco(-160.0, 160.0, STREET - 0.1, STREET - 0.05, 34.0, 160.0, "asphalt_worn", faces="top", chunk="far")


def moored():
    coaster(33.0, -66.0, PI / 2 - 0.16)


PIECES = (ground, kiln_house, net_makers_house, bomb_gap, low_shops, corner_house, mission, bakery, burnt_house, bank,
          post_office, big_smokehouse, bay_houses, sail_loft, town, moored, breakwater_arm, headland, old_jetty,
          west_port, east_port)


def build():
    for piece in PIECES:
        piece()
    fronts.build()
