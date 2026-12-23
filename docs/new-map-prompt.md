# New map prompt

Fill in the brief, paste the whole block into a new thread, and an agent builds a
map the way Breakwater was built. The rules it follows are in the
[map-design skill](../.agents/skills/map-design/SKILL.md), so improve them there and
every later map gets them.

Only the place and the landmark have to be filled in. For any other line left
blank, the agent chooses and shows you its choice with the plan.

## The prompt

```text
Build a new multiplayer map for this game, from an empty plan to merged and
playable. It should look and play like a finished map Call of Duty would ship, and
be as good as Breakwater without looking or playing like it.

THE BRIEF
- Name:
- Place (what it is, and where):
- What happened there:
- Landmark in the middle (something you fight on, in, or through):
- Weather and time of day:
- Main colours:
- Three lanes, and how each one fights (close, mid, long):
- Buildings you can go into:
- Call of Duty maps it should feel like:
- Sounds of the place:
- A small thing people will remember (Breakwater has Bernard the cat):
- In the game: beside Breakwater / in place of Breakwater

This is my approval to add the map, so update SCOPE.md. If it goes beside
Breakwater, show me with the plan how a match picks its map: today every match is
played on one map.

HOW TO WORK
Read and follow the map-design skill (.agents/skills/map-design/SKILL.md) from
start to finish, then docs/map-design.md and docs/maps.md. Reuse Breakwater's tools and materials, not its buildings or its
layout.

WHAT I CARE ABOUT
1. Room to move. Ways between spawns and objectives are 4 m or wider, and doorways
   2.4 m. Nobody squeezes past anything. Nobody has to jump to get onto the
   landmark.
2. Nothing mirrored. Every area is a different place. It is fair because the
   walking times and sightlines match.
3. No prop spam. Everything has a reason to stand where it does. The middle has
   cover, but is not cluttered.
4. Photorealistic and colourful, not grey. No wall is one repeated texture. It
   looks lived in, worn, and overgrown where that suits the place.
5. Height that belongs: ramps, rock, broken ground, upper floors. No stairs to
   nowhere, no random walls, nothing floating.
6. All three lanes are finished to the same standard, not only the middle.
7. It works for Hardpoint, Domination, and Search and Destroy, with bots.

Place things in the map editor by looking at them, not blind from code. Judge the
look from eye-level pictures with the game's own lighting.

STOP AND SHOW ME TWICE
1. The plan, before you build: the minimap, the sightlines, the measurements beside
   the targets, where the spawns and objectives go, and which Call of Duty map each
   idea came from.
2. The first look, before you dress the whole map: the grey map walked and passing
   its checks, with the landmark and one stretch of each side lane finished, in
   pictures from eye level.

After I approve the first look, keep going without asking. Polish in rounds: walk
it, play bot matches on it, look at every area with fresh eyes, fix the worst
things, and repeat until a round finds nothing a player would notice. Send me a
few words and a picture as you go.

DONE MEANS
- It passes the layout checks, walk test, route test, bot matches, and full test
  suite.
- Frame time was measured from the grey map onward and is inside
  docs/perf/budgets.json. If you cannot measure on the reference card, say so.
- The minimap, map card, match opening, menus, docs, and credits include it.
- It is merged with every CI check passing, and you have told me what is still weak.
```

## A brief filled in

An example of how much to write, not a planned map:

```text
- Name: Kilnyard
- Place: a brick and tile works on the edge of a hill town
- What happened there: it shut years ago, then a landslide came through one side
- Landmark in the middle: a huge round kiln with four arches, open to the sky, that
  you fight through and over
- Weather and time of day: low autumn sun after rain
- Main colours: orange brick, green tile, yellow leaves, blue machinery
- Three lanes: clay pit (long), kiln yard (mid), drying sheds (close)
- Buildings you can go into: drying shed, tile showroom, engine house, foreman's house
- Call of Duty maps it should feel like: Crash and Standoff
- Sounds of the place: wind in the chimney, loose tin, crows, dripping water
- A small thing people will remember: a wall of tiles with the workers' handprints
- In the game: beside Breakwater
```
