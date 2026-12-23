"""The country round Saffron, for tools/build_horizon.py.

    blender -b --factory-startup --python tools/build_horizon.py -- --map saffron [--preview]

Saffron is a border market town on the north bank of a dry riverbed. This
models what stands past the map's own backdrop (tools/saffron_far.py), seen
from eye height at the map's centre:

- north, the old town climbing a hill in blocks of ochre, chalk and rose under
  a ruined kasbah, with minarets, domes, water tanks and palms;
- east and west, the edge of town thinning into palm groves and fields;
- south, across the riverbed, groves, a few farms, pylons, and dry plain;
- all round, bare layered hills 2 to 7 km off;
- three columns of smoke from the fighting nearby.

Everything is built from fixed seeds and lit by the map's own sky image
(godot/assets/skies/saffron_day.hdr). Coordinates are the map's (Godot: x
east, z south). The strip's middle column faces the sun, so the country only
lines up with the map while the map's sun stands at `SUN_AZIMUTH`.
"""

from __future__ import annotations

import math
import random

import bpy
import horizon_harbour as H
import numpy as np
from mathutils import Vector, noise

# atan2(x, z) of the direction toward the map's sun: its light's rotation.y.
SUN_AZIMUTH = 38.0
EYE = 1.7
CLEAR = 125.0
_S, _C = math.sin(math.radians(SUN_AZIMUTH)), math.cos(math.radians(SUN_AZIMUTH))
TAU = math.tau
ss = H.smoothstep


def G(x, z, y=0.0):
    """A point in the map's frame in Blender's, where +y looks at the sun."""
    return (-(x * _C - z * _S), x * _S + z * _C, y)


def n2(x, z, scale, seed=0.0):
    return noise.noise(Vector((x / scale, z / scale, seed)), noise_basis="PERLIN_NEW")


# --- The land ------------------------------------------------------------------
KASBAH = (-150.0, -640.0)


def wadi(x):
    """The middle of the riverbed at `x`, and its half width."""
    return 80.0 + 60.0 * math.sin((x + 90.0) / 260.0) * ss(100.0, 500.0, abs(x)), 34.0 + 10.0 * n2(x, 0.0, 200.0, 4.0)


def height(x, z):
    r = math.hypot(x, z)
    # The town's hill to the north.
    d = math.hypot((x - KASBAH[0]) * 0.72, z - KASBAH[1])
    hill = 96.0 * ss(620.0, 60.0, d) + 34.0 * ss(120.0, 66.0, d) + 34.0 * ss(520.0, 90.0, math.hypot(x - 330.0, z + 520.0))
    y = hill * (1.0 + 0.25 * n2(x, z, 140.0, 1.0))
    y += 7.0 * n2(x, z, 330.0, 2.0) * ss(120.0, 700.0, r)
    # Hills: ridged, rising to a far wall of mountains.
    far = ss(1100.0, 2600.0, r)
    if far > 0.0:
        ridge = 1.0 - abs(n2(x, z, 2300.0, 3.0)) * 2.4
        fine = 1.0 - abs(n2(x, z, 420.0, 5.0)) * 2.0
        crag = 1.0 - abs(n2(x, z, 130.0, 6.0)) * 2.0
        big = max(0.0, 0.74 * ridge + 0.20 * fine + 0.04 * crag)
        tall = 90.0 + 330.0 * ss(2300.0, 5200.0, r) + 190.0 * ss(4800.0, 7000.0, r)
        y += far * tall * big ** 1.35
    c, w = wadi(x)
    bank = ss(w + 9.0, w - 5.0, abs(z - c))
    return y * (1.0 - bank) - bank * (4.6 + 0.7 * n2(x, z, 14.0, 7.0))


def built(x, z):
    """Over 0: town."""
    if z > 30.0:
        return -1.0
    d = math.hypot((x - KASBAH[0]) * 0.60, z - KASBAH[1] * 0.75)
    return 0.62 - d / 760.0 + 0.30 * n2(x, z, 150.0, 8.0) - 0.5 * ss(330.0, 620.0, abs(x))


def grove(x, z):
    c, w = wadi(x)
    near = ss(230.0, 40.0, abs(z - c) - w) * ss(0.0, 12.0, abs(z - c) - w)
    return near * (0.65 + 1.1 * n2(x, z, 110.0, 9.0)) - 0.25


def colour(x, z, y):
    sand, stone, dust = Vector((0.50, 0.36, 0.22)), Vector((0.36, 0.25, 0.165)), Vector((0.58, 0.45, 0.30))
    r = math.hypot(x, z)
    c = sand.lerp(dust, ss(-0.3, 0.4, n2(x, z, 90.0, 11.0)))
    slope = abs(height(x + 4.0, z) - y) + abs(height(x, z + 4.0) - y)
    c = c.lerp(stone, ss(0.8, 3.0, slope))
    c = c.lerp(Vector((0.42, 0.24, 0.16)), 0.6 * ss(-0.1, 0.45, n2(x, z, 900.0, 12.0)) * ss(1500.0, 2600.0, r))
    # Strata along the bare slopes.
    c = c * (1.0 + 0.10 * math.sin(y / 7.0 + 2.0 * n2(x, z, 200.0, 13.0)) * ss(1200.0, 2200.0, r))
    g = grove(x, z)
    if g > -0.1:
        # Watered plots, in stripes.
        plot = n2(math.floor(x / 38.0) * 38.0, math.floor(z / 26.0) * 26.0, 17.0, 14.0)
        green = Vector((0.16, 0.19, 0.075)) if plot > 0.05 else Vector((0.34, 0.29, 0.13))
        c = c.lerp(green, 0.75 * ss(-0.1, 0.25, g))
    if built(x, z) > -0.05:
        c = c.lerp(Vector((0.50, 0.40, 0.29)), 0.8)
    m, w = wadi(x)
    if abs(z - m) < w + 4.0:
        c = c.lerp(Vector((0.60, 0.50, 0.37)) * (1.0 + 0.25 * n2(x * 0.35, z, 9.0, 15.0)), 0.9)
    return c * (1.0 + 0.12 * n2(x, z, 22.0, 16.0))


class Soup:
    """Flat-coloured faces gathered into one mesh."""

    def __init__(self, name):
        self.name, self.v, self.f, self.c = name, [], [], []

    def face(self, pts, rgb):
        n = len(self.v)
        self.v += pts
        self.f.append(tuple(range(n, n + len(pts))))
        self.c.append(rgb)

    def box(self, x, z, y0, w, d, h, rgb, yaw=0.0, top=None):
        a, b = math.cos(yaw), math.sin(yaw)
        q = [G(x + a * u - b * t, z + b * u + a * t) for u, t in ((-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2))]
        n = len(self.v)
        self.v += [(p[0], p[1], y0) for p in q] + [(p[0], p[1], y0 + h) for p in q]
        # Orient so walls face out whatever the frame's handedness.
        area = sum(q[i][0] * q[(i + 1) % 4][1] - q[(i + 1) % 4][0] * q[i][1] for i in range(4))
        for i in range(4):
            j = (i + 1) % 4
            f = (n + i, n + j, n + 4 + j, n + 4 + i)
            self.f.append(f if area > 0 else f[::-1])
            self.c.append(rgb)
        t = (n + 4, n + 5, n + 6, n + 7)
        self.f.append(t if area > 0 else t[::-1])
        self.c.append(top or rgb)

    def turned(self, x, z, y0, prof, rgb, sides=10):
        """A lathe: [(radius, height)]."""
        rings = []
        for q, h in prof:
            rings.append([(*G(x + math.cos(TAU * k / sides) * q, z - math.sin(TAU * k / sides) * q)[:2], y0 + h) for k in range(sides)])
        for lo, hi in zip(rings, rings[1:]):
            for k in range(sides):
                j = (k + 1) % sides
                self.face([lo[k], hi[k], hi[j], lo[j]][::-1], rgb)

    def emit(self, material, smooth=False):
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.v, [], self.f)
        col = mesh.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
        loops = np.repeat(np.array([(*c, 1.0) for c in self.c], dtype=np.float32), [len(f) for f in self.f], axis=0)
        col.data.foreach_set("color", loops.ravel())
        mesh.materials.append(material)
        if smooth:
            mesh.polygons.foreach_set("use_smooth", np.ones(len(self.f), dtype=bool))
        mesh.validate()
        bpy.context.scene.collection.objects.link(bpy.data.objects.new(self.name, mesh))


def ground(far, preview):
    rings, r = [], CLEAR - 8.0
    while r < far:
        rings.append(r)
        r *= 1.022 if preview else 1.0115
    segs = 720 if preview else 2600
    v, c = [], []
    for r in rings:
        for s in range(segs):
            a = TAU * s / segs
            x, z = r * math.sin(a), r * math.cos(a)
            y = height(x, z)
            v.append(G(x, z, y))
            c.append((*colour(x, z, y), 1.0))
    f = [(i * segs + s, i * segs + (s + 1) % segs, (i + 1) * segs + (s + 1) % segs, (i + 1) * segs + s) for i in range(len(rings) - 1) for s in range(segs)]
    mesh = bpy.data.meshes.new("Land")
    mesh.from_pydata(v, [], f)
    if mesh.polygons[0].normal.z < 0:
        mesh.flip_normals()
    mesh.color_attributes.new("Col", "FLOAT_COLOR", "POINT").data.foreach_set("color", np.array(c, dtype=np.float32).ravel())
    mesh.polygons.foreach_set("use_smooth", np.ones(len(f), dtype=bool))
    mesh.materials.append(H.paint_material("Land", 0.95))
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("Land", mesh))


# --- Things ---------------------------------------------------------------------------
WALLS = ((0.60, 0.43, 0.25), (0.68, 0.57, 0.42), (0.52, 0.33, 0.22), (0.62, 0.42, 0.32), (0.66, 0.50, 0.33), (0.72, 0.65, 0.54), (0.46, 0.33, 0.22))
ROOF = (0.44, 0.34, 0.24)


def house(b, r, x, z, w, d, h, rgb, yaw):
    y = min(height(x + a, z + c) for a in (-w / 2, w / 2) for c in (-d / 2, d / 2)) - 1.0
    h += 1.0
    b.box(x, z, y, w, d, h, rgb, yaw, ROOF)
    # A parapet: four thin walls read as one lip.
    a, s = math.cos(yaw), math.sin(yaw)
    for u, t, pw, pd in ((0, d / 2, w, 0.4), (0, -d / 2, w, 0.4), (w / 2, 0, 0.4, d), (-w / 2, 0, 0.4, d)):
        b.box(x + a * u - s * t, z + s * u + a * t, y + h, pw, pd, 0.8, rgb, yaw)
    # Windows and doors, a storey at a time, on the walls the map can see.
    for nu, nt, half, ln in ((0, 1, d / 2, w), (0, -1, d / 2, w), (1, 0, w / 2, d), (-1, 0, w / 2, d)):
        wx, wz = a * nu - s * nt, s * nu + a * nt
        if wx * x + wz * z > 0:
            continue
        n = max(1, int(ln / 2.9))
        for floor in range(max(1, round((h - 1.0) / 3.3))):
            for k in range(n):
                if r.random() < 0.22:
                    continue
                q = (k + 0.5) / n * ln - ln / 2 + r.uniform(-0.25, 0.25)
                hw, y0, hh = r.choice((0.42, 0.5, 0.6)), y + 1.0 + floor * 3.3 + 1.1, r.choice((1.2, 1.5))
                if floor == 0 and r.random() < 0.35:
                    y0, hh = y, 3.3
                c = r.choice(((0.045, 0.04, 0.036), (0.045, 0.04, 0.036), (0.06, 0.05, 0.045), (0.07, 0.20, 0.20), (0.09, 0.13, 0.22), (0.16, 0.10, 0.06)))
                o = half + 0.05
                pts = []
                for e, yy in ((-hw, y0), (hw, y0), (hw, y0 + hh), (-hw, y0 + hh)):
                    u, t = nu * o - nt * (q + e), nt * o + nu * (q + e)
                    pts.append(G(x + a * u - s * t, z + s * u + a * t, yy))
                b.face(pts, c)
    if r.random() < 0.6:
        u, t = r.uniform(-0.25, 0.25) * w, r.uniform(-0.25, 0.25) * d
        b.box(x + a * u - s * t, z + s * u + a * t, y + h, w * 0.4, d * 0.4, 2.5, rgb, yaw, ROOF)
    if r.random() < 0.35:
        b.turned(x + r.uniform(-0.3, 0.3) * w, z + r.uniform(-0.3, 0.3) * d, y + h, [(0.7, 0.4), (0.75, 1.6), (0.2, 1.9), (0.0, 1.9)], (0.62, 0.60, 0.55) if r.random() < 0.6 else (0.12, 0.22, 0.40), 8)


def minaret(b, x, z, h, rgb):
    y = height(x, z) - 1
    w = h * 0.16
    b.box(x, z, y, w, w, h * 0.74, rgb)
    b.box(x, z, y + h * 0.60, w * 1.03, w * 1.03, h * 0.05, (0.10, 0.30, 0.30))
    b.box(x, z, y + h * 0.74, w * 1.22, w * 1.22, h * 0.03, rgb)
    b.box(x, z, y + h * 0.77, w * 0.52, w * 0.52, h * 0.15, rgb)
    q = w * 0.30
    b.turned(x, z, y + h * 0.92, [(q, 0), (q * 1.15, q * 0.6), (q * 0.9, q * 1.4), (q * 0.35, q * 2.0), (0.12, q * 2.3), (0.08, q * 3.6), (0.0, q * 3.6)], (0.12, 0.34, 0.30), 10)


def dome(b, x, z, rad, h, rgb, top):
    y = height(x, z) - 1
    b.box(x, z, y, rad * 2.5, rad * 2.5, h, rgb, 0.3)
    prof = [(rad * math.cos(t * math.pi / 2) ** 0.8, h + rad * 0.3 + rad * 1.05 * math.sin(t * math.pi / 2)) for t in [k / 7 for k in range(8)]]
    b.turned(x, z, y, [(rad, h), *prof], top, 14)


def kasbah(b, r):
    x0, z0 = KASBAH
    rgb = (0.50, 0.33, 0.20)
    pts = [(-62, 26), (-40, -34), (22, -40), (64, -10), (50, 34), (-6, 42)]
    for (ax, az), (cx, cz) in zip(pts, pts[1:] + pts[:1]):
        n = max(2, round(math.hypot(cx - ax, cz - az) / 6))
        yaw = math.atan2(cz - az, cx - ax)
        for k in range(n):
            t = (k + 0.5) / n
            x, z = x0 + ax + (cx - ax) * t, z0 + az + (cz - az) * t
            hh = 13 + 1.5 * math.sin(k * 2.1) - (6 if r.random() < 0.10 else 0)
            b.box(x, z, height(x, z) - 6, math.hypot(cx - ax, cz - az) / n + 0.2, 3.0, hh + 6, rgb, yaw)
            for q in (-1, 1):
                b.box(x + q * math.cos(yaw) * 1.5, z + q * math.sin(yaw) * 1.5, height(x, z) + hh, 1.3, 1.0, 1.4, rgb, yaw)
        b.box(x0 + ax, z0 + az, height(x0 + ax, z0 + az) - 6, 9, 9, 28, rgb, yaw)
        b.box(x0 + ax, z0 + az, height(x0 + ax, z0 + az) + 22, 10, 10, 2.0, rgb, yaw)
    b.box(x0 - 8, z0 - 4, height(x0, z0) - 4, 26, 20, 27, (0.55, 0.38, 0.24), 0.2)
    b.box(x0 + 14, z0 + 6, height(x0, z0) - 4, 16, 18, 20, (0.52, 0.34, 0.22), 0.1)


def palm(b, r, x, z, h):
    y = height(x, z)
    lx, lz = r.uniform(-0.12, 0.12) * h, r.uniform(-0.12, 0.12) * h
    top = Vector((x + lx, y + h, z + lz))
    foot, head = G(x, z, y - 0.3), G(top.x, top.z, top.y)
    for k in range(3):
        a, c = TAU * k / 3, TAU * (k + 1) / 3
        q = 0.24
        b.face([(foot[0] + math.cos(a) * q, foot[1] + math.sin(a) * q, foot[2]), (foot[0] + math.cos(c) * q, foot[1] + math.sin(c) * q, foot[2]), (head[0] + math.cos(c) * q * 0.8, head[1] + math.sin(c) * q * 0.8, head[2]), (head[0] + math.cos(a) * q * 0.8, head[1] + math.sin(a) * q * 0.8, head[2])], (0.20, 0.14, 0.09))
    for k in range(15):
        a = k * 2.39996
        t = k / 15
        ln = r.uniform(2.4, 3.2)
        rise = 1.3 - 1.9 * t
        d = (math.cos(a), math.sin(a))
        s = (-d[1] * 0.42, d[0] * 0.42)
        p1 = (head[0] + d[0] * ln * 0.5, head[1] + d[1] * ln * 0.5, head[2] + rise)
        p2 = (head[0] + d[0] * ln, head[1] + d[1] * ln, head[2] + rise - 1.0 - t)
        g = r.uniform(0.7, 1.15)
        c = (0.11 * g, 0.135 * g, 0.055 * g) if t < 0.85 else (0.30, 0.21, 0.10)
        b.face([head, (p1[0] - s[0], p1[1] - s[1], p1[2]), (p1[0] + s[0], p1[1] + s[1], p1[2])], c)
        b.face([(p1[0] - s[0], p1[1] - s[1], p1[2]), p2, (p1[0] + s[0], p1[1] + s[1], p1[2])], c)


def blob(b, r, x, z, rad, rgb):
    y = height(x, z)
    n, m = 7, 4
    seed = r.random() * 90
    ring = []
    for i in range(m + 1):
        t = i / m
        row = []
        for k in range(n):
            a = TAU * (k + 0.5 * (i % 2)) / n
            q = rad * math.sin(math.pi * (0.18 + 0.82 * t)) * (1 + 0.55 * noise.noise(Vector((math.cos(a) * 1.5 + seed, t * 3, math.sin(a) * 1.5))))
            px, pz = x + math.cos(a) * q, z + math.sin(a) * q
            row.append(G(px, pz, y + rad * 1.35 * (1 - math.cos(math.pi * t)) / 2 + rad * 0.12))
        ring.append(row)
    for lo, hi in zip(ring, ring[1:]):
        for k in range(n):
            j = (k + 1) % n
            g = r.uniform(0.75, 1.2)
            b.face([lo[k], lo[j], hi[j], hi[k]], tuple(c * g for c in rgb))


def pylon(b, x, z, h=26.0):
    y = height(x, z)
    for u, t in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        a, c = Vector(G(x + u * 2.6, z + t * 2.6, y)), Vector(G(x + u * 0.5, z + t * 0.5, y + h))
        for off in ((0.12, 0, 0), (0, 0.12, 0)):
            o = Vector(off)
            b.face([tuple(a - o), tuple(a + o), tuple(c + o), tuple(c - o)], (0.16, 0.15, 0.14))
    for q in (0.72, 0.86, 1.0):
        b.box(x, z, y + h * q, 8.5 - 2 * abs(q - 0.86) * 8, 0.35, 0.35, (0.16, 0.15, 0.14), 0.5)
    return Vector((x, y + h * 0.86, z))


def smoke_material(seed, dark):
    mat = bpy.data.materials.new(f"Smoke{seed}")
    mat.use_nodes = True
    mat.surface_render_method = "BLENDED" if hasattr(mat, "surface_render_method") else "DITHERED"
    t = mat.node_tree
    n, li = t.nodes, t.links
    n.clear()
    out, mix, clear, glow = (n.new(k) for k in ("ShaderNodeOutputMaterial", "ShaderNodeMixShader", "ShaderNodeBsdfTransparent", "ShaderNodeEmission"))
    uv = n.new("ShaderNodeUVMap")
    sep = n.new("ShaderNodeSeparateXYZ")
    li.new(uv.outputs[0], sep.inputs[0])

    def m(op, a, c=None):
        k = n.new("ShaderNodeMath")
        k.operation = op
        for i, q in enumerate((a, c)):
            if q is None:
                continue
            if isinstance(q, (int, float)):
                k.inputs[i].default_value = q
            else:
                li.new(q, k.inputs[i])
        return k.outputs[0]
    mp = n.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.7, 5.5, 1)
    mp.inputs["Location"].default_value = (seed * 3.7, seed * 1.3, seed)
    li.new(uv.outputs[0], mp.inputs[0])
    tex = n.new("ShaderNodeTexNoise")
    tex.inputs["Scale"].default_value = 2.2
    tex.inputs["Detail"].default_value = 9.0
    tex.inputs["Roughness"].default_value = 0.62
    tex.inputs["Distortion"].default_value = 0.7
    li.new(mp.outputs[0], tex.inputs["Vector"])
    fac = tex.outputs["Fac"]
    u, v = sep.outputs[0], sep.outputs[1]
    edge = m("SUBTRACT", 1.0, m("POWER", m("ABSOLUTE", m("SUBTRACT", m("MULTIPLY", u, 2.0), 1.0)), 1.6))
    body = m("ADD", m("MULTIPLY", edge, 1.55), m("MULTIPLY", m("SUBTRACT", fac, 0.5), 2.6))
    a = m("SUBTRACT", body, m("MULTIPLY", m("POWER", v, 1.5), 0.95))
    a = m("MINIMUM", m("MAXIMUM", m("MULTIPLY", a, 1.5), 0.0), 1.0)
    a = m("MULTIPLY", m("MULTIPLY", a, m("SUBTRACT", 1.0, m("POWER", v, 3.0))), 0.93)
    ramp = n.new("ShaderNodeMix")
    ramp.data_type = "RGBA"
    li.new(m("MINIMUM", 1.0, m("ADD", m("MULTIPLY", v, 0.8), m("MULTIPLY", fac, 0.45))), ramp.inputs["Factor"])
    ramp.inputs["A"].default_value = (*dark, 1)
    ramp.inputs["B"].default_value = (0.30, 0.25, 0.21, 1)
    li.new(ramp.outputs["Result"], glow.inputs["Color"])
    li.new(a, mix.inputs[0])
    li.new(clear.outputs[0], mix.inputs[1])
    li.new(glow.outputs[0], mix.inputs[2])
    li.new(mix.outputs[0], out.inputs[0])
    return mat


def smoke(x, z, w0, w1, tall, drift, seed, dark=(0.075, 0.065, 0.06)):
    """A leaning column: a strip facing the map, its picture in the material."""
    side = Vector((z, 0, -x)).normalized()
    n = 24
    v, f, uv = [], [], []
    y0 = height(x, z) - 2
    for i in range(n + 1):
        t = i / n
        c = Vector((x, y0 + tall * t, z)) + side * (drift * t ** 1.6 + w0 * 0.7 * math.sin(t * 7 + seed) * t)
        w = w0 + (w1 - w0) * t ** 0.85
        for q in (-1, 1):
            p = c + side * q * w / 2
            v.append(G(p.x, p.z, p.y))
            uv.append(((q + 1) / 2, t))
        if i:
            f.append((2 * i - 2, 2 * i - 1, 2 * i + 1, 2 * i))
    mesh = bpy.data.meshes.new("Smoke")
    mesh.from_pydata(v, [], f)
    layer = mesh.uv_layers.new(name="UVMap")
    for loop in mesh.loops:
        layer.data[loop.index].uv = uv[loop.vertex_index]
    mesh.materials.append(smoke_material(seed, dark))
    ob = bpy.data.objects.new("Smoke", mesh)
    ob.visible_shadow = False
    ob.visible_diffuse = False
    bpy.context.scene.collection.objects.link(ob)


def build(far, preview):
    r = random.Random(20)
    ground(far, preview)
    town, green, plain = Soup("Town"), Soup("Green"), Soup("Plain")
    taken = {}

    def free(x, z, rad):
        i, j = int(x // 16), int(z // 16)
        for a in range(i - 1, i + 2):
            for c in range(j - 1, j + 2):
                for px, pz, pr in taken.get((a, c), ()):
                    if math.hypot(px - x, pz - z) < rad + pr:
                        return False
        taken.setdefault((i, j), []).append((x, z, rad))
        return True
    kasbah(plain, r)
    taken_k = lambda x, z: math.hypot(x - KASBAH[0], z - KASBAH[1]) < 74  # noqa: E731
    for x, z, h in ((-62, -330, 31), (170, -300, 27), (-330, -470, 34), (330, -470, 24), (-420, -190, 26)):
        free(x, z, 9)
        minaret(town, x, z, h, (0.66, 0.50, 0.33))
        dome(plain, x + 15, z + 6, 6.0, 8.0, (0.66, 0.56, 0.42), (0.13, 0.34, 0.32) if h > 26 else (0.70, 0.64, 0.54))
        free(x + 15, z + 6, 9)
    count = 0
    for _ in range(26000):
        x, z = r.uniform(-760, 760), r.uniform(-1050, 28)
        if math.hypot(x, z) < CLEAR + 6 or taken_k(x, z) or r.random() > built(x, z) * 2.4 + 0.12 * (built(x, z) > -0.12):
            continue
        w, d = r.uniform(6, 12), r.uniform(6, 11)
        if not free(x, z, max(w, d) * 0.54):
            continue
        h = r.choice((3.6, 6.8, 6.8, 10.0, 10.0, 13.2)) if built(x, z) > 0.1 else r.choice((3.6, 3.6, 6.8))
        g = r.uniform(0.85, 1.08)
        house(town, r, x, z, w, d, h, tuple(c * g for c in r.choice(WALLS)), 0.22 * math.sin(x / 90) + 0.3 * n2(x, z, 200, 3) + r.uniform(-0.05, 0.05))
        count += 1
    # Farms across the river.
    for _ in range(420):
        x, z = r.uniform(-900, 900), r.uniform(125, 900)
        c, w = wadi(x)
        if z - c < w + 14 or n2(x, z, 170, 31) < 0.22 or not free(x, z, 8):
            continue
        house(town, r, x, z, r.uniform(6, 12), r.uniform(5, 9), r.choice((3.4, 3.4, 6.6)), r.choice(WALLS), r.uniform(-0.4, 0.4))
    palms = 0
    for _ in range(16000):
        x, z = r.uniform(-1100, 1100), r.uniform(-700, 700)
        if math.hypot(x, z) < CLEAR:
            continue
        g = max(grove(x, z), 0.05 if built(x, z) > 0 else 0)
        if r.random() > g * 0.9 or not free(x, z, 1.7):
            continue
        palm(green, r, x, z, r.uniform(5, 11))
        palms += 1
    for _ in range(9000):
        x, z = r.uniform(-1500, 1500), r.uniform(-1500, 1500)
        q = math.hypot(x, z)
        if q < CLEAR or built(x, z) > 0.05 or r.random() < 0.35 or abs(z - wadi(x)[0]) < wadi(x)[1]:
            continue
        olive = n2(x, z, 160, 21) > 0.12
        blob(green, r, x, z, r.uniform(1.3, 2.6) if olive else r.uniform(0.4, 1.1), (0.15, 0.16, 0.10) if olive else (0.27, 0.22, 0.12))
    last = None
    for k in range(9):
        p = pylon(plain, -900 + k * 215, 330 + 35 * k)
        if last is not None:
            for off in (-3.5, 3.5):
                pts = [last.lerp(p, t / 10) + Vector((0, -7 * 4 * (t / 10) * (1 - t / 10), off)) for t in range(11)]
                for a, c in zip(pts, pts[1:]):
                    qa, qc = G(a.x, a.z, a.y), G(c.x, c.z, c.y)
                    plain.face([qa, qc, (qc[0], qc[1], qc[2] + 0.22), (qa[0], qa[1], qa[2] + 0.22)], (0.10, 0.10, 0.10))
        last = p
    # A water tower on the edge of town.
    x, z = 300, -160
    y = height(x, z)
    plain.turned(x, z, y, [(1.6, 0), (1.3, 17), (5.2, 21), (5.4, 26), (4.6, 27.5), (0, 29)], (0.60, 0.53, 0.43), 16)
    print(f"horizon: {count} houses, {palms} palms")
    town.emit(H.paint_material("Town", 0.9))
    plain.emit(H.paint_material("Plain", 0.9))
    green.emit(H.paint_material("Green", 0.85))
    smoke(-560, -760, 22, 170, 225, 190, 1, (0.045, 0.04, 0.038))
    smoke(880, -640, 18, 170, 255, 180, 2, (0.05, 0.044, 0.04))
    smoke(700, 1500, 30, 260, 390, 330, 3, (0.07, 0.06, 0.052))
