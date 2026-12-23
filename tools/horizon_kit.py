"""What the horizon renders share (tools/build_horizon.py): a painted material
that takes its colour from the vertices, the sky's light, and a curve. Runs
inside Blender.
"""

from __future__ import annotations

import math

import bpy
import numpy as np


def smoothstep(a: float, b: float, x: float) -> float:
    t = min(max((x - a) / (b - a), 0.0), 1.0)
    return t * t * (3.0 - 2.0 * t)


def paint_material(name: str, rough: float, metal: float = 0.0, windows: bool = False) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bsdf = nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    attr = nodes.new("ShaderNodeAttribute")
    attr.attribute_name = "Col"
    # Grime and weathering: a large mottle so flat walls and tanks are not
    # one clean colour.
    tex = nodes.new("ShaderNodeTexNoise")
    tex.inputs["Scale"].default_value = 0.4
    tex.inputs["Detail"].default_value = 6.0
    coord = nodes.new("ShaderNodeTexCoord")
    links.new(coord.outputs["Object"], tex.inputs["Vector"])
    ramp = nodes.new("ShaderNodeMapRange")
    ramp.inputs["From Min"].default_value = 0.35
    ramp.inputs["From Max"].default_value = 0.65
    ramp.inputs["To Min"].default_value = 0.82
    ramp.inputs["To Max"].default_value = 1.08
    links.new(tex.outputs["Fac"], ramp.inputs["Value"])
    mix = nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 1.0
    links.new(attr.outputs["Color"], mix.inputs["A"])
    links.new(ramp.outputs["Result"], mix.inputs["B"])
    if not windows:
        links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
        return mat
    # Rows of dark glass on the walls (not the roofs): 3.2 m storeys, a
    # window every 3.4 m, so blocks read as buildings at a few kilometres.
    geo = nodes.new("ShaderNodeNewGeometry")
    pos = nodes.new("ShaderNodeSeparateXYZ")
    links.new(geo.outputs["Position"], pos.inputs["Vector"])
    nrm = nodes.new("ShaderNodeSeparateXYZ")
    links.new(geo.outputs["Normal"], nrm.inputs["Vector"])

    def math_node(op: str, a, b=None, value: float | None = None):
        node = nodes.new("ShaderNodeMath")
        node.operation = op
        links.new(a, node.inputs[0])
        if b is not None:
            links.new(b, node.inputs[1])
        elif value is not None:
            node.inputs[1].default_value = value
        return node.outputs[0]

    row = math_node("LESS_THAN", math_node("FRACT", math_node("DIVIDE", pos.outputs["Z"], value=3.2)), value=0.5)
    along = math_node("ADD", pos.outputs["X"], pos.outputs["Y"])
    col = math_node("LESS_THAN", math_node("FRACT", math_node("DIVIDE", along, value=3.4)), value=0.55)
    wall = math_node("LESS_THAN", math_node("ABSOLUTE", nrm.outputs["Z"]), value=0.3)
    above = math_node("GREATER_THAN", pos.outputs["Z"], value=1.8)
    glass = math_node("MULTIPLY", math_node("MULTIPLY", row, col), math_node("MULTIPLY", wall, above))
    tint = nodes.new("ShaderNodeMix")
    tint.data_type = "RGBA"
    tint.blend_type = "MIX"
    links.new(math_node("MULTIPLY", glass, value=0.75), tint.inputs["Factor"])
    links.new(mix.outputs["Result"], tint.inputs["A"])
    tint.inputs["B"].default_value = (0.05, 0.06, 0.07, 1.0)
    links.new(tint.outputs["Result"], bsdf.inputs["Base Color"])
    return mat


def lighting(hdr_path: str, strength: float = 1.0) -> None:
    """Light the scene with the map's own sky image, turned so its sun stands
    over +y (the strip's middle column)."""
    scene = bpy.context.scene
    world = bpy.data.worlds.new("Sky")
    world.use_nodes = True
    nodes, links = world.node_tree.nodes, world.node_tree.links
    env = nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(hdr_path)
    coord = nodes.new("ShaderNodeTexCoord")
    mapping = nodes.new("ShaderNodeMapping")
    links.new(coord.outputs["Generated"], mapping.inputs["Vector"])
    links.new(mapping.outputs["Vector"], env.inputs["Vector"])
    bg = nodes["Background"]
    bg.inputs["Strength"].default_value = strength
    links.new(env.outputs["Color"], bg.inputs["Color"])
    scene.world = world
    # Find the sun in the image and the direction Blender maps it to.
    image = env.image
    w, h = image.size
    px = np.empty(w * h * 4, dtype=np.float32)
    image.pixels.foreach_get(px)
    lum = px.reshape(h, w, 4)[..., :3] @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    lum[: h // 2] = 0.0  # Blender's rows run bottom to top: keep the upper half
    _, col = np.unravel_index(int(np.argmax(lum)), lum.shape)
    u = (col + 0.5) / w
    # Measured with Blender 4.3: with no turn, image column u lands at
    # 90 + 360u degrees round the panorama camera from its forward column,
    # and a Z turn of the lookup moves it by the same angle. So this puts the
    # sun over +y, the strip's middle.
    turn = math.pi / 2.0 - 2.0 * math.pi * u
    mapping.inputs["Rotation"].default_value = (0.0, 0.0, turn)
