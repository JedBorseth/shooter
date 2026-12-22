//! Hold or toggle for sprint, crouch, and aim.
//!
//! The simulation (and so the server) knows one way of pressing each button:
//! sprint and crouch start on a press and stay on, and aim lasts while it is
//! down. The other three choices are made here, on this machine, by turning
//! what the player's fingers do into the presses the simulation expects, so
//! prediction, the server, and the rules never see the difference:
//!
//! - **Hold to sprint** presses again whenever a held sprint button is not
//!   sprinting but could be (after a shot, a corner, a jump), and lets the
//!   run end on release.
//! - **Hold to crouch** presses once to go down and once more on release to
//!   get up. The button never counts as held, so it cannot drop to prone
//!   (which has its own key), and standing waits for headroom.
//! - **Toggle aim** flips on each press. A sprint press, a weapon swap, and
//!   death lower the sights, as in Call of Duty.

use shooter_sim::movement::Stance;

/// Which buttons work the other way from the simulation's own.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Modes {
    pub hold_sprint: bool,
    pub hold_crouch: bool,
    pub toggle_aim: bool,
}

/// The buttons as they are this tick: down or not. `forward` is the forward
/// part of the movement input.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Buttons {
    pub sprint: bool,
    pub crouch: bool,
    pub aim: bool,
    pub forward: f32,
}

/// What the player is doing, as of the last tick.
#[derive(Clone, Copy, Debug)]
pub struct Doing {
    pub alive: bool,
    pub stance: Stance,
    pub sprinting: bool,
    /// Looking through a scope, where the sprint button holds breath.
    pub scoped: bool,
    /// A weapon swap was asked for or is under way.
    pub swapping: bool,
    /// The least forward input that sprints (`MoveParams`).
    pub sprint_min_forward: f32,
}

/// Turns one tick's buttons into the presses the simulation reads.
#[derive(Clone, Copy, Debug, Default)]
pub struct ButtonModes {
    /// The buttons last tick.
    down: Buttons,
    /// What was sent last tick.
    sent: Buttons,
    /// Toggle aim: the sights are up.
    aiming: bool,
}

impl ButtonModes {
    pub fn step(&mut self, modes: Modes, buttons: Buttons, doing: Doing) -> Buttons {
        let mut out = buttons;
        if modes.toggle_aim {
            let pressed = buttons.aim && !self.down.aim;
            // Through a scope the sprint button holds breath instead.
            let running = buttons.sprint && !self.down.sprint && !doing.scoped;
            if !doing.alive || doing.swapping || running {
                self.aiming = false;
            } else if pressed {
                self.aiming = !self.aiming;
            }
            out.aim = self.aiming;
        } else {
            self.aiming = false;
        }
        if modes.hold_crouch {
            out.crouch = self.hold_crouch(buttons, doing);
        }
        if modes.hold_sprint && !doing.scoped {
            // A held crouch wins: a sprint press would stand the player up.
            let ducking = modes.hold_crouch && buttons.crouch;
            self.hold_sprint(buttons, doing, ducking || out.aim, &mut out);
        }
        self.down = buttons;
        self.sent = out;
        out
    }

    fn hold_crouch(&self, buttons: Buttons, doing: Doing) -> bool {
        if buttons.crouch {
            // Down already (from prone, or a slide's end): stay there.
            return !self.down.crouch && doing.stance != Stance::Crouching;
        }
        // Up again. A slide runs its course first, and under a low roof the
        // press repeats until there is room.
        doing.alive && doing.stance == Stance::Crouching && !self.sent.crouch
    }

    fn hold_sprint(&self, buttons: Buttons, doing: Doing, blocked: bool, out: &mut Buttons) {
        if buttons.sprint {
            let fresh = !self.down.sprint;
            let could_run = doing.stance == Stance::Standing
                && !doing.sprinting
                && !blocked
                && buttons.forward >= doing.sprint_min_forward;
            // Alternate ticks, because only a new press counts.
            out.sprint = fresh || !could_run || !self.sent.sprint;
        } else if doing.sprinting && doing.stance == Stance::Standing {
            // One tick with too little forward input ends the run.
            out.forward = buttons.forward.min(doing.sprint_min_forward - 0.05);
        }
    }
}

#[cfg(test)]
mod tests {
    use shooter_sim::Vec2;
    use shooter_sim::movement::{self, MoveEnv, MoveInput, MoveParams, MoveState};

    use super::*;

    const DT: f32 = 1.0 / 64.0;

    /// A player on flat ground, driven through the adapter and the real
    /// movement simulation.
    struct Body {
        modes: Modes,
        buttons: ButtonModes,
        state: MoveState,
        params: MoveParams,
        env: MoveEnv,
        shooting: bool,
        swapping: bool,
        last: Buttons,
    }

    impl Body {
        fn new(modes: Modes) -> Self {
            Self {
                modes,
                buttons: ButtonModes::default(),
                state: MoveState::default(),
                params: MoveParams::default(),
                env: MoveEnv {
                    on_floor: true,
                    can_stand: true,
                    can_crouch: true,
                    can_prone: true,
                    ..Default::default()
                },
                shooting: false,
                swapping: false,
                last: Buttons::default(),
            }
        }

        fn run(&mut self, buttons: Buttons, ticks: usize) -> &mut Self {
            for _ in 0..ticks {
                let doing = Doing {
                    alive: true,
                    stance: self.state.stance,
                    sprinting: self.state.sprinting,
                    scoped: false,
                    swapping: self.swapping,
                    sprint_min_forward: self.params.sprint_min_forward,
                };
                self.last = self.buttons.step(self.modes, buttons, doing);
                let input = MoveInput {
                    wish: Vec2::new(0.0, self.last.forward),
                    sprint: self.last.sprint,
                    crouch: self.last.crouch,
                    block_sprint: self.shooting || self.last.aim,
                    ..Default::default()
                };
                movement::step(&mut self.state, &input, self.env, &self.params, DT);
            }
            self
        }
    }

    fn walk() -> Buttons {
        Buttons {
            forward: 1.0,
            ..Default::default()
        }
    }

    fn run() -> Buttons {
        Buttons {
            sprint: true,
            ..walk()
        }
    }

    fn duck() -> Buttons {
        Buttons {
            crouch: true,
            ..Default::default()
        }
    }

    fn aim() -> Buttons {
        Buttons {
            aim: true,
            ..Default::default()
        }
    }

    const HOLD_SPRINT: Modes = Modes {
        hold_sprint: true,
        hold_crouch: false,
        toggle_aim: false,
    };
    const HOLD_CROUCH: Modes = Modes {
        hold_sprint: false,
        hold_crouch: true,
        toggle_aim: false,
    };
    const TOGGLE_AIM: Modes = Modes {
        hold_sprint: false,
        hold_crouch: false,
        toggle_aim: true,
    };

    #[test]
    fn the_defaults_pass_every_button_through() {
        let mut modes = ButtonModes::default();
        let doing = Doing {
            alive: true,
            stance: Stance::Standing,
            sprinting: true,
            scoped: false,
            swapping: true,
            sprint_min_forward: 0.5,
        };
        for bits in 0..8 {
            let buttons = Buttons {
                sprint: bits & 1 != 0,
                crouch: bits & 2 != 0,
                aim: bits & 4 != 0,
                forward: 1.0,
            };
            assert_eq!(modes.step(Modes::default(), buttons, doing), buttons);
        }
    }

    #[test]
    fn holding_sprint_runs_until_it_is_let_go() {
        let mut body = Body::new(HOLD_SPRINT);
        assert!(body.run(run(), 30).state.sprinting);
        assert!(!body.run(walk(), 1).state.sprinting, "letting go walks");
        assert!(!body.run(walk(), 30).state.sprinting, "and stays walking");
        assert_eq!(body.last.forward, 1.0, "at full forward input");
        // Toggled, the same release runs on.
        let mut toggled = Body::new(Modes::default());
        toggled.run(run(), 30);
        assert!(toggled.run(walk(), 30).state.sprinting);
    }

    #[test]
    fn a_held_sprint_starts_and_resumes_by_itself() {
        let mut body = Body::new(HOLD_SPRINT);
        let standing = Buttons {
            sprint: true,
            ..Default::default()
        };
        assert!(!body.run(standing, 20).state.sprinting);
        assert!(body.run(run(), 2).state.sprinting, "on moving off");
        body.shooting = true;
        assert!(!body.run(run(), 20).state.sprinting);
        body.shooting = false;
        assert!(body.run(run(), 2).state.sprinting, "after shooting");
    }

    #[test]
    fn holding_crouch_ducks_until_it_is_let_go_and_never_goes_prone() {
        let mut body = Body::new(HOLD_CROUCH);
        assert_eq!(body.run(duck(), 1).state.stance, Stance::Crouching);
        assert_eq!(body.run(duck(), 64).state.stance, Stance::Crouching);
        assert_eq!(body.run(walk(), 1).state.stance, Stance::Standing);
        assert_eq!(body.run(walk(), 30).state.stance, Stance::Standing);
    }

    #[test]
    fn standing_up_waits_for_headroom() {
        let mut body = Body::new(HOLD_CROUCH);
        body.run(duck(), 20);
        body.env.can_stand = false;
        assert_eq!(body.run(walk(), 40).state.stance, Stance::Crouching);
        body.env.can_stand = true;
        assert_eq!(body.run(walk(), 2).state.stance, Stance::Standing);
    }

    #[test]
    fn a_tapped_slide_runs_its_course_and_ends_standing() {
        let mut body = Body::new(HOLD_CROUCH);
        body.run(run(), 64);
        let tap = Buttons {
            crouch: true,
            ..walk()
        };
        assert_eq!(body.run(tap, 1).state.stance, Stance::Sliding);
        assert_eq!(body.run(walk(), 8).state.stance, Stance::Sliding);
        body.run(walk(), 128);
        assert_eq!(body.state.stance, Stance::Standing);
    }

    #[test]
    fn a_held_crouch_is_not_stood_up_by_a_held_sprint() {
        let mut body = Body::new(Modes {
            hold_sprint: true,
            hold_crouch: true,
            toggle_aim: false,
        });
        body.run(duck(), 10);
        let both = Buttons {
            crouch: true,
            ..run()
        };
        body.run(both, 1);
        // The first sprint press stands and runs, as it does toggled.
        // From standing, crouching with sprint held stays down.
        let mut body = Body::new(body.modes);
        body.run(run(), 5);
        body.run(both, 40);
        assert_ne!(body.state.stance, Stance::Standing);
    }

    #[test]
    fn toggled_aim_flips_on_each_press() {
        let mut body = Body::new(TOGGLE_AIM);
        assert!(body.run(aim(), 5).last.aim);
        assert!(body.run(walk(), 20).last.aim, "stays up when let go");
        assert!(!body.run(aim(), 1).last.aim);
        assert!(!body.run(walk(), 5).last.aim);
    }

    #[test]
    fn sprinting_or_swapping_lowers_a_toggled_aim() {
        let mut body = Body::new(TOGGLE_AIM);
        body.run(aim(), 1);
        body.run(walk(), 5);
        assert!(!body.run(run(), 1).last.aim);
        assert!(body.state.sprinting, "and the same press runs");
        body.run(walk(), 1);
        body.run(aim(), 1);
        body.swapping = true;
        assert!(!body.run(walk(), 1).last.aim);
        body.swapping = false;
        assert!(!body.run(walk(), 5).last.aim, "and stays down");
    }

    #[test]
    fn the_sprint_button_holds_breath_through_a_scope() {
        let mut modes = ButtonModes::default();
        let doing = Doing {
            alive: true,
            stance: Stance::Standing,
            sprinting: false,
            scoped: true,
            swapping: false,
            sprint_min_forward: 0.5,
        };
        let all = Modes {
            hold_sprint: true,
            hold_crouch: true,
            toggle_aim: true,
        };
        assert!(modes.step(all, aim(), doing).aim);
        for _ in 0..10 {
            let out = modes.step(all, run(), doing);
            assert!(out.sprint && out.aim, "held steadily, sights still up");
        }
    }
}
