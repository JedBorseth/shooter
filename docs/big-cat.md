# The Big Cat (Zombies mid-round boss)

A giant four-legged lynx-point cat (~3.8 m at the shoulder, ~7.0 m long) with
glowing icy-blue eyes and matted fur armour that enters mid-round during
Zombies matches while the round's zombies keep spawning.

![The Big Cat and its boss health bar in Warehouse's Field](media/big-cat-warehouse.jpg)

- **Name / key:** `The Big Cat` / `big_cat`
- **Simulation:** `rust/sim/src/big_cat.rs` (engine-free, deterministic via
  `shooter_sim::rng` and `shooter_sim::fmath`) and `big_cat_hitboxes` in
  `rust/sim/src/hitbox.rs`.
- **Client view:** `rust/game/src/big_cat.rs` (`godot/scenes/zombies/big_cat.tscn`).
  Draws `godot/assets/characters/big_cat/big_cat.glb` (`tools/build_big_cat.py`)
  with its animations (`idle`, `walk`, `run`, `swipe`, `pounce`, `roar`, `hit`,
  `death`) and its socket bones (`head`, `weak_spot`, `eye_L`, `eye_R`,
  `paw_FL`, `paw_FR`).
- **Server:** `rust/game/src/net/horde.rs` runs it beside the horde
  (`big_cat::Fight`: its brain, health, targeting, and pounce, engine-free),
  and `rust/game/src/net/server.rs` applies its blows, its slow, and its
  rewards. See [On the server](#on-the-server).
- **Wire:** `ZombieView::big_cat` (its action code, health, and fur mask in
  1/255ths) in the horde's snapshots, `ZombiesEvent::BigCat` for its arrival,
  pounce landing, mask, fur, and kill, and `PlayerState::slowed` for the yowl.
- **HUD:** `godot/scripts/ui/boss_health_bar.gd`, put up by
  `godot/scripts/zombies_hud.gd` (`set_boss`) from each snapshot (top-centre translucent plate
  matching `hud_paint.gd`, showing health, 7 fur-tier ticks, and fur armour /
  exposed weak-spot status).
- **Audio:** `res://assets/audio/zombies/big_cat/{arrival_roar,growl_1..3,hiss_1..2,yowl,swipe_whoosh_1..2,footstep_1..4,pounce_land,smash_wood,hurt_1..3,weakspot_hit,death,purr_loop,arrival_sting}.ogg`
  (missing files are skipped silently).

## In the game

![The Big Cat in Warehouse by a fire, in moonlight, and in the Stock Hall with the power off and on, before and after](media/big-cat-in-game-before-after.jpg)

The game draws the coat the way the studio render does
(`tools/build_big_cat.py -- --renders`):

- **The coat's tint.** Each surface's texture is multiplied by the
  `CoatTint` colour attribute: cream, silver-grey, the dark lynx points, the
  matted and bloodied tufts. Blender's glTF exporter only exports a colour
  attribute that feeds Base Color directly, which the multiply does not, so
  the build exports the active one (`export_vertex_color="ACTIVE"`), and
  `godot/tools/big_cat_import.gd` turns vertex colour on for every surface
  (Godot's importer set it on only some). Without them the game drew the
  bare pale atlas, and the body and legs read as white blocks.
- **The eyes' light.** The eyes glow icy blue in their own material. The
  light they throw is a faint warm-neutral white (energy 0.55, 0.85 with the
  weak spot bared), 1.5 m in reach, just in front of the eyes, so it lights
  the brow, cheeks and muzzle and nothing below the jaw. It was icy blue,
  1.8 energy over 4.5 m, and sat 0.75 m below the skull (the `head` bone's +Z
  is up, +Y forward), inside the ruff, which it dyed cyan.
- **A faint self-fill.** The coat and fur cards emit a little of their own
  texture, a cool silver-grey (`SELF_FILL` in `big_cat_import.gd`). The
  night's baked moonlight reaches a moving body only through the lightmap's
  probes, mostly from above, which left the front of the boss black in
  moonlight and shade; Black Ops keeps its bosses' silhouettes readable in
  the dark. Firelight still carries the look.

`CAPTURE_SETS=bigcat` in `godot/tests/capture_zombie_characters.gd` shoots it
by a fire, in moonlight, in shade with the power off and on, and its face.

## Call of Duty reference

Follows Treyarch's Black Ops mid-round bosses from the community T6/T7 GSC
script dumps: the **Panzer Soldat** (Origins, `_zm_ai_mechz.gsc`), **Brutus**
(Mob of the Dead, `_zm_ai_brutus.gsc`), and the **Margwa** (Shadows of Evil /
Revelations, `zm_zod_margwa.gsc`):

| Rule | Value | Reference |
| --- | --- | --- |
| First arrival round | Round 8 | `mech_start_round_num = 8` (`_zm_ai_mechz.gsc`) |
| Arrival delay in round | 10 to 15 s | `randomfloatrange(10.0, 15.0)` (`_zm_ai_mechz.gsc`) |
| Repeat cadence (co-op) | Every 3 rounds | `randomintrange(3, 4)` (`mechz_min/max_round_fq`) |
| Repeat cadence (solo) | Every 4 or 5 rounds | `randomintrange(4, 6)` (`mechz_min/max_round_fq_solo`) |
| Still alive at next due round | Deferred 1 round | `level.next_mechz_round++` (`_zm_ai_mechz.gsc`) |
| Base health + step | `5000 + 1000 * earlier` | `mechz_base_health`, `mechz_health_increase` |
| Co-op player scale | `0.75 * players` (1.0 solo) | `mechz_health_increases` (`_zm_ai_mechz.gsc`) |
| Health cap | `22,500 * player_scale` | `mechz_health_increases` (`_zm_ai_mechz.gsc`) |
| Body fur armour share | 10% (`0.1`) | `mechz_damage_percent` (`_zm_ai_mechz.gsc`) |
| Shotgun modifier | 1.5× | `mechz_shotgun_damage_mod` (`_zm_ai_mechz.gsc`) |
| Explosive floor | >= 50% (`0.5`) | `is_explosive_damage` (`_zm_ai_mechz.gsc`) |
| Fur mask tear threshold | 10% of max HP into head | `mechz_helmet_health_percentage` (`_zm_ai_mechz.gsc`) |
| Exposed head weak spot | Full weapon damage (10× body; 2× under Insta-Kill) | Panzer unmasked head + `n_mechz_headshot_modifier` |
| Fur clump shedding | 6 clumps across 7 tiers | `num_tiers = 7` (`mechz_damage_override`) |
| Gait hysteresis | Run > 9.1 m, walk <= 6.1 m | `mechz_dist_for_sprint` (360 u), `mechz_dist_for_stop_sprint` (240 u) |
| Front attack arc | ±45° (`cos = 0.707`) | `mechz_half_front_arc` |
| Paw swipe | 0.7 s hiss windup, 75 dmg (Bulwark-scaled), 9 m/s knockback, 2 s CD | `meleedamage = 75` (`_zm_ai_mechz.gsc`) |
| Pounce | 1.1 s crouch windup, 8–18 m range, 0.8 s arc (4 m apex), 50 AoE dmg, 7 s CD | `mechz_claw_cooldown_time = 7` |
| Yowl (Roar) | 0.8 s windup, 9 m radius, 50% slow for 2 s, 14 s CD | Brutus `player_teargas_duration = 2.0` (`_zm_ai_brutus.gsc`) |
| Barrier smash | Tears all window boards in 0.9 s | Brutus barrier smash (`_zm_ai_brutus.gsc`) |
| Kill & mask rewards | +250 killer, +500 team, +100 mask tear, Max Ammo drop | `mechz_points_for_killer/team/helmet` (`_zm_ai_mechz.gsc` / `_zm_ai_brutus.gsc`) |

## On the server

- **Arrival.** `big_cat::Schedule` decides as each round starts (passing on
  hound rounds; it waits for the next). The strike lands at a hound spot
  (`HoundSpawns`) in an open zone 10 to 25 m from a standing player, the
  hound's rule. Until it has landed it has no collision and cannot be hit.
- **Not a zombie.** It goes out in the horde's snapshots, so the server's lag
  compensation rewinds it with the zombies, but it is not one of the round's
  zombies: it does not count down the round, the round keeps spawning, and
  it can outlive the round (the Panzer's and Brutus's `ignore_enemy_count`).
- **Movement.** It walks or runs along a dedicated wider, taller navigation
  mesh (`0.75 m` agent radius, `2.7 m` height, baked from the same parsed map
  colliders as the horde's mesh) toward the nearest standing player
  (`follow::BIG_CAT`: steady 0.35 to 0.5 s re-path cadence with no zigzag,
  falling back to the horde's mesh with 0.325 m extra border clearance if no
  boss mesh bakes), turning at 2.2 rad/s, and stands to swipe inside 3.5 m.
  Its walking body is 0.7 m in radius and 2.6 m tall (the drawn cat is 3.4 m
  across and 3.8 m at the shoulder), so it fits the doors zombies use while
  routing around low ceilings and stair undersides. On a map with no mesh, it
  falls back to walking straight at the player and heading for the open gate
  on the way when stuck.
- **Its blows.** The swipe and the pounce take 75% and 50% of full health
  (30% and 20% with Bulwark, as a hound's bite scales), a blow that would
  kill downs instead, and both throw the player (9 and 7 m/s out, 3.5 and
  2.5 m/s up). The yowl sets `PlayerState::slowed` to 2 s: 50% speed,
  predicted by the client.
- **Windows.** Passing within 2.8 m of a boarded window, it stops and tears
  every board off in one 0.9 s blow, as Brutus smashes barriers.
- **Damage.** Bullets, shotguns (the weapon's class), explosives (measured to
  the nearest point of its body), and the knife each go through the fur's
  rules. Alternate ammo (the Arc and Cinder) does not go off on it, and the
  fence ignores it.
- **Insta-Kill and the Nuke.** Insta-Kill does not kill it outright: it
  strips the fur (full damage to the body) and doubles a hit on the bare
  head, as the Panzer's damage override does under Insta-Kill
  (`n_mechz_headshot_modifier`). A Nuke (our Kaboom) leaves it be, as the
  Panzer and Brutus are flagged `ignore_nuke`.
- **Points.** Hits on it pay nothing (the bosses' `no_damage_points`).
  Tearing the mask pays the tearer 100, and the kill pays the killer 250 and
  every player 500, all doubled by Double Points. The kill drops a Max Ammo
  where it falls, outside the power-up cycle.
- **Joining.** A client joining mid-fight draws it from the next snapshot,
  landed and in whatever it is doing; the boss bar follows it.

The script flags named here (`ignore_nuke`, `ignore_enemy_count`,
`no_damage_points`) are from memory of the community GSC dumps; searches
found no copy to confirm them against. The behaviour they describe matches
what players report of the Panzer and Brutus: Insta-Kill does not one-shot
them and a Nuke does not kill them.

## Visual effects

All effects follow `godot/scenes/effects/` (`explosion.tscn` #499, `impact.tscn`
#502) and scale particle counts across Low / Medium / High presets with zero
shadow-casting lights and zero depth-texture reads on Low/Medium:

- **Arrival (`big_cat_arrival.tscn`):** 1.5 s crackling icy-blue fog buildup,
  sky lightning bolt, radial fog burst, camera shake, and temporary map light
  flicker (`big_cat_light_flicker.gd`).
- **Glowing eyes & paw swipe trails (`big_cat_trail.gd`):** lightweight world-
  space ribbon trails on `eye_L`/`eye_R` (intensifying when the fur mask tears)
  and claw-arc trails on `paw_FL`/`paw_FR` during active swipes.
- **Hits (`big_cat_hit.tscn`, pooled):** dark red blood spray + tumbling cream/
  grey fur tufts on body hits, bigger fur burst on clump shed / mask tear, and
  icy-cyan HDR sparks + flash on exposed head/eyes weak-spot hits.
- **Yowl (`big_cat_shockwave.tscn`):** expanding ground shockwave ring
  (`big_cat_shockwave.gdshader`) + radial dust ring + close camera rattle.
- **Pounce landing (`big_cat_pounce_land.tscn`):** ground dust ring, rising
  billows, rubble chips (`chip.glb`), and camera shake.
- **Death collapse (`big_cat_death.tscn`):** wide fur-tuft burst, blood spray,
  rolling dust cloud, and fading icy-blue flash.
