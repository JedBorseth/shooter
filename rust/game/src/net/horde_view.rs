//! The Zombies horde as this client draws it: one `Zombie` (in puppet mode)
//! for every zombie the server sends, placed from the snapshots
//! ([`HordeHistory`], the same sampling the server's lag compensation uses),
//! with its swings, flinches, and death played as the counters in each
//! [`ZombieView`] change. Also mirrors the round, this player's points, and
//! the windows' boards onto the map's `ZombieDirector` and barriers, so the
//! Zombies HUD and the map work as they do offline.
//!
//! Zombies are drawn [`protocol::zombie_lag`] behind other players, since
//! they are sent half as often; the server rewinds them by the same amount.

use godot::prelude::*;
use shooter_sim::net::Tick;
use shooter_sim::net::horde::HordeHistory;
use shooter_sim::net::protocol::{
    self, BigCatCue, BigCatView, ZombieView, ZombiesEvent, ZombiesPhase,
};
use shooter_sim::zombies::mystery;

use super::{horde, machines};
use crate::big_cat::BigCat;
use crate::convert::to_godot;
use crate::hound::Hound;
use crate::zombie::Zombie;

/// The hound clients draw (`tools/build_hound.py`).
const HOUND_SCENE: &str = "res://scenes/zombies/hound.tscn";
/// The Big Cat clients draw (`godot/assets/characters/big_cat/big_cat.glb`).
const BIG_CAT_SCENE: &str = "res://scenes/zombies/big_cat.tscn";
/// Its name on the HUD's boss bar.
const BIG_CAT_NAME: &str = shooter_sim::big_cat::NAME;
/// The strike that brings a hound in (`scripts/zombies_hound_strike.gd`).
const STRIKE_SCRIPT: &str = "res://scripts/zombies_hound_strike.gd";
/// Alternate ammo going off (`scripts/zombies_alt_ammo_fx.gd`).
const ALT_AMMO_SCRIPT: &str = "res://scripts/zombies_alt_ammo_fx.gd";
use crate::zombie_director::ZombieDirector;

/// Seconds after the local player's own hit during which the server's
/// report of a hit on that zombie does not flinch it again.
const PREDICTED_FLINCH_SECONDS: f32 = 0.4;

struct Puppet {
    id: u8,
    node: PuppetNode,
    swings: u8,
    hits: u8,
    /// The Big Cat's latest state, when it is one.
    cat: Option<BigCatView>,
}

/// What a puppet draws: a zombie, a hound, or The Big Cat.
enum PuppetNode {
    Zombie(Gd<Zombie>),
    Hound(Gd<Hound>),
    BigCat(Gd<BigCat>),
}

impl PuppetNode {
    fn valid(&self) -> bool {
        match self {
            PuppetNode::Zombie(z) => z.is_instance_valid(),
            PuppetNode::Hound(h) => h.is_instance_valid(),
            PuppetNode::BigCat(c) => c.is_instance_valid(),
        }
    }

    fn alive(&self) -> bool {
        match self {
            PuppetNode::Zombie(z) => z.bind().is_alive(),
            PuppetNode::Hound(h) => h.bind().is_alive(),
            PuppetNode::BigCat(c) => c.bind().is_alive(),
        }
    }

    fn free(&mut self) {
        match self {
            PuppetNode::Zombie(z) => z.queue_free(),
            PuppetNode::Hound(h) => h.queue_free(),
            PuppetNode::BigCat(c) => c.queue_free(),
        }
    }

    fn position(&self) -> Vector3 {
        match self {
            PuppetNode::Zombie(z) => z.get_global_position(),
            PuppetNode::Hound(h) => h.get_global_position(),
            PuppetNode::BigCat(c) => c.get_global_position(),
        }
    }
}

pub struct HordeView {
    director: Gd<ZombieDirector>,
    scene: Gd<PackedScene>,
    hound_scene: Option<Gd<PackedScene>>,
    big_cat_scene: Option<Gd<PackedScene>>,
    /// Where The Big Cat's lightning struck before its body was drawn.
    big_cat_arrival: Option<Vector3>,
    /// The HUD's boss bar shows a Big Cat.
    boss_bar: bool,
    windows: Vec<Gd<Node3D>>,
    doors: Vec<Gd<Node3D>>,
    /// The power switch and the drink machines, in the server's order.
    power_switch: Option<Gd<Node3D>>,
    drink_machines: Vec<Gd<Node3D>>,
    crate_spots: Vec<Gd<Node3D>>,
    forge: Option<Gd<crate::forge::Forge>>,
    traps: Vec<Gd<Node3D>>,
    history: HordeHistory,
    puppets: Vec<Puppet>,
    lag: f64,
    /// Players down in last stand.
    downed: Vec<u8>,
}

impl HordeView {
    /// The view for the current map, if it is a Zombies map (it has a
    /// `ZombieDirector`). The director stops running a game of its own.
    pub fn attach(tree: &Gd<SceneTree>, snapshot_interval: u8) -> Option<Self> {
        let mut director = tree
            .get_first_node_in_group("zombies_wallet")?
            .try_cast::<ZombieDirector>()
            .ok()?;
        director.bind_mut().set_networked();
        // The drawn zombies replace the director's own.
        for zombie in director.bind().zombies().iter_shared() {
            let mut zombie = zombie;
            zombie.queue_free();
        }
        let scene = director.bind().zombie_scene();
        let map = director.get_parent();
        let windows = map.as_ref().map(horde::map_windows).unwrap_or_default();
        let doors = map.as_ref().map(horde::map_door_nodes).unwrap_or_default();
        let power_switch = map
            .as_ref()
            .and_then(|m| m.try_get_node_as::<Node3D>("PowerSwitch"));
        let drink_machines = map
            .as_ref()
            .map(machines::map_drink_machines)
            .unwrap_or_default()
            .into_iter()
            .map(|(node, _)| node)
            .collect();
        let crate_spots = map
            .as_ref()
            .map(machines::map_crate_spots)
            .unwrap_or_default();
        let forge = map
            .as_ref()
            .and_then(|m| m.try_get_node_as::<crate::forge::Forge>("Forge"));
        let traps = map.as_ref().map(machines::map_traps).unwrap_or_default();
        Some(Self {
            forge,
            traps,
            director,
            scene,
            hound_scene: godot::tools::try_load::<PackedScene>(HOUND_SCENE).ok(),
            big_cat_scene: godot::tools::try_load::<PackedScene>(BIG_CAT_SCENE).ok(),
            big_cat_arrival: None,
            boss_bar: false,
            windows,
            doors,
            power_switch,
            drink_machines,
            crate_spots,
            history: HordeHistory::default(),
            puppets: Vec::new(),
            downed: Vec::new(),
            lag: protocol::zombie_lag(snapshot_interval),
        })
    }

    /// Zombies drawn now (tests).
    pub fn drawn(&self) -> usize {
        self.puppets.len()
    }

    /// A snapshot carried the horde: zombies new to it appear, gone ones
    /// leave, and swings, hits, and deaths play.
    pub fn on_snapshot(&mut self, tick: Tick, zombies: Vec<ZombieView>) {
        self.puppets.retain_mut(|puppet| {
            let keep = puppet.node.valid() && zombies.iter().any(|z| z.id == puppet.id);
            // A dead one lies on in the corpse yard (or crumbles) and frees
            // itself.
            if !keep && puppet.node.valid() && puppet.node.alive() {
                puppet.node.free();
            }
            keep
        });
        for view in &zombies {
            match self.puppets.iter_mut().find(|p| p.id == view.id) {
                Some(puppet) => {
                    let swung = view.swings != puppet.swings;
                    puppet.swings = view.swings;
                    let hit = view.hits != puppet.hits;
                    puppet.hits = view.hits;
                    let (x, z) = protocol::hit_direction(view.hit_heading);
                    let part = protocol::HitPart::from_u8(view.hit_part);
                    let direction = Vector3::new(x, 0.0, z);
                    let part_index = part.part.map_or(-1, i64::from);
                    let force = f32::from(part.force);
                    let at = puppet.node.position() + Vector3::UP * 1.2;
                    let was = puppet.cat;
                    puppet.cat = view.big_cat;
                    match &mut puppet.node {
                        PuppetNode::BigCat(node) => {
                            let mut node = node.bind_mut();
                            if !view.alive {
                                node.net_die();
                            } else if hit {
                                // On the head with the mask gone: the weak spot.
                                let bare = view.big_cat.is_some_and(|c| c.mask == 0);
                                let head = matches!(part.part, Some(0 | 1));
                                let point = at + Vector3::UP * 1.8;
                                let shed = was.zip(view.big_cat).map_or(0, |(a, b)| {
                                    shooter_sim::big_cat::fur_left(a.health_fraction())
                                        .saturating_sub(shooter_sim::big_cat::fur_left(
                                            b.health_fraction(),
                                        ))
                                });
                                node.on_hit(
                                    point,
                                    -direction,
                                    bare && head,
                                    false,
                                    i64::from(shed),
                                );
                            }
                        }
                        PuppetNode::Zombie(node) => {
                            let mut node = node.bind_mut();
                            if swung {
                                node.net_swing();
                            }
                            if !view.alive {
                                node.net_die(direction, part_index, force);
                            } else if hit && !node.predicted_flinch(PREDICTED_FLINCH_SECONDS) {
                                node.flinch(direction, false, at, part_index, force);
                            }
                        }
                        PuppetNode::Hound(node) => {
                            let mut node = node.bind_mut();
                            if swung {
                                node.net_swing();
                            }
                            if !view.alive {
                                node.net_die();
                            } else if hit && !node.predicted_flinch(PREDICTED_FLINCH_SECONDS) {
                                node.flinch_along(direction);
                            }
                        }
                    }
                }
                None if view.alive && view.big_cat.is_some() => self.spawn_big_cat(view),
                None if view.alive && view.hound => self.spawn_hound(view),
                None if view.alive => self.spawn(view),
                None => {}
            }
        }
        self.show_boss_bar(&zombies);
        self.history.record(tick, zombies);
    }

    /// The HUD's boss bar follows The Big Cat while one is in the horde.
    fn show_boss_bar(&mut self, zombies: &[ZombieView]) {
        let cat = zombies.iter().find_map(|z| z.big_cat.map(|c| (z.alive, c)));
        let (active, health, mask) = match cat {
            // Shown once it has landed, until it dies.
            Some((alive, c)) if alive && c.action() != shooter_sim::big_cat::Action::Arriving => {
                (true, c.health_fraction(), c.mask_fraction())
            }
            Some((_, c)) => (false, c.health_fraction(), c.mask_fraction()),
            None => (false, 0.0, 0.0),
        };
        if !active && !self.boss_bar {
            return;
        }
        self.boss_bar = active;
        if let Some(mut hud) = self.director.get_node_or_null("../HUD/Zombies") {
            hud.call(
                "set_boss",
                &[
                    GString::from(BIG_CAT_NAME).to_variant(),
                    health.to_variant(),
                    mask.to_variant(),
                    active.to_variant(),
                ],
            );
        }
    }

    /// The Big Cat appears in the horde: it is drawn from its state.
    fn spawn_big_cat(&mut self, view: &ZombieView) {
        let Some(node) = self.big_cat_scene.as_ref().and_then(|s| s.instantiate()) else {
            return;
        };
        let Ok(mut cat) = node.try_cast::<BigCat>() else {
            godot_error!("net client: {BIG_CAT_SCENE} is not a BigCat");
            return;
        };
        cat.set_name(&format!("NetBigCat{}", view.id));
        self.director.add_child(&cat);
        if let Some(state) = view.big_cat {
            cat.bind_mut().net_apply(
                to_godot(view.position()),
                view.yaw(),
                Vector3::ZERO,
                i64::from(state.action),
                state.health_fraction(),
                state.mask_fraction(),
            );
        }
        if let Some(at) = self.big_cat_arrival.take() {
            cat.bind_mut().on_arrival(at);
        }
        self.puppets.push(Puppet {
            id: view.id,
            node: PuppetNode::BigCat(cat),
            swings: view.swings,
            hits: view.hits,
            cat: view.big_cat,
        });
    }

    /// The Big Cat drawn now, if one is.
    fn big_cat(&mut self) -> Option<Gd<BigCat>> {
        self.puppets.iter().find_map(|p| match &p.node {
            PuppetNode::BigCat(c) if c.is_instance_valid() => Some(c.clone()),
            _ => None,
        })
    }

    /// The Big Cat cued `cue` at `at`.
    fn big_cat_cue(&mut self, cue: BigCatCue, at: Vector3) {
        let cat = self.big_cat();
        match cue {
            BigCatCue::Arrival => {
                self.hud_call("boss_arrived", &[GString::from(BIG_CAT_NAME).to_variant()]);
                match cat {
                    Some(mut cat) => cat.bind_mut().on_arrival(at),
                    None => self.big_cat_arrival = Some(at),
                }
            }
            BigCatCue::PounceLanded => {
                if let Some(mut cat) = cat {
                    cat.bind_mut().on_pounce_land();
                }
            }
            BigCatCue::MaskTorn => {
                self.hud_call("notify_boss_hit", &[true.to_variant()]);
                if let Some(mut cat) = cat {
                    cat.bind_mut().on_hit(at, Vector3::UP, true, true, 0);
                }
            }
            BigCatCue::FurShed => {
                self.hud_call("notify_boss_hit", &[false.to_variant()]);
            }
            BigCatCue::Killed => self.hud_call("boss_killed", &[]),
        }
    }

    fn hud_call(&self, method: &str, args: &[Variant]) {
        if let Some(mut hud) = self.director.get_node_or_null("../HUD/Zombies")
            && hud.has_method(method)
        {
            hud.call(method, args);
        }
    }

    fn spawn_hound(&mut self, view: &ZombieView) {
        let Some(node) = self.hound_scene.as_ref().and_then(|s| s.instantiate()) else {
            return;
        };
        let Ok(mut hound) = node.try_cast::<Hound>() else {
            godot_error!("net client: {HOUND_SCENE} is not a Hound");
            return;
        };
        hound.set_name(&format!("NetHound{}", view.id));
        self.director.add_child(&hound);
        hound
            .bind_mut()
            .net_apply(to_godot(view.position()), view.yaw(), Vector3::ZERO);
        self.puppets.push(Puppet {
            id: view.id,
            node: PuppetNode::Hound(hound),
            swings: view.swings,
            hits: view.hits,
            cat: None,
        });
    }

    /// Alternate ammo `kind` went off through `points` (the first where).
    fn alt_ammo_fired(&mut self, kind: &str, points: PackedVector3Array) {
        let Ok(script) = godot::tools::try_load::<godot::classes::Script>(ALT_AMMO_SCRIPT) else {
            return;
        };
        let mut node = Node3D::new_alloc();
        node.set_script(&script);
        self.director.add_child(&node);
        node.call("setup", &[kind.to_variant(), points.to_variant()]);
    }

    fn hud_cue(&self, name: &str) {
        if let Some(mut hud) = self.director.get_node_or_null("../HUD/Zombies") {
            hud.call("play_cue", &[GString::from(name).to_variant()]);
        }
    }

    /// A strike lands at `at`: a hound is on its way.
    fn strike(&mut self, at: Vector3) {
        let Ok(script) = godot::tools::try_load::<godot::classes::Script>(STRIKE_SCRIPT) else {
            return;
        };
        let mut node = Node3D::new_alloc();
        node.set_script(&script);
        self.director.add_child(&node);
        node.set_global_position(at);
    }

    fn spawn(&mut self, view: &ZombieView) {
        let Some(node) = self.scene.instantiate() else {
            return;
        };
        let Ok(mut zombie) = node.try_cast::<Zombie>() else {
            godot_error!("net client: the director's zombie scene is not a Zombie");
            return;
        };
        zombie.set_name(&format!("NetZombie{}", view.id));
        zombie.set_rotation(Vector3::new(0.0, view.yaw(), 0.0));
        self.director.add_child(&zombie);
        zombie.set_global_position(to_godot(view.position()));
        self.puppets.push(Puppet {
            id: view.id,
            node: PuppetNode::Zombie(zombie),
            swings: view.swings,
            hits: view.hits,
            cat: None,
        });
    }

    /// Places every zombie at `render_tick` (the other players' drawn tick)
    /// less the zombie lag.
    pub fn draw(&mut self, render_tick: f64) {
        let tick = render_tick - self.lag;
        for puppet in &mut self.puppets {
            if !puppet.node.valid() || !puppet.node.alive() {
                continue;
            }
            let Some(sample) = self.history.sample(puppet.id, tick) else {
                continue;
            };
            let walking = sample.walking();
            let (feet, velocity) = (to_godot(sample.position), to_godot(sample.velocity));
            match &mut puppet.node {
                PuppetNode::Zombie(node) => node
                    .bind_mut()
                    .net_apply(feet, sample.yaw, velocity, walking),
                PuppetNode::Hound(node) => node.bind_mut().net_apply(feet, sample.yaw, velocity),
                PuppetNode::BigCat(node) => {
                    if let Some(state) = puppet.cat {
                        node.bind_mut().net_apply(
                            feet,
                            sample.yaw,
                            velocity,
                            i64::from(state.action),
                            state.health_fraction(),
                            state.mask_fraction(),
                        );
                    }
                }
            }
        }
    }

    /// A Zombies event: the round, points, and boards go to the director
    /// and the windows. `seconds_until` turns a server tick into seconds
    /// from now.
    /// `me` is the local player.
    pub fn on_event(
        &mut self,
        event: &ZombiesEvent,
        me: Option<u8>,
        seconds_until: impl Fn(Tick) -> f64,
    ) {
        match *event {
            ZombiesEvent::Denied => self.hud_cue("Denied"),
            ZombiesEvent::Round {
                round,
                phase,
                starts_at,
                remaining,
                hounds,
            } => {
                let phase = match phase {
                    ZombiesPhase::Break => 0,
                    ZombiesPhase::Fighting => 1,
                    ZombiesPhase::Over => 2,
                };
                let left = starts_at.map_or(0.0, seconds_until);
                self.director
                    .bind_mut()
                    .net_round(round, phase, left, remaining, hounds);
            }
            ZombiesEvent::Points { total, change } => {
                self.director.bind_mut().net_points(total, change);
            }
            ZombiesEvent::Boards { window, boards } => {
                if let Some(node) = self.windows.get_mut(usize::from(window)) {
                    node.call("show_boards", &[i64::from(boards).to_variant()]);
                }
            }
            ZombiesEvent::Door { door, open } => {
                if let Some(node) = self.doors.get_mut(usize::from(door)) {
                    node.call("set_open", &[open.to_variant(), true.to_variant()]);
                }
            }
            ZombiesEvent::PowerUpDropped {
                id,
                kind,
                at,
                remaining_ticks,
            } => {
                let left = f32::from(remaining_ticks) / shooter_sim::TICK_RATE as f32;
                self.director
                    .bind_mut()
                    .net_drop(id, kind, to_godot(at), left);
            }
            ZombiesEvent::PowerUpGone { id, by } => {
                self.director.bind_mut().net_drop_gone(id, by.is_some());
                if by.is_none() {
                    self.hud_cue("PowerUpExpire");
                }
            }
            ZombiesEvent::PowerUpTimers {
                insta_kill_until,
                double_points_until,
                fire_sale_until,
            } => {
                let insta = insta_kill_until.map_or(0.0, &seconds_until);
                let double = double_points_until.map_or(0.0, &seconds_until);
                let sale = fire_sale_until.map_or(0.0, &seconds_until);
                self.director.bind_mut().net_timers(insta, double, sale);
            }
            ZombiesEvent::Downed {
                player,
                bleeds_out_at,
            } => {
                let downed = bleeds_out_at.is_some();
                let was_downed = self.downed.contains(&player);
                if me == Some(player) && downed != was_downed {
                    self.hud_cue(if downed {
                        "LastStandDown"
                    } else {
                        "LastStandRevive"
                    });
                }
                self.downed.retain(|id| *id != player);
                if downed {
                    self.downed.push(player);
                }
            }
            ZombiesEvent::Power { on } => {
                self.director.bind_mut().net_power(on);
                if let Some(lever) = &mut self.power_switch {
                    // The map-wide clunk only when it comes on, not when a
                    // joining player is told it already is.
                    let was_on = lever.call("is_on", &[]).booleanize();
                    lever.call("set_on", &[on.to_variant()]);
                    if on && !was_on {
                        self.hud_cue("Power");
                    }
                }
                for machine in &mut self.drink_machines {
                    machine.call("set_powered", &[on.to_variant()]);
                }
                if let Some(forge) = &mut self.forge {
                    forge.bind_mut().set_powered(on);
                }
                for trap in &mut self.traps {
                    trap.call("set_powered", &[on.to_variant()]);
                }
            }
            ZombiesEvent::Machine {
                machine,
                available,
                price,
                needs_power,
            } => {
                if let Some(node) = self.drink_machines.get_mut(usize::from(machine)) {
                    node.call("set_available", &[available.to_variant()]);
                    node.call(
                        "set_terms",
                        &[i64::from(price).to_variant(), needs_power.to_variant()],
                    );
                }
            }
            ZombiesEvent::Drank { player, drink } => {
                if me == Some(player) {
                    self.hud_cue("Drink");
                }
                // The machine that sold it answers (its light and sound).
                for machine in &mut self.drink_machines {
                    if machine.get("drink").to_string() == drink.key() {
                        machine.call("sold", &[i64::from(player).to_variant()]);
                    }
                }
            }
            ZombiesEvent::Crate {
                spot,
                phase,
                by,
                weapon,
                until,
                sale,
            } => {
                let seconds = until.map_or(0.0, &seconds_until) as f32;
                let price = if sale {
                    mystery::SALE_PRICE
                } else {
                    mystery::PRICE
                };
                if let Some(node) = self.crate_spots.get(usize::from(spot)) {
                    crate::mystery_crate::show_on_spot(node, phase, by, weapon, seconds, me, price);
                }
            }
            ZombiesEvent::Forge {
                phase,
                by,
                weapon,
                until,
            } => {
                let seconds = until.map_or(0.0, &seconds_until) as f32;
                if let Some(forge) = &mut self.forge {
                    forge
                        .bind_mut()
                        .show(phase, me == Some(by), by, weapon, seconds);
                }
            }
            ZombiesEvent::HoundStrike { at } => self.strike(to_godot(at)),
            ZombiesEvent::BigCat { cue, at } => self.big_cat_cue(cue, to_godot(at)),
            ZombiesEvent::Trap { trap, phase, until } => {
                let seconds = until.map_or(0.0, &seconds_until) as f32;
                if let Some(node) = self.traps.get_mut(usize::from(trap)) {
                    node.call(
                        "show_phase",
                        &[phase.name().to_variant(), seconds.to_variant()],
                    );
                }
            }
            ZombiesEvent::AltAmmo {
                player,
                weapon,
                kind,
            } => {
                if me == Some(player) {
                    self.director
                        .bind_mut()
                        .net_alt_ammo(&weapon.def().key, kind.map(|k| k.label()));
                }
            }
            ZombiesEvent::AltAmmoFired {
                kind,
                at,
                struck,
                count,
            } => {
                // The Arc runs through where the struck stand (as drawn).
                let mut points = PackedVector3Array::new();
                points.push(to_godot(at) + Vector3::UP);
                for id in &struck[..usize::from(count).min(struck.len())] {
                    if let Some(p) = self.puppets.iter().find(|p| p.id == *id && p.node.valid()) {
                        points.push(p.node.position() + Vector3::UP);
                    }
                }
                self.alt_ammo_fired(kind.key(), points);
            }
            // Last stand on the HUD is `NetClient`'s, which knows names.
            ZombiesEvent::Hit { .. } | ZombiesEvent::Revive { .. } => {}
        }
    }

    /// Players down in last stand.
    pub fn downed(&self) -> &[u8] {
        &self.downed
    }

    pub fn director(&mut self) -> &mut Gd<ZombieDirector> {
        &mut self.director
    }

    /// This player's kills and headshots, from the scoreboard.
    pub fn set_tallies(&mut self, kills: u32, headshots: u32) {
        self.director.bind_mut().net_tallies(kills, headshots);
    }
}
