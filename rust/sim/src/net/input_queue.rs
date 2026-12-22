//! Server-side buffer of one client's inputs.
//!
//! The server never invents input. Each tick it applies the next queued input,
//! or none if nothing has arrived yet, so the server runs exactly the inputs the
//! client predicted with, in order. When packets bunch up after jitter, it
//! applies two or three per tick to drain the queue and keep latency low.
//! (Source engine "usercmd" model; no clock synchronisation needed.)
//!
//! Draining is paid for with credit, so over time no client gets more than one
//! input per tick of real time. Without that, a tampered client that sends
//! inputs faster than the tick rate would move, fire, and reload faster than
//! everyone else. Credit comes from two places:
//!
//! - **The client was late.** A tick with nothing to apply banks one input, up
//!   to a quarter second ([`MAX_CREDIT`]). A client can fake this by holding
//!   its packets back, so the bank stays small.
//! - **The server was late.** When the server itself stalls, its lost ticks
//!   are measured on its own clock ([`StallMeter`]) and every client is owed
//!   that many inputs ([`InputQueue::owe`]): they kept playing in the
//!   meantime. A client has no say in it. The debt first refills the bank,
//!   which drains the backlog until the stall is measured; what the client
//!   does not need of the rest expires once the queue is short again.
//!
//! A backlog nobody is owed (a network outage longer than the bank, a client
//! whose clock runs fast, a speed hack) would otherwise sit in the queue for
//! the rest of the match and make every later shot arrive late. Once it has
//! stood for [`TRIM_AFTER`] ticks, one input a tick is skipped until it is
//! gone, which the client sees as a small correction.

use std::collections::VecDeque;

use crate::player::PlayerInput;

/// Most inputs a client can bank to drain a backlog: a quarter second of
/// late packets.
pub const MAX_CREDIT: u32 = super::TICK_RATE / 4;
/// Most inputs the server owes a client for its own stalls: two seconds.
/// Beyond that the oldest inputs are lost.
pub const MAX_OWED: u32 = super::TICK_RATE * 2;
/// A client flooding inputs beyond this many queued ticks loses the oldest.
/// Room for everything the server can owe, and the bank.
const MAX_QUEUED: usize = (MAX_OWED + MAX_CREDIT) as usize;
/// Ticks a backlog stands without credit to drain it before inputs are
/// skipped: longer than jitter lasts.
pub const TRIM_AFTER: u32 = super::TICK_RATE / 4;
/// Ticks the queue must be short before what the server still owes expires.
const SETTLED_TICKS: u32 = super::TICK_RATE / 4;

#[derive(Default)]
pub struct InputQueue {
    pending: VecDeque<(u32, PlayerInput)>,
    last_applied: u32,
    /// Inputs this client may still apply beyond one per tick.
    credit: Credit,
    /// Ticks in a row a backlog had no credit to drain it.
    standing: u32,
    /// Inputs dropped as duplicates or because the queue was full.
    pub discarded: u32,
    /// Ticks with no input to apply.
    pub starved: u32,
    /// Ticks that applied fewer inputs than queued because the client had
    /// already used its credit (sending faster than the tick rate).
    pub throttled: u32,
    /// Inputs skipped to clear a backlog nobody was owed.
    pub skipped: u32,
}

struct Credit {
    /// Banked on ticks without an input.
    banked: u32,
    /// Owed for the server's own stalls.
    owed: u32,
    /// Everything owed since the queue was last short.
    stall: u32,
    /// Ticks in a row the queue has been short.
    settled: u32,
}

impl Default for Credit {
    fn default() -> Self {
        Self {
            banked: MAX_CREDIT,
            owed: 0,
            stall: 0,
            settled: 0,
        }
    }
}

impl InputQueue {
    /// Sequence number of the last input handed out by [`take`](Self::take) (0 for none).
    pub fn last_applied(&self) -> u32 {
        self.last_applied
    }

    pub fn len(&self) -> usize {
        self.pending.len()
    }

    pub fn is_empty(&self) -> bool {
        self.pending.is_empty()
    }

    /// The server lost `ticks` ticks to a stall of its own, while the client
    /// kept playing: that many inputs may drain on top of one per tick. Called
    /// every tick, nearly always with 0, which must not put off the expiry.
    pub fn owe(&mut self, ticks: u32) {
        if ticks == 0 {
            return;
        }
        // The bank paid for the drain until the stall was measured. It gets
        // that back first, or it would still be empty at the next hitch once
        // the rest has expired.
        let repaid = ticks.min(MAX_CREDIT.saturating_sub(self.credit.banked));
        self.credit.banked += repaid;
        self.credit.owed = (self.credit.owed + ticks - repaid).min(MAX_OWED);
        self.credit.stall = (self.credit.stall + ticks).min(MAX_OWED);
        self.credit.settled = 0;
    }

    /// Ticks the server's own stall may have made the inputs being applied
    /// late, until the queue has caught up (0 normally). Lag compensation
    /// must not hold that delay against the client ([`super::lag::Link`]).
    pub fn stall(&self) -> u32 {
        self.credit.stall
    }

    /// Adds a packet of consecutive inputs starting at `first_seq`. Inputs
    /// already queued or applied are ignored, so redundant copies are harmless.
    pub fn receive(&mut self, first_seq: u32, inputs: &[PlayerInput]) {
        let newest = self
            .pending
            .back()
            .map_or(self.last_applied, |(seq, _)| *seq);
        for (offset, input) in inputs.iter().enumerate() {
            let Some(seq) = first_seq.checked_add(offset as u32) else {
                break;
            };
            if seq == 0 || seq <= newest {
                self.discarded += 1;
                continue;
            }
            self.pending.push_back((seq, *input));
        }
        while self.pending.len() > MAX_QUEUED {
            self.pending.pop_front();
            self.discarded += 1;
        }
    }

    /// Inputs to apply this tick, oldest first. Call exactly once per tick.
    pub fn take(&mut self) -> impl Iterator<Item = (u32, PlayerInput)> + '_ {
        self.trim();
        let credit = &mut self.credit;
        // Every tick pays for one input; a tick that applies none banks it.
        credit.banked = (credit.banked + 1).min(MAX_CREDIT + 1);
        let wanted: u32 = match self.pending.len() {
            0 => {
                self.starved += 1;
                0
            }
            1..=2 => 1,
            3..=5 => 2,
            _ => 3,
        };
        let count = wanted.min(credit.banked + credit.owed);
        if count < wanted {
            self.throttled += 1;
            self.standing += 1;
        } else {
            self.standing = 0;
        }
        // The server's own debt goes first: the bank is for the network.
        let owed = count.saturating_sub(1).min(credit.owed);
        credit.owed -= owed;
        credit.banked -= count - owed;
        credit.settled = if wanted <= 1 { credit.settled + 1 } else { 0 };
        if credit.settled >= SETTLED_TICKS {
            credit.owed = 0;
            credit.stall = 0;
        }
        let count = count as usize;
        if count > 0 {
            self.last_applied = self.pending[count - 1].0;
        }
        self.pending.drain(..count)
    }

    /// Skips the oldest input of a backlog that has stood too long, unless a
    /// button changes on it: a press must never be lost.
    fn trim(&mut self) {
        if self.standing < TRIM_AFTER {
            return;
        }
        if let (Some((_, oldest)), Some((_, next))) = (self.pending.front(), self.pending.get(1))
            && same_buttons(oldest, next)
        {
            self.pending.pop_front();
            self.skipped += 1;
        }
    }
}

/// Whether two inputs differ only in where they look and move, so skipping
/// the first loses no press.
fn same_buttons(a: &PlayerInput, b: &PlayerInput) -> bool {
    let buttons = |i: &PlayerInput| PlayerInput {
        wish: Default::default(),
        yaw: 0.0,
        pitch: 0.0,
        view_tick: None,
        ..*i
    };
    a.fire_aim.is_none()
        && a.switch_to.is_none()
        && a.pickup.is_none()
        && a.lunge.is_none()
        && buttons(a) == buttons(b)
}

/// Measures the ticks a server loses when it stalls: the engine runs a few
/// ticks to catch up and drops the rest, while clients keep playing. Only the
/// server's own clock goes in, so no client can fake a stall.
#[derive(Default)]
pub struct StallMeter {
    /// The time in seconds at which no tick had been lost, moved forward as
    /// losses are reported.
    origin: Option<f64>,
    ticks: u64,
    /// How many ticks the server was behind its clock on each recent tick.
    behind: VecDeque<f64>,
}

impl StallMeter {
    /// Ticks to look back over: the engine catches up with at most 8 a frame
    /// (`max_physics_steps_per_frame`), and only what is still missing after
    /// that is lost.
    const WINDOW: usize = 16;

    /// Call once per server tick with a monotonic clock in seconds. Returns
    /// the ticks found lost for good since the last call.
    pub fn on_tick(&mut self, now: f64) -> u32 {
        let rate = f64::from(super::TICK_RATE);
        let origin = self.origin.get_or_insert(now);
        self.ticks += 1;
        let mut behind = (now - *origin) * rate - self.ticks as f64;
        if behind < 0.0 {
            // Ticks may run a little early, never ahead: no balance builds up.
            *origin += behind / rate;
            behind = 0.0;
        }
        self.behind.push_back(behind);
        if self.behind.len() <= Self::WINDOW {
            return 0;
        }
        self.behind.pop_front();
        let lost = self.behind.iter().copied().fold(f64::INFINITY, f64::min);
        let lost = lost.floor() as u32;
        if lost > 0 {
            *origin += f64::from(lost) / rate;
            self.behind.clear();
        }
        lost
    }

    /// Starts over, for time that must not count (a paused local match).
    pub fn reset(&mut self) {
        *self = Self::default();
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn inputs(n: usize) -> Vec<PlayerInput> {
        (0..n)
            .map(|i| PlayerInput {
                yaw: i as f32,
                ..Default::default()
            })
            .collect()
    }

    #[test]
    fn redundant_copies_are_applied_once() {
        let mut q = InputQueue::default();
        q.receive(1, &inputs(3));
        q.receive(1, &inputs(4));
        let taken: Vec<u32> = q.take().map(|(s, _)| s).collect();
        assert_eq!(taken, vec![1, 2]);
        let taken: Vec<u32> = q.take().map(|(s, _)| s).collect();
        assert_eq!(taken, vec![3]);
        assert_eq!(q.last_applied(), 3);
        // A stale packet arriving late changes nothing.
        q.receive(1, &inputs(3));
        let taken: Vec<u32> = q.take().map(|(s, _)| s).collect();
        assert_eq!(taken, vec![4]);
        assert_eq!(q.take().count(), 0);
        assert_eq!(q.starved, 1);
        assert_eq!(q.last_applied(), 4);
    }

    #[test]
    fn a_backlog_drains_faster_than_real_time() {
        let mut q = InputQueue::default();
        q.receive(1, &inputs(8));
        let per_tick: Vec<usize> = (0..5).map(|_| q.take().count()).collect();
        assert_eq!(per_tick, vec![3, 2, 2, 1, 0]);
        assert_eq!(q.last_applied(), 8);
    }

    #[test]
    fn gaps_from_lost_packets_are_skipped() {
        let mut q = InputQueue::default();
        q.receive(1, &inputs(1));
        q.receive(5, &inputs(1));
        let taken: Vec<u32> = q.take().map(|(s, _)| s).collect();
        assert_eq!(taken, vec![1]);
        let taken: Vec<u32> = q.take().map(|(s, _)| s).collect();
        assert_eq!(taken, vec![5]);
    }

    #[test]
    fn inputs_faster_than_the_tick_rate_are_throttled() {
        // A tampered client sends two inputs per tick for ten seconds.
        let mut q = InputQueue::default();
        let mut seq = 1;
        let mut applied = 0;
        let ticks = 10 * crate::TICK_RATE;
        for _ in 0..ticks {
            q.receive(seq, &inputs(2));
            seq += 2;
            applied += q.take().count() as u32;
        }
        assert!(
            applied <= ticks + MAX_CREDIT + 1,
            "{applied} inputs in {ticks} ticks"
        );
        assert!(q.throttled > 0);
    }

    #[test]
    fn late_packets_are_drained_at_full_speed() {
        // An honest client at one input per tick whose packets stall for
        // 200 ms, then arrive together.
        let mut q = InputQueue::default();
        let mut seq = 1;
        for _ in 0..600 {
            q.receive(seq, &inputs(1));
            seq += 1;
            q.take().count();
        }
        for _ in 0..24 {
            assert_eq!(q.take().count(), 0, "starved during the stall");
        }
        q.receive(seq, &inputs(24));
        seq += 24;
        let mut ticks = 0;
        // Drained once the queue is back to the one or two inputs in flight.
        while q.len() > 2 {
            q.receive(seq, &inputs(1));
            seq += 1;
            q.take().count();
            ticks += 1;
            assert!(ticks < 40, "the backlog drains");
        }
        assert!(ticks <= 16, "drained in {ticks} ticks");
        assert_eq!(q.throttled, 0, "an honest client is never throttled");
    }

    #[test]
    fn flooding_is_capped() {
        let mut q = InputQueue::default();
        q.receive(1, &inputs(16));
        for start in (17..800).step_by(16) {
            q.receive(start, &inputs(16));
        }
        assert_eq!(q.len(), MAX_QUEUED);
        assert!(q.discarded > 0);
    }

    /// Plays an honest client at one input a tick against the queue, with
    /// `delivers(tick)` saying whether packets get through on that tick, and
    /// returns the queue after `ticks`.
    fn play(q: &mut InputQueue, seq: &mut u32, ticks: u32, delivers: impl Fn(u32) -> bool) -> u32 {
        let mut waiting = 0;
        let mut applied = 0;
        for tick in 0..ticks {
            waiting += 1;
            if delivers(tick) {
                q.receive(*seq, &inputs(waiting));
                *seq += waiting as u32;
                waiting = 0;
            }
            applied += q.take().count() as u32;
        }
        applied
    }

    /// The server stalls for `lost` ticks while the client keeps sending.
    fn server_stall(q: &mut InputQueue, seq: &mut u32, lost: u32) {
        q.receive(*seq, &inputs(lost as usize));
        *seq += lost;
    }

    #[test]
    fn a_server_stall_drains_within_a_second_and_loses_nothing() {
        for (lost, within) in [(24, 30), (72, 60), (240, 130)] {
            let mut q = InputQueue::default();
            let mut seq = 1;
            play(&mut q, &mut seq, 600, |_| true);
            let applied = q.last_applied();
            server_stall(&mut q, &mut seq, lost);
            // The stall is known a few ticks after the server runs again.
            let first = play(&mut q, &mut seq, StallMeter::WINDOW as u32, |_| true);
            q.owe(lost);
            assert_eq!(q.stall(), lost);
            let rest = play(&mut q, &mut seq, within - StallMeter::WINDOW as u32, |_| {
                true
            });
            assert!(q.len() <= 2, "{} left of {lost}", q.len());
            assert_eq!(q.skipped, 0, "a stall of {lost}");
            assert_eq!(q.last_applied() - applied, first + rest, "every input ran");
            // Stays drained, and the server owes nothing more.
            play(&mut q, &mut seq, 600, |_| true);
            assert!(q.len() <= 2);
            assert_eq!((q.credit.owed, q.stall()), (0, 0));
        }
    }

    #[test]
    fn server_stalls_over_and_over_never_build_a_backlog() {
        let mut q = InputQueue::default();
        let mut seq = 1;
        for _ in 0..40 {
            server_stall(&mut q, &mut seq, 40);
            q.owe(40);
            play(&mut q, &mut seq, 120, |_| true);
            assert!(q.len() <= 2, "{} waiting", q.len());
        }
        assert_eq!(q.skipped, 0);
    }

    #[test]
    fn an_outage_longer_than_the_bank_is_skipped_not_kept() {
        // Half a second of packets held up by the network, then delivered
        // together. A quarter second drains on the bank and the rest is
        // skipped, one input a tick.
        let mut q = InputQueue::default();
        let mut seq = 1;
        play(&mut q, &mut seq, 600, |_| true);
        let applied = play(&mut q, &mut seq, 60 + 90, |tick| tick >= 60);
        assert!(q.len() <= 3, "{} left", q.len());
        assert!(q.skipped >= 20, "{} skipped", q.skipped);
        assert!(applied <= 150 + MAX_CREDIT);
    }

    #[test]
    fn faked_stalls_gain_nothing_over_time() {
        // A lag switch: hold everything back for half a second, let it all go
        // at once, every second, sending 1.5 inputs a tick.
        let mut q = InputQueue::default();
        let mut seq = 1;
        let mut held = 0;
        let mut applied = 0;
        let ticks = 60 * crate::TICK_RATE;
        let mut worst = 0;
        let mut recent = VecDeque::new();
        for tick in 0..ticks {
            held += 1 + (tick % 2) as usize;
            if tick % 120 >= 60 {
                q.receive(seq, &inputs(held));
                seq += held as u32;
                held = 0;
            }
            let n = q.take().count() as u32;
            applied += n;
            recent.push_back(n);
            if recent.len() > 120 {
                recent.pop_front();
            }
            worst = worst.max(recent.iter().sum());
        }
        assert!(applied <= ticks + MAX_CREDIT + 1, "{applied} in {ticks}");
        assert!(worst <= 120 + MAX_CREDIT + 1, "{worst} inputs in a second");
        assert_eq!(q.stall(), 0, "only the server's clock makes a stall");
    }

    #[test]
    fn a_stall_leaves_the_bank_full_for_the_next() {
        // Every stall is measured only after the bank has paid for a while.
        let mut q = InputQueue::default();
        let mut seq = 1;
        for _ in 0..10 {
            server_stall(&mut q, &mut seq, 72);
            play(&mut q, &mut seq, StallMeter::WINDOW as u32, |_| true);
            q.owe(72);
            play(&mut q, &mut seq, 240, |_| true);
            assert_eq!((q.credit.owed, q.stall()), (0, 0), "the rest expired");
            assert!(q.credit.banked >= MAX_CREDIT - 2, "{}", q.credit.banked);
        }
        assert_eq!(q.skipped, 0);
    }

    #[test]
    fn server_stalls_do_not_speed_a_client_up() {
        // The server really stalls every second, and a tampered client sends
        // two inputs a tick through it all: it gets one for each tick of real
        // time, and the bank once.
        let mut q = InputQueue::default();
        let mut seq = 1;
        let (mut applied, mut time) = (0, 0);
        for tick in 0..60 * crate::TICK_RATE {
            let lost = if tick % 120 == 0 { 40 } else { 0 };
            q.owe(lost);
            time += 1 + lost;
            q.receive(seq, &inputs(2 * (1 + lost) as usize));
            seq += 2 * (1 + lost);
            applied += q.take().count() as u32;
        }
        assert!(applied <= time + MAX_CREDIT + 1, "{applied} in {time}");
    }

    #[test]
    fn what_a_client_does_not_need_expires() {
        // The client stalled along with the server (a local match on a busy
        // machine): it has no backlog, and may not save the credit up.
        let mut q = InputQueue::default();
        let mut seq = 1;
        play(&mut q, &mut seq, 60, |_| true);
        q.owe(MAX_OWED);
        for _ in 0..=SETTLED_TICKS {
            // The server reports its lost ticks every tick, 0 of them now.
            q.owe(0);
            play(&mut q, &mut seq, 1, |_| true);
        }
        assert_eq!((q.credit.owed, q.stall()), (0, 0));
    }

    #[test]
    fn a_fast_client_clock_costs_an_input_now_and_then() {
        // A client running one part in two hundred fast.
        let mut q = InputQueue::default();
        let mut seq = 1;
        let mut applied = 0;
        let ticks = 120 * crate::TICK_RATE;
        for tick in 0..ticks {
            let n = 1 + usize::from(tick % 200 == 0);
            q.receive(seq, &inputs(n));
            seq += n as u32;
            applied += q.take().count() as u32;
            assert!(q.len() <= 4, "{} waiting", q.len());
        }
        assert!(applied <= ticks + MAX_CREDIT + 1);
        assert!(q.skipped > 0);
    }

    #[test]
    fn skipping_never_loses_a_press() {
        let mut q = InputQueue::default();
        let mut seq = 1;
        let mut presses = 0;
        for tick in 0..1200u32 {
            // Two inputs a tick, with fire tapped for one input at a time.
            let pair = [tick % 10 == 0, false].map(|fire| PlayerInput {
                fire,
                ..Default::default()
            });
            q.receive(seq, &pair);
            seq += 2;
            presses += q.take().filter(|(_, i)| i.fire).count();
        }
        assert!(q.skipped > 500);
        let sent = (q.last_applied() as usize).div_ceil(20);
        assert!(presses + 1 >= sent, "{presses} of {sent} presses");
    }

    #[test]
    fn jitter_is_never_skipped() {
        // Packets arrive in clumps up to 50 ms late, for a minute.
        let mut q = InputQueue::default();
        let mut seq = 1;
        play(&mut q, &mut seq, 60 * crate::TICK_RATE, |tick| {
            tick % 7 == 0 || tick % 5 == 0
        });
        assert_eq!(q.skipped, 0);
        assert!(q.len() <= 7);
    }

    /// Ticks at the server's rate from `from`, `steps` a frame, for `ticks`.
    fn run(meter: &mut StallMeter, from: f64, steps: u32, ticks: u32) -> (f64, u32) {
        let mut now = from;
        let mut lost = 0;
        for i in 0..ticks {
            if i % steps == 0 {
                now += f64::from(steps) / f64::from(crate::TICK_RATE);
            }
            lost += meter.on_tick(now);
        }
        (now, lost)
    }

    #[test]
    fn a_healthy_server_loses_nothing() {
        for steps in 1..=8 {
            let mut meter = StallMeter::default();
            let (_, lost) = run(&mut meter, 5.0, steps, 12_000);
            assert_eq!(lost, 0, "{steps} ticks a frame");
        }
    }

    #[test]
    fn a_hitch_the_engine_catches_up_on_is_not_lost() {
        let mut meter = StallMeter::default();
        let (now, _) = run(&mut meter, 0.0, 1, 600);
        // 50 ms late, then six ticks in one frame.
        let late = now + 0.05;
        let mut lost = 0;
        for _ in 0..6 {
            lost += meter.on_tick(late);
        }
        lost += run(&mut meter, late, 1, 600).1;
        assert_eq!(lost, 0);
    }

    #[test]
    fn a_stall_counts_the_ticks_dropped() {
        for seconds in [0.2, 0.6, 2.0] {
            let mut meter = StallMeter::default();
            let (now, _) = run(&mut meter, 0.0, 1, 600);
            // The engine catches up eight ticks and drops the rest.
            let late = now + seconds;
            let mut lost = 0;
            for _ in 0..8 {
                lost += meter.on_tick(late);
            }
            lost += run(&mut meter, late, 1, 600).1;
            let missing = (seconds * f64::from(crate::TICK_RATE)) as u32 - 8;
            assert!(lost.abs_diff(missing) <= 1, "{lost} of {missing}");
        }
    }

    #[test]
    fn a_server_that_cannot_keep_up_owes_what_it_drops() {
        // Eight ticks a frame at ten frames a second: a third is lost.
        let mut meter = StallMeter::default();
        let mut lost = 0;
        for frame in 0..100 {
            for _ in 0..8 {
                lost += meter.on_tick(f64::from(frame) * 0.1);
            }
        }
        assert!((360..=400).contains(&lost), "{lost} of 400");
    }
}
