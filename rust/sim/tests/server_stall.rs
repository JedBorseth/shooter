//! A server that freezes, with the network and the clocks as uneven as a busy
//! machine makes them: every input an honest client plays is still run, in
//! order, whatever the seed (docs/netcode.md, "Stalls"). `server_stall_test.gd`
//! checks the same with real processes and ENet.

use shooter_sim::net::conditioner::{LinkConditioner, LinkSettings};
use shooter_sim::net::input_queue::{InputQueue, StallMeter};
use shooter_sim::net::protocol::MAX_INPUTS_PER_PACKET;
use shooter_sim::player::PlayerInput;
use shooter_sim::rng;

const TICK: f64 = 1.0 / shooter_sim::TICK_RATE as f64;
/// `max_physics_steps_per_frame`: the engine drops the ticks beyond it.
const STEPS_PER_FRAME: u32 = 8;

/// Seeded draws.
struct Draws(u32, u32);

impl Draws {
    fn between(&mut self, low: f64, high: f64) -> f64 {
        self.1 += 1;
        low + (high - low) * f64::from(rng::unit(self.0, self.1))
    }
}

/// ENet's packet throttle: how it drops unreliable packets it is asked to send
/// (`enet_protocol_check_outgoing_commands`), at a throttle of 0 to 32.
struct Throttle {
    level: u32,
    counter: u32,
}

impl Throttle {
    fn sends(&mut self) -> bool {
        self.counter = (self.counter + 7) % 32;
        self.counter <= self.level
    }
}

struct Report {
    /// Inputs the server never ran.
    lost: u32,
    /// Of those, skipped by the queue to clear a backlog.
    skipped: u32,
    /// The longest a backlog stood after a freeze, in seconds.
    longest_drain: f64,
}

/// Ten freezes of 0.1 to 2 s, each with a second hitch while the backlog
/// drains, on a machine that also pauses both ends for up to 0.1 s now and
/// then. `throttle` is how much ENet lets the client send for two seconds
/// after each freeze (32 all of it).
fn play(seed: u32, throttle: u32) -> Report {
    let mut draws = Draws(seed, 0);
    let settings = LinkSettings {
        latency: draws.between(0.030, 0.080) as f32,
        jitter: draws.between(0.0, 0.020) as f32,
        loss: 0.02,
    };
    let mut up = LinkConditioner::new(settings, seed ^ 0x5bd1);
    let mut down = LinkConditioner::new(settings, seed ^ 0x9e37);
    let mut queue = InputQueue::default();
    let mut meter = StallMeter::default();
    let mut enet = Throttle {
        level: 32,
        counter: 0,
    };

    // When the server does not run: from, to.
    let mut frozen = Vec::new();
    let mut at = 2.0;
    for _ in 0..10 {
        let until = at + draws.between(0.1, 2.0);
        let again = until + draws.between(0.02, 0.6);
        frozen.push((at, until));
        frozen.push((again, again + draws.between(0.02, 0.25)));
        at = until + draws.between(2.5, 4.0);
    }

    let (mut sent, mut acked) = (0u32, 0u32);
    let (mut ticks, mut applied, mut lost) = (0u32, 0u32, 0u32);
    let mut report = Report {
        lost: 0,
        skipped: 0,
        longest_drain: 0.0,
    };
    let (mut next_frame, mut last_frame, mut owing) = (0.0, 0.0, 0.0);
    let mut drain_from = None;
    let (mut client_tick, mut busy_until) = (0u32, 0.0f64);
    while f64::from(client_tick) * TICK < at {
        client_tick += 1;
        let now = f64::from(client_tick) * TICK;
        // The client: one input a tick, sent with the unacknowledged ones
        // before it.
        for ack in down.receive(now) {
            acked = acked.max(u32::from_le_bytes(ack.try_into().unwrap()));
        }
        sent += 1;
        let first = (acked + 1).max((sent + 1).saturating_sub(MAX_INPUTS_PER_PACKET as u32));
        let mut packet = first.to_le_bytes().to_vec();
        packet.extend(sent.to_le_bytes());
        let thawed = frozen
            .iter()
            .step_by(2)
            .any(|(_, until)| (*until..until + 2.0).contains(&now));
        enet.level = if thawed { throttle } else { 32 };
        // A paused client catches up with several ticks at once.
        if now > busy_until && draws.between(0.0, 1.0) < 0.02 {
            busy_until = now + draws.between(0.0, 8.0) * TICK;
        }
        if enet.sends() {
            up.send(now.max(busy_until), packet);
        }

        // The server's frames until then, 7 ms apart and now and then late.
        while next_frame <= now {
            let frame: f64 = next_frame;
            owing += (frame - last_frame) / TICK;
            last_frame = frame;
            let steps = (owing as u32).min(STEPS_PER_FRAME);
            owing = owing.fract();
            for _ in 0..steps {
                for packet in up.receive(frame) {
                    let word = |i: usize| u32::from_le_bytes(packet[i..i + 4].try_into().unwrap());
                    let count = (word(4) + 1 - word(0)) as usize;
                    queue.receive(word(0), &vec![PlayerInput::default(); count]);
                }
                queue.owe(meter.on_tick(frame));
                for (seq, _) in queue.take() {
                    lost += seq - applied - 1;
                    applied = seq;
                }
                ticks += 1;
                if ticks.is_multiple_of(2) {
                    down.send(frame, applied.to_le_bytes().to_vec());
                }
                if queue.len() > 8 {
                    let from = *drain_from.get_or_insert(frame);
                    report.longest_drain = report.longest_drain.max(frame - from);
                } else {
                    drain_from = None;
                }
            }
            let late = draws.between(0.0, 1.0) < 0.05;
            next_frame = frame + draws.between(0.004, if late { 0.100 } else { 0.010 });
            if let Some((_, until)) = frozen.iter().find(|(a, b)| (*a..*b).contains(&next_frame)) {
                next_frame = *until;
            }
        }
    }
    report.lost = lost;
    report.skipped = queue.skipped;
    report
}

/// More seeds with `STALL_SEEDS=5000 cargo test --release`.
fn seeds() -> u32 {
    std::env::var("STALL_SEEDS").map_or(200, |n| n.parse().expect("a number of seeds"))
}

#[test]
fn a_frozen_server_never_costs_an_input() {
    let mut failed = Vec::new();
    let mut longest = 0.0f64;
    for seed in 0..seeds() {
        let report = play(seed, 32);
        longest = longest.max(report.longest_drain);
        if report.lost > 0 {
            failed.push((seed, report.lost, report.skipped));
        }
    }
    println!("longest drain {longest:.2} s");
    assert!(
        failed.is_empty(),
        "{} of {} seeds lost inputs (seed, lost, skipped): {:?}",
        failed.len(),
        seeds(),
        &failed[..failed.len().min(10)]
    );
    assert!(longest < 2.0, "a backlog stood for {longest:.2} s");
}

/// Why `transport` turns ENet's throttle off: it reads a freeze as congestion
/// and holds back up to 31 packets in 32, more than the inputs each repeats.
#[test]
fn enets_throttle_would_lose_inputs() {
    for seed in 0..50 {
        let report = play(seed, 0);
        assert!(report.lost > 0 && report.skipped == 0, "seed {seed}");
    }
}
