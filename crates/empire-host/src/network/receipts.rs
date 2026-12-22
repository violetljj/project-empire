//! Delivery is not a simulation result. Track only local, uncommitted inputs,
//! by relay turn and author. Replay is evidence, never a reason to retransmit.

use std::{collections::BTreeMap, time::Instant};

use empire_contracts::generated::{LockstepTurnBundle, MatchPauseReason, SimCommand};

use super::SharedLanStatus;

/// Count actual acknowledged batches and reported frames independently.
/// Several turns can land before one WebView paint, so never extrapolate
/// from confirmed command count to a number of visible frames.
#[derive(Clone, Debug, Default, PartialEq, serde::Serialize)]
#[serde(rename_all = "camelCase")]
struct Tail {
    samples: u64,
    over_half_second: u64,
    over_second: u64,
    max_ms: u64,
}

impl Tail {
    fn observe(&mut self, ms: u64) {
        self.samples += 1;
        self.over_half_second += u64::from(ms > 500);
        self.over_second += u64::from(ms > 1000);
        self.max_ms = self.max_ms.max(ms);
    }
}

#[derive(Clone, Debug, Default, PartialEq, serde::Serialize)]
#[serde(rename_all = "camelCase")]
pub(super) struct Delivery {
    pub(super) pending: usize,
    pub(super) confirmed: u64,
    pub(super) expired: u64,
    pub(super) uncertain: u64,
    pub(super) merged: u64,
    kind: Option<&'static str>,
    ack_ms: Option<u64>,
    hud_frame_ms: Option<u64>,
    sync_tail: Tail,
    hud_tail: Tail,
    rtt_tail: Tail,
    turn_tail: Tail,
    tick: Option<u32>,
    #[serde(skip)]
    ack_at: Option<Instant>,
    #[serde(skip)]
    last_turn: Option<Instant>,
    #[serde(skip)]
    on_hold: bool,
}

fn elapsed(at: Instant) -> u64 {
    at.elapsed().as_millis().min(u128::from(u64::MAX)) as u64
}

impl Delivery {
    pub(super) fn heartbeat(&mut self, rtt_ms: Option<u32>) {
        if let Some(ms) = rtt_ms {
            self.rtt_tail.observe(u64::from(ms));
        }
    }

    /// A deliberate hold does not measure a missed deadline. A reconnect
    /// does: keep the last live turn, never insert catch-up history samples.
    pub(super) fn control(&mut self, paused: bool, reason: Option<MatchPauseReason>) {
        self.on_hold = paused && reason != Some(MatchPauseReason::Reconnect);
        if self.on_hold {
            self.last_turn = None;
        }
    }

    /// Record actual applied-turn spacing (transport + local processing).
    /// Publish long gaps immediately. Normal samples ride the next heartbeat,
    /// command receipt or room update rather than redrawing the HUD each turn.
    pub(super) fn applied(&mut self, now: Instant) -> bool {
        if self.on_hold {
            return false;
        }
        let Some(previous) = self.last_turn.replace(now) else {
            return false;
        };
        let ms = now
            .duration_since(previous)
            .as_millis()
            .min(u128::from(u64::MAX)) as u64;
        self.turn_tail.observe(ms);
        ms > 500
    }

    pub(super) fn painted(&mut self, confirmed: u64) {
        if self.confirmed == confirmed
            && self.hud_frame_ms.is_none()
            && let Some(ms) = self.ack_at.map(elapsed)
        {
            self.hud_frame_ms = Some(ms);
            self.hud_tail.observe(ms);
        }
    }
}

struct Batch {
    issued: Instant,
    commands: Vec<SimCommand>,
}

#[derive(Default)]
pub(super) struct Receipts(BTreeMap<u32, Batch>);

impl Receipts {
    // Coalesce only exact, non-stackable actions. Repeated training, spot
    // trading, path orders and shift queues are intentional and remain legal.
    pub(super) fn redundant(&self, command: &SimCommand) -> bool {
        matches!(
            command,
            SimCommand::Build { .. }
                | SimCommand::CancelTrain { .. }
                | SimCommand::Research { .. }
                | SimCommand::AdvanceAge { .. }
                | SimCommand::RespondTerms { .. }
                | SimCommand::Resign { .. }
        ) && self
            .0
            .values()
            .any(|batch| batch.commands.contains(command))
    }

    pub(super) fn enqueue(
        &mut self,
        turn: u32,
        command: SimCommand,
        issued: Instant,
        status: &SharedLanStatus,
    ) {
        status.change(|status| {
            let delivery = &mut status.live.delivery;
            delivery.pending += 1;
            delivery.kind = Some(command.wire_type());
        });
        self.0
            .entry(turn)
            .or_insert_with(|| Batch {
                issued,
                commands: Vec::new(),
            })
            .commands
            .push(command);
    }

    pub(super) fn commit(&mut self, bundle: &LockstepTurnBundle, status: &SharedLanStatus) {
        let Some(batch) = self.0.remove(&bundle.turn) else {
            return;
        };
        status.change(|status| {
            let commands = bundle
                .commands
                .iter()
                .filter(|entry| entry.client_id.as_deref() == Some(&status.you))
                .map(|entry| &entry.command);
            let count = batch.commands.len();
            let delivery = &mut status.live.delivery;
            delivery.pending -= count;
            if commands.eq(batch.commands.iter()) {
                delivery.confirmed += count as u64;
                let ms = elapsed(batch.issued);
                delivery.ack_ms = Some(ms);
                delivery.sync_tail.observe(ms);
                delivery.ack_at = Some(Instant::now());
                delivery.hud_frame_ms = None;
                delivery.tick = Some(bundle.start_tick);
            } else {
                // A committed turn is conclusive. A look-alike command from
                // a co-ruler never acknowledges this client.
                delivery.expired += count as u64;
            }
        });
    }

    pub(super) fn clear(&mut self, status: &SharedLanStatus, definitive: bool) {
        self.0.clear();
        status.change(|status| {
            let delivery = &mut status.live.delivery;
            if definitive {
                delivery.expired += delivery.pending as u64;
            } else {
                delivery.uncertain += delivery.pending as u64;
            }
            delivery.pending = 0;
        });
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::network::LanStatus;
    use empire_contracts::generated::LockstepCommand;
    use serde_json::json;

    fn status() -> SharedLanStatus {
        SharedLanStatus::new(LanStatus {
            room: serde_json::from_value(json!({
                "roomCode":"SECRET","hostClientId":"me","phase":"playing",
                "config":{"seed":1000},"seats":[]
            }))
            .unwrap(),
            you: "me".into(),
            your_seat: 0,
            connected: true,
            issue: None,
            live: Default::default(),
        })
    }

    #[test]
    fn committed_history_reconciles_the_correct_author_and_turn_exactly_once() {
        let state = status();
        let mut track = Receipts::default();
        let order = SimCommand::Train {
            player_id: 0,
            queued: None,
            building_id: 90041,
            unit_def_id: "soldier".into(),
            count: 1,
        };
        for turn in 3..=5 {
            track.enqueue(turn, order.clone(), Instant::now(), &state);
        }
        assert!(!track.redundant(&order));
        for (turn, author) in [(3, "other"), (4, "me"), (4, "me")] {
            track.commit(
                &LockstepTurnBundle {
                    turn,
                    start_tick: turn * 3,
                    ticks: Some(3),
                    commands: vec![LockstepCommand {
                        client_id: Some(author.into()),
                        command: order.clone(),
                    }],
                },
                &state,
            );
        }
        let mut d = state.snapshot().live.delivery;
        assert_eq!((d.confirmed, d.expired, d.pending), (1, 1, 1));
        assert_eq!(d.tick, Some(12));
        d.painted(0);
        assert!(d.hud_frame_ms.is_none());
        d.painted(1);
        assert!(d.hud_frame_ms.is_some());
        d.painted(1);
        assert_eq!((d.sync_tail.samples, d.hud_tail.samples), (1, 1));
        track.clear(&state, false);
        let d = state.snapshot().live.delivery;
        assert_eq!((d.uncertain, d.expired, d.pending), (1, 1, 0));
        assert!(!serde_json::to_string(&d).unwrap().contains("90041"));
    }

    #[test]
    fn late_batches_use_strict_thresholds_and_keep_the_worst_sample() {
        let mut tail = Tail::default();
        for ms in [500, 501, 1000, 1250, 12] {
            tail.observe(ms);
        }
        assert_eq!((tail.samples, tail.max_ms), (5, 1250));
        assert_eq!((tail.over_half_second, tail.over_second), (3, 1));
    }

    #[test]
    fn live_turns_span_reconnect_but_not_opening_or_manual_hold() {
        use std::time::Duration;

        let mut d = Delivery::default();
        let origin = Instant::now();
        let turn = |ms| origin + Duration::from_millis(ms);
        // No samples at startup or when a heartbeat value has been cleared.
        d.heartbeat(None);
        assert!(!d.applied(turn(30_000)));
        assert!(!d.applied(turn(30_500)));
        d.heartbeat(Some(501));
        d.control(true, Some(MatchPauseReason::Reconnect));
        d.control(false, None);
        assert!(d.applied(turn(33_001)));
        d.control(true, Some(MatchPauseReason::Host));
        assert!(!d.applied(turn(33_200)));
        d.heartbeat(Some(32));
        d.control(false, None);
        assert!(!d.applied(turn(90_000)));
        assert!(!d.applied(turn(90_150)));
        let published = serde_json::to_value(&d).unwrap();
        assert_eq!(
            published["turnTail"],
            json!({"samples":3,"maxMs":2501,"overHalfSecond":1,"overSecond":1})
        );
        assert_eq!(
            published["rttTail"],
            json!({"samples":2,"maxMs":501,"overHalfSecond":1,"overSecond":0})
        );
        assert!(published.get("lastTurn").is_none());
        assert!(d.ack_ms.is_none());
    }

    #[test]
    fn duplicate_nonstackable_order_is_pending_only_until_the_reclaim_boundary() {
        let state = status();
        let mut track = Receipts::default();
        let research = SimCommand::Research {
            player_id: 0,
            queued: None,
            building_id: 5,
            tech_id: "wheel".into(),
        };
        track.enqueue(2, research.clone(), Instant::now(), &state);
        assert!(track.redundant(&research));
        track.clear(&state, true);
        assert!(!track.redundant(&research));
        let d = state.snapshot().live.delivery;
        assert_eq!((d.pending, d.expired, d.uncertain), (0, 1, 0));
    }
}
