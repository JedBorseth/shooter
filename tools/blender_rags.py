"""Runs inside Blender (from tools/blender_characters.py). The zombies'
clothes worn to rags, as geometry: torn strips hanging from hems and cuffs,
rips through the cloth, and the plant workers' hi-vis vest, modelled on the
dressed body.

- `torn_hems`: along a garment's bottom edges (a shirt's hem, sleeve and
  trouser cuffs), runs of the edge are pulled down into ragged strips of the
  same cloth, 2 to 8 cm long, narrowing to their tips.
- `rips`: small clusters of faces torn out of the cloth; the body is removed
  under the clothes, so a rip shows the garment's dark inside
  (shaders/character.gdshader draws zombies two-sided).
- `hivis_vest`: a sleeveless vest laid 9 mm off the dressed torso (cast onto
  it ring by ring), open down the front, with armholes and shoulder straps,
  a ragged hem, rips, and two retro-reflective bands round the body and over
  the shoulders, coloured per vertex (`gore_col`, `gore_rough`, the bake's
  `vertex` material): fluorescent yellow-green gone grimy, the bands a dull
  silver.
"""

from __future__ import annotations

import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector

import blender_gear as gear
from blender_gore import colour

# Linear albedo.
HIVIS = np.array([0.6, 0.85, 0.03])
REFLECTIVE = np.array([0.28, 0.28, 0.27])
GRIME = np.array([0.05, 0.045, 0.03])
SCORCH = np.array([0.012, 0.01, 0.008])


def log(*args):
    print("[rags]", *args, flush=True)


def torn_hems(obj, rng, share: float = 0.35, length=(0.02, 0.08), below: float | None = None,
              teeth: bool = False):
    """Pulls runs of `obj`'s bottom edges (those under `below`, if given)
    down into ragged strips. With `teeth`, each torn edge is split at its
    middle first and the middle tears furthest, so a coarse mesh's hem tears
    into ragged points instead of square-cut blocks one face wide."""
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.edges.ensure_lookup_table()
    mw = obj.matrix_world
    bottom = []
    for e in bm.edges:
        if not e.is_boundary or len(e.link_faces) != 1:
            continue
        z = sum((mw @ v.co).z for v in e.verts) / 2
        if below is not None and z > below:
            continue
        if (mw @ e.link_faces[0].calc_center_median()).z > z + 0.002:
            bottom.append(e)
    if not bottom:
        bm.free()
        return
    # Runs: walk the hem, switching between torn and whole at random.
    chosen = [e for e in bottom if rng.random() < share]
    if not chosen:
        bm.free()
        return
    mids = set()
    if teeth:
        res = bmesh.ops.subdivide_edges(bm, edges=chosen, cuts=1)
        mids = {g for g in res["geom_inner"] if isinstance(g, bmesh.types.BMVert)}
        chosen = [g for g in res["geom_split"] if isinstance(g, bmesh.types.BMEdge)]
    # A run's end vertices (on one torn edge) tear only a little way down,
    # so each run hangs as a tapering tongue rather than a square-cut block
    # (whole edges pulled straight down stepped the hem like a skyline).
    torn = {}
    for e in chosen:
        for v in e.verts:
            torn[v] = torn.get(v, 0) + 1
    res = bmesh.ops.extrude_edge_only(bm, edges=chosen)
    new_verts = [g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)]
    down = Vector((0, 0, -1))
    for v in new_verts:
        drop = rng.uniform(*length)
        src = min(torn, key=lambda w: (w.co - v.co).length_squared)
        if not teeth:
            drop *= taper(torn[src], drop, length)
        elif src not in mids:
            # Between two points the tear runs back up into a notch.
            spread = (drop - length[0]) / max(length[1] - length[0], 1e-6)
            drop *= 0.25 + 0.3 * spread if torn[src] > 1 else taper(1, drop, length)
        out = v.normal * 0.004 if v.normal.length > 0 else Vector()
        v.co = v.co + mw.inverted().to_3x3() @ (down * drop) + out
    bm.to_mesh(me)
    bm.free()
    log(f"{obj.name}: {len(chosen)} of {len(bottom)} hem edges torn into strips")


def taper(edges: int, drop: float, length) -> float:
    """How much of its drop a torn hem vertex takes: all of it inside a run
    of torn edges, 15-40% at a run's end (`edges` 1), where the strip meets
    whole cloth. Spread by the drop itself, so it draws no random numbers."""
    if edges > 1:
        return 1.0
    lo, hi = length
    return 0.15 + 0.25 * (drop - lo) / max(hi - lo, 1e-6)


def rips(obj, rng, count: int, region=None):
    """Tears `count` small clusters of faces out of `obj` (within `region`,
    a test on world positions)."""
    me = obj.data
    if not me.polygons:
        return
    centres = np.array([tuple(obj.matrix_world @ p.center) for p in me.polygons])
    ok = np.ones(len(centres), bool) if region is None else region(centres)
    if not ok.any():
        return
    doomed = np.zeros(len(centres), bool)
    for _ in range(count):
        c = centres[rng.choice(np.nonzero(ok)[0])]
        r = rng.uniform(0.015, 0.035)
        doomed |= np.linalg.norm(centres - c, axis=1) < r
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if doomed[f.index]], context="FACES")
    bm.to_mesh(me)
    bm.free()
    log(f"{obj.name}: {int(doomed.sum())} faces ripped out in {count} tears")


def hivis_vest(body_parts, spec: dict, rng) -> list:
    """A torn hi-vis vest over the dressed torso. `spec`: `hem` and `top`
    (heights, m), `bands` (heights of the reflective bands' centres)."""
    probe = gear.Body(body_parts)
    hem, top = spec.get("hem", 1.0), spec.get("top", 1.55)
    rings, segs = 26, 48
    zs = np.linspace(hem, top, rings)
    # The torso's middle at each height, from the dressed body.
    verts, keep = [], []
    for r, z in enumerate(zs):
        for k in range(segs):
            th = k * math.tau / segs  # 0 at the front (-Y), toward the left (+X)
            d = Vector((math.sin(th), -math.cos(th), 0.0))
            o = Vector((0.0, 0.0, z)) + d * 0.6
            p = probe.surface(o, -d, fallback=Vector((0.0, 0.0, z)) + d * 0.15)
            verts.append(p + d * 0.009)
            side = abs(math.sin(th))
            front = math.cos(th)
            ok = True
            # Open down the front.
            if front > 0.985:
                ok = False
            # Armholes: the sides above the armpit.
            if z > hem + 0.62 * (top - hem) and side > 0.72:
                ok = False
            # Over the shoulders only two straps, front and back.
            if z > hem + 0.86 * (top - hem) and not (0.25 < side < 0.62):
                ok = False
            keep.append(ok)
    faces = []
    for r in range(rings - 1):
        for k in range(segs):
            a, b = r * segs + k, r * segs + (k + 1) % segs
            quad = (a, b, b + segs, a + segs)
            if all(keep[i] for i in quad):
                faces.append(quad)
    vest = gear.new_object("hivis_vest", verts, faces, "vest", "vertex")
    bm = bmesh.new()
    bm.from_mesh(vest.data)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(vest.data)
    bm.free()
    for p in vest.data.polygons:
        p.use_smooth = True
    # Worn: a ragged hem, rips, strips.
    co = np.array([tuple(v.co) for v in vest.data.vertices])
    low = co[:, 2] < hem + 0.012
    for i in np.nonzero(low)[0]:
        vest.data.vertices[int(i)].co.z += rng.uniform(-0.01, 0.025)
    rips(vest, rng, spec.get("rips", 4))
    # Strips only from the hem: torn from the armholes' and straps' edges
    # they stood off the shoulders as spikes.
    torn_hems(vest, rng, 0.3, (0.02, 0.06), below=hem + 0.06, teeth=True)
    # Colour: fluorescent cloth, grimy and scorched in patches, the bands.
    co = np.array([tuple(v.co) for v in vest.data.vertices])
    n = len(co)
    band = np.zeros(n)
    for zc in spec.get("bands", (hem + 0.12, hem + 0.24)):
        band = np.maximum(band, (np.abs(co[:, 2] - zc) < 0.025).astype(float))
    # Over the shoulders, the bands run up the straps.
    band = np.maximum(band, (co[:, 2] > hem + 0.86 * (top - hem)).astype(float) * (np.abs(co[:, 0]) > 0.06))
    noise = (np.sin(co[:, 0] * 37 + 1.3) * np.sin(co[:, 2] * 29 + co[:, 1] * 17) + 1) * 0.5
    grime = np.clip(0.15 + 0.45 * noise + 0.3 * (1 - (co[:, 2] - hem) / (top - hem)), 0, 1) * 0.4
    scorch = np.clip((np.sin(co[:, 0] * 13 + co[:, 2] * 21 + 4.0) - 0.55) * 3.0, 0, 1)
    base = HIVIS * (1 - band[:, None]) + REFLECTIVE * band[:, None]
    base = base * (1 - grime[:, None]) + GRIME * grime[:, None]
    base = base * (1 - scorch[:, None]) + SCORCH * scorch[:, None]
    rough = 0.82 - 0.3 * band + 0.1 * scorch
    colour(vest, base, rough)
    gear.unwrap(vest)
    log(f"hi-vis vest: {len(vest.data.polygons)} faces")
    return [vest]


def build(spec: dict, parts) -> list:
    """Wears the clothes in `parts` to rags per `spec` (`hems`, `rips`) and
    adds the garments it asks for (`hivis`). Returns the new objects."""
    rng = np.random.default_rng(spec.get("seed", 7))
    # Draped garments were torn before they were hung (blender_zombie_cloth).
    cloth = [o for o in parts if o["role"] in ("uniform", "pants") and not o.get("draped")]
    for o in cloth:
        rips(o, rng, spec.get("rips", 3), lambda c: (c[:, 2] > 0.5) & (c[:, 2] < 1.45))
        torn_hems(o, rng, spec.get("hems", 0.35))
    out = []
    if spec.get("hivis"):
        out += hivis_vest([o for o in parts if o["role"] not in ("eyes", "hair")], spec["hivis"], rng)
    return out
