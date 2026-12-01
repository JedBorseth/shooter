"""Runs inside Blender (from tools/blender_characters.py). The zombies'
clothes as cloth: each MakeHuman garment is worn to rags and then hung on the
body by Blender's cloth solver (tools/blender_cloth.py), so it falls the way a
torn, sodden garment does instead of hugging the body like a second skin.

Per garment (a part's `drape` spec in tools/build_character_assets.py):

- `smooth_neckline`: the neckline cut by `collar_on_chest` follows the
  garment's faces, a zig-zag of paper teeth; its edge is relaxed along the
  loop into a smooth curve and rolled a little inward, as a torn knit or a
  frayed collar sits.
- `rips` and `strips`: holes torn through the cloth and runs of the hems
  (shirt tail, sleeve and trouser cuffs) pulled into ragged strips several
  rows long, so they bend and hang as cloth in the solver; trouser cuffs tear
  longer, over the boots.
- `drape`: the garment, subdivided once, settled in the rest pose (the
  T-pose) by the cloth solver: held at the shoulder yoke and the collar's
  back, and at the waistband of trousers and coveralls, cut `slack` longer
  and wider than it was, and pulled down by gravity, with the whole body
  (and the garments under it) as the collider. Shirts hang loose off the
  shoulders, sag at the front of the collar, untuck and fall over the
  trousers; sleeves hang under the arm; trouser legs fall over the boots;
  the strips and flaps fall straight down. Fixed fabric settings and seed:
  the same build gives the same cloth.
- Looseness stays inside the hit zones (the soldier's capsules, which the
  zombies share): the settled cloth is pulled back to within `loose` of the
  body, the hanging strips and the hem's last few centimetres excepted.
- The settled cloth is decimated back to about the triangles it had
  (`faces`), so the folds cost no more than the old shell.
"""

from __future__ import annotations

import dataclasses
import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import blender_cloth
import blender_rags
import blender_hilo as hl

# Heights on the shared skeleton (every kit is fitted onto it).
WAIST = 1.07
SHOULDER = 1.44
NECK = 1.47

# Fabrics on the zombies' 1-1.5 cm simulation mesh: a heavy knit sags and
# stretches, work twill and denim hold large folds, a T-shirt's jersey and a
# blouse are light.
FABRICS = {
    "knit": blender_cloth.Fabric(mass=0.4, tension=8, compression=8, shear=3, bending=2.0, gap=0.003),
    "twill": blender_cloth.Fabric(mass=0.45, tension=25, compression=25, shear=8, bending=25.0),
    "denim": blender_cloth.Fabric(mass=0.5, tension=30, compression=30, shear=10, bending=35.0),
    "jersey": blender_cloth.Fabric(mass=0.25, tension=10, compression=10, shear=4, bending=4.0),
    "canvas": blender_cloth.Fabric(mass=0.55, tension=35, compression=35, shear=12, bending=45.0),
}


def log(*args):
    print("[zcloth]", *args, flush=True)


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def world(obj) -> np.ndarray:
    return np.array([tuple(obj.matrix_world @ v.co) for v in obj.data.vertices])


def tree_of(objs) -> BVHTree:
    verts, polys = [], []
    for o in objs:
        base = len(verts)
        verts.extend(o.matrix_world @ v.co for v in o.data.vertices)
        polys.extend([base + i for i in p.vertices] for p in o.data.polygons)
    return BVHTree.FromPolygons(verts, polys)


def nearest(tree: BVHTree, pts: np.ndarray, normals: bool = False):
    """The nearest body point and distance for each of `pts` (and the body's
    normal there)."""
    hit = np.zeros_like(pts)
    nrm = np.zeros_like(pts)
    dist = np.full(len(pts), 1e3)
    for i, p in enumerate(pts):
        h, n, _, d = tree.find_nearest(Vector(p))
        if h is not None:
            hit[i] = tuple(h)
            nrm[i] = tuple(n)
            dist[i] = d
    return (hit, dist, nrm) if normals else (hit, dist)


# --- The neckline ----------------------------------------------------------------


def smooth_neckline(obj, above: float = 1.38, iterations: int = 12, roll: float = 0.004):
    """Relaxes the boundary loops above `above` (the cut neckline) along
    themselves, so the edge reads as a curve, and rolls it `roll` inward."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    edge_verts = [v for v in bm.verts if v.is_boundary and v.co.z > above]
    ring = {v.index: [e.other_vert(v) for e in v.link_edges if e.is_boundary] for v in edge_verts}
    pos = {v.index: v.co.copy() for v in bm.verts}
    for _ in range(iterations):
        new = {}
        for v in edge_verts:
            nb = [n for n in ring[v.index] if n.index in ring]
            if len(nb) != 2:
                continue
            avg = (pos[nb[0].index] + pos[nb[1].index]) * 0.5
            new[v.index] = pos[v.index].lerp(avg, 0.6)
        pos.update(new)
    for v in edge_verts:
        p = pos[v.index]
        if v.normal.length > 0:
            p = p - v.normal * roll
        v.co = p
    # The ring just inside follows halfway, so the roll is a soft fold.
    inner = {n for v in edge_verts for e in v.link_edges for n in [e.other_vert(v)] if not n.is_boundary}
    for n in inner:
        on = [e.other_vert(n) for e in n.link_edges if e.other_vert(n).is_boundary and e.other_vert(n).co.z > above]
        if on and n.normal.length > 0:
            n.co = n.co - n.normal * roll * 0.4
    bm.to_mesh(obj.data)
    bm.free()
    log(f"{obj.name}: neckline smoothed ({len(edge_verts)} edge vertices)")


# --- Rags --------------------------------------------------------------------------


def rips(obj, rng, count: int, lo: float = 0.5, hi: float = 1.42):
    """Tears `count` ragged holes (clusters of faces, 1.5-4 cm) out of the
    cloth between heights `lo` and `hi`."""
    me = obj.data
    centres = np.array([tuple(obj.matrix_world @ p.center) for p in me.polygons])
    ok = (centres[:, 2] > lo) & (centres[:, 2] < hi)
    if count <= 0 or not ok.any():
        return
    doomed = np.zeros(len(centres), bool)
    for _ in range(count):
        c = centres[rng.choice(np.nonzero(ok)[0])]
        r = rng.uniform(0.015, 0.04)
        # Ragged: an ellipse stretched along a random direction.
        d = rng.normal(size=3)
        d[2] *= 0.4
        d /= np.linalg.norm(d)
        rel = centres - c
        along = rel @ d
        doomed |= (np.linalg.norm(rel - np.outer(along, d), axis=1) / r) ** 2 + (along / (r * 1.8)) ** 2 < 1.0
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if doomed[f.index]], context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bm.to_mesh(me)
    bm.free()
    log(f"{obj.name}: {int(doomed.sum())} faces ripped out in {count} tears")


def strips(obj, rng, share: float, length: tuple[float, float], rows: int = 3, legs: tuple[float, float] | None = None,
           below: float = 1.3) -> np.ndarray:
    """Pulls runs of the garment's bottom edges (hems and cuffs under
    `below`) down into ragged strips `rows` rows long, so the solver can bend
    them. Trouser cuffs (bottom edges under 0.4 m) tear `legs` long instead.
    The strips' texture continues the cloth's above them. Returns a mask of
    the new (strip) vertices."""
    me = obj.data
    n_before = len(me.vertices)
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.edges.ensure_lookup_table()
    uv = bm.loops.layers.uv.active
    bottom = []
    for e in bm.edges:
        if not e.is_boundary or len(e.link_faces) != 1:
            continue
        z = (e.verts[0].co.z + e.verts[1].co.z) / 2
        if z > below:
            continue
        if e.link_faces[0].calc_center_median().z > z + 0.002:
            bottom.append(e)
    if not bottom:
        bm.free()
        return np.zeros(n_before, bool)
    # Runs along the hem: a chain of edges stays torn or whole together.
    chosen = set()
    for e in bottom:
        if e in chosen:
            continue
        if rng.random() < share:
            run = [e]
            cur = e
            for _ in range(int(rng.integers(1, 4))):
                nxt = [f for v in cur.verts for f in v.link_edges if f in bottom and f is not cur and f not in run]
                if not nxt:
                    break
                cur = nxt[0]
                run.append(cur)
            chosen.update(run)
    chosen = list(chosen)
    if not chosen:
        bm.free()
        return np.zeros(n_before, bool)
    # Each hem vertex's strip length, and its UV step (the cloth's texture,
    # continued downward: the UV one ring up, mirrored).
    hem_verts = {v for e in chosen for v in e.verts}
    torn = {v: sum(1 for e in v.link_edges if e in chosen) for v in hem_verts}
    drop = {}
    for v in hem_verts:
        lo, hi = legs if (legs and v.co.z < 0.4) else length
        drop[v] = rng.uniform(lo, hi)
        # A run's ends tear only a little way: each run hangs as a tapering
        # tongue, not a square-cut block stepping the hem like a skyline.
        drop[v] *= blender_rags.taper(torn[v], drop[v], (lo, hi))
    uv_step = {}
    if uv is not None:
        for v in hem_verts:
            up = [e.other_vert(v) for e in v.link_edges if not e.is_boundary]
            if not up:
                continue
            u = max(up, key=lambda w: w.co.z)
            for f in v.link_faces:
                lv = next((l for l in f.loops if l.vert is v), None)
                lu = next((l for l in f.loops if l.vert is u), None)
                if lv is not None and lu is not None:
                    uv_step[v] = lv[uv].uv - lu[uv].uv
                    break
    edges = chosen
    prev = {v: v for v in hem_verts}
    new_all = []
    for r in range(1, rows + 1):
        res = bmesh.ops.extrude_edge_only(bm, edges=edges)
        geom = res["geom"]
        nv = [g for g in geom if isinstance(g, bmesh.types.BMVert)]
        ne = [g for g in geom if isinstance(g, bmesh.types.BMEdge)]
        nf = [g for g in geom if isinstance(g, bmesh.types.BMFace)]
        # Map each new vertex to its hem vertex by position.
        lookup = {}
        for v in nv:
            src = min(prev.items(), key=lambda kv: (kv[1].co - v.co).length_squared)
            lookup[v] = src[0]
        nxt = {}
        for v, hem in lookup.items():
            k = r / rows
            # Narrowing to the tip: neighbours draw together.
            jitter = Vector((rng.normal(0, 0.003), rng.normal(0, 0.003), 0.0))
            v.co = hem.co + Vector((0.0, 0.0, -drop[hem] * k)) + jitter * k
            nxt[hem] = v
        if uv is not None:
            for f in nf:
                for l in f.loops:
                    hem = lookup.get(l.vert)
                    if hem is None:
                        hem = next((h for h, w in prev.items() if w is l.vert), None)
                        if hem is None:
                            continue
                        step = (r - 1)
                    else:
                        step = r
                    base = None
                    for hf in hem.link_faces:
                        hl_ = next((x for x in hf.loops if x.vert is hem), None)
                        if hl_ is not None and hf not in nf:
                            base = hl_[uv].uv.copy()
                            break
                    if base is None:
                        continue
                    l[uv].uv = base + uv_step.get(hem, Vector((0.0, 0.0))) * step
        prev = nxt
        edges = [e for e in ne if all(v in lookup for v in e.verts)]
        new_all += nv
    bm.verts.index_update()
    new_idx = {v.index for v in new_all}
    bm.to_mesh(me)
    bm.free()
    mask = np.zeros(len(me.vertices), bool)
    mask[list(new_idx)] = True
    log(f"{obj.name}: {len(chosen)} of {len(bottom)} hem edges torn into strips ({rows} rows)")
    return mask


# --- Draping -----------------------------------------------------------------------


def islands(obj) -> np.ndarray:
    """Each vertex's connected piece (an index per vertex)."""
    n = len(obj.data.vertices)
    parent = np.arange(n)

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    ev = np.zeros(len(obj.data.edges) * 2, dtype=np.int64)
    obj.data.edges.foreach_get("vertices", ev)
    for a, b in ev.reshape(-1, 2):
        ra, rb = root(a), root(b)
        if ra != rb:
            parent[ra] = rb
    return np.array([root(i) for i in range(n)])


def frozen(objs, name: str):
    """One plain mesh of `objs` as they look now (shape keys and modifiers
    applied), in world space: the solver's collider."""
    dg = bpy.context.evaluated_depsgraph_get()
    bm = bmesh.new()
    for o in objs:
        me = o.evaluated_get(dg).to_mesh()
        me.transform(o.matrix_world)
        bm.from_mesh(me)
        o.evaluated_get(dg).to_mesh_clear()
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    out = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(out)
    return out


def pins(p: np.ndarray, dist: np.ndarray, kind: str, shoulder_x: float) -> np.ndarray:
    """How firmly (0-1) each vertex is held: the shoulder yoke and the back of
    the collar (any top), the waistband (trousers, coveralls, skirts)."""
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    close = smoothstep(0.08, 0.05, dist)
    hold = np.zeros(len(p))
    if kind in ("top", "suit"):
        yoke = smoothstep(SHOULDER - 0.06, SHOULDER - 0.02, z) * smoothstep(shoulder_x + 0.02, shoulder_x - 0.03, np.abs(x))
        # The front of the collar is let go, so it sags open.
        front = smoothstep(-0.02, -0.07, y) * smoothstep(0.1, 0.05, np.abs(x)) * smoothstep(1.3, 1.36, z)
        hold = np.maximum(hold, yoke * (1.0 - 0.85 * front))
    if kind in ("bottom", "suit"):
        band = smoothstep(0.045, 0.02, np.abs(z - (WAIST + 0.01)))
        hold = np.maximum(hold, band)
    return np.clip(hold * close, 0.0, 1.0)


def drape(obj, colliders: list, spec: dict, rng, frames_map: dict):
    """Wears `obj` to rags and drapes it per `spec` (see the module's doc).
    `colliders`: the body and the garments already draped under it."""
    kind = spec.get("kind", "top")
    if spec.get("neckline", kind != "bottom"):
        smooth_neckline(obj)
    rips(obj, rng, spec.get("rips", 3), *spec.get("rip_band", (0.5, 1.42)))
    strip = strips(obj, rng, spec.get("strips", 0.35), tuple(spec.get("length", (0.03, 0.09))),
                   legs=tuple(spec["legs"]) if spec.get("legs") else None)
    faces_before = len(obj.data.polygons)
    level = spec.get("level", 1)
    if level:
        # The strip mask survives the subdivision as an attribute.
        a = obj.data.attributes.new("strip", "FLOAT", "POINT")
        a.data.foreach_set("value", strip.astype(np.float32))
        hl.subdivide(obj, level)
        v = np.zeros(len(obj.data.vertices), np.float32)
        obj.data.attributes["strip"].data.foreach_get("value", v)
        obj.data.attributes.remove(obj.data.attributes["strip"])
        strip = v > 0.25
    p = world(obj)
    probe = frozen(colliders[:1], f"{obj.name}_probe")
    body = tree_of([probe])
    bpy.data.objects.remove(probe)
    hit, dist, bn = nearest(body, p, normals=True)
    shoulder_x = abs(float(frames_map["DEF-upper_arm.L"][0][0]))
    hold = pins(p, dist, kind, shoulder_x)
    hold[strip] = 0.0
    # Small separate pieces (pockets, flaps, buttons sewn on as their own
    # shells) are not simulated: they would fall off. They ride along with
    # the cloth nearest them afterwards.
    piece = islands(obj)
    ids, counts = np.unique(piece, return_counts=True)
    small = np.isin(piece, ids[counts < 150])
    hold[small] = 1.0
    free = 1.0 - hold
    # MakeHuman's garments dip into the body here and there (the body under
    # them was deleted): cloth that starts inside the collider falls through
    # it. Everything starts outside the body, eased off it a little so the
    # solver has room to fold.
    out = p - hit
    side = np.einsum("ij,ij->i", out, bn)
    ease = spec.get("ease", 0.004)
    start = np.where((side < ease)[:, None], hit + bn * ease, p)
    log(f"{obj.name}: {int((side < 0).sum())} vertices started inside the body, {int(((side >= 0) & (side < ease)).sum())} on it")
    collider = frozen(colliders, f"{obj.name}_collider")
    fabric = dataclasses.replace(FABRICS[spec.get("fabric", "twill")], **spec.get("fabric_over", {}))
    frames = spec.get("frames", 60)
    passes = [{"free": free, "slack": spec.get("slack", 0.05), "frames": frames}]
    # Hems and strips: a second pass with only the lower cloth free and
    # heavier, so the shirt tail and the trouser cuffs fall and stack.
    z = p[:, 2]
    low = np.maximum(strip.astype(float), smoothstep(0.38, 0.22, z) if kind != "top" else 0.0)
    if kind in ("top", "suit"):
        low = np.maximum(low, smoothstep(WAIST + 0.06, WAIST - 0.02, z) * (z > 0.6))
    passes.append({"free": free * low, "slack": spec.get("hem_slack", 0.04), "frames": frames, "gravity": 4.0})
    passes.append({"free": free, "frames": frames // 2})
    d = blender_cloth.Drape(obj, 0, obj.name)
    d.run(start, passes, fabric, seed=spec.get("seed", 1), collider=collider)
    settled = hl.coords(d.sim)
    d.free()
    # The solver now and then flings a vertex caught inside the collider far
    # off (metres): such a vertex, and any whose edges stretched to three
    # times their length, takes its neighbours' movement instead.
    ev = np.zeros(len(obj.data.edges) * 2, dtype=np.int64)
    obj.data.edges.foreach_get("vertices", ev)
    ev = ev.reshape(-1, 2)
    rest_len = np.linalg.norm(start[ev[:, 0]] - start[ev[:, 1]], axis=1)
    new_len = np.linalg.norm(settled[ev[:, 0]] - settled[ev[:, 1]], axis=1)
    bad = (np.linalg.norm(settled - start, axis=1) > 0.15) & ~strip
    over = new_len > 3.0 * np.maximum(rest_len, 1e-4)
    bad[ev[over].ravel()] = True
    if bad.any():
        moved = settled - start
        for _ in range(30):
            good = ~bad
            acc = np.zeros_like(moved)
            cnt = np.zeros(len(moved))
            for a, b in ((0, 1), (1, 0)):
                ok = good[ev[:, b]]
                np.add.at(acc, ev[ok, a], moved[ev[ok, b]])
                np.add.at(cnt, ev[ok, a], 1)
            fix = bad & (cnt > 0)
            moved[fix] = acc[fix] / cnt[fix, None]
            bad[fix] = False
            if not bad.any():
                break
        moved[bad] = 0.0
        settled = start + moved
        log(f"{obj.name}: {int(over.sum())} overstretched edges; flung vertices repaired from their neighbours")
    if small.any() and (~small).any():
        from mathutils.kdtree import KDTree

        kd = KDTree(int((~small).sum()))
        main = np.nonzero(~small)[0]
        for k, i in enumerate(main):
            kd.insert(Vector(start[i]), k)
        kd.balance()
        moved = settled - start
        for i in np.nonzero(small)[0]:
            near = [main[k] for _, k, _ in kd.find_n(Vector(start[i]), 4)]
            settled[i] = start[i] + moved[near].mean(axis=0)
        log(f"{obj.name}: {int(small.sum())} vertices in {int((counts < 150).sum())} small pieces carried along")
    bpy.data.objects.remove(collider)
    # Inside the hit zones: no further than `loose` from the body, except the
    # strips and the hem's last centimetres.
    hit, dist = nearest(body, settled)
    # Over the shoulders and upper back the cloth lies on the body (it hangs
    # from there): looser, it stood off the hunched back over the removed
    # body, a black void seen from above, at a player's eye height.
    cap = np.where(settled[:, 2] > 1.2, spec.get("loose_top", 0.02), spec.get("loose", 0.045))
    over = (dist > cap) & ~strip
    if over.any():
        dirn = settled[over] - hit[over]
        dirn /= np.maximum(np.linalg.norm(dirn, axis=1, keepdims=True), 1e-9)
        settled[over] = hit[over] + dirn * cap[over, None]
    # Nothing hangs through the floor (a cuff's strips lie on the boot).
    settled[:, 2] = np.maximum(settled[:, 2], 0.012)
    hl.set_coords(obj, settled)
    loose = dist[~strip]
    log(f"{obj.name}: draped ({kind}, {len(settled)} vertices): off the body p50 {np.percentile(loose, 50) * 1000:.0f} mm, "
        f"p95 {np.percentile(loose, 95) * 1000:.0f} mm, max {loose.max() * 1000:.0f} mm; {int(over.sum())} pulled in (45 mm, 20 mm above 1.2 m)")
    # A little under the triangles it had: the folds are in the shape now.
    target = spec.get("faces", int(faces_before * 0.85))
    if target and len(obj.data.polygons) > target:
        ratio = target / len(obj.data.polygons)
        mod = obj.modifiers.new("decimate", "DECIMATE")
        mod.ratio = ratio
        for o in bpy.context.selected_objects:
            o.select_set(False)
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=mod.name)
        log(f"{obj.name}: decimated to {len(obj.data.polygons)} faces")
    obj["draped"] = True


def drape_all(items: list, human, frames_map: dict, seed: int, shoes=()):
    """Drapes each (garment, part spec) in `items`, trousers first, so the
    tops fall over them."""
    rng = np.random.default_rng(seed)
    order = sorted(items, key=lambda it: 0 if it[1]["drape"].get("kind") == "bottom" else 1)
    # Shoes are in the way of trouser cuffs falling over them.
    done = [o for o in shoes]
    for obj, part in order:
        drape(obj, [human, *done], part["drape"], rng, frames_map)
        done.append(obj)
