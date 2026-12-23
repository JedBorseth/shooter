# Domination

Two teams fight over three flags, A, B, and C (`--mode dom`,
`rust/sim/src/domination.rs`), by the rules the Call of Duty League played it
with: Modern Warfare competitive rules v1.6
([where they come from](modes.md#where-the-rules-come-from)). What those leave
out follows Black Ops 2.

## Rules

| Rule | Here | Call of Duty |
| --- | --- | --- |
| Flags | Three: A by team 0's spawn, B in the middle, C by team 1's | Same in every game since Call of Duty 4 |
| Capture | Stand in a flag's circle for 10 s (`DominationRules::capture_seconds`) | 10 s in the competitive rules, and in Call of Duty 4 and Black Ops 2 (`dom.gsc`) |
| More capturers | Each extra teammate adds one person's speed: 2 take 5 s, 3 take 3.3 s, 4 take 2.5 s | "Objective Scaler x4" in the competitive rules; the scripts' use rate is the number of claimants (Call of Duty 4 and Black Ops 2 `gameobjects.gsc`) |
| Enemy flags | Two steps: 10 s to neutralise (`neutralize_seconds`), when it stops scoring for its owner, then 10 s to capture, so 20 s alone and 5 s for four | Neutralise is on in the competitive rules. They give no time for the step; as long as a capture is this project's reading |
| Contested | Both teams in the circle: the capture stalls and keeps its progress | Same ("progress is stalled until only one team is left on the flag", Modern Warfare beta notes, 2019) |
| Leaving | The capturing team walking out, or the owners stepping on, starts the step under way over; a flag already neutralised stays neutral | Same in Black Ops 2; Black Ops 3 onward lets progress decay slowly |
| Team score | Every 5 s, a point per owned flag (`point_seconds`) | Same: one point per flag every five seconds |
| Win | Most points after both halves; there is no score limit | Same in the competitive rules |
| Time limit | Two halves of 6:00, each with its own clock | 6:00 a half in the competitive rules |
| Respawn | 5 s | 5 s in the competitive rules |
| Halftime | When the first half's clock runs out the teams swap sides, every flag goes back to neutral, and everyone respawns at their new side; the score carries over (`DominationState::halftime`), and the match moves to its second half (`tdm::Period::SecondHalf`) | Sides switch at the half in the competitive rules; neutral flags as in Black Ops 2's second round |
| Draw | The team ahead when the clock runs out wins; level is a draw | Same in Black Ops 2; overtime belongs to later games |

Flags are circles 3.5 m in radius and 4 m tall
(`DEFAULT_RADIUS`; Black Ops 2's flag triggers are about 120 to 160 units).
Feet up to 0.5 m below the floor still count, for uneven ground. Only living
players count. In the lobby's warm-up flags change hands for practice but
score nothing; they stop through the countdown and the results.

Kills score nothing for the team.

## Player score

| Award | Points | When |
| --- | --- | --- |
| Flag Captured (medal) | 150 | Standing in the circle when the team takes the flag; every capturer gets it |
| Flag Defense | +50 on the kill | A kill with the killer or the victim on or within 5 m of a flag the killer's team owns |
| Flag Assault | +50 on the kill | The same near a flag the killer's team does not own (neutral or enemy) |

Captures and defences count on the scoreboard (`ScoreState::captures`,
`ScoreState::defends`). Black Ops 2's exact score values could not be
confirmed from a source; these follow this project's Hardpoint and Capture
the Flag scale (a kill is 100).

## Spawns

A team spawns in the area nearest the flags it owns: behind its home flag at
the start, and still there when it holds only B or nothing. A team that takes
the enemy's home flag and loses its own flips the spawns, as in Call of Duty.
The rules are in [spawns.md](spawns.md).

## Bots

Bots play the objective (`domination::bot_goals`, `NetServer::dom_objectives`):

- The two nearest bots run back to stop an enemy capture of a flag their
  team owns.
- A bot within 6 m of the edge of a flag its team does not own takes it,
  whatever else it was doing.
- With no flag (a half's start), one bot takes the home flag and everyone else
  goes on to B.
- With one flag, three bots in four go for the nearest flag the team does not
  own and one goes behind the enemy for the next.
- With two flags, half the team guards them, the front line first, and half
  pushes the enemy's last flag, so the enemy has to defend it.
- With all three flags, everyone guards.
- Within 8 m of its flag a bot holds a spot inside the circle (a new one
  every 4 s); further away it hunts its way there, fighting what it meets.

Black Ops 2's bots (`bot_dom_think`) are the base: a bot at a flag it does not
hold takes it, the rest go for the nearest flags they do not hold, and a few go
back when one is being taken. Pushing the last flag is what teams do. See [bots.md](bots.md).

## Network

The server decides every capture. It sends the map's flags on joining
(`GameEvent::DominationFlags`) and every flag's owner, claim, progress,
contest, and capturer count whenever any of those but the progress changes
(`GameEvent::Domination`). Clients run a capture on at its known speed
between events (`NetClient::domination_info`).

## On screen

`godot/scripts/net/domination_view.gd` and the match bar
(`godot/scripts/net/match_state.gd`):

| Piece | Where | What |
| --- | --- | --- |
| Flags | Under the clock, in the match bar | A, B, C as lettered hexagons in the owner's colour (sand while neutral, flashing between the two sides while contested), with a ring filling round each in the capturing side's colour |
| Your capture | Under the flags | In a circle: CAPTURING B (NEUTRALISING B for the first step on an enemy flag), B CONTESTED, or LOSING B, over a bar filling with the capture |
| Markers | Over each flag | The same hexagon with CAPTURE or DEFEND over it and the distance under it; off screen, held just inside the screen's edges with an arrow toward the flag (`ui/objective_marks.gd`); none for the flag you stand in |
| World | Each flag | The circle as a flat line on the ground in the owner's colour |
| Calls | Under the match bar | WE TOOK B, WE LOST B (neutralised), ENEMY TOOK B, and B NEUTRALISED, each with a short chime; command calls it over the radio when your team holds all three ([audio.md](audio.md#voice-and-battle-chatter)); the match HUD calls HALFTIME ("Switching sides") for the second half ([modes.md](modes.md)) |
| Scoreboard | Tab | Captures and Defends columns |

Call of Duty shows the same pieces: the flags' state by the score, a world
icon over each flag, a bar while you capture, and the announcer's "we've
taken / we've lost" lines. The hexagons are drawn in code, not its icons.

## Maps

A map marks its flags with `Node3D` children of a `DominationFlags` node,
each placed at the circle's floor centre, with a `label` metadata (A, B, C)
and an optional `radius` metadata. As in Call of Duty, A and C sit near
each team's spawn and B in the middle:

| Map | A (team 0's side) | B | C (team 1's side) |
| --- | --- | --- | --- |
| Breakwater | Market Lane, between the fish market and the net loft | The hard, by the dock's south end | Freight Lane, between the cold store and the boat shed |
| Saffron | Depot street, below the hotel's balcony | The caravanserai's courtyard, by the well house | School street, below the police post's balcony |

Breakwater's are in `DOM_FLAGS` in `tools/breakwater_layout.py` (3 m circles; A
and C are as far from their teams' starts as each other).

Saffron's are in `DOM_FLAGS` in `tools/saffron_layout.py`. The two sides are
different streets, so A and C are matched by time, not mirrored.

Maps without flags get three between the teams' spawns
(`domination::fallback_points`): on the line between them (A at 22%, B at
50%, C at 78%) when the sides are at least 40 m apart, otherwise across the
middle 13 m apart (the testing arena).

Not built yet: an announcer and a flag pole model at each flag; see [TODO.md](../TODO.md).
