//! Platform services (TASK-226, Codex): storage paths, settings files, crash logs, single instance.
use bevy::prelude::*;

mod asset_watch;
pub(crate) use asset_watch::asset_plugin;

mod saves;
pub(crate) use saves::data_directory;

#[cfg(all(windows, debug_assertions, feature = "webview2-hud"))]
mod background;
#[cfg(all(windows, debug_assertions, feature = "webview2-hud"))]
mod input_probe;
#[cfg(all(windows, debug_assertions, feature = "webview2-hud"))]
mod ready;

pub struct PlatformPlugin;

impl Plugin for PlatformPlugin {
    fn build(&self, app: &mut App) {
        app.add_systems(PreUpdate, saves::update)
            .add_systems(PostUpdate, saves::route_shortcuts);
        let fps_probe = std::env::var("EMPIRE_PROBE_FPS").as_deref() == Ok("1");
        #[cfg(all(windows, debug_assertions, feature = "webview2-hud"))]
        {
            if std::env::var("EMPIRE_WINDOW_BACKGROUND").as_deref() == Ok("1") {
                background::install(app);
                input_probe::install(app);
            }
            ready::install(app, fps_probe);
        }
        if fps_probe && let Some(assets) = app.world().get_resource::<AssetServer>() {
            info!(
                "EMPIRE_ASSET_WATCH active={} requested={:?}",
                assets.watching_for_changes(),
                asset_plugin().watch_for_changes_override,
            );
        }
    }
}
