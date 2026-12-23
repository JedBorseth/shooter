"""Whole house fronts and houses for Saffron, put together from
tools/saffron_arch.py: `facade` (a wall skin with its openings cut and
filled), `house_front` (one designed for you from a seed), `town_house` (four
fronts, a roof, and what sits on it), and `wall_skin` (the plaster alone).
See the catalogue in tools/saffron_models.py.
"""

from __future__ import annotations

import math

import saffron_arch as A
import saffron_kit as K
from saffron_arch import DAMP, SALT, _moved, opening, shifted
from saffron_kit import PI, add, box, coarse, move, moulding, noise, ragged, rim, rng, saf, sheet, sub, vary

MATE = {"pl_ochre": "pl_terracotta", "pl_sand": "pl_blue", "pl_chalk": "pl_blue", "pl_saffron": "pl_terracotta", "pl_terracotta": "pl_rose",
        "pl_rose": "pl_terracotta", "pl_mud": "pl_ochre", "pl_blue": "pl_indigo", "pl_mint": "pl_blue", "pl_grey": "pl_mud"}


def wall_tone(w, h, r):
    """Weather for a wall w x h, as a tone per point: damp and salts at the
    foot, sun-bleached blotches, soot and rain under the roof line."""
    sx, sy = r.uniform(0, 90), r.uniform(0, 90)

    def tone(x, y):
        n1 = noise.noise((x * 0.45 + sx, y * 0.45 + sy, 0.3))
        n2 = noise.noise((x * 1.3 + sy, y * 0.8 + sx, 1.7))
        line = 0.45 + 0.35 * noise.noise((x * 0.7 + sx, 0.0, 4.0))
        if y < line:
            return (*DAMP, 0.30 + 0.15 * n2)
        if y < line + 0.45:
            return (*SALT, max(0.0, 0.30 * (1 - (y - line) / 0.45) + 0.1 * n2))
        if h - y < 0.6 and n2 > -0.1:
            return (*DAMP, 0.22 * (1 - (h - y) / 0.6))
        k = 0.34 * n1 + 0.12 * n2
        return (*SALT, k) if k > 0 else (*DAMP, -k * 0.8)
    return tone


def wall_skin_shape(b, w, h, holes, look, r, low=None, low_h=1.0, patches=2, under="brick_mud", x0=None, avoid=(), grid=0.45):
    """The plaster face of a wall at z = 0 with holes cut, a painted dado
    (`low`), and places where it has fallen off the brick."""
    x0 = -w / 2 if x0 is None else x0
    tone = wall_tone(w, h, r)
    lost = []
    tries = 0
    if coarse(b):
        patches = min(patches, 1)
    while len(lost) < patches and tries < patches * 14:
        tries += 1
        pw, ph = r.uniform(0.35, 1.5), r.uniform(0.3, 1.0)
        # Plaster goes first low down, at the corners, and under the parapet.
        cy = r.choice((r.uniform(0.4, min(1.4, h * 0.4)), h - r.uniform(0.35, 0.8), r.uniform(0.5, h - 0.4)))
        cx = x0 + (r.uniform(0.0, 0.12) if r.random() < 0.25 else r.uniform(0.1, 0.9)) * w
        clear = pw * 0.75 + 0.1
        if any(ax - aw / 2 - clear < cx < ax + aw / 2 + clear and ay - ph * 0.8 - 0.1 < cy < ay + ah + ph * 0.8 + 0.1 for ax, ay, aw, ah in avoid):
            continue
        shape = ragged(cx, cy, pw, ph, r, n=8 if coarse(b) else 14 if K.lite(b) else 22)
        shape = [(min(max(x, x0 + 0.02), x0 + w - 0.02), min(max(y, 0.03), h - 0.03)) for x, y in shape]
        if any(math.dist((cx, cy), o[1]) < 1.3 for o in lost):
            continue
        lost.append((shape, (cx, cy)))
    cuts = list(holes) + [s for s, _c in lost]
    g = grid * (4.0 if coarse(b) else 1.15 if K.lite(b) else 1.0)
    outline = [(x0, 0), (x0 + w, 0), (x0 + w, h), (x0, h)]
    if low:
        lo = [(x0, 0), (x0 + w, 0), (x0 + w, low_h), (x0, low_h)]
        hi = [(x0, low_h), (x0 + w, low_h), (x0 + w, h), (x0, h)]
        sheet(b, lo, 0.0, low, holes=cuts, grid=g, r=r, tone=tone)
        sheet(b, hi, 0.0, look, holes=cuts, grid=g, r=r, tone=tone)
    else:
        sheet(b, outline, 0.0, look, holes=cuts, grid=g, r=r, tone=tone)
    for shape, _c in lost:
        inner = [(_c[0] + (x - _c[0]) * 0.93, _c[1] + (y - _c[1]) * 0.93) for x, y in shape]
        sheet(b, [(_c[0] + (x - _c[0]) * 1.04, _c[1] + (y - _c[1]) * 1.04) for x, y in inner], -0.034, under)
        # The broken edge: plaster down to the render, then to the brick.
        n = len(shape)
        area = sum(shape[i - 1][0] * shape[i][1] - shape[i][0] * shape[i - 1][1] for i in range(n))
        verts = [(x, y, 0.0) for x, y in shape] + [(x, y, -0.012) for x, y in shape] + [(x, y, -0.034) for x, y in inner]
        for k, lk in ((0, "pl_chalk"), (1, "render_coat")):
            faces = []
            for i in range(n):
                j = (i + 1) % n
                f = (k * n + i, k * n + j, (k + 1) * n + j, (k + 1) * n + i)
                faces.append(f if area > 0 else tuple(reversed(f)))
            add(b, lk, verts, faces)


@saf(dust=0.3, dirt=0.35, reach=0.5)
def wall_skin(b, w=6.0, h=3.4, holes=(), look="pl_ochre", low=None, low_h=1.0, patches=3, under="brick_mud", depth=0.05, seed=0):
    """Weathered plaster for a plain wall: `holes` is [[x, y, w, h], ...] (x
    the centre, y the bottom) left open. Returns `depth` deep round the edge,
    so stand it that far off the wall it covers."""
    r = rng("skin", seed)
    rects = [[(x - a / 2, y), (x + a / 2, y), (x + a / 2, y + c), (x - a / 2, y + c)] for x, y, a, c in holes]
    wall_skin_shape(b, w, h, rects, look, r, low, low_h, patches, under, avoid=[tuple(o) for o in holes])
    rim(b, [(-w / 2, 0), (w / 2, 0), (w / 2, h), (-w / 2, h)], -depth, 0, look)
    for o in rects:
        rim(b, o, -depth, 0, look, inward=True, skip_floor=0.0)


FILL = {"window": A.window, "door": A.door, "roll": A.roll_shutter, "shop": A.shopfront, "arch": A.arch}


@saf(dust=0.35, dirt=0.5, reach=0.5)
def facade(b, w=8.0, h=7.0, openings=(), look="pl_ochre", low=None, low_h=1.1, depth=0.3, patches=3, under="brick_mud", course=(), cap="cornice",
           parapet=None, vigas=None, corners="plain", stones="plain", seed=0):
    """A house front `w` x `h`, its street face at z = 0 and `depth` thick:
    keep the solid wall behind it at z <= -depth and collide at z = 0.
    `openings`: [{"type": window|door|roll|shop|arch|hole, "x": centre, "y":
    bottom, "w", "h", ...that model's own parameters}]; `hole` is left open,
    its reveal only. `course`: heights of string courses. `cap`: cornice,
    cavetto, string, or None. `parapet`: a `parapet` kind on top. `vigas`: a
    height for a row of beam ends. `corners`: plain, chipped, or quoins.
    `stones`: what its quoins and surrounds are cut from (plain, pale, mixed,
    ablaq, brick)."""
    r = rng("facade", seed)
    holes, avoid = [], []
    for i, o in enumerate(openings):
        kind = o.get("kind", "flat")
        top = o.get("top", o["h"] + 0.12) if o["type"] == "arch" else o["h"]
        shape = opening("flat" if o["type"] == "arch" else kind, o["w"], top if o["type"] == "arch" else o["h"], 10 if coarse(b) else 18 if o["type"] == "door" else 14)
        holes.append(shifted(shape, o["x"], o["y"]))
        avoid.append((o["x"], o["y"], o["w"] + 0.6, o["h"] + 0.3))
    avoid += [(0, y - 0.1, w, 0.3) for y in course]
    wall_skin_shape(b, w, h, holes, look, r, low, low_h, patches, under, avoid=avoid)
    # Ends and top, so the skin has a wall's thickness.
    hw = w / 2
    for s in (-1, 1):
        q = [(s * hw, 0, -depth), (s * hw, 0, 0), (s * hw, h, 0), (s * hw, h, -depth)]
        add(b, look, q, [(0, 1, 2, 3) if s < 0 else (3, 2, 1, 0)])
    add(b, look, [(-hw, h, 0), (hw, h, 0), (hw, h, -depth), (-hw, h, -depth)], [(0, 1, 2, 3)])
    for i, o in enumerate(openings):
        params = {k: v for k, v in o.items() if k not in ("type", "x", "y")}
        params.setdefault("seed", seed * 31 + i)
        params.setdefault("look", look)
        if o["type"] in ("window", "door", "roll"):
            params.setdefault("stones", stones)
        m = move(o["x"], o["y"], 0)
        if o["type"] == "hole":
            rim(b, holes[i], -depth, 0, look, inward=True, skip_floor=0.0 if o["y"] < 0.01 else None)
            continue
        sub(b, FILL[o["type"]], m, **{**params, "depth": params.get("depth", depth)})
    for y in course:
        moulding(b, w + 0.02, A.PROFILES["string"], "stone_pale", m=move(0, y, 0), r=r, chip=0.03)
        for _ in range(max(1, int(w / 3))):
            K.streak(b, r.uniform(-0.45, 0.45) * w, y, r.uniform(0.3, 0.9), r.uniform(0.5, 1.4), r, strength=0.28)
    if vigas:
        sub(b, A.vigas, move(0, vigas, 0), length=w * 0.94, seed=seed)
    if cap:
        sub(b, A.cornice, move(0, h - 0.30, 0), length=w + 0.04, profile=cap, dentils=cap == "cornice" and seed % 2 == 0, seed=seed)
    if parapet:
        sub(b, A.parapet, move(0, h, 0.0), length=w, kind=parapet, look=look, h=0.8, t=depth * 0.8, seed=seed)
    if corners != "plain":
        for s in (-1, 1):
            m = move(s * hw, 0, 0, yaw=0 if s > 0 else -PI / 2)
            sub(b, A.corner_strip, m, h=h - 0.35, look=look, stones=stones if corners == "quoins" else None, seed=seed + s)


def design(w, floors, r, ground="mixed", storey=3.3, trade=None):
    """Openings for a house front: a door or shop below, windows in bays
    above, a balcony now and then. Returns (openings, extras)."""
    openings, extras = [], []
    timber = r.choice(A.TIMBERS[:6])
    # Keep the corners clear for quoins.
    w -= 0.5
    bays = max(1, round(w / 2.6))
    pitch = w / bays
    arched = r.random() < 0.45
    shape = r.choice(("horseshoe_pointed", "pointed", "round")) if arched else "flat"
    # Ground floor.
    door_bay = r.randrange(bays)
    for i in range(bays):
        x = -w / 2 + pitch * (i + 0.5)
        wide = pitch - 0.7
        if i == door_bay:
            openings.append({"type": "door", "x": x, "y": 0.0, "w": min(1.5, wide), "h": 2.5 if arched else 2.3, "kind": shape, "style": r.choice(("panel", "plank", "studded")),
                             "state": "closed", "color": timber, "surround": r.choice(("stone", "stone", "timber", "tile"))})
        elif ground == "shops" or (ground == "mixed" and r.random() < 0.55 and wide > 1.6):
            openings.append({"type": "roll", "x": x, "y": 0.0, "w": min(2.6, wide + 0.2), "h": 2.6, "state": r.choice(("closed", "closed", "bent")),
                             "color": r.choice(("st_shutter", "st_shutter_blue", "st_shutter_green", "st_shutter_red"))})
        else:
            openings.append({"type": "window", "x": x, "y": 1.15, "w": 0.85, "h": 1.15, "style": "board", "state": "closed", "color": timber, "grille": r.choice((None, "bars", "lattice"))})
    # Upper floors.
    for f in range(1, floors):
        y = storey * f
        special = r.randrange(bays) if r.random() < 0.75 else -1
        kind = r.choice(("mash", "balcony"))
        for i in range(bays):
            x = -w / 2 + pitch * (i + 0.5)
            if i == special and kind == "mash" and pitch > 2.0:
                extras.append(("mashrabiya", x, y + 0.15, {"w": min(2.2, pitch - 0.35), "h": 2.5, "d": 0.75, "color": r.choice(("tb_walnut", "tb_dark", timber)), "seed": r.randrange(999)}))
                continue
            if i == special and kind == "balcony":
                openings.append({"type": "window", "x": x, "y": y + 0.12, "w": 1.05, "h": 2.15, "kind": shape, "state": r.choice(("open", "ajar")), "color": timber, "sill": False, "surround": r.choice(("stone", "band"))})
                extras.append(("iron_balcony", x, y + 0.12, {"w": min(2.1, pitch - 0.2), "seed": r.randrange(999)}))
                continue
            openings.append({"type": "window", "x": x, "y": y + 0.95, "w": 0.95, "h": 1.45, "kind": shape, "style": r.choice(("louvre", "louvre", "panel")),
                             "state": r.choices(("ajar", "closed", "open", "broken"), (4, 3, 2, 1))[0], "color": timber, "surround": "stone" if arched else r.choice(("stone", "band", "timber")),
                             "hood": (not arched) and r.random() < 0.2})
    return openings, extras


@saf(dust=0.35, dirt=0.5, reach=0.5)
def house_front(b, w=8.0, floors=2, ground="mixed", look=None, storey=3.3, depth=0.3, seed=0):
    """A house front designed from its seed: a door and shop shutters or
    barred windows below, shuttered windows, balconies and oriels above, a
    painted dado, courses, and a roof line. Nothing in it opens: for the walls
    of blocks nobody enters. Height is `floors` x `storey` + 0.4, plus the
    parapet."""
    b.lite = True
    r = rng("front", seed)
    look = look or r.choice(A.PLASTERS)
    openings, extras = design(w, floors, r, ground, storey)
    h = floors * storey + 0.4
    low = MATE.get(look) if r.random() < 0.55 else None
    facade.raw(b, w=w, h=h, openings=openings, look=look, low=low, low_h=r.choice((0.95, 1.1, 1.3)), depth=depth, patches=max(2, int(w * floors / 6)),
               under=r.choice(("brick_mud", "brick_mud", "fieldstone")), course=[storey * f - 0.05 for f in range(1, floors)] if r.random() < 0.7 else [],
               cap=r.choice(("cornice", "cavetto", "string")), parapet=r.choice(("step", "plain", "pierced", "plain", "wave")), vigas=h - 0.75 if r.random() < 0.3 else None,
               corners=r.choice(("plain", "chipped", "quoins", "plain")),
               stones=r.choice(("plain", "pale", "mixed", "plain", "ablaq", "brick")), seed=seed)
    for name, x, y, params in extras:
        sub(b, getattr(A, name), move(x, y, 0), **params)


@saf(dust=0.35, dirt=0.5, reach=0.5)
def town_house(b, w=8.0, d=7.0, floors=2, sides="se", ground="mixed", look=None, storey=3.3, roof=True, seed=0):
    """A whole house nobody enters, centred on its footprint: a front on each
    of `sides` (n is -z, s is +z, e is +x, w is -x), plain walls elsewhere, an
    earth roof behind a parapet, and a stair hut. Collide as a box w x d."""
    b.lite = True
    r = rng("house", seed)
    look = look or r.choice(A.PLASTERS)
    h = floors * storey + 0.4
    t = 0.3
    for i, (side, width, m) in enumerate((("s", w, move(0, 0, d / 2)), ("n", w, move(0, 0, -d / 2, yaw=PI)), ("e", d, move(w / 2, 0, 0, yaw=PI / 2)), ("w", d, move(-w / 2, 0, 0, yaw=-PI / 2)))):
        if side in sides:
            house_front.raw(_moved(b, m), w=width, floors=floors, ground=ground, look=look, storey=storey, depth=t, seed=seed * 7 + i)
        else:
            # A side nobody faces: plain, but for small barred windows high up.
            side_b = _moved(b, m)
            slots = [(r.uniform(-0.38, 0.38) * width, storey * f + r.uniform(1.3, 1.7), 0.6, 0.75) for f in range(floors) if r.random() < 0.8]
            wall_skin_shape(side_b, width, h, [[(x - a / 2, y), (x + a / 2, y), (x + a / 2, y + c), (x - a / 2, y + c)] for x, y, a, c in slots], look, r, patches=2, avoid=slots)
            for k, (x, y, a, c) in enumerate(slots):
                sub(side_b, A.window, move(x, y, 0), w=a, h=c, depth=0.22, state="none", grille="bars", surround="timber", look=look, seed=seed * 5 + k)
            A.parapet.raw(_moved(b, m @ move(0, h, 0)), length=width, kind="plain", look=look, h=0.6, t=0.22, seed=seed)
    if roof:
        add(b, "roof_earth", [(-w / 2 + 0.1, h + 0.02, -d / 2 + 0.1), (-w / 2 + 0.1, h + 0.02, d / 2 - 0.1), (w / 2 - 0.1, h + 0.02, d / 2 - 0.1), (w / 2 - 0.1, h + 0.02, -d / 2 + 0.1)], [(0, 1, 2, 3)])
        if w > 5 and d > 5:
            hx, hz = r.uniform(-0.2, 0.2) * w, r.uniform(-0.2, 0.2) * d
            box(b, hx - 1.1, hx + 1.1, h, h + 2.3, hz - 1.3, hz + 1.3, look, r=r, skip="d")
            box(b, hx - 1.2, hx + 1.2, h + 2.3, h + 2.42, hz - 1.4, hz + 1.4, "stone_pale", 0.02, r=r, wear=0.4)
            A.door_leaf(b, 0.8, 1.9, "plank", "tb_grey", r, move(hx - 0.4, h + 0.05, hz + 1.36))
