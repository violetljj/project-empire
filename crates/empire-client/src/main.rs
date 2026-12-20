//! Project Empire desktop client (docs/ARCHITECTURE.md §3).
//!
//! Assembles the platform, simulation host, render, input and HUD plugins.
use bevy::prelude::*;

mod host;
mod platform;

fn main() {
    // Short ECS schedules share the CPU with the simulation thread, the render
    // thread, WebView2 and the driver. Avoid waking a worker on every spare core
    // for each tiny batch. Leave IO and background asset decoding unchanged.
    let mut pools = bevy::app::TaskPoolPlugin::default();
    let workers = std::env::var("EMPIRE_COMPUTE_THREADS")
        .ok()
        .and_then(|n| n.parse().ok())
        .unwrap_or(4);
    if workers > 0 {
        pools.task_pool_options.compute.max_threads = workers;
    }
    App::new()
        .add_plugins(DefaultPlugins.set(pools).set(platform::asset_plugin()).set(WindowPlugin {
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
