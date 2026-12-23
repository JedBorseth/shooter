"""Saffron's furniture and vehicles where the plan has cover: sandbag walls,
shop and store shelving, the hotel's desk and lounge, the cinema's seats, the
police post's counter and lockers. Each fills a rectangle of
tools/saffron_layout.py `covers`; the tall part stops sight, the low parts are
cover you can shoot over. No dependencies.
"""

from __future__ import annotations

import math
import random

import saffron_layout as L
import saffron_masonry as S
from slamcity_layout import clip, deco, light, place, prop, solid

PI = math.pi


class Set:
    """A rectangle of the plan seen along its longer side: `a` runs along it
    from its middle, `d` across it, `y` up from its floor."""

    def __init__(self, name, turn=False):
        import saffron_dressing as D
        self.x0, self.x1, self.z0, self.z1, self.h, self.y = D.area(name)
        self.cx, self.cz = (self.x0 + self.x1) / 2, (self.z0 + self.z1) / 2
        self.along_x = (self.x1 - self.x0 >= self.z1 - self.z0) != turn
        w, d = self.x1 - self.x0, self.z1 - self.z0
        self.length, self.depth = (w, d) if self.along_x else (d, w)
        self.rng = random.Random(name)

    def rect(self, a0, a1, d0, d1):
        a0, a1, d0, d1 = min(a0, a1), max(a0, a1), min(d0, d1), max(d0, d1)
        return (self.cx + a0, self.cx + a1, self.cz + d0, self.cz + d1) if self.along_x else (
            self.cx + d0, self.cx + d1, self.cz + a0, self.cz + a1)

    def at(self, a, d):
        return (self.cx + a, self.cz + d) if self.along_x else (self.cx + d, self.cz + a)

    def yaw(self, side):
        """The heading of a model whose front looks out of side `side` (+1: +d)."""
        return (0.0 if side > 0 else PI) if self.along_x else (PI / 2 if side > 0 else -PI / 2)

    def box(self, a0, a1, y0, y1, d0, d1, look, **kw):
        x0, x1, z0, z1 = self.rect(a0, a1, d0, d1)
        kw.setdefault("bevel", 0.008)
        deco(x0, x1, self.y + y0, self.y + y1, z0, z1, look, **kw)

    def solid(self, a0, a1, y0, y1, d0, d1, look, surface="wood", **kw):
        x0, x1, z0, z1 = self.rect(a0, a1, d0, d1)
        kw.setdefault("bevel", 0.012)
        solid(x0, x1, self.y + y0, self.y + y1, z0, z1, look, surface, **kw)

    def clip(self, a0, a1, y0, y1, d0, d1, surface="wood"):
        x0, x1, z0, z1 = self.rect(a0, a1, d0, d1)
        clip(x0, x1, self.y + y0, self.y + y1, z0, z1, surface)

    def prop(self, model, a, y, d, yaw=0.0, scale=1.0):
        x, z = self.at(a, d)
        prop(model, x, self.y + y, z, yaw + (0.0 if self.along_x else PI / 2), scale=scale)


# --- Sandbags -------------------------------------------------------------------------------
def bag(sheet, x, y, z, yaw, rng, length=0.62, height=0.2, depth=0.36):
    """One filled bag lying along its yaw: flat top and bottom, bulging sides,
    pinched ends."""
    hx, hy, hz = length / 2, height / 2 * 1.08, depth / 2
    c, s = math.cos(yaw), math.sin(yaw)
    rings = []
    sag = rng.uniform(0.0, 0.02)
    for u, pinch, flat in ((-1.0, 0.55, 0.35), (-0.82, 0.92, 0.85), (-0.3, 1.0, 1.0), (0.3, 1.02, 0.96), (0.82, 0.9, 0.85), (1.0, 0.45, 0.3)):
        ring = []
        for k in range(8):
            t = k * PI / 4 + PI / 8
            sy, cz = math.sin(t), math.cos(t)
            py = math.copysign(abs(sy) ** 0.55, sy) * hy * flat - (sag if sy > 0 and abs(u) < 0.5 else 0.0) + rng.uniform(-0.005, 0.005)
            pz = math.copysign(abs(cz) ** 0.7, cz) * hz * pinch + rng.uniform(-0.006, 0.006)
            px = u * hx
            ring.append((x + px * c + pz * s, y + py, z - px * s + pz * c))
        rings.append(ring)
    key = rng.random()

    def out(quad):
        m = [sum(p[i] for p in quad) / len(quad) for i in range(3)]
        return (m[0] - x, (m[1] - y) * 2.0, m[2] - z)
    for r0, r1 in zip(rings, rings[1:]):
        for k in range(8):
            quad = [r0[k], r0[(k + 1) % 8], r1[(k + 1) % 8], r1[k]]
            sheet.face(quad, out(quad), key)
    for ring in (rings[0], rings[-1]):
        sheet.face(ring, out(ring), key)


def bags(name, course=0.175):
    """A breastwork of sandbags that fills its rectangle, laid in bond."""
    s = Set(name)
    sheet = S.Sheet("sandbag", None, smooth=True)
    n = max(3, round(s.h / course))
    step = s.h / n
    rng = s.rng
    rows = max(2, round(s.depth / 0.36))
    for k in range(n):
        shrink = 0.03 * k
        for r in range(rows):
            d = -s.depth / 2 + (r + 0.5) * s.depth / rows
            # The heart of the wall never shows.
            if 0 < r < rows - 1 and k < n - 1:
                ends = (0,)
            else:
                ends = None
            count = max(1, round((s.length - shrink * 2) / 0.58))
            shift = 0.29 if (k + r) % 2 else 0.0
            for i in range(count + (1 if shift else 0)):
                if ends and 0 < i < count - (0 if shift else 1):
                    continue
                a = -s.length / 2 + shrink + (i + 0.5) * (s.length - shrink * 2) / count - shift
                a = max(-s.length / 2 + 0.24, min(s.length / 2 - 0.24, a))
                x, z = s.at(a, d * (1 - 0.02 * k) + rng.uniform(-0.02, 0.02))
                bag(sheet, x, s.y + (k + 0.5) * step, z, (0.0 if s.along_x else PI / 2) + rng.uniform(-0.09, 0.09), rng, height=step * 1.12,
                    depth=s.depth / rows * 1.05)
    sheet.emit()


# --- The library's furniture, filling its cover -----------------------------------------
def fill(s, model, side=1, **params):
    """A piece of tools/saffron_interior.py or saffron_trades.py as big as the
    set, its front looking out of `side`."""
    place(model, s.cx, s.y, s.cz, s.yaw(side), w=round(s.length, 2), d=round(s.depth, 2), h=round(s.h, 2), **params)


def shelving(name, goods="spice", wood="tb_bare", seed=0):
    """Two-sided shelves back to back on a boarded wall, sacks at their feet."""
    s = Set(name)
    hl, hd = s.length / 2, s.depth / 2
    fill(s, "saf_shelving", goods=goods, wood=wood, seed=seed)
    depth = min(hd, 0.5)
    s.clip(-hl, hl, 0.0, s.h, -depth, depth)
    if hd - depth > 0.35:
        for sd in (-1, 1):
            s.clip(-hl, hl, 0.0, 0.5, sd * depth, sd * hd)
    # What light gets in among the goods (`shelf_light` in saffron_rooms.py).
    for sd in (-1, 1):
        x, z = s.at(0.0, sd * (depth + 0.95))
        light(x, s.y + s.h * 0.5, z, 0.5, (1.0, 0.85, 0.66), 2.6)


def hotel_desk():
    """Reception: a carved counter, and the key rack behind the porter."""
    s = Set("hotel desk")
    hl, hd = s.length / 2, s.depth / 2
    fill(s, "saf_hotel_desk")
    s.clip(-hl, hl, 0.0, 1.085, hd - 0.64, hd)
    s.clip(-hl, hl, 0.0, s.h, -hd, -hd + 0.4)


def lounge():
    """Two sofas back to back on a carved screen."""
    s = Set("hotel lounge")
    hl, hd = s.length / 2, s.depth / 2
    fill(s, "saf_lounge")
    s.clip(-hl, hl, 0.0, s.h, -0.05, 0.05)
    for sd in (-1, 1):
        s.clip(-hl, hl, 0.0, 0.46, sd * 0.05, sd * hd)
        s.clip(-hl, hl, 0.46, 0.88, sd * 0.05, sd * 0.26)


def seats(name, seed):
    """Cinema seats: a hoarding down the aisle, a row of tip-ups either side."""
    s = Set(name)
    hl, hd = s.length / 2, s.depth / 2
    fill(s, "saf_cinema_seats", seed=seed)
    s.clip(-hl, hl, 0.0, s.h, -0.05, 0.05)
    for sd in (-1, 1):
        s.clip(-hl, hl, 0.0, 0.64, sd * 0.05, sd * hd)
        s.clip(-hl, hl, 0.64, 0.98, sd * 0.05, sd * 0.28)


def police_desk():
    """The charge desk: a counter under a barred screen, benches before it."""
    s = Set("police desk")
    hl, hd = s.length / 2, s.depth / 2
    fill(s, "saf_police_desk")
    s.clip(-hl, hl, 0.0, 1.05, -0.47, 0.47)
    s.clip(-hl, hl, 1.05, s.h, -0.05, 0.05)
    for sd in (-1, 1):
        for a in (-s.length * 0.27, s.length * 0.27):
            s.clip(a - 0.85, a + 0.85, 0.0, 0.45, sd * 0.47, sd * hd)


def lockers():
    """Two banks of steel lockers back to back, some forced."""
    s = Set("lockers")
    hl, hd = s.length / 2, s.depth / 2
    fill(s, "saf_lockers")
    s.clip(-hl, hl, 0.0, s.h, -0.5, 0.5, "metal")
    for sd in (-1, 1):
        s.clip(-hl + 0.15, hl - 0.15, 0.0, 0.44, sd * (hd - 0.33), sd * hd)


def tea_counter():
    """The tea house's counter: glasses and the urn before a wall of tins, a
    bench on its far side."""
    s = Set("tea counter")
    hl, hd = s.length / 2, s.depth / 2
    fill(s, "saf_tea_counter")
    s.clip(-hl, hl, 0.0, 1.05, hd - 0.61, hd)
    s.clip(-hl, hl, 0.0, s.h, -0.12, 0.13)
    s.clip(-hl, hl, 0.0, 0.5, -hd, -0.12)


def bins(name, color):
    """A steel skip bin of the town's, and what missed it."""
    s = Set(name)
    hl, hd, h = s.length / 2, s.depth / 2, s.h
    top = min(h, 1.25)
    s.solid(-hl, hl, 0.12, top, -hd + 0.06, hd - 0.06, color, "metal", bevel=0.03)
    for k in range(4):
        a = -hl + 0.2 + k * (2 * hl - 0.4) / 3
        for sd in (-1, 1):
            s.box(a - 0.03, a + 0.03, 0.2, top - 0.06, sd * (hd - 0.06), sd * (hd - 0.01), color)
    s.box(-hl - 0.02, hl + 0.02, top - 0.06, top, -hd, hd, color, bevel=0.01)
    for sd in (-1, 1):
        s.box(-hl + 0.04 if sd < 0 else 0.03, -0.03 if sd < 0 else hl - 0.04, top, top + 0.05, -hd + 0.05, hd - 0.05, "plastic_black", bevel=0.02)
    for a in (-hl + 0.18, hl - 0.18):
        for d in (-hd + 0.2, hd - 0.2):
            s.box(a - 0.05, a + 0.05, 0.0, 0.12, d - 0.05, d + 0.05, "v_tyre", bevel=0.02)
    if h > top + 0.3:
        # Taller cover: packing cases heaped on it.
        import saffron_dressing as D
        n = max(1, round(2 * hl / 0.95))
        for k in range(n):
            x, z = s.at(-hl + (k + 0.5) * 2 * hl / n, 0.0)
            D.crate(x, s.y + top + 0.05, z, 2 * hl / n - 0.08, 2 * hd - 0.14, h - top - 0.06, ("tb_bare", "tb_pale", "tb_grey")[k % 3], k)
        s.clip(-hl, hl, top, h, -hd + 0.05, hd - 0.05)


# --- Vehicles -----------------------------------------------------------------------------
def vehicle(name, model, flip=False, dx=0.0, dz=0.0, skew=0.0, **params):
    """A vehicle over its box; its length runs along the longer side, its
    nose toward +x or +z unless `flip`."""
    s = Set(name)
    yaw = (PI / 2 if s.along_x else 0.0) + (PI if flip else 0.0) + skew
    place(model, s.cx + dx, s.y, s.cz + dz, yaw, **params)


def vehicles():
    vehicle("coach", "saf_coach", length=10.0, seed=1)
    vehicle("school bus", "saf_coach", True, length=8.0, color="vp_taxi", upper="vp_taxi", stripe="vp_white", names=(None, "sign_school"), load=False, seed=2)
    vehicle("lane van", "saf_van", color="vp_cream", length=4.0, seed=3)
    vehicle("ramp van", "saf_van", True, color="vp_turq", doors="open", sign=None, length=4.0, seed=4)
    vehicle("school van", "saf_van", color="vp_white", length=4.0, seed=5)
    vehicle("lane truck", "saf_flatbed", color="vp_red", load="sacks", seed=6)
    vehicle("taxi", "saf_saloon", True, state="taxi", length=4.0, seed=7)
    vehicle("garage car", "saf_saloon", state="dusty", color="vp_blue", length=4.0, seed=8)
    vehicle("overturned truck", "saf_overturned_truck", length=3.6, seed=9)
    vehicle("ramp bus", "saf_bus_wreck", True, seed=10)
    vehicle("road lorry", "saf_lorry", color="vp_green", top="tilt", seed=11)
    vehicle("road tanker", "saf_lorry", True, color="vp_red", top="tank", seed=12)
    vehicle("crossing truck", "saf_flatbed", color="vp_blue", load="crates", seed=13)
    vehicle("road car", "saf_saloon", True, state="barricade", length=3.4, seed=14)
    vehicle("road barricade", "saf_saloon", state="barricade", length=5.0, seed=15)


def build():
    vehicles()
    for name in ("depot bags", "school bags", "crossing bags"):
        bags(name)
    shelving("spice racks w", "spice", seed=1)
    shelving("spice racks e", "spice", seed=2)
    hotel_desk()
    lounge()
    seats("cinema seats w", 1)
    seats("cinema seats e", 2)
    fill(Set("oven"), "saf_bread_oven", -1)
    fill(Set("ticket booth"), "saf_ticket_booth")
    police_desk()
    lockers()
    tea_counter()
    bins("alley bins", "st_green")
    bins("east bins", "st_blue")


__all__ = ["L", "build"]
