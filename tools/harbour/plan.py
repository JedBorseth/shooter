"""The harbour's plan: what every area module of Breakwater shares.

Breakwater is a working harbour in late-morning sun, 84 x 74 m, that has been
shelled. The plan is tools/map_blockout/breakwater_2026_12.py: the quay along
the north, a trawler shored up in a sunken dock in the middle, Harbour Street
along the south. The two halves are different places, balanced by walking times
and sightlines, so nothing here is twinned.

One module per area (`fish_market.py`, `street.py`, ...), each with a `build()`
that tools/breakwater_layout.py calls. A module owns its rectangle: its
building's shell, floors, stairs, fittings, collision, and lamps. The ground
between them, its craters, and the dock are terrain.py's. x runs west (-) to
east (+), z north (-) to south (+), y up, in metres. The sun stands due south,
43 degrees up.

The primitives (`box`, `solid`, `deco`, `Wall`, `shell`, `stair`, ...) come from
tools/slamcity_layout.py. Their last argument `m` turns a piece half round the
map; here it is always False. No dependencies, so Blender's Python can import it.
"""

from __future__ import annotations

import math
import random

import slamcity_layout as K
from slamcity_layout import (  # noqa: F401 (re-exported for the area modules)
    COLLIDERS, DECALS, EFFECTS, LIGHTS, PARTS, PLACED, PROPS, SIGHT, T, Wall, blocker, box, clip, coping, cyl,
    deco, decal, floor, light, line_clear, oriented, place, prism, prop, railing, road_paint, roof, segment_hits,
    solid, stair, t3, text, tp, tube,
)

PI = math.pi
LAMP = (1.0, 0.93, 0.82)  # interior lamps, about 4000 K

# --- Levels --------------------------------------------------------------------
STREET = K.STREET  # the ground: 0
WALK = K.WALK  # pavements and every ground floor: 0.15
DOCK = -1.2  # the sunken dock's floor, round the trawler
TRAWLER = 2.4  # the trawler's deck
UPPER = 3.8  # upper floors of the harbour office and the net loft
GALLERY = 3.2  # the boat shed's gallery
PLATFORM = 1.1  # the cold store's loading platform on the freight quay
SEA = -2.2
EYE = 1.6

# --- The plan: footprints (x0, x1, z0, z1) ------------------------------------------
BOUNDS = (-42.0, 42.0, -37.0, 37.0)
FISH_MARKET = (-35.0, -15.0, -26.0, -9.0)
OFFICE = (-10.0, 10.0, -28.0, -15.0)
COLD_STORE = (14.0, 34.0, -24.0, -4.0)
NET_LOFT = (-33.0, -15.0, -2.0, 19.0)
ANCHOR = (-10.0, 10.0, 10.0, 24.0)
BOAT_SHED = (15.0, 34.0, 3.0, 18.0)
BASIN = (-7.5, 7.5, -11.3, 4.4)  # the sunken dock
RAMPS = [(7.5, 11.2, -4.4, -1.4, "E")]  # the one proper ramp down into it, and the side it starts on
SHIP = (0.0, -3.5, 7.2, 2.4, PI + 0.22)  # the trawler, bow to the south: centre x, z, half length, half beam, turn from north
# Open ground: name -> (x0, x1, z0, z1), its look.
GROUND = {
    "forecourt": ((-41.0, -33.0, -5.0, 11.0), "asphalt_worn"),
    "market_road": ((-41.0, -35.0, -26.0, -5.0), "asphalt_worn"),
    "quay_west": ((-41.0, -13.0, -33.0, -26.0), "quay_concrete"),
    "pier_head": ((-13.0, 13.0, -36.0, -28.0), "quay_concrete"),
    "quay_east": ((13.0, 41.0, -31.0, -24.0), "quay_concrete"),
    "freight_road": ((34.0, 41.0, -24.0, -11.0), "asphalt_worn"),
    "freight_yard": ((34.0, 41.0, -11.0, 19.0), "asphalt_worn"),
    "ice_passage": ((-15.0, -10.0, -26.0, -15.0), "setts"),
    "kiosk_passage": ((10.0, 14.0, -28.0, -15.0), "setts"),
    "hard": ((-15.0, 14.0, -15.0, 10.0), "slipway_concrete"),
    "shed_side": ((14.0, 15.0, 3.0, 10.0), "slipway_concrete"),
    "market_corner": ((-35.0, -33.0, -9.0, -5.0), "setts"),
    "market_lane": ((-33.0, -15.0, -9.0, -2.0), "setts"),
    "freight_lane": ((14.0, 34.0, -4.0, 3.0), "asphalt_worn"),
    "south_lane": ((-41.0, -36.0, 11.0, 26.0), "asphalt_worn"),
    "south_lane_mouth": ((-36.0, -33.0, 11.0, 19.0), "asphalt_worn"),
    "street_west": ((-36.0, -13.0, 19.0, 26.0), "setts"),
    "street": ((-13.0, 13.0, 24.0, 33.0), "setts"),
    "street_east": ((13.0, 41.0, 18.0, 25.0), "setts"),
    "net_yard": ((-15.0, -10.0, 10.0, 24.0), "gravel_yard"),
    "shed_yard": ((10.0, 15.0, 10.0, 24.0), "gravel_yard"),
}
# Shell craters, as they fell: strings and clusters of small ones. Centre x, z,
# radius of the lip, depth. Players walk into them; none is wider than 3.2 m.
CRATERS = [
    # The quay: a string walking in from the sea to the fish market's wall.
    (-21.4, -30.6, 1.3, 0.5), (-19.4, -29.8, 1.2, 0.45), (-17.4, -30.2, 0.9, 0.3),
    # The pier head.
    (3.6, -32.6, 1.5, 0.55), (6.4, -30.6, 1.1, 0.4), (-5.6, -30.4, 1.2, 0.45),
    # The freight quay.
    (32.4, -28.6, 1.5, 0.55), (34.2, -26.2, 1.0, 0.35),
    # Harbour Street, by the memorial.
    (-1.8, 27.4, 1.6, 0.6), (0.9, 29.9, 1.2, 0.45), (-4.6, 30.3, 1.0, 0.35), (8.4, 28.8, 1.1, 0.4),
    # Harbour Street, under the net loft.
    (-27.4, 21.6, 1.4, 0.5), (-25.2, 23.9, 1.0, 0.35),
    # Smokehouse Row.
    (25.8, 22.4, 1.5, 0.55), (28.2, 20.2, 1.0, 0.35),
    # The lanes and the hard.
    (-38.6, 17.4, 1.2, 0.45), (-24.2, -4.4, 0.8, 0.3), (20.6, -2.2, 1.1, 0.4), (-10.6, 6.9, 1.2, 0.4),
]


# --- Helpers ------------------------------------------------------------------------
def turned_box(cx, cz, hx, hz, yaw, y0, y1, look=None, surface=None, m=False, detail=False):
    """A box turned `yaw` about y (Godot's convention: local x runs along
    (cos yaw, -sin yaw)): visual (`look`) and/or collision (`surface`, which
    also blocks sight)."""
    c, s = math.cos(yaw), math.sin(yaw)
    pts = []
    for y in (y0, y1):
        for dx, dz in ((-hx, -hz), (hx, -hz), (hx, hz), (-hx, hz)):
            pts.append(t3(cx + dx * c + dz * s, y, cz - dx * s + dz * c, m))
    if look:
        PARTS.append({"kind": "hull", "points": pts, "look": look, **({"detail": True} if detail else {})})
    if surface:
        oriented(cx, cz, hx, hz, yaw, y0, y1, m, surface)


def round_solid(x, z, r, y0, y1, surface="metal", m=False, sides=16):
    """Round collision (a tank): a `sides`-gon prism, which also blocks sight
    (as two boxes, one turned 45 degrees, that together fill the circle)."""
    pts = []
    for y in (y0, y1):
        for i in range(sides):
            t = 2 * PI * (i + 0.5) / sides
            pts.append(t3(x + r * math.cos(t), y, z + r * math.sin(t), m))
    COLLIDERS.append(("convex", surface, pts))
    cx, cz = tp(x, z, m)
    h = r * 0.92
    SIGHT.append((cx - h, cx + h, y0, y1, cz - h, cz + h))
    SIGHT.append(("turned", cx, cz, h, h, PI / 4, y0, y1))


def mass(x0, x1, z0, z1, top, look, m, roof_look="roof_tar"):
    """A building you cannot enter: solid to its roof, with a coping."""
    solid(x0, x1, STREET, top, z0, z1, look, m=m)
    deco(x0 + 0.05, x1 - 0.05, top, top + 0.02, z0 + 0.05, z1 - 0.05, roof_look, m, faces="top")
    coping(x0, x1, z0, z1, top, m, look="quay_edge")


def name_board(body, x, y, z, yaw, m, size=0.42, look="sign_blue", width=None):
    """A painted sign board with white letters, centred at (x, y, z), facing `yaw`."""
    w = width or len(body) * size * 0.62 + 0.6
    c, s = math.cos(yaw), math.sin(yaw)
    # The board's face is at the given point; it stands 6 cm off the wall behind it.
    hx, hz = w / 2, 0.03
    cx, cz = x - s * 0.03, z - c * 0.03
    turned_box(cx, cz, hx, hz, yaw, y - size * 0.8, y + size * 0.8, look, None, m)
    text(body, x + s * 0.005, y - size * 0.45, z + c * 0.005, yaw, size, "sign_white", m, depth=0.02)


def ladder_down(x, z, m, depth=2.4):
    """A steel ladder down the quay face at (x, z), its stiles over the coping."""
    for dx in (-0.22, 0.22):
        tube([(x + dx, 0.9, z), (x + dx, 0.05, z), (x + dx, 0.0, z - 0.35), (x + dx, -depth, z - 0.35)], 0.025,
             "steel_galv", m, sides=5)
    for k in range(int(depth / 0.3)):
        y = -0.25 - k * 0.3
        tube([(x - 0.22, y, z - 0.35), (x + 0.22, y, z - 0.35)], 0.018, "steel_galv", m, sides=4)


def louvres(axis, t0, t1, a0, a1, y0, y1, m, look="steel_galv", pitch=0.11, posts=1.4, detail=False):
    """A louvred screen or vent: blades sloping down toward t1 (the outside)
    between a0 and a1 along the wall, y0 to y1 high, across t0..t1 (z for axis
    "x", x for axis "z"), each overlapping the next so no sight line runs
    level through it; a frame round it and posts every `posts` metres. Visual
    only: give it collision of its own."""

    def pt(a, y, t):
        return t3(a, y, t, m) if axis == "x" else t3(t, y, a, m)

    drop = abs(t1 - t0) * 0.85 + 0.02
    n = max(2, int((y1 - y0 - 0.1) / pitch))
    for i in range(n):
        y = y0 + 0.08 + (i + 0.5) * (y1 - y0 - 0.16) / n
        pts = [pt(a, yy + off, t) for a in (a0, a1) for t, yy in ((t0, y + drop / 2), (t1, y - drop / 2))
               for off in (0.0, -0.006)]
        PARTS.append({"kind": "hull", "look": look, "points": pts, **({"detail": True} if detail else {})})
    w = 0.05
    tl, th = sorted((t0, t1))
    for b0, b1, c0, c1 in ((a0 - w, a1 + w, y0, y0 + w), (a0 - w, a1 + w, y1 - w, y1)):
        if axis == "x":
            deco(b0, b1, c0, c1, tl, th, "steel_grey", m, detail=detail)
        else:
            deco(tl, th, c0, c1, b0, b1, "steel_grey", m, detail=detail)
    k = max(1, round((a1 - a0) / posts))
    for j in range(k + 1):
        a = a0 + (a1 - a0) * j / k
        if axis == "x":
            deco(a - w, a + w, y0, y1, tl, th, "steel_grey", m, detail=detail)
        else:
            deco(tl, th, y0, y1, a - w, a + w, "steel_grey", m, detail=detail)


def shell(*args, **kw):
    """Slamcity's `shell`, with Breakwater's windows glazed in steel frames
    whose glass is shot out."""
    kw.setdefault("glazing", "window_steel")
    return K.shell(*args, **kw)


def lamp_light(x, y, z, energy, rng, m):
    """A ceiling batten's baked light: most of it thrown down in a cone, so
    the floor under it pools brighter and the walls fall off with height (a
    60 degree half-angle: wider and the cone lit the room evenly, like a
    hemisphere), and a weak unshadowed fill that lights the ceiling round the
    fitting."""
    light(x, y, z, energy * 1.15, LAMP, rng, m, kind="spot", angle=60.0, size=0.5)
    light(x, y + 0.1, z, energy * 0.3, LAMP, rng * 0.6, m, shadow=False)


def lamp(x, z, yaw, m, y=STREET):
    """A yard lamp (off in the day: no light)."""
    place("yard_lamp", x, y, z, yaw, m)


def local(x, z, yaw, lx, lz):
    """(x, z) of a point lx along and lz across a model at (x, z) turned `yaw`
    (Godot's convention: local x runs along (cos yaw, -sin yaw))."""
    c, s = math.cos(yaw), math.sin(yaw)
    return x + lx * c + lz * s, z - lx * s + lz * c


BARRELS = ("barrel_blue", "barrel_red", "barrel_steel", "barrel_blue", "barrel_steel")


def drums(x, z, yaw, count, m, base=STREET):
    """Library oil drums in two rows of `count` on a spill pallet along local x
    (the old procedural drum rack's footprint, 0.66 m a drum)."""
    place("spill_pallet", x, base, z, yaw, m, count=count)
    rng = random.Random(round(x * 13 + z * 7 + count))
    for i in range(count):
        lx = -0.33 * count + 0.33 + i * 0.66
        for lz in (-0.35, 0.35):
            px, pz = local(x, z, yaw, lx + rng.uniform(-0.02, 0.02), lz + rng.uniform(-0.02, 0.02))
            prop(rng.choice(BARRELS), px, base + 0.15, pz, rng.uniform(0.0, 2 * PI), m)


def downpipe(x, z, yaw, top, m, base=STREET, ground=None):
    """A library downpipe on a wall: the wall's face at (x, z), facing `yaw`
    (0 faces +z). A shoe at the foot, 1 m lengths up to a hopper head under a
    scupper through the parapet at `top`, and a bracket every other length.
    `ground` is the look under the shoe, which gets a damp patch."""
    out = 0.17
    px, pz = local(x, z, yaw, 0.0, out)
    n = int(top - base - 0.4 - 0.363 - 0.25)
    prop("drainpipe_shoe", px, base, pz, yaw, m)
    for k in range(n):
        prop("drainpipe", px, base + 0.4 + k, pz, yaw, m)
        if k % 2 == 1:
            bx, bz = local(x, z, yaw, 0.0, 0.14)
            prop("drainpipe_bracket", bx, base + 0.4 + k + 0.5, bz, yaw, m)
    head = base + 0.4 + n
    prop("drainpipe_funnel", px, head, pz, yaw, m)
    cx, cz = local(x, z, yaw, 0.0, 0.16)
    turned_box(cx, cz, 0.09, 0.16, yaw, head + 0.4, head + 0.52, "steel_galv", None, m, detail=True)
    if ground:
        sx, sz = local(x, z, yaw, 0.0, 0.5)
        stain(sx, sz, 0.38, ground, m, y=base, color=DAMP, w=0.45, rough=0.7, stretch=1.3, yaw=yaw + PI / 2)


def extinguisher(x, z, yaw, m, base=WALK):
    """A library fire extinguisher stood on the floor against a wall."""
    prop("fire_extinguisher", x, base, z, yaw, m)


# --- Weathering: stains, streaks, and tide lines in the surface's own material -------
# Each is a few faces laid a few millimetres over a surface, in that surface's
# look, whose vertex colours blend its tint toward a stain colour: dark in the
# middle, the plain surface at the rim, so the edges melt into it. They bake
# into the lightmap with the surface and cost nothing per pixel (no decals).
RUST = (0.42, 0.2, 0.09)
# Rust run on the black hull: darker, so it reads as rust on black paint, not
# a glowing orange stripe.
HULL_RUST = (0.24, 0.12, 0.06)
STAIN_GAIN = 1.45
DIRT = (0.2, 0.19, 0.17)
OIL = (0.025, 0.025, 0.022)
WEED = (0.07, 0.085, 0.05)
DAMP = (0.3, 0.3, 0.29)


def _wound(verts, face, normal):
    a, b, c = (verts[i] for i in face[:3])
    u = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
    v = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
    n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
    return n[0] * normal[0] + n[1] * normal[1] + n[2] * normal[2] >= 0


def shaded(look, verts, faces, mix, normal, m, chunk=None, uvs=None):
    """Faces over Blue's half (turned for Red's) whose vertex `mix` blends the
    look's tint: (r, g, b, weight, roughness scale) per vertex."""
    out_faces, out_uvs = [], []
    for i, face in enumerate(faces):
        keep = _wound(verts, face, normal)
        out_faces.append(tuple(face) if keep else tuple(reversed(face)))
        if uvs:
            out_uvs.append(list(uvs[i]) if keep else list(reversed(uvs[i])))
    # Weights are authored for the look's tint in sRGB; blending happens in
    # linear colour, where they read weaker, so they are lifted here.
    mix = [(r, g, b, min(0.95, w * STAIN_GAIN), rough) for r, g, b, w, rough in mix]
    part = {"kind": "shaded", "look": look, "verts": [t3(*v, m) for v in verts], "faces": out_faces, "mix": mix}
    if uvs:
        part["uvs"] = out_uvs
    if chunk:
        part["chunk"] = chunk
    elif look == "stain_mul":
        # Stains on the ground go in a mesh of their own, a multiply-blend
        # that darkens the lit ground (shaders/stain_mul.gdshader): lit and
        # baked in the ground's own material, each small chart came out with
        # dark rims. Streaks on walls stay in the surface's mesh.
        part["stain"] = True
    PARTS.append(part)


def stain(x, z, r, look, m, y=STREET, color=OIL, w=0.6, rough=0.45, seed=0, stretch=1.0, yaw=0.0):
    """A blotch on the ground (oil under a truck, damp under a downpipe): an
    irregular disc `r` across, darkest in the middle; `rough` < 1 is glossier."""
    rng = random.Random(seed * 7919 + round(x * 31 + z * 17))
    n = 14
    radii = [r * rng.uniform(0.65, 1.2) for _ in range(n)]
    radii = [(radii[k - 1] + 2 * radii[k] + radii[(k + 1) % n]) / 4 for k in range(n)]
    c, s = math.cos(yaw), math.sin(yaw)
    yy = y + 0.008 + (seed % 4) * 0.0004
    verts, mix = [(x, yy, z)], [(*color, w, rough)]
    rings = ((0.45, 0.9), (0.8, 0.45), (1.0, 0.0))
    for t, k_w in rings:
        for k in range(n):
            a = 2 * PI * k / n
            lx, lz = math.cos(a) * radii[k] * t * stretch, math.sin(a) * radii[k] * t
            verts.append((x + lx * c + lz * s, yy, z - lx * s + lz * c))
            mix.append((*color, w * k_w * rng.uniform(0.75, 1.0), rough))
    faces = [(0, 1 + k, 1 + (k + 1) % n) for k in range(n)]
    for ring in range(len(rings) - 1):
        o = 1 + ring * n
        faces += [(o + k, o + (k + 1) % n, o + n + (k + 1) % n, o + n + k) for k in range(n)]
    # `look` is the ground's; the stain multiplies whatever ground is drawn.
    shaded("stain_mul", verts, faces, mix, (0.0, 1.0, 0.0), m)


def streak(x, y, z, yaw, width, length, look, m, color=RUST, w=0.55, rough=1.15, seed=0, out=0.004):
    """A run-off streak down a wall from (x, y, z) on its face, which faces
    `yaw` (0 faces +z): strongest just under its source, widening and fading
    as it runs down."""
    rng = random.Random(seed * 104729 + round(x * 13 + y * 7 + z * 5))
    nx, nz = math.sin(yaw), math.cos(yaw)
    ux, uz = math.cos(yaw), -math.sin(yaw)
    cols = ((-0.5, 0.0), (-0.2, 0.75), (0.0, 1.0), (0.2, 0.75), (0.5, 0.0))
    rows = ((0.0, 0.7, 0.8), (0.1, 1.0, 1.0), (0.45, 0.6, 1.2), (1.0, 0.0, 1.45))
    verts, mix = [], []
    wob = 0.0
    for fr, rp, sp in rows:
        wob += rng.uniform(-0.05, 0.05) * width
        for cf, cp in cols:
            lx = cf * width * sp + wob
            verts.append((x + ux * lx + nx * out, y - fr * length, z + uz * lx + nz * out))
            mix.append((*color, w * cp * rp * rng.uniform(0.8, 1.0), rough))
    nc = len(cols)
    faces = [(i * nc + j, i * nc + j + 1, (i + 1) * nc + j + 1, (i + 1) * nc + j)
             for i in range(len(rows) - 1) for j in range(nc - 1)]
    shaded(look, verts, faces, mix, (nx, 0.0, nz), m)


BANDS: list[tuple] = []  # what `band` was asked for, drawn by draw_bands once every wall stands


def band(a, b, yaw, y0, y1, look, m, color=WEED, w=0.85, **kw):
    """A tide line or grime band along a wall's face from a to b ((x, z)
    points on it, facing `yaw`), left out where a door or window is open."""
    BANDS.append((a, b, yaw, y0, y1, look, m, {"color": color, "w": w, **kw}))


def draw_bands():
    """The bands, each in the runs that have wall behind them."""
    boxes = [c[2] for c in COLLIDERS if c[0] == "box"]
    for c in COLLIDERS:
        if c[0] != "box":
            boxes.append(tuple(f(p[i] for p in c[2]) for i in range(3) for f in (min, max)))
    for a, b, yaw, y0, y1, look, m, kw in BANDS:
        nx, nz = math.sin(yaw), math.cos(yaw)
        long = math.dist(a, b)
        n = max(1, math.ceil(long / 0.1))
        low, high = min(y0, y1), max(y0, y1)
        y = (max(low, STREET + 0.3) + high) / 2 if high > STREET + 0.3 else (low + high) / 2
        near = [q for q in boxes if q[2] - 0.05 <= y <= q[3] + 0.05
                and q[0] - 0.3 <= max(a[0], b[0]) and min(a[0], b[0]) <= q[1] + 0.3
                and q[4] - 0.3 <= max(a[1], b[1]) and min(a[1], b[1]) <= q[5] + 0.3]

        def wall(t, a=a, b=b, near=near, nx=nx, nz=nz):
            x, z = a[0] + (b[0] - a[0]) * t - nx * 0.06, a[1] + (b[1] - a[1]) * t - nz * 0.06
            return any(q[0] - 0.08 <= x <= q[1] + 0.08 and q[4] - 0.08 <= z <= q[5] + 0.08 for q in near)

        runs, run = [], None
        for i in range(n):
            if wall((i + 0.5) / n):
                run = [run[0], i + 1] if run else [i, i + 1]
            elif run:
                runs.append(run)
                run = None
        if run:
            runs.append(run)
        holes = [(p[1], q[0]) for p, q in zip(runs, runs[1:])]
        for i, k in runs:
            # Clear of the frame, where a hole and not the wall's end stops it.
            i += any(i == h[1] for h in holes) * 1.2
            k -= any(k == h[0] for h in holes) * 1.2
            if k - i > 1:
                at = [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t) for t in (i / n, k / n)]
                _band(*at, yaw, y0, y1, look, m, **kw)
    BANDS.clear()


def _band(a, b, yaw, y0, y1, look, m, color=WEED, w=0.85, fade=0.4, rough=0.8, step=0.6, seed=0, out=0.004,
         chunk=None):
    """One run of a band: solid from y0 up to y1 - fade, then fading to
    nothing by an uneven top edge round y1."""
    rng = random.Random(seed * 15485863 + round(a[0] * 3 + b[1] * 5))
    nx, nz = math.sin(yaw), math.cos(yaw)
    n = max(1, math.ceil(math.dist(a, b) / step))
    jit = [rng.uniform(-0.5, 0.5) * fade for _ in range(n + 1)]
    jit = [(jit[max(k - 1, 0)] + 2 * jit[k] + jit[min(k + 1, n)]) / 4 for k in range(n + 1)]
    verts, mix = [], []
    for k in range(n + 1):
        t = k / n
        px, pz = a[0] + (b[0] - a[0]) * t + nx * out, a[1] + (b[1] - a[1]) * t + nz * out
        for yy, ww in ((y0, w), (y1 - fade + jit[k], w * rng.uniform(0.8, 1.0)), (y1 + jit[k] * 0.6, 0.0)):
            verts.append((px, yy, pz))
            mix.append((*color, ww, rough))
    faces = [(k * 3 + r, k * 3 + r + 1, (k + 1) * 3 + r + 1, (k + 1) * 3 + r) for k in range(n) for r in range(2)]
    shaded(look, verts, faces, mix, (nx, 0.0, nz), m, chunk=chunk)

