"""Runs inside Blender (started by tools/build_character_assets.py). Builds the
game's characters from MakeHuman (MPFB 2) humans and modelled gear, fitted to
the existing soldier skeleton (Quaternius's Universal Animation Library rig).

Each character is written as an .npz of plain arrays (positions, normals,
tangents, atlas UVs, palette roles, and skin weights by bone name) plus baked
texture maps. build_character_assets.py turns those into glTF on the original
skeleton, so the game's bones, rest pose, and proportions never change.
"""

from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

from bl_ext.user_default.mpfb.services.humanservice import HumanService  # noqa: E402
from bl_ext.user_default.mpfb.services.targetservice import TargetService  # noqa: E402

# MPFB's game_engine rig, bone by bone, onto the soldier's (UAL1) bones.
BONE_MAP = {
    "pelvis": "DEF-hips",
    "spine_01": "DEF-spine.001",
    "spine_02": "DEF-spine.002",
    "spine_03": "DEF-spine.003",
    "neck_01": "DEF-neck",
    "head": "DEF-head",
}
for _s, _S in (("l", "L"), ("r", "R")):
    BONE_MAP.update(
        {
            f"clavicle_{_s}": f"DEF-shoulder.{_S}",
            f"upperarm_{_s}": f"DEF-upper_arm.{_S}",
            f"lowerarm_{_s}": f"DEF-forearm.{_S}",
            f"hand_{_s}": f"DEF-hand.{_S}",
            f"thigh_{_s}": f"DEF-thigh.{_S}",
            f"calf_{_s}": f"DEF-shin.{_S}",
            f"foot_{_s}": f"DEF-foot.{_S}",
            f"ball_{_s}": f"DEF-toe.{_S}",
        }
    )
    for _i in (1, 2, 3):
        BONE_MAP[f"thumb_0{_i}_{_s}"] = f"DEF-thumb.0{_i}.{_S}"
        for _f, _F in (("index", "index"), ("middle", "middle"), ("ring", "ring"), ("pinky", "pinky")):
            BONE_MAP[f"{_f}_0{_i}_{_s}"] = f"DEF-f_{_F}.0{_i}.{_S}"


def log(*args):
    print("[characters]", *args, flush=True)


# --- Scene helpers ----------------------------------------------------------------


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def select_only(*objs, active=None):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = active or (objs[0] if objs else None)


def import_ual(path: str):
    """The soldier's skeleton and mannequin in their rest pose."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    arm = next(o for o in new if o.type == "ARMATURE")
    for o in new:
        if o.type == "MESH":
            o.hide_render = True
            o.hide_viewport = True
    arm.name = "UAL"
    return arm, new


def rest_frames(arm) -> dict[str, tuple[Vector, Vector, Matrix]]:
    """Bone name -> (head, tail, 3x3 rest basis) in world space."""
    out = {}
    mw = arm.matrix_world
    for b in arm.data.bones:
        m = mw @ b.matrix_local
        out[b.name] = (mw @ b.head_local, mw @ b.tail_local, m.to_3x3().normalized())
    return out


# --- Humans -----------------------------------------------------------------------


def make_human(spec: dict, assets: dict[str, str]):
    """An MPFB human with the game_engine rig, its skin, eyes and clothes."""
    macro = TargetService.get_default_macro_info_dict()
    for k, v in spec.get("macro", {}).items():
        if k == "race":
            macro["race"].update(v)
        else:
            macro[k] = v
    human = HumanService.create_human(
        mask_helpers=True,
        detailed_helpers=True,
        extra_vertex_groups=True,
        feet_on_ground=True,
        scale=0.1,
        macro_detail_dict=macro,
    )
    # Region targets on top of the macros (MakeHuman's modifiers, by target
    # name: a soldier's shoulders, arms, and thighs), before the rig is fitted
    # to the shape.
    for name, weight in spec.get("targets", {}).items():
        path = TargetService.target_full_path(name)
        if path is None:
            raise SystemExit(f"no MakeHuman target named {name}")
        TargetService.load_target(human, path, weight=weight, name=name)
    rig = HumanService.add_builtin_rig(human, "game_engine")
    clothes = []
    for part in spec.get("parts", []):
        obj = HumanService.add_mhclo_asset(
            assets[part["asset"]],
            human,
            asset_type=part.get("type", "Clothes"),
            subdiv_levels=part.get("subdiv", 0),
            material_type="MAKESKIN",
        )
        if part.get("subdiv", 0) > 0:
            mod = next((m for m in obj.modifiers if m.type == "SUBSURF"), None) or obj.modifiers.new("Subdivision", "SUBSURF")
            mod.levels = mod.render_levels = part["subdiv"]
        obj["source"] = part["asset"]
        obj["role"] = part["role"]
        obj["group"] = part.get("group", 0)
        if part.get("material"):
            obj["material"] = part["material"]
        clothes.append(obj)
    if spec.get("skin"):
        HumanService.set_character_skin(assets[spec["skin"]], human, skin_type="MAKESKIN")
    human["source"] = "body"
    human["role"] = "skin"
    human["group"] = spec.get("body_group", 0)
    return human, rig, clothes


def bake_object(obj):
    """Applies shape keys and every modifier (masks, the posed armature), keeping
    vertex groups."""
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    mesh = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg)
    old = obj.data
    obj.modifiers.clear()
    if obj.data.shape_keys:
        obj.shape_key_clear()
    obj.data = mesh
    if old.users == 0:
        bpy.data.meshes.remove(old)


def stature(objs) -> float:
    top = -1e9
    for o in objs:
        dg = bpy.context.evaluated_depsgraph_get()
        ev = o.evaluated_get(dg)
        m = ev.to_mesh()
        for v in m.vertices:
            top = max(top, (o.matrix_world @ v.co).z)
        ev.to_mesh_clear()
    return top


# Bones whose MPFB joints sit where an anatomist would put them, not where the
# soldier's rig does (its spine and head joints are lower). They keep the
# human's shape; the soldier's weights move them.
TRUNK = {"pelvis", "spine_01", "spine_02", "spine_03", "neck_01", "head"}


def fit_to_skeleton(human, rig, clothes, ual):
    """Scales the human to the soldier's height, then poses MPFB's rig so every
    limb joint lands on the matching soldier joint (the arms go out into the
    soldier's T-pose), and makes that the meshes' shape. Returns the scale."""
    bpy.context.view_layer.update()
    target = rest_frames(ual)
    mannequin = next(o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("Mannequin"))
    ual_top = max((mannequin.matrix_world @ v.co).z for v in mannequin.data.vertices)
    top = stature([human])
    s = ual_top / top
    log(f"stature mpfb {top:.3f} ual {ual_top:.3f} scale {s:.3f}")
    # Fit in the human's own scale (targets shrunk by 1/s about the floor
    # origin), then scale the baked meshes by s.
    target = {k: (h / s, t / s, b) for k, (h, t, b) in target.items()}

    # Disconnect, so bones can move as well as turn.
    select_only(rig)
    bpy.ops.object.mode_set(mode="EDIT")
    for eb in rig.data.edit_bones:
        eb.use_connect = False
    bpy.ops.object.mode_set(mode="OBJECT")
    for b in rig.data.bones:
        b.inherit_scale = "NONE"

    bpy.ops.object.mode_set(mode="POSE")
    mw_inv = rig.matrix_world.inverted()

    def depth(b):
        d = 0
        while b.parent:
            d += 1
            b = b.parent
        return d

    for pb in sorted(rig.pose.bones, key=lambda pb: depth(pb.bone)):
        name = BONE_MAP.get(pb.name)
        if name is None or pb.name in TRUNK:
            continue
        head, tail, _ = target[name]
        rest = pb.bone.matrix_local.copy()
        src_dir = rest.to_3x3() @ Vector((0, 1, 0))
        dst_dir = (mw_inv.to_3x3() @ (tail - head)).normalized()
        if pb.name.startswith("hand_"):
            # Turn the whole hand frame: along the middle finger, across the
            # knuckles from index to pinky.
            side = pb.name[-1]
            S = "L" if side == "l" else "R"
            bones = rig.data.bones
            src_x = bones[f"pinky_01_{side}"].head_local - bones[f"index_01_{side}"].head_local
            src_y = bones[f"middle_01_{side}"].head_local - pb.bone.head_local
            dst_x = mw_inv.to_3x3() @ (target[f"DEF-f_pinky.01.{S}"][0] - target[f"DEF-f_index.01.{S}"][0])
            dst_y = mw_inv.to_3x3() @ (target[f"DEF-f_middle.01.{S}"][0] - target[f"DEF-hand.{S}"][0])
            q = (frame(dst_y, dst_x) @ frame(src_y, src_x).inverted()).to_quaternion()
        else:
            q = src_dir.rotation_difference(dst_dir)
        m = Matrix.Translation(mw_inv @ head) @ q.to_matrix().to_4x4() @ Matrix.Translation(-rest.translation) @ rest
        pb.matrix = m
        bpy.context.view_layer.update()
    bpy.ops.object.mode_set(mode="OBJECT")

    for o in [human, *clothes]:
        bake_object(o)
        rename_groups(o)
        world = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = Matrix()
        o.data.transform(Matrix.Scale(s, 4) @ world)
    # The new rest pose is the soldier's.
    bpy.data.objects.remove(rig)
    return s


HAND_BONES = ("DEF-hand.", "DEF-f_", "DEF-thumb.")


def transfer_weights(obj, mannequin, allowed: tuple[str, ...] | None = None, rigid: str | None = None, smooth: int = 0):
    """The soldier mannequin's weights, from its nearest surface, for everything
    but the hands; MPFB's own weights for the hands and fingers, which are far
    more detailed than the mannequin's. Gear can limit itself to `allowed` bone
    prefixes, or follow one bone rigidly. `smooth` averages the weights over
    the mesh that many times, so a thickened shell's inside and outside (joined
    only at its rim) move as one and never tear apart."""
    if rigid:
        obj.vertex_groups.clear()
        obj.vertex_groups.new(name=rigid).add(list(range(len(obj.data.vertices))), 1.0, "REPLACE")
        return
    names = [g.name for g in obj.vertex_groups]
    n = len(obj.data.vertices)
    own = np.zeros((n, len(names)))
    for v in obj.data.vertices:
        for g in v.groups:
            own[v.index, g.group] = g.weight
    hand_cols = [i for i, nm in enumerate(names) if nm.startswith(HAND_BONES)]
    hand = own[:, hand_cols]
    hand_mass = hand.sum(axis=1)
    over = hand_mass > 1.0
    hand[over] /= hand_mass[over, None]
    hand_mass = np.minimum(hand_mass, 1.0)

    # Nearest-surface weights from the mannequin, through a temporary copy.
    tmp = obj.copy()
    tmp.data = obj.data.copy()
    bpy.context.scene.collection.objects.link(tmp)
    tmp.vertex_groups.clear()
    for g in mannequin.vertex_groups:
        tmp.vertex_groups.new(name=g.name)
    mod = tmp.modifiers.new("dt", "DATA_TRANSFER")
    mod.object = mannequin
    mod.use_object_transform = True
    mod.use_vert_data = True
    mod.data_types_verts = {"VGROUP_WEIGHTS"}
    mod.vert_mapping = "POLYINTERP_NEAREST"
    mod.layers_vgroup_select_src = "ALL"
    mod.layers_vgroup_select_dst = "NAME"
    select_only(tmp)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    tnames = [g.name for g in tmp.vertex_groups]
    theirs = np.zeros((n, len(tnames)))
    for v in tmp.data.vertices:
        for g in v.groups:
            theirs[v.index, g.group] = g.weight
    bpy.data.meshes.remove(tmp.data)

    keep = [i for i, nm in enumerate(tnames) if nm.startswith("DEF-") and not nm.startswith(HAND_BONES)]
    if allowed:
        keep = [i for i in keep if tnames[i].startswith(allowed)]
    body = theirs[:, keep]
    total = body.sum(axis=1, keepdims=True)
    body = np.where(total > 0, body / np.maximum(total, 1e-9), 0.0)
    empty = np.nonzero(total[:, 0] <= 1e-6)[0]
    if len(empty) and len(empty) < n:
        # Vertices with no allowed influence copy their nearest weighted neighbour.
        from mathutils.kdtree import KDTree

        tree = KDTree(n - len(empty))
        for i in np.nonzero(total[:, 0] > 1e-6)[0]:
            tree.insert(obj.data.vertices[int(i)].co, int(i))
        tree.balance()
        for i in empty:
            _, j, _ = tree.find(obj.data.vertices[int(i)].co)
            body[i] = body[j]
    body *= 1.0 - hand_mass[:, None]
    if smooth:
        body = smooth_weights(obj, body, smooth)

    obj.vertex_groups.clear()
    out_names = [tnames[i] for i in keep] + [names[i] for i in hand_cols]
    weights = np.concatenate([body, hand], axis=1)
    groups = [obj.vertex_groups.new(name=nm) for nm in out_names]
    for col, g in enumerate(groups):
        idx = np.nonzero(weights[:, col] > 1e-4)[0]
        for i in idx:
            g.add([int(i)], float(weights[i, col]), "REPLACE")


# How many times skinned gear's weights are averaged over each piece.
GEAR_WEIGHT_SMOOTHING = 12


def smooth_weights(obj, weights: np.ndarray, iterations: int) -> np.ndarray:
    """Laplacian smoothing of per-vertex weights over the mesh's edges."""
    edges = np.zeros(len(obj.data.edges) * 2, dtype=np.int64)
    obj.data.edges.foreach_get("vertices", edges)
    a, b = edges[0::2], edges[1::2]
    degree = np.bincount(np.concatenate([a, b]), minlength=len(weights)).astype(np.float64)
    w = weights.copy()
    for _ in range(iterations):
        acc = np.zeros_like(w)
        np.add.at(acc, a, w[b])
        np.add.at(acc, b, w[a])
        mean = np.where(degree[:, None] > 0, acc / np.maximum(degree[:, None], 1.0), w)
        w = 0.5 * w + 0.5 * mean
    total = w.sum(axis=1, keepdims=True)
    return np.where(total > 1e-9, w / np.maximum(total, 1e-9), w)


def frame(y: Vector, x: Vector) -> Matrix:
    y = y.normalized()
    z = x.cross(y).normalized()
    x = y.cross(z).normalized()
    return Matrix((x, y, z)).transposed()


def rename_groups(obj):
    """MPFB bone groups -> soldier bone groups; drops everything else."""
    for g in list(obj.vertex_groups):
        if g.name in BONE_MAP:
            g.name = BONE_MAP[g.name]
        else:
            obj.vertex_groups.remove(g)


def bind(objs, ual):
    for o in objs:
        o.parent = ual
        o.matrix_parent_inverse = ual.matrix_world.inverted()
        mod = o.modifiers.new("Armature", "ARMATURE")
        mod.object = ual


# --- Preview ----------------------------------------------------------------------


def preview(path: str, objs, angle=0.0, res=(900, 900), engine="CYCLES", dist=5.2, look=(0.0, 0.0, 0.92), height=1.0):
    scene = bpy.context.scene
    scene.render.engine = engine
    if engine == "CYCLES":
        scene.cycles.samples = 24
        scene.cycles.device = "CPU"
        scene.cycles.use_denoising = False
    scene.render.resolution_x, scene.render.resolution_y = res
    if not scene.world:
        scene.world = bpy.data.worlds.new("w")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.6, 0.65, 0.7, 1)
    scene.world.node_tree.nodes["Background"].inputs[1].default_value = 0.6
    cam = bpy.data.objects.get("PreviewCam")
    if cam is None:
        cam = bpy.data.objects.new("PreviewCam", bpy.data.cameras.new("PreviewCam"))
        scene.collection.objects.link(cam)
        sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
        sun.data.energy = 3.5
        sun.rotation_euler = (math.radians(50), 0, math.radians(30))
        scene.collection.objects.link(sun)
    scene.camera = cam
    cam.data.lens = 50
    d = dist
    cam.location = (look[0] + math.sin(angle) * -d, look[1] - math.cos(angle) * d, height)
    look = Vector(look) - cam.location
    cam.rotation_euler = look.to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


# --- Trimming ---------------------------------------------------------------------


def group_weights(obj) -> tuple[list[str], np.ndarray]:
    names = [g.name for g in obj.vertex_groups]
    w = np.zeros((len(obj.data.vertices), len(names)))
    for v in obj.data.vertices:
        for g in v.groups:
            w[v.index, g.group] = g.weight
    return names, w


def split_legs(obj, below: float):
    """Deletes trouser faces that bridge the two legs below height `below`
    (baggy cloth hanging between the thighs like a web), and gives every leg
    vertex to one leg only, so each leg moves on its own."""
    names, w = group_weights(obj)

    def side(s: str) -> np.ndarray:
        cols = [i for i, n in enumerate(names) if n.startswith((f"DEF-thigh.{s}", f"DEF-shin.{s}", f"DEF-foot.{s}"))]
        return w[:, cols].sum(axis=1)

    left, right = side("L"), side("R")
    m = obj.matrix_world
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    gone = []
    for f in bm.faces:
        ids = [v.index for v in f.verts]
        has_l = any(left[i] > 0.25 and left[i] > right[i] for i in ids)
        has_r = any(right[i] > 0.25 and right[i] > left[i] for i in ids)
        if has_l and has_r and max((m @ v.co).z for v in f.verts) < below:
            gone.append(f)
    bmesh.ops.delete(bm, geom=gone, context="FACES")
    bm.to_mesh(obj.data)
    bm.free()
    names, w = group_weights(obj)
    left, right = side("L"), side("R")
    for s, other in (("L", "R"), ("R", "L")):
        mine = left > right if s == "L" else right > left
        for g in obj.vertex_groups:
            if g.name.startswith((f"DEF-thigh.{other}", f"DEF-shin.{other}", f"DEF-foot.{other}")):
                low = [i for i in np.nonzero(mine & ((left + right) > 0.6))[0].tolist()]
                if low:
                    g.remove(low)
    # The cut follows the cloth's triangles: smooth it and turn it in, so
    # the inner thighs show a hem, not a sawtooth notch.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import blender_gear

    blender_gear.smooth_boundary(obj, 10, keep=lambda co: 0.3 < co.z < below + 0.02 and abs(co.x) < 0.12, tuck=0.004)
    log(f"{obj.name}: split the legs, {len(gone)} bridging faces removed")


def legs_by_side(obj, crotch: float):
    """Gives each vertex below the crotch to the leg on its side of the
    midline only (the other leg's thigh, shin, and foot weights go, and the
    rest is renormalised), easing in over the 10 cm below `crotch`. For cloth
    modelled from the body, whose legs are separate meshes: deleting faces
    as `split_legs` does would open holes along the inner thighs."""
    names, w = group_weights(obj)
    co = np.array([tuple(obj.matrix_world @ v.co) for v in obj.data.vertices])
    below = np.clip((crotch - co[:, 2]) / 0.1, 0.0, 1.0)
    # Which leg: below the crotch each leg is its own connected surface (a
    # heavy soldier's thighs cross the midline in the rest pose, so the side
    # of the midline is not enough). Above it, the side of the midline.
    side = np.sign(co[:, 0])
    low = co[:, 2] < crotch - 0.1
    edges = np.zeros(len(obj.data.edges) * 2, dtype=np.int64)
    obj.data.edges.foreach_get("vertices", edges)
    edges = edges.reshape(-1, 2)
    edges = edges[low[edges[:, 0]] & low[edges[:, 1]]]
    parent = np.arange(len(co))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for a, b in edges:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb
    roots = np.array([find(i) for i in range(len(co))])
    for r in np.unique(roots[low]):
        members = low & (roots == r)
        side[members] = np.sign(co[members, 0].mean())
    # The other leg's weight moves to the same bone of this leg, so no
    # vertex is left without any.
    missing = [n for n in names if n.startswith(("DEF-thigh.", "DEF-shin.", "DEF-foot."))]
    for n in missing:
        mirror = n[:-1] + ("R" if n.endswith("L") else "L")
        if mirror not in names:
            obj.vertex_groups.new(name=mirror)
            names.append(mirror)
            w = np.concatenate([w, np.zeros((len(w), 1))], axis=1)
    for s, sign in (("L", 1.0), ("R", -1.0)):
        other = "R" if s == "L" else "L"
        mine = side == sign
        moved = below[mine]
        for i, n in enumerate(names):
            if n.startswith((f"DEF-thigh.{other}", f"DEF-shin.{other}", f"DEF-foot.{other}")):
                j = names.index(n[:-1] + s)
                take = w[mine, i] * moved
                w[mine, i] -= take
                w[mine, j] += take
    total = w.sum(axis=1, keepdims=True)
    w = np.where(total > 1e-9, w / np.maximum(total, 1e-9), w)
    for i, g in enumerate(obj.vertex_groups):
        nz = np.nonzero(w[:, i] > 1e-4)[0]
        zero = np.nonzero(w[:, i] <= 1e-4)[0]
        if len(zero):
            g.remove([int(v) for v in zero])
        for v in nz:
            g.add([int(v)], float(w[v, i]), "REPLACE")
    log(f"{obj.name}: legs weighted by side below {crotch:.2f} m ({len(np.unique(roots[low]))} pieces below the crotch)")


def shin_rigid(obj, frames: dict, top: float, fade: float):
    """Makes the cloth near the ankle follow the shin bone alone, up to `top`
    metres above the ankle joint and easing back to its own weights over
    `fade` above that: the trouser leg bloused over a boot moves with the
    band that holds it (rigid to the shin), so it never slides inside the
    band's top edge as the foot flexes."""
    names, w = group_weights(obj)
    co = np.array([tuple(obj.matrix_world @ v.co) for v in obj.data.vertices])
    for s, sign in (("L", 1.0), ("R", -1.0)):
        bone = f"DEF-shin.{s}"
        if bone not in names:
            obj.vertex_groups.new(name=bone)
            names.append(bone)
            w = np.concatenate([w, np.zeros((len(w), 1))], axis=1)
        ankle = np.array(tuple(frames[f"DEF-foot.{s}"][0]))
        knee = np.array(tuple(frames[bone][0]))
        up = (knee - ankle) / np.linalg.norm(knee - ankle)
        h = (co - ankle) @ up
        k = np.clip((top + fade - h) / fade, 0.0, 1.0) * ((co[:, 0] * sign) > 0) * (co[:, 2] < knee[2])
        onehot = np.zeros(len(names))
        onehot[names.index(bone)] = 1.0
        w = w * (1.0 - k[:, None]) + onehot[None, :] * k[:, None]
    for i, g in enumerate(obj.vertex_groups):
        nz = np.nonzero(w[:, i] > 1e-4)[0]
        zero = np.nonzero(w[:, i] <= 1e-4)[0]
        if len(zero):
            g.remove([int(v) for v in zero])
        for v in nz:
            g.add([int(v)], float(w[v, i]), "REPLACE")
    log(f"{obj.name}: rigid to the shin up to {top:.2f} m above the ankle")


def waist_on_hips(obj, start: float, full: float):
    """Moves the thighs' weights to the hips above `start`, all of them above
    `full`: the waistband follows the pelvis, as the belt over it does
    (blender_vest.belt), and a raised thigh no longer pulls the front of the
    waistband down off the shirt (it opened a hole there in the aim pose)."""
    names, w = group_weights(obj)
    if "DEF-hips" not in names:
        obj.vertex_groups.new(name="DEF-hips")
        names.append("DEF-hips")
        w = np.concatenate([w, np.zeros((len(w), 1))], axis=1)
    co = np.array([tuple(obj.matrix_world @ v.co) for v in obj.data.vertices])
    k = np.clip((co[:, 2] - start) / (full - start), 0.0, 1.0)
    hips = names.index("DEF-hips")
    for i, n in enumerate(names):
        if n.startswith(("DEF-thigh.", "DEF-shin.")):
            take = w[:, i] * k
            w[:, i] -= take
            w[:, hips] += take
    for i, g in enumerate(obj.vertex_groups):
        nz = np.nonzero(w[:, i] > 1e-4)[0]
        zero = np.nonzero(w[:, i] <= 1e-4)[0]
        if len(zero):
            g.remove([int(v) for v in zero])
        for v in nz:
            g.add([int(v)], float(w[v, i]), "REPLACE")
    log(f"{obj.name}: waist on the hips above {start:.2f} m")


def collar_on_chest(obj, start: float, full: float, cut: float, reach: float = 0.2):
    """A garment's collar that rides the upper chest, cut down to the neck's
    base: above `start` (fully above `full`) and within `reach` of the
    midline, the shoulders', neck's, and upper back's weights move to the
    chest, and faces wholly above `cut` near the neck go. A zombie's shamble
    shrugs its shoulders and pitches its neck forward, which swung a tall
    collar's back (behind the neck's pivot) up behind the head as a pale
    flap."""
    import bmesh

    names, w = group_weights(obj)
    if "DEF-spine.003" not in names:
        obj.vertex_groups.new(name="DEF-spine.003")
        names.append("DEF-spine.003")
        w = np.concatenate([w, np.zeros((len(w), 1))], axis=1)
    co = np.array([tuple(obj.matrix_world @ v.co) for v in obj.data.vertices])
    k = np.clip((co[:, 2] - start) / (full - start), 0.0, 1.0)
    k *= np.clip((reach - np.abs(co[:, 0])) / (0.25 * reach), 0.0, 1.0)
    chest = names.index("DEF-spine.003")
    for i, n in enumerate(names):
        if n.startswith(("DEF-shoulder.", "DEF-breast.", "DEF-spine.", "DEF-neck")) and i != chest:
            take = w[:, i] * k
            w[:, i] -= take
            w[:, chest] += take
    for i, g in enumerate(obj.vertex_groups):
        nz = np.nonzero(w[:, i] > 1e-4)[0]
        zero = np.nonzero(w[:, i] <= 1e-4)[0]
        if len(zero):
            g.remove([int(v) for v in zero])
        for v in nz:
            g.add([int(v)], float(w[v, i]), "REPLACE")
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    mw = obj.matrix_world
    def above(p):
        # Round the neck; and across the back of the shoulders, a little
        # lower, where a jacket's collar stood up as a fin.
        return (p.z > cut and abs(p.x) < 0.15) or (p.z > cut - 0.02 and abs(p.x) < 0.21 and p.y > 0.0)

    doomed = [f for f in bm.faces if all(above(mw @ v.co) for v in f.verts)]
    bmesh.ops.delete(bm, geom=doomed, context="FACES")
    bm.to_mesh(obj.data)
    bm.free()
    log(f"{obj.name}: collar on the chest above {start:.2f} m, {len(doomed)} faces cut above {cut:.2f} m")


def blades_on_shoulders(obj, frames: dict, reach: float, to_collar: float):
    """Moves the upper arms' weights off the back of the shoulders: medial to
    each shoulder joint (fully by `reach` in from it), behind the body's
    mid-plane and above the chest, an upper arm's weight goes to its collar
    bone (`to_collar` of it) and the upper chest. The mannequin gave the
    cloth over the shoulder blade 70% upper arm, so a raised firing arm swung
    the back of the shoulder up into a flat sheet over the shoulder strap
    with a gap under it; the shoulder blade moves with the collar bone and
    the ribs, not the arm."""
    names, w = group_weights(obj)
    for n in ("DEF-spine.003", "DEF-shoulder.L", "DEF-shoulder.R"):
        if n not in names:
            obj.vertex_groups.new(name=n)
            names.append(n)
            w = np.concatenate([w, np.zeros((len(w), 1))], axis=1)
    co = np.array([tuple(obj.matrix_world @ v.co) for v in obj.data.vertices])
    chest = names.index("DEF-spine.003")
    for side, sign in (("L", 1.0), ("R", -1.0)):
        arm = names.index(f"DEF-upper_arm.{side}") if f"DEF-upper_arm.{side}" in names else None
        if arm is None:
            continue
        collar = names.index(f"DEF-shoulder.{side}")
        joint_x = abs(float(frames[f"DEF-upper_arm.{side}"][0][0]))
        inward = joint_x - co[:, 0] * sign
        k = np.clip(inward / reach, 0.0, 1.0)
        k = k * k * (3 - 2 * k)
        k *= (co[:, 0] * sign > 0) * np.clip(co[:, 1] / 0.05, 0.0, 1.0) * np.clip((co[:, 2] - 1.18) / 0.08, 0.0, 1.0)
        take = w[:, arm] * k
        w[:, arm] -= take
        w[:, collar] += take * to_collar
        w[:, chest] += take * (1.0 - to_collar)
    for i, g in enumerate(obj.vertex_groups):
        nz = np.nonzero(w[:, i] > 1e-4)[0]
        zero = np.nonzero(w[:, i] <= 1e-4)[0]
        if len(zero):
            g.remove([int(v) for v in zero])
        for v in nz:
            g.add([int(v)], float(w[v, i]), "REPLACE")
    log(f"{obj.name}: shoulder blades off the upper arms ({reach * 100:.0f} cm in)")


def keep_body_region(obj, bones: tuple[str, ...], threshold: float):
    """Deletes the body's vertices that mostly follow other bones: they are
    under clothes, and would only poke through them."""
    names, w = group_weights(obj)
    cols = [i for i, n in enumerate(names) if n.startswith(bones)]
    mass = w[:, cols].sum(axis=1)
    drop = np.nonzero(mass < threshold)[0]
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.verts[int(i)] for i in drop], context="VERTS")
    bm.to_mesh(obj.data)
    bm.free()
    log(f"{obj.name}: kept {len(obj.data.vertices)} vertices")


def neck_edge_on_chest(obj, band: float, tuck: float, skirt: float = 0.0, chest: str = "DEF-spine.003"):
    """The bottom of the kept neck skin rides the chest, as the shirt's
    collar does (`collar_on_chest`): within `band` of its cut edge the
    neck's and head's weights move to `chest`, fading out above. The cut
    lies where the neck's weight runs out, level with the collar's top at
    the sides, so with the neck's weight the edge swung out of the collar
    whenever the head turned (a bladed stance turns it 23 degrees) and
    showed as a torn, jagged skin edge. The edge's sawtooth (it follows the
    mesh's triangles) is smoothed and tucked in by `tuck`. At rest the cut
    is level with the collar's top at the sides, so a gap opened between
    them wherever the collar stands off the neck: `skirt` continues the
    skin that far on down the neck (riding the chest), inside the collar."""
    co = np.array([tuple(obj.matrix_world @ v.co) for v in obj.data.vertices])
    if not len(co):
        return
    import bmesh

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    low = float(co[:, 2].min())
    edge = np.array([v.index for v in bm.verts if v.is_boundary and co[v.index, 2] < low + 0.06])
    bm.free()
    if not len(edge):
        return
    from mathutils.kdtree import KDTree

    tree = KDTree(len(edge))
    for i, idx in enumerate(edge):
        tree.insert(Vector(co[idx]), i)
    tree.balance()
    near = np.array([tree.find(Vector(c))[2] for c in co])
    k = 1.0 - np.clip(near / band, 0.0, 1.0)
    k = k * k * (3.0 - 2.0 * k)
    names, w = group_weights(obj)
    if chest not in names:
        obj.vertex_groups.new(name=chest)
        names.append(chest)
        w = np.concatenate([w, np.zeros((len(w), 1))], axis=1)
    c = names.index(chest)
    for i, n in enumerate(names):
        if n.startswith(("DEF-neck", "DEF-head")):
            take = w[:, i] * k
            w[:, i] -= take
            w[:, c] += take
    for i, g in enumerate(obj.vertex_groups):
        nz = np.nonzero(w[:, i] > 1e-4)[0]
        zero = np.nonzero(w[:, i] <= 1e-4)[0]
        if len(zero):
            g.remove([int(v) for v in zero])
        for v in nz:
            g.add([int(v)], float(w[v, i]), "REPLACE")
    import blender_gear

    cut = low + 0.06
    blender_gear.smooth_boundary(obj, iterations=10, keep=lambda p: p.z < cut, tuck=0.0)
    if skirt > 0.0:
        # Each edge vertex goes on along the surface, away from the skin
        # it bounds (down the neck), and a little in under the collar.
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bm.normal_update()
        mw = obj.matrix_world
        edges = [e for e in bm.edges if e.is_boundary and all((mw @ v.co).z < cut for v in e.verts)]
        # Away from the skin each edge vertex bounds: from the middle of its
        # neighbours inside the mesh, measured before the extrusion.
        away = {}
        for v in {v for e in edges for v in e.verts}:
            inside = [e.other_vert(v) for e in v.link_edges if not e.is_boundary]
            if not inside:
                continue
            out = v.co - sum((w.co for w in inside), Vector((0, 0, 0))) / len(inside)
            out.z = min(out.z, -0.3 * out.length)
            n = Vector((0, 0, 0))
            for f in v.link_faces:
                n += f.normal
            away[v] = (out.normalized(), n.normalized() if n.length > 0 else Vector((0, 0, 0)))
        ret = bmesh.ops.extrude_edge_only(bm, edges=edges)
        new_verts = {g for g in ret["geom"] if isinstance(g, bmesh.types.BMVert)}
        for v in new_verts:
            base = next((e.other_vert(v) for e in v.link_edges if e.other_vert(v) in away), None)
            if base is None:
                continue
            out, n = away[base]
            v.co = base.co + out * skirt - n * tuck
        bm.to_mesh(obj.data)
        bm.free()
    log(f"{obj.name}: neck edge on the chest ({int((k > 0.5).sum())} vertices), {len(edge)} edge vertices")


def decimate(obj, ratio: float):
    """Fewer triangles; weights and UVs carry over."""
    if ratio >= 1.0:
        return
    before = len(obj.data.polygons)
    mod = obj.modifiers.new("decimate", "DECIMATE")
    mod.ratio = ratio
    mod.use_collapse_triangulate = False
    select_only(obj)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    log(f"{obj.name}: {before} -> {len(obj.data.polygons)} faces")


# --- Head shapes ------------------------------------------------------------------


def point_coords(obj) -> np.ndarray:
    a = np.zeros(len(obj.data.vertices) * 3)
    obj.data.vertices.foreach_get("co", a)
    return a.reshape(-1, 3)


def point_normals(obj) -> np.ndarray:
    a = np.zeros(len(obj.data.vertices) * 3)
    obj.data.vertices.foreach_get("normal", a)
    return a.reshape(-1, 3)


def set_vector_attribute(obj, name: str, values: np.ndarray):
    me = obj.data
    attr = me.attributes.get(name) or me.attributes.new(name, "FLOAT_VECTOR", "POINT")
    attr.data.foreach_set("vector", values.reshape(-1).astype(np.float32))


def add_head_shapes(human, clothes, spec: dict, assets: dict[str, str], ual) -> int:
    """Other faces on the same head, as offsets the game blends between
    (blend shapes, `head<k>` and `headn<k>` vertex attributes here). Each is
    the same MakeHuman human built again with other macros (`spec["heads"]`,
    each merged over `spec["macro"]`) and fitted the same way, so its mesh has
    the base human's topology. Only the head moves: the offsets are weighted
    by the head bone's weight, aligned so the eyes stay where they are, and
    kept from growing out of the helmet above the brow or into the glasses
    round the eyes."""
    eyes = next(o for o in clothes if o["role"] == "eyes")
    hair = [o for o in clothes if o["role"] == "hair"]
    base, base_n = point_coords(human), point_normals(human)
    base_eyes = point_coords(eyes)
    eye_z = float(base_eyes[:, 2].mean())
    names, w = group_weights(human)
    mask = np.clip(w[:, names.index("DEF-head")] if "DEF-head" in names else np.zeros(len(base)), 0.0, 1.0)
    front = base[:, 1] < (base_eyes[:, 1].mean() + 0.03)
    # Only a helmet or glasses limit how far a face may grow.
    gear = spec.get("gear", {})
    cap = "helmet" in gear or "glasses" in gear
    for k, head in enumerate(spec["heads"]):
        vspec = {key: v for key, v in spec.items() if key not in ("skin", "heads")}
        merged = json.loads(json.dumps(spec.get("macro", {})))
        for key, v in head.items():
            if key == "race":
                merged["race"] = dict(v)
            elif key != "targets":
                merged[key] = v
        vspec["macro"] = merged
        # Region targets on top (a gaunt face, a swollen one): MakeHuman's
        # modifiers by name, over the kit's own.
        vspec["targets"] = {**spec.get("targets", {}), **head.get("targets", {})}
        vh, vrig, vclothes = make_human(vspec, assets)
        fit_to_skeleton(vh, vrig, vclothes, ual)
        vco = point_coords(vh)
        if len(vco) != len(base):
            raise SystemExit(f"head shape {k}: {len(vco)} vertices, the base has {len(base)}")
        veyes = next(o for o in vclothes if o["role"] == "eyes")
        de = point_coords(veyes) - base_eyes
        align = de.mean(axis=0)
        d = (vco - base - align) * mask[:, None]
        de = de - align
        dn = (point_normals(vh) - base_n) * mask[:, None]
        if cap:
            # Never further out than the base head under the helmet, nor in
            # front of it at the eyes, where the glasses sit.
            out = np.einsum("ij,ij->i", d, base_n)
            capped = (base[:, 2] > eye_z + 0.02) | (front & (np.abs(base[:, 2] - eye_z) < 0.025))
            d -= np.where(capped & (out > 0), out, 0.0)[:, None] * base_n
        set_vector_attribute(human, f"head{k}", d)
        set_vector_attribute(human, f"headn{k}", dn)
        set_vector_attribute(eyes, f"head{k}", de)
        set_vector_attribute(eyes, f"headn{k}", np.zeros_like(de))
        # Hair cards follow the new scalp: the same hair fitted to that head.
        for h in hair:
            vhair = next(o for o in vclothes if o.get("source") == h.get("source"))
            dh = point_coords(vhair) - point_coords(h) - align
            set_vector_attribute(h, f"head{k}", dh)
            set_vector_attribute(h, f"headn{k}", np.zeros_like(dh))
        log(f"head shape {k}: largest offset {np.linalg.norm(d, axis=1).max() * 1000:.1f} mm")
        for o in [vh, *vclothes]:
            bpy.data.objects.remove(o)
    return len(spec["heads"])


# --- Hair and stubble -------------------------------------------------------------


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def paint_hair(human, eyes, spec: dict):
    """Short hair and stubble, painted rather than modelled: two per-vertex
    masks on the head, `hair` (the scalp inside a hairline that runs from the
    forehead over the temples and ears down to the nape) and `stubble` (the
    jaw, cheeks, and upper lip). The skin bake turns them into fine strands of
    the hair colour with a little relief (`add_hair`). MakeHuman's hair is
    alpha-tested cards, which the one opaque character material cannot draw;
    a close crop reads as hair at game distances without them.

    `spec`: `colour` (sRGB), `front` (hairline height above the eyes, m),
    `nape` (how far below the eyes it reaches at the back, m), `density`
    (0..1), and `stubble` (0..1)."""
    me = human.data
    co = np.zeros(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3) @ np.array(human.matrix_world.to_3x3()).T + np.array(human.matrix_world.translation)
    eye = np.array([tuple(eyes.matrix_world @ v.co) for v in eyes.data.vertices])
    eye_z = float(eye[:, 2].mean())
    head = np.zeros(len(co))
    for name in ("DEF-head", "DEF-neck"):
        g = human.vertex_groups.get(name)
        if g is None:
            continue
        for v in me.vertices:
            for e in v.groups:
                if e.group == g.index:
                    head[v.index] += e.weight
    on_head = (head > 0.3) & (co[:, 2] > eye_z - 0.16)
    near = co[on_head & (np.abs(co[:, 2] - eye_z) < 0.03)]
    front, back = float(near[:, 1].min()), float(near[:, 1].max())
    # 0 at the face, 1 at the back of the head.
    u = np.clip((co[:, 1] - front) / max(back - front, 1e-6), 0.0, 1.0)
    side = np.abs(co[:, 0])
    hairline = eye_z + spec.get("front", 0.055) - (spec.get("front", 0.055) + spec.get("nape", 0.075)) * smoothstep(0.42, 0.95, u)
    # Over the ears the line rises; sideburns come down in front of them.
    ear = smoothstep(0.045, 0.065, side) * smoothstep(0.38, 0.5, u) * (1.0 - smoothstep(0.66, 0.78, u))
    burns = smoothstep(0.05, 0.065, side) * smoothstep(0.3, 0.36, u) * (1.0 - smoothstep(0.38, 0.42, u))
    hairline = hairline + 0.035 * ear - 0.03 * burns
    hair = smoothstep(hairline - 0.006, hairline + 0.006, co[:, 2]) * on_head * spec.get("density", 1.0)
    # Stubble: the front of the head below the cheekbones, above the jaw line.
    mouth = (side < 0.026) & (np.abs(co[:, 2] - (eye_z - 0.075)) < 0.009)
    jaw = smoothstep(eye_z - 0.16, eye_z - 0.13, co[:, 2]) * (1.0 - smoothstep(eye_z - 0.05, eye_z - 0.035, co[:, 2]))
    stubble = jaw * (1.0 - smoothstep(0.42, 0.55, u)) * on_head * ~mouth * spec.get("stubble", 0.0)
    # Skin's own variation, so the face does not read as one waxy surface:
    # `oil` where skin is glossier (the forehead, the nose, the lips), `flush`
    # where it is redder (cheeks, nose, ears, lips), `shade` under the eyes.
    def box(x, lo, hi, soft):
        return smoothstep(lo - soft, lo + soft, x) * (1.0 - smoothstep(hi - soft, hi + soft, x))

    face = on_head * (1.0 - smoothstep(0.3, 0.42, u))
    dz = co[:, 2] - eye_z
    forehead = box(dz, 0.02, spec.get("front", 0.055) + 0.01, 0.01) * (1.0 - smoothstep(0.03, 0.05, side))
    nose = box(dz, -0.055, 0.0, 0.008) * (1.0 - smoothstep(0.01, 0.02, side))
    cheeks = box(dz, -0.055, -0.012, 0.01) * box(side, 0.022, 0.058, 0.008)
    lips = box(dz, -0.086, -0.064, 0.003) * (1.0 - smoothstep(0.02, 0.027, side))
    ears = smoothstep(0.058, 0.066, side) * box(u, 0.36, 0.64, 0.04) * box(dz, -0.045, 0.025, 0.01) * on_head
    under = box(dz, -0.026, -0.008, 0.004) * box(side, 0.012, 0.045, 0.006)
    oil = np.clip(forehead * 0.75 + nose + lips * 0.8 + cheeks * 0.25, 0.0, 1.0) * face
    flush = np.clip(cheeks * 0.6 + nose * 0.55 + lips + ears * 0.7, 0.0, 1.0) * (face + ears).clip(0, 1)
    shade = under * face
    for name, values in (("hair", hair), ("stubble", stubble), ("oil", oil), ("flush", flush), ("shade", shade)):
        attr = me.attributes.get(name) or me.attributes.new(name, "FLOAT", "POINT")
        attr.data.foreach_set("value", values.astype(np.float32))
    human["hair_colour"] = list(spec.get("colour", (0.06, 0.045, 0.035)))
    log(f"{human.name}: hair on {int((hair > 0.5).sum())} vertices, stubble on {int((stubble > 0.2).sum())}")


def add_hair(nt, base, normal, colour):
    """Mixes the painted `hair` and `stubble` masks into a skin material:
    strands of `colour` (sRGB) over the scalp and a dark shadow of stubble,
    with a little relief. Returns (base colour, normal)."""
    n = Nodes(nt)
    hair_node = nt.nodes.new("ShaderNodeAttribute")
    hair_node.attribute_name = "hair"
    stub_node = nt.nodes.new("ShaderNodeAttribute")
    stub_node.attribute_name = "stubble"
    # Strands: fine noise stretched along the head (object space, metres).
    stretch = n.new("ShaderNodeMapping")
    stretch.inputs["Scale"].default_value = (1.0, 0.35, 1.0)
    nt.links.new(n.coord, stretch.inputs["Vector"])
    strands = n.noise(2400.0, 2.0, stretch.outputs[0])
    clumps = n.noise(180.0, 2.0)
    cover = n.math("MULTIPLY", hair_node.outputs["Fac"],
                   n.math("ADD", 0.55, n.math("MULTIPLY", n.math("ADD", strands, n.math("MULTIPLY", clumps, 0.5)), 0.6)), clamp=True)
    dots = n.math("SUBTRACT", n.math("MULTIPLY", n.noise(3200.0, 1.0), 2.2), 0.9, clamp=True)
    shadow = n.math("MULTIPLY", stub_node.outputs["Fac"], n.math("ADD", 0.35, n.math("MULTIPLY", dots, 0.5)))
    lin = [c ** 2.2 for c in colour]
    tone = n.new("ShaderNodeRGB")
    tone.outputs[0].default_value = (*lin, 1.0)
    shade = n.new("ShaderNodeMix")
    shade.data_type = "RGBA"
    shade.blend_type = "MULTIPLY"
    nt.links.new(n.math("ADD", 0.7, n.math("MULTIPLY", strands, 0.6)), shade.inputs["Factor"])
    nt.links.new(tone.outputs[0], shade.inputs[6])
    shade.inputs[7].default_value = (0.8, 0.8, 0.8, 1.0)
    mix = n.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    nt.links.new(cover, mix.inputs["Factor"])
    nt.links.new(base, mix.inputs[6])
    nt.links.new(shade.outputs[2], mix.inputs[7])
    darken = n.new("ShaderNodeMix")
    darken.data_type = "RGBA"
    darken.blend_type = "MULTIPLY"
    nt.links.new(n.math("MULTIPLY", shadow, 0.55), darken.inputs["Factor"])
    nt.links.new(mix.outputs[2], darken.inputs[6])
    darken.inputs[7].default_value = (*[c * 0.6 for c in lin], 1.0)
    height = n.math("ADD", n.math("MULTIPLY", cover, strands), n.math("MULTIPLY", shadow, dots))
    bump = n.new("ShaderNodeBump", Strength=0.35, Distance=0.0005, Height=height)
    if normal is not None:
        nt.links.new(normal, bump.inputs["Normal"])
    # How much of each texel is hair: the game recolours it per soldier
    # (`hair_colour` in shaders/character.gdshader), from the blue channel of
    # the ORM map, which bare skin (never metallic) does not otherwise use.
    mask = n.math("MAXIMUM", cover, n.math("MULTIPLY", shadow, 0.9), clamp=True)
    return darken.outputs[2], bump.outputs[0], mask


def add_skin(nt, base):
    """Skin's own variation from the painted `oil`, `flush`, and `shade` masks
    (paint_hair): redder cheeks, nose, ears, and lips, darker under the eyes,
    and glossier where skin is oily. Returns (base colour, roughness)."""
    n = Nodes(nt)
    attrs = {}
    for name in ("oil", "flush", "shade"):
        a = nt.nodes.new("ShaderNodeAttribute")
        a.attribute_name = name
        attrs[name] = a.outputs["Fac"]
    blotch = n.noise(60.0, 3.0)
    flush = n.math("MULTIPLY", attrs["flush"], n.math("ADD", 0.7, n.math("MULTIPLY", blotch, 0.6)))
    red = n.new("ShaderNodeMix")
    red.data_type = "RGBA"
    red.blend_type = "MULTIPLY"
    nt.links.new(n.math("MULTIPLY", flush, 0.55), red.inputs["Factor"])
    nt.links.new(base, red.inputs[6])
    red.inputs[7].default_value = (1.0, 0.8, 0.78, 1.0)
    dark = n.new("ShaderNodeMix")
    dark.data_type = "RGBA"
    dark.blend_type = "MULTIPLY"
    nt.links.new(n.math("MULTIPLY", attrs["shade"], 0.3), dark.inputs["Factor"])
    nt.links.new(red.outputs[2], dark.inputs[6])
    dark.inputs[7].default_value = (0.72, 0.66, 0.68, 1.0)
    rough = n.math("SUBTRACT", 0.58, n.math("MULTIPLY", attrs["oil"], 0.16))
    rough = n.math("ADD", rough, n.math("MULTIPLY", n.math("SUBTRACT", n.noise(90.0, 2.0), 0.5), 0.08), clamp=True)
    return dark.outputs[2], rough


def trim_hair(obj, eye_z: float, spec: dict):
    """A zombie's hair cards (MakeHuman's alpha-tested hair, drawn with its own
    small material: `zombie_hair` in rust/game/src/character/palette.rs),
    thinned where the dead have lost it: `bald` [height above the eyes, how far
    forward of the head's middle, radius] clears a crown or a receding front,
    and `torn` [[x, behind the head's middle, above the eyes, radius], ...]
    tears out clumps (a scalp wound). The
    painted crop shows through as the scalp. The cards follow the head bone
    rigidly."""
    co = point_coords(obj) @ np.array(obj.matrix_world.to_3x3()).T + np.array(obj.matrix_world.translation)
    mid_y = float((co[:, 1].min() + co[:, 1].max()) / 2)
    doomed = np.zeros(len(co), bool)
    if spec.get("bald"):
        up, fwd, r = spec["bald"]
        centre = np.array([0.0, mid_y - fwd, eye_z + up])
        doomed |= np.linalg.norm(co - centre, axis=1) < r
    for x, back, up, r in spec.get("torn", []):
        doomed |= np.linalg.norm(co - np.array([x, mid_y + back, eye_z + up]), axis=1) < r
    if doomed.any():
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bm.verts.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.verts[int(i)] for i in np.nonzero(doomed)[0]], context="VERTS")
        bm.to_mesh(obj.data)
        bm.free()
    obj.vertex_groups.clear()
    obj.vertex_groups.new(name="DEF-head").add(list(range(len(obj.data.vertices))), 1.0, "REPLACE")
    log(f"{obj.name}: hair cards {len(obj.data.polygons)} faces, {int(doomed.sum())} vertices trimmed")


def export_hair(objs, path: Path, roles: list[str]):
    """The hair cards on their own source UVs (each hair's texture; the build
    tool places it in the shared hair atlas), as an .npz like `export_npz`."""
    for o in objs:
        me = o.data
        for name, value in (("part_role", roles.index("hair")), ("part_group", 0)):
            attr = me.attributes.get(name) or me.attributes.new(name, "INT", "FACE")
            attr.data.foreach_set("value", [value] * len(me.polygons))
        # One UV map, named alike on every hair, so they join.
        for uv in list(me.uv_layers)[1:]:
            me.uv_layers.remove(uv)
        me.uv_layers[0].name = "hair_uv"
        o.data.materials.clear()
    select_only(*objs, active=objs[0])
    if len(objs) > 1:
        bpy.ops.object.join()
    joined = bpy.context.view_layer.objects.active
    export_npz(joined, path, roles, uvmap="hair_uv")


# --- Bake materials ---------------------------------------------------------------


def source_images(obj) -> dict[str, bpy.types.Image]:
    found = {}
    for m in obj.data.materials:
        if not (m and m.node_tree):
            continue
        for n in m.node_tree.nodes:
            if n.type == "TEX_IMAGE" and n.image:
                key = n.name.replace("Texture", "")  # diffuse, normalmap, bumpmap
                found.setdefault(key, n.image)
    return found


def bake_material(obj, role: str, role_index: int, settings: dict, decay: dict | None = None) -> bpy.types.Material:
    """One material per part for baking: its own textures through its own UVs
    (unless `use_diffuse` is off), plus procedural relief and colour variation,
    on a Principled BSDF whose emission is the albedo (for EMIT bakes). Nodes
    named "role" and "metal" hold constants for those bakes."""
    imgs = source_images(obj)
    m = bpy.data.materials.new(f"bake_{obj.name}")
    m.use_nodes = True
    nt = m.node_tree
    nodes, links = nt.nodes, nt.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    links.new(bsdf.outputs[0], out.inputs[0])
    uv = nodes.new("ShaderNodeUVMap")
    uv.uv_map = "UVMap"
    colour = settings.get("colour", (0.5, 0.5, 0.5))
    if "diffuse" in imgs and settings.get("use_diffuse", True):
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = imgs["diffuse"]
        links.new(uv.outputs[0], tex.inputs[0])
        base = tex.outputs[0]
    else:
        rgb = nodes.new("ShaderNodeRGB")
        rgb.outputs[0].default_value = (*colour, 1.0)
        base = rgb.outputs[0]
    normal = None
    if "normalmap" in imgs and settings.get("use_normal", True):
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = imgs["normalmap"]
        tex.image.colorspace_settings.name = "Non-Color"
        links.new(uv.outputs[0], tex.inputs[0])
        nm = nodes.new("ShaderNodeNormalMap")
        nm.uv_map = "UVMap"
        nm.inputs["Strength"].default_value = settings.get("normal_strength", 1.0)
        links.new(tex.outputs[0], nm.inputs["Color"])
        normal = nm.outputs[0]
    elif "bumpmap" in imgs and settings.get("use_bump", True):
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = imgs["bumpmap"]
        tex.image.colorspace_settings.name = "Non-Color"
        links.new(uv.outputs[0], tex.inputs[0])
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = settings.get("bump_strength", 0.3)
        links.new(tex.outputs[0], bump.inputs["Height"])
        normal = bump.outputs[0]
    if settings.get("gore"):
        # Modelled gore (tools/blender_gore.py): its colour and roughness per
        # vertex, with wet, fibrous relief.
        col = nodes.new("ShaderNodeAttribute")
        col.attribute_name = "gore_col"
        base = col.outputs["Color"]
        gr = nodes.new("ShaderNodeAttribute")
        gr.attribute_name = "gore_rough"
        sep = nodes.new("ShaderNodeSeparateColor")
        links.new(gr.outputs["Color"], sep.inputs[0])
        n = Nodes(nt)
        stretch = n.new("ShaderNodeMapping")
        stretch.inputs["Scale"].default_value = (1.0, 1.0, 0.25)
        nt.links.new(n.coord, stretch.inputs["Vector"])
        fibres = n.math("ADD", n.noise(900.0, 3.0, stretch.outputs[0]), n.math("MULTIPLY", n.noise(150.0, 2.0), 0.6))
        bump = n.new("ShaderNodeBump", Strength=settings.get("bump", 0.5), Distance=0.0015, Height=fibres)
        normal = bump.outputs[0]
        rough = n.math("ADD", sep.outputs[0], n.math("MULTIPLY", n.math("SUBTRACT", n.noise(300.0, 2.0), 0.5), 0.2), clamp=True)
        links.new(base, bsdf.inputs["Base Color"])
        links.new(base, bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = 1.0
        links.new(rough, bsdf.inputs["Roughness"])
        links.new(normal, bsdf.inputs["Normal"])
        for name, value in (("role", (role_index + 0.5) / 16.0), ("metal", 0.0), ("group", (int(obj.get("group", 0)) + 0.5) / 16.0)):
            rgb = nodes.new("ShaderNodeRGB")
            rgb.name = name
            rgb.outputs[0].default_value = (value, value, value, 1.0)
        return m
    hair_mask = None
    if "hair" in obj.data.attributes and obj.get("hair_colour"):
        base, normal, hair_mask = add_hair(nt, base, normal, tuple(obj["hair_colour"]))
    detail = settings.get("detail")
    rough = None
    if "oil" in obj.data.attributes and role == "skin" and settings.get("variation"):
        base, rough = add_skin(nt, base)
    if detail:
        normal, base, rough = add_detail(nt, detail, normal, base, settings.get("roughness", 0.8))
    if settings.get("folds"):
        normal = add_folds(nt, settings["folds"], normal)
    if settings.get("grime"):
        base, rough = add_grime(nt, settings["grime"], base, rough, settings.get("roughness", 0.8))
    if decay and role != "eyes":
        if rough is None:
            rough = nodes.new("ShaderNodeValue").outputs[0]
            rough.default_value = settings.get("roughness", 0.8)
        base, normal, rough = add_decay(nt, decay, role == "skin", base, normal, rough)
    links.new(base, bsdf.inputs["Base Color"])
    links.new(base, bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 1.0
    if rough is not None:
        links.new(rough, bsdf.inputs["Roughness"])
    else:
        bsdf.inputs["Roughness"].default_value = settings.get("roughness", 0.8)
    if normal is not None:
        links.new(normal, bsdf.inputs["Normal"])
    for name, value in (
        ("role", (role_index + 0.5) / 16.0),
        ("metal", settings.get("metallic", 0.0)),
        ("group", (int(obj.get("group", 0)) + 0.5) / 16.0),
    ):
        if name == "metal" and hair_mask is not None and role == "skin" and settings.get("variation"):
            # Skin stores its hair mask where metallic would go.
            grey = nodes.new("ShaderNodeCombineColor")
            grey.name = name
            for i in range(3):
                links.new(hair_mask, grey.inputs[i])
            continue
        rgb = nodes.new("ShaderNodeRGB")
        rgb.name = name
        rgb.outputs[0].default_value = (value, value, value, 1.0)
    return m


class Nodes:
    """Terse node building for procedural relief."""

    def __init__(self, nt):
        self.nt = nt
        self.coord = nt.nodes.new("ShaderNodeTexCoord").outputs["Object"]

    def new(self, kind, **inputs):
        n = self.nt.nodes.new(kind)
        for k, v in inputs.items():
            self.set(n.inputs[k], v)
        return n

    def set(self, socket, value):
        if hasattr(value, "is_output") or isinstance(value, bpy.types.NodeSocket):
            self.nt.links.new(value, socket)
        else:
            socket.default_value = value

    def math(self, op, a, b=0.0, c=0.0, clamp=False):
        n = self.nt.nodes.new("ShaderNodeMath")
        n.operation = op
        n.use_clamp = clamp
        self.set(n.inputs[0], a)
        self.set(n.inputs[1], b)
        self.set(n.inputs[2], c)
        return n.outputs[0]

    def axis(self, i):
        sep = self.nt.nodes.new("ShaderNodeSeparateXYZ")
        self.nt.links.new(self.coord, sep.inputs[0])
        return sep.outputs[i]

    def noise(self, scale, detail=2.0, vector=None):
        n = self.new("ShaderNodeTexNoise", Scale=scale, Detail=detail)
        self.nt.links.new(vector or self.coord, n.inputs["Vector"])
        return n.outputs["Fac"]

    def bands(self, value, period, duty, soft=0.15):
        """1 on the first `duty` of every `period`, softly."""
        f = self.math("FRACT", self.math("DIVIDE", value, period))
        tri = self.math("ABSOLUTE", self.math("SUBTRACT", f, duty / 2))
        return self.math("SUBTRACT", 1.0, self.math("SMOOTH_MIN", self.math("MULTIPLY", tri, 1.0 / (duty / 2)), 1.0, soft), clamp=True)


def add_detail(nt, detail: dict, normal, base, roughness: float):
    """Procedural relief and colour in object space (metres): ripstop and knit
    cloth, MOLLE webbing, cordura, nylon strap weave, velcro, rubber grain, and
    fine grit for coated plastic. Returns (normal, base colour, roughness)."""
    n = Nodes(nt)
    kind = detail["kind"]
    x, y, z = n.axis(0), n.axis(1), n.axis(2)
    fine = n.math("MULTIPLY", n.noise(detail.get("noise_scale", 900.0), 2.0), detail.get("fine", 1.0))
    if kind == "ripstop":
        grid = n.math("MAXIMUM", n.bands(n.math("ADD", x, y), 0.006, 0.12), n.bands(z, 0.006, 0.12))
        height = n.math("ADD", grid, n.math("MULTIPLY", fine, 0.6))
    elif kind == "knit":
        ribs = n.bands(n.math("ADD", x, y), 0.004, 0.55, 0.5)
        height = n.math("ADD", ribs, n.math("MULTIPLY", fine, 0.6))
    elif kind == "molle":
        # 25 mm webbing rows every 50 mm, bar-tacked every 38 mm, on cordura.
        rows = n.bands(z, 0.05, 0.5, 0.08)
        tacks = n.bands(n.math("ADD", x, y), 0.038, 0.12, 0.2)
        strips = n.math("MULTIPLY", rows, n.math("SUBTRACT", 1.0, n.math("MULTIPLY", tacks, 0.7)))
        height = n.math("ADD", strips, n.math("MULTIPLY", fine, 0.3))
    elif kind == "cordura":
        weave = n.noise(350.0, 2.0)
        seam = n.noise(25.0, 0.0)
        height = n.math("ADD", n.math("MULTIPLY", weave, 0.6), n.math("MULTIPLY", n.math("ADD", fine, seam), 0.4))
    elif kind == "strap":
        weave = n.bands(n.math("SUBTRACT", n.math("ADD", x, y), z), 0.0035, 0.5, 0.35)
        height = n.math("ADD", weave, n.math("MULTIPLY", fine, 0.4))
    elif kind == "velcro":
        height = n.math("ADD", n.noise(1800.0, 1.0), n.math("MULTIPLY", fine, 0.5))
    elif kind == "lugs":
        # A lugged tread: angled blocks 11 mm apart along the foot, mirrored
        # between the feet, deep enough to read on the sole's sides.
        chevron = n.bands(n.math("ADD", y, n.math("MULTIPLY", n.math("ABSOLUTE", x), 0.7)), 0.011, 0.55, 0.1)
        height = n.math("ADD", chevron, n.math("MULTIPLY", fine, 0.15))
    elif kind == "grain":
        vor = n.new("ShaderNodeTexVoronoi", Scale=detail.get("scale", 600.0))
        nt.links.new(n.coord, vor.inputs["Vector"])
        height = vor.outputs["Distance"]
    else:  # grit
        height = n.math("ADD", n.noise(detail.get("scale", 400.0), 3.0), n.math("MULTIPLY", fine, 0.3))
    bump = n.new("ShaderNodeBump", Strength=detail.get("strength", 0.2), Distance=detail.get("distance", 0.0008), Height=height)
    if normal is not None:
        nt.links.new(normal, bump.inputs["Normal"])
    # Colour: recesses darker, a low-frequency fade, and fine fibre noise.
    fade = n.noise(detail.get("fade_scale", 6.0), 3.0)
    shade = n.math("ADD", 0.72, n.math("MULTIPLY", n.math("MINIMUM", height, 1.0), detail.get("cavity", 0.22)))
    shade = n.math("MULTIPLY", shade, n.math("ADD", 0.86, n.math("MULTIPLY", fade, detail.get("fade", 0.28))))
    mix = n.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 1.0
    nt.links.new(base, mix.inputs[6])
    val = n.new("ShaderNodeCombineXYZ", X=shade, Y=shade, Z=shade)
    nt.links.new(val.outputs[0], mix.inputs[7])
    rough = n.math("ADD", roughness, n.math("MULTIPLY", n.math("SUBTRACT", fine, 0.5), 0.12), clamp=True)
    return bump.outputs[0], mix.outputs[2], rough


def add_folds(nt, folds: dict, normal):
    """Soft creases in object space (metres): ridges that run round a limb
    (stretched along Z), as cloth bunches across the joints, rather than a
    speckle of fibres that the atlas's texels only alias."""
    n = Nodes(nt)
    stretch = n.new("ShaderNodeVectorMath")
    stretch.operation = "MULTIPLY"
    nt.links.new(n.coord, stretch.inputs[0])
    stretch.inputs[1].default_value = (1.0, 1.0, folds.get("stretch", 4.0))
    wave = n.new("ShaderNodeTexNoise", Scale=folds.get("scale", 22.0), Detail=2.0, Roughness=0.45)
    nt.links.new(stretch.outputs[0], wave.inputs["Vector"])
    ridge = n.math("ABSOLUTE", n.math("SUBTRACT", wave.outputs["Fac"], 0.5))
    height = n.math("SUBTRACT", 0.5, ridge)
    bump = n.new("ShaderNodeBump", Strength=folds.get("strength", 0.5), Distance=folds.get("distance", 0.003), Height=height)
    if normal is not None:
        nt.links.new(normal, bump.inputs["Normal"])
    return bump.outputs[0]


def add_grime(nt, grime: dict, base, rough, roughness: float):
    """Dirt worked into cloth and boots: darkest at the ground and fading
    up the leg (`up_to` metres, rest-pose height), patchy, with dust pale at
    the very bottom, and a little rougher where it lies. Tinted roles keep
    only value, so this darkens and lightens; it does not tint."""
    n = Nodes(nt)
    z = n.axis(2)
    t = n.math("DIVIDE", n.math("SUBTRACT", grime.get("up_to", 0.6), z), grime.get("up_to", 0.6), clamp=True)
    patch = n.noise(grime.get("scale", 9.0), 3.0)
    dirt = n.math("MULTIPLY", n.math("POWER", t, 1.6), n.math("ADD", 0.45, n.math("MULTIPLY", patch, 0.9)), clamp=True)
    dark = n.math("SUBTRACT", 1.0, n.math("MULTIPLY", dirt, grime.get("strength", 0.3)))
    mix = n.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 1.0
    nt.links.new(base, mix.inputs[6])
    val = n.new("ShaderNodeCombineXYZ", X=dark, Y=dark, Z=dark)
    nt.links.new(val.outputs[0], mix.inputs[7])
    out = mix.outputs[2]
    if grime.get("dust"):
        # Pale dust where the boots meet the ground.
        d = n.math("MULTIPLY", n.math("DIVIDE", n.math("SUBTRACT", grime.get("dust_to", 0.08), z), grime.get("dust_to", 0.08), clamp=True),
                   n.math("ADD", 0.5, n.math("MULTIPLY", n.noise(40.0, 2.0), 0.8)), clamp=True)
        dust = n.new("ShaderNodeMix")
        dust.data_type = "RGBA"
        nt.links.new(n.math("MULTIPLY", d, grime["dust"]), dust.inputs["Factor"])
        nt.links.new(out, dust.inputs[6])
        dust.inputs[7].default_value = (0.62, 0.58, 0.52, 1.0)
        out = dust.outputs[2]
    r0 = rough if rough is not None else roughness
    r = n.math("ADD", r0, n.math("MULTIPLY", dirt, grime.get("rough", 0.06)), clamp=True)
    return out, r


def add_decay(nt, decay: dict, skin: bool, base, normal, rough):
    """A zombie's decay, painted into its bake (object space, metres, the
    rest pose): grime over everything and mud rising from the hems; wounds
    (`decay["wounds"]`, each [x, y, z, radius]) with blood soaked out round
    them and run down below; a bloody mouth and chin (`decay["mouth"]`, placed
    from the eyes in `main`); rips
    in the cloth (`decay["tears"]`, [x, y, z, length]); and on skin, bruising
    and veins. Returns (base colour, normal, roughness)."""
    n = Nodes(nt)
    coord = n.coord
    x, y, z = n.axis(0), n.axis(1), n.axis(2)
    seed = float(decay.get("seed", 0))

    def vec(v):
        node = n.new("ShaderNodeCombineXYZ", X=v[0], Y=v[1], Z=v[2])
        return node.outputs[0]

    def vmath(op, a, b):
        node = nt.nodes.new("ShaderNodeVectorMath")
        node.operation = op
        n.set(node.inputs[0], a)
        n.set(node.inputs[1], b)
        return node.outputs["Value"] if op in ("DISTANCE", "LENGTH", "DOT_PRODUCT") else node.outputs["Vector"]

    def stretched_noise(scale, stretch, detail=3.0):
        mp = n.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = stretch
        mp.inputs["Location"].default_value = (seed * 1.7, seed * 0.3, seed * 2.9)
        nt.links.new(coord, mp.inputs["Vector"])
        return n.noise(scale, detail, mp.outputs[0])

    def smooth(e0, e1, v):
        node = nt.nodes.new("ShaderNodeMapRange")
        node.interpolation_type = "SMOOTHSTEP"
        for name, value in (("Value", v), ("From Min", e0), ("From Max", e1), ("To Min", 0.0), ("To Max", 1.0)):
            n.set(node.inputs[name], value)
        return node.outputs[0]

    wobble = n.math("SUBTRACT", stretched_noise(14.0, (1.0, 1.0, 1.0), 4.0), 0.5)
    ragged = n.math("SUBTRACT", stretched_noise(60.0, (1.0, 1.0, 1.0), 3.0), 0.5)
    blood = 0.0
    wound = 0.0
    crust = 0.0
    for wx, wy, wz, r in decay.get("wounds", []) + ([decay["mouth"]] if decay.get("mouth") else []):
        d = vmath("DISTANCE", coord, vec((wx, wy, wz)))
        # A ragged stain: the distance field broken up at two scales, cut
        # with a hard-ish edge where the cloth or skin stopped soaking.
        field = n.math("SUBTRACT", 1.0, n.math("DIVIDE", d, r * 3.0))
        field = n.math("ADD", field, n.math("ADD", n.math("MULTIPLY", wobble, 0.55), n.math("MULTIPLY", ragged, 0.3)))
        soak = smooth(0.18, 0.32, field)
        blood = n.math("MAXIMUM", blood, soak)
        # Runs down the body below the wound, in streaks.
        dx = n.math("SQRT", n.math("ADD", n.math("POWER", n.math("SUBTRACT", x, wx), 2.0), n.math("POWER", n.math("SUBTRACT", y, wy), 2.0)))
        below = n.math("SUBTRACT", wz, z)
        streaks = smooth(0.52, 0.6, stretched_noise(30.0, (1.0, 1.0, 0.12), 2.0))
        run = n.math("MULTIPLY", n.math("MULTIPLY", smooth(r * 1.8, r * 0.5, dx), smooth(-0.01, 0.02, below)),
                     n.math("MULTIPLY", smooth(r * 9.0, r * 2.0, below), streaks))
        blood = n.math("MAXIMUM", blood, run)
        if [wx, wy, wz, r] != decay.get("mouth"):
            core = n.math("ADD", n.math("SUBTRACT", 1.0, n.math("DIVIDE", d, r)), n.math("MULTIPLY", ragged, 0.5))
            wound = n.math("MAXIMUM", wound, smooth(0.15, 0.35, core))
            crust = n.math("MAXIMUM", crust, n.math("MULTIPLY", smooth(-0.6, -0.1, core), smooth(0.35, 0.1, core)))
    rip = 0.0
    for tx, ty, tz, length in decay.get("tears", []):
        # A slit, longer across than down, with a frayed edge.
        mp = n.new("ShaderNodeMapping")
        mp.inputs["Location"].default_value = (-tx, -ty, -tz)
        nt.links.new(coord, mp.inputs["Vector"])
        sc = n.new("ShaderNodeMapping")
        sc.inputs["Scale"].default_value = (1.0 / length, 1.0 / length, 4.0 / length)
        nt.links.new(mp.outputs[0], sc.inputs["Vector"])
        d = vmath("LENGTH", sc.outputs[0], (0.0, 0.0, 0.0))
        fray = n.math("MULTIPLY", n.math("SUBTRACT", stretched_noise(220.0, (1.0, 1.0, 1.0), 2.0), 0.5), 0.5)
        rip = n.math("MAXIMUM", rip, smooth(1.0, 0.75, n.math("ADD", d, fray)))
    # The deepest part of each wound shows bone.
    bone = smooth(0.62, 0.8, wound) if decay.get("wounds") else 0.0
    # Scorch: a few charred patches with singed rims (cloth only).
    burn = n.math("ADD", stretched_noise(3.2, (1.0, 1.0, 1.4), 4.0), n.math("MULTIPLY", ragged, 0.25))
    level = 0.68 - 0.08 * float(decay.get("scorch", 1.0))
    char = smooth(level, level + 0.05, burn)
    singe = n.math("SUBTRACT", smooth(level - 0.07, level, burn), char, clamp=True)
    # Grime: blotches everywhere, mud from the ground up to the knees.
    blotch = smooth(0.36, 0.66, stretched_noise(5.0, (1.0, 1.0, 1.0), 4.0))
    mud = n.math("MULTIPLY", smooth(0.65, 0.1, z), smooth(0.3, 0.55, stretched_noise(11.0, (1.0, 1.0, 0.6), 3.0)))
    grime = n.math("ADD", n.math("MULTIPLY", blotch, decay.get("grime", 0.5)), n.math("MULTIPLY", mud, 0.9), clamp=True)

    def mix_rgb(a, b, fac):
        mix = n.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        n.set(mix.inputs["Factor"], fac)
        n.set(mix.inputs[6], a)
        n.set(mix.inputs[7], b)
        return mix.outputs[2]

    out = base
    if not skin:
        # Cloth dulls and yellows as it gets dirty.
        dull = n.new("ShaderNodeHueSaturation", Saturation=0.72, Value=0.7)
        n.set(dull.inputs["Color"], out)
        n.set(dull.inputs["Fac"], 1.0)
        out = dull.outputs[0]
        # Worn for weeks: everything yellowed and greyed, then blotched.
        out = mix_rgb(out, (0.32, 0.27, 0.2, 1.0), 0.18)
        out = mix_rgb(out, (0.15, 0.12, 0.085, 1.0), n.math("MULTIPLY", grime, 0.85))
    else:
        # Dead skin: the living colour drained to a grey olive, then mottled
        # with livor (purple-grey pooling, heaviest low on the body), bruises,
        # dark branching veins, and grime. Black Ops III's zombies: grey-green
        # flesh, purple mottling, visible veins.
        drain = n.new("ShaderNodeHueSaturation", Saturation=0.35, Value=0.78)
        n.set(drain.inputs["Color"], out)
        n.set(drain.inputs["Fac"], 1.0)
        out = mix_rgb(drain.outputs[0], (0.3, 0.31, 0.25, 1.0), 0.4)
        livor = n.math("MULTIPLY", smooth(0.42, 0.72, stretched_noise(8.0, (1.0, 1.0, 1.0), 4.0)),
                       n.math("ADD", 0.45, n.math("MULTIPLY", smooth(1.3, 0.4, z), 0.55)))
        out = mix_rgb(out, (0.2, 0.14, 0.2, 1.0), n.math("MULTIPLY", livor, 0.55))
        # Veins: the thin zero line of a noise, wandering like a vessel,
        # stretched along the limbs, showing in patches.
        ridge = n.math("ABSOLUTE", n.math("SUBTRACT", stretched_noise(16.0, (1.0, 1.0, 0.45), 3.0), 0.5))
        vein = n.math("MULTIPLY", smooth(0.025, 0.004, ridge), smooth(0.45, 0.68, stretched_noise(4.0, (1.0, 1.0, 1.0))))
        out = mix_rgb(out, (0.1, 0.09, 0.14, 1.0), n.math("MULTIPLY", vein, 0.75))
        bruise = smooth(0.55, 0.75, stretched_noise(7.0, (1.0, 1.0, 1.0), 3.0))
        out = mix_rgb(out, (0.22, 0.16, 0.15, 1.0), n.math("MULTIPLY", bruise, 0.5))
        out = mix_rgb(out, (0.16, 0.14, 0.1, 1.0), n.math("MULTIPLY", grime, 0.45))
        # Sunken, bruised sockets round the eyes and dark, cracked lips.
        for ex, ey, ez in decay.get("eyes", []):
            d = vmath("DISTANCE", coord, vec((ex, ey + 0.004, ez - 0.004)))
            ring = n.math("MULTIPLY", smooth(0.034, 0.012, d), n.math("ADD", 0.75, n.math("MULTIPLY", wobble, 0.5)))
            out = mix_rgb(out, (0.06, 0.035, 0.04, 1.0), n.math("MULTIPLY", ring, 0.85))
        if decay.get("mouth"):
            mx, my, mz, _ = decay["mouth"]
            d = vmath("DISTANCE", coord, vec((mx, my, mz + 0.012)))
            lips = smooth(0.03, 0.012, d)
            out = mix_rgb(out, (0.05, 0.015, 0.015, 1.0), n.math("MULTIPLY", lips, 0.8))
    # Blood: dark and drying at the edges, wet near wounds.
    # Old blood is brown and dry; nearer a wound it is darker and still wet.
    old = (0.05, 0.022, 0.014, 1.0)
    fresh = (0.1, 0.006, 0.004, 1.0)
    age = smooth(0.35, 0.65, n.math("ADD", stretched_noise(9.0, (1.0, 1.0, 1.0)), n.math("MULTIPLY", wound, 0.5)))
    out = mix_rgb(out, mix_rgb(old, fresh, age), n.math("MULTIPLY", blood, 0.9))
    if skin:
        flesh = mix_rgb((0.16, 0.012, 0.01, 1.0), (0.32, 0.08, 0.07, 1.0), smooth(0.3, 0.8, stretched_noise(400.0, (1.0, 1.0, 1.0), 2.0)))
        out = mix_rgb(out, flesh, wound)
        # Bone shows at the bottom of the deepest wounds: yellowed, stained.
        out = mix_rgb(out, (0.42, 0.37, 0.27, 1.0), n.math("MULTIPLY", bone, 0.9))
        out = mix_rgb(out, (0.035, 0.012, 0.008, 1.0), n.math("MULTIPLY", crust, 0.8))
    else:
        # Scorched: the warehouse burned round them. Charred black patches with
        # a brown singed rim.
        out = mix_rgb(out, (0.07, 0.045, 0.025, 1.0), n.math("MULTIPLY", singe, 0.8))
        out = mix_rgb(out, (0.018, 0.016, 0.015, 1.0), char)
        # The rip: a lighter frayed lip round torn-open skin and flesh.
        lip = n.math("SUBTRACT", smooth(0.0, 0.5, rip), smooth(0.5, 1.0, rip))
        out = mix_rgb(out, (0.35, 0.32, 0.28, 1.0), n.math("MULTIPLY", lip, 0.6))
        torn = mix_rgb((0.17, 0.15, 0.13, 1.0), (0.14, 0.02, 0.015, 1.0), smooth(0.4, 0.7, stretched_noise(80.0, (1.0, 1.0, 1.0), 2.0)))
        out = mix_rgb(out, torn, smooth(0.6, 0.95, rip))
    # Fresh blood is wet (the game's shader turns smooth, red texels glossy).
    wet = n.math("MULTIPLY", n.math("MULTIPLY", blood, age), 0.35)
    rough = n.math("SUBTRACT", rough, wet, clamp=True)
    rough = n.math("ADD", rough, n.math("MULTIPLY", grime, 0.05), clamp=True)
    if not skin:
        rough = n.math("ADD", rough, n.math("MULTIPLY", char, 0.1), clamp=True)
    # Relief: torn flesh, the rip's hollow, crusted blood.
    height = n.math("ADD", n.math("MULTIPLY", wound, stretched_noise(300.0, (1.0, 1.0, 1.0), 3.0)),
                    n.math("MULTIPLY", rip, -1.0))
    height = n.math("ADD", height, n.math("MULTIPLY", smooth(0.3, 0.6, blood), n.math("MULTIPLY", stretched_noise(500.0, (1.0, 1.0, 1.0)), 0.3)))
    if not skin:
        # Charred cloth crazes and flakes.
        height = n.math("ADD", height, n.math("MULTIPLY", char, n.math("MULTIPLY", stretched_noise(180.0, (1.0, 1.0, 1.0), 3.0), 0.6)))
    bump = n.new("ShaderNodeBump", Strength=0.8, Distance=0.003, Height=height)
    if normal is not None:
        nt.links.new(normal, bump.inputs["Normal"])
    return out, bump.outputs[0], rough


# --- Atlas and bakes --------------------------------------------------------------


def make_atlas(objs, density: dict[str, float], margin: float):
    """A second UV map, "atlas", packing every part's islands into one square,
    with texel density even across parts (times `density` per role)."""
    for o in objs:
        uv = o.data.uv_layers.new(name="atlas", do_init=True)
        o.data.uv_layers.active = uv
    select_only(*objs)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.object.mode_set(mode="OBJECT")
    for o in objs:
        f = density.get(o["role"], 1.0)
        if f != 1.0:
            uv = o.data.uv_layers["atlas"].data
            co = np.zeros(len(uv) * 2)
            uv.foreach_get("uv", co)
            uv.foreach_set("uv", co * math.sqrt(f))
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(udim_source="CLOSEST_UDIM", rotate=True, margin=margin, shape_method="CONCAVE")
    bpy.ops.object.mode_set(mode="OBJECT")


def new_image(name: str, size: int, data: bool) -> bpy.types.Image:
    img = bpy.data.images.new(name, size, size, alpha=False, float_buffer=False, is_data=data)
    img.colorspace_settings.name = "Non-Color" if data else "sRGB"
    return img


def bake_maps(objs, out: Path, size: int, ao_samples: int, ao_rounds: list | None = None):
    """Bakes every map into the atlas. `objs` are one object per part group.
    Occlusion bakes in rounds of (target groups, visible groups), so a face
    covering darkens neither the skin it replaces nor the other covering."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.use_denoising = False
    scene.render.bake.margin = 16
    scene.render.bake.margin_type = "EXTEND"
    scene.render.bake.use_selected_to_active = False
    if not scene.world:
        scene.world = bpy.data.worlds.new("World")
    # Contact occlusion only: creases, straps, and gear on cloth.
    scene.world.light_settings.distance = 0.2
    groups = sorted({int(o["group"]) for o in objs})
    rounds = ao_rounds or [[groups, groups]]
    images = {}
    passes = [
        ("albedo", "EMIT", False, 1, None),
        ("normal", "NORMAL", True, 1, None),
        ("rough", "ROUGHNESS", True, 1, None),
        ("role", "EMIT", True, 1, None),
        ("metal", "EMIT", True, 1, None),
        ("group", "EMIT", True, 1, None),
    ] + [(f"ao{k}", "AO", True, ao_samples, r) for k, r in enumerate(rounds)]
    for name, kind, data, samples, rnd in passes:
        img = new_image(name, size, data)
        scene.cycles.samples = samples
        for m in {m for o in objs for m in o.data.materials}:
            nt = m.node_tree
            node = nt.nodes.get("bake_target") or nt.nodes.new("ShaderNodeTexImage")
            node.name = "bake_target"
            node.image = img
            nt.nodes.active = node
            bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
            if name in ("role", "metal", "group"):
                for link in list(bsdf.inputs["Emission Color"].links):
                    nt.links.remove(link)
                nt.links.new(nt.nodes[name].outputs[0], bsdf.inputs["Emission Color"])
        targets = objs
        if rnd is not None:
            targets = [o for o in objs if int(o["group"]) in rnd[0]]
            for o in objs:
                o.hide_render = int(o["group"]) not in rnd[1]
        if not targets:
            continue
        select_only(*targets)
        log(f"baking {name}")
        started = time.time()
        bpy.ops.object.bake(type=kind, normal_space="TANGENT", uv_layer="atlas", use_clear=True, margin=16)
        log(f"baked {name} in {time.time() - started:.0f} s")
        img.filepath_raw = str(out / f"{name}.png")
        img.file_format = "PNG"
        img.save()
        images[name] = img
    for o in objs:
        o.hide_render = False
    # Occlusion: each texel from the round that baked its group.
    group_px = pixels(bpy.data.images["group"])[..., 0]
    group_id = np.clip((group_px * 16).astype(int), 0, 15)
    ao = np.ones_like(group_px)
    for k, (targets, _) in enumerate(rounds):
        img = bpy.data.images.get(f"ao{k}")
        if img is None:
            continue
        mask = np.isin(group_id, targets)
        ao[mask] = pixels(img)[..., 0][mask]
    img = new_image("ao", size, True)
    rgba = np.dstack([ao, ao, ao, np.ones_like(ao)])
    img.pixels.foreach_set(rgba.reshape(-1).astype(np.float32))
    img.filepath_raw = str(out / "ao.png")
    img.file_format = "PNG"
    img.save()
    images["ao"] = img
    for m in {m for o in objs for m in o.data.materials}:
        bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        bsdf.inputs["Emission Strength"].default_value = 0.0
    return images


def pixels(img) -> np.ndarray:
    w, h = img.size
    a = np.zeros(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(h, w, 4)


# --- Export -----------------------------------------------------------------------


def join_parts(objs, roles: list[str]):
    """One object for baking (Cycles bakes a single object far faster than
    sixty), remembering each face's role and part group."""
    for o in objs:
        me = o.data
        for name, value in (("part_role", roles.index(o["role"])), ("part_group", int(o.get("group", 0)))):
            if name not in me.attributes:
                attr = me.attributes.new(name, "INT", "FACE")
                attr.data.foreach_set("value", [value] * len(me.polygons))
    group = int(objs[0].get("group", 0))
    select_only(*objs, active=objs[0])
    if len(objs) > 1:
        bpy.ops.object.join()
    joined = bpy.context.view_layer.objects.active
    joined.name = "Character"
    joined["group"] = group
    return joined


def export_npz(obj, path: Path, roles: list[str], uvmap: str = "atlas"):
    """The mesh as triangles, split into parts by role and group, with
    per-corner data merged into vertices, in glTF's axes (+Y up, +Z forward)."""
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")
    bm.to_mesh(me)
    bm.free()
    me.calc_tangents(uvmap=uvmap)
    nl = len(me.loops)
    vi = np.zeros(nl, dtype=np.int64)
    me.loops.foreach_get("vertex_index", vi)
    co = np.zeros(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    nrm = np.zeros(nl * 3)
    me.corner_normals.foreach_get("vector", nrm)
    tan = np.zeros(nl * 3)
    me.loops.foreach_get("tangent", tan)
    sign = np.zeros(nl)
    me.loops.foreach_get("bitangent_sign", sign)
    uv = np.zeros(nl * 2)
    me.uv_layers[uvmap].data.foreach_get("uv", uv)
    nrm, tan, uv = nrm.reshape(-1, 3), tan.reshape(-1, 3), uv.reshape(-1, 2)
    starts = np.zeros(len(me.polygons), dtype=np.int64)
    me.polygons.foreach_get("loop_start", starts)
    face_role = np.zeros(len(me.polygons), dtype=np.int64)
    face_group = np.zeros(len(me.polygons), dtype=np.int64)
    me.attributes["part_role"].data.foreach_get("value", face_role)
    me.attributes["part_group"].data.foreach_get("value", face_group)
    names, w = group_weights(obj)
    morphs = []
    k = 0
    while f"head{k}" in me.attributes:
        pos = np.zeros(len(me.vertices) * 3, dtype=np.float32)
        me.attributes[f"head{k}"].data.foreach_get("vector", pos)
        nrm_d = np.zeros(len(me.vertices) * 3, dtype=np.float32)
        me.attributes[f"headn{k}"].data.foreach_get("vector", nrm_d)
        morphs.append((pos.reshape(-1, 3), nrm_d.reshape(-1, 3)))
        k += 1

    def yup(a):
        return np.column_stack([a[:, 0], a[:, 2], -a[:, 1]])

    parts = {}
    k = 0
    for role, group in sorted(set(zip(face_role.tolist(), face_group.tolist()))):
        faces = np.nonzero((face_role == role) & (face_group == group))[0]
        loops = (starts[faces][:, None] + np.arange(3)[None, :]).reshape(-1)
        key = np.column_stack([vi[loops], np.round(uv[loops] * 8192), np.round(nrm[loops] * 1000), np.round(tan[loops] * 1000), sign[loops]])
        _, first, inverse = np.unique(key, axis=0, return_index=True, return_inverse=True)
        sel = loops[first]
        parts[f"p{k}_positions"] = yup(co[vi[sel]])
        parts[f"p{k}_normals"] = yup(nrm[sel])
        parts[f"p{k}_tangents"] = np.column_stack([yup(tan[sel]), sign[sel]])
        parts[f"p{k}_uvs"] = np.column_stack([uv[sel, 0], 1.0 - uv[sel, 1]])
        parts[f"p{k}_weights"] = w[vi[sel]]
        parts[f"p{k}_bones"] = np.array(names)
        parts[f"p{k}_indices"] = inverse.reshape(-1, 3)
        parts[f"p{k}_meta"] = np.array([roles[role], str(group), f"{roles[role]}_{group}"])
        if morphs:
            parts[f"p{k}_morph_pos"] = np.stack([yup(mp[vi[sel]]) for mp, _ in morphs])
            parts[f"p{k}_morph_nrm"] = np.stack([yup(mn[vi[sel]]) for _, mn in morphs])
        log(f"export {roles[role]} group {group}: {len(first)} vertices, {len(faces)} triangles")
        k += 1
    parts["count"] = np.array(k)
    np.savez_compressed(path, **parts)


# (game mesh, high-detail mesh) pairs from the kit (tools/blender_vest.py).
GEAR_PAIRS: list = []


def build_kit(spec: dict, human, clothes, ual, head_pieces=()) -> list:
    """The modelled gear (tools/blender_gear.py) around the dressed body."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import blender_gear as gear

    frames = rest_frames(ual)
    eyes = next(o for o in clothes if o["role"] == "eyes")
    eye_z = float(np.mean([(eyes.matrix_world @ v.co).z for v in eyes.data.vertices]))
    hv = np.array([tuple(o.matrix_world @ v.co) for o in (human, *head_pieces) for v in o.data.vertices])
    upper = hv[hv[:, 2] > eye_z - 0.02]
    size = Vector((np.ptp(upper[:, 0]), np.ptp(upper[:, 1]), 0.0))
    centre = Vector((0.0, (upper[:, 1].min() + upper[:, 1].max()) / 2, eye_z + 0.012))
    top = float(hv[:, 2].max())
    near = hv[(np.abs(hv[:, 2] - eye_z) < 0.03) & (np.abs(hv[:, 0]) < 0.035)]
    face_front = float(near[:, 1].min())
    log(f"head: eyes {eye_z:.3f} top {top:.3f} size {tuple(round(x, 3) for x in size)} front {face_front:.3f}")
    body = gear.Body([human, *head_pieces] + [o for o in clothes if o["role"] != "eyes"])
    want = set(spec)
    out = []
    if "helmet" in want:
        out += gear.helmet(top, centre, size, body)
    if "glasses" in want:
        out += gear.glasses(centre, eye_z, face_front, size, body)
    if "balaclava" in want or "gaiter" in want:
        lower, upper = head_pieces
        out += [lower, upper]
        if "balaclava" in want:
            out.append(gear.face_cover([lower, upper], "balaclava", gear.BALACLAVA))
        if "gaiter" in want:
            out.append(gear.face_cover([lower], "gaiter", gear.GAITER))
    if "plate_carrier" in want or "belt" in want:
        import blender_vest as vest

        if "plate_carrier" in want:
            out += vest.plate_carrier(body, tuple(spec["plate_carrier"]))
        if "belt" in want:
            out += vest.belt(body, spec["belt"])
        # Their high-detail sources, baked with the clothes' (main).
        GEAR_PAIRS.extend(vest.PAIRS)
    if "drop_holster" in want:
        out += gear.drop_holster(body, frames["DEF-thigh.R"][0], frames["DEF-shin.R"][0])
    if "knee_pads" in want:
        out += gear.knee_pads(body, {s: (frames[f"DEF-shin.{s}"][0], frames[f"DEF-foot.{s}"][0]) for s in "LR"})
    if "arm_bands" in want:
        out += gear.arm_bands(body, {s: (frames[f"DEF-upper_arm.{s}"][0], frames[f"DEF-forearm.{s}"][0]) for s in "LR"})
    if "boot_shafts" in want:
        out += gear.boot_shafts(body, {s: (frames[f"DEF-shin.{s}"][0], frames[f"DEF-foot.{s}"][0]) for s in "LR"})
    if "blouses" in want:
        out += gear.blouses(body, {s: (frames[f"DEF-shin.{s}"][0], frames[f"DEF-foot.{s}"][0]) for s in "LR"}, spec["blouses"])
    if "boot_soles" in want:
        out += gear.boot_soles([o for o in clothes if o["role"] == "boots"])
    if "cuffs" in want:
        out += gear.cuffs(body, {s: (frames[f"DEF-forearm.{s}"][0], frames[f"DEF-hand.{s}"][0]) for s in "LR"})
    if "watch" in want:
        out += gear.watch(body, frames["DEF-forearm.L"][0], frames["DEF-hand.L"][0])
    # Skin and coverings under the helmet are never seen.
    shell = [o for o in out if o.name == "helmet_shell"]
    if shell:
        for o in [human, *head_pieces] + [o for o in out if o["role"] == "mask"]:
            gear.remove_hidden(o, shell, 0.06)
    for o in out:
        if o["role"] == "mask":
            decimate(o, spec.get("cover_decimate", 1.0))
    shirt = next((o for o in clothes if o["role"] == "uniform"), None)
    if shirt is not None and "plate_carrier" in want:
        import blender_vest as vest

        # The shoulder straps ride on the shirt over the shoulders.
        for o in out:
            if o.name.startswith("shoulder_strap"):
                vest.ride_shirt(o, shirt, spec["plate_carrier"][1] + 0.03, 0.04)
    if shirt is not None:
        plates = [o for o in out if o.name.startswith(("plate_", "cummerbund", "back_panel"))]
        # About 3 cm of cloth left under each plate's edge (four rings of the
        # twice-subdivided shirt): as a raised arm turns the shoulder blade,
        # the shirt slides out from under the back plate's top corner.
        gear.remove_hidden(shirt, plates, 0.02, margin=4)
        if shirt.get("decimate"):
            # The modelled shirt spends its triangles on what still shows.
            decimate(shirt, shirt["decimate"])
    for o in out:
        if o["role"] != "skin" and not o.get("uv_done"):
            gear.unwrap(o)
    return out


def main():
    argv = sys.argv[sys.argv.index("--") + 1 :]
    config = json.loads(Path(argv[0]).read_text())
    out = Path(config["out"])
    out.mkdir(parents=True, exist_ok=True)
    reset()
    ual, _ = import_ual(config["ual1"])
    mannequin = next(o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("Mannequin"))
    spec = config["spec"]
    human, rig, clothes = make_human(spec, config["assets"])
    fit_to_skeleton(human, rig, clothes, ual)
    parts = [human, *clothes]
    for o in parts:
        transfer_weights(o, mannequin)
    for o, part in zip(clothes, spec.get("parts", [])):
        if part.get("tighten"):
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            import blender_gear

            blender_gear.tighten(o, human, part["tighten"])
    for o, part in zip(clothes, spec.get("parts", [])):
        if part.get("split_legs"):
            split_legs(o, part["split_legs"])
        if part.get("collar_on_chest"):
            collar_on_chest(o, *part["collar_on_chest"])
        if part.get("blades_on_shoulders"):
            blades_on_shoulders(o, rest_frames(ual), *part["blades_on_shoulders"])
    draped = [(o, part) for o, part in zip(clothes, spec.get("parts", [])) if part.get("drape")]
    if draped:
        # Zombies' clothes worn to rags and hung as cloth
        # (tools/blender_zombie_cloth.py), on the whole body before it is cut.
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import blender_zombie_cloth

        # The collider: the same body built again with nothing on (MakeHuman
        # deletes the skin under a garment, and cloth with no body under it
        # falls through).
        bare, bare_rig, _ = make_human({k: v for k, v in spec.items() if k not in ("parts", "heads")}, config["assets"])
        fit_to_skeleton(bare, bare_rig, [], ual)
        blender_zombie_cloth.drape_all(draped, bare, rest_frames(ual), spec.get("rags", {}).get("seed", 7),
                                       shoes=[o for o in clothes if o["role"] == "boots"])
        bpy.data.objects.remove(bare)
    if spec.get("heads"):
        add_head_shapes(human, clothes, spec, config["assets"], ual)
    pairs = []
    if spec.get("hilo"):
        # Modelled gloves and sleeves with high-detail sources to bake from
        # (tools/blender_hilo.py), made from the bare arms before they are cut.
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import blender_hilo

        blender_hilo.FABRIC_SCAN = config["assets"].get("fabric_scan")
        lows, pairs = blender_hilo.build(spec["hilo"], human, rest_frames(ual), clothes)
        for o in lows:
            if o.get("bones"):
                transfer_weights(o, mannequin, allowed=tuple(o["bones"]), smooth=4 if o["role"] == "boots" else 0)
            if o.get("legs_by_side"):
                legs_by_side(o, o["legs_by_side"])
            if o.get("shin_rigid"):
                shin_rigid(o, rest_frames(ual), *o["shin_rigid"])
            if o.get("waist_on_hips"):
                waist_on_hips(o, *o["waist_on_hips"])
            if o.get("blades_on_shoulders"):
                blades_on_shoulders(o, rest_frames(ual), *o["blades_on_shoulders"])
            if o.get("unwrap"):
                import blender_gear

                blender_gear.unwrap(o)
        clothes += lows
        parts += lows
    keep = spec.get("keep_body")
    if keep:
        keep_body_region(human, tuple(keep["bones"]), keep["threshold"])
    if spec.get("neck_on_chest"):
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        neck_edge_on_chest(human, **spec["neck_on_chest"])
    for o in parts:
        o["material"] = o.get("material", o["role"])
    decimate(human, spec.get("body_decimate", 1.0))
    if spec.get("hair"):
        eyes = next(o for o in clothes if o["role"] == "eyes")
        paint_hair(human, eyes, spec["hair"])
    head_pieces = ()
    gear_spec = spec.get("gear", {})
    if "balaclava" in gear_spec or "gaiter" in gear_spec:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import blender_gear

        eyes = next(o for o in clothes if o["role"] == "eyes")
        eye_z = float(np.mean([(eyes.matrix_world @ v.co).z for v in eyes.data.vertices]))
        _, *head_pieces = blender_gear.split_head(human, eye_z, eye_z - 0.035)
    for o, part in zip(clothes, spec.get("parts", [])):
        decimate(o, part.get("decimate", 1.0))
    # Templates that only shaped modelled clothes (the shoe under the boots).
    for o in [o for o in clothes if o.get("drop")]:
        clothes.remove(o)
        parts.remove(o)
        bpy.data.objects.remove(o)
    kit = build_kit(gear_spec, human, clothes, ual, head_pieces) if gear_spec else []
    for o in kit:
        if o["role"] == "skin" or o.get("prebound"):
            continue  # head pieces keep the head's weights; some gear binds itself
        if o.get("rigid"):
            transfer_weights(o, mannequin, rigid=o["rigid"])
        else:
            transfer_weights(o, mannequin, allowed=tuple(o["bones"]), smooth=GEAR_WEIGHT_SMOOTHING)
    parts += kit
    pairs += GEAR_PAIRS
    only = spec.get("keep_only")
    if only:
        # A kit of part of the body (the first-person arms): everything else goes,
        # so the whole atlas is spent on what is drawn.
        for o in parts:
            keep_body_region(o, tuple(only["bones"]), only["threshold"])
        parts = [o for o in parts if len(o.data.polygons) > 0]
    roles = config["roles"]
    # Hair cards are not baked into the atlas: they keep their own texture
    # and draw with their own alpha-tested material.
    hair = [o for o in parts if o["role"] == "hair"]
    parts = [o for o in parts if o["role"] != "hair"]
    if hair:
        eyes = next(o for o in clothes if o["role"] == "eyes")
        eye_z = float(np.mean([(eyes.matrix_world @ v.co).z for v in eyes.data.vertices]))
        for o in hair:
            part = next(p for p in spec.get("parts", []) if p["asset"] == o["source"])
            trim_hair(o, eye_z, part)
    if spec.get("rags"):
        # Clothes worn to rags, and a hi-vis vest (tools/blender_rags.py).
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import blender_rags

        for o in blender_rags.build(spec["rags"], parts):
            transfer_weights(o, mannequin, allowed=("DEF-spine", "DEF-shoulder", "DEF-hips", "DEF-neck"),
                             smooth=GEAR_WEIGHT_SMOOTHING)
            parts.append(o)
    if spec.get("gore"):
        # Modelled gore as per-zombie variants (tools/blender_gore.py).
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import blender_gore

        eyes = next(o for o in clothes if o["role"] == "eyes")
        eye_z = float(np.mean([(eyes.matrix_world @ v.co).z for v in eyes.data.vertices]))
        hv = np.array([tuple(human.matrix_world @ v.co) for v in human.data.vertices])
        lip = hv[(np.abs(hv[:, 0]) < 0.015) & (np.abs(hv[:, 2] - (eye_z - 0.07)) < 0.01)]
        front = float(lip[:, 1].min()) if len(lip) else -0.09
        gore = blender_gore.build(spec["gore"], human, clothes, parts, rest_frames(ual), eye_z, (eye_z - 0.078, front))
        for o in gore:
            if o.get("material") != "gore":
                continue  # cut from a part, it keeps the part's weights
            if o.get("rigid"):
                transfer_weights(o, mannequin, rigid=o["rigid"])
            else:
                transfer_weights(o, mannequin, smooth=4)
        parts += gore
    decay = spec.get("decay")
    if decay and decay.get("mouth"):
        # The mouth's blood goes where this head's mouth is: below the eyes,
        # on the front of the face.
        eyes = next(o for o in clothes if o["role"] == "eyes")
        eye_z = float(np.mean([(eyes.matrix_world @ v.co).z for v in eyes.data.vertices]))
        hv = np.array([tuple(human.matrix_world @ v.co) for v in human.data.vertices])
        lip = hv[(np.abs(hv[:, 0]) < 0.015) & (np.abs(hv[:, 2] - (eye_z - 0.07)) < 0.01)]
        front = float(lip[:, 1].min()) if len(lip) else -0.09
        decay["mouth"] = [0.0, front + 0.004, eye_z - 0.085, decay["mouth"][3]]
        log(f"mouth blood at {decay['mouth']}")
        # Each eye's centre, for the sunken, bruised sockets.
        ev = np.array([tuple(eyes.matrix_world @ v.co) for v in eyes.data.vertices])
        decay["eyes"] = [ev[ev[:, 0] > 0].mean(axis=0).tolist(), ev[ev[:, 0] <= 0].mean(axis=0).tolist()]
    for o in parts:
        settings = config["materials"].get(o["material"], {})
        m = bake_material(o, o["role"], roles.index(o["role"]), settings, spec.get("decay"))
        o.data.materials.clear()
        o.data.materials.append(m)
    if ual.animation_data:
        ual.animation_data.action = None
    for pb in ual.pose.bones:
        pb.matrix_basis = Matrix()
    make_atlas(parts, config.get("density", {}), config.get("margin", 0.004))
    by_group: dict[int, list] = {}
    for o in parts:
        by_group.setdefault(int(o.get("group", 0)), []).append(o)
    baked = None
    if pairs:
        pairs = [(lo, hi) for lo, hi in pairs if lo in parts]
        baked = blender_hilo.bake_pairs(pairs, parts, config["size"], config.get("ao_samples", 64))
    parts = [join_parts(objs, roles) for objs in by_group.values()]
    images = bake_maps(parts, out, config["size"], config.get("ao_samples", 64), config.get("ao_rounds"))
    if baked is not None:
        blender_hilo.composite(baked, images)
    joined = join_parts(parts, roles)
    parts = [joined]
    export_npz(joined, out / "mesh.npz", roles)
    if config.get("far_ratio"):
        # The far mesh: the same character decimated, on the same atlas, roles,
        # groups, and weights. The game swaps to it at range (rig.rs).
        far = joined.copy()
        far.data = joined.data.copy()
        bpy.context.collection.objects.link(far)
        decimate(far, config["far_ratio"])
        export_npz(far, out / "mesh_far.npz", roles)
        bpy.data.objects.remove(far)
    if hair:
        export_hair(hair, out / "hair.npz", roles)
        hair = [bpy.context.view_layer.objects.active]
    elif (out / "hair.npz").exists():
        (out / "hair.npz").unlink()
    parts += hair
    bind(parts, ual)
    preview(str(out / "rest.png"), parts, 0.0)
    for clip, frame_no in config.get("poses", []):
        ual.animation_data_create()
        ual.animation_data.action = next(a for a in bpy.data.actions if a.name.startswith(clip))
        bpy.context.scene.frame_set(frame_no)
        preview(str(out / f"pose_{clip}_{frame_no}.png"), parts, math.radians(35))
        preview(str(out / f"close_{clip}_{frame_no}.png"), parts, math.radians(35), dist=1.6, look=(0.0, 0.0, 1.3), height=1.45)
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "character.blend"))


if __name__ == "__main__":
    main()
