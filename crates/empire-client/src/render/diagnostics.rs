//! Measurement for the TASK-218 risk checks: frame-time distribution, the GPU and backend in use, and
//! whether Bevy's GPU preprocessing and culling are active on it (the DX12 question).
use bevy::prelude::*;
use bevy::render::batching::gpu_preprocessing::{GpuPreprocessingMode, GpuPreprocessingSupport};
use bevy::render::renderer::{RenderAdapterInfo, RenderDevice};
use bevy::render::{Render, RenderApp};

/// Seconds of frames per report.
const WINDOW: f32 = 5.0;

pub struct DiagnosticsPlugin;

impl Plugin for DiagnosticsPlugin {
    fn build(&self, app: &mut App) {
        app.add_systems(Update, frame_report);
        if let Some(render_app) = app.get_sub_app_mut(RenderApp) {
            render_app.add_systems(Render, gpu_report);
        }
    }
}

fn frame_report(time: Res<Time>, mut frames: Local<Vec<f32>>, mut elapsed: Local<f32>, mut skipped_warmup: Local<bool>) {
    let dt = time.delta_secs();
    *elapsed += dt;
    frames.push(dt * 1000.0);
    if *elapsed < WINDOW {
        return;
    }
    // The first window includes shader compilation and asset loading.
    if *skipped_warmup {
        let mut sorted = frames.clone();
        sorted.sort_by(f32::total_cmp);
        let pick = |q: f32| sorted[((sorted.len() - 1) as f32 * q) as usize];
        let mean = sorted.iter().sum::<f32>() / sorted.len() as f32;
        info!(
            "frames: {} · {:.0} fps · mean {mean:.2} ms · p50 {:.2} · p99 {:.2} · max {:.2} · units {}",
            sorted.len(), sorted.len() as f32 / *elapsed, pick(0.5), pick(0.99), pick(1.0), super::lab::lab_unit_count()
        );
    }
    *skipped_warmup = true;
    frames.clear();
    *elapsed = 0.0;
}

fn gpu_report(
    adapter: Option<Res<RenderAdapterInfo>>,
    device: Option<Res<RenderDevice>>,
    preprocessing: Option<Res<GpuPreprocessingSupport>>,
    mut done: Local<bool>,
) {
    if *done {
        return;
    }
    let (Some(adapter), Some(device), Some(preprocessing)) = (adapter, device, preprocessing) else { return };
    *done = true;
    let features = device.features();
    let mode = match preprocessing.max_supported_mode {
        GpuPreprocessingMode::None => "none",
        GpuPreprocessingMode::PreprocessingOnly => "preprocessing only",
        GpuPreprocessingMode::Culling => "preprocessing + culling",
    };
    info!(
        "gpu: {} · backend {:?} · driver {} {}",
        adapter.name, adapter.backend, adapter.driver, adapter.driver_info
    );
    info!(
        "gpu preprocessing: {mode} · culling {} · indirect-first-instance {} · multi-draw-indirect-count {}",
        preprocessing.is_culling_supported(),
        features.contains(bevy::render::render_resource::WgpuFeatures::INDIRECT_FIRST_INSTANCE),
        features.contains(bevy::render::render_resource::WgpuFeatures::MULTI_DRAW_INDIRECT_COUNT),
    );
}
