//! Drawing live grenades and their blasts, on clients only.
//!
//! Each live grenade is one instance of the frag model, placed between the
//! last two positions the simulation (offline, or the thrower's own throw)
//! or the server's snapshots gave it, and rolled by the distance it covers.
//! Grenades are keyed by thrower and shot number, so the thrower's own throw
//! hands over to the server's grenade without the model popping.
//!
//! A blast instances `scenes/equipment/frag_blast.tscn`, whose script plays
//! the bang and asks the pooled combat effects for the explosion
//! (`CombatEffects::explosion`); replacing that scene changes every
//! grenade's blast.
//!
//! Smoke clouds are keyed like grenades. Online, snapshots list every cloud
//! still hanging (`protocol::SmokeView`): a cloud the client has not drawn
//! (it joined after the pop) starts part-way through its life, and a drawn
//! cloud the server no longer lists (a new round) goes.

//!
//! A bounce is heard where it happens: a grenade whose flight turns back on
//! itself between two positions hit something ([`bounce_speed`]). Judged from
//! the path, it covers your own throws and everyone else's alike, and the
//! server sends nothing for it.

use godot::classes::{AudioStreamRandomizer, Node3D, PackedScene, ResourceLoader};
use godot::prelude::*;
use shooter_sim::Vec3;
use shooter_sim::equipment::{self, Kind};

use crate::audio::{self, Voices3D};
use crate::convert::to_sim;

/// How a grenade's bounces carry: full level within this many metres, and
/// gone by this far. A frag landing near you is a warning; one across the map
/// is not.
const BOUNCE_UNIT: f32 = 4.0;
const BOUNCE_RANGE: f32 = 28.0;
/// The change of speed (m/s) a bounce plays at full level for; slower ones
/// are quieter, down to the least that is heard.
const BOUNCE_LOUD: f32 = 12.0;
const BOUNCE_LEAST: f32 = 1.8;
/// A bounce's level at `BOUNCE_LOUD` (dB).
const BOUNCE_DB: f32 = 0.0;
/// Seconds before the same grenade can sound again: one contact spans two
/// steps of its path.
const BOUNCE_REST: f32 = 0.09;
const BOUNCE_VOICES: usize = 4;

/// How hard a grenade hit something as its velocity went from `before` to
/// `after` (m/s of change), or `None` if it is still in flight. A hit slows it
/// and turns it; gravity bends its path a little at a time, and a late or lost
/// snapshot only makes it look faster or slower along the same line.
fn bounce_speed(before: Vector3, after: Vector3) -> Option<f32> {
    let change = after - before;
    let turned = before.dot(after) < 0.94 * before.length() * after.length();
    (before.length() > 1.5 && change.length() > BOUNCE_LEAST && change.dot(before) < 0.0 && turned)
        .then(|| change.length())
}

/// Each kind's effect when it goes off.
fn blast_scene(kind: Kind) -> &'static str {
    match kind {
        Kind::Frag => "res://scenes/equipment/frag_blast.tscn",
        Kind::Flash => "res://scenes/equipment/flash_pop.tscn",
        Kind::Smoke => "res://scenes/equipment/smoke_cloud.tscn",
        Kind::Rocket => "res://scenes/equipment/rocket_blast.tscn",
    }
}

/// Every drawn grenade is in this group (tests find them by it).
pub const GRENADE_GROUP: &str = "grenades";

/// Who threw a grenade (online player id, or `None` offline) and their shot
/// number for it.
pub type GrenadeKey = (Option<u8>, u32);

struct Shown {
    key: GrenadeKey,
    node: Gd<Node3D>,
    from: Vector3,
    to: Vector3,
    /// Seconds since `to` arrived, and the time between positions.
    age: f32,
    interval: f32,
    /// Its velocity over the last step, and seconds left before it can sound
    /// again.
    velocity: Vector3,
    rest: f32,
    /// Placed in the latest update; unplaced ones are gone.
    seen: bool,
    /// Rolled so far, about the axis it rolls on.
    spin: Basis,
    /// A rocket: it points along its flight instead of rolling.
    rocket: bool,
}

/// A smoke cloud on screen.
struct Cloud {
    key: GrenadeKey,
    node: Gd<Node3D>,
    /// A snapshot has listed it, so leaving a later one out means it is gone.
    listed: bool,
}

/// A smoke cloud the server says is hanging.
pub struct HangingCloud {
    pub key: GrenadeKey,
    /// Where the grenade popped.
    pub at: Vector3,
    /// Seconds since it popped.
    pub age: f32,
}

/// Every grenade model and smoke cloud on screen.
#[derive(Default)]
pub struct GrenadeShow {
    shown: Vec<Shown>,
    clouds: Vec<Cloud>,
    models: Vec<(Kind, Gd<PackedScene>)>,
    blasts: Vec<(Kind, Gd<PackedScene>)>,
    /// The bounces' voices and recordings, made for the first grenade.
    bounces: Option<(Voices3D, Gd<AudioStreamRandomizer>)>,
    /// Bounces played (tests).
    pub bounces_heard: u32,
}

/// A scene from `cache`, loading it into it the first time.
fn cached(
    cache: &mut Vec<(Kind, Gd<PackedScene>)>,
    kind: Kind,
    path: &str,
) -> Option<Gd<PackedScene>> {
    if let Some((_, scene)) = cache.iter().find(|(k, _)| *k == kind) {
        return Some(scene.clone());
    }
    let scene = load_scene(path)?;
    cache.push((kind, scene.clone()));
    Some(scene)
}

fn load_scene(path: &str) -> Option<Gd<PackedScene>> {
    ResourceLoader::singleton()
        .load(path)
        .and_then(|r| r.try_cast::<PackedScene>().ok())
}

impl GrenadeShow {
    /// Starts an update: grenades not placed before [`Self::end`] are removed.
    pub fn begin(&mut self) {
        for shown in &mut self.shown {
            shown.seen = false;
        }
    }

    /// The grenade `key` is at `at` now; positions arrive `interval` seconds
    /// apart. `parent` holds new models.
    pub fn place(
        &mut self,
        parent: &mut Gd<Node>,
        key: GrenadeKey,
        kind: Kind,
        at: Vector3,
        interval: f32,
    ) {
        if let Some(shown) = self.shown.iter_mut().find(|s| s.key == key) {
            let velocity = (at - shown.to) / interval.max(1e-3);
            shown.rest -= interval;
            if !shown.rocket
                && shown.rest <= 0.0
                && let Some(speed) = bounce_speed(shown.velocity, velocity)
                && let Some((voices, stream)) = &mut self.bounces
                && voices.alive()
            {
                let level = 20.0 * (speed / BOUNCE_LOUD).min(1.0).log10();
                voices.play(stream, at, BOUNCE_DB + level);
                shown.rest = BOUNCE_REST;
                self.bounces_heard += 1;
            }
            shown.velocity = velocity;
            shown.from = shown.node.get_global_position();
            shown.to = at;
            shown.age = 0.0;
            shown.interval = interval.max(1e-3);
            shown.seen = true;
            return;
        }
        let Some(node) = cached(&mut self.models, kind, crate::grenade_hold::model(kind))
            .and_then(|scene| scene.instantiate())
            .and_then(|node| node.try_cast::<Node3D>().ok())
        else {
            return;
        };
        let mut node = node;
        node.set_name("Grenade");
        node.add_to_group(GRENADE_GROUP);
        // Thrown: the pin is out and the spoon flew off.
        crate::grenade_hold::set_pinned(&node, false, false);
        parent.add_child(&node);
        node.set_global_position(at);
        if !self.bounces.as_ref().is_some_and(|(v, _)| v.alive())
            && let Ok(mut owner) = parent.clone().try_cast::<Node3D>()
        {
            self.bounces =
                audio::variations("res://assets/audio/equipment/bounce", 1.05).map(|stream| {
                    let voices = Voices3D::new(&mut owner, "Bounce", "Effects", BOUNCE_VOICES)
                        .falling_off(BOUNCE_UNIT, BOUNCE_RANGE);
                    (voices, stream)
                });
        }
        self.shown.push(Shown {
            key,
            node,
            from: at,
            to: at,
            age: 0.0,
            interval: interval.max(1e-3),
            velocity: Vector3::ZERO,
            rest: 0.0,
            seen: true,
            spin: Basis::IDENTITY,
            rocket: kind == Kind::Rocket,
        });
    }

    /// Ends an update, removing grenades that were not placed.
    pub fn end(&mut self) {
        self.shown.retain_mut(|shown| {
            if !shown.seen {
                shown.node.queue_free();
            }
            shown.seen
        });
    }

    /// Takes one grenade off the screen now (it went off).
    pub fn remove(&mut self, key: GrenadeKey) {
        if let Some(index) = self.shown.iter().position(|s| s.key == key) {
            let mut shown = self.shown.remove(index);
            shown.node.queue_free();
        }
    }

    /// Moves every model along its path for this frame and rolls it by the
    /// distance covered.
    pub fn draw(&mut self, dt: f32) {
        for shown in &mut self.shown {
            shown.age += dt;
            let t = (shown.age / shown.interval).clamp(0.0, 1.0);
            let before = shown.node.get_global_position();
            let at = shown.from.lerp(shown.to, t);
            let moved = at - before;
            let ground = Vector3::new(moved.x, 0.0, moved.z);
            let distance = moved.length();
            if shown.rocket {
                // Nose first along the flight (the model's -Z).
                let heading = shown.to - shown.from;
                if heading.length() > 1e-4 {
                    let up = if heading.normalized().dot(Vector3::UP).abs() > 0.99 {
                        Vector3::BACK
                    } else {
                        Vector3::UP
                    };
                    let back = -heading.normalized();
                    let right = up.cross(back).normalized();
                    shown.spin = Basis::from_cols(right, back.cross(right), back);
                }
            } else if distance > 1e-4 {
                // Roll about the horizontal axis across the motion; a lob
                // tumbles about the same axis.
                let axis = if ground.length() > 1e-4 {
                    Vector3::UP.cross(ground).normalized()
                } else {
                    Vector3::RIGHT
                };
                let angle = distance / equipment::RADIUS * 0.5;
                shown.spin = Basis::from_axis_angle(axis, angle) * shown.spin;
                shown.spin = shown.spin.orthonormalized();
            }
            shown
                .node
                .set_global_transform(Transform3D::new(shown.spin, at));
        }
    }

    /// Plays the blast of grenade `key` (`kind`) at `at`, under `parent`. A
    /// smoke cloud a snapshot already started is not started twice.
    pub fn blast(&mut self, parent: &mut Gd<Node>, key: GrenadeKey, kind: Kind, at: Vector3) {
        if kind == Kind::Smoke {
            self.clouds.retain(|cloud| cloud.node.is_instance_valid());
            if self.clouds.iter().any(|cloud| cloud.key == key) {
                return;
            }
        }
        let Some(node) = self.start_blast(parent, kind, at, 0.0) else {
            return;
        };
        if kind == Kind::Smoke {
            self.clouds.push(Cloud {
                key,
                node,
                listed: false,
            });
        }
    }

    /// Online: the smoke clouds the server says are hanging. Starts any not
    /// drawn yet part-way through, and clears drawn ones it stopped listing.
    pub fn sync_clouds(&mut self, parent: &mut Gd<Node>, hanging: &[HangingCloud]) {
        self.clouds.retain(|cloud| cloud.node.is_instance_valid());
        for smoke in hanging {
            if let Some(cloud) = self.clouds.iter_mut().find(|c| c.key == smoke.key) {
                cloud.listed = true;
                cloud.node.call("set_age", &[smoke.age.to_variant()]);
                continue;
            }
            if smoke.age >= equipment::SMOKE_SECONDS {
                continue;
            }
            if let Some(node) = self.start_blast(parent, Kind::Smoke, smoke.at, smoke.age) {
                self.clouds.push(Cloud {
                    key: smoke.key,
                    node,
                    listed: true,
                });
            }
        }
        self.clouds.retain_mut(|cloud| {
            let keep = !cloud.listed || hanging.iter().any(|s| s.key == cloud.key);
            if !keep {
                if cloud.node.has_method("dissipate") {
                    cloud.node.call("dissipate", &[]);
                } else {
                    cloud.node.queue_free();
                }
            }
            keep
        });
    }

    /// Whether smoke hides `to` from `from`, by the rule the clouds are drawn
    /// and bots see by.
    pub fn smoke_between(&self, from: Vector3, to: Vector3) -> bool {
        let (from, to) = (to_sim(from), to_sim(to));
        let depth: f32 = self
            .clouds
            .iter()
            .filter(|cloud| cloud.node.is_instance_valid())
            .map(|cloud| {
                let mut node = cloud.node.clone();
                let age: f32 = node.call("age", &[]).try_to().unwrap_or(f32::MAX);
                let center = to_sim(node.get_global_position()) + Vec3::Y * equipment::SMOKE_HEIGHT;
                equipment::smoke_depth(center, age, from, to)
            })
            .sum();
        depth >= equipment::SMOKE_OPAQUE
    }

    /// Instances `kind`'s blast at `at`, `age` seconds into it (only smoke
    /// clouds take an age).
    fn start_blast(
        &mut self,
        parent: &mut Gd<Node>,
        kind: Kind,
        at: Vector3,
        age: f32,
    ) -> Option<Gd<Node3D>> {
        let mut node = cached(&mut self.blasts, kind, blast_scene(kind))?
            .instantiate()?
            .try_cast::<Node3D>()
            .ok()?;
        if age > 0.0 {
            node.set("start_age", &age.to_variant());
        }
        // Placed before it enters the tree: blast scenes start their effect
        // where they are in `_ready`.
        let local = match parent.clone().try_cast::<Node3D>() {
            Ok(parent) if parent.is_inside_tree() => {
                parent.get_global_transform().affine_inverse() * at
            }
            _ => at,
        };
        node.set_position(local);
        parent.add_child(&node);
        Some(node)
    }

    /// Where every drawn grenade is now.
    pub fn positions(&self) -> impl Iterator<Item = Vector3> + '_ {
        self.shown
            .iter()
            .map(|shown| shown.node.get_global_position())
    }

    pub fn is_empty(&self) -> bool {
        self.shown.is_empty()
    }

    /// Removes every model, and forgets the clouds (they stay in the world
    /// and fade by themselves).
    pub fn clear(&mut self) {
        for mut shown in self.shown.drain(..) {
            shown.node.queue_free();
        }
        self.clouds.clear();
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_floor_or_a_wall_is_a_bounce() {
        // Down onto the floor and back up slower; into a wall and back.
        let hit = bounce_speed(Vector3::new(8.0, -7.0, 0.0), Vector3::new(5.0, 3.0, 0.0));
        assert!(hit.is_some_and(|s| s > 9.0));
        assert!(bounce_speed(Vector3::new(9.0, 1.0, 0.0), Vector3::new(-3.0, 0.5, 0.0)).is_some());
    }

    #[test]
    fn flight_is_not() {
        // Gravity over a twentieth of a second, going up and coming down.
        assert!(bounce_speed(Vector3::new(9.0, 2.0, 0.0), Vector3::new(9.0, 1.2, 0.0)).is_none());
        assert!(bounce_speed(Vector3::new(9.0, -6.0, 0.0), Vector3::new(9.0, -6.8, 0.0)).is_none());
        // A lost snapshot doubles the speed for a step, then it halves.
        let v = Vector3::new(9.0, -4.0, 0.0);
        assert!(bounce_speed(v, v * 2.0).is_none() && bounce_speed(v * 2.0, v).is_none());
    }

    #[test]
    fn a_grenade_rolling_to_a_stop_is_quiet() {
        assert!(bounce_speed(Vector3::new(1.4, 0.0, 0.0), Vector3::new(0.6, 0.0, 0.0)).is_none());
    }
}
