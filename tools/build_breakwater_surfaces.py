"""Model Breakwater's walls in Blender and bake them to tiling texture sets.
Runs inside Blender (4.2+):

    blender -b --python tools/build_breakwater_surfaces.py [-- block cladding ...]

Each set is a high-poly model of one repeat of a real wall, with its
neighbours modelled round it so the bake's occlusion and edges join up:

- block: painted concrete blockwork, 390 x 190 mm blocks in running bond with
  tooled 10 mm joints, each block laid a hair out of true, corners chipped;
- cladding: trapezoidal steel sheet (32 mm ribs at 200 mm), lapped every metre
  and every 2.4 m up, with hex-headed screws on rubber washers;
- precast: formed concrete, 1.2 x 2.4 m shutters with tie holes and fins;
- cast: float-finished concrete for kerbs, plinths, and copings;
- plate: a ship's welded side, dished between its frames.

The model is baked onto a flat card (selected to active, Cycles) as an OpenGL
normal map, ambient occlusion, roughness, and colour. Wear comes from the
model: dirt gathers where occlusion and convexity say it would, chips show
the block under the paint. Colours stay pale and even, because a soldier has
to stand out against them (docs/map-design.md): a look's tint paints the set.

Writes godot/assets/textures/bw_<name>/{albedo,normal,orm}.jpg in the same
layout as tools/build_textures.py: brightness normalised to 0.78, occlusion,
roughness, and metalness in one map. No outside assets: every map is modelled
here. Then let Godot import them and run
`uv run tools/build_textures.py --fix-imports` for VRAM compression.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import bpy
import numpy as np

REPO = Path(__file__).resolve().parent.parent
TEXTURES = REPO / "godot/assets/textures"
SIZE = 1024  # pixels a side, as the scanned sets
SUPER = 2  # baked at twice that and averaged down
MEAN = 0.78  # sRGB brightness a grey set is normalised to


# --- Periodic noise ---------------------------------------------------------------------
class Noise:
    """Noise that repeats every tile: a random spectrum on an N x N grid,
    sampled anywhere. `scale` is the feature size in metres."""

    def __init__(self, tile, seed, scale, n=1024, slope=1.6):
        rng = np.random.default_rng(seed)
        f = np.fft.fftfreq(n, 1.0 / n)
        r = np.hypot(*np.meshgrid(f, f))
        peak = tile / scale
        amp = np.where(r > 0, np.exp(-((r / peak) ** 2) / 2) * (r / peak) ** 0.5, 0.0) / (1 + (r / peak) ** slope)
        field = np.fft.ifft2(np.fft.fft2(rng.standard_normal((n, n))) * amp).real
        self.field = (field - field.mean()) / field.std()
        self.tile, self.n = tile, n

    def __call__(self, x, y):
        u, v = np.mod(x / self.tile, 1.0) * self.n, np.mod(y / self.tile, 1.0) * self.n
        i, j = np.floor(u).astype(int) % self.n, np.floor(v).astype(int) % self.n
        a, b = u - np.floor(u), v - np.floor(v)
        i1, j1 = (i + 1) % self.n, (j + 1) % self.n
        f = self.field
        return (f[j, i] * (1 - a) + f[j, i1] * a) * (1 - b) + (f[j1, i] * (1 - a) + f[j1, i1] * a) * b


def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


# --- Meshes -------------------------------------------------------------------------------
def mesh_object(name, verts, faces, attrs, material):
    mesh = bpy.data.meshes.new(name)
    mesh.vertices.add(len(verts))
    mesh.vertices.foreach_set("co", np.asarray(verts, dtype=np.float32).ravel())
    faces = np.asarray(faces, dtype=np.int32)
    mesh.loops.add(faces.size)
    mesh.loops.foreach_set("vertex_index", faces.ravel())
    mesh.polygons.add(len(faces))
    mesh.polygons.foreach_set("loop_start", np.arange(0, faces.size, 4, dtype=np.int32))
    mesh.polygons.foreach_set("loop_total", np.full(len(faces), 4, dtype=np.int32))
    mesh.polygons.foreach_set("use_smooth", np.ones(len(faces), dtype=bool))
    mesh.update(calc_edges=True)
    for key, values in attrs.items():
        attr = mesh.attributes.new(key, "FLOAT", "POINT")
        attr.data.foreach_set("value", np.asarray(values, dtype=np.float32))
    mesh.materials.append(material)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def sheet(x, y):
    """Grid coordinates and quads for a surface over sorted `x` and `y`."""
    gx, gy = np.meshgrid(x, y)
    nx, ny = len(x), len(y)
    k = np.arange((ny - 1) * nx).reshape(ny - 1, nx)[:, :-1].ravel()
    return gx.ravel(), gy.ravel(), np.stack([k, k + 1, k + nx + 1, k + nx], axis=1)


class Pile:
    """Collects surfaces into one mesh with per-vertex `paint` (coat of paint
    left, 1 whole), `tone` (brightness of this piece), and `stain`."""

    def __init__(self):
        self.verts, self.faces, self.count = [], [], 0
        self.attrs = {"paint": [], "tone": [], "stain": []}

    def add(self, x, y, z, faces, paint=1.0, tone=1.0, stain=0.0):
        self.verts.append(np.stack([x, y, z], axis=1))
        self.faces.append(faces + self.count)
        self.count += len(x)
        for key, value in (("paint", paint), ("tone", tone), ("stain", stain)):
            self.attrs[key].append(np.broadcast_to(np.asarray(value, dtype=float), x.shape))

    def finish(self, name, material):
        return mesh_object(name, np.concatenate(self.verts), np.concatenate(self.faces),
                           {k: np.concatenate(v) for k, v in self.attrs.items()}, material)


# --- The walls -------------------------------------------------------------------------------
def block(pile):
    """2.4 m of painted blockwork: 6 blocks by 12 courses."""
    tile, bw, bh, joint = 2.4, 0.4, 0.2, 0.010
    pores, grain, wave = Noise(tile, 1, 0.012), Noise(tile, 2, 0.004), Noise(tile, 3, 0.09)
    ragged = Noise(tile, 4, 0.02)
    rng = np.random.default_rng(11)
    shift = rng.uniform(-1, 1, (12, 6, 6))
    chips = {}
    for _ in range(26):
        chips.setdefault((rng.integers(12), rng.integers(6)), []).append(
            (rng.choice([-1, 1]), rng.choice([-1, 1]), rng.uniform(0.006, 0.026)))
    for row in range(-1, 13):
        for col in range(-2, 8):
            s = shift[row % 12, col % 6]
            cx = col * bw + (bw / 2 if row % 2 else 0.0) + bw / 2 + s[0] * 0.0012
            cy = row * bh + bh / 2 + s[1] * 0.0008
            hx, hy = (bw - joint) / 2, (bh - joint) / 2
            x, y, faces = sheet(cx + np.linspace(-hx, hx, 150), cy + np.linspace(-hy, hy, 76))
            # Distance in from the block's edge, its arris rounded over 5 mm.
            dx, dy = hx - np.abs(x - cx), hy - np.abs(y - cy)
            r = 0.005
            edge = np.minimum(dx, dy)
            round_x, round_y = np.clip(r - dx, 0, r), np.clip(r - dy, 0, r)
            fall = r - np.sqrt(np.clip(r * r - round_x ** 2 - round_y ** 2, 0, None))
            z = -fall + s[2] * 0.0011 + (x - cx) * s[3] * 0.004 + (y - cy) * s[4] * 0.006
            z += 0.00022 * wave(x, y) + 0.00016 * pores(x, y) + 0.0001 * grain(x, y)
            z -= 0.0011 * smooth(1.5, 2.6, pores(x, y))
            paint = np.ones_like(x)
            for qx, qy, size in chips.get((row % 12, col % 6), []):
                d = np.hypot(x - cx - qx * hx, y - cy - qy * hy) + 0.004 * ragged(x, y)
                cut = smooth(size, size * 0.45, d)
                z -= cut * size * 0.38
                paint = np.minimum(paint, 1 - smooth(0.15, 0.4, cut))
            pile.add(x, y, np.where(edge <= 1e-9, z - 0.009, z), faces, paint, 1.0 + 0.035 * s[5])
    # The mortar behind: struck back 4 mm, its bed a touch hollow, painted over.
    a = np.arange(-0.3, tile + 0.3, 0.003)
    x, y, faces = sheet(a, a)
    pile.add(x, y, -0.0048 + 0.0005 * ragged(x, y) + 0.00025 * pores(x, y), faces, 1.0, 0.97, 0.35)
    return tile, {"rough": (0.62, 0.86), "bare": (0.44, 0.43, 0.41), "dirt": 0.34, "edge": 0.05}


def rib_profile(x):
    """Trapezoidal sheet: flat pans, 32 mm ribs at 200 mm, pressed corners."""
    d = np.abs(np.mod(x, 0.2) - 0.1)  # 0 at a rib's middle
    t = np.clip((0.052 - d) / 0.032, 0.0, 1.0)
    k = 0.16  # the corners' rounding, as a share of the slope
    ease = np.where(t < k, t * t / (2 * k), np.where(t > 1 - k, 1 - k - (1 - t) ** 2 / (2 * k), t - k / 2))
    return 0.032 * ease / (1 - k)


def cladding(pile):
    """2.4 m of profiled sheet: two sheets of six ribs, each lapped over the next."""
    tile = 2.4
    can, dent, film = Noise(tile, 21, 0.35), Noise(tile, 22, 0.05), Noise(tile, 23, 0.012)
    a = np.arange(-0.3, tile + 0.3001, 0.002)
    b = np.unique(np.concatenate([np.arange(-0.3, tile + 0.3, 0.01), *(
        np.arange(lap - 0.006, lap + 0.006, 0.0008) for lap in (0.0, tile))]))
    x, y, faces = sheet(a, b)
    # Each sheet hangs over the one below: 3 mm proud at its foot.
    up = np.mod(y, tile)
    z = rib_profile(x) + 0.0032 * np.clip(1 - up / 0.5, 0, 1) * smooth(-0.0005, 0.0012, up)
    # And over its neighbour along a rib, every 1.2 m.
    side = np.mod(x - 0.128, 1.2)
    z += 0.0016 * smooth(0.0, 0.0022, side) * np.clip(1 - side / 0.05, 0, 1)
    z += 0.0005 * can(x, y) + 0.00012 * dent(x, y) + 0.00001 * film(x, y)
    dirt = 0.55 * np.clip(1 - np.abs(up - tile) / 0.05, 0, 1)
    pile.add(x, y, z, faces, 1.0, 1.0 + 0.02 * np.sign(np.mod(x - 0.128, 2.4) - 1.2), dirt)
    # Screws in the pans beside every second rib, a row each 1.2 m.
    for yy in (0.08 - tile, 0.08, 1.2, 0.08 + tile):
        for k in range(-1, 13):
            screw(pile, k * 0.2 + 0.02, yy, 0.0008, k)
    return tile, {"rough": (0.42, 0.62), "bare": (0.5, 0.5, 0.5), "dirt": 0.3, "edge": 0.03}


def lathe(pile, cx, cy, z0, profile, sides, turn=0.0, **attrs):
    """Rings of (radius, height) round (cx, cy)."""
    ang = turn + np.arange(sides) * 2 * math.pi / sides
    x = np.concatenate([cx + r * np.cos(ang) for r, _ in profile])
    y = np.concatenate([cy + r * np.sin(ang) for r, _ in profile])
    z = np.concatenate([np.full(sides, z0 + h) for _, h in profile])
    faces = [[i * sides + j, i * sides + (j + 1) % sides, (i + 1) * sides + (j + 1) % sides, (i + 1) * sides + j]
             for i in range(len(profile) - 1) for j in range(sides)]
    pile.add(x, y, z, np.array(faces), **attrs)


def screw(pile, x, y, z, seed):
    lathe(pile, x, y, z, [(0.0105, -0.001), (0.0105, 0.0022), (0.0095, 0.0032), (0.0072, 0.0034)], 24,
          paint=0.55, tone=0.62, stain=0.3)
    lathe(pile, x, y, z, [(0.0074, 0.003), (0.0074, 0.0042), (0.0058, 0.0046), (0.0058, 0.0092), (0.0050, 0.0100),
                          (0.00001, 0.0101)], 6, turn=seed * 0.7, paint=1.0, tone=0.94)


def concrete_face(tile, seed):
    """Bug holes, a trowel's drift, and sand in cast concrete: (height, holes)."""
    drift, sand, fine = Noise(tile, seed, 0.3), Noise(tile, seed + 1, 0.006), Noise(tile, seed + 2, 0.003)
    rng = np.random.default_rng(seed + 3)
    holes = [(rng.uniform(0, tile), rng.uniform(0, tile), rng.uniform(0.0012, 0.0052) * rng.uniform(0.5, 1.0))
             for _ in range(int(105 * tile * tile))]

    def at(x, y):
        z = 0.0007 * drift(x, y) + 0.00012 * sand(x, y) + 0.00006 * fine(x, y)
        pit = np.zeros_like(x)
        for hx, hy, r in holes:
            for ox in (-tile, 0.0, tile):
                for oy in (-tile, 0.0, tile):
                    if not (-0.2 < hx + ox < tile + 0.2 and -0.2 < hy + oy < tile + 0.2):
                        continue
                    near = np.flatnonzero((np.abs(x - hx - ox) < 2 * r) & (np.abs(y - hy - oy) < 2 * r))
                    d = np.hypot(x[near] - hx - ox, y[near] - hy - oy) / r
                    pit[near] = np.maximum(pit[near], np.clip(1 - d * d, 0, None) ** 0.5 * r * 0.9)
        return z - pit, pit
    return at


def precast(pile):
    """2.4 m of formed concrete: two 1.2 m shutters, their fins and tie holes."""
    tile = 2.4
    face = concrete_face(tile, 40)
    lines = np.concatenate([np.arange(k * 1.2 - 0.012, k * 1.2 + 0.012, 0.0009) for k in range(3)])
    ties = [0.3, 0.9, 1.5, 2.1]
    dense = np.concatenate([np.arange(t - 0.024, t + 0.024, 0.0012) for t in ties])
    a = np.unique(np.round(np.concatenate([np.arange(-0.24, tile + 0.24, 0.0032), lines, dense]), 5))
    b = np.unique(np.round(np.concatenate([np.arange(-0.24, tile + 0.24, 0.0032), dense, lines[lines < 0.02],
                                           lines[lines > 2.3]]), 5))
    x, y, faces = sheet(a, b)
    z, pit = face(x, y)
    panel = np.floor(x / 1.2).astype(int) % 2
    jx = np.abs(np.mod(x + 0.6, 1.2) - 0.6)
    jy = np.abs(np.mod(y + 1.2, 2.4) - 1.2)
    # The joint: a 9 mm groove left by the form's fillet, one panel 1.5 mm proud.
    groove = np.maximum(1 - smooth(0.0032, 0.0062, jx), 1 - smooth(0.0032, 0.0062, jy))
    z += panel * 0.0015 - 0.006 * groove
    stain = 0.5 * groove
    for tx in ties:
        for ty in (0.3, 0.9, 1.5, 2.1):
            d = np.hypot(np.mod(x - tx + tile / 2, tile) - tile / 2, np.mod(y - ty + tile / 2, tile) - tile / 2)
            z -= 0.011 * (1 - smooth(0.0105, 0.0150, d)) - 0.0012 * (1 - smooth(0.004, 0.0095, d))
            stain = np.maximum(stain, 0.35 * (1 - smooth(0.010, 0.018, d)))
    pile.add(x, y, z, faces, 1.0, 1.0 + 0.045 * (panel - 0.5), np.clip(stain + 25 * pit, 0, 1))
    return tile, {"rough": (0.74, 0.92), "bare": (0.5, 0.49, 0.47), "dirt": 0.42, "edge": 0.04, "cloud": 0.07}


def cast(pile):
    """2 m of float-finished concrete."""
    tile = 2.0
    face = concrete_face(tile, 60)
    a = np.arange(-0.2, tile + 0.2, 0.0024)
    x, y, faces = sheet(a, a)
    z, pit = face(x, y)
    pile.add(x, y, z, faces, 1.0, 1.0, np.clip(40 * pit, 0, 1))
    return tile, {"rough": (0.76, 0.93), "bare": (0.5, 0.49, 0.47), "dirt": 0.4, "edge": 0.03, "cloud": 0.07}


def plate(pile):
    """4.8 m of a ship's side: two strakes of welded plate, three to a strake
    in brick bond, pressed in a little between the frames behind them."""
    tile = 4.8
    can, film, ragged = Noise(tile, 81, 0.5), Noise(tile, 82, 0.02), Noise(tile, 83, 0.03)
    a = np.unique(np.round(np.concatenate([np.arange(-0.2, tile + 0.2, 0.008), *(
        np.arange(k * 0.8 - 0.02, k * 0.8 + 0.02, 0.002) for k in range(0, 7))]), 5))
    b = np.unique(np.round(np.concatenate([np.arange(-0.2, tile + 0.2, 0.008), *(
        np.arange(k * 2.4 - 0.02, k * 2.4 + 0.02, 0.002) for k in range(0, 3))]), 5))
    x, y, faces = sheet(a, b)
    z = -0.0035 * np.sin(np.pi * np.mod(x, 0.8) / 0.8) ** 2 * np.abs(np.sin(np.pi * y / 2.4)) ** 0.5
    row = np.floor(np.mod(y, tile) / 2.4)
    jx = np.abs(np.mod(x - row * 0.8 + 0.8, 1.6) - 0.8)
    jy = np.abs(np.mod(y + 1.2, 2.4) - 1.2)
    seam = np.maximum(1 - smooth(0.005, 0.011, jx + 0.0008 * ragged(x, y)), 1 - smooth(0.005, 0.011, jy + 0.0008 * ragged(x, y)))
    z += 0.0025 * seam + 0.0006 * can(x, y) + 0.00004 * film(x, y)
    rng = np.random.default_rng(84)
    tone = rng.uniform(-0.03, 0.03, (2, 3))
    col = np.floor(np.mod(x - row * 0.8, tile) / 1.6).astype(int) % 3
    pile.add(x, y, z, faces, 1.0, 1.0 + tone[row.astype(int), col], 0.12 * seam)
    return tile, {"rough": (0.5, 0.72), "bare": (0.4, 0.38, 0.36), "dirt": 0.3, "edge": 0.0, "cloud": 0.05}


SURFACES = {"plate": plate, "block": block, "cladding": cladding, "precast": precast, "cast": cast}


# --- The bake ----------------------------------------------------------------------------------
def surface_material():
    """The high-poly's material: paint, the bare block or steel under it,
    brightness a piece, and dirt where the model is hollow."""
    mat = bpy.data.materials.new("surface")
    mat.use_nodes = True
    mat.node_tree.nodes.clear()
    return mat


def wire(mat, look, clouds, out):
    """Rebuild `mat` to emit `out` ("albedo" or "rough") for an EMIT bake."""
    nt = mat.node_tree
    nt.nodes.clear()
    new, link = nt.nodes.new, nt.links.new

    def attr(name):
        n = new("ShaderNodeAttribute")
        n.attribute_name = name
        return n.outputs["Fac"]

    def math_(op, a, b, clamp=False):
        n = new("ShaderNodeMath")
        n.operation, n.use_clamp = op, clamp
        for i, v in enumerate((a, b)):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                link(v, n.inputs[i])
        return n.outputs[0]

    def ramp(v, lo, hi):
        n = new("ShaderNodeMapRange")
        n.clamp = True
        link(v, n.inputs["Value"])
        n.inputs["From Min"].default_value, n.inputs["From Max"].default_value = lo, hi
        return n.outputs["Result"]

    # Hollows collect dirt: the occlusion of the modelled relief over 4 cm.
    ao = new("ShaderNodeAmbientOcclusion")
    ao.inputs["Distance"].default_value = 0.04
    ao.samples = 24
    hollow = ramp(ao.outputs["AO"], 1.0, 0.55)
    tex = new("ShaderNodeTexImage")
    tex.image, tex.extension = clouds, "REPEAT"
    geo = new("ShaderNodeNewGeometry")
    scale = new("ShaderNodeVectorMath")
    scale.operation = "SCALE"
    scale.inputs["Scale"].default_value = 1.0 / look["tile"]
    link(geo.outputs["Position"], scale.inputs[0])
    link(scale.outputs[0], tex.inputs["Vector"])
    split = new("ShaderNodeSeparateColor")
    link(tex.outputs["Color"], split.inputs[0])
    cloud, speck = split.outputs[0], split.outputs[1]
    dirt = math_("MULTIPLY", math_("ADD", hollow, attr("stain"), True), math_("ADD", 0.55, math_("MULTIPLY", cloud, 0.9)), True)
    # Rubbed arrises: the mesh's pointiness.
    rubbed = ramp(geo.outputs["Pointiness"], 0.53, 0.6)
    emit, end = new("ShaderNodeEmission"), new("ShaderNodeOutputMaterial")
    if out == "rough":
        lo, hi = look["rough"]
        v = math_("ADD", lo, math_("MULTIPLY", math_("ADD", dirt, math_("MULTIPLY", cloud, 0.5), True), hi - lo))
        link(v, emit.inputs["Strength"])
    else:
        c = look.get("cloud", 0.035)
        tone = math_("MULTIPLY", attr("tone"), math_("ADD", 1.0 - c, math_("MULTIPLY", cloud, 2 * c)))
        tone = math_("MULTIPLY", tone, math_("ADD", 0.985, math_("MULTIPLY", speck, 0.03)))
        tone = math_("ADD", tone, math_("MULTIPLY", rubbed, look["edge"]))
        coat = new("ShaderNodeMix")
        coat.data_type = "RGBA"
        coat.inputs["A"].default_value = (*look["bare"], 1.0)
        coat.inputs["B"].default_value = (0.74, 0.74, 0.73, 1.0)
        link(attr("paint"), coat.inputs["Factor"])
        soiled = new("ShaderNodeMix")
        soiled.data_type = "RGBA"
        soiled.inputs["B"].default_value = (0.2, 0.185, 0.16, 1.0)
        link(coat.outputs["Result"], soiled.inputs["A"])
        link(math_("MULTIPLY", dirt, look["dirt"]), soiled.inputs["Factor"])
        link(soiled.outputs["Result"], emit.inputs["Color"])
        link(tone, emit.inputs["Strength"])
    link(emit.outputs[0], end.inputs["Surface"])


def image(name, size, colour=False):
    img = bpy.data.images.new(name, size, size, float_buffer=True, alpha=False)
    img.colorspace_settings.name = "Linear Rec.709" if colour else "Non-Color"
    return img


def bake(kind, size, card, target, reach, samples):
    scene = bpy.context.scene
    scene.cycles.samples = samples
    img = image(kind + "_" + str(size), size, True)
    target.image = img
    card.data.materials[0].node_tree.nodes.active = target
    args = {"normal_space": "TANGENT", "normal_r": "POS_X", "normal_g": "POS_Y", "normal_b": "POS_Z"} if kind == "NORMAL" else {}
    bpy.ops.object.bake(type=kind, use_selected_to_active=True, cage_extrusion=reach, max_ray_distance=reach * 2.5,
                        margin=0, use_clear=True, **args)
    px = np.empty(size * size * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    px = px.reshape(size, size, 4)[:, :, :3]
    k = size // SIZE
    return px.reshape(SIZE, k, SIZE, k, 3).mean((1, 3)) if k > 1 else px


def save(path, px, quality):
    img = bpy.data.images.new(path.stem, SIZE, SIZE, alpha=False)
    img.colorspace_settings.name = "Non-Color"
    rgba = np.ones((SIZE, SIZE, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(px, 0, 1)
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw, img.file_format = str(path), "JPEG"
    img.save(quality=quality)
    bpy.data.images.remove(img)


def srgb(c):
    c = np.clip(c, 0, None)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def build(name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.use_denoising = False
    scene.render.bake.use_pass_direct = scene.render.bake.use_pass_indirect = False
    pile = Pile()
    tile, look = SURFACES[name](pile)
    look["tile"] = tile
    mat = surface_material()
    high = pile.finish(name, mat)
    card = bpy.data.meshes.new("card")
    card.from_pydata([(0, 0, 0), (tile, 0, 0), (tile, tile, 0), (0, tile, 0)], [], [(0, 1, 2, 3)])
    uv = card.uv_layers.new()
    for loop, c in zip(uv.data, ((0, 0), (1, 0), (1, 1), (0, 1))):
        loop.uv = c
    low = bpy.data.objects.new("card", card)
    scene.collection.objects.link(low)
    card_mat = bpy.data.materials.new("card")
    card_mat.use_nodes = True
    card.materials.append(card_mat)
    target = card_mat.node_tree.nodes.new("ShaderNodeTexImage")
    high.select_set(True)
    low.select_set(True)
    bpy.context.view_layer.objects.active = low

    clouds = image("clouds", 1024)
    px = np.ones((1024, 1024, 4), dtype=np.float32)
    for i, (seed, size) in enumerate(((90, 0.45), (91, 0.008), (92, 0.1))):
        px[:, :, i] = np.clip(0.5 + 0.22 * Noise(tile, seed, size).field, 0, 1)
    clouds.pixels.foreach_set(px.ravel())

    reach = 0.06
    big = SIZE * SUPER
    normal = bake("NORMAL", big, low, target, reach, 4)
    n = normal * 2 - 1
    n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-6)
    scene.world = bpy.data.worlds.new("w")
    scene.world.light_settings.distance = 0.12
    occlusion = bake("AO", SIZE, low, target, reach, 96)[:, :, 0]
    wire(mat, look, clouds, "albedo")
    albedo = srgb(bake("EMIT", big, low, target, reach, 12))
    albedo *= MEAN / albedo.mean()
    wire(mat, look, clouds, "rough")
    rough = bake("EMIT", big, low, target, reach, 8)[:, :, 0]

    out = TEXTURES / f"bw_{name}"
    out.mkdir(parents=True, exist_ok=True)
    save(out / "albedo.jpg", albedo, 92)
    save(out / "normal.jpg", n * 0.5 + 0.5, 95)
    save(out / "orm.jpg", np.stack([occlusion, rough, np.zeros_like(rough)], axis=2), 92)
    print(f"[surfaces] bw_{name}: {pile.count} vertices, brightness {albedo.mean():.2f} +- {albedo.std():.3f}, "
          f"occlusion {occlusion.mean():.2f}, roughness {rough.mean():.2f}, normal z {n[:, :, 2].mean():.3f}", flush=True)


def main():
    names = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else list(SURFACES)
    for name in names:
        build(name)


main()
