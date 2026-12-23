"""Shapes for Playland: coloured meshes written as glTF, and the collision that
goes with them. Metres, y up, x east, z south; the ground is y = 0.

A mesh goes into a chunk (what is culled together) and a material of
godot/materials/playland/, and carries its colour per vertex.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import mapbox_earcut
import numpy as np
import shapely
from shapely.geometry import MultiPolygon, Polygon
from shapely.geometry.polygon import orient

CHUNK = 22.0  # metres
UP = np.array([0.0, 1.0, 0.0])


def linear(colour: str | tuple) -> tuple[float, float, float]:
    """A "#rrggbb" colour as the linear values a vertex carries."""
    if isinstance(colour, str):
        colour = tuple(int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in colour)


def shade(colour: str, by: float) -> str:
    return "#" + "".join(f"{max(0, min(255, round(int(colour[i:i + 2], 16) * by))):02x}" for i in (1, 3, 5))


def polygons(geometry) -> list[Polygon]:
    if geometry.is_empty:
        return []
    if isinstance(geometry, Polygon):
        return [orient(geometry)]
    return [p for g in geometry.geoms for p in polygons(g)] if hasattr(geometry, "geoms") else []


def triangles(polygon: Polygon) -> tuple[np.ndarray, np.ndarray]:
    rings = [np.array(r.coords)[:-1] for r in (polygon.exterior, *polygon.interiors)]
    points = np.vstack(rings)
    ends = np.cumsum([len(r) for r in rings]).astype(np.uint32)
    return points, mapbox_earcut.triangulate_float64(points, ends).reshape(-1, 3)


def convex_parts(polygon: Polygon) -> list[Polygon]:
    """Convex pieces that make up `polygon`: its triangles, merged while the result stays convex."""
    points, faces = triangles(polygon)
    parts = [Polygon(points[f]) for f in faces]
    parts = [p for p in parts if p.area > 1e-3]
    merged = True
    while merged:
        merged = False
        for i in range(len(parts)):
            for j in range(i + 1, len(parts)):
                if parts[i].distance(parts[j]) > 1e-6:
                    continue
                both = shapely.union(parts[i], parts[j], grid_size=1e-5)
                if isinstance(both, Polygon) and both.convex_hull.area - both.area < 2e-3:
                    parts[i] = both.convex_hull
                    del parts[j]
                    merged = True
                    break
            if merged:
                break
    return parts


class Kit:
    def __init__(self):
        self.meshes: dict[tuple[str, str], list] = {}
        self.colliders: list[tuple[str, np.ndarray]] = []  # (surface, the points of a convex hull)
        self.chunk: str | None = None  # a fixed chunk's name, or None to go by position

    # --- Triangles ---------------------------------------------------------------------
    def faces(self, points, normals, colour, material):
        """Triangles: `points` and `normals` are (3n, 3). Wound to face their normals."""
        p, n = np.asarray(points, float).reshape(-1, 3, 3), np.asarray(normals, float).reshape(-1, 3, 3)
        cross = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
        keep = np.linalg.norm(cross, axis=1) > 1e-9
        p, n, cross = p[keep], n[keep], cross[keep]
        back = np.einsum("ij,ij->i", cross, n.sum(axis=1)) < 0
        p[back], n[back] = p[back][:, ::-1], n[back][:, ::-1]
        if not len(p):
            return
        c = np.broadcast_to(np.array([*linear(colour), 0.5]), (len(p), 3, 4))
        middle = p.mean(axis=1)
        if self.chunk:
            names = np.array([self.chunk] * len(p))
        else:
            cell = np.floor(middle[:, (0, 2)] / CHUNK).astype(int)
            names = np.array([f"c_{a}_{b}".replace("-", "m") for a, b in cell])
        for name in np.unique(names):
            pick = names == name
            self.meshes.setdefault((str(name), material), []).append((p[pick], n[pick], c[pick]))

    def quad(self, a, b, c, d, colour, material="paint", out=None):
        a, b, c, d = (np.asarray(v, float) for v in (a, b, c, d))
        n = np.cross(b - a, d - a)
        if np.linalg.norm(n) < 1e-9:
            n = np.cross(c - b, d - b)
        n = n / (np.linalg.norm(n) or 1)
        if out is not None and np.dot(n, out) < 0:
            n = -n
        self.faces([a, b, c, a, c, d], [n] * 6, colour, material)

    # --- Solids --------------------------------------------------------------------------
    def flat(self, area, y, colour, material="paving"):
        for polygon in polygons(area):
            points, faces = triangles(polygon)
            if len(faces):
                p = np.column_stack([points[:, 0], np.full(len(points), y), points[:, 1]])[faces.ravel()]
                self.faces(p, np.tile(UP, (len(p), 1)), colour, material)

    def extrude(self, area, y0, y1, colour, material="plaster", top=None, surface=None, under=False, sides=True):
        """An area raised from y0 to y1; `top` is its top's (colour, material)."""
        for polygon in polygons(area):
            if sides:
                for ring in (polygon.exterior, *polygon.interiors):
                    pts = list(ring.coords)
                    for (ax, az), (bx, bz) in zip(pts, pts[1:]):
                        out = np.array([bz - az, 0, -(bx - ax)])  # exterior rings run counter-clockwise in x, z
                        self.quad((ax, y0, az), (bx, y0, bz), (bx, y1, bz), (ax, y1, az), colour, material, out)
            tint, stuff = top or (colour, material)
            self.flat(polygon, y1, tint, stuff)
            if under:
                points, faces = triangles(polygon)
                p = np.column_stack([points[:, 0], np.full(len(points), y0), points[:, 1]])[faces.ravel()]
                self.faces(p, np.tile(-UP, (len(p), 1)), colour, material)
            if surface:
                self.solid(polygon, y0, y1, surface)

    def solid(self, area, y0, y1, surface="concrete"):
        """Collision only."""
        for polygon in polygons(area):
            for part in convex_parts(polygon):
                xz = np.array(part.exterior.coords)[:-1]
                self.hull([(x, y, z) for x, z in xz for y in (y0, y1)], surface)

    def hull(self, points, surface="concrete"):
        self.colliders.append((surface, np.round(np.asarray(points, float), 4)))

    def block(self, frame, x0, x1, y0, y1, z0, z1, colour, material="paint", surface=None):
        """A box in a frame's own axes (`frame.at(x, y, z)` gives the world point)."""
        x0, x1, y0, y1, z0, z1 = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1), min(z0, z1), max(z0, z1)
        p = {(i, j, k): frame.at((x0, x1)[i], (y0, y1)[j], (z0, z1)[k]) for i in (0, 1) for j in (0, 1) for k in (0, 1)}
        middle = sum(p.values()) / 8
        for axis in range(3):
            for side in (0, 1):
                corner = [(0, 0), (1, 0), (1, 1), (0, 1)]
                q = [p[tuple(np.insert(c, axis, side))] for c in corner]
                self.quad(*q, colour, material, sum(q) / 4 - middle)
        if surface:
            self.hull(list(p.values()), surface)

    def tube(self, a, b, r0, r1=None, colour="#ffffff", material="paint", sides=10, caps=True):
        """A round bar from a to b."""
        a, b, r1 = np.asarray(a, float), np.asarray(b, float), r0 if r1 is None else r1
        axis = b - a
        length = np.linalg.norm(axis)
        if length < 1e-6:
            return
        axis = axis / length
        u = np.cross(axis, UP if abs(axis[1]) < 0.9 else np.array([1.0, 0, 0]))
        u /= np.linalg.norm(u)
        v = np.cross(axis, u)
        t = 2 * math.pi * np.arange(sides + 1) / sides
        ring = np.outer(np.cos(t), u) + np.outer(np.sin(t), v)
        p, n = [], []
        for k in range(sides):
            A, B, C, D = a + ring[k] * r0, a + ring[k + 1] * r0, b + ring[k + 1] * r1, b + ring[k] * r1
            p += [A, B, C, A, C, D]
            n += [ring[k], ring[k + 1], ring[k + 1], ring[k], ring[k + 1], ring[k]]
            if caps:
                p += [a, A, B, b, D, C]
                n += [-axis] * 3 + [axis] * 3
        self.faces(p, n, colour, material)

    def ball(self, centre, radii, colour, material="paint", sides=12, rings=7, turn=None):
        """An ellipsoid; `turn` is a 3 x 3 rotation."""
        radii = np.broadcast_to(np.asarray(radii, float), 3)
        turn = np.eye(3) if turn is None else np.asarray(turn)
        a = np.pi * np.arange(rings + 1) / rings
        t = 2 * np.pi * np.arange(sides + 1) / sides
        unit = np.stack([np.outer(np.sin(a), np.cos(t)), np.outer(np.cos(a), np.ones_like(t)), np.outer(np.sin(a), np.sin(t))], -1)
        p, n = (unit * radii) @ turn.T + np.asarray(centre), (unit / radii) @ turn.T
        n /= np.linalg.norm(n, axis=-1, keepdims=True)
        pick = lambda g: np.stack([g[:-1, :-1], g[1:, :-1], g[1:, 1:], g[:-1, :-1], g[1:, 1:], g[:-1, 1:]], 2).reshape(-1, 3)  # noqa: E731
        self.faces(pick(p), pick(n), colour, material)

    def cone(self, centre, y0, y1, r0, r1, colours, material="canvas", sides=24):
        """A round, open-ended roof or skirt in stripes, seen from both sides."""
        cx, cz = centre
        for k in range(sides):
            t0, t1 = 2 * math.pi * k / sides, 2 * math.pi * (k + 1) / sides
            q = [(cx + r * math.cos(t), y, cz + r * math.sin(t)) for r, y, t in ((r0, y0, t0), (r0, y0, t1), (r1, y1, t1), (r1, y1, t0))]
            m = (t0 + t1) / 2
            out = np.array([math.cos(m), (r0 - r1) / max(abs(y1 - y0), 1e-3), math.sin(m)])
            self.quad(*q, colours[k % len(colours)], material, out)
            self.quad(*[np.asarray(v) - (0, 0.03, 0) for v in q], shade(colours[k % len(colours)], 0.8), material, -out)

    def sweep(self, path, offsets, radius, colour, material="paint", sides=8):
        """Pipes along a path of (position, right, up) frames; one per (right, up) offset."""
        for right, up in offsets:
            line = [p + r * right + u * up for p, r, u in path]
            t = 2 * math.pi * np.arange(sides + 1) / sides
            rings = [np.outer(np.cos(t), r) + np.outer(np.sin(t), u) for _, r, u in path]
            pts, normals = [], []
            for a, b, ra, rb in zip(line, line[1:], rings, rings[1:]):
                for k in range(sides):
                    A, B, C, D = a + ra[k] * radius, a + ra[k + 1] * radius, b + rb[k + 1] * radius, b + rb[k] * radius
                    pts += [A, B, C, A, C, D]
                    normals += [ra[k], ra[k + 1], rb[k + 1], ra[k], rb[k + 1], rb[k]]
            self.faces(pts, normals, colour, material)

    def plate(self, area, origin, right, up, colour, material="paint", depth=0.0):
        """A flat shape (right, up) standing in the world, facing right x up; `depth` gives it thickness behind."""
        origin, right, up = (np.asarray(v, float) for v in (origin, right, up))
        out = np.cross(right, up)
        for polygon in polygons(area):
            points, faces = triangles(polygon)
            p = origin + np.outer(points[:, 0], right) + np.outer(points[:, 1], up)
            tri = p[faces.ravel()]
            self.faces(tri, np.tile(out, (len(tri), 1)), colour, material)
            if depth:
                for ring in (polygon.exterior, *polygon.interiors):
                    pts = list(ring.coords)
                    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
                        a, b = origin + ax * right + ay * up, origin + bx * right + by * up
                        self.quad(a, b, b - out * depth, a - out * depth, colour, material, (by - ay) * right - (bx - ax) * up)
                self.faces(tri - out * depth, np.tile(-out, (len(tri), 1)), colour, material)

    # --- Writing --------------------------------------------------------------------------
    def write(self, path: Path) -> int:
        """Write path (.gltf) and its .bin; returns the number of triangles."""
        blob, views, accessors, meshes, nodes, names, total = bytearray(), [], [], [], [], [], 0

        def accessor(array, kind, target, component=5126, limits=False):
            data = array.tobytes()
            views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(data), "target": target})
            blob.extend(data + b"\0" * (-len(data) % 4))
            entry = {"bufferView": len(views) - 1, "componentType": component, "count": len(array), "type": kind}
            if limits:
                entry |= {"min": array.min(axis=0).tolist(), "max": array.max(axis=0).tolist()}
            accessors.append(entry)
            return len(accessors) - 1

        chunks: dict[str, list] = {}
        for (chunk, material), parts in sorted(self.meshes.items()):
            p, n, c = (np.concatenate([part[i] for part in parts]).reshape(-1, w) for i, w in ((0, 3), (1, 3), (2, 4)))
            rows, inverse = np.unique(np.round(np.hstack([p, n, c]), 4).astype(np.float32), axis=0, return_inverse=True)
            total += len(p) // 3
            if material not in names:
                names.append(material)
            chunks.setdefault(chunk, []).append({
                "attributes": {"POSITION": accessor(rows[:, :3], "VEC3", 34962, limits=True),
                               "NORMAL": accessor(rows[:, 3:6], "VEC3", 34962),
                               "COLOR_0": accessor(rows[:, 6:], "VEC4", 34962)},
                "indices": accessor(inverse.astype(np.uint32).ravel(), "SCALAR", 34963, 5125),
                "material": names.index(material)})
        for chunk, primitives in chunks.items():
            meshes.append({"name": chunk, "primitives": primitives})
            nodes.append({"name": chunk, "mesh": len(meshes) - 1})
        path.parent.mkdir(parents=True, exist_ok=True)
        path.with_suffix(".bin").write_bytes(blob)
        path.write_text(json.dumps({
            "asset": {"version": "2.0", "generator": "tools/build_playland.py"}, "scene": 0,
            "scenes": [{"nodes": list(range(len(nodes)))}], "nodes": nodes, "meshes": meshes,
            "materials": [{"name": n} for n in names], "accessors": accessors, "bufferViews": views,
            "buffers": [{"uri": path.with_suffix(".bin").name, "byteLength": len(blob)}]}, indent=1) + "\n")
        return total


class Frame:
    """A place to build from: its own x and z axes turned `yaw` about (cx, cz), as carve.Building turns."""

    def __init__(self, cx=0.0, cz=0.0, yaw=0.0, y=0.0):
        self.c, self.s, self.origin = math.cos(yaw), math.sin(yaw), np.array([cx, y, cz])

    def at(self, x, y, z):
        return self.origin + (self.c * x - self.s * z, y, self.s * x + self.c * z)

    def way(self, x, z):
        return np.array([self.c * x - self.s * z, 0.0, self.s * x + self.c * z])

    def area(self, x0, x1, z0, z1):
        return Polygon([tuple(self.at(x, 0, z)[[0, 2]]) for x, z in ((x0, z0), (x1, z0), (x1, z1), (x0, z1))])


def lettering(text: str, height: float, font: Path) -> MultiPolygon:
    """`text` as shapes `height` tall, centred on the origin."""
    from matplotlib.font_manager import FontProperties
    from matplotlib.textpath import TextPath

    shape = Polygon()
    for ring in TextPath((0, 0), text, size=100, prop=FontProperties(fname=str(font))).to_polygons():
        if len(ring) > 3:
            shape = shape.symmetric_difference(Polygon(ring).buffer(0))
    x0, y0, x1, y1 = shape.bounds
    k = height / (y1 - y0)
    return shapely.affinity.affine_transform(shape, [k, 0, 0, k, -k * (x0 + x1) / 2, -k * (y0 + y1) / 2])
