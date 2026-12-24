"""Playland's stall games and the prizes they give: soft toys, bottles, ducks, balloons, the high
striker, the prize wheel. The drawing and modelling helpers here also serve tools/park_props/arcade.py."""

from __future__ import annotations

import math
import os
import random
import sys

import bmesh
import bpy
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from lived_in import bake, looks
from lived_in import prints as pictures
from lived_in import shapes as s
from lived_in.looks import look
from park_props import palette as p

TAU = math.tau
pictures.FONTS.setdefault("marker", "apache/permanentmarker/PermanentMarker-Regular.ttf")

# How sharp each piece is next to the rest of its atlas.
CLOSE = {"teddy_giant": 0.55, "high_striker": 0.8, "prize_shelf": 0.75, "prize_wheel": 0.95, "duck_trough": 0.85, "hoop_board": 0.8,
         "balloon_board": 0.8, "_duck": 1.7, "_milk": 1.3, "_dart": 1.4, "_bulb": 1.2}

# Drawing ------------------------------------------------------------------------

INK, PAPER = "#1b1420", "#fff6e0"


class Art:
    """A picture drawn at twice its size and brought down, in the pixels of the finished one."""

    def __init__(self, w, h, back=(0, 0, 0, 0), k=2):
        self.w, self.h, self.k = w, h, k
        self.im = Image.new("RGBA", (w * k, h * k), back)
        self.pen = ImageDraw.Draw(self.im)

    def _p(self, points):
        return [(x * self.k, y * self.k) for x, y in points]

    def poly(self, points, fill, line=None, width=0):
        self.pen.polygon(self._p(points), fill=fill)
        if line:
            self.line([*points, points[0], points[1]], line, width)

    def line(self, points, fill, width=3):
        q = self._p(points)
        self.pen.line(q, fill=fill, width=max(1, int(width * self.k)), joint="curve")
        r = width * self.k / 2
        if width > 2:
            for x, y in (q[0], q[-1]):
                self.pen.ellipse((x - r, y - r, x + r, y + r), fill=fill)

    def oval(self, x, y, rx, ry, fill, line=None, width=0, turn=0.0):
        a = np.linspace(0, TAU, 40, endpoint=False)
        c, d = math.cos(turn), math.sin(turn)
        pts = [(x + rx * math.cos(t) * c - ry * math.sin(t) * d, y + rx * math.cos(t) * d + ry * math.sin(t) * c) for t in a]
        self.poly(pts, fill, line, width)

    def box(self, x0, y0, x1, y1, fill, line=None, width=0, r=0):
        self.pen.rounded_rectangle([v * self.k for v in (x0, y0, x1, y1)], r * self.k, fill=fill, outline=line, width=int(width * self.k))

    def fade(self, x0, y0, x1, y1, top, bottom):
        a, b = (np.array(looksrgb(c), float) for c in (top, bottom))
        n = max(1, int((y1 - y0) * self.k))
        t = np.linspace(0, 1, n)[:, None]
        rows = np.concatenate([a * (1 - t) + b * t, np.full((n, 1), 255.0)], 1)
        tile = Image.fromarray(np.repeat(rows[:, None], max(1, int((x1 - x0) * self.k)), 1).astype(np.uint8), "RGBA")
        self.im.paste(tile, (int(x0 * self.k), int(y0 * self.k)))

    def rays(self, x, y, n, fill, r=4000, turn=0.0, clip=None):
        for i in range(n):
            a, b = TAU * (i + turn) / n, TAU * (i + 0.5 + turn) / n
            self.poly([(x, y), (x + r * math.cos(a), y + r * math.sin(a)), (x + r * math.cos(b), y + r * math.sin(b))], fill)

    def star(self, x, y, r, fill, points=5, inner=0.45, line=None, width=0, turn=-0.25):
        pts = [(x + (r if i % 2 == 0 else r * inner) * math.cos(TAU * (i / (2 * points) + turn)),
                y + (r if i % 2 == 0 else r * inner) * math.sin(TAU * (i / (2 * points) + turn))) for i in range(2 * points)]
        self.poly(pts, fill, line, width)

    def dots(self, x0, y0, x1, y1, gap, r0, r1, fill):
        """Halftone, from r0 at the top to r1 at the foot."""
        rows = int((y1 - y0) / gap)
        for j in range(rows + 1):
            r = r0 + (r1 - r0) * j / max(1, rows)
            for i in range(int((x1 - x0) / gap) + 1):
                if r > 0.3:
                    self.oval(x0 + (i + 0.5 * (j % 2)) * gap, y0 + j * gap, r, r, fill)

    def text(self, x, y, words, size, fill, key="slab", line=None, width=0, wide=None, angle=0, shadow=None, drop=0.0, tall=1.0, arch=0.0):
        """Centred on (x, y); `wide` squeezes it to so many pixels, `arch` bends it upward."""
        k = self.k
        face = pictures.font(key, int(size * k))
        w = int(width * k)
        b = face.getbbox(words, stroke_width=w)
        pad = 4
        shape = (b[2] - b[0] + 2 * pad, b[3] - b[1] + 2 * pad)
        masks = []
        for stroke in ((w, 0) if w else (0,)):
            m = Image.new("L", shape, 0)
            ImageDraw.Draw(m).text((pad - b[0], pad - b[1]), words, 255, face, stroke_width=stroke)
            if wide or tall != 1.0:
                m = m.resize((int(wide * k) if wide else shape[0], int(shape[1] * tall)), Image.LANCZOS)
            if arch:
                a = np.asarray(m)
                lift = int(arch * k)
                bent = np.zeros((a.shape[0] + abs(lift), a.shape[1]), np.uint8)
                for c in range(a.shape[1]):
                    t = 2 * c / a.shape[1] - 1
                    o = int(abs(lift) * (t * t if lift > 0 else 1 - t * t))
                    bent[o:o + a.shape[0], c] = a[:, c]
                m = Image.fromarray(bent)
            masks.append(m.rotate(angle, expand=True, resample=Image.BICUBIC) if angle else m)
        at = int(x * k - masks[0].width / 2), int(y * k - masks[0].height / 2)
        if shadow:
            self.im.paste(Image.new("RGBA", masks[0].size, shadow), (at[0] + int(drop * k), at[1] + int(drop * k)), masks[0])
        if w:
            self.im.paste(Image.new("RGBA", masks[0].size, line), at, masks[0])
        self.im.paste(Image.new("RGBA", masks[-1].size, fill), at, masks[-1])

    def paste(self, other, x, y):
        im = other if isinstance(other, Image.Image) else other.im
        self.im.paste(im, (int(x * self.k), int(y * self.k)), im)

    def cutout(self, points):
        """Keeps only what is inside the outline."""
        m = Image.new("L", self.im.size, 0)
        ImageDraw.Draw(m).polygon(self._p(points), fill=255)
        a = np.asarray(self.im).copy()
        a[..., 3] = np.minimum(a[..., 3], np.asarray(m))
        self.im = Image.fromarray(a)
        self.pen = ImageDraw.Draw(self.im)

    def save(self, name):
        keep(self.im.resize((self.w, self.h), Image.LANCZOS), name)


def keep(image, name):
    """Written aside and moved in whole: both batches draw some of the same pictures."""
    part = pictures.OUT / f"{name}.{os.getpid()}.part"
    image.save(part, "PNG")
    os.replace(part, pictures.OUT / f"{name}.png")


def looksrgb(c):
    from PIL import ImageColor
    return ImageColor.getrgb(c)[:3] if isinstance(c, str) else c[:3]


def bear_face(a, x, y, r, fur="#c98544", light="#f4d7a6", line=INK):
    w = r * 0.07
    for sx in (-1, 1):
        a.oval(x + sx * r * 0.72, y - r * 0.68, r * 0.36, r * 0.36, fur, line, w)
        a.oval(x + sx * r * 0.72, y - r * 0.66, r * 0.19, r * 0.19, light)
    a.oval(x, y, r, r * 0.9, fur, line, w)
    a.oval(x, y + r * 0.3, r * 0.46, r * 0.36, light)
    a.oval(x, y + r * 0.14, r * 0.17, r * 0.11, line)
    a.line([(x, y + r * 0.2), (x, y + r * 0.36), (x - r * 0.2, y + r * 0.46)], line, w)
    a.line([(x, y + r * 0.36), (x + r * 0.2, y + r * 0.46)], line, w)
    for sx in (-1, 1):
        a.oval(x + sx * r * 0.4, y - r * 0.12, r * 0.11, r * 0.14, line)
        a.oval(x + sx * r * 0.4 - r * 0.03, y - r * 0.17, r * 0.04, r * 0.04, "#ffffff")


def duck_face(a, x, y, r, body="#ffcf1f", line=INK):
    """A rubber duck, side on, looking left."""
    w = r * 0.06
    a.poly([(x + r * 1.25, y - r * 0.15), (x + r * 0.7, y + r * 0.1), (x + r * 0.9, y + r * 0.6)], body, line, w)
    a.oval(x + r * 0.25, y + r * 0.45, r * 0.95, r * 0.55, body, line, w)
    a.oval(x - r * 0.3, y - r * 0.3, r * 0.52, r * 0.5, body, line, w)
    a.oval(x - r * 0.15, y + r * 0.1, r * 0.35, r * 0.18, body)
    a.poly([(x - r * 0.72, y - r * 0.38), (x - r * 1.16, y - r * 0.2), (x - r * 0.72, y - r * 0.06)], "#ff7a1a", line, w)
    a.oval(x - r * 0.42, y - r * 0.42, r * 0.1, r * 0.13, line)
    a.oval(x - r * 0.45, y - r * 0.46, r * 0.04, r * 0.04, "#ffffff")
    a.line([(x + r * 0.1, y + r * 0.35), (x + r * 0.35, y + r * 0.6), (x + r * 0.75, y + r * 0.4)], line, w)


# Modelling ----------------------------------------------------------------------


def weld(obj, angle=180):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-6)
    bm.to_mesh(obj.data)
    bm.free()
    s.smooth(obj, angle)
    return obj


def blob(look_, radii, at=(0, 0, 0), turn=(0, 0, 0), n=(14, 8), bumps=(), prn=False, tint=(1, 1, 1), weight=1.0, scale=1.0, warp=None):
    """A stuffed or moulded ball: `radii` along x, y, z, with bumps (direction, how much, how tight) on
    it. A print goes round it, its middle at the front and its foot at the bottom."""
    peaks = [(np.array(d, float) / np.linalg.norm(d), a, k) for d, a, k in bumps]

    def place(u, v):
        lon, lat = TAU * u + math.pi / 2, math.pi * (v - 0.5)
        d = np.array([math.cos(lat) * math.cos(lon), math.cos(lat) * math.sin(lon), math.sin(lat)])
        r = 1 + sum(a * math.exp(k * (float(d @ c) - 1)) for c, a, k in peaks)
        q = d * r * np.array(radii)
        return warp(q) if warp else q

    big = max(radii)
    return s.move(weld(s.sheet(look_, place, n[0], n[1], (TAU * big, math.pi * big), tint, weight, prn=prn, wrap=True)), at, turn, scale)


def tube(look_, points, d, taper, sides=8, **more):
    obj = s.rope(look_, s.curve(points, count=len(taper)), d, sides, taper=taper, **more)
    s.smooth(obj, 180)
    return obj


def rod(look_, a, b, d, sides=8, **more):
    return s.rope(look_, [a, b], d, sides, **more)


def ring(centre, r, axis="z", n=12, squash=1.0):
    out = []
    for a in np.linspace(0, TAU, n, endpoint=False):
        c, d = r * math.cos(a), r * math.sin(a) * squash
        out.append(np.array(centre) + np.array({"x": (0, c, d), "y": (c, 0, d), "z": (c, d, 0)}[axis]))
    return np.array(out)


def quad(look_, a, b, c, d, prn=None, weight=1.0, tint=(1, 1, 1), n=(1, 1), bulge=0.0):
    """One face, its corners from bottom left round to the right as its viewer sees it. `prn` is the part
    of the picture on it (u0, v0, u1, v1), or True for all; `bulge` swells it like a tube's glass."""
    a, b, c, d = (np.array(q, float) for q in (a, b, c, d))
    normal = np.cross(b - a, d - a)
    normal /= np.linalg.norm(normal)

    def place(u, v):
        return (a * (1 - u) + b * u) * (1 - v) + (d * (1 - u) + c * u) * v + normal * bulge * (1 - (2 * u - 1) ** 2) * (1 - (2 * v - 1) ** 2)

    obj = s.sheet(look_, place, n[0], n[1], (np.linalg.norm(b - a), np.linalg.norm(d - a)), tint, weight, prn=bool(prn))
    if prn and prn is not True:
        u0, v0, u1, v1 = prn
        for loop in obj.data.uv_layers["prn"].data:
            loop.uv = (u0 + (u1 - u0) * loop.uv[0], v0 + (v1 - v0) * loop.uv[1])
    return obj


def stamp(obj, rect, facing="front", least=0.3):
    """Lays the look's picture on every face that looks that way: `rect` is the picture's place there
    (left, bottom, right, top), in metres across and up as its viewer sees it."""
    axis, sign, across, up = {"front": (1, -1, (0, 1), 2), "back": (1, 1, (0, -1), 2), "right": (0, 1, (1, 1), 2),
                              "left": (0, -1, (1, -1), 2), "top": (2, 1, (0, 1), 1)}[facing]
    mesh = obj.data
    layer = mesh.uv_layers["prn"]
    x0, y0, x1, y1 = rect
    for face in mesh.polygons:
        if face.normal[axis] * sign > least:
            for li in face.loop_indices:
                co = mesh.vertices[mesh.loops[li].vertex_index].co
                layer.data[li].uv = ((co[across[0]] * across[1] - x0) / (x1 - x0), (co[up] - y0) / (y1 - y0))
    return obj


def side(look_, outline, x, thick, out, rect=None, weight=1.0, tint=(1, 1, 1)):
    """An upright panel cut to `outline` (y, z) with its outer face at `x`, looking along `out` (-1 or 1).
    `rect` lays the picture on it, front edge first (y0, z0, y1, z1) as if seen from the right."""
    obj = s.plate(look_, [(y, z) for y, z in outline], thick, tint=tint, weight=weight)
    mesh = obj.data
    for v in mesh.vertices:
        y, z, t = v.co
        v.co = (x - out * (thick - t), y, z)
    if out < 0:
        mesh.flip_normals()
    mesh.update()
    if rect:
        y0, z0, y1, z1 = rect
        layer = mesh.uv_layers["prn"]
        for face in mesh.polygons:
            if face.normal.x * out > 0.9:
                for li in face.loop_indices:
                    co = mesh.vertices[mesh.loops[li].vertex_index].co
                    layer.data[li].uv = ((co.y - y0) / (y1 - y0), (co.z - z0) / (z1 - z0))
    s.smooth(obj, 30)
    return obj


def no_back(obj, axis=1, sign=1):
    """Drops the faces that look that way: against a wall, or into a body."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.normal_update()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal[axis] * sign > 0.95], context="FACES")
    bm.to_mesh(obj.data)
    bm.free()
    return obj


def stadium(long, wide, n=16):
    """The outline of a long tub with round ends, counter-clockwise from the middle of its back."""
    r, half = wide / 2, (long - wide) / 2
    pts = [(0.0, r), (-half * 0.5, r)]
    pts += [(-half + r * math.cos(a), r * math.sin(a)) for a in np.linspace(math.pi / 2, 1.5 * math.pi, n)]
    pts += [(-half * 0.5, -r), (0, -r), (half * 0.5, -r)]
    pts += [(half + r * math.cos(a), r * math.sin(a)) for a in np.linspace(-math.pi / 2, math.pi / 2, n)]
    pts += [(half * 0.5, r)]
    return np.array(pts)


def loft(look_, outline, profile, prn=False, weight=1.0, tint=(1, 1, 1), angle=40, bumps=None):
    """A closed outline carried up through `profile`: (metres out from it, height). Its picture runs all
    the way round, the seam at the back."""
    pts = np.array(outline, float)
    pts = np.vstack([pts, pts[:1]])
    n = len(pts) - 1
    tangent = np.roll(pts[:-1], -1, 0) - np.roll(pts[:-1], 1, 0)
    normal = np.stack([tangent[:, 1], -tangent[:, 0]], 1)
    normal /= np.linalg.norm(normal, axis=1)[:, None]
    normal = np.vstack([normal, normal[:1]])
    run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
    up = np.concatenate([[0], np.cumsum([math.dist(a, b) for a, b in zip(profile, profile[1:])])])
    verts = [(*(pts[i] + normal[i] * o), z + (bumps(i, j) if bumps else 0)) for j, (o, z) in enumerate(profile) for i in range(n + 1)]
    faces, uvs, prints = [], [], []
    for j in range(len(profile) - 1):
        for i in range(n):
            corners = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            faces.append([b * (n + 1) + a for a, b in corners])
            uvs += [(run[a], up[b]) for a, b in corners]
            prints += [(run[a] / run[-1], up[b] / up[-1]) for a, b in corners]
    mesh = bpy.data.meshes.new("loft")
    mesh.from_pydata([tuple(map(float, v)) for v in verts], [], faces)
    mesh.uv_layers.new(name="src").data.foreach_set("uv", np.array(uvs, np.float32).ravel())
    if prn:
        mesh.uv_layers.new(name="prn").data.foreach_set("uv", np.array(prints, np.float32).ravel())
    obj = s.finish(s.link(mesh), look_, tint, weight, angle=angle)
    return weld(obj, angle)


# Light --------------------------------------------------------------------------


def lit(name, colour=None, prn=None, rough=0.25):
    """A lamp or a lit picture: it also goes into the batch's glow map."""
    return look(f"lit_{name}", None, colour or (0.8, 0.8, 0.8), rough=rough, patchy=0.0, dirt=0.0, prn=prn, prn_wear=0.0, prn_rough=rough, soft=0.0)


def shining(kit, energy):
    """Bakes what `lit` looks show into a glow map and puts it on the batch's material."""
    bake_all, export = kit.bake, kit.export

    def bake_glow(preview=False):
        bake_all(preview)
        size = (768 if preview else kit.size) // 2
        name = f"{kit.name}_glow"
        image = bpy.data.images.new(name, size, size, alpha=False)
        for slot in kit.solid.material_slots:
            tree, on = slot.material.node_tree, slot.material.name.startswith("lit_")
            bake.passes(slot.material, "diff")
            out = next(n for n in tree.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output)
            out.inputs[0].links[0].from_node.inputs["Strength"].default_value = (0.3 if "dim" in slot.material.name else 1.0) if on else 0.0
            target = tree.nodes.new("ShaderNodeTexImage")
            target.image = image
            tree.nodes.active = target
        bake.cycles(4)
        bpy.context.scene.render.bake.margin = 2
        s.active(kit.solid)
        bpy.ops.object.bake(type="EMIT")
        image.filepath_raw = str(bake.OUT / f"{name}.jpg")
        image.file_format = "JPEG"
        image.save(quality=92)

    def export_glow():
        export()
        path, folder = bake.OUT / f"{kit.name}.tres", f"res://assets/props/{bake.OUT.name}/"
        text = path.read_text()
        text = text.replace("\n[resource]", f'[ext_resource type="Texture2D" path="{folder}{kit.name}_glow.jpg" id="9"]\n\n[resource]', 1)
        path.write_text(text + f'emission_enabled = true\nemission_energy_multiplier = {energy}\nemission_texture = ExtResource("9")\n')
        bake.once(bake.OUT / f"{kit.name}_glow.jpg.import", bake.IMPORT_TEXTURE.format(bc7="false", normal=0))

    kit.bake, kit.export = bake_glow, export_glow
    return kit


class Shop:
    """Adds pieces to a kit. A sheet shows clones too, dyed, and leaves out the parts pieces are made of."""

    def __init__(self, kit, want):
        self.kit, self.want, self.made = kit, want, {}
        self.look = "--sheet" in sys.argv

    def add(self, name, make, clones=()):
        clones = list(clones)
        if not self.look:
            self.kit.piece(name, make() if callable(make) else make, clones)
            return
        self.made[name] = (make, clones)
        for q in make if isinstance(make, list) else ():
            q.hide_render = True
        if not name.startswith("_") and self.want(name):
            shown = self.whole(name)
            print(f"[games] {name}: {sum(s.triangles(q) for q in shown)} triangles in all, {len(shown)} parts", flush=True)
            self.kit.piece(name, shown)

    def whole(self, name):
        parts, clones = self.made[name]
        if callable(parts):
            parts = parts()
            self.made[name] = (parts, clones)
        for q in parts:
            q.hide_render = True
        out = [s.copy(q) for q in parts]
        for q in out:
            q.hide_render = False
        for other, at, turn, tint in clones:
            turn = (0, 0, turn) if isinstance(turn, (int, float)) else turn
            for q in self.whole(other):
                s.move(q, at, turn)
                if not isinstance(tint, dict) and tuple(tint) != (1, 1, 1) and q.data.materials[0].name not in looks.SHARED:
                    q.data.materials[0] = dyed(q.data.materials[0], tint)
                out.append(q)
        return out


def dyed(material, tint):
    name = f"{material.name} {tint}"
    if name[:60] in bpy.data.materials:
        return bpy.data.materials[name[:60]]
    new = material.copy()
    new.name = name[:60]
    tree = new.node_tree
    shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
    dye = tree.nodes.new("ShaderNodeVectorMath")
    dye.operation = "MULTIPLY"
    socket = shader.inputs["Base Color"]
    if socket.is_linked:
        tree.links.new(socket.links[0].from_socket, dye.inputs[0])
    else:
        dye.inputs[0].default_value = socket.default_value[:3]
    dye.inputs[1].default_value = tint
    tree.links.new(dye.outputs[0], socket)
    return new


# Soft toys ----------------------------------------------------------------------

BROWN, ROSE, SKY, HONEY = (0.46, 0.21, 0.07), (1.0, 0.27, 0.45), (0.14, 0.42, 0.95), (1.0, 0.62, 0.08)


def fur(name, colour, prn=None, size=0.13):
    return look(f"fur_{name}{prn or ''}", "knitted_fleece", colour, chroma=0.0, contrast=0.75, size=size, rough=0.97, bump=1.8, patchy=0.13, patch=0.03,
                dirt=0.75, dirt_at=0.035, grime=tuple(0.22 * c for c in colour), soft=0.0, prn=prn, prn_wear=0.0, prn_rough=0.95)


def satin(name="satin", colour=(0.82, 0.82, 0.80)):
    return look(name, None, colour, rough=0.38, patchy=0.12, patch=0.02, dirt=0.5, dirt_at=0.012, grime=tuple(c * 0.2 for c in colour), soft=0.0)


def button():
    return look("button", None, (0.012, 0.010, 0.012), rough=0.12, patchy=0.0, dirt=0.0, soft=0.001)


def thread(name="thread", colour=(0.035, 0.018, 0.014)):
    return look(name, None, colour, rough=0.7, patchy=0.2, patch=0.004, dirt=0.0, soft=0.0)


def teddy(k=1.0, roll=5.0, nod=10.0, splay=(0.0, 0.0), fine=0.86, turnout=(8, 26), chub=1.0, weight=1.0):
    """A sitting bear 0.45 k tall as (fur, trims, ribbon): a stuffed pear of a body, a wide head hanging a
    little, arms gone limp, legs out in front with sewn pads."""
    pile, pale, inner = fur("body", (0.80, 0.80, 0.80), "seam_body"), fur("pale", (0.84, 0.68, 0.45), "seam_muzzle"), fur("pad", (0.84, 0.68, 0.45))
    head_fur, arm_fur = fur("head", (0.80, 0.80, 0.80), "seam_head"), fur("limb", (0.80, 0.80, 0.80))

    def n(a, b):
        return max(6, int(round(a * fine))), max(4, int(round(b * fine)))

    coat, trim, tie = [], [], []
    coat.append(blob(pile, (0.098 * chub, 0.084 * chub, 0.118), (0, 0.022, 0.122), (-6, 0, 0), n(16, 10), prn=True,
                     bumps=[((0, -1, -0.45), 0.20, 2.2), ((0, 0, 1), -0.16, 3.0), ((0, 0.6, -0.8), 0.10, 4), ((0.8, -0.2, -0.6), 0.07, 5), ((-0.8, -0.2, -0.6), 0.10, 5)]))
    # The head, modelled about its own middle, then hung on the neck.
    head, face = [], []
    head.append(blob(head_fur, (0.100, 0.086, 0.086), n=n(18, 12), prn=True,
                     bumps=[((0.85, -0.45, -0.45), 0.12, 6), ((-0.85, -0.45, -0.45), 0.12, 6), ((0, -0.9, 0.55), 0.05, 7), ((0.42, -0.85, 0.16), -0.09, 26),
                            ((-0.42, -0.85, 0.16), -0.09, 26), ((0, 0, 1), -0.05, 6)]))
    face.append(blob(pale, (0.050, 0.044, 0.038), (0, -0.074, -0.024), (8, 0, 0), n(12, 8), prn=True,
                     bumps=[((0, -1, -0.95), -0.10, 14), ((0.6, -0.8, -0.35), 0.08, 9), ((-0.6, -0.8, -0.35), 0.08, 9)]))
    face.append(blob(satin("nose", (0.022, 0.011, 0.010)), (0.0195, 0.012, 0.0125), (0, -0.1135, -0.0045), (-14, 0, 0), n(8, 5), weight=1.5,
                     bumps=[((0.9, -0.1, 0.7), 0.25, 5), ((-0.9, -0.1, 0.7), 0.25, 5)]))
    for sx in (-1, 1):
        ear = [blob(head_fur, (0.040, 0.019, 0.040), n=n(10, 7), weight=0.8), blob(inner, (0.028, 0.012, 0.028), (0, -0.0115, -0.002), n=n(8, 5), weight=0.8)]
        for q in ear:
            s.move(q, (sx * 0.079, 0.004, 0.071), (-4, sx * 34, sx * -16))
        head.append(ear[0])
        face.append(ear[1])
        eye = s.turned(button(), [(0.0118, -0.004), (0.0125, 0.001), (0.0105, 0.0038), (0.0085, 0.0024), (0, 0.0022)], max(8, int(12 * fine)), weight=2.2)
        s.move(eye, (0, 0, 0), (90, 0, 0))
        cross = [rod(thread("white_thread", (0.75, 0.72, 0.66)), (-0.0035, -0.0034, dz), (0.0035, -0.0034, -dz), 0.0017, 3) for dz in (-0.0035, 0.0035)] if fine > 0.7 else []
        for q in [eye, *cross]:
            s.move(q, (sx * 0.0385, -0.0795, 0.018), (-8, 0, sx * 24))
            face.append(q)
    neck = (0, 0.010, 0.232)
    for group, to in ((head, coat), (face, trim)):
        for q in group:
            to.append(s.move(s.move(q, (0, -0.012, 0.086)), neck, (nod, roll, roll * 0.6)))
    for sx, drop, out in ((-1, 0.0, turnout[0]), (1, 0.012, turnout[1])):
        a = splay[0 if sx < 0 else 1]
        arm = [(sx * 0.066, 0.012, 0.214), (sx * 0.108, -0.004, 0.186), (sx * (0.134 + a), -0.030, 0.132 + a), (sx * (0.137 + a), -0.066, 0.088 - drop + 1.6 * a)]
        coat.append(tube(arm_fur, arm, 0.066, [0.55, 0.95, 1.04, 1.02, 1.08, 1.06, 0.92, 0.48], max(6, int(9 * fine))))
        trim.append(blob(inner, (0.021, 0.009, 0.025), tuple(np.array(arm[2]) * 0.3 + np.array(arm[3]) * 0.7 + (-sx * 0.0275, -0.010, -0.004)), (-20, 0, sx * -72), n(8, 5), weight=0.8))
        c, d = math.cos(math.radians(out)), math.sin(math.radians(out))
        hip, foot = np.array([sx * 0.056, -0.012, 0.050]), None
        foot = hip + np.array([sx * d * 0.168, -c * 0.168, 0.004])
        leg = [hip, hip + (foot - hip) * 0.4 + (0, 0, 0.004), hip + (foot - hip) * 0.8, foot]
        coat.append(tube(arm_fur, leg, 0.086, [0.8, 1.06, 1.08, 1.0, 0.95, 1.0, 0.6], max(6, int(10 * fine))))
        paw = [blob(arm_fur, (0.045, 0.030, 0.056), (0, 0, 0.012), n=n(11, 7), weight=0.9), blob(inner, (0.032, 0.013, 0.041), (0, -0.0225, 0.012), n=n(10, 6), weight=0.9)]
        for q, to in zip(paw, (coat, trim)):
            to.append(s.move(q, tuple(foot), (-10, 0, sx * out)))
    # The ribbon round its neck, tied in front.
    ribbon = satin()
    band = [np.array(q) + (0, 0.012, 0) for q in ring((0, 0, 0.226), 0.058, n=max(8, int(14 * fine)), squash=0.9)]
    tie.append(s.rope(ribbon, band, 0.028, 5, closed=True, flat=0.45))
    knot = np.array((0.004, -0.062, 0.213))
    for sx in (-1, 1):
        tie.append(blob(ribbon, (0.036, 0.013, 0.022), tuple(knot + (sx * 0.034, -0.004, 0.003)), (0, sx * -12, sx * 16), n(9, 6),
                        bumps=[((-sx, 0, 0), -0.5, 3), ((sx, 0, 0.8), 0.12, 8), ((sx, 0, -0.8), 0.12, 8)]))
        tie.append(s.sheet(ribbon, lambda u, v, sx=sx: knot + (sx * (0.004 + 0.034 * v) + (u - 0.5) * (0.014 + 0.012 * v), -0.008 - 0.016 * v + 0.003 * math.sin(5 * v + sx), -0.006 - 0.058 * v - 0.010 * v * abs(2 * u - 1)),
                           2, 3, (0.025, 0.06)))
        back = s.copy(tie[-1])
        back.data.flip_normals()
        tie.append(back)
    tie.append(blob(ribbon, (0.012, 0.010, 0.014), tuple(knot + (0, -0.006, 0)), n=n(7, 5)))
    for q in coat + trim + tie:
        s.move(q, scale=k)
        q["weight"] = q["weight"] * weight
    return coat, trim, tie


def tiny(name, *more):
    """Eyes and mouth drawn on a small toy."""
    return fur(name, (0.80, 0.80, 0.80), f"face_{name}", size=0.10)


def bunny():
    """0.32 m tall with its ears up."""
    f, plain = tiny("bunny"), fur("limb", (0.80, 0.80, 0.80))
    out = [blob(plain, (0.062, 0.055, 0.070), (0, 0.01, 0.066), n=(9, 6), bumps=[((0, -1, -0.4), 0.15, 3)]),
           blob(f, (0.060, 0.054, 0.054), (0, -0.006, 0.168), (6, 0, 0), (12, 8), prn=True, bumps=[((0.7, -0.5, -0.5), 0.14, 6), ((-0.7, -0.5, -0.5), 0.14, 6)])]
    out.append(tube(plain, [(-0.024, 0.006, 0.205), (-0.036, 0.012, 0.262), (-0.044, 0.004, 0.318)], 0.034, [0.7, 1.1, 1.15, 0.5], 6, flat=0.55))
    out.append(tube(plain, [(0.024, 0.006, 0.205), (0.042, 0.010, 0.268), (0.062, -0.020, 0.268), (0.070, -0.030, 0.232)], 0.034, [0.7, 1.1, 1.15, 1.0, 0.5], 6, flat=0.55))
    for sx in (-1, 1):
        out.append(blob(plain, (0.026, 0.044, 0.022), (sx * 0.042, -0.062, 0.021), (0, 0, sx * 14), (8, 5)))
        out.append(tube(plain, [(sx * 0.048, 0, 0.118), (sx * 0.074, -0.022, 0.078), (sx * 0.066, -0.05, 0.062)], 0.032, [0.7, 1.05, 0.55], 6))
    return out


def octopus():
    """0.24 m across, legs every way."""
    out = [blob(tiny("octopus"), (0.075, 0.070, 0.078), (0, 0, 0.105), (4, 0, 0), (12, 8), prn=True, bumps=[((0, 0, 1), 0.10, 3), ((0, 0, -1), -0.2, 3)])]
    plain = fur("limb", (0.80, 0.80, 0.80))
    for i in range(7):
        a = TAU * (i + 0.5) / 7 - math.pi / 2
        c, d, lift = math.cos(a), math.sin(a), 0.02 + 0.02 * (i % 3 == 1)
        out.append(tube(plain, [(0.030 * c, 0.030 * d, 0.052), (0.080 * c, 0.080 * d, 0.022), (0.118 * c - 0.01 * d, 0.118 * d + 0.01 * c, lift)], 0.040, [1.1, 1.0, 0.8, 0.4], 5))
    return out


def penguin():
    """0.25 m tall; its coat takes the dye, its shirt less so."""
    out = [blob(tiny("penguin"), (0.070, 0.062, 0.120), (0, 0, 0.122), n=(12, 9), prn=True, bumps=[((0, 0, 1), -0.05, 3), ((0, -0.7, -0.7), 0.10, 3)])]
    felt = satin("felt_orange", (0.90, 0.24, 0.02))
    out.append(blob(felt, (0.017, 0.026, 0.009), (0, -0.066, 0.176), n=(7, 4)))
    for sx in (-1, 1):
        out.append(blob(felt, (0.030, 0.042, 0.010), (sx * 0.034, -0.042, 0.010), (0, 0, sx * 16), (7, 4)))
        out.append(blob(fur("limb", (0.80, 0.80, 0.80)), (0.012, 0.028, 0.056), (sx * 0.074, -0.004, 0.118), (12, sx * -22, 0), (7, 5)))
    return out


def banana():
    """A grinning banana 0.36 m tall, standing on its end."""
    path = [(0.030, 0.02, 0.012), (-0.012, 0, 0.08), (-0.026, 0, 0.17), (-0.008, 0, 0.255), (0.036, 0, 0.315), (0.056, 0, 0.352)]
    skin = look("banana", None, (0.92, 0.60, 0.05), rough=0.9, patchy=0.1, patch=0.04, dirt=0.4)
    out = [tube(skin, path, 0.098, [0.40, 0.85, 1.05, 1.08, 1.02, 0.80, 0.34, 0.20], 7)]
    for sx in (-1, 1):
        out.append(blob(satin("eye_white", (0.85, 0.85, 0.82)), (0.017, 0.010, 0.022), (-0.018 + sx * 0.017, -0.044, 0.228), n=(8, 5)))
        out.append(blob(button(), (0.007, 0.005, 0.010), (-0.016 + sx * 0.017, -0.053, 0.225), n=(6, 4)))
    out.append(tube(thread(), [(-0.048, -0.045, 0.186), (-0.020, -0.056, 0.168), (0.012, -0.046, 0.188)], 0.006, [0.6, 1, 1, 0.6], 4))
    for sx, tip in ((-1, (-0.115, -0.02, 0.21)), (1, (0.088, -0.03, 0.10))):
        out.append(tube(thread(), [(-0.03 + sx * 0.04, 0, 0.15), ((-0.03 + tip[0]) / 2 + sx * 0.03, 0, 0.14), tip], 0.012, [1, 1, 1, 1], 4))
        out.append(blob(satin("eye_white", (0.85, 0.85, 0.82)), (0.017, 0.013, 0.017), tip, n=(7, 5)))
    return out


def ball():
    return [blob(p.plastic("ball", (0.8, 0.8, 0.8), "beach_ball", rough=0.25), (0.105, 0.105, 0.105), (0, 0, 0.105), (18, 22, 0), (14, 8), prn=True)]


def toy_box(which):
    """A boxed toy, its picture on the front and round the sides."""
    w, d, h = ((0.20, 0.11, 0.26), (0.26, 0.10, 0.18))[which]
    card = p.printed(("box_robot", "box_dino")[which], 0.4)
    return [s.box(card, (w, d, h), bevel=0.002, prn="front"), s.box(p.plastic("box_lid", (0.75, 0.05, 0.05) if which else (0.05, 0.12, 0.55)), (w + 0.002, d + 0.002, 0.018), (0, 0, h - 0.017), weight=0.7)]


def rubber_duck(number, fine=1.0):
    """0.13 m long, its number on both sides."""
    skin = p.plastic("duck", (0.95, 0.60, 0.02), f"duck_{number}", rough=0.24)
    beak = p.plastic("beak", (0.95, 0.20, 0.01), rough=0.3)
    n = lambda a, b: (max(7, int(a * fine)), max(4, int(b * fine)))  # noqa: E731
    return [blob(skin, (0.045, 0.062, 0.037), (0, 0, 0.034), n=n(10, 6), prn=True, bumps=[((0, 0.85, 0.65), 0.50, 9), ((0, -0.7, 0.5), 0.12, 5), ((0, 0, -1), -0.15, 3)]),
            blob(p.plastic("duck", (0.95, 0.60, 0.02), "duck_face", rough=0.24), (0.031, 0.031, 0.030), (0, -0.036, 0.088), n=n(9, 6), prn=True),
            blob(beak, (0.017, 0.018, 0.0065), (0, -0.068, 0.082), (8, 0, 0), n(8, 4), bumps=[((0, -1, 0.4), 0.15, 6)])]


# Stall games --------------------------------------------------------------------


def milk_bottle():
    tin = p.gloss("milk", (0.82, 0.81, 0.77), "milk_band", wear=0.4)
    return [s.turned(tin, [(0, 0.004), (0.040, 0.0), (0.044, 0.006), (0.044, 0.105), (0.040, 0.128), (0.024, 0.160), (0.022, 0.188), (0.027, 0.192), (0.027, 0.206), (0.022, 0.208), (0.019, 0.200), (0, 0.199)], 14, prn=(0.0, 0.208, 1.0))]


def milk_plinth():
    drum = p.gloss("drum", (0.80, 0.78, 0.72), "milk_drum")
    top = p.wood("plinth_top", (0.60, 0.05, 0.04))
    return [s.turned(drum, [(0.250, 0.02), (0.250, 0.170)], 28, prn=(0.02, 0.17, 1.0)),
            s.turned(top, [(0.262, 0.0), (0.262, 0.022), (0.250, 0.024)], 28), s.turned(top, [(0.250, 0.166), (0.268, 0.170), (0.270, 0.190), (0.262, 0.196), (0, 0.196)], 28),
            blob(look("softball", "brown_leather", (0.78, 0.74, 0.62), chroma=0.0, contrast=0.4, size=0.3, rough=0.6, dirt=0.3, prn="ball_seam", prn_wear=0.1), (0.044,) * 3, (0.165, -0.135, 0.240), (20, 40, 0), (12, 8), prn=True)]


def ring_crate():
    """The crate the bottles stand in, and the rings people threw."""
    side_, inner = p.wood("ring_red", (0.66, 0.035, 0.03), "ring_side"), p.wood("ring_floor", (0.42, 0.30, 0.17))
    end = p.wood("ring_yellow", (0.88, 0.50, 0.04))
    w, d, h = 1.22, 0.86, 0.20
    out = [s.box(inner, (w - 0.04, d - 0.04, 0.03), (0, 0, 0.03))]
    for sy, turn in ((-1, 0), (1, 180)):
        out.append(s.box(side_, (w, 0.022, h), (0, sy * (d / 2 - 0.011), 0), (0, 0, turn), 0.003, prn="front"))
    for sx in (-1, 1):
        out.append(s.box(end, (0.022, d - 0.044, h + 0.03), (sx * (w / 2 - 0.011), 0, 0), bevel=0.003))
        for sy in (-1, 1):
            out.append(s.box(end, (0.05, 0.05, h + 0.05), (sx * (w / 2 - 0.03), sy * (d / 2 - 0.03), 0), bevel=0.005, seg=1))
    return out


BOTTLE_INK = [(0.03, 0.42, 0.10), (0.02, 0.16, 0.66), (0.72, 0.03, 0.03), (0.86, 0.36, 0.02), (0.03, 0.42, 0.10), (0.02, 0.36, 0.42)]


def ring_bottle():
    glass = look("bottle_glass", None, (0.80, 0.80, 0.80), rough=0.07, patchy=0.05, patch=0.05, dirt=0.35, dirt_at=0.03, prn="soda_label", prn_wear=0.05, prn_rough=0.2, soft=0.0)
    return [s.turned(glass, [(0.038, 0.0), (0.038, 0.130), (0.030, 0.158), (0.0150, 0.192), (0.0145, 0.240), (0.018, 0.241), (0.018, 0.253), (0, 0.250)], 7, prn=(0, 0.254, 1.0), angle=60)]


def toss_ring():
    return [s.rope(p.plastic("ring", (0.82, 0.82, 0.80), rough=0.3), ring((0, 0, 0), 0.050, n=11), 0.012, 4, closed=True)]


def ring_clones():
    rng = random.Random(4)
    out = []
    nx, ny = 8, 5
    for i in range(nx):
        for j in range(ny):
            at = (-0.525 + 0.15 * i, -0.32 + 0.16 * j, 0.06)
            out.append(("_ring_bottle", at, rng.uniform(0, 360), BOTTLE_INK[(i * 5 + j * 2 + (i * j) % 3) % 6]))
    dye = [(1, 0.08, 0.06), (1, 0.8, 0.05), (0.1, 0.9, 0.35), (1, 0.2, 0.6), (1, 1, 1)]
    for k, (i, j, z, tip) in enumerate(((2, 1, 0.232, 8), (6, 3, 0.226, -10), (4, 3, 0.240, -6), (7, 0, 0.236, 14))):
        out.append(("_toss_ring", (-0.525 + 0.15 * i + 0.012, -0.32 + 0.16 * j, z), (tip, 6, 0), dye[k]))
    for k, (x, y, z, tx, ty) in enumerate(((-0.27, 0.13, 0.235, 25, 14), (0.20, -0.20, 0.24, -30, 10), (0.47, 0.20, 0.232, 12, -28), (-0.40, -0.13, 0.237, -20, -18), (0.07, 0.07, 0.24, 32, 0))):
        out.append(("_toss_ring", (x, y, z + 0.02), (tx, ty, 0), dye[(k * 2 + 1) % 5]))
    return out


def trough():
    out_ = stadium(1.90, 0.70)
    skirt, lip = p.gloss("tub", (0.80, 0.78, 0.70), "duck_skirt"), p.gloss("tub_lip", p.RED)
    parts = [loft(p.gloss("tub_foot", (0.02, 0.10, 0.42)), out_, [(-0.05, 0.0), (-0.05, 0.10)], weight=0.6),
             loft(skirt, out_, [(-0.05, 0.10), (-0.005, 0.105), (0.0, 0.74)], prn=True, weight=1.1),
             loft(lip, out_, [(0.0, 0.735), (0.045, 0.745), (0.055, 0.785), (0.045, 0.825), (0.010, 0.835), (-0.010, 0.82), (-0.012, 0.79)]),
             loft(p.gloss("tub_in", (0.02, 0.30, 0.62)), out_, [(-0.012, 0.795), (-0.016, 0.70)], weight=0.6)]
    water = look("pool", None, (0.012, 0.27, 0.46), rough=0.06, patchy=0.15, patch=0.08, dirt=0.0, prn="duck_water", prn_wear=0.0, prn_rough=0.06, soft=0.0, wrinkle=0.35)
    parts.append(loft(water, out_, [(-0.010, 0.752), (-0.075, 0.752), (-0.14, 0.752), (-0.205, 0.752)], prn=True, angle=180,
                      bumps=lambda i, j: 0.005 * math.sin(i * 2.1 + j * 1.7)))
    inner = stadium(1.90 - 0.41, 0.70 - 0.41)
    parts.append(loft(p.gloss("tub_isle", p.YELLOW), inner, [(0.012, 0.72), (0.006, 0.80), (-0.012, 0.812), (-0.030, 0.808)], weight=0.9))
    top = s.plate(p.gloss("isle_top", (0.80, 0.78, 0.70), "duck_isle"), [tuple(q) for q in stadium(1.90 - 0.46, 0.70 - 0.46)], 0.02, (0, 0, 0.79), weight=1.1)
    parts.append(stamp(top, (-0.72, -0.12, 0.72, 0.12), "top", 0.9))
    # Two hooks on sticks laid across the end.
    stick = p.wood("stick", (0.62, 0.40, 0.18))
    for a, b in (((0.40, -0.35, 0.842), (0.92, 0.17, 0.842)), ((-0.93, -0.06, 0.838), (-0.36, 0.30, 0.846))):
        parts.append(rod(stick, a, b, 0.013, 6))
        a, b = np.array(a), np.array(b)
        way = (a - b) / np.linalg.norm(a - b)
        parts.append(s.rope(p.chrome(), s.curve([a, a + way * 0.05, a + way * 0.075 + (0, 0, 0.018), a + way * 0.05 + (0, 0, 0.034)], count=6), 0.005, 4))
    return parts


def duck_clones():
    path = stadium(1.90 - 0.215, 0.70 - 0.215, 24)
    path = np.vstack([path, path[:1]])
    run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
    rng, out, dye = random.Random(7), [], {3: (1.0, 0.36, 0.6)}
    at = 0.05
    for k in range(14):
        at += run[-1] / 14 * (1 + rng.uniform(-0.18, 0.18)) if k else 0
        t = at % run[-1]
        x, y = (np.interp(t, run, path[:, i]) for i in (0, 1))
        x2, y2 = (np.interp((t + 0.02) % run[-1], run, path[:, i]) for i in (0, 1))
        way = math.degrees(math.atan2(y2 - y, x2 - x)) + 90 + rng.uniform(-22, 22)
        out.append((f"_duck_{(7, 13, 42)[k % 3]}", (x, y, 0.738 + rng.uniform(-0.004, 0.004)), (rng.uniform(-4, 4), rng.uniform(-5, 5), way), dye.get(k, (1, 1, 1))))
    return out


BALLOON_INK = [(0.86, 0.03, 0.03), (0.02, 0.22, 0.90), (1.0, 0.62, 0.02), (0.02, 0.60, 0.22), (1.0, 0.14, 0.46), (0.36, 0.08, 0.75), (1.0, 0.30, 0.02)]


def balloon_board():
    """Hangs with its back to the wall, its foot at its origin."""
    parts = [no_back(s.box(p.wood("dart_board", (0.72, 0.60, 0.42), "dart_board"), (1.92, 0.03, 1.42), (0, -0.015, 0.04), prn="front"))]
    frame = p.wood("dart_frame", p.BLUE)
    for z in (0.0, 1.45):
        parts.append(no_back(s.box(frame, (2.0, 0.06, 0.05), (0, -0.03, z), bevel=0.006)))
    for sx in (-1, 1):
        parts.append(no_back(s.box(frame, (0.05, 0.055, 1.40), (sx * 0.975, -0.0275, 0.05), bevel=0.006)))
    return parts


def balloon():
    skin = look("balloon", None, (0.82, 0.82, 0.82), rough=0.16, patchy=0.03, dirt=0.35, dirt_at=0.03, soft=0.0)
    return [blob(skin, (0.066, 0.058, 0.076), (0, -0.058, -0.082), (8, 0, 0), (8, 5), bumps=[((0, 0, 1), 0.16, 26), ((0, 0, -1), 0.06, 2)]),
            s.turned(skin, [(0.010, 0.0), (0.004, 0.008), (0, 0.009)], 5, (0, -0.045, 0.002), (-20, 0, 0))]


def scrap():
    """What a dart leaves: a torn skin hanging from its pin."""
    skin = look("balloon", None, (0.82, 0.82, 0.82))
    edge = [(-0.010, 0.004), (0.004, 0.008), (0.012, -0.012), (0.030, -0.034), (0.016, -0.046), (0.020, -0.072), (0.002, -0.052), (-0.014, -0.078), (-0.016, -0.046), (-0.034, -0.040), (-0.016, -0.016)]
    return [s.plate(skin, edge, 0.004, (0, -0.002, 0), (90, 0, 0))]


def dart():
    """Stuck in at its origin, pointing away from the thrower."""
    steel, flight = p.steel(), p.plastic("flight", (0.82, 0.82, 0.80))
    parts = [rod(steel, (0, 0, 0), (0, -0.035, 0.001), 0.0035, 4), rod(look("dart_brass", None, (0.62, 0.40, 0.12), rough=0.3, metal=0.9), (0, -0.034, 0.001), (0, -0.085, 0.004), 0.010, 6),
             rod(flight, (0, -0.085, 0.004), (0, -0.150, 0.008), 0.005, 4)]
    for turn in (0, 90):
        parts.append(s.move(s.box(flight, (0.044, 0.045, 0.0016), (0, 0, -0.0008)), (0, -0.135, 0.007), (-3, turn, 0)))
    return parts


def balloon_clones():
    rng, out = random.Random(12), []
    popped = {(2, 1), (5, 0), (5, 1), (7, 2), (9, 3), (3, 3), (0, 2)}
    for i in range(11):
        for j in range(5):
            x, z = -0.84 + 0.168 * i, 0.49 + 0.205 * j
            tint = BALLOON_INK[(i * 3 + j * 5 + (i * j) % 2) % 7]
            if (i, j) in popped:
                out.append(("_scrap", (x, -0.030, z), (0, rng.uniform(-14, 14), 0), tint))
            else:
                out.append(("_balloon", (x + rng.uniform(-0.008, 0.008), -0.026, z), (0, rng.uniform(-9, 9), rng.uniform(-10, 10)), tint))
    for x, z, up, across, tint in ((-0.50, 0.63, 10, 8, (1, 0.05, 0.05)), (0.005, 0.59, 16, -12, (0.05, 0.3, 1)), (0.35, 0.83, 6, 14, (1, 0.05, 0.05)), (-0.31, 1.17, 20, -6, (1, 0.6, 0.02)), (0.79, 0.62, 18, 4, (0.05, 0.3, 1))):
        out.append(("_dart", (x, -0.026, z), (up, 0, across), tint))
    return out


def hoop_board():
    """One board for two hoops: the easy ring, and the small high one the big prizes hang on."""
    board = p.wood("hoop_back", (0.80, 0.78, 0.72), "hoop_board")
    parts = [no_back(s.box(board, (1.76, 0.035, 1.16), (0, -0.0175, 0.02), bevel=0.004, prn="front"))]
    edge = p.powder("hoop_edge", p.NAVY)
    for sx in (-1, 1):
        parts.append(no_back(s.box(edge, (0.03, 0.055, 1.20), (sx * 0.895, -0.0275, 0), bevel=0.005)))
    for z in (0, 1.17):
        parts.append(no_back(s.box(edge, (1.76, 0.055, 0.03), (0, -0.0275, z), bevel=0.005)))
    for x, z, r in ((-0.40, 0.44, 0.215), (0.46, 0.60, 0.150)):
        iron = p.gloss("hoop", (0.95, 0.16, 0.01), wear=0.5)
        middle = np.array((x, -0.045 - 0.09 - r, z))
        parts += [no_back(s.box(iron, (0.15, 0.014, 0.12), (x, -0.042, z - 0.085), bevel=0.003)), s.rope(iron, ring(middle, r, n=20), 0.019, 7, closed=True)]
        for sx in (-1, 1):
            parts.append(rod(iron, (x + sx * 0.05, -0.045, z - 0.004), (x + sx * 0.055, middle[1] + r * 0.96, z), 0.014, 5))
            parts.append(rod(iron, (x + sx * 0.05, -0.045, z - 0.070), (x + sx * 0.055, middle[1] + r * 0.96, z - 0.006), 0.010, 5))
        cord = look("net_cord", None, (0.72, 0.70, 0.64), rough=0.95, patchy=0.2, patch=0.02, dirt=0.2)
        n, rows = 8, [(1.0, -0.006), (0.86, -0.085), (0.70, -0.17), (0.60, -0.25), (0.64, -0.32)]
        for i in range(n):
            for way in (1, -1):
                pts = [middle + (r * k * math.cos(TAU * (i + way * 0.5 * j) / n), r * k * math.sin(TAU * (i + way * 0.5 * j) / n), dz * r / 0.215) for j, (k, dz) in enumerate(rows)]
                parts.append(s.rope(cord, pts, 0.0065, 3, ends=False, weight=0.6))
    return parts


def bulb():
    """A sign lamp on a face that looks forward."""
    return [s.turned(p.powder("cap", (0.55, 0.40, 0.12)), [(0.021, 0.0), (0.021, 0.006), (0.016, 0.008)], 7, turn=(90, 0, 0), weight=0.6),
            s.turned(lit("bulb", (1.0, 0.72, 0.34)), [(0.015, 0.006), (0.018, 0.018), (0.012, 0.031), (0, 0.035)], 7, turn=(90, 0, 0), angle=180)]


def striker():
    red, yellow, navy = p.gloss("striker_red", p.RED), p.gloss("striker_yellow", p.YELLOW), p.gloss("striker_navy", p.NAVY)
    parts = [s.box(p.wood("deck", (0.60, 0.04, 0.03)), (0.92, 1.26, 0.11), (0, -0.22, 0), bevel=0.012), s.box(p.steel(), (0.94, 0.02, 0.035), (0, -0.855, 0.075), weight=0.6)]
    plank = p.wood("deck_top", (0.66, 0.40, 0.17))
    for i in range(7):
        parts.append(s.box(plank, (0.115, 1.20, 0.014), (-0.366 + 0.122 * i, -0.22, 0.108), bevel=0.003, weight=0.8))
    # The pad on its lever, and the bumper you hit.
    parts += [s.turned(p.steel(), [(0.19, 0.118), (0.19, 0.150), (0.165, 0.156)], 20, (0, -0.52, 0)), s.turned(p.rubber(), [(0.165, 0.15), (0.158, 0.186), (0.140, 0.198), (0, 0.200)], 20, (0, -0.52, 0)),
              s.box(red, (0.09, 0.36, 0.045), (0, -0.22, 0.12), bevel=0.006)]
    x = s.turned(p.gloss("pad_mark", p.YELLOW, wear=0.6), [(0.06, 0.2005), (0, 0.202)], 14, (0, -0.52, 0))
    parts.append(x)
    # The tower.
    face = p.gloss("scale", (0.82, 0.80, 0.72), "striker_scale", wear=0.05)
    y = 0.14
    parts.append(s.box(navy, (0.50, 0.15, 3.42), (0, y + 0.04, 0.12), bevel=0.008, weight=0.55))
    parts.append(quad(face, (-0.215, y - 0.0385, 0.16), (0.215, y - 0.0385, 0.16), (0.215, y - 0.0385, 3.50), (-0.215, y - 0.0385, 3.50), True, weight=1.15))
    for sx in (-1, 1):
        parts.append(s.box(yellow, (0.045, 0.05, 3.42), (sx * 0.2375, y - 0.045, 0.12), bevel=0.008, weight=0.7))
        parts.append(rod(p.chrome(), (sx * 0.030 - 0.145, y - 0.056, 0.14), (sx * 0.030 - 0.145, y - 0.056, 3.44), 0.012, 6, weight=0.6))
        parts.append(rod(p.powder("strut", p.NAVY), (sx * 0.20, y + 0.10, 1.55), (sx * 0.38, 0.38, 0.10), 0.035, 6, weight=0.6))
    parts.append(s.box(p.gloss("chaser", p.RED), (0.10, 0.03, 0.075), (-0.145, y - 0.072, 1.02), bevel=0.008, seg=2))
    # The sign and the bell.
    sign = [(-0.40, 0.0), (0.40, 0.0), (0.44, 0.14), (0.36, 0.27), (0.22, 0.32), (0.14, 0.42), (0, 0.47), (-0.14, 0.42), (-0.22, 0.32), (-0.36, 0.27), (-0.44, 0.14)]
    top = s.plate(p.gloss("striker_sign", p.RED, "striker_sign"), sign, 0.06, turn=(90, 0, 0), at=(0, 0, 0), bevel=0.005)
    parts.append(s.move(stamp(top, (-0.44, 0.0, 0.44, 0.47), "front", 0.9), (0, y + 0.075, 3.53)))
    gold = look("bell", None, (0.80, 0.52, 0.16), rough=0.16, metal=1.0, patchy=0.1, patch=0.04, dirt=0.3)
    parts.append(s.turned(gold, [(0.012, 0.055), (0.05, 0.05), (0.075, 0.030), (0.088, 0.004), (0.098, -0.006), (0.090, -0.006), (0.066, 0.02), (0, 0.035)], 18, (0, y - 0.095, 3.485)))
    parts.append(s.box(navy, (0.05, 0.12, 0.03), (0, y - 0.05, 3.53), weight=0.6))
    # The mallet somebody leaned on the tower.
    handle = rod(p.wood("mallet", (0.62, 0.36, 0.14)), (0, 0, 0.05), (0, 0, 0.92), 0.034, 8)
    head = s.turned(p.gloss("mallet_head", (0.95, 0.42, 0.02), wear=0.5), [(0, -0.135), (0.070, -0.135), (0.078, -0.120), (0.078, 0.120), (0.070, 0.135), (0, 0.135)], 14, (0, 0, 0.075), (0, 90, 0))
    band = [s.turned(p.steel(), [(0.080, -0.012), (0.080, 0.012)], 14, (dx, 0, 0.075), (0, 90, 0), weight=0.5) for dx in (-0.10, 0.10)]
    parts += [s.move(q, (0.335, -0.14, 0.120), (-17, -5, 24)) for q in [handle, head, *band]]
    return parts


def striker_clones():
    out = [("_bulb", (sx * 0.2375, 0.07, 0.36 + 0.40 * k), 0, (1, 1, 1)) for k in range(8) for sx in (-1, 1)]
    return out + [("_bulb", (x, 0.150, 3.53 + z), 0, (1, 1, 1)) for x, z in ((-0.40, 0.14), (0.40, 0.14), (-0.30, 0.265), (0.30, 0.265), (-0.115, 0.39), (0.115, 0.39))]


WHEEL = (0.0, -0.10, 1.20)


def wheel():
    red, navy, gold = p.gloss("wheel_red", p.RED), p.gloss("wheel_navy", p.NAVY), p.gloss("wheel_gold", p.GOLD, rough=0.2)
    parts = []
    disc = s.turned(p.gloss("wheel_face", (0.82, 0.80, 0.72), "prize_wheel", wear=0.0), [(0.660, 0.0), (0.660, 0.028), (0, 0.030)], 32, turn=(90, 0, 0), angle=30)
    stamp(disc, (-0.66, -0.66, 0.66, 0.66), "front", 0.8)
    parts.append(s.move(disc, WHEEL))
    parts.append(s.turned(navy, [(0, 0.0), (0.660, 0.0)], 32, WHEEL, (90, 0, 0), weight=0.35))
    parts[-1].data.flip_normals()
    x, y, z = WHEEL
    parts.append(s.rope(gold, ring((x, y - 0.016, z), 0.672, "y", 32), 0.044, 6, closed=True))
    parts.append(s.turned(gold, [(0.115, 0.0), (0.110, 0.020), (0.070, 0.034), (0.052, 0.060), (0, 0.072)], 18, (x, y - 0.029, z), (90, 0, 0)))
    for k in range(16):
        a = TAU * (k + 0.5) / 16 + 0.1
        q = (x + 0.612 * math.cos(a), y - 0.028, z + 0.612 * math.sin(a))
        parts.append(rod(p.chrome(), q, (q[0], q[1] - 0.045, q[2]), 0.012, 5))
    # Post, pointer, foot.
    parts.append(s.box(red, (0.14, 0.07, 1.86), (0, 0.055, 0.10), bevel=0.010))
    parts.append(rod(p.steel(), (0, 0.05, z), (0, y, z), 0.06, 8, weight=0.5))
    head = s.plate(p.gloss("wheel_top", p.YELLOW), [(-0.11, 0.10), (0.11, 0.10), (0.11, 0.02), (0.0, -0.035), (-0.11, 0.02)], 0.20, turn=(90, 0, 0), bevel=0.006)
    parts.append(s.move(head, (0, 0.05, 1.905)))
    parts.append(s.plate(p.gloss("pointer", p.RED), [(-0.032, 0.0), (0.032, 0.0), (0.008, -0.105), (-0.008, -0.105)], 0.014, (0, -0.155, 1.905), (90, 0, 0), bevel=0.003))
    foot = s.box(p.wood("wheel_foot", (0.80, 0.78, 0.72), "wheel_foot"), (1.02, 0.50, 0.34), (0, 0.02, 0.02), bevel=0.010, prn="front", taper=1.0)
    parts += [foot, s.box(red, (1.08, 0.56, 0.035), (0, 0.02, 0.355), bevel=0.008), s.box(navy, (1.08, 0.56, 0.06), (0, 0.02, 0), bevel=0.008)]
    for sx in (-1, 1):
        parts.append(rod(red, (sx * 0.055, 0.075, 0.95), (sx * 0.34, 0.075, 0.37), 0.045, 6, weight=0.7))
    return parts


def wheel_clones():
    x, y, z = WHEEL
    return [("_bulb", (sx * 0.075, -0.150, 1.955), 0, (1, 1, 1)) for sx in (-1, 1)] + [("_bulb", (-0.42 + 0.21 * k, -0.262, 0.374), 0, (1, 1, 1)) for k in range(5)]


SHELVES = (0.10, 0.62, 1.00, 1.33)


def shelf():
    frame, back = p.wood("shelf_frame", (0.72, 0.03, 0.028)), p.wood("shelf_back", (0.80, 0.78, 0.72), "shelf_stripes")
    parts = [no_back(s.box(back, (1.92, 0.015, 1.52), (0, 0.205, 0.06), prn="front", weight=0.55))]
    for sx in (-1, 1):
        parts.append(s.box(frame, (0.04, 0.43, 1.66), (sx * 0.98, 0, 0), bevel=0.005, weight=0.6))
    for z in SHELVES:
        parts.append(s.box(frame, (1.92, 0.40, 0.025), (0, 0.0, z - 0.025), weight=0.6))
        parts.append(s.box(p.wood("shelf_edge", p.YELLOW), (1.92, 0.02, 0.05), (0, -0.208, z - 0.04), bevel=0.004, weight=0.8))
    parts.append(s.box(frame, (1.92, 0.36, 0.06), (0, 0.0, 0), weight=0.4))
    sign = [(-1.0, 0.0), (1.0, 0.0), (1.0, 0.13), (0.60, 0.20), (0.0, 0.235), (-0.60, 0.20), (-1.0, 0.13)]
    top = s.plate(p.gloss("shelf_sign", p.BLUE, "shelf_sign"), sign, 0.035, turn=(90, 0, 0), bevel=0.004, weight=1.2)
    parts.append(s.move(stamp(top, (-1.0, 0.0, 1.0, 0.235), "front", 0.9), (0, -0.185, 1.565)))
    return parts


TOY_INK = {"pink": (1.0, 0.24, 0.48), "blue": (0.10, 0.36, 0.95), "teal": (0.03, 0.72, 0.60), "yellow": (1.0, 0.66, 0.08), "purple": (0.46, 0.16, 0.88), "green": (0.22, 0.75, 0.10),
           "white": (1, 0.98, 0.94), "orange": (1.0, 0.32, 0.04), "grey": (0.34, 0.38, 0.48), "brown": (0.52, 0.25, 0.09), "red": (0.9, 0.05, 0.05)}


def shelf_clones():
    t, w = TOY_INK, (1, 1, 1)
    a, b, c, d = SHELVES
    out = [("teddy_pink", (-0.70, 0.02, a), 8, w), ("teddy_yellow", (0.72, 0.02, a), -9, w), ("_ball", (-0.36, 0.05, a), 80, w), ("_octopus", (-0.16, -0.03, a), 12, t["blue"]),
           ("_ball", (0.18, -0.02, a), 20, w), ("_box_robot", (0.39, 0.09, a), -8, w), ("_box_robot", (0.42, -0.06, a), 6, w)]
    row = [(b, [("_octopus", -0.80, "purple", 10), ("_bunny", -0.56, "pink", 6), ("_penguin", -0.35, "blue", -8), ("_box_dino", -0.08, None, 4), ("_ted_small", 0.18, "brown", 9), ("_octopus", 0.45, "teal", -12), ("_banana", 0.68, None, 6), ("_bunny", 0.86, "white", -10)]),
           (c, [("_ted_small", -0.84, "green", 14), ("_octopus", -0.60, "yellow", -4), ("_ball_small", -0.42, None, 0), ("_penguin", -0.22, "grey", 12), ("_octopus", 0.05, "orange", 5), ("_bunny_flat", 0.31, "teal", -6), ("_ted_small", 0.55, "pink", 7), ("_box_dino", 0.80, None, -9)]),
           (d, [("_penguin", -0.82, "teal", 6), ("_duck_7", -0.62, None, 20), ("_duck_13", -0.48, None, -15), ("_duck_42", -0.34, None, 8), ("_ball_small", -0.14, None, 60), ("_bunny", 0.12, "blue", -7), ("_duck_13", 0.32, None, 5), ("_duck_7", 0.45, None, -24), ("_ball_small", 0.64, None, 130), ("_ted_small", 0.85, "purple", -12)])]
    for z, toys in row:
        for k, (name, x, ink, turn) in enumerate(toys):
            out.append((name, (x, 0.02 + 0.03 * (k % 3) - 0.03, z), turn, t[ink] if ink else w))
    return [q for q in out if q[0] != "_bunny_flat"] + [("_ball", (0.31, 0.03, c), 75, w)]


def scaled(parts, k, weight=1.0):
    for q in parts:
        s.move(q, scale=k)
        q["weight"] = q["weight"] * weight
    return parts


def toys(shop, weight=0.8):
    """The small prizes other pieces are packed with."""
    def small(make, *a, k=1.0, **b):
        return lambda: scaled(make(*a, **b), k, weight)

    shop.add("_bunny", small(bunny))
    shop.add("_octopus", small(octopus))
    shop.add("_penguin", small(penguin))
    shop.add("_banana", small(banana))
    shop.add("_ball", small(ball))
    shop.add("_ball_small", small(ball, k=0.72))
    shop.add("_box_robot", small(toy_box, 0))
    shop.add("_box_dino", small(toy_box, 1))
    shop.add("_ted_small", lambda: [q for group in teddy(0.58, -6, 8, fine=0.42, weight=weight * 0.9) for q in group])


def fill(kit, want):
    shining(kit, 1.6)
    shop = Shop(kit, want)
    white = (1, 1, 1)
    for which, more in (("a", {}), ("b", {"roll": -7.0, "nod": 15.0, "splay": (0.022, 0.0), "turnout": (24, 12), "chub": 1.05})):
        coat, trim, tie = teddy(**more)
        shop.add(f"_ted_{which}", coat)
        shop.add(f"_ted_{which}_trim", trim)
        shop.add(f"_ted_{which}_tie", tie)
    for name, which, ink, ribbon in (("brown", "a", BROWN, (0.90, 0.03, 0.04)), ("pink", "b", ROSE, (1.0, 0.95, 0.90)), ("blue", "a", SKY, (1.0, 0.62, 0.02)), ("yellow", "b", HONEY, (0.03, 0.22, 0.90))):
        shop.add(f"teddy_{name}", [], [(f"_ted_{which}", (0, 0, 0), 0, ink), (f"_ted_{which}_trim", (0, 0, 0), 0, white), (f"_ted_{which}_tie", (0, 0, 0), 0, ribbon)])
    coat, trim, tie = teddy(1.5 / 0.45, 6.0, 13.0, splay=(0.0, 0.02), fine=1.25, turnout=(14, 24), chub=1.12)
    shop.add("_giant", coat)
    shop.add("_giant_trim", trim + giant_heart())
    shop.add("_giant_tie", tie)
    shop.add("teddy_giant", [], [("_giant", (0, 0, 0), 0, (0.80, 0.42, 0.20)), ("_giant_trim", (0, 0, 0), 0, white), ("_giant_tie", (0, 0, 0), 0, (0.06, 0.26, 0.95))])
    toys(shop)
    for number in (7, 13, 42):
        shop.add(f"_duck_{number}", lambda number=number: rubber_duck(number))
    shop.add("_bulb", bulb)
    shop.add("_milk", milk_bottle)
    row = [(-0.096, 0, 0.196), (0, 0, 0.196), (0.096, 0, 0.196), (-0.048, 0, 0.404), (0.048, 0, 0.404), (0, 0, 0.612)]
    shop.add("milk_bottles", milk_plinth, [("_milk", (x + 0.003 * math.sin(9 * k), 0.03, z), 37 * k, white) for k, (x, _, z) in enumerate(row)])
    shop.add("_ring_bottle", ring_bottle)
    shop.add("_toss_ring", toss_ring)
    shop.add("ring_bottles", ring_crate, ring_clones())
    shop.add("duck_trough", trough, duck_clones())
    shop.add("_balloon", balloon)
    shop.add("_scrap", scrap)
    shop.add("_dart", dart)
    shop.add("balloon_board", balloon_board, balloon_clones())
    shop.add("hoop_board", hoop_board)
    shop.add("high_striker", striker, striker_clones())
    shop.add("prize_wheel", wheel, wheel_clones())
    shop.add("prize_shelf", shelf, shelf_clones())


def giant_heart():
    """The felt heart sewn on the big bear's chest."""
    a = np.linspace(0, TAU, 18, endpoint=False)
    edge = [(0.0175 * 0.33 * math.sin(t) ** 3 * 16 / 1.6, 0.0175 * 0.33 * (13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)) / 1.6) for t in a]
    k = 3.4
    heart = s.plate(look("felt_red", "knitted_fleece", (0.78, 0.03, 0.05), chroma=0.0, contrast=0.4, size=0.1, rough=0.95, dirt=0.3, prn="heart", prn_wear=0.0), [(x * k * 1.15, y * k) for x, y in edge], 0.03, turn=(90, 0, 0), bevel=0.012)
    stamp(heart, (-0.24, -0.20, 0.24, 0.16), "front", 0.5)
    return [s.move(heart, (0.0, -0.318, 0.47), (-9, 0, 0))]


# Prints -------------------------------------------------------------------------


def seams():
    """Dark seams with their stitches, for the round parts of a soft toy."""
    w, h, dark, stitch = 1024, 512, (30, 18, 14, 150), (24, 14, 12, 210)

    def seam(a, points, gap=15, reach=7):
        a.line(points, dark, 3)
        run = np.concatenate([[0], np.cumsum([math.dist(q, r) for q, r in zip(points, points[1:])])])
        for t in np.arange(gap, run[-1] - gap / 2, gap):
            x, y = (float(np.interp(t, run, [q[i] for q in points])) for i in (0, 1))
            x2, y2 = (float(np.interp(t + 1, run, [q[i] for q in points])) for i in (0, 1))
            nx, ny = -(y2 - y), x2 - x
            a.line([(x - nx * reach, y - ny * reach), (x + nx * reach, y + ny * reach)], stitch, 2)

    a = Art(w, h)
    seam(a, [(w / 2, 60), (w / 2, h - 60)])
    for x in (w * 0.24, w * 0.76, 2):
        seam(a, [(x, 40), (x, h - 40)])
    a.save("seam_body")
    a = Art(w, h)
    for sx in (-1, 1):
        seam(a, [(w / 2 + sx * 34, h * 0.50), (w / 2 + sx * 60, h * 0.36), (w / 2 + sx * 110, h * 0.20), (w / 2 + sx * 170, h * 0.05)])
    seam(a, [(2, 20), (2, h - 20)])
    a.save("seam_head")
    a = Art(w, h)
    ink = (26, 13, 12, 255)
    a.line([(w / 2, h * 0.36), (w / 2, h * 0.60)], ink, 13)
    for sx in (-1, 1):
        a.line([(w / 2 + sx * 170 * t, h * (0.60 + 0.115 * math.sin(math.pi * min(1, t * 1.0) * 0.62) - 0.16 * t * t)) for t in np.linspace(0, 1, 12)], ink, 13)
    a.save("seam_muzzle")
    a = Art(480, 400)
    a.text(240, 160, "HUG", 104, "#fff3dc", "slab")
    a.text(240, 248, "ME!", 84, "#fff3dc", "slab")
    a.save("heart")


def faces():
    """Faces of the small toys: u 0.5 is the front, the pictures twice as wide as high."""
    w, h, ink = 640, 320, "#160e14"

    def eyes(a, y, gap, r):
        for sx in (-1, 1):
            a.oval(w / 2 + sx * gap, y, r * 0.9, r * 1.1, ink)
            a.oval(w / 2 + sx * gap - r * 0.3, y - r * 0.4, r * 0.3, r * 0.34, "#ffffff")

    a = Art(w, h)
    eyes(a, 140, 50, 14)
    a.oval(w / 2, 186, 46, 30, "#fffaf2")
    a.oval(w / 2, 172, 11, 8, "#ff5f8a")
    a.line([(w / 2, 180), (w / 2, 194), (w / 2 - 14, 204)], ink, 4)
    a.line([(w / 2, 194), (w / 2 + 14, 204)], ink, 4)
    a.save("face_bunny")
    a = Art(w, h)
    for sx in (-1, 1):
        a.oval(w / 2 + sx * 40, 165, 27, 32, "#ffffff", ink, 4)
    a.oval(w / 2 - 32, 170, 12, 15, ink)
    a.oval(w / 2 + 34, 160, 12, 15, ink)
    a.line([(w / 2 - 30, 216), (w / 2 - 8, 226), (w / 2 + 16, 222), (w / 2 + 34, 208)], ink, 5)
    a.save("face_octopus")
    a = Art(w, h)
    a.oval(w / 2, 205, 88, 116, "#fffaf0")
    for sx in (-1, 1):
        a.oval(w / 2 + sx * 36, 100, 40, 44, "#fffaf0")
    eyes(a, 98, 34, 12)
    a.box(w / 2 - 44, 130, w / 2 + 44, 142, "#e2263a", r=5)
    a.save("face_penguin")
    a = Art(w, h)
    for sx in (-1, 1):
        a.oval(w / 2 + sx * 74, 128, 26, 34, "#ffffff")
        a.oval(w / 2 + sx * 68, 130, 15, 22, ink)
        a.oval(w / 2 + sx * 62, 120, 6, 8, "#ffffff")
    a.save("duck_face")
    for number in (7, 13, 42):
        a = Art(w, h)
        for x in (0.25, 0.75):
            a.oval(w * x, 150, 56, 58, "#ffffff", "#d3202c", 7)
            a.text(w * x, 150, str(number), 62, "#15171f", "slab")
        a.save(f"duck_{number}")


def boxes():
    a = Art(400, 520, "#1c49c8")
    a.rays(200, 250, 14, "#2f67f0")
    a.box(24, 100, 376, 420, "#ffd23c", INK, 6, 20)
    a.box(140, 180, 260, 290, "#c8ced8", INK, 6, 12)
    a.box(156, 200, 244, 240, "#101820", r=8)
    a.oval(178, 220, 10, 10, "#ff3b3b")
    a.oval(222, 220, 10, 10, "#ff3b3b")
    for k in range(4):
        a.box(160 + 21 * k, 254, 176 + 21 * k, 276, "#ffffff", INK, 3)
    a.line([(200, 180), (200, 146)], INK, 8)
    a.oval(200, 140, 13, 13, "#ff3b3b", INK, 4)
    a.box(150, 294, 250, 386, "#8f98a8", INK, 6, 10)
    for sx in (-1, 1):
        a.line([(200 + sx * 54, 310), (200 + sx * 104, 330), (200 + sx * 110, 270)], INK, 22)
        a.line([(200 + sx * 54, 310), (200 + sx * 104, 330), (200 + sx * 110, 270)], "#c8ced8", 13)
    a.text(200, 54, "TIN TIM", 62, "#ffffff", line=INK, width=6, wide=300)
    a.text(200, 466, "WALKS! TALKS! TRIPS OVER!", 26, "#ffffff", wide=340)
    a.save("box_robot")
    a = Art(520, 360, "#f0662a")
    a.rays(180, 220, 14, "#ff8a3c")
    a.poly([(60, 300), (70, 220), (130, 200), (150, 130), (150, 90), (230, 70), (262, 100), (256, 130), (200, 140), (216, 190), (270, 240), (300, 250), (280, 270), (230, 268), (226, 330), (190, 330), (176, 290), (150, 330), (112, 330), (110, 290)], "#46b64a", INK, 6)
    a.oval(196, 98, 11, 12, "#ffffff", INK, 3)
    a.oval(199, 100, 5, 6, INK)
    for k in range(4):
        a.poly([(212 + 11 * k, 124 - k), (223 + 11 * k, 123 - k), (217 + 11 * k, 136 - k)], "#ffffff")
    a.text(390, 90, "DINO", 74, "#fff14a", line=INK, width=7, wide=210)
    a.text(390, 160, "DENTIST", 58, "#ffffff", line=INK, width=6, wide=220)
    a.oval(410, 262, 66, 50, "#ffffff", INK, 5)
    a.text(410, 250, "SAY", 34, "#e2263a")
    a.text(410, 282, "AAAH!", 34, "#e2263a", wide=100)
    a.save("box_dino")
    a = Art(700, 350)
    for k, c in enumerate(("#e5202b", "#fffaf0", "#1f62e8", "#fffaf0", "#ffc21c", "#fffaf0", "#17a35b", "#fffaf0")):
        a.box(k * 87.5, 0, (k + 1) * 87.5, 350, c)
    a.box(0, 0, 700, 26, "#fffaf0")
    a.box(0, 324, 700, 350, "#fffaf0")
    a.save("beach_ball")
    a = Art(640, 320)
    for x0 in (0, 320):
        pts = [(x0 + 320 * t, 160 + 80 * math.sin(TAU * t)) for t in np.linspace(0, 1, 40)]
        a.line(pts, "#b01820", 5)
        for x, y in pts[::2]:
            a.line([(x - 5, y - 12), (x + 5, y + 12)], "#b01820", 4)
    a.save("ball_seam")


def stall_prints():
    a = Art(1024, 660)
    a.box(0, 560, 1024, 606, "#cf1a24")
    a.box(0, 330, 1024, 356, "#cf1a24")
    a.box(0, 366, 1024, 376, "#1c49c8")
    for x in (256, 768):
        a.text(x, 452, "MOO!", 92, "#1c49c8", "slab")
    a.save("milk_band")
    a = Art(2200, 210, "#fff3d6")
    for k in range(22):
        a.poly([(k * 100, 0), (k * 100 + 50, 0), (k * 100 + 50, 210), (k * 100, 210)], "#d61f28")
    for x in (550, 1100, 1650):
        a.box(x - 250, 26, x + 250, 184, "#ffc928", INK, 7, 26)
        a.text(x, 78, "KNOCK 'EM ALL OFF", 46, INK, wide=440)
        a.text(x, 138, "3 BALLS · 2 TOKENS", 36, "#c4161f", wide=350)
    a.save("milk_drum")
    a = Art(1400, 230)
    a.star(110, 115, 78, "#ffc928", line=INK, width=6)
    a.star(1290, 115, 78, "#ffc928", line=INK, width=6)
    a.text(700, 84, "RING-A-DING TOSS", 104, "#fff3d6", line=INK, width=7, wide=940, shadow="#5a0a0e", drop=7)
    a.text(700, 180, "HOOK A BOTTLE  ·  KEEP THE BOTTLE  ·  NOT THE STAFF", 36, "#ffc928", wide=900)
    a.save("ring_side")
    a = Art(720, 760)
    a.box(0, 370, 720, 640, "#fff6e0")
    a.box(0, 370, 720, 390, "#d61f28")
    a.box(0, 620, 720, 640, "#d61f28")
    for x in (180, 540):
        a.text(x, 480, "FIZZ", 104, "#d61f28", wide=230)
        a.text(x, 568, "bucket", 74, "#2a2230", "marker")
    a.save("soda_label")
    # The trough: waves round the skirt.
    w, h = 3600, 520
    a = Art(w, h, "#8edcf5", 1)
    a.fade(0, 0, w, h, "#ffe08a", "#ffc24a")
    x = 0
    for base, amp, n, c in ((190, 26, 30, "#36c0e6"), (260, 28, 24, "#1590d4"), (350, 26, 28, "#0c5fb4"), (440, 24, 22, "#0a3f8a")):
        pts = [(t, base + amp * abs(math.sin(math.pi * n * t / w)) ** 0.7) for t in np.linspace(0, w, 1200)]
        a.line([(q[0], q[1] - 7) for q in pts], "#ffffff", 12)
        a.poly([*pts, (w, h), (0, h)], c)
    for x, r in ((980, 88), (2640, 88), (330, 74), (3250, 74), (1370, 60)):
        duck_face(a, x, 180, r)
    a.text(w / 2, 220, "HOOK-A-DUCK", 210, "#fff14a", line=INK, width=12, wide=820, shadow="#0a2348", drop=12)
    a.text(w / 2, 392, "EVERY DUCK A WINNER. SOME DUCKS MORE THAN OTHERS.", 44, "#ffffff", wide=900)
    for x in (120, w - 120):
        a.text(x, 420, "2 TOKENS", 66, "#ffffff", wide=230)
    a.save("duck_skirt")
    a = Art(1440, 240, "#ffd23c")
    a.box(150, 24, 1290, 216, "#d61f28", "#ffffff", 8, 60)
    a.text(720, 92, "LUCKY DUCKS", 96, "#ffffff", line=INK, width=6, wide=720)
    a.text(720, 174, "1-20 SMALL · 21-41 MEDIUM · 42 THE BIG BEAR", 36, "#ffe27a", wide=900)
    for x in (250, 1190):
        a.star(x, 120, 58, "#ffd23c", line=INK, width=5)
    a.save("duck_isle")
    rng = np.random.default_rng(3)
    a = Art(2000, 256, (0, 0, 0, 0))
    for _ in range(520):  # light running along the stream
        x, y, long = rng.uniform(0, 2000), rng.uniform(0, 256), rng.uniform(16, 90)
        pts = [(x + long * t, y + 7 * math.sin(2.6 * t + x)) for t in np.linspace(0, 1, 8)]
        a.line(pts, (190, 246, 255, int(rng.uniform(50, 190))), float(rng.uniform(1.2, 4)))
    a.save("duck_water")
    # Balloon board: diamonds, and its rules along the foot.
    a = Art(1536, 1136, "#ffcf3a")
    for i in range(8):
        for j in range(6):
            x, y = i * 236, j * 236
            a.poly([(x, y - 118), (x + 118, y), (x, y + 118), (x - 118, y)], "#ff8a2a")
    a.box(0, 972, 1536, 1136, "#1c3fae")
    a.text(560, 1056, "POP 3, WIN A TEDDY", 84, "#ffffff", line=INK, width=6, wide=880)
    a.text(1272, 1032, "3 DARTS  2 TOKENS", 44, "#ffd23c", wide=400)
    a.text(1272, 1092, "NO LEANING. NO CRYING.", 34, "#ffffff", wide=400)
    rng = random.Random(5)
    for _ in range(150):  # a season of darts
        x, y = rng.uniform(20, 1516), rng.uniform(20, 960)
        a.oval(x, y, 2.6, 2.6, "#4a2a12")
    a.save("dart_board")
    a = Art(1400, 920, "#1f62e8")
    a.rays(460, 520, 18, "#3b7cf6")
    a.box(0, 0, 1400, 130, "#d61f28")
    a.text(700, 66, "SLAM DUNKLE'S HOOPS", 96, "#ffffff", line=INK, width=6, wide=1080)
    a.box(120, 240, 640, 640, "#fffaf0", INK, 8, 14)
    a.box(250, 360, 510, 576, None, "#d61f28", 18)
    a.text(380, 292, "2 IN = SMALL", 46, INK, wide=360)
    a.oval(1066, 420, 230, 210, "#ffc928", INK, 8)
    a.text(1066, 300, "1 IN =", 58, INK, wide=190)
    a.text(1066, 372, "BIG BEAR", 66, "#d61f28", wide=300)
    a.text(1066, 250, "(nobody has yet)", 30, INK, "marker", wide=190)
    a.text(960, 850, "3 SHOTS · 2 TOKENS · FEET BEHIND THE LINE", 48, "#ffffff", wide=800)
    a.save("hoop_board")


RANKS = [("WET NOODLE", "#8edcf5"), ("GRANDMA'S HANDSHAKE", "#5fc8f0"), ("GYM ON MONDAYS", "#53cf7c"), ("OPENS JARS", "#a6dc3c"), ("CARRIES THE SOFA", "#ffe03a"),
         ("FORKLIFT", "#ffb52a"), ("COASTER BOLT", "#ff7f27"), ("LOUD NECK", "#ff4a2e"), ("LEGEND", "#d61f28")]


def big_prints():
    w, h = 430, 3340
    a = Art(w, h, "#101a3c")
    step = (h - 240) / len(RANKS)
    for k, (rank, c) in enumerate(RANKS):
        y1 = h - 200 - k * step
        y0 = y1 - step
        a.box(0, y0, w, y1, c)
        a.poly([(0, y1), (w / 2, y1 - 60), (w, y1), (w, y1 + 34), (w / 2, y1 - 26), (0, y1 + 34)], "#ffffff")
        words = rank.split(" ") if len(rank) > 9 and " " in rank else [rank]
        for j, word in enumerate(words):
            a.text(258, y0 + step * 0.42 + (j - (len(words) - 1) / 2) * 66, word, 60, "#ffffff", line=INK, width=6, wide=min(290, 40 * len(word) + 24))
        for t in range(4):
            y = y0 + step * (t + 0.5) / 4
            a.line([(w - 18, y), (w - (52 if t % 2 else 38), y)], INK, 6)
        a.text(w - 46, y0 + 28, str((k + 1) * 100), 28, INK)
    a.box(53, 0, 87, h, "#161a2c")
    a.box(0, h - 200, w, h, "#101a3c")
    a.text(262, h - 130, "HIT IT", 92, "#ffd23c", wide=270)
    a.text(262, h - 48, "LIKE IT OWES YOU", 36, "#ffffff", wide=290)
    a.save("striker_scale")
    a = Art(880, 470)
    a.rays(440, 280, 20, "#ee4a3a")
    a.box(30, 180, 850, 440, None, "#ffd23c", 12, 60)
    a.text(440, 268, "THE BIG BONK", 128, "#ffd23c", line=INK, width=9, wide=700, shadow="#5a0a0e", drop=8)
    a.text(440, 382, "RING THE BELL, WIN A BEAR", 52, "#ffffff", line=INK, width=4, wide=590)
    a.star(440, 116, 82, "#ffd23c", line=INK, width=7)
    a.save("striker_sign")
    # The wheel, twelve o'clock up; sixteen wedges.
    n, r = 16, 700
    a = Art(1400, 1400, "#fff3d6")
    names = ["TINY BEAR", "TRY AGAIN", "2 TOKENS", "BIG BEAR", "A PENCIL", "BEACH BALL", "SO CLOSE", "HOT DOG", "TINY BEAR", "SPIN TWICE", "RIDE PASS", "HIGH FIVE", "RUBBER DUCK", "NOTHING", "5 TOKENS", "JACKPOT"]
    inks = ["#e2263a", "#ffc928", "#1f62e8", "#17a35b", "#ff7a1a", "#7a35d0", "#12b5b5", "#ff4f93"]
    for k in range(n):
        t0, t1 = TAU * (k - 0.5) / n + 0.1, TAU * (k + 0.5) / n + 0.1
        a.poly([(r, r), *[(r + r * math.cos(t), r + r * math.sin(t)) for t in np.linspace(t0, t1, 8)]], "#101010" if names[k] == "JACKPOT" else inks[k % 8])
        a.line([(r, r), (r + r * math.cos(t0), r + r * math.sin(t0))], "#fff3d6", 9)
    a.oval(r, r, 190, 190, "#fff3d6", INK, 8)
    for k in range(n):
        t = math.degrees(TAU * k / n + 0.1)
        c, d = math.cos(math.radians(t)), math.sin(math.radians(t))
        flip = 180 if c < -0.01 else 0
        a.text(r + 412 * c, r + 412 * d, names[k], 74, "#ffd23c" if names[k] == "JACKPOT" else "#ffffff", line=INK, width=5, wide=min(370, 44 * len(names[k])), angle=-t + flip)
    a.save("prize_wheel")
    a = Art(1200, 400, "#1f3fae")
    a.rays(600, 200, 20, "#2f57d8")
    a.text(600, 160, "SPIN TO WIN", 170, "#ffd23c", line=INK, width=10, wide=900, shadow="#0a1440", drop=9)
    a.text(600, 310, "1 TOKEN A SPIN · THE WHEEL IS ALWAYS RIGHT", 50, "#ffffff", wide=960)
    a.save("wheel_foot")
    a = Art(960, 760, "#ffe9c4", 1)
    for k in range(12):
        a.box(k * 80, 0, k * 80 + 40, 760, "#7fd3ee")
    a.save("shelf_stripes")
    a = Art(2000, 235)
    a.box(20, 20, 1980, 215, None, "#ffd23c", 10, 40)
    a.text(1000, 124, "WIN ME! TAKE ME HOME!", 128, "#ffffff", line=INK, width=9, wide=1240, shadow="#07174a", drop=8)
    for x in (230, 1770):
        a.star(x, 130, 70, "#ffd23c", line=INK, width=6)
    a.save("shelf_sign")


def prints(folder):
    seams()
    faces()
    boxes()
    stall_prints()
    big_prints()
