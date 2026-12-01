//! HUD layer (TASK-218, main agent): the WebView2 overlay and the HUD state bridge.
use bevy::prelude::*;

#[cfg(all(windows, feature = "webview2-hud"))]
mod webview;

pub struct HudPlugin;

impl Plugin for HudPlugin {
    fn build(&self, _app: &mut App) {
        #[cfg(all(windows, feature = "webview2-hud"))]
        webview::install(_app);
    }
}
