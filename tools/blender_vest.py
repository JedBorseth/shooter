"""The soldier's plate carrier, pouches, and battle belt, each with a
high-detail source baked onto it (tools/blender_hilo.py `bake_pairs`), for
tools/blender_characters.py.

Every piece is built twice from the same shape: the game mesh with few
triangles and its large forms (a pouch's bulge, a flap's overhang), and a
dense high-detail mesh that adds what a plate carrier is made of: PALS webbing
rows (25 mm webbing every 50 mm, bar-tacked every 38 mm, standing proud with a
loop between the tacks), edge binding folded over every seam, stitching, flaps
with a lip, elastic tops, hook-and-loop fields, and zips. The bake carries
that relief, its occlusion, and the fabric's wear onto the game mesh.

Pouches are rounded boxes generated analytically (`soft_box`), so the game
mesh and the high-detail mesh are the same smooth surface at two resolutions.
Panels cast onto the body (the plates, cummerbund, shoulder straps, belt) are
built as a grid at both resolutions the same way.

Axes as in tools/blender_gear.py: +Z up, -Y forward, the wearer's left +X.
`PAIRS` collects (game mesh, high-detail mesh) for the bake.
"""

from __future__ import annotations

import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

import blender_gear as gear

PAIRS: list = []

# How far apart the high-detail mesh's vertices are (m).
HI_STEP = 0.0011

# Per-vertex properties of a high-detail mesh: albedo (around 0.5: tinted roles
# keep only the albedo's detail), roughness, and three masks for the high
# material (blender_hilo.high_material, kind "gear"): hard (moulded plastic or
# metal: no weave), hook-and-loop, and ribbed (elastic and webbing weave).
ALBEDO, ROUGH, HARD, VELCRO, RIB = range(5)


def log(*args):
    print("[vest]", *args, flush=True)


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def strip(x, period: float, width: float, soft: float):
    """1 on a strip `width` wide every `period` (centred at period / 2), soft-edged."""
    f = np.mod(x, period)
    d = np.abs(f - period / 2) - width / 2
    return smoothstep(soft, -soft, d)


def noise(p: np.ndarray, scale: float, seed: int) -> np.ndarray:
    """Smooth 0..1 noise from a few random plane waves (cheap, deterministic)."""
    rng = np.random.default_rng(seed)
    acc = np.zeros(len(p))
    for k in range(5):
        d = rng.normal(size=3)
        d /= np.linalg.norm(d)
        acc += np.sin(p @ d * scale * (1 + 0.43 * k) + rng.uniform(0, 2 * math.pi)) / (1 + 0.5 * k)
    return np.clip(acc / 2.6 * 0.5 + 0.5, 0.0, 1.0)


def base_rows(n: int, albedo: float = 0.5, rough: float = 0.8) -> np.ndarray:
    rows = np.zeros((n, 5))
    rows[:, ALBEDO] = albedo
    rows[:, ROUGH] = rough
    return rows


def paint(obj, rows: np.ndarray):
    """Writes the panel properties as the colour attributes the high material
    reads ("panel": albedo, roughness; "mask": hard, hook-and-loop, ribbed)."""
    me = obj.data
    for name, cols in (("panel", (ALBEDO, ROUGH)), ("mask", (HARD, VELCRO, RIB))):
        attr = me.color_attributes.new(name, "FLOAT_COLOR", "POINT")
        rgba = np.zeros((len(rows), 4))
        for k, col in enumerate(cols):
            rgba[:, k] = rows[:, col]
        rgba[:, 3] = 1.0
        attr.data.foreach_set("color", rgba.reshape(-1))


def worn(rows: np.ndarray, p: np.ndarray, edge: np.ndarray, seed: int, grime: float = 0.1):
    """Field wear: edges and binding scuffed paler and a little glossier,
    grime in soft patches."""
    scuff = smoothstep(0.006, 0.0, edge) * (0.35 + 0.65 * noise(p, 260.0, seed))
    rows[:, ALBEDO] += 0.07 * scuff
    rows[:, ROUGH] -= 0.12 * scuff
    patches = noise(p, 18.0, seed + 1)
    rows[:, ALBEDO] *= 1.0 - grime * smoothstep(0.45, 0.85, patches)
    rows[:, ALBEDO] *= 0.97 + 0.06 * noise(p, 90.0, seed + 2)


def pair(low, high, cage: float = 0.004, ray: float = 0.01):
    """Registers a high-detail mesh to bake onto `low`."""
    high["kind"] = "gear"
    high["cage"] = cage
    high["ray"] = ray
    high.hide_render = True
    PAIRS.append((low, high))
    log(f"{low.name}: {len(low.data.polygons)} faces, high {len(high.data.polygons)}")


def from_arrays(name: str, verts: np.ndarray, faces, role: str, material: str, **props):
    return gear.new_object(name, [Vector(v) for v in verts], faces, role, material, **props)


# --- Rounded boxes ------------------------------------------------------------------


def axis_samples(n: int, r: float, h: float, dense: bool) -> np.ndarray:
    """Positions along one axis of a box (-1..1). The game mesh puts rows where
    the rounded edge starts, so it bends like a two-segment bevel."""
    if dense:
        return np.linspace(-1.0, 1.0, max(2, int(round(2 * h / HI_STEP)) + 1))
    if n == 0:
        return np.array([-1.0, 1.0])  # no rows along this axis: a chamfered edge
    t = 1.0 - min(r / h, 0.5)
    inner = np.linspace(-t, t, max(2, n))
    return np.concatenate([[-1.0], inner, [1.0]])


def box_grid(xs, ys, zs):
    """A closed box surface from per-axis sample positions: verts in -1..1, quads."""
    verts, faces = [], []
    index: dict[tuple, int] = {}

    def vid(p):
        key = (round(p[0], 6), round(p[1], 6), round(p[2], 6))
        if key not in index:
            index[key] = len(verts)
            verts.append(p)
        return index[key]

    samples = (xs, ys, zs)
    for axis in range(3):
        a1, a2 = [i for i in range(3) if i != axis]
        for sign in (-1.0, 1.0):
            us, vs = samples[a1], samples[a2]
            ids = np.zeros((len(us), len(vs)), dtype=int)
            for i, u in enumerate(us):
                for j, v in enumerate(vs):
                    p = [0.0, 0.0, 0.0]
                    p[axis], p[a1], p[a2] = sign, u, v
                    ids[i, j] = vid(tuple(p))
            for i in range(len(us) - 1):
                for j in range(len(vs) - 1):
                    q = (ids[i, j], ids[i + 1, j], ids[i + 1, j + 1], ids[i, j + 1])
                    faces.append(q if sign > 0 else q[::-1])
    return np.array(verts), faces


def soft_box(name: str, centre: Vector, size, radius: float, role: str, material: str, frame: Matrix | None = None,
             shape=None, detail=None, cuts=(2, 2, 2), seed: int = 0, high: bool = True, **props):
    """A rounded box (edges rounded by `radius`) as a game mesh, and (with
    `high`) its high-detail source. `shape(p, n, h)` returns an outward offset
    per vertex in the box's own frame (both meshes: large forms);
    `detail(p, n, h, rows)` returns the high-detail mesh's offset and fills its
    panel rows. In the box's frame, -Y is the face away from the wearer."""
    h = np.array(size, dtype=float) / 2
    r = min(radius, float(h.min()) * 0.95)
    m = (frame or Matrix.Identity(3))
    mw = np.array(m)
    c = np.array(centre)
    out = []
    for dense in ((False, True) if high else (False,)):
        q, faces = box_grid(*(axis_samples(cuts[i], r, h[i], dense) for i in range(3)))
        local = q * h
        inner = h - r
        core = np.clip(local, -inner, inner)
        d = local - core
        n = d / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
        p = core + n * r
        off = np.zeros(len(p))
        if shape is not None:
            off += shape(p, n, h)
        rows = None
        if dense:
            rows = base_rows(len(p))
            if detail is not None:
                off += detail(p, n, h, rows)
        p = p + n * off[:, None]
        world = p @ mw.T + c
        obj = from_arrays(name + ("_high" if dense else ""), world, faces, role, material, **props)
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        bm.to_mesh(obj.data)
        bm.free()
        gear.smooth(obj, 180)
        if dense:
            paint(obj, rows)
        else:
            box_uvs(obj, p, n)
        out.append(obj)
    if high:
        pair(out[0], out[1])
    return out[0]


def box_uvs(obj, p: np.ndarray, n: np.ndarray):
    """Six islands, one per side of the box, each projected flat onto its
    side's plane (a rounded edge goes to whichever side its face leans to),
    so a pouch packs as a few clean islands rather than smart-project
    confetti. `p` and `n` are the box-frame positions and normals."""
    me = obj.data
    uv = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        idx = list(poly.vertices)
        axis = int(np.argmax(np.abs(n[idx].mean(axis=0))))
        a1, a2 = [i for i in range(3) if i != axis]
        for li, vi in zip(poly.loop_indices, idx):
            uv.data[li].uv = (float(p[vi, a1]), float(p[vi, a2]))
    obj["uv_done"] = True


def box_edges(p: np.ndarray, h: np.ndarray):
    """For points on a box surface: the face's axis, the distance to the
    nearest edge of that face, and the coordinate along that edge."""
    d = h[None, :] - np.abs(p)
    order = np.argsort(d, axis=1)
    face = order[:, 0]
    edge = np.take_along_axis(d, order[:, 1:2], axis=1)[:, 0]
    along = np.take_along_axis(p, order[:, 2:3], axis=1)[:, 0]
    return face, edge, along


def sewn(p: np.ndarray, h: np.ndarray, rows: np.ndarray, seed: int, binding: float = 0.0055) -> np.ndarray:
    """Binding tape folded over every edge, stitched along its inner edge, and
    worn. Returns the offset."""
    face, edge, along = box_edges(p, h)
    tape = smoothstep(binding + 0.0007, binding - 0.0003, edge)
    off = 0.0008 * tape
    stitch = smoothstep(0.0005, 0.0, np.abs(edge - (binding - 0.0016))) * strip(along, 0.0034, 0.0022, 0.0004)
    off -= 0.0003 * stitch
    rows[:, ALBEDO] -= 0.03 * tape
    rows[:, RIB] = np.maximum(rows[:, RIB], tape * 0.6)
    worn(rows, p, edge, seed)
    return off


def pals(u: np.ndarray, v: np.ndarray, rows: np.ndarray, mask: np.ndarray, v0: float = 0.0, u0: float = 0.0, count: int | None = None):
    """PALS webbing on a surface with coordinates u (along the rows) and v (up):
    25 mm webbing every 50 mm, bar-tacked every 38 mm, each loop standing a
    little proud between its tacks. Returns the offset."""
    vv = v - v0
    row = strip(vv, 0.05, 0.025, 0.0007)
    if count is not None:
        row *= (vv > 0) & (vv < 0.05 * count)
    row *= mask
    phase = np.mod(u - u0, 0.0381) / 0.0381
    tack = strip(u - u0, 0.0381, 0.0045, 0.0005)
    loop = np.sin(math.pi * phase) ** 2
    off = row * (0.0011 + 0.0006 * loop) * (1 - 0.6 * tack)
    rows[:, ALBEDO] -= 0.035 * row
    rows[:, ALBEDO] += 0.03 * row * tack
    rows[:, RIB] = np.maximum(rows[:, RIB], row)
    rows[:, ROUGH] -= 0.05 * row
    return off


# --- Panels cast onto the body --------------------------------------------------------


def rounded_rect(us: np.ndarray, vs: np.ndarray, u_range, v_range, corner: float, pull: bool = True):
    """Pulls grid points in the corners of a rectangle onto a rounded corner
    (or with `pull` off, leaves them, for cutting away). Returns (u, v,
    distance inside the rounded rectangle's edge)."""
    u0, u1 = u_range
    v0, v1 = v_range
    cu = np.clip(us, u0 + corner, u1 - corner)
    cv = np.clip(vs, v0 + corner, v1 - corner)
    du, dv = us - cu, vs - cv
    dist = np.hypot(du, dv)
    scale = np.where(dist > corner, corner / np.maximum(dist, 1e-9), 1.0) if pull else np.ones_like(dist)
    us2, vs2 = cu + du * scale, cv + dv * scale
    edge = np.minimum.reduce([us2 - u0, u1 - us2, vs2 - v0, v1 - vs2])
    in_corner = (np.abs(du) > 0) & (np.abs(dv) > 0)
    edge = np.where(in_corner, corner - np.hypot(us2 - cu, vs2 - cv), edge)
    return us2, vs2, edge


def smooth_cast(cast, u_range, v_range, nu: int, nv: int):
    """`cast(u, v)` -> point, sampled once on a coarse (nv, nu) grid and
    interpolated bilinearly, so a panel's game mesh and its high-detail mesh
    lie on the same smooth surface (cast separately at their own spacing,
    they follow the body's bumps differently and drift apart, and the bake's
    rays miss)."""
    gu = np.linspace(*u_range, nu)
    gv = np.linspace(*v_range, nv)
    grid = np.array([[tuple(cast(float(u), float(v))) for u in gu] for v in gv])

    def fn(U, V):
        fu = np.clip((U - gu[0]) / (gu[-1] - gu[0]) * (nu - 1), 0, nu - 1.0001)
        fv = np.clip((V - gv[0]) / (gv[-1] - gv[0]) * (nv - 1), 0, nv - 1.0001)
        iu, iv = fu.astype(int), fv.astype(int)
        tu, tv = (fu - iu)[..., None], (fv - iv)[..., None]
        return (grid[iv, iu] * (1 - tu) * (1 - tv) + grid[iv, iu + 1] * tu * (1 - tv)
                + grid[iv + 1, iu] * (1 - tu) * tv + grid[iv + 1, iu + 1] * tu * tv)

    return fn


def grid_object(name, pts: np.ndarray, role, material, outward, closed=False, **props):
    """A mesh from an (R, C, 3) grid, faces turned toward `outward(centre)`."""
    rows_, cols = pts.shape[:2]
    obj = from_arrays(name, pts.reshape(-1, 3), gear.grid_faces(rows_, cols, closed=closed), role, material, **props)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.normal_update()
    if sum(f.normal.dot(outward(f.calc_center_median())) for f in bm.faces) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    bm.to_mesh(obj.data)
    bm.free()
    return obj


def vertex_normals(obj) -> np.ndarray:
    a = np.zeros(len(obj.data.vertices) * 3)
    obj.data.vertices.foreach_get("normal", a)
    return a.reshape(-1, 3)


def coords(obj) -> np.ndarray:
    a = np.zeros(len(obj.data.vertices) * 3)
    obj.data.vertices.foreach_get("co", a)
    return a.reshape(-1, 3)


def set_coords(obj, co: np.ndarray):
    obj.data.vertices.foreach_set("co", co.reshape(-1))
    obj.data.update()


def shell(name, pts_fn, u_range, v_range, corner, res_low, thickness, bevel, role, material, outward, detail=None, seed=0,
          closed=False, offset=-1.0, **props):
    """A panel on the body at two resolutions. `pts_fn(us, vs)` maps a grid of
    (u, v) (metres along the panel) to points on the body; `detail(p, n, u, v,
    edge, rows)` gives the high-detail mesh's offset along its normal."""
    out = []
    for dense in (False, True):
        if dense:
            nu = max(3, int((u_range[1] - u_range[0]) / (HI_STEP * 1.6)))
            nv = max(3, int((v_range[1] - v_range[0]) / (HI_STEP * 1.6)))
        else:
            nu, nv = res_low
        us = np.linspace(*u_range, nu)
        vs = np.linspace(*v_range, nv)
        U, V = np.meshgrid(us, vs)  # (nv, nu)
        if corner > 0:
            # The game mesh pulls its corner points round; the dense mesh
            # cuts its corners away (pulled, they would make slivers).
            U, V, edge = rounded_rect(U, V, u_range, v_range, corner, pull=not dense)
        else:
            edge = np.minimum.reduce([U - u_range[0], u_range[1] - U, V - v_range[0], v_range[1] - V])
            if closed:
                edge = np.minimum(V - v_range[0], v_range[1] - V)
        pts = pts_fn(U, V)
        obj = grid_object(name + ("_high" if dense else ""), pts, role, material, outward, closed=closed, **props)
        if dense:
            rows = base_rows(nu * nv)
            if detail is not None:
                co, n = coords(obj), vertex_normals(obj)
                off = detail(co, n, U.reshape(-1), V.reshape(-1), edge.reshape(-1), rows)
                set_coords(obj, co + n * off[:, None])
            paint(obj, rows)
            if corner > 0:
                outside = edge.reshape(-1) < 0
                bm = bmesh.new()
                bm.from_mesh(obj.data)
                bm.verts.ensure_lookup_table()
                bmesh.ops.delete(bm, geom=[v for v in bm.verts if outside[v.index]], context="VERTS")
                bm.to_mesh(obj.data)
                bm.free()
            gear.thicken(obj, thickness, offset=offset)
            gear.smooth(obj, 60)
        else:
            gear.thicken(obj, thickness, bevel=min(bevel, thickness * 0.45), segments=2, offset=offset)
        out.append(obj)
    pair(out[0], out[1], cage=0.006, ray=0.014)
    # Panels carry pouches, straps, and the radio: the short-range contact
    # bake (blender_hilo.contact_shadow) sits each in a dark crease.
    out[1]["contact"] = 1.6
    return out[0]


def panel_detail(seed, pals_rows=None, v0=0.0, binding=0.007, velcro=None, hard=False):
    """Detail for a flat panel: binding round its edge, stitched, optional
    PALS rows and a hook-and-loop field ((u0, u1, v0, v1))."""

    def fn(p, n, u, v, edge, rows):
        tape = smoothstep(binding + 0.0007, binding - 0.0003, edge)
        off = 0.0009 * tape
        stitch = smoothstep(0.0005, 0.0, np.abs(edge - (binding - 0.002))) * strip(u + v, 0.0034, 0.0022, 0.0004)
        off -= 0.00035 * stitch
        inside = smoothstep(binding + 0.004, binding + 0.008, edge)
        if pals_rows is not None:
            off += pals(u, v, rows, inside, v0=v0, count=pals_rows)
        if velcro is not None:
            a0, a1, b0, b1 = velcro
            field = smoothstep(0.0008, -0.0008, np.maximum.reduce([a0 - u, u - a1, b0 - v, v - b1]))
            off += 0.0006 * field
            rows[:, VELCRO] = field
            rows[:, ALBEDO] -= 0.05 * field
            rows[:, ROUGH] += 0.12 * field
        rows[:, ALBEDO] -= 0.03 * tape
        rows[:, RIB] = np.maximum(rows[:, RIB], tape * 0.6)
        if hard:
            rows[:, HARD] = 1.0
        worn(rows, p, edge, seed)
        return off

    return fn


# --- The plate carrier ------------------------------------------------------------------


def plate(body: gear.Body, name: str, xs, zs, side: int, gap: float, thickness: float, seed: int, **props):
    """A plate bag: cast onto the chest (side -1) or back (+1), stiffened toward
    a plane, with rounded corners, PALS rows over its face and binding round
    its edge."""
    d = Vector((0, -side, 0))
    zmid = (zs[0] + zs[1]) / 2
    # Depth of the body at a coarse grid, stiffened, then interpolated.
    gx = np.linspace(xs[0] - 0.01, xs[1] + 0.01, 13)
    gz = np.linspace(zs[0] - 0.01, zs[1] + 0.01, 13)
    depth = np.zeros((len(gz), len(gx)))
    for r, z in enumerate(gz):
        for c, x in enumerate(gx):
            hit = body.surface(Vector((x, side * 0.6, z)), d, Vector((x, side * 0.12, z)))
            depth[r, c] = hit.y + side * gap
        coef = np.polyfit(gx, depth[r], 2)
        depth[r] = depth[r] * 0.4 + np.polyval(coef, gx) * 0.6
    outer = side * np.max(side * depth)
    depth = depth * 0.5 + np.where(side > 0, np.maximum(depth, outer - 0.03), np.minimum(depth, outer + 0.03)) * 0.5

    def interp(U, V):
        fx = np.clip((U - gx[0]) / (gx[-1] - gx[0]) * (len(gx) - 1), 0, len(gx) - 1.001)
        fz = np.clip((V - gz[0]) / (gz[-1] - gz[0]) * (len(gz) - 1), 0, len(gz) - 1.001)
        ix, iz = fx.astype(int), fz.astype(int)
        tx, tz = fx - ix, fz - iz
        y = (depth[iz, ix] * (1 - tx) * (1 - tz) + depth[iz, ix + 1] * tx * (1 - tz)
             + depth[iz + 1, ix] * (1 - tx) * tz + depth[iz + 1, ix + 1] * tx * tz)
        return np.stack([U, y, V], axis=-1)

    rows_n = int((zs[1] - zs[0] - 0.03) / 0.05) + 1
    v0 = zs[0] + 0.02
    return shell(name, interp, xs, zs, 0.028, (9, 9), thickness, 0.012, "vest", "molle", lambda c: Vector((0, side, 0)),
                 detail=panel_detail(seed, pals_rows=rows_n, v0=v0), seed=seed, **props)


def cummerbund(body: gear.Body, name: str, z: float, sx: int, seed: int, back_x: float | None = None, **props):
    """One side's cummerbund, round the ribs from the front plate to the back
    plate: three PALS rows over laminate, bound at the top and bottom. With
    `back_x` (where to end, |x|, inside the back plate bag), its back end
    turns back into the bag over its last 3 cm, under the bag's side edge, as a
    cummerbund feeds into the bag's sleeve: run on round the back it lay
    along the bag's inner face and crossed it at a grazing angle for 8 cm,
    a ragged seam; stopped at the bag's side it left its cut end showing."""
    height = 0.15
    radius_hint = 0.17

    tuck = None  # (start, end) of the turn into the back plate bag, in u

    def cast(u, v):
        # u: arc length round the side (m); v: height (m).
        a = u / radius_hint
        dvec = Vector((sx * math.cos(a), math.sin(a), 0.0))
        centre = Vector((0.0, 0.0, v))
        hit = body.surface(centre + dvec * 0.6, -dvec, centre + dvec * 0.1) + dvec * 0.01
        if tuck is not None:
            # Turned back into the bag.
            hit += Vector((0.0, 0.035 * smoothstep(tuck[0], tuck[1], u), 0.0))
        return hit

    half = 0.95 * radius_hint
    back = half
    if back_x is not None:
        # Where the side round the back reaches |x| = back_x (x falls as
        # u grows past the side).
        lo_u, hi_u = 0.0, half
        for _ in range(30):
            mid = (lo_u + hi_u) / 2
            if abs(cast(mid, z).x) > back_x:
                lo_u = mid
            else:
                hi_u = mid
        back = lo_u + 0.005
        tuck = (lo_u - 0.03, lo_u)
    u_range = (-half, back)
    v_range = (z - height / 2, z + height / 2)
    pts_fn = smooth_cast(cast, u_range, v_range, 11, 4)

    def detail(p, n, u, v, edge, rows):
        binding = 0.006
        vedge = np.minimum(v - v_range[0], v_range[1] - v)
        tape = smoothstep(binding + 0.0007, binding - 0.0003, vedge)
        off = 0.0008 * tape
        stitch = smoothstep(0.0005, 0.0, np.abs(vedge - 0.004)) * strip(u, 0.0034, 0.0022, 0.0004)
        off -= 0.0003 * stitch
        off += pals(u, v, rows, smoothstep(0.003, 0.008, edge), v0=v_range[0] + 0.0125, count=3)
        rows[:, ALBEDO] -= 0.03 * tape
        worn(rows, p, edge, seed)
        return off

    return shell(name, pts_fn, u_range, v_range, 0.0, (10, 3), 0.01, 0.004, "vest", "molle",
                 lambda c: Vector((c.x, c.y, 0.0)), detail=detail, seed=seed, offset=1.0, **props)


def sleeve_flap(body: gear.Body, name: str, z: float, sx: int, seed: int, back_x: float, **props):
    """The back plate bag's side flap over one cummerbund's end, as a real
    carrier's rear bag closes over the cummerbund it takes in: a bound panel
    a little taller than the cummerbund, from 4 cm before its turn into the
    bag to inside the bag, lying just over it. Without it the cummerbund's
    end stood beside the bag as a stiff flap with a dark notch where it
    dived under the bag's edge."""
    height = 0.165
    radius_hint = 0.17

    def ray(u, v):
        a = u / radius_hint
        dvec = Vector((sx * math.cos(a), math.sin(a), 0.0))
        centre = Vector((0.0, 0.0, v))
        return body.surface(centre + dvec * 0.6, -dvec, centre + dvec * 0.1), dvec

    # Where the cummerbund turns into the bag (as `cummerbund` finds it).
    lo_u, hi_u = 0.0, 0.95 * radius_hint
    for _ in range(30):
        mid = (lo_u + hi_u) / 2
        hit, dvec = ray(mid, z)
        if abs((hit + dvec * 0.01).x) > back_x:
            lo_u = mid
        else:
            hi_u = mid

    def cast(u, v):
        # Over the cummerbund (10 mm thick, 10 mm off the body), and turned
        # back into the bag with it.
        hit, dvec = ray(u, v)
        return hit + dvec * 0.025 + Vector((0.0, 0.035 * float(smoothstep(lo_u - 0.03, lo_u, u)), 0.0))

    u_range = (lo_u - 0.04, lo_u + 0.012)
    v_range = (z - height / 2, z + height / 2)
    pts_fn = smooth_cast(cast, u_range, v_range, 5, 4)

    def detail(p, n, u, v, edge, rows):
        binding = 0.006
        tape = smoothstep(binding + 0.0007, binding - 0.0003, edge)
        off = 0.0008 * tape
        stitch = smoothstep(0.0005, 0.0, np.abs(edge - 0.004))
        off -= 0.0003 * stitch
        rows[:, ALBEDO] -= 0.03 * tape
        worn(rows, p, edge, seed)
        return off

    return shell(name, pts_fn, u_range, v_range, 0.0, (3, 4), 0.004, 0.003, "vest", "molle",
                 lambda c: Vector((c.x, c.y, 0.0)), detail=detail, seed=seed, offset=1.0, **props)


def shoulder_strap(body: gear.Body, sx: int, top: float, seed: int, **props):
    """A padded shoulder strap from the front plate over the shoulder to the
    back plate, bound along both edges with two lengthwise stitch channels.

    It lies on the trapezius, halfway from the neck to the shoulder, its inner
    edge clear of the collar
    (closer, it baked a dark blotch onto a balaclava's neck), and wraps the
    shoulder's slope across its width: each point across it is cast onto the
    body, then pulled halfway toward a straight line across, as a stiff
    padded strap bridges small hollows but not the shoulder's fall."""
    k = 24
    width = 0.064
    angs = np.linspace(0.0, math.pi, k)

    def ray(u, ang):
        x = sx * (0.115 + 0.008 * math.sin(ang)) + u
        origin = Vector((x, -math.cos(ang) * 0.6, top + 0.02 + math.sin(ang) * 0.6))
        target = Vector((x, 0.0, top - 0.05))
        return origin, target

    path = []
    for ang in angs:
        origin, target = ray(0.0, ang)
        hit = body.surface(origin, target - origin, None)
        path.append(hit + (origin - target).normalized() * 0.005)
    path = np.array([tuple(q) for q in path])
    seg = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    length = seg[-1]

    def cast(u, v):
        ang = float(np.interp(v, seg, angs))
        origin, target = ray(u, ang)
        centre = Vector(tuple(np.stack([np.interp(v, seg, path[:, i]) for i in range(3)])))
        hit = body.surface(origin, target - origin, None)
        if hit is None:
            return centre + Vector((u, 0.0, 0.0))
        return hit + (origin - target).normalized() * 0.005

    across = smooth_cast(cast, (-width / 2, width / 2), (0.0, length), 5, k)

    def pts_fn(U, V):
        # U across the strap, V along it.
        wrapped = across(U, V)
        along = np.stack([np.interp(V, seg, path[:, i]) for i in range(3)], axis=-1)
        flat = along + np.stack([U, np.zeros_like(U), np.zeros_like(U)], axis=-1)
        return flat * 0.5 + wrapped * 0.5

    def detail(p, n, u, v, edge, rows):
        binding = 0.006
        uedge = width / 2 - np.abs(u)
        tape = smoothstep(binding + 0.0007, binding - 0.0003, uedge)
        off = 0.0009 * tape
        # No sunken stitch channels or stitch dashes: on the dense mesh a
        # channel was a narrow crease that baked as rows of near-black
        # occlusion dots along the strap (the speckled line by the collar),
        # and the strap's 2.5 mm texels cannot show stitching anyway. The
        # padding's swell and the binding carry its shape.
        # The padding swells across its width.
        off += 0.0012 * np.cos(np.clip(u / (width / 2), -1, 1) * math.pi / 2) ** 2 * (1 - tape)
        rows[:, ALBEDO] -= 0.03 * tape
        worn(rows, p, edge, seed)
        return off

    centre = Vector((sx * 0.115, 0.0, top - 0.05))
    props.pop("bones", None)
    low = shell(f"shoulder_strap_{sx}", pts_fn, (-width / 2, width / 2), (0.0, length), 0.0, (5, 20), 0.014, 0.006,
                "vest", "strap", lambda c: c - centre, detail=detail, seed=seed, offset=1.0, **props)
    # The strap rides with the chest: only its crown over the trapezius takes
    # a share of the collar bone. Weighted from the body (mostly the collar
    # bone back there), its back half swung up off the shoulder blade as a
    # raised arm turned the collar bone, and stood out as a slab.
    # No contact crease of its own: it rests on the shirt along its edges,
    # and the contact bake turned its side walls near black, which edge-on
    # (a sliver under a pixel wide) drew a dotted dark line down the strap's
    # inner edge by the collar. The shirt's own contact bake still darkens
    # the cloth under it.
    bpy.data.objects[f"shoulder_strap_{sx}_high"]["contact"] = 0.0
    chest = low.vertex_groups.new(name="DEF-spine.003")
    collar = low.vertex_groups.new(name="DEF-shoulder." + ("L" if sx > 0 else "R"))
    for v in low.data.vertices:
        share = 0.45 * float(smoothstep(top + 0.02, top + 0.09, v.co.z))
        chest.add([v.index], 1.0 - share, "REPLACE")
        if share > 1e-4:
            collar.add([v.index], share, "REPLACE")
    low["prebound"] = True
    return low


def ride_shirt(strap, shirt, top: float, reach: float = 0.05):
    """Skins a shoulder strap's crown from the shirt under it: above the
    plates' top (`top`), blending in over `reach`, each vertex takes the
    weights of the shirt's nearest vertices. On the chest and collar bones
    alone the strap and the shirt (on the shoulder's and upper arm's bones
    as well) parted as the arms came down from the rest pose: the shirt
    rose over the strap, which was hidden under it in every pose and showed
    through it as a black slit on the shoulder in a crouch."""
    from mathutils.kdtree import KDTree

    verts = shirt.data.vertices
    mw = shirt.matrix_world
    tree = KDTree(len(verts))
    for i, v in enumerate(verts):
        tree.insert(mw @ v.co, i)
    tree.balance()
    shirt_names = {g.index: g.name for g in shirt.vertex_groups}
    groups = {g.name: g for g in strap.vertex_groups}
    smw = strap.matrix_world
    for v in strap.data.vertices:
        p = smw @ v.co
        t = float(smoothstep(top, top + reach, p.z))
        if t <= 0.0:
            continue
        theirs: dict[str, float] = {}
        total = 0.0
        for _co, i, d in tree.find_n(p, 4):
            k = 1.0 / (d + 1e-4)
            total += k
            for g in verts[i].groups:
                name = shirt_names[g.group]
                theirs[name] = theirs.get(name, 0.0) + k * g.weight
        own = {strap.vertex_groups[g.group].name: g.weight for g in v.groups}
        mixed = {n: (1.0 - t) * own.get(n, 0.0) + t * theirs.get(n, 0.0) / total for n in set(own) | set(theirs)}
        mass = sum(mixed.values())
        for name, w in mixed.items():
            if name not in groups:
                groups[name] = strap.vertex_groups.new(name=name)
            groups[name].add([v.index], w / mass, "REPLACE")
    log(f"{strap.name}: crown skinned from {shirt.name}")


# --- Pouches ------------------------------------------------------------------------------


def bulge(amount: float, face_sign: float = -1.0):
    """Shape: the face away from the wearer swells out in the middle, as cloth
    over its contents does."""

    def fn(p, n, h):
        front = np.clip(n[:, 1] * face_sign, 0, 1)
        fx = np.clip(1 - (p[:, 0] / h[0]) ** 2, 0, 1)
        fz = np.clip(1 - (p[:, 2] / h[2]) ** 2, 0, 1)
        return amount * front * fx * fz

    return fn


def pouch_detail(seed, elastic_top: float = 0.0, velcro=None, pals_front: int = 0, zip_top: bool = False, hard: bool = False):
    """High detail for a sewn pouch: bound edges, an elastic band round the
    top, a hook-and-loop field on the front ((x0, x1, z0, z1) in the box's
    frame), PALS rows across the front, or a zip along the top."""

    def fn(p, n, h, rows):
        face, edge, along = box_edges(p, h)
        if hard:
            # Moulded hardware: scuffed edges only. Hardware roles are not
            # tinted, so the albedo is its real colour (near-black polymer
            # and metal, as the "metal" and "polymer" bake materials).
            rows[:, HARD] = 1.0
            rows[:, ALBEDO] = 0.06
            rows[:, ROUGH] = 0.55
            worn(rows, p, edge, seed, grime=0.05)
            return np.zeros(len(p))
        off = sewn(p, h, rows, seed)
        if elastic_top > 0:
            band = smoothstep(h[2] - elastic_top - 0.0008, h[2] - elastic_top + 0.0004, p[:, 2]) * (face != 2)
            horiz = np.where(face == 0, p[:, 1], p[:, 0])
            off += band * (0.0005 + 0.00035 * (0.5 + 0.5 * np.cos(2 * math.pi * horiz / 0.0019)))
            under = smoothstep(0.0005, 0.0, np.abs(p[:, 2] - (h[2] - elastic_top - 0.0025))) * strip(horiz, 0.0034, 0.0022, 0.0004)
            off -= 0.0003 * under * (face != 2)
            rows[:, RIB] = np.maximum(rows[:, RIB], band)
            rows[:, ALBEDO] -= 0.05 * band
            rows[:, ROUGH] += 0.05 * band
        front = (face == 1) & (p[:, 1] < 0)
        if velcro is not None:
            x0, x1, z0, z1 = velcro
            field = smoothstep(0.0008, -0.0008, np.maximum.reduce([x0 - p[:, 0], p[:, 0] - x1, z0 - p[:, 2], p[:, 2] - z1])) * front
            off += 0.0006 * field
            rows[:, VELCRO] = np.maximum(rows[:, VELCRO], field)
            rows[:, ALBEDO] -= 0.05 * field
            rows[:, ROUGH] += 0.12 * field
        if pals_front:
            off += pals(p[:, 0], p[:, 2], rows, front * smoothstep(0.008, 0.012, edge), v0=-h[2] + 0.012, u0=-h[0], count=pals_front)
        if zip_top:
            top = face == 2
            teeth = smoothstep(0.003, 0.0015, np.abs(p[:, 1])) * top
            off += teeth * (0.0007 + 0.0004 * (np.mod(p[:, 0], 0.0022) < 0.0012))
            rows[:, HARD] = np.maximum(rows[:, HARD], teeth)
            rows[:, ALBEDO] -= 0.08 * teeth
        return off

    return fn


def mag_pouch(name: str, centre: Vector, seed: int, **props) -> list:
    """An open-top rifle magazine pouch on the chest: a magazine flat against
    the plate, baseplate up with a pull loop, an elastic top, and a bungee
    over the baseplate to a pull tab."""
    size = (0.076, 0.034, 0.112)
    out = [soft_box(name, centre, size, 0.008, "webbing", "cordura", shape=bulge(0.004),
                    detail=pouch_detail(seed, elastic_top=0.018), cuts=(3, 2, 3), seed=seed, **props)]
    # The magazine: its 66 mm depth across the chest, the baseplate 4.5 cm
    # above the pouch.
    ptop = centre.z + size[2] / 2
    top = ptop + 0.045
    my = centre.y - 0.001
    out += magazine(f"{name}_mag", Vector((centre.x, my, top)), **props)
    # Bungee: shock cord from inside the pouch's back, up the magazine's back,
    # over the baseplate, and down its front to a pull tab at the pouch's lip.
    mback, mfront = my + 0.012 + 0.0025, my - 0.012 - 0.0025
    for k, dx in enumerate((-0.021, 0.021)):
        x = centre.x + dx
        pts = [Vector((x, centre.y + size[1] / 2 - 0.006, ptop - 0.004)),
               Vector((x, mback, top - 0.006)),
               Vector((x, my, top + 0.0035)),
               Vector((x, mfront, top - 0.006)),
               Vector((centre.x + dx * 0.35, mfront, ptop + 0.004))]
        out.append(cord(f"{name}_bungee_{k}", pts, 0.002, **props))
    out.append(soft_box(f"{name}_tab", Vector((centre.x, centre.y - size[1] / 2 - 0.002, ptop - 0.004)), (0.026, 0.004, 0.022),
                        0.0018, "webbing", "strap", high=False, cuts=(2, 1, 2), **props))
    return out


def magazine(name: str, top: Vector, **props) -> list | bpy.types.Object:
    """A polymer rifle magazine standing baseplate up in a chest pouch: its 66
    mm depth across the chest (flat against the plate), ribbed sides, a
    flared baseplate, and a pull loop on the baseplate."""
    depth, width = 0.066, 0.024

    def shape(p, n, h):
        # Narrower toward the baseplate end... the body tapers 1.5 mm.
        return -0.0015 * smoothstep(-h[2], h[2], -p[:, 2])

    def detail(p, n, h, rows):
        # Untinted (role "metal"): the polymer's real near-black.
        rows[:, HARD] = 1.0
        rows[:, ALBEDO] = 0.05
        rows[:, ROUGH] = 0.6
        face, edge, along = box_edges(p, h)
        side = face == 1
        ribs = side * strip(p[:, 2], 0.012, 0.004, 0.0006) * smoothstep(0.004, 0.008, edge)
        off = 0.0006 * ribs
        # Scuffed paler where it rubs.
        rows[:, ALBEDO] += 0.03 * smoothstep(0.003, 0.0, edge) * noise(p, 300.0, 7)
        return off

    length = 0.1
    body = soft_box(name, top - Vector((0, 0, 0.006 + length / 2)), (depth, width, length), 0.003, "metal", "polymer",
                    shape=shape, detail=detail, cuts=(2, 1, 2), seed=7, **props)
    plate = soft_box(f"{name}_plate", top - Vector((0, 0, 0.003)), (depth + 0.008, width + 0.006, 0.007), 0.0025, "metal", "polymer",
                     high=False, cuts=(2, 1, 1), **props)
    loop = cord(f"{name}_loop", [top + Vector((-0.009, 0, 0.0)), top + Vector((-0.005, 0, 0.01)), top + Vector((0.005, 0, 0.01)),
                                 top + Vector((0.009, 0, 0.0))], 0.0022, role="webbing", material="strap", **props)
    return [body, plate, loop]


def cord(name: str, pts: list, radius: float, role: str = "webbing", material: str = "strap", segments: int = 5, **props):
    """A round cord or loop along `pts` (smoothed)."""
    path = []
    for i in range(len(pts) - 1):
        for t in np.linspace(0, 1, 2, endpoint=False):
            path.append(pts[i].lerp(pts[i + 1], float(t)))
    path.append(pts[-1])
    # Chaikin-style smoothing keeps the ends.
    for _ in range(2):
        path = [path[0]] + [(path[i - 1] + path[i] * 2 + path[i + 1]) / 4 for i in range(1, len(path) - 1)] + [path[-1]]
    verts, faces = [], []
    prev_u = None
    for i, q in enumerate(path):
        tdir = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
        u = prev_u if prev_u is not None else tdir.orthogonal().normalized()
        u = (u - tdir * u.dot(tdir)).normalized()
        prev_u = u
        v = tdir.cross(u)
        for k in range(segments):
            a = 2 * math.pi * k / segments
            verts.append(q + (u * math.cos(a) + v * math.sin(a)) * radius)
    faces = gear.grid_faces(len(path), segments, closed=True)
    faces.append(tuple(reversed(range(segments))))
    last = (len(path) - 1) * segments
    faces.append(tuple(range(last, last + segments)))
    obj = gear.new_object(name, verts, faces, role, material, **props)
    gear.smooth(obj, 60)
    return obj


def flapped_pouch(name: str, centre: Vector, size, seed: int, frame: Matrix | None = None, flap: float = 0.04,
                  velcro=None, pals_front: int = 0, role: str = "webbing", lean: bool = False, **props) -> list:
    """A closed pouch with a flap over the top and down the front (`flap` m),
    its front edge standing a few millimetres proud, and a pull tab."""
    m = frame or Matrix.Identity(3)
    w, d, h = size
    # `lean`: fewer vertices (belt pouches, which stand well off the hips:
    # the hit zones' fit test counts vertices).
    body_cuts, slab_cuts = ((2, 0, 2), (2, 0, 0)) if lean else ((3, 2, 3), (3, 2, 1))
    out = [soft_box(name, centre, size, 0.009, role, "cordura", frame=m, shape=bulge(0.004),
                    detail=pouch_detail(seed, velcro=velcro, pals_front=pals_front), cuts=body_cuts, seed=seed, **props)]
    # The flap: a thin rounded slab over the top and the front's upper part.
    top = centre + m @ Vector((0, -0.003, h / 2 + 0.002))
    if not lean:
        out.append(soft_box(f"{name}_lid", top, (w + 0.006, d + 0.012, 0.005), 0.0024, role, "cordura", frame=m,
                            detail=pouch_detail(seed + 1), cuts=slab_cuts, seed=seed + 1, **props))
    fc = centre + m @ Vector((0, -d / 2 - 0.0055, h / 2 - flap / 2 + 0.001))
    out.append(soft_box(f"{name}_flap", fc, (w + 0.006, 0.005, flap), 0.0024, role, "cordura", frame=m,
                        detail=pouch_detail(seed + 2, velcro=None), cuts=slab_cuts, seed=seed + 2, **props))
    if lean:
        return out
    tab = centre + m @ Vector((0, -d / 2 - 0.0075, h / 2 - flap - 0.006))
    out.append(soft_box(f"{name}_pull", tab, (0.022, 0.003, 0.018), 0.0014, role, "strap", frame=m, high=False, cuts=(2, 1, 2),
                        **props))
    return out


def radio(name: str, centre: Vector, frame: Matrix, **props) -> list:
    """A squad radio in a side pouch: the pouch, the radio's top with its
    knobs standing out of it, and the antenna."""
    m = frame
    size = (0.062, 0.042, 0.15)
    out = [soft_box(f"{name}_pouch", centre, size, 0.008, "webbing", "cordura", frame=m, shape=bulge(0.003),
                    detail=pouch_detail(31, elastic_top=0.02), cuts=(3, 2, 3), seed=31, **props)]
    top = centre + m @ Vector((0, 0, size[2] / 2))
    out.append(soft_box(f"{name}_body", top + m @ Vector((0, 0, 0.014)), (0.056, 0.036, 0.04), 0.004, "metal", "metal", frame=m,
                        detail=pouch_detail(32, hard=True), cuts=(2, 2, 2), seed=32, **props))
    for k, (dx, r, hgt) in enumerate(((-0.014, 0.008, 0.014), (0.012, 0.0055, 0.011))):
        a = top + m @ Vector((dx, 0.0, 0.034))
        out.append(gear.cylinder(f"{name}_knob_{k}", a, a + m @ Vector((0, 0, hgt)), r, "metal", "polymer", segments=10, **props))
    # The antenna on a gooseneck, bent back and out behind the arm: upright,
    # its 15 cm whip stood up beside the armpit, and the sleeve came down
    # over it in a crouch (its tip showed through as a black slit on the
    # shoulder). Clear of the shirt in every pose by the skinned meshes.
    # A squad radio's short "rubber duck" whip, not a 13 cm rod: a ferrule
    # on the radio's top, then a tapered whip to a rounded tip, about 6 cm
    # in all on the same heading. From behind, the long rod rose from behind
    # the arm at shoulder-blade height and read as a stray rod.
    base = top + m @ Vector((0.012, 0.004, 0.045))
    heading = (m @ Vector((0.085, -0.085, 0.06))).normalized()
    a, b, c, d = (base + heading * t for t in (0.0, 0.015, 0.040, 0.060))
    out.append(gear.cylinder(f"{name}_antenna_ferrule", a, b, 0.0055, "metal", "polymer", segments=10, **props))
    out.append(gear.cylinder(f"{name}_antenna", b, c, 0.0040, "metal", "polymer", segments=8, **props))
    out.append(gear.cylinder(f"{name}_antenna_tip", c, d, 0.0031, "metal", "polymer", segments=8, **props))
    return out


# --- Assembly -------------------------------------------------------------------------------


def plate_carrier(body: gear.Body, chest_z: tuple[float, float]) -> list[bpy.types.Object]:
    lo, hi = chest_z
    out = []
    spine = ["DEF-spine.002", "DEF-spine.003"]
    # Plates in a carrier stand about 4 cm proud of the chest and back.
    front = plate(body, "plate_front", (-0.135, 0.135), (lo, hi), -1, 0.012, 0.042, 11, bones=spine)
    back = plate(body, "plate_back", (-0.14, 0.14), (lo - 0.01, hi + 0.01), 1, 0.012, 0.04, 12, bones=spine)
    out += [front, back]
    cb_z = lo + 0.075
    # Each end of the cummerbund goes under the back plate bag's side edge
    # and turns into the bag, its end 2 cm inside the bag's narrowest side
    # (the bag's lower corners are rounded).
    back_x = max(abs(v.co.x) for v in back.data.vertices) - 0.025
    # The cummerbund follows the plates' bones, so the carrier moves as one:
    # on the lower spine's, the bladed stance turned the back plate bag away
    # from its ends.
    out.append(cummerbund(body, "cummerbund_l", cb_z, 1, 13, back_x=back_x, bones=spine))
    out.append(cummerbund(body, "cummerbund_r", cb_z, -1, 14, back_x=back_x, bones=spine))
    out.append(sleeve_flap(body, "cummerbund_flap_l", cb_z, 1, 17, back_x, bones=spine))
    out.append(sleeve_flap(body, "cummerbund_flap_r", cb_z, -1, 18, back_x, bones=spine))
    for k, sx in enumerate((-1, 1)):
        out.append(shoulder_strap(body, sx, hi, 15 + k, bones=["DEF-spine.003", "DEF-shoulder"]))
    fy = min(v.co.y for v in front.data.vertices)  # the plate's front face
    # Three open-top magazine pouches low on the front, magazines flat
    # against the plate, and an admin pouch above them, behind the magazines.
    for i, x in enumerate((-0.08, 0.0, 0.08)):
        out += flatten(mag_pouch(f"mag_pouch_{i}", Vector((x, fy - 0.017, lo + 0.062)), 20 + i, bones=spine))
    out += flapped_pouch("admin_pouch", Vector((0.0, fy - 0.014, lo + 0.25)), (0.2, 0.026, 0.085), 24, flap=0.034,
                         velcro=(-0.05, 0.05, -0.035, 0.0), bones=spine)
    # The radio on the wearer's left side (+X), in a pouch on the cummerbund.
    rx = body.surface(Vector((0.6, -0.02, lo + 0.12)), Vector((-1, 0, 0))).x + 0.03
    out += radio("radio", Vector((rx, -0.0, lo + 0.1)), Matrix.Rotation(math.radians(90), 3, "Z"), bones=spine)
    # A tourniquet on the right shoulder strap, and the drag handle on the back.
    # Laid on the strap's face (cast onto the strap itself), so it never
    # floats off it.
    strap = next(o for o in out if o.name == "shoulder_strap_-1")
    on_strap = gear.Body([strap])
    ends = []
    for z in (hi - 0.05, hi + 0.025):
        hit = on_strap.surface(Vector((-0.115, -0.6, z)), Vector((0, 1, 0)), Vector((-0.115, -0.13, z)))
        ends.append(hit + Vector((0, -0.019, 0)))
    out.append(gear.cylinder("tourniquet", ends[0], ends[1], 0.017, "webbing", "strap", segments=10, bones=spine))
    by = max(v.co.y for v in back.data.vertices)
    out.append(soft_box("drag_handle", Vector((0.0, by + 0.012, hi - 0.01)), (0.1, 0.02, 0.03), 0.006, "webbing", "strap",
                        frame=Matrix.Rotation(math.pi, 3, "Z"), detail=pouch_detail(40), cuts=(3, 1, 2), seed=40, bones=spine))
    # A hydration carrier on the back plate: a full bladder pouch with PALS
    # rows, a zip round its top, and a grab loop.
    out.append(soft_box("hydration", Vector((0.0, by + 0.034, lo + 0.18)), (0.22, 0.065, 0.34), 0.02, "vest", "cordura",
                        frame=Matrix.Rotation(math.pi, 3, "Z"), shape=bulge(0.008),
                        detail=pouch_detail(41, pals_front=5, zip_top=True), cuts=(4, 2, 5), seed=41, bones=spine))
    out.append(cord("hydration_loop", [Vector((-0.03, by + 0.05, lo + 0.345)), Vector((-0.02, by + 0.056, lo + 0.37)),
                                       Vector((0.02, by + 0.056, lo + 0.37)), Vector((0.03, by + 0.05, lo + 0.345))],
                    0.005, bones=spine))
    return out


def flatten(items) -> list:
    out = []
    for o in items:
        if isinstance(o, list):
            out += flatten(o)
        else:
            out.append(o)
    return out


def belt(body: gear.Body, z: float) -> list[bpy.types.Object]:
    """A padded battle belt with two PALS rows, a cobra-style buckle, pistol
    magazine pouches front left, a utility pouch on the left hip, a first-aid
    pouch behind the right hip, and a dump pouch at the back."""
    hips = ["DEF-hips", "DEF-spine.001"]
    height = 0.065

    def cast(u, v):
        a = u / 0.17
        dvec = Vector((math.sin(a), math.cos(a), 0.0))
        centre = Vector((0.0, 0.0, v))
        # The top edge sits on the waistband, so no gap shows from above.
        lift = min(max((v - (z - height / 2)) / height, 0.0), 1.0)
        return body.surface(centre + dvec * 0.6, -dvec, centre + dvec * 0.1) + dvec * (0.003 - 0.005 * lift)

    def detail(p, n, u, v, edge, rows):
        binding = 0.0055
        vedge = np.minimum(v - (z - height / 2), (z + height / 2) - v)
        tape = smoothstep(binding + 0.0007, binding - 0.0003, vedge)
        off = 0.0008 * tape
        stitch = smoothstep(0.0005, 0.0, np.abs(vedge - 0.004)) * strip(u, 0.0034, 0.0022, 0.0004)
        off -= 0.0003 * stitch
        off += pals(u, v, rows, smoothstep(0.003, 0.007, vedge), v0=z - height / 2 + 0.0075, count=2) * 0.8
        rows[:, ALBEDO] -= 0.03 * tape
        worn(rows, p, vedge, 50)
        return off

    # Round from the back (u = 0); open at the front, where the buckle closes it.
    span = 0.17 * (math.pi - 0.16)
    pts_fn = smooth_cast(cast, (-span, span), (z - height / 2, z + height / 2), 29, 3)
    out = [shell("battle_belt", pts_fn, (-span, span), (z - height / 2, z + height / 2), 0.0, (28, 2), 0.02, 0.008, "webbing",
                 "molle", lambda c: Vector((c.x, c.y, 0.0)), detail=detail, seed=50, offset=1.0, bones=hips)]
    fy = body.surface(Vector((0, -0.6, z)), Vector((0, 1, 0))).y
    out.append(soft_box("buckle", Vector((0.0, fy - 0.026, z)), (0.064, 0.014, 0.046), 0.004, "metal", "metal",
                        detail=pouch_detail(51, hard=True), cuts=(3, 1, 2), seed=51, rigid="DEF-hips"))
    out.append(soft_box("buckle_bar", Vector((0.0, fy - 0.034, z)), (0.012, 0.006, 0.05), 0.002, "metal", "metal", high=False,
                        cuts=(1, 1, 2), rigid="DEF-hips"))
    for i, x in enumerate((0.075, 0.115)):
        y = body.surface(Vector((x, -0.6, z)), Vector((0, 1, 0))).y
        out += flapped_pouch(f"pistol_mag_pouch_{i}", Vector((x, y - 0.03, z - 0.012)), (0.036, 0.028, 0.088), 52 + i, flap=0.03,
                             lean=True, rigid="DEF-hips")
    x = body.surface(Vector((0.6, -0.03, z)), Vector((-1, 0, 0))).x
    out += flapped_pouch("utility_pouch", Vector((x + 0.026, -0.035, z - 0.02)), (0.09, 0.046, 0.1), 54,
                         frame=Matrix.Rotation(math.radians(90), 3, "Z"), flap=0.035, lean=True, rigid="DEF-hips")
    y = body.surface(Vector((-0.12, 0.6, z)), Vector((0, -1, 0))).y
    out += flapped_pouch("ifak", Vector((-0.12, y + 0.03, z - 0.012)), (0.1, 0.052, 0.09), 55, frame=Matrix.Rotation(math.pi, 3, "Z"),
                         flap=0.04, velcro=(-0.03, 0.03, -0.025, 0.01), lean=True, rigid="DEF-hips")
    by = body.surface(Vector((0, 0.6, z)), Vector((0, -1, 0))).y
    out.append(soft_box("dump_pouch", Vector((0.06, by + 0.034, z - 0.04)), (0.13, 0.044, 0.12), 0.015, "webbing", "cordura",
                        frame=Matrix.Rotation(math.pi, 3, "Z"), shape=None, detail=pouch_detail(56, elastic_top=0.02),
                        cuts=(2, 0, 2), seed=56, rigid="DEF-hips"))
    return out
