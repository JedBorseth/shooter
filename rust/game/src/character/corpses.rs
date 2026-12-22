//! `CorpseYard`: where dead bodies and dropped guns stay after a death, so a
//! player who respawns gets a fresh body while the old one lies where it
//! fell, as in Call of Duty.
//!
//! One yard per scene, made on first use. It steps each corpse's ragdoll
//! until it freezes, and after a corpse's time (or once more than
//! [`MAX_CORPSES`] lie around) sinks it into the ground and puts it away.
//! Dropped guns are rigid bodies on the ragdoll layer, put away after
//! [`WEAPON_SECONDS`], at most [`MAX_WEAPONS`] at once.
//!
//! A soldier's body and a gun each take several milliseconds to build, so the
//! yard also keeps them for the next time ([`CorpseYard::take_body`],
//! [`CorpseYard::take_weapon`]): a body that has sunk away and a gun that
//! was put away or lay its time are hidden here and handed out again,
//! instead of being freed and built anew in the middle of a fight. The match
//! warm-up fills the shelves behind the loading screen
//! ([`CorpseYard::prepare`]).
//!
//! Only clients draw characters, so a dedicated server never makes one.

use std::collections::VecDeque;

use godot::classes::node::ProcessMode;
use godot::classes::rigid_body_3d::CenterOfMassMode;
use godot::classes::{
    BoxShape3D, CollisionShape3D, INode3D, MeshInstance3D, Node3D, PackedScene, PhysicsMaterial,
    RigidBody3D, SceneTree,
};
use godot::prelude::*;

use super::ragdoll::RAGDOLL_LAYER;
use super::rig::SoldierRig;
use crate::engine_cache::{EngineCache, EngineCacheKey};
use crate::viewmodel::{self, WeaponView};
use shooter_sim::weapon::WeaponId;

/// The body every player wears.
const SOLDIER_SCENE: &str = "res://scenes/characters/soldier.tscn";
/// Bodies and guns kept for reuse. A body lies [`SOLDIER_SECONDS`], so a
/// match that kills faster than these come back builds a new one.
const MAX_SPARE_BODIES: usize = 12;
const MAX_SPARE_WEAPONS: usize = 32;
/// Guns of each kind built ahead of a match ([`CorpseYard::prepare`]).
const SPARES_PER_WEAPON: usize = 2;

/// Bodies lying at once; the oldest sinks to make room. Few and short: on a
/// hill, bodies read as players lying prone.
pub const MAX_CORPSES: usize = 5;
/// Seconds a soldier's body lies before it sinks away.
pub const SOLDIER_SECONDS: f32 = 10.0;
/// A body sinks this far over this long, then is freed.
const SINK_DEPTH: f32 = 0.6;
const SINK_SECONDS: f32 = 1.5;
/// Dropped guns: how many and for how long.
pub const MAX_WEAPONS: usize = 8;
pub const WEAPON_SECONDS: f32 = 15.0;
const WEAPON_MASS: f32 = 3.5;

const GROUP: &str = "corpse_yard";
/// A killcam's replay is drawn under a node in this group: guns its bodies
/// drop belong to the replay and go when it ends.
pub const REPLAY_GROUP: &str = "killcam_replay";

thread_local! {
    /// Guns let go of and waiting for the yard to take them (a corpse the
    /// yard is stepping drops its gun while the yard is busy).
    static DROPS: EngineCache<Vec<Drop>> = EngineCache::default();
}

/// Lets go of a held gun: the scene's yard picks it up on its next frame, and
/// it falls as a rigid body moving at `velocity` and turning at `spin`
/// (radians a second).
/// A gun dropped from under a killcam's replay ([`REPLAY_GROUP`]) is freed
/// with the replay ([`CorpseYard::clear_replay_weapons`]).
pub fn drop_weapon(tree: &Gd<SceneTree>, view: Gd<Node3D>, velocity: Vector3, spin: Vector3) {
    CorpseYard::of(tree);
    let replay = in_replay(&view);
    DROPS.with_borrow_mut(|drops| {
        drops.push(Drop {
            view,
            velocity,
            spin,
            replay,
        })
    });
}

/// Whether `node` is drawn under a killcam's replay, or held by a body the
/// replay left in the yard.
fn in_replay(node: &Gd<Node3D>) -> bool {
    let mut at = node.get_parent();
    while let Some(parent) = at {
        if parent.is_in_group(REPLAY_GROUP) {
            return true;
        }
        at = parent.get_parent();
    }
    false
}

struct Drop {
    view: Gd<Node3D>,
    velocity: Vector3,
    spin: Vector3,
    replay: bool,
}

struct Corpse {
    rig: Gd<SoldierRig>,
    age: f32,
    lifetime: f32,
    sinking: Option<f32>,
}

struct Dropped {
    body: Gd<RigidBody3D>,
    /// The gun on it, to keep once it has lain its time.
    gun: Option<(WeaponId, Gd<WeaponView>)>,
    age: f32,
    /// Dropped in a killcam's replay.
    replay: bool,
}

#[derive(GodotClass)]
#[class(init, base = Node3D)]
pub struct CorpseYard {
    base: Base<Node3D>,
    corpses: VecDeque<Corpse>,
    weapons: VecDeque<Dropped>,
    /// Hidden and waiting to be used again.
    spare_bodies: Vec<Gd<SoldierRig>>,
    spare_weapons: VecDeque<(WeaponId, Gd<WeaponView>)>,
}

#[godot_api]
impl INode3D for CorpseYard {
    fn process(&mut self, delta: f64) {
        let _profile = crate::profile::scope("corpses");
        let dt = delta as f32;
        self.corpses.retain(|c| c.rig.is_instance_valid());
        let mut sunk = Vec::new();
        // Make room: the oldest bodies sink first.
        let lying = self.corpses.iter().filter(|c| c.sinking.is_none()).count();
        let mut excess = lying.saturating_sub(MAX_CORPSES);
        for corpse in self.corpses.iter_mut() {
            if excess == 0 {
                break;
            }
            if corpse.sinking.is_none() {
                corpse.sinking = Some(0.0);
                excess -= 1;
            }
        }
        for corpse in self.corpses.iter_mut() {
            corpse.age += dt;
            if corpse.sinking.is_none() && corpse.age >= corpse.lifetime {
                corpse.sinking = Some(0.0);
            }
            match &mut corpse.sinking {
                None => corpse.rig.bind_mut().step_corpse(dt),
                Some(t) => {
                    if *t == 0.0 {
                        corpse.rig.bind_mut().freeze_ragdoll();
                    }
                    *t += dt;
                    let step = SINK_DEPTH * dt / SINK_SECONDS;
                    let position = corpse.rig.get_global_position() + Vector3::DOWN * step;
                    corpse.rig.set_global_position(position);
                    if *t >= SINK_SECONDS {
                        sunk.push(corpse.rig.clone());
                    }
                }
            }
        }
        self.corpses
            .retain(|c| c.sinking.is_none_or(|t| t < SINK_SECONDS));
        for rig in sunk {
            self.shelve_body(rig);
        }

        for drop in DROPS.with_borrow_mut(std::mem::take) {
            if drop.view.is_instance_valid() {
                self.lay_weapon(drop);
            }
        }
        self.weapons.retain(|w| w.body.is_instance_valid());
        for dropped in self.weapons.iter_mut() {
            dropped.age += dt;
        }
        while self.weapons.len() > MAX_WEAPONS
            || self
                .weapons
                .front()
                .is_some_and(|w| w.age >= WEAPON_SECONDS)
        {
            if let Some(old) = self.weapons.pop_front() {
                self.clear_dropped(old);
            }
        }
    }
}

#[godot_api]
impl CorpseYard {
    /// Bodies lying (tests).
    #[func]
    pub fn corpse_count(&self) -> i64 {
        self.corpses.len() as i64
    }

    /// Guns lying (tests).
    #[func]
    pub fn weapon_count(&self) -> i64 {
        self.weapons.len() as i64
    }

    /// Guns lying that a killcam's replay dropped (tests).
    #[func]
    pub fn replay_weapon_count(&self) -> i64 {
        let waiting = DROPS.with_borrow(|drops| drops.iter().filter(|d| d.replay).count());
        (self.weapons.iter().filter(|w| w.replay).count() + waiting) as i64
    }

    /// The bodies, oldest first (tests).
    #[func]
    pub fn corpses(&self) -> Array<Gd<SoldierRig>> {
        self.corpses.iter().map(|c| c.rig.clone()).collect()
    }

    /// Builds soldiers' bodies and guns of each kind ahead of the match, so
    /// the first deaths and switches find them ready, and finds the sounds of
    /// each gun for the first shot and reload. One call builds one
    /// thing and returns whether there is more to build, so the loading
    /// screen keeps drawing.
    #[func]
    fn prepare(&mut self) -> bool {
        if self.spare_bodies.len() < MAX_SPARE_BODIES {
            let Some(rig) = build_body() else {
                return false;
            };
            self.base_mut().add_child(&rig);
            self.shelve_body(rig);
            return true;
        }
        let next = WeaponId::all()
            .filter(|id| viewmodel::base_weapon(*id) == *id)
            .find(|id| {
                let have = self.spare_weapons.iter().filter(|(w, _)| w == id);
                have.count() < SPARES_PER_WEAPON
            });
        if let Some(id) = next
            && self.spare_weapons.len() < MAX_SPARE_WEAPONS
            && let Some(view) = viewmodel::instantiate_world_weapon(id)
        {
            crate::gunfire::precache(id);
            crate::weapon_foley::precache(id);
            self.base_mut().add_child(&view);
            self.shelve_weapon(id, view);
            return true;
        }
        false
    }

    /// The bodies and guns waiting to be used again, hidden (the warm-up
    /// draws them once; tests).
    #[func]
    fn spare_nodes(&self) -> Array<Gd<Node3D>> {
        let bodies = self.spare_bodies.iter().map(|b| b.clone().upcast());
        let guns = self.spare_weapons.iter().map(|(_, w)| w.clone().upcast());
        bodies.chain(guns).collect()
    }

    /// The scene's yard, made on first use (scripts).
    #[func]
    fn in_scene(tree: Gd<SceneTree>) -> Gd<CorpseYard> {
        Self::of(&tree)
    }

    /// Ragdolls moving now, across the scene (tests).
    #[func]
    pub fn simulating() -> i64 {
        super::ragdoll::simulating() as i64
    }
}

impl CorpseYard {
    /// The scene's yard, made on first use.
    pub fn of(tree: &Gd<SceneTree>) -> Gd<CorpseYard> {
        if let Some(node) = tree.get_first_node_in_group(GROUP)
            && let Ok(yard) = node.try_cast::<CorpseYard>()
        {
            return yard;
        }
        let mut yard = CorpseYard::new_alloc();
        yard.set_name("CorpseYard");
        yard.add_to_group(GROUP);
        let mut parent = tree
            .get_current_scene()
            .unwrap_or_else(|| tree.get_root().upcast());
        parent.add_child(&yard);
        yard
    }

    /// Takes a dying body: it stays where it fell for `lifetime` seconds.
    pub fn adopt(&mut self, mut rig: Gd<SoldierRig>, lifetime: f32) {
        let yard = self.to_gd();
        if rig.get_parent().is_some() {
            rig.reparent_ex(&yard).keep_global_transform(true).done();
        } else {
            self.base_mut().add_child(&rig);
        }
        self.corpses.push_back(Corpse {
            rig,
            age: 0.0,
            lifetime,
            sinking: None,
        });
    }

    /// Takes a body back out of the yard and frees it (a death this client
    /// predicted that the server did not confirm).
    pub fn release(&mut self, mut rig: Gd<SoldierRig>) {
        let id = rig.instance_id();
        self.corpses.retain(|c| c.rig.instance_id() != id);
        rig.bind_mut().freeze_ragdoll();
        rig.queue_free();
    }

    /// A soldier's body, hidden, with no parent: one that has lain its time
    /// if there is one, else a new one. It comes alive on its next update.
    pub fn take_body(&mut self) -> Option<Gd<SoldierRig>> {
        while let Some(mut rig) = self.spare_bodies.pop() {
            if rig.is_instance_valid() {
                self.base_mut().remove_child(&rig);
                rig.set_process_mode(ProcessMode::INHERIT);
                rig.set_transform(Transform3D::IDENTITY);
                return Some(rig);
            }
        }
        let mut rig = build_body()?;
        rig.set_visible(false);
        Some(rig)
    }

    /// Hides a body and keeps it for [`Self::take_body`].
    fn shelve_body(&mut self, mut rig: Gd<SoldierRig>) {
        if self.spare_bodies.len() >= MAX_SPARE_BODIES || !is_soldier(&rig) {
            rig.queue_free();
            return;
        }
        rig.bind_mut().put_away();
        rig.set_visible(false);
        rig.set_process_mode(ProcessMode::DISABLED);
        rig.set_name("SpareBody");
        self.spare_bodies.push(rig);
    }

    /// A third-person `id`, shown, with no parent: a spare if there is one,
    /// else a new one. Spares are kept as the plain weapon and refitted with
    /// this variant's attachments.
    pub fn take_weapon(&mut self, id: WeaponId) -> Option<Gd<WeaponView>> {
        self.spare_weapons.retain(|(_, w)| w.is_instance_valid());
        let base = viewmodel::base_weapon(id);
        if let Some(index) = self
            .spare_weapons
            .iter()
            .position(|(have, _)| *have == base)
            && let Some((_, mut view)) = self.spare_weapons.remove(index)
        {
            view.bind_mut().refit_world(id);
            self.base_mut().remove_child(&view);
            view.set_process_mode(ProcessMode::INHERIT);
            view.set_transform(Transform3D::IDENTITY);
            view.set_visible(true);
            return Some(view);
        }
        viewmodel::instantiate_world_weapon(id)
    }

    /// Hides a third-person `id` and keeps it for [`Self::take_weapon`]; past
    /// [`MAX_SPARE_WEAPONS`] the one unused the longest goes.
    pub fn shelve_weapon(&mut self, id: WeaponId, mut view: Gd<WeaponView>) {
        view.bind_mut().put_away();
        view.set_visible(false);
        view.set_process_mode(ProcessMode::DISABLED);
        let yard = self.to_gd();
        if view
            .get_parent()
            .is_some_and(|p| p != yard.clone().upcast())
        {
            view.reparent_ex(&yard).keep_global_transform(false).done();
        } else if view.get_parent().is_none() {
            self.base_mut().add_child(&view);
        }
        view.set_name("SpareWeapon");
        self.spare_weapons
            .push_back((viewmodel::base_weapon(id), view));
        while self.spare_weapons.len() > MAX_SPARE_WEAPONS {
            if let Some((_, mut old)) = self.spare_weapons.pop_front() {
                old.queue_free();
            }
        }
    }

    /// Takes every body and gun off the ground at once, keeping them for the
    /// next deaths: a new match or round.
    pub fn clear(&mut self) {
        for corpse in std::mem::take(&mut self.corpses) {
            if corpse.rig.is_instance_valid() {
                self.shelve_body(corpse.rig);
            }
        }
        for dropped in std::mem::take(&mut self.weapons) {
            if dropped.body.is_instance_valid() {
                self.clear_dropped(dropped);
            }
        }
        // Guns let go of this frame, before the yard laid them.
        for drop in DROPS.with_borrow_mut(std::mem::take) {
            let mut view = drop.view;
            if !view.is_instance_valid() {
                continue;
            }
            let gun = view.clone().try_cast::<WeaponView>().ok();
            match gun.and_then(|gun| gun.bind().world_id().map(|id| (id, gun.clone()))) {
                Some((id, gun)) => self.shelve_weapon(id, gun),
                None => view.queue_free(),
            }
        }
    }

    /// Takes a gun that lay its time off the ground, keeping its model.
    fn clear_dropped(&mut self, mut dropped: Dropped) {
        if let Some((id, view)) = dropped.gun.take()
            && view.is_instance_valid()
        {
            self.shelve_weapon(id, view);
        }
        dropped.body.queue_free();
    }

    fn lay_weapon(&mut self, drop: Drop) {
        let Drop {
            mut view,
            velocity,
            spin,
            replay,
        } = drop;
        let place = view.get_global_transform();
        let bounds = shown_bounds(&view);
        let mut body = RigidBody3D::new_alloc();
        body.set_name("DroppedWeapon");
        body.set_collision_layer(RAGDOLL_LAYER);
        body.set_collision_mask(1);
        body.set_mass(WEAPON_MASS);
        body.set_angular_damp(1.0);
        body.set_center_of_mass_mode(CenterOfMassMode::CUSTOM);
        body.set_center_of_mass(bounds.center());
        let mut material = PhysicsMaterial::new_gd();
        material.set_friction(0.8);
        material.set_bounce(0.1);
        body.set_physics_material_override(&material);
        let mut shape = BoxShape3D::new_gd();
        shape.set_size(bounds.size.coord_max(Vector3::splat(0.03)));
        let mut collision = CollisionShape3D::new_alloc();
        collision.set_shape(&shape);
        collision.set_position(bounds.center());
        body.add_child(&collision);
        self.base_mut().add_child(&body);
        body.set_global_transform(place);
        if view.get_parent().is_some() {
            view.reparent_ex(&body).keep_global_transform(true).done();
        } else {
            body.add_child(&view);
        }
        body.set_linear_velocity(velocity);
        body.set_angular_velocity(spin);
        let gun = view
            .try_cast::<WeaponView>()
            .ok()
            .and_then(|view| view.bind().world_id().map(|id| (id, view.clone())));
        self.weapons.push_back(Dropped {
            body,
            gun,
            age: 0.0,
            replay,
        });
    }

    /// Frees the guns a killcam's replay dropped, including any still
    /// waiting to be taken: the replay is over.
    pub fn clear_replay_weapons(&mut self) {
        DROPS.with_borrow_mut(|drops| {
            drops.retain_mut(|drop| {
                if drop.replay && drop.view.is_instance_valid() {
                    drop.view.queue_free();
                }
                !drop.replay
            })
        });
        self.weapons.retain_mut(|dropped| {
            if dropped.replay && dropped.body.is_instance_valid() {
                dropped.body.queue_free();
            }
            !dropped.replay
        });
    }
}

fn build_body() -> Option<Gd<SoldierRig>> {
    let rig = try_load::<PackedScene>(SOLDIER_SCENE)
        .ok()
        .and_then(|scene| scene.try_instantiate_as::<SoldierRig>());
    if rig.is_none() {
        godot_error!("CorpseYard: cannot make a body from {SOLDIER_SCENE}");
    }
    rig
}

/// Whether a body is the one every player wears (a target dummy's is not),
/// so any player can wear it next.
fn is_soldier(rig: &Gd<SoldierRig>) -> bool {
    rig.get_scene_file_path() == SOLDIER_SCENE
}

/// The bounds of a node's shown meshes, in its own space.
fn shown_bounds(root: &Gd<Node3D>) -> Aabb {
    let inverse = root.get_global_transform().affine_inverse();
    let mut bounds: Option<Aabb> = None;
    for node in root
        .find_children_ex("*")
        .type_("MeshInstance3D")
        .owned(false)
        .done()
        .iter_shared()
    {
        let Ok(mesh) = node.try_cast::<MeshInstance3D>() else {
            continue;
        };
        if !mesh.is_visible_in_tree() && root.is_visible_in_tree() {
            continue;
        }
        let local = inverse * mesh.get_global_transform();
        let aabb = local * mesh.get_aabb();
        bounds = Some(bounds.map_or(aabb, |b| b.merge(aabb)));
    }
    bounds.unwrap_or(Aabb::new(
        Vector3::new(-0.03, -0.1, -0.5),
        Vector3::new(0.06, 0.2, 0.7),
    ))
}
