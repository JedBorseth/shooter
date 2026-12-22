# Multiplayer modes

Every multiplayer mode, the match flow they share, and how players score.
Domination ([domination.md](domination.md)) and Search and Destroy
([search-and-destroy.md](search-and-destroy.md)) have their own pages, as do
spawns ([spawns.md](spawns.md)) and killcams ([killcam.md](killcam.md)).

The rules live in `rust/sim` (`tdm.rs` for the modes, match clock, periods,
and spawns; `score.rs`, `hardpoint.rs`, `domination.rs`, `snd.rs`). The dedicated server runs them
(`rust/game/src/net/server.rs`) and clients draw what it sends.

## The modes

| Mode | `--mode` | Win | Default limit | Clock | Respawn |
| --- | --- | --- | --- | --- | --- |
| Hardpoint | `hardpoint` | Points | 250 | 10 min | 3 s |
| Domination | `dom` | Points | 200 | 10 min, two halves | 3 s |
| Search and Destroy | `snd` | Rounds | 6 | none (1:45 rounds) | none in a round |

Team Deathmatch (`--mode tdm`, first to 75 kills or 10 minutes) is a rule set
for tests and measurements, not a mode players choose: it has no objective, so
a test of movement, weapons, or netcode runs on it. No menu offers it.

Servers take `--score-limit N` (0 keeps the mode's), `--time-limit MINUTES`,
and `--rounds N` (Search and Destroy), all parsed in
`godot/scripts/net/bootstrap.gd`. The title screen starts each mode with its
own limits; it asks only how well the bots play
(`godot/scripts/match_options.gd`). Search and Destroy needs a map with charge sites
(Breakwater).

A server accepts up to 12 players (bots are not connections). A new player joins the
smaller team (ties go to team 0 for humans and team 1 for bots,
`tdm::assign_team`). With `--bots N` and a bot skill, bots fill the server
to N + 1 players and each human who joins takes a bot's place.

## Match flow

A match goes through four phases (`tdm::Phase`), which the server sends in
`GameEvent::Match`:

1. **Lobby.** Players join, pick a class, and can run and shoot, but nothing
   scores. The clock reads WARM-UP. The class menu (L, or D-pad up) opens on
   joining and holds the Ready button; the match counts down once every
   human is ready. `--auto-start` skips the ready-up, and a match started
   from the title screen readies its one player at once.
2. **Countdown.** 5 s. The banner reads MATCH STARTS IN N with the mode and
   its limit ("Hardpoint", "first to 250 points").
3. **Playing.** Scores and clocks count. The first to the limit
   wins; when the clock runs out the leader wins, and level is a draw.
4. **Ended.** 15 s of results: VICTORY, DEFEAT, or DRAW, and the final
   killcam first. Then the next match counts down by itself; only a server's first
   match waits for ready-ups.

When every human leaves, the server goes back to the lobby and resets the
map's props.

### Periods

Every match has a period (`tdm::Period`), sent with the match state:
regulation, the second half (Domination), or overtime (Hardpoint). Overtime
is untimed: the server ends it once the mode's condition lapses, and the
clock reads OVERTIME. The match HUD calls each new period in the middle of
the screen: HALFTIME ("Switching sides") or OVERTIME with what it means for
us ("Stay in the zone", "Clear the zone to win").

### Stings

`godot/scripts/net/match_stings.gd` plays a sting when a match goes live,
its result (win, loss, or draw), a warning at 30 s left (not in Search and
Destroy), and in Search and Destroy each round's start and result.
Halftime reuses the round-start sting and overtime the time warning. There
is no announcer.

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

Points show as one "+N" just above the crosshair that adds up awards coming
close together, with headshots, distance bonuses, and objective ticks as
small lines under it; the rarer awards are medals along the top centre with
their own drawn emblem, their name, and a chime (`Award::is_medal`, `godot/scripts/score_feed.gd`). A suicide, a fall,
or a teamkill scores nothing.

## Hardpoint

| Rule | Here | Call of Duty |
| --- | --- | --- |
| Zone | One live zone; a team alone in it scores a point a second; contested or empty scores nothing | Same in every Hardpoint since Black Ops 2 |
| Rotation | Every 60 s to the next zone in the map's fixed order, wrapping around; the new zone starts neutral | 60 s in Black Ops 2 onward public play and the competitive rules; zones go in a fixed order players learn |
| Limit | 250 points or 10 minutes | 250 points; Black Ops 6 public play |
| Overtime | When the clock runs out while a team that is not ahead has a living player in the live zone (holding or contesting), play goes on. The zone keeps scoring and rotating. Overtime ends the moment no team that is not ahead stands in the zone; the team ahead then wins (a draw if level). A trailing team holding the zone alone can score past the leader and win | See below |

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
| Breakwater | Loading Rack, Pump House, Blend Shed, Compressors, Fire Pumps |

A map without `Hardpoints` gets one zone halfway between the teams' spawns.
When a zone goes live both teams' spawns move to the area nearest it on their
side ([spawns.md](spawns.md)).

**Overtime.** This is the project's rule ("overtime when the trailing team
is in the zone at the buzzer"). Call of Duty's public Hardpoint ends at the
buzzer, and the official mode guides for Modern Warfare III and Black Ops 6
describe no Hardpoint overtime, so the details follow the rule's plain
reading: holding and contesting both keep it alive, and it has no clock of
its own. `hardpoint::overtime_holds` decides it;
`NetServer::hardpoint_overtime` starts and ends it.

**On screen** (`godot/scripts/net/hardpoint_view.gd`): the zone's outline
and a low wall of light in the holder's colour; a marker with its distance
and CAPTURE, DEFEND, ATTACK, or CONTESTED; a strip under the score block
with the zone's name, the time to the move, and who holds it; calls
(HARDPOINT ONLINE, WE HAVE THE HARDPOINT, ENEMY HAS THE HARDPOINT,
HARDPOINT CONTESTED, HARDPOINT LOST, HARDPOINT MOVING IN N); and in the last
10 s a dim NEXT marker on the next zone.

**Bots** rotate early: 12 s before a move, a third of a team's bots head
for the next zone while the team holds the live one, half when it does not
(`hardpoint::bots_rotating`). Black Ops 2's bots wait for the move; players
do not. See [bots.md](bots.md).

## Calls across modes

Every mode calls the same moments the same way: the countdown banner names
the mode and its limit, the match HUD calls halftime and overtime from the
period, Search and Destroy's round results use the same banner, and the
result is VICTORY, DEFEAT, or DRAW with its sting.
