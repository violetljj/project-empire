//! Bevy resources shared by the client host, renderer, input and HUD.
mod battlefield;
mod graphics;
pub mod landings;
mod lobby;
pub mod order_echo;
pub mod presentation;
mod runtime;
mod settings;
pub mod support;

use bevy::prelude::Resource;
use empire_host::SimSpeed;

pub use battlefield::BattlefieldMap;
pub use graphics::GraphicsQuality;
pub use lobby::{LobbyCatalog, LobbyChoice, LobbyInputReady, LobbyMailbox, ReloadCurtain};
pub use order_echo::OrderEchoMode;
pub use presentation::{BuildPreview, InputPresentation, InputPresentationReady, OrderEcho, OrderEchoKind};
pub use runtime::HostRuntime;
pub use settings::PlayerSettings;

/// The WebView2 HUD is on unless `EMPIRE_WEBVIEW2_HUD=0` turns it off.
pub fn webview_hud_enabled() -> bool {
    std::env::var("EMPIRE_WEBVIEW2_HUD").as_deref() != Ok("0")
}

#[derive(Resource)]
pub struct HostSettings {
    pub fake_units: usize,
    pub speed: SimSpeed,
    pub paused: bool,
}

impl Default for HostSettings {
    fn default() -> Self {
        Self {
            fake_units: 2_000,
            speed: SimSpeed::Normal,
            paused: false,
        }
    }
}
