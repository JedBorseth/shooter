"""Build The Big Cat in Blender 4.3+.

    python3 tools/prepare_big_cat_textures.py
    blender -b --factory-startup --python tools/build_big_cat.py
    blender -b --factory-startup --python tools/build_big_cat.py -- --renders /tmp/big_cat_renders

The armature is authored in metres (+Y forward, +Z up). FK keys for the
axial bones and a two-link solve for the paws are baked to portable glTF
actions. Each part contributes to one skinned mesh with four surfaces.
Generated source art is only recoloured, masked and composited by
``prepare_big_cat_textures.py``; no texture pixels are painted here.
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path
import random
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector

ROOT = Path(__file__).resolve().parents[1]
ASSET = ROOT / "godot/assets/characters/big_cat"
FPS = 60
TAU = math.tau
X = Vector((1, 0, 0))
Y = Vector((0, 1, 0))
Z = Vector((0, 0, 1))
WHITE = (1.0, 1.0, 1.0)
RNG = random.Random(483)
ATLAS = {
    "coat": (0, 0), "matted": (1, 0), "face": (2, 0), "point": (3, 0),
    "nose": (0, 1), "ear": (1, 1), "mouth": (2, 1), "ivory": (3, 1),
    "skin": (0, 2), "wound": (1, 2), "blood_fur": (2, 2),
}

# Rest contacts are at z=0, on each paw's broad pad. A four-link hind
# silhouette is built into the sculpt even though the solve uses two links.
LEGS = {
    "FL": ((0.91, 1.60, 3.16), (0.99, 1.23, 1.74), (1.01, 1.72, 0.29), "chest"),
    "FR": ((-0.91, 1.60, 3.16), (-0.99, 1.23, 1.74), (-1.01, 1.72, 0.29), "chest"),
    "HL": ((0.86, -2.03, 2.94), (1.05, -1.48, 1.70), (1.00, -2.02, 0.29), "pelvis"),
    "HR": ((-0.86, -2.03, 2.94), (-1.05, -1.48, 1.70), (-1.00, -2.02, 0.29), "pelvis"),
}
TAIL = [(0, -2.59, 3.02), (0.26, -3.57, 2.91), (0.76, -4.65, 2.90),
        (1.25, -5.47, 3.30), (1.45, -5.96, 3.91)]
EYE_Z = 3.88
EYE_X = 0.57
HEAD_BONES = {"head", "weak_spot", "jaw", "eye_L", "eye_R", "ear_L", "ear_R"}
HEAD_OFFSET = Vector((0, 0.30, -0.40))


def atlas_uv(tile, uv):
    if tile is None:
        return uv
    column, row = ATLAS[tile]
    u, v = uv
    return ((column * 512 + 8 + 496 * u) / 2048,
            1 - (row * 512 + 8 + 496 * (1 - v)) / 2048)


def smoothstep(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    return a + (b - a) * t


def joint_weights(a, b, t):
    if a == b:
        return {a: 1.0}
    return {a: 1 - t, b: t}


def spline(a, b, c, d, t):
    """Interpolate an authored cross-section profile."""
    return b + 0.5 * t * (
        (c - a) + t * ((2 * a - 5 * b + 4 * c - d) + t * (3 * b - a - 3 * c + d))
    )


class CatMesh:
    def __init__(self):
        self.points = []
        self.colors = []
        self.weights = []
        self.faces = []
        self.uvs = []
        self.materials = []

    def point(self, pos, weights, color=WHITE):
        self.points.append(pos)
        self.colors.append(color)
        self.weights.append({weights: 1.0} if isinstance(weights, str) else weights)
        return len(self.points) - 1

    def face(self, indices, uv, tile=None, material=0):
        self.faces.append(indices)
        self.uvs.append([atlas_uv(tile, xy) for xy in uv])
        self.materials.append(material)

    def loft(self, sections, tile, *, sides=24, steps=3, style=None, weathered=False):
        """Sweep elliptical sections. Each section is center, radii and bone."""
        centers = [Vector(section[0]) for section in sections]
        radii = [Vector(section[1]) for section in sections]
        bones = [section[2] for section in sections]
        count = (len(sections) - 1) * steps
        rings = []
        for i in range(count + 1):
            segment = min(i // steps, len(sections) - 2)
            t = (i - segment * steps) / steps
            neighbors = (max(0, segment - 1), segment, segment + 1,
                         min(len(sections) - 1, segment + 2))
            center = spline(*(centers[k] for k in neighbors), t)
            rx, rz = spline(*(radii[k] for k in neighbors), t)
            a, b, c, d = (centers[k] for k in neighbors)
            tangent = ((c - a) + 2 * t * (2 * a - 5 * b + 4 * c - d)
                       + 3 * t * t * (3 * b - a - 3 * c + d)).normalized()
            across = (X - tangent * tangent.x).normalized()
            around = tangent.cross(across)
            weights = joint_weights(bones[segment], bones[segment + 1], smoothstep(t))
            ring = []
            for j in range(sides):
                angle = TAU * j / sides
                along = i / count
                color, ripple = style(along, angle) if style else (WHITE, 1.0)
                offset = across * (max(0.003, rx) * math.cos(angle))
                offset += around * (max(0.003, rz) * math.sin(angle))
                ring.append(self.point(center + offset * ripple, weights, color))
            rings.append(ring)

        for i in range(count):
            for j in range(sides):
                k = (j + 1) % sides
                # Repeat separate UV charts down and around wide forms.
                repeat = 2 if sides >= 24 and tile in ("coat", "matted", "point") else 1
                column = (j + sides // 4) % sides if weathered else j
                u = (column % (sides // repeat)) / (sides // repeat)
                next_u = u + repeat / sides
                rows = 2 if weathered else 1
                cell = count // rows
                v = (i % cell) / cell
                next_v = v + 1 / cell
                swatch = tile
                if weathered and (i >= cell or column < sides // 2):
                    swatch = "matted"
                indices = (rings[i][j], rings[i][k], rings[i + 1][k], rings[i + 1][j])
                self.face(indices, ((u, v), (next_u, v), (next_u, next_v), (u, next_v)), swatch)
        for i, flip in ((0, True), (count, False)):
            origin = self.point(centers[0 if flip else -1], bones[0 if flip else -1])
            for j in range(sides):
                edge = [rings[i][j], rings[i][(j + 1) % sides]]
                if flip:
                    edge.reverse()
                self.face((origin, *edge), ((0.51, 0.5), (0.48, 0.47), (0.52, 0.47)), tile)

    def patch(self, center, across, up, depth, tile, bone, *, sides=32, rings=8,
              shape=None, uv_map=None, tint=None, material=0, rim=None):
        """A convex or custom radial surface facing across × up."""
        center, across, up = map(Vector, (center, across, up))
        facing = across.cross(up).normalized()
        disk = []
        for i in range(rings + 1):
            ring = []
            for j in range(sides if i else 1):
                r, angle = i / rings, j * TAU / sides
                u, v = r * math.cos(angle), r * math.sin(angle)
                xyz = center + across * u + up * v
                if shape:
                    xyz = shape(xyz, u, v, r)
                else:
                    xyz += facing * (math.sqrt(max(0.0, 1 - r * r)) * depth)
                uv = uv_map(u, v, r) if uv_map else ((u + 1) / 2, (v + 1) / 2)
                index = (rim[j][0] if i == rings and rim is not None
                         else self.point(xyz, bone, tint(u, v, r) if tint else WHITE))
                ring.append((index, uv))
            disk.append(ring)
        for i in range(rings):
            for j in range(sides):
                k = (j + 1) % sides
                entries = ([disk[i][j], disk[i + 1][j], disk[i + 1][k], disk[i][k]]
                           if i else [disk[0][0], disk[1][j], disk[1][k]])
                self.face([e[0] for e in entries], [e[1] for e in entries], tile, material)

        return disk[-1]

    def oval(self, center, width, length, height, tile, bone, *, sides=20, style=None):
        center = Vector(center)
        profiles = []
        for row in range(5):
            angle = math.pi * (row / 4 - 0.5)
            radial = max(0.025, math.cos(angle))
            profiles.append((center + Y * (math.sin(angle) * length),
                             (width * radial, height * radial), bone))
        self.loft(profiles, tile, sides=sides, steps=2, style=style)

    def tuft(self, origin, direction, across, width, bone, color, *, bloodied=False):
        """Bow the generated alpha cluster over three strips for parallax."""
        origin, direction, across = map(Vector, (origin, direction, across))
        across = across.normalized() * width / 2
        bulge = direction.cross(across).normalized()
        strips = []
        for j in range(4):
            t = j / 3
            center = origin + direction * t + bulge * (0.064 * direction.length * math.sin(t * math.pi))
            span = across * (0.66 + 0.34 * math.sin(t * math.pi * 0.8))
            strips.append([self.point(center + span * x, bone, color) for x in (-1, 0, 1)])
        offset = 0.5 if bloodied else 0.0
        uvs = [offset + (8 + 248 * k) / 1024 for k in range(3)]
        for j in range(3):
            for k in range(2):
                self.face((strips[j][k], strips[j][k + 1], strips[j + 1][k + 1], strips[j + 1][k]),
                          ((uvs[k], j / 3), (uvs[k + 1], j / 3),
                           (uvs[k + 1], (j + 1) / 3), (uvs[k], (j + 1) / 3)),
                          material=1)

    def object(self, rig, materials):
        mesh = bpy.data.meshes.new("BigCat")
        mesh.from_pydata(self.points, [], self.faces)
        mesh.update()
        obj = bpy.data.objects.new("BigCatMesh", mesh)
        bpy.context.collection.objects.link(obj)
        for material in materials:
            mesh.materials.append(material)
        uv = mesh.uv_layers.new(name="UVMap")
        color = mesh.color_attributes.new(name="CoatTint", type="FLOAT_COLOR", domain="POINT")
        for i, rgb in enumerate(self.colors):
            color.data[i].color = (*rgb, 1.0)
        for polygon, coords, material in zip(mesh.polygons, self.uvs, self.materials):
            polygon.material_index = material
            polygon.use_smooth = True
            for index, xy in zip(polygon.loop_indices, coords):
                uv.data[index].uv = xy
        groups = {bone.name: obj.vertex_groups.new(name=bone.name) for bone in rig.data.bones}
        for i, weights in enumerate(self.weights):
            for name, weight in weights.items():
                if weight > 0.00001:
                    groups[name].add([i], weight, "REPLACE")
        deform = obj.modifiers.new("Cat armature", "ARMATURE")
        deform.object = rig
        obj.parent = rig
        mesh.calc_loop_triangles()
        print(f"[big_cat] {len(mesh.loop_triangles)} triangles, {len(materials)} materials", flush=True)
        assert len(mesh.loop_triangles) < 30000
        return obj


def coat_style(t, angle):
    back = smoothstep((math.sin(angle) + 0.45) / 1.5)
    return ((1 - back * 0.18, 0.99 - back * 0.20, 0.96 - back * 0.21),
            1 + 0.023 * math.cos(angle * 7 + t * 12))


def tail_style(t, angle):
    band = smoothstep((math.cos(t * TAU * 5.7 + 0.55 * math.cos(angle)) + 0.25) / 1.0)
    darkness = max(band * 0.48, smoothstep((t - 0.84) / 0.15) * 0.59)
    return ((1 - darkness, 0.93 - darkness * 0.89, 0.83 - darkness * 0.76),
            1 + 0.04 * math.sin(angle * 5 + t * 11))


def body(mesh):
    # A barrel torso, dropped belly and raised shoulder mass sit under the fur.
    # The silhouette stays broad even when alpha cards disappear at range.
    mesh.loft([
        ((0, -3.16, 2.60), (0.08, 0.10), "pelvis"),
        ((0, -2.91, 2.58), (1.03, 0.86), "pelvis"),
        ((0, -2.34, 2.55), (1.35, 1.12), "pelvis"),
        ((0, -1.53, 2.50), (1.31, 1.15), "spine"),
        ((0, -0.67, 2.54), (1.33, 1.18), "spine"),
        ((0, 0.41, 2.81), (1.45, 1.29), "chest"),
        ((0, 1.44, 2.91), (1.46, 1.35), "chest"),
        ((0, 2.12, 2.89), (1.08, 1.08), "neck"),
        ((0, 2.71, 3.05), (0.45, 0.60), "neck"),
        ((0, 2.88, 3.17), (0.04, 0.09), "neck"),
    ], "coat", sides=32, steps=2, style=coat_style, weathered=True)

    # Thick limbs and oversized paws disappear into a continuous shaggy coat.
    for tag, (hip, knee, wrist, parent) in LEGS.items():
        a, b, c = (f"{part}_{tag}" for part in ("upper", "lower", "foot"))
        fore = tag.startswith("F")
        mesh.loft([
            ((hip[0] * 0.55, hip[1] - 0.08, hip[2] + 0.34),
             (0.40, 0.64), parent),
            (hip, (0.72, 0.91 if fore else 1.01), a),
            (Vector(hip).lerp(Vector(knee), 0.48), (0.65, 0.72 if fore else 0.82), a),
            (knee, (0.54 if fore else 0.51, 0.53), a),
            (Vector(knee).lerp(Vector(wrist), 0.27), (0.50, 0.45), b),
            ((wrist[0], wrist[1] - 0.12, 0.67), (0.43, 0.40), b),
            (wrist, (0.45, 0.43), c),
            ((wrist[0], wrist[1], 0.12), (0.39, 0.34), c),
        ], "coat", sides=16, steps=1, style=lambda t, angle: (
            tuple(1 - scale * smoothstep((t - 0.46) / 0.57) for scale in (0.38, 0.40, 0.44)),
            1 + 0.045 * math.cos(angle * 5 + 11 * t)))
        mesh.oval((wrist[0], wrist[1] + 0.13, 0.27),
                  0.59, 0.66 if fore else 0.60, 0.29, "coat", c, sides=16)
        for toe in range(4):
            spread = toe - 1.5
            mesh.oval((wrist[0] + 0.28 * spread, wrist[1] + 0.49 - 0.055 * abs(spread), 0.22),
                      0.20, 0.32, 0.21, "blood_fur", c, sides=10)
        # Some claws end in blunt, dark broken stumps rather than toy-like tips.
        for toe in range(4):
            x = wrist[0] + (toe - 1.5) * 0.27
            y = wrist[1] + (0.73 if fore else 0.63) - 0.065 * abs(toe - 1.5)
            broken = (toe + (0 if fore else 1)) % 3 == 0
            mesh.loft([((x, y - 0.08, 0.175), (0.070, 0.065), c),
                       ((x, y + (0.05 if broken else 0.18), 0.115), (0.050, 0.045), c),
                       ((x, y + (0.10 if broken else 0.30), 0.080 if broken else 0.045),
                        (0.048 if broken else 0.004, 0.037 if broken else 0.005), c)],
                      "ivory", sides=6, steps=1,
                      style=lambda t, angle: (
                          (0.44, 0.32, 0.24) if broken else (0.85, 0.74, 0.61),
                          1 + (0.17 * t * math.cos(2 * angle) if broken else 0)))

    mesh.loft([(TAIL[0], (0.40, 0.39), "tail_1"),
               (TAIL[1], (0.61, 0.64), "tail_2"),
               (TAIL[2], (0.69, 0.72), "tail_3"),
               (TAIL[3], (0.47, 0.53), "tail_4"),
               (TAIL[4], (0.025, 0.038), "tail_4")], "coat", sides=24, steps=4, style=tail_style)


def face_depth(x, z, r):
    def mound(cx, cz, wx, wz):
        return math.exp(-((x - cx) / wx) ** 2 - ((z - cz) / wz) ** 2)

    x = abs(x)
    volume = 2.81 + 0.48 * math.sqrt(max(0, 1 - r * r))
    relief = 0.44 * mound(0, 3.48, 0.31, 0.39)       # nose bridge
    relief += 0.32 * mound(0.32, 3.35, 0.24, 0.21)   # whisker pads
    relief += 0.25 * mound(0.51, 4.11, 0.35, 0.17)   # brow
    relief -= 0.32 * mound(EYE_X, EYE_Z, 0.34, 0.16)  # orbital recess
    relief -= 0.12 * mound(0.73, 3.55, 0.29, 0.29)   # cheek hollow
    return volume + relief * smoothstep((1 - r) / 0.24)


def build_face(mesh):
    # Share rim vertices so the skull shades continuously around the temple.
    front = mesh.patch((0, 2.81, 3.75), (-1.11, 0, 0), (0, 0, 0.94), 0, "face", "head",
                       sides=48, rings=20, shape=lambda p, u, v, r: Vector(
                           (p.x, face_depth(p.x, p.z, r), p.z)),
                       uv_map=lambda u, v, r: (0.5 + 0.485 * u, 0.5 + 0.485 * v))
    mesh.patch((0, 2.81, 3.75), (1.11, 0, 0), (0, 0, 0.94), 1.14,
               "point", "head", sides=48, rings=12,
               rim=[front[(24 - j) % 48] for j in range(48)])

    # A permanent snarl leaves a black-red mouth open behind long yellow fangs.
    mesh.patch((0, 3.48, 3.12), (-0.64, 0, 0), (0, 0, 0.36), -0.24,
               "mouth", "head", sides=36, rings=6, material=3,
               tint=lambda u, v, r: (0.44, 0.25, 0.24))
    mesh.oval((0, 3.11, 2.85), 0.51, 0.48, 0.16, "point", "jaw", sides=16)
    mesh.oval((0, 3.16, 2.91), 0.43, 0.43, 0.09, "mouth", "jaw", sides=14)

    for side, label in ((1, "L"), (-1, "R")):
        socket = f"eye_{label}"
        across = (-0.294, 0.059 * side, -0.076 * side)
        up = (-0.025 * side, 0.018, 0.142)

        def almond(pos, u, v, r):
            pos.z -= up[2] * v * (0.35 * abs(u))
            pos.z -= side * 0.115 * u
            pos.y += 0.184 * math.sqrt(max(0.0, 1 - r * r))
            return pos

        def surround(pos, u, v, r):
            pos.z -= 0.183 * v * (0.38 * abs(u))
            pos.z -= side * 0.118 * u
            pos.y += 0.119 * math.sqrt(max(0.0, 1 - r * r))
            return pos

        mesh.patch((side * EYE_X, 3.13, EYE_Z), (-0.335, 0.086 * side, -0.089 * side),
                   (-0.04 * side, 0, 0.183), 0, "point", "head", rings=5,
                   shape=surround, tint=lambda u, v, r: (0.045, 0.052, 0.058))
        mesh.patch((side * EYE_X, 3.146, EYE_Z), across, up, 0, None, socket,
                   shape=almond, material=2, sides=28, rings=5,
                   uv_map=lambda u, v, r: (0.5 + 0.464 * u, 0.5 + 0.455 * v))

        # Upper sabre-like canines and smaller opposing teeth remain exposed.
        for z, end, bone, length in ((3.38, 2.60, "head", 0.78), (2.91, 3.14, "jaw", -0.23)):
            mesh.loft([((side * 0.39, 3.54, z), (0.105, 0.094), bone),
                       ((side * 0.40, 3.62, z - 0.56 * length), (0.073, 0.068), bone),
                       ((side * 0.34, 3.61, end), (0.006, 0.007), bone)],
                      "ivory", sides=8, steps=2)
        for tooth in range(3):
            x = side * (0.15 + tooth * 0.105)
            mesh.loft([((x, 3.57, 3.29), (0.045, 0.038), "head"),
                       ((x, 3.61, 3.12 - 0.025 * tooth), (0.003, 0.003), "head")],
                      "ivory", sides=6, steps=1)
        for i in range(5):
            t = i / 4
            spread = math.sin((t - 0.46) * 2.0)
            y_bias = RNG.uniform(-0.085, 0.085)
            length = RNG.uniform(0.94, 1.11)
            mesh.loft([((side * (0.37 + 0.15 * t), 3.58 - 0.12 * t, 3.24 + 0.23 * t),
                        (0.010, 0.010), "head"),
                       ((side * 0.74, 3.69 + y_bias, 3.27 + 0.27 * t),
                        (0.007, 0.007), "head"),
                       ((side * ((1.07 + 0.21 * t) * length), 3.63 + y_bias, 3.32 + 0.32 * spread),
                        (0.004, 0.004), "head"),
                       ((side * ((1.39 + 0.15 * t) * length), 3.42 - 0.32 * t + y_bias,
                         3.32 + 0.51 * spread),
                        (0.002, 0.002), "head")], "coat", sides=4, steps=2)

        ear = f"ear_{label}"
        def ear_profile(t, angle):
            front = max(0, math.sin(angle))
            inner = front ** 5 * math.sin(math.pi * t) ** 2
            notch = math.exp(-((t - 0.67) / 0.095) ** 2) * max(0, side * math.cos(angle)) ** 4
            color = tuple(mix(dark, pale, inner) for dark, pale in
                          ((0.66, 1.91), (0.70, 1.70), (0.73, 1.49)))
            return color, 1 - 0.39 * inner - 0.51 * notch

        mesh.loft([((side * 0.66, 2.58, 4.24), (0.43, 0.39), ear),
                   ((side * 0.74, 2.63, 4.50), (0.41, 0.34), ear),
                   ((side * 0.86, 2.61, 4.80), (0.30, 0.28), ear),
                   ((side * 0.99, 2.56, 5.08), (0.17, 0.17), ear),
                   ((side * 1.13, 2.53, 5.30), (0.013, 0.024), ear)],
                  "point", sides=24, steps=4, style=ear_profile)

    def nose_shape(pos, u, v, r):
        pos.x *= 0.78 + 0.47 * v
        pos.y += 0.15 * math.sqrt(max(0, 1 - r * r)) + 0.07 * v
        return pos

    mesh.patch((0, 3.74, 3.40), (-0.29, 0, 0), (0, 0, 0.147), 0,
               "nose", "head", sides=24, rings=5, shape=nose_shape)
    for s in (-1, 1):
        mesh.patch((s * 0.142, 3.835, 3.399), (-0.064, 0.030 * s, 0), (0, 0, 0.025),
                   0.012, "mouth", "head", sides=14, rings=3,
                   tint=lambda u, v, r: (0.14, 0.12, 0.12))

    # Viscous strands sag from the exposed fangs and the bloodied lower lip.
    for side, length in ((1, 0.56), (-1, 0.34)):
        mesh.loft([((side * 0.36, 3.61, 2.91), (0.026, 0.025), "head"),
                   ((side * 0.34, 3.62, 2.91 - length * 0.55), (0.013, 0.013), "head"),
                   ((side * 0.35, 3.63, 2.91 - length), (0.035, 0.030), "head"),
                   ((side * 0.35, 3.63, 2.87 - length), (0.003, 0.003), "head")],
                  "ivory", sides=6, steps=2,
                  style=lambda t, angle: ((0.62, 0.76, 0.67), 1.0))

    # A raised, pale scar closes one eye diagonally and interrupts its glow.
    def scar(pos, u, v, r):
        radius = math.hypot(pos.x / 1.11, (pos.z - 3.75) / 0.94)
        pos.y = face_depth(pos.x, pos.z, radius) + 0.30
        pos.y += 0.018 * math.sin(u * 19)
        return pos

    mesh.patch((-0.61, 0, 3.88), (-0.20, 0, -0.48), (0.034, 0, -0.030),
               0, "ear", "head", sides=20, rings=4, shape=scar, material=3,
               uv_map=lambda u, v, r: (0.55 + u * 0.32, 0.52 + v * 0.30),
               tint=lambda u, v, r: (0.93, 0.63, 0.55))


def body_fur_and_wounds(mesh):
    """A continuous overlapping shag coat, with a clear wound on one flank."""
    centers = (-2.80, -2.20, -1.55, -0.85, -0.15, 0.55, 1.18, 1.75)
    heights = (2.60, 2.56, 2.52, 2.54, 2.65, 2.85, 2.94, 2.96)
    widths = (1.02, 1.28, 1.31, 1.33, 1.38, 1.45, 1.44, 1.12)
    depths = (0.88, 1.07, 1.14, 1.18, 1.24, 1.30, 1.33, 0.99)
    bones = ("pelvis", "pelvis", "spine", "spine", "spine", "chest", "chest", "neck")
    for row, (y, z, rx, rz, bone) in enumerate(zip(centers, heights, widths, depths, bones)):
        for index in range(20):
            angle = TAU * (index + row * 0.43) / 20 + RNG.uniform(-0.06, 0.06)
            radial = Vector((math.cos(angle), 0, -math.sin(angle)))
            root = Vector((math.cos(angle) * rx * 0.95, y + RNG.uniform(-0.13, 0.13),
                           z - math.sin(angle) * rz * 0.93))
            # The flank wound and two mange patches are genuinely free of cards.
            if root.x > 0.8 and -1.80 < root.y < 0.35 and 2.15 < root.z < 3.65:
                continue
            if root.x < -0.95 and -0.65 < root.y < 0.20 and root.z > 3.20:
                continue
            direction = radial * RNG.uniform(0.23, 0.43) + Vector((0, -0.57, -0.23))
            tint = RNG.uniform(0.76, 0.88)
            dirty = RNG.random() < 0.29
            color = (tint * (0.88 if dirty else 1.0),
                     tint * (0.83 if dirty else 0.98),
                     tint * (0.79 if dirty else 0.93))
            mesh.tuft(root, direction, radial.cross(Y), RNG.uniform(0.65, 1.02), bone, color)

    for tag, (hip, knee, wrist, parent) in LEGS.items():
        upper, lower, foot = (f"{part}_{tag}" for part in ("upper", "lower", "foot"))
        for row, z in enumerate((2.62, 1.94, 1.26, 0.54)):
            knee_z = knee[2]
            if z >= knee_z:
                t = max(0, min(1, (hip[2] - z) / (hip[2] - knee_z)))
                root_center = Vector(hip).lerp(Vector(knee), t)
                weights = joint_weights(upper, lower, smoothstep(max(0, (t - 0.65) / 0.35)))
                radius = mix(0.69, 0.54, t)
            else:
                t = max(0, min(1, (knee_z - z) / (knee_z - wrist[2])))
                root_center = Vector(knee).lerp(Vector(wrist), t)
                weights = joint_weights(lower, foot, smoothstep(max(0, (t - 0.60) / 0.40)))
                radius = mix(0.54, 0.59, t)
            for index in range(10):
                angle = TAU * (index + row * 0.37) / 10 + RNG.uniform(-0.09, 0.09)
                radial = Vector((math.cos(angle), math.sin(angle), 0))
                origin = root_center + radial * radius * 0.91
                direction = radial * RNG.uniform(0.13, 0.28) + Vector((0, -0.10, -0.38))
                tint = RNG.uniform(0.61, 0.93)
                if row == 3:
                    color = (tint, tint * 0.87, tint * 0.78)
                else:
                    color = (tint, tint * 0.95, tint * 0.87)
                mesh.tuft(origin, direction, radial.cross(Z), RNG.uniform(0.47, 0.68), weights, color,
                          bloodied=row == 3)
        # Toe fur rolls over the top of the broad pads instead of leaving a
        # smooth boot-shaped paw under the shaggy ankle.
        for row in range(3):
            for toe in range(7):
                spread = (toe - 3) / 3
                origin = (wrist[0] + spread * (0.48 - 0.04 * row),
                          wrist[1] + 0.14 + 0.17 * row + RNG.uniform(-0.04, 0.04),
                          0.52 - 0.04 * row - 0.07 * abs(spread))
                mesh.tuft(origin, (spread * 0.17, 0.34, -0.23), (1, 0.05 * spread, 0),
                          RNG.uniform(0.27, 0.41), foot, (0.79, 0.72, 0.70), bloodied=True)

    # Scarred grey skin replaces fur in irregular islands; the largest opens
    # into a dark wound with four readable, broken arcs of rib.
    mesh.patch((-1.36, -0.15, 3.39), (0, -0.43, 0), (0, 0, 0.35), 0.035,
               "skin", "spine", sides=28, rings=3,
               tint=lambda u, v, r: (0.65, 0.69, 0.68))

    def ragged_skin(pos, u, v, r):
        angle = math.atan2(v, u)
        pos.y += 0.065 * math.sin(angle * 7) * r
        pos.z += 0.049 * math.sin(angle * 9 + 0.8) * r
        pos.x += 0.035 * math.sin(angle * 5) * r
        return pos

    mesh.patch((1.39, -0.72, 2.91), (0, 1.04, 0), (0, 0, 0.84), 0.025,
               "skin", "spine", sides=36, rings=4, shape=ragged_skin,
               tint=lambda u, v, r: (0.55, 0.48, 0.44))

    def wound(pos, u, v, r):
        ragged_skin(pos, u, v, r)
        pos.x += 0.04 * (1 - r * r)
        return pos

    mesh.patch((1.44, -0.72, 2.91), (0, 0.89, 0), (0, 0, 0.70), 0,
               "wound", "spine", sides=36, rings=5, shape=wound, material=3,
               tint=lambda u, v, r: (0.75 + 0.20 * r, 0.66 + 0.24 * r, 0.62 + 0.22 * r))
    for rib in range(4):
        y = -1.30 + rib * 0.40
        sections = []
        for step in range(5):
            t = step / 4
            sections.append(((1.52 + 0.065 * math.sin(math.pi * t),
                              y + 0.16 * math.sin(math.pi * t), 3.38 - t * (0.85 if rib != 2 else 0.65)),
                             (0.036 * (1 - 0.50 * t), 0.042 * (1 - 0.58 * t)), "spine"))
        mesh.loft(sections, "ivory", sides=6, steps=1,
                  style=lambda t, angle: ((0.86, 0.74, 0.50), 1.0))
    # Matted red roots stitch the opening back into the surrounding coat.
    for i in range(12):
        angle = TAU * i / 12 + RNG.uniform(-0.13, 0.13)
        radius = RNG.uniform(0.91, 1.07)
        origin = (1.43, -0.72 + 0.96 * math.cos(angle) * radius,
                  2.91 + 0.78 * math.sin(angle) * radius)
        mesh.tuft(origin, (0.17, 0.35 * math.cos(angle), 0.28 * math.sin(angle)),
                  (0, -math.sin(angle), math.cos(angle)), RNG.uniform(0.28, 0.43),
                  "spine", (0.73, 0.66, 0.62), bloodied=True)


def fur_cards(mesh):
    # Layer the chest ruff around the junction of the neck and shoulders.
    # Origins lie inside short-fur forms. Offsets reveal only the cutout ends.
    for ring in range(5):
        for i in range(24):
            theta = TAU * (i + ring * 0.42) / 24 + RNG.uniform(-0.045, 0.045)
            x, z = math.cos(theta), math.sin(theta)
            high = smoothstep((z + 0.32) / 0.73)
            y = 1.28 + ring * 0.24 + RNG.uniform(-0.11, 0.11)
            origin = (x * (1.24 - 0.055 * ring), y, 2.88 + z * (1.01 - ring * 0.035))
            direction = (x * (0.55 - 0.12 * high), (0.25 + 0.10 * ring) * (1 - high) - 0.27 * high,
                         z * 0.29 - (0.42 + 0.065 * ring) * (1 - high))
            tint = 0.83 + ring * 0.030 + RNG.uniform(-0.06, 0.08)
            color = ((tint, tint * 0.86, tint * 0.80) if ring < 2 and z < -0.18
                     else (tint, tint * 0.97, tint * 0.91))
            mesh.tuft(origin, direction, (-z, 0.16 * x, x), RNG.uniform(0.62, 0.98),
                      "chest" if ring < 2 else "neck", color, bloodied=ring < 2 and z < -0.18)

    # Fill the front of the bib with shorter locks so the upper ruff flows
    # into the longer fringe beneath it.
    for row in range(3):
        for i in range(9):
            x = (i - 4) * 0.151 + RNG.uniform(-0.06, 0.065)
            z = 2.33 + row * 0.24 + RNG.uniform(-0.11, 0.10)
            y = 2.31 + row * 0.105 - 0.07 * abs(x)
            color = RNG.uniform(0.76, 0.98)
            mesh.tuft((x, y, z), (0.17 * x, 0.35, -RNG.uniform(0.45, 0.69)),
                      (1, 0.19 * x, -0.13 * x), RNG.uniform(0.30, 0.44),
                      "neck", (color, 0.99 * color, 0.96 * color))

    for s, label in ((1, "L"), (-1, "R")):
        for i in range(5):
            x = s * (0.25 + i * 0.10)
            mesh.tuft((x, 3.02 - 0.05 * i, 3.15 + 0.05 * i),
                      (s * 0.13, 0.26, -0.38), (1, 0.12 * s, 0),
                      0.28, "head", (0.86, 0.80, 0.72), bloodied=True)
        for i in range(21):
            t = i / 20
            z = 3.30 + t * 1.04
            x = s * (0.87 + 0.14 * math.sin(t * math.pi))
            y = 2.79 + RNG.uniform(-0.30, 0.29)
            tint = 0.65 + 0.19 * (1 - t) + RNG.uniform(-0.12, 0.12)
            mesh.tuft((x, y, z), (s * (0.21 + RNG.random() * 0.13), -0.26,
                                  -0.48 + 0.26 * t), (s * 0.44, RNG.uniform(-0.65, 0.65), 1),
                      RNG.uniform(0.28, 0.46), "head", (tint, tint * 0.93, tint * 0.86))
        for i in range(6):
            t = i / 5
            mesh.tuft((s * (0.72 + 0.32 * t), 2.88 - 0.2 * t, 4.41 + 0.68 * t),
                      (s * 0.26, 0.09, 0.49 - 0.18 * t), (1, 0.18 * s, -0.5 * s),
                      0.25 - 0.10 * t, f"ear_{label}", (0.89, 0.82, 0.75))
        for i in range(8):
            t = i / 7
            mesh.tuft((s * (0.73 + 0.34 * t), 2.43, 4.38 + 0.75 * t),
                      (s * 0.28, -0.08, 0.31), (0, 1, -0.25 * s),
                      0.25, f"ear_{label}", (0.40, 0.45, 0.48))
        for i in range(3):
            mesh.tuft((s * 1.12, 2.55 + (i - 1) * 0.068, 5.18 - i * 0.03),
                      (s * 0.19, -0.065, 0.42 - i * 0.04), (1, 0.55 * (i - 1), 0),
                      0.24, f"ear_{label}", (0.39, 0.34, 0.30))

    for segment in range(4):
        a, b = Vector(TAIL[segment]), Vector(TAIL[segment + 1])
        forward = (b - a).normalized()
        across = forward.cross(Z).normalized()
        up = across.cross(forward)
        for i in range(24):
            t = (i // 8 + 0.6) / 3.2
            angle = TAU * (i % 8 + t * 0.67) / 8
            radial = across * math.cos(angle) + up * math.sin(angle)
            center = a.lerp(b, t) + radial * ((0.49, 0.63, 0.70, 0.43)[segment] * (1 - 0.59 * t if segment == 3 else 1))
            direction = forward * (0.46 + RNG.random() * 0.26) + radial * (0.16 + RNG.random() * 0.15)
            tint, _ = tail_style((segment + t) / 4, angle)
            tint = tuple(0.75 * channel for channel in tint)
            bone = joint_weights(f"tail_{segment + 1}", f"tail_{min(4, segment + 2)}", smoothstep(t))
            mesh.tuft(center, direction, forward.cross(radial), RNG.uniform(0.48, 0.73), bone, tint)


def set_silhouette(mesh):
    """Drop and thrust the complete skull under the raised shoulder line."""
    for index, weights in enumerate(mesh.weights):
        if set(weights).issubset(HEAD_BONES):
            mesh.points[index] += HEAD_OFFSET


def make_materials():
    def material(name, texture, roughness, *, tint=False, clip=False, glow=False, normal=False):
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        mat.use_backface_culling = not clip
        nodes, links = mat.node_tree.nodes, mat.node_tree.links
        bsdf = nodes["Principled BSDF"]
        bsdf.inputs["Roughness"].default_value = roughness

        def image(name, space):
            node = nodes.new("ShaderNodeTexImage")
            node.image = bpy.data.images.load(str(ASSET / "generated" / name), check_existing=True)
            node.image.colorspace_settings.name = space
            return node

        base = image(texture, "sRGB")
        albedo = base.outputs["Color"]
        if tint:
            color_node = nodes.new("ShaderNodeVertexColor")
            color_node.layer_name = "CoatTint"
            multiply = nodes.new("ShaderNodeMixRGB")
            multiply.blend_type = "MULTIPLY"
            multiply.inputs[0].default_value = 1.0
            links.new(albedo, multiply.inputs[1])
            links.new(color_node.outputs["Color"], multiply.inputs[2])
            albedo = multiply.outputs[0]
        links.new(albedo, bsdf.inputs["Base Color"])
        if clip:
            threshold = nodes.new("ShaderNodeMath")
            threshold.operation = "GREATER_THAN"
            threshold.inputs[1].default_value = 0.24
            links.new(base.outputs["Alpha"], threshold.inputs[0])
            links.new(threshold.outputs[0], bsdf.inputs["Alpha"])
        if glow:
            links.new(base.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = 17.0
        if normal:
            normal_map = nodes.new("ShaderNodeNormalMap")
            normal_map.inputs["Strength"].default_value = 0.58
            links.new(image("coat_normal.png", "Non-Color").outputs["Color"], normal_map.inputs["Color"])
            links.new(normal_map.outputs["Normal"], bsdf.inputs["Normal"])
        return mat

    return (material("BigCatCoat", "coat_albedo.png", 0.82, tint=True, normal=True),
            material("BigCatFurCards", "tuft_alpha.png", 0.79, tint=True, clip=True),
            material("BigCatIris", "iris_albedo.png", 0.24, glow=True),
            material("BigCatWetGore", "coat_albedo.png", 0.24, tint=True, normal=True))


def build_armature():
    data = bpy.data.armatures.new("BigCatSkeleton")
    rig = bpy.data.objects.new("BigCatRig", data)
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")

    def add(name, start, end, parent=None):
        bone = data.edit_bones.new(name)
        start, end = Vector(start), Vector(end)
        if name in HEAD_BONES:
            start += HEAD_OFFSET
            end += HEAD_OFFSET
        bone.head, bone.tail = start, end
        if parent:
            bone.parent = data.edit_bones[parent]

    add("root", (0, 0, 0), (0, 1, 0))
    add("pelvis", (0, -2.15, 2.92), (0, -0.95, 2.91), "root")
    add("spine", (0, -0.95, 2.91), (0, 0.43, 2.99), "pelvis")
    add("chest", (0, 0.43, 2.99), (0, 1.68, 3.20), "spine")
    add("neck", (0, 1.51, 2.99), (0, 2.44, 3.58), "chest")
    add("head", (0, 2.44, 3.58), (0, 3.51, 3.58), "neck")
    add("weak_spot", (0, 3.44, 4.04), (0, 3.68, 4.04), "head")
    add("jaw", (0, 2.73, 3.24), (0, 3.59, 3.11), "head")
    for side, label in ((1, "L"), (-1, "R")):
        add(f"eye_{label}", (side * EYE_X, 3.33, EYE_Z), (side * EYE_X, 3.59, EYE_Z), "head")
        add(f"ear_{label}", (side * 0.70, 2.64, 4.38), (side * 1.14, 2.68, 5.31), "head")

    for tag, (hip, knee, paw, parent) in LEGS.items():
        add(f"upper_{tag}", hip, knee, parent)
        add(f"lower_{tag}", knee, paw, f"upper_{tag}")
        add(f"foot_{tag}", paw, (paw[0], paw[1] + 0.71, paw[2]), f"lower_{tag}")
        if tag.startswith("F"):
            add(f"paw_{tag}", (paw[0], paw[1] + 0.70, 0.135),
                (paw[0], paw[1] + 0.89, 0.135), f"foot_{tag}")
    for i, (a, b) in enumerate(zip(TAIL, TAIL[1:]), 1):
        add(f"tail_{i}", a, b, f"tail_{i - 1}" if i > 1 else "pelvis")
    bpy.ops.object.mode_set(mode="OBJECT")
    for bone in rig.pose.bones:
        bone.rotation_mode = "QUATERNION"
    return rig


def envelope(t, times, values):
    """Smoothly pass through a small set of authored pose beats."""
    for i in range(1, len(times)):
        if t <= times[i]:
            alpha = smoothstep((t - times[i - 1]) / (times[i] - times[i - 1]))
            return mix(values[i - 1], values[i], alpha)
    return values[-1]


class Pose:
    def __init__(self, rig):
        self.rig = rig
        self.world = {}

    def parent_space(self, name):
        """Bone rest coordinates with the current parent transform applied."""
        bone = self.rig.data.bones[name]
        if bone.parent:
            rest_parent = bone.parent.matrix_local
            return self.world[bone.parent.name] @ rest_parent.inverted() @ bone.matrix_local
        return bone.matrix_local.copy()

    def set(self, name, rotation=None, location=None, scale=None):
        bone = self.rig.pose.bones[name]
        bone.rotation_quaternion = rotation if rotation is not None else Quaternion()
        bone.location = location if location is not None else (0, 0, 0)
        bone.scale = scale if scale is not None else (1, 1, 1)
        self.world[name] = self.parent_space(name) @ Matrix.LocRotScale(
            bone.location, bone.rotation_quaternion, bone.scale)

    def rotate(self, name, pitch=0, yaw=0, roll=0):
        rest = self.rig.data.bones[name].matrix_local.to_quaternion().inverted()
        rotation = Quaternion(rest @ Z, yaw) @ Quaternion(rest @ X, pitch) @ Quaternion(rest @ Y, roll)
        self.set(name, rotation)

    def leg(self, tag, target, pitch=0, yaw=0, roll=0):
        a, b, c = (f"{part}_{tag}" for part in ("upper", "lower", "foot"))
        hip, knee, paw, parent = LEGS[tag]
        upper = self.parent_space(a)
        inherited = self.world[parent] @ self.rig.data.bones[parent].matrix_local.inverted()
        start = upper.translation
        direction = (Vector(target) - start).normalized()
        length_a = (Vector(knee) - Vector(hip)).length
        length_b = (Vector(paw) - Vector(knee)).length
        distance = max(abs(length_a - length_b) + 0.001,
                       min((Vector(target) - start).length, length_a + length_b - 0.001))
        # The knee pole follows the body as it turns. Fore elbows bend back;
        # hind stifles fold forward.
        bias = Vector((math.copysign(0.11, hip[0]), -1 if tag[0] == "F" else 1, 0))
        bias = inherited.to_quaternion() @ bias
        bend = (bias - direction * bias.dot(direction)).normalized()
        along = (length_a ** 2 - length_b ** 2 + distance ** 2) / (2 * distance)
        height = math.sqrt(max(0, length_a ** 2 - along ** 2))
        knee_target = start + direction * along + bend * height
        tip_target = start + direction * distance

        for name, tip in ((a, knee_target), (b, tip_target)):
            frame = self.parent_space(name)
            local = frame.to_quaternion().inverted() @ (tip - frame.translation)
            self.set(name, Y.rotation_difference(local.normalized()))
        desired = Quaternion(Z, yaw) @ Quaternion(X, pitch) @ Quaternion(Y, roll)
        self.set(c, self.parent_space(c).to_quaternion().inverted() @ desired)
        if tag.startswith("F"):
            self.set(f"paw_{tag}")


def animate_pose(rig, name, t):
    pose = Pose(rig)
    paws = {tag: Vector(leg[2]) for tag, leg in LEGS.items()}
    toes = dict.fromkeys(LEGS, (0, 0, 0))
    dx = dy = dz = roll = pitch = yaw = jaw = ear_fold = 0.0
    head_pitch = neck_pitch = -0.10
    spine = pelvis = head_yaw = neck_yaw = 0.0
    chest = 0.08
    wave = math.sin(TAU * t * 0.65)
    tail_scale = 1.0
    tail_curl = 0.0
    if name == "idle":
        phase = TAU * t / 3.2
        breath = math.sin(phase * 2)
        dz, chest = 0.035 * breath, 0.08 + 0.023 * breath
        head_pitch = -0.10 + 0.04 * math.sin(phase + 0.6)
        head_yaw = 0.11 * math.sin(phase)
        ear_fold = 0.14 * math.sin(phase)
        wave = math.sin(phase)
    elif name in ("walk", "run"):
        running = name == "run"
        duration = 0.80 if running else 1.20
        stance = 0.46 if running else 0.66
        stride = duration * (6.6 if running else 3.2)
        phase = t / duration
        wave = math.sin(TAU * phase)
        dz = (-0.30 + 0.16 * math.cos(TAU * phase * 2)) if running else -0.21 + 0.065 * math.cos(TAU * phase * 2)
        roll = 0.042 * wave
        pelvis = 0.16 * wave if running else 0.057 * wave
        spine = -0.17 * wave if running else -0.041 * wave
        chest = -0.10 * wave if running else -0.035 * wave
        neck_pitch = -0.10 - 0.045 * wave
        head_pitch = -0.10 + 0.045 * math.cos(TAU * phase * 2)
        offsets = (0.48, 0.61, 0.0, 0.13) if running else (0.16, 0.66, 0.0, 0.50)
        half_step = 0.5 * stride * stance
        for tag, offset in zip(LEGS, offsets):
            p = (phase - offset) % 1.0
            if p < stance:
                paws[tag].y += half_step * (1 - 2 * p / stance)
            else:
                swing = (p - stance) / (1 - stance)
                paws[tag].y += half_step * (2 * smoothstep(swing) - 1)
                paws[tag].z += (0.74 if running else 0.37) * math.sin(math.pi * swing) ** 1.5
                toe_pitch = -0.39 * math.sin(TAU * swing)
                paws[tag].z += 0.40 * abs(toe_pitch)
                toes[tag] = (toe_pitch, 0, 0)
    elif name == "swipe":
        beats = (0, 0.31, 0.70, 0.84, 1.04, 1.55)
        def swipe(values):
            return envelope(t, beats, values)
        dz = swipe((0, -0.12, 0.12, -0.24, -0.18, 0))
        dy = swipe((0, -0.14, -0.40, 0.64, 0.38, 0))
        dx = swipe((0, -0.05, -0.27, -0.26, 0.04, 0))
        yaw = swipe((0, 0.05, -0.29, 0.32, 0.12, 0))
        roll = swipe((0, -0.08, -0.19, 0.14, 0.07, 0))
        head_pitch = -0.10 + swipe((0, -0.04, 0.21, -0.30, -0.04, 0))
        jaw = swipe((0, -0.05, -0.18, -0.36, -0.10, 0))
        paws["FL"].x += swipe((0, 0.36, 1.03, -1.59, -0.37, 0))
        paws["FL"].y += swipe((0, 0.35, -0.69, 2.21, 0.91, 0))
        paws["FL"].z += swipe((0, 0.22, 2.22, 1.17, 0.29, 0))
        toes["FL"] = (swipe((0, -0.26, -1.10, -0.12, 0.18, 0)), yaw, -roll)
    elif name == "pounce":
        beats = (0, 0.48, 1.0, 1.10, 1.31, 1.64, 1.90, 2.09, 2.40, 2.90)
        def leap(values):
            return envelope(t, beats, values)
        dy = leap((0, -0.32, -0.54, -0.17, 0.23, 0.20, 0.26, 0.39, 0.17, 0))
        dz = leap((0, -0.30, -0.37, -0.23, 0.27, 0.27, -0.30, -0.53, -0.25, 0))
        pitch = leap((0, -0.12, -0.16, 0.14, 0.20, -0.05, -0.19, -0.15, 0.09, 0))
        head_pitch = leap((0, -0.17, -0.22, 0.12, -0.12, -0.12, 0.22, 0.13, -0.12, 0))
        tail_scale = 1.6
        pelvis = 0.06 * math.sin(t * TAU * 3) * smoothstep(t / 0.35) * (1 - smoothstep((t - 0.82) / 0.28))
        for tag in ("FL", "FR"):
            paws[tag].y += leap((0, 0.16, 0.24, -0.42, 1.32, 1.44, 0.91, 0.70, 0.43, 0))
            paws[tag].z += leap((0, 0, 0, 0.38, 1.97, 1.31, 0.40, 0, 0, 0))
            toes[tag] = (leap((0, 0, 0, -0.45, -0.13, 0.27, 0.49, 0.13, 0, 0)), 0, 0)
        for tag in ("HL", "HR"):
            paws[tag].y += leap((0, 0.49, 0.69, 0.04, -0.55, 0.18, 0.66, 0.63, 0.21, 0))
            paws[tag].z += leap((0, 0, 0, 0.07, 0.78, 1.84, 0.96, 0.22, 0, 0))
            toes[tag] = (leap((0, 0, 0.13, 0.5, 0.84, -0.36, -0.41, -0.10, 0, 0)), 0, 0)
    elif name == "roar":
        beats = (0, 0.42, 0.8, 1.12, 1.70, 2.20, 2.60)
        def yowl(values):
            return envelope(t, beats, values)
        dz = yowl((0, -0.27, -0.20, -0.15, -0.17, -0.19, 0))
        chest = yowl((0, -0.17, 0.28, 0.18, 0.18, 0.02, 0))
        neck_pitch = yowl((0, -0.15, 0.39, 0.21, 0.18, 0.04, 0))
        head_pitch = yowl((0, -0.08, 0.12, -0.11, -0.11, -0.02, 0))
        jaw = yowl((0, -0.19, -0.71, -0.92, -0.83, -0.33, 0))
        ear_fold = yowl((0, 0.12, 0.52, 0.77, 0.65, 0.42, 0))
        head_yaw = 0.069 * math.sin(TAU * t * 2.4) * abs(jaw)
    elif name == "hit":
        shudder = envelope(t, (0, 0.10, 0.23, 0.50), (0, 1, -0.36, 0))
        dz, dy, dx = -0.19 * abs(shudder), -0.31 * shudder, -0.11 * shudder
        head_pitch, head_yaw = 0.20 * shudder, 0.37 * shudder
        neck_pitch, ear_fold, jaw = -0.11 * shudder, 0.70 * abs(shudder), -0.23 * abs(shudder)
    elif name == "death":
        beats = (0, 0.46, 0.91, 1.45, 2.03, 2.43, 3.16, 4.0)
        def collapse(values):
            return envelope(t, beats, values)
        dz = collapse((0, -0.27, -0.42, -0.48, -0.80, -0.81, -0.79, -0.79))
        dx = collapse((0, 0.11, 0.36, 0.72, 1.54, 1.64, 1.59, 1.59))
        dy = collapse((0, 0.09, 0.31, 0.31, 0.66, 0.72, 0.67, 0.67))
        roll = collapse((0, -0.05, 0.14, 0.46, 1.25, 1.34, 1.30, 1.30))
        pitch = collapse((0, 0.14, -0.11, -0.06, -0.04, -0.04, -0.04, -0.04))
        neck_pitch = collapse((0, 0.16, -0.10, -0.13, -0.06, -0.04, -0.01, -0.01))
        head_yaw = collapse((0, -0.29, 0.23, 0.27, 0.23, 0.13, 0.15, 0.15))
        neck_yaw = 0.23 * smoothstep((t - 1.14) / 0.81)
        jaw = collapse((0, -0.37, -0.44, -0.48, -0.14, -0.21, -0.15, -0.15))
        ear_fold = collapse((0, 0.53, 0.29, 0.51, 0.72, 0.64, 0.61, 0.61))
        tail_scale = 1.0 - smoothstep((t - 0.53) / 2.23)
        tail_curl = -0.25 * smoothstep((t - 0.46) / 1.47)
        for tag, target in paws.items():
            target.z += 0.89 * smoothstep((t - 0.5) / 1.48)
            target.y += (0.53 if tag[0] == "H" else -0.49) * smoothstep((t - 0.34) / 1.42)
            toes[tag] = (-0.40 * smoothstep((t - 0.9) / 1.1), 0, roll)

    rotation = Quaternion(Z, yaw) @ Quaternion(Y, roll) @ Quaternion(X, pitch)
    # Keep the torso over the planted feet as it pitches or rolls.
    pivot = Vector((0, 0, 2.85))
    translation = Vector((dx, dy, dz)) + pivot - rotation @ pivot
    pose.set("root", rotation, translation)
    pose.rotate("pelvis", pelvis)
    pose.rotate("spine", spine)
    pose.rotate("chest", chest)
    pose.rotate("neck", neck_pitch, neck_yaw)
    pose.rotate("head", head_pitch, head_yaw, -roll * 0.28)
    pose.rotate("jaw", jaw)
    pose.set("weak_spot")
    for side, label in ((1, "L"), (-1, "R")):
        pose.set(f"eye_{label}")
        pose.rotate(f"ear_{label}", ear_fold, side * ear_fold * 0.70)
    for i in range(1, 5):
        pose.rotate(f"tail_{i}", tail_scale * (0.06 * wave + 0.032 * i),
                    tail_curl + tail_scale * (0.18 + 0.017 * i) * wave)
    for tag, target in paws.items():
        if name == "death":
            down = smoothstep((t - 0.64) / 1.4)
            # Fold the legs with the fall, retaining ground contact during the stumble.
            target = target.lerp(pose.world["root"] @ target, down)
            clearance = max(down, 0.70 * abs(math.sin(roll)))
            target.z = max(0.29 + 0.80 * clearance, target.z)
        pose.leg(tag, target, *toes[tag])


CLIPS = (
    ("idle", 3.2), ("walk", 1.2), ("run", 0.8), ("swipe", 1.55),
    ("pounce", 2.9), ("roar", 2.6), ("hit", 0.5), ("death", 4.0),
)


def animate(rig):
    animation = rig.animation_data_create()
    for name, duration in CLIPS:
        action = bpy.data.actions.new(name)
        animation.action = action
        frames = round(duration * FPS)
        previous = {}
        for frame in range(frames + 1):
            animate_pose(rig, name, duration * frame / frames)
            for bone in rig.pose.bones:
                rotation = bone.rotation_quaternion
                if bone.name in previous:
                    rotation.make_compatible(previous[bone.name])
                previous[bone.name] = rotation.copy()
                bone.keyframe_insert("rotation_quaternion", frame=frame, group=bone.name)
                if bone.name == "root":
                    bone.keyframe_insert("location", frame=frame, group=bone.name)
        for curve in action.fcurves:
            for point in curve.keyframe_points:
                point.interpolation = "LINEAR"
        animation.action = None
        track = animation.nla_tracks.new()
        track.name = name
        track.strips.new(name, 0, action)
        track.mute = True
    for track in animation.nla_tracks:
        track.mute = False


def audit_ground_clearance(rig, obj):
    """Sample every clip, including the ruff, against the studio/game floor."""
    for name, duration in CLIPS:
        minimum = float("inf")
        for t in (0.0, duration * 0.25, duration * 0.5, duration * 0.75, duration):
            animate_pose(rig, name, t)
            bpy.context.view_layer.update()
            evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
            sample = min(vertex.co.z for vertex in evaluated.data.vertices)
            minimum = min(minimum, sample)
        print(f"[big_cat] {name} ground minimum: {minimum:.3f} m", flush=True)
        if name == "death":
            assert minimum > -0.035, f"Ruff/body clips the death floor: {minimum:.3f} m"


def render_studio(rig, directory):
    """Renders are optional and remain outside the game assets."""
    scene = bpy.context.scene
    for track in rig.animation_data.nla_tracks:
        track.mute = True
    scene.frame_set(0)
    animate_pose(rig, "idle", 0)
    bpy.context.view_layer.update()

    def aim(obj, position):
        obj.rotation_euler = (Vector(position) - obj.location).to_track_quat("-Z", "Y").to_euler()

    def light(name, position, color, energy, size):
        data = bpy.data.lights.new(name, "AREA")
        obj = bpy.data.objects.new(name, data)
        scene.collection.objects.link(obj)
        data.energy, data.color, data.shape, data.size = energy, color, "DISK", size
        obj.location = position
        aim(obj, (0, -0.2, 2.45))

    bpy.ops.mesh.primitive_plane_add(size=200)
    mat = bpy.data.materials.new("Studio floor")
    mat.diffuse_color = (0.085, 0.105, 0.126, 1)
    mat.use_nodes = True
    shader = mat.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = mat.diffuse_color
    shader.inputs["Roughness"].default_value = 0.82
    bpy.context.object.data.materials.append(mat)

    world = bpy.data.worlds.new("Studio")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.175, 0.215, 0.29, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.38
    scene.world = world
    light("Warm key", (5, 8, 10), (1, 0.84, 0.69), 3550, 5.2)
    light("Soft fill", (-5, 7, 6), (0.62, 0.78, 1), 2050, 5)
    light("Cold rim", (-4, -7, 8), (0.63, 0.80, 1), 5000, 4.5)
    light("Overhead", (3, -5, 12), (1, 0.91, 0.78), 2100, 7)

    camera = bpy.data.objects.new("Studio camera", bpy.data.cameras.new("Studio camera"))
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera.data.type = "ORTHO"
    camera.data.clip_end = 200
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 36
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 5
    scene.cycles.transparent_max_bounces = 8
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 6
    directory.mkdir(parents=True, exist_ok=True)
    scene.use_nodes = True
    compositor = scene.node_tree
    compositor.nodes.clear()
    layers = compositor.nodes.new("CompositorNodeRLayers")
    bloom = compositor.nodes.new("CompositorNodeGlare")
    bloom.glare_type = "FOG_GLOW"
    bloom.quality = "HIGH"
    bloom.threshold = 2.2
    output = compositor.nodes.new("CompositorNodeComposite")
    compositor.links.new(layers.outputs["Image"], bloom.inputs["Image"])
    compositor.links.new(bloom.outputs["Image"], output.inputs["Image"])
    views = (
        ("front", (0, 15, 5.0), (0, 0.3, 2.48), 7.7, (900, 920)),
        ("three-quarter", (9.5, 13.1, 6.2), (0.2, -0.6, 2.48), 11.2, (1200, 900)),
        ("side", (15, 0, 4.3), (0, -1.25, 2.60), 12.4, (1250, 810)),
        ("face", (1.6, 13.0, 6.4), (0, 3.18, 3.48), 4.15, (900, 1050)),
    )

    def capture(name, position, target, scale, size):
        camera.location = position
        aim(camera, target)
        camera.data.ortho_scale = scale
        scene.render.resolution_x, scene.render.resolution_y = size
        scene.render.filepath = str(directory / f"{name}.png")
        bpy.ops.render.render(write_still=True)

    for view in views:
        capture(*view)
    animate_pose(rig, "swipe", 0.76)
    bpy.context.view_layer.update()
    capture("swipe", (10.5, 14, 6.2), (0.4, 0.7, 2.65), 10.8, (1200, 900))
    animate_pose(rig, "death", 2.75)
    bpy.context.view_layer.update()
    capture("death", (11.5, 12.5, 7.2), (1.0, -0.2, 1.55), 12.0, (1200, 900))


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--renders", type=Path)
    options = args.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = FPS
    mesh = CatMesh()
    body(mesh)
    build_face(mesh)
    body_fur_and_wounds(mesh)
    fur_cards(mesh)
    set_silhouette(mesh)
    rig = build_armature()
    obj = mesh.object(rig, make_materials())
    audit_ground_clearance(rig, obj)
    animate(rig)
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.gltf(
        filepath=str(ASSET / "big_cat.glb"),
        export_format="GLB",
        use_selection=True,
        export_tangents=True,
        # The coat's tint (cream, silver-grey, the dark points, the matted and
        # bloodied tufts) lives in the CoatTint colour attribute, multiplied
        # into the albedo. "MATERIAL" only exports a colour attribute that
        # feeds Base Color directly, which the multiply does not, so the
        # tint was dropped and the game drew the bare pale atlas.
        export_vertex_color="ACTIVE",
        export_all_vertex_colors=False,
        export_animation_mode="NLA_TRACKS",
        export_force_sampling=True,
        export_optimize_animation_size=True,
    )
    if options.renders:
        render_studio(rig, options.renders)


if __name__ == "__main__":
    main()
