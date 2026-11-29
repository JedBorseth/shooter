//! `BigCat`: client-side presentation of The Big Cat mid-round Zombies boss
//! (`shooter_sim::big_cat`).
//!
//! Draws `res://assets/characters/big_cat/big_cat.glb` (`tools/build_big_cat.py`)
//! with its animations (`idle`, `walk`, `run`, `swipe`, `pounce`, `roar`,
//! `hit`, `death`) and its socket bones (`head`, `weak_spot`, `eye_L`,
//! `eye_R`, `paw_FL`, `paw_FR`), bound with `BoneAttachment3D`s.
//!
//! Drives:
//! - giant four-legged hit zones (`HitboxRig` via `big_cat::hitbox_pose`) and
//!   controller aim assist (`AimAssistTarget`);
//! - glowing icy-blue eye light trails and paw swipe trails (`big_cat_trail.gd`);
//! - pooled hit bursts (`big_cat_hit.tscn`: fur tufts + blood on body hits,
//!   icy sparks on exposed head/eyes weak-spot hits);
//! - one-shot arrival lightning/fog (`big_cat_arrival.tscn`), yowl shockwave
//!   (`big_cat_shockwave.tscn`), pounce landing dust (`big_cat_pounce_land.tscn`),
//!   and death collapse fur-and-dust burst (`big_cat_death.tscn`);
//! - all 14 GLM audio cues under `res://assets/audio/zombies/big_cat/` with
//!   graceful skip when any file is absent.

use godot::classes::animation::LoopMode;
use godot::classes::{
    AnimationPlayer, AudioStream, AudioStreamOggVorbis, AudioStreamPlayer, AudioStreamPlayer3D,
    BoneAttachment3D, GDScript, INode3D, Node, Node3D, OmniLight3D, PackedScene, ResourceLoader,
    Script, Skeleton3D,
};
use godot::prelude::*;
use shooter_sim::big_cat::{self, Action};

use crate::aim_assist::AimAssistTarget;
use crate::audio;
use crate::convert::to_sim;
use crate::effects;
use crate::hitbox_rig::HitboxRig;

/// The model, built in Blender by `tools/build_big_cat.py`.
const MODEL_GLB: &str = "res://assets/characters/big_cat/big_cat.glb";
const TRAIL_SCRIPT: &str = "res://scripts/big_cat_trail.gd";
const ARRIVAL_FX: &str = "res://scenes/effects/big_cat_arrival.tscn";
const HIT_FX: &str = "res://scenes/effects/big_cat_hit.tscn";
const SHOCKWAVE_FX: &str = "res://scenes/effects/big_cat_shockwave.tscn";
const POUNCE_LAND_FX: &str = "res://scenes/effects/big_cat_pounce_land.tscn";
const DEATH_FX: &str = "res://scenes/effects/big_cat_death.tscn";
const AUDIO_BASE: &str = "res://assets/audio/zombies/big_cat";

/// Pooled hit burst instances kept per boss (hidden when idle).
const HIT_POOL_SIZE: usize = 6;
/// Ground speed threshold (m/s) below which locomotion plays `idle`.
const STILL_SPEED: f32 = 0.4;
/// Stride distance (metres) between heavy boss footsteps.
const FOOTSTEP_STRIDE: f32 = 2.6;
/// Seconds between occasional chase growls.
const CHASE_GROWL_INTERVAL: f32 = 7.5;
/// Knock-back flinch distance and recovery rate on body hits.
const FLINCH_DISTANCE: f32 = 0.22;
const FLINCH_RECOVERY: f32 = 7.5;
/// The light the glowing eyes throw on the face: a warm-neutral white, so the
/// coat keeps its cream and silver-grey and the fires still read on the fur
/// (an icy-blue light here dyed the ruff cyan). The eyes themselves glow
/// icy blue in their own material.
const EYE_LIGHT: Color = Color::from_rgb(1.0, 0.9, 0.78);
/// Its energy with the fur mask on, and with the weak spot bared.
const EYE_LIGHT_ENERGY: f32 = 0.55;
const EYE_LIGHT_EXPOSED: f32 = 0.85;
/// Reach (m): the brow, cheeks and muzzle, not the ruff below the jaw.
const EYE_LIGHT_RANGE: f32 = 1.5;
/// Where it sits in the `head` bone's space (+Y runs forward out of the skull,
/// +Z up): just in front of the eyes, which are 0.89 m ahead of the pivot and
/// 0.30 m above it.
const EYE_LIGHT_AT: Vector3 = Vector3::new(0.0, 1.3, 0.24);

/// Optional 3D/2D audio voices for every Big Cat cue.
#[derive(Default)]
struct BossAudio {
    arrival_roar: Option<Gd<AudioStreamPlayer3D>>,
    arrival_sting: Option<Gd<AudioStreamPlayer>>,
    growl: Option<Gd<AudioStreamPlayer3D>>,
    hiss: Option<Gd<AudioStreamPlayer3D>>,
    yowl: Option<Gd<AudioStreamPlayer3D>>,
    swipe_whoosh: Option<Gd<AudioStreamPlayer3D>>,
    footstep: Option<Gd<AudioStreamPlayer3D>>,
    pounce_land: Option<Gd<AudioStreamPlayer3D>>,
    smash_wood: Option<Gd<AudioStreamPlayer3D>>,
    hurt: Option<Gd<AudioStreamPlayer3D>>,
    weakspot_hit: Option<Gd<AudioStreamPlayer3D>>,
    death: Option<Gd<AudioStreamPlayer3D>>,
    purr_loop: Option<Gd<AudioStreamPlayer3D>>,
}

#[derive(GodotClass)]
#[class(init, base = Node3D)]
pub struct BigCat {
    base: Base<Node3D>,
    #[init(node = "Hitboxes")]
    hitboxes: OnReady<Gd<HitboxRig>>,
    model_holder: Option<Gd<Node3D>>,
    anim: Option<Gd<AnimationPlayer>>,
    eye_light: Option<Gd<OmniLight3D>>,
    eye_trails: Vec<Gd<Node3D>>,
    paw_trails: Vec<Gd<Node3D>>,
    hit_pool: Vec<Gd<Node3D>>,
    next_hit_fx: usize,
    hit_scene: Option<Gd<PackedScene>>,
    arrival_scene: Option<Gd<PackedScene>>,
    shockwave_scene: Option<Gd<PackedScene>>,
    pounce_land_scene: Option<Gd<PackedScene>>,
    death_scene: Option<Gd<PackedScene>>,
    sfx: BossAudio,
    yaw: f32,
    moved: Vector3,
    action: Action,
    #[init(val = 1.0)]
    health_fraction: f32,
    #[init(val = 1.0)]
    mask_fraction: f32,
    #[init(val = true)]
    alive: bool,
    dead_for: f32,
    flinch: Vector3,
    step_accum: f32,
    growl_timer: f32,
    flinched_at: Option<f64>,
}

#[godot_api]
impl INode3D for BigCat {
    fn ready(&mut self) {
        self.model_holder = self.base().try_get_node_as::<Node3D>("Model");
        self.load_model();
        self.load_effect_scenes();
        self.load_audio();
        self.attach_socket_vfx();
        if let Some(holder) = &self.model_holder {
            effects::keep_decals_off(&holder.clone().upcast::<Node>());
        }
        if let Some(anim) = &mut self.anim {
            for name in ["idle", "walk", "run"] {
                if let Some(mut clip) = anim.get_animation(name) {
                    clip.set_loop_mode(LoopMode::LINEAR);
                }
            }
            if anim.has_animation("idle") {
                anim.play_ex().name("idle").done();
            }
        }
        if let Some(purr) = &mut self.sfx.purr_loop {
            purr.play();
        }
    }

    fn process(&mut self, delta: f64) {
        let _profile = crate::profile::scope("big_cat (frame)");
        let dt = delta as f32;
        if !self.alive {
            self.step_death(dt);
            return;
        }
        self.flinch *= 1.0 - (FLINCH_RECOVERY * dt).min(1.0);
        if let Some(holder) = &mut self.model_holder {
            holder.set_position(self.flinch);
        }
        let yaw = self.yaw;
        self.base_mut().set_rotation(Vector3::new(0.0, yaw, 0.0));
        self.update_eye_glow();
        self.update_locomotion(dt);
    }
}

#[godot_api]
impl BigCat {
    /// Server owns boss health; local hits predict hit markers only.
    #[func]
    pub fn apply_damage(&mut self, _amount: f32, _headshot: bool) -> bool {
        false
    }

    #[func]
    pub fn apply_melee(&mut self, _amount: f32) -> bool {
        false
    }

    /// Local player's hit prediction: immediate flinch + local fur/spark burst.
    #[func]
    pub fn react_to_hit(
        &mut self,
        direction: Vector3,
        _killed: bool,
        point: Vector3,
        part: i64,
        _force: f32,
    ) {
        self.flinched_at = Some(now_seconds());
        self.flinch_along(direction);
        let is_head = part == 0 || part == 1;
        let weak_spot = is_head && self.mask_fraction <= 0.001;
        self.play_hit_fx(point, -direction.normalized_or_zero(), weak_spot, false);
    }

    #[func]
    pub fn is_alive(&self) -> bool {
        self.alive
    }

    #[func]
    pub fn health_fraction(&self) -> f32 {
        self.health_fraction
    }

    #[func]
    pub fn mask_fraction(&self) -> f32 {
        self.mask_fraction
    }

    #[func]
    pub fn current_animation(&self) -> GString {
        self.anim
            .as_ref()
            .map_or_else(GString::new, |a| (&a.get_current_animation()).into())
    }

    /// Applies the latest server snapshot state for the boss.
    #[func]
    pub fn net_apply(
        &mut self,
        feet: Vector3,
        yaw: f32,
        velocity: Vector3,
        action_code: i64,
        health_fraction: f32,
        mask_fraction: f32,
    ) {
        self.base_mut().set_global_position(feet);
        self.yaw = yaw;
        self.moved = velocity;
        self.health_fraction = health_fraction.clamp(0.0, 1.0);
        self.mask_fraction = mask_fraction.clamp(0.0, 1.0);
        let next = Action::from_u8(action_code.clamp(0, u8::MAX as i64) as u8);
        if next != self.action {
            self.on_action_changed(self.action, next);
            self.action = next;
        }
        // Hide the boss mesh before the arrival lightning strike touches down.
        let landed = self.action != Action::Arriving;
        if let Some(holder) = &mut self.model_holder {
            holder.set_visible(landed);
        }
        if self.alive && landed {
            let pose = big_cat::hitbox_pose(to_sim(feet), yaw);
            self.hitboxes.bind_mut().set_pose(Some(pose));
        } else {
            self.hitboxes.bind_mut().set_pose(None);
        }
    }

    /// Spawns the arrival lightning/fog strike at `position` and plays the sting.
    #[func]
    pub fn on_arrival(&mut self, position: Vector3) {
        self.spawn_world_fx(self.arrival_scene.clone(), position);
        play_2d(&mut self.sfx.arrival_sting);
    }

    /// Plays authoritative hit feedback: fur tufts + blood, or weak-spot sparks.
    #[func]
    pub fn on_hit(
        &mut self,
        point: Vector3,
        normal: Vector3,
        weak_spot: bool,
        mask_torn: bool,
        fur_shed: i64,
    ) {
        let heavy_fur = mask_torn || fur_shed > 0;
        if !self.predicted_flinch(0.18) || heavy_fur || weak_spot {
            self.play_hit_fx(point, normal, weak_spot, heavy_fur);
        }
        if weak_spot || mask_torn {
            play_3d(&mut self.sfx.weakspot_hit);
        } else {
            play_3d(&mut self.sfx.hurt);
        }
        if heavy_fur {
            self.play_anim("hit", 0.08, 1.0);
        }
    }

    /// Plays the yowl shockwave ring + dust burst and sound.
    #[func]
    pub fn on_yowl(&mut self) {
        let pos = self.base().get_global_position();
        self.spawn_world_fx(self.shockwave_scene.clone(), pos);
        play_3d(&mut self.sfx.yowl);
    }

    /// Plays the pounce landing dust burst, shake, and impact sound.
    #[func]
    pub fn on_pounce_land(&mut self) {
        let pos = self.base().get_global_position();
        self.spawn_world_fx(self.pounce_land_scene.clone(), pos);
        play_3d(&mut self.sfx.pounce_land);
    }

    /// Plays the barrier wood-smash cue when tearing down window boards.
    #[func]
    pub fn on_barrier_smash(&mut self) {
        play_3d(&mut self.sfx.smash_wood);
    }

    /// Begins the death collapse, fur-and-dust burst, and death sound.
    #[func]
    pub fn net_die(&mut self) {
        if !self.alive {
            return;
        }
        self.alive = false;
        self.health_fraction = 0.0;
        self.action = Action::Dying;
        self.hitboxes.bind_mut().set_pose(None);
        if let Some(mut assist) = self.base().try_get_node_as::<AimAssistTarget>("AimAssist") {
            assist.bind_mut().set_active(false);
        }
        self.set_paw_trails(false);
        for trail in &mut self.eye_trails {
            trail.set("emitting", &false.to_variant());
        }
        if let Some(purr) = &mut self.sfx.purr_loop {
            purr.stop();
        }
        self.play_anim("death", 0.12, 1.0);
        play_3d(&mut self.sfx.death);
        let pos = self.base().get_global_position();
        self.spawn_world_fx(self.death_scene.clone(), pos);
    }
}

impl BigCat {
    fn load_model(&mut self) {
        let Ok(scene) = try_load::<PackedScene>(MODEL_GLB) else {
            godot_error!("big cat: {MODEL_GLB} did not load");
            return;
        };
        let Some(instance) = scene.instantiate() else {
            return;
        };
        if let Some(holder) = &mut self.model_holder {
            holder.add_child(&instance);
            self.anim = holder
                .find_child_ex("AnimationPlayer")
                .owned(false)
                .done()
                .and_then(|n| n.try_cast::<AnimationPlayer>().ok());
        }
    }

    fn load_effect_scenes(&mut self) {
        self.hit_scene = try_load::<PackedScene>(HIT_FX).ok();
        self.arrival_scene = try_load::<PackedScene>(ARRIVAL_FX).ok();
        self.shockwave_scene = try_load::<PackedScene>(SHOCKWAVE_FX).ok();
        self.pounce_land_scene = try_load::<PackedScene>(POUNCE_LAND_FX).ok();
        self.death_scene = try_load::<PackedScene>(DEATH_FX).ok();
    }

    fn load_audio(&mut self) {
        self.sfx.arrival_roar = self.make_voice_3d("arrival_roar", 1.03, 95.0, 4.0);
        self.sfx.growl = self.make_voice_3d("growl", 1.06, 55.0, 0.0);
        self.sfx.hiss = self.make_voice_3d("hiss", 1.06, 48.0, 1.0);
        self.sfx.yowl = self.make_voice_3d("yowl", 1.03, 80.0, 3.0);
        self.sfx.swipe_whoosh = self.make_voice_3d("swipe_whoosh", 1.08, 40.0, 1.0);
        self.sfx.footstep = self.make_voice_3d("footstep", 1.1, 45.0, -2.0);
        self.sfx.pounce_land = self.make_voice_3d("pounce_land", 1.05, 65.0, 3.0);
        self.sfx.smash_wood = self.make_voice_3d("smash_wood", 1.05, 55.0, 2.0);
        self.sfx.hurt = self.make_voice_3d("hurt", 1.08, 55.0, 0.0);
        self.sfx.weakspot_hit = self.make_voice_3d("weakspot_hit", 1.04, 60.0, 2.0);
        self.sfx.death = self.make_voice_3d("death", 1.02, 95.0, 4.0);

        let sting_base = format!("{AUDIO_BASE}/arrival_sting");
        if let Some(stream) = audio::variations(&sting_base, 1.0) {
            let mut player = AudioStreamPlayer::new_alloc();
            player.set_name("SfxArrivalSting");
            player.set_stream(&stream);
            player.set_bus("UI");
            player.set_volume_db(-2.0);
            self.base_mut().add_child(&player);
            self.sfx.arrival_sting = Some(player);
        }

        let purr_path = format!("{AUDIO_BASE}/purr_loop.ogg");
        if ResourceLoader::singleton().exists(&purr_path)
            && let Ok(stream) = try_load::<AudioStream>(&purr_path)
        {
            if let Ok(mut ogg) = stream.clone().try_cast::<AudioStreamOggVorbis>() {
                ogg.set_loop(true);
            }
            let mut player = AudioStreamPlayer3D::new_alloc();
            player.set_name("SfxPurrLoop");
            player.set_stream(&stream);
            player.set_bus("Effects");
            player.set_unit_size(4.0);
            player.set_max_distance(22.0);
            player.set_volume_db(-10.0);
            self.base_mut().add_child(&player);
            self.sfx.purr_loop = Some(player);
        }
    }

    fn make_voice_3d(
        &mut self,
        stem: &str,
        pitch: f32,
        max_distance: f32,
        volume_db: f32,
    ) -> Option<Gd<AudioStreamPlayer3D>> {
        let stream = audio::variations(&format!("{AUDIO_BASE}/{stem}"), pitch)?;
        let mut player = AudioStreamPlayer3D::new_alloc();
        player.set_name(&format!("Sfx_{stem}"));
        player.set_stream(&stream);
        player.set_bus("Effects");
        player.set_unit_size(5.0);
        player.set_max_distance(max_distance);
        player.set_volume_db(volume_db);
        player.set_position(Vector3::UP * 2.5);
        self.base_mut().add_child(&player);
        Some(player)
    }

    /// Finds a named socket (`head`, `eye_L`, `eye_R`, `paw_FL`, `paw_FR`) as a
    /// child `Node3D`, or binds a `BoneAttachment3D` if Codex exported it as a
    /// skeleton bone.
    fn find_socket(&mut self, name: &str) -> Option<Gd<Node3D>> {
        let holder = self.model_holder.as_ref()?;
        if let Some(node) = holder
            .find_child_ex(name)
            .owned(false)
            .done()
            .and_then(|n| n.try_cast::<Node3D>().ok())
        {
            return Some(node);
        }
        let mut skeleton = holder
            .find_children_ex("*")
            .type_("Skeleton3D")
            .owned(false)
            .done()
            .iter_shared()
            .next()
            .and_then(|n| n.try_cast::<Skeleton3D>().ok())?;
        if skeleton.find_bone(name) < 0 {
            return None;
        }
        let mut attach = BoneAttachment3D::new_alloc();
        attach.set_name(name);
        attach.set_bone_name(name);
        skeleton.add_child(&attach);
        Some(attach.upcast())
    }

    fn attach_socket_vfx(&mut self) {
        let trail_script = try_load::<GDScript>(TRAIL_SCRIPT).ok();
        if let Some(script) = &trail_script {
            let script_ref = script.clone().upcast::<Script>();
            for socket_name in ["eye_L", "eye_R"] {
                if let Some(mut socket) = self.find_socket(socket_name) {
                    let mut trail = godot::classes::MeshInstance3D::new_alloc();
                    trail.set_name(&format!("Trail_{socket_name}"));
                    trail.set_script(&script_ref);
                    trail.set(
                        "trail_color",
                        &Color::from_rgba(0.38, 0.88, 1.0, 0.9).to_variant(),
                    );
                    trail.set("energy", &2.8_f32.to_variant());
                    trail.set("width", &0.12_f32.to_variant());
                    trail.set("lifetime", &0.32_f32.to_variant());
                    trail.set("emitting", &true.to_variant());
                    socket.add_child(&trail);
                    self.eye_trails.push(trail.upcast());
                }
            }
            for socket_name in ["paw_FL", "paw_FR"] {
                if let Some(mut socket) = self.find_socket(socket_name) {
                    let mut trail = godot::classes::MeshInstance3D::new_alloc();
                    trail.set_name(&format!("Trail_{socket_name}"));
                    trail.set_script(&script_ref);
                    trail.set(
                        "trail_color",
                        &Color::from_rgba(0.75, 0.94, 1.0, 0.92).to_variant(),
                    );
                    trail.set("energy", &2.6_f32.to_variant());
                    trail.set("width", &0.55_f32.to_variant());
                    trail.set("lifetime", &0.26_f32.to_variant());
                    trail.set("emitting", &false.to_variant());
                    socket.add_child(&trail);
                    self.paw_trails.push(trail.upcast());
                }
            }
        }
        // Ensure weak_spot bone socket is also bound when present on the skeleton.
        let _ = self.find_socket("weak_spot");
        // A faint shadowless light from the glowing eyes on the face alone.
        if let Some(mut head) = self.find_socket("head") {
            let mut light = OmniLight3D::new_alloc();
            light.set_name("EyeGlow");
            light.add_to_group("big_cat_vfx");
            light.set_color(EYE_LIGHT);
            light.set_shadow(false);
            light.set_param(godot::classes::light_3d::Param::ENERGY, EYE_LIGHT_ENERGY);
            light.set_param(godot::classes::light_3d::Param::RANGE, EYE_LIGHT_RANGE);
            light.set_param(godot::classes::light_3d::Param::ATTENUATION, 1.6);
            light.set_param(godot::classes::light_3d::Param::SPECULAR, 0.2);
            light.set_position(EYE_LIGHT_AT);
            head.add_child(&light);
            self.eye_light = Some(light);
        }
    }

    fn on_action_changed(&mut self, prev: Action, next: Action) {
        if prev == Action::SwipeAct && next != Action::SwipeAct {
            self.set_paw_trails(false);
        }
        match next {
            Action::Arriving => {}
            Action::ArrivalRoar => {
                self.play_anim("roar", 0.1, 1.0);
                play_3d(&mut self.sfx.arrival_roar);
            }
            Action::SwipeWindup => {
                self.play_anim("swipe", 0.1, 1.0);
                play_3d(&mut self.sfx.hiss);
            }
            Action::SwipeAct => {
                self.ensure_phase_anim("swipe", 0.06, 1.0, 0.70);
                self.set_paw_trails(true);
                play_3d(&mut self.sfx.swipe_whoosh);
            }
            Action::PounceWindup => {
                self.play_anim("pounce", 0.12, 1.0);
                play_3d(&mut self.sfx.growl);
            }
            Action::PounceFlight => {
                self.ensure_phase_anim("pounce", 0.08, 1.0, 1.10);
            }
            Action::RoarWindup => {
                self.play_anim("roar", 0.12, 1.0);
            }
            Action::RoarAct => {
                self.ensure_phase_anim("roar", 0.08, 1.0, 0.80);
                self.on_yowl();
            }
            Action::Smash => {
                self.play_anim("swipe", 0.1, 1.0);
                self.on_barrier_smash();
            }
            Action::Reeling => {
                self.play_anim("hit", 0.06, 1.0);
            }
            Action::Dying | Action::Dead => {
                self.net_die();
            }
            Action::Idle | Action::Walk | Action::Run => {}
        }
    }

    fn update_locomotion(&mut self, dt: f32) {
        if !matches!(self.action, Action::Idle | Action::Walk | Action::Run) {
            return;
        }
        let speed = Vector3::new(self.moved.x, 0.0, self.moved.z).length();
        if speed > STILL_SPEED {
            self.step_accum += speed * dt;
            if self.step_accum >= FOOTSTEP_STRIDE {
                self.step_accum -= FOOTSTEP_STRIDE;
                play_3d(&mut self.sfx.footstep);
            }
            self.growl_timer += dt;
            if self.growl_timer >= CHASE_GROWL_INTERVAL {
                self.growl_timer = 0.0;
                play_3d(&mut self.sfx.growl);
            }
            let running = self.action == Action::Run || speed > 4.8;
            let clip = if running { "run" } else { "walk" };
            let pace = if running {
                (speed / big_cat::RUN_SPEED).clamp(0.6, 1.4)
            } else {
                (speed / big_cat::WALK_SPEED).clamp(0.6, 1.4)
            };
            self.ensure_loop_anim(clip, 0.18, pace);
        } else if !self.playing_one_shot() {
            self.ensure_loop_anim("idle", 0.25, 1.0);
        }
    }

    fn update_eye_glow(&mut self) {
        let exposed = self.mask_fraction <= 0.001;
        let energy = if exposed {
            EYE_LIGHT_EXPOSED
        } else {
            EYE_LIGHT_ENERGY
        };
        if let Some(light) = &mut self.eye_light {
            light.set_param(godot::classes::light_3d::Param::ENERGY, energy);
        }
        let trail_energy = if exposed { 4.0_f32 } else { 2.8_f32 };
        for trail in &mut self.eye_trails {
            trail.set("energy", &trail_energy.to_variant());
        }
    }

    fn set_paw_trails(&mut self, active: bool) {
        for trail in &mut self.paw_trails {
            trail.set("emitting", &active.to_variant());
            if !active {
                trail.call("clear_trail", &[]);
            }
        }
    }

    fn play_anim(&mut self, name: &str, blend: f64, speed: f32) {
        let Some(anim) = &mut self.anim else {
            return;
        };
        if !anim.has_animation(name) {
            return;
        }
        anim.set_speed_scale(speed);
        anim.play_ex().name(name).custom_blend(blend).done();
    }

    /// Continues an already-playing windup->strike clip without restarting it,
    /// or seeks directly to `seek_seconds` when joining mid-action.
    fn ensure_phase_anim(&mut self, name: &str, blend: f64, speed: f32, seek_seconds: f64) {
        let Some(anim) = &mut self.anim else {
            return;
        };
        if !anim.has_animation(name) {
            return;
        }
        anim.set_speed_scale(speed);
        if anim.get_current_animation() != name || !anim.is_playing() {
            anim.play_ex().name(name).custom_blend(blend).done();
            anim.seek_ex(seek_seconds).update(true).done();
        }
    }

    fn playing_one_shot(&self) -> bool {
        let Some(anim) = &self.anim else {
            return false;
        };
        if !anim.is_playing() {
            return false;
        }
        let cur = anim.get_current_animation();
        cur == "swipe" || cur == "pounce" || cur == "roar" || cur == "hit"
    }

    fn ensure_loop_anim(&mut self, name: &str, blend: f64, speed: f32) {
        let Some(anim) = &mut self.anim else {
            return;
        };
        if !anim.has_animation(name) {
            return;
        }
        if anim.get_current_animation() != name {
            anim.play_ex().name(name).custom_blend(blend).done();
        }
        anim.set_speed_scale(speed);
    }

    fn play_hit_fx(&mut self, point: Vector3, normal: Vector3, weak_spot: bool, heavy_fur: bool) {
        let idx = if let Some(free) = self
            .hit_pool
            .iter()
            .position(|n| !n.clone().call("busy", &[]).booleanize())
        {
            free
        } else if self.hit_pool.len() < HIT_POOL_SIZE {
            let Some(scene) = &self.hit_scene else {
                return;
            };
            let Some(mut node) = scene
                .instantiate()
                .and_then(|n| n.try_cast::<Node3D>().ok())
            else {
                return;
            };
            node.set_as_top_level(true);
            self.base_mut().add_child(&node);
            self.hit_pool.push(node);
            self.hit_pool.len() - 1
        } else {
            let idx = self.next_hit_fx % self.hit_pool.len();
            self.next_hit_fx = idx + 1;
            idx
        };
        let node = &mut self.hit_pool[idx];
        node.set_global_position(point);
        node.call(
            "setup",
            &[
                normal.to_variant(),
                weak_spot.to_variant(),
                heavy_fur.to_variant(),
            ],
        );
    }

    fn spawn_world_fx(&self, scene: Option<Gd<PackedScene>>, position: Vector3) {
        let Some(scene) = scene else {
            return;
        };
        let Some(mut node) = scene
            .instantiate()
            .and_then(|n| n.try_cast::<Node3D>().ok())
        else {
            return;
        };
        let parent = self
            .base()
            .is_inside_tree()
            .then(|| self.base().get_tree())
            .and_then(|t| t.get_current_scene())
            .or_else(|| self.base().get_parent());
        if let Some(mut parent) = parent {
            parent.add_child(&node);
            node.set_global_position(position);
        } else {
            node.free();
        }
    }

    pub fn flinch_along(&mut self, direction: Vector3) {
        let flat = Vector3::new(direction.x, 0.0, direction.z).normalized_or_zero();
        self.flinch = flat * FLINCH_DISTANCE;
    }

    fn predicted_flinch(&mut self, seconds: f32) -> bool {
        let recent = self
            .flinched_at
            .is_some_and(|at| now_seconds() - at < f64::from(seconds));
        self.flinched_at = None;
        recent
    }

    fn step_death(&mut self, dt: f32) {
        self.dead_for += dt;
        let t = (self.dead_for / big_cat::DEATH_SECONDS).clamp(0.0, 1.0);
        if let Some(light) = &mut self.eye_light {
            let fade = (1.0 - t * 2.5).max(0.0);
            light.set_param(
                godot::classes::light_3d::Param::ENERGY,
                EYE_LIGHT_ENERGY * fade,
            );
            if fade <= 0.0 {
                light.set_visible(false);
            }
        }
        // Sink cleanly into the floor over the last second of the collapse.
        if t > 0.75
            && let Some(holder) = &mut self.model_holder
        {
            let sink = (t - 0.75) / 0.25;
            holder.set_position(Vector3::DOWN * (sink * 2.4));
        }
        if t >= 1.0 {
            self.base_mut().queue_free();
        }
    }
}

fn play_3d(player: &mut Option<Gd<AudioStreamPlayer3D>>) {
    if let Some(p) = player {
        p.play();
    }
}

fn play_2d(player: &mut Option<Gd<AudioStreamPlayer>>) {
    if let Some(p) = player {
        p.play();
    }
}

fn now_seconds() -> f64 {
    godot::classes::Time::singleton().get_ticks_usec() as f64 / 1e6
}
