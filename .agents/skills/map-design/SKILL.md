---
name: map-design
description: Design, build, and polish a multiplayer map (Breakwater, a new map, a layout review, an art or polish pass). Study real Call of Duty minimaps, block the plan out with tools/map_blockout, measure it, get the user's approval, then build it grey, walk it, dress it, light it, and polish it by the rules Breakwater taught us.
---

# Map design

Use this to build a new multiplayer map, rebuild or judge a map's layout, or
work on a map's art. Sections 1 to 4 settle the layout, 5 to 9 build it. The
brief for a whole new map is [docs/new-map-prompt.md](../../../docs/new-map-prompt.md).
The art can be polished later; a bad layout cannot. In November 2026 the user rejected a long three-strip city layout
(Slamcity, since cut) and a first redesign drawn the same way, then approved a
plan built from real Call of Duty maps. Work the same way.

Breakwater is the game's one multiplayer map ([SCOPE.md](../../../SCOPE.md));
the Testing Area is for practice. A new or second map needs the owner's yes
first.

## What matters most

These are guidelines to think with, not boxes to tick. The numbers later on catch
mistakes; they do not make a map good. Breakwater's plan passed every one and the
owner still found the map claustrophobic. When a number and the feel disagree,
trust the feel and say why.

**Easy to move around.** The owner's first complaint about the built Breakwater
was that they had to squeeze through small gaps to keep going. A player at full
sprint should never catch on something, slow for a doorway, or stop to work out
the way.

- Judge the space that is left after dressing, not the space on the plan. A wide
  street with things along both sides is a narrow street.
- Widen the busiest places first: doors, corners, stair heads, and where two routes
  meet. One tight spot spoils the whole lane.
- A place that feels tight usually needs something removed or a wall moved, not a
  smaller prop in the same spot.
- Give people a choice. A route with one way on feels cramped at any width; a side
  door or a view into the next space opens it up.
- Open is not empty. Cover stands apart, with room to go round either side of it.
- Low ceilings, dark rooms, and tall walls close to each other feel tight too. Let in
  sky, light, and long views where the sightlines allow.
- If it looks walkable, it is. If it is not, make it look that way.

**Every prop has a reason.** The maps before Breakwater failed on this: props
spread about to fill space. Work from the story, not the catalogue.

- Decide what each area was for and what happened to it. Then dress it as small
  scenes: a net being mended, a lorry half unloaded, a bar left in a hurry.
- Ask of each thing: who put it here, what for, and why in this spot? "It looked
  empty" is not a reason.
- Things gather where people use them and leave the floor clear where people walk.
  That is true of real places, and it is also what makes a map easy to play.
- Damage has a cause: rubble under the hole, soot above the fire, glass below the
  window.
- Take one thing away and look again. If nothing is lost, it should not come back.

**Not basic.** A plain box with a texture on it is a grey build, not a building.
Give each one a job, an age, and a history, and let its shape show them. Put the
richness in walls, roofs, ground, and edges, where it takes no room from the player.
Detail and open space are not a trade: Breakwater got better as its floors were
cleared and its walls got richer.

**Solid where it looks solid.** The owner singled this out on Breakwater: props
have good hitboxes and there are no invisible walls all over the place.

- Collision follows the shape of the thing. A gap you can see through is a gap you
  can shoot through; one big box round a lorry or a boat is an invisible wall.
- Keep what stops a body apart from what stops a bullet. Where nobody should walk but
  a shot should pass (under a hull, past the map's edge), use a blocker that stops
  only bodies (`"body"` in `tools/build_breakwater.py`).
- Anything big enough to hide behind is solid. Small dressing, weeds, and litter are
  not, so nobody catches a foot on them.
- End the map with something you can see: a wall, a fence, a drop to the sea. Never
  stop a player in the open with nothing there.
- Move something and its collision moves with it. An old blocker left behind is how
  walls of air get in.

**Things sit where they would really sit.** Put a prop down by dropping it onto the
surface under it or fixing it to the wall it hits (`put` and `wall` in
`godot/tools/dress.gd`), not by typing a height. Turn it the way it would be used,
keep it at its real size, sink rocks and rubble in, and look at it from the side as
well as the front. A chair faces its table; a shelf has its back to the wall.

**Rooms are routes, and the edge is part of the place.** A building people enter is
a way through or a position worth holding, never a dead end with furniture in it.
Past the edge the place carries on: Breakwater has the far side of the street, a
town on the hill, and ships out at sea, so it does not feel like a box.

**Easy to read.** Each building has its own colour, material, and outline, so players
know where they are and can call it out. The landmark shows from most of the map.
Keep the walls behind common fights plain enough that a player stands out.

**A real place.** It has its own colours, weather, and sound, no part mirrors
another, and there is at least one thing people will talk about.

**What a bad map looks like.** A market-town map drawn soon after Breakwater met the
same targets: about the same size, sightlines, and times to the middle. The owner
still called it a bad map. Its layout is a list of 79 blocks of cover, 64 of them
outdoors and 46 of those over head height, sized to stop people seeing and then given
a costume: a kiosk, a stall, a crashed truck, a stack of crates. Learn to spot it:

- **Cover first, reason second.** If the plan says "2.3 m block here" and the prop is
  picked afterwards to fill it, the prop looks random, because it is. Start from what
  the place would have there, then see whether it makes good cover.
- **Blocks used to fix sightlines.** When a line is too long, bend the street, move a
  building, or shift a door. A new block in the road fixes the number and spoils the
  walk. If something must stand there, use what the place would have there anyway, set
  to one side, as Breakwater does with its parked lorry and trailer.
- **Blocks down the middle.** On its minimap, pale squares dot every street and sit
  in the middle of many rooms. On Breakwater's they hug the walls and the ways are
  clear. Put your minimap beside Breakwater's and look for this before building.
- **One of everything on each side.** Two matching piers by each spawn, an L-shaped
  wall in opposite corners of the middle. It is not a mirror, but it feels like one.
- **Clean boxes in one colour.** Flat walls, square corners, and trim stuck on, mostly
  in the same tan. Little leans, sags, or has been changed since it was built.
- **A flat floor.** Height came only from upstairs rooms and stairs, and the ground
  itself had no banks, dips, or broken edges.
- **Judged by tables.** Long lists of passing measurements, and no person had walked
  it. If you are proving a map is good with numbers, go and play it.

**Better by being played.** Breakwater was not good at first. The first version was
cramped, grey, and had floating rocks and a landmark you had to jump onto. It got
good because someone walked it, said what felt wrong, and it was fixed and walked
again. Expect that, leave time for it, and find those things before the owner does.
Fixing one place can break another, so look at the neighbours too.

Walk every area at eye height, as a player, and ask: could I run through here
without slowing? Why is each thing here? Would I know where I am from one picture?

## 1. Study the references

The user wants maps that play like real Call of Duty maps. Look at real ones
first, and say what you take from each.

- Local minimaps: `~/.local/share/shooter/map-references/cod-minimaps/`.
  `by-game/<game>/<Map>.png` holds about 285 multiplayer minimaps (CoD4 to
  BO6), with `by-game/sheet_<game>.jpg` contact sheets and `index.json`. The
  first study's urban sheets are `sheet_a.jpg` to `sheet_d.jpg`.
- If the folder is missing, rebuild it:
  `uv run --with pillow tools/map_blockout/fetch_cod_minimaps.py`.
- The images are Activision's. Never commit them, attach them to a PR, or ship
  them. Describe what you take from them instead.
- [docs/map-design.md](../../../docs/map-design.md) lists which maps teach what,
  the principles below in more detail, and past decisions.

Ask the user which reference family the map should feel like (show the sheets),
unless they already said. Their standing answer for city maps: CoD4 city
blocks (Crash, Strike, District, Backlot) with BO2 compact loops (Raid,
Standoff, Slums), and two sides that are different but balanced rather than
mirrored.

Take structure, never a whole map: no map's layout, name, landmarks, or look
copied one to one, even renamed.

## 2. What the good ones share

1. A roughly square footprint (aspect 1.4:1 at most). Long strips turn every
   lane into a hallway.
2. Lanes made of many medium buildings (8 to 20 m) with streets winding
   between them, not three parallel bands. Streets form loops of different
   sizes.
3. Main streets that bend, jog, or run diagonally, so no line runs the length
   of the map.
4. Not mirrored, and not one half turned 180 degrees: the owner read every
   turned map as a mirror, however it was dressed. Each area is its own place,
   and balance comes from matched walking times and sightlines.
5. One strong central landmark with four or more ways in.
6. Two-storey buildings you can enter, overlooking streets, that double as
   cut-throughs between lanes. Each team gets a place to hold near its side.
7. Every lane has a purpose: a different engagement range (close, mid, long)
   and character.

## 3. Block it out and measure it

Write the plan with `tools/map_blockout/carve.py` (start solid, carve streets,
rooms, doors; place cover). Copy `tools/map_blockout/breakwater_2026_12.py` for
the form, not the layout: it turns off `carve.py`'s automatic twins. Then:

```sh
uv run --with numpy --with matplotlib tools/map_blockout/blockout.py <plan.py>
```

It prints walking times and sightlines, and writes `plan.png`,
`sightlines.png`, and `minimap.png`. Targets for a core map, beside what
Breakwater's approved plan measured:

| Measure | Target | Breakwater |
| --- | --- | --- |
| Footprint | 70 to 90 m a side | 84 x 74 m |
| Spawn to spawn | 75 to 90 m walk (10 to 12 s sprinting) | 82 m, 11.1 s |
| Spawn to the centre | 5 to 6 s, both teams within 0.3 s | 5.6 and 5.5 s |
| Median longest eye-height line | 32 m or less | 27 m |
| Floor that sees past 40 m | under 10% | 8% |
| Longest line anywhere | 60 m or less | 55 m |
| From a spawn area | no line into the enemy's half | longest line 38 m |

None of these measures width, so draw the ways generous from the start. What felt
right on Breakwater was about 4 m on the main ways, 2.4 m doorways, and 2 m stairs.
Go wider where a lot of people meet.

Iterate on the plan until it meets them. Fix the biggest problem each round
(the longest lines, an unbalanced spot, a lane that merges with another), not
the smallest. Fix it by moving streets and buildings, not by dropping in a block.

## 4. Show it before building it

Show the user `minimap.png` (it reads like the references) and
`sightlines.png`, with a short table against the current map, and say which
reference each idea came from. Wait for approval: a rebuild discards art, so
the layout must be settled first. Keep the approved plan in
`tools/map_blockout/`.

## 5. Build it grey, then walk it

Build the approved plan in a generator and keep its numbers. Breakwater's is the
model: `tools/harbour/plan.py` holds the shared footprints and levels, one module
per area owns its shell, floors, stairs, and collision, and
`tools/breakwater_layout.py` holds the objectives. [docs/maps.md](../../../docs/maps.md)
describes every part and the build commands.

**A second map.** The build, check, bake, rain, and `map_edit.py` tools name
Breakwater in their paths and imports (`git grep -n breakwater -- tools godot/tools`).
Make them take a map's name, with Breakwater's output unchanged, rather than
copying them. The materials, kit, vehicles, containers, plants, decals, and props
can be used on any map; the buildings are Breakwater's own.

Prove the grey map plays before any art goes on:

- `godot/tools/walk_map.gd` walks it and lists pinches, ledges nobody can walk
  onto, walls of air, and floating props. Fix what is on a way people take. It also
  lists harmless things, such as a buoy at sea or the edge of a box round a shelf, so
  go and look rather than chase the count to zero.
- The map's own versions of `breakwater_checks.py` and `breakwater_competitive.py`
  pass, for timings, sightlines, safe spawns, and hill rotations.
- `godot/tests/map_routes_test.gd` reaches every objective from both spawns, and
  `godot/tools/bot_bench.gd` plays whole bot matches in all three modes.
- The main route onto the landmark is a walk, never a jump. Every stair and
  ramp leads somewhere worth going.

## 6. Dress it

The owner's words for Breakwater: photorealistic, no prop spam, everything belongs,
lived in, overgrown, colourful, never mirrored. What suits another place may differ;
the reasons do not.

- **Place by eye.** Put props in with the open editor (`tools/map_edit.py`,
  `godot/tools/dress.gd`) and look at each group from eye height. Positions set
  blind in code are how the old map got props in the middle of rooms.
- **Dress in small scenes,** each with a reason (see [above](#what-matters-most)).
  Walk the route again after each area and take out what narrows it.
- **The centre stays open.** Breakwater's trawler deck was cleared of its winch,
  hatch, and boxes, because people need room to move there.
- **Colour comes from the place:** painted fronts, doors, boats, signs, plants.
  Give every building its own colour and material, so it is also a callout. Check
  a contact sheet for grey before the owner does.
- **Break up big walls** with openings, plaster fallen off to brick, painted
  signs, pipes, leaks, and plants. No wall is one texture end to end, and no
  poster or decal repeats within sight of itself.
- **Height comes from the ground:** rock banks, ramps, sunken floors, and broken
  slabs, not steel stairs standing in the open. Damage is many small craters
  (Breakwater's are 3.2 m across at most), not one big one.
- **Seat everything.** Rocks sink into the ground, wall plants touch the wall, and
  nothing floats.
- **Sound and weather** belong to the place: one low bed, then local sounds with a
  source you can see. Weather changes no rule, movement, or line of sight.
- **One small thing people remember,** such as Bernard, the harbour cat.

## 7. Light it, and look at the real thing

Judge colour only in the game's own capture (`just capture`, or the
[map viewer](../../../docs/map-viewer.md)) after a bake and an import. The editor's
light is not the game's, and a stale lightmap or import shows wrong colours.

- Rooms need lamps that reach the walls and ceiling, not only the floor.
- After each bake look for black: undersides, roofs seen from above, plants
  standing off a wall, and inside-out meshes all baked black on Breakwater.
- Vertex colours stop at 1. A tint brighter than its material's mean is cut off,
  which turns warm colours green (`tools/harbour/tints.py`).
- The bake fills video memory. Close the editor and other GPU work first.
- A full bake takes about ten minutes, so bake once a round, not once a change.

## 8. Polish in rounds

Each round: look at every area and every lane from eye height in final light, walk
the map again, play bot matches, list what is wrong worst first, fix it, look
again. Use fresh eyes, an agent that has not worked on that area, with the pictures
and the owner's wants. Stop when a round finds nothing a player would notice, not
after a set number of rounds.

If agents share the work, give each one area's files, one shared editor, and one
queue for GPU work. Recheck the whole map after merging their work: a trailer
moved in one lane broke another lane's timings.

Measure frame time after the grey build and after each round
([docs/performance.md](../../../docs/performance.md)). Breakwater, at about 1.1 million
triangles, was only measured when it was finished, and is estimated over its
GTX 1060 budget. Its easiest savings were flat lettering in place of raised, and
no sun shadows from small props.

## 9. Finish it

A map is done when the whole game knows it: `godot/scripts/maps.gd`, its look in
`godot/scripts/looks.gd`, its minimap and map card, the title backdrop if it is the
played map, and the match opening from every start spawn
(`godot/tests/capture_intro.gd`). Update `docs/maps.md` with the Call of Duty
references, `SCOPE.md`, and `godot/assets/CREDITS.md`, add its layout tests to CI,
and land it with the [ship-pr](../ship-pr/SKILL.md) skill. Tell the owner what is
unmeasured or still plain.
