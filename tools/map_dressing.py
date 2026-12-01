"""Set dressing for the Testing Area, and the surface breakup of its floors
and walls, for tools/build_models.py.

The map's architecture is `map_testing_area` in tools/gear_models.py. This module adds:

- Surfaces shaded per vertex (`shaded_grid`): each floor slab and wall panel
  is its own small grid whose vertex colours carry a per-slab tint and
  roughness, grime toward walls and cover, damp and oil. The floor's and
  walls' own shaders (range_floor, range_wall) multiply them in.
- Stains laid on those surfaces (`stain`): thin fans in the same material
  as the surface under them, so their rims blend into it; no decals (a Decal
  turns decal shading on for the whole frame). The floor's tyre tracks, sand
  and spalls are painted masks (tools/range_floor_masks.py).
- Props modelled here (a range tower, a site office, a shipping container,
  target stands, steel targets, sandbags, pallets, flags, floodlights, cable
  runs, drains, litter, and weeds), merged into `map_*_dressing` models that
  build_models.py splits into chunks by quadrant, with their small parts in
  `_detail` meshes that cast no shadow and hide beyond a distance.

Collision for anything players can bump into stays in the scenes as hidden
CSG boxes, like the architecture's.

Local space is Godot's: y up, -z north. Prop builders here face +z (their
front), origin on the ground at their centre; `place` turns and moves them.
"""

from __future__ import annotations

import math
import random

from gear_models import CUSTOM_MATERIALS, LOOKS, MODELS, PI, SPLIT, _t, model
from slamcity_models import Model

LOOKS.update({
    # Weeds and soft ground cover: plain colours (the palette material).
    "weed_green": {"color": (0.3, 0.36, 0.17), "rough": 0.85, "metal": 0},
    "weed_dry": {"color": (0.52, 0.47, 0.3), "rough": 0.9, "metal": 0},
    "cardboard": {"color": (0.6, 0.5, 0.36), "rough": 0.95, "metal": 0},
    "hole": {"color": (0.03, 0.03, 0.03), "rough": 1.0, "metal": 0},
    "lead_splash": {"color": (0.66, 0.66, 0.68), "rough": 0.45, "metal": 0},
    "flag_red": {"color": (0.62, 0.06, 0.05), "rough": 0.85, "metal": 0},
    "sign_red": {"color": (0.66, 0.08, 0.07), "rough": 0.5, "metal": 0},
    "sign_blue": {"color": (0.08, 0.26, 0.56), "rough": 0.5, "metal": 0},
    "cable_yellow": {"color": (0.85, 0.66, 0.08), "rough": 0.7, "metal": 0},
    "bottle": {"color": (0.55, 0.66, 0.72), "rough": 0.2, "metal": 0},
    "can_red": {"color": (0.6, 0.1, 0.08), "rough": 0.35, "metal": 1},
    # Textured looks.
    "range_container": _t("corrugated", 1.2, (0.58, 0.28, 0.15), metal=0.5, rough=1.2, grime=0.4),
    "container_frame": _t("painted_metal", 2.0, (0.5, 0.25, 0.14), metal=0.5, grime=0.3),
    "cabin_wall": _t("corrugated", 1.2, (0.95, 0.95, 0.92), metal=0.5, rough=1.2, grime=0.45),
    "cabin_trim": _t("painted_metal", 2.0, (0.3, 0.32, 0.33), metal=0.5, grime=0.2),
    "tower_leg": _t("painted_metal", 2.0, (0.42, 0.44, 0.42), metal=0.5, rough=0.9, grime=0.3),
    "plank_deck": _t("planks", 1.2, (0.7, 0.6, 0.46), grime=0.2),
    "steel_target": _t("painted_metal", 2.0, (0.9, 0.9, 0.88), metal=0.0, rough=0.9, grime=0.0),
    # Black rubber, but not pure black: at 0.12 the plate's pattern and edges
    # vanished into a flat black slab on the floor.
    "rubber_mat": _t("tread_plate", 1.0, (0.3, 0.3, 0.29), metal=0.0, rough=1.6, grime=0.0),
    # Printed cardboard targets (tools/range_target_texture.py).
    "paper_target": {"special": "paper_target"},
    # HESCO-type bastions: their own material (CUSTOM_MATERIALS below).
    "hesco": {"special": "hesco"},
    # Windows by day: the rooms behind them unlit, with blinds part drawn.
    "window_site": {"special": "pane", "room_light": 0.16, "lit": 0.0, "depth": 2.2, "blinds": 0.7},
    "glass_tower": {"special": "glass", "color": (0.12, 0.15, 0.16), "alpha": 0.4},
})


# --- Geometry helpers ------------------------------------------------------------------
def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _wound(verts, face, normal):
    """`face` wound so its normal points along `normal`."""
    a, b, c = (verts[i] for i in face[:3])
    n = _cross(_sub(b, a), _sub(c, a))
    return tuple(face) if _dot(n, normal) >= 0 else tuple(reversed(face))


def raw(b: Model, look, verts, faces, shades=None, smooth=False, detail=False):
    """Adds a mesh as it is: `shades` is one (r, g, b, roughness) multiplier on
    the look's colour per vertex, or None."""
    (b.detail if detail else b.main).add(look, list(verts), list(faces), smooth, None,
                                         list(shades) if shades is not None else None)


def shaded_grid(b: Model, look, origin, u, v, nu, nv, shade, normal, detail=False):
    """A flat grid from `origin` across vectors `u` and `v`, `nu` by `nv`
    cells, facing `normal`; `shade(point)` gives each vertex's multiplier."""
    verts, shades, faces = [], [], []
    for j in range(nv + 1):
        for i in range(nu + 1):
            p = tuple(origin[k] + u[k] * i / nu + v[k] * j / nv for k in range(3))
            verts.append(p)
            shades.append(shade(p))
    for j in range(nv):
        for i in range(nu):
            a = j * (nu + 1) + i
            faces.append(_wound(verts, (a, a + 1, a + nu + 2, a + nu + 1), normal))
    raw(b, look, verts, faces, shades, detail=detail)


def raw_box(b: Model, look, x0, x1, y0, y1, z0, z1, skip=(), detail=False):
    """A box without the faces named in `skip` (x-, x+, y-, y+, z-, z+)."""
    v = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]

    def i(sx, sy, sz):
        return sx * 4 + sy * 2 + sz

    quads = {
        "x-": ([i(0, 0, 0), i(0, 0, 1), i(0, 1, 1), i(0, 1, 0)], (-1, 0, 0)),
        "x+": ([i(1, 0, 0), i(1, 0, 1), i(1, 1, 1), i(1, 1, 0)], (1, 0, 0)),
        "y-": ([i(0, 0, 0), i(0, 0, 1), i(1, 0, 1), i(1, 0, 0)], (0, -1, 0)),
        "y+": ([i(0, 1, 0), i(0, 1, 1), i(1, 1, 1), i(1, 1, 0)], (0, 1, 0)),
        "z-": ([i(0, 0, 0), i(0, 1, 0), i(1, 1, 0), i(1, 0, 0)], (0, 0, -1)),
        "z+": ([i(0, 0, 1), i(0, 1, 1), i(1, 1, 1), i(1, 0, 1)], (0, 0, 1)),
    }
    faces = [_wound(v, q, n) for k, (q, n) in quads.items() if k not in skip]
    raw(b, look, v, faces, detail=detail)


def stain(b: Model, look, x, y, z, r, dark, rng, gloss=1.0, base=None, detail=False, segments=10, tint=None):
    """A soft stain on a level surface at height y: a fan in the surface's own
    look, darkest in the middle and fading to the surface's colour (`base`,
    a function of the point, or plain) at an uneven rim. `gloss` scales the
    roughness in the middle (oil and damp shine); `tint` colours it (blood)."""
    base = base or (lambda p: (1.0, 1.0, 1.0, 1.0))
    tint = tint or (1.0, 1.0, 1.0)

    def coloured(k):
        return tuple(1.0 + (t - 1.0) * k for t in tint) + (1.0,)
    radii = [r * rng.uniform(0.7, 1.15) for _ in range(segments)]
    verts = [(x, y, z)]
    shades = [_mul(_mul(base((x, y, z)), (1 - dark, 1 - dark, 1 - dark, gloss)), coloured(1.0))]
    for ring, (f, d, g) in enumerate(((0.5, dark * 0.65, (1 + gloss) / 2), (1.0, 0.0, 1.0))):
        for k in range(segments):
            a = 2 * PI * k / segments
            rr = radii[k] * f * (rng.uniform(0.85, 1.1) if ring == 0 else 1.0)
            p = (x + math.cos(a) * rr, y, z + math.sin(a) * rr)
            verts.append(p)
            shades.append(_mul(_mul(base(p), (1 - d, 1 - d, 1 - d, g)), coloured(1.0 - ring)))
    faces = []
    for k in range(segments):
        k1 = (k + 1) % segments
        faces.append(_wound(verts, (0, 1 + k, 1 + k1), (0, 1, 0)))
        faces.append(_wound(verts, (1 + k, 1 + segments + k, 1 + segments + k1, 1 + k1), (0, 1, 0)))
    raw(b, look, verts, faces, shades, detail=detail)


def _mul(a, b):
    return tuple(x * y for x, y in zip(a, b))


def place(b: Model, fn, pos, yaw=0.0, pitch=0.0, **kw):
    """Builds `fn` in its own space and adds it at `pos`, tipped `pitch` about x
    and then turned `yaw` about y (0 keeps its front toward +z)."""
    from build_slamcity_city import yaw_matrix  # noqa: PLC0415 (Blender-only import)

    sub = Model(b._part_geo)
    fn(sub, **kw)
    m = yaw_matrix(pos, yaw, 1.0, pitch)
    b.main.extend(sub.main, m)
    b.detail.extend(sub.detail, m)


def _gauss(x, z, cx, cz, r):
    return math.exp(-((x - cx) ** 2 + (z - cz) ** 2) / (r * r))


def _rect_dist(x, z, x0, x1, z0, z1):
    dx = max(x0 - x, 0.0, x - x1)
    dz = max(z0 - z, 0.0, z - z1)
    return math.hypot(dx, dz)


# --- Props (front +z, origin on the ground) -----------------------------------------
def _bag(b: Model, cx, cy, cz, yaw, rng, length=0.8, height=0.24, depth=0.44):
    """A filled sandbag lying along x (turned `yaw`): a pillow pinched at the
    ends and sagging a little on top, as a smooth-shaded hull (about 40
    triangles; a subdivided one cost three times as many)."""
    from build_slamcity_city import hull_geo  # noqa: PLC0415 (Blender-only import)

    hx, hy, hz = length / 2, height * 0.85 / 2, depth * 1.06 / 2
    pts = []
    # A filled bag slumps: a flat top and bottom, sides bulging out, the
    # sewn end square and the folded end pinched into a flap.
    for x, pinch, flat in ((-hx, 0.62, 0.5), (-hx * 0.85, 0.9, 0.85), (-hx * 0.45, 1.0, 1.0), (0.0, 1.0, 1.0),
                           (hx * 0.45, 1.0, 1.0), (hx * 0.82, 0.86, 0.8), (hx, 0.4, 0.35)):
        sag = rng.uniform(0.0, 0.025) if abs(x) < hx * 0.9 else 0.0
        for a in range(8):
            t = a * PI / 4 + PI / 8
            sy, cz = math.sin(t), math.cos(t)
            # Superellipse: squarer than a pillow.
            yy = math.copysign(abs(sy) ** 0.55, sy) * hy * flat
            zz = math.copysign(abs(cz) ** 0.7, cz) * hz * pinch
            pts.append((x + rng.uniform(-0.006, 0.006), yy - (sag if sy > 0 else 0.0) + rng.uniform(-0.004, 0.004),
                        zz + rng.uniform(-0.006, 0.006)))
    # The folded end's flap, tucked under.
    pts += [(hx + 0.05, -hy * 0.75, z) for z in (-hz * 0.3, hz * 0.3)]
    c, s = math.cos(yaw), math.sin(yaw)
    pts = [(cx + x * c + z * s, cy + y, cz - x * s + z * c) for x, y, z in pts]
    verts, faces = hull_geo(pts)
    raw(b, "sandbag", verts, faces, smooth=True)


def sandbag_wall(b: Model, length=4.0, layers=3, seed=0, depth=0.44):
    """Sandbags laid in bond along x, `layers` high, centred on the origin."""
    rng = random.Random(seed)
    n = max(1, round(length / 0.78))
    for row in range(layers):
        shift = 0.39 if row % 2 else 0.0
        count = n if row % 2 == 0 else n - 1
        for k in range(count):
            x = -length / 2 + 0.39 + k * (length - 0.78) / max(n - 1, 1) + shift
            # Each course settles into the one below it.
            y = 0.12 + row * 0.2
            _bag(b, x + rng.uniform(-0.03, 0.03), y, rng.uniform(-0.03, 0.03), rng.uniform(-0.08, 0.08), rng,
                 depth=depth)


def pallet(b: Model, x=0.0, y=0.0, z=0.0, yaw=0.0, look="pallet_wood"):
    """A 1.2 x 1.0 m wooden pallet: bottom boards, three blocks of stringers,
    and seven deck boards, 0.144 m tall, its long side along x."""
    c, s = math.cos(yaw), math.sin(yaw)

    def box(x0, x1, y0, y1, z0, z1, lk=look):
        pts = [(x + px * c + pz * s, y + py, z - px * s + pz * c) for px in (x0, x1) for py in (y0, y1)
               for pz in (z0, z1)]
        b.hull(pts, lk)

    for zz in (-0.45, 0.0, 0.45):
        box(-0.6, 0.6, 0.0, 0.022, zz - 0.05, zz + 0.05)
        box(-0.6, 0.6, 0.022, 0.122, zz - 0.04, zz + 0.04)
    for k in range(7):
        xx = -0.53 + k * (1.06 / 6)
        box(xx - 0.05, xx + 0.05, 0.122, 0.144, -0.5, 0.5)


def pallet_stack(b: Model, count=4, seed=0):
    rng = random.Random(seed)
    for k in range(count):
        pallet(b, rng.uniform(-0.03, 0.03), k * 0.144, rng.uniform(-0.03, 0.03), rng.uniform(-0.04, 0.04))


def target_stand(b: Model, seed=0, holes=10, variant=0):
    """A cardboard silhouette target stapled to two timber uprights in a
    steel stand, its face toward +z: the practical-shooting pattern printed
    on it, shot and patched, one of the four variants in
    assets/textures/range/paper_targets.png (tools/range_target_texture.py).
    `holes` is unused (the holes are in the print)."""
    rng = random.Random(seed)
    # The stand: a steel foot frame and two sockets.
    b.box(-0.45, 0.45, 0.0, 0.04, -0.03, 0.03, "steel_dark")
    for x in (-0.42, 0.42):
        b.box(x - 0.03, x + 0.03, 0.0, 0.04, -0.35, 0.35, "steel_dark")
    for x in (-0.3, 0.3):
        b.box(x - 0.035, x + 0.035, 0.0, 0.18, -0.035, 0.035, "steel_dark")
        b.box(x - 0.022, x + 0.022, 0.04, 1.95, -0.022, 0.022, "plank_deck")
    # The board: torso and head cut from one cardboard sheet, its back and
    # edges plain, its face printed.
    t0, t1 = 0.03, 0.036
    torso = [(-0.3, 0.95), (0.3, 0.95), (0.3, 1.55), (0.22, 1.63), (-0.22, 1.63), (-0.3, 1.55)]
    b.hull([(x, y, z) for x, y in torso for z in (t0, t1)], "cardboard")
    head = [(math.cos(a) * 0.1, 1.73 + math.sin(a) * 0.11) for a in (k * PI / 8 for k in range(16))]
    b.hull([(x, y, z) for x, y in head for z in (t0, t1)], "cardboard")
    b.box(-0.04, 0.04, 1.6, 1.66, t0, t1, "cardboard")
    neck = [(-0.04, 1.6), (0.04, 1.6), (0.04, 1.66), (-0.04, 1.66)]

    def uv(x, y):
        return ((variant + (x + 0.3) / 0.6) / 4.0, (1.85 - y) / 0.9)

    z = t1 + 0.0006
    for poly in (torso, head, neck):
        verts = [(x, y, z) for x, y in poly]
        faces = [_wound(verts, (0, k, k + 1), (0, 0, 1)) for k in range(1, len(poly) - 1)]
        b.main.add("paper_target", verts, faces, False, [[uv(*poly[i][:2]) for i in f] for f in faces])
    # A few staples along the uprights.
    for x in (-0.3, 0.3):
        for y in (1.0, 1.25, 1.5):
            yy = y + rng.uniform(-0.03, 0.03)
            b.box(x - 0.008, x + 0.008, yy - 0.002, yy + 0.002, t1, t1 + 0.0012, "steel_galv", detail=True)


def steel_frame(b: Model, seed=0):
    """A painted steel target frame: two uprights in sandbagged feet and a
    cross bar at 1.8 m, its front toward +z. The plates that hang from it are
    models of their own (steel_plate_round, steel_plate_silhouette), placed
    in scenes/main.tscn under the bar, so they can swing when hit
    (scripts/steel_plate.gd)."""
    rng = random.Random(seed)
    for x in (-0.75, 0.75):
        b.box(x - 0.025, x + 0.025, 0.0, 1.85, -0.025, 0.025, "steel_dark")
        b.box(x - 0.2, x + 0.2, 0.0, 0.035, -0.25, 0.25, "steel_dark", bevel=0.004)
        _bag(b, x, 0.1, 0.0, PI / 2, rng, length=0.5, height=0.18, depth=0.3)
    b.box(-0.8, 0.8, 1.8, 1.86, -0.03, 0.03, "steel_dark")


def _steel_plate(b: Model, kind: str, seed: int):
    """A steel plate hung on two chains, origin at the hinge under the frame's
    bar, the plate 0.35 m below it, its face toward +z, grey with lead splash
    where it is hit."""
    rng = random.Random(seed)
    top = -0.35
    # Two chains of welded links (alternate links turned a quarter), each on
    # a shackle under the bar and an eye bolt in the plate.
    for dx in (-0.08, 0.08):
        n = 9
        for k in range(n):
            y = -0.02 - k * (-top - 0.04) / n
            ring = [(0.012 * math.cos(a), 0.019 * math.sin(a)) for a in (j * PI / 4 for j in range(9))]
            pts = [(dx + u, y + v, 0.0) if k % 2 else (dx, y + v, u) for u, v in ring]
            b.tube(pts, 0.0035, "steel_dark", sides=4)
        b.box(dx - 0.012, dx + 0.012, -0.03, 0.0, -0.02, 0.02, "steel_dark")
    if kind == "round":
        b.cyl("z", -0.006, 0.006, (0.0, top - 0.2), 0.2, "steel_target", sides=20)
        centre, spread = (0.0, top - 0.2), 0.08
    else:
        sil = [(-0.22, top - 0.6), (0.22, top - 0.6), (0.22, top - 0.2), (0.1, top - 0.14),
               (0.1, top), (-0.1, top), (-0.1, top - 0.14), (-0.22, top - 0.2)]
        b.hull([(x, y, z) for x, y in sil for z in (-0.006, 0.006)], "steel_target")
        centre, spread = (0.0, top - 0.35), 0.1
    for _ in range(9):
        sx, sy = centre[0] + rng.gauss(0, spread), centre[1] + rng.gauss(0, spread)
        b.cyl("z", 0.006, 0.008, (sx, sy), rng.uniform(0.012, 0.03), "lead_splash", sides=6)


@model
def steel_plate_round(b: Model):
    """A round steel plate on chains (see _steel_plate)."""
    _steel_plate(b, "round", 31)


@model
def steel_plate_silhouette(b: Model):
    """A head-and-shoulders steel plate on chains (see _steel_plate)."""
    _steel_plate(b, "silhouette", 32)


@model
def wall_rack(b: Model):
    """A wall-mounted weapon rack for four long guns standing upright: a steel
    back frame bolted to the wall, a butt shelf with rubber pads at 0.3 m, a
    cradle bar at 1.15 m with a padded slot per gun, and a locking bar with a
    padlock across the front. Origin on the ground at the wall, front toward
    +z, 1.6 m wide; slots at x = -0.6, -0.2, 0.2, 0.6 (scripts/wall_rack.gd
    stands the guns in them)."""
    # Back frame: two uprights and three rails, on stand-offs from the wall.
    for x in (-0.78, 0.78):
        b.box(x - 0.02, x + 0.02, 0.05, 1.45, 0.0, 0.04, "steel_dark", bevel=0.004)
        for y in (0.2, 1.3):
            b.box(x - 0.03, x + 0.03, y - 0.03, y + 0.03, -0.005, 0.0, "steel_galv")
    for y in (0.27, 0.8, 1.2):
        b.box(-0.8, 0.8, y - 0.02, y + 0.02, 0.0, 0.04, "steel_dark", bevel=0.004)
    # Butt shelf: a steel tray with a lip and a rubber pad per slot.
    b.box(-0.8, 0.8, 0.26, 0.29, 0.04, 0.26, "steel_dark", bevel=0.004)
    b.box(-0.8, 0.8, 0.29, 0.33, 0.24, 0.26, "steel_dark")
    for x in (-0.6, -0.2, 0.2, 0.6):
        b.box(x - 0.07, x + 0.07, 0.29, 0.305, 0.07, 0.23, "rubber", bevel=0.003)
    for x in (-0.78, 0.78):
        b.hull([(x - 0.015, 0.29, 0.04), (x + 0.015, 0.29, 0.04), (x - 0.015, 0.29, 0.25),
                (x + 0.015, 0.29, 0.25), (x - 0.015, 0.6, 0.04), (x + 0.015, 0.6, 0.04)], "steel_dark")
    # Cradle bar: a padded bar with a notch for each gun, on two brackets.
    b.box(-0.8, 0.8, 1.13, 1.17, 0.04, 0.2, "steel_dark", bevel=0.004)
    for x in (-0.78, 0.78):
        b.box(x - 0.015, x + 0.015, 1.05, 1.17, 0.04, 0.2, "steel_dark")
    for x0, x1 in ((-0.8, -0.66), (-0.54, -0.26), (-0.14, 0.14), (0.26, 0.54), (0.66, 0.8)):
        b.box(x0, x1, 1.17, 1.2, 0.06, 0.2, "rubber", bevel=0.004)
    # The locking bar across the front, hinged at the left, with a padlock.
    b.cyl("x", -0.78, 0.78, (0.95, 0.24), 0.012, "steel_galv", sides=8)
    for x in (-0.78, 0.78):
        b.box(x - 0.02, x + 0.02, 0.91, 0.99, 0.04, 0.26, "steel_dark")
    b.box(0.7, 0.76, 0.86, 0.92, 0.23, 0.26, "safety_yellow", bevel=0.004)
    b.tube([(0.71, 0.92, 0.245), (0.71, 0.96, 0.245), (0.75, 0.96, 0.245), (0.75, 0.92, 0.245)], 0.004,
           "steel_galv", sides=4)
    # A stencilled label on the top rail.
    b.text("RIFLES", 0.0, 1.235, 0.041, 0.0, 0.045, "sign_white", depth=0.002)


def flag(b: Model, pole_h=3.0, w=1.0, h=0.62, pole_r=0.025, look="flag_red", seed=0, pole_look="steel_galv"):
    """A flag on a pole, cloth blowing toward +x in ripples, as a thin solid
    (both sides draw)."""
    rng = random.Random(seed)
    b.cyl("y", 0.0, pole_h, (0.0, 0.0), pole_r, pole_look, sides=8)
    b.cyl("y", pole_h, pole_h + 0.05, (0.0, 0.0), pole_r * 1.6, pole_look, sides=8)
    nu, nv = 8, 3
    phase = rng.uniform(0, PI)
    verts = []
    for side in (-1, 1):
        for j in range(nv + 1):
            for i in range(nu + 1):
                u = i / nu
                x = pole_r + u * w * (1 - 0.05 * u)
                y = pole_h - 0.05 - (1 - j / nv) * h - u * u * 0.08
                z = math.sin(u * 2.6 * PI + phase) * 0.07 * u + side * 0.004
                verts.append((x, y, z))
    faces = []
    row = nu + 1
    plane = (nv + 1) * row
    for j in range(nv):
        for i in range(nu):
            a = j * row + i
            faces.append((a, a + 1, a + row + 1, a + row))
            a2 = plane + a
            faces.append((a2, a2 + row, a2 + row + 1, a2 + 1))
    # Close the edges.
    edge = [j * row for j in range(nv + 1)] + [nv * row + i for i in range(1, nu + 1)] + \
        [j * row + nu for j in range(nv - 1, -1, -1)] + [i for i in range(nu - 1, 0, -1)]
    for k in range(len(edge)):
        a, c = edge[k], edge[(k + 1) % len(edge)]
        faces.append((a, c, c + plane, a + plane))
    b.smooth(verts, faces, look, levels=1)


def floodlight_mast(b: Model, height=4.4, heads=2):
    """A galvanised mast with a cross bar of floodlights, aimed toward +z and
    down; origin at its foot."""
    b.cyl("y", 0.0, height, (0.0, 0.0), 0.07, "steel_galv", sides=10)
    b.cyl("y", 0.0, 0.03, (0.0, 0.0), 0.16, "steel_galv", sides=10)
    b.box(-0.7, 0.7, height - 0.25, height - 0.17, -0.04, 0.04, "steel_galv")
    for k in range(heads):
        x = -0.45 + k * 0.9 / max(heads - 1, 1)
        # A housing tipped 30 degrees down toward +z, lens on its face.
        y, z = height - 0.32, 0.12
        tip = math.radians(30)
        corners = []
        for px in (-0.2, 0.2):
            for py in (-0.15, 0.15):
                for pz in (-0.08, 0.08):
                    yy = py * math.cos(tip) - pz * math.sin(tip)
                    zz = py * math.sin(tip) + pz * math.cos(tip)
                    corners.append((x + px, y + yy, z + zz))
        b.hull(corners, "steel_dark")
        lens = []
        for px in (-0.17, 0.17):
            for py in (-0.12, 0.12):
                pz = 0.085
                lens.append((x + px, y + py * math.cos(tip) - pz * math.sin(tip),
                             z + py * math.sin(tip) + pz * math.cos(tip)))
                pz = 0.09
                lens.append((x + px, y + py * math.cos(tip) - pz * math.sin(tip),
                             z + py * math.sin(tip) + pz * math.cos(tip)))
        b.hull(lens, "light_lens")
        b.tube([(x, height - 0.17, 0.0), (x, y + 0.12, z - 0.02)], 0.012, "steel_galv", sides=6)
    b.tube([(0.08, height - 0.3, 0.0), (0.08, 0.3, 0.02)], 0.01, "cable", sides=4)


def weed_tuft(b: Model, x, z, rng, blades=6, size=0.22, y=0.0):
    """A tuft of grass and weed blades in a crack: thin tapered blades leaning
    out from the root, green and dry mixed."""
    for _ in range(blades):
        a = rng.uniform(0, 2 * PI)
        lean = rng.uniform(0.15, 0.6)
        hgt = size * rng.uniform(0.5, 1.2)
        bx, bz = x + math.cos(a) * 0.02, z + math.sin(a) * 0.02
        tx, tz = bx + math.cos(a) * lean * hgt, bz + math.sin(a) * lean * hgt
        wx, wz = -math.sin(a) * 0.012, math.cos(a) * 0.012
        look = "weed_green" if rng.random() < 0.6 else "weed_dry"
        b.hull([(bx - wx, y, bz - wz), (bx + wx, y, bz + wz), (bx + math.cos(a) * 0.006, y + 0.01, bz),
                (tx, y + hgt, tz)], look, detail=True)


def casing(b: Model, x, y, z, yaw, look="brass"):
    """A fired rifle case lying on its side."""
    dx, dz = math.cos(yaw) * 0.022, math.sin(yaw) * 0.022
    b.tube([(x - dx, y + 0.005, z - dz), (x + dx, y + 0.005, z + dz)], 0.005, look, sides=5)


def _pillow_face(b: Model, look, origin, u, v, normal, bulge, shade, nu=4, nv=4):
    """A grid across `u` and `v` from `origin` whose middle bulges `bulge`
    metres along `normal` (a filled bastion cell's fabric pressing out
    between its mesh panel's edges)."""
    verts, shades, faces = [], [], []
    for j in range(nv + 1):
        for i in range(nu + 1):
            a, c = i / nu, j / nv
            k = bulge * math.sin(PI * a) * math.sin(PI * c)
            verts.append(tuple(origin[m] + u[m] * a + v[m] * c + normal[m] * k for m in range(3)))
            shades.append(shade)
    for j in range(nv):
        for i in range(nu):
            q = j * (nu + 1) + i
            faces.append(_wound(verts, (q, q + 1, q + nu + 2, q + nu + 1), normal))
    # Smooth-shaded: flat-shaded, the grid's quads drew every cell as a
    # mosaic of facets that read as a tiled wall from across the range.
    raw(b, look, verts, faces, shades, smooth=True)


def hesco_run(b: Model, x0, x1, z0, z1, tiers=1, height=1.37, faces=("x-", "x+", "z-", "z+", "y+"), seed=0,
              cell=1.0):
    """A line of HESCO-type bastion cells filling the footprint, `tiers`
    high: geotextile bags of sand in welded mesh, each cell's fabric bulging
    between its panel edges and sagging on top, galvanised coil joints at
    the cells' corners and a rim along their tops. Only the faces named in
    `faces` are built (the footprint's outer sides and its top). The mesh
    itself is in the fabric's texture (tools/range_hesco_texture.py)."""
    rng = random.Random(seed)
    along_x = (x1 - x0) >= (z1 - z0)
    length = (x1 - x0) if along_x else (z1 - z0)
    n = max(1, round(length / cell))
    step = length / n
    for t in range(tiers):
        y0, y1 = t * height, (t + 1) * height
        for k in range(n):
            if along_x:
                cx0, cx1, cz0, cz1 = x0 + k * step, x0 + (k + 1) * step, z0, z1
            else:
                cx0, cx1, cz0, cz1 = x0, x1, z0 + k * step, z0 + (k + 1) * step
            # Cells a shade apart, no more: 0.72-1.1 drew a checkerboard of
            # cells that read as a tiled wall at range.
            m = rng.uniform(0.9, 1.02)
            shade = (m, m * rng.uniform(0.97, 1.0), m * rng.uniform(0.93, 1.0), 0.5 * rng.uniform(0.9, 1.1))
            bulge = rng.uniform(0.06, 0.1)
            sides = {
                "x-": ((cx0, y0, cz1), (0, 0, cz0 - cz1), (0, y1 - y0, 0), (-1, 0, 0)),
                "x+": ((cx1, y0, cz0), (0, 0, cz1 - cz0), (0, y1 - y0, 0), (1, 0, 0)),
                "z-": ((cx0, y0, cz0), (cx1 - cx0, 0, 0), (0, y1 - y0, 0), (0, 0, -1)),
                "z+": ((cx1, y0, cz1), (cx0 - cx1, 0, 0), (0, y1 - y0, 0), (0, 0, 1)),
            }
            for name, (o, u, v, nrm) in sides.items():
                if name not in faces:
                    continue
                # Ends of the run only on the first and last cell.
                if along_x and name in ("x-", "x+") and not ((name == "x-" and k == 0) or (name == "x+" and k == n - 1)):
                    continue
                if not along_x and name in ("z-", "z+") and not ((name == "z-" and k == 0) or (name == "z+" and k == n - 1)):
                    continue
                _pillow_face(b, "hesco", o, u, v, nrm, bulge, shade, nu=4, nv=5)
            if t == tiers - 1 and "y+" in faces:
                _pillow_face(b, "hesco", (cx0, y1, cz0), (cx1 - cx0, 0, 0), (0, 0, cz1 - cz0), (0, 1, 0),
                             -rng.uniform(0.03, 0.07), shade, nu=4, nv=4)
            # Coil joints up the cell's corners on the built faces, and the
            # top rim.
            for x, z in ((cx0, cz0), (cx1, cz0), (cx0, cz1), (cx1, cz1)):
                exposed = (("x-" in faces and x == x0) or ("x+" in faces and x == x1)
                           or ("z-" in faces and z == z0) or ("z+" in faces and z == z1))
                if exposed:
                    b.cyl("y", y0 + 0.01, y1 - 0.01, (x, z), 0.009, "steel_galv", sides=6, cap=False)
            if t == tiers - 1:
                for name, (a, c) in {"z-": ((cx0, cz0), (cx1, cz0)), "z+": ((cx0, cz1), (cx1, cz1)),
                                     "x-": ((cx0, cz0), (cx0, cz1)), "x+": ((cx1, cz0), (cx1, cz1))}.items():
                    if name in faces:
                        b.tube([(a[0], y1 + 0.004, a[1]), (c[0], y1 + 0.004, c[1])], 0.005, "steel_galv", sides=4,
                               detail=False)


def _tower_cab(b: Model, x0, x1, z0, z1, fl, sill, head):
    """The tower cab's glazing and furnishing (range_tower)."""
    # The glazing: tinted glass in every bay but the door's, so from the
    # range below the cabin reads as a room with the sky through its far
    # windows (interior-mapped panes over a solid box read as opaque grey
    # boards from below).
    for normal in ((0, 0, -1), (0, 0, 1), (-1, 0, 0), (1, 0, 0)):
        along_x = normal[0] == 0
        a0, a1 = (x0, x1) if along_x else (z0, z1)
        for k in range(3):
            t0, t1 = a0 + k * (a1 - a0) / 3 + 0.04, a0 + (k + 1) * (a1 - a0) / 3 - 0.04
            if normal == (-1, 0, 0) and k == 1:
                b.box(x0 + 0.01, x0 + 0.07, sill, head, t0, t1, "cabin_wall")
                continue
            if along_x:
                zc = z0 + 0.04 if normal[2] < 0 else z1 - 0.04
                b.box(t0, t1, sill, head, zc - 0.003, zc + 0.003, "glass_tower")
            else:
                xc = x0 + 0.04 if normal[0] < 0 else x1 - 0.04
                b.box(xc - 0.003, xc + 0.003, sill, head, t0, t1, "glass_tower")
    # Inside: a range-control desk under the +z and -z windows with a radio
    # set, a monitor and a log book, two chairs, a key cabinet and a
    # first-aid box on the solid wall by the door.
    for zc, sgn in ((z1 - 0.38, 1), (z0 + 0.38, -1)):
        b.box(x0 + 0.6, x1 - 0.12, fl + 0.85, fl + 0.89, zc - 0.3, zc + 0.3, "plank_deck", bevel=0.005)
        for xx in (x0 + 0.66, x1 - 0.18):
            b.box(xx - 0.03, xx + 0.03, fl + 0.15, fl + 0.85, zc - 0.25, zc + 0.25, "tower_leg")
        b.box(-0.9, -0.4, fl + 0.89, fl + 1.07, zc - 0.12, zc + 0.14, "steel_dark", bevel=0.01)
        b.box(0.3, 0.82, fl + 0.89, fl + 0.92, zc - 0.1, zc + 0.1, "trim_black")
        b.box(0.53, 0.59, fl + 0.92, fl + 1.02, zc - 0.03, zc + 0.03, "trim_black")
        b.box(0.26, 0.86, fl + 1.02, fl + 1.36, zc + sgn * 0.02 - 0.015, zc + sgn * 0.02 + 0.015, "trim_black")
        b.box(1.2, 1.5, fl + 0.89, fl + 0.91, zc - 0.15, zc + 0.05, "stencil")
        cz = zc - sgn * 0.75
        b.box(-0.1, 0.36, fl + 0.45, fl + 0.52, cz - 0.23, cz + 0.23, "trim_black", bevel=0.02)
        b.box(-0.1, 0.36, fl + 0.52, fl + 1.0, cz + sgn * 0.2 - 0.03, cz + sgn * 0.2 + 0.03, "trim_black",
              bevel=0.02)
        b.cyl("y", fl + 0.15, fl + 0.45, (0.13, cz), 0.025, "steel_galv", sides=6)
    b.box(x0 + 0.08, x0 + 0.16, fl + 1.2, fl + 1.75, -2.4, -1.9, "steel_white", bevel=0.01)
    b.box(x0 + 0.08, x0 + 0.2, fl + 1.3, fl + 1.6, 1.4, 1.8, "flag_red", bevel=0.01)


def range_tower(b: Model):
    """A range control tower: a steel-legged cabin over the range, its floor
    at 4 m, glazed all round under a deep roof, reached by a ladder to a
    landing on its -x side; a range flag on a mast at the roof's corner and
    floodlights on the roof. Footprint x -2.5..2.5, z -2.75..2.75."""
    fl, top = 4.0, 6.5
    x0, x1, z0, z1 = -2.5, 2.5, -2.75, 2.75
    # Legs: square hollow section, braced in X on each side.
    legs = [(x0 + 0.2, z0 + 0.2), (x1 - 0.2, z0 + 0.2), (x0 + 0.2, z1 - 0.2), (x1 - 0.2, z1 - 0.2)]
    for x, z in legs:
        b.box(x - 0.11, x + 0.11, 0.0, fl, z - 0.11, z + 0.11, "tower_leg", bevel=0.01)
        b.box(x - 0.22, x + 0.22, 0.0, 0.03, z - 0.22, z + 0.22, "tower_leg")
    for (ax, az), (bx, bz) in ((legs[0], legs[1]), (legs[2], legs[3]), (legs[0], legs[2]), (legs[1], legs[3])):
        b.tube([(ax, 0.4, az), (bx, fl - 0.4, bz)], 0.03, "tower_leg", sides=6, detail=False)
        b.tube([(bx, 0.4, bz), (ax, fl - 0.4, az)], 0.03, "tower_leg", sides=6, detail=False)
        b.box(min(ax, bx) - 0.06, max(ax, bx) + 0.06, fl - 0.3, fl, min(az, bz) - 0.06, max(az, bz) + 0.06,
              "tower_leg")
    # The cabin: a plank floor on steel, corrugated walls below and above a
    # band of windows, posts at the corners and between the panes.
    b.box(x0 - 0.05, x1 + 0.05, fl, fl + 0.12, z0 - 0.05, z1 + 0.05, "tower_leg")
    b.box(x0, x1, fl + 0.12, fl + 0.15, z0, z1, "plank_deck")
    sill, head = fl + 1.15, fl + 2.15
    for (ax0, ax1, az0, az1) in ((x0, x1, z0, z0 + 0.08), (x0, x1, z1 - 0.08, z1), (x0, x0 + 0.08, z0, z1),
                                (x1 - 0.08, x1, z0, z1)):
        b.box(ax0, ax1, fl + 0.12, sill, az0, az1, "cabin_wall")
        b.box(ax0, ax1, head, top - 0.15, az0, az1, "cabin_wall")
    _tower_cab(b, x0, x1, z0, z1, fl, sill, head)
    for x, z in ((x0, z0), (x1, z0), (x0, z1), (x1, z1)):
        b.box(x - 0.07, x + 0.07, fl + 0.12, top - 0.15, z - 0.07, z + 0.07, "cabin_trim")
    for k in (1, 2):
        xx = x0 + k * (x1 - x0) / 3
        for z in (z0, z1):
            b.box(xx - 0.04, xx + 0.04, sill, head, z - 0.05, z + 0.05, "cabin_trim")
        zz = z0 + k * (z1 - z0) / 3
        for x in (x0, x1):
            b.box(x - 0.05, x + 0.05, sill, head, zz - 0.04, zz + 0.04, "cabin_trim")
    for y in (sill, head):
        b.box(x0 - 0.06, x1 + 0.06, y - 0.04, y + 0.03, z0 - 0.06, z1 + 0.06, "cabin_trim")
    # The door on the -x side, over the landing.
    b.box(x0 - 0.1, x0 + 0.02, fl + 0.15, fl + 2.1, -0.95, -0.05, "cabin_trim")
    b.box(x0 - 0.12, x0 - 0.1, fl + 1.0, fl + 1.06, -0.2, -0.12, "steel_galv")
    # The roof: a slab with a deep overhang and a fascia.
    b.box(x0 - 0.45, x1 + 0.45, top - 0.15, top, z0 - 0.45, z1 + 0.45, "cabin_trim", bevel=0.02)
    b.box(x0 - 0.3, x1 + 0.3, top, top + 0.04, z0 - 0.3, z1 + 0.3, "roof_tar")
    # The landing and its rail, at the ladder's head.
    lx0, lx1 = x0 - 1.1, x0
    b.box(lx0, lx1, fl, fl + 0.12, -1.2, 0.2, "tower_leg")
    b.box(lx0, lx1, fl + 0.12, fl + 0.14, -1.2, 0.2, "steel_plate")
    for z in (-1.2, 0.2):
        b.tube([(lx0, fl + 0.14, z), (lx0, fl + 1.1, z), (lx1, fl + 1.1, z)], 0.022, "safety_yellow", sides=6,
               detail=False)
    b.tube([(lx0, fl + 1.1, -1.2), (lx0, fl + 1.1, -0.75)], 0.022, "safety_yellow", sides=6, detail=False)
    b.tube([(lx0, fl + 1.1, -0.25), (lx0, fl + 1.1, 0.2)], 0.022, "safety_yellow", sides=6, detail=False)
    b.box(lx0 - 0.03, lx0 + 0.03, fl, fl + 0.12, -1.2, 0.2, "tower_leg")
    # The ladder: two stiles and rungs every 0.3 m, from the ground to the
    # landing's open side (x = lx0, z -0.75..-0.25), with hoops above it.
    ladder_x = lx0 - 0.08
    for z in (-0.73, -0.27):
        b.box(ladder_x - 0.03, ladder_x + 0.03, 0.0, fl + 1.1, z - 0.012, z + 0.012, "safety_yellow")
    y = 0.3
    while y < fl:
        b.cyl("z", -0.73, -0.27, (ladder_x, y), 0.016, "steel_galv", sides=6)
        y += 0.3
    # Roof kit: a flag mast at the +x+z corner, a siren, two floodlights
    # aimed out over the range (-z and +x), and the cabin's air-conditioner.
    place(b, flag, (x1 + 0.2, top, z1 + 0.2), PI / 2, pole_h=3.2, w=1.2, h=0.75)
    b.cyl("y", top, top + 0.5, (x0 + 0.5, z0 + 0.5), 0.04, "steel_galv", sides=8)
    b.cyl("z", z0 + 0.3, z0 + 0.62, (x0 + 0.5, top + 0.58), 0.12, "steel_dark", sides=12)
    b.cyl("z", z0 + 0.15, z0 + 0.3, (x0 + 0.5, top + 0.58), 0.18, "steel_dark", sides=12)
    place(b, floodlight_mast, (x1 - 0.7, top, z1 - 0.7), -PI / 4, height=1.2, heads=2)
    b.box(x1 + 0.02, x1 + 0.45, fl + 1.3, fl + 2.0, 0.6, 1.5, "steel_white", bevel=0.02)
    b.box(x1 + 0.45, x1 + 0.46, fl + 1.38, fl + 1.92, 0.7, 1.4, "grate", detail=True)
    b.text("RANGE CONTROL", 0.0, top - 0.11, z1 + 0.452, 0.0, 0.2, "trim_black", depth=0.006)
    # A cable from the cabin down the back leg.
    b.tube([(x1 - 0.2, fl, z1 - 0.32), (x1 - 0.2, 0.15, z1 - 0.32), (x1 + 0.3, 0.0, z1 - 0.32)], 0.012, "cable",
           sides=4, detail=False)


def site_office(b: Model):
    """A portable site office, 6 x 2.4 m, standing on timber blocks: ribbed
    walls, a door with steel steps on its +z side, two lit windows, and a
    sign over the door. Footprint x -3..3, z -1.2..1.2 (steps out to 2.0)."""
    x0, x1, z0, z1, y0, y1 = -3.0, 3.0, -1.2, 1.2, 0.15, 2.75
    for x in (-2.6, 0.0, 2.6):
        for z in (-0.9, 0.9):
            b.box(x - 0.15, x + 0.15, 0.0, y0, z - 0.12, z + 0.12, "board_dark")
    b.box(x0, x1, y0, y0 + 0.12, z0, z1, "cabin_trim", bevel=0.01)
    b.box(x0 + 0.02, x1 - 0.02, y0 + 0.12, y1 - 0.12, z0 + 0.02, z1 - 0.02, "cabin_wall")
    b.box(x0 - 0.03, x1 + 0.03, y1 - 0.12, y1, z0 - 0.03, z1 + 0.03, "cabin_trim", bevel=0.01)
    for x in (x0, x1):
        for z in (z0, z1):
            b.box(x - 0.06, x + 0.06, y0, y1, z - 0.06, z + 0.06, "cabin_trim")
    # Windows: the office rooms behind the glass (unlit by day, blinds part
    # drawn), in frames.
    for wx in (-1.6, 1.4):
        b.box(wx - 0.62, wx + 0.62, 1.05, 2.05, z1 - 0.02, z1 + 0.04, "window_frame")
        b._add({"kind": "pane", "corners": [(wx - 0.56, 1.11, z1 + 0.045), (wx + 0.56, 1.11, z1 + 0.045),
                                            (wx + 0.56, 1.99, z1 + 0.045), (wx - 0.56, 1.99, z1 + 0.045)],
                "normal": (0, 0, 1), "look": "window_site"}, False)
        b.box(wx - 0.66, wx + 0.66, 1.0, 1.05, z1, z1 + 0.09, "cabin_trim")
    # The door and its steps.
    b.box(-0.05, 0.85, y0 + 0.12, 2.25, z1 - 0.01, z1 + 0.04, "cabin_trim")
    b.box(0.68, 0.76, 1.2, 1.24, z1 + 0.04, z1 + 0.09, "steel_galv")
    for k, (yy, zz) in enumerate(((0.0, 1.95), (0.0, 1.65), (0.0, 1.35))):
        b.box(-0.2, 1.1, 0.0, 0.1 + k * 0.1, z1 + 0.05, zz, "steel_plate")
    b.box(-0.25, 1.15, 0.27, 0.3, z1 + 0.05, 1.95, "steel_plate")
    for x in (-0.25, 1.15):
        b.tube([(x, 0.3, 1.95), (x, 1.2, 1.95), (x, 1.2, z1 + 0.06), (x, 0.3, z1 + 0.06)], 0.02,
               "safety_yellow", sides=6, detail=False)
    # Sign, light, and the air-conditioner on the end wall.
    b.box(-1.4, 1.4, 2.3, 2.62, z1 + 0.02, z1 + 0.05, "sign_white")
    b.text("RANGE OFFICE", 0.0, 2.37, z1 + 0.05, 0.0, 0.19, "sign_red", depth=0.006)
    b.box(0.1, 0.7, 2.27, 2.32, z1, z1 + 0.25, "cabin_trim")
    b.box(x1 + 0.03, x1 + 0.5, 1.4, 2.1, -0.5, 0.5, "steel_white", bevel=0.02)
    b.box(x1 + 0.5, x1 + 0.51, 1.48, 2.02, -0.42, 0.42, "grate", detail=True)
    b.tube([(x1 + 0.2, 1.4, 0.3), (x1 + 0.2, 0.2, 0.3), (x1 + 0.6, 0.0, 0.4)], 0.01, "cable", sides=4)


def shipping_container(b: Model, look="range_container"):
    """A 20 ft shipping container (6.06 x 2.44 x 2.59 m), its long side along z,
    the doors on its +z end: corrugated sides, a frame of rails and corner
    posts with castings, and two doors with locking bars."""
    hx, hz, h = 1.22, 3.03, 2.59
    b.box(-hx + 0.05, hx - 0.05, 0.12, h - 0.1, -hz + 0.05, hz - 0.05, look)
    for x in (-hx, hx):
        for z in (-hz, hz):
            b.box(x - 0.1 if x > 0 else x, x if x > 0 else x + 0.1, 0.0, h, z - 0.1 if z > 0 else z,
                  z if z > 0 else z + 0.1, "container_frame")
            for y in (0.0, h - 0.12):
                b.box(x - 0.09 if x > 0 else x - 0.01, x + 0.01 if x > 0 else x + 0.09, y, y + 0.12,
                      z - 0.09 if z > 0 else z - 0.01, z + 0.01 if z > 0 else z + 0.09, "steel_dark")
    for y0_, y1_ in ((0.0, 0.14), (h - 0.12, h)):
        b.box(-hx, hx, y0_, y1_, -hz, hz, "container_frame")
    # Doors: two leaves, four locking bars with handles.
    b.box(-hx + 0.08, hx - 0.08, 0.14, h - 0.12, hz - 0.03, hz + 0.01, "container_frame")
    b.box(-0.006, 0.006, 0.16, h - 0.14, hz + 0.01, hz + 0.02, "steel_dark")
    for x in (-0.85, -0.35, 0.35, 0.85):
        b.cyl("y", 0.16, h - 0.14, (x, hz + 0.045), 0.018, "steel_galv", sides=6)
        b.box(x - 0.02, x + 0.16, 1.05, 1.1, hz + 0.03, hz + 0.08, "steel_galv")
    b.text("AMMO POINT", 0.0, 1.85, hz + 0.012, 0.0, 0.17, "steel_white", depth=0.004)


def drain_grate(b: Model, x, z, w=0.5, d=0.5, bars=7):
    """A cast drain grate set flush in the floor: a dark sump, a frame, bars."""
    b.box(x - w / 2, x + w / 2, 0.0, 0.003, z - d / 2, z + d / 2, "hole")
    for s in (-1, 1):
        b.box(x - w / 2 - 0.03, x + w / 2 + 0.03, 0.0, 0.008, z + s * d / 2 - 0.03 * (s < 0),
              z + s * d / 2 + 0.03 * (s > 0), "steel_dark")
        b.box(x + s * w / 2 - 0.03 * (s < 0), x + s * w / 2 + 0.03 * (s > 0), 0.0, 0.008, z - d / 2, z + d / 2,
              "steel_dark")
    for k in range(bars):
        bx = x - w / 2 + (k + 0.5) * w / bars
        b.box(bx - 0.012, bx + 0.012, 0.0, 0.007, z - d / 2, z + d / 2, "steel_dark")


def _floor_text(b: Model, body, size, look="paint_white"):
    b.text(body, 0.0, -size * 0.5, 0.0, 0.0, size, look, depth=0.002, detail=False)


def cable_protector(b: Model, length=6.0):
    """A rubber cable protector ramp along x: a low hump with a yellow lid."""
    for x0 in [-length / 2 + k * 0.9 for k in range(int(length / 0.9))]:
        x1 = min(x0 + 0.88, length / 2)
        b.prism([(-0.25, 0.0), (-0.1, 0.045), (0.1, 0.045), (0.25, 0.0)], x0, x1, "rubber")
        b.box(x0 + 0.02, x1 - 0.02, 0.045, 0.048, -0.07, 0.07, "cable_yellow")


# --- The Testing Area ------------------------------------------------------------------
TA = random.Random(31)
# Tint and roughness variation per 4 m slab: a few newer pours stand out.
SLAB_SHADES: dict = {}
for _i in range(16):
    for _j in range(16):
        if TA.random() < 0.07:
            SLAB_SHADES[(_i, _j)] = (1.1, 1.1, 1.08, 0.8)
        else:
            m = TA.uniform(0.8, 1.07)
            warm = TA.uniform(-0.035, 0.035)
            SLAB_SHADES[(_i, _j)] = (m * (1 + warm), m, m * (1 - warm), TA.uniform(0.9, 1.12))
# Damp and oil (x, z, radius, darkness, roughness scale) and the tall cover
# that dirt banks against.
TA_BLOTCHES = [(TA.uniform(-28, 28), TA.uniform(-28, 28), TA.uniform(2.5, 6.0), TA.uniform(-0.05, 0.1), 1.0)
               for _ in range(14)]
# Smaller, darker patches: spilt water drying out, oil drips, tyre scrub.
TA_BLOTCHES += [(TA.uniform(-29, 29), TA.uniform(-29, 29), TA.uniform(0.8, 2.2), TA.uniform(0.06, 0.17),
                 TA.uniform(0.7, 1.0)) for _ in range(22)]
TA_BLOTCHES += [
    (28.5, 2.5, 2.0, 0.16, 0.7),     # in front of the container's doors
    (24.0, 9.0, 3.0, 0.08, 0.85),    # the vehicle route
    (21.0, 26.0, 2.5, 0.1, 0.85),    # inside the gate
    (-10.0, -15.0, 1.6, 0.18, 0.6),  # damp out of the culvert, both mouths
    (-10.0, -21.0, 1.6, 0.16, 0.6),
    (-28.0, 27.0, 2.0, 0.08, 0.9),   # by the office
    (28.5, -28.5, 2.2, 0.1, 0.85),   # under the tower
]
TA_COVER = [(9.6, 10.4, 7.5, 12.5), (-17.0, -11.0, -2.4, -1.6), (-12.0, -8.0, -20.0, -16.0), (12.0, 20.0, -20.0, -12.0),
            (29.5, 31.94, -7.0, -0.94), (-31.0, -25.0, 29.2, 31.6), (-31.9, -26.0, -25.6, -24.4)]
# The firing line east of the benches: a rest per lane (x, then the lanes' z).
FIRING_X = 2.5
FIRING_POINTS = (10.0, 13.5, 17.0, 20.5, 24.0)
TA_DRAINS = [(-4.0, -12.0), (8.0, -24.0), (4.0, 16.0), (-20.0, 8.0), (24.0, -8.0), (-24.0, -20.0), (20.0, 20.0)]
# The vehicle route in from the gate (south wall, x 18..24) to the container.
TA_ROUTE = [(21.0, 31.5), (21.0, 26.0), (22.0, 18.0), (24.5, 10.0), (27.0, 4.0), (28.4, 1.0)]


def ta_floor_shade(p):
    x, _, z = p
    i, j = min(int((x + 32) // 4), 15), min(int((z + 32) // 4), 15)
    r, g, bl, a = SLAB_SHADES[(i, j)]
    m, rough = 1.0, 1.0
    # Dirt banks up along the walls and against tall cover.
    edge = min(32 - abs(x), 32 - abs(z))
    m *= 1.0 - 0.16 * max(0.0, 1.0 - edge / 2.2)
    # No blotches, drain damp or cover dirt here: the floor is one quad per
    # 4 m slab, so a patch only metres across was sampled at the slab's
    # corners and smeared across its two triangles as soft diagonal streaks
    # that read as blurred shadows. The floor's painted masks
    # (tools/range_floor_masks.py) draw those stains at 12 px a metre.
    return (r * m, g * m, bl * m, a * rough)


def _wall_panels(seed):
    """Per 4 m panel of a perimeter wall: a tint and a roughness (the panels'
    shader, range_wall.gdshader, adds the streaks, rust and strikes)."""
    rng = random.Random(seed)
    return [(rng.uniform(0.86, 1.06), rng.uniform(0.95, 1.08)) for _ in range(16)]


def _wall_quad(b: Model, axis, face, sign, t0, t1, y0, y1, shade, nu=1, nv=1):
    """A shaded grid on a perimeter wall's inner face, from t0 to t1 along it
    and y0 to y1 up."""
    f = face
    if axis == "z":
        shaded_grid(b, "range_panel", (t0, y0, f), (t1 - t0, 0.0, 0.0), (0.0, y1 - y0, 0.0), nu, nv, shade,
                    (0, 0, -sign))
    else:
        shaded_grid(b, "range_panel", (f, y0, t0), (0.0, 0.0, t1 - t0), (0.0, y1 - y0, 0.0), nu, nv, shade,
                    (-sign, 0, 0))


def testing_floor_and_walls(b: Model):
    """The range's floor slabs and the perimeter walls' inner faces, each slab
    and panel shaded on its own (map_testing_area calls this instead of plain
    boxes). Surfaces stay one quad each: finer grids cost GPU time where they
    turn to slivers in the distance. Their shaders (range_floor and
    range_wall) do the rest."""
    for i in range(16):
        for j in range(16):
            x0, z0 = -32.0 + i * 4.0, -32.0 + j * 4.0
            shaded_grid(b, "range_slab", (x0, 0.0, z0), (4.0, 0.0, 0.0), (0.0, 0.0, 4.0), 1, 1, ta_floor_shade,
                        (0, 1, 0))
    top = 5.85
    for side, (axis, sign) in enumerate((("z", -1), ("z", 1), ("x", -1), ("x", 1))):
        face = sign * 32.0
        for k, (m, rough) in enumerate(_wall_panels(40 + side)):
            t0 = -32.0 + k * 4.0
            _wall_quad(b, axis, face, sign, t0, t0 + 4.0, 0.25, top, lambda p, m=m, r=rough: (m, m, m, r))
        # The wall's body behind the face, for shadows; no inner face.
        if axis == "z":
            lo, hi = sorted((face, face + sign * 0.5))
            raw_box(b, "range_panel", -32.5, 32.5, 0.0, top, lo, hi, skip=("z+" if sign < 0 else "z-", "y-", "y+"))
        else:
            lo, hi = sorted((face, face + sign * 0.5))
            raw_box(b, "range_panel", lo, hi, 0.0, top, -32.0, 32.0, skip=("x+" if sign < 0 else "x-", "y-", "y+"))


def _chunk(c, size, detail):
    """A dressing part's mesh: small parts (`detail`) by quadrant, so each
    quarter's litter hides on its own beyond its range; what lies flat on the
    floor (slabs, joints, paint, stains, grates) in `ground`, which casts no
    shadow (it has nothing under it to shade, and the sun's shadow map would
    draw it all); everything else in a north and a south half, which keeps
    the draw calls down (each mesh draws once per material) while a view
    down the range still culls the half behind it."""
    x, y, z = c
    if detail:
        return ("n" if z < 0 else "s") + ("w" if x < 0 else "e")
    if _on_ground(c, size):
        return "ground"
    # The rest in two halves, so a view down the range draws only one.
    return "n" if z < 0 else "s"


def _on_ground(c, size):
    """Whether a part lies on the floor: its top no more than 3 cm up (floor
    slabs and boxes, joints, paint, stains, grates)."""
    return c[1] + size[1] / 2 <= 0.03


def _ground_only(c, size, detail):
    return "ground" if _on_ground(c, size) else ""


def dressing(fn):
    """Registers a set-dressing model, split into meshes by `_chunk`."""
    model(fn)
    SPLIT[fn.__name__] = _chunk
    return fn


# The range's slabs: shaders/range_floor.gdshader over the concrete_floor scan,
# with the masks painted by tools/range_floor_masks.py and Warehouse's tiling
# crack/stain and spall textures.
CUSTOM_MATERIALS["paper_target"] = """[gd_resource type="StandardMaterial3D" format=3]

[ext_resource type="Texture2D" path="res://assets/textures/range/paper_targets.png" id="1_tex"]

[resource]
resource_name = "Printed cardboard target"
albedo_texture = ExtResource("1_tex")
roughness = 0.92
texture_filter = 5
"""
CUSTOM_MATERIALS["hesco"] = """[gd_resource type="ShaderMaterial" format=3]

[ext_resource type="Shader" path="res://shaders/world_extras.gdshader" id="1_shader"]
[ext_resource type="Texture2D" path="res://assets/textures/range/hesco_albedo.jpg" id="2_albedo"]
[ext_resource type="Texture2D" path="res://assets/textures/range/hesco_normal.jpg" id="3_normal"]
[ext_resource type="Texture2D" path="res://assets/textures/range/hesco_orm.jpg" id="4_orm"]

[resource]
resource_name = "HESCO fabric and mesh"
shader = ExtResource("1_shader")
shader_parameter/albedo_tex = ExtResource("2_albedo")
shader_parameter/normal_tex = ExtResource("3_normal")
shader_parameter/orm_tex = ExtResource("4_orm")
shader_parameter/textured = true
shader_parameter/tile_size = 0.6096
shader_parameter/use_vertex_color = true
shader_parameter/metallic_scale = 1
shader_parameter/grime = 0.45
shader_parameter/grime_height = 0.5
shader_parameter/normal_strength = 1.2
shader_parameter/anti_tile = 1
shader_parameter/variation = 0.3
shader_parameter/object_space = true
"""
CUSTOM_MATERIALS["range_panel"] = """[gd_resource type="ShaderMaterial" format=3]

[ext_resource type="Shader" path="res://shaders/range_wall.gdshader" id="1"]
[ext_resource type="Texture2D" path="res://assets/textures/concrete_panels/albedo.jpg" id="2"]
[ext_resource type="Texture2D" path="res://assets/textures/concrete_panels/normal.jpg" id="3"]
[ext_resource type="Texture2D" path="res://assets/textures/warehouse/floor_masks.png" id="4"]
[ext_resource type="Texture2D" path="res://assets/textures/range/floor_layout_a.png" id="5"]
[ext_resource type="Texture2D" path="res://assets/textures/range/floor_layout_b.png" id="6"]

[resource]
resource_name = "Range wall panel"
shader = ExtResource("1")
shader_parameter/detail_albedo = ExtResource("2")
shader_parameter/detail_normal = ExtResource("3")
shader_parameter/masks = ExtResource("4")
shader_parameter/layout_a = ExtResource("5")
shader_parameter/layout_b = ExtResource("6")
"""
CUSTOM_MATERIALS["range_slab"] = """[gd_resource type="ShaderMaterial" format=3]

[ext_resource type="Shader" path="res://shaders/range_floor.gdshader" id="1"]
[ext_resource type="Texture2D" path="res://assets/textures/concrete_floor/albedo.jpg" id="2"]
[ext_resource type="Texture2D" path="res://assets/textures/concrete_floor/normal.jpg" id="3"]
[ext_resource type="Texture2D" path="res://assets/textures/warehouse/floor_masks.png" id="4"]
[ext_resource type="Texture2D" path="res://assets/textures/range/floor_layout_a.png" id="5"]
[ext_resource type="Texture2D" path="res://assets/textures/range/floor_layout_b.png" id="6"]
[ext_resource type="Texture2D" path="res://assets/textures/warehouse/floor_damage.png" id="7"]

[resource]
resource_name = "Range slab"
shader = ExtResource("1")
shader_parameter/detail_albedo = ExtResource("2")
shader_parameter/detail_normal = ExtResource("3")
shader_parameter/masks = ExtResource("4")
shader_parameter/layout_a = ExtResource("5")
shader_parameter/layout_b = ExtResource("6")
shader_parameter/damage = ExtResource("7")
"""
# The architecture: its floor goes in a mesh of its own that casts no shadow.
SPLIT["map_testing_area"] = _ground_only


@dressing
def map_testing_dressing(b: Model):
    """The Testing Area dressed as a working training range (scenes/main.tscn):
    a control tower in the north-east corner, a site office in the south-west,
    an ammunition container on the east wall, target stands and steel against
    the east wall's impact area, sandbags, pallets, a range flag, floodlight
    masts on the wall corners, a vehicle gate with tyre tracks in to the
    container, stains, drains, cable runs, brass, litter, and weeds."""
    rng = random.Random(77)
    floor = ta_floor_shade
    # Tower, office, container.
    place(b, range_tower, (28.9, 0.0, -28.65))
    place(b, site_office, (-28.4, 0.0, 30.4), PI)
    place(b, shipping_container, (30.72, 0.0, -3.97))
    # The gate: a sliding steel gate set in the south wall, its track in the
    # floor, and the tyre tracks from it to the container.
    gx0, gx1 = 18.0, 24.0
    b.box(gx0 - 0.25, gx0, 0.0, 4.2, 31.75, 32.0, "tower_leg")
    b.box(gx1, gx1 + 0.25, 0.0, 4.2, 31.75, 32.0, "tower_leg")
    b.box(gx0 - 0.25, gx1 + 0.25, 4.0, 4.2, 31.75, 32.0, "tower_leg")
    b.box(gx0, gx1, 0.05, 2.9, 31.86, 31.96, "cabin_wall")
    for k in range(7):
        xx = gx0 + 0.1 + k * (gx1 - gx0 - 0.2) / 6
        b.box(xx - 0.05, xx + 0.05, 0.05, 2.9, 31.82, 31.86, "cabin_trim")
    for y in (0.05, 1.45, 2.8):
        b.box(gx0, gx1, y, y + 0.1, 31.82, 31.86, "cabin_trim")
    b.box(gx0 - 0.3, gx1 + 0.3, 0.0, 0.006, 31.6, 31.7, "steel_dark")
    # Its tyre tracks are in the floor's masks (tools/range_floor_masks.py).
    # Impact area along the east wall: target stands, then steel.
    for k, z in enumerate((15.0, 17.6, 20.2, 22.8, 25.4)):
        place(b, target_stand, (30.4, 0.0, z), -PI / 2, seed=k, variant=(k * 3 + 1) % 4)
    # A backstop of HESCO-type bastions along the impact wall's foot, behind
    # the targets (its collision is HescoBackstop in the scene).
    hesco_run(b, 30.9, 31.96, 3.0, 27.0, tiers=1, height=1.37, faces=("x-", "z-", "z+", "y+"), seed=21)
    # The frames only: their plates are steel_plate_* models in the scene.
    for k, z in enumerate((5.0, 8.0)):
        place(b, steel_frame, (30.6, 0.0, z), -PI / 2, seed=10 + k)
    # On one panel, between two of the wall's posts.
    b.text("IMPACT AREA", 31.99, 4.3, 14.0, -PI / 2, 0.52, "sign_red", depth=0.006, detail=False)
    # The strikes on the wall behind the targets are in its shader.
    # Sandbags: a fighting position across the north-west corner, and bags
    # banked against the culvert's headwalls.
    place(b, sandbag_wall, (-28.95, 0.0, -25.0), 0.0, length=5.9, layers=4, seed=3)
    for x, z, yaw, length in ((-12.65, -15.6, 0.0, 1.2), (-7.35, -15.6, 0.0, 1.2), (-12.65, -20.4, 0.0, 1.2),
                              (-7.35, -20.4, 0.0, 1.2)):
        place(b, sandbag_wall, (x, 0.0, z), yaw, length=length, layers=2, seed=int(abs(x * z)))
    # Pallets by the container and the office, one leaning on the wall.
    place(b, pallet_stack, (28.0, 0.0, -9.0), 0.1, count=6, seed=1)
    place(b, pallet_stack, (26.6, 0.0, -9.2), -0.05, count=3, seed=2)
    place(b, pallet_stack, (-24.2, 0.0, 30.7), 0.0, count=4, seed=4)
    # A pallet stood on end, leaning on the west wall.
    for k in range(7):
        zz = 21.0 - 0.53 + k * (1.06 / 6)
        b.hull([(-31.95, 0.0, zz - 0.05), (-31.95, 0.0, zz + 0.05), (-31.66, 0.0, zz - 0.05),
                (-31.66, 0.0, zz + 0.05), (-31.98, 1.2, zz - 0.05), (-31.98, 1.2, zz + 0.05),
                (-31.93, 1.2, zz - 0.05), (-31.93, 1.2, zz + 0.05)], "pallet_wood")
    # Firing points: a sandbag rest per lane on the firing line east of the
    # benches, a rubber shooting mat behind it and the lane's number painted
    # on the slab (their collision is FiringPoint* in the scene).
    for k, z in enumerate(FIRING_POINTS):
        place(b, sandbag_wall, (FIRING_X, 0.0, z), PI / 2, length=1.4, layers=2, seed=60 + k)
        # 4 cm, so its top clears the 3 cm `ground` cut and it casts a shadow:
        # at 3 cm it went into the shadowless floor mesh and read as a decal.
        b.box(FIRING_X - 1.45, FIRING_X - 0.35, 0.0, 0.04, z - 0.9, z + 0.9, "rubber_mat", bevel=0.014)
        place(b, _floor_text, (FIRING_X - 2.0, 0.003, z), -PI / 2, -PI / 2, body=str(k + 1), size=0.55)
    # The range flag at the head of the armoury line.
    place(b, flag, (-7.0, 0.0, 7.6), 0.0, pole_h=3.4, w=0.9, h=0.55, seed=5)
    b.cyl("y", 0.0, 0.12, (-7.0, 7.6), 0.14, "range_coping", sides=10)
    # Floodlight masts on the wall corners, aimed in over the range.
    for x, z in ((-31.6, -31.6), (31.6, 31.6), (-31.6, 31.6)):
        yaw = math.atan2(-x, -z)
        place(b, floodlight_mast, (x, 6.12, z), yaw, height=4.6, heads=3)
    # A cable tray along the east wall from the tower to the targets, on
    # brackets every 2 m, clear of the wall's posts (12 cm proud).
    for z in [-26.0 + k * 2.0 for k in range(27)]:
        b.box(31.43, 32.0, 3.0, 3.03, z - 0.03, z + 0.03, "steel_galv")
        b.box(31.97, 32.0, 2.9, 3.05, z - 0.04, z + 0.04, "steel_galv", detail=True)
    b.box(31.38, 31.41, 3.03, 3.12, -26.0, 26.0, "steel_galv")
    b.box(31.38, 31.85, 3.03, 3.04, -26.0, 26.0, "steel_galv")
    for k, dy in enumerate((0.05, 0.07)):
        b.tube([(31.58 + k * 0.08, 3.03 + dy, -26.0), (31.58 + k * 0.08, 3.03 + dy, 26.0)], 0.014, "cable", sides=5)
    b.tube([(31.33, 3.08, -26.0), (31.1, 3.6, -27.5), (30.1, 4.0, -26.1)], 0.014, "cable", sides=4)
    # A cable from the office across the floor to the armoury, in a
    # protector where it crosses the walkway.
    place(b, cable_protector, (-17.0, 0.0, 27.6), 0.0, length=13.5)
    b.tube([(-25.6, 1.4, 29.18), (-25.6, 0.02, 29.18), (-24.0, 0.02, 27.6), (-23.75, 0.02, 27.6)], 0.012,
           "cable", sides=4)
    b.tube([(-10.25, 0.02, 27.6), (-8.0, 0.02, 27.4), (-7.3, 0.02, 26.0)], 0.012, "cable", sides=4)
    # Drains: grates in the floor, and scuppers through the walls' feet.
    for x, z in TA_DRAINS:
        drain_grate(b, x, z)
    for side, (axis, sign) in enumerate((("z", -1), ("z", 1), ("x", -1), ("x", 1))):
        face = sign * 31.98
        for t in [-26.0 + k * 8.0 for k in range(8)]:
            if axis == "z":
                b.box(t - 0.2, t + 0.2, 0.04, 0.2, *sorted((face, face - sign * 0.004)), "hole")
            else:
                b.box(*sorted((face, face - sign * 0.004)), 0.04, 0.2, t - 0.2, t + 0.2, "hole")
    # Stains on the slabs: oil by the container, scuffs at the ramp foot and
    # behind the low cover, rust under the barrels.
    spots = [(28.0, 1.5, 0.7, 0.35, 0.5), (29.4, 3.0, 0.45, 0.3, 0.5), (27.0, -1.0, 0.5, 0.25, 0.6),
             (16.5, -5.0, 0.8, 0.15, 0.9), (15.0, -5.4, 0.5, 0.12, 0.9), (-4.0, 6.9, 0.6, 0.12, 0.9),
             (0.0, -5.2, 0.6, 0.12, 0.9), (5.0, 2.8, 0.55, 0.12, 0.9), (-30.4, -30.7, 0.9, 0.22, 0.8),
             (30.6, 30.6, 0.7, 0.2, 0.8), (21.5, 22.0, 0.6, 0.2, 0.6), (23.0, 14.0, 0.5, 0.18, 0.6),
             (-5.5, 16.0, 0.5, 0.1, 0.9), (-5.5, 21.0, 0.6, 0.1, 0.9), (-26.0, 28.4, 0.7, 0.16, 0.7)]
    for x, z, r, dark, gloss in spots:
        # Under the floor paint (3 mm), so the two never fight.
        stain(b, "range_slab", x, 0.0015, z, r, dark, rng, gloss=gloss, base=floor)
    # Painted floor: lane numbers in front of the armoury line, a hatched
    # keep-clear box at the ramp's foot.
    for k, z in enumerate((10.7, 13.0, 15.2, 17.4, 19.6, 21.8, 24.0)):
        place(b, _floor_text, (-5.3, 0.003, z), -PI / 2, -PI / 2, body=str(k + 1), size=0.55)
    for x0, x1, z0, z1 in ((13.6, 18.4, -5.2, -5.05), (13.6, 18.4, -4.0, -3.85), (13.6, 13.75, -5.2, -3.85),
                           (18.25, 18.4, -5.2, -3.85)):
        b.box(x0, x1, 0.0, 0.003, z0, z1, "paint_yellow")
    for k in range(8):
        xa = 13.9 + k * 0.6
        b.hull([(xa, 0.0, -5.05), (xa + 0.15, 0.0, -5.05), (xa + 0.45, 0.0, -3.85), (xa + 0.3, 0.0, -3.85),
                (xa, 0.003, -5.05), (xa + 0.15, 0.003, -5.05), (xa + 0.45, 0.003, -3.85), (xa + 0.3, 0.003, -3.85)],
               "paint_yellow")
    # Signs on the walls.
    for x, y, z, yaw, plate, text, size, w in (
            (-31.98, 2.4, 14.0, PI / 2, "sign_blue", "EAR PROTECTION", 0.19, 1.9),
            (-31.98, 2.4, 18.0, PI / 2, "sign_red", "LIVE FIRE", 0.27, 1.6),
            (14.0, 2.4, -31.98, 0.0, "sign_red", "DANGER", 0.31, 1.4),
            (31.98, 2.6, 13.0, -PI / 2, "sign_red", "CEASE FIRE", 0.25, 1.6)):
        c, s = math.cos(yaw), math.sin(yaw)
        # The plate, 2 cm proud of the wall, and its text on its face.
        hx_, hy_ = w / 2, 0.24
        pts = []
        for px in (-hx_, hx_):
            for py in (-hy_, hy_):
                for pz in (0.0, 0.02):
                    pts.append((x + px * c + pz * s, y + py, z - px * s + pz * c))
        b.hull(pts, plate)
        b.text(text, x + 0.021 * s, y - size * 0.4, z + 0.021 * c, yaw, size, "sign_white", depth=0.003)
    # Brass along the armoury line, ammunition boxes, target scraps, and
    # rubbish by the office.
    for _ in range(90):
        x, z = rng.uniform(-6.6, -3.2), rng.uniform(8.0, 25.0)
        casing(b, x, 0.0, z, rng.uniform(0, 2 * PI))
    for _ in range(20):
        x, z = rng.uniform(15.0, 29.0), rng.uniform(-14.0, -5.0)
        casing(b, x, 0.0, z, rng.uniform(0, 2 * PI))
    for x, z, kind in ((-25.2, 28.6, "can"), (-26.9, 28.3, "bottle"), (-30.6, 28.2, "can"), (-22.0, 30.9, "bottle"),
                       (25.4, -24.5, "can"), (29.0, -24.2, "bottle")):
        yaw = rng.uniform(0, 2 * PI)
        dx, dz = math.cos(yaw), math.sin(yaw)
        if kind == "can":
            b.tube([(x - dx * 0.06, 0.033, z - dz * 0.06), (x + dx * 0.06, 0.03, z + dz * 0.06)], 0.033, "can_red",
                   sides=8)
        else:
            b.tube([(x - dx * 0.11, 0.035, z - dz * 0.11), (x + dx * 0.08, 0.035, z + dz * 0.08),
                    (x + dx * 0.13, 0.035, z + dz * 0.13)], 0.035, "bottle", sides=8)
    # Chips knocked off the block walls.
    for x0, x1, z0, z1 in ((9.0, 11.0, 7.0, 13.0), (-17.5, -10.5, -3.0, -1.0)):
        for _ in range(10):
            x, z = rng.uniform(x0, x1), rng.uniform(z0, z1)
            s = rng.uniform(0.03, 0.08)
            b.hull([(x + rng.uniform(-s, s), rng.uniform(0.0, s * 0.6), z + rng.uniform(-s, s)) for _ in range(7)],
                   "range_block", detail=True)
    # Weeds: along the feet of the walls, in slab joints away from the lanes,
    # round the culvert and under the tower.
    for side in range(4):
        t = -31.0
        while t < 31.0:
            t += rng.uniform(1.0, 4.5)
            off = 31.85 - rng.uniform(0.0, 0.25)
            x, z = [(t, -off), (t, off), (-off, t), (off, t)][side]
            if 17.5 < x < 24.5 and z > 30:
                continue
            for _ in range(rng.randint(1, 3)):
                weed_tuft(b, x + rng.uniform(-0.25, 0.25), z + rng.uniform(-0.1, 0.1), rng,
                          blades=rng.randint(5, 9), size=rng.uniform(0.15, 0.35))
    for _ in range(70):
        # Slab joints run every 4 m; weeds take hold where they cross.
        i, j = rng.randint(1, 15), rng.randint(1, 15)
        x, z = -32.0 + i * 4.0 + rng.uniform(-1.6, 1.6) * (rng.random() < 0.5), -32.0 + j * 4.0
        if rng.random() < 0.5:
            x, z = -32.0 + i * 4.0, -32.0 + j * 4.0 + rng.uniform(-1.6, 1.6)
        if -8.0 < x < 8.0 and z > -6.0:
            continue
        weed_tuft(b, x, z, rng, blades=rng.randint(4, 7), size=rng.uniform(0.1, 0.22))
    for x, z in ((-12.3, -15.8), (-7.7, -20.2), (-8.0, -15.7), (-12.2, -20.3), (27.0, -26.4), (30.6, -30.6),
                 (27.2, -30.8), (30.7, -26.6)):
        for _ in range(3):
            weed_tuft(b, x + rng.uniform(-0.3, 0.3), z + rng.uniform(-0.3, 0.3), rng, blades=8,
                      size=rng.uniform(0.2, 0.4))
