"""The laughing clown over the arcade's way in: a fairground head sculpted in fibreglass, its mouth the door.

It is sculpted as a distance field (solids melted together, with folds pressed into them) and turned into
a smooth mesh, with paint laid on by cutting the mesh along the edge of each painted shape. Everything is
in the head's own axes: u to the right as you face it, v up, w out of the wall, metres."""

import math

import numpy as np
from shapely.geometry import Point, Polygon, box

from playland.common import UP, kit, lamp, linear, shade

SKIN, LIPS, HAIR, NOSE, INK = "#fff0de", "#e3202b", "#ff7a14", "#f3202a", "#1c1a2b"
THROAT, TONGUE, TOOTH = "#8e1226", "#ff6f86", "#fffbe9"
HALF = 1.7                                                   # half the doorway behind the mouth


# --- Sculpting -------------------------------------------------------------------------------------------
def melt(a, b, k):
    h = np.clip(.5 + .5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)


def carve(a, b, k):
    return -melt(-a, b, k)


def egg(p, centre, radii):
    q = (p - np.asarray(centre)) / radii
    k0, k1 = np.linalg.norm(q, axis=-1), np.linalg.norm(q / radii, axis=-1)
    return k0 * (k0 - 1) / np.maximum(k1, 1e-9)


def along(p, line):
    """Distance in (u, v) from each point to a drawn line."""
    q, best = p[..., :2], np.full(p.shape[:-1], 1e9)
    for a, b in zip(line, line[1:]):
        d = b - a
        t = np.clip(((q - a) @ d) / (d @ d), 0, 1)
        best = np.minimum(best, np.linalg.norm(q - a - t[..., None] * d, axis=-1))
    return best


def smooth(points, n=8, closed=False):
    """A curve through the points (Catmull-Rom)."""
    p = np.asarray(points, float)
    p = np.vstack([p[-1], p, p[:2]]) if closed else np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        for t in np.arange(n) / n:
            out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array(out if closed else [*out, p[-2]])


def slope(field, p, e=.01):
    g = np.stack([field(p + d) - field(p - d) for d in np.eye(3) * e], -1)
    return g / np.maximum(np.linalg.norm(g, axis=-1, keepdims=True), 1e-9)


def skinned(field, low, high, cell):
    """The surface of a distance field as triangles (points, normals), each (n, 3, 3)."""
    axes = [np.arange(a, b + cell, cell) for a, b in zip(low, high)]
    grid = np.stack(np.meshgrid(*axes, indexing="ij"), -1)
    d = field(grid.reshape(-1, 3)).reshape(grid.shape[:3])
    inside, cells = d < 0, tuple(s - 1 for s in d.shape)
    total, count = np.zeros((*cells, 3)), np.zeros(cells)
    span = lambda o, n: slice(o, o + n)  # noqa: E731
    for axis in range(3):
        step = np.eye(3, dtype=int)[axis]
        for i in (0, 1):
            for j in (0, 1):
                a = np.insert([i, j], axis, 0)
                b = a + step
                A, B = (tuple(span(o, n) for o, n in zip(c, cells)) for c in (a, b))
                cut = inside[A] != inside[B]
                t = np.where(cut, d[A] / np.where(cut, d[A] - d[B], 1), 0)[..., None]
                total += np.where(cut[..., None], grid[A] + (grid[B] - grid[A]) * t, 0)
                count += cut
    points = total / np.maximum(count, 1)[..., None]
    used = count > 0
    p = points[used]
    for _ in range(2):
        p = p - slope(field, p) * field(p)[:, None]
    points[used] = p
    normals = np.zeros_like(points)
    normals[used] = slope(field, p, .02)
    tri, nor = [], []
    for axis in range(3):
        j, k = (axis + 1) % 3, (axis + 2) % 3
        step = np.eye(3, dtype=int)
        cut = inside[tuple(slice(None, -1) if a == axis else slice(None) for a in range(3))] != inside[tuple(slice(1, None) if a == axis else slice(None) for a in range(3))]
        at = np.argwhere(cut)
        at = at[(at[:, j] > 0) & (at[:, k] > 0) & (at[:, j] < cells[j]) & (at[:, k] < cells[k])]
        c = [at - o for o in (0 * step[0], step[j], step[j] + step[k], step[k])]
        P, N = ([g[tuple(q.T)] for q in c] for g in (points, normals))
        for a, b, e in ((0, 1, 2), (0, 2, 3)):
            tri.append(np.stack([P[a], P[b], P[e]], 1))
            nor.append(np.stack([N[a], N[b], N[e]], 1))
    return np.concatenate(tri), np.concatenate(nor)


def sheet(points, normals):
    """A grid of points (rows, columns, 3) as triangles."""
    pick = lambda g: np.stack([g[:-1, :-1], g[1:, :-1], g[1:, 1:], g[:-1, :-1], g[1:, 1:], g[:-1, 1:]], 2).reshape(-1, 3, 3)  # noqa: E731
    return pick(points), pick(normals)


def turned(points, wrap=False):
    """Normals of a grid of points, from its own slopes; `wrap` when its columns close into a tube."""
    if wrap:
        g = np.concatenate([points[:, -2:-1], points, points[:, 1:2]], 1)
        dv = (g[:, 2:] - g[:, :-2])
    else:
        dv = np.gradient(points, axis=1)
    n = np.cross(np.gradient(points, axis=0), dv)
    return n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9)


def limb(path, radii, sides=10, flat=1.0, ridges=0.0, n_ridges=5, face=(0, 0, 1)):
    """A tapering tube along a path; `flat` squashes it toward `face`, `ridges` flutes it like carved hair."""
    path = np.asarray(path, float)
    ahead = np.gradient(path, axis=0)
    ahead /= np.linalg.norm(ahead, axis=1, keepdims=True)
    side = np.cross(ahead, face)
    side /= np.maximum(np.linalg.norm(side, axis=1, keepdims=True), 1e-9)
    top = np.cross(side, ahead)
    t = 2 * np.pi * np.arange(sides + 1) / sides
    r = np.asarray(radii)[:, None] * (1 + ridges * np.cos(n_ridges * t))[None]
    ring = side[:, None] * (r * np.cos(t))[..., None] + top[:, None] * (flat * r * np.sin(t))[..., None]
    points = path[:, None] + ring
    n = turned(points, True)
    if np.einsum("ijk,ijk->", n, ring) < 0:
        n = -n
    return sheet(points, n)


def lathe(profile, sides=24):
    """A turned shape: (radius, height) points from the bottom up, about the v axis."""
    profile = np.asarray(profile, float)
    t = 2 * np.pi * np.arange(sides + 1) / sides
    points = np.stack([np.outer(profile[:, 0], np.cos(t)), np.outer(profile[:, 1], np.ones_like(t)), np.outer(profile[:, 0], np.sin(t))], -1)
    d = np.gradient(profile, axis=0)
    out = np.stack([np.outer(d[:, 1], np.cos(t)), np.outer(-d[:, 0], np.ones_like(t)), np.outer(d[:, 1], np.sin(t))], -1)
    return sheet(points, out / np.maximum(np.linalg.norm(out, axis=-1, keepdims=True), 1e-9))


def pebble(centre, radii, sides=14, rings=9, square=1.0, turn=None):
    """An ellipsoid, or with `square` under 1 a rounded block."""
    a, t = np.pi * np.arange(rings + 1) / rings, 2 * np.pi * np.arange(sides + 1) / sides
    unit = np.stack([np.outer(np.sin(a), np.cos(t)), np.outer(np.cos(a), np.ones_like(t)), np.outer(np.sin(a), np.sin(t))], -1)
    unit /= np.linalg.norm(unit, axis=-1, keepdims=True)
    power = 2 / square
    unit /= (np.abs(unit) ** power).sum(-1, keepdims=True) ** (1 / power)
    n = np.sign(unit) * np.abs(unit) ** (power - 1) / radii
    p = unit * radii
    if turn is not None:
        p, n = p @ turn.T, n @ turn.T
    return sheet(p + np.asarray(centre), n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9))


def roll(degrees, axis=2):
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    m = np.eye(3)
    i, j = (axis + 1) % 3, (axis + 2) % 3
    m[i, i], m[i, j], m[j, i], m[j, j] = c, -s, s, c
    return m


def cut(soup, field):
    """Split triangles along field(points) = 0; returns what is inside (under 0) and what is outside."""
    p, n = soup
    if not len(p):
        return soup, soup
    f = field(p.reshape(-1, 3)).reshape(-1, 3)
    low = (f < 0).sum(1)
    parts = {True: ([p[low == 3]], [n[low == 3]]), False: ([p[low == 0]], [n[low == 0]])}
    for few in (1, 2):                                      # the corner alone on its side goes first
        pick = low == few
        if not pick.any():
            continue
        q, m, g = p[pick], n[pick], f[pick]
        lone = np.argmax((g < 0) == (few == 1), axis=1)
        order = (lone[:, None] + np.arange(3)) % 3
        q, m, g = (np.take_along_axis(x, order.reshape(-1, 3, *[1] * (x.ndim - 2)), 1) for x in (q, m, g))
        ab, ac = (g[:, :1] / (g[:, :1] - g[:, k:k + 1]) for k in (1, 2))
        made = []
        for x in (q, m):
            a, b, c = x[:, 0], x[:, 1], x[:, 2]
            d, e = a + (b - a) * ab, a + (c - a) * ac
            made.append((np.stack([a, d, e], 1), np.concatenate([np.stack([d, b, c], 1), np.stack([d, c, e], 1)])))
        for x, slot in zip(made, (0, 1)):
            parts[few == 1][slot].append(x[0])
            parts[few != 1][slot].append(x[1])
    return tuple((np.concatenate(parts[k][0]), np.concatenate(parts[k][1])) for k in (True, False))


# --- The face ---------------------------------------------------------------------------------------------
MOUTH = np.array([(1.55, -.4), (1.74, .05), (2.0, .8), (2.18, 1.6), (2.32, 2.4), (2.52, 3.2), (2.6, 3.78), (2.36, 3.84), (1.86, 3.5), (1.24, 3.2), (.62, 3.03), (0, 2.98)])
_right = smooth(MOUTH, 4)
GRIN = np.vstack([_right, _right[-2::-1] * (-1, 1)])        # up one side of the mouth, over, and down the other
_grin = Polygon(GRIN)
EYES = ((-.98, 5.2, 1.22), (.98, 5.27, 1.22))
EYE = np.array((.58, .7, .42))
FOLDS = [smooth(np.array(line) * (s, 1), 6) for s in (-1, 1) for line in (
    [(.6, 4.3), (.98, 4.0), (1.5, 3.98), (2.1, 4.2), (2.75, 4.3)],  # the cheek pushed up by the grin
    [(1.66, 5.1), (1.95, 5.14), (2.25, 5.28)], [(1.62, 5.32), (1.9, 5.46), (2.1, 5.66)])]  # crow's feet
BROW = [smooth(line, 6) for line in ([(-.5, 6.16), (0, 6.06), (.5, 6.18)], [(-.45, 6.38), (0, 6.3), (.5, 6.4)])]


def in_mouth(p):
    d = along(p, GRIN)
    inner = np.zeros(len(p), bool)
    a, b = GRIN, np.roll(GRIN, -1, 0)
    for (ax, ay), (bx, by) in zip(a, b):                    # crossing count
        hit = (ay > p[:, 1]) != (by > p[:, 1])
        if hit.any():
            inner ^= hit & (p[:, 0] < (bx - ax) * (p[:, 1] - ay) / ((by - ay) or 1e-9) + ax)
    return np.where(inner, -d, d)


def head(p):
    """The skin without its mouth."""
    s = p * (1, 1, 1)
    s[..., 0] = np.abs(s[..., 0])                           # one side does for both
    d = egg(p, (0, 4.4, -.15), np.array((2.5, 2.55, 1.72)))
    d = melt(d, egg(p, (0, 1.6, -.2), np.array((3.12, 3.1, 1.36))), .5)
    d = melt(d, egg(s, (2.05, 4.55, 1.0), np.array((.86, .74, .78))), .2)
    d = melt(d, egg(p, (0, 3.66, 1.32), np.array((1.6, .42, .42))), .35)
    d = melt(d, egg(s, (1.0, 6.02, 1.1), np.array((.85, .3, .36))), .3)
    d = carve(d, egg(s, (.98, 5.22, 1.64), np.array((.72, .8, .46))), .16)
    for line in FOLDS:
        d = d + .085 * np.exp(-(along(p, line) / .075) ** 2)
    for line in BROW:
        d = d + .04 * np.exp(-(along(p, line) / .06) ** 2)
    return d


def face(p):
    return carve(head(p), in_mouth(p), .1)


def front(u, v):
    """How far out the skin is at (u, v)."""
    w = np.arange(2.6, -.3, -.02)
    d = head(np.column_stack([np.full_like(w, u), np.full_like(w, v), w]))
    k = int(np.argmax(d < 0))
    return float(w[k]) if d[k] < 0 else 0.0


# --- Putting it on the wall ---------------------------------------------------------------------------------
def clown(f, x, z):
    """Its mouth round the doorway at (x, z) in the frame `f`, looking out along -x."""
    out = f.way(-1, 0)
    right = np.cross(UP, out)
    at = f.at(x, 0, z)
    basis = np.array([right, UP, out])
    chunk = "clown"

    def world(p):
        return at + np.asarray(p, float) @ basis

    def show(soup, colour, material="paint", tint=None):
        """Into the kit, with a shade of its own per corner."""
        p, n = soup
        if not len(p):
            return
        turn = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
        keep = np.linalg.norm(turn, axis=1) > 1e-8
        p, n, turn = p[keep].copy(), n[keep].copy(), turn[keep]
        back = np.einsum("ij,ij->i", turn, n.sum(1)) < 0
        p[back], n[back] = p[back][:, ::-1], n[back][:, ::-1]
        c = np.empty((len(p), 3, 4))
        c[..., :3], c[..., 3] = linear(colour), .5
        if tint is not None:
            c[..., :3] *= np.asarray(tint(p.reshape(-1, 3), n.reshape(-1, 3))).reshape(len(p), 3, -1)
        kit.meshes.setdefault((chunk, material), []).append((world(p), n @ basis, np.clip(c, 0, 1)))

    def solid(points, surface="wood", most=26):
        """A convex hull round points, thinned to the ones that stick out."""
        points = np.asarray(points).reshape(-1, 3)
        k = np.arange(most) + .5
        a, b = np.arccos(1 - 2 * k / most), np.pi * (1 + 5 ** .5) * k
        ways = np.column_stack([np.cos(b) * np.sin(a), np.cos(a), np.sin(b) * np.sin(a)])
        kit.hull(world(points[np.unique((points @ ways.T).argmax(0))]), surface)

    solids = [("egg", (0, 4.22, 2.0), (.58, .56, .56)), *(("egg", e, tuple(EYE)) for e in EYES)]

    def hollow(p, n):
        """Shade in the folds: how much room there is off the surface."""
        room = 0
        for reach in (.08, .22, .5):
            q = p + n * reach
            d = face(q)
            for _, c, r in solids:
                d = np.minimum(d, egg(q, c, np.array(r)))
            room = room + np.clip(d / reach, 0, 1) / 3
        return (.42 + .58 * room ** .8)[:, None] * np.array([1, 1, 1]) ** 1.0

    def blush(p, n):
        a = hollow(p, n)
        q = p * (1, 1, 1)
        q[:, 0] = np.abs(q[:, 0])
        near = np.exp(-(np.linalg.norm((q - (2.05, 4.5, 1.5)) / (.95, .8, 1.4), axis=1)) ** 2)[:, None]
        warm = 1 - (1 - a) * np.array([.55, .95, .9])       # shade on skin goes warm, not grey
        return warm * (1 - near * np.array([0, .45, .38]))

    # Skin, and its paint, cut out of the same mesh.
    skin = skinned(face, (-3.3, -.12, -.05), (3.3, 7.15, 2.2), .122)
    inner, skin = cut(skin, lambda p: in_mouth(p) - .06)
    show(inner, THROAT, tint=lambda p, n: (.45 + .55 * np.clip(p[:, 2:] / 1.2, 0, 1)))
    for s, (eu, ev, _) in zip((-1, 1), EYES):
        def mark(p, up, c=(eu, ev), s=s):                   # tall painted points over and under the eye
            du, dv = np.abs(p[:, 0] - c[0] - .1 * s * (p[:, 1] - c[1])), (p[:, 1] - c[1]) * up
            tall, wide = (1.22, .62) if up > 0 else (1.42, .36)
            return np.where((dv > -.05) & (p[:, 2] > .3), du - wide * np.clip(1 - dv / tall, 0, 1) ** .8, 1)
        blue, skin = cut(skin, lambda p: mark(p, 1))
        show(blue, "#2f8df0", tint=hollow)
        red, skin = cut(skin, lambda p: mark(p, -1))
        show(red, "#f0304a", tint=hollow)
        dot, skin = cut(skin, lambda p, s=s: np.linalg.norm((p - (2.16 * s, 4.6, 1.6)) / (1, 1, 3), axis=1) - .4)
        show(dot, "#ff6f8f", tint=hollow)
    show(skin, SKIN, tint=blush)

    # Lips: a fat roll round the mouth, down into the ground on both sides.
    ahead = np.gradient(GRIN, axis=0)
    ahead /= np.linalg.norm(ahead, axis=1, keepdims=True)
    line = GRIN + np.column_stack([ahead[:, 1], -ahead[:, 0]]) * .17
    line = np.array([np.convolve(np.pad(line[:, k], 2, "edge"), np.ones(5) / 5, "valid") for k in (0, 1)]).T
    fat = .2 + .1 * np.exp(-(line[:, 0] / 1.1) ** 2) * (line[:, 1] > 2) + .05 * (line[:, 1] < 2.2)
    path = np.column_stack([line, [front(u, max(v, .1)) + .02 for u, v in line]])
    path[:, 2] = np.convolve(np.pad(path[:, 2], 2, "edge"), np.ones(5) / 5, "valid")
    show(limb(path, fat, 12), LIPS, tint=lambda p, n: (.72 + .28 * np.clip(n[:, 2:] + .3 * n[:, 1:2] + .3, 0, 1)))

    # Top teeth, following the lip; one is gold, and there is a gap by it.
    top = _right[(_right[:, 1] > 2.97) & (np.arange(len(_right)) > np.argmax(_right[:, 1]))]
    wide = [.27, .25, .22, .2, .18]
    for s in (-1, 1):
        u = .015
        for k, half in enumerate(wide):
            u += half
            v = np.interp(u, top[::-1, 0], top[::-1, 1])
            w = front(u, v + .5) - .16 - .05 * k
            tilt = -(3, 10, 17, 24, 30)[k] * s
            gold = (s, k) == (1, 2)
            if (s, k) != (-1, 3):
                tall = (.42, .39, .37, .33, .26)[k]
                show(pebble((u * s, v + .06 - (.0 if k else .01), w), (half * .97, tall, .13), 14, 9, .42, roll(-tilt)),
                     "#ffc53a" if gold else TOOTH, "chrome" if gold else "paint",
                     lambda p, n: (.6 + .4 * np.clip((3.25 - p[:, 1:2]) / .4, 0, 1)) * np.array([1, .97, .88]))
            u += half + .01

    # The throat: the wall round the doorway, ribbed, with what hangs at the back of it.
    door = box(-HALF, -1, HALF, 2.7)
    rib = _grin.buffer(.12)
    for k, tint in enumerate(("#5d0a1c", "#7a1024")):
        kit.plate(rib.difference(door.buffer((.42, .2)[k], join_style="mitre") if k == 0 else door).difference(Polygon() if k == 0 else door.buffer(.2)),
                  at + out * (.03 + .02 * k), right, UP, tint)
    kit.plate(door.buffer(.2).difference(door).intersection(rib), at + out * .1, right, UP, "#a3182f", depth=.08)
    show(pebble((0, 2.86, .24), (.15, .2, .13), 12, 8), TONGUE)
    show(pebble((0, 3.08, .24), (.09, .2, .08), 10, 6), "#e4506a")

    # The tongue lies on the ground, out over the paving: the way in.
    s, t = np.linspace(-1, 1, 15), np.linspace(0, 1, 19)
    half = 1.35 * np.sqrt(np.clip(1 - np.clip((t - .55) / .45, 0, 1) ** 2, 1e-4, 1)) * (.86 + .14 * np.sin(t * 2.2))
    S, _ = np.meshgrid(s, t)
    U = S * half[:, None]
    W = np.broadcast_to((-.35 + 2.75 * t)[:, None], U.shape)
    V = .012 + .05 * (1 - np.abs(S) ** 5) - .032 * np.exp(-(U / .09) ** 2) * (t[:, None] < .9)
    lick = np.stack([U, V, W], -1)
    n = turned(lick)
    show(sheet(lick, n * np.sign(n[..., 1:2])), TONGUE, "paint", lambda p, n: 1 - .4 * np.exp(-(p[:, :1] / .1) ** 2) * (p[:, 2:] < 2.1))

    # Eyes: they look down at whoever walks up, and not quite the same way.
    for k, (s, eye) in enumerate(zip((-1, 1), EYES)):
        _, ball = cut(pebble(eye, EYE, 26, 18), lambda p: p[:, 2] - eye[2] + .1)
        look = np.array(((.16, -.2, 1), (-.2, -.24, 1))[k]) / np.linalg.norm((.18, -.22, 1))
        seen = lambda p, r, d=look, e=eye: np.linalg.norm((p - e) / EYE - d / np.linalg.norm(d), axis=1) - r  # noqa: E731
        glint = np.array((-.02, .06, 1))
        spot, ball = cut(ball, lambda p: seen(p, .13, glint))
        pupil, ball = cut(ball, lambda p, r=(.27, .2)[k]: seen(p, r))
        iris, ball = cut(ball, lambda p: seen(p, .5))
        ring, ball = cut(ball, lambda p: seen(p, .57))
        show(spot, WHITE_)
        show(pupil, "#07070c")
        show(iris, "#ffb300", tint=lambda p, n: (.65 + .35 * np.clip((eye[1] - p[:, 1:2]) / .3 + .5, 0, 1)))
        show(ring, "#5a2a00")
        show(ball, "#fffdf4", tint=lambda p, n: (.55 + .45 * np.clip((eye[1] + .5 - p[:, 1:2]) / .5, 0, 1)))
        # A heavy lid over the top, and the cheek pushing one up from under.
        hood = lambda p, up: np.where(p[:, 2] > eye[2] - .2, (p[:, 1] - eye[1]) * up, -1)  # noqa: E731
        edge_ = (.3, .4)[k]
        lid, _ = cut(pebble(eye, EYE * 1.1, 26, 18), lambda p: edge_ + .16 * (p[:, 0] - eye[0]) * s * -1 - hood(p, 1))
        show(lid, "#2f8df0", tint=lambda p, n: (.75 + .25 * np.clip(n[:, 1:2] + .6, 0, 1)))
        under, _ = cut(pebble(eye, EYE * 1.08, 26, 18), lambda p: .3 - .5 * (p[:, 0] - eye[0]) ** 2 - hood(p, -1))
        show(under, SKIN, tint=lambda p, n: np.full((len(p), 3), (.95, .8, .78)))
        a = np.linspace(-1, 1, 15)
        du = a * EYE[0] * 1.02
        dv = edge_ - .16 * du * s * -1 * -1
        dw = np.sqrt(np.clip(1 - (du / (EYE[0] * 1.13)) ** 2 - (dv / (EYE[1] * 1.13)) ** 2, .01, 1)) * EYE[2] * 1.13
        show(limb(np.column_stack([eye[0] + du, eye[1] + dv, eye[2] + dw]), .045 * (1 - .6 * a ** 2), 8), INK)
        for q in (.5, .72, .94):                             # lashes, on the outer side
            i = np.argmin(np.abs(a - q * s))
            root = np.array((eye[0] + du[i], eye[1] + dv[i], eye[2] + dw[i]))
            show(limb([root, root + (.09 * s, .05, .1), root + (.2 * s, .16, .13)], (.03, .024, .004), 6), INK)

    # Brows, flung up: one higher than the other.
    for s, lift in ((-1, .16), (1, 0)):
        line = smooth(np.array([(.3, 5.86), (.55, 6.2), (1.02, 6.38), (1.5, 6.2), (1.8, 5.82)]) * (s, 1) + (0, lift), 5)
        w = [front(u, v) + .03 for u, v in line]
        r = .155 * np.sin(np.linspace(.35, math.pi - .12, len(line))) ** .7
        show(limb(np.column_stack([line, w]), r, 10, ridges=.07), INK)

    _, nose = cut(pebble((0, 4.22, 2.0), (.58, .56, .56), 28, 18), lambda p: p[:, 2] - 1.6)
    shine, nose = cut(nose, lambda p: np.linalg.norm((p - (-.2, 4.52, 2.42)) / (1, .7, 1), axis=1) - .14)
    show(nose, NOSE, tint=lambda p, n: (.6 + .4 * np.clip(n[:, 1:2] + .8, 0, 1)))
    show(shine, "#ffd9d4")

    # Hair: carved curls springing out over the ears.
    rng = np.random.default_rng(11)
    locks = []
    for s in (-1, 1):
        show(pebble((2.42 * s, 5.45, .25), (.6, 1.1, .45), 14, 9), shade(HAIR, .55))
        for k in range(20):
            t = k / 19
            row = k % 3
            root = np.array((2.5 - .85 * max(0, t - .3), 4.75 + 1.75 * t, .12 + .36 * row))
            heading = math.radians(-62 + 140 * t + rng.uniform(-12, 12))
            bend = (1 if t > .45 else -1) * rng.uniform(3.6, 5.4)
            long = (1.35 + .5 * math.sin(math.pi * t)) * rng.uniform(.9, 1.1)
            m = 14
            q = np.linspace(0, 1, m)
            a = heading - .5 * np.sign(bend) + bend * q ** 2.0
            step = np.column_stack([np.cos(a), np.sin(a), .5 * np.cos(q * 3 + row)]) * (long / (m - 1))
            line = root + np.vstack([(0, 0, 0), np.cumsum(step[:-1], 0)])
            line[:, 0] = np.minimum(line[:, 0], 3.5)
            line = line * (s, 1, 1)
            r = (.2 * (1 - .55 * q)) * np.sin(np.clip(.5 + q * 2.64, 0, math.pi)) ** .4 + .004
            soup = limb(line, r, 8, ridges=.12, n_ridges=4)
            locks.append(soup[0])
            show(soup, ("#ff7a14", "#ff9a2a", "#ee5a06")[(k + (s > 0)) % 3], tint=lambda p, n, o=root * (s, 1, 1): .45 + .55 * np.clip(np.linalg.norm(p - o, axis=1)[:, None] / .6, 0, 1))
    for u0, u1, v0 in ((-.35, -.6, 6.72), (-.1, .15, 6.76), (-.6, -1.1, 6.62)):        # a few let out under the hat
        line = smooth([(u0, v0, 1.0), ((u0 + u1) / 2, v0 + .16, 1.28), (u1, v0 - .06, 1.42), (u1 - .12, v0 - .3, 1.36)], 4)
        show(limb(line, .15 * np.sin(np.linspace(.4, math.pi, len(line))) ** .7 + .004, 10, ridges=.13), HAIR)

    # A hat two sizes too small, tipped over one eye, with a daisy on a spring.
    tip = roll(-17) @ roll(12, 0)
    base = np.array((.6, 6.78, .55))
    profile = smooth([(.0, .0), (.9, -.02), (1.0, .05), (.92, .11), (.6, .1), (.56, .2), (.53, .5), (.57, .8), (.62, 1.0), (.56, 1.08), (0, 1.1)], 3)
    hat = lathe(profile, 28)
    band, hat = cut(hat, lambda p: np.where(np.hypot(p[:, 0], p[:, 2]) < .7, np.abs(p[:, 1] - .27) - .13, 1))
    dots = [(k * 1.05 + .5 * r, (.55, .84)[r]) for r in (0, 1) for k in range(6)]
    spots, hat = cut(hat, lambda p: np.min([np.linalg.norm(p - (.56 * math.cos(a), h, .56 * math.sin(a)), axis=1) - .1 for a, h in dots], 0))
    place_ = lambda soup: (soup[0] @ tip.T + base, soup[1] @ tip.T)  # noqa: E731
    for soup, colour in ((hat, "#18b7a8"), (band, "#ffd028"), (spots, "#fff6df")):
        show(place_(soup), colour, tint=lambda p, n: (.7 + .3 * np.clip(n[:, 1:2] + .7, 0, 1)))
    spring = np.array([(.5 + .05 * math.cos(9 * q) + .12 * q, .4 + .75 * q, .35 + .05 * math.sin(9 * q)) for q in np.linspace(0, 1, 26)])
    show(place_(limb(spring, np.full(26, .02), 5)), "#3aa648")
    heart = np.array((.62, 1.2, .38))
    for k in range(9):
        a = math.tau * k / 9
        show(place_(pebble(heart + np.array((math.cos(a), math.sin(a), 0)) * .2, (.17, .075, .035), 8, 6, 1, roll(math.degrees(a)))), "#ffffff")
    show(place_(pebble(heart + (0, 0, .03), (.12, .12, .07), 10, 6)), "#ffb31a")

    # The ruff: two rows of pleats round the jaw.
    for low, high, colour, edge, w0, waves in ((2.8, 3.66, "#ffd028", "#e3202b", .2, 6), (2.76, 3.36, "#19b5a5", "#fff6df", .5, 5)):
        for s in (-1, 1):
            a, r = np.linspace(-.3, .56, 8 * waves + 1), np.array([0, .3, .6, .86, .861, 1])
            A, R = np.meshgrid(a, r)
            swell = np.cos(2 * math.pi * waves * (A + .3) / .86)
            rad = low + (high - low) * R + .02 * R * swell
            pleat = np.stack([rad * np.cos(A) * s, 1.0 + rad * np.sin(A), w0 + (.06 + .17 * R) * swell + .12 * R], -1)
            pleat[..., 0] = np.clip(pleat[..., 0], -3.68, 3.68)
            n = turned(pleat)
            n = n * np.sign(n[..., 2:].mean())
            for part, tone in ((slice(0, 4), colour), (slice(4, 6), edge)):
                for flip in (1, -1):
                    show(sheet(pleat[part] - (n[part] * .02 if flip < 0 else 0), n[part] * flip), tone,
                         tint=lambda p, n: .55 + .45 * np.clip((p[:, 2:] - w0 + .1) / .3, 0, 1))

    # The board behind: a sunburst with bulbs round it.
    cv, big = 4.15, 3.72
    disc = Point(0, cv).buffer(big, 24).intersection(box(-9, -.05, 9, 9)).difference(_grin.buffer(.2))
    kit.plate(disc, at + out * .1, right, UP, "#ff4f8b", depth=.3)
    n = 30
    for k in range(0, n, 2):
        a0, a1 = (math.tau * (k + j) / n for j in (0, 1))
        ray = Polygon([(0, cv), *[(9 * math.cos(a), cv + 9 * math.sin(a)) for a in (a0, a1)]])
        kit.plate(ray.intersection(disc).intersection(Point(0, cv).buffer(big - .2, 24)), at + out * .115, right, UP, "#ffd028")
    kit.plate(disc.difference(Point(0, cv).buffer(big - .2, 24)), at + out * .16, right, UP, "#7b2fd0", depth=.06)
    for k in range(44):
        a = math.radians(-28) + math.radians(236) * k / 43
        u, v = (big - .1) * math.cos(a), cv + (big - .1) * math.sin(a)
        kit.ball(world((u, v, .2)), .065, "#fff2b8" if k % 2 else "#ffe27a", "glow", 6, 4)

    # What stops you and your shots: the sides of the jaw, the face above the mouth, and what sticks out of it.
    p = skin[0].reshape(-1, 3)
    for s in (-1, 1):
        half = p[p[:, 0] * s > 0]
        for v0, v1 in ((-.2, 1.5), (1.3, 2.75), (2.6, 3.9)):
            solid(half[(half[:, 1] > v0) & (half[:, 1] < v1) & (np.abs(half[:, 0]) > (1.72 if v1 < 3 else 2.2))])
        solid([(s * r * math.cos(a), max(0, 1.0 + r * math.sin(a)), w) for r in (2.8, 3.6) for a in (-.28, 0, .35, .7) for w in (0, .6)])
        solid(np.concatenate([q for q in locks if q[..., 0].mean() * s > 0]))
    solid(p[p[:, 1] > 3.7], most=60)
    solid(nose[0])
    solid(place_(hat)[0])
    solid([(u, v, w) for u in (-1.6, 1.6) for v in (2.72, 3.75) for w in (.9, front(1.0, 3.75))])
    lamp("Arcade", world((0, 2.5, 1.7)), "#ffb0a0", 1.6, 5.5)


WHITE_ = "#ffffff"
