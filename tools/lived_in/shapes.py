"""Mesh parts for tools/build_lived_in.py: boards, turned things, ropes, cloth
and cut Poly Haven models. Runs inside Blender. Metres, z up, front at -y.

Every part carries three UV layers: `src`, in metres (or a Poly Haven model's
own), that its look's scans are laid on; `prn`, 0 to 1 across the one face that
carries a print (elsewhere off the picture); and `atlas`, where the part is
baked to. `Col` is the tint the game multiplies the texture with."""

from __future__ import annotations

import hashlib
import math
import random
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

OFF = (-9.0, -9.0)


def link(mesh, name="part"):
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def finish(obj, look, tint=(1, 1, 1), weight=1.0, smart=False, angle=35.0):
    """The layers every part needs, its look, and its smoothing."""
    mesh = obj.data
    if "src" not in mesh.uv_layers:
        mesh.uv_layers.new(name="src")
    if "prn" not in mesh.uv_layers:
        layer = mesh.uv_layers.new(name="prn")
        layer.data.foreach_set("uv", np.tile(np.array(OFF, np.float32), len(mesh.loops)))
    if look is not None:
        mesh.materials.clear()
        mesh.materials.append(look)
    paint(obj, tint)
    obj["weight"], obj["smart"] = weight, smart
    if angle:
        smooth(obj, angle)
    return obj


def smooth(obj, angle):
    mesh = obj.data
    mesh.polygons.foreach_set("use_smooth", np.ones(len(mesh.polygons), bool))
    mesh.set_sharp_from_angle(angle=math.radians(angle))


def paint(obj, tint):
    mesh = obj.data
    layer = mesh.color_attributes.get("Col") or mesh.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
    layer.data.foreach_set("color", np.tile(np.array([*tint, 1.0], np.float32), len(mesh.loops)))
    return obj


def move(obj, at=(0, 0, 0), turn=(0, 0, 0), scale=1.0):
    """Moves the part's points: `turn` in degrees about x, y, z, then `at`."""
    m = Matrix.Translation(at) @ Euler([math.radians(a) for a in turn]).to_matrix().to_4x4()
    m = m @ (Matrix.Scale(scale, 4) if isinstance(scale, (int, float)) else Matrix.Diagonal((*scale, 1)))
    obj.data.transform(m)
    obj.data.update()
    return obj


def copy(obj, at=(0, 0, 0), turn=(0, 0, 0), scale=1.0):
    new = obj.copy()
    new.data = obj.data.copy()
    bpy.context.scene.collection.objects.link(new)
    return move(new, at, turn, scale)


def box_uv(obj, grain="x", seed=None):
    """Lays the scans on by each face's own direction, their x along `grain`,
    from a random place, so no two boards show the same knots."""
    rng = random.Random(seed if seed is not None else random.random())
    shift = rng.uniform(0, 7), rng.uniform(0, 7)
    mesh = obj.data
    layer = mesh.uv_layers.get("src") or mesh.uv_layers.new(name="src")
    g = "xyz".index(grain)
    others = [i for i in range(3) if i != g]
    for face in mesh.polygons:
        n = [abs(c) for c in face.normal]
        axis = n.index(max(n))
        if axis == g:
            ua, va = others
        else:
            ua, va = g, next(i for i in others if i != axis)
        for li in face.loop_indices:
            co = mesh.vertices[mesh.loops[li].vertex_index].co
            layer.data[li].uv = (co[ua] + shift[0] + axis * 0.37, co[va] + shift[1] + axis * 0.21)
    return obj


def box(look, size, at=(0, 0, 0), turn=(0, 0, 0), bevel=0.0, seg=1, grain=None, tint=(1, 1, 1), weight=1.0,
        prn=None, taper=1.0, jitter=0.0, bow=0.0):
    """A board standing on its own bottom centre. `prn` names the face that
    carries the print ("front", "top"), `taper` narrows the bottom, `bow` bends
    it along its length by so many metres."""
    sx, sy, sz = size
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        t = taper if v.co.z < 0 else 1.0
        v.co = Vector((v.co.x * sx * t, v.co.y * sy * t, (v.co.z + 0.5) * sz))
        if jitter:
            v.co += Vector([random.uniform(-jitter, jitter) for _ in range(3)])
    if bow:
        long = max(range(3), key=lambda i: size[i])
        edges = [e for e in bm.edges if abs((e.verts[0].co - e.verts[1].co)[long]) > size[long] * 0.5]
        bmesh.ops.subdivide_edges(bm, edges=edges, cuts=4, use_grid_fill=True)
        for v in bm.verts:
            t = (v.co[long] + (0 if long == 2 else size[long] / 2)) / size[long]
            v.co[2 if long != 2 else 1] += bow * (1 - (2 * t - 1) ** 2)
    if bevel:
        sharp = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > 0.7]
        bmesh.ops.bevel(bm, geom=sharp, offset=bevel, segments=seg, affect="EDGES", profile=0.6)
    mesh = bpy.data.meshes.new("box")
    bm.to_mesh(mesh)
    bm.free()
    obj = link(mesh)
    grain = grain or "xyz"[max(range(3), key=lambda i: size[i])]
    box_uv(obj, grain)
    if prn:
        axis, sign = {"front": (1, -1), "back": (1, 1), "top": (2, 1), "right": (0, 1), "left": (0, -1)}[prn]
        layer = mesh.uv_layers.new(name="prn")
        for face in mesh.polygons:
            inside = face.normal[axis] * sign > 0.9
            for li in face.loop_indices:
                co = mesh.vertices[mesh.loops[li].vertex_index].co
                u = {"front": co.x / sx + 0.5, "back": 0.5 - co.x / sx, "top": co.x / sx + 0.5,
                     "right": co.y / sy + 0.5, "left": 0.5 - co.y / sy}[prn]
                v = co.y / sy + 0.5 if prn == "top" else co.z / sz
                layer.data[li].uv = (u, v) if inside else OFF
    finish(obj, look, tint, weight, smart=True, angle=30)
    return move(obj, at, turn)


def turned(look, profile, sides=16, at=(0, 0, 0), turn=(0, 0, 0), tint=(1, 1, 1), weight=1.0, angle=40.0,
           squash=(1, 1), prn=None, arc=1.0):
    """A turned thing: `profile` is (radius, height) from the outside foot, up,
    and (for a hollow) down the inside. `prn` = (z0, z1, share): a label over
    that height and share of the round, centred on the front."""
    verts, faces, uvs, prints = [], [], [], []
    rows = len(profile)
    length = [0.0]
    for (r0, z0), (r1, z1) in zip(profile, profile[1:]):
        length.append(length[-1] + math.hypot(r1 - r0, z1 - z0))
    for r, z in profile:
        for k in range(sides + 1):
            a = 2 * math.pi * arc * k / sides + math.pi / 2  # the seam at the back
            verts.append((r * math.cos(a) * squash[0], r * math.sin(a) * squash[1], z))
    big = max(r for r, _ in profile)
    for i in range(rows - 1):
        r0, r1 = profile[i][0], profile[i + 1][0]
        for k in range(sides):
            a, b, c, d = i * (sides + 1) + k, i * (sides + 1) + k + 1, (i + 1) * (sides + 1) + k + 1, (i + 1) * (sides + 1) + k
            quad = [(a, k, i), (b, k + 1, i), (c, k + 1, i + 1), (d, k, i + 1)]
            if r0 < 1e-6:
                quad = [quad[0], quad[2], quad[3]]
            elif r1 < 1e-6:
                quad = quad[:3]
            faces.append([q[0] for q in quad])
            wide = 2 * math.pi * arc * max(r0, r1, big * 0.25)
            mid = (k + 0.5) / sides
            uvs += [((q[1] / sides - 0.5) * wide if (r0 > 1e-6 and r1 > 1e-6) else
                     (mid - 0.5) * wide + (q[1] / sides - mid) * wide * (profile[q[2]][0] / max(r0, r1)), length[q[2]]) for q in quad]
            if prn:
                z0, z1, share = prn
                outer = i < max(range(rows), key=lambda j: profile[j][1])
                for q in quad:
                    prints.append(((q[1] / sides - 0.5) / share + 0.5, (profile[q[2]][1] - z0) / (z1 - z0)) if outer else OFF)
    mesh = bpy.data.meshes.new("turned")
    mesh.from_pydata(verts, [], faces)
    mesh.uv_layers.new(name="src").data.foreach_set("uv", np.array(uvs, np.float32).ravel())
    if prn:
        mesh.uv_layers.new(name="prn").data.foreach_set("uv", np.array(prints, np.float32).ravel())
    obj = link(mesh)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bm.to_mesh(mesh)
    bm.free()
    finish(obj, look, tint, weight, angle=angle)
    return move(obj, at, turn)


def curve(points, step=None, count=None, closed=False):
    """Evenly spaced points on a smooth line through `points`."""
    p = np.array(points, float)
    if closed:
        p = np.vstack([p[-1], p, p[0], p[1]])
    else:
        p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    fine = []
    for i in range(1, len(p) - 2):
        t = np.linspace(0, 1, 16, endpoint=False)[:, None]
        a, b, c, d = p[i - 1], p[i], p[i + 1], p[i + 2]
        fine.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t**2 + (3 * b - a - 3 * c + d) * t**3))
    fine = np.vstack([*fine, p[-2]])
    run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(fine, axis=0), axis=1))])
    n = count or max(2, int(round(run[-1] / step)) + 1)
    want = np.linspace(0, run[-1], n)
    return np.stack([np.interp(want, run, fine[:, k]) for k in range(3)], 1)


def rope(look, points, d, sides=6, strip=None, closed=False, tint=(1, 1, 1), weight=1.0, ends=True, flat=1.0,
         taper=None, twist=0.0):
    """A round bar or a rope `d` thick along `points`. With `strip` (v0, v1) its
    UVs run along that strip of the rope sheet, 14 thicknesses a tile."""
    p = np.array(points, float)
    n = len(p)
    if closed:
        tangent = np.roll(p, -1, 0) - np.roll(p, 1, 0)
    else:
        tangent = np.gradient(p, axis=0)
    tangent /= np.maximum(np.linalg.norm(tangent, axis=1), 1e-9)[:, None]
    up = np.array([0.0, 0, 1]) if abs(tangent[0][2]) < 0.9 else np.array([0.0, 1, 0])
    side = np.cross(up, tangent[0])
    side /= np.linalg.norm(side)
    frames = []
    for t in tangent:
        side = side - t * (side @ t)
        side /= max(np.linalg.norm(side), 1e-9)
        frames.append((side, np.cross(t, side)))
    run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(np.vstack([p, p[:1]]) if closed else p, axis=0), axis=1))])
    verts, faces, uvs = [], [], []
    for i in range(n):
        r = d / 2 * (taper[i] if taper is not None else 1.0)
        for k in range(sides):
            a = 2 * math.pi * k / sides + twist * run[i]
            verts.append(p[i] + r * (math.cos(a) * frames[i][0] + math.sin(a) * frames[i][1] * flat))

    def uv(i, k):
        if strip:
            return (run[i] / (14 * d), strip[0] + (strip[1] - strip[0]) * k / sides)
        return (run[i], math.pi * d * k / sides)

    for i in range(n if closed else n - 1):
        j = (i + 1) % n
        for k in range(sides):
            m = (k + 1) % sides
            faces.append([i * sides + k, i * sides + m, j * sides + m, j * sides + k])
            uvs += [uv(i, k), uv(i, k + 1), uv(i + 1, k + 1), uv(i + 1, k)]
    if ends and not closed:
        for i, order in ((0, range(sides - 1, -1, -1)), (n - 1, range(sides))):
            faces.append([i * sides + k for k in order])
            for k in order:
                a = 2 * math.pi * k / sides
                c = (run[i] + math.cos(a) * d * 0.5, (0.5 + 0.3 * math.sin(a)) * (math.pi * d))
                if strip:
                    c = (0.02 * math.cos(a), strip[0] + (strip[1] - strip[0]) * (0.5 + 0.2 * math.sin(a)))
                else:
                    c = (c[0] - 3 * d, c[1])
                uvs.append(c)
    mesh = bpy.data.meshes.new("rope")
    mesh.from_pydata([tuple(v) for v in verts], [], faces)
    mesh.uv_layers.new(name="src").data.foreach_set("uv", np.array(uvs, np.float32).ravel())
    return finish(link(mesh), look, tint, weight, angle=50)


def plate(look, outline, thick, at=(0, 0, 0), turn=(0, 0, 0), bevel=0.0, tint=(1, 1, 1), weight=1.0, grain="x"):
    """A flat piece cut to `outline` (x, y), `thick` high."""
    bm = bmesh.new()
    face = bm.faces.new([bm.verts.new((x, y, 0)) for x, y in outline])
    bm.normal_update()
    if face.normal.z > 0:
        face.normal_flip()
    top = bmesh.ops.extrude_face_region(bm, geom=[face])
    bmesh.ops.translate(bm, verts=[v for v in top["geom"] if isinstance(v, bmesh.types.BMVert)], vec=(0, 0, thick))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel:
        rim = [e for e in bm.edges if e.calc_face_angle(0) > 1.0]
        bmesh.ops.bevel(bm, geom=rim, offset=bevel, segments=1, affect="EDGES")
    mesh = bpy.data.meshes.new("plate")
    bm.to_mesh(mesh)
    bm.free()
    obj = box_uv(link(mesh), grain)
    finish(obj, look, tint, weight, smart=True, angle=30)
    return move(obj, at, turn)


def sheet(look, place, nu, nv, size, tint=(1, 1, 1), weight=1.0, uv=None, angle=80.0, prn=False, wrap=False):
    """A grid of nu x nv faces at place(u, v), `size` metres of cloth or paper."""
    verts = [place(i / nu, j / nv) for j in range(nv + 1) for i in range(nu + (0 if wrap else 1))]
    row = nu if wrap else nu + 1
    faces, uvs, prints = [], [], []
    for j in range(nv):
        for i in range(nu):
            corners = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            faces.append([b * row + a % row for a, b in corners])
            uvs += [(a / nu * size[0], b / nv * size[1]) if uv is None else uv(a / nu, b / nv) for a, b in corners]
            prints += [(a / nu, b / nv) for a, b in corners]
    mesh = bpy.data.meshes.new("sheet")
    mesh.from_pydata([tuple(v) for v in verts], [], faces)
    mesh.uv_layers.new(name="src").data.foreach_set("uv", np.array(uvs, np.float32).ravel())
    if prn:
        mesh.uv_layers.new(name="prn").data.foreach_set("uv", np.array(prints, np.float32).ravel())
    return finish(link(mesh), look, tint, weight, angle=angle)


def active(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def apply(obj, kind, **settings):
    """Applies one modifier."""
    active(obj)
    modifier = obj.modifiers.new(kind.title(), kind)
    for key, value in settings.items():
        setattr(modifier, key, value)
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    return obj


def triangles(obj):
    return sum(len(p.vertices) - 2 for p in obj.data.polygons)


def cut(obj, tris, angle=40.0):
    """Down to `tris` triangles, keeping its UVs and borders."""
    now = triangles(obj)
    if now > tris:
        apply(obj, "DECIMATE", ratio=tris / now, use_collapse_triangulate=True)
    if angle:
        smooth(obj, angle)
    return obj


def join(parts):
    """One object of `parts` (which must share their layers)."""
    bpy.ops.object.select_all(action="DESELECT")
    for part in parts:
        part.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    if len(parts) > 1:
        bpy.ops.object.join()
    return bpy.context.view_layer.objects.active


def settle(obj, frames=60, pins=None, solid=(), mass=0.25, stiff=15.0, bend=0.5, self_gap=0.006, gap=0.006, rest=None,
           quality=6, self_hit=True, gravity=1.0, shrink=0.0, air=1.0, friction=8.0):
    """Lets the cloth hang and fall for `frames`: `pins` are vertex indices held
    in place, `solid` the things that stop it, `rest` the flat shape (points)
    it was cut to, if it starts crumpled. Settled cloth is kept in
    ~/.cache/shooter-props/lived_in_cloth, by what went in."""
    key = hashlib.sha1(repr((frames, sorted(pins or ()), mass, stiff, bend, self_gap, gap, quality, self_hit, gravity, shrink, air,
                             friction, len(obj.data.polygons))).encode())
    for array in [points(obj), *([rest] if rest is not None else []), *[points(o) for o in solid]]:
        key.update(np.round(np.asarray(array, np.float32), 4).tobytes())
    kept = Path.home() / f".cache/shooter-props/lived_in_cloth/{key.hexdigest()}.npy"
    if kept.exists():
        return set_points(obj, np.load(kept))
    scene = bpy.context.scene
    scene.gravity = (0, 0, -9.81 * gravity)
    for thing in solid:
        if not any(m.type == "COLLISION" for m in thing.modifiers):
            thing.modifiers.new("Collision", "COLLISION")
        thing.collision.thickness_outer = gap
        thing.collision.cloth_friction = friction
        thing.collision.use_culling = False
    if rest is not None:
        obj.shape_key_add(name="Basis")
        flat = obj.shape_key_add(name="rest")
        flat.data.foreach_set("co", np.array(rest, np.float32).ravel())
    modifier = obj.modifiers.new("Cloth", "CLOTH")
    s, c = modifier.settings, modifier.collision_settings
    s.quality, s.mass = quality, mass
    s.tension_stiffness = s.compression_stiffness = stiff
    s.shear_stiffness = stiff * 0.4
    s.bending_stiffness = bend
    s.air_damping = air
    s.shrink_min = shrink
    if rest is not None:
        s.rest_shape_key = obj.data.shape_keys.key_blocks["rest"]
    if pins:
        group = obj.vertex_groups.new(name="pin")
        group.add([int(i) for i in pins], 1.0, "REPLACE")
        s.vertex_group_mass = "pin"
    c.collision_quality = 3
    c.distance_min = gap
    c.use_self_collision = self_hit
    c.self_distance_min = self_gap
    modifier.point_cache.frame_start, modifier.point_cache.frame_end = 1, frames + 1
    for frame in range(1, frames + 1):
        scene.frame_set(frame)
    graph = bpy.context.evaluated_depsgraph_get()
    settled = obj.evaluated_get(graph)
    co = np.empty(len(obj.data.vertices) * 3, np.float32)
    settled.data.vertices.foreach_get("co", co)
    obj.modifiers.remove(modifier)
    if obj.data.shape_keys:
        obj.shape_key_clear()
    obj.data.vertices.foreach_set("co", co)
    obj.data.update()
    scene.frame_set(1)
    kept.parent.mkdir(parents=True, exist_ok=True)
    np.save(kept, co)
    return obj


def points(obj):
    co = np.empty(len(obj.data.vertices) * 3, np.float32)
    obj.data.vertices.foreach_get("co", co)
    return co.reshape(-1, 3)


def set_points(obj, co):
    obj.data.vertices.foreach_set("co", np.asarray(co, np.float32).ravel())
    obj.data.update()
    return obj


def bounds(objs):
    co = np.vstack([points(o) for o in objs])
    return co.min(0), co.max(0)
