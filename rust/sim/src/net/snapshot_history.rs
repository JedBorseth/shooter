//! Recent snapshots by tick, used as delta-compression baselines.
//!
//! The server keeps every player's view for the last second of ticks; a client
//! keeps the remote players of each snapshot it received. When a client
//! acknowledges tick T, the server encodes against its record for T and the
//! client decodes against its own copy of T, so both sides agree on the baseline.
//! Each entry also keeps players' own full states: the server every
//! player's, a client its own, so own states are delta-encoded the same way.

use std::collections::VecDeque;

use super::Tick;
use super::protocol::{PlayerView, Predicted};

/// About a second of 60 Hz snapshots. An older acknowledgement falls back to a full snapshot.
pub const HISTORY_TICKS: usize = 64;

#[derive(Default)]
pub struct SnapshotHistory {
    entries: VecDeque<(Tick, Vec<PlayerView>)>,
    /// Own states by tick, beside `entries` (sorted the same way).
    owns: VecDeque<(Tick, Vec<(u8, Predicted)>)>,
}

impl SnapshotHistory {
    /// Records a snapshot's players and the own states sent with it.
    pub fn insert_with_own(
        &mut self,
        tick: Tick,
        players: Vec<PlayerView>,
        owns: Vec<(u8, Predicted)>,
    ) {
        self.insert(tick, players);
        if self.owns.back().is_some_and(|(t, _)| *t >= tick) {
            let index = self.owns.partition_point(|(t, _)| *t < tick);
            if self.owns.get(index).is_some_and(|(t, _)| *t == tick) {
                return;
            }
            self.owns.insert(index, (tick, owns));
        } else {
            self.owns.push_back((tick, owns));
        }
        while self.owns.len() > HISTORY_TICKS {
            self.owns.pop_front();
        }
    }

    /// Player `id`'s own state as sent with the snapshot for `tick`.
    pub fn own(&self, tick: Tick, id: u8) -> Option<&Predicted> {
        let index = self.owns.partition_point(|(t, _)| *t < tick);
        let (t, owns) = self.owns.get(index)?;
        if *t != tick {
            return None;
        }
        owns.iter().find(|(i, _)| *i == id).map(|(_, p)| p)
    }

    pub fn insert(&mut self, tick: Tick, players: Vec<PlayerView>) {
        if self.entries.back().is_some_and(|(t, _)| *t >= tick) {
            // Out of order: insert in place to keep the list sorted.
            let index = self.entries.partition_point(|(t, _)| *t < tick);
            if self.entries.get(index).is_some_and(|(t, _)| *t == tick) {
                return;
            }
            self.entries.insert(index, (tick, players));
        } else {
            self.entries.push_back((tick, players));
        }
        while self.entries.len() > HISTORY_TICKS {
            self.entries.pop_front();
        }
    }

    pub fn get(&self, tick: Tick) -> Option<&[PlayerView]> {
        let index = self.entries.partition_point(|(t, _)| *t < tick);
        self.entries
            .get(index)
            .filter(|(t, _)| *t == tick)
            .map(|(_, players)| players.as_slice())
    }

    pub fn newest_tick(&self) -> Option<Tick> {
        self.entries.back().map(|(t, _)| *t)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn view(id: u8) -> Vec<PlayerView> {
        vec![PlayerView {
            id,
            ..Default::default()
        }]
    }

    #[test]
    fn keeps_a_second_of_snapshots() {
        let mut h = SnapshotHistory::default();
        for tick in 0..100 {
            h.insert(tick, view(tick as u8));
        }
        assert!(h.get(10).is_none());
        assert_eq!(h.get(99).unwrap()[0].id, 99);
        assert_eq!(h.get(36).unwrap()[0].id, 36);
        assert!(h.get(35).is_none());
        h.insert(50, view(0));
        assert_eq!(h.get(50).unwrap()[0].id, 50, "duplicates are ignored");
        assert_eq!(h.newest_tick(), Some(99));
    }

    #[test]
    fn keeps_own_states_by_tick_and_player() {
        let mut h = SnapshotHistory::default();
        for tick in 0..100 {
            let own = Predicted {
                state: crate::player::PlayerState::default(),
                position: glam::Vec3::new(tick as f32, 0.0, 0.0),
                on_floor: true,
            };
            h.insert_with_own(tick, view(1), vec![(3, own)]);
        }
        assert_eq!(h.own(99, 3).unwrap().position.x, 99.0);
        assert_eq!(h.own(40, 3).unwrap().position.x, 40.0);
        assert!(h.own(40, 4).is_none());
        assert!(h.own(10, 3).is_none());
        assert_eq!(h.get(40).unwrap()[0].id, 1);
    }

    /// A client frozen for `stall` seconds, behind a link that jitters by
    /// `jitter` seconds: how many of the server's snapshots were newer than
    /// all it had on arrival, how many were built on one it no longer had, and
    /// how many were both.
    fn stalled_client(stall: f64, jitter: f32, seed: u32) -> (u32, u32, u32) {
        use crate::net::conditioner::{LinkConditioner, LinkSettings};
        let link = LinkSettings {
            latency: 0.04,
            jitter,
            loss: 0.02,
        };
        let mut down = LinkConditioner::new(link, seed);
        let mut up = LinkConditioner::new(link, seed + 1);
        let (mut server, mut client) = (SnapshotHistory::default(), SnapshotHistory::default());
        let (mut ack, mut waiting) = (None::<Tick>, Vec::new());
        let (mut newest, mut lost, mut lost_newest) = (0, 0, 0);
        for tick in 1..1200 {
            let now = f64::from(tick) / 60.0;
            for bytes in up.receive(now) {
                ack = ack.max(Some(Tick::from_le_bytes(bytes[..4].try_into().unwrap())));
            }
            server.insert(tick, view(0));
            let base = ack.filter(|t| server.get(*t).is_some()).unwrap_or(0);
            let packet = [tick.to_le_bytes(), base.to_le_bytes()].concat();
            waiting.push(packet);
            // Frozen, the client takes nothing off the socket and sends nothing.
            if now > 5.0 && now < 5.0 + stall {
                continue;
            }
            for packet in waiting.drain(..) {
                down.send(now, packet);
            }
            for bytes in down.receive(now) {
                let word = |at: usize| Tick::from_le_bytes(bytes[at..at + 4].try_into().unwrap());
                let (tick, base) = (word(0), word(4));
                let is_newest = client.newest_tick().is_none_or(|n| tick > n);
                if base != 0 && client.get(base).is_none() {
                    lost += 1;
                    lost_newest += u32::from(is_newest);
                    continue;
                }
                newest += u32::from(is_newest);
                client.insert(tick, view(0));
            }
            if let Some(newest) = client.newest_tick() {
                up.send(now, newest.to_le_bytes().to_vec());
            }
        }
        (newest, lost, lost_newest)
    }

    #[test]
    fn only_a_snapshot_already_out_of_date_can_lose_its_baseline() {
        let mut late = 0;
        for stall in [0.0, 0.3, 0.8, 1.0, 1.2, 2.0, 5.0] {
            for jitter in [0.0, 0.015, 0.06] {
                for seed in 0..10 {
                    let (_, lost, lost_newest) = stalled_client(stall, jitter, seed * 2 + 1);
                    // To drop a baseline the client must hold 64 snapshots
                    // newer than it, and the server never builds on one 64
                    // back, so one of them is newer than the snapshot lost.
                    assert_eq!(lost_newest, 0, "{stall} s stall, {jitter} s jitter");
                    // In order, or without a stall, none is lost at all.
                    if stall < 0.9 || jitter == 0.0 {
                        assert_eq!(lost, 0, "{stall} s stall, {jitter} s jitter");
                    }
                    late += lost;
                }
            }
        }
        assert!(late > 0, "a long stall behind a jittery link loses some");
    }
}
