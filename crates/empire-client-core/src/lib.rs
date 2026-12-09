//! Bevy resources shared by the client host, renderer, input and HUD.
mod battlefield;
mod graphics;
mod lobby;
pub mod order_echo;
pub mod presentation;
mod runtime;

use bevy::prelude::Resource;
use empire_host::SimSpeed;

pub use battlefield::BattlefieldMap;
pub use graphics::GraphicsQuality;
pub use lobby::{LobbyCatalog, LobbyChoice};
pub use order_echo::OrderEchoMode;
pub use presentation::{BuildPreview, InputPresentation, InputPresentationReady, OrderEcho, OrderEchoKind};
pub use runtime::HostRuntime;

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
