//! JSON payload at the native -> WebView boundary, excluding one-time map
//! setup. Count the old, full layer representation from integer widths, not
//! by constructing or sending a second copy. Enabled only by the match probe.
use std::time::{Duration, Instant};

#[derive(Default)]
pub(super) struct Traffic {
    since: Option<Instant>,
    samples: usize,
    packets: usize,
    sent: usize,
    full: usize,
    state: usize,
    full_state: usize,
}

pub(super) struct Probe(pub(super) Option<Traffic>);

impl Default for Probe {
    fn default() -> Self {
        Self((std::env::var("EMPIRE_MATCH_PROBE").as_deref() == Ok("1")).then(Traffic::default))
    }
}

impl Traffic {
    pub(super) fn status(&mut self, bytes: usize, full: usize) {
        self.state += bytes;
        self.full_state += full;
    }

    pub(super) fn sample(&mut self, now: Instant, sent: usize, full: usize) {
        let elapsed = now.duration_since(*self.since.get_or_insert(now));
        self.samples += 1;
        self.packets += usize::from(sent != 0);
        self.sent += sent;
        self.full += full;
        if elapsed >= Duration::from_secs(5) {
            bevy::log::info!(target: "empire_client::hud::webview",
                "EMPIRE_CHART_SAMPLE elapsed_ms={} samples={} packets={} sent_bytes={} full_bytes={} state_bytes={} full_state_bytes={}",
                elapsed.as_millis(), self.samples, self.packets, self.sent, self.full, self.state, self.full_state);
            *self = Self {
                since: Some(now),
                ..Default::default()
            };
        }
    }
}

/// The former memory array and footprint were rounded f32s, serialized
/// as whole numbers with a trailing ".0". All chart fields are ASCII.
fn numbers(values: &[i32], decimal: bool) -> usize {
    let mut n = 2 + values.len().saturating_sub(1); // brackets and commas
    if decimal {
        n += 2 * values.len();
    }
    for &value in values {
        n += 1 + usize::from(value < 0) + value.unsigned_abs().checked_ilog10().unwrap_or(0) as usize;
    }
    n
}

pub(super) fn full(
    marks: &[i32],
    view: Option<&[i32; 8]>,
    fog: Option<usize>,
    sites: Option<(&[i32], &[i32])>,
) -> usize {
    let mut bytes = r#"{"type":"chart","marks":,"view":}"#.len()
        + numbers(marks, false)
        + view.map_or(4, |v| numbers(v, true)); // null or four corners
    if let Some(n) = fog {
        bytes += r#","fog":"""#.len() + n;
    }
    if let Some((neutral, memory)) = sites {
        bytes += r#","neutral":,"memory":"#.len() + numbers(neutral, false) + numbers(memory, true);
    }
    bytes
}
