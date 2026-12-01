//! `Hound`: a Zombies hound as clients draw it (`net::horde_view`), for the
//! server's hound (`shooter_sim::zombies::hounds`, `net::horde`).
//!
//! The scene (`scenes/zombies/hound.tscn`) holds the Blender-built hound
//! (`tools/build_hound.py`) with its `run`, `bite`, and `idle` animations,
//! the hit zones the local player's shots and knife find (`HitboxRig`, posed
//! as the server rewinds hounds), and an aim-assist body. It runs at the
//! snapshots' pace, bites when the server's swing counter moves, flinches
//! when hit, and on death flares and crumbles to ash where it fell, as Black
//! Ops' hounds burst (no ragdoll).

use godot::classes::{AnimationPlayer, INode3D, Node3D, OmniLight3D, animation::LoopMode};
use godot::prelude::*;
use shooter_sim::zombies::hounds;

use crate::aim_assist::AimAssistTarget;
use crate::convert::to_sim;
use crate::hitbox_rig::HitboxRig;

/// Ground speed at which the gallop plays at its own pace (the hounds'
/// run speed).
const RUN_SPEED: f32 = 6.2;
/// Below this ground speed (m/s) it stands and pants.
const STILL_SPEED: f32 = 0.6;
/// Seconds a dead hound takes to crumble away.
const DEATH_SECONDS: f32 = 0.6;
/// How far a hit knocks the drawn body back, and how fast it recovers.
const FLINCH_DISTANCE: f32 = 0.12;
const FLINCH_RECOVERY: f32 = 8.0;
/// The death flare's light: enough to flash the floor round it, not so much
/// that it washes the crumbling body flat grey. It hangs over the body: at
/// 0.6 m and 2.5 it lit a hot white disc on the slab in front of the hound
/// that read as a lamp with no source.
const FLARE_ENERGY: f32 = 1.4;
const FLARE_HEIGHT: f32 = 1.0;
/// How much brighter the hide's cracks burn as it dies (fading with the
/// crumble): the body is what throws the flare's light.
const DEATH_BLAZE: f32 = 5.0;
/// How much of a highlight the flare draws on glossy floors.
const FLARE_SPECULAR: f32 = 0.1;
/// Its contact shadow's footprint (m): across the body, along it (the
/// gallop's reach, forepaws to hind paws), how far its centre sits ahead of
/// the hound's origin (midway between its paws), and its darkness at the
/// centre.
const CONTACT_WIDTH: f32 = 0.7;
const CONTACT_LENGTH: f32 = 1.4;
const CONTACT_AHEAD: f32 = 0.0;
const CONTACT_DARKNESS: f32 = 0.7;
/// The flare's colour, the hound's cold glow.
const GLOW: Color = Color::from_rgb(0.55, 0.85, 1.0);

#[derive(GodotClass)]
#[class(init, base = Node3D)]
pub struct Hound {
    base: Base<Node3D>,
    #[init(node = "Hitboxes")]
    hitboxes: OnReady<Gd<HitboxRig>>,
    anim: Option<Gd<AnimationPlayer>>,
    model: Option<Gd<Node3D>>,
    yaw: f32,
    /// Ground velocity, from the snapshots.
    moved: Vector3,
    #[init(val = true)]
    alive: bool,
    dead_for: f32,
    /// Seconds left of the bite playing.
    biting: f32,
    /// The drawn body's knock-back from a hit, easing out.
    flinch: Vector3,
    flare: Option<Gd<OmniLight3D>>,
    /// The hide's glowing materials, copied at death to blaze, with their
    /// own emission energy.
    blaze: Vec<(Gd<godot::classes::BaseMaterial3D>, f32)>,
    /// When the local player's hit last flinched it (engine seconds), so the
    /// server's report of that hit does not flinch it again.
    flinched_at: Option<f64>,
}

#[godot_api]
impl INode3D for Hound {
    fn ready(&mut self) {
        self.model = self.base().try_get_node_as::<Node3D>("Model");
        self.anim = self
            .model
            .as_ref()
            .and_then(|m| m.find_child_ex("AnimationPlayer").owned(false).done())
            .and_then(|n| n.try_cast::<AnimationPlayer>().ok());
        // It arrives snarling.
        crate::audio::zombies_cue(&mut self.base().clone(), "HoundGrowl", "hounds/growl");
        if let Some(anim) = &mut self.anim {
            for name in ["run", "idle"] {
                if let Some(mut animation) = anim.get_animation(name) {
                    animation.set_loop_mode(LoopMode::LINEAR);
                }
            }
            anim.play_ex().name("idle").done();
        }
        self.add_eye_glow();
    }

    fn process(&mut self, delta: f64) {
        let _profile = crate::profile::scope("hounds (frame)");
        let dt = delta as f32;
        if !self.alive {
            self.crumble(dt);
            return;
        }
        self.flinch *= 1.0 - (FLINCH_RECOVERY * dt).min(1.0);
        if let Some(model) = &mut self.model {
            model.set_position(self.flinch);
        }
        let yaw = self.yaw;
        self.base_mut().set_rotation(Vector3::new(0.0, yaw, 0.0));
        self.biting = (self.biting - dt).max(0.0);
        if self.biting > 0.0 {
            return;
        }
        let speed = Vector3::new(self.moved.x, 0.0, self.moved.z).length();
        let Some(anim) = &mut self.anim else {
            return;
        };
        if speed > STILL_SPEED {
            if anim.get_current_animation() != "run" {
                anim.play_ex().name("run").custom_blend(0.15).done();
            }
            anim.set_speed_scale((speed / RUN_SPEED).clamp(0.5, 1.4));
        } else if anim.get_current_animation() != "idle" {
            anim.set_speed_scale(1.0);
            anim.play_ex().name("idle").custom_blend(0.25).done();
        }
    }
}

#[godot_api]
impl Hound {
    /// The server owns its health; a hit here only predicts the marker.
    #[func]
    pub fn apply_damage(&mut self, _amount: f32, _headshot: bool) -> bool {
        false
    }

    #[func]
    pub fn apply_melee(&mut self, _amount: f32) -> bool {
        false
    }

    /// The local player's hit: a flinch now, before the server's word.
    #[func]
    pub fn react_to_hit(
        &mut self,
        direction: Vector3,
        _killed: bool,
        _point: Vector3,
        _part: i64,
        _force: f32,
    ) {
        self.flinched_at = Some(now_seconds());
        self.flinch_along(direction);
    }

    #[func]
    pub fn is_alive(&self) -> bool {
        self.alive
    }

    /// Places the drawn hound where the server's was, facing `yaw` and
    /// moving at `velocity`, with its hit zones posed to match.
    #[func]
    pub fn net_apply(&mut self, feet: Vector3, yaw: f32, velocity: Vector3) {
        self.base_mut().set_global_position(feet);
        self.yaw = yaw;
        self.moved = velocity;
        if self.alive {
            let pose = hounds::hitbox_pose(to_sim(feet), yaw);
            self.hitboxes.bind_mut().set_pose(Some(pose));
        }
    }

    /// The soft patch on the ground under it (`scripts/grounding.gd`): long
    /// and narrow, from its forepaws to its hocks, so a gallop's flight,
    /// with every paw off the floor, still reads as running on it rather
    /// than floating. It fades as the body crumbles.
    #[func]
    pub fn contact_footprint(&self) -> VarDictionary {
        let left = if self.alive {
            1.0
        } else {
            1.0 - (self.dead_for / DEATH_SECONDS).min(1.0)
        };
        let mut shape = VarDictionary::new();
        shape.set("width", CONTACT_WIDTH);
        shape.set("length", CONTACT_LENGTH);
        shape.set("ahead", CONTACT_AHEAD);
        shape.set("darkness", CONTACT_DARKNESS * left);
        shape
    }

    /// The server's hound bit (or snapped at nothing).
    #[func]
    pub fn net_swing(&mut self) {
        crate::audio::zombies_cue(&mut self.base().clone(), "HoundBark", "hounds/bark");
        if let Some(anim) = &mut self.anim {
            anim.set_speed_scale(1.0);
            anim.play_ex().name("bite").custom_blend(0.08).done();
            self.biting = anim
                .get_animation("bite")
                .map_or(0.35, |a| a.get_length() as f32);
        }
    }

    /// The server's hound died: it flares cold and crumbles where it fell.
    #[func]
    pub fn net_die(&mut self) {
        if !self.alive {
            return;
        }
        self.alive = false;
        self.hitboxes.bind_mut().set_pose(None);
        if let Some(mut assist) = self.base().try_get_node_as::<AimAssistTarget>("AimAssist") {
            assist.bind_mut().set_active(false);
        }
        if let Some(anim) = &mut self.anim {
            anim.pause();
        }
        // Its eyes go out; the embers off its back stop.
        if let Some(mut eyes) = self
            .base()
            .find_child_ex("Eyes")
            .recursive(true)
            .owned(false)
            .done()
            .and_then(|n| n.try_cast::<Node3D>().ok())
        {
            eyes.set_visible(false);
        }
        if let Some(mut embers) = self
            .base()
            .try_get_node_as::<godot::classes::GpuParticles3D>("Embers")
        {
            embers.set_emitting(false);
        }
        let mut flare = OmniLight3D::new_alloc();
        flare.set_color(GLOW);
        flare.set_param(godot::classes::light_3d::Param::ENERGY, FLARE_ENERGY);
        flare.set_param(godot::classes::light_3d::Param::RANGE, 5.0);
        // Light the floor round it, but no mirror glint: on a polished slab
        // the flare's highlight landed a metre in front of the body as a hot
        // white pool with no visible source.
        flare.set_param(godot::classes::light_3d::Param::SPECULAR, FLARE_SPECULAR);
        flare.set_position(Vector3::UP * FLARE_HEIGHT);
        self.base_mut().add_child(&flare);
        self.flare = Some(flare);
        self.blaze_hide();
    }
}

/// The hound's eyes in its skeleton's rest space, just in front of each
/// eyeball (`EYE_AT` in `tools/build_hound.py`: Blender (x, y, z) is Godot
/// (x, z, -y)).
const HOUND_EYES: [Vector3; 2] = [
    Vector3::new(0.033, 0.796, -0.652),
    Vector3::new(-0.033, 0.796, -0.652),
];

impl Hound {
    /// Gives this hound its own copies of the hide's glowing materials, so
    /// its cracks can blaze as it dies without lighting every hound's.
    fn blaze_hide(&mut self) {
        let Some(model) = &self.model else { return };
        for node in model
            .find_children_ex("*")
            .type_("MeshInstance3D")
            .recursive(true)
            .owned(false)
            .done()
            .iter_shared()
        {
            let Ok(mut mesh) = node.try_cast::<godot::classes::MeshInstance3D>() else {
                continue;
            };
            for surface in 0..mesh.get_surface_override_material_count() {
                let Some(material) = mesh
                    .get_active_material(surface)
                    .and_then(|m| m.try_cast::<godot::classes::BaseMaterial3D>().ok())
                else {
                    continue;
                };
                if !material.get_feature(godot::classes::base_material_3d::Feature::EMISSION) {
                    continue;
                }
                let Ok(copy) = material
                    .duplicate_resource()
                    .try_cast::<godot::classes::BaseMaterial3D>()
                else {
                    continue;
                };
                mesh.set_surface_override_material(surface, &copy);
                let energy = copy.get_emission_energy_multiplier();
                self.blaze.push((copy, energy));
            }
        }
    }

    /// Glow cards on the eyes (`shaders/zombie_eye_glow.gdshader`), as the
    /// zombies have: they keep the eyes reading as two cold points at range,
    /// which the hide's emission map cannot (it is 8-bit, shared with the
    /// cracks).
    fn add_eye_glow(&mut self) {
        let Some(model) = &self.model else { return };
        let Some(skeleton) = model
            .find_children_ex("*")
            .type_("Skeleton3D")
            .recursive(true)
            .owned(false)
            .done()
            .iter_shared()
            .next()
            .and_then(|n| n.try_cast::<godot::classes::Skeleton3D>().ok())
        else {
            return;
        };
        let head = skeleton.find_bone("head");
        if head < 0 {
            return;
        }
        let rest = skeleton.get_bone_global_rest(head);
        let mut attachment = godot::classes::BoneAttachment3D::new_alloc();
        attachment.set_name("Eyes");
        attachment.set_bone_name("head");
        skeleton.clone().upcast::<Node>().add_child(&attachment);
        let mut card = godot::classes::QuadMesh::new_gd();
        card.set_size(Vector2::new(1.0, 1.0));
        card.set_material(&crate::character::palette::hound_eye_material());
        for eye in HOUND_EYES {
            let mut mesh = godot::classes::MeshInstance3D::new_alloc();
            mesh.set_mesh(&card);
            mesh.set_cast_shadows_setting(
                godot::classes::geometry_instance_3d::ShadowCastingSetting::OFF,
            );
            mesh.set_custom_aabb(Aabb::new(Vector3::splat(-0.5), Vector3::splat(1.0)));
            mesh.set_position(rest.affine_inverse() * eye);
            attachment.add_child(&mesh);
        }
    }

    /// A hit the server reported, travelling along `direction`.
    pub fn flinch_along(&mut self, direction: Vector3) {
        let flat = Vector3::new(direction.x, 0.0, direction.z).normalized_or_zero();
        self.flinch = flat * FLINCH_DISTANCE;
    }

    /// Whether the local player's own hit flinched it in the last `seconds`;
    /// answers yes once per hit.
    pub fn predicted_flinch(&mut self, seconds: f32) -> bool {
        let recent = self
            .flinched_at
            .is_some_and(|at| now_seconds() - at < f64::from(seconds));
        self.flinched_at = None;
        recent
    }

    /// Shrinks and sinks the dead body and fades the flare, then frees it.
    fn crumble(&mut self, dt: f32) {
        self.dead_for += dt;
        let t = (self.dead_for / DEATH_SECONDS).min(1.0);
        if let Some(model) = &mut self.model {
            let scale = 1.0 - t * t;
            model.set_scale(Vector3::new(1.0 + t * 0.3, scale.max(0.02), 1.0 + t * 0.3));
            model.set_position(self.flinch + Vector3::DOWN * (t * 0.2));
        }
        if let Some(flare) = &mut self.flare {
            flare.set_param(
                godot::classes::light_3d::Param::ENERGY,
                FLARE_ENERGY * (1.0 - t),
            );
        }
        for (material, energy) in &mut self.blaze {
            material.set_emission_energy_multiplier(*energy * (1.0 + DEATH_BLAZE * (1.0 - t)));
        }
        if t >= 1.0 {
            self.base_mut().queue_free();
        }
    }
}

fn now_seconds() -> f64 {
    godot::classes::Time::singleton().get_ticks_usec() as f64 / 1e6
}
