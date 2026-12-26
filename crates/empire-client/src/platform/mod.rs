//! Platform services (TASK-226, Codex): storage paths, settings files, crash logs, single instance.
use bevy::prelude::*;

mod asset_watch;
mod pipeline;
mod presentation;
pub(crate) use asset_watch::asset_plugin;
pub(crate) use pipeline::renderer;

mod saves;
pub(crate) use saves::data_directory;

#[cfg(all(windows, feature = "webview2-hud"))]
mod background;
#[cfg(all(windows, debug_assertions, feature = "webview2-hud"))]
mod input_probe;
#[cfg(all(windows, debug_assertions, feature = "webview2-hud"))]
mod ready;

pub struct PlatformPlugin;
pub(crate) mod support;

impl Plugin for PlatformPlugin {
    fn build(&self, app: &mut App) {
        pipeline::install(app);
        presentation::install(app);
        app.add_systems(PreUpdate, saves::update)
            .add_systems(PostUpdate, saves::route_shortcuts);
        let fps_probe = std::env::var("EMPIRE_PROBE_FPS").as_deref() == Ok("1");
        #[cfg(all(windows, feature = "webview2-hud"))]
        if empire_client_core::support::probe_window() {
            background::install(app);
            #[cfg(debug_assertions)]
            input_probe::install(app);
        }
        #[cfg(all(windows, debug_assertions, feature = "webview2-hud"))]
        ready::install(app, fps_probe);
        if fps_probe && let Some(assets) = app.world().get_resource::<AssetServer>() {
            info!(
                "EMPIRE_ASSET_WATCH active={} requested={:?}",
                assets.watching_for_changes(),
                asset_plugin().watch_for_changes_override,
            );
        }
    }
}
