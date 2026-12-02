//! Wall-clock frame timing and authoritative observer state for desktop match QA.
use std::time::{Duration, Instant};

use bevy::prelude::*;
use empire_client_core::{BattlefieldMap, HostRuntime};
use serde_json::json;

pub(super) fn install(app: &mut App) {
    if std::env::var("EMPIRE_MATCH_PROBE").as_deref() == Ok("1") {
        app.add_systems(First, sample);
    }
}

#[derive(Default)]
struct Probe {
    previous_frame: Option<Instant>,
    window_start: Option<(Instant, u32)>,
    intervals_ms: Vec<f64>,
    last_state: Option<(Instant, bool, bool, bool)>,
}

impl Probe {
    fn frame(&mut self, now: Instant, tick: u32) {
        let (start, begin_tick) = *self.window_start.get_or_insert((now, tick));
        if let Some(previous) = self.previous_frame.replace(now) {
            self.intervals_ms
                .push(now.duration_since(previous).as_secs_f64() * 1_000.0);
        }
        let elapsed = now.duration_since(start);
        if elapsed < Duration::from_secs(5) || self.intervals_ms.is_empty() {
            return;
        }
        self.intervals_ms.sort_unstable_by(f64::total_cmp);
        let frames = self.intervals_ms.len();
        let rank = (99 * frames).div_ceil(100);
        let window = json!({
            "beginTick": begin_tick,
            "endTick": tick,
            "frames": frames,
            "elapsedMs": elapsed.as_secs_f64() * 1_000.0,
            "meanFps": frames as f64 / elapsed.as_secs_f64(),
            "frameMsP99": self.intervals_ms[rank - 1],
            "fpsP99": 1_000.0 / self.intervals_ms[frames - rank],
        });
        println!("EMPIRE_MATCH_FRAMES {window}");
        self.window_start = Some((now, tick));
        self.intervals_ms.clear();
    }
}

fn sample(
    runtime: Option<Res<HostRuntime>>,
    map: Option<Res<BattlefieldMap>>,
    mut probe: Local<Probe>,
) {
    let (Some(runtime), Some(map)) = (runtime, map) else {
        return;
    };
    let view = runtime.sample_view().current;
    let Some(player) = view.player_view.as_ref() else {
        return;
    };
    let now = Instant::now();
    probe.frame(now, view.tick);
    let ended = player.match_ended;
    let has_outcome = view.outcome.is_some();
    if probe
        .last_state
        .is_some_and(|(last, last_paused, last_outcome, last_ended)| {
            now.duration_since(last) < Duration::from_secs(1)
                && (last_paused, last_outcome, last_ended) == (view.paused, has_outcome, ended)
        })
    {
        return;
    }
    probe.last_state = Some((now, view.paused, has_outcome, ended));
    let teams: Vec<_> = map.seats.iter().map(|seat| seat.team).collect();
    let state = json!({
        "tick": view.tick,
        "entities": view.total_entities,
        "speed": view.speed.multiplier(),
        "paused": view.paused,
        "observing": view.observing,
        "map": map.document.template_id,
        "seed": map.document.seed,
        "seats": map.seats.len(),
        "aiSeats": map.seats.iter().filter(|seat| seat.is_ai).count(),
        "teams": teams,
        "viewPlayerId": player.player_id,
        "matchEnded": ended,
        "outcome": view.outcome,
    });
    println!("EMPIRE_MATCH_SAMPLE {state}");
}
