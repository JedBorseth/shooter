# Bots

Bots fill matches, so most games are played against them. They play the way
Black Ops 2's Combat Training bots do: through the same `PlayerInput` a
client sends, by the same rules, with a difficulty that changes how well they
see, react, aim, and use their kit, never what they are allowed to do. Every
bot runs on the dedicated server.

Code:

- `rust/sim/src/bot.rs`: skill levels, the aim model, grenade throw planning,
  running from frags, flash blindness (engine free).
- `rust/game/src/net/bots.rs`: the server's bot brain (`BotBrain`):
  perception, navigation, fighting, cover, grenades, and the
  navigation bake (`BotNavigation`).
- `rust/game/src/net/server.rs`: bot spawning and team fill, classes,
  and each mode's objectives (`bot_objectives` and the
  functions it calls).
- Mode rules, engine free: `rust/sim/src/snd/bots.rs` (Search and Destroy
  round plan, kept tick to tick by `rust/game/src/net/snd_plan.rs`),
  `rust/sim/src/domination.rs` (`bot_goals`), `rust/sim/src/hardpoint.rs`
  (`bots_rotating`).

## Reference

Black Ops 2's multiplayer bot scripts (`maps/mp/bots/_bot.gsc`,
`_bot_combat.gsc`, `_bot_loadout.gsc`, and one per mode: `_bot_sd.gsc`,
`_bot_dom.gsc`, `_bot_koth.gsc`), from the decompiled T6
scripts. Distances convert at 1 unit = 2.54 cm. The scripts are a reference
for rules and numbers only; nothing is copied.

## Starting bots

| How | What |
| --- | --- |
| Title screen | **Bot difficulty**, one for both teams, remembered for next time. Bots fill the empty places, four a side. |
| `--bots N --bot-skill easy\|normal\|hard` | A dedicated server with N bots (at most 8). Each player who joins takes a bot's place, and a bot comes back when a player leaves; teams stay even (`tdm::balance_bots`). |

Bots are named "Bot 1", "Bot 2", and so on. Without `--bot-skill` the bots
are scripted test bots that strafe and fire bursts and hurt nobody unless
`--bot-damage` is set.

**Loadouts.** Each life a bot takes one of the six default classes, as Call
of Duty's bots do, with its primary swapped for any weapon of the same class,
its sidearm for any secondary, and one perk from each tier
(`class::bot_class`), all from the
[offered items](create-a-class.md#restricted-items).

## Difficulty

Black Ops 2 has four levels (`bot_set_difficulty`); this game has three
(`Skill::params`):

| Black Ops 2 | Reaction | Aim error, and how long it takes to settle | Field of view | Grenades |
| --- | --- | --- | --- | --- |
| Recruit | 1200 to 1600 ms | 0.76 m, 3.5 s | 50° | never (`bot_AllowGrenades 0`) |
| Regular | 600 to 800 ms | 0.51 m, 2 s | 70° | yes |
| Hardened | 400 to 700 ms | 0.38 m, 1.5 s | 100° | yes |
| Veteran | 40 to 70 ms | 0.05 m, 0.1 s | 160° | yes |

| Ours | Easy | Normal | Hard |
| --- | --- | --- | --- |
| Reaction (first sight to first shot) | 1.2 s | 0.8 s | 0.6 s |
| Sees as far as | 25 m | 32 m | 40 m |
| Field of view | 70° | 85° | 100° |
| Fastest turn | 110°/s | 140°/s | 180°/s |
| Aim error on first sight, shrinking by | 10°, 0.9/s | 8.5°, 1.1/s | 7°, 1.4/s |
| Settled aim still wanders by (`wander`, `sway`) | 0.7 m and 1.6° | 0.55 m and 1.2° | 0.5 m and 0.9° |
| Trails a target crossing at 1 m/s by (`tracking`) | 0.14 m | 0.11 m | 0.08 m |
| Aims at the head, per engagement, for the first 1.5 s | never | never | 10% |
| Fires within | 5° | 4° | 3.5° |
| Automatic bursts, pause | 0.3 s, 0.8 s | 0.35 s, 0.6 s | 0.45 s, 0.45 s |
| Takes a grenade chance | never | 20% | 30% |
| Cooks frags | no | to 0.2 s past reaching | to 0.05 s past reaching |

Easy, Normal, and Hard follow Recruit, Regular, and Hardened. There is no
Veteran. The owner found the first tuning far too good ("they basically have
aimbot") and asked for three things: Hard about where Easy had been, more
misses than hits at every skill, and no kills from across the map. So the sight
ranges are ours, not Black Ops 2's, and a bot's aim never settles fully.
Easy also never takes cover, patrols to the minimap,
aims round corners, knifes, or throws smoke.

## Awareness

- **Sight**: an enemy within the skill's range (25, 32, or 40 m), inside the
  field of view, with a clear line from the bot's eye to their chest, or
  failing that to their head: someone behind a low wall is still seen. The
  chest is found in every stance (`bot::torso`), so lying down hides nobody in
  the open. Smoke blocks it, several clouds counted together
  ([weapons.md](weapons.md)); glass (colliders tagged
  `surface = "glass"`) does not, up to three panes, and is no cover.
  Perception runs every 6 ticks, spread over the bots. The current target
  wins near ties, so bots do not flick between targets.
- **Being shot**: the attacker is noticed whichever way the bot faces, and
  for 2 s the bot turns toward where the shot came from.
- **Footsteps**: an enemy within 7 m is noticed whichever way the bot faces,
  scaled by Dead Silence and the bot's own Awareness (`perk::heard`). Steps
  heard through a wall or round a corner turn its eyes that way for 2 s;
  crouched steps are too quiet.
- **Minimap**: bots read the minimap a player on their side sees
  (`shooter_sim::radar`: unsuppressed fire for a few seconds). As Black Ops 2's
  `bot_update_patrol` (512 units, every 5 to 10 s), Normal and Hard bots
  patrol toward the nearest dot within 60 m: at once inside 13 m, otherwise
  every 5 to 10 s, giving up after 6 s. Every skill turns its eyes to a dot
  or heard steps within 20 m while walking, 40 m while guarding.
- **Memory**: a bot hunts the spot where it last saw an enemy for 4 s.

## Fighting

- **Aim**: the view turns toward the target no faster than the skill's turn
  rate, off by an error that shrinks the longer it watches, and fires only
  after the reaction time and within the fire cone (`bot::Engagement`).
  It aims at the middle of the body, eye height over 1.6 as Black Ops 2's
  `bot_update_aim`; at a target lying down, at the chest behind the head.
  Settled, the aim still drifts round that point and trails one running across
  (`Engagement::aim_off`), so no skill hits with more
  than about a quarter of its shots in a match.
  A head is only aimed at when it is all that shows, or by one Hard fight in
  ten.
  Automatic weapons fire in bursts; semi-automatics and burst weapons are
  tapped no faster than a person pulls a trigger (slower on Easy).
- **Movement**: it strafes, changing direction every 0.6 to 1.5 s, closes on
  targets past 22 m, and backs off inside 4 m (not with a shotgun). It aims
  down sights past 12 m (not with a shotgun), and sometimes crouches against
  targets past 18 m.
- **Knife**: above Easy, a bot in arm's reach of an enemy goes for the knife in
  about one fight in five, and lunges with an empty magazine
  (`bot::knifes`). The rest of the time it shoots.
- **Empty gun** (`bot::empty_gun`): within 15 m it draws the other gun rather
  than reload, farther off it reloads, and with no rounds left at all it runs
  in with the knife. Out of a fight it goes back to its primary
  (`bot::changes_gun`).
- **Friendly fire**: a bot holds its fire, and its knife, while a teammate
  stands in the line to its target or in the bot itself
  (`bot::line_of_fire_clear`), and does not shoot back at a teammate who hit
  it. It throws no frag that would catch a teammate where they stand or where
  they are running (`bot::blast_spares`). It calls the frag to its team as it
  pulls the pin (`FragOut`): they leave the blast, or stop short of it. A
  cooked frag goes off as it lands, too late to run from. It does not cook
  with a teammate within the blast's reach: shot with the frag in hand, it
  drops it there. On the bench the first two took six hard matches from 29
  teamkills to 10.
- **Room**: players do not stop each other, so bots within 1 m of a teammate
  step apart (`bot::make_room`).
- **Trades**: a teammate killed within 18 m turns a bot on the killer: it
  looks and heads to where the shot came from
  (`BotBrain::on_teammate_killed`).
- **Hard only**: a bot sprinting into an enemy 5 to 14 m away slides into
  the fight. Within 15 m, in its first second of a fight, each strafe change
  drop-shots (goes prone, firing) three times in ten; once prone it fights
  on prone, still and aimed (a crawl puts the gun away), for 3 s at most.
  Otherwise each strafe change crouches it half the time. Black Ops 2's bots
  go prone only to plant, defuse, and hold a flag; the owner asked for these
  on Hard.
- **Corners** (Normal and Hard): where the path turns more than about 35°
  within 4 m, the bot aims round the corner before stepping out.
- **Cover** (Normal and Hard): under 45 health and shot in the last 1.5 s,
  a bot (not one planting) runs to the nearest reachable
  spot 3.5 to 9 m away, not toward the threat, where a standing chest is
  hidden from it, popping smoke between itself and the threat on the way if
  it carries some and the threat is across a lane (below). There it crouches and reloads, for 4 s at most or until
  back to 90 health. Once its magazine is half full and its health 60, it
  stands to look over its cover for 0.7 s in every 2 s; if the threat is in
  sight then, it fights from there.

## Grenades

A bot looks for a grenade chance about once a second, and after a chance its
skill passes on, waits 2.5 s. Only one bot checks a throw against the map
each tick.

- **Frags** (10 to 28 m): at a group of enemies seen in the last second
  within 4.5 m of each other; at an enemy seen on the objective's ground;
  or at one that went out of sight 0.3 to 3 s ago where it was last seen.
- **Flashbangs** (7 to 18 m; restricted, so only if the list allows them
  again): the same objective and hiding chances, when
  the bot has no frag.
- **Smoke**: for a reason only, once a life, and one cloud a team at a time:
  after a bot starts a throw its team's bots throw no more for 25 s
  (`TEAM_SMOKE_GAP`; a cloud hangs 16 s). The reasons: a plant or a defuse
  (5 m out, toward the other side); a hill or a flag the enemy owns, with an
  enemy seen, heard, or on the minimap within 22 m of it lately; and
  breaking for cover from a threat at least 14 m off, unless the cloud would
  land on the objective's ground. On a hill or flag it goes 5 m beyond the
  edge, on the side it screens, so the ground being fought over stays clear.
  From 3 to 25 m, and not where a cloud already hangs (none within 6.5 m in
  the last 12 s, as `bot_combat_throw_smoke`). Half the default classes carry
  smoke ([create-a-class.md](create-a-class.md#default-classes)), so half the bots do.

Each throw is planned over flat ground (`bot::plan_throw`: a flat throw and
a lob, frags cooked by the skill's margin so they burst on time), then
traced against the real map with a bounded number of rays: the flight must
end within 3.5 m of the target, a frag's blast must reach it, and the
thrower must be outside its own blast. Easy bots throw nothing, as Recruits.

Black Ops 2 for comparison: above Recruit, after losing an enemy a bot
throws its lethal and tactical where it was, half the time
(`bot_combat_think`), frags only beyond 6.5 m and flashbangs beyond 16.5 m
of itself (`bot_combat_throw_lethal`, `bot_combat_throw_tactical`).

**Being on the other end.** A bot runs from a live frag within 6.5 m whose
blast can reach it, sprinting straight away, still shooting if it has a
target. A flashbang blinds it for three quarters of the flash's length
(halved by Tactical Mask): its view wanders around where its target was and
it sprays there in bursts while backing off. It cannot see through smoke.

## Navigation

The server bakes a navigation mesh from the map's static colliders on the
world and bodies layers (what stops a player stops a bot) on its second tick (`BotNavigation::bake`; the map must be the
server's first child). The agent radius is 0.375 m with 0.125 m voxels (0.1 m
up), fine enough that a 1.4 m doorway stays open whatever the grid's
alignment; agents are 1.8 m tall, climb 0.4 m, and walk slopes to 40°. The
bake is limited to a box round every spawn, lane, and objective point, 40 m
out sideways, 20 m below, and 40 m above (`bake_area`), so far-off scenery
with collision (mountains round a map) cannot make the grid too large to
bake.

- **Lanes**: maps with a `BotLanes` node (Breakwater)
  give lines of points from one side to the other. With no objective, a bot
  follows a lane three times in four, picking the one with the fewest
  teammates on it; otherwise it heads for an enemy spawn (45%) or anywhere
  on the mesh it can walk to. The mesh also covers roofs, so a random place
  counts only when a path from the bot's feet arrives there
  (`BotNavigation::random_reachable_point`).
- **Detours**: a hunted objective over 35 m away gets a detour, once a life,
  through a random point in the middle third of the way, so attackers spread
  over the routes.
- **Paths** update every 2 s and whenever a moving goal (a carrier) moves.
  Within 2.5 m of an objective a bot walks straight at it.
- **Getting unstuck**: after 1.2 s without progress a bot jumps; if that
  fails it backs out toward the nearest point on the mesh, or any way but
  the one it was going, then plans afresh. A bot standing on a scrap of mesh
  cut off from the rest walks straight at its goal to get back on; after
  four path updates in a row find no way, it gives the goal up.

## Objectives

Each tick the server hands each bot a `BotObjective`: **run** (keep moving
through a fight), **hunt** (head there, stopping to fight; rushes like a
runner within 12 m), **hold** (guard a spot), or **use** (hold interact
there: plant or defuse). A defender chases an enemy it lost sight of only
within 18 m of its spot, an attacker within 12 m of itself, a runner never.
Each objective names its ground (a site, a flag, a zone, the charge), widened
by 9.75 m (Black Ops 2: 384 units); an enemy seen there is worth a grenade
on its own. Team Deathmatch has no objective: bots roam and hunt.

Bots with Scavenger low on ammunition (under a magazine in reserve) detour
to a Scavenger pack within 15 m unless they are running or using
something.

**Domination** (`domination::bot_goals`):

- The two nearest bots answer an enemy capture of a flag the team owns.
- A bot within 6 m of the edge of a flag the team does not own takes it
  (Black Ops 2's first rule in `bot_dom_think`).
- With no flag, one bot takes the nearest and the rest go on to B. With one,
  three in four go for the nearest other flag and one goes behind the enemy.
  With two, half guard them and half push the enemy's last flag, or all but
  one with more players alive than the enemy (`PUSH_AHEAD`). With all
  three, everyone guards.
- A flag nobody is taking is guarded from above, where a raised floor sees it
  (Overlooks, below).
- Near its flag a bot holds spots inside the circle so it captures or
  contests. Bots screen an enemy-owned flag they go for from the enemy's
  side with smoke, if an enemy is about, and frag a contested one
  (`bot_flag_grenade`).

See [domination.md](domination.md).

**Overlooks** (`BotNavigation::overlooks`): once the navigation mesh is up, the
server looks for raised places (2 m or more over the ground, up to 34 m away)
that see at least a fifth of a flag's circle or of the ground 5 m outside a
zone, and keeps the four with the best view and cover. It does one flag or
zone a tick. On Breakwater the trawler's deck sees flag B and most of C, and the
harbour office's upper floor sees flag B and the hard.

**Hardpoint**:

- `hardpoint::bot_goals` gives each bot a place. The whole team goes for a zone
  it does not hold (the first zone before it is live, too), straight there and
  running the last 14 m; with none of its team on a live zone, the nearest bot
  runs the whole way. Inside, each holds a spot and moves every 4 s, or every
  2 s while the enemy is in it too, to find them. While
  the team holds or contests the zone, one bot of three or more watches the
  ways in, from above where a raised floor sees them (Overlooks, below). Bots
  frag the enemy nearest a contested zone (`bot_hill_grenade`), and smoke
  their way onto one the enemy holds.
- The spots are places the bots can walk to: once the engine has put the
  navigation mesh on its map (`BotNavigation::joined`; it takes longer on a
  busy machine), the server tries a grid over every zone against the mesh
  (`BotNavigation::spots_in`) and warns about a zone with none.
- 15 s before the zone moves, half of a team holding it heads for the next, or
  all but one of a team that is not; for the last 5 s that one goes too
  (`hardpoint::bots_rotating`). Black Ops 2's bots only know the live zone
  (`bot_koth_think`); players rotate early, and so do ours.
- The first two to go ahead wait in the enemy's spawn by the next zone, when
  one is near enough and the enemy is not spawning in it
  (`spawn_area::Director::to_take`). If they are there when the zone goes live
  that spawn is theirs, and the enemy comes from the far side
  ([spawns.md](spawns.md#respawns)). Then they walk in.

**Search and Destroy** (`charge_objectives`, `snd::bots`), after
`_bot_sd.gsc`:

- The carrier waits with the team 14 m short of the target site. Every 2.5
  to 5 s it decides to go and plant with a chance equal to the share of the
  round gone (never under 30%, so attackers do not stall), and always once
  85% is gone.
- About three in ten of the other attackers escort the carrier, then hold
  within 6.5 m of the plant spot; with three attacker bots or more one lurks
  on the other site; the rest gather 5 m round the carrier's waiting spot,
  then push into the site as it goes to plant.
- Attackers switch sites once a round, before 60% of it is gone, when they
  see their target held (enemies seen nearby, teammates killed there count
  double) and the other is clearly quieter.
- Defenders split over the sites. When one is clearly under attack, every
  defender guarding another site rotates to it except one anchor per site.
  They frag enemies within 9.75 m of their site (`bot_sd_grenade`).
- The nearest attacker fetches a dropped charge.
- Once it is planted each living attacker holds its own post 6 to 18 m from
  it (`guard_ring`, `guard_posts`): a spot that sees the charge and the
  places round it a defuser could stand, with cover near it, on a different
  angle from the others' posts, so whoever faces one shows their side to
  another. It looks at the charge and at the way the
  defenders come by turns, turns to where a teammate was just killed from,
  reloads when nothing happens, and leaves the post by 5 m at most
  (`GUARD_LEASH`). When smoke hides the charge it sweeps bursts through it at
  chest height, as players do for a defuse they cannot see. Once no time is
  left to defuse, the attackers leave the blast.
- The defenders gather 14 m short of a planted charge and go in together, or
  with whoever is there once 19.5 s of fuse are left (`retake_now`): the
  nearest runs to defuse it and the others hunt round it. Two or more down
  they usually save instead and stay out of the blast (`saves`: 10% one
  down, 55% two, 85% three; settled again after each death, and never while
  a player on their team is alive). With too little fuse left for anyone to
  defuse they back off (`can_defuse`).
- A bot planting or defusing pops smoke 5 m out toward the other side first.
  With an enemy about (seen in the last 5 s, or heard or on the minimap
  within 25 m), a Hard bot first fakes the plant (one time in five) or the
  defuse (one in two): a 0.8 s tap, then 1.6 s watching for whoever comes to
  stop it.

See [search-and-destroy.md](search-and-destroy.md).

## Bench

`godot/tools/bot_bench.gd` plays whole bot-only matches headless on a
dedicated server in the same process and writes JSON: the winner, team
scores, every bot's kills, deaths, score, and captures, the bots' tactics
(lanes, cover, grenades, fakes), and each mode's objective log (Search and
Destroy rounds with how each ended, the site planted, and site switches;
Hardpoint zones with how soon each team arrived and how long each held it;
Domination flag ownership each second). It prints one summary line per map
and mode: score margin, kills mean and spread, K/D spread, captures, the
objective's numbers, how many shots hit, the share of kills to the head, and
tactics.

```sh
godot --headless --fixed-fps 120 --path godot --script res://tools/bot_bench.gd -- \
  --modes tdm,dom,hardpoint,snd --maps breakwater --skill normal \
  --bots 8 --matches 2 --minutes 5 --out ../bench.json
```

Maps: `breakwater`, `arena`. Each match runs to its end or for
`--minutes` of play. `--seed` (default 1) changes the bots' random choices,
and each match adds its index; use the same seed before and after a change
to compare like for like.

Four full matches a mode and skill on Breakwater with ranked rules
(2026-12-23, seeds 1 to 4, both teams at the same skill), to compare with:

| | Easy | Normal | Hard |
| --- | --- | --- | --- |
| Shots that hit, Hardpoint / Search and Destroy / Domination | 22 / 19 / 16% | 24 / 23 / 20% | 25 / 22 / 21% |
| Kills by a headshot, same order | 8 / 7 / 13% | 8 / 4 / 10% | 6 / 8 / 10% |
| Kills, same order | 629 / 211 / 577 | 832 / 206 / 597 | 1102 / 234 / 710 |
| Hardpoint, scores | 71-98, 121-73, 104-55, 111-74 | 160-171, 158-119, 137-122, 144-109 | 100-250, 229-233, 204-157, 250-240 |
| Hardpoint, each hill empty / contested | 0 to 14% / 34 to 71% | 0 to 17% / 15 to 64% | 0 to 21% / 7 to 52% |
| Search and Destroy, scores | 6-4, 6-3, 6-3, 5-6 | 3-6, 6-4, 6-5, 6-3 | 6-4, 5-6, 5-6, 2-6 |
| Search and Destroy, plants: ended by elimination, defused, detonated | 26: 10, 10, 6 | 20: 6, 10, 4 | 20: 10, 10, 0 |
| Domination, scores | 217-168, 187-198, 243-142, 188-207 | 242-153, 130-255, 139-246, 152-246 | 225-170, 148-234, 205-171, 171-233 |

Before the aim was retuned that day, Hardpoint bots hit with 34% of their
shots on Easy and 33% on Hard, where 28% of the kills were headshots.

Bot matches also drive the bandwidth bench (`godot/tests/bandwidth_test.gd`,
see [netcode.md](netcode.md)) and the CPU bench (`just cpu-bench --map
breakwater --bots 7`, see [performance.md](performance.md)).

## Tests

`godot/tests/bots_test.gd`, `bot_aim_test.gd` (how often each skill hits, how
far it sees, and that it fights a prone target), `bot_awareness_test.gd`,
`bot_equipment_test.gd`, and `bot_navigation_test.gd` (run with, for
example, `just test bots_test`), plus the unit tests in `rust/sim/src/bot.rs`,
`rust/sim/src/snd/bots.rs`, and `rust/game/src/net/bots.rs`.
