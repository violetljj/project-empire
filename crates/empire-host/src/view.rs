use std::{
    mem,
    sync::{
        Arc, PoisonError, RwLock,
        atomic::{AtomicBool, Ordering},
    },
    time::{Duration, Instant},
};

use empire_contracts::generated::{DesktopHudNotice, DesktopHudSaveSlot};

use super::runner::{PendingSaveList, SimRunner, WorldView};

pub struct ViewSample {
    pub previous: Arc<WorldView>,
    pub current: Arc<WorldView>,
    pub alpha: f32,
}

struct Interpolation {
    published_at: Instant,
    period: Duration,
}

struct PublishedViews {
    generation: u64,
    previous: Arc<WorldView>,
    current: Arc<WorldView>,
    interpolation: Option<Interpolation>,
}

pub(super) struct ViewExchange {
    views: RwLock<PublishedViews>,
    requested: AtomicBool,
}

impl ViewExchange {
    pub(super) fn sample(&self, now: Instant) -> ViewSample {
        self.sample_with_generation(now).1
    }

    pub(super) fn sample_with_generation(&self, now: Instant) -> (u64, ViewSample) {
        let (generation, previous, current, timing) = {
            let views = self.views.read().unwrap_or_else(PoisonError::into_inner);
            if views.current.speed == crate::SimSpeed::Octuple && !views.current.paused {
                self.requested.store(true, Ordering::Relaxed);
            }
            (
                views.generation,
                Arc::clone(&views.previous),
                Arc::clone(&views.current),
                views
                    .interpolation
                    .as_ref()
                    .map(|timing| (timing.published_at, timing.period)),
            )
        };
        let alpha = timing.map_or(1.0, |(published_at, period)| {
            (now.saturating_duration_since(published_at).as_secs_f32() / period.as_secs_f32())
                .min(1.0)
        });
        (
            generation,
            ViewSample {
                previous,
                current,
                alpha,
            },
        )
    }
}

pub(super) struct ViewWriter {
    speed: crate::SimSpeed,
    paused: bool,
    observing: bool,
    last_boundary: u32,
    exchange: Arc<ViewExchange>,
    staging: WorldView,
    deferred: Option<Arc<WorldView>>,
    save_list: PendingSaveList,
}

impl ViewWriter {
    pub(super) fn new(mut initial: WorldView) -> (Self, Arc<ViewExchange>) {
        let staging = WorldView {
            entities: Vec::with_capacity(initial.entities.capacity()),
            ..WorldView::default()
        };
        let (speed, paused, observing) = (initial.speed, initial.paused, initial.observing);
        let save_list = PendingSaveList::default();
        initial.pending_saves = Some(Arc::clone(&save_list));
        let last_boundary = initial.tick;
        let initial = Arc::new(initial);
        let exchange = Arc::new(ViewExchange {
            views: RwLock::new(PublishedViews {
                generation: 0,
                previous: Arc::clone(&initial),
                current: initial,
                interpolation: None,
            }),
            requested: AtomicBool::new(false),
        });
        (
            Self {
                speed,
                paused,
                observing,
                last_boundary,
                exchange: Arc::clone(&exchange),
                staging,
                deferred: None,
                save_list,
            },
            exchange,
        )
    }

    pub(super) fn needs_tick(&self, force: bool) -> bool {
        let requested = self.exchange.requested.swap(false, Ordering::Relaxed);
        force || self.paused || self.speed != crate::SimSpeed::Octuple || requested
    }

    pub(super) fn is_current_at(&self, boundary: u32) -> bool {
        self.last_boundary == boundary
    }

    pub(super) fn publish(
        &mut self,
        runner: &impl SimRunner,
        boundary: u32,
        hash: u32,
        period: Option<Duration>,
    ) -> Arc<WorldView> {
        self.publish_with_boundary(runner, boundary, hash, period, || ())
            .0
    }

    pub(super) fn publish_with_boundary<T>(
        &mut self,
        runner: &impl SimRunner,
        boundary: u32,
        hash: u32,
        period: Option<Duration>,
        assembled: impl FnOnce() -> T,
    ) -> (Arc<WorldView>, T) {
        // Only the publishing thread owns staging. Rendering can keep reading both finished views
        // while the next view is assembled.
        runner.write_view(&mut self.staging);
        self.staging.tick = boundary;
        self.staging.speed = self.speed;
        self.staging.paused = self.paused;
        self.staging.observing = self.observing;
        self.staging.state_hash = hash;
        self.staging.pending_saves = Some(Arc::clone(&self.save_list));
        let sample = assembled();
        let next = Arc::new(mem::take(&mut self.staging));
        let ticks = boundary.saturating_sub(self.last_boundary).max(1);
        self.last_boundary = boundary;
        // Keep the normal interpolation for neighboring frames. After a long
        // idle gap a newly attached reader should snap to the current boundary.
        let period = period.filter(|_| ticks <= 3).map(|period| period * ticks);
        let retired = {
            let mut views = self
                .exchange
                .views
                .write()
                .unwrap_or_else(PoisonError::into_inner);
            let previous = mem::replace(&mut views.current, Arc::clone(&next));
            views.interpolation = period.map(|period| Interpolation {
                published_at: Instant::now(),
                period,
            });
            mem::replace(&mut views.previous, previous)
        };
        self.staging = match Arc::try_unwrap(retired) {
            Ok(recycled) => recycled,
            Err(held) => {
                // Keep one retired allocation available for reuse after the reader releases it.
                // Readers can retain a view across ticks, so keep this pool bounded.
                self.deferred
                    .replace(held)
                    .and_then(|earlier| Arc::try_unwrap(earlier).ok())
                    .unwrap_or_default()
            }
        };
        (next, sample)
    }

    pub(super) fn current(&self) -> Arc<WorldView> {
        Arc::clone(
            &self
                .exchange
                .views
                .read()
                .unwrap_or_else(PoisonError::into_inner)
                .current,
        )
    }

    pub(super) fn set_clock(&mut self, speed: crate::SimSpeed, paused: bool) {
        self.speed = speed;
        self.paused = paused;
    }

    pub(super) fn publish_saves(&mut self, entries: Vec<DesktopHudSaveSlot>) {
        *self
            .save_list
            .lock()
            .unwrap_or_else(PoisonError::into_inner) = Some(entries);
    }

    pub(super) fn publish_notices(&mut self, notices: &[DesktopHudNotice]) -> Arc<WorldView> {
        let mut views = self
            .exchange
            .views
            .write()
            .unwrap_or_else(PoisonError::into_inner);
        let frame = Arc::make_mut(&mut views.current);
        frame.notices.clear();
        frame.notices.extend_from_slice(notices);
        Arc::clone(&views.current)
    }

    pub(super) fn reset(
        &mut self,
        runner: &impl SimRunner,
        tick: u32,
        hash: u32,
        generation: u64,
        published: impl FnOnce(),
    ) {
        *self
            .save_list
            .lock()
            .unwrap_or_else(PoisonError::into_inner) = None;
        let mut frame = WorldView {
            tick,
            state_hash: hash,
            speed: self.speed,
            paused: self.paused,
            observing: self.observing,
            pending_saves: Some(Arc::clone(&self.save_list)),
            ..WorldView::default()
        };
        runner.write_view(&mut frame);
        let frame = Arc::new(frame);
        let mut views = self
            .exchange
            .views
            .write()
            .unwrap_or_else(PoisonError::into_inner);
        views.generation = generation;
        views.previous = Arc::clone(&frame);
        views.current = frame;
        views.interpolation = None;
        self.last_boundary = tick;
        self.exchange.requested.store(false, Ordering::Relaxed);
        self.staging = WorldView::default();
        self.deferred = None;
        // Publish archive flags, map and event epoch before another reader
        // can acquire this view. The callback must not sample views itself.
        published();
    }

    pub(super) fn publish_clock_change(&mut self) -> Arc<WorldView> {
        let mut views = self
            .exchange
            .views
            .write()
            .unwrap_or_else(PoisonError::into_inner);
        views.interpolation = None;
        let frame = Arc::make_mut(&mut views.current);
        frame.speed = self.speed;
        frame.paused = self.paused;
        Arc::clone(&views.current)
    }
}

#[cfg(test)]
#[test]
fn octuple_publishes_on_demand_and_preserves_the_forced_boundary() {
    let (mut writer, reader) = ViewWriter::new(WorldView {
        speed: crate::SimSpeed::Octuple,
        ..WorldView::default()
    });
    let sim = crate::fake::FakeSim::new(1);
    assert!(!writer.needs_tick(false));
    let before = reader.sample(Instant::now());
    assert!(writer.needs_tick(false));
    assert!(!writer.needs_tick(false));

    let requested = writer.publish(&sim, 3, 17, Some(Duration::from_millis(6)));
    assert_eq!(requested.tick, 3);
    assert_eq!(requested.state_hash, 17);
    assert_eq!(before.current.tick, 0);

    assert!(writer.needs_tick(true));
    writer.set_clock(crate::SimSpeed::Octuple, true);
    let frozen = writer.publish(&sim, 4, 23, None);
    assert!(frozen.paused);
    assert_eq!(reader.sample(Instant::now()).current.tick, 4);
    assert!(writer.needs_tick(false));
}
