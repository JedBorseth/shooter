# New map prompt

Fill in the brief, paste the whole block into a new thread, and an agent builds a
map the way Breakwater was built. The fuller guidance is in the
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
start to finish, then docs/map-design.md and docs/maps.md. Reuse Breakwater's tools
and materials, not its buildings or its layout.

WHAT MAKES A MAP GOOD
These are guidelines, not a checklist. Use your judgement: a map can pass every
check and still be dull, cramped, or fake. If a number and the feel of the map
disagree, trust the feel, and tell me why.

It is easy to move around. This matters most. I should be able to sprint, slide,
and turn a corner at full speed without catching on anything or thinking about my
feet. Lanes feel open, with a choice of where to go next, and two players can pass
or fight in them. No lane should squeeze down to a small gap to carry on. Doors,
stairs, and corners on busy routes are generous. If a place looks as though you can
walk there, you can, and getting onto the landmark is a walk, not a jump. Things
piled up at the sides make a wide street feel narrow, so look at the space that is
left, not only the plan. Open does not mean empty: there is always cover to move
to, and room to get round it.

Everything has a reason to be there. Before you place a prop, know who put it
there, what they were doing, and why it is in that exact spot. A crate belongs by
the door it was unloaded at. A bench has the tools of the person who worked at it.
Rubble lies under the hole it fell from. Think in small scenes that tell you what
the place was, not in single objects spread around to fill space. If you cannot
give a reason, leave it out. A clear floor is better than a random barrel. Nothing
stands in the middle of a room or a route unless it is cover somebody will use, and
even then it has to belong. Never draw a block to cut a sightline and then dress it
up as a crate, a kiosk, or a crashed truck: bend the street or move the building
instead. If taking something away changes nothing, take it away.

It is solid where it looks solid. Hitboxes follow the shape of the thing, so if I
can see through a gap I can shoot through it. No invisible walls: whatever stops me,
I can see it. Small things on the ground never catch my feet. The map ends at a wall,
a fence, or a drop, not at nothing.

Things sit where they would really sit. Nothing floats, sinks in by mistake, or
pokes through a wall. Everything is its real size, faces the way it would be used,
and rests on what is under it. Check it from more than one side.

It is not basic. A box with a texture on it is not a building. Every building was
built for a job, in its own time, from its own materials, and then changed, mended,
and damaged. Show that in its shape: roofs, openings, ledges, pipes, signs, wear.
Break up big plain walls. Do not repeat a texture, a poster, or a room. The ground
has as much going on as the walls, but stays smooth to run on. Put the detail in
the walls, roofs, ground, and edges, where it costs nobody any room.

It feels like a real place. It was lived in, then something happened to it, and
time has passed. It has its own colours, not grey, its own weather, and its own
sounds. No part is a mirror of another, so you always know where you are from what
is around you. Buildings you go into lead somewhere, and past the edge of the map
the place carries on. Height comes from the place itself: slopes, rock, upper floors,
broken ground. No stairs to nowhere and no walls without a purpose.

It is good to play. Every lane has its own kind of fight and is finished as well as
the middle. The middle is worth fighting over and has several ways in. It works for
Hardpoint, Domination, and Search and Destroy, with bots, and is fair to both sides.

HOW TO JUDGE IT
Place things in the map editor by looking, never blind from code. Keep walking the
map from eye level, with the game's own lighting, and ask of every spot: could I
run through here without slowing down? Why is each thing here? Would I remember
this place? Does it look like someone made it, or like it was filled in? Fix what
fails, and take things out as readily as you put them in.

SHOW ME TWICE BEFORE YOU GO ALL IN
1. The plan, before you build: the minimap beside Breakwater's, where people will fight, where the
   spawns and objectives go, the story of the place, and which Call of Duty map each
   idea came from.
2. The first look, before you dress the whole map: a plain version that is already
   good to run around, with the landmark and one stretch of each side lane finished,
   in pictures from eye level.

After that, keep going without asking. Polish in rounds: walk it, play bot matches
on it, look at it with fresh eyes, fix the worst things, and repeat until you find
nothing a player would notice. Send me a few words and a picture as you go.

DONE MEANS
- You would be proud to show it next to a real Call of Duty map.
- The checks and tests in the skill pass, and it runs smoothly. If you could not
  measure that on the reference card, say so.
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
