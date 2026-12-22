#!/usr/bin/env python3
"""Measure Breakwater as a 4v4 league map, from its own collision.

    python3 tools/breakwater_competitive.py                 # the report
    python3 tools/breakwater_competitive.py --json out.json # and its numbers

Walks a 0.25 m grid over every floor of the map (roads, rooms, upper floors,
the rack's deck) with the player's body and step height, on foot only (no
mantles, slides, or jumps, which cut every route a little), at the sprint
speed of rust/sim/src/movement.rs. It prints:

- Hardpoint: when each side reaches the first hill and every other hill from
  its start spawns, how long each rotation takes in the fixed order, how many
  ways lead into a hill, and how much of a hill a player outside can see;
- Search and Destroy: when attackers and defenders reach each site, how much
  sooner the defenders are there, and the walk between the sites;
- Domination: when each side reaches A, B, and C;
- power positions (raised floors and long windows): how much of the
  objectives each one sees, and how many separate ways lead up to it;
- head-glitches: cover whose top hides a standing player's chest but not
  their eyes while they look at an objective;
- spawns: for each hill (and each set of Domination flags), the area the
  server's own rules (sim/src/spawn_area.rs) give each team, how far that is
  from the hill, and whether an enemy on the hill can see it.

tools/breakwater_checks.py enforces the limits (`check_competitive`), so CI
fails when a layout change breaks them. No dependencies.
"""

from __future__ import annotations

import argparse
import heapq
import itertools
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import breakwater_layout as L  # noqa: E402

CELL = 0.25
SPRINT = 6.2  # MoveParams::sprint_speed (m/s), an M4A1's move scale of 1
RADIUS = 0.35  # the body
FOOT = 0.1  # a floor's edge still holds a foot this far past it (it closes seams between a stair and its landing)
STEP = 0.45  # body::STEP_HEIGHT
HEADROOM = 1.75
EYE = 1.68
MARGIN = 1.0

# 16 directions, so a diagonal walk is measured to within 3%.
MOVES = [(dx, dz) for dx, dz in itertools.product((-2, -1, 0, 1, 2), repeat=2)
         if (dx or dz) and math.gcd(abs(dx), abs(dz)) == 1]


def _planes(points):
    """Outward half-spaces (n, d) with n.p <= d of the convex hull of points."""
    out, seen = [], set()
    pts = sorted({tuple(round(c, 5) for c in p) for p in points})
    for a, b, c in itertools.combinations(pts, 3):
        u = [b[i] - a[i] for i in range(3)]
        v = [c[i] - a[i] for i in range(3)]
        n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
        length = math.sqrt(sum(k * k for k in n))
        if length < 1e-9:
            continue
        n = [k / length for k in n]
        side = [sum(n[i] * (p[i] - a[i]) for i in range(3)) for p in pts]
        if min(side) < -1e-4 and max(side) > 1e-4:
            continue
        if max(side) > 1e-4:
            n = [-k for k in n]
        d = sum(n[i] * a[i] for i in range(3))
        key = tuple(round(k, 3) + 0.0 for k in (*n, d))
        if key not in seen:
            seen.add(key)
            out.append((n, d))
    return out


class Grid:
    """Every place a player can stand: node -> (ix, iz, y), and the walk
    between them."""

    def __init__(self):
        L.build()
        x0, x1, z0, z1 = L.BOUNDS
        self.x0, self.z0 = x0 + MARGIN, z0 + MARGIN
        self.nx = int(round((x1 - x0 - 2 * MARGIN) / CELL))
        self.nz = int(round((z1 - z0 - 2 * MARGIN) / CELL))
        tops = [[] for _ in range(self.nx * self.nz)]
        solids = [[] for _ in range(self.nx * self.nz)]
        for kind, _surface, geo in L.COLLIDERS:
            if kind == "box":
                self._box(geo, tops, solids)
            else:
                self._hull(geo, tops, solids)
        self.nodes: list[tuple[int, int, float]] = []
        self.at: list[list[int]] = [[] for _ in tops]
        for k, column in enumerate(tops):
            floors = []
            for y in sorted(set(round(t, 3) for t in column)):
                if y < -0.01 or y > 6.5:
                    continue
                if any(a < y + HEADROOM and b > y + STEP for a, b in solids[k]):
                    continue
                if floors and y - floors[-1] < STEP:
                    floors[-1] = y
                else:
                    floors.append(y)
            for y in floors:
                self.at[k].append(len(self.nodes))
                self.nodes.append((k % self.nx, k // self.nx, y))
        self.near = [self._neighbours(i) for i in range(len(self.nodes))]
        # Only what a player can walk to from a spawn: not the tops of cover.
        x, y, z = L.spawn_points()[0]
        self.floor: list[bool] = [True] * len(self.nodes)
        self.floor = [math.isfinite(d) for d in self.walk([self.node(x, y, z)])]

    def centre(self, ix, iz):
        return self.x0 + (ix + 0.5) * CELL, self.z0 + (iz + 0.5) * CELL

    def _span(self, lo, hi, base, n):
        return max(0, math.floor((lo - base) / CELL)), min(n, math.ceil((hi - base) / CELL) + 1)

    def _cells(self, x0, x1, z0, z1):
        ia, ib = self._span(x0, x1, self.x0, self.nx)
        ka, kb = self._span(z0, z1, self.z0, self.nz)
        for iz in range(ka, kb):
            for ix in range(ia, ib):
                yield ix, iz, iz * self.nx + ix

    def _box(self, geo, tops, solids):
        x0, x1, y0, y1, z0, z1 = geo
        for ix, iz, k in self._cells(x0 - RADIUS, x1 + RADIUS, z0 - RADIUS, z1 + RADIUS):
            x, z = self.centre(ix, iz)
            dx, dz = max(x0 - x, 0.0, x - x1), max(z0 - z, 0.0, z - z1)
            if dx * dx + dz * dz < RADIUS * RADIUS:
                solids[k].append((y0, y1))
            if max(dx, dz) <= FOOT:
                tops[k].append(y1)

    def _hull(self, points, tops, solids):
        planes = _planes(points)
        xs, zs = [p[0] for p in points], [p[2] for p in points]
        for ix, iz, k in self._cells(min(xs) - RADIUS, max(xs) + RADIUS, min(zs) - RADIUS, max(zs) + RADIUS):
            x, z = self.centre(ix, iz)
            for grow in (0.0, RADIUS):
                lo, hi = -1e9, 1e9
                for (a, b, c), d in planes:
                    rest = d + grow * math.hypot(a, c) - a * x - c * z
                    if abs(b) < 1e-6:
                        if rest < 0:
                            lo, hi = 1.0, 0.0
                            break
                    elif b > 0:
                        hi = min(hi, rest / b)
                    else:
                        lo = max(lo, rest / b)
                if lo >= hi:
                    continue
                if grow:
                    # A ramp raises what it grows into: test the body against
                    # the true surface height at the cell, not the grown one.
                    solids[k].append((lo, min(hi, max(p[1] for p in points))))
                else:
                    tops[k].append(hi)

    def _neighbours(self, i):
        ix, iz, y = self.nodes[i]
        out = []
        for dx, dz in MOVES:
            jx, jz = ix + dx, iz + dz
            if not (0 <= jx < self.nx and 0 <= jz < self.nz):
                continue
            reach = STEP if max(abs(dx), abs(dz)) == 1 else STEP * 1.3
            for j in self.at[jz * self.nx + jx]:
                if abs(self.nodes[j][2] - y) > reach:
                    continue
                if abs(dx) + abs(dz) > 1 and not self._open(ix, iz, y, dx, dz):
                    continue
                out.append((j, math.hypot(math.hypot(dx, dz) * CELL, self.nodes[j][2] - y)))
        return out

    def _open(self, ix, iz, y, dx, dz):
        """No corner cutting: the cells a diagonal step passes are walkable."""
        sx, sz = (dx > 0) - (dx < 0), (dz > 0) - (dz < 0)
        cells = {(sx, sz)} if abs(dx) + abs(dz) == 3 else set()
        cells |= {(sx, 0)} if abs(dx) >= abs(dz) else set()
        cells |= {(0, sz)} if abs(dz) >= abs(dx) else set()
        for cx, cz in cells:
            jx, jz = ix + cx, iz + cz
            if not (0 <= jx < self.nx and 0 <= jz < self.nz):
                return False
            if not any(abs(self.nodes[j][2] - y) <= STEP for j in self.at[jz * self.nx + jx]):
                return False
        return True

    def node(self, x, y, z, reach=1.5):
        """The nearest standing place to feet at (x, y, z)."""
        best = None
        r = int(reach / CELL) + 1
        cx, cz = int((x - self.x0) / CELL), int((z - self.z0) / CELL)
        for dz, dx in itertools.product(range(-r, r + 1), repeat=2):
            ix, iz = cx + dx, cz + dz
            if not (0 <= ix < self.nx and 0 <= iz < self.nz):
                continue
            for j in self.at[iz * self.nx + ix]:
                if not self.floor[j]:
                    continue
                px, pz = self.centre(ix, iz)
                d = math.hypot(px - x, pz - z) + 2.0 * abs(self.nodes[j][2] - y)
                if best is None or d < best[0]:
                    best = (d, j)
        return best[1] if best and best[0] < reach + 0.5 else None

    def feet(self, j):
        ix, iz, y = self.nodes[j]
        x, z = self.centre(ix, iz)
        return x, y, z

    def walk(self, sources):
        """Metres on foot from the nearest of `sources` to every node."""
        dist = [math.inf] * len(self.nodes)
        heap = []
        for s in sources:
            dist[s] = 0.0
            heap.append((0.0, s))
        while heap:
            d, i = heapq.heappop(heap)
            if d > dist[i]:
                continue
            for j, w in self.near[i]:
                if d + w < dist[j]:
                    dist[j] = d + w
                    heapq.heappush(heap, (d + w, j))
        return dist


# --- Places --------------------------------------------------------------------------
def zone_nodes(grid, centre, size):
    """Where a player's feet are inside a box (rust/sim hardpoint::Zone)."""
    (cx, cy, cz), (sx, sy, sz) = centre, size
    return [i for i in range(len(grid.nodes))
            if grid.floor[i] and (p := grid.feet(i)) and abs(p[0] - cx) <= sx / 2 and abs(p[2] - cz) <= sz / 2
            and abs(p[1] - cy) <= sy / 2 + 1e-6]


def start_spawns(grid, m, count=4):
    """The first `count` start spawns of a side: a 4v4's team."""
    out = []
    for x, y, z in L.spawn_points()[:count]:
        tx, tz = L.tp(x, z, m)
        out.append(grid.node(tx, y, tz))
    return out


def arrival(dist, nodes):
    return min((dist[i] for i in nodes), default=math.inf) / SPRINT


def side_walks(grid):
    """Per side, the walk from its start spawns (the first man there)."""
    return [grid.walk(start_spawns(grid, m)) for m in (False, True)]


def ways_in(grid, nodes, reach=6.0):
    """How many separate ways lead into a zone: the connected groups of
    ground just outside it, within `reach` metres on foot of its edge."""
    inside = set(nodes)
    edge = [i for i in nodes if any(j not in inside for j, _ in grid.near[i])]
    if not edge:
        return 0
    dist = [math.inf] * len(grid.nodes)
    heap = [(0.0, i) for i in edge]
    for i in edge:
        dist[i] = 0.0
    while heap:
        d, i = heapq.heappop(heap)
        if d > dist[i] or d > reach + 1.5:
            continue
        for j, w in grid.near[i]:
            if j not in inside and d + w < dist[j]:
                dist[j] = d + w
                heapq.heappush(heap, (d + w, j))
    ring = {i for i, d in enumerate(dist) if reach <= d < reach + 1.5}
    groups = 0
    while ring:
        groups += 1
        stack = [ring.pop()]
        while stack:
            for j, _ in grid.near[stack.pop()]:
                if j in ring:
                    ring.remove(j)
                    stack.append(j)
    return groups


def rotations(grid, zones=None):
    """(from, to, seconds) for each move of the fixed order, the last back to
    the first included: hill centre to the next hill's near edge."""
    zones = zones or L.HARDPOINTS
    out = []
    for a, b in zip(zones, zones[1:] + zones[:1]):
        (ax, ay, az), size = a[2], a[3]
        inside = zone_nodes(grid, a[2], size)
        start = min(inside, key=lambda i: math.dist(grid.feet(i), (ax, ay, az)))
        dist = grid.walk([start])
        out.append((a[1], b[1], arrival(dist, zone_nodes(grid, b[2], b[3]))))
    return out


def clear(p, q):
    import breakwater_checks as checks
    return checks.clear(p, q)


def eye(grid, i, h=EYE):
    x, y, z = grid.feet(i)
    return x, y + h, z


def thin(grid, nodes, step=1.0):
    """One node per `step` metre square and floor."""
    seen = {}
    for i in nodes:
        x, y, z = grid.feet(i)
        seen.setdefault((round(x / step), round(y), round(z / step)), i)
    return list(seen.values())


# --- Power positions and head-glitches --------------------------------------------------
def objectives():
    """Name -> (centre, size) of everything a team fights over."""
    out = {f"hill {i + 1}": (z[2], z[3]) for i, z in enumerate(L.HARDPOINTS)}
    out |= {f"site {s[1]}": (s[2], s[3]) for s in L.CHARGE_SITES}
    out |= {f"flag {f[1]}": ((f[2][0], f[2][1] + 1.0, f[2][2]), (f[3] * 1.4, 2.5, f[3] * 1.4)) for f in L.DOM_FLAGS}
    return out


# Raised floors a player can hold: name, floor height, and the rectangle.
PERCHES = [
    ("control house, over the road", L.UPPER, (-32.6, -21.4, -11.8, -2.4)),
    ("control house, over the quay", L.UPPER, (-32.6, -21.4, -26.6, -12.2)),
    ("workshop roof deck", L.ROOF_DECK, (-32.6, -21.4, 10.6, 20.6)),
    ("rack deck", L.DECK, (-8.0, 0.0, -1.0, 6.0)),
    ("loading-arm berth", 1.2, (-29.9, -24.1, -35.9, -33.1)),
]


def perches(grid):
    """For each power position and its twin: the share of each objective's
    floor it can see, and the separate ways into it on foot (another room on
    its floor counts)."""
    out = []
    targets = {k: thin(grid, zone_nodes(grid, *v)) for k, v in objectives().items()}
    places = [(f"{side}'s {name}", y, rect if side == "Blue" else (-rect[1], -rect[0], -rect[3], -rect[2]))
              for side in ("Blue", "Red") for name, y, rect in PERCHES]
    for name, floor_y, (x0, x1, z0, z1) in places:
        nodes = [i for i in range(len(grid.nodes))
                 if grid.floor[i] and (p := grid.feet(i)) and x0 <= p[0] <= x1 and z0 <= p[2] <= z1 and abs(p[1] - floor_y) < 0.4]
        spots = thin(grid, nodes, 0.75)
        sees = {}
        for key, cells in targets.items():
            seen = sum(any(clear(eye(grid, s), eye(grid, c, 1.2)) for s in spots) for c in cells)
            if cells and seen:
                sees[key] = seen / len(cells)
        out.append((name, len(nodes) * CELL * CELL, sees, ways_in(grid, nodes, 4.0)))
    return out


def head_glitches(grid):
    """Cover a player can stand behind showing only their head (a top between
    chest and eye height, 1.35 to 1.62 m over the floor), beside a walkable
    spot, with an objective in sight over it."""
    zones = {k: thin(grid, zone_nodes(grid, *v), 1.5) for k, v in objectives().items()}
    out = []
    for kind, _surface, geo in L.COLLIDERS:
        if kind == "box":
            x0, x1, y0, y1, z0, z1 = geo
        else:
            x0, x1 = min(p[0] for p in geo), max(p[0] for p in geo)
            y0, y1 = min(p[1] for p in geo), max(p[1] for p in geo)
            z0, z1 = min(p[2] for p in geo), max(p[2] for p in geo)
        if x1 - x0 > 12 or z1 - z0 > 12 or max(x1 - x0, z1 - z0) < 0.6 or (x0 + x1) > 1e-6:
            continue
        cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
        seen = set()
        for px, pz in ((cx, z0 - 0.5), (cx, z1 + 0.5), (x0 - 0.5, cz), (x1 + 0.5, cz)):
            i = grid.node(px, max(y0, 0.0), pz, 0.4)
            if i is None:
                continue
            fx, fy, fz = grid.feet(i)
            if not 1.35 <= y1 - fy <= 1.62:
                continue
            dx, dz = cx - fx, cz - fz
            for key, cells in zones.items():
                for c in cells:
                    q = eye(grid, c, 1.2)
                    if (q[0] - fx) * dx + (q[2] - fz) * dz > 0 and clear((fx, fy + EYE, fz), q):
                        seen.add(key)
                        break
        if seen:
            out.append(((round(cx, 1), round(cz, 1)), round(y1 - max(y0, 0.0), 2), sorted(seen)))
    return out


# --- Spawns ---------------------------------------------------------------------------------
# The server's spawn areas (rust/sim/src/spawn_area.rs), without the players
# who push or anchor them: its constants, and its cost of an area for a goal.
CONTEST_DISTANCE, CONTEST_HEIGHT, SEPARATION = 10.0, 2.5, 40.0
NEAR_ENOUGH, FAR_SIDE, ENEMY_FLAG, NO_FLAG = 30.0, 10.0, 20.0, 60.0


def areas():
    """[(name, side, points)] in the scene's order: Blue's (side 0), then
    their twins; points are feet positions."""
    out = []
    for side, word in ((0, "west"), (1, "east")):
        for name, points in L.SPAWN_AREAS.items():
            out.append((f"{word} {name}", side,
                        [(tx, L.STREET, tz) for x, z, _ in points for tx, tz in [L.tp(x, z, bool(side))]]))
    return out


def _middle(points):
    return tuple(sum(p[i] for p in points) / len(points) for i in range(3))


def _cost(area, team, hill=None, flags=()):
    """Director::cost. `flags` is [(position, owner)]."""
    _name, side, points = area
    c = _middle(points)
    cost = FAR_SIDE if side != team else 0.0
    if hill:
        return cost + max(math.dist(c, hill), NEAR_ENOUGH)
    near = sorted((math.dist(c, at), owner) for at, owner in flags)
    own = [d for d, owner in near if owner == team]
    return cost + max(own[0] if own else NO_FLAG, NEAR_ENOUGH) + (ENEMY_FLAG if near[0][1] != team else 0.0)


def given(places, **goal):
    """The two areas the teams get for a goal (Director::set_goal)."""
    pairs = [(_cost(a, 0, **goal) + _cost(b, 1, **goal), i, j)
             for i, a in enumerate(places) for j, b in enumerate(places)
             if math.dist(_middle(a[2]), _middle(b[2])) >= SEPARATION]
    _, i, j = min(pairs)
    return places[i], places[j]


def hill_spawns(grid):
    """For each hill: where each team spawns once it goes live, the walk back
    to it from every point there, and whether a player on the hill sees any."""
    places, out = areas(), []
    for z in L.HARDPOINTS:
        nodes = zone_nodes(grid, z[2], z[3])
        dist = grid.walk(nodes)
        watch = [eye(grid, i) for i in thin(grid, nodes, 1.5)]
        for team, (name, side, points) in enumerate(given(places, hill=z[2])):
            walks = [dist[grid.node(*p)] / SPRINT for p in points]
            seen = sum(any(clear(q, (x, y + h, zz)) for q in watch for h in (1.0, 1.6)) for x, y, zz in points)
            out.append({"hill": z[1], "team": team, "area": name, "side": side, "seen": seen,
                        "seconds": [round(min(walks), 1), round(max(walks), 1)]})
    return out


def flag_spawns(grid):
    """Domination: the area each team gets for every way the flags can be held."""
    places, out = areas(), []
    for held in itertools.product((0, 1), repeat=3):
        flags = [(f[2], owner) for f, owner in zip(L.DOM_FLAGS, held)]
        blue, red = given(places, flags=flags)
        out.append({"held": "".join("BR"[h] for h in held), "blue": blue[0], "red": red[0]})
    return out


# --- The report ----------------------------------------------------------------------------
def measure(grid=None):
    grid = grid or Grid()
    blue, red = side_walks(grid)
    out = {"hills": [], "sites": [], "flags": []}
    for name, label, centre, size in L.HARDPOINTS:
        nodes = zone_nodes(grid, centre, size)
        out["hills"].append({"hill": label, "blue": arrival(blue, nodes), "red": arrival(red, nodes),
                             "floor": len(nodes) * CELL * CELL, "ways": ways_in(grid, nodes)})
    out["rotations"] = [{"from": a, "to": b, "seconds": s} for a, b, s in rotations(grid)]
    site_nodes = []
    for name, label, centre, size, *_ in L.CHARGE_SITES:
        nodes = zone_nodes(grid, centre, size)
        site_nodes.append(nodes)
        # Side 0 (Blue, the west) attacks.
        out["sites"].append({"site": label, "attack": arrival(blue, nodes), "defend": arrival(red, nodes),
                             "floor": len(nodes) * CELL * CELL, "ways": ways_in(grid, nodes)})
    a = grid.walk(site_nodes[0])
    out["site_to_site"] = arrival(a, site_nodes[1])
    for name, label, centre, radius in L.DOM_FLAGS:
        nodes = [i for i in range(len(grid.nodes))
                 if grid.floor[i] and (p := grid.feet(i)) and abs(p[1] - centre[1]) < 1.0
                 and math.hypot(p[0] - centre[0], p[2] - centre[2]) <= radius]
        out["flags"].append({"flag": label, "blue": arrival(blue, nodes), "red": arrival(red, nodes),
                             "ways": ways_in(grid, nodes)})
    out["perches"] = [{"name": n, "floor": a_, "sees": s, "ways": w} for n, a_, s, w in perches(grid)]
    out["head_glitches"] = [{"at": at, "height": h, "sees": s} for at, h, s in head_glitches(grid)]
    out["hill_spawns"] = hill_spawns(grid)
    out["flag_spawns"] = flag_spawns(grid)
    return out


def report(m):
    print("Hardpoint          blue s  red s   floor m2  ways in")
    for h in m["hills"]:
        print(f"  {h['hill']:<16} {h['blue']:6.1f} {h['red']:6.1f} {h['floor']:9.0f} {h['ways']:8d}")
    print("Rotations (centre of one hill to the edge of the next)")
    for r in m["rotations"]:
        print(f"  {r['from']:<16} -> {r['to']:<16} {r['seconds']:5.1f} s")
    print("Search and Destroy  attack s  defend s  head start  floor m2  ways in")
    for s in m["sites"]:
        print(f"  site {s['site']:<14} {s['attack']:7.1f} {s['defend']:8.1f} {s['attack'] - s['defend']:10.1f}"
              f" {s['floor']:9.0f} {s['ways']:8d}")
    print(f"  site to site {m['site_to_site']:.1f} s")
    print("Domination         blue s  red s  ways in")
    for f in m["flags"]:
        print(f"  flag {f['flag']:<12} {f['blue']:6.1f} {f['red']:6.1f} {f['ways']:8d}")
    print("Power positions")
    for p in m["perches"]:
        sees = ", ".join(f"{k} {v:.0%}" for k, v in p["sees"].items()) or "no objective"
        print(f"  {p['name']:<36} {p['floor']:4.0f} m2, {p['ways']} ways in; sees {sees}")
    print("Head-glitches onto an objective (Blue's half)")
    for g in m["head_glitches"]:
        print(f"  {g['at']} {g['height']:.2f} m: {', '.join(g['sees'])}")
    print("Hardpoint spawns: area, walk back to the hill, points a player on the hill can see")
    for t in m["hill_spawns"]:
        print(f"  {t['hill']:<16} {'Blue' if t['team'] == 0 else 'Red':<5} {t['area']:<16}"
              f" {t['seconds'][0]:.1f} to {t['seconds'][1]:.1f} s, {t['seen']} seen")
    print("Domination spawns by who holds A, B, C")
    for t in m["flag_spawns"]:
        print(f"  {t['held']}: Blue {t['blue']}, Red {t['red']}")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    m = measure()
    report(m)
    if args.json:
        args.json.write_text(json.dumps(m, indent=1) + "\n")


if __name__ == "__main__":
    main()
