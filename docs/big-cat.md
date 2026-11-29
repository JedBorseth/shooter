# The Big Cat (Zombies mid-round boss)

A giant four-legged lynx-point cat (~3.8 m at the shoulder, ~7.0 m long) with
glowing icy-blue eyes and matted fur armour that enters mid-round during
Zombies matches while the round's zombies keep spawning.

- **Name / key:** `The Big Cat` / `big_cat`
- **Simulation:** `rust/sim/src/big_cat.rs` (engine-free, deterministic via
  `shooter_sim::rng` and `shooter_sim::fmath`) and `big_cat_hitboxes` in
  `rust/sim/src/hitbox.rs`.
- **Client view:** `rust/game/src/big_cat.rs` (`godot/scenes/zombies/big_cat.tscn`).
  Loads `godot/assets/characters/big_cat/big_cat.glb` when present and falls
  back to `godot/scenes/zombies/big_cat_placeholder.tscn` with identical
  animations (`idle`, `walk`, `run`, `swipe`, `pounce`, `roar`, `hit`, `death`)
  and sockets (`head`, `weak_spot`, `eye_L`, `eye_R`, `paw_FL`, `paw_FR`).
- **HUD:** `godot/scripts/ui/boss_health_bar.gd` (top-centre translucent plate
  matching `hud_paint.gd`, showing health, 7 fur-tier ticks, and fur armour /
  exposed weak-spot status).
- **Audio:** `res://assets/audio/zombies/big_cat/{arrival_roar,growl_1..3,hiss_1..2,yowl,swipe_whoosh_1..2,footstep_1..4,pounce_land,smash_wood,hurt_1..3,weakspot_hit,death,purr_loop,arrival_sting}.ogg`
  (missing files are skipped silently).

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
