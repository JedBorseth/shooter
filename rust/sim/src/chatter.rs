//! Battle chatter: what a player says out loud in a fight, and when.
//!
//! Call of Duty's soldiers call out what they do and what happens to them
//! ("Reloading!", "Frag out!", "Grenade!", taking fire, a kill), each line
//! held back for a while after it is said, so a callout means something
//! (Black Ops 2 and 3, Modern Warfare 2019). The server decides every line
//! from what it simulates, so everyone hears the same callouts, bots
//! included, and sends it as [`crate::net::protocol::GameEvent::Said`]. A
//! player's team hears every line; an enemy only one said near enough to
//! hear ([`HEARD_BY_ENEMIES`]). Clients play it in the world, or over the
//! squad radio from a teammate too far away to hear (`docs/audio.md`).

use crate::TICK_RATE;
use crate::net::Tick;

/// A battle chatter line. The order is the wire format: add at the end.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum Line {
    /// Stepped onto an objective first of their team: "On me!"
    OnMe,
    /// Started a reload.
    Reloading,
    /// Threw a frag.
    FragOut,
    /// Threw a flashbang.
    FlashbangOut,
    /// A live frag came to rest or flew in near them.
    GrenadeWarning,
    /// Shot by an enemy, and still standing: "He's on me!"
    TakingFire,
    /// Hurt badly ([`HIT_HARD_HEALTH`]) and still standing.
    HitHard,
    /// Killed an enemy.
    EnemyDown,
}

impl Line {
    pub const ALL: [Line; 8] = [
        Line::OnMe,
        Line::Reloading,
        Line::FragOut,
        Line::FlashbangOut,
        Line::GrenadeWarning,
        Line::TakingFire,
        Line::HitHard,
        Line::EnemyDown,
    ];
    /// Bits for a line on the wire.
    pub const BITS: u32 = 4;

    pub fn index(self) -> u8 {
        Line::ALL.iter().position(|l| *l == self).unwrap_or(0) as u8
    }

    pub fn from_index(index: u8) -> Option<Line> {
        Line::ALL.get(usize::from(index)).copied()
    }

    /// The recording's name (`godot/assets/audio/voice/<key>.ogg`).
    pub fn key(self) -> &'static str {
        match self {
            Line::OnMe => "on_me",
            Line::Reloading => "reloading",
            Line::FragOut => "frag_out",
            Line::FlashbangOut => "flashbang_out",
            Line::GrenadeWarning => "grenade_warning",
            Line::TakingFire => "taking_fire",
            Line::HitHard => "hit_hard",
            Line::EnemyDown => "enemy_down",
        }
    }

    /// Seconds before the same player says this line again. Call of Duty
    /// publishes none; these keep a line to about once per fight, the way
    /// its callouts come (a reload line is long, so it is rarer).
    pub fn cooldown(self) -> f32 {
        match self {
            Line::OnMe => 20.0,
            Line::Reloading => 20.0,
            Line::FragOut | Line::FlashbangOut => 6.0,
            Line::GrenadeWarning => 6.0,
            Line::TakingFire => 15.0,
            Line::HitHard => 15.0,
            Line::EnemyDown => 10.0,
        }
    }

    /// How long the line lasts, seconds: a player says one line at a time.
    pub fn seconds(self) -> f32 {
        match self {
            Line::OnMe => 1.6,
            Line::Reloading => 3.0,
            Line::FragOut => 1.9,
            Line::FlashbangOut => 1.4,
            Line::GrenadeWarning => 1.4,
            Line::TakingFire => 0.9,
            Line::HitHard => 1.6,
            Line::EnemyDown => 0.7,
        }
    }

    /// How urgent the line is: a more urgent one cuts the speaker off.
    pub fn urgency(self) -> u8 {
        match self {
            Line::GrenadeWarning => 3,
            Line::HitHard | Line::TakingFire => 2,
            Line::FragOut | Line::FlashbangOut | Line::OnMe | Line::EnemyDown => 1,
            Line::Reloading => 0,
        }
    }
}

/// An enemy hears a line said within this many metres (a teammate hears
/// every one, over the radio when far). As far as a sprint's footsteps carry.
pub const HEARD_BY_ENEMIES: f32 = 25.0;
/// Health left, as a share of the most, under which a hit is a hard one.
pub const HIT_HARD_HEALTH: f32 = 0.35;
/// A frag this close (metres) to a player draws a warning from them; a
/// frag's killing radius and a step.
pub const GRENADE_WARNING_RANGE: f32 = 6.0;

/// One player's voice: when they last said each line, and what they are
/// saying now.
#[derive(Clone, Debug, Default)]
pub struct Chatter {
    last: [Option<Tick>; Line::ALL.len()],
    speaking: Option<(Line, Tick)>,
    /// The objective they stood on last tick (a flag's index, or the
    /// hardpoint), for "On me!" on stepping onto it.
    pub objective: Option<usize>,
}

impl Chatter {
    /// Says `line` at server tick `now`, unless it was said too recently or a
    /// line at least as urgent is still being said. Returns whether it was
    /// said.
    pub fn say(&mut self, line: Line, now: Tick) -> bool {
        let i = usize::from(line.index());
        if let Some(last) = self.last[i]
            && now.saturating_sub(last) < seconds_to_ticks(line.cooldown())
        {
            return false;
        }
        if let Some((saying, until)) = self.speaking
            && now < until
            && saying.urgency() >= line.urgency()
        {
            return false;
        }
        self.last[i] = Some(now);
        self.speaking = Some((line, now + seconds_to_ticks(line.seconds())));
        true
    }

    /// A new life: nothing is being said, and the objective is left. The
    /// cooldowns stay, as Call of Duty's do across a respawn.
    pub fn respawned(&mut self) {
        self.speaking = None;
        self.objective = None;
    }
}

fn seconds_to_ticks(seconds: f32) -> Tick {
    (seconds * TICK_RATE as f32).round() as Tick
}

/// The line a hit draws from its victim, if any: none from a fall, their own
/// grenade, a teammate, or one that killed them.
pub fn line_for_hurt(own: bool, teammate: bool, killed: bool, health_share: f32) -> Option<Line> {
    if own || teammate || killed {
        return None;
    }
    Some(if health_share < HIT_HARD_HEALTH {
        Line::HitHard
    } else {
        Line::TakingFire
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_line_waits_out_its_cooldown() {
        let mut c = Chatter::default();
        assert!(c.say(Line::Reloading, 0));
        let cooldown = seconds_to_ticks(Line::Reloading.cooldown());
        assert!(!c.say(Line::Reloading, cooldown - 1));
        assert!(c.say(Line::Reloading, cooldown));
    }

    #[test]
    fn one_line_at_a_time_unless_more_urgent() {
        let mut c = Chatter::default();
        assert!(c.say(Line::Reloading, 0));
        // Mid-reload line: a kill call waits, a grenade cuts in.
        assert!(!c.say(Line::Reloading, 10));
        assert!(c.say(Line::EnemyDown, 10));
        assert!(!c.say(Line::FragOut, 20));
        assert!(c.say(Line::GrenadeWarning, 30));
        assert!(!c.say(Line::TakingFire, 40));
        // Once the warning is said, anything may follow.
        let after = 30 + seconds_to_ticks(Line::GrenadeWarning.seconds());
        assert!(c.say(Line::TakingFire, after));
    }

    #[test]
    fn different_lines_keep_their_own_cooldowns() {
        let mut c = Chatter::default();
        assert!(c.say(Line::EnemyDown, 0));
        let later = seconds_to_ticks(2.0);
        assert!(c.say(Line::Reloading, later));
        assert!(!c.say(Line::EnemyDown, later * 2));
    }

    #[test]
    fn respawning_stops_the_line_but_keeps_the_cooldowns() {
        let mut c = Chatter::default();
        assert!(c.say(Line::Reloading, 0));
        c.objective = Some(1);
        c.respawned();
        assert_eq!(c.objective, None);
        assert!(c.say(Line::FragOut, 1));
        assert!(!c.say(Line::Reloading, 2));
    }

    #[test]
    fn hits_call_by_how_hurt() {
        assert_eq!(
            line_for_hurt(false, false, false, 0.8),
            Some(Line::TakingFire)
        );
        assert_eq!(line_for_hurt(false, false, false, 0.2), Some(Line::HitHard));
        assert_eq!(line_for_hurt(true, false, false, 0.2), None);
        assert_eq!(line_for_hurt(false, true, false, 0.2), None);
        assert_eq!(line_for_hurt(false, false, true, 0.0), None);
    }

    #[test]
    fn lines_round_trip_through_their_index() {
        for line in Line::ALL {
            assert_eq!(Line::from_index(line.index()), Some(line));
        }
        assert!(Line::ALL.len() <= 1 << Line::BITS);
        assert_eq!(Line::from_index(Line::ALL.len() as u8), None);
    }
}
