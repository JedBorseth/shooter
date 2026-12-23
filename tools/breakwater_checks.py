"""Checks on Breakwater's layout (tools/breakwater_layout.py), run when the
scene is written (tools/build_breakwater.py) and in CI
(tools/test_breakwater_layout.py):

- no line runs clear at eye height from one team's spawn yard into the other's;
- a team's four start spawns are a line abreast, each with an open way ahead;
- no spawn point is in sight of the enemy's spawns, high ground, or
  the high ground in the middle;
- nothing at eye height on the ground runs clear for more than 55 m, nor for
  more than 50 m between the two teams' high ground;
- every Hardpoint move goes at least 16 m to a zone that does not overlap the
  last one seen from above;
- if the enemy gets onto our high ground, or into our half's roads and rooms,
  some spawn points are still out of their sight, so the server always has
  somewhere safe to put us.

The sight tests reuse Slamcity's (tools/slamcity_checks.py), pointed at this
map's sight volumes. Every check raises SystemExit with what failed. No
dependencies.
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import breakwater_layout as L
from harbour import sound
import slamcity_checks as S

EYE = L.EYE
REPO = Path(__file__).resolve().parent.parent


# Slamcity's sight helpers read the layout module they were given; these read ours.
def clear(p, q) -> bool:
    S.L = L
    return S.clear(p, q)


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
YARDS = ((-41.0, -33.0, -5.0, 11.0), (34.0, 41.0, -11.0, 5.0))  # each team's spawn yard

# Raised floors: (floor height, xs, zs). The first two entries are each team's
# own, the last is the middle's, which either side takes.
HIGH = (
    [(L.UPPER, (-31.5, -28.5, -25.5, -22.5, -19.0, -16.5), (-0.8, 2.0, 5.0, 8.0, 11.0, 14.0, 17.5))],
    [(L.GALLERY, (16.5, 20.0, 24.0, 28.0, 31.0), (4.2,)), (L.PLATFORM, (21.5, 25.0, 28.5), (-25.2,))],
    [(L.UPPER, (-8.8, -5.5, -2.0, 1.0, 4.0, 7.0, 8.8), (-26.0, -24.0, -20.0, -17.0, -16.0)),
     (L.TRAWLER, (-2.0, 0.0, 1.5), (-10.0, -7.0, -4.0, 1.0))],
)


def _high(which):
    pts = [(x, y + EYE, z) for y, xs, zs in HIGH[which] for x in xs for z in zs]
    return [p for p in pts if free(p)]


def high_ground(team=0):
    """Eye points on a team's own high ground: Blue's net loft, or Red's
    gallery in the boat shed and its loading platform."""
    return _high(team)


def middle_ground():
    """Eye points on the high ground in the middle: the harbour office's upper
    floor and the trawler's deck."""
    return _high(2)


def streets(team=0, step=3.0):
    """Eye points over a team's half of the open ground."""
    pts = []
    for (x0, x1, z0, z1), _look in L.GROUND.values():
        x0, x1 = (x0, min(x1, 0.0)) if team == 0 else (max(x0, 0.0), x1)
        if x1 - x0 > 1.5:
            pts += _grid((x0, x1, z0, z1), L.STREET + EYE, step)
    return [p for p in pts if free(p)]


ROOMS = (
    ((-31.0, -20.0), (-25.0, -11.0), (-18.0, -22.0), (-18.0, -12.0), (-30.0, 3.0), (-19.0, 2.0), (-28.0, 16.5),
     (-18.0, 12.0), (-6.0, -20.0), (-5.5, 13.0), (-5.0, 21.0)),
    ((18.0, -14.0), (25.0, -19.0), (30.0, -7.0), (17.5, 11.0), (31.5, 16.0), (22.0, 15.5), (6.0, -18.0),
     (4.0, 13.0), (6.0, 21.5)),
)


def rooms(team=0):
    """Eye points inside a team's half's ground floors."""
    return [p for p in ((x, L.WALK + EYE, z) for x, z in ROOMS[team]) if free(p)]


def spawn_eyes(team=0):
    return [(x, y + EYE, z) for x, y, z in L.spawn_points(team)]


def yard_eyes(team=0, step=1.5):
    """Eye points over a team's whole spawn yard."""
    return [p for p in _grid(YARDS[team], L.STREET + EYE, step) if free(p)]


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
    """No spawn point may be seen, at eye height, from the enemy's spawns, the
    enemy's high ground, or the high ground in the middle."""
    for team in (0, 1):
        watch = spawn_eyes(1 - team) + high_ground(1 - team) + middle_ground()
        seen = [(p, q) for p in spawn_eyes(team) for q in watch if clear(p, q)]
        if seen:
            raise SystemExit(f"team {team}'s spawns in sight of the enemy: {len(seen)}, e.g. {seen[:5]}")


def long_lines(limit=55.0):
    pts = streets(0, step=4.0) + streets(1, step=4.0)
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
    """The league limits, over tools/breakwater_competitive.py's numbers: five
    hills whose moves reward leaving early, a first hill both sides reach
    together, hills shared evenly, bomb sites the defenders reach first but
    not early enough to set up unopposed, Domination flags at equal walks,
    every raised floor reachable on foot, no head-glitch onto an objective,
    and Hardpoint spawns out of the hill's sight. Returns the numbers."""
    import breakwater_competitive as C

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
    need(abs(a["blue"] - c["red"]) <= 0.4 and abs(a["red"] - c["blue"]) <= 0.4, "flags A and C are not even")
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
        raise SystemExit("Breakwater is not fit for ranked play:\n  " + "\n  ".join(faults))
    return m


def check_spawn_areas():
    """Each spawn area has room for a team, apart from the enemy's areas, and
    every point in it faces a way out: at least 6 m of open view, with nothing
    parked in it."""
    import breakwater_competitive as C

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
                    raise SystemExit(f"team {team}'s start spawns {i} and {j} are {gap:.1f} m apart")
                if ((ox - x) * dx + (oz - z) * dz) / gap > math.cos(math.radians(view)):
                    raise SystemExit(f"team {team}'s start spawn {i} looks at the back of {j}")
            if not open_way(x, z, dx, dz, way):
                raise SystemExit(f"team {team}'s start spawn {i} faces something within {way:g} m")


def open_way(x, z, dx, dz, way):
    """Whether a player's width is clear for `way` metres from (x, z)."""
    for side in (-0.4, 0.0, 0.4):
        px, pz = x - dz * side, z + dx * side
        for y in (0.5, 1.2):
            if not clear((px, L.STREET + y, pz), (px + dx * way, L.STREET + y, pz + dz * way)):
                return False
    return True


def _hidden(team, watch, minimum, whom):
    hidden = [p for p in spawn_eyes(team) if all(not clear(p, q) for q in watch)]
    if len(hidden) < minimum:
        raise SystemExit(f"only {len(hidden)} of team {team}'s spawn points hide from {whom}")
    return len(hidden)


def check_home_perches(minimum=10):
    """If the enemy takes a team's own high ground, at least `minimum` of its
    spawn points must still be out of their sight. Returns the fewer."""
    return min(_hidden(t, high_ground(t), minimum, "their own high ground") for t in (0, 1))


def enemy_incursions(team=0):
    """Points in the middle of a team's half the enemy can reach once they push
    in: its high ground, its ground in from the edge, and its rooms."""
    return high_ground(team) + [p for p in streets(team) if abs(p[0]) < 30.0] + rooms(team)


def check_incursions(minimum=6):
    """At least `minimum` spawn points of each team stay hidden even with the
    enemy pushed into the middle of its half: somewhere safe remains."""
    return min(_hidden(t, enemy_incursions(t), minimum, "an enemy inside their half") for t in (0, 1))


def check_one_push_flips_one_area():
    """One enemy, wherever they stand in a team's half, denies it at most one of
    its three areas: wholly in their sight, or pushed into (the server's
    CONTEST_DISTANCE). So a push always leaves two places to come back at.
    Returns how many places deny one."""
    import breakwater_competitive as C

    deny = 0
    for team in (0, 1):
        ours = [(name, points) for name, side, points in C.areas() if side == team]
        for eye in enemy_incursions(team) + streets(team):
            feet = (eye[0], eye[1] - EYE, eye[2])
            lost = [name for name, points in ours
                    if any(math.dist(feet, p) < C.CONTEST_DISTANCE and abs(feet[1] - p[1]) < C.CONTEST_HEIGHT
                           for p in points)
                    or all(any(clear(eye, (p[0], p[1] + h, p[2])) for h in (1.0, 1.6)) for p in points)]
            if len(lost) > 1:
                raise SystemExit(f"an enemy at {feet} takes both {lost}")
            deny += len(lost)
    return deny


def layout_hash() -> str:
    """A hash of everything the scene takes from the layout but the meshes."""
    data = [L.COLLIDERS, L.spawn_marks(0), L.spawn_marks(1), L.FLAGS, L.BOT_LANES, L.HARDPOINTS, L.TARGETS, L.EFFECTS,
            L.CHARGE_SITES, L.CHARGE_CRATE, L.DOM_FLAGS, L.PROPS, L.DECALS, L.LIGHTS,
            sound.BED, sound.BED_DB, sound.INDOOR_DB, sound.RAIN, sound.RAIN_DB, sound.RAIN_METAL_DB, sound.RAIN_ROOF_DB,
            sound.METAL_ROOFS, sound.AMBIENT]
    blob = json.dumps(data, sort_keys=True, default=list, separators=(",", ":"))
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


MESH_HASH = REPO / "godot/assets/maps/breakwater/city.hash"
BAKE_HASH = REPO / "godot/scenes/breakwater.bake.hash"


def mesh_hash() -> str:
    """A hash of everything city.gltf is built from: the layout's parts and
    placed models, and the model, look, builder, and wear-bake sources."""
    tools = Path(__file__).resolve().parent
    data = json.dumps([L.PARTS, L.PLACED], sort_keys=True, default=list, separators=(",", ":"))
    digest = hashlib.sha256(data.encode())
    for name in ("breakwater_models.py", "slamcity_models.py",
                 "world_looks.py", "build_breakwater_city.py",
                 "build_slamcity_city.py", "world_wear.py", "harbour_looks.py", "harbour_boats.py", "harbour/tints.py"):
        digest.update((tools / name).read_bytes())
    return digest.hexdigest()[:16]


def run_all():
    """Run every check; returns (spawns hidden from our own high ground,
    spawns hidden from an enemy inside our half)."""
    L.build()
    check_yards_closed()
    check_spawn_sightlines()
    check_long_sightlines()
    check_perch_duels()
    check_hardpoint_hops()
    check_spawn_areas()
    check_start_spawns()
    check_one_push_flips_one_area()
    check_competitive()
    return check_home_perches(), check_incursions()


if __name__ == "__main__":
    L.build()
    for name in ("check_yards_closed", "check_spawn_sightlines", "check_long_sightlines",
                 "check_perch_duels", "check_hardpoint_hops", "check_home_perches", "check_incursions"):
        try:
            print(name, globals()[name]())
        except SystemExit as e:
            print(name, "FAILED:", e)
