# Weapons

How firing, recoil, aiming, reloads, the knife, and grenades work, and the
numbers that set each weapon's identity. The rules live in
`rust/sim/src/weapon/` (the per-tick combat state in `mod.rs`, the weapon
files' shape and attachments in `def.rs`, time to kill in `ttk.rs`), the knife
in `rust/sim/src/melee.rs`, grenades and rockets in
`rust/sim/src/equipment.rs`, and the numbers in `godot/data/weapons/*.ron`
(times in seconds, angles in degrees, distances in metres). Client and server
run the same rules: spread, pellets, and recoil jitter are hashed from the
shot counter, so prediction and the server agree.

The reference is modern Call of Duty's gunplay (a recoil climb the player
pulls against, hip-fire bloom, sprint-out, a reload that can be cut once the
magazine seats) with Black Ops 2's weapon classes, roster roles, attachments,
and equipment.

## Roster

Players have 100 health. Every weapon file names its `class` (Black Ops 2's
Create-a-Class groups, which also order the class menu; [create-a-class.md](create-a-class.md)). Damage falls linearly from `near` to
`far` between the two falloff distances; rounds stop at the weapon's `range`.

| Weapon | Class | Fire | RPM | Damage (falloff m) | Head x | Mag / reserve | Reload (s) | Move | Attachments |
|---|---|---|---|---|---|---|---|---|---|
| M4A1 | Assault rifle | auto | 800 | 24 to 17 (25–50) | 1.4 | 30 / 120 | 2.1 / 2.6 | 1.0 | RD, AC, S, G, EM |
| AK-47 | Assault rifle | auto | 600 | 33 to 24 (10–45) | 1.4 | 30 / 120 | 2.4 / 2.9 | 0.97 | RD, AC, S, G, EM |
| KR-12 | Assault rifle | auto | 560 | 33 to 26 (30–60) | 1.35 | 20 / 100 | 2.5 / 3.0 | 0.95 | RD, AC, S, G, EM |
| BR-3 | Assault rifle | 3-round burst | 900 | 28 to 22 (20–45) | 1.15 | 30 / 120 | 2.3 / 2.8 | 0.98 | AC, S, G, EM |
| PDW-9 | SMG | auto | 1000 | 22 to 12 (11–25) | 1.3 | 32 / 128 | 1.9 / 2.3 | 1.05 | AC, S, G, EM |
| CQ-10 | SMG | auto | 1090 | 22 to 12 (10–18) | 1.1 | 32 / 128 | 1.95 / 2.35 | 1.05 | S, G, EM |
| LSW-6 | LMG | auto | 650 | 30 to 22 (30–60) | 1.35 | 75 / 225 | 4.8 / 5.6 | 0.88 | RD, AC, S, G, EM |
| M870 | Shotgun | pump (0.55 s cycle) | 600 | 10 pellets x 18 to 10 (10–30) | 1.2 | 6 / 30 | 0.45 + 0.5 a shell + 0.45 | 0.97 | S, G, EM |
| SG-12 | Shotgun | semi | 450 | 8 pellets x 24 to 9 (5–15) | 1.2 | 8 / 32 | 2.4 / 2.9 | 0.97 | RD, S, G, EM |
| DM-7 | Marksman | semi | 300 | 70 to 55 (30–70) | 1.5 | 10 / 50 | 2.6 / 3.1 | 0.95 | S, G, EM |
| M40 | Sniper | bolt (1.05 s cycle) | 600 | 100 | 1.5 | 5 / 25 | 3.0 / 3.6 | 0.92 | S, EM |
| M1911 | Pistol | semi | 450 | 33 to 20 (8–20) | 1.4 | 8 / 32 | 1.5 / 1.9 | 1.05 | none |
| BP-9 | Pistol | 3-round burst | 1150 | 24 to 14 (8–19) | 1.3 | 30 / 90 | 1.7 / 2.1 | 1.05 | (RD, S, EM) |
| RL-4 | Launcher | single rocket | 60 | rocket blast | | 1 / 2 | 3.2 | 0.9 | none |

Reload is tactical / empty. Attachments: RD red dot, AC ACOG, S suppressor, G
grip, EM extended magazine. The BP-9's file lists three attachments, but a
class gives a sidearm no attachment slots, so the class editor cannot fit them
([create-a-class.md](create-a-class.md)). The BR-3, PDW-9, and CQ-10 carry
their own reflex sights, so they take no red dot.

What each one is for (breakpoints worked out from the files):

| Weapon | Role | ADS / sprint-out (s) |
|---|---|---|
| M4A1 | The flexible rifle: five hits (300 ms) to about 39 m, six beyond; a straight climb with hardly any sideways kick, and the quickest of the rifles to aim | 0.24 / 0.21 |
| AK-47 | Slower and harder-hitting: four hits (300 ms) to about 41 m, five beyond, and one headshot takes a hit off. Climbs harder and hooks right then left | 0.27 / 0.22 |
| KR-12 | The long-range option: four hits (321 ms) at any range, where the other rifles need one more past about 40 m. Pays with the slowest kill of the rifles up close, a 20-round magazine, the heaviest climb, and slower handling. The AK-47 model with its furniture refinished as black polymer | 0.29 / 0.24 |
| BR-3 | Two bursts (300 ms) to about 32 m, five hits beyond, and never one burst, not even to the head: the automatics' time to kill for two well-placed trigger pulls, with two rounds of the six to spare | 0.25 / 0.21 |
| PDW-9 | The longer-range SMG: five hits (240 ms) to about 14 m, six at 15 m, nine from 25 m; forgiving on limbs | 0.19 / 0.12 |
| CQ-10 | The close SMG: five hits (220 ms) to about 11.5 m, 20 ms faster than the PDW-9, then seven at 15 m and nine from 18 m; the quickest handling and a jumpy climb | 0.17 / 0.10 |
| LSW-6 | Four hits to about 49 m, five beyond; 75 rounds, heavy kick, slow everything | 0.42 / 0.38 |
| M870 | Ten pellets: one shot to about 9.5 m, two to about 13 m; 0.55 s pump, loads shell by shell | 0.24 / 0.21 |
| SG-12 | Semi-automatic: eight pellets at 450 rpm, one shot to about 7.5 m, two (133 ms apart) to about 10 m, nothing past 30 m; an eight-round box magazine, reloaded like a rifle's. Black Ops 2's S12 (eight pellets, 30 damage to 3.75 m, 20 to 7.5 m, nothing past 15 m, 468 rpm). Ghost-ring sights | 0.26 / 0.22 |
| DM-7 | Marksman: two hits to the chest anywhere and never one, a headshot kills to about 39 m; a 2.5x scope (`ads_fov_scale` 0.45) with light sway; 10 rounds. Black Ops 2's SVU-AS (70 damage, two to kill, a headshot one, about 415 rpm); ours caps at 300 rpm so a pair is 200 ms. The M14 with a riflescope and an olive glass-fibre stock | 0.34 / 0.30 |
| M40 | One shot to head or chest at any range, through an arm in front of them too (stomach 0.9, an arm alone 0.75, legs 0.7) | 0.42 / 0.36 |
| M1911 | Sidearm: four hits (400 ms) to about 15 m, five beyond | 0.16 / 0.10 |
| BP-9 | Burst sidearm: three rounds a pull at 1150 rpm with a 0.15 s pause; two bursts (359 ms) to about 12 m, three past 19 m. Three-dot sights | 0.17 / 0.10 |
| RL-4 | Launcher: a rocket a pull, one loaded and two spare; a kill within about 4.1 m of the blast, and with a direct hit through Flak Jacket (see [Launchers](#launchers)). Black Ops 2's RPG | 0.45 / 0.38 |

## Attachments

Black Ops 2's attachments, each a point in a class. Every combination a weapon
offers is its own weapon-table variant, built at load by applying each
attachment's changes in turn (`m4+reddot+grip`; `Attachment::apply` and
`variants_of` in `weapon/def.rs`): up to three attachments, one optic at most.
The first- and third-person models show every part fitted
(`WeaponView::set_attachments`).

| Attachment | Effect |
| --- | --- |
| Red Dot | a reflex sight in place of the irons; aims 5% faster |
| ACOG | a magnified prism sight seen through its own eyepiece with a lit chevron (the view zooms to `ads_fov_scale` x 0.55, at most 0.45); aims 0.06 s slower, moves 10% slower aimed |
| Suppressor | no muzzle flash or tracers, quieter (to other players too, who hear nothing of it past 45 m), and firing does not show the shooter on enemy minimaps (`radar.rs`); damage falloff starts at 70% and ends at 75% of the distance |
| Grip | a quarter less kick (pattern and jitter) |
| Extended magazine | half again as many rounds (rounded); a magazine reload takes 0.2 s longer and seats 0.15 s later |

## Recoil

Each shot kicks the view by the weapon's `recoil.pattern` entry for that shot
of the spray (the last entry repeats), plus a trace of hashed variation
(`recoil.jitter`, at most 0.04° a shot), scaled down while aimed (`ads_scale`) and crouched or prone
(`crouch_scale`, 0.85 by default). The pattern starts over once the
trigger has rested a moment. The kick splits in two:

- **Climb** (`1 - kick_return` of it) turns the view and stays, as if the
  mouse had moved. The simulation reports it with each `CombatEvent::Fired`,
  and the shooter's client turns its look by it over a few hundredths of a
  second (`CLIMB_RATE` in `player.rs`). Pulling down against a spray holds the
  aim where the player puts it, and nothing drifts back after the trigger is
  let go.
- **Snap** (`kick_return`) is an aim offset that settles back at
  `recovery_rate` once `recovery_delay` has passed since the shot. Automatics
  return 45%, a visible bounce that settles before the next round; pistols,
  shotguns, the marksman rifle, the sniper, and the launcher return 55–70%, so
  a single shot kicks hard and settles near the target.

Patterns start light and build over the first five or six rounds, so tapping
is rewarded over holding, and each weapon drifts its own way: the AK-47 climbs
hard and hooks right on rounds 2–5 then left, the M4A1 leans a little right
then swings back left, the KR-12 climbs hardest of the rifles, the LSW-6 and
the PDW-9 bounce side to side in a fixed order.

The sideways kick is the pattern's, so it can be learned: ranked Call of Duty's
players build their M4 for
[zero horizontal bounce](https://lfcarry.com/guides/mw4-ranked-play-loadouts).
Until 2026-12-21 the variation was larger than the pattern on most guns. The
random part of the aim after a ten-round aimed spray (one standard deviation,
sideways) went from:

| | Before | Now |
| --- | --- | --- |
| M4A1 | 0.15° | 0.03° |
| AK-47 | 0.19° | 0.03° |
| KR-12 | 0.18° | 0.03° |
| BR-3 | 0.13° | 0.03° |
| PDW-9 | 0.16° | 0.03° |
| CQ-10 | 0.22° | 0.03° |
| M1911 | 0.30° | 0.04° |
| BP-9 | 0.19° | 0.03° |

`aimed_recoil_is_learnable` holds every weapon to it.

Both parts are aim, and the camera looks along the aim, so the screen centre
and the sights are always where the next round goes. The per-shot camera
punch (`camera_punch` on each `WeaponView`) only rolls the view and pulses the
zoom slightly; it never moves the centre.

## Spread and sway

- Hip cone: `spread.hip`, opening to `hip_moving` with speed and to `air` in
  the air; 0.8 x crouched, 0.6 x prone.
- Hip fire blooms: each shot adds `spread.bloom` degrees up to `bloom_max`;
  the bloom holds through a spray and shrinks at `bloom_recovery` (6 degrees a
  second by default) once the trigger rests.
- Aimed: none (`spread.ads` is 0 for every weapon). A round goes where the
  sights point.
- Every weapon drifts slightly while aimed (`spread.ads_sway`, 0.12–0.15° for
  most guns),
  0.4 x prone. Scopes (`scope` in the file: the DM-7 and
  M40) sway more, and holding breath (the sprint button while scoped) steadies
  them for `hold_breath` seconds (4 s), after which the player is winded for
  `breath_recovery` (2.5 s). Sway is part of the aim, so the sights show it
  truthfully.

## Aiming, reloads, and switches

- Aiming takes `ads_time` and works through a reload and a bolt or pump
  cycle, but not a switch. The aimed amount is eased (`ads_ease`), and the
  spread, kick scale, sway, zoom, move speed, and weapon model all follow the
  same curve.
- Reloading while aimed keeps the weapon on the target, as Modern Warfare
  (2019) does ("the weapon stays on the target"): it settles a little lower and
  farther out and works the magazine there, with a third of the hip reload's
  turn (`viewmodel::aimed_reload`). The full hip reload played from the sights
  swung the receiver through the player's eye.
- A magazine reload takes `time` (tactical) or `empty_time` (empty, which ends
  with the bolt release or charge). Its rounds count at `mag_in` seconds, when
  the fresh magazine seats; a reload cut short after that keeps them. A
  shotgun's per-round reload loads shell by shell, and firing interrupts it.
- Once the weapon is back on the shoulder (`WeaponDef::reload_ready_at`: 0.45 s
  after the seat for a tactical reload, 0.8 s for an empty one, the very end
  of a bolt action's empty reload), firing ends the reload and fires: the rest
  is only the settle into the grip. The first-person clip is back on the
  shoulder at exactly that moment and eases out when cut.
- Sprinting does not cancel a reload, and a reload can start while sprinting.
  Firing or aiming ends a sprint, and the first shot waits the weapon's
  `sprint_out_time`.
- A switch (the weapon-switch button, the mouse wheel, or 1 and 2) lowers over
  `lower_time` and raises over `raise_time`. A switch that cuts off a bolt or
  pump cycle, or an empty reload before its charge, leaves the weapon needing
  its action worked (`WeaponState::needs_cycle`): it cycles when drawn again,
  so switching never skips a cycle. Re-selecting the weapon in hand while it
  is being put away brings it back up from as far as it got.
- **First raise.** A weapon's first draw of a game or round, and a weapon
  picked up, comes up with a first raise (`Raise::First`, `first_raise_time`):
  the draw, then the action worked (a charging handle, a pistol's slide
  racked, the bolt or the pump worked), and it cannot fire until that ends.
  Later draws, and every respawn after the first, are ordinary draws. This
  follows Call of Duty's `firstRaiseAnim`, with Modern Warfare III's rule (it
  plays at the start of a game or round and on a pickup, not on every life).
  Times are Black Ops 2's for each class scaled to our faster draws: M4A1 and
  BR-3 1.1 s, AK-47 1.2 s, KR-12 1.25 s, PDW-9 0.8 s, CQ-10 0.75 s, LSW-6
  1.7 s, M870 1.35 s, SG-12 1.3 s, DM-7 1.3 s, M40 1.4 s, M1911 0.8 s, BP-9
  0.85 s, RL-4 1.3 s. A switch away during a first raise ends it.
- A burst in progress is dropped by a reload, a sprint, or a switch.
- **A trigger pull is never thrown away** (`CombatState::pull`). One the weapon
  cannot act on yet is remembered for 0.32 s and fired on the first tick it
  can be: between shots, during a draw, a bolt or pump, or at the end of a
  reload. Out of a sprint it waits for the weapon to come up, however long
  that is, and a trigger still held waits too. One pull fires one shot or one
  burst; the fire rate is the same. A reload or a switch pressed after a tap
  cancels it, and a remembered shot goes where the player aims when it fires.
  0.32 s is the longest wait between two pulls of a weapon without a bolt (the
  BP-9, 0.31 s), so clicking faster than a weapon fires is never slower than
  clicking in time. The bolt remembers the second half of its cycle (0.53 s),
  so a double click does not send a second round a second later: clicking an
  M40 a little too fast can cost it up to 7% of its rate. Modern Warfare 4 has
  the fault this avoids, and Infinity Ward lists it as a bug ("intermittent
  delays to firing semi-auto weapons",
  [Timesaver](https://timesaver.gg/blog/mw4-semi-auto-firing-delay-bug), a
  secondary source). No published figure was found for how long Call of Duty
  remembers a pull.
- Below a quarter of a magazine the weapon clicks and the HUD warns of low
  ammo (`WeaponDef::low_ammo`; a launcher only when empty).
- Inspect (I, or D-pad down) plays the weapon class's own inspect; any action
  cancels it.
- Perks speed handling: Sleight of Hand halves reloads, Fast Hands halves
  switches, Dexterity halves the sprint-out ([create-a-class.md](create-a-class.md)).

## Damage zones

The head uses `damage.headshot`. The chest counts 1; other zones use the
weapon's `zones` (`stomach`, `arm`, `leg`; default 1, 0.9, 0.85). The M40 kills
in one shot only to the head or chest (stomach 0.9, arms 0.75, legs 0.7); the
DM-7 takes 0.8 on arms and 0.75 on legs; the PDW-9 is forgiving on limbs (1.0,
1.0, 0.95). The zones themselves are in [art-direction.md](art-direction.md).

A round stops at the first zone it meets, except the M40's (`through_arms`): with
an arm in front of the head or torso, the hit counts for what is behind the arm
(`hitbox::raycast_through_arms`). A player who faces the sniper holds their arms
across their chest, and those arms took 19 to 21% of the lines that would have
reached the head or chest (up to 29% of a prone player's), so a good shot
wounded for no reason the shooter could see. An arm with nothing behind it still
only wounds (75), and so does the stomach (90). Call of Duty's engine gives its
bullet traces a priority for each hit location rather than taking the nearest
([CoD4x's headers](https://github.com/callofduty4x/CoD4x_Server)), and Black Ops 7
groups the upper arms with the upper torso
([patch notes](https://www.callofduty.com/patchnotes/2025/11/call-of-duty-black-ops-7-preseason-patch-notes)).

## Penetration

Rounds go through thin cover (`rust/sim/src/penetration.rs`; the engine
measures each wall in `rust/game/src/penetration.rs`). Each weapon has a
`penetration` budget in metres of wood: 0.6 M40, 0.55 DM-7, 0.45 LSW-6, 0.42
KR-12, 0.36 AK-47, 0.32 BR-3, 0.3 M4A1, 0.16 PDW-9, 0.12 CQ-10 and M1911, 0.1
BP-9, 0.08 shotguns. Crossing a wall spends its thickness times the
material's resistance, read from the collider's `surface` tag:

| Material | Resistance | Damage kept (before the budget share) |
| --- | --- | --- |
| Glass | 0.4 | 0.95 |
| Wood | 1 | 0.8 |
| Concrete (and untagged) | 3 | 0.6 |
| Metal | 5 | 0.55 |

After a wall the round keeps the material's share times `1 - 0.5 x` the share
of the budget the wall used. A round stops in a wall that costs more than the
budget left, after two walls, or at a wall thicker than 0.6 m. Client and
server use the same rules, so local hits and the server's agree.

## Time to kill

Chest hits on a 100-health player with the trigger at the weapon's maximum
rate, from `cargo test -p shooter-sim ttk_table -- --nocapture`
(`rust/sim/src/weapon/ttk.rs`). Shotgun pellets land in proportion to a 0.25 m
torso disc inside the pellet cone, and nothing lands past a weapon's `range`
(-). Shots to kill in brackets.

| weapon | 5 m | 10 m | 15 m | 20 m | 30 m | 40 m | 50 m | 70 m |
|---|---|---|---|---|---|---|---|---|
| ak47 | 300 ms (4) | 300 ms (4) | 300 ms (4) | 300 ms (4) | 300 ms (4) | 300 ms (4) | 400 ms (5) | 400 ms (5) |
| bp9 | 359 ms (5) | 359 ms (5) | 411 ms (6) | 665 ms (8) | 665 ms (8) | 665 ms (8) | 665 ms (8) | 665 ms (8) |
| br3 | 300 ms (4) | 300 ms (4) | 300 ms (4) | 300 ms (4) | 300 ms (4) | 367 ms (5) | 367 ms (5) | 367 ms (5) |
| cq10 | 220 ms (5) | 220 ms (5) | 330 ms (7) | 440 ms (9) | 440 ms (9) | 440 ms (9) | 440 ms (9) | 440 ms (9) |
| dm7 | 200 ms (2) | 200 ms (2) | 200 ms (2) | 200 ms (2) | 200 ms (2) | 200 ms (2) | 200 ms (2) | 200 ms (2) |
| kr12 | 321 ms (4) | 321 ms (4) | 321 ms (4) | 321 ms (4) | 321 ms (4) | 321 ms (4) | 321 ms (4) | 321 ms (4) |
| lsw6 | 277 ms (4) | 277 ms (4) | 277 ms (4) | 277 ms (4) | 277 ms (4) | 277 ms (4) | 369 ms (5) | 369 ms (5) |
| m1911 | 400 ms (4) | 400 ms (4) | 400 ms (4) | 533 ms (5) | 533 ms (5) | 533 ms (5) | 533 ms (5) | 533 ms (5) |
| m4 | 300 ms (5) | 300 ms (5) | 300 ms (5) | 300 ms (5) | 300 ms (5) | 375 ms (6) | 375 ms (6) | 375 ms (6) |
| m40 | 0 ms (1) | 0 ms (1) | 0 ms (1) | 0 ms (1) | 0 ms (1) | 0 ms (1) | 0 ms (1) | 0 ms (1) |
| m870 | 0 ms (1) | 550 ms (2) | 1100 ms (3) | 2750 ms (6) | 9350 ms (18) | 17050 ms (32) | 26400 ms (49) | - |
| pdw9 | 240 ms (5) | 240 ms (5) | 300 ms (6) | 360 ms (7) | 480 ms (9) | 480 ms (9) | 480 ms (9) | 480 ms (9) |
| sg12 | 0 ms (1) | 133 ms (2) | 1067 ms (9) | 1867 ms (15) | 4267 ms (33) | - | - | - |

### Class bands

Each class has a band its chest time to kill and its handling must land in
(`ttk::band`); `cargo test -p shooter-sim every_weapon_lands_in_its_class_band`
fails for any weapon outside its band, so a new or retuned weapon keeps its
class's shape. Rifles, SMGs, and pistols follow recent ranked play. From first
bullet to last, on 100 health:

| Game and gun | 0–10 m | 10–40 m | 40–80 m |
|---|---|---|---|
| Modern Warfare 4: M4 | 296 | 306 | 421 |
| Modern Warfare 4: Kastov 762 | 300 | 302 | 424 |
| Black Ops 7: M15 Mod 0 | 312 | 338 | 422 |
| Black Ops 6: Ames 85 | 320 | 320 | 388 |
| Modern Warfare 4: ISO Nightshade (SMG) | 260 | 360 | 453 |
| Modern Warfare 4: VEL 46 (SMG) | 252 | 342 | 467 |
| Black Ops 6: Jackal PDW (SMG) | 264 | 386 | 591 |

The kill times (ms) are CODMunity's for
[Modern Warfare 4](https://codmunity.gg/ttk/mw4),
[Black Ops 7](https://codmunity.gg/ttk/bo7), and
[Black Ops 6](https://codmunity.gg/ttk/bo6). A Modern Warfare 4 rifle takes 210
ms from a sprint to its first shot and an SMG 110
([codloadout](https://codloadout.gitlab.io/mw4/weapons/m4/)), which is where an
SMG earns its place, so ours come out in about half a rifle's time.

Three more rules hold the roles apart (`ttk.rs`): no pistol kills faster than a
rifle or an SMG at any range (`no_pistol_beats_a_primary`), no burst kills
alone (`no_burst_kills_alone`), and an SMG beats every rifle to 10 m and loses
to every rifle from 20 m (`classes_keep_their_identity`).

The other classes keep Black Ops 2's shapes: LMGs hold their kill to long range
and handle slowest; shotguns kill in one or two shots up close and not at all
at range (the S12's 30 damage per pellet to 3.75 m, nothing past 15 m);
marksman rifles take two shots to the chest anywhere and never one (the
SVU-AS's 70 damage); snipers one.

| Class | Chest TTK (ms) by range | ADS (s) | Sprint-out (s) | Move |
|---|---|---|---|---|
| Assault rifle | 5–30 m 270–325; 40 m 270–400; 50–70 m 300–420 | 0.22–0.32 | 0.20–0.25 | 0.93–1.0 |
| SMG | 5 m 220–265; 10 m 220–300; 15 m 280–420; 20 m 330–500; 30–50 m 400–600 | 0.15–0.24 | 0.10–0.13 | 1.0–1.05 |
| LMG | 5–40 m 220–400; 50–70 m 250–450 | 0.36–0.50 | 0.32–0.45 | 0.82–0.92 |
| Shotgun | 3–5 m 0–150; 10 m 0–600; 20 m 500 or more, or no kill | 0.20–0.30 | 0.18–0.26 | 0.95–1.0 |
| Marksman | 5–20 m 50–300; 50–70 m 50–400 (never one shot) | 0.30–0.40 | 0.26–0.36 | 0.92–0.98 |
| Sniper | one shot at 5–100 m | 0.38–0.50 | 0.32–0.42 | 0.88–0.95 |
| Pistol | 5 m 350–500; 15 m 400–650; 30 m 500–1000 | 0.12–0.20 | 0.08–0.15 | 1.0–1.1 |
| Launcher | explosive: handling only | 0.35–0.60 | 0.30–0.50 | 0.85–0.95 |

## Melee

The knife has its own button (V, or R3 on a controller) and works with any
weapon in hand, as in modern Call of Duty.

- A strike does 150 damage, a kill on a full-health player. It lands 0.1 s
  after the press and the weapon is back up 0.45 s after that. It cuts a
  reload or a bolt or pump cycle short, like a switch: a magazine already
  seated stays in, and a cut cycle is worked when the strike ends. It cannot
  start during a switch, a throw, or a mantle, and it ends a sprint.
- An enemy within 3.2 m (feet to feet) and 45° of the view is lunged at: the
  player is thrown at them at 14 m/s, stops 0.9 m short, and strikes on
  arrival. Without one, the strike reaches 1.5 m in a 70° cone either side.
  Prone, the knife swings without a lunge.
- The client picks the lunge target from what it draws and sends the offset
  with the input, so prediction and the server move the attacker the same
  way. The server drops a lunge that no enemy (rewound to the attacker's view,
  as for shots) stands within 1 m of, so it cannot be used as a dash. The
  strike itself is checked like a shot: against rewound players, with 0.5 m of
  extra reach, and never through a wall.
- The swing (`rust/game/src/knife.rs`): the support hand leaves the weapon,
  which drops down and right out of the way, and slashes a blackened knife
  (`tools/build_knife.py`) across the centre as the strike lands, following
  through past the target as Call of Duty's does. In third person the soldier
  stabs overhand with the support hand. A knife kill crumples the body where
  it stands (snapshots mark knife hits with their own force level,
  `HitPart::KNIFE_FORCE`). Online, our own knife strike drops the other
  player's body at once (`RemotePlayer::apply_melee`); the kill marker and
  points wait for the server, and if it never confirms the kill within a
  second the player stands again.

## Equipment

Black Ops 2's lethal and tactical slots. The frag is the lethal (G, or RB on a
controller); the tactical is a flashbang or smoke grenade (Q, or LB), picked
in the class ([create-a-class.md](create-a-class.md)). The throw is part of
the predicted weapon state (`Action::Throwing`).

- **Throw.** A press pulls the pin (0.3 s) and lowers the weapon. Letting go
  throws overhand after a 0.15 s wind-up; the weapon is back up 0.45 s after
  the release. A throw cuts a reload or a bolt or pump cycle short like the
  knife, and cannot start during a switch, a knife strike, or a mantle. Fire,
  aim, switches, and pickups wait for it. Fast Hands takes 60% of the wind-up
  and recovery; the fuse keeps real time.
- **Cooking.** The frag's 3 s fuse burns from the pin, so holding the button
  cooks it; a frag held past its fuse goes off in the hand. Tacticals do not
  cook: the fuse starts as they leave the hand (1.5 s flashbang, 1 s smoke).
- **Flight.** The grenade leaves the hand at 21 m/s, 9° above the view, plus
  the thrower's velocity, and falls at 14 m/s²: a level throw first lands
  about 10 m out, a high one about 30 m. It bounces off walls and floors (32%
  of the speed into a surface back, 70% along it), rolls when it meets the
  ground slower than 1.4 m/s (slowing at 3.5 m/s²), and settles. It passes
  through players.
- **Frag blast.** 150 damage within 3 m, falling to 20 at 8 m: a kill on a
  full-health player out to about 4.9 m. A body is hit only if the blast can
  see its shins, chest, or head. It hurts teammates and the thrower too
  ([friendly fire](modes.md#friendly-fire)); the kill is the thrower's and the
  feed shows "Frag". Flak Jacket takes 35%. A player killed with the pin out drops the grenade, live, at
  their feet.
- **Flashbang.** Hurts no one. Whoever can see it is blinded and deafened: the
  screen whites out (fully, as in Call of Duty, unless it caught you from
  well off to the side or behind), holds, and fades, leaving a soft
  afterimage of the moment it went off, and the ears ring, for 0.6 to 4 s by
  how hard it hits (`equipment::flash_amount`): full strength out to about
  7 m, nothing at 20 m, and only about a third of it with the flash straight
  behind. A wall in between stops it. Tactical Mask halves it; bots are
  blinded for 75% of a player's time.
- **Smoke.** Pops into a cloud that grows to 5 m across the middle over 2 s,
  hangs for 16 s, and thins away over the last 3 (`equipment::smoke_radius`).
  It hides the same thing from everyone:
  - What blocks sight is how much smoke lies on the line between two points
    (`equipment::smoke_depth`), which is the same from either end. A player
    inside the cloud sees out exactly as well as others see in: in the thick
    of it players make each other out at half a metre, and three metres from
    the middle nobody sees in or out. Under a tenth of the light getting
    through counts as hidden. Every cloud on the line counts together, so two
    thin ones in a row hide what neither would alone
    (`equipment::smoke_hides`).
  - The picture draws that same sum for every pixel, on every graphics preset
    (`shaders/smoke_core.gdshader`). Where it counts as hidden, not one pixel
    gets through, whatever a monitor's contrast is set to; where it does not,
    what is behind fades smoothly. `smoke_rule_test` runs the shaders' rule
    against the simulation's and holds both. How the smoke looks (its billows
    and light) is drawn apart from that sum and cannot change it.
  - Everything that asks whether one player can see another asks
    `smoke_hides`: bots' sight, aim assist, and the enemy's red name and
    crosshair (`godot/tests/smoke_sight_test.gd`). Through several thin
    clouds a person may still make out a little more than these do. The minimap's red dots come from shots, not sight, so smoke does
    not stop them. Spawns ignore smoke: it is gone in seconds, and the enemy
    behind it is not.
  - The cloud is a function of its age, and the age is the server's: every
    snapshot lists each cloud still hanging, with its age. A player who was
    looking away when it popped, or who joined late, sees the cloud everyone
    else sees. All clouds are drawn on every preset.
- **Feel.** A blast rattles the camera (`FpsPlayer.blast_shake`), vibrates a
  controller out to 25 m, and within 9 m rings in the ears for up to 2 s
  (`godot/scripts/equipment/ear_ring.gd`). The HUD shows the grenades carried,
  and a marker round the crosshair points at each live frag within 8 m,
  pulsing faster and redder the closer it is
  (`godot/scripts/ui/grenade_danger.gd`).
- **Counts.** The class decides: one frag a life (two with the Extra Lethal
  wildcard, none with the slot empty) and one or two tacticals, refilled at
  each spawn (per round in Search and Destroy).
- **The throw drawn.** The support hand throws while the firing hand keeps the
  weapon, dipped (`rust/game/src/grenade_hold.rs`): the grenade comes up, the
  pin comes out, the arm cocks back and waits while it cooks, then comes over
  and lets go at the moment the simulation releases it. Other players see the
  same throw (`PlayerView::throw`, `ActionPose::Throw`), and the server's arm
  hit zones follow the same path (`shooter_sim::hitbox::action`), so a shot at
  a thrower's raised arm lands where the arm is drawn (`hitbox_fit_test`).
- **Online.** The server flies every grenade and decides the damage;
  snapshots carry each live grenade, and a blast event sets off the effect.
  The thrower's client flies its own throw from the release, through the same
  rules and the same map, and hands over when the server's grenade arrives.

Bots throw frags, flashbangs, and smoke and run from live frags through the
same buttons; see [bots.md](bots.md).

## Launchers

The RL-4 is Black Ops 2's RPG: a shoulder-fired tube in the sidearm slot
(`class: Launcher`), one rocket loaded and two spare. A weapon file with
`rocket: true` fires a rocket instead of a round; the rocket rides the
grenades' machinery as `equipment::Kind::Rocket` (flight, snapshots, blast,
and the drawn model).
It launches with real RPG recordings, roaring away outdoors and booming in
the room indoors, and its rocket roars in flight
([audio.md](audio.md#the-rl-4-toolsbuild_launcher_audiopy)).

- The rocket leaves the tube 0.6 m ahead of the eye (at the eye if a wall is
  closer) along the view, at 65 m/s, sagging at 1.5 m/s² (under 2 m by
  100 m). It does not carry the firer's movement.
- It goes off on whatever it meets: the map (and solid props) through the
  same sweep as a grenade, or a player whose body it passes within 0.4 m of
  (feet to 1.8 m; the firer excepted; `GrenadeSim::strike_bodies`). With
  nothing in the way it goes off in the air after 4 s, as Black Ops 2's
  rockets do at the end of their flight.
- The blast does 200 within 1.5 m, falling to 30 at 6 m, none beyond
  (`equipment::rocket_damage`): a kill within about 4.1 m. Flak Jacket lets
  35% through, except to the player the rocket struck: a direct hit kills
  through it (Black Ops 2: only a direct impact kills a Flak Jacket player). A
  body is hit only if the blast can see its shins, chest, or head. It hurts
  teammates and the firer too.
- The kill is the launcher's: the feed shows the RL-4.
- Online the server flies every rocket; the firer's client draws its own from
  the shot until the server's arrives, as with a throw.
- The reload (3.2 s, the rocket counted at 2.2 s) takes the tube off the
  shoulder, muzzle up, while the support hand slides the next rocket into the
  muzzle (`ClipKind::Launcher`). The carrier moves at 90% (Black Ops 2: 90%).
- The model (`tools/weapon_rl4.py`) is the project's own: a 40 mm tube with a
  venturi, walnut heat guards, a pistol grip, flip-up battle sights (a
  rear leaf on a clamp round the rear guard, a post in a protector), and an 85 mm
  warhead. The rocket in flight is the same model's `Magazine` node with a
  motor flame and smoke trail (`scenes/equipment/rocket.tscn`).
- It takes no attachments and has no class band beyond handling. Bots do not
  carry it (`class::bot_class`).

## First-person animation

The viewmodel (`rust/game/src/viewmodel.rs`, clips in `weapon_clips.rs`)
follows the animation set of Call of Duty's weapon files (Black Ops 2's
`WEAP_ANIM_*` slots and the offsets the engine blends with them: sprint,
slide, mantle, stance, strafe, and damage kick). Each is procedural, timed
from the simulation so the clip ends exactly when the rules allow the next
action.

- **Hip and sprint.** At the hip a long gun sits in the lower right with its
  rear sight, receiver, and both hands in frame (the scenes' `hip_position`
  and `hip_rotation` plus `HIP_CLOSER` and `HIP_LONG_POS`/`HIP_LONG_ROT`), and
  it sprints muzzle-down across the body, still in the lower frame
  (`SPRINT_LONG_POS`/`SPRINT_LONG_ROT`), as modern Call of Duty viewmodels do.
- **Slide.** The weapon cants left about 10°, tips up a touch, and pulls in,
  sprung in with a small overshoot and a thump as the body lands, then eased
  out; much less when aimed.
- **Mantle and vault.** The weapon tucks down and right while the support hand
  plants palm-down on the ledge, pressing down as the body rises; it comes
  back up over the sprint-out.
- **Stance and movement.** Crouching eases the weapon down, in, and right
  (Black Ops 2's `vDuckedOfs`/`vDuckedRot` at `posMoveRate` 6). Walking pulls
  it back a touch and tips it by 1° (half of `vStandMove`/`vStandRot`).
  Walking and strafing keep the weapon steady in the frame, as Modern Warfare
  (2019 on) and Black Ops 6 hold it: the walking bob is about 4 mm and a third
  of a degree (`WALK_BOB_POS`/`WALK_BOB_ROT`), a strafe leans it 1.5°
  (`STRAFE_ROLL`; Black Ops 2's `vStrafeRot` is 6), and starting or stopping
  shoves it at most 1 cm (`MOVE_SHOVE`). The camera's head bob carries most of
  the walking motion; sprinting keeps its full running loop. Prone, the crawl
  rolls the weapon onto its side ([movement.md](movement.md)).
- **Damage kick.** A hit knocks the weapon away from the attacker, out over
  100 ms and back over 400 ms (Black Ops 2's `DamageKickAngles`), up to about
  4° for a rifle round. Unlike Black Ops 2, it is mostly at the hip: aimed,
  the sights stay on the bullet path, and the simulation's flinch moves the
  aim instead.
- **Hands on the weapon.** As in Call of Duty, each weapon has its own hand
  pose, with the fingers resting on its grip and handguard. Ours are fitted to
  each model and stored in its weapon file (`hands`, `hand_tuning`), and
  `hand_poses_test.gd` keeps the fingers out of the model; see
  [art-direction.md](art-direction.md).
- **Each gun's own reload.** As Call of Duty animates every weapon's own
  mechanism, the reload clips follow each model's real action
  (`weapon_clips::Feed`, `ClipKind::Pistol { knob }`):
  - CQ-10 (MAC pattern): the magazine comes down out of the pistol grip and
    goes straight back up it, the gun canted so the grip's heel faces the
    support hand, as Black Ops Cold War's MAC-10 is reloaded; empty, the hand
    draws the cocking knob on top.
  - BP-9 (Tec-9 pattern): turned to show its left side, the magazine ahead of
    the trigger guard changed there; empty, the support hand pulls the
    cocking knob on the left side (it has no slide). Its inspect eases that
    knob back to check the chamber.
  - KR-12: with rounds left, the AK speed reload (the fresh magazine knocks
    the old one out forward and rocks straight in); empty, the ordinary AK
    reload.
  - DM-7 (M14 pattern): the bolt locks open on the last round and stays open
    through the magazine change until the operating rod handle is drawn and
    let go.
  - SG-12 (Saiga pattern): the fat box is hooked in on its lip, hangs while
    the palm drops under it, and is slapped home.
  - RL-4: the tube is drawn back and tipped up so the muzzle comes within the
    support arm's reach, and the hand feeds the rocket in.
  - Frame strips (top to bottom: CQ-10, BP-9, KR-12, SG-12, RL-4):
    [new-gun-reloads.jpg](media/new-gun-reloads.jpg).

To review them, `godot/tests/capture_weapon_feel.gd` has a scenario for each
(among them `first_raise`, `first_raise_bolt`, `first_raise_pump`, `throw`,
`throw_quick`, `slide`, `crouch`, `crawl`, `vault`, `mantle`, `hit`, a
`reload_*` for every gun, and `inspect_*`), and `tools/plot_weapon_feel.py`
plots the traces against reference bands. `reload_jump_<weapon>`,
`reload_ads_<weapon>`, and `crawl_<weapon>` play those for any weapon.

`godot/tests/viewmodel_clip_test.gd` keeps the weapon and arms out of the
player's eye (nothing on screen nearer than the near plane, which would cut it
open) and the support wrist from folding. `viewmodel_clip_audit.gd` measures the
same for every weapon in seventeen situations; run it after changing a
first-person pose.
