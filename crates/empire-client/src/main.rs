//! Project Empire desktop client (docs/ARCHITECTURE.md §3).
//!
//! Each module is one owner's plugin; see the header of each `mod.rs`. Register new plugins here only.
use bevy::prelude::*;

mod host;
mod hud;
mod input;
mod platform;
mod render;

fn main() {
    App::new()
        .add_plugins(DefaultPlugins.set(WindowPlugin {
            primary_window: Some(Window { title: "代号：帝国".into(), ..default() }),
            ..default()
        }))
        .add_plugins((
            platform::PlatformPlugin,
            host::HostPlugin,
            render::RenderPlugin,
            input::InputPlugin,
            hud::HudPlugin,
        ))
        .run();
}
