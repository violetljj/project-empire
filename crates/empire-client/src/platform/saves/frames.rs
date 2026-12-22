//! Opt-in, monotonic main-thread gaps overlapping an actual archive write.
//! These are Bevy Update intervals, not timings from the graphics driver.
use std::{
    collections::VecDeque,
    time::{Duration, Instant},
};

use empire_client_core::HostRuntime;

pub(in crate::platform) struct Frames {
    enabled: bool,
    revision: u64,
    seen: Option<Instant>,
    times: VecDeque<Instant>,
}

impl Default for Frames {
    fn default() -> Self {
        Self {
            enabled: ["EMPIRE_MATCH_PROBE", "EMPIRE_PROBE_TRACE"]
                .into_iter()
                .any(|key| std::env::var(key).as_deref() == Ok("1")),
            revision: 0,
            seen: None,
            times: VecDeque::new(),
        }
    }
}

impl Frames {
    pub(super) fn record(&mut self, host: &HostRuntime, reset: bool) {
        if !self.enabled {
            return;
        }
        if reset {
            self.revision = 0;
            self.seen = None;
            self.times.clear();
        }
        let revision = host.archive_revision();
        let current = if self.revision != revision {
            host.archive_status().write
        } else {
            None
        };
        self.revision = revision;
        let now = Instant::now();
        self.times.push_back(now);
        // Bound both unthrottled clients and very long sessions. Expose
        // truncation rather than presenting a late fragment as a full save.
        while self.times.len() > 2048
            || self
                .times
                .front()
                .is_some_and(|first| now.duration_since(*first) > Duration::from_secs(8))
        {
            self.times.pop_front();
        }
        let Some(write) = current else {
            return;
        };
        if self.seen == Some(write.completed_at) {
            return;
        }
        self.seen = Some(write.completed_at);
        let gaps = intervals(&self.times, write.captured_at, write.completed_at);
        let full = self
            .times
            .front()
            .is_some_and(|first| *first <= write.captured_at)
            && now >= write.completed_at;
        let sample = serde_json::json!({
            "write": write,
            "fullWindow": full,
            "updateIntervals": gaps.len(),
            "longestUpdateUs": gaps.iter().max(),
            "over50ms": gaps.iter().filter(|&&us| us > 50_000).count(),
        });
        println!("EMPIRE_ARCHIVE_FRAME {sample}");
    }
}

fn intervals(times: &VecDeque<Instant>, start: Instant, end: Instant) -> Vec<u128> {
    times
        .iter()
        .zip(times.iter().skip(1))
        .filter(|&(&a, &b)| b >= start && a <= end)
        .map(|(&a, &b)| b.duration_since(a).as_micros())
        .collect()
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn archive_gaps_include_a_whole_stalled_frame_but_not_a_previous_hitch() {
        let at = Instant::now();
        let time = |ms| at + Duration::from_millis(ms);
        let times = [0, 300, 314, 390, 404, 604].map(time).into();
        assert_eq!(intervals(&times, time(320), time(380)), [76_000]);
        assert_eq!(
            intervals(&times, time(310), time(395)),
            [14_000, 76_000, 14_000]
        );
    }
}
