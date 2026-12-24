"""Playland's food: the hot dog, popcorn, and ice cream carts, the parasol table, what people eat and what
they drop, the big menu, and the drinks machine. Its prints are in street_prints.py; the benches, bins,
lamps, and signs are street_b.py. The cart's canopies reach past its body, so give a cart a collision of
its own: each cart's docstring says how big its body is.

A part that comes many times (a frank, a kernel, a fry) is modelled once under a `_name` and set down as
clones, so its room on the atlas is spent once."""

from __future__ import annotations

import math
import os
import random
import sys

import bmesh
import bpy
import numpy as np

from lived_in import looks, shapes as s
from lived_in.looks import look
from lived_in.pieces_b import ring, rod
from park_props import palette as p
from park_props import street_prints

TAU = 2 * math.pi
SHEET = "--sheet" in sys.argv  # SHEET_SCALE=60 renders the sheet smaller and sooner
CLOSE = {"_frank": 2.2, "_kernel": 1.5, "_fry": 1.6, "_sauce": 1.5, "food_tray": 2.0, "food_litter": 1.5, "menu_board": 1.35, "parasol_table": 0.8, "_stool": 0.8, "_cup": 2.0}


def prints(folder):
    street_prints.write(folder, street_prints.FOOD)


# Shared by both batches ---------------------------------------------------------------------------------------
class Set:
    """Adds pieces to a kit. In --sheet mode, which shows only a piece's own parts, clones become parts."""

    def __init__(self, kit, want):
        self.kit, self.want, self.kept = kit, want, {}
        bpy.context.scene.render.resolution_percentage = int(os.environ.get("SHEET_SCALE", 100))

    def __call__(self, name, make):
        if not self.want(name):
            return
        made = make()
        parts, clones = made if isinstance(made, tuple) else (made, [])
        if not SHEET:
            self.kit.piece(name, parts, clones)
            return
        for other, at, turn, tint in clones:
            turn = (0, 0, turn) if isinstance(turn, (int, float)) else turn
            for part in self.kept[other]:
                new = s.copy(part, at, turn)
                if tuple(tint) != (1, 1, 1):
                    new.data.materials[0] = dyed(new.data.materials[0], tint)
                parts.append(new)
        if name.startswith("_"):
            self.kept[name] = parts
            for part in parts:
                part.hide_render = True
        else:
            self.kit.piece(name, parts)


def dyed(material, tint):
    name = f"{material.name}~{tint}"
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    new = material.copy()
    new.name = name
    tree = new.node_tree
    shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    socket = shader.inputs["Base Color"]
    mix = tree.nodes.new("ShaderNodeMixRGB")
    mix.blend_type = "MULTIPLY"
    mix.inputs[0].default_value = 1
    mix.inputs[2].default_value = (*tint, 1)
    if socket.is_linked:
        tree.links.new(socket.links[0].from_socket, mix.inputs[1])
    else:
        mix.inputs[1].default_value = socket.default_value
    tree.links.new(mix.outputs[0], socket)
    return new


def glass():
    material = looks.shared("glass")
    if SHEET and not material.use_nodes:
        material.use_nodes = True
        shader = material.node_tree.nodes["Principled BSDF"]
        shader.inputs["Base Color"].default_value = (0.75, 0.85, 0.85, 1)
        shader.inputs["Alpha"].default_value, shader.inputs["Roughness"].default_value = 0.18, 0.05
    return material


def brushed():
    """Brushed stainless for big flat parts. Less metallic than palette.steel, which mirrors the blue sky."""
    return look("brushed", None, (0.60, 0.61, 0.61), rough=0.34, metal=0.35, patchy=0.10, patch=0.08, dirt=0.4)


def cloth(name, colour, prn=None, rough=0.75):
    """Canvas and petals: seen from both sides."""
    return look(f"cloth_{name}{prn or ''}", None, colour, rough=rough, patchy=0.07, patch=0.25, dirt=0.35, prn=prn, prn_wear=0.0, prn_rough=rough, soft=0.0)


def face(prn, wide, tall, at, turn=0, tip=0, weight=2.0, rough=0.35, thick=0.012, back=False, bevel=0.0):
    """A printed panel `wide` x `tall` whose bottom middle is `at`, facing -y turned by `turn` degrees. It has
    no back unless `back`: that would take as much of the atlas as the print."""
    panel = s.box(p.printed(prn, rough), (wide, thick, tall), bevel=bevel, prn="front", weight=weight, grain="x")
    if not back:
        bm = bmesh.new()
        bm.from_mesh(panel.data)
        bm.normal_update()
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.y > 0.9], context="FACES")
        bm.to_mesh(panel.data)
        bm.free()
    return s.move(panel, at, (tip, 0, turn))


def mesh(look_, verts, faces, weight=1.0, angle=35.0, smart=True):
    data = bpy.data.meshes.new("made")
    data.from_pydata([tuple(v) for v in verts], [], faces)
    obj = s.box_uv(s.link(data), "x", 3)
    return s.finish(obj, look_, weight=weight, smart=smart, angle=angle)


def cutout(look_, outline, thick, holes=(), weight=1.0, printed=None, both=False):
    """A board cut to `outline` (x, z) with `holes` through it, standing in the xz plane, its front at
    y = -thick. `printed` = (x0, z0, x1, z1) lays the look's print over that rectangle of the front, and
    of the back with `both`."""
    curve = bpy.data.curves.new("cut", "CURVE")
    curve.dimensions, curve.fill_mode, curve.extrude = "2D", "BOTH", thick / 2
    for loop in (outline, *holes):
        line = curve.splines.new("POLY")
        line.points.add(len(loop) - 1)
        for q, (x, y) in zip(line.points, loop):
            q.co = (x, y, 0, 1)
        line.use_cyclic_u = True
    made = bpy.data.objects.new("cut", curve)
    bpy.context.scene.collection.objects.link(made)
    data = bpy.data.meshes.new_from_object(made.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(made)
    data.materials.clear()
    for layer in list(data.uv_layers):
        data.uv_layers.remove(layer)
    obj = s.link(data)
    s.apply(obj, "WELD", merge_threshold=1e-5)
    s.box_uv(obj, "x")
    data = obj.data
    if printed:
        x0, y0, x1, y1 = printed
        layer = data.uv_layers.new(name="prn")
        for f in data.polygons:
            front, rear = f.normal.z > 0.9, f.normal.z < -0.9 and both
            for li in f.loop_indices:
                co = data.vertices[data.loops[li].vertex_index].co
                u, v = (co.x - x0) / (x1 - x0), (co.y - y0) / (y1 - y0)
                layer.data[li].uv = (u, v) if front else (1 - u, v) if rear else s.OFF
    s.finish(obj, look_, weight=weight, smart=True, angle=30)
    return s.move(obj, (0, -thick / 2, 0), (90, 0, 0))


def circle(r, n, at=(0, 0), squash=1.0, turn=0.0):
    return [(at[0] + r * math.cos(TAU * k / n + turn), at[1] + r * squash * math.sin(TAU * k / n + turn)) for k in range(n)]


def ball(look_, r, at, sides=10, rings=6, **more):
    return s.turned(look_, [(max(0.0, r * math.sin(math.pi * k / rings)), -r * math.cos(math.pi * k / rings)) for k in range(rings + 1)], sides, at, **{"angle": 85, **more})


def wheel(r, at, tyre, metal, spokes=10, wide=0.045, axis="y", sides=18):
    """A spoked wheel, its axle along `axis`."""
    parts = [s.rope(tyre, ring((0, 0, 0), r - wide / 2, "y", sides), wide, 6, closed=True, weight=0.5),
             s.rope(metal, ring((0, 0, 0), r - wide * 1.15, "y", sides), wide * 0.55, 4, closed=True, weight=0.5),
             rod(metal, (0, -0.045, 0), (0, 0.045, 0), 0.075, 10, weight=0.6)]
    for k in range(spokes):
        a = TAU * k / spokes
        parts.append(rod(metal, (0, 0, 0), ((r - wide) * math.cos(a), 0, (r - wide) * math.sin(a)), 0.014, 4, ends=False, weight=0.4))
    return [s.move(q, at, (0, 0, 90 if axis == "x" else 0)) for q in parts]


def canopy(looks_, r, z0, z1, sides=8, drop=0.16, turn=0.0, squash=1.0, at=(0, 0), belly=0.05, weight=0.7):
    """An umbrella's cloth: a panel a side in the looks by turns, bellied between its ribs, with a scalloped
    edge hanging from it."""
    parts = []
    for k in range(sides):
        a, b = (TAU * (k + t) / sides + turn for t in (0, 1))
        c = looks_[k % len(looks_)]

        def top(u, v, a=a, b=b):
            q, away = a + (b - a) * u, 1 - v
            x, y = ((1 - u) * math.cos(a) + u * math.cos(b), (1 - u) * math.sin(a) + u * math.sin(b))
            sag = belly * math.sin(math.pi * u) * v
            del q
            return at[0] + r * v * x, at[1] + r * v * y * squash, z1 - (z1 - z0) * (v ** 1.35) - sag + 0.02 * away * v

        def edge(u, v, a=a, b=b):
            x, y, z = top(u, 1.0)
            scallop = 0.62 + 0.38 * abs(math.sin(math.pi * u * 2))
            return x * 1.0, y * 1.0, z - drop * v * scallop

        parts.append(s.sheet(c, top, 3, 4, (r * 0.75, r), weight=weight, angle=50))
        parts.append(s.sheet(c, edge, 8, 1, (r * 0.75, drop), weight=weight))
    return parts


def ribs(metal, r, z0, z1, pole, sides=8, turn=0.0, squash=1.0, at=(0, 0)):
    parts = []
    for k in range(sides):
        a = TAU * k / sides + turn
        rib = lambda v: (at[0] + r * v * math.cos(a), at[1] + r * v * math.sin(a) * squash, z1 - (z1 - z0) * v**1.35 - 0.012)  # noqa: B023, E731
        parts.append(s.rope(metal, [rib(0.02), rib(0.5), rib(0.99)], 0.012, 4, weight=0.3, ends=False))
        parts.append(s.rope(metal, [(at[0], at[1], pole), rib(0.5)], 0.009, 3, weight=0.3, ends=False))
    return parts


# What there is to eat ------------------------------------------------------------------------------------------
def bun_look():
    return look("cloth_bun", None, (0.66, 0.34, 0.10), rough=0.6, patchy=0.28, patch=0.03, worn=(0.86, 0.62, 0.30), wear=0.35, wear_at=0.012, dirt=0.4, dirt_at=0.03, grime=(0.30, 0.13, 0.03), soft=0.0)


def frank_look():
    return look("frank", None, (0.42, 0.075, 0.026), rough=0.28, patchy=0.3, patch=0.02, dirt=0.5, dirt_at=0.03, grime=(0.10, 0.015, 0.006), soft=0.0)


def hot_dog(long=0.21, fat=0.03, n=10, sides=8, bitten=False, weight=1.0, cut=True):
    """A frank in a split bun along x, mustard over it. `fat` is the frank's thickness."""
    half, parts = long / 2, []
    bend = lambda x: 0.05 * long * (x / half) ** 2  # noqa: E731
    xs = np.linspace(-half, half, n)
    r = [0.25, 0.85] + [1.0] * (n - 4) + [0.85, 0.25]
    parts.append(s.rope(frank_look(), [(x, 0, fat * 0.98 + bend(x)) for x in xs], fat, sides, taper=r, weight=weight))
    stop = 0.62 if bitten else 0.86
    for side in (-1, 1):  # the halves of the bun, a crust with its cut face in
        def crust(u, v, side=side):
            x = half * 0.86 * (2 * u - 1)
            x = min(x, half * stop)
            end = max(0.12, (1 - abs(2 * u - 1) ** 4)) ** 0.5
            a = math.pi * (1.0 * v) - 0.35
            return x, side * (fat * 0.34 + fat * 0.92 * end * math.sin(max(0.0, a) if v < 0.95 else math.pi)), fat * 0.06 + fat * (0.86 - 0.86 * end * math.cos(a)) * 0.98 + bend(x)

        shell = s.sheet(bun_look(), crust, n, 6, (long, fat * 3), weight=weight, angle=70)
        if side > 0:
            s.apply(shell, "WELD", merge_threshold=1e-6)
            shell.data.flip_normals()
        parts.append(shell)
        if cut:
            parts.append(mesh(bun_look(), [(-half * 0.8, side * fat * 0.38, 0.004), (half * stop * 0.96, side * fat * 0.38, 0.004), (half * stop * 0.96, side * fat * 0.3, fat * 1.55), (-half * 0.8, side * fat * 0.3, fat * 1.55)],
                              [(0, 1, 2, 3) if side > 0 else (3, 2, 1, 0)], weight * 0.5))
    m = int(n * 2.6)
    mustard = look("mustard", None, (0.90, 0.48, 0.02), rough=0.25, patchy=0.05, dirt=0.0, soft=0.0)
    wave = [(x, fat * 0.24 * math.sin(k * 1.55), fat * 1.47 + bend(x)) for k, x in enumerate(np.linspace(-half * 0.8, half * (0.55 if bitten else 0.8), m))]
    parts.append(s.rope(mustard, wave, fat * 0.24, 5, weight=weight * 0.8))
    return parts


def cup(tall=0.15, straw=True):
    """A paper cup of Fizzbang, printed round."""
    r = tall * 0.30
    parts = [s.turned(p.plastic("cup", p.WHITE, "fizz_wrap"), [(0, 0), (r * 0.74, 0), (r * 0.74, 0.002), (r, tall * 0.93), (r * 1.04, tall * 0.95)], 14, prn=(0, tall * 0.95, 1.0), weight=1.5),
             s.turned(p.plastic("lid", p.WHITE), [(r * 1.08, tall * 0.92), (r * 1.10, tall * 0.965), (r * 0.98, tall), (r * 0.90, tall * 0.985), (0, tall * 0.985)], 14, weight=0.8)]
    if straw:
        parts.append(s.rope(p.plastic("straw", p.RED), [(0, 0, tall * 0.9), (0.004, 0, tall * 1.32), (r * 0.75, 0.006, tall * 1.45)], 0.007, 5, weight=0.6))
    return parts


def kernel():
    """A popped kernel: four lobes knocked together."""
    pop = look("popped", None, (0.86, 0.72, 0.42), rough=0.8, patchy=0.35, patch=0.008, worn=(0.90, 0.84, 0.66), wear=0.6, wear_at=0.004, dirt=0.6, dirt_at=0.012, grime=(0.55, 0.28, 0.05), soft=0.0)
    return [ball(pop, r, at, 5, 3) for r, at in ((0.011, (0, 0, 0.010)), (0.009, (0.010, 0.004, 0.012)), (0.009, (-0.008, 0.007, 0.013)))]


def fry():
    return [s.box(look("fries", None, (0.80, 0.47, 0.10), rough=0.55, patchy=0.25, patch=0.02, worn=(0.60, 0.26, 0.05), wear=0.5, wear_at=0.003, dirt=0.2, soft=0.0), (0.008, 0.008, 0.075), bow=0.0)]


def sauce():
    """A squeezy bottle, pale, for dyeing."""
    pale = p.plastic("sauce", (0.9, 0.9, 0.9))
    return [s.turned(pale, [(0, 0), (0.030, 0), (0.032, 0.006), (0.032, 0.13), (0.026, 0.148), (0.026, 0.160), (0.012, 0.170), (0.005, 0.225), (0, 0.225)], 10)]


def popcorn(top, spots, rng, dense=1.0):
    """Clones of a kernel strewn at `spots` (x, y) on a heap whose height is top(x, y)."""
    out = []
    for x, y in spots:
        tone = rng.uniform(0.86, 1.0)
        out.append(("_kernel", (x, y, top(x, y) - 0.006), tuple(rng.uniform(0, 360) for _ in range(3)), (tone, tone * rng.uniform(0.92, 1.0), tone * rng.uniform(0.75, 1.0))))
    return out


KETCHUP, MUSTARD, RELISH = (0.62, 0.02, 0.015), (0.95, 0.50, 0.02), (0.20, 0.42, 0.05)


# The carts ---------------------------------------------------------------------------------------------------------
def hot_dog_cart():
    """Top Dog's cart. The body is 1.62 x 0.78 x 1.0 m, the push bar 0.25 m past its left end; the umbrella,
    2.1 m across, clears 1.98 m; the frank on top reaches 2.75 m."""
    steel, dark, chrome = brushed(), p.powder("black", p.BLACK), p.chrome()
    red, yellow = p.powder("red", p.RED), p.gloss("yellow", p.YELLOW)
    parts, clones, rng = [], [], random.Random(3)
    # The body: a red carcass, painted panels in steel frames, a counter with a lip.
    parts.append(s.box(red, (1.50, 0.66, 0.60), (0, 0, 0.32), weight=0.5))
    parts.append(face("topdog_front", 1.42, 0.52, (0, -0.335, 0.36), weight=2.6))
    parts.append(face("topdog_front", 1.42, 0.52, (0, 0.335, 0.36), 180, weight=1.5))
    parts.append(face("topdog_side", 0.60, 0.50, (0.755, 0, 0.37), 90, weight=1.8))
    parts.append(face("topdog_side", 0.60, 0.50, (-0.755, 0, 0.37), -90, weight=1.8))
    for x in (-0.745, 0.745):
        for y in (-0.33, 0.33):
            parts.append(s.box(steel, (0.045, 0.045, 0.62), (x, y, 0.31), bevel=0.008, weight=0.5))
    parts.append(s.box(steel, (1.56, 0.70, 0.04), (0, 0, 0.30), bevel=0.008, weight=0.5))
    parts.append(s.box(steel, (1.66, 0.80, 0.045), (0, 0, 0.92), bevel=0.012, seg=2, weight=0.8))
    parts.append(s.box(steel, (0.62, 0.17, 0.022), (-0.46, -0.475, 0.915), bevel=0.006, weight=0.7))  # the customers' shelf
    for x in (-0.70, -0.22):
        parts.append(rod(steel, (x, -0.36, 0.84), (x, -0.53, 0.915), 0.016, 5, weight=0.4))
    # Two wheels under one end, a leg and a castor under the other, a bar to push it by.
    for y in (-0.31, 0.31):
        parts += wheel(0.25, (0.48, y, 0.25), p.rubber(), yellow, 10, sides=16)
        parts.append(rod(steel, (-0.60, y * 0.85, 0.10), (-0.60, y * 0.85, 0.31), 0.04, 8, weight=0.4))
        parts.append(s.move(s.turned(p.rubber(), [(0, -0.018), (0.05, -0.018), (0.055, 0), (0.05, 0.018), (0, 0.018)], 12, weight=0.5), (-0.60, y * 0.85, 0.056), (90, 0, 0)))
    parts.append(rod(steel, (0.48, -0.31, 0.25), (0.48, 0.31, 0.25), 0.03, 6, weight=0.3))
    parts.append(s.rope(chrome, s.curve([(-0.77, -0.27, 0.82), (-0.94, -0.27, 0.88), (-1.0, -0.20, 0.92), (-1.0, 0.20, 0.92), (-0.94, 0.27, 0.88), (-0.77, 0.27, 0.82)], count=14), 0.028, 8, weight=0.5))
    parts.append(rod(p.rubber(), (-1.0, -0.15, 0.92), (-1.0, 0.15, 0.92), 0.040, 8, weight=0.5))
    # On top, from the left: the roller grill under its glass, the hot wells, the rolls, the sauces.
    parts.append(s.box(steel, (0.66, 0.50, 0.07), (-0.44, 0.06, 0.965), bevel=0.01, weight=0.7))
    parts.append(s.box(dark, (0.60, 0.44, 0.012), (-0.44, 0.06, 1.03), weight=0.4))
    for k in range(9):
        parts.append(rod(chrome, (-0.73, -0.12 + k * 0.045, 1.052), (-0.15, -0.12 + k * 0.045, 1.052), 0.024, 6, weight=0.35))
    for k in range(8):
        for x in (-0.59, -0.29) if k != 5 else (-0.59,):
            clones.append(("_frank", (x + rng.uniform(-0.015, 0.015), -0.0975 + k * 0.045, 1.056), (rng.uniform(0, 360), 0, rng.uniform(-2, 2)), (1, 1, 1) if k < 5 else (0.62, 0.55, 0.5)))
    for x in (-0.76, -0.12):
        parts.append(s.box(steel, (0.014, 0.34, 0.30), (x, 0.02, 1.03), weight=0.4))
    parts.append(s.box(glass(), (0.63, 0.006, 0.28), (-0.44, -0.17, 1.05), (-14, 0, 0)))
    parts.append(s.box(glass(), (0.63, 0.30, 0.006), (-0.44, 0.03, 1.325)))
    parts.append(rod(chrome, (-0.77, -0.105, 1.325), (-0.11, -0.105, 1.325), 0.016, 6, weight=0.4))
    for x, open_ in ((0.02, False), (0.24, True)):  # onions and sauerkraut in wells, one lid off
        parts.append(s.box(steel, (0.20, 0.36, 0.03), (x, 0.10, 0.965), bevel=0.006, weight=0.6))
        if open_:
            onion = look("onions", None, (0.52, 0.29, 0.09), rough=0.35, patchy=0.5, patch=0.012, spots=(0.24, 0.09, 0.02), spot=0.5, spot_wave=0.02, spot_rough=0.4, dirt=0.3)
            parts.append(s.sheet(onion, lambda u, v: (0.15 + u * 0.18, -0.06 + v * 0.32, 0.999 + 0.018 * math.sin(u * 9 + v * 5) * math.sin(v * 13) + 0.03 * math.sin(math.pi * u) * math.sin(math.pi * v)), 6, 9, (0.18, 0.32), weight=1.0))
            parts.append(s.rope(steel, [(0.24, 0.05, 1.03), (0.27, -0.12, 1.10), (0.28, -0.20, 1.115)], 0.012, 5, weight=0.5))
        else:
            parts.append(s.box(steel, (0.19, 0.35, 0.03), (x, 0.10, 0.99), bevel=0.012, seg=2, weight=0.6))
            parts.append(s.rope(dark, s.curve([(x - 0.04, 0.10, 1.02), (x - 0.03, 0.10, 1.05), (x + 0.03, 0.10, 1.05), (x + 0.04, 0.10, 1.02)], count=7), 0.012, 5, weight=0.4))
    basket = p.wood("basket", (0.55, 0.32, 0.12))
    parts.append(s.box(basket, (0.36, 0.30, 0.10), (0.58, 0.19, 0.965), taper=0.86, weight=0.7))
    for k in range(9):
        clones.append(("_bun", (0.47 + 0.075 * (k % 4) + 0.03 * (k // 4), 0.19 + rng.uniform(-0.02, 0.02), 1.055 + 0.035 * (k // 4)), (rng.uniform(-8, 8), rng.uniform(-6, 6), 90 + rng.uniform(-10, 10)), (1, 1, 1)))
    for k, (x, y, c) in enumerate(((0.44, -0.23, KETCHUP), (0.52, -0.27, MUSTARD), (0.61, -0.22, KETCHUP), (0.69, -0.28, RELISH))):
        clones.append(("_sauce", (x, y, 0.965), k * 77, c))
    parts.append(s.box(chrome, (0.13, 0.11, 0.15), (0.20, -0.27, 0.965), bevel=0.01, weight=0.7))  # napkins
    parts.append(s.box(p.plastic("paper", p.WHITE), (0.09, 0.02, 0.05), (0.20, -0.325, 1.03), (18, 0, 6), weight=0.5))
    clones.append(("_dog", (-0.55, -0.475, 0.937), 9, (1, 1, 1)))  # somebody's lunch, left on the shelf
    clones.append(("_cup", (-0.31, -0.47, 0.937), 30, (1, 1, 1)))
    parts.append(face("topdog_prices", 0.27, 0.34, (0.02, -0.21, 0.967), 0, -14, weight=2.4, thick=0.014, back=True))
    # The umbrella: six stripes a colour, and Top Dog himself on its crown.
    pole = 0.24
    parts.append(rod(chrome, (pole, 0.30, 0.9), (pole, 0.30, 2.42), 0.042, 10, weight=0.5))
    parts.append(s.turned(steel, [(0.07, 0.96), (0.07, 0.985), (0.03, 1.03)], 10, (pole, 0.30, 0), weight=0.4))
    where = (pole - 0.16, 0.14)
    top = canopy([cloth("red", p.RED), cloth("yellow", p.YELLOW)], 1.06, 2.10, 2.46, 10, 0.15, TAU / 20, 0.86, belly=0.035)
    top += ribs(steel, 1.06, 2.10, 2.46, 1.95, 10, TAU / 20, 0.86)
    parts += [s.move(q, (*where, 0)) for q in top]
    parts.append(s.rope(chrome, [(pole, 0.30, 2.0), (*where, 2.12), (*where, 2.5)], 0.034, 8, weight=0.4))
    parts += [s.move(q, (where[0], where[1] - 0.02, 2.50), (42, -8, 6)) for q in hot_dog(1.15, 0.20, 14, 12, weight=0.75, cut=False)]
    return parts, clones


def popcorn_cart():
    """Kernel Crunch's wagon. The body is 1.05 x 0.66 x 1.85 m with a 0.35 m handle at its left; 2.15 m tall."""
    red, gold, black = p.gloss("red", p.RED), p.gloss("gold", p.GOLD, rough=0.25), p.powder("black", p.BLACK)
    brass = look("brass", None, (0.78, 0.50, 0.16), rough=0.24, metal=0.9, patchy=0.12, patch=0.06, dirt=0.5)
    parts, clones, rng = [], [], random.Random(5)
    w, d = 1.04, 0.64
    # The wagon.
    parts.append(s.box(red, (w - 0.04, d - 0.04, 0.44), (0, 0, 0.44), weight=0.5))
    parts.append(face("popcorn_front", w - 0.10, 0.40, (0, -d / 2 + 0.012, 0.46), weight=2.6))
    parts.append(face("popcorn_front", w - 0.10, 0.40, (0, d / 2 - 0.012, 0.46), 180, weight=1.5))
    for x in (-1, 1):
        parts.append(face("pop_stripes", d - 0.10, 0.36, (x * (w / 2 - 0.012), 0, 0.48), 90 * x, weight=1.4))
    parts.append(s.box(gold, (w + 0.04, d + 0.04, 0.05), (0, 0, 0.40), bevel=0.014, seg=2, weight=0.5))
    parts.append(s.box(gold, (w + 0.08, d + 0.08, 0.04), (0, 0, 0.88), bevel=0.014, seg=2, weight=0.6))
    # Two tall wheels on an axle, two small ones in front, a shaft to pull it by.
    for y in (-1, 1):
        parts += wheel(0.32, (0.24, y * (d / 2 + 0.065), 0.32), black, gold, 12, 0.04, sides=20)
        parts += wheel(0.17, (-0.36, y * (d / 2 - 0.04), 0.17), black, gold, 8, 0.034, sides=14)
        parts.append(s.rope(red, s.curve([(-0.50, y * 0.24, 0.66), (-0.66, y * 0.24, 0.72), (-0.80, y * 0.24, 0.86)], count=6), 0.03, 6, weight=0.4))
        parts.append(s.turned(gold, [(0, 0), (0.05, 0), (0.05, 0.02), (0.02, 0.04), (0, 0.04)], 10, (0.24, y * (d / 2 + 0.11), 0.32), (90 if y < 0 else -90, 0, 0), weight=0.5))
        # A cart spring over each big wheel.
        parts.append(s.rope(black, s.curve([(-0.02, y * 0.25, 0.40), (0.24, y * 0.25, 0.32), (0.50, y * 0.25, 0.40)], count=7), 0.03, 4, weight=0.3, flat=0.5))
    parts.append(rod(black, (0.24, -0.36, 0.32), (0.24, 0.36, 0.32), 0.03, 6, weight=0.3))
    parts.append(rod(black, (-0.36, -0.28, 0.17), (-0.36, 0.28, 0.17), 0.024, 6, weight=0.3))
    parts.append(s.box(black, (0.05, 0.40, 0.24), (-0.36, 0, 0.18), weight=0.3))
    parts.append(rod(p.wood("grip", (0.45, 0.22, 0.08)), (-0.80, -0.27, 0.86), (-0.80, 0.27, 0.86), 0.036, 8, weight=0.5))
    # The glass case: brass corners, corn banked up in it, the kettle hanging open.
    z0, z1 = 0.92, 1.62
    parts.append(s.box(brushed(), (w - 0.02, d - 0.02, 0.02), (0, 0, z0), weight=0.5))
    for x in (-1, 1):
        for y in (-1, 1):
            parts.append(s.box(brass, (0.032, 0.032, z1 - z0), (x * (w / 2 - 0.02), y * (d / 2 - 0.02), z0), bevel=0.005, weight=0.6))
            parts.append(ball(brass, 0.026, (x * (w / 2 - 0.02), y * (d / 2 - 0.02), z0 + 0.34), 8, 4, weight=0.5))
    pane = glass()
    parts.append(s.box(pane, (w - 0.07, 0.006, z1 - z0), (0, -d / 2 + 0.02, z0)))
    parts += [s.box(pane, (0.006, d - 0.07, z1 - z0), (x * (w / 2 - 0.02), 0, z0)) for x in (-1, 1)]
    parts.append(s.box(pane, (w / 2 - 0.05, 0.006, z1 - z0), (-w / 4, d / 2 - 0.02, z0)))
    parts.append(s.box(pane, (w / 2 - 0.05, 0.006, z1 - z0), (w / 4 + 0.10, d / 2 + 0.16, z0), (0, 0, 38)))  # the server's door, left open
    heap = lambda x, y: z0 + 0.05 + 0.27 * math.exp(-(((x + 0.24) / 0.30) ** 2)) * (0.85 + 0.15 * math.sin(7 * y)) + 0.045 * math.sin(8 * x + 4 * y) * math.cos(9 * y) + 0.05 * (0.3 - y) - 0.02  # noqa: E731
    corn = look("cornheap", None, (0.80, 0.62, 0.30), rough=0.85, patchy=0.1, patch=0.05, dirt=0.4, dirt_at=0.05, grime=(0.45, 0.22, 0.04), soft=0.0, prn="popped", prn_wear=0.0)
    parts.append(s.sheet(corn, lambda u, v: ((u - 0.5) * (w - 0.06), (v - 0.5) * (d - 0.06), max(z0 + 0.021, heap((u - 0.5) * w, (v - 0.5) * d) + 0.012 * math.sin(37 * u) * math.sin(29 * v))), 18, 11, (w, d), weight=1.5, prn=True))
    front = lambda x: max(z0 + 0.021, heap(x, -d / 2))  # noqa: E731
    parts.append(s.sheet(corn, lambda u, v: ((u - 0.5) * (w - 0.06), -d / 2 + 0.03, z0 + 0.02 + v * (front((u - 0.5) * w) - z0 - 0.02)), 18, 1, (w, 0.3), weight=1.5, prn=True))
    rear = lambda x: max(z0 + 0.021, heap(x, d / 2))  # noqa: E731
    parts.append(s.sheet(corn, lambda u, v: ((0.5 - u) * (w - 0.06), d / 2 - 0.03, z0 + 0.02 + v * (rear((0.5 - u) * w) - z0 - 0.02)), 18, 1, (w, 0.3), weight=1.0, prn=True))
    for x in (-1, 1):
        parts.append(s.sheet(corn, lambda u, v, x=x: (x * (w / 2 - 0.03), x * (u - 0.5) * (d - 0.06), z0 + 0.02 + v * (max(z0 + 0.021, heap(x * w / 2, x * (u - 0.5) * d)) - z0 - 0.02)), 11, 1, (d, 0.3), weight=1.2, prn=True))
    clones += popcorn(lambda x, y: max(z0 + 0.03, heap(x, y)) + 0.004, [(rng.uniform(-0.48, 0.48), rng.uniform(-0.28, 0.27)) for _ in range(34)], rng)
    clones += popcorn(lambda x, y: z0 + 0.03 + rng.random() * 0.24, [(rng.uniform(-0.46, 0.0), -d / 2 + 0.032) for _ in range(6)], rng)
    kettle = [(0, 1.29), (0.10, 1.295), (0.135, 1.33), (0.14, 1.42), (0.145, 1.425), (0.13, 1.42), (0.12, 1.33), (0, 1.32)]
    parts.append(s.turned(brushed(), kettle, 16, (0.22, 0.04, 0), weight=0.7))
    parts.append(s.box(brushed(), (0.20, 0.10, 0.05), (0.22, 0.04, 1.50), weight=0.5))
    for y in (-0.11, 0.19):
        parts.append(rod(black, (0.22, y, 1.40), (0.22, y * 0.6 + 0.016, 1.62), 0.014, 5, weight=0.3))
    parts.append(s.rope(black, [(0.36, 0.04, 1.42), (0.44, 0.04, 1.50)], 0.014, 5, weight=0.3))
    scoop = s.sheet(brushed(), lambda u, v: (0.30 + v * 0.16, -0.10 + 0.045 * math.cos(math.pi * (1 + u)), z0 + 0.085 + 0.04 * math.sin(math.pi * (1 + u)) + v * 0.02), 6, 2, (0.14, 0.16), weight=0.6)
    s.apply(scoop, "SOLIDIFY", thickness=0.004)
    parts += [scoop, rod(black, (0.45, -0.10, z0 + 0.09), (0.50, -0.09, z0 + 0.15), 0.022, 6, weight=0.4)]
    # The roof: a red and cream swept top with gold edges and the sign on two sides.
    parts.append(s.box(gold, (w + 0.08, d + 0.08, 0.04), (0, 0, z1), bevel=0.012, weight=0.5))
    parts.append(face("popcorn_sign", w + 0.02, 0.22, (0, -d / 2 - 0.02, z1 + 0.05), weight=2.2, thick=0.03))
    parts.append(face("popcorn_sign", w + 0.02, 0.22, (0, d / 2 + 0.02, z1 + 0.05), 180, weight=1.5, thick=0.03))
    for x in (-1, 1):
        parts.append(face("pop_stripes", d + 0.02, 0.18, (x * (w / 2 + 0.005), 0, z1 + 0.04), 90 * x, weight=1.0, thick=0.02))
    parts.append(s.box(red, (w, d, 0.19), (0, 0, z1 + 0.04), weight=0.2))
    level = [(1.0, 0.0), (0.88, 0.05), (0.56, 0.09), (0.36, 0.17), (0.30, 0.24)]
    for k in range(12):
        def lap(u, v, k=k):
            q = (k + u) / 12 * 4
            i, t = int(q) % 4, q - int(q)
            cs = ((-1, -1), (1, -1), (1, 1), (-1, 1))
            a, b = cs[i], cs[(i + 1) % 4]
            j = min(3, int(v * 4))
            f, z = (level[j][n] + (level[j + 1][n] - level[j][n]) * (v * 4 - j) for n in (0, 1))
            return (a[0] + (b[0] - a[0]) * t) * f * (w / 2 + 0.05), (a[1] + (b[1] - a[1]) * t) * f * (d / 2 + 0.05), z1 + 0.24 + z

        parts.append(s.sheet(p.gloss("red", p.RED) if k % 2 == 0 else p.gloss("cream", p.CREAM), lap, 1, 4, (0.3, 0.6), weight=0.6))
    parts.append(s.box(gold, (0.36, 0.26, 0.03), (0, 0, z1 + 0.47), bevel=0.008, weight=0.5))
    parts.append(ball(gold, 0.05, (0, 0, z1 + 0.54), 12, 7, weight=0.6))
    # Two boxes filled and never handed over.
    parts.append(s.box(gold, (0.34, 0.16, 0.02), (-0.33, -d / 2 - 0.10, 0.90), bevel=0.005, weight=0.6))
    for x in (-0.46, -0.20):
        parts.append(rod(gold, (x, -d / 2, 0.80), (x, -d / 2 - 0.15, 0.90), 0.014, 5, weight=0.3))
    for k, x in enumerate((-0.42, -0.27)):
        clones.append(("_popbox", (x, -d / 2 - 0.10, 0.92), -8 + 23 * k, (1, 1, 1)))
    return parts, clones


def pop_box():
    """A striped box of popcorn, 0.19 m tall and full."""
    rng, parts = random.Random(2), []
    parts.append(s.box(p.plastic("popbox", p.WHITE, "pop_box_face"), (0.105, 0.065, 0.15), taper=0.78, prn="front", weight=2.0))
    clones = popcorn(lambda x, y: 0.152 + 0.020 * (1 - (abs(x) / 0.05) ** 2), [(0.042 * math.cos(a) * r, 0.022 * math.sin(a) * r) for a, r in ((rng.uniform(0, TAU), rng.uniform(0.2, 1)) for _ in range(9))], rng)
    return parts, clones


def ice_cream_cart():
    """Big Drip's barrow. The body is 1.55 x 0.76 x 0.95 m; the cone on its right end is 2.32 m tall, and the
    awning over the rest clears 1.95 m."""
    pink, mint, cream = p.gloss("candy", (0.90, 0.36, 0.48)), p.gloss("mint", (0.34, 0.74, 0.58)), p.gloss("cream", p.CREAM)
    steel, white, parts, clones = brushed(), p.powder("white", p.WHITE), [], []
    w, d = 1.50, 0.70
    parts.append(s.box(cream, (w, d, 0.60), (0, 0, 0.30), bevel=0.05, seg=3, weight=0.5))
    parts.append(face("drip_front", w - 0.12, 0.52, (0, -d / 2 - 0.002, 0.34), weight=2.6))
    parts.append(face("drip_front", w - 0.12, 0.52, (0, d / 2 + 0.002, 0.34), 180, weight=1.4))
    for x in (-1, 1):
        parts.append(face("drip_side", d - 0.12, 0.50, (x * (w / 2 + 0.002), 0, 0.35), 90 * x, weight=1.5))
    parts.append(s.box(mint, (w + 0.04, d + 0.04, 0.05), (0, 0, 0.28), bevel=0.02, seg=2, weight=0.5))
    parts.append(s.box(mint, (w + 0.08, d + 0.08, 0.05), (0, 0, 0.90), bevel=0.02, seg=2, weight=0.6))
    # Two fat white wheels, a prop leg, a bar.
    for y in (-1, 1):
        parts += wheel(0.29, (0.42, y * (d / 2 + 0.07), 0.29), p.rubber("whitewall", (0.55, 0.54, 0.50)), pink, 8, 0.075, sides=20)
        parts.append(s.box(white, (0.05, 0.05, 0.28), (-0.58, y * 0.26, 0.0), weight=0.4))
        parts.append(s.box(p.rubber(), (0.08, 0.08, 0.02), (-0.58, y * 0.26, 0.0), weight=0.4))
        parts.append(s.turned(mint, [(0, 0), (0.08, 0), (0.07, 0.025), (0, 0.04)], 12, (0.42, y * (d / 2 + 0.10), 0.29), (90 if y < 0 else -90, 0, 0), weight=0.5))
    parts.append(rod(white, (0.42, -0.42, 0.29), (0.42, 0.42, 0.29), 0.03, 6, weight=0.3))
    parts.append(s.rope(pink, s.curve([(-0.74, -0.25, 0.80), (-0.92, -0.24, 0.90), (-0.97, -0.16, 0.93), (-0.97, 0.16, 0.93), (-0.92, 0.24, 0.90), (-0.74, 0.25, 0.80)], count=12), 0.03, 8, weight=0.5))
    # The freezer: six tubs under a glass, its lid slid half open.
    parts.append(s.box(steel, (0.90, 0.50, 0.012), (-0.24, 0.02, 0.945), weight=0.5))
    for y in (-0.25, 0.29):
        parts.append(s.box(steel, (0.92, 0.03, 0.10), (-0.24, y, 0.95), bevel=0.004, weight=0.5))
    for x in (-0.70, 0.22):
        parts.append(s.box(steel, (0.03, 0.56, 0.10), (x, 0.02, 0.95), bevel=0.004, weight=0.5))
    flavours = (((0.90, 0.30, 0.42), 1.0), ((0.24, 0.62, 0.42), 0.8), ((0.86, 0.72, 0.42), 1.0), ((0.14, 0.055, 0.025), 0.7), ((0.10, 0.36, 0.80), 1.0), ((0.92, 0.48, 0.06), 0.55))
    for k, (colour, full) in enumerate(flavours):
        x, y = -0.54 + 0.30 * (k % 3), -0.11 + 0.26 * (k // 3)
        ice = look(f"ice_{k}", None, colour, rough=0.45, patchy=0.22, patch=0.03, dirt=0.25, dirt_at=0.03, grime=tuple(c * 0.55 for c in colour), soft=0.0)
        parts.append(s.sheet(ice, lambda u, v, x=x, y=y, k=k, full=full: (x + (u - 0.5) * 0.27, y + (v - 0.5) * 0.23, 0.962 + 0.055 * full * (math.sin(math.pi * u) * math.sin(math.pi * v)) ** 0.5 + 0.010 * math.sin(u * 14 + k) * math.sin(v * 5 + k)), 8, 5, (0.27, 0.23), weight=1.0))
    parts.append(s.box(glass(), (0.50, 0.52, 0.006), (-0.44, 0.02, 1.052)))
    parts.append(s.box(steel, (0.02, 0.54, 0.016), (-0.19, 0.02, 1.050), weight=0.4))
    for q in ((-0.05, -0.02, 1.00),):  # the scoop, left standing in the vanilla
        parts += [ball(steel, 0.032, q, 8, 5, weight=0.6), rod(steel, q, (q[0] + 0.10, q[1] - 0.05, q[2] + 0.13), 0.016, 6, weight=0.5), rod(pink, (q[0] + 0.055, q[1] - 0.0275, q[2] + 0.07), (q[0] + 0.12, q[1] - 0.06, q[2] + 0.156), 0.028, 7, weight=0.5)]
    # Cones upside down in a stack, sprinkles, sauce.
    waffle = look("waffle", None, (0.62, 0.32, 0.10), rough=0.7, patchy=0.3, patch=0.02, worn=(0.80, 0.52, 0.22), wear=0.5, dirt=0.5, soft=0.0)
    for x, n in ((0.335, 6), (0.415, 4)):
        for k in range(n):
            parts.append(s.turned(waffle, [(0.030, 0), (0.032, 0.012), (0.006, 0.10), (0, 0.10)], 8, (x, 0.25, 0.95 + k * 0.03), weight=0.5))
    clones += [("_sauce", (0.33, -0.27, 0.95), 20, (0.35, 0.10, 0.03)), ("_sauce", (0.42, -0.24, 0.95), 80, (0.85, 0.06, 0.25))]
    parts.append(face("drip_prices", 0.26, 0.32, (-0.60, -0.335, 0.95), 0, -10, weight=2.4, thick=0.014, back=True))
    # The awning, a striped half barrel on four posts, over the freezer.
    for x in (-0.72, 0.24):
        for y in (-0.30, 0.30):
            parts.append(rod(white, (x, y, 0.94), (x, y, 2.02), 0.028, 8, weight=0.4))
    for k in range(6):
        a, b = -0.86 + k * 0.21, -0.86 + (k + 1) * 0.21
        c = cloth("candy", (0.90, 0.36, 0.48)) if k % 2 == 0 else cloth("cream", p.CREAM)
        parts.append(s.sheet(c, lambda u, v, a=a, b=b: (a + (b - a) * u, -0.50 * math.cos(math.pi * v), 2.02 + 0.24 * math.sin(math.pi * v) ** 0.8), 1, 10, (0.21, 1.3), weight=0.7, angle=60))
        for y in (-1, 1):
            parts.append(s.sheet(c, lambda u, v, a=a, b=b, y=y: (a + (b - a) * (u if y < 0 else 1 - u), y * 0.50, 2.02 - v * 0.12 * (0.45 + 0.55 * math.sin(math.pi * u))), 6, 1, (0.21, 0.12), weight=0.7))
    for x in (-0.85, 0.39):  # the bows its ends hang on, closed with cloth
        arc_ = [(x, -0.50 * math.cos(math.pi * k / 10), 2.02 + 0.24 * math.sin(math.pi * k / 10) ** 0.8) for k in range(11)]
        parts.append(s.rope(white, arc_, 0.02, 5, weight=0.4))
        parts.append(mesh(cloth("mint", (0.34, 0.74, 0.58)), arc_, [tuple(range(11))], 0.7))
    for y in (-0.30, 0.30):
        parts.append(rod(white, (-0.85, y, 2.02), (0.39, y, 2.02), 0.022, 6, weight=0.3))
    # The great cone, on its own stand at the right.
    at = (0.60, 0.0, 0.95)
    big = look("bigcone", None, (0.66, 0.33, 0.10), rough=0.42, patchy=0.12, patch=0.06, worn=(0.80, 0.52, 0.22), wear=0.4, dirt=0.5)
    parts.append(s.turned(pink, [(0.18, 0), (0.18, 0.03), (0.10, 0.07), (0.07, 0.13), (0, 0.13)], 16, at, weight=0.5))
    parts.append(s.turned(big, [(0.045, 0.08), (0.205, 0.70), (0.228, 0.71), (0.228, 0.76), (0.19, 0.76)], 20, at, weight=0.8))
    for way in (-1, 1):  # the waffle's ribs
        for k in range(8):
            line = [(0, 0, 0)] * 0 + [(at[0] + (0.047 + 0.160 * t) * math.cos(TAU * k / 8 + way * t * 1.5), at[1] + (0.047 + 0.160 * t) * math.sin(TAU * k / 8 + way * t * 1.5), at[2] + 0.08 + 0.62 * t) for t in np.linspace(0, 1, 7)]
            parts.append(s.rope(look("bigrib", None, (0.46, 0.20, 0.05), rough=0.5, dirt=0.3), line, 0.012, 3, weight=0.4, ends=False))
    for k, (r, z, c) in enumerate(((0.235, 0.86, (0.92, 0.36, 0.50)), (0.195, 1.09, (0.36, 0.78, 0.60)))):
        ice = p.gloss(f"scoop{k}", c)
        parts.append(ball(ice, r, (at[0], at[1], at[2] + z), 18, 10, weight=0.7))
        for j in range(9):  # the skirt where it was pressed on
            a = TAU * j / 9 + k
            parts.append(ball(ice, r * (0.24 + 0.07 * math.sin(j * 2.3 + k)), (at[0] + r * 0.86 * math.cos(a), at[1] + r * 0.86 * math.sin(a), at[2] + z - r * 0.52), 7, 4, weight=0.5))
    sauce_ = p.gloss("chocolate", (0.10, 0.03, 0.012))
    parts.append(s.sheet(sauce_, lambda u, v: tuple(np.array([at[0], at[1], at[2] + 1.09]) + 0.207 * np.array([math.sin(q := v * (0.95 + 0.32 * math.sin(TAU * u * 5) + 0.12 * math.sin(TAU * u * 3))) * math.cos(-TAU * u), math.sin(q) * math.sin(-TAU * u), math.cos(q)])), 30, 5, (1.0, 0.25), weight=0.7, wrap=False, uv=lambda u, v: (0.2 * v * math.cos(TAU * u), 0.2 * v * math.sin(TAU * u))))
    parts.append(ball(p.gloss("cherry", (0.62, 0.01, 0.02)), 0.055, (at[0], at[1], at[2] + 1.32), 12, 7, weight=0.7))
    parts.append(s.rope(p.powder("green", p.GREEN), s.curve([(at[0], at[1], at[2] + 1.36), (at[0] + 0.02, at[1], at[2] + 1.41), (at[0] + 0.07, at[1], at[2] + 1.44)], count=5), 0.010, 5, weight=0.4))
    rng = random.Random(9)
    for k in range(26):  # sprinkles in its top scoop
        a, b = rng.uniform(0, TAU), rng.uniform(1.0, 1.9)
        n = np.array([math.sin(b) * math.cos(a), math.sin(b) * math.sin(a), math.cos(b)])
        c = np.array([at[0], at[1], at[2] + 1.09]) + n * 0.197
        t = np.cross(n, (math.cos(k), math.sin(k), 0.4))
        t = t / np.linalg.norm(t) * 0.020
        parts.append(rod(p.plastic(f"sprinkle{k % 3}", (p.YELLOW, p.WHITE, p.RED)[k % 3]), tuple(c - t), tuple(c + t), 0.012, 4, weight=0.3))
    return parts, clones


# The rest ----------------------------------------------------------------------------------------------------------
def stool():
    return [s.turned(p.vinyl("red", p.RED), [(0.10, 0.44), (0.165, 0.445), (0.18, 0.465), (0.175, 0.49), (0.12, 0.502), (0, 0.505)], 16, weight=0.9),
            s.turned(p.chrome(), [(0.12, 0.425), (0.168, 0.43), (0.168, 0.45)], 16, weight=0.6),
            rod(p.powder("teal", p.TEAL), (0, 0, 0.0), (0, 0, 0.43), 0.05, 8, weight=0.5)]


def parasol_table():
    """A round table with four stools on its arms, 1.7 m across them, under a parasol 2.4 m across that
    clears 2.05 m."""
    teal, white, chrome, parts, clones = p.powder("teal", p.TEAL), p.gloss("tabletop", p.CREAM), p.chrome(), [], []
    parts.append(s.turned(white, [(0, 0.715), (0.44, 0.715), (0.46, 0.725), (0.46, 0.745), (0.445, 0.755), (0, 0.755)], 24, weight=1.0))
    parts.append(s.turned(p.gloss("red", p.RED), [(0.462, 0.722), (0.468, 0.728), (0.468, 0.742), (0.462, 0.748)], 24, weight=0.7))
    parts.append(s.turned(teal, [(0.30, 0), (0.30, 0.02), (0.08, 0.05), (0.045, 0.09), (0.045, 0.66), (0.14, 0.71)], 14, weight=0.7))
    for k in range(4):
        a = TAU * k / 4 + 0.62
        c, n = math.cos(a), math.sin(a)
        parts.append(s.rope(teal, s.curve([(0.04 * c, 0.04 * n, 0.30), (0.40 * c, 0.40 * n, 0.24), (0.68 * c, 0.68 * n, 0.24)], count=5), 0.045, 6, weight=0.5))
        clones.append(("_stool", (0.70 * c, 0.70 * n, 0.0), k * 40, (1, 1, 1)))
    parts.append(rod(p.powder("white", p.WHITE), (0, 0, 0.75), (0, 0, 2.62), 0.040, 10, weight=0.5))
    parts.append(s.turned(chrome, [(0.05, 0.755), (0.05, 0.775), (0.022, 0.80)], 12, weight=0.5))
    parts += canopy([cloth("teal", p.TEAL), cloth("cream", p.CREAM), cloth("orange", p.ORANGE), cloth("cream", p.CREAM)], 1.20, 2.20, 2.66, 8, 0.17, TAU / 16)
    parts += ribs(p.powder("white", p.WHITE), 1.20, 2.20, 2.66, 2.02, 8, TAU / 16)
    parts.append(s.turned(p.gloss("red", p.RED), [(0.05, 2.64), (0.03, 2.68), (0.045, 2.71), (0.03, 2.75), (0, 2.76)], 10, weight=0.6))
    # Salt, pepper, and the ring somebody's cup left.
    for x, c in ((0.13, brushed()), (0.19, p.powder("black", p.BLACK))):
        parts.append(s.turned(c, [(0.018, 0.755), (0.020, 0.80), (0.012, 0.825), (0, 0.828)], 8, (x, 0.10, 0), weight=0.6))
    return parts, clones


def food_tray():
    """Lunch, half eaten when the bell went: 0.42 x 0.31 m."""
    red, parts, clones, rng = p.plastic("tray", p.RED), [], [], random.Random(7)
    parts.append(s.box(red, (0.40, 0.29, 0.006), (0, 0, 0), weight=0.7))
    for x, y, w, d, t in ((0, -0.148, 0.42, 0.014, 0), (0, 0.148, 0.42, 0.014, 0), (-0.205, 0, 0.014, 0.30, 0), (0.205, 0, 0.014, 0.30, 0)):
        parts.append(s.box(red, (w, d, 0.022), (x, y, 0), bevel=0.005, weight=0.6))
    parts.append(s.box(p.printed("tray_liner", 0.7), (0.35, 0.25, 0.0015), (0.004, 0.0, 0.007), (0, 0, 3), prn="top", weight=1.6))
    parts += [s.move(q, (-0.07, -0.05, 0.012), (0, 0, 12)) for q in hot_dog(0.21, 0.030, 9, 7, bitten=True, weight=1.3)]
    boat = p.plastic("boat", p.WHITE, "pop_stripes")
    parts.append(s.box(boat, (0.12, 0.085, 0.045), (-0.09, 0.075, 0.009), (0, 0, -8), taper=0.75, prn="front", weight=1.3))
    for k in range(13):
        clones.append(("_fry", (-0.09 + rng.uniform(-0.04, 0.04), 0.075 + rng.uniform(-0.022, 0.022), 0.035), (rng.uniform(-38, 38), rng.uniform(-40, 40), rng.uniform(0, 180)), (1, rng.uniform(0.85, 1.05), 1)))
    for x, y, a in ((0.03, 0.085, 20), (0.045, 0.045, 75)):  # two that got away
        clones.append(("_fry", (x, y, 0.014), (90, 0, a), (1, 1, 1)))
    clones.append(("_cup", (0.135, 0.075, 0.009), 200, (1, 1, 1)))
    parts.append(s.turned(p.gloss("ketchup", KETCHUP), [(0.022, 0), (0.017, 0.005), (0.006, 0.008), (0, 0.008)], 9, (0.05, 0.10, 0.009), squash=(1.2, 0.8), weight=0.7))
    parts += [s.move(q, (0.115, -0.075, 0.008), (0, 0, 40)) for q in napkin(3)]
    return parts, clones


def napkin(seed, wide=0.11):
    """A paper napkin, screwed up and let go."""
    rng = np.random.default_rng(seed)
    a, b, c = rng.uniform(0, TAU, 3)
    return [s.sheet(cloth("napkin", (0.82, 0.81, 0.77)), lambda u, v: ((u - 0.5) * wide * (0.8 + 0.2 * math.sin(v * 5 + a)), (v - 0.5) * wide * (0.75 + 0.25 * math.sin(u * 6 + b)),
                    0.004 + 0.020 * abs(math.sin(u * 7 + a) * math.sin(v * 6 + b)) + 0.012 * u * v * (1 + math.sin(c))), 7, 7, (wide, wide), weight=0.7, angle=20)]


def food_litter():
    """Dropped in a hurry: a box of popcorn on its side with a trail out of it, a cup rolled away from its lid,
    two napkins, a lost fry. 1.1 m across, all under 0.1 m."""
    parts, clones, rng = [], [], random.Random(12)
    clones.append(("_popempty", (-0.30, 0.10, 0.033), (-90, 0, -118), (1, 1, 1)))
    for k in range(34):
        far = abs(rng.gauss(0, 0.17))
        a = math.radians(-28) + rng.gauss(0, 0.55)
        tone = rng.uniform(0.8, 1.0)
        clones.append(("_kernel", (-0.20 + far * math.cos(a) * 1.5, 0.04 + far * math.sin(a) * 1.5, -0.001), (0, 0, rng.uniform(0, 360)), (tone, tone, tone * 0.9)))
    paper, lid = cup(0.14, straw=False)
    parts.append(s.move(s.turned(p.plastic("inside", (0.10, 0.07, 0.04)), [(0.041, 0.128), (0, 0.128)], 14, weight=0.6), (0.34, 0.16, 0.040), (0, 90, 148)))
    parts += [s.move(paper, (0.34, 0.16, 0.040), (0, 90, 148)), s.move(lid, (0.20, 0.27, -0.128))]
    puddle = look("puddle", None, (0.045, 0.020, 0.012), rough=0.06, patchy=0.15, patch=0.05, dirt=0.0, soft=0.0)
    edge = [((0.13 + 0.035 * math.sin(3 * a + 1) + 0.02 * math.sin(5 * a)) * math.cos(a) + 0.40, (0.085 + 0.02 * math.sin(4 * a)) * math.sin(a) + 0.09) for a in np.linspace(0, TAU, 20, endpoint=False)]
    parts.append(mesh(puddle, [(x, y, 0.0025) for x, y in edge], [tuple(range(20))], 0.6))
    parts += [s.move(q, (0.02, -0.24, 0.0), (0, 0, 25)) for q in napkin(5, 0.13)] + [s.move(q, (-0.42, -0.14, 0.0), (0, 0, 80)) for q in napkin(8, 0.10)]
    clones.append(("_fry", (0.22, -0.12, 0.004), (90, 0, 33), (1, 0.9, 0.9)))
    return parts, clones


def menu_board():
    """Top Dog's wall menu, 0.98 x 1.32 m in its frame, the back at y = 0 and the foot at the origin."""
    red, gold, parts = p.wood("red", p.RED), p.gloss("yellow", p.YELLOW), []
    parts.append(s.box(p.powder("navy", p.NAVY), (0.94, 0.03, 1.26), (0, -0.015, 0.03), weight=0.3))
    parts.append(face("menu", 0.90, 1.20, (0, -0.034, 0.06), weight=2.4))
    for z in (0.0, 1.26):
        parts.append(s.box(red, (1.0, 0.06, 0.06), (0, -0.03, z), bevel=0.010, weight=0.7))
    for x in (-0.47, 0.47):
        parts.append(s.box(red, (0.06, 0.055, 1.20), (x, -0.0275, 0.06), bevel=0.010, weight=0.7))
    for x in (-0.3, 0.3):  # two brass lamps over it
        parts.append(s.rope(gold, s.curve([(x, -0.01, 1.30), (x, -0.06, 1.40), (x, -0.15, 1.42), (x, -0.20, 1.385)], count=7), 0.018, 6, weight=0.4))
        parts.append(s.turned(gold, [(0.02, -0.012), (0.06, -0.06), (0.065, -0.06), (0.025, -0.005), (0, 0)], 12, (x, -0.21, 1.39), (-28, 0, 0), weight=0.5))
    return parts


def drinks_vending():
    """The Fizzbang machine, 0.95 x 0.78 x 1.85 m."""
    red, dark, steel, white = p.powder("red", p.RED), p.powder("black", p.BLACK), brushed(), p.powder("white", p.WHITE)
    w, d, parts = 0.95, 0.72, []
    parts.append(s.box(red, (w, d, 1.76), (0, 0.03, 0.08), bevel=0.025, seg=2, weight=0.35))
    parts.append(s.box(dark, (w - 0.06, d - 0.08, 0.09), (0, 0.04, 0), weight=0.3))
    for x in (-1, 1):
        parts.append(face("fizz_side", d - 0.08, 1.60, (x * (w / 2 + 0.001), 0.03, 0.16), 90 * x, weight=1.1, thick=0.008))
    y = 0.03 - d / 2
    parts.append(s.box(p.powder("navy", p.NAVY), (0.92, 0.03, 1.72), (0, y - 0.005, 0.10), bevel=0.012, weight=0.4))
    parts.append(face("fizz_machine", 0.63, 1.33, (-0.115, y - 0.024, 0.45), weight=2.3, thick=0.02, bevel=0.006))
    for a, b, size in ((-0.115, 1.785, (0.66, 0.03, 0.022)), (-0.115, 0.425, (0.66, 0.03, 0.022))):
        parts.append(s.box(steel, size, (a, y - 0.03, b), bevel=0.004, weight=0.5))
    for x in (-0.442, 0.212):
        parts.append(s.box(steel, (0.022, 0.03, 1.36), (x, y - 0.03, 0.436), bevel=0.004, weight=0.5))
    # Buttons, the slot, the coin return, the lock, the flap.
    for k, c in enumerate((p.RED, p.GREEN, p.BLUE, p.YELLOW, p.RED, p.WHITE)):
        z = 1.66 - k * 0.085
        parts.append(s.box(steel, (0.17, 0.014, 0.068), (0.335, y - 0.026, z), bevel=0.004, weight=0.6))
        parts.append(s.box(p.plastic(f"button{k}", c), (0.15, 0.018, 0.05), (0.335, y - 0.034, z + 0.009), bevel=0.006, weight=0.7))
    parts.append(s.box(steel, (0.17, 0.018, 0.30), (0.335, y - 0.026, 0.80), bevel=0.006, weight=0.7))
    parts.append(s.box(dark, (0.010, 0.01, 0.045), (0.31, y - 0.040, 1.02), weight=0.5))
    parts.append(s.box(dark, (0.09, 0.01, 0.014), (0.345, y - 0.040, 0.97), weight=0.5))
    parts.append(s.box(p.plastic("lcd", (0.02, 0.10, 0.05)), (0.11, 0.008, 0.035), (0.335, y - 0.038, 0.905), weight=0.6))
    parts.append(s.turned(p.chrome(), [(0.022, 0), (0.022, 0.02), (0.012, 0.028), (0, 0.028)], 10, (0.335, y - 0.034, 0.855), (90, 0, 0), weight=0.6))
    parts.append(s.box(dark, (0.08, 0.012, 0.055), (0.335, y - 0.026, 0.66), bevel=0.004, weight=0.5))
    for a, z, size in ((0, 0.375, (0.62, 0.05, 0.03)), (0, 0.155, (0.62, 0.05, 0.03))):
        parts.append(s.box(steel, size, (-0.115, y - 0.035, z), bevel=0.006, weight=0.5))
    for x in (-0.41, 0.18):
        parts.append(s.box(steel, (0.03, 0.05, 0.23), (x, y - 0.035, 0.165), bevel=0.006, weight=0.5))
    parts.append(s.box(dark, (0.57, 0.01, 0.20), (-0.115, y - 0.022, 0.185), weight=0.3))
    parts.append(s.box(dark, (0.56, 0.012, 0.15), (-0.115, y - 0.058, 0.225), (14, 0, 0), bevel=0.003, weight=0.5))
    can = p.gloss("red", p.RED)  # one it gave and nobody took
    parts.append(s.move(s.turned(can, [(0.026, 0), (0.033, 0.008), (0.033, 0.108), (0.026, 0.118), (0, 0.116)], 12, weight=0.7), (-0.22, y - 0.045, 0.215), (0, 90, 12)))
    parts.append(s.box(white, (0.60, 0.012, 0.05), (0.0, 0.03 + d / 2, 0.3), weight=0.2))
    return parts


def fill(kit, want):
    add = Set(kit, want)
    add("_frank", lambda: [s.rope(frank_look(), [(x, 0, 0.012) for x in (-0.115, -0.105, -0.04, 0.04, 0.105, 0.115)], 0.028, 7, taper=[0.3, 0.85, 1, 1, 0.85, 0.3])])
    add("_kernel", kernel)
    add("_fry", fry)
    add("_sauce", sauce)
    add("_cup", cup)
    add("_dog", lambda: hot_dog(0.21, 0.030, 9, 7))
    add("_bun", lambda: [s.sheet(bun_look(), lambda u, v: (0.10 * (2 * u - 1), 0.031 * (e := max(0.05, 1 - abs(2 * u - 1) ** 3.5) ** 0.5) * math.cos(TAU * v), -0.026 * e * math.sin(TAU * v)), 8, 8, (0.2, 0.18), angle=70)])
    add("_popbox", pop_box)
    add("_popempty", lambda: [s.move(q, (0, 0, -0.075)) for q in (s.box(p.plastic("popbox", p.WHITE, "pop_box_face"), (0.105, 0.065, 0.15), taper=0.78, prn="front", weight=2.0),
                                                                            s.box(p.plastic("inside", (0.10, 0.07, 0.04)), (0.095, 0.055, 0.001), (0, 0, 0.1502), weight=0.6))])
    add("_stool", stool)
    for name, make in (("hot_dog_cart", hot_dog_cart), ("popcorn_cart", popcorn_cart), ("ice_cream_cart", ice_cream_cart), ("parasol_table", parasol_table), ("food_tray", food_tray),
                       ("food_litter", food_litter), ("menu_board", menu_board), ("drinks_vending", drinks_vending)):
        add(name, make)
