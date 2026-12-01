"""Build the grenades, in Blender.

    blender -b --factory-startup --python tools/build_grenade.py

Writes three models under godot/assets/equipment/, in metres, with the fuse
up (+Y in Godot after the glTF Y-up conversion):

- `frag/frag.glb`: a round fragmentation grenade of the M67 pattern, 64 mm
  across, the centre of the body at the origin.
- `flash/flash.glb`: a flashbang of the M84 pattern, a slim steel tube with
  rows of vent ports and a pale band.
- `smoke/smoke.glb`: a smoke grenade of the M18 pattern, a wide olive can
  with a pale top band and a dark lid.

All three share the same fuse head, spoon, and pull ring, with the fuse's
base at the same height, so a hand holds each the same way.

Separate nodes so the first-person throw can move them: `Body` (the olive
steel sphere with its yellow filler band and the fuse well's collar), `Fuse`
(the steel fuse head), `Spoon` (the safety lever, pressed along the body),
and `Pin` (the pull ring and its split pin through the fuse head). Everything
is built here with bmesh, so the grenade has no source files to fetch.

Every face carries a finish zone (tools/weapon_finish.py FINISHES), and
tools/weapon_equipment.py bakes and composes each grenade's maps on fresh UVs:
olive enamel chipped to steel on edges, grime round the fuse, the stencilled
name and lot number, and a dull zinc fuse. It writes
`<kind>_albedo/normal/orm.png` and `<kind>.tres` beside each glb, and a
rebuild writes the same bytes.
"""

from __future__ import annotations

import math
from pathlib import Path

import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import weapon_equipment  # noqa: E402
from weapon_shapes import canonical  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "godot" / "assets" / "equipment"
# Cylinder bodies (flash, smoke): radius and length; the fuse sits on top.
FLASH_RADIUS = 0.021
FLASH_LENGTH = 0.11
SMOKE_RADIUS = 0.031
SMOKE_LENGTH = 0.1

# Blender axes: +Z up (Godot +Y), +X right, -Y toward the viewer (Godot +Z).
BODY_RADIUS = 0.032
FUSE_RADIUS = 0.0095
FUSE_BASE = 0.0285
FUSE_TOP = 0.046
# The frag's yellow band, in degrees of latitude.
BAND = (46.0, 52.0)
# The spoon lies on this side of the body (+X), the ring on the other (-X).


# Painted objects of the grenade being built, by name.
OBJECTS: dict = {}
TEXTURE_SIZE = 1024


def finish(name: str, bm: bmesh.types.BMesh, zones, smooth: bool = True, convex: bool = False):
    """Links `bm` as an object on the painted material, each face in the
    zone its material index picks from `zones` (FINISHES names), smooth
    shaded with edges sharper than 40 degrees kept hard."""
    # Faces point out: the painted material culls back faces (the old
    # flat colours were double-sided and hid lathes wound inward). `lathe`
    # turns its faces out itself (`convex`): Blender's guess goes wrong where
    # the frag's collar meets the sphere.
    if not convex:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    bm.normal_update()
    layer = weapon_equipment.zone_layer(bm)
    for face in bm.faces:
        face[layer] = weapon_equipment.FINISH_IDS[zones[min(face.material_index, len(zones) - 1)]]
        face.material_index = 0
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for poly in me.polygons:
        poly.use_smooth = True
    # Caps and steps stay hard; a lathe's sides and the spoon's crown shade
    # round (`smooth` False keeps more of the spoon's folds hard).
    me.set_sharp_from_angle(angle=math.radians(40.0 if smooth else 30.0))
    me.materials.append(weapon_equipment.material())
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    OBJECTS[name] = obj
    return obj


def lathe(bm, profile, sides, material_index=0, z_offset=0.0):
    """A surface of revolution about Z from (radius, height) points, bottom up,
    capped where the radius is not zero."""
    rings = []
    for r, z in profile:
        if r < 1e-6:
            rings.append([bm.verts.new((0.0, 0.0, z + z_offset))])
            continue
        rings.append(
            [
                bm.verts.new(
                    (
                        r * math.cos(math.tau * k / sides),
                        r * math.sin(math.tau * k / sides),
                        z + z_offset,
                    )
                )
                for k in range(sides)
            ]
        )
    faces = []
    for i, (a, b) in enumerate(zip(rings, rings[1:])):
        if len(a) == 1 and len(b) == 1:
            continue
        # The profile runs bottom to top round the outside, so its outward
        # normal is its direction turned clockwise.
        (r0, z0), (r1, z1) = profile[i], profile[i + 1]
        nr, nz = z1 - z0, -(r1 - r0)
        for k in range(sides):
            n = (k + 1) % sides
            if len(a) == 1:
                face = bm.faces.new((a[0], b[k], b[n]))
            elif len(b) == 1:
                face = bm.faces.new((a[k], b[0], a[n]))
            else:
                face = bm.faces.new((a[k], b[k], b[n], a[n]))
            angle = math.tau * (k + 0.5) / sides
            face.normal_update()
            if face.normal.dot(Vector((nr * math.cos(angle), nr * math.sin(angle), nz))) < 0.0:
                face.normal_flip()
            faces.append(face)
    for f in faces:
        f.material_index = material_index
    for ring, up in ((rings[0], -1.0), (rings[-1], 1.0)):
        if len(ring) > 1:
            cap = bm.faces.new(tuple(ring))
            cap.normal_update()
            if cap.normal.z * up < 0.0:
                cap.normal_flip()
            cap.material_index = material_index
    return faces


def body():
    """The sphere, flattened a hair at the poles, with a raised collar round
    the fuse well and a yellow filler band below it."""
    bm = bmesh.new()
    profile = []
    steps = 28
    # From the bottom pole to where the collar starts.
    top = math.acos(FUSE_RADIUS * 1.25 / BODY_RADIUS)
    # Rings exactly at the band's edges, so its edges run true round the
    # sphere instead of stepping from face to face.
    angles = {-math.pi / 2 + (math.pi / 2 + top) * i / steps for i in range(steps + 1)}
    angles = sorted(angles | {math.radians(BAND[0]), math.radians(BAND[1])})
    for a in angles:
        profile.append((BODY_RADIUS * math.cos(a), BODY_RADIUS * 0.985 * math.sin(a)))
    profile[0] = (0.0, profile[0][1])
    lathe(bm, profile, 64, 0)
    # Mark the band yellow.
    for face in bm.faces:
        c = face.calc_center_median()
        lat = math.degrees(math.atan2(c.z / 0.985, math.hypot(c.x, c.y)))
        if BAND[0] < lat < BAND[1]:
            face.material_index = 1
    # The collar the fuse screws into.
    collar_z = BODY_RADIUS * 0.985 * math.sin(top)
    lathe(
        bm,
        [
            (FUSE_RADIUS * 1.25, collar_z - 0.001),
            (FUSE_RADIUS * 1.28, collar_z + 0.0015),
            (FUSE_RADIUS * 1.15, FUSE_BASE),
            (0.0, FUSE_BASE),
        ],
        48,
        2,
    )
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    return finish("Body", bm, ["od_paint", "yellow_paint", "zinc"], convex=True)


def fuse():
    """The fuse head: a squat cylinder with a shoulder, the striker housing,
    and the pin's lugs on the ring side."""
    bm = bmesh.new()
    lathe(
        bm,
        [
            (FUSE_RADIUS, FUSE_BASE),
            (FUSE_RADIUS, FUSE_BASE + 0.007),
            (FUSE_RADIUS * 0.82, FUSE_BASE + 0.009),
            (FUSE_RADIUS * 0.8, FUSE_TOP - 0.002),
            (FUSE_RADIUS * 0.7, FUSE_TOP),
            (0.0, FUSE_TOP),
        ],
        48,
        0,
    )
    # Two lugs either side of the pin hole, on the -X side.
    for y in (-0.0045, 0.0045):
        lug = bmesh.ops.create_cube(bm, size=1.0)["verts"]
        bmesh.ops.transform(
            bm,
            matrix=Matrix.Translation((-FUSE_RADIUS * 0.95, y, FUSE_BASE + 0.012))
            @ Matrix.Diagonal((0.006, 0.0022, 0.008, 1.0)),
            verts=lug,
        )
    return finish("Fuse", bm, ["zinc"], convex=True)


def spoon(cylinder=None):
    """The safety lever, a pressed-steel channel: its top end hooks down
    over the striker hinge on the ring side, it runs across the top of the
    fuse head and rounds over its shoulder on the +X side, then follows the
    body down (or runs straight down a can of `cylinder` = (radius,
    length)), narrowing toward a rounded tip. Its section is crowned with
    both edges flanged in toward the body, as a stamping is, so its edges
    catch the light and chip like the real one's (a flat strip with a
    square bend read as a box over the fuse)."""
    bm = bmesh.new()
    thickness = 0.0008
    # The path along the lever's centre line, from the hook to the tip.
    path = [Vector((-FUSE_RADIUS * 0.62, 0.0, FUSE_TOP - 0.0035)),
            Vector((-FUSE_RADIUS * 0.6, 0.0, FUSE_TOP - 0.0012)),
            Vector((-FUSE_RADIUS * 0.48, 0.0, FUSE_TOP + 0.0008))]
    for k in range(6):
        path.append(Vector((-FUSE_RADIUS * 0.3 + FUSE_RADIUS * 0.95 * k / 5, 0.0, FUSE_TOP + 0.0012)))
    # Round over the shoulder: a quarter turn of 4.5 mm radius.
    bend_r = 0.0045
    cx, cz = FUSE_RADIUS * 0.65, FUSE_TOP + 0.0012 - bend_r
    for k in range(1, 8):
        a = math.pi / 2 * (1.0 - k / 7)
        path.append(Vector((cx + bend_r * math.cos(a), 0.0, cz + bend_r * math.sin(a))))
    path.append(Vector((cx + bend_r + 0.0006, 0.0, FUSE_BASE + 0.004)))
    if cylinder is None:
        r = BODY_RADIUS + 0.0017
        for i in range(24):
            a = math.radians(60.0 - 92.0 * i / 23)
            path.append(Vector((r * math.cos(a), 0.0, r * 0.985 * math.sin(a))))
    else:
        radius, length = cylinder
        r = radius + 0.0017
        for i in range(12):
            path.append(Vector((r, 0.0, FUSE_BASE - 0.002 - length * 0.8 * i / 11)))
    n = len(path)
    # Width along the lever: 13 mm over the fuse, 9 mm down the body, the
    # tip rounded off over its last few rings.
    def half_width(i):
        t = i / (n - 1)
        w = 0.0066 + (0.0045 - 0.0066) * min(max((t - 0.25) / 0.5, 0.0), 1.0)
        tip = max(n - 1 - i, 0)
        if tip < 3:
            w *= (0.55, 0.8, 0.93)[tip]
        hook = i
        if hook < 2:
            w *= (0.8, 0.95)[hook]
        return w
    rings = []
    for i, p in enumerate(path):
        prev = path[max(i - 1, 0)]
        nxt = path[min(i + 1, n - 1)]
        tangent = (nxt - prev).normalized()
        normal = tangent.cross(Vector((0.0, 1.0, 0.0))).normalized()
        if normal.dot(p - Vector((0.0, 0.0, FUSE_BASE * 0.5))) < 0:
            normal = -normal
        side = Vector((0.0, 1.0, 0.0))
        w = half_width(i)
        # Flanges deeper down the body than over the fuse head.
        f = 0.0010 if i < 15 else 0.0016
        crown = 0.0006
        e = min(0.0007, w * 0.2)
        outer = [(-w, -f), (-w + e, 0.0), (0.0, crown), (w - e, 0.0), (w, -f)]
        inner = [(w - thickness, -f), (w - e - thickness * 0.5, -thickness), (0.0, crown - thickness),
                 (-w + e + thickness * 0.5, -thickness), (-w + thickness, -f)]
        rings.append([bm.verts.new(p + side * a + normal * b) for a, b in outer + inner])
    m = len(rings[0])
    for a, b in zip(rings, rings[1:]):
        for k in range(m):
            q = (k + 1) % m
            bm.faces.new((a[k], a[q], b[q], b[k]))
    bm.faces.new(tuple(reversed(rings[0])))
    bm.faces.new(tuple(rings[-1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return finish("Spoon", bm, ["od_paint"], smooth=True)


def pin():
    """The pull ring on the -X side, standing a little off the fuse, and the
    split pin through the lugs."""
    bm = bmesh.new()
    major, minor = 0.0115, 0.0011
    centre = Vector((-FUSE_RADIUS - 0.004 - major, 0.0, FUSE_BASE + 0.010))
    sides, segments = 12, 48
    rings = []
    for i in range(segments):
        u = math.tau * i / segments
        ring_centre = centre + Vector((major * math.cos(u), 0.0, major * math.sin(u)))
        out = Vector((math.cos(u), 0.0, math.sin(u)))
        rings.append(
            [
                bm.verts.new(
                    ring_centre
                    + out * (minor * math.cos(math.tau * k / sides))
                    + Vector((0.0, minor * math.sin(math.tau * k / sides), 0.0))
                )
                for k in range(sides)
            ]
        )
    for i in range(segments):
        a, b = rings[i], rings[(i + 1) % segments]
        for k in range(sides):
            n = (k + 1) % sides
            bm.faces.new((a[k], b[k], b[n], a[n]))
    # The pin: a thin rod from the ring through both lugs.
    rod = bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        segments=12,
        radius1=0.0008,
        radius2=0.0008,
        depth=0.014,
    )["verts"]
    bmesh.ops.transform(
        bm,
        matrix=Matrix.Translation((-FUSE_RADIUS - 0.0015, 0.0, FUSE_BASE + 0.012))
        @ Matrix.Rotation(math.pi / 2, 4, "X"),
        verts=rod,
    )
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return finish("Pin", bm, ["ring"])


def can(name, radius, length, zones, band_at, vents):
    """A cylindrical grenade body from the fuse's base down: chamfered ends,
    a coloured band `band_at` (fraction from the top), and `vents` rows of
    round ports (flashbang) or a ring of holes in the lid (smoke), modelled
    as dark insets."""
    bm = bmesh.new()
    top = FUSE_BASE
    bottom = top - length
    c = 0.0025
    # Rings at the band's edges, so the band has faces of its own.
    band = sorted({top - length * f for f in band_at if top - length * f < top - c - 1e-4}, reverse=False)
    profile = [
        (0.0, bottom),
        (radius - c, bottom),
        (radius, bottom + c),
        *[(radius, z) for z in band],
        (radius, top - c),
        (radius - c, top),
        (FUSE_RADIUS * 1.05, top),
        (0.0, top),
    ]
    lathe(bm, profile, 64, 0)
    for face in bm.faces:
        cz = face.calc_center_median().z
        from_top = (top - cz) / length
        if band_at[0] < from_top < band_at[1] and abs(face.normal.z) < 0.5:
            face.material_index = 1
        if face.normal.z > 0.9:
            face.material_index = 2
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    body = finish(name, bm, zones, convex=True)
    if vents:
        # Ports: round holes through the tube, cut as 1.2 mm pockets with
        # painted walls and a dark floor (the charge inside).
        holes = bmesh.new()
        for row in range(vents):
            z = top - length * (0.3 + 0.45 * row / max(vents - 1, 1))
            for k in range(8):
                a = math.tau * (k + 0.5 * row) / 8
                port = bmesh.ops.create_cone(
                    holes, cap_ends=True, segments=24, radius1=0.0033, radius2=0.0033, depth=0.0024
                )["verts"]
                m = (
                    Matrix.Translation((radius * math.cos(a), radius * math.sin(a), z))
                    @ Matrix.Rotation(a, 4, "Z")
                    @ Matrix.Rotation(math.pi / 2, 4, "Y")
                )
                bmesh.ops.transform(holes, matrix=m, verts=port)
        bmesh.ops.recalc_face_normals(holes, faces=holes.faces)
        holes.normal_update()
        for face in holes.faces:
            # The cutter's caps become the pockets' floors.
            centre = face.calc_center_median()
            radial = Vector((centre.x, centre.y, 0.0)).normalized()
            face.material_index = 1 if abs(face.normal.dot(radial)) > 0.9 else 0
        cutter = finish(name + "Cut", holes, ["grey_paint", "rubber"])
        OBJECTS.pop(name + "Cut")
        mod = body.modifiers.new("Ports", "BOOLEAN")
        mod.operation = "DIFFERENCE"
        mod.solver = "EXACT"
        mod.object = cutter
        bpy.context.view_layer.objects.active = body
        bpy.ops.object.modifier_apply(modifier=mod.name)
        bpy.data.objects.remove(cutter)
        tri = bmesh.new()
        tri.from_mesh(body.data)
        bmesh.ops.triangulate(tri, faces=[f for f in tri.faces if len(f.verts) > 4])
        tri.to_mesh(body.data)
        tri.free()
        # Booleans return faces in memory order: sort them, so a rebuild
        # writes the same bytes. Sorting rebuilds the mesh without its zone
        # layer, so the faces are zoned again from where they sit.
        canonical(body)
        ids = weapon_equipment.FINISH_IDS
        mesh = body.data
        layer = mesh.attributes.get(weapon_equipment.weapon_finish.ZONE_ATTRIBUTE) or mesh.attributes.new(
            weapon_equipment.weapon_finish.ZONE_ATTRIBUTE, "INT", "FACE")
        values = []
        for poly in mesh.polygons:
            ctr, nrm = poly.center, poly.normal
            r = math.hypot(ctr.x, ctr.y)
            radial = Vector((ctr.x, ctr.y, 0.0)).normalized() if r > 1e-6 else Vector((0.0, 0.0, 1.0))
            from_top = (top - ctr.z) / length
            if r < radius - 0.0006 and abs(nrm.dot(radial)) > 0.9 and abs(nrm.z) < 0.5:
                values.append(ids["rubber"])
            elif r < radius - 0.0001 and abs(nrm.dot(radial)) < 0.6 and abs(nrm.z) < 0.9 and \
                    bottom + c < ctr.z < top - c:
                values.append(ids[zones[0]])
            elif nrm.z > 0.9:
                values.append(ids[zones[2]])
            elif band_at[0] < from_top < band_at[1] and abs(nrm.z) < 0.5:
                values.append(ids[zones[1]])
            else:
                values.append(ids[zones[0]])
        layer.data.foreach_set("value", values)
        mesh.set_sharp_from_angle(angle=math.radians(40.0))


LOT_YELLOW = (0.72, 0.6, 0.16)
STENCIL_DARK = (0.07, 0.07, 0.065)
STENCIL_PALE = (0.78, 0.76, 0.68)
# Each grenade's finish: its stencils (tools/weapon_finish.py `_stencils`),
# on the side that faces the player when held (-Y), and a second set on +Y.
# Where each grenade rubs (`rubbed` in tools/weapon_finish.py): a grenade
# lives on a vest, in a pouch, and in the hand, so its paint wears thin to
# the steel where it bears: the frag's bottom and its widest girth, a can's
# bottom rim and its flats either side. (No `handled`: its polish turned the
# frag's enamel into a glossy, plastic-looking hotspot.)
# The girth rubs sit fore and aft (0 and 180 degrees), clear of the stencils
# at +-90: one at 250 wore a bare patch through the lettering on the side the
# player sees.
FRAG_RUB = [((0.0, 0.0, -BODY_RADIUS), 0.03)] + [
    ((BODY_RADIUS * math.cos(a), BODY_RADIUS * math.sin(a), -0.004), 0.016)
    for a in (math.radians(d) for d in (0.0, 180.0))
]


# How far a rubbed flat wears through (weapon_finish `rub_flat`): a grenade's
# thin enamel goes through to the steel in patches, where a gun's coat only
# thins (`RUB_FLAT`).
GRENADE_RUB = 1.4


def can_rub(radius, length, flats=True):
    """A can's rubs: its bottom rim, and either its flats either side (the
    flashbang's grey paint) or its top rim. An M18-style smoke can wears at
    its rims, where it is dropped and knocked; rubbed flats wore two broad
    pale patches straight through its stencils, read as pasted-on blotches."""
    bottom = FUSE_BASE - length
    rubs = [((radius * math.cos(a), radius * math.sin(a), bottom + 0.002), radius * 1.1)
            for a in (math.radians(d) for d in (0.0, 120.0, 240.0))]
    if flats:
        return rubs + [((0.0, s * radius, bottom + length * 0.45), length * 0.35) for s in (-1.0, 1.0)]
    # Tight round the top rim: wider, they wore patches down onto the pale
    # band below it rather than chips along the rim.
    return rubs + [((radius * math.cos(a), radius * math.sin(a), FUSE_BASE - 0.001), radius * 0.4)
                   for a in (math.radians(d) for d in (60.0, 200.0, 320.0))]


FINISHES = {
    "frag": {
        "rubbed": FRAG_RUB,
        "rub_flat": GRENADE_RUB,
        "wear_radius": 0.0014,
        "scratch_depth": 0.15,
        "stencils": [
            {"text": "GRENADE, HAND\nFRAG, DELAY", "angle": a, "z": -0.003, "size": 0.0034,
             "color": LOT_YELLOW, "zones": ["od_paint"]}
            for a in (-90.0, 90.0)
        ] + [
            {"text": "LOT 1127-04", "angle": -90.0, "z": -0.0145, "size": 0.0028,
             "color": LOT_YELLOW, "zones": ["od_paint"]},
        ],
    },
    "flash": {
        "rubbed": can_rub(FLASH_RADIUS, FLASH_LENGTH),
        "rub_flat": GRENADE_RUB,
        "wear_radius": 0.0012,
        "scratch_depth": 0.15,
        "stencils": [
            {"text": "FLASH-BANG\nLOT 0311-27", "angle": -112.0, "z": FUSE_BASE - FLASH_LENGTH * 0.53,
             "size": 0.0034, "color": STENCIL_DARK, "zones": ["grey_paint"]},
        ],
    },
    "smoke": {
        "rubbed": can_rub(SMOKE_RADIUS, SMOKE_LENGTH, flats=False),
        "rub_flat": GRENADE_RUB,
        # Chipped edges carry its wear (its flats are no longer rubbed).
        "wear_radius": 0.0018,
        "scratch_depth": 0.15,
        "stencils": [
            {"text": "SMOKE\nWHITE", "angle": a, "z": FUSE_BASE - SMOKE_LENGTH * 0.52, "size": 0.0085,
             "color": STENCIL_PALE, "zones": ["od_paint"]}
            for a in (-90.0, 90.0)
        ] + [
            {"text": "LOT 0918-11", "angle": -90.0, "z": FUSE_BASE - SMOKE_LENGTH * 0.82, "size": 0.0032,
             "color": STENCIL_PALE, "zones": ["od_paint"]},
        ],
    },
}


def main() -> None:
    for kind in ("frag", "flash", "smoke"):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        OBJECTS.clear()
        if kind == "frag":
            body()
            spoon()
        elif kind == "flash":
            can("Body", FLASH_RADIUS, FLASH_LENGTH, ["grey_paint", "pale_paint", "zinc"], (0.06, 0.13), 2)
            spoon((FLASH_RADIUS, FLASH_LENGTH))
        else:
            can("Body", SMOKE_RADIUS, SMOKE_LENGTH, ["od_paint", "pale_paint", "zinc"], (0.0, 0.16), 0)
            spoon((SMOKE_RADIUS, SMOKE_LENGTH))
        fuse()
        pin()
        weapon_equipment.paint_and_export(dict(OBJECTS), OUT_DIR / kind, kind, FINISHES[kind], TEXTURE_SIZE)
        print(f"[grenade] wrote {kind}", flush=True)


main()
