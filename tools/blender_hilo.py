"""High-detail sources for the first-person gloves and sleeves, baked onto their
game meshes (run inside Blender by tools/blender_characters.py).

The player looks at these two things all match, so they are modelled, not
painted:

- **Gloves** are built from the MakeHuman hand itself (so every finger keeps
  MPFB's detailed finger weights). The high-detail glove is the hand
  subdivided four times (about 0.6 mm edges) and sculpted from the skeleton's
  hand and finger frames: a moulded knuckle guard with a lobe per knuckle, a
  padded back panel, dorsal pads on each finger with flex ridges over the
  middle joints, fourchette seams along every finger with their stitching,
  a synthetic-leather palm and fingertips with stitched edges, a neoprene
  gauntlet with a hook-and-loop wrist strap, and a rolled hem. The game glove
  is the same hand subdivided once with only the large forms (the knuckle
  guard, the strap), so its silhouette matches what the bake describes.
- **Sleeves** are cloth: a tube cut wider than the arm, pinned at the shoulder
  and at a snug cuff, then simulated with Blender's cloth solver against the
  arm while the fabric relaxes longer than the space it has, so it buckles
  into compression folds above the cuff and slack folds along the arm. The
  game sleeve is the simulated cloth; the high-detail sleeve is that cloth
  subdivided, with a seam down the underside, a double-stitched cuff hem, and
  a hook-and-loop cuff tab.

`bake_pairs` then bakes albedo, tangent-space normals, roughness, and
occlusion from each high-detail mesh onto its game mesh's atlas islands
(selected-to-active), and `composite` puts those texels over the kit's
regular bakes.

Blender's axes: +Z up, -Y forward. The soldier's rest pose is a T-pose with
the palms down, so the back of the hand faces +Z.
"""

from __future__ import annotations

import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector

FINGERS = ("index", "middle", "ring", "pinky")
HAND_BONES = ("DEF-hand.", "DEF-f_", "DEF-thumb.")
# How far the glove's gauntlet reaches up the forearm from the wrist joint.
GAUNTLET = 0.068
# Where the sleeve's cuff ends, measured the same way: it covers the top of
# the gauntlet and leaves the wrist strap showing.
CUFF = 0.036


def log(*args):
    print("[hilo]", *args, flush=True)


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def unit(v):
    v = np.asarray(v, dtype=np.float64)
    return v / max(np.linalg.norm(v), 1e-12)


# --- Mesh helpers -----------------------------------------------------------------


def coords(obj) -> np.ndarray:
    a = np.zeros(len(obj.data.vertices) * 3)
    obj.data.vertices.foreach_get("co", a)
    return a.reshape(-1, 3)


def vertex_normals(obj) -> np.ndarray:
    a = np.zeros(len(obj.data.vertices) * 3)
    obj.data.vertices.foreach_get("normal", a)
    return a.reshape(-1, 3)


def set_coords(obj, co: np.ndarray):
    obj.data.vertices.foreach_set("co", co.reshape(-1).astype(np.float64))
    obj.data.update()


def copy_faces(obj, keep_vert: np.ndarray, name: str):
    """A copy of `obj` with only the faces whose every vertex is in `keep_vert`."""
    out = obj.copy()
    out.data = obj.data.copy()
    out.name = name
    out.modifiers.clear()
    bpy.context.scene.collection.objects.link(out)
    bm = bmesh.new()
    bm.from_mesh(out.data)
    bm.faces.ensure_lookup_table()
    gone = [f for f in bm.faces if not all(keep_vert[v.index] for v in f.verts)]
    bmesh.ops.delete(bm, geom=gone, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bm.to_mesh(out.data)
    bm.free()
    for k in list(out.keys()):
        del out[k]
    return out


def duplicate(obj, name: str):
    out = obj.copy()
    out.data = obj.data.copy()
    out.name = name
    bpy.context.scene.collection.objects.link(out)
    return out


def subdivide(obj, levels: int):
    for o in bpy.context.selected_objects:
        o.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    mod = obj.modifiers.new("subdiv", "SUBSURF")
    mod.levels = mod.render_levels = levels
    mod.uv_smooth = "PRESERVE_BOUNDARIES"
    mod.boundary_smooth = "PRESERVE_CORNERS"
    bpy.ops.object.modifier_apply(modifier=mod.name)


def shade_smooth(obj):
    obj.data.polygons.foreach_set("use_smooth", [True] * len(obj.data.polygons))
    obj.data.update()


def group_weights(obj) -> tuple[list[str], np.ndarray]:
    names = [g.name for g in obj.vertex_groups]
    w = np.zeros((len(obj.data.vertices), len(names)))
    for v in obj.data.vertices:
        for g in v.groups:
            w[v.index, g.group] = g.weight
    return names, w


def tuck_boundary(obj, depth: float, back: float = 0.0):
    """Turns open edges in by `depth`, so a tube's end has thickness, and
    then `back` up the inside of the tube, so looking into its end shows
    cloth and not through it."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.normal_update()
    move_in: dict = {}
    for step in ("in", "back") if back else ("in",):
        edges = [e for e in bm.edges if e.is_boundary]
        # Where each edge vertex goes, by its place: the vertices the extrusion
        # makes start there and touch only its new faces, which have no area
        # and so no normal yet.
        move = {}
        for v in {v for e in edges for v in e.verts}:
            if step == "in":
                move[v.co.to_tuple(7)] = -v.normal * depth
            else:
                inner = move_in[v.co.to_tuple(7)]
                move[v.co.to_tuple(7)] = inner * back
        # The way back along the cloth from each edge vertex.
        along = {}
        if step == "in" and back:
            for e in edges:
                for v in e.verts:
                    k = [o.other_vert(v).co - v.co for o in v.link_edges if not o.is_boundary]
                    if k:
                        d = sum(k, Vector((0, 0, 0)))
                        along[v.co.to_tuple(7)] = d.normalized() if d.length > 0 else d
        ret = bmesh.ops.extrude_edge_only(bm, edges=edges)
        move_in = {}
        for v in [g for g in ret["geom"] if isinstance(g, bmesh.types.BMVert)]:
            key = v.co.to_tuple(7)
            v.co += move.get(key, Vector((0, 0, 0)))
            move_in[v.co.to_tuple(7)] = along.get(key, Vector((0, 0, 0)))
    bm.to_mesh(obj.data)
    bm.free()


# --- The hand's frames --------------------------------------------------------------


class Hand:
    """One hand's frames from the soldier skeleton's rest pose: the wrist, the
    knuckle line, each finger's joints, and which way each finger's back faces."""

    def __init__(self, frames: dict, side: str):
        def head(n):
            return np.array(tuple(frames[n][0]))

        def tail(n):
            return np.array(tuple(frames[n][1]))

        self.side = side
        self.wrist = head(f"DEF-hand.{side}")
        self.elbow = head(f"DEF-forearm.{side}")
        self.arm = unit(self.wrist - self.elbow)
        knuckle = {f: head(f"DEF-f_{f}.01.{side}") for f in FINGERS}
        self.y = unit(knuckle["middle"] - self.wrist)
        x = knuckle["pinky"] - knuckle["index"]
        self.x = unit(x - self.y * x.dot(self.y))
        back = np.cross(self.x, self.y)
        self.back = back if back[2] > 0 else -back
        self.knuckles = knuckle
        # Each finger: its joints (knuckle, middle, end joint, tip) and the
        # direction its nail side faces (opposite the bones' +Z, which points
        # out of the pad, thumb included).
        self.fingers = {}
        for f in (*FINGERS, "thumb"):
            prefix = "DEF-thumb" if f == "thumb" else f"DEF-f_{f}"
            joints = [head(f"{prefix}.0{i}.{side}") for i in (1, 2, 3)] + [tail(f"{prefix}.03.{side}")]
            nail = -np.array(tuple(frames[f"{prefix}.02.{side}"][2].col[2]))
            self.fingers[f] = (np.array(joints), unit(nail))

    def local(self, p: np.ndarray):
        d = p - self.wrist
        return d @ self.x, d @ self.y, d @ self.back

    def knuckle_w(self, u: np.ndarray) -> np.ndarray:
        """The knuckle line's distance along the hand at `u` across it."""
        pts = sorted(((self.knuckles[f] - self.wrist) @ self.x, (self.knuckles[f] - self.wrist) @ self.y) for f in FINGERS)
        us, ws = zip(*pts)
        return np.interp(u, us, ws)

    def finger_coords(self, p: np.ndarray):
        """For each point: the nearest finger, its distance from that finger's
        bone line, the position along it (0 at the knuckle, 1 at the middle
        joint, 2 at the end joint, 3 at the tip), the arc length from the
        knuckle, and the cosine between the point's direction and the nail."""
        best = np.full(len(p), np.inf)
        out_f = np.zeros(len(p), dtype=int)
        out_s = np.zeros(len(p))
        out_arc = np.zeros(len(p))
        out_cos = np.zeros(len(p))
        names = (*FINGERS, "thumb")
        for fi, f in enumerate(names):
            joints, nail = self.fingers[f]
            arc0 = 0.0
            for k in range(3):
                a, b = joints[k], joints[k + 1]
                ab = b - a
                length = np.linalg.norm(ab)
                t = np.clip(((p - a) @ ab) / (length * length), 0.0, 1.0)
                c = a + t[:, None] * ab
                r = p - c
                d = np.linalg.norm(r, axis=1)
                closer = d < best
                axis = ab / length
                n_perp = unit(nail - axis * nail.dot(axis))
                cos = (r @ n_perp) / np.maximum(d, 1e-9)
                best = np.where(closer, d, best)
                out_f = np.where(closer, fi, out_f)
                out_s = np.where(closer, k + t, out_s)
                out_arc = np.where(closer, arc0 + t * length, out_arc)
                out_cos = np.where(closer, cos, out_cos)
                arc0 += length
        return out_f, best, out_s, out_arc, out_cos


# --- The glove ----------------------------------------------------------------------

# Panels, for the high-detail glove's material: (albedo, roughness, leather,
# velcro) per panel, in linear light. The glove's palette role tints all of
# them, and 0.5 is the palette's own colour (GLOVE_MID in
# build_character_assets.py), so a panel at a fifth of the fabric's value reads
# as a black part sewn onto a coyote glove. A service glove reads by those
# parts: until 2026-12-21 every panel sat within a third of the fabric and the
# hands read as one lump of clay.
PANELS = {
    "fabric": (0.5, 0.86, 0.0, 0.0),
    "mesh": (0.34, 0.92, 0.0, 0.0),
    "leather": (0.15, 0.56, 1.0, 0.0),
    "rubber": (0.075, 0.5, 0.25, 0.0),
    "neoprene": (0.17, 0.9, 0.0, 0.0),
    "strap": (0.11, 0.93, 0.0, 1.0),
    "tape": (0.1, 0.72, 0.0, 0.0),
    "thread": (0.62, 0.85, 0.0, 0.0),
}


def lattice(p: np.ndarray, scale, seed: int) -> np.ndarray:
    """Smooth 0..1 value noise on a lattice, `scale` cells a metre (one number
    or one per axis)."""
    q = p * np.asarray(scale, dtype=float) + 1000.0 + seed * 17.31
    i = np.floor(q).astype(np.int64)
    f = q - i
    f = f * f * (3.0 - 2.0 * f)
    out = np.zeros(len(p))
    for c in range(8):
        o = np.array([(c >> k) & 1 for k in range(3)])
        h = ((i + o) * np.array([73856093, 19349663, 83492791])).sum(axis=1) + seed * 2654435761
        h = (h ^ (h >> 13)) * 1274126177
        value = ((h ^ (h >> 16)) & 0xFFFF) / 65535.0
        out += value * np.prod(np.where(o == 1, f, 1.0 - f), axis=1)
    return out


def folds(p: np.ndarray, scale, seed: int) -> np.ndarray:
    """0..1 creased cloth: rounded ridges between narrow valleys, stretched by
    `scale` (cells a metre on each axis), with a finer set over it."""
    q = np.asarray(scale, dtype=float)
    big = np.abs(2.0 * lattice(p, q, seed) - 1.0)
    small = np.abs(2.0 * lattice(p, q * 2.1, seed + 1) - 1.0)
    return np.clip(np.sqrt(big) * 0.7 + np.sqrt(small) * 0.3, 0.0, 1.0)


def rounded(a: np.ndarray, b: np.ndarray, ha, hb, r: float) -> np.ndarray:
    """Signed distance (m) to a rounded rectangle of half sizes `ha`, `hb`."""
    qa, qb = np.abs(a) - ha + r, np.abs(b) - hb + r
    return np.hypot(np.maximum(qa, 0), np.maximum(qb, 0)) + np.minimum(np.maximum(qa, qb), 0) - r


def glove_shape(hand: Hand, p: np.ndarray, n: np.ndarray, detail: bool):
    """How far each point of the bare hand moves out along its normal to
    become the glove, and (for the high-detail glove) each point's panel row
    (PANELS). `detail` False keeps only the large forms, for the game mesh.

    The glove is a present-day impact glove: a stretch-woven back, moulded
    black rubber over the knuckles and along each finger, breathable mesh
    between the fingers, a black synthetic-leather palm and fingertips, and a
    webbing strap with a moulded pull tab at the wrist."""
    u, w, h = hand.local(p)
    along = (p - hand.wrist) @ hand.arm  # up the forearm is negative
    finger, dist, s, arc, cos = hand.finger_coords(p)
    on_finger = ((dist < 0.0135) | (s > 2.2)) & (s > 0.04) & (along > 0.01)
    up = n @ hand.back
    thumb = finger == 4
    seed = 3 if hand.side == "L" else 11
    local = np.column_stack([u, w, h])

    # Each point's phalanx length, and how far round its finger it sits from
    # the nail line (m).
    lengths = np.array([[np.linalg.norm(j[k + 1] - j[k]) for k in range(3)] for j, _ in hand.fingers.values()])
    phalanx = lengths[finger, np.clip(np.floor(s).astype(int), 0, 2)]
    across = np.arccos(np.clip(cos, -1.0, 1.0)) * np.maximum(dist, 0.004)

    disp = np.full(len(p), 0.0016) + on_finger * 0.0002
    thread = np.zeros(len(p))
    hard = np.zeros(len(p))  # moulded rubber: no cloth folds on it

    # Leather over the palm side: the palm, the palm side of every finger,
    # the fingertips, and the thumb crotch.
    # Blended smoothly, so the panel edge follows the hand, not its triangles.
    palm_side = np.where(on_finger, smoothstep(-0.24, -0.3, cos), smoothstep(-0.12, -0.2, up)) * (along > -0.004)
    tips = on_finger * smoothstep(2.28, 2.31, s)
    leather = np.maximum(palm_side, tips)
    # The mesh strips between the fingers.
    mesh = on_finger * smoothstep(-0.26, -0.2, cos) * smoothstep(0.42, 0.36, cos) * (1.0 - tips)

    # The gauntlet: neoprene from the wrist up the forearm, with a taped hem.
    cuff = smoothstep(0.004, -0.006, along)
    disp += cuff * 0.0009
    neoprene = smoothstep(-0.003, -0.005, along)
    hem = smoothstep(-GAUNTLET + 0.0075, -GAUNTLET + 0.0065, along)
    disp += hem * 0.0008

    # The wrist strap: 20 mm webbing round the wrist, doubled where it wraps
    # over the back of the wrist, ending in a moulded pull tab.
    strap_c, strap_half = -0.021, 0.0105
    strap = smoothstep(strap_half + 0.0005, strap_half - 0.0005, np.abs(along - strap_c))
    disp += strap * 0.0014
    radial = p - (hand.wrist + np.outer(along, hand.arm))
    girth = np.linalg.norm(radial, axis=1)
    rdir = radial / np.maximum(girth[:, None], 1e-9)
    around = rdir @ hand.back
    lateral = rdir @ hand.x  # toward the little finger's side
    turn = np.arctan2(lateral, around) * np.maximum(girth, 0.01)  # m round the wrist from its back
    overlap = strap * smoothstep(-0.026, -0.025, turn) * smoothstep(0.026, 0.025, turn)
    disp += overlap * 0.0013
    tab_sdf = rounded(turn - 0.017, along - strap_c, 0.0105, strap_half - 0.0014, 0.003)
    tab = smoothstep(0.0003, -0.0007, tab_sdf) * (np.abs(along) < 0.05) * (along < 0)
    disp += tab * 0.0016
    hard = np.maximum(hard, tab)

    # The knuckle guard: a moulded plate over the knuckles, its wrist edge
    # drawn to a point like a shield, a lobe over each knuckle.
    wk = hand.knuckle_w(u)
    ui = (hand.knuckles["index"] - hand.wrist) @ hand.x
    up_ = (hand.knuckles["pinky"] - hand.wrist) @ hand.x
    lo_u, hi_u = min(ui, up_) - 0.01, max(ui, up_) + 0.009
    cu, hu = (lo_u + hi_u) / 2, (hi_u - lo_u) / 2
    span = np.clip((u - cu) / hu, -1.0, 1.0)
    front_edge = wk + 0.006
    back_edge = wk - 0.02 - 0.009 * (1.0 - span * span)
    sdf = rounded(u - cu, w - (front_edge + back_edge) / 2, hu, (front_edge - back_edge) / 2, 0.006)
    dorsal = (up > 0.15) & ~(on_finger & (s > 0.45))
    guard = smoothstep(0.0006, -0.0018, sdf) * dorsal
    disp += guard * 0.0042
    for f in FINGERS:
        kf = hand.knuckles[f] - hand.wrist
        uf, wf = kf @ hand.x, kf @ hand.y
        lobe = np.exp(-(((u - uf) / 0.007) ** 2 + ((w - wf + 0.005) / 0.0085) ** 2))
        disp += guard * lobe * 0.0026
    hard = np.maximum(hard, smoothstep(0.2, 0.6, guard))
    if detail:
        # Flex grooves between the lobes, and vents across the plate's back.
        ks = sorted((hand.knuckles[f] - hand.wrist) @ hand.x for f in FINGERS)
        inner = smoothstep(-0.0015, -0.003, sdf)
        for a_, b_ in zip(ks, ks[1:]):
            m = (a_ + b_) / 2
            disp -= guard * np.exp(-(((u - m) / 0.0011) ** 2)) * smoothstep(wk - 0.014, wk - 0.011, w) * 0.0022
        for k in range(3):
            vent = smoothstep(0.0009, 0.0004, np.abs(w - (wk - 0.0165 - k * 0.0038))) * smoothstep(0.72, 0.66, np.abs(span))
            disp -= guard * inner * vent * 0.0013

    # Moulded rubber along the back of each finger: a plate on the first two
    # phalanges, cut into three ribs so it bends; one on the thumb's.
    for lo_s, hi_s, half, who in ((0.34, 0.8, 0.0056, ~thumb), (1.2, 1.72, 0.005, ~thumb), (1.18, 1.78, 0.0056, thumb)):
        mid = (lo_s + hi_s) / 2
        fsdf = rounded(across, (s - mid) * phalanx, half, (hi_s - lo_s) / 2 * phalanx, 0.0022)
        plate = smoothstep(0.0003, -0.0011, fsdf) * on_finger * who * (np.floor(s) == math.floor(lo_s))
        disp += plate * 0.0017
        hard = np.maximum(hard, smoothstep(0.15, 0.5, plate))
        if detail:
            t = (s - lo_s) / (hi_s - lo_s)
            for c in (1 / 3, 2 / 3):
                # Chevron grooves.
                d = np.abs((t - c) * (hi_s - lo_s) * phalanx - across * 0.35)
                disp -= plate * smoothstep(0.0009, 0.0004, d) * 0.0012
            # The welt it is sewn down by.
            stitch = np.exp(-(((fsdf - 0.0014) / 0.00028) ** 2)) * on_finger * who * (np.floor(s) == math.floor(lo_s))
            dash = (np.cos((arc + across) * 2 * math.pi / 0.0022) > -0.1).astype(float)
            disp -= np.exp(-(((fsdf - 0.0008) / 0.0005) ** 2)) * on_finger * who * 0.0003
            disp += stitch * dash * 0.00018
            thread += stitch * dash * (1.0 - hard)

    # Palm pads: foam under the leather at the heel of the hand (both sides)
    # and across the base of the fingers.
    palm = (up < -0.2) & ~on_finger
    pads = (
        ((ui + 0.004 if ui < up_ else ui - 0.004), 0.04, 0.016, 0.021),  # thenar
        ((up_ - 0.002 if ui < up_ else up_ + 0.002), 0.05, 0.013, 0.03),  # hypothenar
        (cu, None, hu - 0.004, 0.007),  # under the knuckles
    )
    pad_edge = np.zeros(len(p))
    for pu, pw, ru, rw in pads:
        pw_ = wk - 0.012 if pw is None else pw
        e = np.sqrt(((u - pu) / ru) ** 2 + ((w - pw_) / rw) ** 2)
        disp += smoothstep(1.06, 0.88, e) * palm * 0.0017
        if detail:
            ring = np.exp(-(((e - 0.86) / 0.022) ** 2)) * palm
            dash = (np.cos((u + w) * 2 * math.pi / 0.0026) > -0.1).astype(float)
            disp -= ring * 0.00035
            disp += ring * dash * 0.0002
            thread += ring * dash
            pad_edge = np.maximum(pad_edge, ring)

    soft = (1.0 - hard) * (1.0 - strap)
    # Slack cloth: the back of the hand gathers into folds across it above the
    # wrist, and round the base of the thumb; the fingers crease across at
    # each joint. The large ones are in the game mesh's shape too.
    crease_w = np.where(on_finger, 0.0, smoothstep(0.055, 0.012, w) + 0.35 * smoothstep(0.0, 0.03, np.abs(u - cu) - hu * 0.55))
    back_folds = folds(local, (38.0, 135.0, 60.0), seed)
    disp += soft * crease_w * (1.0 - neoprene) * (1.0 - palm) * (back_folds - 0.35) * 0.0019
    wrist = smoothstep(0.02, 0.002, along) * smoothstep(-0.0095, -0.006, along)
    disp += soft * wrist * (folds(local, (45.0, 210.0, 45.0), seed + 5) - 0.4) * 0.0014
    disp += soft * neoprene * (1.0 - hem) * (folds(local, (55.0, 105.0, 55.0), seed + 7) - 0.4) * 0.0008
    if detail:
        joint = np.exp(-(((s - 1.0) / 0.17) ** 2)) + 0.8 * np.exp(-(((s - 2.0) / 0.13) ** 2)) + 0.7 * np.exp(-(((s - 0.08) / 0.12) ** 2))
        lines = np.column_stack([arc * 1.0, across * 0.25, finger * 0.05])
        disp += on_finger * soft * np.minimum(joint, 1.0) * (folds(lines, (430.0, 430.0, 1000.0), seed + 9) - 0.5) * 0.0011
        # Leather creases on the palm, along the lines a fist folds it on.
        disp += palm * (folds(local, (55.0, 120.0, 40.0), seed + 13) - 0.5) * 0.0007
        # Everything cloth is a little uneven.
        disp += soft * (folds(local, (120.0, 160.0, 120.0), seed + 21) - 0.5) * 0.00045

    if detail:
        # Seams: where the leather meets the cloth along each finger and the
        # side of the hand, a sunk line with the stitching beside it.
        for centre, width, where, line in (
            (cos + 0.27, 0.05, on_finger & (s < 2.3), arc),
            (up + 0.16, 0.05, ~on_finger & (along > 0.002), w + u),
            ((s - 2.295) * 0.6, 0.02, on_finger, across * 1.0),
        ):
            disp -= np.exp(-((centre / width) ** 2)) * where * 0.00055
            stitch = np.exp(-(((centre - width * 1.9) / (width * 0.55)) ** 2)) * where
            dash = (np.cos(line * 2 * math.pi / 0.0024) > -0.1).astype(float)
            disp += stitch * dash * 0.00016
            thread += stitch * dash * 0.8
        # The mesh's cells.
        cell = np.maximum(np.cos(arc * 2 * math.pi / 0.0016), np.cos(across * 2 * math.pi / 0.0016))
        disp -= mesh * smoothstep(0.55, 0.9, cell) * 0.00025
        # Webbing: ribs along the strap, stitched at both edges and boxed
        # where it is doubled; ridges across the pull tab.
        rib = np.cos((along - strap_c) * 2 * math.pi / 0.0021)
        disp += strap * (1.0 - tab) * rib * 0.00016
        disp += tab * smoothstep(-0.0012, -0.002, tab_sdf) * np.cos(turn * 2 * math.pi / 0.0026) * 0.0005
        lines = [(along - c, turn, strap) for c in (strap_c - strap_half + 0.0016, strap_c + strap_half - 0.0016)]
        lines += [(along + GAUNTLET - 0.0052, turn, np.ones(len(p))), (turn + 0.022, along, strap)]
        for off, run, where in lines:
            stitch = np.exp(-((off / 0.0003) ** 2)) * where * (1.0 - tab)
            dash = (np.cos(run * 2 * math.pi / 0.0024) > -0.1).astype(float)
            disp += stitch * dash * 0.00016
            thread += stitch * dash
    thread = np.clip(thread, 0.0, 1.0) * (1.0 - hard)

    # Each texel's (albedo, roughness, leather, velcro): back fabric, then
    # each panel laid over it by its weight.
    rows = np.tile(np.array(PANELS["fabric"]), (len(p), 1))
    order = (("mesh", mesh), ("leather", leather), ("neoprene", neoprene), ("tape", hem), ("strap", strap),
             ("rubber", hard), ("thread", thread * 0.85))
    for name, weight in order:
        rows += (np.array(PANELS[name]) - rows) * np.asarray(weight, dtype=float)[:, None]
    if detail:
        wear_glove(rows, local, disp, hard, leather * (1.0 - hard), thread, seed)
    return disp, rows, smoothstep(0.2, 0.8, guard)


def wear_glove(rows: np.ndarray, local: np.ndarray, disp: np.ndarray, hard: np.ndarray, leather: np.ndarray,
               thread: np.ndarray, seed: int):
    """Field wear, painted into the panel rows: cloth faded on its folds and
    grimed between them, rubber scuffed grey on its high edges, leather
    polished and rubbed pale where it grips, dust everywhere in patches."""
    cloth = np.clip(1.0 - hard - leather, 0.0, 1.0)
    patch = lattice(local, 55.0, seed + 31) * 0.6 + lattice(local, 140.0, seed + 32) * 0.4
    grain = lattice(local, 900.0, seed + 33)
    fold = np.clip((disp - 0.0016) / 0.0014, -0.6, 0.8)
    rows[:, 0] *= 1.0 + cloth * (0.22 * fold + 0.34 * (patch - 0.5) + 0.12 * (grain - 0.5))
    rubbed = smoothstep(0.52, 0.72, lattice(local, 210.0, seed + 34) * 0.5 + lattice(local, 700.0, seed + 35) * 0.5)
    high = smoothstep(0.0034, 0.0066, disp)
    rows[:, 0] += hard * (0.05 * rubbed * (0.35 + high) + 0.022 * patch)
    rows[:, 1] += hard * (0.16 * (patch - 0.5) - 0.06 * high)
    grip = smoothstep(0.45, 0.75, patch)
    rows[:, 0] += leather * (0.06 * grip + 0.05 * (grain - 0.5) + 0.05 * rubbed)
    rows[:, 1] -= leather * (0.12 * grip - 0.05)
    rows[:, 0] = np.clip(rows[:, 0], 0.02, 0.95)
    rows[:, 1] = np.clip(rows[:, 1], 0.3, 1.0)


def glove(human, frames: dict, side: str, tuck: float = 0.0):
    """The game glove and its high-detail source for one hand. `tuck` (m)
    pulls the gauntlet that far inside the skin where a shirt's sleeve
    covers it (the third-person soldier, whose cuff ends just past the
    wrist), so it never shows through the sleeve."""
    hand = Hand(frames, side)
    co = coords(human)
    along = (co - hand.wrist) @ hand.arm
    lateral = np.sign(co[:, 0]) == (1 if side == "L" else -1)
    base = copy_faces(human, (along > -GAUNTLET) & lateral, f"glove_base_{side}")

    # A glove hides the hand's small forms: nails, creases, and veins.
    taubin_smooth(base, 6)
    _, _, s, _, cos = hand.finger_coords(coords(base))
    taubin_smooth(base, 25, mask=smoothstep(1.9, 2.3, s) * smoothstep(-0.2, 0.3, cos))
    low = duplicate(base, f"glove_{side}")
    subdivide(low, 1)
    p, n = coords(low), vertex_normals(low)
    disp, _, guard = glove_shape(hand, p, n, detail=False)
    if tuck:
        along = (p - hand.wrist) @ hand.arm
        disp -= smoothstep(0.004, -0.004, along) * tuck
    set_coords(low, p + n * disp[:, None])
    rigid_guard(low, hand, guard)
    tuck_boundary(low, 0.003)
    shade_smooth(low)

    high = duplicate(base, f"glove_high_{side}")
    subdivide(high, 4)
    p, n = coords(high), vertex_normals(high)
    disp, rows, _ = glove_shape(hand, p, n, detail=True)
    set_coords(high, p + n * disp[:, None])
    paint_panels(high, rows)
    tuck_boundary(high, 0.003)
    shade_smooth(high)
    bpy.data.objects.remove(base)
    log(f"glove {side}: {len(low.data.polygons)} faces, high {len(high.data.polygons)}")
    for o, role in ((low, "gloves"), (high, "gloves")):
        o["role"] = role
        o["material"] = "gloves"
        o["group"] = 0
    return low, high


def taubin_smooth(obj, iterations: int, lam: float = 0.5, mu: float = -0.53, mask: np.ndarray | None = None):
    """Smooths a mesh without shrinking it (Taubin's lambda/mu steps). Open
    boundaries stay put."""
    me = obj.data
    edges = np.zeros(len(me.edges) * 2, dtype=np.int64)
    me.edges.foreach_get("vertices", edges)
    edges = edges.reshape(-1, 2)
    n = len(me.vertices)
    count = np.bincount(edges.reshape(-1), minlength=n).astype(float)
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    pinned = np.array([v.is_boundary for v in bm.verts])
    bm.free()
    p = coords(obj)
    for _ in range(iterations):
        for f in (lam, mu):
            acc = np.zeros_like(p)
            np.add.at(acc, edges[:, 0], p[edges[:, 1]])
            np.add.at(acc, edges[:, 1], p[edges[:, 0]])
            delta = acc / np.maximum(count, 1)[:, None] - p
            delta[pinned] = 0
            if mask is not None:
                delta *= mask[:, None]
            p = p + f * delta
    set_coords(obj, p)


def rigid_guard(obj, hand: Hand, guard: np.ndarray):
    """The knuckle guard is moulded: its vertices follow the hand bone only,
    so it does not stretch as the fingers close."""
    names, w = group_weights(obj)
    hand_bone = f"DEF-hand.{hand.side}"
    if hand_bone not in names:
        obj.vertex_groups.new(name=hand_bone)
        names, w = group_weights(obj)
    p = coords(obj)
    _, wpos, _ = hand.local(p)
    # Only the part behind the knuckle line: in front of it the plate rides on
    # the knuckles, which bend with the fingers.
    k = guard * smoothstep(-0.002, -0.009, wpos - hand.knuckle_w(hand.local(p)[0]))
    target = np.zeros_like(w)
    target[:, names.index(hand_bone)] = 1.0
    w = w * (1 - k[:, None]) + target * k[:, None]
    for col, name in enumerate(names):
        g = obj.vertex_groups[name]
        idx = np.nonzero(w[:, col] > 1e-4)[0]
        g.remove(list(range(len(p))))
        for i in idx:
            g.add([int(i)], float(w[i, col]), "REPLACE")


def paint_panels(obj, rows: np.ndarray):
    """Per-vertex panel properties for the high-detail material, one row of
    (albedo, roughness, leather, velcro[, knit]) per vertex: albedo and
    roughness go in colour attribute "panel", the leather, velcro, and knit
    masks in "mask"."""
    me = obj.data
    for name, cols in (("panel", (0, 1)), ("mask", (2, 3, 4))):
        attr = me.color_attributes.new(name, "FLOAT_COLOR", "POINT")
        rgba = np.zeros((len(rows), 4))
        for k, col in enumerate(cols):
            if col < rows.shape[1]:
                rgba[:, k] = rows[:, col]
        rgba[:, 3] = 1.0
        attr.data.foreach_set("color", rgba.reshape(-1))


# --- The sleeve ---------------------------------------------------------------------

# Per-vertex properties of the sleeve's high-detail source: (albedo, roughness,
# leather, velcro); the sleeve is ripstop, with thread at the seams and a
# hook-and-loop cuff tab.
SLEEVE_PANELS = {
    "ripstop": (0.5, 0.86, 0.0, 0.0),
    "thread": (0.6, 0.9, 0.0, 0.0),
    "velcro": (0.3, 0.95, 0.0, 1.0),
}


def quiet_pattern(p: np.ndarray, seed: int) -> np.ndarray:
    """A low-contrast camouflage, as a factor on the cloth's albedo: three
    tones within a sixth of each other in patches a few centimetres across. It
    breaks up bare cloth close by and averages back to the team's colour at
    range, where only the colour may speak."""
    warp = np.column_stack([lattice(p, 60.0, seed + k) - 0.5 for k in (40, 41, 42)]) * 0.02
    q = p + warp
    a = lattice(q, 26.0, seed + 50) * 0.65 + lattice(q, 62.0, seed + 51) * 0.35
    b = lattice(q, 34.0, seed + 52) * 0.6 + lattice(q, 90.0, seed + 53) * 0.4
    return 1.0 - 0.2 * smoothstep(0.53, 0.56, a) + 0.13 * smoothstep(0.6, 0.63, b) * smoothstep(0.55, 0.52, a)


def arm_radius(tree, centre: Vector, axis: Vector, up: Vector, segments: int) -> list[float]:
    """Distance from the arm's axis to its skin, around the arm."""
    axis = axis.normalized()
    u = (up - axis * up.dot(axis)).normalized()
    v = axis.cross(u)
    out = []
    for i in range(segments):
        t = 2 * math.pi * i / segments
        d = u * math.cos(t) + v * math.sin(t)
        hit = tree.ray_cast(centre + d * 0.2, -d, 0.2)[0]
        out.append(min((hit - centre).length, 0.065) if hit is not None else 0.05)
    return out


def sleeve(human, frames: dict, side: str, ease: float = 0.012, slack: float = 0.06, bunch: float = 0.34, frames_to_run: int = 60):
    """The game sleeve and its high-detail source for one arm."""
    from mathutils.bvhtree import BVHTree

    hand = Hand(frames, side)
    shoulder = Vector(tuple(frames[f"DEF-upper_arm.{side}"][0]))
    wrist = Vector(tuple(hand.wrist))
    arm = Vector(tuple(hand.arm))
    up = Vector((0, 0, 1))
    me = human.data
    mw = human.matrix_world
    tree = BVHTree.FromPolygons([mw @ v.co for v in me.vertices], [list(p.vertices) for p in me.polygons])

    start = shoulder - arm * 0.03
    end = wrist - arm * CUFF
    length = (end - start).length
    segs = 56
    rings = max(24, int(length / 0.006))
    verts = []
    for r in range(rings):
        t = r / (rings - 1)
        c = start + (end - start) * t
        radii = arm_radius(tree, c, arm, up, segs)
        # Loose along the arm; the cuff is a firm band over the glove's gauntlet.
        e = ease + (0.0068 - ease) * float(smoothstep(0.045, 0.027, (1.0 - t) * length))
        u = (up - arm * up.dot(arm)).normalized()
        v = arm.cross(u)
        for i in range(segs):
            a = 2 * math.pi * i / segs
            d = u * math.cos(a) + v * math.sin(a)
            verts.append(c + d * (radii[i] + e))
    faces = []
    for r in range(rings - 1):
        for i in range(segs):
            j = (i + 1) % segs
            faces.append((r * segs + i, r * segs + j, (r + 1) * segs + j, (r + 1) * segs + i))
    mesh = bpy.data.meshes.new(f"sleeve_{side}")
    mesh.from_pydata([tuple(v) for v in verts], [], faces)
    mesh.validate()
    obj = bpy.data.objects.new(f"sleeve_{side}", mesh)
    bpy.context.scene.collection.objects.link(obj)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    # Outward: the first face's normal should point away from the axis.
    bm.faces.ensure_lookup_table()
    f0 = bm.faces[0]
    f0.normal_update()
    axis_pt = start + arm * (f0.calc_center_median() - start).dot(arm)
    if f0.normal.dot(f0.calc_center_median() - axis_pt) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    bm.to_mesh(obj.data)
    bm.free()

    # The forearm's last 15 cm is cut longer and pushed back up, so the
    # sleeve bunches above the cuff the way a sleeve pushed against a glove
    # does.
    cuff_rings = int(math.ceil(0.027 / (length / (rings - 1))))
    simulate(obj, human, rings, segs, slack, bunch, frames_to_run, cuff_rings, axis=arm, length=length)
    shade_smooth(obj)

    # A UV map: one island per sleeve, cut along the underside.
    uv = obj.data.uv_layers.new(name="UVMap")
    loops = obj.data.loops
    for poly in obj.data.polygons:
        for li in poly.loop_indices:
            vi = loops[li].vertex_index
            r, i = divmod(vi, segs)
            # Seam at i = 0 (the first segment): faces wrapping round use segs.
            if i == 0 and any(divmod(loops[k].vertex_index, segs)[1] == segs - 1 for k in poly.loop_indices):
                i = segs
            uv.data[li].uv = (i / segs * 0.3, r / (rings - 1))
    high = duplicate(obj, f"sleeve_high_{side}")
    tuck_boundary(obj, 0.0022, back=0.012)
    # What the decimation may thin: everything but the cuff's edge.
    keep = obj.vertex_groups.new(name="keep")
    from_end = (np.array(tuple(end)) - coords(obj)) @ np.array(tuple(arm))
    keep.add([int(i) for i in np.nonzero(from_end > 0.014)[0]], 1.0, "REPLACE")
    subdivide(high, 2)
    detail_sleeve(high, hand, start, end, arm)
    tuck_boundary(high, 0.0022, back=0.012)
    shade_smooth(high)
    for o in (obj, high):
        o["role"] = "uniform"
        o["material"] = "sleeve"
        o["group"] = 0
        o["bones"] = [f"DEF-upper_arm.{side}", f"DEF-forearm.{side}", f"DEF-shoulder.{side}"]
    # The game sleeve is the cloth decimated, which moves its sharp folds by
    # more than a glove's reach: rays reach further, as the shirt's do (with
    # the glove's 4.5 mm, they missed near the cuff and left the albedo and
    # occlusion black there).
    high["cage"] = 0.004
    high["ray"] = 0.01
    log(f"sleeve {side}: {len(obj.data.polygons)} faces, high {len(high.data.polygons)}")
    return obj, high


def simulate(obj, human, rings: int, segs: int, slack: float, bunch: float, frames_to_run: int, cuff_rings: int = 2,
             axis=None, length: float = 0.0, reach: float = 0.15):
    """Cloth relaxing `slack` longer than the arm, pinned at the shoulder and
    along the cuff band, so it buckles into folds against the arm
    (blender_cloth). The last `reach` above the cuff is cut `bunch` times
    `reach` longer and the cuff pushed home over the glove while only that
    part is free and its weight pulls toward the cuff, so the sleeve stacks
    up above the cuff. (A shrink vertex group did this before; Blender 4.3
    ignores it.)"""
    import blender_cloth

    n = rings * segs
    ring = np.arange(n) // segs
    pin = np.zeros(n)
    pin[: segs * 2] = 1.0
    pin[(rings - cuff_rings) * segs:] = 1.0
    free = 1.0 - pin
    d = blender_cloth.Drape(obj, 0, obj.name)
    start = coords(obj)
    goal = np.full_like(start, np.nan)
    passes = [{"free": free, "slack": slack, "frames": frames_to_run}]
    if axis is not None and bunch > 0:
        a = np.array(tuple(axis))
        from_cuff = (rings - 1 - ring) / max(rings - 1, 1) * length
        k = np.clip((reach - from_cuff) / reach, 0.0, 1.0) ** 3
        cuff = ring >= rings - cuff_rings
        goal[cuff] = start[cuff]
        start = start + np.outer(k * bunch * reach, a)
        zone = smoothstep(reach + 0.04, reach, from_cuff)
        passes.append({"free": free * zone, "frames": frames_to_run, "goal": goal, "gravity": 60.0, "down": a})
        passes.append({"free": free, "frames": frames_to_run // 2})
    d.run(start, passes, blender_cloth.FP_RIPSTOP, seed=1, collider=human)
    set_coords(obj, coords(d.sim))
    d.free()


def detail_sleeve(high, hand: Hand, start: Vector, end: Vector, arm: Vector):
    """A felled seam down the underside, a double-stitched hem at the cuff,
    and a hook-and-loop cuff tab, as geometry on the subdivided cloth."""
    p, n = coords(high), vertex_normals(high)
    s = np.array(tuple(start))
    a = np.array(tuple(arm))
    along = (p - s) @ a
    length = (Vector(tuple(end)) - start).length
    from_cuff = length - along
    c = s + np.outer(along, a)
    r = p - c
    rdir = r / np.maximum(np.linalg.norm(r, axis=1, keepdims=True), 1e-9)
    down = rdir @ np.array([0.0, 0.0, -1.0])
    front = rdir @ np.array([0.0, -1.0, 0.0])
    disp = np.zeros(len(p))
    thread = np.zeros(len(p))
    # Felled seam on the underside: two ridges and a groove, stitched.
    seam = np.exp(-(((down - 0.985) / 0.01) ** 2))
    disp += seam * 0.0004
    dash = (np.cos(along * 2 * math.pi / 0.003) > 0.2).astype(float)
    side_stitch = np.exp(-(((down - 0.97) / 0.004) ** 2))
    disp -= side_stitch * dash * 0.0002
    thread += side_stitch * dash
    # Cuff: a turned hem 25 mm deep, stitched twice.
    hem = smoothstep(0.027, 0.024, from_cuff)
    disp += hem * 0.0008
    ang = np.arctan2(front, down)
    for d in (0.004, 0.021):
        line = np.exp(-(((from_cuff - d) / 0.0004) ** 2))
        dash = (np.cos(ang * 110) > 0.0).astype(float)
        disp -= line * dash * 0.0002
        thread += line * dash
    # The cuff tab over the back of the wrist (+Z in the rest pose).
    up = rdir @ np.array([0.0, 0.0, 1.0])
    tab = smoothstep(0.03, 0.026, from_cuff) * smoothstep(0.004, 0.007, from_cuff) * smoothstep(0.55, 0.7, up)
    disp += tab * 0.0016
    thread = np.clip(thread, 0, 1)
    seed = 60 if hand.side == "L" else 80
    # Small creases between the simulated folds, across the arm.
    lines = np.column_stack([along, ang * 0.045, np.zeros(len(p))])
    loose = 1.0 - hem
    disp += loose * (folds(lines, (75.0, 24.0, 1.0), seed) - 0.5) * 0.0011
    disp += loose * (folds(p, 130.0, seed + 3) - 0.5) * 0.0004
    set_coords(high, p + n * disp[:, None])
    rows = np.tile(np.array(SLEEVE_PANELS["ripstop"]), (len(p), 1))
    rows[:, 0] *= quiet_pattern(p, 5)
    for name, weight in (("velcro", tab), ("thread", thread * 0.8)):
        rows += (np.array(SLEEVE_PANELS[name]) - rows) * weight[:, None]
    # Dust and sweat in patches, grime toward the cuff, the hem's edge rubbed.
    patch = lattice(p, 30.0, seed + 8) * 0.6 + lattice(p, 95.0, seed + 9) * 0.4
    rows[:, 0] *= 1.0 + 0.2 * (patch - 0.5) - 0.16 * smoothstep(0.09, 0.02, from_cuff) * patch
    rows[:, 0] *= 1.0 + 0.2 * smoothstep(0.0022, 0.0004, from_cuff)
    paint_panels(high, rows)


# --- Baking -------------------------------------------------------------------------


# A scanned plain-weave nylon (ambientCG Fabric075, CC0): its directory, set by
# blender_characters.main from the kit's assets. About 12 cm across.
FABRIC_SCAN: str | None = None
FABRIC_TILE = 0.12
# The tile's size on the first-person glove (a finer stretch weave) and sleeve.
FP_FABRIC_TILE = {"glove": 0.09, "sleeve": 0.17}


def gear_material(name: str) -> bpy.types.Material:
    """The high-detail material of the plate carrier and pouches
    (tools/blender_vest.py): the scanned nylon weave's relief, mottling, and
    roughness on cloth; a ribbed weave on webbing and elastic; hook-and-loop
    fields; smooth moulded hardware. Albedo and roughness come from colour
    attribute "panel", the hard, hook-and-loop, and ribbed masks from "mask".
    Emission = albedo for the albedo bake."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nodes, links = nt.nodes, nt.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    links.new(bsdf.outputs[0], out.inputs[0])

    def attr(layer):
        n = nodes.new("ShaderNodeVertexColor")
        n.layer_name = layer
        sep = nodes.new("ShaderNodeSeparateColor")
        links.new(n.outputs["Color"], sep.inputs[0])
        return sep.outputs

    def math_node(op, a, b=0.0):
        n = nodes.new("ShaderNodeMath")
        n.operation = op
        for sock, val in ((n.inputs[0], a), (n.inputs[1], b)):
            if isinstance(val, bpy.types.NodeSocket):
                links.new(val, sock)
            else:
                sock.default_value = val
        return n.outputs[0]

    panel, mask = attr("panel"), attr("mask")
    hard, velcro, rib = mask[0], mask[1], mask[2]
    coord = nodes.new("ShaderNodeTexCoord").outputs["Object"]
    scan_vec = nodes.new("ShaderNodeMapping")
    scan_vec.inputs["Scale"].default_value = (1 / FABRIC_TILE,) * 3
    links.new(coord, scan_vec.inputs["Vector"])

    def scan(suffix, fallback):
        if not FABRIC_SCAN:
            return fallback
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(f"{FABRIC_SCAN}/Fabric075_2K-JPG_{suffix}.jpg", check_existing=True)
        tex.image.colorspace_settings.name = "Non-Color"
        tex.projection = "BOX"
        tex.projection_blend = 0.3
        links.new(scan_vec.outputs[0], tex.inputs["Vector"])
        bw = nodes.new("ShaderNodeRGBToBW")
        links.new(tex.outputs["Color"], bw.inputs[0])
        return bw.outputs[0]

    grit = nodes.new("ShaderNodeTexNoise")
    grit.inputs["Scale"].default_value = 900.0
    links.new(coord, grit.inputs["Vector"])
    weave_h = scan("Displacement", grit.outputs["Fac"])
    weave_lum = scan("Color", None)
    weave_rough = scan("Roughness", None)
    # Webbing and elastic: a fine twill of ribs across the strip.
    ribs = nodes.new("ShaderNodeTexWave")
    ribs.wave_type = "BANDS"
    ribs.bands_direction = "DIAGONAL"
    ribs.inputs["Scale"].default_value = 700.0
    links.new(coord, ribs.inputs["Vector"])
    hook = nodes.new("ShaderNodeTexNoise")
    hook.inputs["Scale"].default_value = 2600.0
    links.new(coord, hook.inputs["Vector"])
    fine = nodes.new("ShaderNodeTexNoise")
    fine.inputs["Scale"].default_value = 400.0
    links.new(coord, fine.inputs["Vector"])
    cloth = math_node("MULTIPLY", math_node("SUBTRACT", 1.0, hard), math_node("SUBTRACT", 1.0, velcro))
    plain = math_node("MULTIPLY", cloth, math_node("SUBTRACT", 1.0, rib))
    height = math_node("MULTIPLY", weave_h, plain)
    height = math_node("ADD", height, math_node("MULTIPLY", ribs.outputs["Fac"], math_node("MULTIPLY", rib, cloth)))
    height = math_node("ADD", height, math_node("MULTIPLY", hook.outputs["Fac"], velcro))
    height = math_node("ADD", height, math_node("MULTIPLY", math_node("MULTIPLY", fine.outputs["Fac"], 0.3), hard))
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.22
    bump.inputs["Distance"].default_value = 0.0004
    links.new(height, bump.inputs["Height"])
    links.new(bump.outputs[0], bsdf.inputs["Normal"])
    # Albedo: the panel's value, mottled by the scanned weave on plain cloth,
    # darker in the ribs' recesses.
    albedo = panel[0]
    if weave_lum is not None:
        mottle = math_node("ADD", 1.0, math_node("MULTIPLY", math_node("SUBTRACT", math_node("DIVIDE", weave_lum, 0.297), 1.0),
                                                 math_node("MULTIPLY", plain, 0.3)))
        albedo = math_node("MULTIPLY", albedo, mottle)
    albedo = math_node("MULTIPLY", albedo, math_node("SUBTRACT", 1.0, math_node("MULTIPLY", math_node("MULTIPLY", ribs.outputs["Fac"], rib), 0.08)))
    rough = panel[1]
    if weave_rough is not None:
        rough = math_node("ADD", rough, math_node("MULTIPLY", math_node("SUBTRACT", weave_rough, 0.763), math_node("MULTIPLY", plain, 1.5)))
    comb = nodes.new("ShaderNodeCombineColor")
    for i in range(3):
        links.new(albedo, comb.inputs[i])
    links.new(comb.outputs[0], bsdf.inputs["Base Color"])
    links.new(comb.outputs[0], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 1.0
    links.new(rough, bsdf.inputs["Roughness"])
    return m


def high_material(name: str, kind: str) -> bpy.types.Material:
    """The high-detail mesh's material: panel albedo and roughness from its
    colour attributes, fine weave or leather grain as bump, emission = albedo
    for the albedo bake."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nodes, links = nt.nodes, nt.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    links.new(bsdf.outputs[0], out.inputs[0])
    panel = nodes.new("ShaderNodeVertexColor")
    panel.layer_name = "panel"
    mask = nodes.new("ShaderNodeVertexColor")
    mask.layer_name = "mask"
    sep = nodes.new("ShaderNodeSeparateColor")
    links.new(panel.outputs["Color"], sep.inputs[0])
    msep = nodes.new("ShaderNodeSeparateColor")
    links.new(mask.outputs["Color"], msep.inputs[0])
    coord = nodes.new("ShaderNodeTexCoord").outputs["Object"]

    def math_node(op, a, b):
        n = nodes.new("ShaderNodeMath")
        n.operation = op
        for sock, val in ((n.inputs[0], a), (n.inputs[1], b)):
            if isinstance(val, bpy.types.NodeSocket):
                links.new(val, sock)
            else:
                sock.default_value = val
        return n.outputs[0]

    # Fabric: a fine knit (stretch back panel) or ripstop (sleeves).
    weave = nodes.new("ShaderNodeTexWave")
    weave.wave_type = "BANDS"
    weave.inputs["Scale"].default_value = 900.0 if kind == "glove" else 520.0
    weave.inputs["Distortion"].default_value = 1.5
    weave.inputs["Detail"].default_value = 1.0
    links.new(coord, weave.inputs["Vector"])
    grid = nodes.new("ShaderNodeTexWave")
    grid.wave_type = "BANDS"
    grid.bands_direction = "Y"
    grid.inputs["Scale"].default_value = 900.0 if kind == "glove" else 520.0
    links.new(coord, grid.inputs["Vector"])
    fabric = math_node("MULTIPLY", math_node("ADD", weave.outputs["Fac"], grid.outputs["Fac"]), 0.5)
    weave_lum = None
    if kind in ("glove", "sleeve") and FABRIC_SCAN:
        # The first-person cloth takes a scanned nylon weave: at the arms'
        # five texels a millimetre a drawn wave aliased into rings like wood
        # grain.
        size = nodes.new("ShaderNodeMapping")
        size.inputs["Scale"].default_value = (1 / FP_FABRIC_TILE[kind],) * 3
        links.new(coord, size.inputs["Vector"])

        def scan(suffix):
            tex = nodes.new("ShaderNodeTexImage")
            tex.image = bpy.data.images.load(f"{FABRIC_SCAN}/Fabric075_2K-JPG_{suffix}.jpg", check_existing=True)
            tex.image.colorspace_settings.name = "Non-Color"
            tex.projection = "BOX"
            tex.projection_blend = 0.3
            links.new(size.outputs[0], tex.inputs["Vector"])
            bw = nodes.new("ShaderNodeRGBToBW")
            links.new(tex.outputs["Color"], bw.inputs[0])
            return bw.outputs[0]

        fabric = scan("Displacement")
        weave_lum = math_node("DIVIDE", scan("Color"), 0.297)
    elif kind in ("sleeve", "shirt", "boot", "trousers"):
        # Ripstop: a heavier thread every 6 mm both ways.
        rip = nodes.new("ShaderNodeTexBrick")
        rip.inputs["Scale"].default_value = 160.0
        rip.inputs["Mortar Size"].default_value = 0.08
        rip.inputs["Brick Width"].default_value = 1.0
        rip.inputs["Row Height"].default_value = 1.0
        rip.offset = 0.0
        links.new(coord, rip.inputs["Vector"])
        fabric = math_node("ADD", math_node("MULTIPLY", fabric, 0.6), math_node("MULTIPLY", math_node("SUBTRACT", 1.0, rip.outputs["Fac"]), 0.8))
    if kind in ("shirt", "boot", "trousers"):
        # The third-person atlas has texels of about 1.5 mm, where a weave
        # only aliases into a grid: the sleeves keep the ripstop's heavier
        # threads, and the torso's knit is a soft grain.
        grit = nodes.new("ShaderNodeTexNoise")
        grit.inputs["Scale"].default_value = 300.0
        grit.inputs["Detail"].default_value = 1.0
        links.new(coord, grit.inputs["Vector"])
        knit_w = msep.outputs[2]
        threads = math_node("SUBTRACT", 1.0, rip.outputs["Fac"])
        fabric = math_node("ADD", math_node("MULTIPLY", math_node("ADD", math_node("MULTIPLY", threads, 0.7),
                                                                   math_node("MULTIPLY", grit.outputs["Fac"], 0.3)),
                                                         math_node("SUBTRACT", 1.0, knit_w)),
                           math_node("MULTIPLY", grit.outputs["Fac"], knit_w))
    grain = nodes.new("ShaderNodeTexVoronoi")
    grain.inputs["Scale"].default_value = 1500.0
    links.new(coord, grain.inputs["Vector"])
    velcro = nodes.new("ShaderNodeTexNoise")
    velcro.inputs["Scale"].default_value = 2600.0
    links.new(coord, velcro.inputs["Vector"])
    leather_w = msep.outputs[0]
    velcro_w = msep.outputs[1]
    height = math_node("ADD", math_node("MULTIPLY", fabric, math_node("SUBTRACT", 1.0, leather_w)),
                       math_node("MULTIPLY", grain.outputs["Distance"], leather_w))
    height = math_node("ADD", math_node("MULTIPLY", height, math_node("SUBTRACT", 1.0, velcro_w)),
                       math_node("MULTIPLY", velcro.outputs["Fac"], velcro_w))
    bump = nodes.new("ShaderNodeBump")
    # Leather grain reads; the knit and ripstop stay a texture, not a grid.
    strength = math_node("ADD", 0.06 if kind in ("shirt", "boot", "trousers") else 0.3, math_node("MULTIPLY", leather_w, 0.05))
    links.new(strength, bump.inputs["Strength"])
    bump.inputs["Distance"].default_value = 0.0004
    links.new(height, bump.inputs["Height"])
    links.new(bump.outputs[0], bsdf.inputs["Normal"])
    # Albedo: the panel's value, a touch darker in the weave's recesses.
    contrast = 0.08 if kind in ("shirt", "boot", "trousers") else 0.18
    shade = math_node("ADD", 1.0 - contrast * 0.8, math_node("MULTIPLY", height, contrast))
    albedo = math_node("MULTIPLY", sep.outputs[0], shade)
    if weave_lum is not None:
        plain = math_node("MULTIPLY", math_node("SUBTRACT", 1.0, leather_w), math_node("SUBTRACT", 1.0, velcro_w))
        mottle = math_node("ADD", 1.0, math_node("MULTIPLY", math_node("SUBTRACT", weave_lum, 1.0), math_node("MULTIPLY", plain, 0.6)))
        albedo = math_node("MULTIPLY", albedo, mottle)
    if kind == "trousers":
        # Dirt worked in from the boots up to the knee, patchy, and a little
        # at the seat and knees (rest-pose height in metres).
        zs = nodes.new("ShaderNodeSeparateXYZ")
        links.new(coord, zs.inputs[0])
        patch = nodes.new("ShaderNodeTexNoise")
        patch.inputs["Scale"].default_value = 9.0
        links.new(coord, patch.inputs["Vector"])
        low = math_node("DIVIDE", math_node("SUBTRACT", 0.6, zs.outputs[2]), 0.6)
        low = math_node("MINIMUM", math_node("MAXIMUM", low, 0.0), 1.0)
        dirt = math_node("MULTIPLY", math_node("POWER", low, 1.6), math_node("ADD", 0.45, math_node("MULTIPLY", patch.outputs["Fac"], 0.9)))
        albedo = math_node("MULTIPLY", albedo, math_node("SUBTRACT", 1.0, math_node("MULTIPLY", dirt, 0.3)))
    if kind == "boot":
        # Dirt worked into the boot, darkest at the welt and fading up the
        # shaft, and pale dust right at the sole (rest-pose height in metres).
        zs = nodes.new("ShaderNodeSeparateXYZ")
        links.new(coord, zs.inputs[0])
        patch = nodes.new("ShaderNodeTexNoise")
        patch.inputs["Scale"].default_value = 14.0
        links.new(coord, patch.inputs["Vector"])
        low = math_node("DIVIDE", math_node("SUBTRACT", 0.2, zs.outputs[2]), 0.2)
        low = math_node("MINIMUM", math_node("MAXIMUM", low, 0.0), 1.0)
        dirt = math_node("MULTIPLY", math_node("POWER", low, 1.5), math_node("ADD", 0.4, math_node("MULTIPLY", patch.outputs["Fac"], 0.9)))
        albedo = math_node("MULTIPLY", albedo, math_node("SUBTRACT", 1.0, math_node("MULTIPLY", dirt, 0.22)))
        sole = math_node("DIVIDE", math_node("SUBTRACT", 0.045, zs.outputs[2]), 0.045)
        sole = math_node("MULTIPLY", math_node("MINIMUM", math_node("MAXIMUM", sole, 0.0), 1.0), patch.outputs["Fac"])
        albedo = math_node("ADD", albedo, math_node("MULTIPLY", math_node("SUBTRACT", 0.55, albedo), math_node("MULTIPLY", sole, 0.5)))
    comb = nodes.new("ShaderNodeCombineColor")
    for i in range(3):
        links.new(albedo, comb.inputs[i])
    links.new(comb.outputs[0], bsdf.inputs["Base Color"])
    links.new(comb.outputs[0], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 1.0
    links.new(sep.outputs[1], bsdf.inputs["Roughness"])
    return m


PASSES = (("albedo", "EMIT"), ("normal", "NORMAL"), ("rough", "ROUGHNESS"), ("ao", "AO"))


def target_image(objs, img):
    """Makes `img` the bake target of every material on `objs`."""
    for o in objs:
        for m in o.data.materials:
            nt = m.node_tree
            node = nt.nodes.get("bake_target") or nt.nodes.new("ShaderNodeTexImage")
            node.name = "bake_target"
            node.image = img
            nt.nodes.active = node


def read_pixels(img) -> np.ndarray:
    w, h = img.size
    a = np.zeros(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(h, w, 4)


def coverage(objs, size: int) -> np.ndarray:
    """Where `objs` have atlas texels (no margin): an emission bake of white."""
    img = bpy.data.images.new("hl_coverage", size, size, alpha=False, is_data=True)
    target_image(objs, img)
    saved = []
    for m in {m for o in objs for m in o.data.materials}:
        bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        links = [lk.from_socket for lk in bsdf.inputs["Emission Color"].links]
        for lk in list(bsdf.inputs["Emission Color"].links):
            m.node_tree.links.remove(lk)
        saved.append((m, bsdf, links, tuple(bsdf.inputs["Emission Color"].default_value), bsdf.inputs["Emission Strength"].default_value))
        bsdf.inputs["Emission Color"].default_value = (1, 1, 1, 1)
        bsdf.inputs["Emission Strength"].default_value = 1.0
    for o in bpy.context.selected_objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.context.scene.cycles.samples = 1
    bpy.ops.object.bake(type="EMIT", uv_layer="atlas", use_clear=True, margin=0)
    for m, bsdf, links, colour, strength in saved:
        for src in links:
            m.node_tree.links.new(src, bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Color"].default_value = colour
        bsdf.inputs["Emission Strength"].default_value = strength
    out = read_pixels(img)[..., 0] > 0.5
    bpy.data.images.remove(img)
    return out


def dilate(mask: np.ndarray, px: int) -> np.ndarray:
    out = mask.copy()
    for _ in range(px):
        grown = out.copy()
        grown[1:] |= out[:-1]
        grown[:-1] |= out[1:]
        grown[:, 1:] |= out[:, :-1]
        grown[:, :-1] |= out[:, 1:]
        out = grown
    return out


CONTACT_DISTANCE = 0.05


def contact_shadow(pairs: list, lows: list, highs: list, size: int, ao_samples: int, result: dict):
    """Deepens the occlusion of the cloth that asks for it (`contact` on its
    high-detail mesh: the exponent) by a second occlusion bake that only looks
    `CONTACT_DISTANCE` away: the crease where a plate, strap, belt, or band
    sits on the cloth, and the inside of its own folds. The first bake looks
    to infinity, so it only shades broadly; this one draws the tight dark line
    a kit's edge makes on the cloth under it."""
    chosen = [(lo, hi) for lo, hi in pairs if hi.get("contact")]
    if not chosen:
        return
    scene = bpy.context.scene
    before = scene.world
    world = bpy.data.worlds.new("hl_contact_world")
    world.light_settings.distance = CONTACT_DISTANCE
    scene.world = world
    img = bpy.data.images.new("hl_contact", size, size, alpha=False, float_buffer=False, is_data=True)
    img.colorspace_settings.name = "Non-Color"
    scene.cycles.samples = ao_samples
    target_image(lows, img)
    for k, (lo, hi) in enumerate(chosen):
        for other in highs:
            other.hide_render = other is not hi
        show_only(lo, lows)
        for o in bpy.context.selected_objects:
            o.select_set(False)
        lo.select_set(True)
        hi.select_set(True)
        bpy.context.view_layer.objects.active = lo
        bpy.ops.object.bake(type="AO", uv_layer="atlas", use_selected_to_active=True, cage_extrusion=hi.get("cage", 0.0018),
                            max_ray_distance=hi.get("ray", 0.0045), use_clear=k == 0, margin=16)
    for other in lows:
        other.visible_camera = other.visible_diffuse = other.visible_glossy = True
        other.visible_shadow = other.visible_transmission = other.visible_volume_scatter = True
    contact = read_pixels(img)
    ao = result["ao"]
    for lo, hi in chosen:
        mask = dilate(coverage([lo], size), 8)
        ao[mask, :3] = ao[mask, :3] * np.clip(contact[mask, :3], 0.0, 1.0) ** float(hi["contact"])
    scene.world = before
    bpy.data.worlds.remove(world)
    bpy.data.images.remove(img)
    log(f"contact shadow baked on {', '.join(lo.name for lo, _ in chosen)}")


def batched(pairs: list) -> tuple[list, list]:
    """The kit's many small pieces joined into a few pairs, so the bake runs
    a dozen times and not a hundred. Pieces share a batch only when they stand
    further apart than any bake ray reaches, so none picks up its neighbour's
    detail. Returns (pairs to bake, joined objects to delete after)."""
    out, batches = [], []
    for lo, hi in pairs:
        if hi.get("kind") != "gear":
            out.append((lo, hi))
            continue
        co = np.vstack([coords(lo), coords(hi)])
        box = (co.min(axis=0), co.max(axis=0))
        gap = 2.0 * max(hi.get("cage", 0.0018), 0.004) + hi.get("ray", 0.0045)
        settings = (hi.get("cage", 0.0018), hi.get("ray", 0.0045), hi.get("contact", 0.0))
        for batch in batches:
            if batch["settings"] == settings and all(np.any(box[0] > b[1] + gap) or np.any(box[1] < b[0] - gap) for b in batch["boxes"]):
                break
        else:
            batch = {"settings": settings, "boxes": [], "pairs": []}
            batches.append(batch)
        batch["boxes"].append(box)
        batch["pairs"].append((lo, hi))
    temporary = []
    for k, batch in enumerate(batches):
        joined = []
        for which in (0, 1):
            copies = [duplicate(q[which], f"batch_{k}_{which}") for q in batch["pairs"]]
            for o in bpy.context.selected_objects:
                o.select_set(False)
            for o in copies:
                o.hide_render = o.hide_viewport = False
                o.select_set(True)
            bpy.context.view_layer.objects.active = copies[0]
            if len(copies) > 1:
                bpy.ops.object.join()
            joined.append(bpy.context.view_layer.objects.active)
        lo, hi = joined
        hi["kind"] = "gear"
        hi["cage"], hi["ray"], contact = batch["settings"]
        if contact:
            hi["contact"] = contact
        # The pieces it stands for are not drawn while it is.
        lo["stands_for"] = [q[0].name for q in batch["pairs"]]
        temporary += joined
        out.append((lo, hi))
    log(f"{len(pairs)} pairs baked in {len(out)} rounds")
    return out, temporary


def show_only(lo, lows: list):
    """Hides `lo` (and, for a batch, the pieces it stands for) from every ray
    but the bake's own, and shows the other game meshes."""
    own = {lo.name, *lo.get("stands_for", [])}
    for other in lows:
        drawn = other.name not in own and not other.get("stands_for")
        other.visible_camera = other.visible_diffuse = other.visible_glossy = drawn
        other.visible_shadow = other.visible_transmission = other.visible_volume_scatter = drawn


def bake_pairs(pairs: list, parts: list, size: int, ao_samples: int) -> dict[str, np.ndarray]:
    """Bakes each high-detail mesh onto its game mesh's "atlas" UVs. Returns
    the baked maps and the mask of texels they own: the game meshes' texels
    and their margin, but never another part's texels."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    every = pairs
    pairs, temporary = batched(pairs)
    lows = [lo for lo, _ in every] + [lo for lo, _ in pairs if lo.get("stands_for")]
    highs = [hi for _, hi in every] + [hi for _, hi in pairs if hi in temporary]
    mine = coverage([lo for lo, _ in every], size)
    others = coverage([o for o in parts if o not in lows], size)
    result = {"mask": dilate(mine, 8) & ~(others & ~mine)}
    for hi in highs:
        hi.hide_render = False
        kind = hi.get("kind") or ("sleeve" if hi.name.startswith("sleeve") else "glove")
        hi.data.materials.clear()
        hi.data.materials.append(gear_material(f"high_{hi.name}") if kind == "gear" else high_material(f"high_{hi.name}", kind))
    for name, kind in PASSES:
        img = bpy.data.images.new(f"hl_{name}", size, size, alpha=False, float_buffer=False, is_data=name != "albedo")
        img.colorspace_settings.name = "sRGB" if name == "albedo" else "Non-Color"
        # Several samples per texel, so fine weave does not alias.
        scene.cycles.samples = ao_samples if kind == "AO" else 16
        target_image(lows, img)
        for k, (lo, hi) in enumerate(pairs):
            # One high-detail mesh in the scene at a time keeps Cycles' memory
            # down (each glove is 430,000 faces).
            for other in highs:
                other.hide_render = other is not hi
            # The game mesh lies on its high-detail mesh: hidden from rays,
            # or it occludes it (black occlusion wherever the detail dips
            # under the game mesh). Other pieces still occlude it.
            show_only(lo, lows)
            for o in bpy.context.selected_objects:
                o.select_set(False)
            lo.select_set(True)
            hi.select_set(True)
            bpy.context.view_layer.objects.active = lo
            bpy.ops.object.bake(
                type=kind,
                normal_space="TANGENT",
                uv_layer="atlas",
                use_selected_to_active=True,
                # Small, so rays between the fingers never reach the next
                # finger, unless the part asks for more (the shirt's folds).
                cage_extrusion=hi.get("cage", 0.0018),
                max_ray_distance=hi.get("ray", 0.0045),
                use_clear=k == 0,
                margin=16,
            )
        for other in lows:
            other.visible_camera = other.visible_diffuse = other.visible_glossy = True
            other.visible_shadow = other.visible_transmission = other.visible_volume_scatter = True
        log(f"baked high-to-low {name}")
        result[name] = read_pixels(img)
    contact_shadow(pairs, lows, highs, size, ao_samples, result)
    for o in temporary:
        bpy.data.objects.remove(o)
    pairs = every
    for _, hi in pairs:
        hi.hide_render = True
    # Occlusion baked in the rest pose can be wrong where the body parts
    # there (the thighs touch, and part as the soldier walks): those parts
    # keep at least `ao_floor` of the light.
    for lo, hi in pairs:
        floor = hi.get("ao_floor")
        if floor:
            region = hi.get("ao_floor_region")
            if region:
                # Only where the parts touch (the inner thighs): elsewhere the
                # kit's contact shadow on the cloth stays.
                xmax, zmin, zmax = region
                co = coords(lo)
                part = copy_faces(lo, (np.abs(co[:, 0]) < xmax) & (co[:, 2] > zmin) & (co[:, 2] < zmax), f"{lo.name}_floor")
                mask = dilate(coverage([part], size), 8)
                bpy.data.objects.remove(part)
            else:
                mask = dilate(coverage([lo], size), 8)
            ao = result["ao"]
            ao[mask, :3] = np.maximum(ao[mask, :3], floor)
            log(f"{lo.name}: occlusion floored at {floor}")
    return result


def boxed(a: np.ndarray, r: int) -> np.ndarray:
    """The image averaged over (2r+1)-texel squares."""
    for ax in (0, 1):
        ends = [np.repeat(np.take(a, [k], ax), r + (k == 0), ax) for k in (0, -1)]
        c = np.cumsum(np.concatenate([ends[0], a, ends[1]], ax), axis=ax, dtype=np.float64)
        n = a.shape[ax]
        a = (np.take(c, np.arange(2 * r + 1, 2 * r + 1 + n), ax) - np.take(c, np.arange(n), ax)) / (2 * r + 1)
    return a


def mended(image: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """A baked normal map without what draped cloth leaves in it: lone texels
    that hit the inside of a fold or a seam's crack take their neighbours'
    median, and places where most do (cloth crumpled into itself at the
    crotch and armpits) are smoothed out."""
    n = image[..., :3] * 2 - 1
    n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-6)
    steps = [(y, x) for r in (2, 4) for y in (-r, 0, r) for x in (-r, 0, r)]
    mid = np.median(np.stack([np.roll(n, s, (0, 1)) for s in steps]), axis=0)
    mid /= np.maximum(np.linalg.norm(mid, axis=2, keepdims=True), 1e-6)
    odd = ((n * mid).sum(axis=2) < 0.72) & mask
    crumpled = np.clip((boxed(odd.astype(np.float64), 6) - 0.12) / 0.15, 0, 1)[..., None]
    out = np.where(odd[..., None], mid, n)
    smooth = boxed(out * mask[..., None], 6) / np.maximum(boxed(mask[..., None].astype(np.float64), 6), 1e-6)
    out = out * (1 - crumpled) + (smooth * 0.6 + np.array([0, 0, 0.4])) * crumpled
    out /= np.maximum(np.linalg.norm(out, axis=2, keepdims=True), 1e-6)
    result = image.copy()
    result[mask, :3] = (out * 0.5 + 0.5)[mask]
    log(f"mended {odd.mean() * 100:.2f}% of the normal map")
    return result


def composite(baked: dict[str, np.ndarray], images: dict[str, bpy.types.Image], mend: bool = False):
    """Replaces the kit's regular bakes with the high-to-low bakes wherever a
    game glove or sleeve owns the texels."""
    mask = baked["mask"]
    if mend:
        baked["normal"] = mended(baked["normal"], mask)
    for name, _ in PASSES:
        img = images[name]
        a = read_pixels(img)
        a[mask] = baked[name][mask]
        img.pixels.foreach_set(a.reshape(-1))
        img.save()
        log(f"composited {name}: {mask.mean() * 100:.1f}% of the atlas from high-detail meshes")


def build(spec: dict, human, frames: dict, clothes: list = (), garments: list = ()):
    """Every glove and sleeve the kit asks for. Returns (game meshes, (game
    mesh, high-detail mesh) pairs). `garments` are pairs already made
    (blender_garments.py)."""
    lows, pairs = [lo for lo, _ in garments], list(garments)
    if spec.get("shirt"):
        import blender_wardrobe

        lo, hi = blender_wardrobe.combat_shirt(human, frames, **spec["shirt"])
        lows.append(lo)
        pairs.append((lo, hi))
    trousers = trousers_high = None
    if spec.get("trousers"):
        import blender_wardrobe

        trousers, trousers_high = blender_wardrobe.combat_trousers(human, frames, **spec["trousers"])
        lows.append(trousers)
        pairs.append((trousers, trousers_high))
    if spec.get("boots"):
        import blender_wardrobe

        # Boots over the fitted shoe, which is then dropped (see main in
        # blender_characters.py).
        template = next(o for o in clothes if o.get("source") == "boots")
        pants = None if garments else trousers or next(o for o in clothes if o.get("role") == "pants")
        for lo, hi in blender_wardrobe.combat_boots(template, pants, frames, pants_high=trousers_high, **spec["boots"]):
            lows.append(lo)
            pairs.append((lo, hi))
        template["drop"] = True
    for side in "LR":
        if spec.get("gloves"):
            lo, hi = glove(human, frames, side, spec.get("glove_tuck", 0.0))
            lows.append(lo)
            pairs.append((lo, hi))
        if spec.get("sleeves"):
            lo, hi = sleeve(human, frames, side, **spec.get("sleeve_settings", {}))
            lows.append(lo)
            pairs.append((lo, hi))
    for _, hi in pairs:
        hi.hide_render = True
        hi.hide_viewport = False
    # The game meshes keep their forms with fewer triangles: the bake carries
    # the rest.
    for lo in lows:
        if lo.name.startswith(("shirt", "boot", "trousers")):
            continue  # decimated once the gear has covered part of it (build_kit)
        ratio = spec.get("glove_ratio" if lo.name.startswith("glove") else "sleeve_ratio", 1.0)
        if ratio < 1.0:
            before = len(lo.data.polygons)
            mod = lo.modifiers.new("decimate", "DECIMATE")
            mod.ratio = ratio
            if "keep" in lo.vertex_groups:
                # The cuff's edge stays whole: thinned, it read as torn.
                mod.vertex_group = "keep"
            for o in bpy.context.selected_objects:
                o.select_set(False)
            lo.select_set(True)
            bpy.context.view_layer.objects.active = lo
            bpy.ops.object.modifier_apply(modifier=mod.name)
            if "keep" in lo.vertex_groups:
                lo.vertex_groups.remove(lo.vertex_groups["keep"])
            shade_smooth(lo)
            log(f"{lo.name}: {before} -> {len(lo.data.polygons)} faces")
    return lows, pairs
