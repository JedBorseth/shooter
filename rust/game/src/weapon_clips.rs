//! Keyframed first-person clips for reloads, draws, holsters, and inspects.
//!
//! No CC0 first-person animation exists for these weapons, so every clip is
//! authored here as keys in seconds. Reload clips are built per weapon class
//! from the weapon's own timings, so the beats line up with the rules: the
//! fresh magazine seats exactly at the simulation's `mag_in` (when its rounds
//! count), and the empty reload's bolt release or charge lands before the
//! weapon can fire. Each beat names a foley event (`WeaponView::foley_event`)
//! and gives the weapon a small jolt.
//!
//! Poses are in the weapon view's space: the origin on the sight line at the
//! rear sight, +X right, +Y up, -Z down the barrel. Rotations are degrees
//! (pitch up, yaw left, roll counter-clockwise as the player sees it).

use godot::prelude::Vector3;
use shooter_sim::weapon::{LoadStage, Reload, Slot, WeaponDef};

pub fn smoothstep(t: f32) -> f32 {
    let t = t.clamp(0.0, 1.0);
    t * t * (3.0 - 2.0 * t)
}

/// Piecewise keyframes `(time, value)`, eased between keys.
pub fn keyed(keys: &[(f32, f32)], t: f32) -> f32 {
    let Some(first) = keys.first() else {
        return 0.0;
    };
    if t <= first.0 {
        return first.1;
    }
    for pair in keys.windows(2) {
        let ((t0, v0), (t1, v1)) = (pair[0], pair[1]);
        if t <= t1 {
            let u = smoothstep((t - t0) / (t1 - t0).max(1e-4));
            return v0 + (v1 - v0) * u;
        }
    }
    keys.last().map_or(0.0, |k| k.1)
}

/// A whole-weapon pose: rotation (degrees) and offset (metres).
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Pose {
    pub rot: Vector3,
    pub pos: Vector3,
}

impl Pose {
    pub const ZERO: Pose = Pose {
        rot: Vector3::ZERO,
        pos: Vector3::ZERO,
    };

    pub const fn new(pitch: f32, yaw: f32, roll: f32, x: f32, y: f32, z: f32) -> Pose {
        Pose {
            rot: Vector3::new(pitch, yaw, roll),
            pos: Vector3::new(x, y, z),
        }
    }

    pub fn scaled(self, k: f32) -> Pose {
        Pose {
            rot: self.rot * k,
            pos: self.pos * k,
        }
    }

    fn lerp(self, other: Pose, u: f32) -> Pose {
        Pose {
            rot: self.rot.lerp(other.rot, u),
            pos: self.pos.lerp(other.pos, u),
        }
    }
}

/// Pose keys `(time, pose)`, eased between keys.
fn posed(keys: &[(f32, Pose)], t: f32) -> Pose {
    let Some(first) = keys.first() else {
        return Pose::ZERO;
    };
    if t <= first.0 {
        return first.1;
    }
    for pair in keys.windows(2) {
        let ((t0, p0), (t1, p1)) = (pair[0], pair[1]);
        if t <= t1 {
            return p0.lerp(p1, smoothstep((t - t0) / (t1 - t0).max(1e-4)));
        }
    }
    keys.last().map_or(Pose::ZERO, |k| k.1)
}

/// How a weapon's clips are staged.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ClipKind {
    /// A box magazine under the receiver. `charge`: the empty reload ends by
    /// pulling the charging handle; otherwise by slapping the bolt release.
    /// `feed`: how this rifle's own magazine and action work.
    Rifle {
        charge: bool,
        heavy: bool,
        feed: Feed,
    },
    /// A magazine in or before the grip; the empty reload ends by dropping
    /// the slide, or, `knob`, on a slideless pistol (the BP-9's Tec-9
    /// pattern), by pulling the cocking knob on its left side.
    Pistol { knob: bool },
    /// A bolt action fed from a magazine; the empty reload ends by working
    /// the bolt.
    BoltAction,
    /// Shells loaded one at a time through the loading port.
    Shotgun,
    /// A rocket launcher: the next rocket comes up from the pouch and slides
    /// into the muzzle, its warhead left standing out.
    Launcher,
}

/// How a rifle's magazine goes in, and what else its reload does: each
/// gun's real mechanism, as Call of Duty animates every weapon's own.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Feed {
    /// The magazine rocks out and in on its front lip (the AK, M14, and
    /// Saiga patterns); otherwise it goes straight up the well (an AR).
    pub rock: bool,
    /// The magazine is in the pistol grip (the CQ-10's MAC pattern): it goes
    /// straight up the grip, and the gun is held close, as a pistol is.
    pub grip: bool,
    /// The bolt locks open on the last round until the release is slapped
    /// (an AR) or the handle is pulled (the DM-7's M14 operating rod).
    pub lock: bool,
    /// A reload with rounds left knocks the old magazine out with the fresh
    /// one's front edge, the AK speed reload (the KR-12).
    pub knock: bool,
    /// A fat box magazine (the SG-12's) is hooked in and slapped home from
    /// below with the palm.
    pub slap: bool,
}

impl ClipKind {
    /// A plain pistol, its slide dropped on an empty reload.
    pub const PISTOL: ClipKind = ClipKind::Pistol { knob: false };

    /// A rifle with an AR's (`charge` false) or an AK's (`charge`) magazine
    /// and action.
    pub const fn rifle(charge: bool, heavy: bool) -> ClipKind {
        ClipKind::Rifle {
            charge,
            heavy,
            feed: Feed {
                rock: charge,
                grip: false,
                lock: !charge,
                knock: false,
                slap: false,
            },
        }
    }

    pub fn of(def: &WeaponDef) -> ClipKind {
        let key = def.model_key();
        match def.reload {
            Reload::PerRound { .. } => ClipKind::Shotgun,
            _ if def.rocket => ClipKind::Launcher,
            _ if def.cycle_time > 0.0 => ClipKind::BoltAction,
            _ if def.slot == Slot::Secondary => ClipKind::Pistol { knob: key == "bp9" },
            _ => {
                // AR-pattern rifles lock open on empty and close with the
                // bolt release; the rest are charged.
                let ClipKind::Rifle {
                    charge,
                    heavy,
                    feed,
                } = ClipKind::rifle(key != "m4", def.magazine > 50)
                else {
                    unreachable!("a rifle")
                };
                ClipKind::Rifle {
                    charge,
                    heavy,
                    feed: Feed {
                        rock: feed.rock && key != "cq10",
                        grip: key == "cq10",
                        lock: feed.lock || key == "dm7",
                        knock: key == "kr12",
                        slap: key == "sg12",
                    },
                }
            }
        }
    }

    /// A pistol, slide or knob.
    pub fn is_pistol(self) -> bool {
        matches!(self, ClipKind::Pistol { .. })
    }
}

/// One moment in a clip: a foley event and a jolt to the weapon (metres and
/// degrees, added to the kick springs as peaks).
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Beat {
    pub at: f32,
    pub name: &'static str,
    pub jolt_pos: Vector3,
    pub jolt_rot: Vector3,
}

impl Beat {
    const fn quiet(at: f32, name: &'static str) -> Beat {
        Beat {
            at,
            name,
            jolt_pos: Vector3::ZERO,
            jolt_rot: Vector3::ZERO,
        }
    }
}

/// Points the hands reach for, in the view's space, measured from the
/// weapon at rest.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Anchors {
    /// Where the support hand holds the weapon.
    pub hand_rest: Vector3,
    /// The magazine's base (where the hand grips it) at rest.
    pub mag_base: Vector3,
    /// The bolt release on the left of the receiver.
    pub release: Vector3,
    /// The charging handle.
    pub charge: Vector3,
    /// The shotgun's loading port.
    pub port: Vector3,
    /// Where fresh magazines and shells come from: low and out of view.
    pub pouch: Vector3,
}

impl Anchors {
    /// Anchors for a weapon whose support hand rests at `hand_rest` and whose
    /// magazine (if any) sits at `mag_rest`. `charge` overrides the charging
    /// handle's guessed place (a `ChargingHandle` marker on the model).
    pub fn new(
        kind: ClipKind,
        hand_rest: Vector3,
        mag_rest: Option<Vector3>,
        charge: Option<Vector3>,
    ) -> Anchors {
        // Without a magazine part, the magazine's base is under the grip area
        // (a pistol's grip, a rifle's well).
        let mag_rest = mag_rest.unwrap_or(match kind {
            ClipKind::Pistol { .. } => Vector3::new(0.0, -0.1, 0.06),
            _ => Vector3::new(0.0, -0.08, -0.06),
        });
        let mag_base = mag_rest + Vector3::new(0.0, -MAG_BASE_DROP, 0.0);
        let default_charge = match kind {
            // Behind the rear sight, on top.
            ClipKind::Rifle { charge: false, .. } => Vector3::new(0.0, -0.015, 0.07),
            // A side handle on the right of the receiver.
            _ => Vector3::new(0.035, -0.035, -0.04),
        };
        Anchors {
            hand_rest,
            mag_base,
            release: Vector3::new(-0.035, -0.035, mag_rest.z + 0.03),
            charge: charge.unwrap_or(default_charge),
            port: hand_rest + Vector3::new(0.0, -0.015, 0.13),
            pouch: mag_base + Vector3::new(-0.09, -0.3, 0.14),
        }
    }
}

impl Anchors {
    /// The magazine well: where the magazine meets the weapon.
    pub fn well(&self) -> Vector3 {
        self.mag_base + Vector3::new(0.0, MAG_BASE_DROP, 0.0)
    }
}

/// How far an AK-pattern magazine rocks about its front lip, and a drum.
const MAG_ROCK: f32 = 16.0;
const DRUM_ROCK: f32 = 10.0;
/// How much harder a drum's beats jolt the weapon than a box magazine's.
const DRUM_HEFT: f32 = 1.6;
/// How much harder a box magazine slapped home from below jolts the weapon,
/// and how far below its seat the palm starts the slap (metres).
const SLAP_HEFT: f32 = 1.4;
const SLAP_DROP: f32 = 0.07;
/// How much of its way in a slapped box hangs before the strike, and how
/// long the strike takes (seconds).
const SLAP_HANG: f32 = 0.3;
const SLAP_STRIKE: f32 = 0.06;
/// Seconds from lining a slapped box up under the well to its seat.
const SLAP_ENTRY: f32 = 0.45;
/// The AK speed reload: where the fresh magazine sits against the release
/// paddle behind the old one (an offset from the magazine's rest), and its
/// shove forward that knocks the old one out (metres, view space).
const KNOCK_PADDLE: Vector3 = Vector3::new(0.0, -0.09, 0.03);
const KNOCK_SHOVE: Vector3 = Vector3::new(0.0, 0.02, -0.04);
/// Seconds before the seat that the old magazine is knocked out.
const KNOCK_LEAD: f32 = 0.5;

/// How much further from the eye an AK-pattern rifle is held for its
/// magazine change than an AR (metres, view space).
const AK_CHANGE_OUT: Vector3 = Vector3::new(-0.01, 0.0, -0.12);

/// How much of the magazine-change tilt a rifle gives up for the bolt
/// release, and how far it moves away from the eye (metres, view space).
const RELEASE_EASE: f32 = 0.45;
const RELEASE_AWAY: Vector3 = Vector3::new(0.01, -0.01, -0.035);

/// How far the magazine's base (where the hand grips it) sits below the well.
const MAG_BASE_DROP: f32 = 0.04;

/// How far a charging handle is drawn back to charge the weapon, in metres.
pub const HANDLE_PULL: f32 = 0.06;
/// How long a released charging handle or bolt takes to slam home, in
/// seconds.
const SLAM: f32 = 0.035;

/// What a clip does to the weapon at one moment.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct ClipPose {
    pub weapon: Pose,
    /// The magazine in the weapon (or falling away), as an offset from its
    /// rest position; `None` hides it.
    pub old_mag: Option<Vector3>,
    /// The fresh magazine on its way in, as an offset from the magazine's rest
    /// position; `None` hides it.
    pub fresh_mag: Option<Vector3>,
    /// Where the support hand is, or `None` for its rest grip.
    pub hand: Option<Vector3>,
    /// A bolt being worked: (lift 0..1, draw back 0..1).
    pub bolt: Option<(f32, f32)>,
    /// 0..1: how far the firing hand has gone to the bolt handle.
    pub bolt_hand: f32,
    /// A pistol slide held back (1) or let go (0).
    pub slide: Option<f32>,
    /// A pump drawn back, 0..1.
    pub pump: Option<f32>,
    /// The point on the weapon (view space) the clip turns it about, such as
    /// the magazine well, so the work stays where the eye can see it
    /// whatever the weapon's hip pivot; `None` turns about the pivot.
    pub focus: Option<Vector3>,
    /// A shotgun shell in the support hand on its way to the loading port
    /// (view space); `None` hides it.
    pub shell: Option<Vector3>,
    /// The charging handle drawn back, in metres (0 home).
    pub handle: f32,
    /// The bolt carrier held back by the clip, 0..1 of its travel: an AR's
    /// bolt locked open until the release. `None` leaves it to the shots.
    pub carrier: Option<f32>,
    /// 0..1: the magazine release pressed.
    pub mag_release: f32,
    /// Radians the old and the fresh magazine are rocked about their front
    /// lip, base forward: an AK-pattern magazine rocks out, and hooks its
    /// front lip in the well and rocks back to lock.
    pub old_mag_rock: f32,
    pub fresh_mag_rock: f32,
}

impl ClipPose {
    /// No clip: everything at rest, the magazine in the weapon.
    pub fn rest() -> ClipPose {
        ClipPose {
            old_mag: Some(Vector3::ZERO),
            ..ClipPose::default()
        }
    }
}

/// Direction a magazine leaves the well: down and a little forward.
pub fn mag_dir() -> Vector3 {
    Vector3::new(0.0, -1.0, -0.25).normalized()
}

/// Where the support hand is: one of the anchors, or a magazine it holds.
#[derive(Clone, Copy, Debug, PartialEq)]
enum Hand {
    Rest,
    OldMag,
    /// Where the hand lets the old magazine go.
    LetGo,
    /// Slid back along the handguard (a re-grip).
    Regrip,
    FreshMag,
    Pouch,
    Release,
    /// On the charging handle, pulled back by this far (metres).
    Charge(f32),
    /// Palm under the hanging magazine's base, ready to slap it home.
    Slap,
    Port(f32),
}

/// A magazine reload, built from one weapon's timings.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct MagazineReload {
    pub kind: ClipKind,
    pub empty: bool,
    /// Seconds: the whole reload, and when the fresh magazine seats.
    pub total: f32,
    pub mag_in: f32,
    /// When the weapon is back on the shoulder and may fire
    /// (`WeaponDef::reload_ready_at`).
    pub ready: f32,
}

/// The moments of a magazine reload, in seconds.
#[derive(Clone, Copy, Debug)]
struct Times {
    tilt: f32,
    out: f32,
    free: f32,
    grab: f32,
    entry: f32,
    seat: f32,
    /// The finishing action on an empty reload (bolt release, charge, slide
    /// drop, or the start of the bolt cycle), and its end.
    finish: f32,
    finish_end: f32,
    /// The weapon back on the shoulder.
    done: f32,
}

impl MagazineReload {
    pub fn new(def: &WeaponDef, empty: bool) -> Option<MagazineReload> {
        let total = def.reload.magazine_time(empty)?;
        let mag_in = def.reload.mag_in()?;
        let ready = def.reload_ready_at(empty)?;
        Some(MagazineReload {
            kind: ClipKind::of(def),
            empty,
            total,
            mag_in,
            ready,
        })
    }

    fn times(&self) -> Times {
        // Hand travel takes real time whatever the weapon: a heavy box
        // magazine is slower to fetch and spends longer lining up.
        let seat = self.mag_in;
        let heavy = matches!(self.kind, ClipKind::Rifle { heavy: true, .. });
        let knock = matches!(self.kind, ClipKind::Rifle { feed, .. } if feed.knock) && !self.empty;
        let out = (seat * 0.3).clamp(0.18, 0.42);
        let tilt = (out * 0.75).min(0.3);
        // The speed reload fetches the fresh magazine first and knocks the
        // old one out with it just before it rocks in.
        let out = if knock {
            (seat - KNOCK_LEAD).max(out)
        } else {
            out
        };
        let free = out + 0.12;
        let grab = if knock {
            (out - 0.45).max(0.12)
        } else {
            (free + if heavy { 0.5 } else { 0.35 }).min(seat - 0.35)
        };
        let slap = matches!(self.kind, ClipKind::Rifle { feed, .. } if feed.slap);
        // A box slapped home is hooked in, hangs while the palm drops under
        // it, and is struck up into the seat.
        let entry = seat
            - if heavy {
                0.3
            } else if slap {
                SLAP_ENTRY
            } else {
                0.18
            };
        let (finish, finish_end) = match (self.empty, self.kind) {
            (true, ClipKind::BoltAction) => (seat + 0.3, self.total - 0.25),
            (true, ClipKind::Rifle { charge: true, .. } | ClipKind::Pistol { knob: true }) => {
                let on = seat + 0.3;
                (on, on + 0.16)
            }
            (true, _) => {
                // The hand comes off the seated magazine to the release.
                let at = seat + 0.32;
                (at, at + 0.06)
            }
            (false, _) => (seat + 0.1, seat + 0.1),
        };
        Times {
            tilt,
            out,
            free,
            grab,
            entry,
            seat,
            finish,
            finish_end,
            done: self.total,
        }
    }

    /// The beats, in order, with their foley events.
    pub fn beats(&self) -> Vec<Beat> {
        let t = self.times();
        if self.kind == ClipKind::Launcher {
            // The rocket out of the pouch, and home in the tube with a knock
            // as its catch takes it.
            return vec![
                Beat::quiet(t.grab, "pickup"),
                Beat {
                    at: t.seat,
                    name: "mag_in",
                    jolt_pos: Vector3::new(0.0, 0.0, 0.008),
                    jolt_rot: Vector3::new(-1.8, 0.0, -0.8),
                },
            ];
        }
        // A drum is heavy: it seats with a heave the whole weapon feels. A
        // fat box slapped home from below knocks the weapon up.
        let heft = match self.kind {
            ClipKind::Rifle { heavy: true, .. } => DRUM_HEFT,
            ClipKind::Rifle { feed, .. } if feed.slap => SLAP_HEFT,
            _ => 1.0,
        };
        let mut beats = vec![
            Beat {
                at: t.out,
                name: "mag_out",
                jolt_pos: Vector3::new(0.0, -0.004, 0.0) * heft,
                jolt_rot: Vector3::new(-0.8, 0.0, 2.5),
            },
            Beat {
                at: t.seat,
                name: "mag_in",
                jolt_pos: Vector3::new(0.0, 0.007, 0.0) * heft,
                jolt_rot: Vector3::new(-2.2, 0.0, -1.0) * heft,
            },
        ];
        if self.empty {
            match self.kind {
                ClipKind::Rifle { charge: true, .. } | ClipKind::Pistol { knob: true } => beats
                    .push(Beat {
                        at: t.finish_end,
                        name: "charge",
                        jolt_pos: Vector3::new(0.0, 0.0, 0.006),
                        jolt_rot: Vector3::new(1.2, -0.8, 1.5),
                    }),
                ClipKind::BoltAction => {
                    let span = t.finish_end - t.finish;
                    for (p, name) in [
                        (0.24, "bolt_up"),
                        (0.42, "bolt_back"),
                        (0.66, "bolt_forward"),
                        (0.84, "bolt_down"),
                    ] {
                        beats.push(Beat::quiet(t.finish + span * p, name));
                    }
                    if let Some(last) = beats.last_mut() {
                        last.jolt_rot = Vector3::new(-0.8, 0.0, -1.2);
                    }
                }
                _ => beats.push(Beat {
                    at: t.finish,
                    name: "bolt_release",
                    jolt_pos: Vector3::new(0.0, 0.0, 0.005),
                    jolt_rot: Vector3::new(1.0, 0.0, -1.5),
                }),
            }
        }
        beats
    }

    /// The tilted pose held while the magazine is changed, and the pose for
    /// the finishing action.
    fn poses(&self) -> (Pose, Pose, Pose) {
        match self.kind {
            // Turned about the magazine well (`ClipPose::focus`): lifted
            // into the lower middle of the frame, muzzle up and right, and
            // canted clockwise, so the well faces the eye while the support
            // hand works.
            // A machine pistol with its magazine in the grip: held out from
            // the eye and canted clockwise, so the grip's heel turns toward
            // the support hand, as Black Ops Cold War's MAC-10 is reloaded;
            // then rolled back level for the knob on top.
            ClipKind::Rifle { feed, .. } if feed.grip => (
                Pose::new(6.0, -8.0, -36.0, -0.07, 0.11, -0.08),
                Pose::new(8.0, -10.0, -42.0, -0.075, 0.12, -0.08),
                Pose::new(2.0, 6.0, 12.0, -0.03, 0.05, -0.04),
            ),
            ClipKind::Rifle { heavy, charge, .. } => {
                let k = if heavy { 1.1 } else { 1.0 };
                // An AK-pattern rifle's deep receiver and long magazine fill
                // the frame from an AR's distance, with the well below its
                // corner: held further out, the receiver shrinks toward the
                // centre and the magazine work rises into view.
                let out = if charge { AK_CHANGE_OUT } else { Vector3::ZERO };
                let held = Pose::new(8.0, -10.0, -34.0, -0.05, 0.12, 0.03).scaled(k);
                let watch = Pose::new(10.0, -13.0, -40.0, -0.055, 0.135, 0.025).scaled(k);
                let action = Pose::new(5.0, 8.0, 14.0, -0.02, 0.06, 0.02).scaled(k);
                (
                    Pose {
                        pos: held.pos + out,
                        ..held
                    },
                    Pose {
                        pos: watch.pos + out,
                        ..watch
                    },
                    // Still held out for the charge: back at an AR's
                    // distance, the support hand reaching over the receiver
                    // to the right-side handle passed 0.17 m from the eye.
                    Pose {
                        pos: action.pos + out,
                        ..action
                    },
                )
            }
            // A slideless pistol with its magazine ahead of the grip (the
            // Tec-9 pattern) is turned and canted like a rifle, so the well
            // and the knob on its left side face the eye.
            ClipKind::Pistol { knob: true } => (
                Pose::new(8.0, 15.0, -28.0, -0.06, 0.09, 0.0),
                Pose::new(10.0, 13.0, -34.0, -0.065, 0.1, 0.0),
                Pose::new(6.0, 30.0, -20.0, -0.05, 0.05, 0.0),
            ),
            ClipKind::Pistol { .. } => (
                Pose::new(16.0, 0.0, 16.0, -0.04, 0.06, 0.04),
                Pose::new(12.0, -4.0, 22.0, -0.045, 0.065, 0.04),
                Pose::new(6.0, 6.0, -6.0, -0.02, 0.05, 0.035),
            ),
            // A bolt action's magazine change rolls it clockwise like a
            // rifle's, the magazine toward the eye, and turns the muzzle
            // right and away: rolled the other way, its scope's eyepiece
            // swung into the eye and hid the magazine.
            ClipKind::BoltAction => (
                Pose::new(8.0, -12.0, -30.0, -0.04, 0.1, -0.02),
                Pose::new(10.0, -14.0, -34.0, -0.045, 0.11, -0.025),
                Pose::new(4.0, 6.0, 12.0, -0.02, 0.045, 0.025),
            ),
            ClipKind::Shotgun => (
                Pose::new(6.0, -4.0, 20.0, -0.045, 0.05, 0.025),
                Pose::new(8.0, -6.0, 24.0, -0.05, 0.055, 0.025),
                Pose::new(4.0, 6.0, 12.0, -0.02, 0.045, 0.025),
            ),
            // Off the shoulder, the muzzle tipped up and in toward the
            // middle of the frame and the tube drawn back, so the muzzle
            // comes within the support arm's reach and the hand feeds the
            // rocket in where the eye sees it (the tube is turned about the
            // loaded rocket, near its muzzle).
            ClipKind::Launcher => (
                Pose::new(28.0, 18.0, -10.0, -0.12, 0.02, 0.36),
                Pose::new(30.0, 20.0, -12.0, -0.125, 0.03, 0.37),
                Pose::new(28.0, 18.0, -10.0, -0.12, 0.02, 0.36),
            ),
        }
    }

    /// A launcher's reload: the tube comes off the shoulder muzzle up, the
    /// support hand brings the next rocket up from the pouch to the muzzle,
    /// lines it up, and slides it in until its catch takes it (when the
    /// round counts), then the tube goes back on the shoulder. The loaded
    /// rocket stays hidden while the tube is empty (`ViewFrame::empty`).
    fn launcher_pose(&self, t: f32, anchors: &Anchors) -> ClipPose {
        let Times {
            tilt,
            grab,
            entry,
            seat,
            done,
            ..
        } = self.times();
        let (held, watch, _) = self.poses();
        let back = self.ready.clamp(seat + 0.2, done);
        let keys = [
            (0.0, Pose::ZERO),
            (tilt.max(0.25), held),
            (entry, watch),
            (seat + 0.08, watch),
            (back, Pose::ZERO.lerp(watch, 0.1)),
            (done, Pose::ZERO),
        ];
        let weapon = posed(&keys, t);
        // Into the muzzle along the bore (view -Z), from out in front of it.
        let along = Vector3::new(0.0, 0.0, -1.0);
        let hover = along * 0.3 + Vector3::new(0.0, 0.02, 0.0);
        let pouch = anchors.hand_rest + Vector3::new(-0.1, -0.32, 0.3) - anchors.mag_base;
        let fresh_mag = if t >= grab && t < seat {
            let rise_end = (grab + 0.4).min(entry);
            Some(if t < rise_end {
                pouch.lerp(hover, smoothstep((t - grab) / (rise_end - grab).max(1e-3)))
            } else if t < entry {
                let w = (t - rise_end) * 8.0;
                hover + Vector3::new(0.004 * w.sin(), 0.003 * (w * 1.3).cos(), 0.0)
            } else {
                let push = ((t - entry) / (seat - entry).max(1e-3)).clamp(0.0, 1.0);
                hover * (1.0 - push * push)
            })
        } else {
            None
        };
        let hand_keys = [
            (0.0, Hand::Rest),
            ((grab - 0.25).max(0.05), Hand::Pouch),
            (grab, Hand::Pouch),
            (grab + 0.01, Hand::FreshMag),
            (seat + 0.05, Hand::FreshMag),
            ((seat + 0.35).min(done - 0.02), Hand::Rest),
        ];
        let place = |hand: Hand| -> Vector3 {
            match hand {
                Hand::Pouch => anchors.mag_base + pouch,
                Hand::FreshMag => anchors.mag_base + fresh_mag.unwrap_or(Vector3::ZERO),
                _ => anchors.hand_rest,
            }
        };
        ClipPose {
            weapon,
            old_mag: Some(Vector3::ZERO),
            fresh_mag,
            hand: hand_position(&hand_keys, t, place),
            focus: Some(anchors.well()),
            ..ClipPose::default()
        }
    }

    pub fn pose(&self, t: f32, anchors: &Anchors) -> ClipPose {
        if self.kind == ClipKind::Launcher {
            return self.launcher_pose(t, anchors);
        }
        let times = self.times();
        let Times {
            tilt,
            out,
            free,
            grab,
            entry,
            seat,
            finish,
            finish_end,
            done,
        } = times;
        let (held, watch, action) = self.poses();
        let feed = match self.kind {
            ClipKind::Rifle { feed, .. } => feed,
            _ => Feed::default(),
        };
        // The AK speed reload: the fresh magazine comes first, its front edge
        // pushes the release paddle and knocks the old one out forward, then
        // it rocks in.
        let knock = feed.knock && !self.empty;
        // A box slapped home: hooked in on its lip and left hanging part way
        // while the palm drops under it, then struck up into the seat.
        let hooked = entry + (seat - entry) * 0.55;
        let strike = seat - SLAP_STRIKE;

        // The whole weapon.
        let reshoulder = if self.empty {
            finish_end + 0.04
        } else {
            seat + 0.12
        };
        // Back on the shoulder fast (most of the way within about 0.3 s),
        // then a slow settle into the grip until the weapon can fire.
        // It is back exactly when the rules let it fire (`reload_ready_at`).
        let back = self.ready.clamp(reshoulder + 0.05, done);
        let settle = (done - 0.1).max(back + 0.04);
        let overshoot = held.scaled(-0.05);
        // While the magazine is pulled the weapon rolls toward the hand, and it
        // drifts while the fresh one is fetched.
        let pull = Pose {
            rot: held.rot + Vector3::new(1.0, 0.0, -3.5),
            pos: held.pos + Vector3::new(0.0, -0.004, 0.0),
        };
        let drift = Pose {
            rot: held.lerp(watch, 0.5).rot + Vector3::new(0.8, 1.2, 1.5),
            pos: held.lerp(watch, 0.5).pos,
        };
        let mut keys = vec![
            (0.0, Pose::ZERO),
            (tilt, held),
            ((out - 0.03).max(tilt + 0.01), held),
            (out + 0.08, pull),
            // (A speed reload fetches before it knocks the old one out.)
            (grab.max(out + 0.12).min(entry - 0.02), drift),
            (entry, watch),
            (seat, watch),
        ];
        let works_action = matches!(
            self.kind,
            ClipKind::Rifle { charge: true, .. }
                | ClipKind::BoltAction
                | ClipKind::Pistol { knob: true }
        );
        if self.empty && works_action {
            // Turned over to reach the charging handle or the bolt.
            let reach = (finish - 0.02).max(seat + 0.05);
            keys.push((reach, action.lerp(watch, 0.4)));
            keys.push((finish_end, action));
        } else if self.empty && matches!(self.kind, ClipKind::Rifle { .. }) {
            // A bolt release: once the magazine seats, the rifle eases down
            // out of the magazine-change tilt and away from the eye while the
            // hand comes up to slap the catch, so the forearm stays low in the
            // frame instead of passing in front of the eye.
            let slap = Pose {
                rot: watch.rot * (1.0 - RELEASE_EASE),
                pos: watch.pos * (1.0 - RELEASE_EASE) + RELEASE_AWAY,
            };
            keys.push(((seat + 0.1).min(finish - 0.1), watch));
            keys.push((finish, slap));
        } else if self.empty {
            // A slide drop: held while the hand slaps it.
            keys.push((finish, watch));
        }
        let last = keys.last().map_or(watch, |k| k.1);
        keys.push((reshoulder, last));
        if back + 0.08 <= done {
            // Back on the shoulder, then a slow settle into the grip that
            // firing may cut short.
            keys.push((back, last.scaled(0.12)));
            keys.push((settle, overshoot));
        }
        keys.push((done, Pose::ZERO));
        let weapon = posed(&keys, t);

        // The magazine falling away, and the fresh one.
        let dir = mag_dir();
        let old_mag = if t < out - 0.08 {
            Some(Vector3::ZERO)
        } else if t < out {
            Some(dir * 0.012 * smoothstep((t - out + 0.08) / 0.08))
        } else if t < free {
            Some(dir * (0.012 + 0.09 * smoothstep((t - out) / (free - out).max(1e-3))))
        } else if t < free + 0.45 {
            // Let go: it drops out of view.
            let fall = t - free;
            Some(dir * 0.102 + Vector3::new(-0.15 * fall, -4.9 * fall * fall, 0.05 * fall))
        } else if t >= seat {
            Some(Vector3::ZERO)
        } else {
            None
        };
        // An AK-pattern magazine rocks: base forward about its front lip to
        // come out, and in on its front lip, then back to lock. A heavy drum
        // rocks less and seats with a heave.
        let rocks = matches!(self.kind, ClipKind::Rifle { feed, .. } if feed.rock);
        let rock = match self.kind {
            ClipKind::Rifle { heavy: true, .. } => DRUM_ROCK,
            _ => MAG_ROCK,
        }
        .to_radians();
        let old_mag_rock = if rocks {
            rock * keyed(&[(out - 0.14, 0.0), (out, 1.0)], t)
        } else {
            0.0
        };
        let fresh_mag_rock = if rocks && feed.slap {
            rock * keyed(&[(hooked, 1.0), (strike, 0.35), (seat, 0.0)], t)
        } else if rocks {
            let hooked = entry + (seat - entry) * 0.45;
            rock * keyed(&[(hooked, 1.0), (seat, 0.0)], t)
        } else {
            0.0
        };
        let pouch = anchors.pouch - anchors.mag_base;
        let fresh_mag = if t >= grab && t < seat {
            // Up from the pouch in about 0.35 s, lined up under the well
            // (wobbling a little while it is aligned), then pushed home
            // accelerating into the seat.
            let hover = dir * 0.1;
            let rise_end = (grab + 0.35).min(entry);
            Some(if knock && t < out + 0.2 {
                // Up behind the old magazine against the paddle, a shove
                // forward that knocks it out, then under the well.
                let shove = KNOCK_PADDLE + KNOCK_SHOVE;
                if t < out - 0.06 {
                    pouch.lerp(
                        KNOCK_PADDLE,
                        smoothstep((t - grab) / (out - 0.06 - grab).max(1e-3)),
                    )
                } else if t < out {
                    KNOCK_PADDLE.lerp(shove, smoothstep((t - out + 0.06) / 0.06))
                } else {
                    shove.lerp(hover, smoothstep((t - out) / 0.2))
                }
            } else if t < rise_end {
                pouch.lerp(hover, smoothstep((t - grab) / (rise_end - grab).max(1e-3)))
            } else if t < entry {
                let w = (t - rise_end) * 9.0;
                hover + Vector3::new(0.004 * w.sin(), 0.003 * (w * 1.3).cos() - 0.003, 0.0)
            } else if feed.slap {
                // Hooked and left hanging, then struck home.
                let hang = 1.0 - SLAP_HANG;
                if t < hooked {
                    let push = (t - entry) / (hooked - entry).max(1e-3);
                    hover * (1.0 - hang * push * push)
                } else if t < strike {
                    hover * SLAP_HANG
                } else {
                    let u = (t - strike) / SLAP_STRIKE;
                    hover * SLAP_HANG * (1.0 - u * u)
                }
            } else {
                let push = ((t - entry) / (seat - entry).max(1e-3)).clamp(0.0, 1.0);
                hover * (1.0 - push * push)
            })
        } else {
            None
        };

        // The support hand.
        let mut hand_keys = if knock {
            // Straight to the pouch; the fresh magazine does the knocking.
            // It leaves the handguard as the weapon tilts, which would
            // otherwise swing the arm up across the eye.
            vec![
                (0.0, Hand::Rest),
                (grab, Hand::Pouch),
                (grab + 0.01, Hand::FreshMag),
            ]
        } else {
            vec![
                (0.0, Hand::Rest),
                ((out - 0.16).max(0.05), Hand::OldMag),
                (free - 0.02, Hand::OldMag),
                (free, Hand::LetGo),
                (grab, Hand::Pouch),
                (grab + 0.01, Hand::FreshMag),
            ]
        };
        if feed.slap {
            // Off the hanging magazine, down under it, and up into its base.
            hand_keys.push((hooked, Hand::FreshMag));
            hand_keys.push((hooked + 0.08, Hand::Slap));
            hand_keys.push((strike, Hand::Slap));
        }
        hand_keys.push((seat + 0.06, Hand::FreshMag));
        let back_at = if self.empty {
            match self.kind {
                ClipKind::Rifle { charge: true, .. } | ClipKind::Pistol { knob: true } => {
                    hand_keys.push((finish, Hand::Charge(0.0)));
                    hand_keys.push((finish_end, Hand::Charge(HANDLE_PULL)));
                    finish_end + 0.22
                }
                ClipKind::Rifle { charge: false, .. } => {
                    hand_keys.push((finish - 0.02, Hand::Release));
                    hand_keys.push((finish + 0.06, Hand::Release));
                    finish + 0.3
                }
                // The firing hand works the slide or the bolt; the support
                // hand goes back to the weapon.
                _ => (seat + 0.3).min(finish + 0.1),
            }
        } else if feed.slap {
            // The long gun's handguard is far out and up while it is still
            // canted: the hand stays on the box until it is nearly back.
            back.min(done - 0.02)
        } else {
            (seat + 0.3).min(reshoulder + 0.15)
        };
        hand_keys.push((back_at.min(done - 0.02), Hand::Rest));
        let hand = self.hand_at(&hand_keys, t, anchors, old_mag, fresh_mag);

        let working = self.kind == ClipKind::BoltAction && self.empty;
        let p = (t - finish) / (finish_end - finish).max(1e-3);
        let bolt = (working && (0.0..=1.0).contains(&p))
            .then(|| (keyed(&BOLT_LIFT, p), keyed(&BOLT_BACK, p)));
        // The firing hand reaches the handle just before the bolt lifts.
        let bolt_hand = if working {
            keyed(&[(-0.15, 0.0), (0.04, 1.0), (0.88, 1.0), (1.05, 0.0)], p)
        } else {
            0.0
        };
        let slide = (self.kind == ClipKind::PISTOL && self.empty).then(|| {
            if t < finish {
                1.0
            } else {
                (1.0 - (t - finish) / 0.04).max(0.0)
            }
        });
        // An empty reload's charge: the handle drawn back with the hand, then
        // let go to slam home.
        let handle = match self.kind {
            ClipKind::Rifle { charge: true, .. } | ClipKind::Pistol { knob: true }
                if self.empty =>
            {
                keyed(
                    &[
                        (finish, 0.0),
                        (finish_end, HANDLE_PULL),
                        (finish_end + SLAM, 0.0),
                    ],
                    t,
                )
            }
            _ => 0.0,
        };
        // An AR's bolt stays locked open until the release is slapped; an
        // M14's until the operating rod handle is drawn and let go.
        let carrier = match self.kind {
            ClipKind::Rifle { feed, charge, .. } if feed.lock && self.empty => {
                let free = if charge { finish_end } else { finish };
                Some(1.0 - ((t - free) / SLAM).clamp(0.0, 1.0))
            }
            _ => None,
        };
        // The release pressed as the magazine is pulled.
        let mag_release = match self.kind {
            ClipKind::Rifle { .. } | ClipKind::Pistol { .. } => keyed(
                &[
                    (out - 0.14, 0.0),
                    (out - 0.08, 1.0),
                    (out + 0.02, 1.0),
                    (out + 0.08, 0.0),
                ],
                t,
            ),
            _ => 0.0,
        };
        ClipPose {
            weapon,
            old_mag,
            fresh_mag,
            hand,
            bolt,
            bolt_hand,
            slide,
            pump: None,
            focus: Some(anchors.well()),
            shell: None,
            handle,
            carrier,
            mag_release,
            old_mag_rock,
            fresh_mag_rock,
        }
    }

    fn hand_at(
        &self,
        keys: &[(f32, Hand)],
        t: f32,
        anchors: &Anchors,
        old_mag: Option<Vector3>,
        fresh_mag: Option<Vector3>,
    ) -> Option<Vector3> {
        let place = |hand: Hand| -> Vector3 {
            match hand {
                Hand::Rest => anchors.hand_rest,
                Hand::OldMag => anchors.mag_base + old_mag.unwrap_or(mag_dir() * 0.102),
                Hand::LetGo => anchors.mag_base + mag_dir() * 0.102,
                Hand::Regrip => anchors.hand_rest + Vector3::new(0.0, -0.015, 0.035),
                Hand::FreshMag => anchors.mag_base + fresh_mag.unwrap_or(Vector3::ZERO),
                Hand::Slap => {
                    anchors.mag_base
                        + fresh_mag.unwrap_or(Vector3::ZERO)
                        + Vector3::new(0.0, -SLAP_DROP, 0.01)
                }
                Hand::Pouch => anchors.pouch,
                Hand::Release => anchors.release,
                Hand::Charge(pull) => anchors.charge + Vector3::new(0.0, 0.0, pull),
                Hand::Port(push) => anchors.port + Vector3::new(0.0, 0.0, -push),
            }
        };
        hand_position(keys, t, place)
    }
}

/// The hand's position along `keys` at `t`, or `None` at its rest grip.
fn hand_position(keys: &[(f32, Hand)], t: f32, place: impl Fn(Hand) -> Vector3) -> Option<Vector3> {
    let first = keys.first()?;
    if t <= first.0 {
        return (first.1 != Hand::Rest).then(|| place(first.1));
    }
    for pair in keys.windows(2) {
        let ((t0, h0), (t1, h1)) = (pair[0], pair[1]);
        if t <= t1 {
            if h0 == Hand::Rest && h1 == Hand::Rest {
                return None;
            }
            let u = smoothstep((t - t0) / (t1 - t0).max(1e-4));
            return Some(place(h0).lerp(place(h1), u));
        }
    }
    let last = keys.last()?;
    (last.1 != Hand::Rest).then(|| place(last.1))
}

/// A bolt: lift, draw back, push forward, and turn down, over a cycle.
pub const BOLT_LIFT: [(f32, f32); 4] = [(0.08, 0.0), (0.24, 1.0), (0.7, 1.0), (0.84, 0.0)];
pub const BOLT_BACK: [(f32, f32); 4] = [(0.24, 0.0), (0.42, 1.0), (0.5, 1.0), (0.66, 0.0)];
/// A pump: back, held, and forward, over a cycle.
pub const PUMP_BACK: [(f32, f32); 4] = [(0.12, 0.0), (0.42, 1.0), (0.52, 1.0), (0.82, 0.0)];

/// The beats of a bolt or pump cycle, as fractions of the cycle, on the
/// contacts of `PUMP_BACK` and `BOLT_LIFT`/`BOLT_BACK`: the pump hits its
/// back stop and slams forward; the bolt lifts, draws, and closes.
pub fn cycle_beats(kind: ClipKind) -> &'static [Beat] {
    const PUMP: [Beat; 2] = [
        Beat {
            at: 0.42,
            name: "pump_back",
            jolt_pos: Vector3::new(0.0, 0.0, 0.004),
            jolt_rot: Vector3::new(0.8, 0.0, 0.4),
        },
        Beat {
            at: 0.82,
            name: "pump_forward",
            jolt_pos: Vector3::new(0.0, 0.0, -0.006),
            jolt_rot: Vector3::new(-1.0, 0.0, -0.5),
        },
    ];
    const BOLT: [Beat; 4] = [
        Beat::quiet(0.24, "bolt_up"),
        Beat {
            at: 0.42,
            name: "bolt_back",
            jolt_pos: Vector3::new(0.0, 0.0, 0.003),
            jolt_rot: Vector3::new(0.4, 0.0, 0.6),
        },
        Beat {
            at: 0.66,
            name: "bolt_forward",
            jolt_pos: Vector3::new(0.0, 0.0, -0.004),
            jolt_rot: Vector3::new(-0.5, 0.0, -0.4),
        },
        Beat {
            at: 0.84,
            name: "bolt_down",
            jolt_pos: Vector3::ZERO,
            jolt_rot: Vector3::new(-0.6, 0.0, -0.8),
        },
    ];
    // A self-loading weapon's charge after a cut-off empty reload.
    const CHARGE: [Beat; 1] = [Beat {
        at: 0.55,
        name: "charge",
        jolt_pos: Vector3::new(0.0, 0.0, 0.005),
        jolt_rot: Vector3::new(1.0, -0.6, 1.2),
    }];
    match kind {
        ClipKind::Shotgun => &PUMP,
        ClipKind::BoltAction => &BOLT,
        _ => &CHARGE,
    }
}

/// A shell-by-shell reload at one stage: `elapsed` seconds into a stage of
/// `length` seconds. `began_empty` adds a pump at the end.
pub fn shotgun_pose(
    stage: LoadStage,
    elapsed: f32,
    length: f32,
    began_empty: bool,
    anchors: &Anchors,
) -> ClipPose {
    let p = (elapsed / length.max(1e-3)).clamp(0.0, 1.0);
    // Rolled to show the loading port, muzzle up a little.
    let load = Pose::new(10.0, -6.0, 32.0, -0.05, 0.055, 0.025);
    let mut pose = ClipPose {
        focus: Some(anchors.port),
        ..ClipPose::rest()
    };
    match stage {
        LoadStage::Opening => {
            pose.weapon = Pose::ZERO.lerp(load, smoothstep(p / 0.8));
            pose.hand = hand_position(
                &[(0.0, Hand::Rest), (0.75, Hand::Pouch), (1.0, Hand::Pouch)],
                p,
                |h| shotgun_place(h, anchors),
            );
        }
        LoadStage::Round => {
            // Each shell bobs the weapon a touch as it is thumbed in.
            let thumb = (std::f32::consts::PI * p).sin();
            pose.weapon = load.lerp(
                Pose::new(11.5, -6.0, 33.5, -0.05, 0.052, 0.025),
                thumb * 0.5,
            );
            pose.hand = hand_position(
                &[
                    (0.0, Hand::Pouch),
                    (0.5, Hand::Port(0.0)),
                    (0.66, Hand::Port(0.035)),
                    (0.74, Hand::Port(0.035)),
                    (1.0, Hand::Pouch),
                ],
                p,
                |h| shotgun_place(h, anchors),
            );
            // The shell rides in the fingertips until the thumb pushes it in.
            if p < SHELL_IN {
                pose.shell = pose.hand.map(|h| h + SHELL_IN_FINGERS);
            }
        }
        LoadStage::Closing => {
            let pump = if began_empty {
                keyed(&PUMP_BACK, p)
            } else {
                0.0
            };
            pose.pump = began_empty.then_some(pump);
            let to = if began_empty { 0.85 } else { 1.0 };
            pose.weapon = load.lerp(Pose::ZERO, smoothstep(p / to));
            pose.hand = hand_position(&[(0.0, Hand::Pouch), (0.4, Hand::Rest)], p, |h| {
                shotgun_place(h, anchors)
            })
            .map(|h| h + Vector3::new(0.0, 0.0, pump * 0.075));
        }
    }
    pose
}

/// Fraction of a shell stage when the shell is pushed into the port.
const SHELL_IN: f32 = 0.66;
/// Where a held shell sits from the support hand's grip point: in the
/// fingertips, just ahead of the palm.
const SHELL_IN_FINGERS: Vector3 = Vector3::new(0.0, 0.01, -0.02);

fn shotgun_place(hand: Hand, anchors: &Anchors) -> Vector3 {
    match hand {
        Hand::Port(push) => anchors.port + Vector3::new(0.0, 0.0, -push),
        Hand::Pouch => anchors.port + Vector3::new(-0.05, -0.22, 0.12),
        _ => anchors.hand_rest,
    }
}

/// The beats of a shotgun stage, as fractions of the stage.
pub fn shotgun_beats(stage: LoadStage, began_empty: bool) -> &'static [(f32, &'static str)] {
    match (stage, began_empty) {
        (LoadStage::Round, _) => &[(SHELL_IN, "shell_in")],
        (LoadStage::Closing, true) => &[(0.27, "pump_back"), (0.67, "pump_forward")],
        _ => &[],
    }
}

/// A draw over the raise (fractions of the raise time): up from low, rolled
/// in, a slight overshoot as it settles on the shoulder.
pub fn draw_keys(kind: ClipKind) -> &'static [(f32, Pose)] {
    const RIFLE: [(f32, Pose); 4] = [
        (0.0, LONG_GUN_DOWN),
        (0.6, Pose::new(5.0, 2.0, -5.0, 0.0, 0.012, 0.0)),
        (0.82, Pose::new(-1.5, -0.5, 1.5, 0.0, -0.003, 0.0)),
        (1.0, Pose::ZERO),
    ];
    // A sidearm comes up from low centre, quick, with a flick of the
    // wrist: rolled in as it rises, and snapped level.
    const PISTOL: [(f32, Pose); 4] = [
        (0.0, PISTOL_DOWN),
        (0.5, Pose::new(5.0, -3.0, -12.0, 0.008, 0.012, 0.0)),
        (0.78, Pose::new(-1.5, 0.5, 2.0, 0.0, -0.003, 0.0)),
        (1.0, Pose::ZERO),
    ];
    // Long guns swing up heavier, with more overshoot.
    const HEAVY: [(f32, Pose); 4] = [
        (0.0, LONG_GUN_DOWN),
        (0.62, Pose::new(6.0, 2.5, -6.0, 0.0, 0.016, 0.0)),
        (0.84, Pose::new(-2.0, -0.6, 2.0, 0.0, -0.004, 0.0)),
        (1.0, Pose::ZERO),
    ];
    // A pump gun comes up canted the other way, its loading port showing,
    // and settles with a rock.
    const SHOTGUN: [(f32, Pose); 4] = [
        (0.0, LONG_GUN_DOWN),
        (0.55, Pose::new(7.0, 3.0, 9.0, 0.0, 0.014, 0.0)),
        (0.8, Pose::new(-2.0, -0.6, -2.5, 0.0, -0.004, 0.0)),
        (1.0, Pose::ZERO),
    ];
    // A bolt action rises steady and long, the scope level by the top.
    const BOLT: [(f32, Pose); 4] = [
        (0.0, LONG_GUN_DOWN),
        (0.65, Pose::new(4.0, 1.5, -3.0, 0.0, 0.01, 0.0)),
        (0.86, Pose::new(-1.0, -0.3, 1.0, 0.0, -0.003, 0.0)),
        (1.0, Pose::ZERO),
    ];
    match kind {
        ClipKind::Pistol { .. } => &PISTOL,
        ClipKind::Rifle { heavy: false, .. } => &RIFLE,
        ClipKind::Shotgun => &SHOTGUN,
        ClipKind::BoltAction => &BOLT,
        ClipKind::Rifle { heavy: true, .. } | ClipKind::Launcher => &HEAVY,
    }
}

/// Where a weapon is when fully put away: below the frame. A holster ends
/// and a draw starts here, so a switch never pops between the two models.
const LONG_GUN_DOWN: Pose = Pose::new(-45.0, 6.0, -10.0, 0.02, -0.3, 0.04);
const PISTOL_DOWN: Pose = Pose::new(-45.0, 0.0, 6.0, -0.02, -0.3, 0.04);

/// A holster over the lower (fractions of the lower time).
pub fn holster_keys(kind: ClipKind) -> &'static [(f32, Pose)] {
    const RIFLE: [(f32, Pose); 3] = [
        (0.0, Pose::ZERO),
        (0.35, Pose::new(-6.0, 4.0, -8.0, -0.01, -0.03, 0.0)),
        (1.0, LONG_GUN_DOWN),
    ];
    const PISTOL: [(f32, Pose); 3] = [
        (0.0, Pose::ZERO),
        (0.35, Pose::new(-8.0, 0.0, 3.0, 0.0, -0.03, 0.01)),
        (1.0, PISTOL_DOWN),
    ];
    match kind {
        ClipKind::Pistol { .. } => &PISTOL,
        _ => &RIFLE,
    }
}

/// The pose at `t` from fraction keys.
/// The weapon during a knife strike, `t` seconds in with the strike landing
/// at `strike`: the firing hand swings it down and out to the right, out of
/// the knife's way, and brings it back up over the recovery.
pub fn melee_pose(t: f32, strike: f32) -> Pose {
    // Dropped down and right, rolled out of the knife's way. A steep pitch
    // here swung the stock and the firing forearm up toward the lens.
    let away = Pose::new(-6.0, -10.0, 24.0, 0.05, -0.085, 0.02);
    let keys = [
        (0.0, Pose::ZERO),
        (strike * 0.8, away),
        (strike + 0.12, away.scaled(0.95)),
        (strike + shooter_sim::melee::RECOVERY, Pose::ZERO),
    ];
    posed(&keys, t)
}

pub fn pose_at(keys: &[(f32, Pose)], t: f32) -> Pose {
    posed(keys, t)
}

/// How long a weapon's inspect lasts, in seconds: a sidearm's is quick, a
/// heavy one's slower, a bolt action's has the bolt to work.
pub fn inspect_length(kind: ClipKind) -> f32 {
    match kind {
        ClipKind::Pistol { .. } => PISTOL_INSPECT,
        ClipKind::Shotgun => 3.0,
        ClipKind::BoltAction => 3.4,
        ClipKind::Rifle { heavy: true, .. } | ClipKind::Launcher => RIFLE_INSPECT * HEAVY_INSPECT,
        ClipKind::Rifle { .. } => RIFLE_INSPECT,
    }
}

/// A rifle's inspect, and how much slower a heavy one plays it.
const RIFLE_INSPECT: f32 = 3.2;
const HEAVY_INSPECT: f32 = 1.12;

/// A weapon inspect, `t` seconds in (`inspect_length` long), each class
/// checking what its owner would:
///
/// - a rifle turns its left side up to the eye and checks the magazine with
///   a tug and a slap, rolls over to look at the top, and eases the charging
///   handle back to check the chamber;
/// - a pistol press-checks a third of the slide's travel with the support
///   hand at the front serrations, turns its left side up, and flips to show
///   its right side;
/// - a pump gun rolls its loading port up, draws the pump back a touch to
///   check the chamber, and turns its receiver's left side to the eye;
/// - a bolt action checks its magazine like a rifle, then rolls the bolt up
///   and the firing hand lifts it and draws it a little to see the round.
///
/// Held poses drift a little (no frozen holds).
pub fn inspect_pose(t: f32, kind: ClipKind, anchors: &Anchors) -> ClipPose {
    let pose = match kind {
        ClipKind::Pistol { knob } => pistol_inspect(t, knob, anchors),
        ClipKind::Shotgun => shotgun_inspect(t, anchors),
        ClipKind::BoltAction => bolt_inspect(t, anchors),
        ClipKind::Rifle { heavy, .. } => {
            let t = if heavy { t / HEAVY_INSPECT } else { t };
            rifle_inspect(t, anchors)
        }
        // A heavy rifle's turns, with the rocket left in the tube and the
        // hand on the tube instead of a magazine.
        ClipKind::Launcher => ClipPose {
            old_mag: Some(Vector3::ZERO),
            hand: None,
            handle: 0.0,
            mag_release: 0.0,
            ..rifle_inspect(t / HEAVY_INSPECT, anchors)
        },
    };
    let length = inspect_length(kind);
    let hold = smoothstep((t - 0.3) / 0.3) * (1.0 - smoothstep((t - (length - 0.5)) / 0.3));
    let mut pose = pose;
    pose.weapon.rot += Vector3::new(
        0.6 * (t * 1.7).sin(),
        0.8 * (t * 1.3 + 0.5).sin(),
        0.5 * (t * 2.1).sin(),
    ) * hold;
    pose
}

/// Contacts in an inspect (seconds in), so the checks land with a knock and
/// the gun's own sound instead of gliding: a magazine slapped home, a slide or
/// pump let go, a bolt lifted and turned down.
pub fn inspect_beats(kind: ClipKind) -> Vec<Beat> {
    let beat = |at, name, (jolt_pos, jolt_rot): (Vector3, Vector3)| Beat {
        at,
        name,
        jolt_pos,
        jolt_rot,
    };
    let slap = (Vector3::new(0.0, 0.002, 0.0), Vector3::new(-0.8, 0.0, 0.6));
    let home = (
        Vector3::new(0.0, 0.0, -0.003),
        Vector3::new(-0.6, 0.0, -0.5),
    );
    match kind {
        ClipKind::Rifle { heavy, .. } => {
            let k = if heavy { HEAVY_INSPECT } else { 1.0 };
            vec![
                beat(1.0 * k, "check_mag_in", slap),
                beat(2.45 * k, "check_bolt_release", home),
            ]
        }
        ClipKind::Pistol { .. } => vec![beat(0.86, "check_bolt_release", home)],
        // A knock on the tube: its handling is a pump gun's, which it has not.
        ClipKind::Launcher => vec![beat(2.45 * HEAVY_INSPECT, "check_tube", home)],
        ClipKind::Shotgun => vec![
            beat(
                0.8,
                "check_pump_back",
                (Vector3::new(0.0, 0.0, 0.003), Vector3::new(0.6, 0.0, 0.3)),
            ),
            beat(
                1.05,
                "check_pump_forward",
                (
                    Vector3::new(0.0, 0.0, -0.004),
                    Vector3::new(-0.7, 0.0, -0.3),
                ),
            ),
        ],
        ClipKind::BoltAction => vec![
            beat(1.0, "check_mag_in", slap),
            beat(
                2.05,
                "check_bolt_up",
                (Vector3::ZERO, Vector3::new(-0.3, 0.0, 0.5)),
            ),
            beat(
                2.7,
                "check_bolt_down",
                (Vector3::ZERO, Vector3::new(-0.5, 0.0, -0.6)),
            ),
        ],
    }
}

/// The magazine check shared by rifles and the bolt action: pulled a
/// finger's width and slapped home, with the release held meanwhile.
fn magazine_check(t: f32) -> (f32, f32) {
    let tug = keyed(&[(0.55, 0.0), (0.75, 0.022), (0.9, 0.022), (1.0, 0.0)], t);
    let release = keyed(&[(0.5, 0.0), (0.56, 1.0), (0.9, 1.0), (0.96, 0.0)], t);
    (tug, release)
}

/// The left side up to the eye, held from 0.4 s to 1.3 s.
const LEFT_SIDE_UP: Pose = Pose::new(8.0, 42.0, -30.0, -0.05, 0.03, 0.0);
const LEFT_SIDE_HELD: Pose = Pose::new(10.0, 46.0, -32.0, -0.05, 0.035, 0.0);

fn rifle_inspect(t: f32, anchors: &Anchors) -> ClipPose {
    let keys = [
        (0.0, Pose::ZERO),
        (0.4, LEFT_SIDE_UP),
        (1.3, LEFT_SIDE_HELD),
        (1.75, Pose::new(12.0, -10.0, 20.0, 0.015, 0.01, 0.0)),
        (2.6, Pose::new(11.0, -11.0, 21.0, 0.015, 0.01, 0.0)),
        (3.0, Pose::new(-4.0, 2.0, -3.0, 0.0, -0.005, 0.0)),
        (RIFLE_INSPECT, Pose::ZERO),
    ];
    let (tug, mag_release) = magazine_check(t);
    // The chamber check: the handle eased back and let forward.
    let pull = keyed(&[(1.95, 0.0), (2.15, 0.025), (2.35, 0.025), (2.45, 0.0)], t);
    let place = |hand: Hand| match hand {
        Hand::OldMag => anchors.mag_base + mag_dir() * tug,
        Hand::Charge(p) => anchors.charge + Vector3::new(0.0, 0.0, p + pull),
        Hand::Regrip => anchors.hand_rest + Vector3::new(0.0, -0.015, 0.035),
        _ => anchors.hand_rest,
    };
    let hand_keys = [
        (0.0, Hand::Rest),
        (0.5, Hand::OldMag),
        (1.05, Hand::OldMag),
        (1.35, Hand::Rest),
        // A re-grip as the weapon rolls over: the hand slides back and forward.
        (1.45, Hand::Regrip),
        (1.62, Hand::Rest),
        (1.8, Hand::Rest),
        (2.0, Hand::Charge(0.0)),
        (2.45, Hand::Charge(0.0)),
        (2.7, Hand::Rest),
    ];
    ClipPose {
        weapon: posed(&keys, t),
        old_mag: Some(mag_dir() * tug),
        hand: hand_position(&hand_keys, t, place),
        focus: Some(anchors.well()),
        handle: pull,
        mag_release,
        ..ClipPose::rest()
    }
}

fn pistol_inspect(t: f32, knob: bool, anchors: &Anchors) -> ClipPose {
    let keys = [
        (0.0, Pose::ZERO),
        // Turned in and up toward the support hand for the press check, as
        // for a first raise's rack: turned side-on first, the hand reaching
        // over the slide brought the forearm across the eye.
        (0.3, Pose::new(9.0, 12.0, 18.0, -0.03, 0.03, 0.02)),
        (0.95, Pose::new(10.0, 13.0, 19.0, -0.03, 0.032, 0.02)),
        // The left side up to the eye, then flipped to the right side.
        (1.35, Pose::new(10.0, 40.0, -32.0, -0.04, 0.035, 0.02)),
        (1.85, Pose::new(11.0, 42.0, -33.0, -0.04, 0.038, 0.02)),
        (2.2, Pose::new(9.0, -24.0, 28.0, 0.01, 0.02, 0.02)),
        (2.5, Pose::new(8.0, -25.0, 29.0, 0.01, 0.022, 0.02)),
        (2.7, Pose::new(-3.0, 2.0, -3.0, 0.0, -0.004, 0.0)),
        (PISTOL_INSPECT, Pose::ZERO),
    ];
    // The press check: a third of the slide's travel, held, and let go.
    let slide = keyed(&[(0.45, 0.0), (0.62, 0.35), (0.78, 0.35), (0.86, 0.0)], t);
    // A front press check: the slide pinched at its front serrations and
    // drawn back. Pinched at the rear (as a rack), the hand came over the
    // slide a hand's width from the eye and filled half the frame.
    let front = Vector3::new(-0.012, -0.012, -0.14);
    let place = |hand: Hand| match hand {
        Hand::Charge(p) => front + Vector3::new(0.0, 0.0, p * PISTOL_SLIDE_TRAVEL),
        _ => anchors.hand_rest,
    };
    let hand_keys = [
        (0.05, Hand::Rest),
        (0.35, Hand::Charge(0.0)),
        (0.45, Hand::Charge(0.0)),
        (0.62, Hand::Charge(0.35)),
        (0.78, Hand::Charge(0.35)),
        (0.86, Hand::Charge(0.0)),
        (1.1, Hand::Rest),
    ];
    if knob {
        // No slide: the left side, where the cocking knob is, turned up to
        // the eye, and the support hand eases the knob back to see the
        // round in the chamber, as the rifles' chamber check does.
        let mut keys = keys;
        keys[1].1 = Pose::new(6.0, 30.0, -22.0, -0.05, 0.04, 0.0);
        keys[2].1 = Pose::new(7.0, 32.0, -23.0, -0.05, 0.042, 0.0);
        let pull = slide * KNOB_CHECK;
        let place = |hand: Hand| match hand {
            Hand::Charge(_) => anchors.charge + Vector3::new(0.0, 0.0, pull),
            _ => anchors.hand_rest,
        };
        return ClipPose {
            weapon: posed(&keys, t),
            hand: hand_position(&hand_keys, t, place),
            handle: pull,
            focus: Some(anchors.well()),
            ..ClipPose::rest()
        };
    }
    ClipPose {
        weapon: posed(&keys, t),
        hand: hand_position(&hand_keys, t, place),
        slide: (slide > 0.0).then_some(slide),
        focus: Some(anchors.well()),
        ..ClipPose::rest()
    }
}

/// How far a slideless pistol's knob is eased back to check the chamber, in
/// metres (a full charge is `HANDLE_PULL`).
const KNOB_CHECK: f32 = 0.07;

/// A pistol's inspect, in seconds.
const PISTOL_INSPECT: f32 = 2.85;

fn shotgun_inspect(t: f32, anchors: &Anchors) -> ClipPose {
    let keys = [
        (0.0, Pose::ZERO),
        // The loading port rolled up toward the eye.
        (0.4, Pose::new(14.0, -12.0, 42.0, -0.03, 0.05, 0.02)),
        (1.2, Pose::new(15.0, -13.0, 44.0, -0.03, 0.052, 0.02)),
        // The receiver's left side.
        (1.6, Pose::new(8.0, 38.0, -26.0, -0.05, 0.03, 0.0)),
        (2.4, Pose::new(9.0, 40.0, -27.0, -0.05, 0.032, 0.0)),
        (2.75, Pose::new(-3.0, 2.0, -3.0, 0.0, -0.005, 0.0)),
        (3.0, Pose::ZERO),
    ];
    // The pump drawn back a touch to see the shell in the chamber.
    let pump = keyed(&[(0.6, 0.0), (0.8, 0.3), (0.95, 0.3), (1.05, 0.0)], t);
    ClipPose {
        weapon: posed(&keys, t),
        pump: (pump > 0.0).then_some(pump),
        hand: (pump > 0.0).then(|| anchors.hand_rest + Vector3::new(0.0, 0.0, pump * 0.075)),
        focus: Some(anchors.port),
        ..ClipPose::rest()
    }
}

fn bolt_inspect(t: f32, anchors: &Anchors) -> ClipPose {
    let keys = [
        (0.0, Pose::ZERO),
        (0.4, LEFT_SIDE_UP),
        (1.3, LEFT_SIDE_HELD),
        // Rolled over, the bolt up toward the eye.
        (1.75, Pose::new(8.0, -14.0, 26.0, 0.01, 0.02, 0.0)),
        (2.75, Pose::new(7.0, -15.0, 27.0, 0.01, 0.022, 0.0)),
        (3.15, Pose::new(-4.0, 2.0, -3.0, 0.0, -0.005, 0.0)),
        (3.4, Pose::ZERO),
    ];
    let (tug, mag_release) = magazine_check(t);
    let place = |hand: Hand| match hand {
        Hand::OldMag => anchors.mag_base + mag_dir() * tug,
        _ => anchors.hand_rest,
    };
    let hand_keys = [
        (0.0, Hand::Rest),
        (0.5, Hand::OldMag),
        (1.05, Hand::OldMag),
        (1.35, Hand::Rest),
    ];
    let lift = keyed(&[(1.85, 0.0), (2.05, 1.0), (2.5, 1.0), (2.7, 0.0)], t);
    let back = keyed(&[(2.05, 0.0), (2.2, 0.25), (2.35, 0.25), (2.5, 0.0)], t);
    ClipPose {
        weapon: posed(&keys, t),
        old_mag: Some(mag_dir() * tug),
        hand: hand_position(&hand_keys, t, place),
        bolt: (lift > 0.0).then_some((lift, back)),
        bolt_hand: keyed(&[(1.7, 0.0), (1.9, 1.0), (2.75, 1.0), (2.95, 0.0)], t),
        focus: Some(anchors.well()),
        mag_release,
        ..ClipPose::rest()
    }
}

/// A self-loading weapon charged outside a reload (after an empty reload
/// was cut off by a switch), `p` 0..1 through the cycle: the support hand
/// goes to the handle, draws it back, and lets it slam home on the
/// `charge` beat of `cycle_beats`.
pub fn charge_pose(p: f32, anchors: &Anchors) -> ClipPose {
    let handle = keyed(&[(0.25, 0.0), (0.5, HANDLE_PULL), (0.5 + SLAM, 0.0)], p);
    let hand = hand_position(
        &[
            (0.05, Hand::Rest),
            (0.25, Hand::Charge(0.0)),
            (0.5, Hand::Charge(HANDLE_PULL)),
            (0.8, Hand::Rest),
        ],
        p,
        |h| match h {
            Hand::Charge(pull) => anchors.charge + Vector3::new(0.0, 0.0, pull),
            _ => anchors.hand_rest,
        },
    );
    ClipPose {
        hand,
        handle,
        ..ClipPose::rest()
    }
}

/// A pistol's slide racked by the support hand (a first raise), `p` 0..1
/// through the work: the hand comes over the top, pinches the slide's rear,
/// draws it fully back, and lets it slam home on the `charge` beat of
/// `cycle_beats`.
pub fn slide_rack_pose(p: f32, anchors: &Anchors) -> ClipPose {
    let slide = keyed(&[(0.25, 0.0), (0.5, 1.0), (0.5 + SLAM, 0.0)], p);
    // The slide's rear serrations, just behind the rear sight (the origin).
    let rear = Vector3::new(-0.006, -0.008, 0.014);
    let hand = hand_position(
        &[
            (0.05, Hand::Rest),
            (0.25, Hand::Charge(0.0)),
            (0.5, Hand::Charge(PISTOL_SLIDE_TRAVEL)),
            (0.62, Hand::Charge(PISTOL_SLIDE_TRAVEL + 0.03)),
            (0.85, Hand::Rest),
        ],
        p,
        |h| match h {
            Hand::Charge(pull) => rear + Vector3::new(-0.01, 0.015, pull),
            _ => anchors.hand_rest,
        },
    );
    ClipPose {
        hand,
        slide: Some(slide),
        ..ClipPose::rest()
    }
}

/// How far a pistol's slide runs back, in metres (as the view draws it).
const PISTOL_SLIDE_TRAVEL: f32 = 0.028;

/// How a first raise (Call of Duty's `firstRaiseAnim`) turns the weapon
/// while the action is worked, `p` 0..1 through the work: tipped toward the
/// working hand and rolled so the action faces the eye, held, and back onto
/// the shoulder. A bolt or pump gun's own cycle motion does the rest.
pub fn first_raise_present(kind: ClipKind, p: f32) -> Pose {
    let shown = keyed(&[(0.0, 0.0), (0.2, 1.0), (0.75, 1.0), (1.0, 0.0)], p);
    let pose = match kind {
        // Rolled left, toward the support hand reaching over the top.
        ClipKind::Rifle { .. } | ClipKind::Launcher => {
            Pose::new(4.0, 8.0, -6.0, -0.015, 0.015, -0.03)
        }
        // Turned in and up, the slide toward the support hand.
        ClipKind::Pistol { .. } => Pose::new(8.0, 10.0, 16.0, -0.03, 0.025, 0.02),
        // Rolled right, the bolt or the ejection port up toward the eye.
        ClipKind::BoltAction => Pose::new(4.0, 3.0, -10.0, -0.01, 0.015, 0.01),
        ClipKind::Shotgun => Pose::new(4.0, 4.0, -8.0, -0.015, 0.015, 0.01),
    };
    pose.scaled(shown)
}

#[cfg(test)]
mod tests {
    use super::*;
    use shooter_sim::weapon::WeaponId;

    #[test]
    fn a_racked_slide_runs_back_and_slams_home() {
        let a = anchors(ClipKind::PISTOL);
        assert_eq!(slide_rack_pose(0.0, &a).slide, Some(0.0));
        assert_eq!(slide_rack_pose(0.5, &a).slide, Some(1.0));
        assert_eq!(slide_rack_pose(0.6, &a).slide, Some(0.0));
        assert!(slide_rack_pose(0.4, &a).hand.is_some());
        assert!(slide_rack_pose(1.0, &a).hand.is_none(), "back on the grip");
    }

    #[test]
    fn a_first_raise_shows_the_action_and_settles() {
        for kind in [
            ClipKind::rifle(true, false),
            ClipKind::PISTOL,
            ClipKind::BoltAction,
            ClipKind::Shotgun,
        ] {
            assert_eq!(first_raise_present(kind, 0.0), Pose::ZERO);
            assert!(first_raise_present(kind, 0.5).rot.z.abs() > 5.0);
            assert_eq!(first_raise_present(kind, 1.0), Pose::ZERO);
        }
    }

    fn reload(key: &str, empty: bool) -> MagazineReload {
        MagazineReload::new(WeaponId::expect(key).def(), empty).expect("a magazine weapon")
    }

    fn anchors(kind: ClipKind) -> Anchors {
        Anchors::new(
            kind,
            Vector3::new(0.0, -0.06, -0.2),
            Some(Vector3::new(0.0, -0.08, -0.06)),
            None,
        )
    }

    #[test]
    fn ak_magazines_rock_out_and_hook_in_on_their_front_lip() {
        for key in ["ak47", "lsw6"] {
            let r = reload(key, false);
            let a = anchors(r.kind);
            let t = r.times();
            assert_eq!(r.pose(0.0, &a).old_mag_rock, 0.0, "{key}");
            assert!(r.pose(t.out, &a).old_mag_rock > 0.1, "{key}: rocked out");
            // Fetched rocked, hooked on its lip, then rocked back to lock.
            assert!(r.pose(t.entry, &a).fresh_mag_rock > 0.1, "{key}");
            assert_eq!(r.pose(t.seat, &a).fresh_mag_rock, 0.0, "{key}: locked");
        }
        let lsw = reload("lsw6", false);
        let ak = reload("ak47", false);
        let a = anchors(ak.kind);
        assert!(
            lsw.pose(lsw.times().out, &a).old_mag_rock < ak.pose(ak.times().out, &a).old_mag_rock,
            "a drum rocks less"
        );
        // An AR's magazine goes straight in.
        let m4 = reload("m4", true);
        let a = anchors(m4.kind);
        for i in 0..40 {
            let p = m4.pose(m4.total * i as f32 / 40.0, &a);
            assert_eq!((p.old_mag_rock, p.fresh_mag_rock), (0.0, 0.0));
        }
    }

    #[test]
    fn each_new_gun_reloads_with_its_own_mechanism() {
        let feed = |key: &str| match ClipKind::of(WeaponId::expect(key).def()) {
            ClipKind::Rifle { feed, .. } => feed,
            other => panic!("{key} is {other:?}"),
        };
        // The CQ-10's magazine goes straight up its grip.
        assert!(feed("cq10").grip && !feed("cq10").rock);
        assert!(feed("kr12").knock && feed("kr12").rock);
        assert!(feed("dm7").lock && feed("dm7").rock);
        assert!(feed("sg12").slap && feed("sg12").rock);
        assert!(feed("m4").lock && !feed("ak47").lock);
        assert_eq!(
            ClipKind::of(WeaponId::expect("bp9").def()),
            ClipKind::Pistol { knob: true }
        );
        let cq = reload("cq10", true);
        let a = anchors(cq.kind);
        for i in 0..40 {
            let p = cq.pose(cq.total * i as f32 / 40.0, &a);
            assert_eq!((p.old_mag_rock, p.fresh_mag_rock), (0.0, 0.0));
        }
    }

    #[test]
    fn a_slideless_pistol_charges_its_knob_after_an_empty_reload() {
        let r = reload("bp9", true);
        let a = anchors(r.kind);
        let t = r.times();
        let pulled = r.pose(t.finish_end, &a);
        assert!((pulled.handle - HANDLE_PULL).abs() < 1e-4);
        assert_eq!(pulled.slide, None, "no slide to drop");
        let hand = pulled.hand.expect("on the knob");
        assert!(hand.distance_to(a.charge + Vector3::new(0.0, 0.0, HANDLE_PULL)) < 1e-3);
        assert!(r.beats().iter().any(|b| b.name == "charge"));
        assert!(
            !reload("bp9", false)
                .beats()
                .iter()
                .any(|b| b.name == "charge")
        );
        // Its inspect eases the knob back instead of a slide.
        let check = inspect_pose(0.7, r.kind, &a);
        assert!(check.handle > 0.01 && check.slide.is_none());
    }

    #[test]
    fn an_m14_stays_open_until_its_operating_rod_is_worked() {
        let r = reload("dm7", true);
        let a = anchors(r.kind);
        let t = r.times();
        assert_eq!(r.pose(t.seat, &a).carrier, Some(1.0));
        assert_eq!(r.pose(t.finish_end - 0.01, &a).carrier, Some(1.0));
        assert_eq!(r.pose(t.finish_end + 0.1, &a).carrier, Some(0.0));
        assert_eq!(reload("dm7", false).pose(t.seat, &a).carrier, None);
        assert_eq!(reload("ak47", true).pose(t.seat, &a).carrier, None);
    }

    #[test]
    fn the_speed_reload_knocks_the_old_magazine_out_with_the_fresh_one() {
        let r = reload("kr12", false);
        let a = anchors(r.kind);
        let t = r.times();
        assert!(t.grab < t.out, "the fresh magazine comes first");
        let fetched = r.pose(t.grab + 0.05, &a);
        assert_eq!(fetched.old_mag, Some(Vector3::ZERO), "still in");
        assert!(fetched.fresh_mag.is_some());
        let knocked = r.pose(t.out, &a);
        let fresh = knocked.fresh_mag.expect("in hand");
        assert!(fresh.distance_to(KNOCK_PADDLE + KNOCK_SHOVE) < 1e-3);
        assert!(knocked.old_mag_rock > 0.1, "rocked out");
        assert_eq!(r.pose(t.seat, &a).fresh_mag_rock, 0.0, "locked");
        // An empty one is the ordinary AK reload.
        let empty = reload("kr12", true);
        assert!(empty.times().grab > empty.times().out);
    }

    #[test]
    fn a_box_magazine_hangs_on_its_lip_until_the_palm_slaps_it_home() {
        let r = reload("sg12", false);
        let a = anchors(r.kind);
        let t = r.times();
        let hooked = t.entry + (t.seat - t.entry) * 0.55;
        let hanging = r.pose(t.seat - SLAP_STRIKE - 0.01, &a);
        let mag = hanging.fresh_mag.expect("hanging");
        assert!((mag - mag_dir() * 0.1 * SLAP_HANG).length() < 1e-4);
        let palm = hanging.hand.expect("under it");
        assert!(palm.y < (a.mag_base + mag).y - 0.05, "the palm is below");
        assert!(r.pose(hooked - 0.05, &a).fresh_mag_rock > 0.0);
        assert_eq!(r.pose(t.seat, &a).fresh_mag, None, "seated");
        let seat = |key: &str| {
            reload(key, false)
                .beats()
                .into_iter()
                .find(|b| b.name == "mag_in")
                .expect("a seat")
        };
        assert!(seat("sg12").jolt_pos.length() > seat("ak47").jolt_pos.length());
    }

    #[test]
    fn a_drum_seats_with_a_heavier_jolt() {
        let seat = |key: &str| {
            reload(key, false)
                .beats()
                .into_iter()
                .find(|b| b.name == "mag_in")
                .expect("a seat")
        };
        assert!(seat("lsw6").jolt_rot.length() > seat("ak47").jolt_rot.length() * 1.4);
    }

    #[test]
    fn an_ar_eases_down_and_away_for_the_bolt_release() {
        let r = reload("m4", true);
        let a = anchors(r.kind);
        let t = r.times();
        let held = r.pose(t.seat, &a).weapon;
        let slap = r.pose(t.finish, &a).weapon;
        assert!(slap.rot.length() < held.rot.length() * 0.7, "less tilt");
        assert!(slap.pos.z < held.pos.z - 0.02, "further from the eye");
        assert!(slap.pos.y < held.pos.y, "lower");
    }

    #[test]
    fn a_charged_rifle_stays_held_out_through_its_charge() {
        // The support hand reaches over the receiver to the right-side
        // handle: brought back to an AR's distance for it, the hand passed
        // 0.17 m from the eye.
        for key in ["ak47", "lsw6", "pdw9", "br3"] {
            let r = reload(key, true);
            let a = anchors(r.kind);
            let t = r.times();
            let held = r.pose(t.seat, &a).weapon;
            let charge = r.pose(t.finish_end, &a).weapon;
            assert!(charge.pos.z < AK_CHANGE_OUT.z * 0.8, "{key}: {charge:?}");
            assert!(
                charge.pos.z < held.pos.z + 0.03,
                "{key}: no nearer for the charge"
            );
        }
    }

    #[test]
    fn a_bolt_action_rolls_its_magazine_toward_the_eye_like_a_rifle() {
        let r = reload("m40", true);
        let a = anchors(r.kind);
        let held = r.pose(r.times().entry, &a).weapon;
        let rifle = reload("m4", false);
        let rifle_held = rifle.pose(rifle.times().entry, &anchors(rifle.kind)).weapon;
        // Clockwise (negative roll), as a rifle: the scope swings away from
        // the eye and the magazine turns toward it.
        assert!(held.rot.z < -20.0, "{held:?}");
        assert_eq!(held.rot.z.signum(), rifle_held.rot.z.signum());
        // And no nearer the eye than at rest.
        assert!(held.pos.z <= 0.0);
    }

    #[test]
    fn classes_follow_the_weapon() {
        let kind = |k: &str| ClipKind::of(WeaponId::expect(k).def());
        assert_eq!(kind("m4"), ClipKind::rifle(false, false));
        assert_eq!(kind("ak47"), ClipKind::rifle(true, false));
        assert_eq!(kind("lsw6"), ClipKind::rifle(true, true));
        assert_eq!(kind("m1911"), ClipKind::PISTOL);
        assert_eq!(kind("m40"), ClipKind::BoltAction);
        assert_eq!(kind("m870"), ClipKind::Shotgun);
        assert_eq!(kind("m4+extmag"), ClipKind::rifle(false, false));
    }

    #[test]
    fn the_magazine_seats_exactly_when_its_rounds_count() {
        for key in [
            "m4",
            "ak47",
            "br3",
            "lsw6",
            "pdw9",
            "m1911",
            "m40",
            "m4+extmag",
        ] {
            for empty in [false, true] {
                let clip = reload(key, empty);
                let a = anchors(clip.kind);
                let seat = clip
                    .beats()
                    .iter()
                    .find(|b| b.name == "mag_in")
                    .expect("a seat")
                    .at;
                assert!(
                    (seat - clip.mag_in).abs() < 1e-5,
                    "{key}: seat {seat} vs {}",
                    clip.mag_in
                );
                // Fully home at the seat, and on its way just before.
                let at = clip.pose(clip.mag_in, &a);
                assert_eq!(at.old_mag, Some(Vector3::ZERO), "{key}");
                let before = clip.pose(clip.mag_in - 0.05, &a);
                assert!(
                    before.fresh_mag.is_some_and(|m| m.length() > 0.001),
                    "{key}"
                );
                // The old magazine is gone while the fresh one is fetched.
                let t = clip.times();
                assert!(
                    clip.pose((t.free + t.grab) * 0.5 + 0.25, &a)
                        .old_mag
                        .is_none()
                        || t.grab - t.free < 0.5
                );
            }
        }
    }

    #[test]
    fn beats_come_in_order_and_finish_before_the_weapon_can_fire() {
        for key in ["m4", "ak47", "br3", "lsw6", "pdw9", "m1911", "m40"] {
            for empty in [false, true] {
                let clip = reload(key, empty);
                let beats = clip.beats();
                let names: Vec<_> = beats.iter().map(|b| b.name).collect();
                assert_eq!(names[0], "mag_out", "{key}");
                assert_eq!(names[1], "mag_in", "{key}");
                assert!(
                    beats.windows(2).all(|w| w[0].at < w[1].at),
                    "{key} {names:?}"
                );
                assert!(beats.last().unwrap().at < clip.total - 0.1, "{key} {empty}");
                if empty {
                    let finish = match clip.kind {
                        ClipKind::Rifle { charge: true, .. } => "charge",
                        ClipKind::BoltAction => "bolt_down",
                        _ => "bolt_release",
                    };
                    assert!(names.contains(&finish), "{key}: {names:?}");
                } else {
                    assert_eq!(names.len(), 2, "{key}: {names:?}");
                }
            }
        }
    }

    #[test]
    fn a_reload_starts_and_ends_on_the_shoulder_without_a_jump() {
        for key in ["m4", "lsw6", "m1911", "m40"] {
            for empty in [false, true] {
                let clip = reload(key, empty);
                let a = anchors(clip.kind);
                assert_eq!(clip.pose(0.0, &a).weapon, Pose::ZERO);
                let end = clip.pose(clip.total, &a);
                assert!(
                    end.weapon.rot.length() < 1e-3 && end.hand.is_none(),
                    "{key}"
                );
                // No frame-to-frame jump anywhere (60 FPS).
                let mut last = clip.pose(0.0, &a);
                let mut t = 0.0;
                while t < clip.total {
                    t += 1.0 / 60.0;
                    let now = clip.pose(t, &a);
                    let step = (now.weapon.rot - last.weapon.rot).length();
                    assert!(
                        step < 4.0,
                        "{key} {empty}: {step} degrees in a frame at {t}"
                    );
                    if let (Some(h0), Some(h1)) = (last.hand, now.hand) {
                        assert!(
                            (h1 - h0).length() < 0.06,
                            "{key} {empty}: hand jumped at {t}"
                        );
                    }
                    last = now;
                }
            }
        }
    }

    #[test]
    fn the_action_parts_follow_the_reload_beats() {
        let beat = |clip: &MagazineReload, name: &str| {
            clip.beats().iter().find(|b| b.name == name).unwrap().at
        };
        // An AR's bolt stays locked open until the release is slapped, then
        // slams home.
        let m4 = reload("m4", true);
        let a = anchors(m4.kind);
        let release = beat(&m4, "bolt_release");
        assert_eq!(m4.pose(0.1, &a).carrier, Some(1.0));
        assert_eq!(m4.pose(release - 0.01, &a).carrier, Some(1.0));
        assert_eq!(m4.pose(release + 0.05, &a).carrier, Some(0.0));
        assert_eq!(reload("m4", false).pose(0.5, &a).carrier, None);
        // A charged rifle's handle is fully back on the charge beat's eve and
        // home just after it, and still the rest of the time.
        let ak = reload("ak47", true);
        let a = anchors(ak.kind);
        let charge = beat(&ak, "charge");
        assert!((ak.pose(charge, &a).handle - HANDLE_PULL).abs() < 1e-4);
        assert_eq!(ak.pose(charge + 0.05, &a).handle, 0.0);
        assert_eq!(ak.pose(0.5, &a).handle, 0.0);
        assert_eq!(reload("ak47", false).pose(charge, &a).handle, 0.0);
        // The magazine release is pressed as the magazine comes out, and let go.
        for key in ["m4", "ak47", "m1911"] {
            let clip = reload(key, false);
            let a = anchors(clip.kind);
            let out = beat(&clip, "mag_out");
            assert_eq!(clip.pose(out, &a).mag_release, 1.0, "{key}");
            assert_eq!(clip.pose(out + 0.3, &a).mag_release, 0.0, "{key}");
            assert_eq!(clip.pose(0.0, &a).mag_release, 0.0, "{key}");
        }
    }

    #[test]
    fn a_charge_outside_a_reload_draws_the_handle_with_the_hand() {
        let kind = ClipKind::of(WeaponId::expect("ak47").def());
        let a = anchors(kind);
        let pulled = charge_pose(0.5, &a);
        assert!((pulled.handle - HANDLE_PULL).abs() < 1e-4);
        let hand = pulled.hand.expect("the hand is on the handle");
        assert!((hand - (a.charge + Vector3::new(0.0, 0.0, HANDLE_PULL))).length() < 1e-3);
        // Home on the `charge` beat of the cycle, hand back at rest by the end.
        let beat = cycle_beats(kind)[0].at;
        assert_eq!(charge_pose(beat, &a).handle, 0.0);
        assert_eq!(charge_pose(1.0, &a).hand, None);
        assert_eq!(charge_pose(0.0, &a).handle, 0.0);
    }

    #[test]
    fn an_empty_reload_finishes_with_its_action() {
        let m4 = reload("m4", true);
        let a = anchors(m4.kind);
        let release = m4
            .beats()
            .iter()
            .find(|b| b.name == "bolt_release")
            .unwrap()
            .at;
        let hand = m4.pose(release, &a).hand.unwrap();
        assert!(
            (hand - a.release).length() < 0.01,
            "the hand slaps the release"
        );
        let pistol = reload("m1911", true);
        let drop = pistol
            .beats()
            .iter()
            .find(|b| b.name == "bolt_release")
            .unwrap()
            .at;
        let a = anchors(pistol.kind);
        assert_eq!(
            pistol.pose(drop - 0.1, &a).slide,
            Some(1.0),
            "locked back until the drop"
        );
        assert_eq!(pistol.pose(drop + 0.1, &a).slide, Some(0.0));
        let sniper = reload("m40", true);
        let a = anchors(sniper.kind);
        let back = sniper
            .beats()
            .iter()
            .find(|b| b.name == "bolt_back")
            .unwrap()
            .at;
        let (_, drawn) = sniper.pose(back, &a).bolt.unwrap();
        assert!(drawn > 0.9, "the bolt is drawn at its beat: {drawn}");
    }

    #[test]
    fn shotgun_stages_load_a_shell_and_pump_after_an_empty_reload() {
        let a = anchors(ClipKind::Shotgun);
        let thumbed = shotgun_pose(LoadStage::Round, 0.33, 0.5, false, &a)
            .hand
            .unwrap();
        assert!((thumbed - (a.port + Vector3::new(0.0, 0.0, -0.035))).length() < 0.01);
        let closing = shotgun_pose(LoadStage::Closing, 0.2, 0.45, true, &a);
        assert!(closing.pump.unwrap() > 0.9);
        assert!(
            shotgun_pose(LoadStage::Closing, 0.2, 0.45, false, &a)
                .pump
                .is_none()
        );
        assert_eq!(
            shotgun_beats(LoadStage::Round, false),
            &[(0.66, "shell_in")]
        );
    }

    #[test]
    fn inspect_checks_the_magazine_and_the_chamber() {
        let a = anchors(ClipKind::rifle(false, false));
        let kind = ClipKind::rifle(false, false);
        let tug = inspect_pose(0.8, kind, &a);
        assert!(tug.old_mag.unwrap().length() > 0.02);
        assert!(tug.hand.is_some());
        let check = inspect_pose(2.25, kind, &a);
        assert!((check.hand.unwrap() - a.charge).z > 0.02);
        assert_eq!(
            inspect_pose(inspect_length(kind), kind, &a).weapon,
            Pose::ZERO
        );
    }

    #[test]
    fn each_class_inspects_what_its_owner_checks() {
        let rifle = ClipKind::rifle(true, false);
        let heavy = ClipKind::rifle(true, true);
        let kinds = [
            rifle,
            heavy,
            ClipKind::PISTOL,
            ClipKind::Shotgun,
            ClipKind::BoltAction,
        ];
        for kind in kinds {
            let a = anchors(kind);
            let length = inspect_length(kind);
            // Starts and ends at rest, with no jump on the way.
            assert_eq!(inspect_pose(0.0, kind, &a).weapon, Pose::ZERO, "{kind:?}");
            assert_eq!(
                inspect_pose(length, kind, &a).weapon,
                Pose::ZERO,
                "{kind:?}"
            );
            let mut last = inspect_pose(0.0, kind, &a).weapon;
            for i in 1..=200 {
                let now = inspect_pose(length * i as f32 / 200.0, kind, &a).weapon;
                assert!((now.rot - last.rot).length() < 6.0, "{kind:?} at {i}");
                last = now;
            }
            // Every contact lands inside the inspect.
            for Beat { at, .. } in inspect_beats(kind) {
                assert!(at > 0.0 && at < length, "{kind:?}");
            }
        }
        let a = anchors(ClipKind::PISTOL);
        let press = inspect_pose(0.7, ClipKind::PISTOL, &a);
        assert!(press.slide.is_some_and(|s| s > 0.3), "press check");
        assert!(press.hand.is_some());
        let a = anchors(ClipKind::Shotgun);
        let pump = inspect_pose(0.85, ClipKind::Shotgun, &a);
        assert!(pump.pump.is_some_and(|p| p > 0.25), "pump check");
        assert!(pump.weapon.rot.z > 30.0, "loading port up");
        let a = anchors(ClipKind::BoltAction);
        let bolt = inspect_pose(2.3, ClipKind::BoltAction, &a);
        assert!(
            bolt.bolt
                .is_some_and(|(lift, back)| lift > 0.9 && back > 0.2)
        );
        assert!(bolt.bolt_hand > 0.9, "the firing hand works it");
        assert!(inspect_length(heavy) > inspect_length(rifle));
        assert!(inspect_length(ClipKind::PISTOL) < inspect_length(rifle));
    }

    #[test]
    fn each_class_draws_its_own_way() {
        let kinds = [
            ClipKind::PISTOL,
            ClipKind::rifle(true, false),
            ClipKind::rifle(true, true),
            ClipKind::Shotgun,
            ClipKind::BoltAction,
        ];
        for (i, a) in kinds.iter().enumerate() {
            let keys = draw_keys(*a);
            assert_eq!(keys.last().unwrap().1, Pose::ZERO);
            for b in &kinds[i + 1..] {
                assert_ne!(draw_keys(*a)[1].1, draw_keys(*b)[1].1, "{a:?} and {b:?}");
            }
        }
    }
}
