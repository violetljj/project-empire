//! Project Empire desktop client (docs/ARCHITECTURE.md §3).
//!
//! Assembles the platform, simulation host, render, input and HUD plugins.
use bevy::prelude::*;

mod host;
mod platform;

fn main() {
    App::new()
        .add_plugins(DefaultPlugins.set(platform::asset_plugin()).set(WindowPlugin {
            primary_window: Some(Window { title: "代号：帝国".into(), ..default() }),
            ..default()
        }))
        .add_plugins((
            platform::PlatformPlugin,
            host::HostPlugin,
            empire_render::RenderPlugin,
            empire_audio::BattlefieldAudioPlugin,
            empire_input::InputPlugin,
            empire_hud::HudPlugin,
        ))
        .run();
}
