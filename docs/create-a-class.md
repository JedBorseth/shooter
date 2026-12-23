# Create-a-Class

Players spawn with a class: two weapons with their attachments, grenades,
perks, and wildcards. The rules follow Black Ops 2's Pick 10 (kept in Black
Ops 3 and 4). They live in `rust/sim/src/class.rs` (slots, wildcards, default
classes) and `rust/sim/src/perk.rs` (perks). Everything is unlocked from the
start: there are no levels. The weapons themselves are in
[weapons.md](weapons.md).

## Pick 10

A class has 10 points. Every item costs one: a weapon, each attachment, each
grenade, each perk, each wildcard. An empty slot frees its point.

| Slot | Limit | Raised by |
| --- | --- | --- |
| Primary weapon | one, any primary | |
| Primary attachments | two | Third Attachment: three |
| Secondary weapon | one, any secondary | Two Primaries: a primary instead (restricted) |
| Lethal | one frag | Extra Lethal: two |
| Tactical | two of one kind: smoke (the flashbang is restricted) | |
| Perk 1, Perk 2, Perk 3 | one perk of that tier | Extra Perk 1, 2, or 3: two |

- A weapon takes only the attachments its file lists (`attachments:` in
  `godot/data/weapons/*.ron`), and one optic at most (red dot or ACOG). Each
  combination is its own weapon-table variant ([weapons.md](weapons.md)).
- A primary carried with Two Primaries takes up to two attachments, as in
  Black Ops 2. A sidearm takes none.
- Items on the [restricted list](#restricted-items) cost a point like any
  other, but no class may use them.
- Player-facing names describe what an item does; Call of Duty's names are
  kept in the code and here for reference.

### Restricted items

Ranked play leaves some items out. They are listed in one file,
`godot/data/ruleset.ron` (`rust/sim/src/ruleset.rs`). The server refuses a class
that uses one (`Class::validate`, `ClassError::Restricted`), Create-a-Class does
not show it, and no default or bot class carries it. To allow an item again,
delete its line: its data, model, sounds, and rules are all still in the game.

| Kind | Restricted | Offered |
| --- | --- | --- |
| Primaries | LSW-6 (light machine gun), DM-7 (marksman rifle), M870 and SG-12 (shotguns) | M4A1, AK-47, BR-3, KR-12 (assault rifles), PDW-9, CQ-10 (submachine guns), M40 (sniper) |
| Secondaries | RL-4 (launcher) | M1911, BP-9 |
| Equipment | flashbang | frag, smoke, knife |
| Perks | Scavenger, Cold-Blooded; Tactical Mask, which only acts on flashbangs | the other eight |
| Wildcards | Two Primaries | the other five |
| Attachments | none (lasers are on the league's list; this game has none) | all |

The list follows Modern Warfare 4's CDL settings, from a secondary source
([modes.md](modes.md#where-the-rules-come-from)). Three calls are this
project's: the BR-3 and KR-12 count as assault rifles, which is their class
here; suppressors stay, as the source does not list them; and Tactical Mask and
Two Primaries go because the first has nothing left to do and the second
stands for the league's banned Overkill.

### Wildcards

| Wildcard (in game) | Black Ops 2 | Effect |
| --- | --- | --- |
| Third Attachment | Primary Gunfighter | a third attachment on the primary |
| Two Primaries (restricted) | Overkill | a primary in the secondary slot |
| Extra Lethal | Danger Close | a second frag |
| Extra Perk 1, 2, 3 | Perk 1, 2, 3 Greed | a second perk of that tier |

Taking a wildcard off drops what only it allowed.

Deliberate differences from Black Ops 2:

- A class must carry at least one gun. There is no knife-only weapon to fall
  back on (the knife is on its own button anyway).
- No Secondary Gunfighter and no sidearm attachments. The BP-9's file lists a
  red dot, suppressor, and extended magazine, but the class rules allow a
  sidearm none, so the editor shows them greyed out.
- No Tactician (a tactical in the lethal slot): the lethal button throws only
  a frag.

## Perks

Black Ops 2's three perk tiers (kept in Black Ops 3). Each tier is a slot
taking one perk for a point; an Extra Perk wildcard (Black Ops 2's Perk Greed)
opens a second perk of that tier. The rules and numbers are in
`rust/sim/src/perk.rs`.

| Tier | Perk (in game) | Effect | Black Ops 2 number |
| --- | --- | --- | --- |
| 1 | Lightweight (Light Load) | moves 7% faster in every stance; no fall damage | `perk_speedMultiplier` 1.07 |
| 1 | Flak Jacket (Blast Vest) | takes 35% of explosive damage | `perk_flakJacket` 35 |
| 2 | Toughness (Unshaken) | a hit's aim flinch is a quarter as strong | `perk_damageKickReduction` 0.25 |
| 2 | Fast Hands (Quick Hands) | switches weapons in half the time; a throw's wind-up and follow-through take 60% | `perk_weapSwitchMultiplier` 0.5, `perk_weapEquipmentUseMultiplier` 0.6 |
| 2 | Sleight of Hand (Fast Reload) | reloads in half the time | `perk_weapReloadMultiplier` 0.5 |
| 2 | Scavenger (Scrounger), restricted | refills ammo and grenades from packs dead enemies drop | one magazine, one lethal, one tactical per pack (`perk_scavenger_*`) |
| 2 | Cold-Blooded (Unmarked), restricted | an enemy aiming at them sees no red name or crosshair | `specialty_nokillstreakreticle` |
| 3 | Dexterity (Climber) | mantles and vaults in 60% of the time, climbs ladders 1.75 x as fast, weapon up after a sprint in half the time | `perk_mantleReduction` 0.4, `perk_fastLadderClimbMultiplier` 1.75; the sprint-out share is an estimate |
| 3 | Tactical Mask (Flash Guard), restricted | flashbangs blind for half as long | `perk_shellShockReduction` 0.5 |
| 3 | Dead Silence (Soft Step) | movement 12 dB quieter, heard at a quarter of the range | none published; an estimate |
| 3 | Awareness (Keen Ears) | enemy movement 6 dB louder, heard 1.5 times as far | none published; an estimate |

Where each one acts:

- **Predicted perks** (Lightweight, Fast Hands, Sleight of Hand, Dexterity)
  change movement and weapon timing, so they are part of the player's
  simulated state (`PlayerState::perks`), set from the class at spawn and sent
  in every own-state snapshot. The client steps with the same perks the
  server does, so they never mispredict
  (`perks_predict_exactly_what_the_server_runs`). Handling perks run the
  action's own timer faster (`perk::Handling`), so every stage of a reload or
  switch, and its animation, keeps its proportions. A grenade's pin and fuse
  keep real time under Fast Hands; only the arm is quicker.
- **Flak Jacket** scales grenade and rocket damage on the server, except a
  rocket's direct hit. Search and Destroy's charge is not reduced.
- **Toughness** scales the hit flinch on the client that flinches (the flinch
  turns the look, which the server sees through the view angles). A fall's
  jolt is not reduced.
- **Tactical Mask** shortens the blind on the flashed client, and on the
  server for bots.
- **Dead Silence and Awareness** change how movement sounds (`perk::heard`):
  steps, ladder rungs, jumps, landings, slides, and climbs, not reloads. The
  server marks a Dead Silence player as quiet in every view of them
  (`PlayerView::quiet`), and each client applies its own Awareness to enemies
  (`RemotePlayer::set_hearing`). With both, Awareness turns a Dead Silence
  enemy up, but they stay far quieter than anyone else. Dead Silence quiets a
  player's own steps too, as in Black Ops 2. Bots hear enemies within 7 m
  whichever way they face; Dead Silence shrinks that to a quarter, a bot's
  Awareness stretches it by half.
- **Scavenger** (`rust/sim/src/scavenger.rs`): every player who dies leaves an
  ammunition pouch at their feet (a Blender model,
  `tools/gear_models.py` `scavenger_pack`). Only a player with Scavenger sees
  their enemies' pouches, turning slowly on the
  ground, and walking over one (within 1 m) takes it: a magazine's worth of
  reserve for every gun carried and a frag and a tactical back, each up to
  what the class started with. The first Scavenger player to reach a pouch
  takes it. A pouch nobody takes is gone after 30 s (an estimate; at most 32
  lie at once), and a new round or match clears them. The server holds the
  pouches and decides every pickup; clients draw them from events
  (`ScavengerEvent`), and the taker hears the pouch foley and sees the perk's
  icon under the crosshair (`godot/scripts/net/scavenger_view.gd`).
  `scavenger_test.gd` plays it through on a server. Bots with Scavenger go for
  a pouch within 15 m when the gun in hand has less than a magazine in
  reserve, unless their mode has them carrying, planting, or defusing.
- **Cold-Blooded:** every view of the player carries `PlayerView::unmarked`.
  An enemy's crosshair stays white on them and their name does not show. The
  aim reveal it hides is Black Ops 2's too: aiming at any other enemy with no wall
  between turns the crosshair red and shows their name in red over them
  (`NetClient::update_aimed`, `RemotePlayer::set_marked`).

Left out: Extreme Conditioning (sprint is unlimited, a recorded project
decision against stamina); the perks that only serve scorestreaks or enemy
equipment the game does not have (Hardline, Blind Eye, Ghost, Hard Wired, and
Engineer); and Cold-Blooded's cover from thermal sights, sensors, and
scorestreaks. Sleight of Hand is not in Black
Ops 2 (its Fast Mag attachment did the job); it takes Black Ops 1's Perk 2
slot here, since there is no Fast Mag.

Bots take a random allowed perk of each tier every life.

In the editor, Perk 1, Perk 2, and Perk 3 are columns of two slots with
their icons (`godot/assets/ui/perks/`, white line icons drawn for this game);
the second slot of a tier is locked until its Extra Perk wildcard is taken.
Focusing a tier shows its perks as cards with what each does. Picking another
perk in a full slot swaps it in, as Black Ops 2's menu does. Taking an Extra
Perk wildcard off keeps the tier's first perk.

![The editor's perk tiers](media/perks-editor.jpg)

## Default classes

Six ready-made classes, all from offered items, each with two attachments and a
perk of each tier (in-game perk names in brackets):

| Class | Weapon and attachments | Perks |
| --- | --- | --- |
| Assault | M4A1, red dot and grip | Lightweight, Fast Hands, Dexterity (Light Load, Quick Hands, Climber) |
| Rifleman | AK-47, red dot and extended magazine | Flak Jacket, Toughness, Awareness (Blast Vest, Unshaken, Keen Ears) |
| Close Quarters | PDW-9, suppressor and grip | Lightweight, Sleight of Hand, Dead Silence (Light Load, Fast Reload, Soft Step) |
| Support | KR-12, grip and extended magazine | Flak Jacket, Sleight of Hand, Awareness (Blast Vest, Fast Reload, Keen Ears) |
| Breacher | CQ-10, grip and extended magazine | Lightweight, Fast Hands, Dead Silence (Light Load, Quick Hands, Soft Step) |
| Marksman | M40, suppressor and extended magazine | Flak Jacket, Toughness, Dexterity (Blast Vest, Unshaken, Climber) |

Each carries the M1911 and one frag, and Assault, Support, and Marksman one
smoke: eight or nine points, as Black Ops 2's defaults leave room. The others
go without smoke, so a team has a cloud or two and not one each. A player who has not picked a class spawns with Assault.
Bots take a random default class each life, as Call of Duty's bots use the
default classes, with its primary swapped for any offered weapon of the same
class and its sidearm for any offered secondary (`class::bot_class`).

## The class menu

**Classes** on the title screen and the class key in a match (L, or D-pad up)
open the same screen (`godot/scripts/net/match_menu.gd`): CLASSES as its title,
ten pips and "9 / 10" for the points top right, and key prompts in the footer.
Esc or B goes back a step; the class key closes it from the keyboard. The class
list sits on the left (`godot/scripts/net/class_menu.gd`): five custom classes,
then the defaults, as in Black Ops 2. Choosing one equips it from the next spawn
(a white tick marks it); focusing one shows its loadout in the middle
(`loadout_grid.gd`) and its primary large on the right, the real model with its
attachments under studio lights (`godot/scripts/ui/gun_stage.gd`), with Edit Class under it
for a custom one. The death screen's hint opens the same menu. In a server's
lobby the two teams sit on the right with Switch Team, and Ready below
(`lobby_teams.gd`). While the item list has focus, the slot being edited stays
at full brightness inside a light frame while the rest of the grid dims a
little: marked, but not a second focus, since orange means focus alone.

A custom class opens in the editor. The title becomes the class's name in caps;
selecting it types a new name (up to 20 characters). The loadout is Black Ops
3's Pick 10 grid in our own tiles (`loadout_tile.gd`): the primary and secondary
as big tiles with their optic and attachment slots beside them, then lethal,
tactical, and the three perk tiers, each with a second slot under it, and the
three wildcards. An empty slot shows a faint plus; one that needs a wildcard is
darker with a lock; one the weapon has no use for is darker and blank. Focusing
a slot shows its items beside the grid (`item_picker.gd`): cards with their art
(weapon silhouettes, and white line icons drawn for this game in
`godot/assets/ui/perks/` and `godot/assets/ui/loadout/`), a tick on the chosen
ones, and under them the focused item's name, what it does, and for a weapon its
stat bars (`weapon_stats.gd`), with the change from the equipped weapon in green
or red. Back keeps every change, as Call of Duty does: there is no Save. A card that would break a rule is greyed out with a short note
("SLOTS FULL", "NEEDS 1 POINT", "NEEDS WILDCARD") and the rule as a sentence
below: the menu asks `NetClient.check_class` about the class the card would
make, which runs the server's own rules. Orange marks only focus; the side focus
is not on dims to 60%. Changing weapon keeps the attachments the new one
takes; taking a wildcard off drops what only it allowed. Save Class and
Cancel sit bottom right, quiet until focused; Back leaves the editor without
saving.

Classes are saved in `user://classes.cfg` (`godot/scripts/class_store.gd`),
with which one is equipped. A custom slot starts as a copy of the default in
its place. A class saved by an older build loads without the attachments, perks,
and wildcards no longer offered, and with a restricted sidearm or tactical
swapped for one that is; one that still does not pass the rules (its primary is
restricted, say) goes back to its default.

![The class list and the editor](media/create-a-class.jpg)

## Server authority

The client sends its whole class (`ClientMessage::Class`). The server checks
it with `Class::validate` and ignores one that breaks a rule; the player keeps
their previous class. A new class applies from the next spawn; in Search and
Destroy it applies at once during a round's freeze.

The decoder checks only the shape (real weapon ids, known attachment, perk,
and wildcard bits). The rules are the server's to check, so a modified client
gains nothing.

## Call of Duty reference

- Pick 10, its per-item costs, and the wildcards: Activision's Black Ops II
  support pages ("What is the Pick 10 feature", "What are wildcards") and the
  Call of Duty wiki's Wildcards page.
- Black Ops 2 slot limits: two primary attachments (three with Primary
  Gunfighter), one lethal (two with Danger Close), up to two tacticals, a
  primary in the secondary slot with Overkill; five custom class slots.
- Perks: Black Ops 2's tiers (Perk 1: Lightweight, Hardline, Blind Eye, Flak
  Jacket, Ghost; Perk 2: Toughness, Cold-Blooded, Fast Hands, Hard Wired,
  Scavenger; Perk 3: Dexterity, Extreme Conditioning, Engineer, Tactical
  Mask, Dead Silence, Awareness) and the Perk Greed wildcards (Call of Duty
  wiki, Perks and Wildcards pages). Numbers from Black Ops 2's perk variables
  as dumped by players (denkirson.proboards.com, "Black Ops II Perk
  Variables", 2013); the dump does not say which perk each belongs to, and a
  few are matched by name only.
- The menu's layout: Black Ops 3's Create-a-Class and Pick 10 screens (the
  loadout grid of big weapon tiles and square slots, the item select with its
  detail and stat bars, the points counter top right, footer button prompts).
  Deliberate differences: our own icons and tiles; wildcards as
  parallelograms rather than Black Ops 3's fan; the detail heading grey, not
  orange; no unlocks, paint shop, gunsmith, or calling cards.
