//! Opt-in 75-second measurement window. No per-frame collections during normal play.
use std::collections::BTreeMap;
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

use serde_json::json;

use crate::voices::Voices;

pub(crate) struct MainWindow {
    pub start_tick: u32,
    pub end_tick: u32,
    pub start_epoch_ms: u128,
    start: Instant,
    elapsed: Duration,
    times: Vec<Duration>,
    dropped: usize,
}

impl MainWindow {
    pub fn new(tick: u32, start: Instant) -> Self {
        Self {
            start_tick: tick,
            end_tick: tick,
            start_epoch_ms: SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap_or_default()
                .as_millis(),
            start,
            elapsed: Duration::ZERO,
            times: Vec::with_capacity(16_384),
            dropped: 0,
        }
    }

    pub fn frame(&mut self, tick: u32, start: Instant, dropped: bool) -> bool {
        let end = Instant::now();
        self.times.push(end.duration_since(start));
        self.dropped += usize::from(dropped);
        self.elapsed = end.duration_since(self.start);
        self.end_tick = tick;
        self.elapsed >= Duration::from_secs(75)
    }
}

#[derive(Default)]
pub(crate) struct ControlWindow {
    pub counts: BTreeMap<String, u64>,
    pub times: Vec<Duration>,
}

impl ControlWindow {
    pub fn event(&mut self, id: &str) {
        if let Some(count) = self.counts.get_mut(id) {
            *count += 1;
        } else {
            self.counts.insert(id.to_owned(), 1);
        }
    }

    pub fn report(&mut self, mut main: MainWindow, voices: &Voices) {
        let (p50, p99, max) = percentiles(&mut main.times);
        let (worker50, worker99, _) = percentiles(&mut self.times);
        let counts: BTreeMap<_, _> = voices
            .event_ids()
            .map(|id| (id, self.counts.get(id).copied().unwrap_or(0)))
            .collect();
        let data = json!({
            "startTick": main.start_tick, "endTick": main.end_tick,
            "startEpochMs": main.start_epoch_ms, "elapsedMs": main.elapsed.as_millis(),
            "frames": main.times.len(), "controlFrames": self.times.len(), "droppedFrames": main.dropped,
            "p50Ms": p50, "p99Ms": p99, "maxMs": max,
            "controlP50Ms": worker50, "controlP99Ms": worker99,
            "eventCounts": counts, "limitedByCategory": voices.limited, "peakVoices": voices.peak,
            "outputReady": voices.output_ready()
        });
        println!("EMPIRE_AUDIO_SUMMARY {data}");
    }
}

fn percentiles(times: &mut [Duration]) -> (f64, f64, f64) {
    if times.is_empty() {
        return (0.0, 0.0, 0.0);
    }
    times.sort_unstable();
    let ms = |p: usize| times[(times.len() * p).div_ceil(100) - 1].as_secs_f64() * 1000.0;
    (ms(50), ms(99), ms(100))
}
