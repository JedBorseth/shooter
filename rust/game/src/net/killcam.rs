//! Killcam playback on the client: the killer's eyes and weapon, and every
//! other player as the killer saw them, replayed from the client's own
//! recording of the snapshots (`shooter_sim::killcam::Tape`).
//!
//! The replay draws its own copies of the players (`RemotePlayer`s in a
//! `Killcam` node), so the live ones keep following the match underneath,
//! hidden and silent, and nothing about them jumps when the killcam ends.
//! The copies are kept from one killcam to the next (`Cast`).
//! The killer's copy is drawn from their eyes: its body hides and the local
//! player's first-person weapon rig plays their weapon (`ViewDriver`), aim,
//! reloads, switches, shots, and knife. Bodies that fall in the replay are
//! taken away when it ends, and bodies already lying in the world hide
//! while it plays (they may not have fallen yet at the replayed moment).

use godot::classes::node::ProcessMode;
use godot::prelude::*;
use shooter_sim::killcam::{Killcam, Playback, Tape};
use shooter_sim::movement::{MoveParams, Stance};
use shooter_sim::net::lag::RemoteSample;
use shooter_sim::weapon::{LoadStage, Reload, WeaponId};

use super::remote::RemotePlayer;
use crate::character::corpses::{CorpseYard, REPLAY_GROUP};
use crate::character::rig::SoldierRig;
use crate::convert::to_godot;
use crate::grenade_view::{GrenadeShow, HangingCloud};
use crate::viewmodel::{ViewAction, ViewFrame};

/// One frame of a killcam as the local player draws it.
#[derive(Clone, Copy, Debug)]
pub struct KillcamView {
    /// The killer's eye: position and view angles.
    pub camera: Transform3D,
    /// Field of view against the player's own (aiming zooms in).
    pub zoom: f32,
    /// What the first-person weapon shows.
    pub frame: ViewFrame,
}

/// Something the killer's weapon did this frame, beyond its pose.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum WeaponCue {
    Fired(WeaponId),
    Melee,
}

/// Turns the killer's replayed states into the first-person weapon's
/// frames: snapshots say what the weapon is doing, and this keeps the
/// timers (since a switch, a shot, a knife swing, a sprint's end) that the
/// rig animates from.
#[derive(Default)]
pub struct ViewDriver {
    last: Option<RemoteSample>,
    /// Replay seconds since the weapon came out, the last shot, the knife
    /// swing started, and the sprint ended.
    since_switch: f32,
    since_shot: Option<f32>,
    since_melee: Option<f32>,
    since_sprint: Option<f32>,
    look_velocity: Vector2,
}

/// Seconds a switch shows the weapon coming up, when the raise time is
/// unknown.
const MIN_RAISE: f32 = 0.2;

impl ViewDriver {
    /// The weapon's frame for sample `s`, `dt` replay seconds after the
    /// last, and what it did since.
    pub fn frame(&mut self, s: &RemoteSample, dt: f32, cues: &mut Vec<WeaponCue>) -> ViewFrame {
        let def = s.weapon.def();
        match self.last {
            Some(last) => {
                if last.weapon != s.weapon {
                    self.since_switch = 0.0;
                    self.since_shot = None;
                } else {
                    self.since_switch += dt;
                }
                let fired = s.shots_fired.wrapping_sub(last.shots_fired);
                if fired > 0 && fired < 64 && s.alive {
                    for _ in 0..fired.min(3) {
                        cues.push(WeaponCue::Fired(s.weapon));
                    }
                    self.since_shot = Some(0.0);
                } else if let Some(t) = &mut self.since_shot {
                    *t += dt;
                }
                if s.meleeing && !last.meleeing {
                    cues.push(WeaponCue::Melee);
                    self.since_melee = Some(0.0);
                } else if let Some(t) = &mut self.since_melee {
                    *t += dt;
                }
                if last.sprinting && !s.sprinting {
                    self.since_sprint = Some(0.0);
                } else if let Some(t) = &mut self.since_sprint {
                    *t += dt;
                }
                if dt > 0.0 {
                    let turned = Vector2::new(
                        shooter_sim::hitbox::gait::wrap_angle(s.yaw - last.yaw),
                        s.pitch - last.pitch,
                    ) / dt;
                    let measured = turned.clamp(Vector2::splat(-30.0), Vector2::splat(30.0));
                    let blend = 1.0 - (-20.0 * dt).exp();
                    self.look_velocity += (measured - self.look_velocity) * blend;
                }
            }
            // Mid-replay start: the weapon is already up.
            None => self.since_switch = def.raise_time.max(MIN_RAISE),
        }
        self.last = Some(*s);
        let action = self.action(s);
        let (sin, cos) = s.yaw.sin_cos();
        let v = s.velocity;
        let velocity = Vector3::new(v.x * cos - v.z * sin, v.y, -(v.x * sin + v.z * cos));
        let sprint_out = match self.since_sprint {
            Some(t) if def.sprint_out_time > 0.0 => (1.0 - t / def.sprint_out_time).clamp(0.0, 1.0),
            _ => 0.0,
        };
        ViewFrame {
            weapon: s.weapon,
            ads: s.ads,
            scope: if def.scope.is_some() { s.ads } else { 0.0 },
            visible: s.alive,
            sprinting: s.sprinting,
            // The killer crawling prone at the hip (the rule
            // `MoveState::crawling` applies, from the snapshot).
            crawling: s.stance == Stance::Prone
                && s.ads <= 0.0
                && s.velocity.x.hypot(s.velocity.z) > shooter_sim::movement::CRAWL_LOWERS_WEAPON,
            on_floor: s.on_floor,
            action,
            empty: false,
            look_velocity: self.look_velocity,
            velocity,
            // The body's stride is two footsteps; the weapon bobs per step.
            stride_phase: (s.progress.stride * 2.0).fract(),
            sprint_out,
            crouched: s.stance == Stance::Crouching,
            sliding: s.stance == Stance::Sliding,
            mantle_left: if s.mantling {
                (1.0 - s.progress.mantle) * 0.4
            } else {
                0.0
            },
            vaulting: s.vaulting,
            on_ladder: s.ladder.is_some(),
            put_away: s.charge_use.is_some(),
            defusing: s
                .charge_use
                .is_some_and(|(kind, _)| kind == shooter_sim::snd::UseKind::Defuse),
            feet: to_godot(s.position),
        }
    }

    fn action(&self, s: &RemoteSample) -> ViewAction {
        let def = s.weapon.def();
        if let Some(t) = s.throw {
            return ViewAction::Throwing(t, s.throw_kind);
        }
        if s.meleeing {
            let since = self.since_melee.unwrap_or(0.0);
            return ViewAction::Meleeing {
                strike_in: shooter_sim::melee::STRIKE_DELAY - since,
            };
        }
        let raise = def.raise_time.max(MIN_RAISE);
        if self.since_switch < raise {
            return ViewAction::Raising(self.since_switch / raise);
        }
        if s.reloading {
            let elapsed = s.progress.reload * shooter_sim::hitbox::clock::reload_seconds(s.weapon);
            return match def.reload {
                Reload::Magazine { .. } => ViewAction::Reloading {
                    elapsed,
                    empty: s.reload_empty,
                },
                Reload::PerRound { start, .. } if elapsed < start => ViewAction::Loading {
                    stage: LoadStage::Opening,
                    elapsed,
                    length: start,
                },
                Reload::PerRound {
                    start, per_round, ..
                } => ViewAction::Loading {
                    stage: LoadStage::Round,
                    elapsed: (elapsed - start).rem_euclid(per_round.max(0.05)),
                    length: per_round,
                },
            };
        }
        if def.cycle_time > 0.0
            && let Some(t) = self.since_shot
            && t < def.cycle_time
        {
            return ViewAction::Cycling(t / def.cycle_time);
        }
        ViewAction::Ready
    }
}

/// The camera for the killer's eyes in sample `s`, and its zoom.
pub fn eye(s: &RemoteSample) -> (Transform3D, f32) {
    let height = MoveParams::default().eye_height_at(s.crouch);
    let origin = to_godot(s.position) + Vector3::UP * height;
    let basis = Basis::from_euler(EulerOrder::YXZ, Vector3::new(s.pitch, s.yaw, 0.0));
    let ads = crate::viewmodel::ads_ease(s.ads);
    let zoom = 1.0 + (s.weapon.def().ads_fov_scale - 1.0) * ads;
    (Transform3D::new(basis, origin), zoom)
}

/// A killcam being played.
pub struct Playing {
    pub playback: Playback,
    cast: Cast,
    driver: ViewDriver,
    /// Bodies already lying in the world, hidden while the replay plays.
    hidden_corpses: Vec<Gd<SoldierRig>>,
    /// Wall-clock seconds the last frame has been held after the end.
    held: f32,
    /// The replay's grenades in flight, their blasts, and smoke clouds.
    grenades: GrenadeShow,
    /// The replay tick grenades were last drawn at (blasts after it play).
    grenades_tick: f64,
}

/// Seconds between the steps of a [`Cast`]'s work.
const STEP_EVERY: f32 = 0.06;
/// Copies kept ready: a 4v4's players.
const CAST: usize = 8;
/// The cast's node while a killcam plays, and while it waits.
const PLAYING_NAME: &str = "Killcam";
const WAITING_NAME: &str = "KillcamCast";

/// One of a [`Cast`]'s players: who it plays, if anyone, and whether what it
/// did in the last killcam has been cleared.
struct Copy {
    node: Gd<RemotePlayer>,
    who: Option<u8>,
    tidy: bool,
}

/// The players killcams are drawn with. Making eight, or taking them away, was
/// 60 or 25 ms of work in one frame, so they are kept from one killcam to the
/// next, and everything slow about them is done out of sight, one at a time:
/// made (or cleared of the last replay) while nobody can move
/// ([`Self::stock`]), and dressed and armed over the second between the last
/// kill and its replay ([`Self::prepare`]).
pub struct Cast {
    root: Gd<Node3D>,
    copies: Vec<Copy>,
    since_step: f32,
}

impl Cast {
    /// An empty, hidden cast under `parent`.
    pub fn new(parent: &mut Gd<Node>) -> Self {
        let mut root = Node3D::new_alloc();
        root.set_name(WAITING_NAME);
        // Guns the replay's bodies drop go with it (`CorpseYard`).
        root.add_to_group(REPLAY_GROUP);
        root.set_visible(false);
        root.set_process_mode(ProcessMode::DISABLED);
        parent.add_child(&root);
        Self {
            root,
            copies: Vec::new(),
            since_step: 0.0,
        }
    }

    /// Whether the scene it was made for is still there.
    pub fn is_valid(&self) -> bool {
        self.root.is_instance_valid()
    }

    /// Whether `STEP_EVERY` has passed since the last step.
    fn due(&mut self, dt: f32) -> bool {
        self.since_step += dt;
        let due = self.since_step >= STEP_EVERY;
        if due {
            self.since_step = 0.0;
        }
        due
    }

    /// Between killcams: clears one copy of the last, or makes one that is
    /// missing (`make` puts a new player under the node it is given).
    pub fn stock(&mut self, dt: f32, make: impl FnOnce(&mut Gd<Node>) -> Option<Gd<RemotePlayer>>) {
        if self.copies.len() >= CAST && self.copies.iter().all(|c| c.tidy) || !self.due(dt) {
            return;
        }
        if let Some(copy) = self.copies.iter_mut().find(|c| !c.tidy) {
            copy.clear();
        } else {
            self.make(make);
        }
    }

    fn make(
        &mut self,
        make: impl FnOnce(&mut Gd<Node>) -> Option<Gd<RemotePlayer>>,
    ) -> Option<usize> {
        let node = make(&mut self.root.clone().upcast())?;
        self.copies.push(Copy {
            node,
            who: None,
            tidy: true,
        });
        Some(self.copies.len() - 1)
    }

    /// Readies one more player of `killcam`, once `STEP_EVERY` has passed
    /// since the last. `dress` names a copy and gives it its colours.
    pub fn prepare(
        &mut self,
        killcam: &Killcam,
        tape: &Tape,
        dt: f32,
        make: impl FnMut(&mut Gd<Node>) -> Option<Gd<RemotePlayer>>,
        dress: impl Fn(u8, &mut Gd<RemotePlayer>),
    ) {
        if self.due(dt) {
            self.fill(killcam, tape, 1, make, dress);
        }
    }

    /// Readies up to `count` of the players still missing, each in the pose
    /// it starts the replay in, with its weapon in its hands.
    fn fill(
        &mut self,
        killcam: &Killcam,
        tape: &Tape,
        count: usize,
        mut make: impl FnMut(&mut Gd<Node>) -> Option<Gd<RemotePlayer>>,
        dress: impl Fn(u8, &mut Gd<RemotePlayer>),
    ) {
        let start = Playback::new(killcam);
        let missing: Vec<u8> = tape
            .ids_between(killcam.start_tick(), killcam.end_tick())
            .into_iter()
            .filter(|id| self.copies.iter().all(|c| c.who != Some(*id)))
            .take(count)
            .collect();
        for id in missing {
            let free = self.copies.iter().position(|c| c.who.is_none());
            let Some(index) = free.or_else(|| self.make(&mut make)) else {
                return;
            };
            let copy = &mut self.copies[index];
            if !copy.tidy {
                copy.clear();
            }
            copy.who = Some(id);
            copy.tidy = false;
            dress(id, &mut copy.node);
            let killer = id == killcam.killer;
            let tick = if killer {
                start.tick()
            } else {
                start.others_tick()
            };
            let mut body = copy.node.bind_mut();
            body.set_replay();
            body.set_first_person(killer);
            if let Some(sample) = tape.sample(id, tick) {
                body.apply(&sample, 0.0);
            }
        }
    }

    /// Hides everyone; nobody plays anyone any more.
    pub fn strike(&mut self) {
        self.root.set_name(WAITING_NAME);
        self.root.set_visible(false);
        self.root.set_process_mode(ProcessMode::DISABLED);
        for copy in &mut self.copies {
            copy.who = None;
        }
    }

    /// Takes the cast away for good.
    pub fn dismiss(mut self) {
        if self.root.is_instance_valid() {
            self.root.queue_free();
        }
    }
}

impl Copy {
    fn clear(&mut self) {
        self.node.bind_mut().put_away();
        self.tidy = true;
    }
}

impl Playing {
    /// Starts playing `killcam` from `tape` with the `cast` readied for it;
    /// whoever is still missing is readied now (see [`Cast::prepare`]).
    pub fn start(
        killcam: &Killcam,
        tape: &Tape,
        mut cast: Cast,
        make: impl FnMut(&mut Gd<Node>) -> Option<Gd<RemotePlayer>>,
        dress: impl Fn(u8, &mut Gd<RemotePlayer>),
    ) -> Self {
        cast.fill(killcam, tape, usize::MAX, make, dress);
        cast.root.set_name(PLAYING_NAME);
        cast.root.set_process_mode(ProcessMode::INHERIT);
        cast.root.set_visible(true);
        let tree = cast.root.get_tree();
        let yard = CorpseYard::of(&tree);
        let mut hidden_corpses: Vec<Gd<SoldierRig>> = yard.bind().corpses().iter_shared().collect();
        hidden_corpses.retain(|c| c.is_visible());
        for corpse in &mut hidden_corpses {
            corpse.set_visible(false);
        }
        Self {
            playback: Playback::new(killcam),
            cast,
            driver: ViewDriver::default(),
            hidden_corpses,
            held: 0.0,
            grenades: GrenadeShow::default(),
            grenades_tick: Playback::new(killcam).others_tick(),
        }
    }

    /// Advances the replay by `dt` wall-clock seconds and draws it: every
    /// copy posed from the tape, and the killer's view for the local player
    /// with what their weapon did. `None` once the killer is off the tape.
    pub fn update(
        &mut self,
        tape: &Tape,
        dt: f32,
        cues: &mut Vec<WeaponCue>,
    ) -> Option<KillcamView> {
        if self.playback.finished() {
            self.held += dt;
        }
        let replay_dt = self.playback.advance(dt);
        let killer = self.playback.killcam().killer;
        for copy in &mut self.cast.copies {
            let Some(id) = copy.who else {
                continue;
            };
            let tick = if id == killer {
                self.playback.tick()
            } else {
                self.playback.others_tick()
            };
            if let Some(sample) = tape.sample(id, tick) {
                copy.node.bind_mut().apply(&sample, replay_dt);
            }
        }
        self.draw_grenades(tape, replay_dt);
        let sample = tape.sample(killer, self.playback.tick())?;
        let frame = self.driver.frame(&sample, replay_dt, cues);
        let (camera, zoom) = eye(&sample);
        Some(KillcamView {
            camera,
            zoom,
            frame,
        })
    }

    /// The grenades on the tape at the replay's moment, drawn as the other
    /// players are (behind the killer by the shot's rewind): models in
    /// flight, a frag's or flashbang's blast as each goes off, and smoke
    /// clouds aged to the moment.
    fn draw_grenades(&mut self, tape: &Tape, dt: f32) {
        let tick = self.playback.others_tick();
        let mut parent = self.cast.root.clone().upcast::<Node>();
        self.grenades.begin();
        for g in tape.grenades_at(tick) {
            let key = (Some(g.owner), g.shot);
            self.grenades
                .place(&mut parent, key, g.kind, to_godot(g.position), 1e-3);
        }
        self.grenades.end();
        self.grenades.draw(dt.max(1e-3));
        if tick > self.grenades_tick {
            for blast in tape.blasts_between(self.grenades_tick, tick) {
                // Smoke clouds come from the tape's list of hanging clouds.
                if blast.kind != shooter_sim::equipment::Kind::Smoke {
                    let key = (Some(blast.owner), blast.shot);
                    self.grenades
                        .blast(&mut parent, key, blast.kind, to_godot(blast.position));
                }
            }
            self.grenades_tick = tick;
        }
        let hanging: Vec<HangingCloud> = tape
            .smokes_at(tick)
            .into_iter()
            .map(|s| HangingCloud {
                key: (s.owner, s.shot),
                at: to_godot(s.position),
                age: s.age,
            })
            .collect();
        self.grenades.sync_clouds(&mut parent, &hanging);
    }

    /// Wall-clock seconds the replay has held its last frame.
    pub fn held(&self) -> f32 {
        self.held
    }

    /// Takes the replay away: its players and the bodies they left, and
    /// shows the bodies that were lying in the world again. The cast is ready
    /// for the next one.
    pub fn stop(mut self) -> Cast {
        for copy in &mut self.cast.copies {
            copy.node.bind_mut().release_bodies();
        }
        self.grenades.clear();
        let tree = self.cast.root.get_tree();
        let mut yard = CorpseYard::of(&tree);
        yard.bind_mut().clear_replay_weapons();
        self.cast.strike();
        // Not one that sank away meanwhile: it waits, hidden, to be worn.
        let lying = yard.bind().corpses();
        for corpse in &mut self.hidden_corpses {
            if corpse.is_instance_valid() && lying.contains(&*corpse) {
                corpse.set_visible(true);
            }
        }
        self.cast
    }
}
