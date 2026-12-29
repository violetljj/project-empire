//! Project Empire desktop client (docs/ARCHITECTURE.md §3).
//!
//! Assembles the platform, simulation host, render, input and HUD plugins.
use bevy::prelude::*;

mod host;
mod platform;

// The task pools are created before adapter selection. Only use a wider
// compiler pool on the single backends measured here. During a cold entry
// the ground may already be visible while actors and ore still cast only
// shadows. Keep automatic selection and fallback lists at Bevy's defaults.
fn background_limit(backend: &str, requested: &str, available: usize) -> Option<usize> {
    if let Some(n) = requested
        .parse::<usize>()
        .ok()
        .filter(|n| (1..=16).contains(n))
    {
        return Some(n.min(available.max(1)));
    }
    // Eight async slots were measured on a host that could still supply
    // four IO workers and four foreground workers. Do not take their slots
    // on a smaller machine or when the process has a restricted CPU budget.
    let measured = ["dx12", "d3d12", "vulkan"]
        .iter()
        .any(|name| backend.trim().eq_ignore_ascii_case(name));
    (available >= 16 && measured).then_some(8)
}

fn main() {
    if !platform::support::start() {
        std::process::exit(1);
    }
    // Short ECS schedules share the CPU with the simulation thread, the render
    // thread, WebView2 and the driver. Avoid waking a worker on every spare core
    // for each tiny batch. Leave the IO pool unchanged.
    let mut pools = bevy::app::TaskPoolPlugin::default();
    let workers = std::env::var("EMPIRE_COMPUTE_THREADS")
        .ok()
        .and_then(|n| n.parse().ok())
        .unwrap_or(1);
    if workers > 0 {
        pools.task_pool_options.compute.max_threads = workers;
    }
    if let Some(limit) = background_limit(
        &std::env::var("WGPU_BACKEND").unwrap_or_default(),
        &std::env::var("EMPIRE_BACKGROUND_THREADS").unwrap_or_default(),
        bevy::tasks::available_parallelism(),
    ) {
        let pool = &mut pools.task_pool_options.async_compute;
        pool.max_threads = limit;
        pool.percent = 0.5;
    }
    let mut app = App::new();
    let assets = platform::asset_plugin();
    empire_render::checkout_png::register(&mut app, &assets.file_path);
    app.add_plugins(
            DefaultPlugins
                .set(pools)
                .set(assets)
                .set(platform::renderer())
                .disable::<bevy::audio::AudioPlugin>()
                .set(WindowPlugin {
                    primary_window: Some(Window {
                        title: "代号：帝国".into(),
                        ..default()
                    }),
                    ..default()
                }),
        )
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

#[cfg(test)]
mod tests {
    use super::background_limit;

    #[test]
    fn compiler_pool_preserves_small_hosts_and_fallback_selection() {
        for backend in ["", "metal", "dx12,vulkan", "vulkan,dx12", "other"] {
            assert_eq!(background_limit(backend, "", 32), None);
        }
        for available in [1, 4, 8, 12, 15] {
            assert_eq!(background_limit("dx12", "", available), None);
            assert_eq!(background_limit("vulkan", "", available), None);
        }
        assert_eq!(background_limit("DX12", "", 16), Some(8));
        assert_eq!(background_limit(" d3d12 ", "", 18), Some(8));
        assert_eq!(background_limit("dx12", "4", 32), Some(4));
        assert_eq!(background_limit("vulkan", "16", 6), Some(6));
        assert_eq!(background_limit("vulkan", "17", 32), Some(8));
        assert_eq!(background_limit(" Vulkan ", "", 16), Some(8));
        assert_eq!(background_limit("vulkan", "4", 18), Some(4));
        assert_eq!(background_limit("", "17", 32), None);
    }
}
