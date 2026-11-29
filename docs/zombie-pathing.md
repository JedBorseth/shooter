# Zombie pathing

Zombies and hounds walk a navigation mesh, as Black Ops' do. This replaces
the old project decision that zombies had no pathfinding (they walked
straight at the nearest player and slid along walls, with gate waypoints
for side yards). The owner reversed it in November 2026 when Zombies came
back on Warehouse. The old straight chase stays as the fallback when a map
has no mesh.

The rules are engine-free in `rust/sim/src/nav/`. The server bakes the mesh
and draws it in `rust/game/src/net/zombie_nav.rs`.

## What Black Ops does

From Black Ops III's scripts in the community's t7-source dump
(`scripts/zm/zm_behavior.gsc`, `_zm_spawner.gsc`, `_zm_blockers.gsc`,
`_zm_ai_dogs.gsc`, `_zm_utility.gsc`). Black Ops units are inches.

| Behaviour | Black Ops III | Here |
| --- | --- | --- |
| Entering the map | A zombie spawns outside and walks to its window's exterior goal (`zombie_goto_entrance`, goal radius 128), takes a free attack spot at the window (`get_attack_spot`), tears boards, climbs in (`barricade_enter`), then hunts | A window is a one-way link from outside to in, shut while any board is up. An outside zombie paths to its window's attack spot |
| Attack spots | Up to three a window: the middle, then pairs either side (`blocker_attack_spots`) | `follow::attack_spots` |
| Whom it hunts | The nearest valid player, by straight-line distance (`get_closest_valid_player`, `arraygetclosest`) | Same (the chase's target choice is unchanged) |
| Re-path cadence | Every 500 to 1000 ms, a fresh random wait each time (`zombieUpdateGoal`: `nextgoalupdate = gettime() + randomintrange(500, 1000)`) | `follow::ZOMBIE`, `repath_min` and `repath_max` |
| Close in | Within 240 units (6.1 m, `zigzag_activation_distance`) it re-paths every think | Straight at the player when the mesh between is clear; otherwise a search at most every 50 ms (Black Ops' 20 Hz frame) while the player keeps moving |
| End of a path | Re-path within 72 units (1.83 m) of the path's goal | `near_goal` |
| Spreading out | Farther than 240 units, it zigzags (`do_randomized_zigzag_path`): the point 240 to 480 units (6.1 to 12.2 m) along the path, then a random mesh point up to 96 units (2.4 m) round it, skipping points others claimed (`positionquery_filter_inclaimedlocation`) | `Follower::plan`; claims are other zombies' zigzag points, 1 m apart. Zombies never zigzag past a window or debris link. The bodies also push each other apart (`follow::separation`; Black Ops' `pushactors`) |
| Hounds | Re-pick their enemy every 0.2 s and run the mesh to it, with no zigzag (`_zm_ai_dogs.gsc`) | `follow::HOUND` |
| Debris | Shut debris blocks the mesh; bought, the zone joins | A two-way link across each pile, shut until bought |

Two things are ours, not Black Ops': a stuck walker re-paths at once from
where it stands, with no zigzag, after a second of making under a quarter
of its speed (`stuck_seconds`). And a walker also re-paths once the player
has moved 2 m (1 m for hounds), or a quarter of the way to it if that is
more, without waiting for the cadence.

## The mesh

The server bakes it when the map loads, with Godot's `NavigationServer3D`
and the bots' settings (`net/bots.rs`): a 0.375 m agent (zombies are
0.3 m), 0.125 m by 0.1 m voxels, 1.8 m tall, 0.4 m climb, and 40° slopes.
It counts static colliders on the world layer and the player-blocker layer.
So a window's player blocker cuts the mesh there. The debris is baked shut
(on the world layer until bought), so every zone behind debris is its own
piece. Warehouse bakes in about 0.3 s, into 2,350 triangles.

`NavMesh::build` turns the bake's polygons into the sim's mesh. It welds
the vertices the bake duplicates (each polygon gets its own copy of a
shared edge), winds every polygon one way, and joins polygons across
shared edges. It then files them in a 2 m grid for point lookups.
`nav::links` adds the window links (from the side the window's spawn is
on, 0.8 m out, to the window's far side) and the debris links (across the
pile's thin side). `Gates` says which are open.

## Searching and following

- **A\*** (`search::Searcher`) runs over polygons and open links. It enters
  each edge where the straight line toward the goal crosses it, so the
  corridor stays taut across small triangles. Ties break on polygon index,
  and the scratch space is reused between searches, so the same inputs give
  the same path. A search stops after 4,096 expansions. If the goal is out
  of reach (a shut door, a boarded window, a player off the mesh), the
  route ends at the nearest reachable point and is marked partial.
- **String pulling** uses the simple stupid funnel algorithm, run in pieces
  between links. Then a pass drops any corner with a clear straight line
  past it.
- **Following** (`follow::Follower`): a walker keeps its corners and cuts
  to the next one only once it is in sight across the mesh. So it never
  leaves the mesh rounding a corner.

The horde gets 4 searches and 6,000 polygon expansions a tick
(`follow::Budget`). A walker that wants a new path on a tick with none
left keeps walking its old one. On Warehouse's mesh, 24 zombies and 8
hounds chasing four moving players use about 19 expansions a tick on
average, 384 at worst. That is about 25 µs a tick in the test build
(`rust/sim/tests/nav_warehouse.rs`), out of 8.3 ms.

## Seeing it

`ZombieNavDebug` (a tool node in the extension) draws the mesh's edges
(the border bright), the links (green open, red shut, with arrowheads at
the landing), and paths. In the editor, add one to the open map and run
the following through the MCP bridge's `godot_execute_gdscript`
([editor-mcp.md](editor-mcp.md)), then look with `godot_render_view`:

```gdscript
var map := EditorInterface.get_edited_scene_root()
var debug := ClassDB.instantiate("ZombieNavDebug")
map.add_child(debug)
debug.bake_map(map)
debug.preview_paths(starts, target)  # zombies walked from each start
```

`save_soup(map, path)` writes the bake as the text fixture the sim tests
read (`rust/sim/tests/data/warehouse.navsoup`). Re-bake it when Warehouse's
collision changes.
