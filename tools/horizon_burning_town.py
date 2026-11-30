"""The burning town beyond Warehouse's fences, for tools/build_horizon.py.

    blender -b --factory-startup --python tools/build_horizon.py -- --map warehouse

Warehouse Zombies is a box plant on the edge of a town the night the town
burned. This models what stands past the map's own ground (about 110 m out),
seen from eye height at the plant's middle:

- dark rolling ground with hedges, field trees and wooden utility poles
  carrying sagging wires;
- an edge-of-town belt of houses (gable roofs, chimneys) 180 to 600 m out;
- the town 0.6 to 1.8 km out: brick and render blocks of two to six storeys,
  a church spire, a water tower, a factory with saw-tooth sheds and three
  stacks, gas holders, a radio mast;
- the city 2 to 3.2 km out on rising ground: towers of ten to thirty storeys;
- fires: whole houses and blocks burning, windows lit from inside, flames on
  roofs, each with a warm light on its neighbours and a column of smoke
  leaning with the wind, lit from below; most of them where the night sky's
  fire glow is strongest (shaders/night_sky.gdshader `sector`), so the
  strip and the sky agree.

It renders at night: a dim, smoke-veiled moon and the fires' own light.
Besides the strip and its depth, `pack` writes the fires' emission on its
own (warehouse_horizon_glow.png), which the sky adds at its own strength so
the flames bloom and flicker. Coordinates are worked out in the map's frame
(Godot: x east, z south) and turned into Blender's (`G`), with +z (south) at
the strip's middle column, so the sky's `sky_turn` is 0.
"""

from __future__ import annotations

import math
import random

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, noise

EYE = 1.7
CLEAR = 110.0
SEED = 20261129


def G(x: float, z: float, y: float = 0.0) -> Vector:
    """A point in the map's frame (relative to CENTRE) in Blender's frame,
    where the camera looks along +y toward the map's +z."""
    return Vector((-x, z, y))


def sector(az: float) -> float:
    """The night sky's fire glow by azimuth (Godot atan(x, z)); keep in step
    with shaders/night_sky.gdshader."""
    s = 0.55 + 0.35 * math.sin(az * 2.0 + 0.9) + 0.25 * math.cos(az * 3.0 - 1.4) + 0.2 * math.sin(az * 5.0 + 2.3)
    return min(max(s, 0.25), 1.25)


def ground_h(x: float, z: float) -> float:
    d = math.hypot(x, z)
    rise = max(0.0, d - 1800.0) * 0.035  # the city's rising ground
    return (noise.noise(Vector((x / 900.0, z / 900.0, 0.3))) * 14.0 + noise.noise(Vector((x / 260.0, z / 260.0, 1.7))) * 4.0) \
        * min(1.0, max(0.0, (d - CLEAR) / 300.0)) + rise


# --- mesh batches -----------------------------------------------------------


class Batch:
    """Faces gathered per material, built as one object each at the end."""

    def __init__(self):
        self.parts: dict[str, list] = {}

    def add(self, mat: str, verts, faces, color=(1.0, 1.0, 1.0)):
        vs, fs, cs = self.parts.setdefault(mat, ([], [], []))
        base = len(vs)
        vs.extend(verts)
        fs.extend([tuple(base + i for i in f) for f in faces])
        cs.extend([color] * len(faces))

    def box(self, mat, centre: Vector, size, yaw=0.0, color=(1, 1, 1)):
        cx, cy, cz = centre
        sx, sy, sz = (s / 2 for s in size)
        c, s = math.cos(yaw), math.sin(yaw)
        vs = []
        for dz in (-sz, sz):
            for dx, dy in ((-sx, -sy), (sx, -sy), (sx, sy), (-sx, sy)):
                vs.append((cx + dx * c - dy * s, cy + dx * s + dy * c, cz + dz))
        self.add(mat, vs, [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], color)

    def gable(self, mat, centre: Vector, w, d, h, yaw, color=(1, 1, 1)):
        """A pitched roof: ridge along the local x."""
        cx, cy, cz = centre
        c, s = math.cos(yaw), math.sin(yaw)

        def p(x, y, z):
            return (cx + x * c - y * s, cy + x * s + y * c, cz + z)

        vs = [p(-w / 2, -d / 2, 0), p(w / 2, -d / 2, 0), p(w / 2, d / 2, 0), p(-w / 2, d / 2, 0),
              p(-w / 2, 0, h), p(w / 2, 0, h)]
        self.add(mat, vs, [(0, 1, 5, 4), (2, 3, 4, 5), (3, 0, 4), (1, 2, 5)], color)

    def cylinder(self, mat, base: Vector, r0, r1, h, sides=10, color=(1, 1, 1)):
        vs = []
        for z, r in ((0, r0), (h, r1)):
            for k in range(sides):
                a = 2 * math.pi * k / sides
                vs.append((base.x + math.cos(a) * r, base.y + math.sin(a) * r, base.z + z))
        fs = [(k, (k + 1) % sides, sides + (k + 1) % sides, sides + k) for k in range(sides)]
        fs.append(tuple(range(2 * sides - 1, sides - 1, -1)))
        self.add(mat, vs, fs, color)

    def blob(self, mat, centre: Vector, r, squash=0.8, rng=None, color=(1, 1, 1)):
        """A lumpy crown: an icosphere pushed in and out by noise."""
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
        seed = rng.random() * 100 if rng else 0.0
        vs = []
        for v in bm.verts:
            k = 1.0 + 0.28 * noise.noise(v.co * 1.7 + Vector((seed, 0, 0)))
            vs.append((centre.x + v.co.x * r * k, centre.y + v.co.y * r * k, centre.z + v.co.z * r * squash * k))
        fs = [tuple(v.index for v in f.verts) for f in bm.faces]
        bm.free()
        self.add(mat, vs, fs, color)

    def build(self, materials: dict):
        for name, (vs, fs, cs) in self.parts.items():
            mesh = bpy.data.meshes.new(name)
            mesh.from_pydata(vs, [], fs)
            attr = mesh.color_attributes.new("tint", "FLOAT_COLOR", "CORNER")
            loop_cols = []
            for poly, col in zip(mesh.polygons, cs):
                loop_cols.extend([(*col, 1.0)] * poly.loop_total)
            attr.data.foreach_set("color", np.array(loop_cols, dtype=np.float32).ravel())
            mesh.validate()
            obj = bpy.data.objects.new(name, mesh)
            obj.data.materials.append(materials[name])
            bpy.context.scene.collection.objects.link(obj)


# --- materials --------------------------------------------------------------


def surface(name, rgb, rough=0.9, emit=None, strength=0.0, tinted=True):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = rough
    if tinted:
        attr = nt.nodes.new("ShaderNodeAttribute")
        attr.attribute_name = "tint"
        mul = nt.nodes.new("ShaderNodeMix")
        mul.data_type = "RGBA"
        mul.blend_type = "MULTIPLY"
        mul.inputs["Factor"].default_value = 1.0
        mul.inputs["A"].default_value = (*rgb, 1)
        nt.links.new(attr.outputs["Color"], mul.inputs["B"])
        nt.links.new(mul.outputs["Result"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = (*rgb, 1)
    if emit:
        bsdf.inputs["Emission Color"].default_value = (*emit, 1)
        bsdf.inputs["Emission Strength"].default_value = strength
        if tinted:
            # The tint's red channel scales how hard each face burns.
            sep = nt.nodes.new("ShaderNodeSeparateColor")
            attr2 = nt.nodes.new("ShaderNodeAttribute")
            attr2.attribute_name = "tint"
            nt.links.new(attr2.outputs["Color"], sep.inputs[0])
            mul2 = nt.nodes.new("ShaderNodeMath")
            mul2.operation = "MULTIPLY"
            mul2.inputs[1].default_value = strength
            nt.links.new(sep.outputs["Red"], mul2.inputs[0])
            nt.links.new(mul2.outputs[0], bsdf.inputs["Emission Strength"])
    return m


def flame_material():
    m = bpy.data.materials.new("flame")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    attr = nt.nodes.new("ShaderNodeAttribute")
    attr.attribute_name = "tint"
    nt.links.new(attr.outputs["Color"], em.inputs["Color"])
    em.inputs["Strength"].default_value = 14.0
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    return m


def smoke_material():
    """Smoke: dense at the column's foot and thinning up it, ragged by noise,
    warm with the fire's glow low down."""
    m = bpy.data.materials.new("smoke")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (0.07, 0.065, 0.062, 1)
    vol.inputs["Anisotropy"].default_value = 0.35
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 0.045
    nz.inputs["Detail"].default_value = 6.0
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    nmap = nt.nodes.new("ShaderNodeMapRange")
    nmap.inputs["From Min"].default_value = 0.35
    nmap.inputs["From Max"].default_value = 0.65
    nt.links.new(nz.outputs["Fac"], nmap.inputs["Value"])
    # Radial falloff from the column's axis (generated coords 0..1).
    rad = nt.nodes.new("ShaderNodeVectorMath")
    rad.operation = "DISTANCE"
    rad.inputs[1].default_value = (0.5, 0.5, 0.0)
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    nt.links.new(sep.outputs["X"], comb.inputs["X"])
    nt.links.new(sep.outputs["Y"], comb.inputs["Y"])
    nt.links.new(comb.outputs[0], rad.inputs[0])
    # The cone's own radius at this height, in generated units (it widens
    # from a third of its top's width): fade to nothing at its skin.
    rz = nt.nodes.new("ShaderNodeMapRange")
    rz.inputs["From Min"].default_value = 0.0
    rz.inputs["From Max"].default_value = 1.0
    rz.inputs["To Min"].default_value = 0.5 / 3.0
    rz.inputs["To Max"].default_value = 0.5
    nt.links.new(sep.outputs["Z"], rz.inputs["Value"])
    ratio = nt.nodes.new("ShaderNodeMath")
    ratio.operation = "DIVIDE"
    nt.links.new(rad.outputs["Value"], ratio.inputs[0])
    nt.links.new(rz.outputs["Result"], ratio.inputs[1])
    edge = nt.nodes.new("ShaderNodeMapRange")
    edge.interpolation_type = "SMOOTHSTEP"
    edge.inputs["From Min"].default_value = 1.0
    edge.inputs["From Max"].default_value = 0.25
    nt.links.new(ratio.outputs[0], edge.inputs["Value"])
    up = nt.nodes.new("ShaderNodeMapRange")
    up.inputs["From Min"].default_value = 1.0
    up.inputs["From Max"].default_value = 0.0
    up.inputs["To Min"].default_value = 0.0
    up.inputs["To Max"].default_value = 1.0
    nt.links.new(sep.outputs["Z"], up.inputs["Value"])
    d1 = nt.nodes.new("ShaderNodeMath")
    d1.operation = "MULTIPLY"
    nt.links.new(nmap.outputs[0], d1.inputs[0])
    nt.links.new(edge.outputs[0], d1.inputs[1])
    d2 = nt.nodes.new("ShaderNodeMath")
    d2.operation = "MULTIPLY"
    nt.links.new(d1.outputs[0], d2.inputs[0])
    nt.links.new(up.outputs[0], d2.inputs[1])
    dens = nt.nodes.new("ShaderNodeMath")
    dens.operation = "MULTIPLY"
    dens.inputs[1].default_value = 0.08
    nt.links.new(d2.outputs[0], dens.inputs[0])
    nt.links.new(dens.outputs[0], vol.inputs["Density"])
    # The column's foot glows with the fire under it.
    foot = nt.nodes.new("ShaderNodeMath")
    foot.operation = "POWER"
    foot.inputs[1].default_value = 6.0
    nt.links.new(up.outputs[0], foot.inputs[0])
    shaped = nt.nodes.new("ShaderNodeMath")
    shaped.operation = "MULTIPLY"
    nt.links.new(foot.outputs[0], shaped.inputs[0])
    nt.links.new(d1.outputs[0], shaped.inputs[1])  # the same ragged, soft-edged shape
    glow = nt.nodes.new("ShaderNodeMath")
    glow.operation = "MULTIPLY"
    glow.inputs[1].default_value = 0.015
    nt.links.new(shaped.outputs[0], glow.inputs[0])
    nt.links.new(glow.outputs[0], vol.inputs["Emission Strength"])
    vol.inputs["Emission Color"].default_value = (1.0, 0.32, 0.07, 1)
    nt.links.new(vol.outputs[0], out.inputs["Volume"])
    return m


# --- the land -----------------------------------------------------------------


def ground(far: float):
    bm = bmesh.new()
    rings, segs = 70, 240
    radii = [CLEAR * (far * 1.05 / CLEAR) ** (i / (rings - 1)) for i in range(rings)]
    grid = []
    for r in radii:
        row = []
        for k in range(segs):
            a = 2 * math.pi * k / segs
            x, z = math.sin(a) * r, math.cos(a) * r
            row.append(bm.verts.new(G(x, z, ground_h(x, z))))
        grid.append(row)
    for i in range(rings - 1):
        for k in range(segs):
            bm.faces.new((grid[i][k], grid[i][(k + 1) % segs], grid[i + 1][(k + 1) % segs], grid[i + 1][k]))
    mesh = bpy.data.meshes.new("ground")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("ground", mesh)
    obj.data.materials.append(surface("ground", (0.035, 0.03, 0.024), 1.0, tinted=False))
    bpy.context.scene.collection.objects.link(obj)


def place(rng: random.Random, r0: float, r1: float, fire_bias: float):
    """A random spot in a ring, with more of them toward the fire sectors."""
    while True:
        az = rng.uniform(-math.pi, math.pi)
        if rng.random() < (sector(az) / 1.25) ** fire_bias:
            r = r0 + (r1 - r0) * rng.random() ** 0.8
            return math.sin(az) * r, math.cos(az) * r, az


def build(far: float, preview: bool):
    rng = random.Random(SEED)
    b = Batch()
    fires: list[tuple[Vector, float, float]] = []  # position, size, light power

    walls = [(0.32, 0.18, 0.12), (0.42, 0.36, 0.3), (0.3, 0.28, 0.26), (0.5, 0.45, 0.36), (0.22, 0.2, 0.19)]

    def burn(x, z, y, size, power):
        fires.append((G(x, z, y), size, power))

    # Hedges, field trees and utility poles near the fences.
    for _ in range(260):
        x, z, _az = place(rng, 140, 520, 0.0)
        y = ground_h(x, z)
        if rng.random() < 0.5:
            h = rng.uniform(6, 14)
            b.cylinder("trunk", G(x, z, y), 0.3, 0.2, h * 0.5, 6)
            for _k in range(3):
                b.blob("tree", G(x + rng.uniform(-2, 2), z + rng.uniform(-2, 2), y + h * rng.uniform(0.6, 0.85)),
                       h * rng.uniform(0.25, 0.35), 0.8, rng)
        else:
            yaw = rng.uniform(0, math.pi)
            b.box("tree", G(x, z, y + 1.0), (rng.uniform(15, 40), 2.2, 2.0), yaw)
    for line in range(3):
        a0 = rng.uniform(-math.pi, math.pi)
        r = rng.uniform(170, 300)
        prev = None
        for k in range(28):
            a = a0 + k * 45.0 / r
            x, z = math.sin(a) * r, math.cos(a) * r
            y = ground_h(x, z)
            b.box("pole", G(x, z, y + 5.0), (0.28, 0.28, 10.0))
            b.box("pole", G(x, z, y + 9.4), (2.4, 0.18, 0.18), a)
            top = G(x, z, y + 9.5)
            if prev is not None:
                for off in (-1.0, 0.0, 1.0):
                    o = Vector((math.cos(a) * off, math.sin(a) * off, 0))
                    pts = [prev + o + (top - prev) * t - Vector((0, 0, 1.4 * 4 * t * (1 - t))) for t in (i / 6 for i in range(7))]
                    for p0, p1 in zip(pts, pts[1:]):
                        mid = (p0 + p1) / 2
                        d = p1 - p0
                        b.box("wire", mid, (0.05, d.length, 0.05), math.atan2(-d.x, d.y))
            prev = top

    # The industrial estate round the plant: sheds, silos and stacks close in,
    # a quarter of them burning hard (the big glows and columns nearest).
    for _ in range(70 if not preview else 30):
        x, z, az = place(rng, 150, 430, 1.4)
        y = ground_h(x, z)
        L, D, H = rng.uniform(25, 60), rng.uniform(15, 30), rng.uniform(9, 20)
        yaw = rng.uniform(0, math.pi)
        tint = walls[rng.choice((1, 2, 4))]
        c, sn = math.cos(yaw), math.sin(yaw)

        def at(u, v, h):
            """A point on the shed: u along its length, v across, h up."""
            return G(x, z, y) + Vector((u * c - v * sn, u * sn + v * c, h))

        style = rng.random()
        if style < 0.3:
            # Gutted by fire: the walls burned down unevenly and the roof gone
            # to its bare frames, a few fallen, a skeleton against the glow.
            for k in range(4):
                seg = L / 4
                hk = H * rng.uniform(0.45, 0.9)
                b.box("wall", at(-L / 2 + seg * (k + 0.5), 0, hk / 2), (seg + 0.1, D, hk), yaw, tint)
            bays = max(3, int(L / 6))
            for i in range(bays + 1):
                u = -L / 2 + i * L / bays
                if rng.random() < 0.2:
                    continue
                for side in (-1, 1):
                    b.box("pole", at(u, side * D / 2, H / 2), (0.45, 0.45, H), yaw)
                if rng.random() < 0.25:
                    # A frame that came down, lying across at a slant.
                    b.box("pole", at(u, 0, H * 0.55), (0.4, D * 0.9, 0.5), yaw + rng.uniform(-0.2, 0.2))
                else:
                    pitch = D * 0.12
                    for side in (-1, 1):
                        mid = at(u, side * D / 4, H + pitch / 2)
                        b.box("pole", mid, (0.4, math.hypot(D / 2, pitch), 0.45), yaw)
            # Most have burned down to embers; a few still burn low inside.
            if rng.random() < 0.35:
                burn(x + rng.uniform(-L / 4, L / 4), z, y + 1.0, min(L, 30.0) * 0.3, 1.2e4)
        else:
            b.box("wall", G(x, z, y + H / 2), (L, D, H), yaw, tint)
            if style < 0.55:
                # A north-light (sawtooth) roof: a row of ridges across it.
                teeth = max(3, int(L / 7))
                for i in range(teeth):
                    u = -L / 2 + (i + 0.5) * L / teeth
                    b.gable("roof", at(u, 0, H), D + 0.5, L / teeth + 0.1, rng.uniform(2.2, 3.2), yaw + math.pi / 2)
            elif style < 0.75:
                b.gable("roof", G(x, z, y + H), L + 0.5, D + 0.5, D * 0.18, yaw)
            else:
                b.box("roof", G(x, z, y + H + 0.3), (L + 0.4, D + 0.4, 0.6), yaw)
                # Plant on the flat roof: units, ducts, a vent stack.
                for _k in range(rng.randint(2, 5)):
                    pw, pd, ph = rng.uniform(2, 5), rng.uniform(2, 4), rng.uniform(1.2, 3.0)
                    b.box("wall", at(rng.uniform(-L / 2.5, L / 2.5), rng.uniform(-D / 3, D / 3), H + 0.6 + ph / 2),
                          (pw, pd, ph), yaw, walls[2])
                b.cylinder("wall", at(rng.uniform(-L / 3, L / 3), rng.uniform(-D / 4, D / 4), H), 0.6, 0.5,
                           rng.uniform(4, 9), 8, walls[4])
        if rng.random() < 0.35:
            b.cylinder("wall", G(x + rng.uniform(-L / 3, L / 3), z + D, y), 3.5, 3.5, H * rng.uniform(1.3, 2.0), 12, walls[2])
        if rng.random() < 0.15:
            b.box("pole", G(x, z + D * 0.4, y + H * 2.2), (1.2, 1.2, H * 4.4))
        if rng.random() < 0.28 * sector(az):
            burn(x, z, y + H, min(L, 30.0), 3e4)

    # Tall things near the plant: a grain elevator, pylons with their lines,
    # a lattice phone mast, so the skyline has height close in.
    for k in range(3):
        x, z, az = place(rng, 260, 480, 1.0)
        y = ground_h(x, z)
        for i in range(4):
            b.cylinder("wall", G(x + i * 7.5, z, y), 3.6, 3.6, 34 + rng.uniform(-2, 4), 14, walls[2])
        b.box("wall", G(x + 11, z - 5, y + 42), (34, 6, 10), 0.0, walls[1])
        b.box("wall", G(x + 30, z - 5, y + 24), (6, 6, 48), 0.0, walls[1])
        if k == 0:
            burn(x + 11, z - 5, y + 44, 22, 4e4)
    a0 = rng.uniform(-math.pi, math.pi)
    for k in range(9):
        a = a0 + k * 0.32
        x, z = math.sin(a) * 300, math.cos(a) * 300
        y = ground_h(x, z)
        for sx in (-3.0, 3.0):
            for sz in (-3.0, 3.0):
                b.box("pole", G(x + sx * 0.5, z + sz * 0.5, y + 14), (0.5, 0.5, 28))
        b.box("pole", G(x, z, y + 26), (14, 0.5, 0.6), a)
        b.box("pole", G(x, z, y + 21), (11, 0.5, 0.6), a)
        b.cylinder("pole", G(x, z, y + 28), 2.2, 0.1, 6, 4)
    x, z, _az = place(rng, 220, 400, 0.0)
    y = ground_h(x, z)
    b.cylinder("pole", G(x, z, y), 1.6, 0.4, 45, 4)

    # The edge of town: houses.
    for _ in range(420 if not preview else 120):
        x, z, az = place(rng, 180, 650, 1.0)
        y = ground_h(x, z)
        w, d = rng.uniform(8, 13), rng.uniform(7, 10)
        h = rng.choice((3.0, 5.6, 5.8))
        yaw = rng.uniform(0, math.pi)
        tint = walls[rng.randrange(len(walls))]
        b.box("wall", G(x, z, y + h / 2), (w, d, h), yaw, tint)
        b.gable("roof", G(x, z, y + h), w + 0.6, d + 0.8, rng.uniform(2.5, 3.8), yaw, (rng.uniform(0.5, 1.0),) * 3)
        b.box("wall", G(x + rng.uniform(-2, 2), z, y + h + 3.0), (0.7, 0.7, 2.2), yaw, (0.3, 0.2, 0.15))
        if rng.random() < 0.2 * sector(az):
            burn(x, z, y + h, max(w, d), 1.8e4)
            # Windows lit from inside.
            c, sn = math.cos(yaw), math.sin(yaw)
            for _k in range(rng.randint(2, 5)):
                u = rng.uniform(-w / 2 + 1.0, w / 2 - 1.0)
                b.box("window", G(x - u * c, z + u * sn, y + 1.4 + rng.randrange(2) * 2.7) if h > 4 else
                      G(x - u * c, z + u * sn, y + 1.4), (1.1, d + 0.05, 1.2), yaw, (rng.uniform(0.4, 1.0), 0, 0))

    # The town: blocks, landmarks.
    for _ in range(300 if not preview else 90):
        x, z, az = place(rng, 650, 1850, 1.2)
        y = ground_h(x, z)
        floors = rng.randint(2, 6)
        h = floors * 3.2
        w, d = rng.uniform(14, 40), rng.uniform(12, 22)
        yaw = rng.uniform(0, math.pi)
        tint = walls[rng.randrange(len(walls))]
        b.box("wall", G(x, z, y + h / 2), (w, d, h), yaw, tint)
        b.box("roof", G(x, z, y + h + 0.4), (w + 0.4, d + 0.4, 0.8), yaw)
        if rng.random() < 0.3 * sector(az):
            burn(x, z, y + h, w, 6e4)
            for f in range(floors):
                if rng.random() < 0.45:
                    b.box("window", G(x + rng.uniform(-w / 4, w / 4), z, y + 1.6 + f * 3.2), (w * rng.uniform(0.1, 0.4), d + 0.1, 1.2), yaw,
                          (rng.uniform(0.3, 1.0), 0, 0))

    def landmark_spot(r):
        az = rng.uniform(-math.pi, math.pi)
        return math.sin(az) * r, math.cos(az) * r

    x, z = landmark_spot(900)
    y = ground_h(x, z)
    b.box("wall", G(x, z, y + 8), (12, 26, 16), 0.3, walls[0])
    b.gable("roof", G(x, z, y + 16), 13, 27, 7, 0.3 + math.pi / 2)
    b.box("wall", G(x, z, y + 15), (6, 6, 30), 0.3, walls[0])
    b.cylinder("roof", G(x, z, y + 30), 4.0, 0.2, 18, 4)
    x, z = landmark_spot(1200)
    y = ground_h(x, z)
    for k in range(4):
        a = k * math.pi / 2
        b.box("pole", G(x + math.cos(a) * 5, z + math.sin(a) * 5, y + 14), (0.8, 0.8, 28))
    b.cylinder("roof", G(x, z, y + 28), 9, 9, 9, 16)
    b.cylinder("roof", G(x, z, y + 37), 9, 0.5, 3, 16)
    x, z = landmark_spot(1500)
    y = ground_h(x, z)
    for k in range(5):
        b.box("wall", G(x + k * 18, z, y + 7), (16, 60, 14), 0.0, walls[2])
        b.gable("roof", G(x + k * 18, z, y + 14), 60, 16, 4, math.pi / 2)
    for k in range(3):
        b.cylinder("wall", G(x + 20 + k * 22, z + 40, y), 3.2, 2.2, 65 + k * 8, 12, walls[0])
    burn(x + 36, z, y + 14, 60, 2.5e5)
    for k in range(2):
        b.cylinder("wall", G(x - 60 - k * 55, z + 30, y), 24, 24, 30, 24, walls[2])
    x, z = landmark_spot(1700)
    y = ground_h(x, z)
    b.box("pole", G(x, z, y + 60), (1.5, 1.5, 120))

    # The city on its ridge.
    for _ in range(140 if not preview else 50):
        x, z, az = place(rng, 2000, 3200, 1.6)
        y = ground_h(x, z)
        floors = rng.randint(8, 32)
        h = floors * 3.4
        w = rng.uniform(22, 45)
        yaw = rng.uniform(0, math.pi)
        b.box("wall", G(x, z, y + h / 2), (w, rng.uniform(20, 40), h), yaw, walls[rng.randrange(len(walls))])
        if rng.random() < 0.3 * sector(az):
            burn(x, z, y + h * rng.uniform(0.4, 1.0), w, 3e5)
            for f in range(0, floors, 2):
                if rng.random() < 0.4:
                    b.box("window", G(x, z, y + 2 + f * 3.4), (w * 0.8, w + 0.2, 1.5), yaw, (rng.uniform(0.3, 1.0), 0, 0))

    mats = {
        "ground": None,
        "trunk": surface("trunk", (0.03, 0.025, 0.02)),
        "tree": surface("tree", (0.02, 0.022, 0.016)),
        "pole": surface("pole", (0.05, 0.045, 0.04)),
        "wire": surface("wire", (0.02, 0.02, 0.02)),
        "wall": surface("wall", (1.0, 1.0, 1.0), 0.9),
        "roof": surface("roof", (0.06, 0.055, 0.055), 0.8),
        "window": surface("window", (0.1, 0.03, 0.01), 0.6, emit=(1.0, 0.3, 0.05), strength=5.0),
    }
    ground(far)
    b.build(mats)
    flames(fires, rng)
    print(f"horizon: {len(fires)} fires")


def flames(fires, rng):
    """Flames, a warm light and a leaning smoke column for each fire."""
    fb = Batch()
    smoke = smoke_material()
    wind = Vector((0.35, 0.12, 0.0))
    for pos, size, power in fires:
        n = max(4, int(size / 3))
        for _k in range(n):
            off = Vector((rng.uniform(-size / 2, size / 2), rng.uniform(-size / 3, size / 3), 0))
            r = size * rng.uniform(0.07, 0.16)
            heat = rng.uniform(0.5, 1.0)
            # A ragged tongue: a lumpy blob stretched upward, hottest low.
            fb.blob("flame", pos + off + Vector((0, 0, r * 1.2)), r, rng.uniform(1.8, 3.2), rng,
                    (1.0 * heat, 0.22 * heat * heat, 0.025 * heat))
        light = bpy.data.lights.new("fire", "POINT")
        light.energy = power
        light.color = (1.0, 0.42, 0.12)
        light.shadow_soft_size = size * 0.3
        lo = bpy.data.objects.new("fire", light)
        lo.location = pos + Vector((0, 0, size * 0.3))
        bpy.context.scene.collection.objects.link(lo)
        # Smoke: a tall cone leaning downwind.
        tall = size * rng.uniform(5.0, 9.0)
        base = pos + Vector((0, 0, size * 0.45))  # above the flames
        # Widening as it climbs: a cone from just above the flames.
        bpy.ops.mesh.primitive_cone_add(vertices=16, radius1=size * 0.6, radius2=size * 1.8, depth=tall,
                                        location=base + Vector((0, 0, tall / 2)))
        col = bpy.context.active_object
        col.name = "smoke"
        bpy.context.view_layer.update()
        col.data.materials.append(smoke)
        mat = Matrix.Translation(base) @ Matrix(((1, 0, wind.x), (0, 1, wind.y), (0, 0, 1))).to_4x4() @ Matrix.Translation(-base)
        col.matrix_world = mat @ col.matrix_world
    fb.build({"flame": flame_material()})


def lighting():
    scene = bpy.context.scene
    world = bpy.data.worlds.new("Night")
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.02, 0.012, 0.01, 1.0)
    bg.inputs["Strength"].default_value = 0.4
    scene.world = world
    moon = bpy.data.lights.new("Moon", "SUN")
    moon.energy = 0.03
    moon.color = (0.75, 0.8, 1.0)
    obj = bpy.data.objects.new("Moon", moon)
    obj.rotation_euler = (math.radians(55), 0.0, math.radians(140))
    scene.collection.objects.link(obj)
