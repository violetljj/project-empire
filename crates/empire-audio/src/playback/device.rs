//! Own one OS output on the existing audio control thread, not the Bevy main
//! thread. A device failure must not leave a permanently stale mixer endpoint.
use std::{
    sync::{
        Arc,
        atomic::{AtomicBool, Ordering::Relaxed},
    },
    time::{Duration, Instant},
};

use bevy::log::{info, warn};
use rodio::{
    DeviceSinkBuilder, MixerDeviceSink,
    cpal::StreamError,
    mixer::{self, Mixer},
};

use super::{HZ, OutputStream, STEREO, capture};

const SILENCE: Duration = Duration::from_secs(2);
const MAX_RETRY: Duration = Duration::from_secs(4);

#[derive(Default)]
pub(super) struct Pulse {
    pub(super) advanced: AtomicBool,
    lost: AtomicBool,
}

impl Pulse {
    // A single underrun during a loading spike isn't evidence of unplugging.
    // Other backend errors are covered by the callback-stalled watchdog.
    fn fault(&self, error: StreamError) {
        if matches!(
            error,
            StreamError::DeviceNotAvailable | StreamError::StreamInvalidated
        ) {
            self.lost.store(true, Relaxed);
        }
    }
}

#[derive(PartialEq, Debug)]
enum Step {
    Open,
    Closed,
    Idle,
}

/// Losing an endpoint drops it before any driver is asked for the next one.
/// Each stream owns a different pulse: a late callback cannot kill its successor.
struct Route<T> {
    active: Option<(T, Arc<Pulse>)>,
    next: Duration,
    progress: Duration,
    delay: Duration,
}

impl<T> Default for Route<T> {
    fn default() -> Self {
        Self {
            active: None,
            next: Duration::ZERO,
            progress: Duration::ZERO,
            delay: Duration::from_millis(250),
        }
    }
}

impl<T> Route<T> {
    fn attach(&mut self, device: T, pulse: Arc<Pulse>, now: Duration) {
        self.active = Some((device, pulse));
        self.progress = now;
    }

    fn failed(&mut self, now: Duration) {
        self.next = now + self.delay;
        self.delay = (self.delay * 2).min(MAX_RETRY);
    }

    fn step(&mut self, now: Duration) -> Step {
        let Some((_, pulse)) = self.active.as_ref() else {
            return if now >= self.next {
                Step::Open
            } else {
                Step::Idle
            };
        };
        if pulse.advanced.swap(false, Relaxed) {
            self.progress = now;
            self.delay = Duration::from_millis(250);
        }
        if pulse.lost.load(Relaxed) || now.saturating_sub(self.progress) >= SILENCE {
            self.active.take();
            self.failed(now);
            return Step::Closed;
        }
        Step::Idle
    }
}

pub(crate) struct Output {
    started: Instant,
    route: Route<MixerDeviceSink>,
    generation: u32,
    #[cfg(debug_assertions)]
    outage: Option<(Duration, Duration)>,
}

impl Output {
    pub(crate) fn new() -> Self {
        Self {
            started: Instant::now(),
            route: Route::default(),
            generation: 0,
            #[cfg(debug_assertions)]
            outage: test_outage(),
        }
    }

    /// Only the game sink is closed. The probe never changes an OS device,
    /// volume or routing setting. A missing default device follows normal retry.
    fn simulated_loss(&self, now: Duration) -> bool {
        #[cfg(debug_assertions)]
        if let Some((start, end)) = self.outage {
            return (start..end).contains(&now);
        }
        let _ = now;
        false
    }

    /// Return true only on disconnect so the caller can retire old one-shots.
    pub(in crate::voices) fn service(&mut self, mixer: &mut Option<Mixer>) -> bool {
        let now = self.started.elapsed();
        let unavailable = self.simulated_loss(now);
        if unavailable && let Some((_, pulse)) = self.route.active.as_ref() {
            pulse.fault(StreamError::DeviceNotAvailable);
        }
        match self.route.step(now) {
            Step::Idle => return false,
            Step::Closed => {
                *mixer = None;
                warn!("EMPIRE_AUDIO_DEVICE state=lost atMs={}", now.as_millis());
                return true;
            }
            Step::Open => {}
        }
        let pulse = Arc::new(Pulse::default());
        let signal = pulse.clone();
        let opened = if unavailable {
            Err(rodio::DeviceSinkError::NoDevice)
        } else {
            // Preserve the OS default sample format/rate and Rodio's normal
            // buffer, with format negotiation on that same output if needed.
            DeviceSinkBuilder::from_default_device().and_then(|builder| {
                builder
                    .with_error_callback(move |e| signal.fault(e))
                    .open_sink_or_fallback()
            })
        };
        let now = self.started.elapsed();
        let mut sink = match opened {
            Ok(sink) => sink,
            Err(error) => {
                // Don't print on every frame or forever on headless systems.
                if self.route.delay < MAX_RETRY {
                    warn!(
                        "EMPIRE_AUDIO_DEVICE state=missing atMs={} reason={error}",
                        now.as_millis()
                    );
                }
                self.route.failed(now);
                return false;
            }
        };
        sink.log_on_drop(false);
        let (send, receive) = mixer::mixer(STEREO, HZ);
        let generation = self.generation;
        let capture = capture::Tap::configured(generation);
        sink.mixer().add(OutputStream {
            receive,
            capture,
            pulse: pulse.clone(),
            samples: 0,
        });
        info!(
            "EMPIRE_AUDIO_DEVICE state=ready generation={generation} atMs={} sampleRate={} channels={}",
            now.as_millis(),
            sink.config().sample_rate(),
            sink.config().channel_count()
        );
        self.route.attach(sink, pulse, now);
        *mixer = Some(send);
        self.generation = self.generation.saturating_add(1);
        false
    }
}

#[cfg(debug_assertions)]
fn test_outage() -> Option<(Duration, Duration)> {
    if std::env::var("EMPIRE_PROBE_INPUT").as_deref() != Ok("1") {
        return None;
    }
    let value = std::env::var("EMPIRE_AUDIO_TEST_OUTAGE_MS").ok()?;
    let (at, duration) = value.split_once(':')?;
    let at = Duration::from_millis(at.parse().ok()?);
    let duration = Duration::from_millis(duration.parse().ok()?);
    Some((at, at.checked_add(duration)?))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn default_absent_then_connected_and_invalidated_uses_a_fresh_sink() {
        let mut route = Route::default();
        let at = Duration::from_millis;
        assert_eq!(route.step(at(0)), Step::Open);
        route.failed(at(0));
        assert_eq!(route.step(at(249)), Step::Idle);
        assert_eq!(route.step(at(250)), Step::Open);
        let old = Arc::new(Pulse::default());
        route.attach(1, old.clone(), at(250));
        old.fault(StreamError::BufferUnderrun);
        old.advanced.store(true, Relaxed);
        assert_eq!(route.step(at(500)), Step::Idle);
        old.fault(StreamError::StreamInvalidated);
        assert_eq!(route.step(at(501)), Step::Closed);
        assert!(route.active.is_none());
        assert_eq!(route.step(at(750)), Step::Idle);
        assert_eq!(route.step(at(751)), Step::Open);
        route.attach(2, Arc::default(), at(751));
        old.fault(StreamError::DeviceNotAvailable);
        assert_eq!(route.step(at(752)), Step::Idle);
        assert_eq!(route.active.as_ref().map(|a| a.0), Some(2));
    }

    #[test]
    fn silence_tracks_the_callback_not_sound_level_and_retries_are_bounded() {
        let mut route = Route::default();
        let at = Duration::from_secs;
        let pulse = Arc::new(Pulse::default());
        route.attach((), pulse.clone(), at(0));
        pulse.advanced.store(true, Relaxed);
        assert_eq!(route.step(at(9)), Step::Idle);
        assert_eq!(route.step(at(10)), Step::Idle);
        assert_eq!(route.step(at(11)), Step::Closed);
        for i in 12..30 {
            route.failed(at(i));
        }
        assert_eq!(route.step(at(32)), Step::Idle);
        assert_eq!(route.step(at(33)), Step::Open);
    }
}
