"""Warehouse's hero machines and pallet racks, burned and abandoned, with
their wear baked into their own textures (runs in Blender 4.5).

    blender -b --python tools/warehouse_machines.py [-- name ...]

The production machines (the flexo lines, the die cutter and its feed, the
folder gluer, the strappers, the stretch wrapper, the inspection bank and the
auxiliary station) and the orange pallet racks were built from photos of a
working box plant in November 2026 (by build_warehouse_photo_machines.py,
cut in #422; the models themselves were kept). They were showroom clean:
flat enamel over one shared paint scan, knife-sharp box edges, nothing
running into or out of them. Warehouse Zombies is a burned, abandoned plant.

This takes each model as it stood at SOURCE_COMMIT and:

1. Adds the kit a production machine carries: drive motors with finned
   bodies, fan cowls and terminal boxes on gearboxes; a cable tray on
   brackets along the back with its cables; flexible conduit from the
   control box down to the floor; a pneumatic filter-regulator; a chain
   guard; and the signs of abandonment (an access panel pulled off and
   leaning against the machine, its wiring hanging out, cardboard left on
   top). The racks lose their curved "board formers" (they read as orange
   loaves) and carry pallets of banded corrugated sheet instead.
2. Joins every opaque part into one mesh, unwraps it into its own UV atlas
   (Smart UV Project, about 150 texels a metre, up to 2048 square), and
   bakes in Cycles (on the CUDA card) what the photos' paint never had:
   - convex edges worn to primer and rust (a Bevel node's normal against
     the true normal, kept where ambient occlusion says the edge is open);
   - grime packed into crevices and corners and up from the floor;
   - water and rust runs down vertical faces;
   - ash and dust settled on every upward face;
   - smoke soot from the fire, heavier higher up, blistered and charred
     where `burn` is high;
   - rounded edges in the normal map (Bevel node), so box edges catch
     the fires' light the way rolled sheet steel does.
3. Exports one material per model (albedo, ORM and normal maps in
   godot/assets/props/warehouse_photo/baked/), plus the lenses, screens
   and film left as they were. One material instead of six to fourteen
   also cuts each machine's draw calls.

The output overwrites the model in place, so the scene keeps its instances.
"""

from __future__ import annotations

import math
import subprocess
import sys
import zlib
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parent.parent
import os

# WAREHOUSE_MACHINES_OUT writes somewhere else (to try changes out); each
# model goes to <props>/<its folder>/, its bake to <folder>/baked/.
PROPS = Path(os.environ.get("WAREHOUSE_MACHINES_OUT", ROOT / "godot/assets/props"))
SRC = ROOT / "builds/warehouse_machines_src"
# The commit whose models are the clean photo-pass sources.
SOURCE_COMMIT = "c08c8ee08a28bc24317612575df2e1a63e3ba8f6"
RUST = ROOT / "godot/assets/textures/rust/albedo.jpg"
STACK_SIDE = ROOT / "godot/assets/textures/warehouse/stack_side_albedo.png"
STACK_NORMAL = ROOT / "godot/assets/textures/warehouse/stack_side_normal.png"
CAP_BOARD = ROOT / "godot/assets/textures/warehouse/cap_board_albedo.png"
PALLET_WOOD = ROOT / "godot/assets/textures/warehouse/pallet_wood_albedo.png"
PAINT = ROOT / "godot/assets/textures/painted_metal/albedo.jpg"

TEXELS_PER_M = 150.0
MIN_SIZE, MAX_SIZE = 512, 2048
SAMPLES = 48

# name: burn (0 clean .. 1 charred), and where the kit goes. Blender X is
# the machine's length, -Y its operator side, Z up; extents in metres.
MACHINES = {
    "flexo_line_blue": dict(burn=0.55, motor=(2.2, 1.72), tray=True, panel=(-2.15, -1.27), cardboard=(-1.0, 0.6)),
    "die_cutter_white": dict(burn=0.5, motor=(-2.6, 2.12), tray=True, panel=(-1.32, -1.88), cardboard=(1.2, 1.0),
                             # Its back and its feed end were bare sheet (a 7.5 m flat panel; the end post
                             # seen from the production aisle): guard doors there. (axis, outward sign,
                             # face, u0, u1, z0, z1), u along the face.
                             guards=[("y", 1, 2.0, -1.95, 3.55, 0.4, 2.38), ("x", 1, 3.8, -1.27, -0.09, 0.35, 2.45),
                                     ("x", 1, 3.77, 0.06, 1.92, 0.72, 2.45)]),
    "die_cutter_feed": dict(burn=0.45, motor=(1.2, 1.18), tray=False, panel=None, cardboard=(0.6, 0.4)),
    "folder_gluer": dict(burn=0.6, motor=None, tray=False, panel=None, cardboard=None),
    "arch_strapper": dict(burn=0.4, motor=None, tray=False, panel=None, cardboard=None),
    "stretch_wrapper": dict(burn=0.45, motor=None, tray=False, panel=None, cardboard=None),
    "cream_aux_station": dict(burn=0.5, motor=None, tray=True, panel=None, cardboard=(0.0, 0.3)),
    "inspection_bank": dict(burn=0.5, motor=None, tray=True, panel=None, cardboard=None),
    "strapping_cart": dict(burn=0.35, motor=None, tray=False, panel=None, cardboard=None),
    "pallet_rack_orange": dict(burn=0.35, motor=None, tray=False, panel=None, cardboard=None),
}
# Not machines: the trailers, the container, the wrecked truck and the paper
# rolls get the wear and soot, without the machine kit.
_PLAIN = dict(motor=None, tray=False, panel=None, cardboard=None, plumbed=False)
MACHINES.update({
    "walkthrough_trailer": dict(_PLAIN, burn=0.3),
    "shipping_container_blue": dict(_PLAIN, burn=0.3),
    "roll_stack_kraft": dict(_PLAIN, burn=0.4, unwrap="faces"),
    "roll_stack_kraft_crushed": dict(_PLAIN, burn=0.55, unwrap="faces"),
    "roll_stack_kraft_torn": dict(_PLAIN, burn=0.55, unwrap="faces"),
    "roll_stack_mixed": dict(_PLAIN, burn=0.4, unwrap="faces"),
    "roll_stack_mixed_crushed": dict(_PLAIN, burn=0.55, unwrap="faces"),
    "roll_stack_mixed_torn": dict(_PLAIN, burn=0.55, unwrap="faces"),
    "delivery_truck_crashed": dict(_PLAIN, burn=0.45, dir="warehouse_outdoors"),
    "truck_breach": dict(_PLAIN, burn=0.5, dir="warehouse_outdoors"),
    # The Field's box truck: one of the original flat-colour .glb models,
    # taken as it was at TRUCK_COMMIT and written out as a .gltf beside it.
    "delivery_truck": dict(_PLAIN, burn=0.8, dir="warehouse", glb=True),
})
# The commit whose delivery_truck.glb is the clean source.
TRUCK_COMMIT = "7976f4ec7e54086361f9e167c2943e1631907b49"

# Parts that keep their own material: glass, film, lit lenses and screens.
SPECIAL = ("glass", "glazing", "film", "lens", "display", "led panel", "beacon")


def log(*a):
    print("[machines]", *a, flush=True)


# --- sources ----------------------------------------------------------------------


def fetch_glb(name: str, folder: str) -> Path:
    """Write a .glb model as it was at TRUCK_COMMIT."""
    out = SRC / folder / f"{name}.glb"
    out.parent.mkdir(parents=True, exist_ok=True)
    blob = subprocess.run(["git", "-C", str(ROOT), "show", f"{TRUCK_COMMIT}:godot/assets/props/{folder}/{name}.glb"],
                          check=True, capture_output=True).stdout
    if blob.startswith(b"version https://git-lfs"):
        blob = subprocess.run(["git", "-C", str(ROOT), "lfs", "smudge"], input=blob,
                              check=True, capture_output=True).stdout
    out.write_bytes(blob)
    return out


def fetch_source(name: str, folder: str = "warehouse_photo") -> Path:
    """Write the model (gltf, bin, textures) as it was at SOURCE_COMMIT."""
    rel = f"godot/assets/props/{folder}/{name}.gltf"
    out = SRC / folder / f"{name}.gltf"
    out.parent.mkdir(parents=True, exist_ok=True)
    import json

    text = subprocess.run(["git", "-C", str(ROOT), "show", f"{SOURCE_COMMIT}:{rel}"],
                          check=True, capture_output=True).stdout
    out.write_bytes(text)
    g = json.loads(text)
    for item in g.get("buffers", []) + g.get("images", []):
        uri = item.get("uri")
        if not uri or uri.startswith("data:"):
            continue
        dst = SRC / folder / uri
        dst.parent.mkdir(parents=True, exist_ok=True)
        if not dst.exists():
            blob = subprocess.run(["git", "-C", str(ROOT), "show",
                                   f"{SOURCE_COMMIT}:godot/assets/props/{folder}/{uri}"],
                                  check=True, capture_output=True).stdout
            if blob.startswith(b"version https://git-lfs"):
                blob = subprocess.run(["git", "-C", str(ROOT), "lfs", "smudge"], input=blob,
                                      check=True, capture_output=True).stdout
            dst.write_bytes(blob)
    return out


# --- geometry helpers -------------------------------------------------------------

_mats: dict = {}


def mat(key: str, rgb, rough=0.55, metal=0.0, tex: Path | None = None, tile=0.8, normal: Path | None = None):
    """A kit material: a tint over a projected scan (object-space box mapping)."""
    if key in _mats:
        return _mats[key]
    m = bpy.data.materials.new(key)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*rgb, 1)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if tex is not None:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1 / tile,) * 3
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
        img = nt.nodes.new("ShaderNodeTexImage")
        img.image = bpy.data.images.load(str(tex), check_existing=True)
        img.projection = "BOX"
        img.projection_blend = 0.25
        nt.links.new(mp.outputs["Vector"], img.inputs["Vector"])
        mul = nt.nodes.new("ShaderNodeMix")
        mul.data_type = "RGBA"
        mul.blend_type = "MULTIPLY"
        mul.inputs["Factor"].default_value = 1.0
        nt.links.new(img.outputs["Color"], mul.inputs["A"])
        mul.inputs["B"].default_value = (*[min(1.0, c / 0.55) for c in rgb], 1)
        nt.links.new(mul.outputs["Result"], bsdf.inputs["Base Color"])
        if normal is not None:
            nimg = nt.nodes.new("ShaderNodeTexImage")
            nimg.image = bpy.data.images.load(str(normal), check_existing=True)
            nimg.image.colorspace_settings.name = "Non-Color"
            nimg.projection = "BOX"
            nt.links.new(mp.outputs["Vector"], nimg.inputs["Vector"])
            nm = nt.nodes.new("ShaderNodeNormalMap")
            nm.inputs["Strength"].default_value = 0.8
            nt.links.new(nimg.outputs["Color"], nm.inputs["Color"])
            nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    _mats[key] = m
    return m


def kit_palette():
    return {
        "grey": mat("Kit grey enamel", (0.30, 0.31, 0.31), 0.5, tex=PAINT),
        "motor": mat("Motor blue enamel", (0.07, 0.15, 0.27), 0.45, tex=PAINT),
        "steel": mat("Kit bright steel", (0.55, 0.56, 0.56), 0.38, 0.85),
        "galv": mat("Kit galvanized", (0.45, 0.46, 0.45), 0.5, 0.7),
        "black": mat("Kit black", (0.025, 0.025, 0.027), 0.7),
        "cable": mat("Cable sheath", (0.03, 0.03, 0.032), 0.55),
        "orange_cable": mat("Orange cable", (0.45, 0.12, 0.02), 0.5),
        "yellow": mat("Kit safety yellow", (0.62, 0.42, 0.02), 0.5, tex=PAINT),
        "wire": mat("Copper wire", (0.55, 0.28, 0.14), 0.35, 1.0),
        "kraft": mat("Kit kraft board", (0.38, 0.25, 0.14), 0.9, tex=CAP_BOARD, tile=1.2),
        "sheet": mat("Sheet stack edges", (0.55, 0.55, 0.55), 0.92, tex=STACK_SIDE, tile=1.0, normal=STACK_NORMAL),
        "cap": mat("Kit cap board", (0.5, 0.42, 0.33), 0.88, tex=CAP_BOARD, tile=1.2),
        "pallet": mat("Kit pallet pine", (0.55, 0.5, 0.42), 0.92, tex=PALLET_WOOD, tile=1.0),
        "strap": mat("Kit poly strap", (0.05, 0.06, 0.045), 0.45),
        "label": mat("Kit freight label", (0.75, 0.74, 0.7), 0.7),
        "guard": mat("Guard enamel", (0.46, 0.46, 0.44), 0.5, tex=PAINT),
    }


def _obj(name, bm, material):
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    o = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(o)
    o.data.materials.append(material)
    return o


def box(name, c, s, material, rot_z=0.0, rot_x=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * s[0], v.co.y * s[1], v.co.z * s[2]))
    m = Matrix.Translation(Vector(c)) @ Matrix.Rotation(rot_z, 4, "Z") @ Matrix.Rotation(rot_x, 4, "X")
    bmesh.ops.transform(bm, matrix=m, verts=bm.verts)
    return _obj(name, bm, material)


def cyl(name, a, b, r, material, verts=16, caps=True):
    a, b = Vector(a), Vector(b)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=caps, segments=verts, radius1=r, radius2=r, depth=(b - a).length)
    q = (b - a).to_track_quat("Z", "Y").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation((a + b) / 2) @ q, verts=bm.verts)
    for f in bm.faces:
        f.smooth = len(f.verts) == 4
    return _obj(name, bm, material)


def tube(name, pts, r, material, sides=8):
    """A cable or hose through points (a swept ring, ends open)."""
    bm = bmesh.new()
    pts = [Vector(p) for p in pts]
    rings = []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        q = d.to_track_quat("Z", "Y").to_matrix()
        rings.append([bm.verts.new(p + q @ Vector((math.cos(t) * r, math.sin(t) * r, 0)))
                      for t in (2 * math.pi * k / sides for k in range(sides))])
    for r0, r1 in zip(rings, rings[1:]):
        for k in range(sides):
            f = bm.faces.new((r0[k], r0[(k + 1) % sides], r1[(k + 1) % sides], r1[k]))
            f.smooth = True
    return _obj(name, bm, material)


def sag(a, b, drop, n=8):
    a, b = Vector(a), Vector(b)
    return [a.lerp(b, t) - Vector((0, 0, drop * 4 * t * (1 - t))) for t in (i / n for i in range(n + 1))]


# --- kit --------------------------------------------------------------------------


def motor_gearbox(p, x, y, z0, facing=1.0):
    """A finned drive motor with fan cowl and terminal box on a gearbox, on a
    base plate; the motor's axis runs along X, `facing` +1 or -1."""
    s = facing
    box("Drive base plate", (x, y, z0 + 0.02), (0.95, 0.42, 0.04), p["grey"])
    box("Gearbox", (x - 0.22 * s, y, z0 + 0.22), (0.34, 0.36, 0.36), p["grey"])
    cyl("Gearbox output shaft", (x - 0.39 * s, y, z0 + 0.22), (x - 0.5 * s, y, z0 + 0.22), 0.035, p["steel"])
    cyl("Motor body", (x - 0.05 * s, y, z0 + 0.24), (x + 0.38 * s, y, z0 + 0.24), 0.15, p["motor"], 20)
    for k in range(9):
        a = 2 * math.pi * k / 9
        box("Cooling fin", (x + 0.17 * s, y + math.cos(a) * 0.16, z0 + 0.24 + math.sin(a) * 0.16),
            (0.42, 0.012, 0.03), p["motor"], rot_x=a)
    cyl("Fan cowl", (x + 0.38 * s, y, z0 + 0.24), (x + 0.5 * s, y, z0 + 0.24), 0.165, p["motor"], 20)
    for k in range(5):
        box("Cowl grille slot", (x + 0.505 * s, y, z0 + 0.14 + k * 0.05), (0.008, 0.22, 0.012), p["black"])
    box("Terminal box", (x + 0.12 * s, y, z0 + 0.43), (0.16, 0.14, 0.09), p["motor"])
    box("Motor feet", (x + 0.16 * s, y, z0 + 0.08), (0.36, 0.3, 0.06), p["motor"])
    tube("Motor supply cable", [(x + 0.12 * s, y + 0.07, z0 + 0.45), (x + 0.1 * s, y + 0.2, z0 + 0.5),
                                (x + 0.05 * s, y + 0.3, z0 + 0.2), (x, y + 0.32, z0 + 0.02)], 0.014, p["cable"])


def cable_tray(p, x0, x1, y, z):
    """A ladder tray on brackets, with a loom of cables lying in it."""
    for side in (-0.15, 0.15):
        box("Tray side rail", ((x0 + x1) / 2, y + side, z + 0.04), (x1 - x0, 0.012, 0.08), p["galv"])
    n = max(2, int((x1 - x0) / 0.3))
    for i in range(n + 1):
        box("Tray rung", (x0 + (x1 - x0) * i / n, y, z + 0.005), (0.025, 0.3, 0.012), p["galv"])
    for i in range(int((x1 - x0) / 1.2) + 1):
        bx = x0 + 0.1 + i * 1.2
        # Each bracket stands on whatever is below it (or the floor).
        dg = bpy.context.evaluated_depsgraph_get()
        hit, loc, *_ = bpy.context.scene.ray_cast(dg, Vector((bx, y, z - 0.02)), Vector((0, 0, -1)))
        foot = loc.z if hit else 0.0
        box("Tray bracket", (bx, y, (z + foot) / 2), (0.04, 0.04, z - foot), p["galv"])
        box("Tray bracket arm", (bx, y, z - 0.01), (0.04, 0.34, 0.03), p["galv"])
    for k, off in enumerate((-0.09, -0.04, 0.0, 0.05, 0.1)):
        material = p["orange_cable"] if k == 2 else p["cable"]
        tube("Tray cable", [(x0, y + off, z + 0.025 + 0.008 * (k % 2)), (x1, y + off * 0.8, z + 0.025)], 0.011, material, 6)


def frl_unit(p, x, y, z):
    """A pneumatic filter-regulator on its bracket, with a gauge and air line."""
    box("FRL bracket", (x, y, z), (0.24, 0.02, 0.1), p["galv"])
    for k, h in enumerate((0.16, 0.12)):
        cx = x - 0.06 + k * 0.12
        box("FRL body", (cx, y - 0.04, z - 0.02), (0.07, 0.06, 0.08), p["grey"])
        cyl("FRL bowl", (cx, y - 0.04, z - 0.06), (cx, y - 0.04, z - 0.06 - h), 0.03, p["steel"])
    cyl("Gauge", (x + 0.06, y - 0.07, z + 0.05), (x + 0.06, y - 0.09, z + 0.05), 0.03, p["black"])
    tube("Air line", [(x - 0.12, y - 0.04, z - 0.02), (x - 0.25, y - 0.06, z - 0.1), (x - 0.3, y - 0.05, z - 0.6)],
         0.006, p["orange_cable"], 6)


def pulled_panel(p, x, y, w=1.1, h=0.55):
    """An access panel pulled off and leant against the machine below its
    opening, its wiring hanging out of the dark cavity behind."""
    box("Leaning access panel", (x + 0.1, y - 0.12, h / 2 * math.cos(0.18) + 0.01), (w, 0.02, h), p["grey"], rot_x=0.18)
    box("Open cavity", (x, y + 0.005, 0.45), (w * 0.9, 0.02, h * 0.8), p["black"])
    for k in range(4):
        tube("Loose wire", sag((x - 0.3 + k * 0.17, y - 0.01, 0.65), (x - 0.25 + k * 0.2, y - 0.25, 0.08), 0.06, 6),
             0.006, p["wire"] if k % 2 else p["orange_cable"], 5)


def conduit_drop(p, x, y, z, floor_y_off=-0.15):
    """Flexible conduit from a control box down and along the floor."""
    pts = [(x, y, z), (x, y + floor_y_off * 0.3, z - 0.3), (x + 0.05, y + floor_y_off, 0.25), (x + 0.3, y + floor_y_off, 0.03),
           (x + 1.4, y + floor_y_off, 0.03)]
    tube("Flex conduit", pts, 0.018, p["black"], 8)


def cardboard(p, x, y, z, seed):
    """Sheets of corrugated board dumped on a machine and left there."""
    rng = np.random.default_rng(seed)
    for k in range(3):
        box("Dumped board", (x + rng.uniform(-0.2, 0.2), y + rng.uniform(-0.15, 0.15), z + 0.006 + k * 0.007),
            (rng.uniform(0.7, 1.1), rng.uniform(0.5, 0.8), 0.006), p["kraft"], rot_z=float(rng.uniform(-0.6, 0.6)))


# Rack loads carry a "LoadTag" colour attribute (exported as COLOR_0) so
# shaders/warehouse_rack.gdshader can vary every load on every rack: R the
# part (LOAD_PARTS), G the load's number on its rack, B the vertex's height
# above the pallet's deck in metres (the shader squashes the stack toward the
# deck to vary its height). Everything else on the rack is white (Blender's
# join fills an attribute a part lacks with white), so no part code is 1.
LOAD_PARTS = {"pallet": 0.2, "sheet": 0.4, "strap": 0.5, "cap": 0.6, "label": 0.8}
LOADS_PER_RACK = 16.0


def _tag(o, part: str, k: int, deck_z: float):
    attr = o.data.color_attributes.new("LoadTag", "FLOAT_COLOR", "POINT")
    for i, v in enumerate(o.data.vertices):
        lift = 0.0 if part == "pallet" else max(0.0, v.co.z - deck_z)
        attr.data[i].color = (LOAD_PARTS[part], (k + 0.5) / LOADS_PER_RACK, lift, 1.0)
    return o


def rack_load(p, x, y, z, w, d, h, seed):
    """A pallet of banded corrugated sheet: three stringers, deck boards, the
    stack, a cap board, two straps and a freight label."""
    rng = np.random.default_rng(seed)
    hz = z + 0.125
    for sy in (-d / 2 + 0.05, 0.0, d / 2 - 0.05):
        _tag(box("Pallet stringer", (x, y + sy, z + 0.05), (w, 0.09, 0.09), p["pallet"]), "pallet", seed, hz)
    for i in range(7):
        _tag(box("Pallet deck board", (x - w / 2 + 0.07 + i * (w - 0.14) / 6, y, z + 0.115), (0.12, d, 0.02),
                 p["pallet"]), "pallet", seed, hz)
    lean = float(rng.uniform(-0.02, 0.02))
    _tag(box("Sheet stack", (x, y, hz + h / 2), (w - 0.04, d - 0.04, h), p["sheet"], rot_z=lean), "sheet", seed, hz)
    _tag(box("Cap board", (x, y, hz + h + 0.01), (w, d, 0.02), p["cap"], rot_z=lean), "cap", seed, hz)
    for sx in (-w * 0.28, w * 0.28):
        _tag(box("Band", (x + sx, y, hz + h / 2), (0.016, d - 0.02, h + 0.035), p["strap"]), "strap", seed, hz)
        _tag(box("Band top", (x + sx, y, hz + h + 0.024), (0.016, d, 0.004), p["strap"]), "strap", seed, hz)
    _tag(box("Freight label", (x + w * 0.1, y - d / 2 + 0.02, hz + h * 0.62), (0.15, 0.004, 0.1), p["label"]),
         "label", seed, hz)


# --- per-model --------------------------------------------------------------------


def guard_doors(p, axis, sign, face, u0, u1, z0, z1, seed):
    """Bolted, hinged guard doors over a bare machine side, as a die cutter's
    drive side carries: each with its hinges, a latch and a key lock, a
    louvred vent on every other door, warning and ID plates, bolts at the
    corners, and a kick rail under them. `axis` is the face's normal axis
    ("x" or "y"), `sign` which way it faces, `face` its plane; u runs along it."""
    rng = np.random.default_rng(seed)
    rz = 0.0 if axis == "y" else -math.pi / 2
    if sign < 0:
        rz += math.pi

    def at(u, d, z):
        return (u, face + sign * d, z) if axis == "y" else (face + sign * d, u, z)

    def part(name, u, d, z, size, material, tilt=0.0):
        return box(name, at(u, d, z), size, material, rot_z=rz, rot_x=tilt)

    n = max(1, round((u1 - u0) / 1.25))
    w = (u1 - u0) / n
    h = z1 - z0
    zc = (z0 + z1) / 2
    paint = p["guard"]
    for i in range(n):
        uc = u0 + w * (i + 0.5)
        hinge_side = -1 if i % 2 == 0 else 1
        part("Guard door", uc, 0.008, zc, (w - 0.03, 0.014, h), paint)
        # The gap round it, dark.
        part("Door gap", uc, 0.002, zc, (w + 0.004, 0.004, h + 0.02), p["black"])
        # A raised stiffener pressed across the back of the skin.
        part("Door stiffener", uc, 0.018, zc + h * 0.18, (w - 0.16, 0.008, 0.05), paint)
        for k in range(3):
            hz = z0 + 0.18 + k * (h - 0.36) / 2
            hu = uc + hinge_side * (w / 2 - 0.035)
            a, b = at(hu, 0.024, hz - 0.06), at(hu, 0.024, hz + 0.06)
            cyl("Door hinge", a, b, 0.014, p["steel"], 10)
            part("Hinge leaf", hu - hinge_side * 0.03, 0.018, hz, (0.06, 0.006, 0.1), p["steel"])
        lu = uc - hinge_side * (w / 2 - 0.09)
        part("Latch handle", lu, 0.035, zc, (0.03, 0.03, 0.17), p["black"])
        part("Latch base", lu, 0.019, zc, (0.05, 0.012, 0.22), p["steel"])
        cyl("Key lock", at(lu, 0.016, zc + 0.17), at(lu, 0.03, zc + 0.17), 0.016, p["steel"], 12)
        if i % 2 == 0:
            vz = z1 - 0.42
            part("Vent frame", uc, 0.016, vz, (min(0.56, w - 0.3), 0.012, 0.34), paint)
            part("Vent opening", uc, 0.0225, vz, (min(0.5, w - 0.36), 0.002, 0.28), p["black"])
            for k in range(6):
                part("Vent louvre", uc, 0.03, vz - 0.12 + k * 0.048, (min(0.5, w - 0.36), 0.008, 0.045),
                     paint, tilt=math.radians(-40 * sign) if axis == "y" else math.radians(40))
        if rng.random() < 0.7:
            part("Warning plate", uc + rng.uniform(-0.15, 0.15) * w, 0.017, z0 + h * 0.58, (0.16, 0.004, 0.14),
                 p["yellow"])
            part("Warning glyph", uc, 0.0195, z0 + h * 0.58, (0.07, 0.002, 0.06), p["black"])
        if i == n // 2:
            part("ID plate", uc + w * 0.2, 0.017, z0 + 0.3, (0.18, 0.004, 0.09), p["steel"])
        for du in (-1, 1):
            for dz in (-1, 1):
                a = at(uc + du * (w / 2 - 0.05), 0.015, zc + dz * (h / 2 - 0.05))
                b = at(uc + du * (w / 2 - 0.05), 0.024, zc + dz * (h / 2 - 0.05))
                cyl("Door bolt", a, b, 0.009, p["steel"], 8)
    part("Kick rail", (u0 + u1) / 2, 0.02, z0 - 0.07, (u1 - u0, 0.04, 0.1), paint)


def bounds(objs):
    lo = Vector((1e9,) * 3)
    hi = Vector((-1e9,) * 3)
    for o in objs:
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            lo = Vector(map(min, lo, w))
            hi = Vector(map(max, hi, w))
    return lo, hi


def augment(name: str, cfg: dict, objs):
    p = kit_palette()
    lo, hi = bounds(objs)
    if name == "pallet_rack_orange":
        replace_formers(p, objs)
        return
    if cfg["motor"]:
        mx, my = cfg["motor"]
        motor_gearbox(p, mx, my, 0.0, 1.0 if mx > 0 else -1.0)
    if cfg["tray"]:
        cable_tray(p, lo.x + 0.3, hi.x - 0.3, hi.y - 0.25, hi.z + 0.22)
        # The loom drops into the machine's back at one end.
        tube("Tray drop", [(hi.x - 0.45, hi.y - 0.25, hi.z + 0.22), (hi.x - 0.5, hi.y - 0.22, hi.z + 0.05),
                           (hi.x - 0.55, hi.y - 0.18, hi.z - 0.02)], 0.03, p["cable"], 8)
    if cfg["panel"]:
        pulled_panel(p, *cfg["panel"])
    if cfg["cardboard"]:
        cardboard(p, cfg["cardboard"][0], cfg["cardboard"][1], hi.z, zlib.crc32(name.encode()) % 1000)
    for k, guard in enumerate(cfg.get("guards", [])):
        guard_doors(p, *guard, seed=zlib.crc32(name.encode()) % 1000 + k)
    if not cfg.get("plumbed", True):
        return
    # Every machine is plumbed and wired at its operator-side end, on
    # whatever face is really there (a ray in from the front).
    for x, z, fn in ((hi.x - 0.3, min(hi.z - 0.3, 1.45), "frl"), (lo.x + 0.4, min(hi.z - 0.2, 1.6), "conduit")):
        face = _front_face(x, lo.y - 0.5, z)
        if face is None:
            continue
        if fn == "frl":
            frl_unit(p, x, face - 0.01, z)
        else:
            conduit_drop(p, x, face - 0.03, z)


def _front_face(x, y, z):
    """The y of the first surface a ray from (x, y, z) towards +y meets, if near."""
    dg = bpy.context.evaluated_depsgraph_get()
    hit, loc, normal, *_ = bpy.context.scene.ray_cast(dg, Vector((x, y, z)), Vector((0, 1, 0)), distance=1.2)
    return loc.y if hit and normal.y < -0.7 else None


def replace_formers(p, objs):
    """Swap the rack's curved board formers for pallets of banded sheet: two
    pallets a level (the floor and each beam), one bay in five left empty."""
    for o in [o for o in objs if any(k in o.name for k in ("Kraft", "White", "Red"))]:
        objs.remove(o)
        bpy.data.objects.remove(o)
    beam = next(o for o in objs if o.data.materials and o.data.materials[0].name == "Rack beam teal")
    tops = sorted({round(max(v.co.z for v in part), 2) for part in _loose_parts(beam)})
    levels = [0.0]
    for t in tops:  # a beam just off the floor carries the floor's pallets
        if t - levels[-1] < 0.3:
            levels[-1] = t
        else:
            levels.append(t)
    lo, hi = bounds(objs)
    k = 0
    for i, z in enumerate(levels):
        gap = (levels[i + 1] - z - 0.2) if i + 1 < len(levels) else 0.8
        for j, x in enumerate((-0.66, 0.66)):
            k += 1
            if k % 5 == 3:
                continue
            h = max(0.3, min(gap - 0.14, [0.78, 0.6, 0.7, 0.52][k % 4]))
            rack_load(p, x, (lo.y + hi.y) / 2, z, 1.2, 1.0, h, k)
    log(f"  rack: levels {levels}")


def _loose_parts(o):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.verts.ensure_lookup_table()
    seen, parts = set(), []
    for v in bm.verts:
        if v.index in seen:
            continue
        stack, part = [v], []
        seen.add(v.index)
        while stack:
            cur = stack.pop()
            part.append(cur)
            for e in cur.link_edges:
                w = e.other_vert(cur)
                if w.index not in seen:
                    seen.add(w.index)
                    stack.append(w)
        parts.append([type("V", (), {"co": o.matrix_world @ x.co})() for x in part])
    bm.free()
    return parts


# --- wear material ----------------------------------------------------------------


def wear_group():
    if "Warehouse wear" in bpy.data.node_groups:
        return bpy.data.node_groups["Warehouse wear"]
    g = bpy.data.node_groups.new("Warehouse wear", "ShaderNodeTree")
    io = g.interface
    for n, t in (("Color", "NodeSocketColor"), ("Roughness", "NodeSocketFloat"), ("Metallic", "NodeSocketFloat"),
                 ("Normal", "NodeSocketVector"), ("Burn", "NodeSocketFloat"), ("Painted", "NodeSocketFloat")):
        io.new_socket(n, in_out="INPUT", socket_type=t)
    for n, t in (("Color", "NodeSocketColor"), ("Roughness", "NodeSocketFloat"), ("Metallic", "NodeSocketFloat"),
                 ("Normal", "NodeSocketVector")):
        io.new_socket(n, in_out="OUTPUT", socket_type=t)
    N, L = g.nodes, g.links
    gi = N.new("NodeGroupInput")
    go = N.new("NodeGroupOutput")

    def math_(op, a, b=None, clamp=False):
        n = N.new("ShaderNodeMath")
        n.operation = op
        n.use_clamp = clamp
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                L.new(v, n.inputs[i])
        return n.outputs[0]

    def smooth(e0, e1, x):
        n = N.new("ShaderNodeMapRange")
        n.interpolation_type = "SMOOTHSTEP"
        n.inputs["From Min"].default_value = e0
        n.inputs["From Max"].default_value = e1
        L.new(x, n.inputs["Value"])
        return n.outputs["Result"]

    def mix(fac, a, b):
        n = N.new("ShaderNodeMix")
        n.data_type = "RGBA"
        n.clamp_factor = True
        L.new(fac, n.inputs["Factor"]) if not isinstance(fac, float) else None
        for sock, v in ((n.inputs["A"], a), (n.inputs["B"], b)):
            if isinstance(v, tuple):
                sock.default_value = (*v, 1)
            else:
                L.new(v, sock)
        return n.outputs["Result"]

    def lerp(fac, a, b):
        n = N.new("ShaderNodeMix")
        n.data_type = "FLOAT"
        n.clamp_factor = True
        L.new(fac, n.inputs["Factor"])
        for sock, v in ((n.inputs["A"], a), (n.inputs["B"], b)):
            if isinstance(v, (int, float)):
                sock.default_value = v
            else:
                L.new(v, sock)
        return n.outputs["Result"]

    geo = N.new("ShaderNodeNewGeometry")
    tc = N.new("ShaderNodeTexCoord")
    pos = tc.outputs["Object"]
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(pos, sep.inputs[0])
    nsep = N.new("ShaderNodeSeparateXYZ")
    L.new(geo.outputs["True Normal"], nsep.inputs[0])
    up = nsep.outputs["Z"]
    z = sep.outputs["Z"]

    def noise(scale, detail=6.0, vec=None, rough=0.55):
        n = N.new("ShaderNodeTexNoise")
        n.noise_dimensions = "3D"
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        L.new(vec if vec is not None else pos, n.inputs["Vector"])
        return n.outputs["Fac"]

    n_fine = noise(9.0, 8.0)
    n_mid = noise(2.2, 4.0)
    n_big = noise(0.6, 2.0)
    # Vertical runs: noise squashed in Z.
    sq = N.new("ShaderNodeVectorMath")
    sq.operation = "MULTIPLY"
    sq.inputs[1].default_value = (7.0, 7.0, 0.35)
    L.new(pos, sq.inputs[0])
    n_run = noise(1.0, 3.0, sq.outputs[0], 0.6)
    # ...broken into streaks of their own length: squashed only 1.6 in Z, so
    # a run starts and stops within a metre or so. Unbroken, every run went
    # the full height of a face in even stripes and read as a stretched
    # texture (the die cutter's long side).
    sq2 = N.new("ShaderNodeVectorMath")
    sq2.operation = "MULTIPLY"
    sq2.inputs[1].default_value = (7.0, 7.0, 1.6)
    L.new(pos, sq2.inputs[0])
    n_seg = noise(1.0, 2.0, sq2.outputs[0], 0.5)

    # Ambient occlusion: wide (grime) and tight (crevices; open edges).
    ao_w = N.new("ShaderNodeAmbientOcclusion")
    ao_w.inputs["Distance"].default_value = 0.45
    ao_w.samples = 16
    ao_t = N.new("ShaderNodeAmbientOcclusion")
    ao_t.inputs["Distance"].default_value = 0.07
    ao_t.samples = 16
    aow = ao_w.outputs["AO"]
    aot = ao_t.outputs["AO"]

    # Rounded edges for the normal map; a wider bevel for the edge mask.
    bev = N.new("ShaderNodeBevel")
    bev.samples = 8
    bev.inputs["Radius"].default_value = 0.008
    L.new(gi.outputs["Normal"], bev.inputs["Normal"])
    bev_w = N.new("ShaderNodeBevel")
    bev_w.samples = 8
    bev_w.inputs["Radius"].default_value = 0.022
    dot = N.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    L.new(bev_w.outputs["Normal"], dot.inputs[0])
    L.new(geo.outputs["True Normal"], dot.inputs[1])
    edge = smooth(0.02, 0.28, math_("SUBTRACT", 1.0, dot.outputs["Value"]))
    open_ = smooth(0.55, 0.9, aot)
    chip = math_("MULTIPLY", math_("MULTIPLY", edge, open_),
                 smooth(0.38, 0.55, math_("ADD", n_fine, math_("MULTIPLY", n_mid, 0.25))), clamp=True)
    chip = math_("MULTIPLY", chip, gi.outputs["Painted"])

    rust_img = N.new("ShaderNodeTexImage")
    rust_img.image = bpy.data.images.load(str(RUST), check_existing=True)
    rust_img.projection = "BOX"
    rust_img.projection_blend = 0.3
    rmap = N.new("ShaderNodeVectorMath")
    rmap.operation = "SCALE"
    rmap.inputs["Scale"].default_value = 1 / 0.9
    L.new(pos, rmap.inputs[0])
    L.new(rmap.outputs[0], rust_img.inputs["Vector"])
    rust = rust_img.outputs["Color"]

    col = gi.outputs["Color"]
    rough = gi.outputs["Roughness"]
    metal = gi.outputs["Metallic"]

    # Grime: crevices, under things, and up from the slab.
    grime = math_("ADD", math_("MULTIPLY", math_("SUBTRACT", 1.0, aow), 1.0),
                  math_("MULTIPLY", smooth(0.45, 0.0, z), 0.45), clamp=True)
    grime = math_("MULTIPLY", grime, math_("ADD", 0.6, math_("MULTIPLY", n_mid, 0.6)), clamp=True)
    col = mix(grime, col, (0.035, 0.028, 0.02))
    # Runs down vertical faces (water, rust), more on paint.
    wall = smooth(0.75, 0.2, math_("ABSOLUTE", up))
    run = math_("MULTIPLY", smooth(0.56, 0.72, n_run), wall)
    run = math_("MULTIPLY", run, smooth(0.42, 0.68, n_seg))
    run = math_("MULTIPLY", run, 0.8)
    col = mix(math_("MULTIPLY", run, gi.outputs["Painted"]), col, (0.11, 0.06, 0.03))
    col = mix(math_("MULTIPLY", run, 0.35), col, (0.04, 0.035, 0.03))
    # Chipped edges: primer grey and rust.
    primer = mix(smooth(0.4, 0.6, n_mid), (0.2, 0.19, 0.18), rust)
    col = mix(chip, col, primer)
    # Smoke soot from the fire: heavier higher up, everywhere at once.
    soot = math_("MULTIPLY", gi.outputs["Burn"],
                 math_("ADD", 0.45, math_("MULTIPLY", smooth(0.2, 2.6, z), 0.6)))
    soot = math_("MULTIPLY", soot, math_("ADD", 0.55, math_("MULTIPLY", n_big, 0.7)), clamp=True)
    col = mix(soot, col, (0.018, 0.016, 0.015))
    # Charred, blistered paint where the soot is heaviest.
    vor = N.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 28.0
    L.new(pos, vor.inputs["Vector"])
    char = math_("MULTIPLY", smooth(0.62, 0.9, soot), smooth(0.05, 0.4, vor.outputs["Distance"]))
    col = mix(char, col, (0.012, 0.011, 0.01))
    # Ash and dust settled on every upward face.
    ash = math_("MULTIPLY", smooth(0.5, 0.92, up), math_("ADD", 0.25, math_("MULTIPLY", n_mid, 0.85)), clamp=True)
    ash = math_("MULTIPLY", ash, open_)
    col = mix(math_("MULTIPLY", ash, 0.8), col, (0.2, 0.195, 0.19))

    rough = math_("ADD", rough, math_("MULTIPLY", grime, 0.25))
    rough = lerp(chip, rough, 0.65)
    rough = lerp(soot, rough, 0.88)
    rough = lerp(ash, rough, 0.95)
    metal = lerp(math_("MAXIMUM", chip, math_("MAXIMUM", soot, ash)), metal, 0.0)

    L.new(col, go.inputs["Color"])
    L.new(math_("MINIMUM", rough, 1.0), go.inputs["Roughness"])
    L.new(metal, go.inputs["Metallic"])
    L.new(bev.outputs["Normal"], go.inputs["Normal"])
    return g


def _source(nt, sock, uv_name):
    """The node output feeding `sock`, or a constant node holding its value;
    image nodes without a vector input get the model's original UV map."""
    for node in nt.nodes:
        if node.type == "TEX_IMAGE" and not node.inputs["Vector"].is_linked:
            uvn = nt.nodes.new("ShaderNodeUVMap")
            uvn.uv_map = uv_name
            nt.links.new(uvn.outputs["UV"], node.inputs["Vector"])
    if sock.is_linked:
        return sock.links[0].from_socket
    if sock.type == "RGBA":
        n = nt.nodes.new("ShaderNodeRGB")
        n.outputs[0].default_value = sock.default_value
    else:
        n = nt.nodes.new("ShaderNodeValue")
        n.outputs[0].default_value = sock.default_value
    return n.outputs[0]


def wire_wear(material, burn: float, uv_name: str):
    """Insert the wear group between a material's inputs and its BSDF.
    Returns the outputs to bake: color, roughness, metallic."""
    nt = material.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    w = nt.nodes.new("ShaderNodeGroup")
    w.node_tree = wear_group()
    nt.links.new(_source(nt, bsdf.inputs["Base Color"], uv_name), w.inputs["Color"])
    nt.links.new(_source(nt, bsdf.inputs["Roughness"], uv_name), w.inputs["Roughness"])
    nt.links.new(_source(nt, bsdf.inputs["Metallic"], uv_name), w.inputs["Metallic"])
    if bsdf.inputs["Normal"].is_linked:
        nt.links.new(bsdf.inputs["Normal"].links[0].from_socket, w.inputs["Normal"])
    else:
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        nt.links.new(geo.outputs["Normal"], w.inputs["Normal"])
    w.inputs["Burn"].default_value = burn
    name = material.name.lower()
    painted = 0.0 if any(k in name for k in ("rubber", "belt", "stainless", "galvan", "steel", "kraft", "board",
                                              "pallet", "pine", "strap", "label", "sheet", "cable", "wire",
                                              "marking", "black")) else 1.0
    w.inputs["Painted"].default_value = painted
    nt.links.new(w.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(w.outputs["Roughness"], bsdf.inputs["Roughness"])
    nt.links.new(w.outputs["Metallic"], bsdf.inputs["Metallic"])
    nt.links.new(w.outputs["Normal"], bsdf.inputs["Normal"])
    bsdf.inputs["Emission Strength"].default_value = 0.0
    return w


# --- bake -------------------------------------------------------------------------


def setup_cycles():
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "CUDA"
    prefs.get_devices()
    gpus = [d for d in prefs.devices if d.type == "CUDA"]
    # The P104 (no display) bakes; the GTX 1060 stays free for Godot.
    for d in prefs.devices:
        d.use = d.name == "NVIDIA P104-100" or (not gpus and d.type == "CPU")
    sc.cycles.device = "GPU" if any(d.use and d.type == "CUDA" for d in prefs.devices) else "CPU"
    sc.cycles.samples = SAMPLES
    sc.cycles.use_denoising = False
    sc.render.bake.margin = 8
    sc.render.bake.use_clear = True


def is_special(m) -> bool:
    n = m.name.lower()
    if any(k in n for k in SPECIAL):
        return True
    return getattr(m, "surface_render_method", "DITHERED") == "BLENDED"


def build(name: str):
    cfg = MACHINES[name]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _mats.clear()
    setup_cycles()
    folder = cfg.get("dir", "warehouse_photo")
    OUT = PROPS / folder
    BAKED = OUT / "baked"
    src = fetch_glb(name, folder) if cfg.get("glb") else fetch_source(name, folder)
    bpy.ops.import_scene.gltf(filepath=str(src))
    objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    for o in bpy.context.scene.objects:
        o.select_set(o.type == "MESH")
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for o in [o for o in bpy.context.scene.objects if o.type != "MESH"]:
        bpy.data.objects.remove(o)
    # glTF import is Y up turned to Blender Z up: X length, -Y front.
    augment(name, cfg, objs)

    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    for o in meshes:
        if not o.data.uv_layers:
            o.data.uv_layers.new(name="UVMap")
        o.data.uv_layers[0].name = "UVMap"
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.join()
    whole = bpy.context.view_layer.objects.active

    # Split the special materials off.
    special_idx = {i for i, m in enumerate(whole.data.materials) if m and is_special(m)}
    special = None
    if special_idx:
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="DESELECT")
        bpy.ops.object.mode_set(mode="OBJECT")
        for poly in whole.data.polygons:
            poly.select = poly.material_index in special_idx
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.separate(type="SELECTED")
        bpy.ops.object.mode_set(mode="OBJECT")
        special = next(o for o in bpy.context.scene.objects if o.type == "MESH" and o is not whole)
        special.name = f"{name}_lit"
        # Lenses, screens and film are flat colours: drop any scan they
        # carried, so the export doesn't copy it beside the bake.
        for m in special.data.materials:
            nt = m.node_tree
            for n in [n for n in nt.nodes if n.type == "TEX_IMAGE"]:
                nt.nodes.remove(n)
    whole.name = name

    area = sum(p.area for p in whole.data.polygons)
    side = 2 ** round(math.log2(max(MIN_SIZE, min(MAX_SIZE, math.sqrt(area) * TEXELS_PER_M))))
    log(f"{name}: {len(whole.data.polygons)} faces, {area:.1f} m2 -> {side}px")

    bake_uv = whole.data.uv_layers.new(name="BakeUV")
    whole.data.uv_layers.active = bake_uv
    bpy.ops.object.select_all(action="DESELECT")
    whole.select_set(True)
    bpy.context.view_layer.objects.active = whole
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    if cfg.get("unwrap") == "faces":
        # Smart UV Project packs the paper rolls' sides into thin strips in a
        # quarter of the atlas, so they smear vertically; one island a face
        # fills it evenly.
        bpy.ops.uv.lightmap_pack(PREF_CONTEXT="ALL_FACES", PREF_PACK_IN_ONE=True, PREF_NEW_UVLAYER=False,
                                 PREF_BOX_DIV=12, PREF_MARGIN_DIV=0.3)
    else:
        bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.0, area_weight=1.0,
                                 correct_aspect=True, scale_to_bounds=False)
        bpy.ops.uv.pack_islands(margin=4.0 / side, rotate=True, margin_method="FRACTION")
    bpy.ops.object.mode_set(mode="OBJECT")
    for uv in whole.data.uv_layers:
        uv.active_render = uv.name == "BakeUV"

    # Wear in every opaque material; one bake target image in each.
    images = {}
    for k, cs in (("albedo", "sRGB"), ("rough", "Non-Color"), ("metal", "Non-Color"), ("ao", "Non-Color"),
                  ("normal", "Non-Color")):
        img = bpy.data.images.new(f"{name}_{k}", side, side, alpha=False, float_buffer=False)
        img.colorspace_settings.name = cs
        images[k] = img
    wears = {}
    for m in {m for m in whole.data.materials if m}:
        wears[m.name] = wire_wear(m, cfg["burn"], "UVMap")

    def target(img):
        for m in whole.data.materials:
            nt = m.node_tree
            t = nt.nodes.get("BakeTarget") or nt.nodes.new("ShaderNodeTexImage")
            t.name = "BakeTarget"
            t.image = img
            for n in nt.nodes:
                n.select = False
            t.select = True
            nt.nodes.active = t

    def emit_pass(socket_name):
        for m in whole.data.materials:
            nt = m.node_tree
            out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
            em = nt.nodes.get("BakeEmit") or nt.nodes.new("ShaderNodeEmission")
            em.name = "BakeEmit"
            src = wears[m.name].outputs[socket_name]
            if socket_name != "Color":
                comb = nt.nodes.get("BakeGrey") or nt.nodes.new("ShaderNodeCombineColor")
                comb.name = "BakeGrey"
                for i in range(3):
                    nt.links.new(src, comb.inputs[i])
                src = comb.outputs[0]
            nt.links.new(src, em.inputs["Color"])
            nt.links.new(em.outputs[0], out.inputs["Surface"])

    def restore_bsdf():
        for m in whole.data.materials:
            nt = m.node_tree
            out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
            bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
            nt.links.new(bsdf.outputs[0], out.inputs["Surface"])

    sc = bpy.context.scene
    for key, sock in (("albedo", "Color"), ("rough", "Roughness"), ("metal", "Metallic")):
        target(images[key])
        emit_pass(sock)
        bpy.ops.object.bake(type="EMIT", margin=8)
        log(f"  baked {key}")
    restore_bsdf()
    target(images["normal"])
    bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT", margin=8)
    log("  baked normal")
    target(images["ao"])
    sc.world = sc.world or bpy.data.worlds.new("World")
    bpy.ops.object.bake(type="AO", margin=8)
    log("  baked ao")

    # Pack ORM (R occlusion, G roughness, B metallic) and save.
    BAKED.mkdir(parents=True, exist_ok=True)

    def px(img):
        return np.array(img.pixels[:], dtype=np.float32).reshape(side, side, 4)

    orm = bpy.data.images.new(f"{name}_orm", side, side, alpha=False)
    orm.colorspace_settings.name = "Non-Color"
    o = np.ones((side, side, 4), np.float32)
    o[..., 0] = 0.35 + 0.65 * px(images["ao"])[..., 0]
    o[..., 1] = px(images["rough"])[..., 0]
    o[..., 2] = px(images["metal"])[..., 0]
    orm.pixels[:] = o.ravel()
    # Occlusion, roughness and metal are soft: half size is plenty.
    orm.scale(side // 2, side // 2)
    files = {}
    for key, img in (("albedo", images["albedo"]), ("orm", orm), ("normal", images["normal"])):
        path = BAKED / f"{name}_{key}.png"
        img.filepath_raw = str(path)
        img.file_format = "PNG"
        img.save()
        files[key] = path

    # One plain material over the bake, on the bake UVs only.
    baked = bpy.data.materials.new(f"{name} worn")
    baked.use_nodes = True
    nt = baked.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    a = nt.nodes.new("ShaderNodeTexImage")
    a.image = bpy.data.images.load(str(files["albedo"]))
    nt.links.new(a.outputs["Color"], bsdf.inputs["Base Color"])
    r = nt.nodes.new("ShaderNodeTexImage")
    r.image = bpy.data.images.load(str(files["orm"]))
    r.image.colorspace_settings.name = "Non-Color"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(r.outputs["Color"], sep.inputs[0])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
    nimg = nt.nodes.new("ShaderNodeTexImage")
    nimg.image = bpy.data.images.load(str(files["normal"]))
    nimg.image.colorspace_settings.name = "Non-Color"
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(nimg.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    gs = bpy.data.node_groups.get("glTF Material Output") or bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
    if "Occlusion" not in [s.name for s in gs.interface.items_tree]:
        gs.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    gn = nt.nodes.new("ShaderNodeGroup")
    gn.node_tree = gs
    nt.links.new(sep.outputs["Red"], gn.inputs["Occlusion"])
    whole.data.materials.clear()
    whole.data.materials.append(baked)
    for uv in list(whole.data.uv_layers):
        if uv.name != "BakeUV":
            whole.data.uv_layers.remove(uv)
    whole.data.uv_layers[0].name = "UVMap"

    # Export over the model.
    bpy.ops.object.select_all(action="DESELECT")
    whole.select_set(True)
    if special:
        special.select_set(True)
    tagged = "LoadTag" in whole.data.color_attributes
    if tagged:
        # Godot reads only COLOR_0: the tag must be the mesh's one colour layer.
        for ca in [ca for ca in whole.data.color_attributes if ca.name != "LoadTag"]:
            whole.data.color_attributes.remove(ca)
        whole.data.color_attributes.active_color = whole.data.color_attributes["LoadTag"]
        whole.data.color_attributes.render_color_index = whole.data.color_attributes.active_color_index
        log("  colour layers:", [(ca.name, ca.domain, ca.data_type) for ca in whole.data.color_attributes])
    bpy.ops.export_scene.gltf(
        filepath=str(OUT / f"{name}.gltf"), export_format="GLTF_SEPARATE", use_selection=True,
        export_texture_dir="baked", export_image_format="NONE" if False else "AUTO", export_apply=True,
        export_yup=True, export_materials="EXPORT", export_tangents=False,
        export_vertex_color="ACTIVE" if tagged else "MATERIAL", export_all_vertex_colors=False,
    )
    # The lenses and screens keep the photo pass's shared paint scan: point
    # them back at it instead of a copy beside the bake.
    import json

    path = OUT / f"{name}.gltf"
    g = json.loads(path.read_text())
    for img in g.get("images", []):
        uri = img.get("uri", "")
        if uri.startswith("baked/") and not uri.startswith(f"baked/{name}_"):
            (OUT / uri).unlink(missing_ok=True)
            base = uri.split("/", 1)[1]
            img["uri"] = "textures/" + base
            if not (OUT / img["uri"]).exists():
                # The folder names its scans by kind (painted_metal_albedo.jpg).
                found = sorted(f.name for f in (OUT / "textures").glob(f"*{base}"))
                if found:
                    img["uri"] = "textures/" + found[0]
    drop_missing_images(g, OUT)
    # The exporter's own layout, so a rebuild only shows real changes.
    path.write_text(json.dumps(g, indent="\t", separators=(",", ":")))
    log(f"  exported {name}.gltf")


def drop_missing_images(g: dict, out: Path) -> None:
    """A part that kept its own material can come out naming a scan its folder
    doesn't have (the .glb sources carry none): leave it its flat colour."""
    missing = {i for i, img in enumerate(g.get("images", [])) if not (out / img.get("uri", "")).exists()}
    if not missing:
        return
    dead_tex = {i for i, t in enumerate(g.get("textures", [])) if t.get("source") in missing}
    for m in g.get("materials", []):
        pbr = m.get("pbrMetallicRoughness", {})
        for key in ("baseColorTexture", "metallicRoughnessTexture"):
            if pbr.get(key, {}).get("index") in dead_tex:
                pbr.pop(key)
        for key in ("normalTexture", "occlusionTexture", "emissiveTexture"):
            if m.get(key, {}).get("index") in dead_tex:
                m.pop(key)
    # Renumber what is left.
    keep_img = [i for i in range(len(g["images"])) if i not in missing]
    keep_tex = [i for i in range(len(g["textures"])) if i not in dead_tex]
    img_map = {old: new for new, old in enumerate(keep_img)}
    tex_map = {old: new for new, old in enumerate(keep_tex)}
    g["images"] = [g["images"][i] for i in keep_img]
    g["textures"] = [dict(g["textures"][i], source=img_map[g["textures"][i]["source"]]) for i in keep_tex]
    for m in g.get("materials", []):
        pbr = m.get("pbrMetallicRoughness", {})
        for ref in [pbr.get(k) for k in ("baseColorTexture", "metallicRoughnessTexture")] + \
                [m.get(k) for k in ("normalTexture", "occlusionTexture", "emissiveTexture")]:
            if ref is not None:
                ref["index"] = tex_map[ref["index"]]


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    for name in argv or MACHINES:
        build(name)


if __name__ == "__main__":
    main()
