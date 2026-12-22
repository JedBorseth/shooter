"""The soldier's shirt and trousers, draped as cloth on the soldier while they
raise their weapon (run inside Blender by tools/blender_characters.py).

A garment draped in the skeleton's T-pose has the folds of a man standing
with his arms out: once the game bends the elbows and knees, the cloth
stretches over them like rubber. Here the garment is cut long, the body moves
from the T-pose into the game's own aiming stance under it, and the cloth
solver settles it there: folds stack inside the elbows, pull from the crotch
to the knees, and blouse over the boots, where they are in play. Each vertex
is then carried back to the rest pose through its own bone weights
(linear-blend skinning, inverted), so in the game's aiming pose the skinned
mesh is the settled cloth again.

The pose is tools/soldier_pose.json: the skinning transforms of the game's
aiming soldier (rust/game/src/character/poser.rs), written by the same poser
that draws them.

The tailoring (pockets, seams, pads, collar) is tools/blender_wardrobe.py's,
laid over the settled cloth.
"""

from __future__ import annotations

import hashlib
import json
import math
import time
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix

import blender_hilo as hl
import blender_wardrobe as wear

smoothstep = hl.smoothstep
POSE = Path(__file__).resolve().parent / "soldier_pose.json"
# Where settled cloth is kept between builds (the solver takes minutes).
CACHE: Path | None = None


def log(*args):
    print("[garments]", *args, flush=True)


def palette(pose: str = "aim") -> dict[str, np.ndarray]:
    """Each bone's skinning transform in the pose, in Blender's axes."""
    data = json.loads(POSE.read_text())[pose]
    out = {}
    for bone, rows in data.items():
        m = np.eye(4)
        m[:3] = np.array(rows).reshape(3, 4)
        out[bone] = m
    return out


def blended(obj, pal: dict[str, np.ndarray]) -> np.ndarray:
    """Every vertex's skinning transform."""
    names, w = hl.group_weights(obj)
    keep = [i for i, n in enumerate(names) if n in pal]
    w = w[:, keep]
    total = w.sum(axis=1, keepdims=True)
    m = np.einsum("vb,bij->vij", w / np.maximum(total, 1e-9), np.stack([pal[names[i]] for i in keep]))
    m[total[:, 0] < 1e-6] = np.eye(4)
    return m


def posed(co: np.ndarray, m: np.ndarray) -> np.ndarray:
    return np.einsum("vij,vj->vi", m[:, :3, :3], co) + m[:, :3, 3]


def unposed(co: np.ndarray, m: np.ndarray, near: np.ndarray, hold: float = 0.05, reach: float = 0.045) -> np.ndarray:
    """Where the posed points `co` stand in the rest pose. Where two bones at
    a right angle share a vertex (the armpit), their blended transform is all
    but flat and has no inverse, so the answer is held to `near`, the garment
    before it was draped, and never strays further than `reach` from it."""
    a = m[:, :3, :3]
    at = np.transpose(a, (0, 2, 1))
    miss = co - posed(near, m)
    move = np.linalg.solve(at @ a + hold * np.eye(3), (at @ miss[..., None]))[..., 0]
    far = np.linalg.norm(move, axis=1)
    return near + move * np.minimum(1.0, reach / np.maximum(far, 1e-9))[:, None]


# --- The solver ----------------------------------------------------------------------


def key_pose(arm, pal: dict[str, np.ndarray], start: int, end: int):
    """Keys the armature from its rest pose at `start` to the pose at `end`."""
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.matrix_basis = Matrix()
    channels = ("location", "rotation_quaternion", "scale")
    for pb in arm.pose.bones:
        for c in channels:
            pb.keyframe_insert(c, frame=start)
    world = arm.matrix_world
    want = {n: world.inverted() @ Matrix([list(r) for r in m]) @ world @ arm.data.bones[n].matrix_local
            for n, m in pal.items() if n in arm.data.bones}

    def depth(b):
        return 0 if b.parent is None else 1 + depth(b.parent)

    done = {}
    for pb in sorted(arm.pose.bones, key=lambda q: depth(q.bone)):
        parent = pb.parent
        rest = pb.bone.matrix_local
        base = rest if parent is None else done[parent.name] @ parent.bone.matrix_local.inverted() @ rest
        if pb.name in want:
            pb.matrix_basis = base.inverted() @ want[pb.name]
            done[pb.name] = want[pb.name]
        else:
            done[pb.name] = base.copy()
        for c in channels:
            pb.keyframe_insert(c, frame=end)


def drape(obj, collider, arm, pal, start: np.ndarray, goal: np.ndarray, pin: np.ndarray, fabric: dict, move: int = 36, settle: int = 34):
    """Settles `obj` on `collider` while the armature moves into the pose.
    The cloth is cut as `start`; `pin` (0 to 1) holds a vertex to `goal`, as
    the skeleton carries it. Returns the settled vertices, in the pose."""
    t0 = time.time()
    scene = bpy.context.scene
    old_action = arm.animation_data.action if arm.animation_data else None
    arm.animation_data_clear()
    key_pose(arm, pal, 1, move)
    hl.set_coords(obj, start)
    obj.shape_key_add(name="Basis")
    key = obj.shape_key_add(name="goal")
    key.data.foreach_set("co", goal.reshape(-1).astype(np.float32))
    for frame, value in ((1, 0.0), (int(move * 0.8), 1.0)):
        key.value = value
        key.keyframe_insert("value", frame=frame)
    for o in (collider, obj):
        o.modifiers.clear()
        o.modifiers.new("armature", "ARMATURE").object = arm
    collider.modifiers.new("collision", "COLLISION")
    collider.collision.thickness_outer = fabric["gap"]
    collider.collision.thickness_inner = 0.03
    collider.collision.cloth_friction = fabric["friction"]
    group = obj.vertex_groups.new(name="pin")
    held = np.round(pin, 2)
    for v in np.unique(held):
        if v > 0:
            group.add([int(i) for i in np.nonzero(held == v)[0]], float(v), "REPLACE")
    mod = obj.modifiers.new("cloth", "CLOTH")
    s = mod.settings
    s.quality = fabric["quality"]
    s.mass = fabric["mass"]
    s.air_damping = 2.0
    s.tension_stiffness = s.compression_stiffness = fabric["tension"]
    s.shear_stiffness = fabric["shear"]
    s.bending_stiffness = fabric["bending"]
    s.tension_damping = s.compression_damping = s.shear_damping = 8.0
    s.bending_damping = 1.0
    s.shrink_min = -fabric["slack"]
    s.vertex_group_mass = "pin"
    s.pin_stiffness = 5.0
    c = mod.collision_settings
    c.collision_quality = 3
    c.distance_min = fabric["gap"]
    c.use_self_collision = True
    c.self_distance_min = 0.003
    c.self_friction = 5.0
    end = move + settle
    mod.point_cache.frame_start, mod.point_cache.frame_end = 1, end
    scene.frame_start, scene.frame_end = 1, end
    for f in range(1, end + 1):
        scene.frame_set(f)
    mesh = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    out = np.zeros(len(mesh.vertices) * 3)
    mesh.vertices.foreach_get("co", out)
    # Leave everything as it was found.
    obj.modifiers.clear()
    obj.shape_key_clear()
    obj.vertex_groups.remove(obj.vertex_groups["pin"])
    arm.animation_data_clear()
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix()
    if old_action is not None:
        arm.animation_data_create()
        arm.animation_data.action = old_action
    scene.frame_set(1)
    log(f"{obj.name}: {len(obj.data.vertices)} vertices, {end} frames in {time.time() - t0:.0f} s")
    return out.reshape(-1, 3)


def settled(obj, collider, arm, pal, start, goal, pin, fabric, sim: np.ndarray | None = None, **run) -> np.ndarray:
    """drape(), kept in CACHE with everything that went in, and used again
    when that is the same to a tenth of a millimetre. With `sim` (a mask) only
    those vertices are cloth; the rest follow the goal."""
    m = blended(obj, pal)
    inputs = {"start": start, "goal": goal, "pin": pin, "collider": hl.coords(collider), "carried": posed(goal, m)}
    settings = repr((sorted(fabric.items()), sorted(run.items())))
    for file in sorted(CACHE.glob(f"{obj.name}_*.npz")) if CACHE else ():
        kept = np.load(file)
        if str(kept["settings"]) == settings and all(kept[k].shape == a.shape and np.abs(kept[k] - a).max() < 1e-4 for k, a in inputs.items()):
            log(f"{obj.name}: settled cloth from {file.name}")
            return kept["out"]
        log("not", file.name, str(kept["settings"]) == settings,
            {k: float(np.abs(kept[k] - a).max()) if kept[k].shape == a.shape else (kept[k].shape, a.shape) for k, a in inputs.items()})
    if sim is None:
        out = drape(obj, collider, arm, pal, start, goal, pin, fabric, **run)
    else:
        tag = obj.data.attributes.new("source", "INT", "POINT")
        tag.data.foreach_set("value", np.arange(len(start), dtype=np.int32))
        part = hl.copy_faces(obj, sim, f"{obj.name}_part")
        obj.data.attributes.remove(obj.data.attributes["source"])
        index = np.zeros(len(part.data.vertices), dtype=np.int32)
        part.data.attributes["source"].data.foreach_get("value", index)
        out = posed(goal, m)
        out[index] = drape(part, collider, arm, pal, start[index], goal[index], pin[index], fabric, **run)
        bpy.data.objects.remove(part)
    if CACHE:
        name = hashlib.sha256(settings.encode() + np.round(goal, 3).tobytes()).hexdigest()[:12]
        np.savez(CACHE / f"{obj.name}_{name}.npz", out=out, settings=settings, **inputs)
    return out


def bare(human, frames: dict, blades) -> object:
    """The body as the cloth's collider: no hands, feet, or head (the cloth
    starts past the wrists and ankles), and the shoulder blades' weights as
    the shirt has them."""
    co = hl.coords(human)
    keep = (co[:, 2] > 0.10) & (co[:, 2] < 1.60) & (np.abs(co[:, 0]) < abs(frames["DEF-hand.L"][0][0]) + 0.012)
    body = hl.copy_faces(human, keep, "drape_body")
    hl.taubin_smooth(body, 4)
    blades(body, frames, 0.06, 0.5)
    return body


# --- Cutting ---------------------------------------------------------------------------


def limb_grid(co: np.ndarray, limb, origin: np.ndarray):
    t, theta, rho = limb.coords(co)
    axis = origin + np.outer(t, limb.axis)
    return t, theta, rho, axis, (co - axis) / np.maximum(rho, 1e-6)[:, None]


def largest(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    seen, pieces = set(), []
    for v in bm.verts:
        if v in seen:
            continue
        stack, piece = [v], []
        seen.add(v)
        while stack:
            a = stack.pop()
            piece.append(a)
            for e in a.link_edges:
                b = e.other_vert(a)
                if b not in seen:
                    seen.add(b)
                    stack.append(b)
        pieces.append(piece)
    big = max(pieces, key=len)
    bmesh.ops.delete(bm, geom=[v for q in pieces if q is not big for v in q], context="VERTS")
    bm.to_mesh(obj.data)
    bm.free()


def fold_relief(obj, co: np.ndarray, steps: int = 60) -> np.ndarray:
    """How far each vertex of the settled cloth stands above (+) or below (-)
    the cloth around it, in metres."""
    me = obj.data
    edges = np.zeros(len(me.edges) * 2, dtype=np.int64)
    me.edges.foreach_get("vertices", edges)
    a, b = edges.reshape(-1, 2).T
    count = np.zeros(len(co))
    np.add.at(count, a, 1)
    np.add.at(count, b, 1)
    q = co.copy()
    for _ in range(steps):
        acc = np.zeros_like(q)
        np.add.at(acc, a, q[b])
        np.add.at(acc, b, q[a])
        q = 0.5 * q + 0.5 * acc / np.maximum(count, 1)[:, None]
    keep = hl.coords(obj)
    hl.set_coords(obj, co)
    n = hl.vertex_normals(obj)
    hl.set_coords(obj, keep)
    return ((co - q) * n).sum(axis=1)


def relaxed(base, rest: np.ndarray, extra: np.ndarray | None = None) -> np.ndarray:
    """The cloth with the places where it is crumpled into itself, at the
    crotch and behind the armpits, smoothed out: left alone they shade as a
    patch of bright splinters. `extra` marks places (0 to 1) to pull taut."""
    o = hl.duplicate(base, "relaxed")
    hl.set_coords(o, rest)
    n = hl.vertex_normals(o)
    hl.taubin_smooth(o, 12)
    bad = np.clip((0.6 - (n * hl.vertex_normals(o)).sum(axis=1)) / 0.4, 0.0, 1.0)
    e = np.zeros(len(o.data.edges) * 2, dtype=np.int64)
    o.data.edges.foreach_get("vertices", e)
    a, b = e.reshape(-1, 2).T
    for _ in range(4):
        near = bad.copy()
        np.maximum.at(near, a, bad[b] * 0.85)
        np.maximum.at(near, b, bad[a] * 0.85)
        bad = near
    hl.set_coords(o, rest)
    hl.taubin_smooth(o, 40, mask=bad)
    if extra is not None:
        # These are pulled taut, which plain smoothing does.
        hl.taubin_smooth(o, 30, mu=0.0, mask=extra)
    out = hl.coords(o)
    bpy.data.objects.remove(o)
    log(f"{base.name}: {np.mean(bad > 0.3) * 100:.1f}% of the cloth relaxed")
    return out


def finish(base, rest: np.ndarray, pattern: np.ndarray, relief: np.ndarray, shape, name: str, triangles: int, lip: float, dirt=None):
    """The game mesh and its dense source from the settled cloth, carried to
    the rest pose (`rest`): `shape(p, detail)` adds the tailoring, placed on
    the flat `pattern`."""
    out = []
    for dense in (False, True):
        o = hl.duplicate(base, name + ("_high" if dense else ""))
        flat = hl.duplicate(base, "pattern")
        depth = hl.duplicate(base, "depth")
        hl.set_coords(o, rest)
        hl.set_coords(flat, pattern)
        hl.set_coords(depth, np.column_stack([relief, relief * 0, relief * 0]))
        if dense:
            for q in (o, flat, depth):
                hl.subdivide(q, 1)
        p, k = hl.coords(flat), hl.coords(depth)[:, 0]
        for q in (flat, depth):
            bpy.data.objects.remove(q)
        disp, rows = shape(p, dense)
        hl.set_coords(o, hl.coords(o) + hl.vertex_normals(o) * disp[:, None])
        if dense:
            cloth = np.isin(np.round(rows[:, 0], 4), (wear.PANELS["ripstop"][0], wear.PANELS["cordura"][0]))
            # Ridges rubbed pale, dirt and shade in the valleys.
            r = np.clip(k / 0.006, -1.0, 1.0)
            tone = 1.0 + 0.16 * np.clip(r, 0, 1) + 0.24 * np.clip(r, -1, 0)
            rows[:, 0] *= np.where(cloth, hl.quiet_pattern(p, 11) * tone, 1.0)
            if dirt is not None:
                rows[:, 0] *= dirt(p)
            hl.paint_panels(o, rows)
        else:
            now = sum(len(f.vertices) - 2 for f in o.data.polygons)
            mod = o.modifiers.new("decimate", "DECIMATE")
            mod.ratio = min(1.0, triangles / now)
            for q in bpy.context.selected_objects:
                q.select_set(False)
            o.select_set(True)
            bpy.context.view_layer.objects.active = o
            bpy.ops.object.modifier_apply(modifier=mod.name)
        hl.tuck_boundary(o, lip)
        hl.shade_smooth(o)
        o["group"] = 0
        out.append(o)
    log(f"{name}: {sum(len(f.vertices) - 2 for f in out[0].data.polygons)} triangles, dense {len(out[1].data.polygons)} faces")
    return out


# --- Trousers ---------------------------------------------------------------------------

# Mid-weight ripstop twill, cut loose.
TWILL = {"mass": 0.35, "tension": 25.0, "shear": 5.0, "bending": 1.2, "slack": 0.045, "gap": 0.003, "friction": 6.0, "quality": 7}
RIPSTOP = {"mass": 0.3, "tension": 20.0, "shear": 5.0, "bending": 0.9, "slack": 0.05, "gap": 0.003, "friction": 6.0, "quality": 7}
# The hem, over the boot's shaft: its height and radius.
HEM_Z = 0.142
HEM_RADIUS = 0.063


def trousers(human, collider, arm, pal, frames: dict, weights, waist: float = 1.07, triangles: int = 5200):
    """Combat trousers bloused over the boots. `weights(obj)` puts the final
    bone weights on the cut shell (each leg follows its own bones, the hem
    the shin, and the waistband the hips)."""
    legs = [wear.Leg(frames, "L"), wear.Leg(frames, "R")]
    base = hl.copy_faces(human, (hl.coords(human)[:, 2] < waist + 0.04) & (hl.coords(human)[:, 2] > 0.07), "trousers_base")
    bm = bmesh.new()
    bm.from_mesh(base.data)
    wear.bisect(bm, (0, 0, waist), (0, 0, 1), list(bm.faces), clear_outer=True)
    wear.bisect(bm, (0, 0, HEM_Z - 0.012), (0, 0, 1), list(bm.faces), clear_outer=False)
    bm.to_mesh(base.data)
    bm.free()
    largest(base)
    co = hl.coords(base)
    crotch = smoothstep(0.11, 0.05, np.abs(co[:, 0])) * smoothstep(0.62, 0.72, co[:, 2]) * smoothstep(0.98, 0.9, co[:, 2])
    hl.taubin_smooth(base, 12, mask=1.0 - crotch)
    hl.subdivide(base, 2)
    weights(base)
    p, n = hl.coords(base), hl.vertex_normals(base)
    shell = p + n * 0.006
    length = float(np.linalg.norm(legs[0].ankle - legs[0].hip))
    for leg in legs:
        t, theta, rho, axis, d = limb_grid(shell, leg, leg.hip)
        mine = (p[:, 0] * leg.sign) > 0
        want = np.interp(t, [0, 0.12, 0.25, 0.40, 0.55, 0.70, length], [0.0, 0.089, 0.090, 0.084, 0.080, 0.080, 0.076])
        inner = smoothstep(0.2, 0.9, -np.sin(theta)) * smoothstep(0.45, 0.2, t)
        r = np.minimum(np.maximum(rho, want * (1 - 0.18 * inner)), rho + 0.030)
        k = smoothstep(0.02, 0.14, t) * mine
        shell = np.where((k > 0)[:, None], axis + d * (rho + (r - rho) * k)[:, None], shell)
    low = p[:, 2] < 0.86
    s = np.sign(p[:, 0])
    near = low & (shell[:, 0] * s < 0.004)
    shell[near, 0] = 0.004 * s[near]
    z = p[:, 2]
    hem = smoothstep(HEM_Z + 0.02, HEM_Z, z)
    goal, start = shell.copy(), shell.copy()
    for leg in legs:
        t, theta, rho, axis, d = limb_grid(shell, leg, leg.hip)
        mine = (p[:, 0] * leg.sign) > 0
        goal = np.where((mine & (hem > 0))[:, None], axis + d * (rho + (HEM_RADIUS - rho) * hem)[:, None], goal)
        # Cut long, most of it below the knee.
        extra = 0.05 * np.clip(t - 0.08, 0, leg.knee - 0.08) + 0.16 * np.clip(t - leg.knee - 0.04, 0, None)
        start = np.where(mine[:, None], start + np.outer(extra, leg.axis), start)
    pin = np.maximum(smoothstep(waist - 0.075, waist - 0.045, z), smoothstep(HEM_Z + 0.012, HEM_Z + 0.002, z))
    cloth = settled(base, collider, arm, pal, start, goal, pin, TWILL)
    m = blended(base, pal)
    relief = fold_relief(base, cloth)

    def shape(q, dense):
        disp, rows = wear.trouser_shape(q, None, legs, waist, detail=dense, parts=("features",), pocket_fill=0.6)
        # Bloused over the boot: the leg swells above the hem and hangs over
        # it in stacked rolls, which thin out toward the knee.
        for leg in legs:
            t, theta, rho = leg.coords(q)
            mine = (q[:, 0] * leg.sign) > 0
            up = q[:, 2] - HEM_Z
            around = rho * wear.wrap(theta - math.pi / 2)
            roll = hl.folds(np.column_stack([up + 0.012 * np.sin(theta * 2 + leg.sign), around * 0.5, up * 0]), (34.0, 13.0, 1.0), 500 + (leg.sign > 0))
            swell = smoothstep(0.004, 0.030, up) * smoothstep(0.17, 0.05, up)
            stack = smoothstep(0.004, 0.030, up) * smoothstep(0.32, 0.10, up)
            disp += mine * (0.011 * swell + 0.0105 * stack * (roll - 0.5))
        return disp, rows

    def dirt(q):
        """Dust ground into the knees and round the hems, dirt on the seat."""
        k = np.ones(len(q))
        grain = 0.55 + 0.9 * (hl.lattice(q, 38.0, 71) * 0.6 + hl.lattice(q, 110.0, 72) * 0.4 - 0.1)
        for leg in legs:
            t, theta, _ = leg.coords(q)
            mine = (q[:, 0] * leg.sign) > 0
            knee = np.exp(-(((t - leg.knee) / 0.10) ** 2)) * np.clip(np.cos(theta) + 0.3, 0, 1)
            k -= mine * 0.20 * np.clip(knee, 0, 1) * grain
            k -= mine * 0.26 * smoothstep(0.33, 0.14, q[:, 2]) * grain
        k -= 0.10 * smoothstep(0.03, 0.10, q[:, 1]) * smoothstep(0.80, 0.88, q[:, 2]) * smoothstep(1.02, 0.95, q[:, 2]) * grain
        # The crotch, crumpled into itself, lies in its own shade.
        k -= 0.4 * np.exp(-((q[:, 0] / 0.05) ** 2 + ((q[:, 2] - 0.86) / 0.05) ** 2))
        return np.clip(k, 0.45, 1.0)

    rest = unposed(cloth, m, goal)
    for leg in legs:
        # Tapered by hand: the settled thigh is a little full at the outside.
        t, theta, rho, axis, d = limb_grid(rest, leg, leg.hip)
        mine = (rest[:, 0] * leg.sign) > 0
        full = smoothstep(-0.02, 0.13, t) * smoothstep(leg.knee + 0.02, leg.knee - 0.17, t)
        k = 1.0 - 0.115 * full * (0.6 + 0.4 * np.sin(theta))
        rest = np.where((mine & (full > 0))[:, None], axis + d * (rho * k)[:, None], rest)
    crotch = np.exp(-((goal[:, 0] / 0.05) ** 2 + ((goal[:, 2] - 0.86) / 0.06) ** 2))
    rest = relaxed(base, rest, crotch)
    lo, hi = finish(base, rest, goal, relief, shape, "trousers", triangles, 0.004, dirt)
    bpy.data.objects.remove(base)
    for o in (lo, hi):
        o["role"] = o["material"] = "pants"
    hi["kind"], hi["contact"], hi["cage"], hi["ray"] = "trousers", 1.3, 0.006, 0.014
    hi["ao_floor"], hi["ao_floor_region"] = 0.6, (0.1, 0.3, 0.97)
    return lo, hi


# --- Shirt --------------------------------------------------------------------------------


def shirt(human, collider, arm, pal, frames: dict, weights, hem: float = 1.02, waist: float = 1.07, collar=(1.535, 1.56), triangles: int = 6000):
    """A combat shirt: a close torso under the carrier, and loose sleeves."""
    arms = [wear.Arm(frames, "L"), wear.Arm(frames, "R")]
    base = wear.cut_shell(human, arms, hem, collar)
    hl.taubin_smooth(base, 12)
    co = hl.coords(base)
    on = np.zeros(len(co))
    for a in arms:
        t, _, _ = a.coords(co)
        on = np.maximum(on, smoothstep(0.03, 0.1, t) * ((co[:, 0] * a.sign) > 0.1))
    hl.taubin_smooth(base, 40, mask=on)
    hl.subdivide(base, 2)
    weights(base)
    p, n = hl.coords(base), hl.vertex_normals(base)
    goal = p + n * 0.0045
    seam = np.abs(p[:, 0]) - np.minimum(0.075 + (1.505 - p[:, 2]) * 0.62, 0.19)
    free = smoothstep(-0.02, 0.03, seam)
    start = goal.copy()
    for a in arms:
        t, theta, rho, axis, d = limb_grid(goal, a, a.shoulder)
        mine = (p[:, 0] * a.sign) > 0
        end = a.cut
        want = np.interp(t, [-0.05, 0.03, 0.10, 0.2, a.elbow, a.elbow + 0.08, end - 0.09, end - 0.03, end],
                         [0, 0.05, 0.069, 0.069, 0.064, 0.062, 0.057, 0.050, 0.041])
        r = np.minimum(np.maximum(rho, want), rho + 0.028)
        k = smoothstep(0.0, 0.09, t) * mine
        goal = np.where((k > 0)[:, None], axis + d * (rho + (r - rho) * k)[:, None], goal)
        start = np.where((k > 0)[:, None], goal, start)
        # Cut long, most of it below the elbow: it stacks above the cuff.
        extra = 0.05 * np.clip(t - 0.05, 0, a.elbow - 0.05) + 0.20 * np.clip(t - a.elbow, 0, None)
        start = np.where(mine[:, None], start + np.outer(extra, a.axis), start)
        cuff = smoothstep(0.012, 0.026, end - t)
        # The point of the elbow holds the sleeve; the rest of it hangs free.
        point = np.exp(-(((t - a.elbow) / 0.05) ** 2)) * smoothstep(0.3, 0.9, -np.sin(theta))
        band = np.exp(-(((t - a.elbow * 0.62) / 0.025) ** 2))
        free = np.where(mine, free * cuff * (1 - 0.45 * point) * (1 - 0.35 * band), free)
    pin = np.maximum(1.0 - free, 0.05)
    sim = (free > 0) | (np.abs(p[:, 0]) > 0.09) & (p[:, 2] > 1.22)
    ring = sim.copy()
    e = np.zeros(len(base.data.edges) * 2, dtype=np.int64)
    base.data.edges.foreach_get("vertices", e)
    a_, b_ = e.reshape(-1, 2).T
    for _ in range(2):
        grown = ring.copy()
        grown[a_] |= ring[b_]
        grown[b_] |= ring[a_]
        ring = grown
    cloth = settled(base, collider, arm, pal, start, goal, pin, RIPSTOP, sim=ring)
    m = blended(base, pal)
    relief = fold_relief(base, cloth)

    def shape(q, dense):
        disp, rows = wear.shirt_shape(q, None, arms, hem, collar, detail=dense, waist=waist, parts=("torso_folds", "features"))
        # Tucked in with slack: the body bunches over the belt in uneven rolls.
        turn = np.arctan2(q[:, 0], -q[:, 1])
        up = q[:, 2] + 0.010 * np.sin(2 * turn + 0.7) + 0.006 * np.sin(5 * turn)
        roll = hl.folds(np.column_stack([up, turn * 0.13, up * 0]), (30.0, 9.0, 1.0), 640)
        side = np.abs(q[:, 0]) < 0.24
        low = smoothstep(waist - 0.01, waist + 0.02, q[:, 2]) * smoothstep(1.24, 1.13, q[:, 2]) * side
        # It hangs over the trousers' waistband and runs on down inside the
        # belt, so it never parts from it as the back leans.
        over = 0.014 * smoothstep(waist + 0.06, waist + 0.015, q[:, 2]) * side
        disp += over + low * (0.007 + np.maximum(0.015 * (roll - 0.35), -0.002))
        return disp, rows

    def dirt(q):
        k = np.ones(len(q))
        grain = 0.55 + 0.9 * (hl.lattice(q, 40.0, 81) * 0.6 + hl.lattice(q, 120.0, 82) * 0.4 - 0.1)
        for a in arms:
            t, theta, _ = a.coords(q)
            mine = (q[:, 0] * a.sign) > 0.15
            elbow = np.exp(-(((t - a.elbow) / 0.07) ** 2)) * np.clip(-np.sin(theta) + 0.2, 0, 1)
            k -= mine * (0.2 * np.clip(elbow, 0, 1) + 0.16 * smoothstep(0.09, 0.0, a.cut - t)) * grain
        # The knit body is a darker cloth than the sleeves.
        torso = np.abs(q[:, 0]) < np.minimum(0.075 + (1.505 - q[:, 2]) * 0.62, 0.19)
        return np.clip(k, 0.5, 1.0) * np.where(torso & (q[:, 2] < 1.46), 0.52, 1.0)

    lo, hi = finish(base, relaxed(base, unposed(cloth, m, goal)), goal, relief, shape, "shirt", triangles, 0.009, dirt)
    bpy.data.objects.remove(base)
    for o in (lo, hi):
        o["role"] = o["material"] = "uniform"
    hi["kind"], hi["contact"], hi["cage"], hi["ray"] = "shirt", 1.4, 0.005, 0.012
    # The straps ride over the shoulders as the arms move: what they cover at
    # rest never goes black.
    hi["ao_floor"] = 0.5
    return lo, hi
