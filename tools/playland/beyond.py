"""Past the fence: the lake with its shore and boats, woods and hills, the big wheel, the pirate ship, the
water slides, the hotel, and the car park. Coarser the farther off; nobody walks here."""

import math
import random

import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

import park_plants  # noqa: F401  (adds the trees to the prop library)
from playland import planting
from playland.common import *  # noqa: F403
from playland.common import kit, place, plan  # noqa: F401

rng = random.Random(10)
WATER = -1.0
# The lake's near shore either side of the park; between them it follows the park's own edge (`ground_shape`).
WEST = [(-330, -8), (-190, -26), (-130, -40), (-92, -36), (-70, -26)]
EAST = [(70, -24), (94, -34), (128, -40), (190, -24), (330, -10)]
# Where the big things stand, 24 m or more past a park that reaches 46 m east and west and 37 m south. The
# gates' middles are the plan's: the visitors' avenue runs west to the car park, the guests' east to the hotel.
WHEEL, SHIP, SLIDES, HOTEL = (74.0, 52.0), (-64.0, 36.0), (6.0, 84.0), (95.0, 2.0)
GATE, HOTEL_GATE = (-46.0, -2.5), (46.0, 2.0)
LOT = box(-120, -22, -80, 17)
LAWN = "#74a04a"
WOODS = ("#41682f", "#4c7636", "#38602f", "#587f3a")
BAY = box(-25, -62, 19, -25)                                    # the lakeside module's splash pool and pier


def ground_shape():
    """The dry land: everything south of the lake, and the park with a strip round it wherever its edge runs."""
    south = Polygon([*WEST, *EAST, (330, 330), (-330, 330)])
    return unary_union([south, outline.buffer(2.0, join_style="mitre").buffer(1.5).buffer(-1.5)])


def shoreline(ground):
    """The water's edge near the park, west to east."""
    edge = ground.exterior.difference(box(-400, 20, 400, 400)).intersection(box(-329, -200, 329, 20))
    line = max((g for g in getattr(edge, "geoms", [edge])), key=lambda g: g.length) if edge.geom_type != "MultiLineString" else shapely.line_merge(edge)
    line = max(line.geoms, key=lambda g: g.length) if line.geom_type == "MultiLineString" else line
    return line if line.coords[0][0] < line.coords[-1][0] else line.reverse()


def hillside(x, z):
    """The ground's height past the park, rising to ridges on every side, the lake in the north between them."""
    r, a = np.hypot(x, z * 1.05), np.arctan2(z, x)
    wave = np.sin(a * 3 + 1.3) * .5 + np.sin(a * 7 + .4) * .3 + np.sin(a * 13 + 2.1) * .2
    first = np.clip((r - (118 + 16 * np.sin(a * 5 + .8))) / 60, 0, 1)
    second = np.clip((r - 205) / 80, 0, 1)
    rise = lambda t: t * t * (3 - 2 * t)  # noqa: E731
    return rise(first) * (15 + 8 * wave) + rise(second) * (28 + 20 * np.sin(a * 4 + 2.2) + 9 * np.sin(a * 11))


def canopy(x, z):
    """The tops of the trees over it: lumps."""
    return 2.6 * np.sin(x * .33 + 1.7 * np.sin(z * .11)) * np.sin(z * .37 + 1.3 * np.sin(x * .13)) + 1.4 * np.sin(x * .71 + z * .53)


def surface(points, colours, material):
    """A grid of points (rows, columns, 3) as one smooth sheet, with a linear colour at each."""
    across, down = np.gradient(points, axis=1), np.gradient(points, axis=0)
    n = np.cross(down, across)
    n *= np.where(n[..., 1:2] < 0, -1, 1)
    n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9)
    pick_ = lambda g: np.stack([g[:-1, :-1], g[1:, :-1], g[1:, 1:], g[:-1, :-1], g[1:, 1:], g[:-1, 1:]], 2).reshape(-1, 3, g.shape[-1])  # noqa: E731
    p, m, c = pick_(points), pick_(n), pick_(np.concatenate([colours, np.full((*colours.shape[:2], 1), .5)], -1))
    back = np.einsum("ij,ij->i", np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), m.sum(axis=1)) < 0
    for g in (p, m, c):
        g[back] = g[back][:, ::-1]
    kit.meshes.setdefault((kit.chunk, material), []).append((p, m, c))


def land():
    kit.chunk = "far_land"
    ground = ground_shape()
    near = ground.intersection(box(-120, -60, 120, 120))
    beach = shoreline(ground).buffer(1.95, cap_style="flat").difference(outline.buffer(4))              # `shore` lays its sand there
    lawn = near.difference(outline.buffer(-.1)).difference(beach)
    kit.flat(beach.intersection(ground), -.034, "#e0cb98", "soil")
    kit.flat(lawn, -.03, LAWN, "grass")
    stripes = shapely.affinity.rotate(unary_union([box(x, -130, x + 3.2, 130) for x in np.arange(-130, 130, 6.4)]), 24, origin=(0, 0))
    kit.flat(lawn.intersection(stripes).intersection(outline.buffer(38, join_style="mitre")), -.022, shade(LAWN, 1.08), "grass")      # mown
    kit.flat(outline.buffer(5).intersection(ground).intersection(box(-60, -60, 60, -22)).difference(outline.buffer(-.1)), -.012, "#d5c4a0", "paving")   # the quay
    # Hills, all the way round but over the lake, whose far shore they come down to.
    steps, rings = 176, np.array([96, 112, 128, 144, 160, 178, 198, 220, 246, 276, 310, 350])
    a = np.linspace(0, math.tau, steps + 1)
    A, R = np.meshgrid(a, rings)
    wobble = 6 * np.sin(A * 23) * np.sin(R * .2)
    X, Z = np.cos(A) * (R + wobble), np.sin(A) * (R + wobble)
    H = hillside(X, Z)
    reach = 150 + 14 * np.sin(A * 5 + 1) + 8 * np.sin(A * 9)
    lake = (Z < -30) & (np.hypot(X, Z) < reach)
    bank = np.where(Z < -30, np.clip((np.hypot(X, Z) - reach) / 55, 0, 1), 1)          # the woods come down to the water
    wooded = np.clip((np.hypot(X, Z) - 118) / 20, 0, 1)
    Y = np.where(lake, -3.0, bank * (H + wooded * (3.2 + canopy(X, Z))) - .1)
    Y[0] = np.where(lake[0], -3.0, -.4)
    grid = np.stack([X, Y, Z], -1)
    dark, light, lawn = (np.array(linear(c)) for c in (WOODS[2], WOODS[3], LAWN))
    mottle = np.clip(.5 + .35 * np.sin(X * .061 + 2 * np.sin(Z * .043)) + .3 * np.sin(Z * .083 + X * .029), 0, 1)[..., None]
    surface(grid, np.where((R > 112)[..., None], dark + (light - dark) * mottle, lawn), "woods")
    kit.chunk = "far_water"
    kit.flat(box(-420, -420, 420, -15).difference(ground.buffer(-1.5)), WATER, "#1f6680", "water")


def shore():
    """A stone edge along the park, and sand and boulders either side of it."""
    kit.chunk = "far_shore"
    line = shoreline(ground_shape()).segmentize(9)
    quay = [[]]
    for (ax, az), (bx, bz) in zip(line.coords, line.coords[1:]):
        d = np.array([bx - ax, bz - az]) / (math.dist((ax, az), (bx, bz)) or 1)
        n = np.array([d[1], -d[0]])                             # toward the water
        if outline.distance(Point((ax + bx) / 2, (az + bz) / 2)) < 3.2:
            for y0, y1, off, tint, stuff in ((-2.2, -.18, 0, "#b5a58b", "brick"), (-1.3, -.72, .02, "#5b6650", "concrete")):   # the wall, and its tide mark
                kit.quad((ax + n[0] * off, y0, az + n[1] * off), (bx + n[0] * off, y0, bz + n[1] * off), (bx + n[0] * off, y1, bz + n[1] * off), (ax + n[0] * off, y1, az + n[1] * off), tint, stuff, (n[0], 0, n[1]))
            quay[-1] += [(ax, az), (bx, bz)]
            continue
        if quay[-1]:
            quay.append([])
        m = np.array([ax + bx, az + bz]) / 2
        kit.quad((ax - n[0] * 2, .02, az - n[1] * 2), (bx - n[0] * 2, .02, bz - n[1] * 2), (bx + n[0] * 4, -1.5, bz + n[1] * 4), (ax + n[0] * 4, -1.5, az + n[1] * 4), "#e0cb98", "soil", UP)
        if np.hypot(*m) < 150 and rng.random() < .7:
            boulder((m[0] + rng.uniform(-3, 3), -.9, m[1] + rng.uniform(-3, 0)), rng.uniform(.5, 1.7))
    for run in quay:
        if len(run) > 1:                                        # its coping
            kit.extrude(LineString(run).simplify(.02).buffer(.3, join_style="mitre"), -.2, .06, "#d8cbb0", "concrete", under=True)


def boulder(at, r):
    """A rounded stone."""
    n, m = 8, 4
    bump = [[1.0] * n, *([rng.uniform(.8, 1.15) for _ in range(n)] for _ in range(m))]
    tint, at = rng.choice(("#cfc5b2", "#c2bba9", "#d8cdb8")), np.array(at)
    out = lambda i, j: np.array([math.sin(.62 * math.pi * i / m) * math.cos(math.tau * j / n) * 1.25, math.cos(.62 * math.pi * i / m) * .72, math.sin(.62 * math.pi * i / m) * math.sin(math.tau * j / n)])  # noqa: E731
    for i in range(m):
        for j in range(n):
            ring = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            p = [at + r * bump[a][b % n] * out(a, b) for a, b in ring]
            d = [out(a, b) + UP * .15 for a, b in ring]
            d = [v / np.linalg.norm(v) for v in d]
            for k in ((0, 1, 2), (0, 2, 3)) if i else ((0, 1, 2),):
                kit.faces([p[q] for q in k], [d[q] for q in k], tint, "rock")


def woods():
    """Real trees near the fence; farther off, crowns massed on the slopes."""
    kit.chunk = None
    keep = unary_union([Point(WHEEL).buffer(16), Point(SHIP).buffer(12), Point(SLIDES).buffer(18), box(HOTEL[0] - 26, HOTEL[1] - 31, HOTEL[0] + 14, HOTEL[1] + 31),
                        *(LineString([(at[0] * .3, at[1] * .3), at]).buffer(9) for at in (WHEEL, SHIP, SLIDES)),                   # seen from the park, between the trees
                        LOT.buffer(3), box(LOT.bounds[2], GATE[1] - 12, -40, GATE[1] + 12), box(40, HOTEL_GATE[1] - 14, 90, HOTEL_GATE[1] + 14), BAY])
    inland = ground_shape().buffer(-3).difference(unary_union([outline.buffer(12), keep]))
    # Loose clumps on the lawn round the park, thicker farther off, so the edge stays airy.
    spots, tries = [], 0
    while len(spots) < 115 and tries < 12000:
        tries += 1
        t = rng.random() * math.tau
        r = 52 + 52 * rng.random() ** .9
        p = Point(math.cos(t) * r * 1.12, math.sin(t) * r)
        if not inland.contains(p):
            continue
        far = outline.distance(p)
        clump = math.sin(p.x * .19 + 1.1) + math.sin(p.y * .23 + .4 + p.x * .05)
        if far < 34 and clump < .55 or any(p.distance(q) < (4.4 if far > 34 else 5.2) for q in spots):
            continue
        spots.append(p)
        name = "park_tree_blossom" if far < 26 and rng.random() < .3 else rng.choice(("park_tree_round", "park_tree_tall", "park_tree_tall"))
        place("Trees", name, (p.x, -.05, p.y), rng.uniform(0, 360), None, rng.uniform(.9, 1.3) * (1.15 if far > 30 else 1))
    # The far shore's front row, real trees too: the wood seen most, from all along the lake.
    for k in range(120):
        t = -math.pi + math.pi * (k + rng.uniform(.2, .8)) / 120
        r = 150 + 14 * math.sin(t * 5 + 1) + 8 * math.sin(t * 9) + rng.uniform(2, 9)
        x, z = math.cos(t) * r, math.sin(t) * r
        if z < -44:
            place("Trees", rng.choice(("park_tree_round", "park_tree_tall", "park_tree_tall")), (x, -.4, z), rng.uniform(0, 360), None, rng.uniform(1.15, 1.75))
    kit.chunk = "far_crowns"
    for k in range(1050):
        t = rng.random() * math.tau
        reach = 150 + 14 * math.sin(t * 5 + 1) + 8 * math.sin(t * 9)
        over = math.sin(t) * reach < -30                        # across the lake: thickest along the water's edge
        r = reach + 11 + 58 * rng.random() ** 1.5 if over else rng.uniform(98, 190)
        x, z = math.cos(t) * r, math.sin(t) * r
        if not over and not inland.contains(Point(x, z)):
            continue
        bank = min(1, max(0, (r - reach) / 55)) if over else 1
        s = rng.uniform(3.4, 6.6) * (1.25 if r > 150 else 1)
        crown((x, max(float(hillside(x, z)), 0) * bank + s * .5, z), s, rng.choice(WOODS), 7 if r < 135 else 6)


def crown(at, r, tint, n=7):
    """A distant tree's crown: a lumpy ball, open underneath."""
    m = 3 if n > 6 else 2
    bump = [[.86] * n, *([rng.uniform(.82, 1.16) for _ in range(n)] for _ in range(m))]
    grid = np.array([[np.array(at) + r * bump[i][j % n] * np.array([math.sin(.1 + 2.0 * i / m) * math.cos(math.tau * j / n), math.cos(.1 + 2.0 * i / m) * 1.05, math.sin(.1 + 2.0 * i / m) * math.sin(math.tau * j / n)]) for j in range(n + 1)] for i in range(m + 1)])
    out = grid - np.array(at)
    out /= np.linalg.norm(out, axis=-1, keepdims=True)
    pick_ = lambda g: np.stack([g[:-1, :-1], g[1:, :-1], g[1:, 1:], g[:-1, :-1], g[1:, 1:], g[:-1, 1:]], 2).reshape(-1, 3)  # noqa: E731
    kit.faces(pick_(grid), pick_(out), shade(tint, rng.uniform(.9, 1.15)), "woods")


# --- On the lake ----------------------------------------------------------------------------------------
def boats():
    kit.chunk = "far_boats"
    for x, z, yaw, tint in ((-52, -50, .6, WHITE), (-45, -62, 2.2, PINK), (-32, -51, 1.2, YELLOW), (24, -45, -.5, WHITE), (33, -45, .4, TEAL), (39, -62, 2.6, PINK), (46, -57, 1.4, YELLOW)):    # clear of the Comet's legs and the drop tower
        swan(Frame(x, z, yaw, WATER), tint)
    line = LineString([(-52, -44), (-46, -66), (-10, -72), (30, -68), (50, -46)]).segmentize(4)
    for p in line.coords:                                       # the boating pool's buoys
        kit.ball((p[0], WATER + .05, p[1]), .28, ORANGE, sides=8, rings=5)
    # A boathouse on the far shore, with its landing stage.
    f = Frame(-78, -48, 1.0, 0)
    kit.block(f, -7, 7, -.2, 3.6, 0, 7, "#d9534a", "boards")
    kit.block(f, -7.1, 7.1, -.3, .5, -.1, 7.1, WHITE, "paint")
    for x in (-4.4, 0, 4.4):
        kit.block(f, x - 1.5, x + 1.5, .1, 2.8, -.08, .1, "#2a3a48", "window")
        for u in (-1.6, 1.6):
            kit.block(f, x + u - .1, x + u + .1, .1, 2.95, -.14, .1, WHITE)
        kit.block(f, x - 1.7, x + 1.7, 2.8, 3.0, -.14, .1, WHITE)
    gable(f, -7.6, 7.6, 3.6, 6.4, -.6, 7.6, "#3f6f8f")
    kit.block(f, -9, 9, -.35, -.15, -7, 0, "#b98f60", "planks")
    for x in (-8.6, -3, 3, 8.6):
        for z in (-6.7, -3.4):
            kit.tube(f.at(x, -2, z), f.at(x, .6, z), .14, colour="#8a6844", material="planks", sides=6)


def swan(f, tint):
    """A swan pedalo."""
    kit.ball(f.at(0, .25, 0), (1.15, .42, .8), tint, sides=12, rings=6, turn=np.column_stack([f.way(1, 0), UP, f.way(0, 1)]))
    kit.block(f, -.55, .45, .5, .62, -.5, .5, "#3b4650")
    for z in (-.27, .27):
        kit.block(f, -.5, -.36, .55, 1.15, z - .2, z + .2, RED)
    neck = [(.85, .4), (1.12, .8), (1.02, 1.25), (.92, 1.6), (1.05, 1.85), (1.25, 1.88)]
    for (x0, y0), (x1, y1) in zip(neck, neck[1:]):
        kit.tube(f.at(x0, y0, 0), f.at(x1, y1, 0), .15, .13, WHITE, sides=8)
    kit.ball(f.at(1.25, 1.88, 0), (.2, .16, .16), WHITE, sides=8, rings=5)
    kit.tube(f.at(1.38, 1.86, 0), f.at(1.66, 1.78, 0), .08, .02, ORANGE, sides=6)
    for s in (-1, 1):
        kit.ball(f.at(-.35, .62, .68 * s), (.75, .34, .12), WHITE, sides=8, rings=5, turn=np.column_stack([f.way(1, 0), UP, f.way(0, 1)]))
        for x in (-.75, .55):
            kit.tube(f.at(x, .55, .52 * s), f.at(x, 1.62, .45 * s), .025, colour=WHITE, sides=4)
    kit.block(f, -.9, .7, 1.6, 1.68, -.62, .62, tint if tint != WHITE else BLUE, "canvas")


def gable(f, x0, x1, y0, y1, z0, z1, tint, material="roofing"):
    m = (z0 + z1) / 2
    for z in (z0, z1):
        kit.quad(f.at(x0, y0, z), f.at(x1, y0, z), f.at(x1, y1, m), f.at(x0, y1, m), tint, material, UP + f.way(0, z - m) * .1)
    for x, s in ((x0, -1), (x1, 1)):
        kit.faces([f.at(x, y0, z0), f.at(x, y0, z1), f.at(x, y1, m)], [f.way(s, 0)] * 3, WHITE, "boards")
    kit.quad(f.at(x0, y0, z0), f.at(x1, y0, z0), f.at(x1, y0, z1), f.at(x0, y0, z1), WHITE, "paint", -UP)


# --- The big wheel --------------------------------------------------------------------------------------
def wheel():
    """The big wheel, past the Midway's end."""
    kit.chunk = "far_wheel"
    c, face = np.array([WHEEL[0], 21.5, WHEEL[1]]), np.array([-.86, 0, -.51])
    right = np.cross(UP, face)
    R, n = 17.0, 20
    at = lambda r, a, d=0.0: c + (right * math.cos(a) + UP * math.sin(a)) * r + face * d  # noqa: E731
    for d in (-1.1, 1.1):
        for r, thick, sides in ((R, .13, 6), (R - 1.7, .1, 5), (6.2, .08, 5)):
            count = 40 if r > 8 else 20
            for k in range(count):
                kit.tube(at(r, math.tau * k / count, d), at(r, math.tau * (k + 1) / count, d), thick, colour=WHITE, sides=sides, caps=False)
        for k in range(40):                                     # the rim's lattice
            a0, a1 = math.tau * k / 40, math.tau * (k + 1) / 40
            kit.tube(at(R if k % 2 else R - 1.7, a0, d), at(R - 1.7 if k % 2 else R, a1, d), .055, colour=WHITE, sides=4, caps=False)
        for k in range(n):                                      # spokes: a coloured strut and a pair of crossing cables
            a = math.tau * k / n
            kit.tube(at(1.2, a, d), at(R - 1.7, a, d), .08, colour=(RED, YELLOW, BLUE, TEAL, PINK)[k % 5], sides=5, caps=False)
            kit.tube(at(1.2, a + .6, d), at(R - 1.7, a + math.tau / n / 2, d), .025, colour=WHITE, sides=3, caps=False)
        for s in (-1, 1):                                       # legs, braced
            foot, top = np.array([c[0], -.2, c[2]]) + right * 8.5 * s + face * math.copysign(4.4, d), c + face * math.copysign(2.6, d)
            kit.tube(foot, top, .55, .38, BLUE, sides=10)
            kit.block(Frame(foot[0], foot[2], math.atan2(right[2], right[0])), -1.1, 1.1, -.3, .7, -1.1, 1.1, "#c9bfae", "concrete")
        for t in (.3, .6):
            a, b = (np.array([c[0], -.2, c[2]]) + right * 8.5 * s + face * math.copysign(4.4, d) for s in (-1, 1))
            top = c + face * math.copysign(2.6, d)
            kit.tube(a + (top - a) * t, b + (top - b) * t, .2, colour=BLUE, sides=6)
        hub = c + face * (d * 2.45)
        kit.tube(hub, hub + face * math.copysign(.35, d), 1.5, 1.3, YELLOW, sides=16)
        for k in range(8):                                      # a star of lamps on the hub
            t = math.tau * k / 8
            kit.tube(hub + face * math.copysign(.36, d), hub + face * math.copysign(.36, d) + (right * math.cos(t) + UP * math.sin(t)) * 1.2, .05, colour="#fff2b8", material="glow", sides=4)
    kit.tube(c - face * 3, c + face * 3, .75, colour=WHITE, sides=14)
    for k in range(n):
        a = math.tau * k / n
        for s in (-1.1, 1.1):
            kit.ball(at(R + .12, a + math.tau / n / 2, s), .15, "#fff2b8", "glow", 5, 3)
        kit.tube(at(R, a, -1.1), at(R, a, 1.1), .08, colour=WHITE, sides=5)
        cabin(at(R, a), right, face, (RED, YELLOW, BLUE, TEAL, PINK)[k % 5])
    # The platform people board from, with its steps, booth, and queue roof.
    f = Frame(c[0], c[2], math.atan2(right[2], right[0]))
    kit.block(f, -7, 7, -.2, 1.3, -4.2, 4.2, "#d9c9a8", "paving")
    kit.block(f, -7.1, 7.1, 1.3, 1.45, -4.3, 4.3, YELLOW)
    for x in np.arange(-6.8, 6.9, 1.7):
        for z in (-4.1, 4.1):
            kit.tube(f.at(x, 1.4, z), f.at(x, 2.5, z), .04, colour=WHITE, sides=4)
    for z in (-4.1, 4.1):
        kit.tube(f.at(-6.8, 2.5, z), f.at(6.8, 2.5, z), .05, colour=WHITE, sides=4)
    kit.block(f, 4.2, 6.6, 1.4, 3.9, -1.3, 1.3, RED, "boards")
    kit.block(f, 4.1, 6.7, 2.4, 3.4, -1.36, 1.36, "#a9cfe0", "window")
    kit.cone(f.at(5.4, 0, 0)[[0, 2]], 3.9, 5.2, 2.0, .05, (YELLOW, WHITE), sides=12)


def cabin(p, right, face, tint):
    """A gondola hung from the rim at `p`: a round tub, windows, and a domed roof."""
    kit.tube(p, p - UP * .5, .05, colour=WHITE, sides=4)
    kit.tube(p - UP * 2.75, p - UP * 2.55, .55, .95, shade(tint, .7), sides=10)
    kit.tube(p - UP * 2.55, p - UP * 1.7, .95, 1.02, tint, sides=10, caps=False)
    kit.tube(p - UP * 1.72, p - UP * 1.6, 1.08, colour=WHITE, sides=10)
    kit.tube(p - UP * 1.6, p - UP * .95, .92, .92, "#6fa7c4", "glass", sides=8, caps=False)
    for k in range(4):
        d = (right * math.cos(k * math.pi / 2 + .78) + face * math.sin(k * math.pi / 2 + .78)) * .97
        kit.tube(p - UP * 1.65 + d, p - UP * .9 + d, .05, colour=WHITE, sides=4)
    kit.tube(p - UP * .95, p - UP * .8, 1.15, colour=WHITE, sides=10)
    kit.tube(p - UP * .8, p - UP * .38, 1.05, .15, tint, sides=10, caps=False)


# --- The pirate ship ------------------------------------------------------------------------------------
def pirate_ship():
    """A swinging galleon beside the gate, stopped with its bow up."""
    kit.chunk = "far_ship"
    f = Frame(*SHIP, .95)
    high, tilt = 11.5, .3
    n = 18
    share = np.linspace(-1, 1, n + 1)
    half = lambda s: 1.75 * (1 - abs(s) ** 3.2) + .12  # noqa: E731
    # The hull's lines, along the swing's arc: keel, bilge, wale, and a sheer that sweeps up at both ends.
    lines_ = ((0.0, lambda s: 9.15 - .35 * abs(s) ** 3), (.62, lambda s: 8.75 - .3 * s * s), (1.0, lambda s: 7.95 - .5 * s * s), (1.08, lambda s: 7.1 - 1.0 * abs(s) ** 3))

    def spot(s, radius, z):
        a = s * .78 + tilt
        return f.at(math.sin(a) * radius, high - math.cos(a) * radius, z)

    for i in range(n):
        s0, s1 = share[i], share[i + 1]
        for side in (-1, 1):
            for (w0, r0), (w1, r1), tint in zip(lines_, lines_[1:], ("#6b3a1f", "#8a4a26", "#a85c30")):
                q = [spot(s0, r0(s0), side * half(s0) * w0), spot(s1, r0(s1), side * half(s1) * w0), spot(s1, r1(s1), side * half(s1) * w1), spot(s0, r1(s0), side * half(s0) * w1)]
                kit.quad(*q, tint, "planks", f.way(0, side) - UP * .2)
            for k, tint in ((2, YELLOW), (3, YELLOW)):          # gilded rails
                w, rr = lines_[k]
                kit.tube(spot(s0, rr(s0), side * half(s0) * w), spot(s1, rr(s1), side * half(s1) * w), .09, colour=tint, sides=5, caps=False)
            w, rr = lines_[3]
            q = [spot(s, x, side * (half(s) * w - .08)) for s, x in ((s0, rr(s0)), (s1, rr(s1)), (s1, 8.0), (s0, 8.0))]
            kit.quad(*q, "#c98a55", "planks", f.way(0, -side))
        q = [spot(s, 8.0, z) for s, z in ((s0, -half(s0)), (s1, -half(s1)), (s1, half(s1)), (s0, half(s0)))]
        kit.quad(*q, "#c98a55", "planks", UP)
        if abs(s0 + s1) < 1.5:                                  # benches, and their lap bars
            m = (s0 + s1) / 2
            a, b = spot(m, 7.55, -half(m) * .85), spot(m, 7.55, half(m) * .85)
            kit.tube(a, b, .2, colour=(RED, NAVY)[i % 2], sides=6)
            kit.tube(spot(m, 7.0, -half(m) * .85), spot(m, 7.0, half(m) * .85), .04, colour=YELLOW, sides=4)
    for s in (-.35, 0, .35):                                    # gun ports
        for side in (-1, 1):
            kit.ball(spot(s, 8.3, side * half(s) * .92), .22, "#1f1a17", sides=8, rings=4)
            kit.tube(spot(s, 8.3, side * half(s) * .9), spot(s, 8.3, side * (half(s) + .5)), .13, colour="#3c4146", sides=6)
    kit.tube(spot(1.0, 7.0, 0), spot(1.22, 6.2, 0), .16, .06, YELLOW, sides=6)                    # bowsprit
    kit.ball(spot(1.02, 7.5, 0), .42, YELLOW, sides=8, rings=6)
    # A mast with a furled look-out and a skull flag, swinging with the hull.
    foot, top = spot(0, 8, 0), f.at(-math.sin(tilt) * 3.4, high + math.cos(tilt) * 3.4, 0)
    kit.tube(foot, top, .17, .1, "#7a5636", "planks", sides=8)
    lean, ahead = (top - foot) / np.linalg.norm(top - foot), f.way(1, 0)
    kit.quad(top, top + ahead * 2.1 - UP * .25, top + ahead * 2.1 - UP * 1.45, top - lean * 1.3, "#23262b", "canvas", f.way(0, 1))
    kit.quad(top, top + ahead * 2.1 - UP * .25, top + ahead * 2.1 - UP * 1.45, top - lean * 1.3, "#23262b", "canvas", f.way(0, -1))
    for z in (-.03, .03):
        kit.ball(top + ahead * 1.0 - UP * .68 + f.way(0, z), (.3, .3, .05), WHITE, sides=8, rings=5, turn=np.column_stack([ahead, UP, f.way(0, 1)]))
    # The frame it swings in.
    for z in (-3.0, 3.0):
        for x in (-6.2, 6.2):
            kit.tube(f.at(x, -.3, z * 1.25), f.at(0, high, z), .38, .3, YELLOW, sides=10)
            kit.tube(f.at(x * .5, high * .5, z * 1.12), f.at(-x * .5, high * .5, z * 1.12), .16, colour=YELLOW, sides=6)
            kit.block(f, x - .8, x + .8, -.3, .45, z * 1.25 - .8, z * 1.25 + .8, "#c9bfae", "concrete")
        kit.tube(f.at(0, high, z * .98), f.at(0, high, z * 1.12), 1.0, colour=RED, sides=16)
        kit.ball(f.at(0, high, z * 1.12), .4, YELLOW, sides=8, rings=5)
    kit.tube(f.at(0, high, -3.3), f.at(0, high, 3.3), .32, colour=RED)
    for s in (-.62, .62):
        for z in (-1.2, 1.2):
            kit.tube(f.at(0, high, z * 1.3), spot(s, 7.4, z), .14, colour=WHITE, sides=6)
    kit.block(f, -7.5, 7.5, -.2, .5, -5.6, -4.2, "#d9c9a8", "paving")
    kit.block(f, -7.5, 7.5, -.2, .5, 4.2, 5.6, "#d9c9a8", "paving")


# --- The rest of the resort -------------------------------------------------------------------------------
def slides():
    """Water slides winding down from a tower, over the staff's fence."""
    kit.chunk = "far_slides"
    (cx, cz), high = SLIDES, 21.0
    for x in (-3, 3):
        for z in (-3, 3):
            kit.tube((cx + x, -.2, cz + z), (cx + x, high + 3, cz + z), .22, colour=WHITE, sides=6)
    f = Frame(cx, cz)
    for k in range(6):
        y = high * (k + 1) / 6
        kit.block(f, -3.2, 3.2, y - .2, y, -3.2, 3.2, "#cfd8dc", "paint")
        for a, b in (((-3, -3), (3, -3)), ((3, -3), (3, 3)), ((3, 3), (-3, 3)), ((-3, 3), (-3, -3))):
            kit.tube((cx + a[0], y - high / 6, cz + a[1]), (cx + b[0], y, cz + b[1]), .07, colour=TEAL, sides=4)
            kit.tube((cx + a[0], y + 1, cz + a[1]), (cx + b[0], y + 1, cz + b[1]), .05, colour=TEAL, sides=4)
    kit.cone((cx, cz), high + 3, high + 6, 5, .1, (TEAL, WHITE), sides=16)
    for k, (tint, turns, r, start) in enumerate(((ORANGE, 2.6, 7.5, 2.6), (BLUE, 2.2, 10.5, 3.6), (PINK, 1.7, 14.0, 4.6))):
        path, m = [], 52
        for i in range(m + 1):
            t = i / m
            a = start + turns * math.tau * t
            rr = 3 + (r - 3) * min(1, t * 5) + 1.2 * math.sin(t * 17)
            path.append(np.array([cx + math.cos(a) * rr - 6 * t, (high - .5 - 3 * k) * (1 - t) ** 1.1 + .8, cz + math.sin(a) * rr]))
        frames = []
        for i, p in enumerate(path):
            along = path[min(i + 1, m)] - path[max(i - 1, 0)]
            along /= np.linalg.norm(along)
            side = np.cross(along, UP)
            side /= np.linalg.norm(side)
            frames.append((p, side, np.cross(side, along)))
        kit.sweep(frames, ((0, 0),), .85, tint, sides=8)
        for p in path[4:-3:6]:
            kit.tube((p[0], -.2, p[2]), p, .13, colour=WHITE, sides=5)


def hotel():
    """The resort's hotel: a storybook castle at the end of the guests' avenue, its front to the park's east gate."""
    kit.chunk = "far_hotel"
    f = Frame(*HOTEL, -math.pi / 2)
    wall_, trim, roof = "#ffe6bf", "#ffffff", "#3c74b8"

    def windows(x0, x1, y0, y1, z, out, count, floors):
        for j in range(floors):
            for i in range(count):
                x, y = x0 + (x1 - x0) * (i + .5) / count, y0 + (y1 - y0) * (j + .3) / floors
                kit.block(f, x - .62, x + .62, y, y + 1.9, z, z + .06 * out, "#7fa8c0", "window")
                kit.block(f, x - .8, x + .8, y - .2, y, z, z + .2 * out, trim)

    def turret(x, z, r, y, cone, tint):
        kit.tube(f.at(x, -.3, z), f.at(x, y, z), r, colour=tint, material="plaster", sides=14)
        kit.tube(f.at(x, y - .9, z), f.at(x, y, z), r * 1.02, r * 1.16, trim, sides=14)
        kit.tube(f.at(x, y, z), f.at(x, y + cone, z), r * 1.25, .02, roof, "roofing", sides=14)
        kit.tube(f.at(x, y + cone - .3, z), f.at(x, y + cone + 2.4, z), .07, colour=YELLOW, sides=4)
        p = f.at(x, y + cone + 2.3, z)
        for s in (-1, 1):
            kit.faces([p, p - UP * .9, p + f.way(1.8, 0) - UP * .45], [f.way(0, s)] * 3, PINK, "canvas")
        for k in range(3):
            a = -math.pi / 2 + (k - 1) * .8
            for h in np.arange(3, y - 2, 4.2):
                q, w = f.at(x + math.cos(a) * r, h, z + math.sin(a) * r), f.way(-math.sin(a), math.cos(a)) * .42
                o = f.way(math.cos(a), math.sin(a)) * .12
                kit.quad(q - w + o, q + w + o, q + w + o + UP * 1.7, q - w + o + UP * 1.7, "#7fa8c0", "window", o)

    for x0, x1, y, z0, z1 in ((-24, -8, 13, -3, 8), (8, 24, 13, -3, 8), (-8, 8, 19, -5, 9)):
        kit.block(f, x0, x1, -.3, y, z0, z1, wall_, "plaster")
        kit.block(f, x0 - .2, x1 + .2, y - .6, y, z0 - .3, z1 + .3, trim)
        gable(f, x0 - .4, x1 + .4, y, y + 5, z0 - .6, z1 + .6, roof)
        windows(x0 + 1, x1 - 1, 1.2, y - .8, z0, -1, 5, 4 if y < 15 else 5)
    kit.block(f, -2.4, 2.4, 0, 4.6, -5.5, -4.9, trim, "plaster")
    kit.block(f, -1.8, 1.8, 0, 4.0, -5.6, -5.4, "#5a3a28", "planks")
    for x, z, r, y, cone in ((-24, -3, 2.4, 17, 7), (24, -3, 2.4, 17, 7), (-8, -5, 2.0, 23, 7.5), (8, -5, 2.0, 23, 7.5), (0, 3, 3.0, 31, 10), (-16, 3, 1.7, 21, 6)):
        turret(x, z, r, y, cone, (wall_, "#ffa3a0")[r < 2.2])


FLAGS_ = ("#ff4a42", "#ffd84a", "#4f97ff", "#2fd6c4", "#ff86b4", "#ffa04a")


def avenue(x0, x1, z, half):
    """A paved walk from a gate at x0 to x1, with kerbs, flags, flower borders, and blossom trees along it."""
    a, b, way = min(x0, x1), max(x0, x1), 1 if x1 > x0 else -1
    kit.flat(box(a - 1, z - half, b + 1, z + half).difference(outline.buffer(-.1)), -.012, "#dcc096", "pavers")
    for s in (-1, 1):
        kit.flat(box(a, z + s * half - .22, b, z + s * half + .22).difference(outline), -.004, "#f1e6cd", "paving")
        for k, x in enumerate(np.arange(x0 + 7 * way, x1 - 2 * way, 6.5 * way)):
            at = z + s * (half + 1.1)
            kit.tube((x, -.1, at), (x, 7.2, at), .07, .05, WHITE, sides=6)
            kit.ball((x, 7.25, at), .14, YELLOW, sides=6, rings=4)
            for d in (-1, 1):
                kit.quad((x + .06, 7.0, at), (x + 1.15, 6.9, at), (x + 1.15, 3.9, at), (x + .06, 4.1, at), FLAGS_[(k * 2 + (s > 0)) % 6], "canvas", (0, 0, d))
            if k % 2:
                place("Trees", "park_tree_blossom", (x + 3.2 * way, -.05, z + s * (half + 6.5)), rng.uniform(0, 360), None, rng.uniform(.95, 1.15))
        for k, x in enumerate(np.arange(x0 + 8.2 * way, x1 - 6 * way, 6.5 * way)):       # a bed between each pair of flags
            m = z + s * (half + 1.15)
            planting.border(box(min(x, x + 4.1 * way), m - .6, max(x, x + 4.1 * way), m + .6), planting.SCHEMES[k % 3], step=.62)


def car_park():
    """Outside the main gate: the avenue the visitors walked in by, and the cars and coaches they came in."""
    kit.chunk = "far_cars"
    x0, z0, x1, z1 = LOT.bounds
    kit.flat(LOT, -.015, "#6d747a", "asphalt")
    avenue(GATE[0], x1, GATE[1], 4.2)
    for x in np.arange(x0 + 1.5, x1 - 3, 2.7):
        for z in (z0 + .5, z0 + 5.5, z1 - 10.1, z1 - 5.1):
            kit.flat(box(x - .05, z, x + .05, z + 4.6), -.008, "#e9e6dd", "paint")
            if rng.random() < .74 and x < x1 - 4:
                car(Frame(x + 1.35, z + 2.3, math.pi / 2 * (1 if rng.random() < .5 else -1)), rng.choice(("#c9332c", "#f0eee8", "#2c5d9e", "#3a3f45", "#9aa4ad", "#e0b62c", "#2f8f7f", "#7d2f3f")))
    shuttle(Frame(x1 - 8, GATE[1] - 6.6, 0), TEAL)
    shuttle(Frame(x1 - 19, GATE[1] + 6.2, 0), ORANGE)


def guests():
    """Outside the hotel gate: the avenue to the hotel's door, its turning circle, and the shuttles waiting there."""
    kit.chunk = "far_guests"
    x, z = HOTEL_GATE
    ring = Point(77.5, z)
    kit.flat(ring.buffer(10.5, 12).union(box(77, z - 3.5, 90, z + 3.5)), -.014, "#7f868b", "asphalt")
    kit.flat(ring.buffer(10.9, 12).difference(ring.buffer(10.5, 12)), -.006, "#f1e6cd", "paving")
    avenue(x, 67.4, z, 4.2)
    kit.extrude(ring.buffer(4.2, 10).difference(ring.buffer(3.9, 10)), -.1, .35, "#e6d8bb", "concrete")
    kit.flat(ring.buffer(3.95, 10), .3, "#5a4030", "soil")                                 # flowers in rings, and a fountain in the middle
    for r, tint in ((3.4, "red"), (2.75, "yellow"), (2.1, "white")):
        for k in range(round(math.tau * r / .62)):
            a = k * .62 / r
            place("Beds", f"bedding_{tint}", (77.5 + math.cos(a) * r, .28, z + math.sin(a) * r), rng.uniform(0, 360), None, 1.15)
    for y0, y1, r0, r1 in ((.2, .9, 1.5, 1.6), (.9, 1.9, .3, .22), (1.9, 2.15, .3, 1.0), (2.15, 2.9, .16, .12), (2.9, 3.05, .15, .5)):
        kit.tube((77.5, y0, z), (77.5, y1, z), r0, r1, "#efe6d2", "concrete", sides=12)
    kit.flat(ring.buffer(1.45, 6), .905, "#8fd0dc", "paint")
    shuttle(Frame(72.5, z - 9.2, -.95), RED)
    shuttle(Frame(72.5, z + 9.2, .95), BLUE)


def shuttle(f, tint):
    """A small resort bus."""
    kit.block(f, -3.5, 3.5, .32, 1.25, -1.15, 1.15, tint)
    kit.block(f, -3.5, 3.5, 1.25, 1.36, -1.17, 1.17, WHITE)
    kit.block(f, -3.42, 3.42, 1.36, 2.35, -1.1, 1.1, "#2a3a46", "paint")
    kit.block(f, -3.5, 3.5, 2.35, 2.75, -1.15, 1.15, WHITE)
    kit.block(f, -2.2, .8, 2.75, 2.95, -.7, .7, "#d5d9dc")
    for x in (-3.45, -2.1, -.75, .6, 1.95, 3.45):
        for s in (-1, 1):
            kit.block(f, x - .06, x + .06, 1.3, 2.4, 1.13 * s - .03, 1.13 * s + .03, WHITE)
    for x in (-2.2, 2.2):
        for s in (-1, 1):
            kit.tube(f.at(x, .42, .92 * s), f.at(x, .42, 1.2 * s), .42, colour="#1d1f22", sides=10)
            kit.tube(f.at(x, .42, 1.2 * s), f.at(x, .42, 1.22 * s), .2, colour="#c9ced2", sides=8)
    for s in (-1, 1):
        kit.ball(f.at(3.5, .8, .8 * s), .13, "#fff2c8", "glow", 6, 4)


def car(f, tint):
    kit.block(f, -2.1, 2.1, .3, .85, -.88, .88, tint)
    low, top = [(-1.5, -.8), (1.05, -.8), (1.05, .8), (-1.5, .8)], [(-1.15, -.66), (.45, -.66), (.45, .66), (-1.15, .66)]
    for i in range(4):
        j = (i + 1) % 4
        q = [f.at(low[i][0], .85, low[i][1]), f.at(low[j][0], .85, low[j][1]), f.at(top[j][0], 1.42, top[j][1]), f.at(top[i][0], 1.42, top[i][1])]
        kit.quad(*q, "#26323b", "paint", sum(q) / 4 - f.at(-.3, 1.0, 0))
    kit.quad(*[f.at(x, 1.42, z) for x, z in top], tint, "paint", UP)
    for x in (-1.3, 1.3):
        for s in (-1, 1):
            kit.tube(f.at(x, .32, .7 * s), f.at(x, .32, .92 * s), .32, colour="#1d1f22", sides=8)


def build():
    land()
    shore()
    woods()
    boats()
    wheel()
    pirate_ship()
    slides()
    hotel()
    car_park()
    guests()
    kit.chunk = None
