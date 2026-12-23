# Spawns

The dedicated server picks every spawn, for players and bots alike
(`tdm::start_spawn` in `rust/sim/src/tdm.rs`, `spawn_area::Director`;
`NetServer::respawn` and `safest_spawn` in `rust/game/src/net/server.rs`).
It is a Call of Duty inspired system, not a reproduction of Black Ops 2's
spawn algorithm, which Treyarch never published.

## Start spawns

At the start of a match, a Search and Destroy round, and a half, everyone
comes back at their side's start points in join order, spread over the
points marked for their team (`start_spawn`). The start also clears
grenades, smokes, Scavenger packs, and the record of recent deaths.

A team's first four points are a line abreast, at least 2 m apart, so nobody
starts looking at a teammate's back. Each faces a way out a player's width
wide and open for at least 12 m (`check_start_spawns` in
`tools/breakwater_checks.py`). No source gives Call of Duty's spacing; its
Search and Destroy teams start side by side facing out, and the numbers are
this project's.

## Respawns

In Hardpoint and Domination a team respawns in one **area** of the map at a
time (`spawn_area::Director` in `rust/sim/src/spawn_area.rs`). Breakwater has
three on each side: the forecourt or gate, the quay corner, and the end of
Harbour Street.
What a player has to know:

1. **Your spawn follows the objective.** When a hill goes live, both teams get
   the area nearest it on their own side, at the same moment. In Domination
   you spawn behind the flags you own, so when the teams trade home flags
   their spawns trade too.
2. **It stays put otherwise.** Deaths, teammates, and fights elsewhere never
   move it.
3. **Pushing in flips it.** An enemy within 10 m of the area's points, on the
   same floor, or one who can see all of them, sends the team to its next
   nearest area. It does not flip back when the enemy leaves.
4. **Rotating early can take it.** Two players waiting in an area beside the
   next hill when it goes live, with no enemy there, take it for their team
   and send the other team to the far side.

The areas the two teams hold are always at least 40 m apart. Inside the area
nobody spawns where an enemy has a line to the chest or the head (a ray from
each enemy's eyes to 1.0 and 1.6 m over the point) or on top of someone; of
the points left, the best score in the table below wins. The sightline test
checks geometry, not which way an enemy faces, and safety is judged at the
respawn tick: an enemy can still walk into view afterwards.

| Factor | Score |
| --- | --- |
| Each enemy within 25 m | minus (25 − distance) |
| Each death within 8 m in the last 5 s | −25 |
| Each teammate within 25 m | +4 |
| Seeded noise, to spread players out | 0 to +2 |

**Call of Duty.** Its spawns favour the ground near a team's own players and
objective, away from enemies, and flip when a team pushes into them; teams
send a player ahead to the next hill to hold its spawn
([how spawns work](https://mitchcactus.co/blog/call-of-duty/bo7-how-spawns-work/),
[PlayStation's Hardpoint guide](https://compete.playstation.com/en-us/article/how-to-play-and-win-hardpoint-call-of-duty-black-ops-cold-war-guide-tips-and-tricks)),
and Modern Warfare III added
[Hardpoint spawn points to manage flips](https://www.callofduty.com/patchnotes/2024/02/call-of-duty-modern-warfare-iii-season-2-patch-notes).
Those games weigh many influences and never say which one won, so players argue
about flips. Here the same causes act one at a time, by rules short enough
to learn. Until 2026-12-21 every point was at a gate and side preference
decided: 2,285 Hardpoint spawns in nine bot matches never changed place.

### Any point

When no area has a safe point, on a map without areas, and before a match,
the server scores every point on the map instead (`tdm::choose_spawn`).
Safety comes first, in tiers:

1. Unoccupied points with no enemy within 8 m and no enemy sightline.
2. Unoccupied points an enemy can see, but with no enemy within 8 m.
3. Unoccupied points with an enemy within 8 m.
4. Occupied points (a living player within 1.5 m), as a last resort.

Within a tier the table above decides, with −60 for each enemy who has a
sightline, +10 for the team's own side, and −30 for the enemy's (+4 and −8 in
Domination, where each flag a team owns also counts as three teammates and
each enemy flag as one enemy). In Hardpoint the live zone counts as two
enemies at its centre. There is always a least bad point.

In Search and Destroy nobody respawns mid-round. At Domination's halftime and
after every Search and Destroy round, the teams take each other's side.

## Maps

A map lists its points as children of a `SpawnPoints` node, each facing the
way players should, with `team` metadata 0 or 1 for a side's start point
(none or -1 for a neutral point either team may use) and `area` metadata, the
name of its area. A map needs two named areas a side for the rules above.
Starts use the team's own points in order, so the main area comes first.

| Map | Points |
| --- | --- |
| Breakwater | 44: 22 on each side in three areas of 7 or 8 (`SPAWN_AREAS` in the layout), each facing an open way out |
| Saffron | 44: 22 on each side in three areas of 7 or 8 (`SPAWN_AREAS` in the layout), each facing an open way out |
| Testing Area | None: six per team in two rows 14 m apart through the player start (`fallback_spawns`) |

## Tests

- `rust/sim/src/spawn_area.rs`: the four rules, the 40 m apart, the swapped
  half, and the fallback.
- `rust/sim/src/tdm.rs`: safety tiers, side flips, start spreading, and maps
  where every point is dangerous.
- `godot/tests/spawn_areas_test.gd`: a bot match on the server: nobody comes
  back in sight of an enemy or within 8 m of one, the areas follow the hill and
  hold in between, and Domination's flip with the home flags.
- `godot/tests/map_routes_test.gd`: a player walks out of every point.
- `tools/test_breakwater_layout.py`: no hill sees a spawn area it uses, each is
  3.4 to 8.5 s from its hill, every area is used, every point faces at least
  6 m of open way, a team starts in a line, one enemy denies at most one area, and the spawns are out of
  sight of the enemy's own spawns and high ground.
