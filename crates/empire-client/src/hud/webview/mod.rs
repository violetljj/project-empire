//! Opt-in Windows composition HUD exercised through the existing Bevy entry point.

mod bench;
mod bridge;
mod keeper;
mod native;
mod pointer;
mod stress;

use std::{
    path::PathBuf,
    time::{Duration, Instant},
};

use bevy::{
    prelude::*,
    window::{PrimaryWindow, RawHandleWrapper},
};
use raw_window_handle::{HasWindowHandle, RawWindowHandle};
use windows::Win32::Foundation::HWND;

use crate::host::HostRuntime;

use self::{
    bridge::{HudMessage, HudState},
    native::{Active, Pending},
    pointer::Rect,
};

const PUSH_INTERVAL: Duration = Duration::from_millis(100);

pub(super) fn install(app: &mut App) {
    let enabled = std::env::var("EMPIRE_WEBVIEW2_HUD").as_deref() == Ok("1");
    app.insert_resource(HudTelemetry::default());
    if enabled {
        app.insert_non_send(Overlay::Waiting)
            .add_systems(PreUpdate, pump);
    }
    if let Some(report) = std::env::var_os("EMPIRE_WEBVIEW2_STRESS") {
        stress::install(app, PathBuf::from(report));
    } else if let Some(report) = std::env::var_os("EMPIRE_WEBVIEW2_REPORT") {
        bench::install(app, PathBuf::from(report), enabled);
    }
}

#[derive(Resource, Default)]
struct HudTelemetry {
    /// The page's current hit regions; state pushes start once it has published them.
    regions: Vec<Rect>,
    hit_region: Option<[Rect; 3]>,
    hud_pushes: u32,
    command_count: u32,
    note_length: u32,
    focus_editor: u32,
    focus_battlefield: u32,
    hud_left_presses: u32,
    rally_applied: bool,
}

enum Overlay {
    Waiting,
    Creating(HWND, Pending),
    Active(Active),
    Disabled,
}

fn pump(
    mut overlay: NonSendMut<Overlay>,
    window: Query<(&Window, &RawHandleWrapper), With<PrimaryWindow>>,
    host: Option<Res<HostRuntime>>,
    mut telemetry: ResMut<HudTelemetry>,
    mut probes: Option<ResMut<stress::Probes>>,
    mut last_push: Local<Option<(u32, Instant)>>,
) {
    let Ok((window, handle)) = window.single() else {
        *telemetry = HudTelemetry::default();
        *overlay = Overlay::Waiting;
        return;
    };
    if matches!(*overlay, Overlay::Waiting) {
        // SAFETY: this NonSend system runs on Winit's window-owning thread.
        let raw = unsafe { handle.get_handle() };
        let Ok(window_handle) = raw.window_handle() else {
            return;
        };
        let RawWindowHandle::Win32(handle) = window_handle.as_raw() else {
            return;
        };
        let hwnd = HWND(handle.hwnd.get() as *mut std::ffi::c_void);
        match Pending::start(hwnd) {
            Ok(pending) => *overlay = Overlay::Creating(hwnd, pending),
            Err(error) => disable(&mut overlay, &error),
        }
        return;
    }
    if let Overlay::Creating(_, pending) = &*overlay
        && let Some(result) = pending.ready()
        && let Overlay::Creating(hwnd, pending) =
            std::mem::replace(&mut *overlay, Overlay::Disabled)
    {
        match result.and_then(|composition| pending.connect(hwnd, composition)) {
            Ok(active) => {
                *overlay = Overlay::Active(active);
                *last_push = None;
                info!("WebView2 HUD attached by DirectComposition");
            }
            Err(error) => disable(&mut overlay, &error),
        }
    }
    let Overlay::Active(active) = &mut *overlay else {
        return;
    };
    active.keeper.beat();
    if let Err(error) = active.resize(
        window.physical_width() as i32,
        window.physical_height() as i32,
    ) {
        disable(&mut overlay, &error);
        return;
    }
    if active.pointer.take_blur_request() {
        telemetry.focus_battlefield += 1;
        let _ = active.push(r#"{"type":"blur"}"#);
    }
    telemetry.hud_left_presses = active.pointer.left_presses();
    while let Some(message) = active.receive() {
        match message {
            // The web-message handler has already applied the regions to the mouse hook.
            HudMessage::Regions(rects) => {
                if telemetry.regions != rects {
                    debug!("WebView2 HUD physical hit regions: {rects:?}");
                }
                telemetry.regions = rects;
            }
            HudMessage::Probe(probe) => {
                if let Some(probes) = probes.as_deref_mut() {
                    probes.0.push(probe);
                }
            }
            HudMessage::Region { panel, rally, note } => {
                telemetry.regions = vec![panel];
                if telemetry.hit_region != Some([panel, rally, note]) {
                    info!(
                        "WebView2 HUD physical hit regions: panel {panel:?}, rally {rally:?}, note {note:?}"
                    );
                }
                telemetry.hit_region = Some([panel, rally, note]);
            }
            HudMessage::Editing(true) => {
                if active.focus_editor().is_ok() {
                    telemetry.focus_editor += 1;
                }
            }
            HudMessage::Editing(false) => active.pointer.focus_battlefield(),
            HudMessage::Edited(length) => telemetry.note_length = length,
            HudMessage::Command(command) => {
                if let Some(host) = host.as_deref()
                    && HudState::current(host).is_some_and(|state| state.permits(&command))
                    && host.submit(command).is_ok()
                {
                    telemetry.command_count += 1;
                    info!("WebView2 HUD submitted the town-center rally point to the local seat");
                }
            }
        }
    }
    let now = Instant::now();
    if !telemetry.regions.is_empty()
        && last_push.is_none_or(|(_, sent)| now.duration_since(sent) >= PUSH_INTERVAL)
        && let Some(state) = host.as_deref().and_then(HudState::current)
        && last_push.is_none_or(|(tick, _)| state.tick != tick)
        && active.push(&state.wire()).is_ok()
    {
        telemetry.hud_pushes += 1;
        telemetry.rally_applied = telemetry.command_count > 0 && state.rally_applied;
        *last_push = Some((state.tick, now));
    }
}

fn disable(overlay: &mut Overlay, error: &windows::core::Error) {
    warn!("WebView2 HUD unavailable: {error}");
    *overlay = Overlay::Disabled;
}
