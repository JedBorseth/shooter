"""Cloth draping for the soldier's modelled uniform (run inside Blender by
tools/blender_wardrobe.py).

The shirt and trousers start as the body's own surface, smoothed and eased
out (blender_wardrobe.py). That shell has the right cut and weights but none
of the way cloth hangs: a sleeve read as an inflated tube and the trousers as
leggings. Here the shell runs through Blender's cloth solver in the rest pose
first: cut a little longer and wider than the body (the solver's negative
shrink), pinned where the garment is held (collar, knit torso, cuffs, the
team band, the waistband, the bloused band over the boots), pulled down by
gravity, and stopped by the body under it and by its own layers. It settles
into the folds a real garment has: slack hanging under the arms, bunching
above the cuffs and the boots, sag at the seat and the crotch. The
high-detail source and the game mesh are both subdivisions of the settled
cloth, so the fold the bake sees is the fold the game mesh carries.

Everything is fixed: the fabric settings, the frame count, and a seeded
millimetre-scale jitter that breaks the shell's symmetry (a perfectly
symmetric start buckles into regular rings). The same input gives the same
cloth every build.
"""

from __future__ import annotations

from dataclasses import dataclass

import bpy
import numpy as np

import blender_hilo as hl


def log(*args):
    print("[cloth]", *args, flush=True)


@dataclass(frozen=True)
class Fabric:
    """Blender cloth settings for one fabric. Mass is per vertex (kg), the
    stiffnesses are Blender's; the presets are its Cotton and Denim, tuned on
    the soldier's 1-1.5 cm simulation mesh."""

    mass: float
    tension: float
    compression: float
    shear: float
    bending: float
    air: float = 1.0
    gravity: float = 1.0
    # Distance the cloth keeps from the body, and from its own layers.
    gap: float = 0.0025
    self_gap: float = 0.0025
    friction: float = 5.0


# Poly-cotton ripstop (the combat shirt's sleeves, about 170 g/m2).
RIPSTOP = Fabric(mass=0.3, tension=15, compression=15, shear=5, bending=60.0)
# The first-person sleeves' ripstop on their 4-6 mm mesh: light and soft, so
# it creases finely where the camera sees it close.
FP_RIPSTOP = Fabric(mass=0.15, tension=15, compression=15, shear=5, bending=0.15, gravity=0.15, gap=0.003,
                    self_gap=0.002, friction=8.0)
# Heavier ripstop twill (combat trousers, about 230 g/m2).
TWILL = Fabric(mass=0.45, tension=25, compression=25, shear=8, bending=30.0)


class Drape:
    """`base` subdivided `level` times, as a rest copy and a simulated copy
    with the same vertices."""

    def __init__(self, base, level: int, name: str):
        self.rest = hl.duplicate(base, f"{name}_drape_rest")
        if level:
            hl.subdivide(self.rest, level)
        self.sim = hl.duplicate(self.rest, f"{name}_drape")
        self.name = name

    def run(self, start: np.ndarray, passes: list[dict], fabric: Fabric, seed: int, collider=None):
        """Settles the cloth from the vertex positions `start`, in passes.
        Each pass has `free` (0-1: 0 pins a vertex), `slack` (how much longer
        and wider than it is at the pass's start the cloth is cut, as a
        fraction), `frames`, optionally `gravity` (a multiple of the
        fabric's) and `down` (its direction), and optionally `goal`: where
        the pinned vertices move to over the first 60% of the pass (NaN
        rows stay) (a cuff pushed up the
        forearm drives the sleeve's slack into stacked folds). Blender's cloth
        grows uniformly (its shrink vertex group and rest shape key have no
        effect in 4.3: measured), so more slack in one region is a later pass
        that frees only that region. The cloth collides with `collider`
        (the unsimulated shell when not given)."""
        rng = np.random.default_rng(seed)
        n = hl.vertex_normals(self.rest)
        free_any = np.max([q["free"] for q in passes], axis=0)
        jitter = rng.normal(0.0, 0.0004, len(start)) * free_any
        hl.set_coords(self.sim, start + n * jitter[:, None])
        obj = self.sim
        own = collider is None
        if own:
            collider = hl.duplicate(self.rest, f"{self.name}_collider")
            for g in list(collider.vertex_groups):
                collider.vertex_groups.remove(g)
        col = collider.modifiers.new("collision", "COLLISION")
        collider.collision.thickness_outer = fabric.gap
        collider.collision.thickness_inner = 0.02
        collider.collision.cloth_friction = fabric.friction
        scene = bpy.context.scene
        for q in passes:
            free, slack, frames = q["free"], q.get("slack", 0.0), q["frames"]
            before = hl.coords(obj)
            pin_w = np.round(1.0 - free, 3)
            g = obj.vertex_groups.new(name="pin")
            for value in np.unique(pin_w):
                if value > 0:
                    g.add([int(i) for i in np.nonzero(pin_w == value)[0]], float(value), "REPLACE")
            goal = q.get("goal")
            if goal is not None:
                # NaN: stay where the pass starts.
                goal = np.where(np.isnan(goal), before, goal)
                obj.shape_key_add(name="Basis")
                key = obj.shape_key_add(name="goal")
                key.data.foreach_set("co", goal.reshape(-1).astype(np.float32))
                key.value = 0.0
                key.keyframe_insert("value", frame=1)
                key.value = 1.0
                key.keyframe_insert("value", frame=max(2, int(frames * 0.6)))
            cloth = obj.modifiers.new("cloth", "CLOTH")
            s = cloth.settings
            s.quality = 6
            s.mass = fabric.mass
            s.air_damping = fabric.air
            s.tension_stiffness = fabric.tension
            s.compression_stiffness = fabric.compression
            s.shear_stiffness = fabric.shear
            s.bending_stiffness = fabric.bending
            s.shrink_min = -slack
            s.vertex_group_mass = "pin"
            s.pin_stiffness = 2.0
            s.effector_weights.gravity = fabric.gravity * q.get("gravity", 1.0)
            # A pass can pull its free cloth along another direction (a
            # sleeve's slack toward its cuff).
            scene.gravity = tuple(float(v) * 9.81 for v in q.get("down", (0.0, 0.0, -1.0)))
            c = cloth.collision_settings
            c.collision_quality = 3
            c.distance_min = fabric.gap
            c.use_self_collision = True
            c.self_distance_min = fabric.self_gap
            c.self_friction = 5.0
            cloth.point_cache.frame_start = 1
            cloth.point_cache.frame_end = frames
            scene.frame_start, scene.frame_end = 1, frames
            for f in range(1, frames + 1):
                scene.frame_set(f)
            ev = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
            settled = np.zeros(len(ev.data.vertices) * 3)
            ev.data.vertices.foreach_get("co", settled)
            obj.modifiers.remove(cloth)
            if obj.data.shape_keys:
                obj.shape_key_clear()
            scene.frame_set(1)
            hl.set_coords(obj, settled.reshape(-1, 3))
            obj.vertex_groups.remove(obj.vertex_groups["pin"])
            moved = np.linalg.norm(hl.coords(obj) - before, axis=1)
            log(f"{self.name}: {int((free > 0.5).sum())} of {len(start)} vertices free, slack {slack:.0%}, "
                f"{frames} frames{', pins moved' if goal is not None else ''}: moved up to "
                f"{moved.max() * 1000:.0f} mm (mean of the free {moved[free > 0.5].mean() * 1000:.1f} mm)")
        scene.gravity = (0.0, 0.0, -9.81)
        if own:
            bpy.data.objects.remove(collider)
        else:
            collider.modifiers.remove(col)

    def at(self, levels: int, name: str):
        """The settled cloth subdivided `levels` more times (a new object),
        and where each of its vertices sits on the unsimulated shell."""
        rest = hl.duplicate(self.rest, f"{name}_rest")
        out = hl.duplicate(self.sim, name)
        if levels:
            hl.subdivide(rest, levels)
            hl.subdivide(out, levels)
        assert len(rest.data.vertices) == len(out.data.vertices)
        ea = np.zeros(len(rest.data.edges) * 2, dtype=np.int64)
        eb = np.zeros(len(out.data.edges) * 2, dtype=np.int64)
        rest.data.edges.foreach_get("vertices", ea)
        out.data.edges.foreach_get("vertices", eb)
        assert np.array_equal(ea, eb), "subdivision changed the vertex order"
        p = hl.coords(rest)
        bpy.data.objects.remove(rest)
        return out, p

    def free(self):
        bpy.data.objects.remove(self.rest)
        bpy.data.objects.remove(self.sim)
