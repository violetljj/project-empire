//! Platform services (TASK-226, Codex): storage paths, settings files, crash logs, single instance.
use bevy::prelude::*;

#[cfg(all(windows, debug_assertions, feature = "webview2-hud"))]
mod background;
#[cfg(all(windows, debug_assertions, feature = "webview2-hud"))]
mod ready;

pub struct PlatformPlugin;

impl Plugin for PlatformPlugin {
    fn build(&self, _app: &mut App) {
        #[cfg(all(windows, debug_assertions, feature = "webview2-hud"))]
        {
            if std::env::var("EMPIRE_WINDOW_BACKGROUND").as_deref() == Ok("1") {
                background::install(_app);
            }
            ready::install(_app);
        }
    }
}
