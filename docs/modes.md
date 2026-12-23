# Multiplayer modes

Every multiplayer mode, the match flow they share, and how players score.
The game plays ranked 4v4 Call of Duty: the Call of Duty League's rules
([where they come from](#where-the-rules-come-from)).
Domination ([domination.md](domination.md)) and Search and Destroy
([search-and-destroy.md](search-and-destroy.md)) have their own pages, as do
spawns ([spawns.md](spawns.md)) and killcams ([killcam.md](killcam.md)).

The rules live in `rust/sim` (`tdm.rs` for the modes, match clock, periods,
and spawns; `score.rs`, `hardpoint.rs`, `domination.rs`, `snd.rs`). The dedicated server runs them
(`rust/game/src/net/server.rs`) and clients draw what it sends.

## The modes

| Mode | `--mode` | Win | Default limit | Clock | Respawn |
| --- | --- | --- | --- | --- | --- |
| Hardpoint | `hardpoint` | Points | 250 | 5:00, stopped while a team holds the hill | 2.5 s |
| Domination | `dom` | Points | none: most points | two halves of 6:00 | 5 s |
| Search and Destroy | `snd` | Rounds | 6, no win by two | none (1:30 rounds) | none in a round |

In every mode: four a side, 100 health, friendly fire on, no killcam on a
death ([killcam.md](killcam.md)), and kills score nothing for the team.

Team Deathmatch (`--mode tdm`, first to 75 kills or 10 minutes) is a rule set
for tests and measurements, not a mode players choose: it has no objective, so
a test of movement, weapons, or netcode runs on it. No menu offers it.

Servers take `--score-limit N` and `--time-limit MINUTES` (of the match, or of
a half; 0 keeps the mode's own), and `--rounds N` (Search and Destroy), all parsed in
`godot/scripts/net/bootstrap.gd`. The title screen starts each mode with its
own limits; it asks only which map and how well the bots play
(`godot/scripts/match_options.gd`). Search and Destroy needs a map with charge sites
(Breakwater and Saffron).

A server accepts up to 8 players (`net::MAX_PLAYERS`; bots are not
connections). A new player joins the team with fewer people
(`tdm::assign_team`; ties go to the smaller team, then team 0). With `--bots N`
and a bot skill, bots fill the server to N + 1 players, and each human who
joins takes a bot's place. After every join, leave, and team switch
`tdm::balance_bots` adds and removes bots until the sides are even, so a full
lobby stays 4 v 4 however people move. A team of four humans takes no more.

### Friendly fire

Shots, the knife, frags, and the charge hurt teammates as they hurt enemies.
A teamkill counts as a death for the victim and pays the killer nothing: no
points, no medal, no kill, and it breaks no tie. It can still be the kill that
ends a Search and Destroy round.

## Where the rules come from

- Hardpoint, Search and Destroy, and the restricted items: Modern Warfare 4
  CDL Competitive Settings V1.0, as reported by
  [neuralboost.gg](https://neuralboost.gg/blog/modern-warfare-4-cdl-rules-maps-modes-and-banned-items)
  (2026-11-19). That is a secondary source: the league's own page would not
  load.
- Domination, which the league last played in 2020: Modern Warfare competitive
  rules v1.6, as published by
  [MP1st](https://mp1st.com/news/modern-warfare-competitive-rules-v1-6).

The rules are data in `tdm::MatchRules::for_mode`, `HardpointRules`,
`DominationRules`, and `SndRules`; the restricted items are in
`godot/data/ruleset.ron` ([create-a-class.md](create-a-class.md#restricted-items)).
Where the sources say nothing, the choice is marked "this project's" below.

## Match flow

A match goes through four phases (`tdm::Phase`), which the server sends in
`GameEvent::Match`:

1. **Lobby.** Players join, pick a class, and can run and shoot, but nothing
   scores. The clock reads WARM-UP. The class menu (L, or D-pad up) opens on
   joining and holds the Ready button; the match counts down once every
   human is ready. `--auto-start` skips the ready-up, and a match started
   from the title screen readies its one player at once.
2. **Countdown.** 5 s, counted down in big numbers. A short opening plays in
   it (`net/match_intro.gd`): your squad, then over your shoulder, then your
   own eyes, beside a card with the map, the mode, your side, and what wins it.
   It costs nobody any time: it is over more than a second before the start,
   and moving, aiming, firing, or looking round ends it at once. Everyone stands at their side's
   start spawns with full health and ammo and is held still, as in Call of
   Duty's pre-match timer: you can look around, aim, reload, switch weapons,
   and change class, which applies at once. The score, the scoreboard, the
   kill feed, and the objectives start from nothing, and no grenade or smoke
   is left from the warm-up or the last match. The clock shows the time the
   match (or half, or round) will run, and in Hardpoint the bar names the
   first hill.
3. **Playing.** Scores and clocks count. The first to the limit
   wins; when the clock runs out the leader wins, and level is a draw.
4. **Ended.** VICTORY, DEFEAT, or DRAW, the final killcam, then 15 s of the
   match report: the winning side's best lined up and both teams' figures. The match stops with the result, as Call of Duty freezes
   players at game end: everyone is held still, nothing hurts, bots stand as
   they were, and the dead stay dead. Then the next match counts down by
   itself; only a server's first match waits for ready-ups. Players can ask
   for it sooner (Jump; `NetClient::set_ready`): once more than half of the
   people on the server have, what is left of the 15 s is skipped
   (`tdm::enough_ask`), never the final killcam. Bots have no say, and one
   who leaves takes their vote with them (`godot/tests/next_match_test.gd`).
   Alone against bots one press is a rematch, and Reload plays the next
   mode, on the next map when the maps take turns ([maps.md](maps.md)).

A fight leaves nothing for the next one. When a match counts down, a second
half starts, or a Search and Destroy round's freeze begins, every client clears
its map in one frame (`NetClient::clean_map`): bullet holes, blood, scorches,
brass, magazines, bodies, dropped guns, smoke, and any blast still playing. It
clears once more a moment later, when the others, who are drawn in the past,
are drawn at their spawns too. Call of Duty does the same: a round there
restarts the map, and the client then drops every mark, effect, and body it
holds (id's Quake III, which Call of Duty's engine grew from, does it in
`CG_MapRestart`). Nothing is cleared on a respawn. Bodies and guns are put by
for the next deaths rather than freed, so nothing has to be built again
(`godot/tests/clean_map_test.gd`).

When every human leaves, the server goes back to the lobby and resets the
map's props.

### Periods

Every match has a period (`tdm::Period`), sent with the match state:
regulation, or the second half (Domination). The match HUD calls the second
half in the middle of the screen: HALFTIME ("Switching sides"). No mode has
overtime: level when the clock runs out is a draw (this project's choice, as
the sources give no tie-break for a single map).

The match event also says what the clock does (`protocol::MatchClock`): ends at
a tick, or stands still with this much left.

### What the HUD reads

A client knows its match from these, and a HUD needs nothing else
(`rust/game/src/net/client.rs`, tested in `godot/tests/match_facts_test.gd`):

| Fact | Where |
| --- | --- |
| Clock, and whether it stands still | `match_info()`: `seconds_left`, `paused` |
| Half | `match_info().half`: 1 or 2 in Domination, 0 without halves |
| Side | `match_info().side`: "attack" or "defend" in a round, the home flag's name in Domination |
| Alive, and players, per team | `match_info()`: `alive`, `players` (by team, like `scores`) |
| Hill time left, and the next hill | `hardpoint_info()`: `seconds_to_move`, `active`, `next`, `holder` |
| Round | `round_info()`: `number`, `phase`, `seconds_left`, `winner`, `reason` |
| Our last death | `last_death()`: `killer`, the `health` they had left, `distance` |
| Each player's figures | `roster()`: kills, deaths, score, `damage`, `best_streak`, `shots`, `hits`, `headshots`, and the mode's own |
| Charge | `charge_info()`: `status`, the carrier, the site, and a plant's or defuse's progress |

A clock standing still goes grey behind a pause mark in the match bar, and
Domination's half shows beside its flags there and in the scoreboard's header.

### Stings

`godot/scripts/net/match_stings.gd` plays a sting when a match goes live,
its result (win, loss, or draw), a warning at 30 s left (not in Search and
Destroy), and in Search and Destroy each round's start and result.
Halftime has its own. Command speaks over the radio at 30 s left in a match, when your team holds every flag, and on a 10-kill streak; players call out the fight themselves ([audio.md](audio.md#voice-and-battle-chatter)).

## Score and medals

The server keeps every player's score (`score::ScoreState`) and sends each
award and the new totals (`GameEvent::Score`). Kills pay a flat 100, as in
Black Ops 2, with bonuses on top:

| Award | Points | When |
| --- | --- | --- |
| Kill | 100 | any kill of an enemy |
| Headshot | +50 | the killing hit was a headshot |
| Longshot | +50 | 40 m or more |
| Point Blank | +25 | 2.5 m or less |
| Collateral | +100 per extra kill | one shot killed more than one |
| Double Kill, Triple Kill, Quad Kill, Nx Multi Kill | +50 per extra kill | kills within 4 s of each other |
| N Kill Streak | +100 | every 5 kills without dying |

Each mode adds its own awards: Hardpoint's are below, Domination's and Search
and Destroy's on their pages.

Points show as one "+N" well under the crosshair that adds up awards coming
close together, with headshots, distance bonuses, and objective ticks as
small lines under it; the rarer awards are medals along the top centre with
their own drawn emblem, their name, and a chime (`Award::is_medal`, `godot/scripts/score_feed.gd`). A suicide, a fall,
or a teamkill scores nothing. These are the player's own points, for the
scoreboard; kills never move the team score.

## Hardpoint

| Rule | Here | Call of Duty |
| --- | --- | --- |
| Zone | One live zone. A team alone in it has it at once and scores a point a second; contested or empty scores nothing | Same: instant capture in the CDL settings |
| First zone | Goes live 15 s into the match (`HardpointRules::first_delay`); nobody can hold it before | 15 s in the CDL settings |
| Rotation | Every 60 s to the next zone in the map's fixed order, wrapping around; the new zone starts neutral | 60 s and a fixed order in the CDL settings; players learn it and rotate early |
| Next zone | Its marker shows 10 s before the move (`preview_seconds`) | 10 s in the CDL settings |
| Win | 250 points, or the lead when the clock runs out | 250 points, 5:00 |
| Clock | 5:00. It stands still while a team holds the zone, and runs while the zone is empty, contested, or not live yet (`HardpointState::stops_clock`). The zone's own 60 s never stop | "Paused while capturing" in the CDL settings. The source does not say what a contested zone does; running is this project's reading |
| Contest at 0:00 | The match ends there, for the team ahead. A team scoring cannot be cut off: the clock is standing still for it | This project's reading: the league lists no overtime |

**Player score.**

| Award | Points | When |
| --- | --- | --- |
| Hardpoint Captured (medal) | 100 | standing in the zone when the team takes it |
| Securing Hardpoint | 50 | every 5 s in a zone the team holds |
| Hardpoint Defense | +50 on the kill | the killer or the victim on or within 5 m of the zone, which the killer's team held last |
| Hardpoint Assault | +50 on the kill | the same, when it did not |

The scoreboard adds a TIME column: seconds spent in the live zone.

**Zones.** Each map lists its zones in rotation order under a `Hardpoints`
node: a `Marker3D` per zone, its box in `size` metadata (default
10 × 4 × 10 m), its HUD name in `label`. As on Call of Duty's maps, the
first zone is in the middle and the rotation swings from one side of the map
to the other, so neither team's spawn gets two near zones in a row.
`godot/tests/hardpoint_zones_test.gd` checks every map: four or five zones,
every move at least 16 m to a zone whose footprint does not touch the last
one's, and most of each footprint standable.

| Map | Rotation |
| --- | --- |
| Testing Area | Crossroads, The Platform, Tunnel, Target Range |
| Breakwater | The Hard, Harbour Office, Net Loft, Boat Shed, Ice House |
| Saffron | Courtyard, Spice Store, Lower Souk, Tailors, Bakery |

A map without `Hardpoints` gets one zone halfway between the teams' spawns.
When a zone goes live both teams' spawns move to the area nearest it on their
side ([spawns.md](spawns.md)).

**On screen** (`godot/scripts/net/hardpoint_view.gd`): the hill's edge as a
flat line on the ground in the holder's colour; a marker with its distance
and CAPTURE, DEFEND, ATTACK, or CONTESTED; who holds the hill and the
seconds it stays under the clock in the match bar; calls (NEW HARDPOINT,
HARDPOINT OPEN, HARDPOINT SECURED, and when it is lost); and in the last
10 s the next hill's name in the match bar and a dim NEXT marker on it.

**Bots** play the hill first and rotate early (`hardpoint::bot_goals`): from
15 s before the move, half a team that holds the zone heads for the next one,
and all but one of a team that does not. Black Ops 2's bots wait for the move;
players do not. See [bots.md](bots.md).

## Calls across modes

Every call a match makes goes through `MatchCalls`
(`godot/scripts/net/match_calls.gd`), so each mode speaks the same way: one
call at a time under the match bar, large, with a line of detail. A more
important one cuts in, news about the same thing (the hill, flag B) replaces
the old, and one that has waited 3 s is dropped rather than shown late.

| Call | Modes |
| --- | --- |
| Hill captured, lost, contested, open, moving | Hardpoint |
| Flag captured, lost, neutral | Domination |
| Bomb planted, defused, dropped, picked up, yours | Search and Destroy |
| Match point; last alive; one enemy left | Search and Destroy |
| Lead taken or lost, at most every 12 s and never for the first points | Hardpoint, Domination |
| The end in sight: 25 points to go in Hardpoint, 10 in Team Deathmatch | those |
| 30 seconds left | all but Search and Destroy |
| Halftime | Domination |

The mode views call what is theirs (`MatchCalls.say`); the rest is worked out
from the match state. `godot/tests/match_calls_test.gd` checks each.

**For sound.** `MatchCalls` (group `match_calls`) has a signal for each moment,
fired once as it reaches the screen: `intro_started`, `counted(second)` for 5
to 1, `released` as the weapons come free, `called(event, side)` with the call
and "ours", "theirs", or "", `concluded(result)` with "victory", "defeat", or
"draw", and `report_opened`.
