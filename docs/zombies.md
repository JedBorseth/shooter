# Zombies

Co-op survival for one to four players against rounds of zombies, after
Black Ops' Zombies. Zombies climb in through boarded windows. Players spend
points on wall weapons, debris, drinks, the mystery crate, the forge, and an
electric fence. Every few rounds, a pack of hounds comes instead of zombies.

Everything runs on the dedicated server, as every mode does. The rules are
engine-free in `rust/sim/src/zombies.rs` and `rust/sim/src/zombies/`. The
server runs them in `rust/game/src/net/horde.rs` (the rounds, zombie bodies,
windows, doors, power-ups, the fence) and `rust/game/src/net/machines.rs`
(the power, drink machines, mystery crate, forge). The players' side (points,
purchases, last stand, revives) is in `rust/game/src/net/server.rs`. Clients
only draw what the server sends. The map's `ZombieDirector`
(`rust/game/src/zombie_director.rs`) mirrors the server's game for the HUD
and acts as the wallet the prompts check.

Most numbers come from Black Ops III's decompiled scripts (`scripts/zm/*.gsc`
in the community's t7-source dump). Each constant names the script variable it
follows. We copy the mechanics, never the property: the machines, drinks,
crate, forge, and hounds have our own names, models (built in Blender), colours,
and icons. There are no Call of Duty names, logos, or jingles in play.

## Starting a game

The title screen's **Zombies** page uses the game's own menu styling and
Warehouse art. **Solo** starts a local dedicated server on loopback port
27035 and skips ready-up. Round 1 waits for the first survivor to join, so
loading Warehouse cannot make the host a late joiner. The pause menu pauses
that server. [Black Ops 6 round-based Zombies](https://www.callofduty.com/guides/blackops6/zombies/call-of-duty-guides-black-ops-6-round-based-zombies-liberty-falls)
starts solo players in the opening area with the early rounds still to play.
**Host Co-op** starts a shared dedicated server on UDP 27027. Friends use
**Join Server** and enter the host's address with port 27027. The client asks
the server on UDP 27028 which map to load. Co-op waits for everyone to
ready up and keeps running when the host opens the pause menu.

A dedicated server accepts `--mode zombies --map warehouse` (see
[server.md](server.md)). It ignores bot counts and custom rules. Up to four
players can join. If a game is under way, a late joiner enters at the next
round. Zombies keeps its score separate from multiplayer progression.

When every player is down or dead, the game ends. The game-over screen shows
the rounds survived, kills, headshots, and points. After the 15 s results, a
new game counts down and starts by itself. **MAIN MENU** leaves.

## Warehouse

Warehouse is laid out as a Black Ops round-based map: a start room with
cheap guns, windows on every side to hold, and doors at rising prices that
open the rest of the plant zone by zone, with the power deep in the map and
the forge furthest away. `tools/warehouse_zombies_layout.py` writes the
whole layout into `scenes/warehouse.tscn` from a plan at its top (run it
again after changing the plan, then re-bake the lightmap);
`godot/tests/zombies_layout_test.gd` checks it on the map's real collision.

![Warehouse's Zombies plan](media/warehouse-zombies-plan.png)

![Warehouse at night: the start room, a window, drinks, the crate, the power switch](media/warehouse-zombies-views.jpg)

| Zone | Opened by | What is there |
| --- | --- | --- |
| **Shift Office** (start), the north-east block with the two-storey office and the catwalk | (open) | 4 windows onto the substation pad, Second Wind, the M870 and DM-7 (500 each), the crate's first spot |
| **Production**, the north hall's machine lines | Office side shutter, **750** | 2 windows from the Field (receiving and the west personnel door), Quickload, the PDW-9 (1000) |
| **Stock Hall**, the south hall's racking, the mezzanine, and the roof breach | Dispatch shutter from the office, **1000**; or the line gate from Production, **1000** | 3 windows from the docks (the personnel door and both trailers), Bulwark, the AK-47 (1200), a crate spot, the electric fence at the top of the dock ramp |
| **Docks**, the truck apron 1.25 m below the hall | Ramp debris, **1250** | Hair Trigger, the SG-12 (1500), a crate spot, **the forge** at the far west end |
| **The Field**, the overgrown lot north and west of the hall | North gate debris or the truck breach debris, **1500** each | **The power switch** by the substation fence, Long Stride, the KR-12 (1200) on the hall's wall, a crate spot |

The zones are walled off with pallet walls: stretch-wrapped stacks and
pallet racks from the Warehouse prop set, solid to bullets and grenades, with
a clip along each line that stops players and zombies but lets shots through
the gaps. Doors are debris piles or roll-up shutters
(`scripts/zombies_door.gd`, `kind` and `width`). The line gate between
Production and the Stock Hall names both zones (`zone = "production,hall"`),
so whichever side buys it, both zones' spawns join the rotation, as a Black
Ops door activates the zones on either side of it.

Each zone has its own zombie spawns (windows, or open ground in the yards and
on the apron) and its own hound spots. A hound spot only strikes once its
zone is open, so a hound never lands behind a closed door.

The flow follows Black Ops' round-based maps (Kino der Toten's lobby and its
two doors, the power deep in the map, Pack-a-Punch last); see
[Treyarch's Terminus guide](https://www.callofduty.com/guides/blackops6/zombies/call-of-duty-guides-black-ops-6-round-based-zombies-terminus).

The map marks its parts as named nodes the server finds:

- `SpawnPoints`: the four players' starts, in the start room.
- `Spawns`: zombie spawn points, with optional `zone`, `via`, and `barrier`
  metadata.
- `Barriers` and `WindowBlockers`: the windows (`scripts/zombies_barrier.gd`)
  and the walls that keep players in.
- `Doors`: the debris and shutters (`scripts/zombies_door.gd`, with `price`,
  `zone`, `kind`, and `width`). The price hangs over the opening on both
  faces, one one-sided label each way, so it never reads mirrored from the
  far side.
- `WallWeapons`: the racks.
- `PowerSwitch`, `DrinkMachines`, `MysteryCrates`, `Forge`, `Traps`, and
  `HoundSpawns` (with optional `zone` metadata).
- `ZombiesLayout`: the dividers, the night's live lights, and the decals.

The machines' scenes are in `scenes/zombies/`.

### Night and apocalyptic fire

Zombies plays Warehouse as a burned, firelit, abandoned wasteland at night,
after Treyarch's Black Ops I–III Zombies atmosphere (Nacht der Untoten,
Kino der Toten, and TranZit's smoky firelit dark) finished with photoreal wear
(`materials/warehouse/warehouse_environment.tres`, `shaders/night_sky.gdshader`,
`tools/warehouse_apocalypse_layout.py`, `scripts/warehouse_fire.gd`,
`scripts/warehouse_apocalypse.gd`):

- **Sky and air.** A dark smoke-choked night sky lit from below by uneven
  orange-red horizon fire sectors behind a burning town (sheds, silos and
  stacks of the industrial estate round the plant, houses, the town's blocks,
  spire and water tower, the city's towers on its ridge; whole buildings
  alight with leaning smoke columns lit from below, most of them under the
  sky's hottest glow; the estate's sheds have sawtooth and pitched roofs,
  roof plant and vent stacks, and a third of them are gutted to their bare
  roof frames against the glow; `tools/horizon_burning_town.py`), sparse stars
  peeking through ash clouds, a smoke deck whose underside the burning
  districts light far up the dome, smoke columns climbing from them into it
  (dark against the glow, lit orange at their feet), smoke drifting across
  the town in front of its fires, the fires themselves mostly as a soft glow
  thrown up into that smoke (the strip render's flames are smooth low-poly
  blobs, so the sky drops them from the town layer and draws the glow from
  blurred mips looked up through fixed streak noise, which breaks each into
  flaring tongues instead of a hard orange cut-out; fixed noise, since TIME
  in a sky shader would redraw its radiance every frame),
  a moon veiled by smoke into a wide pale patch of sky, camera-local
  falling ash and glowing cinders (the ash is lit, so it shows where a fire
  or the moon lights it, and fades out within a couple of metres of the lens
  so no flake fills the frame), and occasional distant horizon flashes and
  fireballs (visual only; no sky cubemap redraws).
- **Smoke in the air.** As in The Giant and Shadows of Evil, the air itself
  carries the fire: the fires' smoke pools under the roof, so the height fog
  thickens upward from 4.5 m (a dim, firelit brown smoke ceiling the roof
  trusses fade into) instead of lying on the floor, and a warm depth haze
  steps the far end of each hall back (`warehouse_environment.tres`).
  `scripts/warehouse_atmosphere.gd` adds, on Medium and High: a soft glow in
  the haze round every fire (`shaders/warehouse_glow_haze.gdshader`, one
  MultiMesh draw), and cool moonlight shafts falling through the smoke in the
  roof's breach, laid along the moon's own direction so they land on the
  lightmap's moonlit patch (`shaders/warehouse_light_shaft.gdshader`), and
  the survivors' tripod floods with lit LED faces. The flame cards and
  horizon flashes leave the scene fog out (on an added card it adds the
  fog's colour over the whole quad, a lit rectangle round every flame in the
  smoke ceiling) and fade with distance in their own shaders. High adds real
  volumetric fog lit by the fires (the shadowless live moon is kept out of
  it, so it does not glow inside the hall), held off the sky so the horizon
  keeps its glow. The bloom and grade come from `scripts/looks.gd`: cool
  blue-grey shade against warm firelit highlights, with the lens dirt turned
  down to a trace (every fire in a dark frame lit it into smudges).

  ![Before (left) and after: the roof breach (Medium, and High from the mezzanine), a burning barrel in Production, the Field, the Stock Hall's rack aisle](media/warehouse-atmosphere-before-after.jpg)

  ![Before (left) and after: the roof flames' lit rectangles gone (Medium), a tripod flood lit in Production, the burning town from the docks (High) and the smoke deck over the dock road](media/warehouse-sky-flames-before-after.jpg)

  ![Before (left) and after: the estate's gutted sheds, sawtooth roofs and roof plant on the horizon, and its fires glowing orange instead of white (Medium, docks on High)](media/warehouse-estate-before-after.jpg)
- **Fires and dark exterior.** Twenty burning fires (burning barrels, the
  burning Field sedan and delivery truck, burning tyre and debris piles,
  flames licking out of the collapsed roof breach, and distant wasteland
  plumes) combine upright flipbook flames (`shaders/map_fire_flame.gdshader`,
  without a depth-buffer copy), drifting embers, smoke rising in the smoke
  grenade's Blender-rendered six-way billows lit by the flames under them
  (`shaders/warehouse_plume.gdshader`; twice as many puffs as the soft
  procedural discs it replaced), High-only heat shimmer
  (`shaders/heat_haze.gdshader`), and a strict
  budget of nine shadowless flickering warm `OmniLight3D`s (five on Low;
  on High each reaches 90% as far, and below High a debris or vehicle fire
  reaches 60%, which on the GTX 1060 saves a few tenths of a millisecond
  where several overlap and drops only the faint edge of its pool; the haze's
  glow round each fire and its baked light carry that edge. Barrels keep the
  90% on every preset: their light is short already, they burn where the
  fighting is, and cut to 60% a zombie six metres off the start room's barrel
  stood black on Medium, lit only by its eyes. The baked fire lights bake
  only bounce, so nothing else lights a moving body there).

  ![Before (left) and after, Medium: a zombie six metres off the start room's barrel, its face, and a hound dying (its flare's hot white disc on the floor before)](media/zombies-medium-fire-fill-before-after.jpg)

  Seventeen bake-only fire lights (`ZombiesLayout/BakedFireLights`)
  bake warm firelight bounce into the lightmap; a fire with no live light
  (the roof breach's flames, the Production forklift, the Field truck)
  bakes its direct light too, with its shadows, so it still throws a warm
  pool on the floor. The flames on the roof burn along the breach's torn
  rim (set back on the deck, the deck cut each flame off in a straight
  line seen from below: lit rectangles), and a flame card seen from well
  below leans back toward the camera instead of foreshortening into a slab, and the slab and walls round each fire are scorched
  (`tools/warehouse_burn_masks.py` paints the soot into the floor and wall
  masks the slab, yard, and wall shaders read). The stockpile's smoke pours
  out of the breach as a plume (`scripts/warehouse_fx.gd` kind `plume`,
  `shaders/warehouse_plume.gdshader`: the smoke grenade's Blender-rendered
  six-way billows, their undersides glowing with the fire below and going
  dark as they climb; fuller on High, 80% on Medium, half on Low).
  Darkened exterior ground (`warehouse_yard_backdrop.gdshader`) and
  soot-darkened upper glazing keep the exterior dark at night.
- **A readable floor of light.** Black Ops' night maps are dark and moody
  but never black where you play: Kino der Toten and Der Riese keep a cool
  floor of moonlight in every room the fires and lamps do not reach, so a
  zombie's silhouette and the way ahead always read. Warehouse does the same,
  all of it baked, so it costs no frame time:
  - the moon (`ZombiesLayout/Moon`, `0.7`, cool blue-white) is baked with
    its shadows (`light_bake_mode` static), so it falls through the roof
    breach and the windows and lights the yards, the Field, and the Docks;
  - the bake sees a cool moonlit night sky (`LightmapGI` environment: custom
    colour `(0.5, 0.58, 0.8)` at `0.2`) instead of the near-black sky shader,
    so walls turned away from the moon keep a dim blue fill instead of going
    black;
  - eighteen wide, soft, cool spots under the roof
    (`ZombiesLayout/MoonSpill`, `MOON_SPILLS` in
    `tools/warehouse_zombies_layout.py`), moonlight spilling in through the
    smoke-holed roof and high glazing, light Production, the start room and
    the Stock Hall where the fires do not reach. They are bake-only
    (`scripts/baked_lights.gd` frees them in the game), and moving things
    take their light from the lightmap's probes;
  - the survivors' LED floods on tripods (Poly Haven's flood lights, `WORK_LIGHTS`)
    light Production's dark aisle and corner, the Stock Hall's rack aisle,
    and the start room with a cold white, baked with their shadows;
  - the lightmap's bounce is `0.9` (was `0.6`), and the exposure `1.3`
    (was `1.12`).

  With the power off, the floor away from the fires sits at about 0.08 to
  0.2 in display brightness (Rec. 709 luma of the picture) inside, and 0.04 to
  0.07 outside, against 0.03 to 0.06 before; the power's high-bays still more
  than double it where they shine. `CAPTURE_SETS=zones` in
  `godot/tests/capture_zombie_characters.gd` stands zombies at 6, 12, and
  20 m in front of the player's eye in every zone, with the power off and on.
- **Burned and bloody dressing.** Reproducible Blender variants
  (`tools/build_warehouse_apocalypse_props.py` into
  `assets/props/warehouse_apocalypse/`) and catalog props dress every zone
  with charred fallen roof beams, buckled corrugated roof panels, burnt
  pallets and crates, a pallet of sheet burned where it stood in the
  breach fire (charred and slumped, its edges eaten back deepest toward the
  fire; it was a clean carton stack), the breach's torn rim hanging down (the
  steel deck curled over with its ribs and a ragged tear, broken foil-faced
  foam boards with real thickness, cracked, bent and charred at the ends,
  crumpled foil and the black membrane draped over the edge; they were flat
  paper-thin cards), ash piles, overturned metal shelving, dead broken
  hanging fixtures (sooted housings round a dead grey diffuser, lit from the
  probes: a black panel in a clean bright housing, lit from below by the
  fires, read as a white outline floating in the dark), rusted barrels,
  concrete barricades, covered bodies,
  MultiMesh-scattered singed papers, charred debris chunks, and dead weeds
  (the Field's CC0 leaf, clover and grass photos dried by
  `tools/warehouse_dead_foliage.py`: each leaf shrunk back from its outline
  by a ragged amount, holes eaten between its veins, a straw-to-rust-to-scorch
  ramp darkest at its curled edges, and a crinkle normal map (not the
  grass, too thin to show one); drawn by
  `shaders/warehouse_dead_foliage.gdshader`, which bends both faces of every
  card's normal toward the sky so a clump no longer reads as a pile of flat
  grey facets under the moon; the pine saplings are drained rust-brown, and
  every Field clump batch is killed, the straw and short clumps included,
  which had kept their green grass),
  the Field's rusted container (`shaders/warehouse_container_rust.gdshader`:
  faded blue paint with its scan's rust only along the bottom rail, under the
  roof edge, round the corner posts and in the odd patch, with runs down the
  panels; the scan tiled five times along the box had read as camouflage),
  the carton stacks left outdoors on the substation pad and the dock apron
  with their cap boards soaked into stains with soft, broken tide marks, sooted and dusted
  with ash (`shaders/warehouse_weathered_board.gdshader`; they were clean tan
  slabs, then a thin hard tide line along one noise level drew swirling contour lines), the Docks' burning barrel clear of the blue container's end (its
  live light has no shadow, and set just behind the container it lit a
  streak on the wet apron in front of it),
  plus floor scorch marks, wall soot plumes, blood pools, blood smears and
  drag trails around the windows and doors, and original scrawled warnings.
  An ash pile is a low, smooth mound of pale ash and cinders whose ragged rim
  sinks under the floor and thins out to nothing (vertex alpha drawn with
  alpha hash, `ash_mound.tres`), darkening to charcoal as it goes, over a
  soft, round soot mark (`AshScorch*`, the CC0 `effects/scorch_albedo.png`),
  the way burned-out debris settles in Black Ops 3's Zombies maps; it was a
  flat 18-sided disc whose straight edges read as an octagon.
  Every decal fades out on faces turned away from it (`normal_fade`), so none
  smears along a wall or box side at right angles to it.
  Requested ChatGPT textures for dedicated claw marks, handprints, scorch,
  and graffiti decals are tracked in
  `godot/assets/textures/zombies/TEXTURE_REQUESTS.md`.

  ![Before (left) and after, Medium: the Field's weeds by the rusted container (grey slabs and green grass before) and at the hall's foot](media/warehouse-dead-weeds-before-after.jpg)

  ![Before (left) and after, Medium: the sheet stack burned where it stood in the breach fire, the breach's hanging rim, and the roof's flames on the rim](media/warehouse-breach-debris-before-after.jpg)

  ![Before (left) and after: a broken hanging fixture (Medium), the Docks' barrel moved clear of the blue container (Medium), the Field's rusted container (High), and the outdoor carton stacks on the substation pad (Medium)](media/warehouse-y3-fixes-before-after.jpg)

  ![Before (left) and after, Medium: the burning town's fires on the skyline, and a zombie's torn vest seen from above](media/warehouse-y3-skyline-lining-before-after.jpg)

- **Power-on transition.** Unpowered ceiling LED fixtures start dark, and four
  dim amber emergency lamps flicker beside the fires. When the power switch is
  thrown, a dozen high-bays strike up one after another outwards from the
  switch, each stuttering before it holds (`scripts/zombies_power_lights.gd`),
  and the ceiling LED panels come back on, as Black Ops' maps light up when
  power is restored.

![Warehouse before and after the apocalyptic fire pass](media/warehouse-fire-before-after.jpg)

![Every zone at eye height with the power off and on, before and after the readable floor of light (the shared map viewer, Medium)](media/warehouse-zones-before-after.jpg)

![Zombies at 6, 12, and 20 m in every zone, before and after](media/warehouse-zones-zombies.jpg)

![Roof breach flames, Production burning aisle, and power-off vs power-on lighting](media/warehouse-fire-highlights.jpg)

## Controls

The use key (F, or the gamepad's interact button) does everything in Zombies:

- buy a wall weapon, its ammo, debris, a drink, a crate spin, a forge job, or
  the fence;
- throw the power switch;
- hold it at a window to rebuild;
- hold it beside a downed teammate to revive them.

Prompts show the price, or say what is missing. The T refill key is off.
Esc opens the pause menu. With a gamepad, aiming down sights near a zombie
eases the view onto it (Call of Duty's target aim assist, Zombies only;
`rust/sim/src/look.rs`).

## Rounds and the horde

`zombies::Rounds` runs the loop. A 4 s break comes before round 1 and 8 s
between rounds. A round's zombies spawn over time, up to the alive cap. The
round ends when the last one dies.

| Rule | Value |
| --- | --- |
| Zombies a round | 6, 8, 13, 18, 24, then 5 more each round (`zombies_in_round`) |
| Health | 150 in round 1, 100 more each round through round 9, then 10% more each round (`zombie_health`), Black Ops' curve |
| Alive at once | 24 (Black Ops' limit); the rest wait their turn |
| Spawn interval | 2 s in round 1, 5% shorter each round, never under 0.4 s |
| Gaits | Walk 1.4 m/s, jog 2.8, run 4.6, each zombie up to 8% faster or slower than that (`chase::SPEED_JITTER`). Rounds 1 to 3 all walk. Joggers join from round 4 (a fifth more of the horde each round) and runners from round 7 (12% more each round, at most 70%) |
| Spawn points | A random open one, skipping any within 8 m of a standing player while another is free |

Every speed stays under the player's 5 m/s walk and 7.4 m/s sprint, so a
player can always get away. The gait of each zombie is hashed from the round
and its number, so a round plays out the same way each time.

### The chase

Zombies, hounds, and The Big Cat walk a navigation mesh, as Black Ops' do. The owner
reversed the old decision that zombies had no pathfinding (they walked
straight at the nearest player and slid along walls) when Zombies came back
on Warehouse in November 2026. The straight chase stays as the fallback on a
map that bakes no mesh.

The rules are engine-free in `rust/sim/src/nav/` and `zombies/chase.rs`.
Each tick, `Chaser::steering_target` is the one place a zombie decides where
to walk: its `Walker` (`nav/walker.rs`) follows its path toward its goal.
The goal is, in order:

- its attack spot at its window while the window has boards up (or the
  point behind the spots it waits at, when all three are taken);
- its window's far side once the window is bare (the spawn's `via`);
- the nearest standing player.

Zombies ignore downed players, and ignore a player who has just been revived
for 2 s.

From Black Ops III's scripts in the community's t7-source dump
(`scripts/zm/zm_behavior.gsc`, `_zm_spawner.gsc`, `_zm_blockers.gsc`,
`_zm_ai_dogs.gsc`, `_zm_utility.gsc`). Black Ops units are inches.

| Behaviour | Black Ops III | Here |
| --- | --- | --- |
| Entering the map | A zombie spawns outside and walks to its window's exterior goal (`zombie_goto_entrance`, goal radius 128), takes a free attack spot at the window (`get_attack_spot`), tears boards, climbs in (`barricade_enter`), then hunts | A window is a one-way link from outside to in, shut while any board is up. An outside zombie walks to a free attack spot once within 4 m, tears from there, then walks the link to the far side |
| Attack spots | Up to three a window: the middle, then pairs either side (`blocker_attack_spots`) | Three, 0.7 m apart and 0.8 m out from the boards (`links::WindowSite::attack_spots`). Only a zombie holding one tears; the rest wait 2.2 m out until one frees (its holder died, or the window is bare) |
| Whom it hunts | The nearest valid player, by straight-line distance (`get_closest_valid_player`, `arraygetclosest`) | Same |
| Re-path cadence | Every 500 to 1000 ms, a fresh random wait each time (`zombieUpdateGoal`: `nextgoalupdate = gettime() + randomintrange(500, 1000)`) | `follow::ZOMBIE`, `repath_min` and `repath_max` |
| Close in | Within 240 units (6.1 m, `zigzag_activation_distance`) it re-paths every think | Straight at the player when the mesh between is clear; otherwise a search at most every 50 ms (Black Ops' 20 Hz frame) while the player keeps moving |
| End of a path | Re-path within 72 units (1.83 m) of the path's goal | `near_goal` |
| Spreading out | Farther than 240 units, it zigzags (`do_randomized_zigzag_path`): the point 240 to 480 units (6.1 to 12.2 m) along the path, then a random mesh point up to 96 units (2.4 m) round it, skipping points others claimed (`positionquery_filter_inclaimedlocation`) | `Follower::plan`; claims are other zombies' zigzag points, 1 m apart. Zombies never zigzag past a window or door link. The bodies also lean sideways away from each other within 0.9 m (`Walker::heading`; Black Ops' `pushactors`) |
| Hounds | Re-pick their enemy every 0.2 s and run the mesh to it, with no zigzag (`_zm_ai_dogs.gsc`) | `follow::HOUND` |
| The Big Cat | Mid-round boss (Origins' Panzer Soldat) charges down the mesh with no zigzag, wider clearance for its body | `follow::BIG_CAT` (0.35 to 0.5 s re-path, 0.7 m walking radius with 0.325 m extra border clearance) |
| Doors and debris | Shut, they block the mesh; bought, the zones join | A two-way link through each door, shut until bought. The line gate, which names two zones, is one link like any other |

Two things are ours, not Black Ops': a stuck walker re-paths at once from
where it stands, with no zigzag, after a second of making under a quarter of
its speed (0.6 s for hounds). And a walker also re-paths once the player has
moved 2 m (1 m for hounds), or a quarter of the way to it if that is more,
without waiting for the cadence. When a window loses its last board or gets
one back, or a door is bought, every walker re-paths.

A zombie stops and swings once its target is within 1.3 m. The swing connects
0.45 s later if the target is still within 1.9 m, and the next can start 1.2 s
after the first. A heavy hit (force level 8, about 75 damage, from a gun or
grenade) staggers a zombie in place for 0.5 s. Hit zones are posed hunched as
the shamble is drawn (`chase::hitbox_pose`), so a headshot aims at the drawn
head.

Zombie bodies collide with the map, each other, players, and window boards.
Player bodies do not collide with zombies. That way, a player's prediction
never runs into a zombie drawn where the server no longer has it. Black Ops
lets zombies body-block players.

#### The mesh

The server bakes it when the map loads (`net/zombie_nav.rs`), with Godot's
`NavigationServer3D` and the bots' settings (`net/bots.rs`): a 0.375 m agent
(zombies are 0.3 m), 0.125 m by 0.1 m voxels, 1.8 m tall, 0.4 m climb (matching
`body::step_up`'s 0.45 m step height, IW's 18-inch `STEPSIZE`), and 40° slopes.
From the same parsed map colliders it also bakes a wider, taller mesh for The
Big Cat (`0.75 m` agent radius, `2.7 m` tall) so the boss routes around narrow
gaps and low stair undersides. Both count static colliders on the world layer
and the player-blocker layer. So a window's player blocker and the zone
dividers' clips cut the mesh, and the doors, baked shut, part it: every zone,
and each yard zombies come in from (the substation pad, the Field, and the
docks), is its own piece. Warehouse bakes in about 0.5 s into 2,268 horde
polygons (and 1,350 boss polygons).

`NavMesh::build` turns the bake's polygons into the sim's mesh. It welds the
vertices the bake duplicates (each polygon gets its own copy of a shared
edge), winds every polygon one way, and joins polygons across shared edges.
It then files them in a 2 m grid for point lookups. `links::Layout` adds the
window links (from the side the window's spawn is on, 0.8 m out, to the
spawn's `via` inside) and the door links (through the thin side of the
door's collider). The horde opens and shuts them (`Gates`) as boards come
off and go back and as doors are bought.

#### Searching and following

- **A\*** (`search::Searcher`) runs over polygons and open links. It enters
  each edge where the straight line toward the goal crosses it, so the
  corridor stays taut across small triangles. Ties break on polygon index,
  and the scratch space is reused between searches, so the same inputs give
  the same path. A search stops after 4,096 expansions. If the goal is out
  of reach (a shut door, a boarded window, a player off the mesh), the route
  ends at the nearest reachable point and is marked partial: the zombie
  comes as near as it can and waits there.
- **String pulling** uses the simple stupid funnel algorithm, run in pieces
  between links. Then a pass drops any corner with a clear straight line
  past it.
- **Following** (`follow::Follower`): a walker keeps its corners and cuts to
  the next one only once it is in sight across the mesh. So it never leaves
  the mesh rounding a corner.

The horde gets 4 searches and 6,000 polygon expansions a tick
(`follow::Budget`). A walker that wants a new path on a tick with none left
keeps walking its old one. On Warehouse with 24 zombies, 8 hounds, and The Big
Cat active together, the whole horde step averages ~730 µs per server tick
(worst ~1.3 ms, well inside the 8.3 ms 120 Hz tick), of which ~43 µs is the
engine-free A\* search and corner following.

Anything else that hunts players through the map uses the same entry point:
a `nav::Walker` (a follower with its own `FollowRules`, speed, and radius)
and the horde's `nav::Pathing` for the tick. `Walker::velocity` gives the
velocity to walk at; `Walker::moved` takes what the body made.

#### Seeing it

Run the server with `--zombie-nav-debug` to draw the mesh (its edges, the
border bright), the links (green open, red shut, with arrowheads at the
landing), and every walker's path (yellow), updated 20 times a second.
Without `--headless`, an overhead camera looks down on it:

```sh
godot --path godot -- --server --mode zombies --map warehouse --zombie-nav-debug
```

![The navigation mesh, links, and paths on Warehouse](media/zombies-nav-debug.jpg)

`ZombieNavDebug` is also a tool node. In the editor, add one to the open map
and run the following through the MCP bridge's `godot_execute_gdscript`
([editor-mcp.md](editor-mcp.md)), then look with `godot_render_view`:

```gdscript
var map := EditorInterface.get_edited_scene_root()
var debug := ClassDB.instantiate("ZombieNavDebug")
map.add_child(debug)
debug.bake_map(map)
debug.preview_paths(starts, target)  # zombies walked from each start
```

The sim's tests read Warehouse's bake from a text fixture
(`rust/sim/tests/data/warehouse.navsoup`), with its windows, doors, spawns,
and hound spots. Re-bake it whenever Warehouse's collision or Zombies layout
changes:

```sh
godot --headless --path godot --script res://tools/bake_zombie_nav.gd
```

### Windows

The nine window spawns sit outside the walls, each tied to its window's
barrier. A zombie from one walks to a free attack spot at its window (three
a window; the rest wait behind) and tears off one of its six boards every
1.1 s. Once the window is bare, every zombie at it climbs through and
chases. Bullets pass between the boards. Players are kept inside by a
separate blocker.

To rebuild, look at a damaged window and hold use. One board goes up at once,
then one a second (Black Ops III's `do_post_chunk_repair_delay`). Letting go
or looking away starts over. The server keeps the last known Use state for
up to 100 ms between input packets, so a brief network gap also preserves
window repair and teammate revive progress. Each board pays 10 while the player's running
total for the round stays under 50 times the round number, at most 500
(`rebuild_barrier_cap_per_round`). As in Black Ops, the board that reaches the
cap is not paid.

## Getting hit, last stand, and revives

Players have the two-hit rule, this game's own. A hit at full health takes
half. Any hit before health has fully regenerated downs. Bulwark changes this
(see [Drinks](#drinks)). Frags hurt only zombies, so a player falls only by
these rules. Black Ops' own frags can down you.

A hit that would kill downs the player instead: Black Ops' last stand
(`zombies/laststand.rs`, Black Ops III's `_zm_laststand.gsc` numbers).

| Rule | Value | Black Ops III |
| --- | --- | --- |
| Down | Prone on the belly, crawling at the prone crawl's 0.8 m/s, health held at 1 (the screen stays red). The M1911 is loaded, with two magazines in reserve. No grenades, knife, jump, sprint, or weapon switch. They cannot be hurt, and zombies ignore them | Last stand pistol, `doubleclip` |
| Cost of going down | 5% of their points, rounded up to the next 10, and every drink | `penalty_downed`, `round_up_to_ten` |
| Revive | A teammate within 1.9 m holds use for 3 s (1.5 s with Second Wind), with the weapon away. The bleed-out clock stops meanwhile | `revive_trigger_radius` 75 units, `revive_get_revive_time` |
| Revived | Standing, at full health, with their weapons back. Zombies ignore them for 2 s. The reviver earns the points they lost | — |
| Bleed-out | 45 s. Then they are dead until the next round starts, and every other player loses 10% of their points | `player_lastStandBleedoutTime`, `penalty_no_revive` |
| Game over | Every player down or dead. A lone player going down ends the game, unless they hold Second Wind | — |

At the start of each round, the dead come back with the starting kit. After
round 6, anyone coming back has at least 1500 points (`spectator_respawn_player`).

Reviving looks the way Black Ops' revive does. In first person, the left hand
goes flat on the teammate, and the right jabs a syrette in beside it and
presses its plunger (`viewmodel::revive_hands`, `revive_syrette` in
`tools/gear_models.py`). Other players see the reviver kneel over them.

## Points

Every player starts with 500 points (`zombie_score_start`) and the M1911, with
two frags. Each later round adds two frags, up to four.

| Earned by | Points |
| --- | --- |
| A hit that does not kill | 10 |
| A kill | 60 |
| A headshot kill | 100 |
| A knife kill | 130 |
| A board put back | 10, up to the round's cap |
| Kaboom | 400 to every player |
| The Carpenter | 200 to every player |
| Reviving a teammate | The points they lost going down |

Hounds pay as zombies do. Double Points doubles everything in the table but
revives. Kills by Kaboom and the fence pay nothing of their own.

## Wall weapons and debris

Wall weapons lie on armoury benches (`scenes/props/weapon_rack.tscn`, the gun resting on the bench's rubber mat; it floated 9 cm above it until the bench's `Display` was lowered to the mat's top, as the Testing Area's `range_bench` does): look at one and press use. A weapon costs its
price. Ammo for one already carried costs half (Black Ops). Ammo for a
weapon carried upgraded costs 4500 (`get_upgraded_ammo_cost`). The weapon
goes into its own slot, primary or sidearm, as every pickup does.

| Weapon | Price | Where | Black Ops I counterpart |
| --- | --- | --- | --- |
| M870 | 500 | Shift Office | Olympia, 500 |
| DM-7 | 500 | Shift Office | M14, 500 |
| PDW-9 | 1000 | Production | MP5K, 1000 |
| AK-47 | 1200 | Stock Hall | AK-74u, 1200 |
| KR-12 | 1200 | The Field | M16, 1200 |
| SG-12 | 1500 | Docks | Stakeout, 1500 |

Each rack has a chalk outline of its weapon's class on the wall above it,
when that art is in the project.

Clearing debris opens its zone's spawn points and the door's link in the
navigation mesh, so zombies path through it (see [The chase](#the-chase)).

## Power

One lever (`PowerSwitch`, `scripts/zombies_power_switch.gd`) stands in the
Field, by the substation fence at the lot's west end, the deepest point of
the map. A press turns the power on for the rest of the
game, free. It lights two lamps and every machine's sign. A new game starts
with it off. This follows Black Ops' power switch (`_zm_power.gsc`).

The drink machines, the forge, and the fence need the power. The mystery crate
does not. Second Wind in a game for one does not either (Black Ops'
`use_solo_revive`). A map without a power switch is always powered.

## Drinks

Five machines (`DrinkMachines`, `scripts/zombies_drink_machine.gd`) sell
Black Ops' perks under our own names (`zombies/drinks.rs`). Each is a cabinet
in its drink's colour, with a lit header that comes on with the power. A press
of use buys the drink.

| Drink | Effect | Price | Black Ops III |
| --- | --- | --- | --- |
| Bulwark | Down on the fifth zombie hit instead of the second. Each hit takes a fifth of full health, and health regenerates between hits as usual | 2500 | `specialty_armorvest` (Jugger-Nog): a player survives four hits and goes down on the fifth |
| Second Wind | Revive teammates in half the time (1.5 s). Alone, get back up by yourself 10 s after going down | 1500, alone 500 | `specialty_quickrevive`: `revive_get_revive_time`, `solo_revive_time` 10 s, `revive_cost_override` |
| Quickload | Reloads take half the time | 3000 | `specialty_fastreload`, `perk_weapReloadMultiplier` 0.5 |
| Hair Trigger | A third more rounds a minute, and every round does double damage to zombies | 2000 | `specialty_doubletap2`: `perk_weapRateMultiplier` 0.75, each bullet fired twice |
| Long Stride | Move 7% faster | 2000 | `specialty_staminup` |

- A player holds at most four drinks (`level.perk_purchase_limit`). A drink
  already held is not sold again.
- Going down loses every drink, Second Wind included, as in Black Ops.
- **Second Wind alone.** In a game with one player, Second Wind costs 500 and
  works without power. A player who holds it and goes down gets back up after
  10 s, with the last-stand pistol in between. The game goes on meanwhile.
  Nobody earns the points lost going down. After the third purchase, the
  machine leaves (`level.solo_lives_given >= 3`). Whether a game is for one is
  decided at each purchase and each fall. Clients are told the machines'
  prices again whenever a player joins or leaves.
- **Prediction.** Quickload, Hair Trigger, and Long Stride change handling.
  The drinks held ride in the predicted player state (`PlayerState::drinks`,
  five bits), and the client predicts them like any other movement or weapon
  rule. Bulwark and Hair Trigger's damage are the server's.

Drinking puts the weapon down for 2.3 s (`Raise::Drink`,
`weapon::DRINK_SECONDS`), with no fire meanwhile, as Black Ops' perk bottle
plays. In first person, the right hand brings the bottle up and the left thumb
flicks its cap off. Three gulps follow with the bottle tipped to the mouth,
and then it is tossed away down to the right (`viewmodel::drink_hands`; each
bottle is `drink_bottle_<key>` in `tools/gear_models.py`). Other players see no bottle:
their weapon stays in hand.

Long Stride does not lengthen sprint, because this game's sprint is already
unlimited (a recorded decision).

## The mystery crate

An olive supply crate with a die stencilled on it (`rust/game/src/mystery_crate.rs`,
rules in `zombies/mystery.rs`). It stands at one of the map's four
`MysteryCrates` spots: the Shift Office at the start, then the Stock Hall,
the Docks, and the Field. It needs no power.

| Rule | Here | Black Ops III (`_zm_magicbox.gsc`) |
| --- | --- | --- |
| Price | 950 | `zombie_treasure_chest_cost` |
| Cycle | Weapons rise out of it and cycle for 4 s, slowing down: 20 at 0.05 s, 10 at 0.1 s, 5 at 0.2 s, 3 at 0.3 s, then 0.1 s | The same 40-step loop in `treasure_chest_weapon_spawn` |
| Pool | M4A1, AK-47, BR-3, KR-12, PDW-9, CQ-10, M870, SG-12, M40, DM-7, and LSW-6, equally weighted (`mystery::POOL`). Never one the buyer carries in any form. Not the M1911 | Box weapons at weight 1 unless a map weights them; `treasure_chest_canplayerreceiveweapon` skips carried ones |
| Taking it | Only the buyer, with use while looking at it, into its slot. It sinks back over 12 s, and the crate closes if it is left | `treasure_chest_timeout` 12 s |
| Moving | Never in the first 3 spins at a spot. 15% from the 4th to the 7th. Certain by the 8th the first time. After a move, 30% from the 8th to the 12th and 50% from the 13th | `treasure_chest_should_move` |

When the crate moves, it lands on the duck instead of a weapon. The duck is
our own sign for the move: a rubber duck, built in Blender. It floats up for
3 s, and the buyer gets the 950 back. The crate lifts away and shows up at
another spot 6 s later.

The server sends `ZombiesEvent::Crate` (spot, phase, buyer, weapon, and when
the phase ends) on every change and on joining. The weapon is sent when the
cycle starts, so the display lands on it. Taking it is an ordinary predicted
pickup: the client's prompt treats a crate holding a weapon out to this player
as a free rack, and the server checks that it is.

## The forge

The upgrade machine, Black Ops' Pack-a-Punch under our own look: a
furnace-press at the far west end of the Docks, lit when the power is on
(`rust/game/src/forge.rs`, rules in `zombies/forge.rs`).

| Rule | Here | Black Ops III |
| --- | --- | --- |
| Needs | The power on, 5000 points, and a weapon in hand that has an upgrade, with another weapon carried | `vending_weapon_upgrade_cost` 5000; Pack-a-Punch is powered |
| Working | The weapon goes in and the other comes up. 3.35 s later the upgrade comes out, full, for its owner alone | `wait(0.35)` + `wait(3)` in `_zm_pack_a_punch.gsc` |
| Taking it | Use while looking at it, like a rack. Left for 15 s, it is lost | `level.pack_a_punch.timeout` 15 s |
| The upgrade | Twice the damage, half again the magazine, twice the reserve, no attachments, "MK II" after its name, and a cold blue sheen in first and third person | Set per weapon in Black Ops; these are its typical changes |
| Ammo | A wall rack of the plain weapon refills the upgraded one for 4500 | `get_upgraded_ammo_cost` 4500 |

Upgraded weapons are the weapon table's `<key>+forged` variants
(`weapon::def::forged`), one for each weapon. The upgrade
rides in the weapon id like an attachment: it is predicted, sent in
snapshots, and drawn with the plain weapon's model and sounds plus the sheen
(`shaders/forged.gdshader`, `WeaponView::set_forged`). A lone sidearm cannot
be upgraded, since that would leave the player with nothing in this game's
two slots.

### Alternate ammo

An upgraded weapon can go back in for 2500 (Black Ops III's re-pack,
`aat_cost`). The same weapon comes out, full, with an alternate ammo type
drawn at random, never the one it had (`zombies/alt_ammo.rs`). A first
upgrade has none, as in Black Ops III. The HUD names it after the weapon,
where an attachment goes ("M4A1 MK II · ARC").

| Ammo | Here | Black Ops III |
| --- | --- | --- |
| Arc | A hit sets it off 20% of the time. The zombie hit is electrocuted, and the charge jumps to the nearest zombie in reach, and on: up to 8 jumps and 9 kills, with a reach of 3.05 m at first and 0.51 m less each jump. 5 s before the same player's weapon can set it off again, 2 s before anyone's can | Dead Wire (`_zm_aat_dead_wire.gsc`): `aat::register(…, 0.2, 0, 5, 2, 1, …)`, `create_lightning_chain_params(8, 9, 120)`, radius decay 20 units |
| Cinder | 15% of the time. The zombie hit bursts into flame and dies, and every zombie within 3.05 m burns, losing a sixth of its health every 0.5 s from 0.25 s on, seven times. 15 s before the same player's weapon can set it off again | Blast Furnace (`_zm_aat_blast_furnace.gsc`): `aat::register(…, 0.15, 0, 15, 0, 1, …)`, 120 units, `self.health / 6` seven times |

Either can go off on the killing hit, and only from shots (not the knife or
grenades). Everything it kills counts and pays the shooter 60. Clients see the
Arc as a cold bolt jumping between the struck, and Cinder as a burst of flame
(`scripts/zombies_alt_ammo_fx.gd`, `ZombiesEvent::AltAmmoFired`). There are
two types, not Black Ops III's five (no Fireworks, Thunder Wall, or Turned).

## The electric fence

A trap across the top of the dock ramp, the one way between the Stock Hall
and the Docks, after Black Ops' electric trap (`Traps/DockFence`,
`scenes/zombies/electric_trap.tscn`, `scripts/zombies_trap.gd`; rules in
`zombies/traps.rs`). It is five wires on an 8 m run between two steel posts,
2.4 m high and 1 m deep, with a switch box on the wall beside the gate that
buys it.

| Rule | Here | Black Ops III (`_zm_traps.gsc`, `_zm_trap_electric.gsc`) |
| --- | --- | --- |
| Price | 1000, with the power on | `zombie_cost` 1000; traps wait for `power_on` |
| On | 40 s, then 60 s cooling down before it can be bought again | `_trap_duration` 40, `_trap_cooldown_time` 60 |
| Zombies | Any zombie or hound in it dies within 1.25 s. Nobody is paid and nothing drops | `zombie_trap_death`'s `wait(randomfloat(1.25))` |
| Players | A player who walks in goes down. With Bulwark, it takes a fifth of their health instead, every 2.5 s they stay | `player_elec_damage`: down without Jugger-Nog, 50 of 250 with it |

The fence blocks nobody: zombies and players walk through it, as in Black
Ops. Its wires glow and flicker while it is on. The models are `trap_fence`,
`trap_fence_lit`, and `trap_switch` in `tools/gear_models.py`. It does not
shake the screen of a player it shocks.

## Power-ups

Kills drop glowing tokens. Any standing player who walks over one (within
1.6 m) takes it for the whole team. When a drop comes, and which one, follow
Black Ops III's `_zm_powerups.gsc` (`zombies/powerups.rs`).

| Rule | Here | Black Ops III |
| --- | --- | --- |
| Earned drops | Once the team has earned 2000 points together, the next kill drops one. The step grows 14% each time and counts from the points earned then | `watch_for_drop`: `zombie_powerup_drop_increment` 2000, times 1.14 per drop |
| Lucky drops | Any kill also drops one 3 times in 100 | `powerup_drop`: `randomint(100) <= 2` |
| Per round | Four at most | `zombie_powerup_drop_max_per_round` 4 |
| Which | Dealt in turn from a shuffled deck of every kind, shuffled again when it runs out. A kind that cannot drop now is passed over | `get_next_powerup`, `get_valid_powerup` |
| On the ground | 15 s still, then 11.5 s blinking (half-second, then quarter, then tenth), then gone | `powerup_timeout` |

| Power-up | Effect | Black Ops III |
| --- | --- | --- |
| Max Ammo | Every player still in the game gets full ammo | `full_ammo` |
| Insta-Kill | Any hit kills, for 30 s | `zombie_powerup_insta_kill_time` |
| Double Points | Points doubled, for 30 s | `zombie_powerup_double_points_time` |
| Kaboom (the nuke) | Every zombie in play dies, dropping nothing, and every player gets 400 | `nuke` |
| Carpenter | Drops only once five windows are bare. Boards go back on every window, nearest to where it was taken first, one every 0.1 s. Then every player gets 200. A second one taken while one works restarts it from there | `func_should_drop_carpenter`, `start_carpenter` |
| Fire Sale | Drops only once the crate has moved, and not while one is on. For 30 s, a crate stands at every spot and a spin costs 10 anywhere. A Fire Sale spin never lands on the duck or counts towards a move. When it ends, each spare crate goes once its spin is done. Another taken while one is on adds 30 s | `func_should_drop_fire_sale`, `toggle_fire_sale_on` (`zombie_cost = 10`), `_box_opened_by_fire_sale` |

Points earned toward a drop count everything paid (hits, kills, boards, and
Kaboom's and the Carpenter's pay), doubled under Double Points, as Black Ops'
`score_total` does.

Each token is its own Blender model (`tools/gear_models.py`, shown by
`scripts/zombies_power_up.gd`): an ammo can, a skull, "x2", a bomb, a
carpenter's tote with a saw standing in it, and a price tag stamped "10". The
token spins and bobs with its name above it.

A player joining while a drop is on the ground receives its remaining
lifetime. The client uses the same 15 s steady period and 11.5 s blink
sequence, so an old drop can already be blinking when they join.

A crate travelling between spots when a Fire Sale starts lands at once. Black
Ops instead holds it hidden until the sale ends.

## Hound rounds

Every few rounds, the zombies stay away and a pack of hounds comes instead:
Black Ops' dog rounds under our own name and look (`zombies/hounds.rs`).

| Rule | Here | Black Ops III (`_zm_ai_dogs.gsc`) |
| --- | --- | --- |
| When | The first in round 5, 6, or 7, then every 4 or 5 rounds | `dog_round_tracker`: `randomintrange(4, 7)` from round 1, then `randomintrange(4, 6)` |
| Pack | 6 a player in the first two hound rounds, 8 after | `dog_round_spawning`: `players.size * 6`, then `* 8` |
| Health | 400, 900, 1300, then 1600 | `dog_health_increase` |
| At once | Two a player | `num_player_valid * 2` |
| Pace | The first 7 s in, then every 3, 2.5, 2, or 1.5 s by hound round, less the share of the pack already sent (at least 0.05 s) | `wait(1)` + `wait(6)`, `waiting_for_next_dog_spawn` |
| Arrival | A strike lands at a hound spot (`HoundSpawns`) 10 to 25 m from the player it hunts, not the last spot used. The hound stands there 1.5 s later | `dog_spawn_factory_logic` (400 to 1000 units), `dog_spawn_fx` (`wait(1.5)`) |
| Bite | 40% of full health, so three bites down a player without a rest; 16% with Bulwark (seven). Reach 1.6 m, through to 2.3 m | `meleedamage` 40 of 100 health (250 with Jugger-Nog); `ai_meleeRange` 100 units |
| Speed | 6.2 m/s: faster than any zombie, a little slower than a sprint (7.4) | `zombie_move_speed = "sprint"` |
| End | The last hound killed leaves a Max Ammo where it fell | `dog_round_aftermath` |

Hounds run the navigation mesh to the nearest standing player like zombies,
re-pathing every 0.2 s with no zigzag ([The chase](#the-chase)), ignore downed
players, and never stagger. When killed, they flare cold and crumble to ash
instead of falling as ragdolls, as Black Ops' hounds burst. The HUD calls the
round "ROUND n  HOUNDS" and counts "HOUNDS LEFT".

The hound is our own creature (`tools/build_hound.py`, built, rigged, and
animated in Blender, drawn by `rust/game/src/hound.rs`), after Black Ops III's
hellhounds (Shadows of Evil, The Giant): a starved, burned hound, all bone
under a charred hide. Its ribs, spine, shoulder blades, hip bones, and knobbly
joints stand out over a sunken belly and thin legs; the hide is burned black
and cracked into plates (the crack network of a scanned dry-mud surface,
ambientCG `Ground031`), and in patches along its back, neck, and flanks the
cracks glow a cold blue-white from inside, where Black Ops' hounds burn
orange, and cold embers drift up off its back (`Embers` in
`scenes/zombies/hound.tscn`: soft round motes with a hot middle; as plain
7 mm cards they read as square pixels close up); its lips are burned back off bared teeth and
dark gums, its jaw hangs open as it runs and snaps on a bite, its eyes burn
the same cold light (with the zombies' glow cards, so they read at range),
its ears are torn, and it runs on clawed paws. Its form is a dog's, not a
skin over tubes: a signed distance sculpt laid over the skeleton's joints
(`sculpt_pieces`) gives it a deep, keeled chest down to the elbows, a waist
tucked up hard behind the ribs, heavy haunches with the thigh's quadriceps and
hamstrings curving down to the hock, a calf and Achilles tendon to the point
of the hock, lean forearms on sloping pasterns, a muscled neck, and a skull
with cheekbones and eye sockets over a wedge of a muzzle, the lower jaw deep
at its angle. Head-on it reads as a dog's head, not a tube: a broad,
flat-topped cranium with a low crest, cheekbones flaring under the brows and
the jaw muscles under them, joined to the muzzle by the face so the head
narrows from the cheeks to the nose as one wedge; the muzzle is a tapering box
(a flat bridge, flat sides) ending in a nose pad, the lower jaw slim; the ears
are broad, cupped, rounded triangles at the top corners of the skull whose
openings face forward and out, so they read as ears from the front instead of
edge-on spikes; and the forearms, wrists, hocks, and paws carry more bone and
tendon, so the legs do not read as stilts. The body is detailed at about 3 mm and baked onto a game mesh
of about 12,800 triangles with one 2048 px atlas (albedo, normal, occlusion
and roughness, glow). When it dies
its eyes and embers go out, the cracks in its hide blaze five times as bright
and fade as it crumbles, and a cold flare a metre over it lights the floor
round it (low and bright, it had lit a hot white disc in front of the body
with no visible source). Its strike is a cold light
that crackles on the spot for 1.5 s before the bolt falls
(`scripts/zombies_hound_strike.gd`). The positional thunder continues
after the flash fades. There is no fog change for the round, and hound spots are spread over every zone and only used once their zone is open.

## The Big Cat

A giant cat comes partway into a round, as Black Ops' Panzer Soldat
(Origins) and Brutus (Mob of the Dead) do: first in round 8, 10 to 15 s in,
then every 3 rounds in co-op or every 4 or 5 alone, never on a hound round.
Lightning strikes a hound spot in an open zone and it lands there 1.5 s
later; the round's zombies keep coming while it lives, and it can outlive the
round. Its rules, numbers, and sources are in [big-cat.md](big-cat.md).

## HUD and scoreboard

`scripts/zombies_hud.gd` and `scripts/zombies_drinks_row.gd`:

- The round: tally marks for rounds 1 to 5 and numbers after, flashing white
  when a round starts.
- Points, with "+N" and "-N" popups.
- "ZOMBIES LEFT n", "HOUNDS LEFT n", or "NEXT ROUND IN n".
- The timers of Insta-Kill, Double Points, and the Fire Sale.
- Banners: "GET READY", "ROUND n", "ROUND n SURVIVED", and each power-up's
  name.
- Last stand: "BLEEDING OUT n", "REVIVING name", "BEING REVIVED BY name", or
  "GETTING BACK UP", with a revive bar, and "Hold [use] to revive name" beside
  a downed teammate.
- The drinks held, as a row of badges in the corner in the order bought.
  Each is in its machine's colour with a glyph: a shield, a cross, a magazine,
  a round, or chevrons.
- The game-over screen.

Every element scales and fades with the HUD size and opacity settings
(`Settings.fit_hud`), about the corner or edge it hangs from.

The match scoreboard (`scripts/net/zombies_board.gd`) is one team,
"SURVIVORS", ordered by points. Its columns are points, kills, downs, revives,
headshots, and ping, as in Black Ops' co-op board. The dead show faint.

## Online

- **Snapshots.** Zombies and hounds ride in snapshots every 4 server ticks
  (30 Hz). Each `protocol::ZombieView` carries centimetre positions, a byte of
  facing, a hound bit, and wrapping swing and hit counters, sent field by field
  as changes from the acknowledged snapshot.
- **Lag compensation.** Clients draw zombies one send interval behind other
  players (`protocol::zombie_lag`). The server rewinds them by the same amount
  for lag compensation. It uses their hunched hit zones, and hounds' four-legged
  zones (`hitbox::hound_hitboxes`).
- **Drawing.** `net/horde_view.rs` draws each one as a puppet `Zombie` or
  `Hound`, playing swings, flinches, and deaths as the counters change.
- **Events.** Everything else is a `ZombiesEvent`: round, points, boards,
  doors, drops, timers, downs and revives, power, machines, drinks, the crate,
  the forge, traps, hound strikes, and alternate ammo. Each is sent on change,
  and in full to a player who joins.

## Look and sound

- **Zombies.** Five zombie bodies (`assets/characters/zombie*`) share the
  soldiers' rig. Far from the camera, they animate every second frame beyond
  18 m and every fourth beyond 32 m. A killed zombie falls as a ragdoll and
  lies for 10 s. A jogging zombie keeps the shamble's hunched back, lolling
  head, and hanging arms over the jog's legs (`zombie_graph` in
  `rust/game/src/character/rig.rs`): it lurches at you rather than running
  like a man, and its body stays inside its hit zones, which are fitted to
  the shamble. At a sprint it plays its own clip, as Black Ops' sprinters do:
  the sprint's legs, the body bent well forward over them, the head craned up
  to look ahead, and the arms thrown out in front, reaching and flailing on
  the stride (`Zombie_Sprint`). Its attack is a lunging two-handed swipe
  (`Zombie_Lunge`, 1 s): it rears back with an arm raised, throws its weight
  forward on a short step and rakes down and across at the moment the
  server's swing lands (0.45 s, `ZombieRules::attack_windup`), then
  backhands with the other arm. A heavy hit staggers it (`Zombie_Stagger`):
  it snaps back and twists, the head whips, the arms fly out, a foot steps
  back on buckling knees, and it lurches on as the server's half-second
  stagger ends. All three are keyed in `tools/build_gait_animations.py`
  (the zombie section) into `gait.glb`.
- **Decay.** Each body's rot is painted into its atlas (`add_decay` in
  `tools/blender_characters.py`, numbers per body in the zombie kits of
  `tools/build_character_assets.py`), after Black Ops III's zombies: skin
  drained to a dead grey olive and mottled purple where the blood pooled
  (heavier low on the body), dark veins showing through in patches, bruised
  and sunken sockets round the eyes, dark lips and a bloody mouth, wounds
  with blood soaked round and run down from them and bone at the bottom of
  the deepest; clothes filthy and yellowed, mud rising from the hems, torn
  open on raw flesh, and scorched (charred patches with a singed rim: the
  warehouse burned round them). Collars ride the chest and are cut down to
  the neck's base (`collar_on_chest`): the shamble pitches the neck forward,
  which swung a tall collar up behind the head; and the cloth over each
  shoulder blade follows the collar bone and chest rather than the upper arm
  (`blades_on_shoulders`, as the soldier's shirt), since the shamble's
  reaching arms swung it up into a flat, pale card. In the shader every zombie
  wears its body's clothes in its own colours (`recolour` in
  `shaders/character.gdshader`: the shirt and the trousers each turned round
  the hue wheel, saturated, and darkened by the zombie's seed), so a horde of
  five bodies reads as many people. Each zombie's painted crop and stubble take
  a hair colour from its seed (`palette::zombie_hair`: any of the soldiers'
  colours, greyed by death and ash), dead skin is dry and dull (rougher, but
  for blood and the mouth) and drained a third of the way to a grey-green of
  its own value, so firelight does not warm it back to life, and zombies draw two-sided (`TWO_SIDED`, a copy of
  the shader made in `palette.rs`), so a torn neckline, cuff, or hem shows the
  garment's shadowed inside instead of a hole through the body, which is removed
  under the clothes (at 40% of the cloth's colour; near black, every rip seen
  from the mezzanine or the catwalk broke the cloth into confetti).
- **Heads and hair.** Black Ops III builds each zombie from swapped heads, so a
  horde never repeats a face; ours does it with blend shapes. Each body
  carries three other faces built from its own MakeHuman human with region
  targets on top (`zombie_heads` in `tools/build_character_assets.py`:
  wasted, with sunken cheeks and temples, jutting cheekbones and bags under
  the eyes; bloated, with a swollen face, jowls and the mouth dragged down;
  and heavy-jawed with a broken nose), and every zombie mixes up to all three
  by its seed (`palette::zombie_head`; about one in five keeps the body's own
  face). Each body wears MakeHuman's own hair (CC0) as alpha-tested cards on
  the near mesh only, in one small material all zombies share
  (`shaders/zombie_hair.gdshader`, `palette::zombie_hair_material`, one
  2048 px atlas of the hair textures built by the tool): matted, messy hair;
  slicked back and receding; an old man's fringe with the crown bald; short
  and spiky with a clump torn out; and a bob (`trim_hair` in
  `tools/blender_characters.py` cuts the bald patches and tears). The hair
  takes the zombie's hair colour, clumps dark with grime and dried blood, and
  is lost in patches that differ per zombie, the painted crop showing through
  as scalp, and what is left is matted into stringy clumps. The cards follow the head shapes, and coverage is lifted as the
  texture minifies so the hair does not thin away with distance. The hair
  costs about 0.1 ms with 24 zombies in view on Medium (GTX 1060).
- **Gore.** Black Ops III's zombies are gibbed and opened up as geometry,
  not paint, gritty rather than splatter, and no two look alike. Each body
  carries five places of modelled gore (`tools/blender_gore.py`, placed per
  body in the zombie kits' `gore`), each as part groups on the one mesh, so a
  zombie wears the intact piece or the gore with no extra draw call:
  - the chest or the belly torn open (the cloth and skin over it cut out, a
    hollow of raw muscle going black inside, sunk from the cloth's torn edge;
    three ribs across a chest, loops of gut bulging out of a belly with one
    sagging over the lip);
  - the lower jaw, in one of two tears over the same cut: torn off (a raw
    throat, the upper teeth bared under the lip, the tongue hanging out,
    strips of torn flesh) or broken off its hinge on one side and hanging open
    and askew with both rows of teeth bared; both follow the head shapes;
  - a forearm gone at the elbow (a stump of torn muscle with the two forearm
    bones sticking out, splintered, the sleeve ending ragged);
  - a shoulder bitten open between the neck and the shoulder joint, the
    collarbone across torn muscle and strips hanging off its lip;
  - the scalp torn off the skull where the hair is already torn out or bald:
    bare, cracked, blood-streaked bone in a shallow wound.
  The gore is coloured per vertex and baked into the atlas like the rest: raw
  muscle at the edges going dark and wet inside, bone ivory and
  blood-stained, teeth yellowed, crusted blood at the torn edges. Fresh
  blood and flesh are wet: they are baked smooth, and the shader turns
  smooth red texels glossy (roughness 0.07, a stronger specular), so open
  wounds catch the fires and the moon in a sharp highlight instead of reading
  as dark paint. Each zombie's seed picks its gore (`palette::zombie_gore`):
  the chest or belly one in three, the jaw one in five (torn off or hanging,
  half each), the forearm one in six, the shoulder and the scalp one in four
  each, never more than two at once, so most of a horde reads as people and
  the worst stand out. Occlusion bakes the intact pieces, the gore, and the
  hanging jaw in separate rounds so none darkens another.
- **Cloth.** Black Ops III's zombies wear what they died in, hanging off
  them: torn, sagging, untucked. Every outfit is MakeHuman's garment worn to
  rags and then hung on the body by Blender's cloth solver
  (`tools/blender_zombie_cloth.py`, on the soldiers' `tools/blender_cloth.py`;
  each garment's `drape` in the zombie kits): the neckline cut down by
  `collar_on_chest` is relaxed into a smooth, rolled edge instead of the
  garment's zig-zag of faces; holes are torn through the cloth and runs of
  the hems (shirt tails, sleeve and trouser cuffs) are pulled into ragged
  strips three rows long, their texture continuing the cloth above them,
  each run tapering to a short tear at its ends (`blender_rags.taper`: a
  run's end vertices drop 15 to 40% of its length), so a strip hangs as a
  tongue rather than a square-cut block stepping the hem like a skyline;
  then the garment, subdivided once, settles in the rest pose, held only at
  the shoulder yoke, the back of the collar, and a waistband, cut 6 to 9%
  longer and wider than it was, pulled down by gravity, a second pass letting
  the hems and strips fall heavier. The collider is the same body built again
  with nothing on (MakeHuman deletes the skin under a garment) plus the
  shoes and the garments already hung. Sweaters and jackets sag off the
  shoulders and open at the front of the collar, shirts untuck and hang over
  the trousers, sleeves hang slack under the arm, trouser legs fall and stack
  over the boots, and the strips hang straight down. Each fabric has its
  own weight and stiffness (a heavy knit, work canvas, twill, denim, jersey).
  The cloth stays within 4.5 cm of the body (2 cm over the shoulders and the
  upper back, where it hangs from and a player looks down on it), the strips
  excepted, inside the
  soldiers' hit zones that zombies share, and the settled cloth is decimated
  to a little under the triangles the garment had. Small separate pieces of
  a garment (pockets, flaps) ride along with the cloth nearest them, and any
  vertex the solver flings takes its neighbours' movement. Fixed settings and
  seeds: the same build gives the same cloth.
- **Rags.** On two of the bodies a plant worker's hi-vis vest is modelled
  over the dressed torso (`tools/blender_rags.py`):
  open down the front, armholes and shoulder straps, a ragged hem whose
  strips taper at their ends as the garments' do, rips, and
  two reflective bands round the body and over the shoulders, the
  fluorescent cloth gone grimy and scorched. The vest keeps its colour (the
  `vest` role is drawn on zombies and not recoloured). The clothes keep the
  colours they were baked with (the zombie kits are untinted: their atlas
  holds the garment's own colour, its blood, scorch, and dirt), and each
  zombie turns its shirt and trousers round the hue wheel without touching
  the blood on them.
- **Eyes.** A zombie's eyes burn amber, as Black Ops' zombies' do (Black Ops
  III's Shadows of Evil and The Giant: two hot points that read across a dark
  map before the body does). The eyeballs glow in the character shader, and a
  small camera-facing card sits on each one (`shaders/zombie_eye_glow.gdshader`,
  placed on the body's own eyeballs by `add_zombie_eyes` in
  `rust/game/src/character/rig.rs`): a hot core in a soft halo, pulled 3.5 cm
  toward the camera so lids and brow do not swallow it, depth tested, and
  never under about 3 pixels across, so a zombie's eyes still read at 15 to
  30 m in the dark (measured through the projection, as the tracers are:
  until 2026-11-30 its pixel size came out 10 to 40 times too small, so the
  floor never held), dimmed a little as they are drawn past their true size. Far off the two cards are held at least 7 pixels apart (at 5, two cards each about 3 pixels across still touched, and Medium's bloom ran them into one bar by a fire), each pushed out along the line between the eyes (`min_gap`, with each card's offset from the middle set by `add_zombie_eyes`), and a grown card's halo is drawn tighter, so at 15 m the pair reads as two points rather than merging into one bar. They go out when it dies. Zombies also carry a faint warm
  rim of the fire-lit sky (`palette.rs`), so a body in moonlight or shade
  keeps its silhouette.
- **Light in the dark.** A moving body takes its light from the map's light
  probes, and under Warehouse's roof those lit a zombie six to nine times
  darker than the baked floor it stood on, though its albedo was the
  floor's: in shade it drew as a black cut-out with two eyes. Each zombie's
  shader adds the missing skylight itself (`night_fill` in
  `shaders/character.gdshader`, `ZOMBIE_NIGHT_FILL` in `palette.rs`): its
  albedo lit by the moonlit sky's colour at 0.18 of its strength, more on
  what faces up, kept out of creases by the baked occlusion, and half that
  on skin (the drained skin is pale: at the cloth's share faces and hands
  read chalky, as if they glowed). In shade and
  moonlight a zombie now reads as a dim, cold figure (crop luma 10 to about
  17 of 255; the floor beside it is 50); by a fire the fire's warmth stays
  on its front (at 0.25 and a bluer sky the fill washed a fire-lit front
  toward lavender on High). It is unlit and costs a few instructions on zombie pixels.
  Black Ops III's zombies likewise stay readable in the dark beyond their
  eyes.
- **Grounded.** Every zombie has the soldiers' contact shadow
  (`scripts/grounding.gd`), and a dying one keeps it: the patch follows the
  falling body's centre of mass (`contact_point` on the rig) and widens to
  a soft round patch under the body on the floor (`contact_footprint`), so
  a zombie folding to the floor in the dark, where no light casts its
  shadow, no longer hangs in the air. Hounds have one too, long and narrow
  from forepaws to hind paws: a gallop's flight, every paw a few
  centimetres off the floor, read as floating without it. It fades as the
  hound crumbles.
- **Sound.** The OpenGameArt CC0 recordings supply zombie groans, attacks,
  and deaths. Everything else plays through hooks that wait for their files:
  one table, `SOUNDS` in `scripts/zombies_audio.gd` (with the same paths in
  the Rust callers of `audio::zombies_cue`), names each cue's Ogg under
  `res://assets/audio/zombies/`. A stem ending in `_N` is a set of numbered
  variations (`_1`, `_2`, ...). A missing file is never an error: the cue is
  silent until the file lands. A player node named after the cue, with a
  stream set, wins over the file.

| Where | Files (under `assets/audio/zombies/`) |
| --- | --- |
| HUD stings | `music/round_start`, `music/round_end`, `music/game_over` |
| Points | `points/purchase`, `points/denied` |
| Drinking (first person: cap, three gulps, the toss) | `world/drink_cap`, `world/drink_gulp`, `world/drink_smash` |
| Drink machines (on a sale) | `perks/jingle_<drink key>` |
| Crate | `crate/lid_open`, `crate/spin`, `crate/reveal`, `crate/lid_close`, `crate/laugh` (the duck), `crate/thud` (landing at a new spot) |
| Power-ups | `powerups/spawn`, `powerups/loop`, `powerups/pickup`, `powerups/expire`, `powerups/nuke` |
| Windows | `barriers/board_tear_N`, `barriers/board_nail_N` |
| Doors and power | `world/rubble` (debris), `world/door` (shutters), `world/lever`, `world/power` (heard map-wide) |
| Hounds | `hounds/growl_N` (on arrival), `hounds/bark_N` (on a bite), `hounds/lightning` (the strike) |
| Machines and last stand | `world/fence_zap`, `world/forge_whir`, `world/forge_ding`, `world/last_stand_down`, `world/last_stand_revive` |

- **Art.** Images load when they are in the project and the current look
  stays otherwise:
  - HUD (`assets/ui/zombies/`): `perks/<drink key>.png` as the drink badges,
    `powerups/<key>.png` beside a pickup's banner and for each running timer
    (the nuke's is `kaboom.png`), `round_tally_1.png` to `round_tally_5.png`
    for rounds 1 to 5, and `round_digits.png` (ten equal cells, 0 to 9) for
    later rounds.
  - The world (`assets/textures/zombies/`, through
    `scripts/zombies_art_decal.gd`): `drink_<key>_panel.png` and
    `drink_<key>_header.png` on each machine's front, `crate_albedo.png`,
    `forge_albedo.png`, and `power_switch_albedo.png` (each with its
    `_normal`) on those machines' fronts, `chalk_outline_<class>.png` over
    each wall weapon, `blood_smear_decal_N.png` and `grime_wall_decal_N.png`
    around the windows, and `barrier_boards_albedo.png` (with its normal) on
    the window boards. The machines are palette-mapped models, so their art
    goes on as decals rather than as their materials. The boards have no
    UVs, so `zombies_barrier.gd` projects the board art in each plank's own
    space (triplanar), one of its four painted boards per plank; mapped by
    UV it had drawn every plank as one flat grey texel.

The layout and lighting are described in [maps.md](maps.md).

## Tests

- **Rust.** Unit tests sit beside each rule in `rust/sim/src/zombies.rs`,
  `rust/sim/src/zombies/`, and `rust/sim/src/nav/`.
  `rust/sim/tests/nav_warehouse.rs` paths on Warehouse's real bake: every
  zone its own piece with the doors shut, every spawn reaching a player in
  every open zone for all 64 combinations of bought doors and never through
  a shut one, and the horde's search budget.
- **Godot.** The tests are `godot/tests/zombies_*_test.gd`:
  - `server`, `net`, and `local` cover the dedicated server, clients, and the
    title screen's local servers.
  - `playthrough` runs the title-screen Solo and Host Co-op routes in real
    time. The friend uses Join Server by address. The dedicated test driver
    skips breaks and clears waves so both routes can reach round 12 and
    exercise the results and restart in CI.
  - `live_input` walks, fires, reloads, knifes a zombie, and uses each
    of the six Warehouse racks through a real client, measuring the
    drink effects and verifying that each rack replenishes reserve ammo.
  - `drinks`, `crate`, `forge`, `hounds`, and `trap` cover the machines.
  - `big_cat_test` covers The Big Cat's view and effects, and
    `big_cat_net_test` its fight on the server and a client joining it.
  - `layout` checks Warehouse's plan on its collision: clearance in front of
    every machine and window, nothing overlapping, everything reachable with
    the doors open, the start room sealed with them shut, each door opening
    only its zones, and every window's approach clear for a zombie.
  - `menu` covers title navigation and joining by address.
  - `pathing` runs zombies and hounds on Warehouse's mesh with the real
    bodies: from every spawn to a player in every zone with every door
    bought, none stuck for 2 s; kept out by shut doors; and the horde's cost
    a tick.
- **Captures.** To capture the live checkpoints, run
  `CAPTURE_DIR=/tmp/zombies godot --path godot --script res://tests/zombies_playthrough_test.gd`
  on a display. The `capture_zombies_*.gd` scripts take the fixture screenshots.
  `capture_zombie_characters.gd` shoots the zombie and hound bodies in
  Warehouse's night lighting (by a fire, in moonlight, in shade; 2, 6, and
  15 m; idle, walking, running, attacking, dying; a horde of 24). Every
  zombie it stands has a fixed seed (`SoldierRig.seed`) and the horde a fixed
  scatter, so two runs, on any preset, draw the same zombies in the same
  colours and strides: an audit once read one zombie's charcoal jacket as a
  Medium regression when the High run had rolled another zombie's olive. Its
  `perf` set prints the GPU time of 24 zombies and 4 hounds on screen against
  the same views empty.

## Reference

- Black Ops III's decompiled scripts:
  - Hounds: `_zm_ai_dogs.gsc`.
  - The fence: `_zm_traps.gsc` and `_zm_trap_electric.gsc`.
  - Power-ups: `_zm_powerups.gsc`, `_zm_powerup_carpenter.gsc`, and
    `_zm_powerup_fire_sale.gsc`.
  - Rebuilding: `_zm_blockers.gsc` and `_zm.gsc`.
  - The forge: `_zm_pack_a_punch.gsc` and `_zm_pack_a_punch_util.gsc`, with
    `_zm_weapons.gsc` for the upgraded ammo cost.
  - The crate: `_zm_magicbox.gsc`.
  - Drinks: `_zm_perks.gsc` and the `_zm_perk_*.gsc` scripts.
  - Last stand: `_zm_laststand.gsc`, `_zm_score.gsc`, and `_zm.gsc`
    (`wait_and_revive`).
  - Power: `_zm_power.gsc`.
  - Alternate ammo: `aats/` and `aat_shared.gsc`.
- Hit counts with and without the health perk: the Call of Duty wiki's Black
  Ops III perk page (four hits survived, down on the fifth).
