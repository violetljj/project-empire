//! Platform services (TASK-226, Codex): storage paths, settings files, crash logs, single instance.
use bevy::prelude::*;

mod saves;
pub(crate) use saves::data_directory;

#[cfg(all(windows, debug_assertions, feature = "webview2-hud"))]
mod background;
#[cfg(all(windows, debug_assertions, feature = "webview2-hud"))]
mod ready;

pub struct PlatformPlugin;

impl Plugin for PlatformPlugin {
    fn build(&self, app: &mut App) {
        app.add_systems(PreUpdate, saves::update)
            .add_systems(PostUpdate, saves::route_shortcuts);
        #[cfg(all(windows, debug_assertions, feature = "webview2-hud"))]
        {
            if std::env::var("EMPIRE_WINDOW_BACKGROUND").as_deref() == Ok("1") {
                background::install(app);
            }
            ready::install(app);
        }
    }
}
