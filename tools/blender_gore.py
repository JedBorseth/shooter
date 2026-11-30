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
from mathutils import Vector
from mathutils.kdtree import KDTree

import blender_gear as gear

# Part groups (palette.rs keeps the same numbers). Groups 1-4 are the
# soldiers' face coverings.
RIBS_OPEN, RIBS_CLOSED, JAW_ON, JAW_OFF, ARM_ON, ARM_OFF = 5, 6, 7, 8, 9, 10

# Linear albedo.
MUSCLE = np.array([0.2, 0.025, 0.02])
DEEP = np.array([0.02, 0.003, 0.003])
DRIED = np.array([0.06, 0.012, 0.008])
BONE = np.array([0.45, 0.38, 0.27])
TOOTH = np.array([0.36, 0.3, 0.18])
TONGUE = np.array([0.11, 0.03, 0.035])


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


def ribs_wound(spec, body_parts, rng) -> list:
    """An open wound in the chest: the shirt and skin torn away over a hollow
    of raw muscle going black inside, three ribs across it, and a ragged rim
    of torn flesh where it meets the cloth. `spec`: [x, z, radius] on the
    front of the body."""
    x, z, radius = spec
    probe = gear.Body(body_parts)
    hit = probe.surface(Vector((x, -1.0, z)), Vector((0, 1, 0)))
    n = Vector((0, -1, 0))
    up = Vector((0, 0, 1))
    u = up.cross(n).normalized()
    v = n.cross(u).normalized()
    # How far the ragged edge runs from the centre, round the wound.
    jag = 1.0 + 0.22 * np.sin(np.linspace(0, math.tau, 25)[:-1] * 3 + rng.uniform(0, 6)) \
        + 0.12 * rng.standard_normal(24)

    def edge(theta):
        k = (theta % math.tau) / math.tau * 24
        i = int(k) % 24
        t = k - int(k)
        return radius * (jag[i] * (1 - t) + jag[(i + 1) % 24] * t)

    def on_surface(du, dv, inset):
        # Cast back onto the body from in front of it.
        o = hit + u * du + v * dv + n * 0.2
        p = probe.surface(o, -n, fallback=hit + u * du + v * dv)
        return p - n * inset

    # The patch: cloth and skin with any corner inside the ragged edge (the
    # rim below reaches past the cut on every side).
    def pick(o, centres):
        co = world(o)
        d = co - np.array(hit)
        du, dv = d @ np.array(u), d @ np.array(v)
        dn = d @ np.array(n)
        theta = np.arctan2(dv, du)
        reach = np.array([edge(t) for t in theta])
        inside = (np.hypot(du, dv) < reach) & (np.abs(dn) < 0.06)
        return np.array([inside[list(f.vertices)].any() for f in o.data.polygons])

    patch = cut(body_parts, pick, RIBS_CLOSED, "wound_patch")
    # The hole's edge: the cut's boundary on the cloth (and skin), round the
    # wound in order. The hollow sinks from it, so the torn edge of the cloth
    # turns straight into raw muscle with no gap and no seam on top.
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
    segs = 28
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
    rings = 5
    verts, cols, rough = [], [], []
    for r in range(rings + 1):
        t = 1.0 - r / rings
        for sidx in range(segs):
            th = -math.pi + sidx * math.tau / segs
            # From just past the cloth's cut edge, under it, down to the
            # middle; a little uneven.
            rho = edge_at[sidx] * (1.08 * t + 0.03) * (1.0 + 0.06 * rng.standard_normal() * (0 < r < rings))
            depth = 0.003 + 0.05 * (1 - t ** 1.4) + 0.003 * rng.standard_normal()
            verts.append(on_surface(math.cos(th) * rho, math.sin(th) * rho, depth))
            k = float(np.clip((1 - t) * 1.3, 0, 1))
            edge_k = 1.0 if r == 0 else 0.0
            cols.append(DRIED * edge_k + (MUSCLE * (1 - k) + DEEP * k) * (1 - edge_k))
            rough.append(0.55 if r == 0 else 0.35 - 0.15 * k)
    faces = gear.grid_faces(rings + 1, segs, closed=True)
    hollow = gore_object("wound_hollow", verts, faces, RIBS_OPEN)
    colour(hollow, np.array(cols), np.array(rough))
    # Ribs: bars across the hollow, sloping down toward the front, just
    # under the surface, bone showing through stained blood.
    reach = float(np.median(edge_at))
    pieces = [hollow]
    for k, dv in enumerate((-0.5, 0.05, 0.6)):
        pts_r = []
        for du in np.linspace(-1.05, 1.05, 9):
            pu, pv = du * reach, (dv - 0.15 * du) * reach
            # Only across the hole: each end stops under the cloth's edge.
            th = math.atan2(pv, pu)
            sidx = int(round((th + math.pi) / math.tau * segs)) % segs
            if math.hypot(pu, pv) > edge_at[sidx] * 1.02:
                continue
            pts_r.append(on_surface(pu, pv, 0.014 + 0.008 * (1 - du * du)))
        if len(pts_r) < 3:
            continue
        rv, rf = tube_points(pts_r, [0.0055] * len(pts_r), 5)
        rib = gore_object(f"wound_rib{k}", rv, rf, RIBS_OPEN)
        rp = np.array([tuple(q) for q in rv])
        stain = np.clip(rng.uniform(0.2, 0.9, len(rp)), 0, 1)
        colour(rib, BONE * (1 - stain[:, None] * 0.8) + DRIED * stain[:, None] * 0.8, np.full(len(rp), 0.4))
        pieces.append(rib)
    return patch + pieces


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


def jaw_off(human, eye_z: float, mouth_z: float, front: float, rng) -> list:
    """The lower jaw torn away: the chin, lower lip, and jaw's skin cut out
    (the intact piece), and in their place a raw throat, the upper teeth
    bared under the lip, a tongue hanging out, and strips of torn flesh."""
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
    out = []
    # The throat: a dark, wet hollow sunk back into the head behind the hole,
    # a fan from the rim to a point inside.
    if len(rim) >= 6:
        ang = np.arctan2(ring[:, 2] - centre.z, ring[:, 0] - centre.x)
        order = np.argsort(ang)
        loop = [Vector(ring[i]) for i in order]
        inner = [centre + (p - centre) * 0.55 + Vector((0, 0.025, 0.006)) for p in loop]
        deep = centre + Vector((0, 0.045, 0.012))
        n = len(loop)
        verts = loop + inner + [deep]
        faces = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)] + [(n + i, n + (i + 1) % n, 2 * n) for i in range(n)]
        throat = gore_object("throat", verts, faces, JAW_OFF, rigid="DEF-head")
        k = np.array([0.0] * n + [0.6] * n + [1.0])
        colour(throat, MUSCLE * (1 - k[:, None]) + DEEP * k[:, None], 0.3 - 0.1 * k)
        out.append(throat)
    # The upper teeth along the lip, bared.
    for i, t in enumerate(np.linspace(-1, 1, 10)):
        x = 0.022 * t
        y = front + 0.006 + 0.018 * t * t
        a = Vector((x, y, mouth_z + 0.001))
        length = 0.009 + 0.002 * rng.standard_normal() + (0.002 if abs(t) > 0.6 else 0.0)
        tv, tf = tube_points([a, a + Vector((0, 0.001, -length * 0.6)), a + Vector((0, 0.002, -length))],
                             [0.0035, 0.0033, 0.0015], 4)
        tooth = gore_object(f"tooth{i}", tv, tf, JAW_OFF, rigid="DEF-head")
        zz = np.array([p.z for p in tv])
        stain = np.clip((zz - (mouth_z - 0.004)) / 0.005, 0, 1)
        colour(tooth, TOOTH * (1 - 0.6 * stain[:, None]) + DRIED * 0.6 * stain[:, None], np.full(len(tv), 0.35))
        out.append(tooth)
    # The tongue, hanging out of the throat and down over the neck.
    root = centre + Vector((0, 0.03, 0.0))
    pts = [root, root + Vector((0, -0.025, -0.012)), root + Vector((0, -0.045, -0.035)), root + Vector((0, -0.05, -0.065)),
           root + Vector((0, -0.045, -0.085))]
    tv, tf = tube_points(pts, [0.012, 0.011, 0.01, 0.008, 0.003], 6)
    tv = [Vector((p.x * 1.6 - centre.x * 0.6, p.y, p.z)) for p in tv]  # flatter and wider
    tongue = gore_object("tongue", tv, tf, JAW_OFF, rigid="DEF-head")
    colour(tongue, np.tile(TONGUE, (len(tv), 1)), np.full(len(tv), 0.3))
    out.append(tongue)
    # Strips of torn flesh hanging from the cut's edge.
    front_rim = ring[ring[:, 1] < np.percentile(ring[:, 1], 40)] if len(ring) else ring
    for i in range(4):
        if not len(front_rim):
            break
        p = Vector(front_rim[rng.integers(len(front_rim))])
        length = rng.uniform(0.02, 0.04)
        w = rng.uniform(0.005, 0.009)
        side = Vector((1, 0, 0))
        tip = p + Vector((rng.uniform(-0.006, 0.006), rng.uniform(-0.01, 0.0), -length))
        verts = [p - side * w, p + side * w, tip + side * w * 0.3, tip - side * w * 0.3]
        strip = gore_object(f"strip{i}", verts, [(0, 1, 2, 3)], JAW_OFF, rigid="DEF-head")
        colour(strip, np.array([MUSCLE, MUSCLE, DRIED, DRIED]), np.array([0.3, 0.3, 0.5, 0.5]))
        out.append(strip)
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
    """Every gore variant `spec` asks for (`ribs` [x, z, radius], `jaw`,
    `arm` "L" or "R"). Returns the new objects (intact pieces and gore);
    the parts they were cut from are trimmed in place."""
    rng = np.random.default_rng(spec.get("seed", 1))
    out = []
    dressed = [o for o in parts if o["role"] not in ("eyes", "hair")]
    if spec.get("ribs"):
        out += ribs_wound(spec["ribs"], dressed, rng)
    if spec.get("arm"):
        out += arm_off(spec["arm"], dressed, frames, rng)
    if spec.get("jaw"):
        intact, gore = jaw_off(human, eye_z, mouth[0], mouth[1], rng)
        head_offsets(gore, human)
        out += intact + gore
    for o in out:
        if o.get("material") == "gore":
            gear.unwrap(o)
    return out
