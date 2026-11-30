//! Measurements on the same application binary with and without the HUD installed.

use std::path::PathBuf;

use bevy::{
    input::ButtonState,
    prelude::*,
    window::{PrimaryWindow, WindowEvent},
    winit::WinitSettings,
};
use serde_json::json;

use super::HudTelemetry;

const WARMUP_SECONDS: f64 = 7.0;
const MEASURE_SECONDS: f64 = 10.0;

#[derive(Resource)]
struct Probe {
    report: PathBuf,
    enabled: bool,
    frames_ms: Vec<f64>,
    left_presses: Vec<[i32; 2]>,
    w_presses: u32,
    middle_held: bool,
    middle_presses: u32,
    middle_releases: u32,
    cursor_moves: u32,
    last_cursor: Option<Vec2>,
    drag_moves: u32,
    drag_pixels: f32,
    finished: bool,
}

pub(super) fn install(app: &mut App, report: PathBuf, enabled: bool) {
    app.insert_resource(Probe {
        report,
        enabled,
        frames_ms: Vec::new(),
        left_presses: Vec::new(),
        w_presses: 0,
        middle_held: false,
        middle_presses: 0,
        middle_releases: 0,
        cursor_moves: 0,
        last_cursor: None,
        drag_moves: 0,
        drag_pixels: 0.0,
        finished: false,
    })
    .insert_resource(WinitSettings::continuous())
    .add_systems(Update, (measure_input, measure_frame).chain());
}

fn measure_input(
    mut probe: ResMut<Probe>,
    mut events: MessageReader<WindowEvent>,
    window: Query<&Window, With<PrimaryWindow>>,
    mut cameras: Query<&mut Transform, With<Camera3d>>,
) {
    for event in events.read() {
        match event {
            WindowEvent::KeyboardInput(message)
                if message.key_code == KeyCode::KeyW
                    && message.state == ButtonState::Pressed
                    && !message.repeat =>
            {
                probe.w_presses += 1
            }
            WindowEvent::MouseButtonInput(message) if message.button == MouseButton::Middle => {
                probe.middle_held = message.state == ButtonState::Pressed;
                probe.middle_presses += u32::from(probe.middle_held);
                probe.middle_releases += u32::from(!probe.middle_held);
            }
            WindowEvent::MouseButtonInput(message)
                if message.button == MouseButton::Left && message.state == ButtonState::Pressed =>
            {
                if let Some(cursor) = probe.last_cursor
                    && let Ok(window) = window.single()
                {
                    let physical = cursor * window.scale_factor();
                    probe
                        .left_presses
                        .push([physical.x as i32, physical.y as i32]);
                }
            }
            WindowEvent::CursorMoved(message) => {
                probe.cursor_moves += 1;
                // Synthetic OS mouse messages can be interleaved with CursorLeft from the physical
                // cursor. The scene still receives the original move positions in order.
                let previous = probe.last_cursor.replace(message.position);
                if probe.middle_held
                    && let Some(before) = previous
                    && before != message.position
                {
                    let delta = message.position - before;
                    probe.drag_moves += 1;
                    probe.drag_pixels += delta.length();
                    for mut camera in &mut cameras {
                        let rotation = camera.rotation;
                        camera.translation += rotation * Vec3::new(-delta.x, delta.y, 0.0) * 0.045;
                    }
                }
            }
            _ => {}
        }
    }
}

fn measure_frame(
    mut probe: ResMut<Probe>,
    time: Res<Time<Real>>,
    telemetry: Res<HudTelemetry>,
    window: Query<&Window, With<PrimaryWindow>>,
    mut exit: MessageWriter<AppExit>,
) {
    let seconds = time.elapsed_secs_f64();
    if seconds < WARMUP_SECONDS || probe.finished {
        return;
    }
    probe.frames_ms.push(time.delta_secs_f64() * 1000.0);
    if seconds < WARMUP_SECONDS + MEASURE_SECONDS {
        return;
    }
    probe.finished = true;
    let mut sorted = probe.frames_ms.clone();
    sorted.sort_by(f64::total_cmp);
    let pick = |fraction: f64| sorted[((sorted.len() - 1) as f64 * fraction).round() as usize];
    let stats = json!({
        "overlay": probe.enabled, "warmupSeconds": WARMUP_SECONDS, "measurementSeconds": MEASURE_SECONDS,
        "size": window.single().ok().map(|window| [window.physical_width(), window.physical_height()]),
        "frames": sorted.len(), "meanMs": sorted.iter().sum::<f64>() / sorted.len() as f64,
        "p50Ms": pick(0.5), "p95Ms": pick(0.95), "p99Ms": pick(0.99), "maxMs": pick(1.0),
        "over33Ms": sorted.iter().filter(|&&ms| ms > 33.33).count(),
        "over50Ms": sorted.iter().filter(|&&ms| ms > 50.0).count(),
        "gameLeftPresses": probe.left_presses, "gameWPresses": probe.w_presses,
        "gameCursorMoves": probe.cursor_moves, "gameMiddlePresses": probe.middle_presses,
        "gameMiddleReleases": probe.middle_releases,
        "cameraDragMoves": probe.drag_moves, "cameraDragPixels": probe.drag_pixels,
        "hudRegions": telemetry.hit_region, "hudStatePushes": telemetry.hud_pushes,
        "hudCommands": telemetry.command_count, "hudNoteLength": telemetry.note_length,
        "hudLeftPresses": telemetry.hud_left_presses,
        "hudEditorFocuses": telemetry.focus_editor, "battlefieldFocusRestorations": telemetry.focus_battlefield,
        "rallyApplied": telemetry.rally_applied,
        "frameIntervalsMs": probe.frames_ms,
    });
    match std::fs::write(&probe.report, stats.to_string()) {
        Ok(()) => {
            exit.write(AppExit::Success);
        }
        Err(error) => {
            error!("Cannot write {}: {error}", probe.report.display());
            exit.write(AppExit::error());
        }
    }
}
