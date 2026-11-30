"""Runs inside Blender (from tools/blender_characters.py). The zombies' modelled
gore, Black Ops style: an open wound in the chest with the ribs showing, a
torn-off lower jaw, and a forearm gone at the elbow.

Each is a pair of part groups on the one body mesh, so a zombie wears one or
the other with no extra draw call: the intact piece (the cloth and skin cut
out of the body where the wound goes, the lower jaw, the forearm) and the
gore that replaces it (the cavity, the stump). The game hides one of each
pair per zombie (`hidden_parts` in rust/game/src/character/palette.rs and
shaders/character.gdshader).

The gore is modelled geometry with depth, coloured per vertex (`gore_col`,
`gore_rough`) and baked into the atlas like everything else (`gore` in
tools/build_character_assets.py's MATERIALS): raw muscle at a torn edge going
dark and wet toward the inside, bone ivory and blood-stained, teeth yellowed.
"""

from __future__ import annotations

import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.kdtree import KDTree

import blender_gear as gear

# Part groups (palette.rs keeps the same numbers). Groups 1-4 are the
# soldiers' face coverings.
RIBS_OPEN, RIBS_CLOSED, JAW_ON, JAW_OFF, ARM_ON, ARM_OFF = 5, 6, 7, 8, 9, 10
# The jaw's second tear (its intact piece is JAW_ON's), a shoulder bitten
# open to the collarbone, and a scalp torn off the skull.
JAW_HANGING, SHOULDER_ON, SHOULDER_OFF, SCALP_ON, SCALP_OFF = 11, 12, 13, 14, 15

# Linear albedo.
MUSCLE = np.array([0.2, 0.025, 0.02])
DEEP = np.array([0.02, 0.003, 0.003])
DRIED = np.array([0.06, 0.012, 0.008])
BONE = np.array([0.45, 0.38, 0.27])
TOOTH = np.array([0.36, 0.3, 0.18])
TONGUE = np.array([0.11, 0.03, 0.035])
GUT = np.array([0.24, 0.07, 0.06])


def log(*args):
    print("[gore]", *args, flush=True)


def colour(obj, cols: np.ndarray, rough: np.ndarray):
    """Per-vertex albedo and roughness for the bake (`gore` material)."""
    me = obj.data
    for name, values in (("gore_col", cols), ("gore_rough", np.repeat(rough[:, None], 3, axis=1))):
        attr = me.color_attributes.get(name) or me.color_attributes.new(name, "FLOAT_COLOR", "POINT")
        rgba = np.ones((len(values), 4), np.float32)
        rgba[:, :3] = values
        attr.data.foreach_set("color", rgba.ravel())


def gore_object(name, verts, faces, group, rigid=None) -> bpy.types.Object:
    obj = gear.new_object(name, verts, faces, "skin", "gore", group=group)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(obj.data)
    bm.free()
    for p in obj.data.polygons:
        p.use_smooth = True
    if rigid:
        obj["rigid"] = rigid
    return obj


def world(obj) -> np.ndarray:
    co = np.zeros(len(obj.data.vertices) * 3)
    obj.data.vertices.foreach_get("co", co)
    return co.reshape(-1, 3) @ np.array(obj.matrix_world.to_3x3()).T + np.array(obj.matrix_world.translation)


def cut(objs, pick, group: int, name: str) -> list:
    """Moves the faces `pick(obj, centres)` selects out of each object into a
    copy of its own in `group`: the intact piece a zombie with this gore does
    not draw."""
    out = []
    for o in objs:
        me = o.data
        if not me.polygons:
            continue
        centres = np.array([tuple(o.matrix_world @ p.center) for p in me.polygons])
        sel = pick(o, centres)
        if not sel.any():
            continue
        piece = gear.split_by_faces(o, sel, f"{o.name}.{name}")
        piece["group"] = group
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if sel[f.index]], context="FACES")
        bm.to_mesh(me)
        bm.free()
        out.append(piece)
        log(f"{o.name}: {int(sel.sum())} faces -> group {group} ({name})")
    return out


def tube_points(points, radii, sides=8, cap=True):
    """A closed tube along `points` (Vectors) with a radius per point."""
    verts, faces = [], []
    n = len(points)
    for i, p in enumerate(points):
        d = (points[min(i + 1, n - 1)] - points[max(i - 1, 0)]).normalized()
        ref = Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((1, 0, 0))
        u = d.cross(ref).normalized()
        v = d.cross(u)
        for k in range(sides):
            a = k * math.tau / sides
            verts.append(p + (u * math.cos(a) + v * math.sin(a)) * radii[i])
    for i in range(n - 1):
        for k in range(sides):
            a, b = i * sides + k, i * sides + (k + 1) % sides
            faces.append((a, b, b + sides, a + sides))
    if cap:
        verts.append(points[0])
        verts.append(points[-1])
        s, e = len(verts) - 2, len(verts) - 1
        for k in range(sides):
            faces.append((s, (k + 1) % sides, k))
            last = (n - 1) * sides
            faces.append((e, last + k, last + (k + 1) % sides))
    return verts, faces


# --- Chest wound ------------------------------------------------------------------


class Wound:
    """An open wound through the clothes and skin of `body_parts`: the cloth
    and skin torn away over a hollow (the intact piece goes to group
    `intact`), its edge sunk from the cut's own boundary so the torn cloth
    turns straight into raw flesh. Found by casting from `origin` along
    `direction` onto the body; `radius` is how far the ragged edge runs from
    the centre, `depth` how deep the hollow sinks, `floor` what shows at its
    bottom (DEEP muscle going black, or BONE for a scalp torn off the
    skull)."""

    def __init__(self, name, body_parts, rng, origin, direction, up, radius, depth, intact, gore, floor=None,
                 rigid=None, wet=0.15, lift=0.2, reach=2.0, segs=28, rings=5):
        self.probe = gear.Body(body_parts)
        self.rng = rng
        self.lift = lift
        # Only what is within `reach`: a cast through a gap in the clothes
        # (the body is removed under them) must not land on a leg.
        self.hit = self.probe.surface(origin, direction, fallback=origin + direction.normalized() * reach * 0.5,
                                      distance=reach)
        n = -direction.normalized()
        up = (up - n * up.dot(n)).normalized()
        self.n, self.v = n, up
        self.u = up.cross(n).normalized()
        u, v = self.u, self.v
        hit = self.hit
        jag = 1.0 + 0.22 * np.sin(np.linspace(0, math.tau, 25)[:-1] * 3 + rng.uniform(0, 6)) \
            + 0.12 * rng.standard_normal(24)

        def edge(theta):
            k = (theta % math.tau) / math.tau * 24
            i = int(k) % 24
            t = k - int(k)
            return radius * (jag[i] * (1 - t) + jag[(i + 1) % 24] * t)

        # The patch: cloth and skin with any corner inside the ragged edge
        # (the hollow reaches past the cut on every side).
        def pick(o, centres):
            co = world(o)
            d = co - np.array(hit)
            du, dv = d @ np.array(u), d @ np.array(v)
            dn = d @ np.array(n)
            theta = np.arctan2(dv, du)
            reach = np.array([edge(t) for t in theta])
            inside = (np.hypot(du, dv) < reach) & (np.abs(dn) < 0.06)
            return np.array([inside[list(f.vertices)].any() for f in o.data.polygons])

        self.patch = cut(body_parts, pick, intact, f"{name}_patch")
        hu, hv = np.array(u), np.array(v)
        pts = []
        for o in body_parts:
            bm = bmesh.new()
            bm.from_mesh(o.data)
            mw = o.matrix_world
            for e in bm.edges:
                if not e.is_boundary:
                    continue
                for vert in e.verts:
                    q = np.array(mw @ vert.co)
                    d = q - np.array(hit)
                    if np.hypot(d @ hu, d @ hv) < radius * 2.2 and abs(d @ np.array(n)) < 0.06:
                        pts.append(q)
            bm.free()
        pts = np.unique(np.round(np.array(pts), 5), axis=0) if pts else np.zeros((0, 3))
        segs = self.segs = segs
        edge_at = []
        if len(pts) >= 8:
            d = pts - np.array(hit)
            ang = np.arctan2(d @ hv, d @ hu)
            rad = np.hypot(d @ hu, d @ hv)
            for sidx in range(segs):
                th = -math.pi + sidx * math.tau / segs
                diff = np.abs((ang - th + math.pi) % math.tau - math.pi)
                near = diff < math.tau / segs * 1.5
                edge_at.append(float(rad[near].max()) if near.any() else edge(th))
        else:
            edge_at = [edge(-math.pi + sidx * math.tau / segs) for sidx in range(segs)]
        self.edge_at = edge_at
        self.reach = float(np.median(edge_at))
        verts, cols, rough = [], [], []
        for r in range(rings + 1):
            t = 1.0 - r / rings
            for sidx in range(segs):
                th = -math.pi + sidx * math.tau / segs
                # From just past the cloth's cut edge, under it, down to the
                # middle; a little uneven.
                rho = edge_at[sidx] * (1.08 * t + 0.03) * (1.0 + 0.06 * rng.standard_normal() * (0 < r < rings))
                dd = 0.003 + depth * (1 - t ** 1.4) + 0.003 * rng.standard_normal() * min(depth / 0.05, 1.0)
                verts.append(self.on_surface(math.cos(th) * rho, math.sin(th) * rho, dd))
                k = float(np.clip((1 - t) * 1.3, 0, 1))
                edge_k = 1.0 if r == 0 else 0.0
                inner = MUSCLE * (1 - k) + (DEEP if floor is None else floor) * k
                cols.append(DRIED * edge_k + inner * (1 - edge_k))
                # Fresh and wet inside (blood catching the light), crusted at
                # the torn edge.
                rough.append(0.55 if r == 0 else wet + 0.1 * (1 - k))
        faces = gear.grid_faces(rings + 1, segs, closed=True)
        self.hollow = gore_object(f"{name}_hollow", verts, faces, gore, rigid=rigid)
        colour(self.hollow, np.array(cols), np.array(rough))
        self.gore = gore
        self.rigid = rigid
        self.lift = lift
        self.name = name

    def on_surface(self, du, dv, inset):
        # Cast back onto the body from in front of it.
        o = self.hit + self.u * du + self.v * dv + self.n * self.lift
        p = self.probe.surface(o, -self.n, fallback=self.hit + self.u * du + self.v * dv, distance=self.lift + 0.06)
        return p - self.n * inset

    def inside(self, pu, pv, margin=1.02) -> bool:
        th = math.atan2(pv, pu)
        sidx = int(round((th + math.pi) / math.tau * self.segs)) % self.segs
        return math.hypot(pu, pv) <= self.edge_at[sidx] * margin

    def bar(self, name, dv, slope, depth, radius, span=1.05):
        """A bone across the hollow (a rib, the collarbone), only where the
        hole is: each end stops under the cloth's edge."""
        pts = []
        for du in np.linspace(-span, span, 9):
            pu, pv = du * self.reach, (dv - slope * du) * self.reach
            if not self.inside(pu, pv):
                continue
            pts.append(self.on_surface(pu, pv, depth + 0.008 * (1 - du * du)))
        if len(pts) < 3:
            return None
        rv, rf = tube_points(pts, [radius] * len(pts), 5)
        bone = gore_object(f"{self.name}_{name}", rv, rf, self.gore, rigid=self.rigid)
        stain = np.clip(self.rng.uniform(0.2, 0.9, len(rv)), 0, 1)
        colour(bone, BONE * (1 - stain[:, None] * 0.8) + DRIED * stain[:, None] * 0.8, np.full(len(rv), 0.35))
        return bone


def ribs_wound(spec, body_parts, rng) -> list:
    """An open wound in the chest: a hollow of raw muscle going black
    inside, three ribs across it. `spec`: [x, z, radius] on the front."""
    x, z, radius = spec
    w = Wound("wound", body_parts, rng, Vector((x, -1.0, z)), Vector((0, 1, 0)), Vector((0, 0, 1)), radius, 0.05,
              RIBS_CLOSED, RIBS_OPEN)
    pieces = [w.hollow]
    for k, dv in enumerate((-0.5, 0.05, 0.6)):
        rib = w.bar(f"rib{k}", dv, 0.15, 0.014, 0.0055)
        if rib is not None:
            pieces.append(rib)
    return w.patch + pieces


def gut_wound(spec, body_parts, rng) -> list:
    """The belly torn open (the chest pair's other wound, on some bodies):
    a dark hollow with loops of gut bulging out of it, one sagging out over
    the lip. `spec`: [x, z, radius] on the front."""
    x, z, radius = spec
    w = Wound("gut", body_parts, rng, Vector((x, -1.0, z)), Vector((0, 1, 0)), Vector((0, 0, 1)), radius, 0.045,
              RIBS_CLOSED, RIBS_OPEN, segs=22, rings=4)
    pieces = [w.hollow]
    # Coils: bent tubes, each lying a little proud of the hollow's floor.
    for k in range(4):
        a0 = rng.uniform(0, math.tau)
        turn = rng.uniform(1.6, 2.6) * (1 if rng.random() < 0.5 else -1)
        rr = w.reach * rng.uniform(0.25, 0.55)
        cu, cv = rng.uniform(-0.35, 0.35) * w.reach, rng.uniform(-0.3, 0.3) * w.reach
        pts = []
        for t in np.linspace(0, 1, 9):
            a = a0 + turn * t
            pu, pv = cu + math.cos(a) * rr, cv + math.sin(a) * rr * 0.7
            if not w.inside(pu, pv, 0.95):
                continue
            pts.append(w.on_surface(pu, pv, 0.02 - 0.012 * math.sin(t * math.pi)))
        if len(pts) < 3:
            continue
        rv, rf = tube_points(pts, [0.011 + 0.002 * rng.standard_normal()] * len(pts), 5)
        coil = gore_object(f"gut_coil{k}", rv, rf, RIBS_OPEN)
        shade = rng.uniform(0.0, 1.0, len(rv))
        colour(coil, GUT * (1 - 0.35 * shade[:, None]) + DRIED * 0.35 * shade[:, None], np.full(len(rv), 0.14))
        pieces.append(coil)
    # A loop hanging out over the bottom lip, down the front.
    lip = w.on_surface(rng.uniform(-0.3, 0.3) * w.reach, -w.reach * 0.75, 0.01)
    pts = [w.on_surface(0.0, -w.reach * 0.2, 0.02), lip - w.n * 0.0 + w.n * 0.015,
           lip + w.n * 0.03 - Vector((0, 0, 0.04)), lip + w.n * 0.025 - Vector((0, 0, 0.08)),
           lip + w.n * 0.01 - Vector((0, 0, 0.1))]
    rv, rf = tube_points(pts, [0.011, 0.012, 0.012, 0.011, 0.009], 5)
    loop = gore_object("gut_loop", rv, rf, RIBS_OPEN)
    colour(loop, np.tile(GUT, (len(rv), 1)) * 0.9, np.full(len(rv), 0.14))
    pieces.append(loop)
    return w.patch + pieces


def shoulder_wound(side: str, body_parts, frames, rng) -> list:
    """The top of a shoulder bitten away: cloth and skin gone between the
    neck and the shoulder joint, torn muscle with the collarbone across
    it."""
    sign = 1.0 if side == "L" else -1.0
    joint = frames[f"DEF-upper_arm.{side}"][0]
    # Cast straight down onto the top of the shoulder, out where the cloth
    # covers it (the trapezius is nearly level there; a slanted cast missed
    # its back and left the hollow's far side floating as a flat sheet, and
    # nearer the neck a cast fell through the cut collar onto the thigh).
    centre = Vector((joint.x * 0.8, joint.y - 0.015, joint.z + 0.1))
    direction = Vector((0.0, 0.0, -1.0))
    w = Wound(f"shoulder_{side}", body_parts, rng, centre, direction, Vector((0, -1, 0)), 0.042,
              0.03, SHOULDER_ON, SHOULDER_OFF, lift=0.06, reach=0.2, segs=20, rings=4)
    pieces = [w.hollow]
    # The collarbone runs out across the hole toward the shoulder (along u,
    # which points across the body).
    bone = w.bar("clavicle", -0.15, 0.1 * sign, 0.01, 0.0065, span=1.2)
    if bone is not None:
        pieces.append(bone)
    # Torn strips of muscle hanging off the hole's front lip.
    for i in range(3):
        a = w.on_surface(rng.uniform(-0.6, 0.6) * w.reach, -w.reach * 0.9, 0.004)
        length = rng.uniform(0.025, 0.05)
        wd = rng.uniform(0.006, 0.01)
        sdir = w.u
        tip = a - Vector((0, 0, length)) - w.v * 0.005
        verts = [a - sdir * wd, a + sdir * wd, tip + sdir * wd * 0.3, tip - sdir * wd * 0.3]
        strip = gore_object(f"shoulder_strip{i}_{side}", verts, [(0, 1, 2, 3)], SHOULDER_OFF)
        colour(strip, np.array([MUSCLE, MUSCLE, DRIED, DRIED]), np.array([0.2, 0.2, 0.45, 0.45]))
        pieces.append(strip)
    return w.patch + pieces


def scalp_wound(spec, human, eye_z: float, rng) -> list:
    """A flap of scalp torn off the skull: the skin cut out (where the hair
    is already torn out or bald), a shallow wound with bare, blood-streaked
    skull at its floor. `spec`: [x, y, z, radius], the centre as the hair's
    `torn` clumps place it (x across, y behind the head's middle, z above
    the eyes)."""
    x, y, z, radius = spec
    co = world(human)
    top = co[co[:, 2] > eye_z + 0.02]
    mid_y = float((top[:, 1].min() + top[:, 1].max()) / 2)
    head = Vector((0.0, mid_y, eye_z + 0.04))
    centre = Vector((x, mid_y + y, eye_z + z))
    out = (centre - head).normalized()
    w = Wound("scalp", [human], rng, centre + out * 0.5, -out, Vector((0, 0, 1)) if abs(out.z) < 0.8 else Vector((0, -1, 0)),
              radius, 0.006, SCALP_ON, SCALP_OFF, floor=BONE, rigid="DEF-head", wet=0.2, segs=18, rings=3)
    # Cracks through the bone and blood run into them: dark streaks.
    co = world(w.hollow)
    cols = np.zeros((len(co), 4), np.float32)
    w.hollow.data.color_attributes["gore_col"].data.foreach_get("color", cols.ravel())
    d = co - np.array(w.hit)
    crack = np.abs(np.sin((d @ np.array(w.u)) * 260 + np.sin((d @ np.array(w.v)) * 180) * 2.0)) < 0.18
    base = cols[:, :3]
    base[crack] = base[crack] * 0.25 + DRIED * 0.75
    colour(w.hollow, base, np.where(crack, 0.25, 0.4))
    return w.patch + [w.hollow]


# --- Missing forearm --------------------------------------------------------------


def arm_off(side: str, parts, frames, rng) -> list:
    """The forearm torn off below the elbow: the skin and sleeve of the
    forearm and hand cut away (the intact piece), and a stump of torn muscle
    with the two forearm bones sticking out of it, splintered."""
    bones = (f"DEF-forearm.{side}", f"DEF-hand.{side}")
    elbow = frames[f"DEF-forearm.{side}"][0]
    wrist = frames[f"DEF-hand.{side}"][0]
    axis = (wrist - elbow).normalized()
    start = elbow + axis * 0.06

    def pick(o, centres):
        rel = centres - np.array(start)
        along = rel @ np.array(axis)
        # Below the cut, close to the forearm's line (the hand's fingers too).
        off = rel - along[:, None] * np.array(axis)
        return (along > 0) & (np.linalg.norm(off, axis=1) < 0.16)

    def weights_pick(o, centres):
        names = [g.name for g in o.vertex_groups]
        cols = [i for i, nm in enumerate(names) if nm.startswith(bones) or (nm.endswith(f".{side}") and nm.startswith(("DEF-f_", "DEF-thumb")))]
        if not cols:
            return np.zeros(len(centres), bool)
        w = np.zeros(len(o.data.vertices))
        for vtx in o.data.vertices:
            for g in vtx.groups:
                if g.group in cols:
                    w[vtx.index] += g.weight
        face_w = np.array([w[list(p.vertices)].mean() for p in o.data.polygons])
        return (face_w > 0.5) & pick(o, centres)

    intact = cut(parts, weights_pick, ARM_ON, f"forearm_{side}")
    # The stump: torn muscle from just above the cut, ragged at its end.
    near = []
    for o in parts:
        p = world(o)
        rel = p - np.array(start)
        along = rel @ np.array(axis)
        ring = np.abs(along) < 0.02
        if ring.any():
            off = rel[ring] - along[ring, None] * np.array(axis)
            near.append(np.linalg.norm(off, axis=1))
    radius = float(np.median(np.concatenate(near))) * 0.85 if near else 0.035
    pts = [start - axis * 0.02, start + axis * 0.015, start + axis * 0.03]
    sv, sf = tube_points(pts, [radius, radius * 0.92, radius * 0.7], 10)
    # Ragged end: jitter the last ring.
    for k in range(10):
        sv[20 + k] = sv[20 + k] + axis * (0.012 * rng.standard_normal())
    stump = gore_object(f"stump_{side}", sv, sf, ARM_OFF, rigid=f"DEF-forearm.{side}")
    t = np.array([((Vector(p) - start).dot(axis)) for p in sv])
    k = np.clip((t + 0.02) / 0.05, 0, 1)
    colour(stump, DRIED * (1 - k[:, None]) + MUSCLE * k[:, None], 0.5 - 0.2 * k)
    out = [stump]
    # The radius and ulna, side by side, ends splintered.
    side_dir = axis.cross(Vector((0, 0, 1))).normalized()
    for b, (off, r, length) in enumerate(((0.008, 0.0065, 0.07), (-0.009, 0.0055, 0.055))):
        a = start + side_dir * off
        tip = a + axis * length + side_dir * (0.004 * rng.standard_normal())
        pts = [a + (tip - a) * f for f in (0.0, 0.5, 0.9, 1.0)]
        bv, bf = tube_points(pts, [r, r * 0.95, r * 0.8, r * 0.3], 5)
        bone = gore_object(f"stump_bone{b}_{side}", bv, bf, ARM_OFF, rigid=f"DEF-forearm.{side}")
        tt = np.array([((Vector(p) - a).dot(axis)) for p in bv]) / length
        stain = np.clip(1.2 - tt * 1.5, 0, 1)
        colour(bone, BONE * (1 - 0.7 * stain[:, None]) + DRIED * 0.7 * stain[:, None], np.full(len(bv), 0.45))
        out.append(bone)
    return intact + out


# --- Missing lower jaw ------------------------------------------------------------


def jaw_off(human, eye_z: float, mouth_z: float, front: float, rng, hanging: bool = False) -> list:
    """The lower jaw torn away: the chin, lower lip, and jaw's skin cut out
    (the intact piece), and in their place a raw throat, the upper teeth
    bared under the lip, a tongue hanging out, and strips of torn flesh.
    With `hanging`, a second tear (JAW_HANGING) over the same cut: the jaw
    still there but broken off its hinge on one side, hanging open and
    askew with its lower teeth bared, the throat behind."""
    names = [g.name for g in human.vertex_groups]
    head = names.index("DEF-head") if "DEF-head" in names else -1
    hw = np.zeros(len(human.data.vertices))
    for vtx in human.data.vertices:
        for g in vtx.groups:
            if g.group == head:
                hw[vtx.index] = g.weight

    def pick(o, centres):
        face_w = np.array([hw[list(p.vertices)].mean() for p in o.data.polygons])
        return (centres[:, 2] < mouth_z - 0.004) & (centres[:, 2] > eye_z - 0.165) & (np.abs(centres[:, 0]) < 0.052) \
            & (centres[:, 1] < front + 0.075) & (face_w > 0.3)

    intact = cut([human], pick, JAW_ON, "jaw")
    # The hole's rim: the cut's boundary vertices on the head.
    bm = bmesh.new()
    bm.from_mesh(human.data)
    rim = sorted({v.index for e in bm.edges if e.is_boundary for v in e.verts
                  if (human.matrix_world @ v.co).z < mouth_z + 0.01 and (human.matrix_world @ v.co).z > eye_z - 0.17
                  and abs((human.matrix_world @ v.co).x) < 0.06 and (human.matrix_world @ v.co).y < front + 0.08})
    bm.free()
    co = world(human)
    ring = co[rim] if rim else np.array([[0, front + 0.03, mouth_z - 0.03]])
    centre = Vector(ring.mean(axis=0))

    def throat(group, tag):
        # A dark, wet hollow sunk back into the head behind the hole, a fan
        # from the rim to a point inside.
        if len(rim) < 6:
            return []
        ang = np.arctan2(ring[:, 2] - centre.z, ring[:, 0] - centre.x)
        order = np.argsort(ang)
        loop = [Vector(ring[i]) for i in order]
        inner = [centre + (p - centre) * 0.55 + Vector((0, 0.025, 0.006)) for p in loop]
        deep = centre + Vector((0, 0.045, 0.012))
        n = len(loop)
        verts = loop + inner + [deep]
        faces = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)] + [(n + i, n + (i + 1) % n, 2 * n) for i in range(n)]
        t = gore_object(f"throat{tag}", verts, faces, group, rigid="DEF-head")
        k = np.array([0.0] * n + [0.6] * n + [1.0])
        colour(t, MUSCLE * (1 - k[:, None]) + DEEP * k[:, None], 0.18 - 0.06 * k)
        return [t]

    def teeth(group, tag, z, sign=1.0, transform=None):
        # A row of teeth along the lip, bared (`sign` -1: lower teeth,
        # pointing up).
        out = []
        for i, t in enumerate(np.linspace(-1, 1, 10)):
            x = 0.022 * t
            y = front + 0.006 + 0.018 * t * t
            a = Vector((x, y, z))
            length = 0.009 + 0.002 * rng.standard_normal() + (0.002 if abs(t) > 0.6 else 0.0)
            tv, tf = tube_points([a, a + Vector((0, 0.001, -length * 0.6 * sign)), a + Vector((0, 0.002, -length * sign))],
                                 [0.0035, 0.0033, 0.0015], 4)
            if transform is not None:
                tv = [transform(p) for p in tv]
            tooth = gore_object(f"tooth{tag}{i}", tv, tf, group, rigid="DEF-head")
            zz = np.array([p.z for p in tv])
            stain = np.clip((zz - (z - 0.004 * sign)) / 0.005 * sign, 0, 1)
            colour(tooth, TOOTH * (1 - 0.6 * stain[:, None]) + DRIED * 0.6 * stain[:, None], np.full(len(tv), 0.3))
            out.append(tooth)
        return out

    def strips(group, tag, count):
        out = []
        front_rim = ring[ring[:, 1] < np.percentile(ring[:, 1], 40)] if len(ring) else ring
        for i in range(count):
            if not len(front_rim):
                break
            p = Vector(front_rim[rng.integers(len(front_rim))])
            length = rng.uniform(0.02, 0.04)
            w = rng.uniform(0.005, 0.009)
            side = Vector((1, 0, 0))
            tip = p + Vector((rng.uniform(-0.006, 0.006), rng.uniform(-0.01, 0.0), -length))
            verts = [p - side * w, p + side * w, tip + side * w * 0.3, tip - side * w * 0.3]
            strip = gore_object(f"strip{tag}{i}", verts, [(0, 1, 2, 3)], group, rigid="DEF-head")
            colour(strip, np.array([MUSCLE, MUSCLE, DRIED, DRIED]), np.array([0.2, 0.2, 0.45, 0.45]))
            out.append(strip)
        return out

    out = throat(JAW_OFF, "") + teeth(JAW_OFF, "", mouth_z + 0.001)
    # The tongue, hanging out of the throat and down over the neck.
    root = centre + Vector((0, 0.03, 0.0))
    pts = [root, root + Vector((0, -0.025, -0.012)), root + Vector((0, -0.045, -0.035)), root + Vector((0, -0.05, -0.065)),
           root + Vector((0, -0.045, -0.085))]
    tv, tf = tube_points(pts, [0.012, 0.011, 0.01, 0.008, 0.003], 6)
    tv = [Vector((p.x * 1.6 - centre.x * 0.6, p.y, p.z)) for p in tv]  # flatter and wider
    tongue = gore_object("tongue", tv, tf, JAW_OFF, rigid="DEF-head")
    colour(tongue, np.tile(TONGUE, (len(tv), 1)), np.full(len(tv), 0.18))
    out.append(tongue)
    out += strips(JAW_OFF, "", 4)
    if hanging and intact:
        # The jaw broken off its hinge on one side: turned down about the
        # other side's hinge and twisted, so it hangs open and askew.
        side = 1.0 if rng.random() < 0.5 else -1.0
        hinge = Vector((0.055 * side, front + 0.085, mouth_z + 0.012))
        # Positive about X swings the chin down (and a little back).
        rot = (Matrix.Rotation(math.radians(30), 4, "X") @ Matrix.Rotation(math.radians(14 * side), 4, "Y"))

        def swing(p):
            return hinge + (rot @ (p - hinge).to_4d()).to_3d()

        jaws = []
        for piece in intact:
            j = piece.copy()
            j.data = piece.data.copy()
            j.name = f"{piece.name}.hanging"
            bpy.context.scene.collection.objects.link(j)
            j["group"] = JAW_HANGING
            for v in j.data.vertices:
                v.co = j.matrix_world.inverted() @ swing(j.matrix_world @ v.co)
            jaws.append(j)
        out += jaws
        out += throat(JAW_HANGING, "_h") + teeth(JAW_HANGING, "_h", mouth_z + 0.001)
        out += teeth(JAW_HANGING, "_hl", mouth_z - 0.006, -1.0, swing)
        out += strips(JAW_HANGING, "_h", 3)
    return intact, out


def head_offsets(pieces, human):
    """Gore on the head follows the face's head shapes: each vertex takes the
    nearest head vertex's offsets (blend shapes; add_head_shapes)."""
    me = human.data
    k = 0
    while f"head{k}" in me.attributes:
        k += 1
    if not k:
        return
    co = world(human)
    tree = KDTree(len(co))
    for i, p in enumerate(co):
        tree.insert(p, i)
    tree.balance()
    for j in range(k):
        src = np.zeros(len(co) * 3, np.float32)
        me.attributes[f"head{j}"].data.foreach_get("vector", src)
        src = src.reshape(-1, 3)
        for o in pieces:
            if f"head{j}" in o.data.attributes:
                continue
            p = world(o)
            nearest = np.array([tree.find(q)[1] for q in p])
            attr = o.data.attributes.new(f"head{j}", "FLOAT_VECTOR", "POINT")
            attr.data.foreach_set("vector", src[nearest].reshape(-1).astype(np.float32))
            nattr = o.data.attributes.new(f"headn{j}", "FLOAT_VECTOR", "POINT")
            nattr.data.foreach_set("vector", np.zeros(len(p) * 3, np.float32))


def build(spec: dict, human, clothes, parts, frames, eye_z: float, mouth: tuple[float, float]) -> list:
    """Every gore variant `spec` asks for (`ribs` or `gut` [x, z, radius],
    `jaw` (and `jaw_hanging`), `arm` "L" or "R", `shoulder` "L" or "R",
    `scalp` [x, y, z, radius]). Returns the new objects (intact pieces and
    gore); the parts they were cut from are trimmed in place."""
    rng = np.random.default_rng(spec.get("seed", 1))
    out = []
    dressed = [o for o in parts if o["role"] not in ("eyes", "hair")]
    if spec.get("ribs"):
        out += ribs_wound(spec["ribs"], dressed, rng)
    elif spec.get("gut"):
        out += gut_wound(spec["gut"], dressed, rng)
    if spec.get("shoulder"):
        out += shoulder_wound(spec["shoulder"], dressed, frames, rng)
    if spec.get("arm"):
        out += arm_off(spec["arm"], dressed, frames, rng)
    if spec.get("scalp"):
        scalp = scalp_wound(spec["scalp"], human, eye_z, rng)
        head_offsets([o for o in scalp if o.get("material") == "gore"], human)
        out += scalp
    if spec.get("jaw"):
        intact, gore = jaw_off(human, eye_z, mouth[0], mouth[1], rng, hanging=spec.get("jaw_hanging", False))
        head_offsets([o for o in gore if o.get("material") == "gore"], human)
        out += intact + gore
    for o in out:
        if o.get("material") == "gore":
            gear.unwrap(o)
    return out
