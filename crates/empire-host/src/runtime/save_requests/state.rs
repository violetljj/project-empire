use std::{
    sync::{
        Arc, Mutex, PoisonError,
        atomic::{AtomicBool, AtomicU64, Ordering},
    },
    time::Instant,
};

use empire_contracts::generated::{DesktopHudSaveSlot, SimCommand};
use serde::{Deserialize, Serialize};

use crate::{
    EngineRunner, SimSpeed,
    replay::{
        ReplayRecorder,
        review::{Playback, Recording, ReviewInfo},
    },
};

pub(super) const UNDO: &str = "before-load";
pub(super) const PRACTICE: &str = "practice-";

#[derive(Deserialize, Debug)]
#[serde(tag = "action", rename_all = "snake_case")]
pub enum ReviewAction {
    List,
    Seek {
        id: String,
        tick: u32,
        practice: bool,
    },
    Practice {
        slot: String,
    },
    Branch,
    Undo,
    Cancel,
}

#[derive(Clone, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct SaveTimings {
    pub tick: u32,
    pub autosave: bool,
    pub capture_us: u64,
    pub queued_us: u64,
    pub write_us: u64,
    // Match the real I/O interval to the local client's Update frames.
    // Neither end is persisted or sent down the WebView bridge.
    #[serde(skip)]
    pub captured_at: Instant,
    #[serde(skip)]
    pub completed_at: Instant,
}

pub(super) fn micros(start: Instant) -> u64 {
    start.elapsed().as_micros().min(u128::from(u64::MAX)) as u64
}

#[derive(Clone, Debug, Default, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ArchiveStatus {
    pub review: bool,
    pub invalid_film: bool,
    pub practice: bool,
    pub can_undo: bool,
    pub loading: bool,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub seek_percent: Option<u8>,
    pub issue: Option<String>,
    pub recent: Option<ReviewInfo>,
    pub write: Option<SaveTimings>,
    #[serde(skip)]
    last_load: Option<(u64, &'static str)>,
}

impl ArchiveStatus {
    /// Only for the frame published at this load boundary. Ordinary archive
    /// refreshes and duplicate save notifications never synthesize a receipt.
    pub fn load_receipt(&self, generation: u64) -> Option<&'static str> {
        self.last_load
            .filter(|(boundary, _)| *boundary == generation)
            .map(|(_, receipt)| receipt)
    }
}

#[derive(Default)]
struct Publication {
    revision: AtomicU64,
    current: Mutex<ArchiveStatus>,
}

#[derive(Clone, Default)]
pub(in crate::runtime) struct SharedArchive(Arc<Publication>);

impl SharedArchive {
    pub(in crate::runtime) fn reviewing(&self) -> bool {
        self.0
            .current
            .lock()
            .unwrap_or_else(PoisonError::into_inner)
            .review
    }

    pub(in crate::runtime) fn revision(&self) -> u64 {
        self.0.revision.load(Ordering::Acquire)
    }

    pub(in crate::runtime) fn snapshot(&self) -> ArchiveStatus {
        self.0
            .current
            .lock()
            .unwrap_or_else(PoisonError::into_inner)
            .clone()
    }

    pub(super) fn update(&self, apply: impl FnOnce(&mut ArchiveStatus)) {
        let mut status = self
            .0
            .current
            .lock()
            .unwrap_or_else(PoisonError::into_inner);
        apply(&mut status);
        self.0.revision.fetch_add(1, Ordering::Release);
    }
}

#[derive(Default)]
pub(in crate::runtime) enum Mode {
    #[default]
    Idle,
    Playing(Box<Recording>),
    Review(Playback),
    Practice,
}

impl Mode {
    pub(super) fn playing(runner: &EngineRunner) -> Self {
        Recording::start(runner).map_or(Self::Idle, |record| Self::Playing(Box::new(record)))
    }

    pub(in crate::runtime) fn review(&self) -> bool {
        matches!(self, Self::Review(_))
    }

    pub(super) fn practice(&self) -> bool {
        matches!(self, Self::Practice)
    }

    fn is_branch(&self) -> bool {
        self.review() || self.practice()
    }

    pub(super) fn slot(&self, slot: String) -> String {
        if self.practice() && !slot.starts_with(PRACTICE) && slot != UNDO {
            format!("{PRACTICE}{slot}")
        } else {
            slot
        }
    }
}

// A temporary playback speed or a failed checkpoint belongs to the suspended
// session, not to the next world opened from the archive.
pub(super) struct SuspendedControls {
    pub pending: Vec<SimCommand>,
    pub speed: SimSpeed,
    pub desync: bool,
}

// Moving the old runner preserves controllers, map memory and the original
// tape without blocking for a write.
pub(super) struct Previous {
    pub runner: EngineRunner,
    pub controls: SuspendedControls,
    pub replay: ReplayRecorder,
    pub summary: DesktopHudSaveSlot,
    pub mode: Mode,
}

#[derive(Default)]
pub(in crate::runtime) struct Archive {
    pub(in crate::runtime) ui: SharedArchive,
    pub(super) previous: Option<Box<Previous>>,
    // Never make a previous point own another one: at most one unmodified
    // source and one quickload reversal, regardless of how often F8 is used.
    source: Option<Box<Previous>>,
    pub(in crate::runtime) mode: Mode,
    pub(super) loading: Option<Arc<AtomicBool>>,
    pub(super) desync: bool,
}

impl Archive {
    pub(in crate::runtime) fn new(ui: SharedArchive) -> Self {
        Self {
            ui,
            ..Self::default()
        }
    }

    pub(super) fn begin(&mut self) -> Arc<AtomicBool> {
        let cancelled = Arc::new(AtomicBool::new(false));
        self.loading = Some(cancelled.clone());
        self.ui.update(|s| {
            s.loading = true;
            s.seek_percent = None;
            s.issue = None;
        });
        cancelled
    }

    pub(super) fn remember(&mut self, old: Box<Previous>) {
        if !old.mode.is_branch() {
            self.source = None;
        } else if self.previous.as_ref().is_some_and(|p| !p.mode.is_branch()) {
            self.source = self.previous.take();
        }
        self.previous = Some(old);
    }

    pub(super) fn take_previous(&mut self, return_to_match: bool) -> Option<Box<Previous>> {
        if return_to_match
            && self.mode.is_branch()
            && let Some(source) = self.source.take()
        {
            self.previous = None;
            return Some(source);
        }
        let previous = self.previous.take()?;
        self.previous = self.source.take();
        Some(previous)
    }

    pub(super) fn complete(&mut self, error: Option<String>) {
        self.complete_with_load(error, None);
    }

    pub(super) fn complete_with_load(
        &mut self,
        error: Option<String>,
        boundary: Option<(u64, &'static str, &AtomicU64)>,
    ) {
        self.loading = None;
        self.ui.update(|s| {
            s.loading = false;
            s.seek_percent = None;
            s.issue = error;
            s.practice = self.mode.practice();
            s.review = self.mode.review();
            s.invalid_film = self.desync;
            s.can_undo = self.previous.is_some();
            // For a load the view and map locks are still held. Publish
            // the epoch before releasing this lock too: a reader observing
            // the new practice/review flags must not see the old generation.
            if let Some((generation, receipt, published)) = boundary {
                s.last_load = Some((generation, receipt));
                published.store(generation, Ordering::Release);
            }
        });
    }

    pub(in crate::runtime) fn cancel(&self) {
        if let Some(flag) = &self.loading {
            flag.store(true, Ordering::Release);
        }
    }

    pub(in crate::runtime) fn blocked(&self, tick: u32) -> bool {
        self.desync || matches!(&self.mode, Mode::Review(film) if tick >= film.end_tick)
    }
}
