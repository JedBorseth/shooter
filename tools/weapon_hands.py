"""Hand-placed wear and roughness for the guns painted from a source pack's
atlas (the AK-47, PDW-9, M1911 and the rest). Imported by
tools/build_weapons.py, which runs it on a gun's placed parts when its spec
has `hands`.

A pack's maps carry its artist's broad wear, but at first-person distance
they read as one roughness with soft, even highlights and edges that barely
wear. Real service rifles show where they are handled and where they rub:

- polish where hands hold and work them (pistol grip, magazine well,
  charging handle, safety), with oily smudges and fingerprints round the
  controls (smoother, a touch darker);
- edges worn through to bare steel where they rub (muzzle, sling points,
  magazine well lips, trigger guard, safety), and on every sharp exposed
  edge a little;
- duller, dustier recesses;
- a broad roughness breakup over every flat, so highlights break up
  instead of sliding across one even sheen.

The masks are baked through the atlas UVs (each face moved into the unit
tile, as `uv_mask` does): edges and up-facing, occlusion, position (for
the hold and rub spheres), and a few noises; `apply` then mixes them into
the pack's colour and ORM.
"""

from __future__ import annotations

import bmesh
import bpy
import numpy as np
from mathutils import Vector

import weapon_finish as wf

# Bare steel where the finish wears through (sRGB), its roughness.
BARE = (0.40, 0.40, 0.41)
BARE_ROUGH = 0.30
# Hands polish what they hold (roughness), and the floor it polishes to.
POLISH = 0.22
POLISH_FLOOR = 0.34
# No steel goes smoother than this: a large flat below it mirrored the
# world like chrome (the BR-3's receiver side).
STEEL_FLOOR = 0.36
# Oily smudges and fingerprints: how much smoother and darker.
SMUDGE_ROUGH = 0.18
SMUDGE_DARK = 0.06
# Broad breakup of the flats' roughness (peak to peak), and fine grain.
BREAKUP = 0.22
GRAIN = 0.05
# Dust in recesses: roughness it settles to, colour, and strength.
DUST_ROUGH = 0.82
DUST = (0.34, 0.31, 0.27)
DUST_SHARE = 0.18
AO_SAMPLES = 24


def _smoothstep(lo, hi, x):
    t = np.clip((x - lo) / (hi - lo), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _bake_object(objects: dict) -> bpy.types.Object:
    """One joined copy of every part's "Weapon" faces, its UVs moved face
    by face into the unit tile."""
    copies = []
    for obj in objects.values():
        if obj.type != "MESH" or not obj.data.uv_layers:
            continue
        # The world model and the spare magazine repeat the gun's faces
        # (and texels) elsewhere.
        if obj.name.startswith(("World", "MagazineSpare")):
            continue
        names = [s.material.name if s.material else "" for s in obj.material_slots]
        if "Weapon" not in names:
            continue
        copy = obj.copy()
        copy.data = obj.data.copy()
        copy.modifiers.clear()
        bpy.context.scene.collection.objects.link(copy)
        bm = bmesh.new()
        bm.from_mesh(copy.data)
        bm.faces.ensure_lookup_table()
        keep = names.index("Weapon")
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index != keep], context="FACES")
        uv = bm.loops.layers.uv.active
        for f in bm.faces:
            centre = sum((l[uv].uv for l in f.loops), Vector((0.0, 0.0))) / len(f.loops)
            shift = (np.floor(centre.x), np.floor(centre.y))
            for l in f.loops:
                l[uv].uv = (l[uv].uv.x - shift[0], l[uv].uv.y - shift[1])
        bm.to_mesh(copy.data)
        bm.free()
        if copy.data.polygons:
            copies.append(copy)
        else:
            bpy.data.objects.remove(copy)
    bpy.ops.object.select_all(action="DESELECT")
    for c in copies:
        c.select_set(True)
    bpy.context.view_layer.objects.active = copies[0]
    if len(copies) > 1:
        bpy.ops.object.join()
    joined = bpy.context.view_layer.objects.active
    material = bpy.data.materials.new("HandsBake")
    joined.data.materials.clear()
    joined.data.materials.append(material)
    for p in joined.data.polygons:
        p.material_index = 0
    return joined


def _noises(n: wf.Nodes):
    """R: smudges (blobs about a centimetre), G: broad breakup (a few
    centimetres), B: fine grain."""
    smudge = wf._noise(n, (95.0, 95.0, 95.0), detail=3.0, roughness=0.65, w=11.3)
    broad = wf._noise(n, (22.0, 22.0, 22.0), detail=3.0, roughness=0.55, w=4.1)
    grain = wf._noise(n, (700.0, 700.0, 700.0), detail=1.0, w=6.6)
    wf._emit(n, (smudge, broad, grain))


def bake_masks(objects: dict, size: int, wear_radius: float = wf.WEAR_RADIUS) -> dict:
    """Bakes the masks through the atlas UVs. Returns float arrays (rows
    from the bottom): edge, up, ao, position (metres), smudge, broad,
    grain, blotch, covered."""
    scene = bpy.context.scene
    engine = scene.render.engine
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.seed = 3
    scene.cycles.use_denoising = False
    scene.render.bake.use_selected_to_active = False
    if scene.world is None:
        scene.world = bpy.data.worlds.new("BakeWorld")
    scene.world.light_settings.distance = wf.AO_DISTANCE
    obj = _bake_object(objects)
    material = obj.data.materials[0]
    hidden = [o for o in scene.objects if o is not obj and o.type == "MESH" and not o.hide_render]
    for o in hidden:
        o.hide_render = True
    images = []

    def bake(name, kind, samples, fill=(0.0, 0.0, 0.0, 1.0), margin=wf.BAKE_MARGIN):
        image = wf._new_image(name, size, fill)
        images.append(image)
        return wf._bake([obj], material, image, kind, samples, margin=margin)

    n = wf.Nodes(material)
    wf._edge_material(n, wear_radius)
    edges = bake("HandsEdges", "EMIT", 1)
    n = wf.Nodes(material)
    wf._position_material(n)
    position = bake("HandsPosition", "EMIT", 1, margin=wf.BAKE_MARGIN)
    covered = position[..., :3].sum(axis=2) > 0.5
    n = wf.Nodes(material)
    _noises(n)
    noise = bake("HandsNoise", "EMIT", 1)
    n = wf.Nodes(material)
    wf._noise_material(n)
    blotch = bake("HandsBlotch", "EMIT", 1)[..., 1]
    n = wf.Nodes(material)
    n.link(n.new("ShaderNodeBsdfPrincipled").outputs[0], n.out.inputs["Surface"])
    ao = bake("HandsAO", "AO", AO_SAMPLES, (1.0, 1.0, 1.0, 1.0))
    for o in hidden:
        o.hide_render = False
    for image in images:
        bpy.data.images.remove(image)
    bpy.data.objects.remove(obj)
    bpy.data.materials.remove(material)
    scene.render.engine = engine
    return {
        "edge": edges[..., 0],
        "up": edges[..., 1] * 2.0 - 1.0,
        "ao": wf._blur(np.clip(ao[..., 0], 0.0, 1.0), covered, 2),
        "position": position[..., :3] - 1.0,
        "smudge": noise[..., 0],
        "broad": noise[..., 1],
        "grain": noise[..., 2],
        "blotch": blotch,
        "covered": covered,
    }


def _spheres(points: list, position: np.ndarray, covered: np.ndarray) -> np.ndarray:
    """0..1: full within half of each point's reach, fading to the reach."""
    out = np.zeros(position.shape[:2], np.float32)
    for point, reach in points:
        d = np.linalg.norm(position - np.asarray(point, np.float32), axis=2)
        out = np.maximum(out, 1.0 - _smoothstep(0.5 * reach, reach, d))
    return out * covered


def apply(color: np.ndarray, orm: np.ndarray, masks: dict, info: dict, bare_max: float, furniture=None):
    """Mixes the hand wear into a pack's colour (sRGB, rows from the
    bottom) and ORM. `info`: `held` and `rub` as lists of (point, reach)
    in the placed parts' space, and `wear` (edge wear strength).
    `furniture`: texels refinished from wood (the KR-12's polymer), which
    polish but never wear to steel. Returns (colour, ORM)."""
    covered = masks["covered"]
    held = _spheres(info["held"], masks["position"], covered)
    rub = _spheres(info["rub"], masks["position"], covered)
    ao = masks["ao"]
    exposed = _smoothstep(0.55, 0.85, ao)
    cavity = _smoothstep(0.3, 0.85, 1.0 - ao)
    edge = np.clip(masks["edge"] * 4.0, 0.0, 1.0)
    blotch, broad, smudge, grain = masks["blotch"], masks["broad"], masks["smudge"], masks["grain"]
    lum = color @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    chroma = color.max(axis=2) - color.min(axis=2)
    metal = orm[..., 2]
    rough = orm[..., 1].copy()
    # Wood and tinted polymer take polish and oil but never wear to steel;
    # dark grey finishes (blued, parkerised, painted steel) do.
    wood = (chroma > 0.06) & (color[..., 0] > color[..., 2] + 0.03)
    if furniture is not None:
        wood |= furniture
    steel = covered & ~wood & ((metal > 0.5) | ((lum < 0.32) & (chroma < 0.05)))
    # 0. The pack paints its dark steel one matte roughness: bring it to the
    # gun's own finish (`rough`, the steel's mean), keeping the pack's
    # variation round it, so the sheen has something to break up.
    if "rough" in info and steel.any():
        mean = float(rough[steel].mean())
        rough = np.where(steel, info["rough"] + (rough - mean) * 0.6, rough)
    # 1. Edge wear: every sharp exposed edge a little, much more where it is
    # held or rubs; flats rub thin in patches where it rubs most.
    gain = info.get("wear", 1.0)
    wear = _smoothstep(0.35, 0.8, edge * (0.3 + 1.3 * blotch) * gain * (0.7 + 2.5 * held + 4.0 * rub)) * exposed
    wear = np.maximum(wear, 0.6 * rub * _smoothstep(0.4, 0.8, blotch))
    wear *= steel
    bare = np.minimum(np.asarray(BARE, np.float32) * (0.9 + 0.2 * grain)[..., None], bare_max)
    w = wear[..., None]
    color = color * (1.0 - w) + np.maximum(color, bare) * w
    rough = rough * (1.0 - wear) + BARE_ROUGH * wear
    metal = metal * (1.0 - wear) + 1.0 * wear
    # 2. Broad breakup and grain over every surface: highlights break up.
    rough = rough + (broad - 0.5) * BREAKUP + (grain - 0.5) * GRAIN
    # 3. Polish where hands hold it, with oily smudges round the controls.
    rough = rough - POLISH * held
    smudges = _smoothstep(0.52, 0.66, smudge) * np.clip(held * 1.3 + rub * 0.5, 0.0, 1.0)
    rough = rough - SMUDGE_ROUGH * smudges
    color = color * (1.0 - SMUDGE_DARK * smudges)[..., None]
    floor = np.where(held > 0.0, POLISH_FLOOR, 0.0)
    rough = np.maximum(rough, floor)
    rough = np.where(steel & (wear < 0.5), np.maximum(rough, STEEL_FLOOR), rough)
    # 4. Dust settles in recesses and on what faces up, duller and lighter.
    dust = (cavity * 0.7 + np.clip(masks["up"], 0.0, 1.0) ** 2 * 0.3) * _smoothstep(0.45, 0.8, blotch) * DUST_SHARE
    dust *= (1.0 - held) * covered
    color = color * (1.0 - dust[..., None]) + np.asarray(DUST, np.float32) * dust[..., None]
    rough = rough * (1.0 - dust) + DUST_ROUGH * dust
    keep = ~covered
    out = orm.copy()
    out[..., 1] = np.where(keep, orm[..., 1], np.clip(rough, 0.05, 1.0))
    out[..., 2] = np.where(keep, orm[..., 2], np.clip(metal, 0.0, 1.0))
    for name, m in (("held", held > 0.5), ("rub", rub > 0.5), ("worn", wear > 0.5), ("smudged", smudges > 0.5)):
        print(f"  hands: {name} {float(m.sum()) / max(int(covered.sum()), 1):.1%}", flush=True)
    return color.astype(np.float32), out.astype(np.float32)
