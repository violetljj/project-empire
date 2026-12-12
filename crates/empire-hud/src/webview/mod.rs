//! Opt-in Windows composition HUD exercised through the existing Bevy entry point.

mod bench;
mod bridge;
mod chart;
mod keeper;
mod native;
mod pointer;
mod reload;
mod research;
mod stress;

use std::{
    path::PathBuf,
    time::{Duration, Instant},
};

use bevy::{
    ecs::system::SystemParam,
    prelude::*,
    window::{MonitorSelection, PrimaryWindow, RawHandleWrapper, WindowMode},
};
use raw_window_handle::{HasWindowHandle, RawWindowHandle};
use windows::Win32::{
    Foundation::{HWND, POINT}, Graphics::Gdi::ScreenToClient,
    UI::WindowsAndMessaging::GetCursorPos,
};

use empire_client_core::{
    GraphicsQuality, HostRuntime, InputPresentation, LobbyCatalog, LobbyChoice, PlayerSettings,
    presentation::HudAudioCue,
};
use empire_input::{BattlefieldContext, BattlefieldFocus, BattlefieldInput, BattlefieldUiShortcut};

use self::{
    bridge::{CancelGate, HudMessage, HudState},
    native::{Active, Pending},
    pointer::Rect,
};

const PUSH_INTERVAL: Duration = Duration::from_millis(100);

pub(super) fn install(app: &mut App) {
    let enabled = empire_client_core::webview_hud_enabled();
    app.insert_resource(HudTelemetry::default())
        .insert_resource(PlayerSettings::saved())
        .add_systems(Update, apply_display.run_if(resource_changed::<PlayerSettings>));
    if enabled {
        app.add_message::<HudAudioCue>()
            .insert_non_send(Overlay::Waiting)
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

/// The settings page's choices: graphics quality, sound levels and window mode.
#[derive(SystemParam)]
struct Preferences<'w> {
    graphics: Option<ResMut<'w, GraphicsQuality>>,
    settings: Option<ResMut<'w, PlayerSettings>>,
}

/// Borderless fullscreen on the window's own monitor, or back to a window (audit 4 P1-12).
fn apply_display(settings: Res<PlayerSettings>, mut window: Query<&mut Window, With<PrimaryWindow>>) {
    let Ok(mut window) = window.single_mut() else { return };
    let mode = if settings.fullscreen {
        WindowMode::BorderlessFullscreen(MonitorSelection::Current)
    } else {
        WindowMode::Windowed
    };
    if window.mode != mode {
        window.mode = mode;
    }
}

/// What the HUD reads from the host and the input module, and hands back to them.
#[derive(SystemParam)]
struct Battlefield<'w> {
    host: Option<Res<'w, HostRuntime>>,
    presentation: Option<Res<'w, InputPresentation>>,
    context: Option<Res<'w, BattlefieldContext>>,
    input: Option<ResMut<'w, BattlefieldInput>>,
    focus: Option<ResMut<'w, BattlefieldFocus>>,
}

impl Battlefield<'_> {
    /// The local seat's HUD state for this frame, with the current selection and its command card.
    fn state(&self) -> Option<HudState> {
        let host = self.host.as_deref()?;
        let view = host.sample_view();
        let hovered = self.presentation.as_deref().and_then(InputPresentation::hovered_id);
        // Look review without window focus: `EMPIRE_HUD_REVIEW_SELECT=villager` shows the local seat's
        // entities of that definition as the selection (the input module's own selection is untouched).
        if let Ok(def) = std::env::var("EMPIRE_HUD_REVIEW_SELECT") {
            let local = self.context.as_deref().and_then(|context| context.local_player_id)
                .or_else(|| view.current.player_view.as_deref().map(|player| player.player_id))
                .unwrap_or(0);
            // By definition id: the view's model table holds visual keys (a camp wagon shows as `trade_cart`).
            let ids: Vec<u32> = view.current.player_view.as_deref()
                .map(|player| player.visible_entities().filter(|e| e.owner_id == local && e.def_id == def).map(|e| e.id).collect())
                .unwrap_or_default();
            return HudState::current_for_frame(&view.current, &ids, hovered, self.context.as_deref());
        }
        let selected = self.presentation.as_deref().map_or(&[][..], |p| p.selected_ids());
        HudState::current_for_frame(&view.current, selected, hovered, self.context.as_deref())
    }
}

#[allow(clippy::too_many_arguments)] // the overlay pump owns each of these once per frame
fn pump(
    mut overlay: NonSendMut<Overlay>,
    window: Query<(&Window, &RawHandleWrapper), With<PrimaryWindow>>,
    mut field: Battlefield,
    mut telemetry: ResMut<HudTelemetry>,
    mut probes: Option<ResMut<stress::Probes>>,
    mut cancellations: Local<CancelGate>,
    mut last_push: Local<Option<(String, Instant)>>,
    mut chart: Local<chart::Chart>,
    mut page: Local<reload::PageWatch>,
    camera: Query<(&Camera, &GlobalTransform)>,
    mut shortcuts: MessageReader<BattlefieldUiShortcut>,
    mut audio: MessageWriter<HudAudioCue>,
    mut prefs: Preferences,
    lobby: Option<Res<LobbyCatalog>>,
    mut commands: Commands,
    mut marquee: Local<Option<[i32; 4]>>,
) {
    // The host offers the lobby until a match runs; the overlay then switches to the battlefield page.
    let want_lobby = lobby.is_some() && field.host.is_none();
    if let Some(focus) = field.focus.as_deref_mut() {
        focus.pointer = false;
        focus.cursor_pixels = None;
    }
    if field.host.as_ref().is_some_and(|host| host.is_changed()) {
        chart.reset();
        *last_push = None;
        *cancellations = CancelGate::default();
    }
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
        match result.and_then(|composition| pending.connect(hwnd, composition, want_lobby)) {
            Ok(active) => {
                *overlay = Overlay::Active(active);
                *last_push = None;
                chart.reset();
                info!(target: "empire_client::hud::webview", "WebView2 HUD attached by DirectComposition");
            }
            Err(error) => disable(&mut overlay, &error),
        }
    }
    let Overlay::Active(active) = &mut *overlay else {
        return;
    };
    active.keeper.beat();
    if active.lobby() != want_lobby {
        if let Err(error) = active.show_lobby(want_lobby) {
            disable(&mut overlay, &error);
            return;
        }
        telemetry.regions.clear();
        *last_push = None;
        chart.reset();
    }
    if let Err(error) = active.resize(
        window.physical_width() as i32,
        window.physical_height() as i32,
        f64::from(window.scale_factor()),
    ) {
        disable(&mut overlay, &error);
        return;
    }
    // A page edit reloads it; the fresh page publishes its regions again before state flows to it.
    if page.changed(Instant::now()) && active.reload().is_ok() {
        info!(target: "empire_client::hud::webview", "WebView2 HUD page reloaded after an edit");
        telemetry.regions.clear();
        *last_push = None;
        chart.reset();
    }
    if active.pointer.take_blur_request() {
        telemetry.focus_battlefield += 1;
        let _ = active.push(r#"{"type":"blur"}"#);
    }
    if active.pointer.take_field_press() {
        let _ = active.push(r#"{"type":"field"}"#);
    }
    telemetry.hud_left_presses = active.pointer.left_presses();
    while let Some(message) = active.receive() {
        match message {
            HudMessage::ResearchIndex => {
                if !active.lobby() && let Some(host) = field.host.as_deref() {
                    let wire = research::index(&host.sample_view().current);
                    if active.push(&wire.to_string()).is_err() {
                        warn!("Unable to deliver the local research index to the HUD");
                    }
                }
            }
            HudMessage::Cue(name) => {
                audio.write(HudAudioCue(name));
            }
            // The web-message handler has already applied the regions to the mouse hook.
            HudMessage::Regions(rects) => {
                if telemetry.regions != rects {
                    debug!(target: "empire_client::hud::webview", "WebView2 HUD physical hit regions: {rects:?}");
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
                    info!(target: "empire_client::hud::webview",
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
            HudMessage::Modal(open) => {
                if let Some(focus) = field.focus.as_deref_mut() {
                    focus.modal = open;
                }
            }
            HudMessage::Edited(length) => telemetry.note_length = length,
            HudMessage::Action(request) => {
                if let Some(state) = field.state()
                    && let Some(host) = field.host.as_deref()
                    && !state.apply(&request, host, field.input.as_deref_mut(), &mut cancellations)
                {
                    debug!(target: "empire_client::hud::webview", "WebView2 HUD action {} not available", request.action_id);
                }
            }
            // After a reload the old page may have taken the map before it unloaded.
            // The page's renderer died: its old hit regions would swallow every click, so start it again.
            HudMessage::Crashed => {
                telemetry.regions.clear();
                let _ = active.show_lobby(active.lobby());
            }
            HudMessage::Ready => {
                // A fresh page has no sheet open; it reports its own when one opens.
                if let Some(focus) = field.focus.as_deref_mut() {
                    focus.modal = false;
                }
                *last_push = None;
                chart.reset();
                if active.lobby()
                    && let Some(catalog) = lobby.as_deref()
                {
                    let mut wire = catalog.0.clone();
                    wire["type"] = "lobby".into();
                    let _ = active.push(&wire.to_string());
                }
                if let Some(quality) = prefs.graphics.as_deref() {
                    let _ = active.push(&serde_json::json!({"type": "graphics", "quality": quality.id()}).to_string());
                }
                if let Some(settings) = prefs.settings.as_deref() {
                    let mut wire = settings.to_json();
                    wire["type"] = "settings".into();
                    let _ = active.push(&wire.to_string());
                }
            }
            HudMessage::Lobby(choice) => {
                if active.lobby() && lobby.is_some() {
                    commands.insert_resource(LobbyChoice(choice));
                }
            }
            HudMessage::Graphics(quality) => {
                if let Some(current) = prefs.graphics.as_deref_mut().filter(|current| **current != quality) {
                    *current = quality;
                    if let Err(error) = quality.save() {
                        warn!(target: "empire_client::hud::webview", "graphics setting not saved: {error}");
                    }
                }
            }
            HudMessage::Settings(change) => {
                if let Some(current) = prefs.settings.as_deref_mut() {
                    let next = current.merged(&change);
                    if next != *current {
                        *current = next;
                        if let Err(error) = next.save() {
                            warn!(target: "empire_client::hud::webview", "player settings not saved: {error}");
                        }
                    }
                }
            }
            HudMessage::Narrow(anchor) => {
                if let Some(input) = field.input.as_deref_mut() {
                    input.narrow_selection(anchor);
                }
            }
            HudMessage::Jump(x, y) => {
                if let Some(input) = field.input.as_deref_mut() {
                    input.focus_on(Vec3::new(x, 0.0, y));
                }
            }
            HudMessage::Order(x, y, queued) => {
                if let Some(input) = field.input.as_deref_mut() {
                    input.move_from_minimap(Vec2::new(x, y), queued);
                }
            }
            HudMessage::Menu(action) => {
                if let Some(host) = field.host.as_deref() {
                    empire_host::hud::apply_menu_action(action, host);
                }
            }
            HudMessage::Command(command) => {
                if let Some(host) = field.host.as_deref()
                    && HudState::current(host).is_some_and(|state| state.permits(&command))
                    && host.submit(command).is_ok()
                {
                    telemetry.command_count += 1;
                    info!(target: "empire_client::hud::webview", "WebView2 HUD submitted the town-center rally point to the local seat");
                }
            }
        }
    }
    // After this frame's messages, so a text field the page just focused is already marked as editing.
    if active.pointer.reclaim_focus() {
        telemetry.focus_battlefield += 1;
        let _ = active.push(r#"{"type":"blur"}"#);
    }
    if let Some(focus) = field.focus.as_deref_mut()
        && let Some(point) = cursor_in_client(active.pointer.hwnd())
    {
        focus.cursor_pixels = Some(Vec2::new(point.x as f32, point.y as f32));
        focus.pointer = telemetry.regions.iter().any(|&[left, top, right, bottom]| {
            left <= point.x && point.x < right && top <= point.y && point.y < bottom
        });
    }
    // The box drag-select draws, in physical pixels; the page divides by its own scale.
    let scale = window.scale_factor();
    let drawn = field.input.as_deref().and_then(|input| input.marquee).map(|rect| {
        [rect.min.x, rect.min.y, rect.max.x, rect.max.y].map(|v| (v * scale).round() as i32)
    });
    if drawn != *marquee {
        let wire = serde_json::json!({"type": "marquee", "rect": drawn});
        if active.push(&wire.to_string()).is_ok() {
            *marquee = drawn;
        }
    }
    for &shortcut in shortcuts.read() {
        let wire = serde_json::json!({"type": "ui", "action": shortcut.action()});
        if active.push(&wire.to_string()).is_ok() && shortcut == BattlefieldUiShortcut::Menu
            && let Some(host) = field.host.as_deref()
        {
            let _ = host.set_paused(true);
        }
    }
    // Push when the state changed, at most every PUSH_INTERVAL; a new selection shows within one push.
    let now = Instant::now();
    if !telemetry.regions.is_empty()
        && last_push.as_ref().is_none_or(|(_, sent)| now.duration_since(*sent) >= PUSH_INTERVAL)
        && let Some(state) = field.state()
    {
        let wire = state.wire();
        match last_push.as_mut() {
            // Unchanged: the state is assembled again only after another interval, not every frame.
            Some((last, sent)) if *last == wire => *sent = now,
            _ => {
                if active.push(&wire).is_ok() {
                    telemetry.hud_pushes += 1;
                    telemetry.rally_applied = telemetry.command_count > 0 && state.rally_applied;
                    *last_push = Some((wire, now));
                }
            }
        }
    }
    // The minimap keeps its own cadence (chart.rs).
    if !telemetry.regions.is_empty()
        && let Some(host) = field.host.as_deref()
    {
        let view = field.input.as_deref().and_then(BattlefieldInput::camera)
            .and_then(|entity| camera.get(entity).ok())
            .and_then(|(camera, pose)| chart::footprint(camera, pose));
        for message in chart.messages(&host.sample_view().current, view, now) {
            let _ = active.push(&message);
        }
    }
}

fn cursor_in_client(hwnd: HWND) -> Option<POINT> {
    let mut point = POINT::default();
    // SAFETY: the overlay and its HWND belong to this pump's window thread.
    if unsafe { GetCursorPos(&mut point).is_err() || !ScreenToClient(hwnd, &mut point).as_bool() } {
        return None;
    }
    Some(point)
}

fn disable(overlay: &mut Overlay, error: &windows::core::Error) {
    warn!(target: "empire_client::hud::webview", "WebView2 HUD unavailable: {error}");
    *overlay = Overlay::Disabled;
}
