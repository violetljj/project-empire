//! Development hot reload: when a file in the page folder changes, the running HUD reloads the page, so a
//! style or script edit shows within a second instead of a client restart. Release builds never look.
use std::time::{Duration, Instant, SystemTime};

const INTERVAL: Duration = Duration::from_millis(400);

#[derive(Default)]
pub(super) struct PageWatch {
    checked: Option<Instant>,
    newest: Option<SystemTime>,
}

impl PageWatch {
    /// True once for each change of the newest modification time in the page folder.
    pub(super) fn changed(&mut self, now: Instant) -> bool {
        if !cfg!(debug_assertions) || self.checked.is_some_and(|at| now.duration_since(at) < INTERVAL) {
            return false;
        }
        self.checked = Some(now);
        // A foreground edit must not reset a probe's in-flight modal or
        // confirmation between two physical clicks. Ordinary debug sessions
        // retain live editing; a new QA launch still reads the latest HUD.
        if empire_client_core::support::probe_ui() {
            return false;
        }
        let newest = std::fs::read_dir(super::native::page_folder())
            .into_iter()
            .flatten()
            .flatten()
            .filter_map(|entry| entry.metadata().ok()?.modified().ok())
            .max();
        let changed = self.newest.is_some() && newest != self.newest;
        self.newest = newest;
        changed
    }
}
