"""Checks on Saffron's layout (tools/saffron_layout.py), run when the scene is
written (tools/build_saffron.py) and in CI (tools/test_saffron_layout.py). The
map is drawn for each side on its own, so every check runs for both:

- no line runs clear at eye height from one team's spawn yard into the other's;
- a team's four start spawns are a line abreast, each with an open way ahead;
- no spawn point is in sight of the enemy's spawns or high ground (their upper
  floor and balcony, and the gallery on their side of the courtyard);
- nothing at eye height on the ground runs clear for more than 55 m, nor for
  more than 50 m between the two teams' high ground;
- every Hardpoint move goes at least 16 m to a zone that does not overlap the
  last one seen from above;
- if the enemy gets onto a team's high ground, or into its half's streets and
  rooms, some of its spawn points are still out of their sight, so the server
  always has somewhere safe to put it;
- the league limits (tools/saffron_competitive.py), with balance measured as
  the difference between the sides.

Every check raises SystemExit with what failed. No dependencies.
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import saffron_layout as L
from slamcity_layout import segment_hits

EYE = L.EYE
REPO = Path(__file__).resolve().parent.parent
TEAMS = ("Blue", "Red")

# --- Sight --------------------------------------------------------------------------
CELL = 4.0
_index: dict[tuple, list] = {}


def _bounds(b):
    if b[0] == "turned":
        r = math.hypot(b[3], b[4])
        return b[1] - r, b[1] + r, b[2] - r, b[2] + r
    return b[0], b[1], b[4], b[5]


def _build_index():
    for b in L.SIGHT:
        x0, x1, z0, z1 = _bounds(b)
        for i in range(math.floor(x0 / CELL), math.floor(x1 / CELL) + 1):
            for k in range(math.floor(z0 / CELL), math.floor(z1 / CELL) + 1):
                _index.setdefault((i, k), []).append(b)


def clear(p, q) -> bool:
    """Whether nothing opaque stands on the line from p to q."""
    if not _index:
        L.build()
        _build_index()
    n = max(1, math.ceil(math.hypot(q[0] - p[0], q[2] - p[2]) / (CELL * 0.5)))
    seen = set()
    for s in range(n + 1):
        t = s / n
        i, k = math.floor((p[0] + (q[0] - p[0]) * t) / CELL), math.floor((p[2] + (q[2] - p[2]) * t) / CELL)
        for c in ((i, k), (i + 1, k), (i - 1, k), (i, k + 1), (i, k - 1)) if s % 2 == 0 else ((i, k),):
            if c in seen:
                continue
            seen.add(c)
            if any(segment_hits(p, q, b) for b in _index.get(c, ())):
                return False
    return True


def free(p) -> bool:
    return clear(p, (p[0] + 1e-3, p[1], p[2] + 1e-3))


def _grid(rect, y, step):
    x0, x1, z0, z1 = rect
    pts = []
    x = x0 + 0.8
    while x < x1 - 0.5:
        z = z0 + 0.8
        while z < z1 - 0.5:
            pts.append((x, y, z))
            z += step
        x += step
    return pts


# --- Where each team stands --------------------------------------------------------------
HIGH = (
    [(-34.6, -20.4, -27.6, -4.4), (-29.2, -21.2, -4.0, -2.8), (-10.4, -7.2, -11.4, 10.4)],
    [(20.4, 34.6, 4.4, 24.6), (21.4, 28.8, 2.8, 4.0), (7.2, 10.4, -11.4, 10.4)],
)
# Whose half each street is in (the crossing and the souk's middle are both's).
HALF = (
    ("depot", "hotel lane", "upper souk", "depot street", "square", "dyers alley", "depot ramp", "river road west", "west cut"),
    ("school yard", "school lane", "lower souk", "school street", "cinema street", "cinema alley", "school ramp",
     "river road east", "east cut"),
)
SHARED = ("souk", "crossing", "potters lane")
ROOMS = (
    [(-24.0, 9.0), (-22.0, 21.0), (-9.0, 25.0), (-9.5, -29.5), (-6.0, -14.5)],
    [(30.0, -17.0), (30.0, -7.0), (12.5, 18.0), (7.5, -29.5), (6.0, -14.5)],
)


def high_ground(team=0):
    """Eye points on a team's high ground."""
    pts = []
    for x0, x1, z0, z1 in HIGH[team]:
        nx, nz = max(1, round((x1 - x0) / 2.6)), max(1, round((z1 - z0) / 2.6))
        pts += [(x0 + (x1 - x0) * i / nx, L.UPPER + EYE, z0 + (z1 - z0) * k / nz) for i in range(nx + 1) for k in range(nz + 1)]
    return [p for p in pts if free(p)]


def streets(team=0, step=3.0):
    """Eye points over a team's half of the streets, and what both share."""
    pts = []
    for name in HALF[team] + SHARED:
        pts += _grid(L.STREETS[name][0], L.STREET + EYE, step)
    x0, x1, z0, z1 = L.COURT
    pts += _grid((x0, 0, z0, z1) if team == 0 else (0, x1, z0, z1), L.STREET + EYE, step)
    return [p for p in pts if free(p)]


def rooms(team=0):
    """Eye points inside a team's ground floors."""
    return [p for p in ((x, L.WALK + EYE, z) for x, z in ROOMS[team]) if free(p)]


def spawn_eyes(team=0):
    return [(x, y + EYE, z) for x, y, z in L.spawn_points(team)]


def yard_eyes(team=0, step=1.5):
    """Eye points over a team's whole spawn yard."""
    return [p for p in _grid(L.DEPOT if team == 0 else L.SCHOOL, L.STREET + EYE, step) if free(p)]


# --- The checks ------------------------------------------------------------------------
def check_yards_closed():
    """No clear eye-height line from anywhere in Blue's spawn yard to anywhere
    in Red's: the map's buildings and cover close every line between them."""
    blue, red = yard_eyes(0), yard_eyes(1)
    seen = [(p, q) for p in blue for q in red if clear(p, q)]
    if seen:
        raise SystemExit(f"{len(seen)} clear lines between the spawn yards, e.g. {seen[:3]}")
    return len(blue) * len(red)


def check_spawn_sightlines():
    """No spawn point may be seen, at eye height, from an enemy spawn or the
    enemy's high ground."""
    for team in (0, 1):
        watch = spawn_eyes(1 - team) + high_ground(1 - team)
        seen = [(p, q) for p in spawn_eyes(team) for q in watch if clear(p, q)]
        if seen:
            raise SystemExit(f"{len(seen)} lines onto {TEAMS[team]}'s spawns: {seen[:5]}")


def long_lines(limit=55.0):
    pts = sorted(set(streets(0, step=4.0) + streets(1, step=4.0)))
    out = []
    for i, p in enumerate(pts):
        for q in pts[i + 1:]:
            if math.dist(p, q) > limit and clear(p, q):
                out.append((p, q))
    return out


def check_long_sightlines(limit=55.0):
    """No clear line at eye height longer than `limit` metres across the
    ground: something must break every long line."""
    long = long_lines(limit)
    if long:
        raise SystemExit(f"{len(long)} clear lines longer than {limit:g} m, e.g. {long[:4]}")


def check_perch_duels(limit=50.0):
    """No clear line longer than `limit` metres between the two teams' high
    ground: perches fight at mid range, not across the whole map."""
    long = [(p, q) for p in high_ground(0) for q in high_ground(1) if math.dist(p, q) > limit and clear(p, q)]
    if long:
        raise SystemExit(f"{len(long)} clear lines over {limit:g} m between the teams' high ground, e.g. {long[:3]}")


def check_hardpoint_hops(minimum=16.0):
    """Each Hardpoint move, the last back to the first included, goes at least
    `minimum` metres across the map (height does not count)."""
    zones = L.HARDPOINTS
    for (name_a, _, ca, _sa), (name_b, _, cb, _sb) in zip(zones, zones[1:] + zones[:1]):
        hop = math.dist((ca[0], ca[2]), (cb[0], cb[2]))
        if hop < minimum:
            raise SystemExit(f"Hardpoint {name_a} -> {name_b} moves {hop:.1f} m")


def check_competitive(measured=None):
    """The league limits, over tools/saffron_competitive.py's numbers: five
    hills whose moves reward leaving early, a first hill both sides reach
    together, hills shared evenly, bomb sites the defenders reach first but
    not early enough to set up unopposed, Domination flags at equal walks,
    every raised floor reachable on foot, no head-glitch onto an objective,
    and Hardpoint spawns out of the hill's sight. Returns the numbers."""
    import saffron_competitive as C

    m = measured or C.measure()
    faults = []

    def need(ok, what):
        if not ok:
            faults.append(what)

    hills = m["hills"]
    need(len(hills) == 5, f"{len(hills)} hills, not five")
    need(abs(hills[0]["blue"] - hills[0]["red"]) <= 0.3, f"first hill {hills[0]['blue']:.1f} / {hills[0]['red']:.1f} s")
    for h in hills:
        need(h["floor"] >= 35.0, f"{h['hill']} has {h['floor']:.0f} m2 of floor")
        need(h["ways"] >= 3, f"{h['hill']} has {h['ways']} ways in")
        need(max(h["blue"], h["red"]) <= 9.0, f"{h['hill']} is {max(h['blue'], h['red']):.1f} s from a spawn")
    near = [abs(h["blue"] - h["red"]) > 0.5 and h["blue"] < h["red"] for h in hills[1:]]
    need(near.count(True) == near.count(False), "one side is nearer to more of the hills")
    for r in m["rotations"]:
        need(3.9 <= r["seconds"] <= 9.0, f"{r['from']} to {r['to']} is {r['seconds']:.1f} s")
    head = [s["attack"] - s["defend"] for s in m["sites"]]
    for s, lead in zip(m["sites"], head):
        need(2.5 <= lead <= 4.5, f"defenders reach site {s['site']} {lead:.1f} s ahead")
        need(s["floor"] >= 20.0 and s["ways"] >= 3, f"site {s['site']}: {s['floor']:.0f} m2, {s['ways']} ways in")
    need(abs(head[0] - head[1]) <= 1.0, f"the defenders' lead differs between sites: {head}")
    a, b, c = m["flags"]
    need(abs(b["blue"] - b["red"]) <= 0.3, "flag B is nearer to one side")
    need(abs(a["blue"] - c["red"]) <= 0.3 and abs(a["red"] - c["blue"]) <= 0.3, "flags A and C are not even")
    for p in m["perches"]:
        need(p["floor"] > 0 and p["ways"] > 0, f"no way on foot up to: {p['name']}")
    need(not m["head_glitches"], f"head-glitches onto objectives: {m['head_glitches']}")
    for s in m["hill_spawns"]:
        need(s["side"] == s["team"], f"{s['hill']}: team {s['team']} is given the {s['area']}, on the other side")
        need(not s["seen"], f"{s['hill']} looks into the {s['area']} spawn")
        need(3.4 <= s["seconds"][0] <= 8.5, f"{s['hill']}: the {s['area']} spawn is {s['seconds'][0]} s away")
    away = {s["area"] for s in m["hill_spawns"]}
    need(len(away) == len(C.areas()), f"only {sorted(away)} are ever used in Hardpoint")
    for s in m["flag_spawns"]:
        flipped = s["held"][0] == "R" and s["held"][2] == "B"
        need(s["blue"].startswith("east" if flipped else "west") and s["red"].startswith("west" if flipped else "east"),
             f"Domination, flags {s['held']}: Blue spawns {s['blue']}, Red {s['red']}")
    if faults:
        raise SystemExit("Saffron is not fit for ranked play:\n  " + "\n  ".join(faults))
    return m


def check_spawn_areas():
    """Each spawn area has room for a team, apart from the enemy's areas, and
    every point in it faces a way out: at least 6 m of open view, with nothing
    parked in it."""
    import saffron_competitive as C

    places = C.areas()
    for name, side, points in places:
        if len(points) < 6:
            raise SystemExit(f"the {name} spawn has {len(points)} points")
        close = min(math.dist(p, q) for i, p in enumerate(points) for q in points[i + 1:])
        if close < 1.4:
            raise SystemExit(f"two points of the {name} spawn are {close:.1f} m apart")
        apart = [o for o, s, q in places if s != side and math.dist(C._middle(points), C._middle(q)) < C.SEPARATION]
        if apart:
            raise SystemExit(f"the {name} spawn is too near the {apart}")
    for area, x, z, yaw in L.spawn_marks(0) + L.spawn_marks(1):
        dx, dz = -math.sin(yaw), -math.cos(yaw)
        for y in (0.5, 1.2):
            if not clear((x, L.STREET + y, z), (x + dx * 6.0, L.STREET + y, z + dz * 6.0)):
                raise SystemExit(f"the {area} spawn at ({x:g}, {z:g}) faces something within 6 m")


def check_start_spawns(team_size=4, apart=2.0, way=12.0, view=40.0):
    """A team starts in a line, not in a file: its first `team_size` points are
    at least `apart` metres from each other, none has a teammate in front of
    it (within `view` degrees of the way it faces), and each faces a way a
    player's width wide that is open for `way` metres."""
    for team in (0, 1):
        marks = L.spawn_marks(team)[:team_size]
        for i, (_, x, z, yaw) in enumerate(marks):
            dx, dz = -math.sin(yaw), -math.cos(yaw)
            for j, (_, ox, oz, _) in enumerate(marks):
                if i == j:
                    continue
                gap = math.dist((x, z), (ox, oz))
                if gap < apart:
                    raise SystemExit(f"{TEAMS[team]}'s start spawns {i} and {j} are {gap:.1f} m apart")
                if ((ox - x) * dx + (oz - z) * dz) / gap > math.cos(math.radians(view)):
                    raise SystemExit(f"{TEAMS[team]}'s start spawn {i} looks at the back of {j}")
            for side in (-0.4, 0.0, 0.4):
                px, pz = x - dz * side, z + dx * side
                for y in (0.5, 1.2):
                    if not clear((px, L.STREET + y, pz), (px + dx * way, L.STREET + y, pz + dz * way)):
                        raise SystemExit(f"{TEAMS[team]}'s start spawn {i} faces something within {way:g} m")


def _hidden(team, watch):
    return sum(all(not clear(p, q) for q in watch) for p in spawn_eyes(team))


def check_home_perches(minimum=10):
    """If the enemy takes a team's own high ground, at least `minimum` of its
    spawn points must still be out of their sight. Returns the fewer."""
    hidden = [_hidden(team, high_ground(team)) for team in (0, 1)]
    if min(hidden) < minimum:
        raise SystemExit(f"spawn points hidden from their own high ground: Blue {hidden[0]}, Red {hidden[1]}")
    return min(hidden)


def enemy_incursions(team):
    """Points in the middle of a team's half the enemy can reach once they
    push in: its high ground, its streets short of the spawn yard, and its
    rooms."""
    deep = [p for p in streets(team) if abs(p[0]) < 30.0]
    return high_ground(team) + deep + rooms(team)


def check_incursions(minimum=6):
    """At least `minimum` spawn points stay hidden even with the enemy pushed
    into the middle of a team's half: somewhere safe remains."""
    hidden = [_hidden(team, enemy_incursions(team)) for team in (0, 1)]
    if min(hidden) < minimum:
        raise SystemExit(f"spawn points hidden from an enemy inside the half: Blue {hidden[0]}, Red {hidden[1]}")
    return min(hidden)


def check_one_push_flips_one_area():
    """One enemy, wherever they stand in a team's half, denies it at most one
    of its three areas: wholly in their sight, or pushed into (the server's
    CONTEST_DISTANCE). So a push always leaves two places to come back at.
    Returns how many places deny one."""
    import saffron_competitive as C

    deny = 0
    for team in (0, 1):
        ours = [(name, points) for name, side, points in C.areas() if side == team]
        for eye in enemy_incursions(team) + streets(team) + rooms(team):
            feet = (eye[0], eye[1] - EYE, eye[2])
            lost = [name for name, points in ours
                    if any(math.dist(feet, p) < C.CONTEST_DISTANCE and abs(feet[1] - p[1]) < C.CONTEST_HEIGHT
                           for p in points)
                    or all(any(clear(eye, (p[0], p[1] + h, p[2])) for h in (1.0, 1.6)) for p in points)]
            if len(lost) > 1:
                raise SystemExit(f"an enemy at {feet} takes both {lost}")
            deny += len(lost)
    return deny


def check_doorways():
    """Every ground-floor doorway through an outside wall can be walked
    through: a floor in the doorway, joined on foot to both sides. Returns how
    many there are."""
    import saffron_competitive as C
    import saffron_facades as F

    grid = C.Grid()
    count = 0
    for b in F.BUILDINGS:
        for side, holes in b.open.items():
            axis, out = F.SIDES[side]
            for h in holes:
                if h.y0 > 0.3:
                    continue
                count += 1
                at = [b.face(side) + out * d for d in (0.6, -b.thick / 2, -b.thick - 0.6)]
                spots = [grid.node(*((h.mid, L.STREET, t) if axis == "x" else (t, L.STREET, h.mid)), 0.6) for t in at]
                if None in spots:
                    raise SystemExit(f"no floor in the {b.key}'s {side} doorway at {h.mid:g}")
                if grid.walk([spots[0]])[spots[2]] > 3.0:
                    raise SystemExit(f"the {b.key}'s {side} doorway at {h.mid:g} is blocked")
    return count


CITY = REPO / "godot/assets/maps/saffron/city.gltf"


def check_lightmap_uvs():
    """Every mesh the lightmap lights has its own second UV set in city.gltf
    and a size in city.lightmap.json, and the importer is told to keep both.
    Returns how many there are."""
    gltf = json.loads(CITY.read_text())
    sizes = json.loads(CITY.with_name("city.lightmap.json").read_text())
    lit = 0
    for node in gltf["nodes"]:
        name = node["name"]
        if "mesh" not in node or name.startswith("far") or name.endswith(("_detail", "_shadow")):
            continue
        lit += 1
        if name not in sizes:
            raise SystemExit(f"{name} has no lightmap size")
        for primitive in gltf["meshes"][node["mesh"]]["primitives"]:
            if "TEXCOORD_1" not in primitive["attributes"]:
                raise SystemExit(f"{name} has no lightmap UVs")
    if "meshes/light_baking=1\n" not in CITY.with_name("city.gltf.import").read_text():
        raise SystemExit("city.gltf's importer would unwrap it again: set meshes/light_baking=1")
    return lit


def probe_points(step=2.6, apart=1.2):
    """Where the scene puts light probes: over every street, room, gallery, and
    upper floor, at the height of a soldier's knees and head. Moving things
    (soldiers, the gun in your hands, small loose detail) take their light from
    the nearest probes, and Godot's own grid has almost none indoors."""
    floors = [(r, L.STREET) for r, *_ in L.STREETS.values()] + [(L.COURT, L.STREET)]
    for _name, (x, y, z), (w, h, d), *_ in L.REVERB_ROOMS:
        if _name != "Courtyard":
            floors.append(((x - w / 2, x + w / 2, z - d / 2, z + d / 2), L.WALK if y < L.UPPER else L.UPPER))
    floors += [((x0, x1, z0, z1), L.UPPER) for team in HIGH for x0, x1, z0, z1 in team]
    pts, taken = [], {}
    for (x0, x1, z0, z1), y in floors:
        xs, zs = _spread(x0 + 0.6, x1 - 0.6, step), _spread(z0 + 0.6, z1 - 0.6, step)
        for x in xs:
            for z in zs:
                near = taken.setdefault(y > 2, [])
                if any(math.hypot(x - a, z - c) < apart for a, c in near):
                    continue
                stands = [p for p in ((x, y + 0.5, z), (x, y + 1.75, z)) if _roomy(p)]
                if stands:
                    near.append((x, z))
                    pts += [tuple(round(v, 3) for v in p) for p in stands]
    return pts


def _spread(a, b, step):
    n = max(1, round((b - a) / step))
    return [a + (b - a) * i / n for i in range(n + 1)]


def _roomy(p, r=0.22):
    """Free, with nothing within `r`: a probe inside a wall is black."""
    x, y, z = p
    return all(clear((x + a, y, z + c), (x - a + 1e-3, y, z - c + 1e-3)) for a, c in ((r, 0), (0, r), (r, r), (r, -r)))


def _same(value):
    """`value` with its floats rounded, so the last bit of a sine, which differs
    between macOS and Linux, does not change a hash."""
    if isinstance(value, float):
        return round(value, 5) + 0.0
    if isinstance(value, dict):
        return {k: _same(v) for k, v in value.items()}
    if isinstance(value, (str, int, bool, type(None))):
        return value
    return [_same(v) for v in value]


def layout_hash() -> str:
    """A hash of everything the scene takes from the layout but the meshes."""
    data = [L.COLLIDERS, L.MOVE_CLIPS, L.spawn_marks(0), L.spawn_marks(1), L.FLAGS, L.BOT_LANES, L.HARDPOINTS, L.TARGETS, L.REVERB_ROOMS,
            L.EFFECTS, L.CHARGE_SITES, L.CHARGE_CRATE, L.DOM_FLAGS, L.PROPS, L.DECALS, L.LIGHTS]
    blob = json.dumps(_same(data), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


MESH_HASH = REPO / "godot/assets/maps/saffron/city.hash"
BAKE_HASH = REPO / "godot/scenes/saffron.bake.hash"


SOURCES = ("saffron_models.py", "saffron_arch.py", "saffron_houses.py", "saffron_souk.py", "saffron_vehicles.py", "saffron_street.py",
           "saffron_plants.py", "saffron_far.py", "saffron_kit.py", "saffron_looks.py", "saffron_atlas.json", "saffron_unwrap.py",
           "slamcity_models.py", "world_looks.py", "build_saffron_city.py", "build_slamcity_city.py")


def mesh_hash() -> str:
    """A hash of everything city.gltf is built from: the layout's parts and
    placed models, and the model, look, and builder sources."""
    tools = Path(__file__).resolve().parent
    data = json.dumps(_same([L.PARTS, L.PLACED]), sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(data.encode())
    for name in SOURCES:
        if (tools / name).exists():
            digest.update((tools / name).read_bytes())
    return digest.hexdigest()[:16]


CHECKS = ("check_yards_closed", "check_spawn_sightlines", "check_long_sightlines", "check_perch_duels",
          "check_hardpoint_hops", "check_spawn_areas", "check_start_spawns", "check_one_push_flips_one_area",
          "check_competitive", "check_home_perches", "check_incursions")


def run_all():
    """Run every check; returns (spawns hidden from their own high ground,
    spawns hidden from an enemy inside the half), the fewer of the two sides."""
    L.build()
    results = {name: globals()[name]() for name in CHECKS}
    return results["check_home_perches"], results["check_incursions"]


if __name__ == "__main__":
    L.build()
    for name in CHECKS:
        try:
            result = globals()[name]()
            print(name, "ok" if name == "check_competitive" else result)
        except SystemExit as e:
            print(name, "FAILED:", e)
