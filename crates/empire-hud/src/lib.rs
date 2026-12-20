//! HUD layer (TASK-218, main agent): the WebView2 overlay and the HUD state bridge.
use bevy::prelude::*;

#[cfg(all(windows, feature = "webview2-hud"))]
mod webview;

pub struct HudPlugin;

/// Lobby opt-in, local to this client. Never part of the rules, save or replay.
#[derive(Resource)]
pub struct GuidedOpening;

impl Plugin for HudPlugin {
    fn build(&self, _app: &mut App) {
        #[cfg(all(windows, feature = "webview2-hud"))]
        webview::install(_app);
    }
}
