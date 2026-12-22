//! Local recap of the current objective, not another scoring or victory system.
//! Only consume the viewer's credited ticks. Save partial work, including a
//! stoppage in progress, so a quick-load cannot shorten the apparent break.
use empire_contracts::generated::SIM_TPS;
use serde::{Deserialize, Serialize};

#[derive(Copy, Clone, Debug, PartialEq, Eq, Default, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct WatchScore {
    pub best: u32,
    pub stops: u32,
    pub recoveries: u32,
    pub idle: u32,
    pub partial: bool,
}

#[derive(Copy, Clone, Debug, Default, Serialize, Deserialize)]
pub(super) struct Watch {
    pub score: WatchScore,
    pub post: Option<[i32; 2]>,
    phase: u32,
    credit: u32,
    streak: u32,
    stopped: Option<u32>,
    last: Option<u32>,
}

#[derive(Debug, PartialEq, Eq)]
pub(super) enum Change {
    Halt,
    Resumed(u32),
}

impl Watch {
    pub fn sample(&mut self, tick: u32, phase: u32, credit: u32, route: bool) -> Option<Change> {
        if self.last == Some(tick) {
            return None;
        }
        if self.phase != phase || self.last.is_none_or(|t| t.checked_add(1) != Some(tick)) {
            *self = Self {
                phase,
                ..Default::default()
            };
            // A pre-feature save may already be halfway through this objective.
            // Do not imply that the intervening history was observed.
            self.score.partial = tick > phase.saturating_add(1);
        }
        self.last = Some(tick);
        let advanced = credit > self.credit;
        let was_running = self.credit > 0;
        self.credit = credit;
        if advanced {
            self.streak = if route {
                self.streak.saturating_add(1)
            } else {
                credit
            };
            self.score.best = self.score.best.max(self.streak);
            let start = self.stopped.take()?;
            let gap = tick.saturating_sub(start);
            if !route || gap >= SIM_TPS {
                self.score.recoveries = self.score.recoveries.saturating_add(1);
                return Some(Change::Resumed(gap));
            }
            return None;
        }
        if !was_running && self.stopped.is_none() {
            return None; // Mobilisation before the first credited tick.
        }
        self.streak = 0;
        let start = *self.stopped.get_or_insert(tick);
        self.score.idle = self.score.idle.saturating_add(1);
        // A flag actually resets at the first miss. For additive escort work,
        // a formation shuffling briefly should not flood the chronicle.
        if tick.saturating_sub(start) == if route { SIM_TPS - 1 } else { 0 } {
            self.score.stops = self.score.stops.saturating_add(1);
            return Some(Change::Halt);
        }
        None
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn stopped_convoy_survives_roundtrip_without_a_second_alarm() {
        let mut w = Watch::default();
        let rate = SIM_TPS;
        for t in 0..=rate {
            w.sample(t, 0, t, true);
        }
        for t in rate + 1..=2 * rate {
            let seen = w.sample(t, 0, rate, true);
            assert_eq!(seen, (t == 2 * rate).then_some(Change::Halt));
        }
        let mut w: Watch = serde_json::from_value(serde_json::to_value(w).unwrap()).unwrap();
        assert_eq!(w.sample(2 * rate, 0, rate, true), None);
        assert_eq!(
            w.sample(2 * rate + 1, 0, rate + 1, true),
            Some(Change::Resumed(rate))
        );
        assert_eq!(
            w.score,
            WatchScore {
                best: rate,
                stops: 1,
                recoveries: 1,
                idle: rate,
                partial: false
            }
        );
    }

    #[test]
    fn no_credit_before_arrival_and_the_second_objective_has_its_own_clock() {
        let mut w = Watch::default();
        for tick in 0_u32..=250 {
            w.sample(tick, 0, tick.saturating_sub(200), false);
        }
        assert_eq!(w.score.best, 50);
        w.sample(251, 251, 0, false);
        assert_eq!(w.score, WatchScore::default());
        w.sample(252, 251, 1, false);
        assert_eq!(w.sample(253, 251, 0, false), Some(Change::Halt));
        assert_eq!(w.sample(254, 251, 1, false), Some(Change::Resumed(1)));
        assert_eq!(w.score.best, 1);
        assert_eq!(w.score.recoveries, 1);
        w.sample(600, 251, 45, false);
        assert!(w.score.partial);
    }
}
