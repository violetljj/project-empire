//! Opt-in Windows composition HUD exercised through the existing Bevy entry point.

mod bench;
mod bridge;
mod chart;
mod keeper;
mod lesson;
mod menu;
mod native;
mod outgoing;
mod pointer;
mod reload;
mod support;
mod research;
mod stress;

use std::{path::PathBuf, time::Instant};

use bevy::{
    camera::CameraUpdateSystems,
    ecs::system::SystemParam,
    prelude::*,
    window::{MonitorSelection, PrimaryWindow, RawHandleWrapper, WindowMode},
};
use raw_window_handle::{HasWindowHandle, RawWindowHandle};
use windows::Win32::Foundation::HWND;

use empire_client_core::{
    GraphicsQuality, HostRuntime, InputPresentation, LobbyCatalog, LobbyChoice, LobbyInputReady,
    LobbyMailbox, PlayerSettings, presentation::HudAudioCue,
};
use empire_host::runner::WorldView;
use empire_input::{BattlefieldContext, BattlefieldFocus, BattlefieldInput};

use self::{
    bridge::{CancelGate, HudMessage, HudState},
    native::{Active, Pending},
    outgoing::Outbox,
    pointer::Rect,
};

pub(super) fn install(app: &mut App) {
    let enabled = empire_client_core::webview_hud_enabled();
    app.insert_resource(HudTelemetry::default())
        .insert_resource(PlayerSettings::saved())
        .add_systems(
            Update,
            apply_display.run_if(resource_changed::<PlayerSettings>),
        );
    if enabled {
        app.add_message::<HudAudioCue>()
            .insert_non_send(Overlay::Waiting)
            .init_resource::<Outbox>()
            .add_systems(PreUpdate, pump.in_set(LobbyInputReady))
            .add_systems(
                PostUpdate,
                outgoing::send
                    .after(TransformSystems::Propagate)
                    .after(CameraUpdateSystems),
            );
    }
    if let Some(report) = std::env::var_os("EMPIRE_WEBVIEW2_STRESS") {
        stress::install(app, PathBuf::from(report));
    } else if let Some(report) = std::env::var_os("EMPIRE_WEBVIEW2_REPORT") {
        bench::install(app, PathBuf::from(report), enabled);
    }
}

#[derive(Resource, Default)]
struct HudTelemetry {
    holding_field: bool,
    // A new host frame can arrive after this frame's platform map pull.
    // Carry the input lock through the next PreUpdate until the renderer
    // can take over in Update.
    pending_field: bool,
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
fn apply_display(
    settings: Res<PlayerSettings>,
    mut window: Query<&mut Window, With<PrimaryWindow>>,
    mappings: Option<ResMut<empire_input::BattlefieldBindings>>,
) {
    if let Some(mut mappings) = mappings {
        mappings.set_camera_controls(settings.camera_speed, settings.edge_pan);
        mappings.reset_shortcuts();
        for (action, code) in settings.shortcuts() {
            if !mappings.set_shortcut(action,code) {
                warn!("unavailable shortcut: {action} -> {code}");
            }
        }
    }
    let Ok(mut window) = window.single_mut() else {
        return;
    };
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
    guided: Option<Res<'w, crate::GuidedOpening>>,
    displayed_map: Option<Res<'w, empire_client_core::BattlefieldMap>>,
    reloading: Option<Res<'w, empire_client_core::ReloadCurtain>>,
    host: Option<Res<'w, HostRuntime>>,
    presentation: Option<Res<'w, InputPresentation>>,
    locator: Option<ResMut<'w, empire_client_core::presentation::MapLocator>>,
    context: Option<Res<'w, BattlefieldContext>>,
    input: Option<ResMut<'w, BattlefieldInput>>,
    focus: Option<ResMut<'w, BattlefieldFocus>>,
}

impl HudTelemetry {
    fn cover_for_restore(&mut self, active: &Active) -> bool {
        if !self.holding_field {
            self.holding_field = active
                .push(r#"{"type":"first_frame","waiting":true,"restore":true}"#)
                .is_ok();
        }
        self.holding_field
    }
}

impl Battlefield<'_> {
    /// The local seat's HUD state for this frame, with the current selection and its command card.
    fn state(&self, frame: &WorldView) -> Option<HudState> {
        let hovered = self
            .presentation
            .as_deref()
            .and_then(InputPresentation::hovered_id);
        // Look review without window focus: `EMPIRE_HUD_REVIEW_SELECT=villager` shows the local seat's
        // entities of that definition as the selection (the input module's own selection is untouched).
        if let Ok(def) = std::env::var("EMPIRE_HUD_REVIEW_SELECT") {
            let local = self
                .context
                .as_deref()
                .and_then(|context| context.local_player_id)
                .or_else(|| frame.player_view.as_deref().map(|player| player.player_id))
                .unwrap_or(0);
            // By definition id: the view's model table holds visual keys (a camp wagon shows as `trade_cart`).
            let ids: Vec<u32> = frame
                .player_view
                .as_deref()
                .map(|player| {
                    player
                        .visible_entities()
                        .filter(|e| e.owner_id == local && e.def_id == def)
                        .map(|e| e.id)
                        .collect()
                })
                .unwrap_or_default();
            return HudState::current_for_frame(frame, &ids, hovered, self.context.as_deref());
        }
        let selected = self
            .presentation
            .as_deref()
            .map_or(&[][..], |p| p.selected_ids());
        HudState::current_for_frame(frame, selected, hovered, self.context.as_deref())
    }
}

#[allow(clippy::too_many_arguments)] // the overlay pump owns each of these once per frame
fn pump(
    mut overlay: NonSendMut<Overlay>,
    window: Query<(Entity, &Window, &RawHandleWrapper), With<PrimaryWindow>>,
    mut field: Battlefield,
    mut telemetry: ResMut<HudTelemetry>,
    mut probes: Option<ResMut<stress::Probes>>,
    mut cancellations: Local<CancelGate>,
    mut outbox: ResMut<Outbox>,
    mut page: Local<reload::PageWatch>,
    mut audio: MessageWriter<HudAudioCue>,
    mut prefs: Preferences,
    lobby: Option<Res<LobbyCatalog>>,
    mut mailbox: Option<ResMut<LobbyMailbox>>,
    mut lobby_ready: Local<bool>,
    mut menu: menu::Menu,
) {
    // A live host under the map painting is warming up, not accepting orders.
    let want_lobby = lobby.is_some();
    let primary = window.single();
    let painting = want_lobby && *lobby_ready && field.host.is_none() && matches!(*overlay, Overlay::Active(_));
    menu.set(painting || primary.as_ref().is_ok_and(|(entity, _, _)| menu::minimized(*entity)));
    let pending = std::mem::take(&mut telemetry.pending_field);
    let reloading = !want_lobby && (field.reloading.is_some() || pending);
    let mut deploying = want_lobby && field.host.as_ref().is_some_and(|host| host.is_added());
    if let Some(focus) = field.focus.as_deref_mut() {
        focus.application_active = None;
        focus.keyboard = mailbox.is_some() || reloading;
        focus.pointer = false;
        focus.cursor_pixels = None;
    }
    if field.host.as_ref().is_some_and(|host| host.is_changed()) {
        outbox.reset();
        *cancellations = CancelGate::default();
    }
    let Ok((_, window, handle)) = primary else {
        *lobby_ready = false;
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
        match result.and_then(|composition| pending.connect(hwnd, composition, want_lobby, menu.watch())) {
            Ok(active) => {
                *overlay = Overlay::Active(active);
                outbox.reset();
                info!(target: "empire_client::hud::webview", "WebView2 HUD attached by DirectComposition");
            }
            Err(error) => disable(&mut overlay, &error),
        }
    }
    let Overlay::Active(active) = &mut *overlay else {
        return;
    };
    let application_active = active.pointer.take_application_active();
    if let Some(focus) = field.focus.as_deref_mut() {
        focus.application_active = Some(application_active);
    }
    if !application_active {
        *cancellations = CancelGate::default();
    }
    active.keeper.beat();
    if active.lobby() != want_lobby {
        *lobby_ready = false;
        // In the lobby the entire window is a keyboard target, including
        // the country strip and network seats, not only the text fields.
        if !want_lobby {
            active.pointer.focus_battlefield();
        }
        if let Err(error) = active.show_lobby(want_lobby) {
            disable(&mut overlay, &error);
            return;
        }
        telemetry.regions.clear();
        outbox.reset();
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
        *lobby_ready = false;
        info!(target: "empire_client::hud::webview", "WebView2 HUD page reloaded after an edit");
        telemetry.regions.clear();
        outbox.reset();
    }
    if active.pointer.take_blur_request() {
        telemetry.focus_battlefield += 1;
        let _ = active.push(r#"{"type":"blur"}"#);
    }
    if active.pointer.take_field_press() {
        let _ = active.push(r#"{"type":"field"}"#);
    }
    telemetry.hud_left_presses = active.pointer.left_presses();
    let holding = !want_lobby && (mailbox.is_some() || reloading);
    let covered = reloading || (holding && mailbox.as_ref().is_some_and(|m| !m.terrain_ready));
    // Unlike startup, a restore reuses the page; no Ready message will arrive.
    if reloading {
        telemetry.cover_for_restore(active);
    } else if !covered && telemetry.holding_field {
        telemetry.holding_field = active
            .push(r#"{"type":"first_frame","waiting":false}"#)
            .is_err();
    }
    let mut card = None;
    while let Some(message) = active.receive() {
        // A focus change may cross both the native input queue and the
        // WebView message queue. Keep acknowledgements and UI state alive.
        if !application_active && matches!(&message,
            HudMessage::Command(_) | HudMessage::Narrow(_) | HudMessage::PickCrisis(_) | HudMessage::Jump(..) |
            HudMessage::Order(..) | HudMessage::TeamSignal(_) | HudMessage::EndCoRule) {
            continue;
        }
        // A replay's seek repositions the camera after archive_loaded, and
        // the archive closes its modal. Neither gives orders to the old map.
        let restore_notice = reloading && matches!(&message,
            HudMessage::Jump(..) | HudMessage::Modal(false) | HudMessage::Editing(false));
        if holding && !restore_notice && !matches!(&message, HudMessage::Ready | HudMessage::FieldReady |
            HudMessage::Regions{..} | HudMessage::Probe(_) | HudMessage::ResearchIndex |
            HudMessage::Crashed | HudMessage::StateStream) {
            continue;
        }
        match message {
            HudMessage::ResearchIndex => {
                if !active.lobby()
                    && let Some(host) = field.host.as_deref()
                {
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
            HudMessage::Regions { rects, dismiss } => {
                if let Some(focus) = field.focus.as_deref_mut() {
                    focus.dismiss_layer = dismiss;
                }
                if telemetry.regions != rects {
                    debug!(target: "empire_client::hud::webview", "WebView2 HUD physical hit regions: {rects:?}");
                }
                telemetry.regions = rects;
            }
            HudMessage::Probe(probe) => {
                if probe["kind"] == "fieldUi" {
                    if empire_client_core::support::probe_ui() {
                        println!("EMPIRE_UI_FRAME {probe}");
                    }
                    continue;
                }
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
                let Some(host) = field.host.as_deref() else {
                    continue;
                };
                // Clock and save controls need no command card. All plate clicks
                // in this input batch see the same selection, before Update.
                if empire_host::hud::apply_match_action(&request, host).is_some() {
                    continue;
                }
                if !application_active {
                    continue;
                }
                let view = host.sample_view();
                if card
                    .as_ref()
                    .is_none_or(|state: &HudState| state.tick != view.current.tick)
                {
                    card = field.state(&view.current);
                }
                if let Some(state) = card.as_ref() {
                    if state.apply(
                        &request,
                        host,
                        field.input.as_deref_mut(),
                        &mut cancellations,
                    ) {
                        outbox.command(state.tick);
                    } else {
                        debug!(target: "empire_client::hud::webview", "WebView2 HUD action {} not available", request.action_id);
                    }
                }
            }
            // After a reload the old page may have taken the map before it unloaded.
            // The page's renderer died: its old hit regions would swallow every click, so start it again.
            HudMessage::Crashed => {
                *lobby_ready = false;
                telemetry.regions.clear();
                let _ = active.show_lobby(active.lobby());
            }
            HudMessage::StateStream => outbox.listen(!active.lobby()),
            HudMessage::Ready => {
                outbox.listen(false);
                if empire_client_core::support::probe_ui() {
                    let _ = active.push(r#"{"type":"probe_ui"}"#);
                }
                if holding {
                    let wire = if covered {
                        r#"{"type":"first_frame","waiting":true}"#
                    } else {
                        r#"{"type":"first_frame","waiting":false}"#
                    };
                    telemetry.holding_field = active.push(wire).is_err() || covered;
                }
                // A fresh page has no sheet open; it reports its own when one opens.
                if let Some(focus) = field.focus.as_deref_mut() {
                    focus.modal = false;
                    focus.dismiss_layer = false;
                }
                outbox.reset();
                if active.lobby()
                    && let Some(catalog) = lobby.as_deref()
                {
                    let mut wire = catalog.0.clone();
                    wire["type"] = "lobby".into();
                    *lobby_ready = active.push(&wire.to_string()).is_ok();
                    deploying = field.host.is_some();
                    let _ = active.focus_editor();
                    if let Some(messages) = mailbox.as_deref_mut() {
                        messages.page_ready();
                    }
                }
                if let Some(quality) = prefs.graphics.as_deref() {
                    let _ = active.push(
                        &serde_json::json!({"type": "graphics", "quality": quality.id()})
                            .to_string(),
                    );
                }
                if let Some(settings) = prefs.settings.as_deref() {
                    let mut wire = settings.to_json();
                    wire["type"] = "settings".into();
                    let _ = active.push(&wire.to_string());
                }
            }
            HudMessage::FieldReady => {
                if !want_lobby && !covered && let Some(messages) = mailbox.as_deref_mut() {
                    messages.battlefield_ready = true;
                }
            }
            HudMessage::Lobby(choice) => {
                if want_lobby && field.host.is_none() && let Some(messages) = mailbox.as_deref_mut() {
                    messages.submit(LobbyChoice(choice));
                }
            }
            HudMessage::Diagnostics => {
                if !active.lobby() && let Some(host) = field.host.as_deref() {
                    let (generation, view) = host.sample_with_generation();
                    let echo = field.presentation.as_deref().and_then(|p| p.order_echoes().last());
                    let info = support::preview(&view.current, echo, prefs.graphics.as_deref(), prefs.settings.as_deref(),
                        host.lan_revision().is_some(), host.recent_submission(generation));
                    let _ = active.push(&info);
                }
            }
            HudMessage::Graphics(quality) => {
                if let Some(current) = prefs
                    .graphics
                    .as_deref_mut()
                    .filter(|current| **current != quality)
                {
                    *current = quality;
                    if let Err(error) = quality.save() {
                        warn!(target: "empire_client::hud::webview", "graphics setting not saved: {error}");
                        let _ = active.push(r#"{"type":"ui","action":"settings_not_saved"}"#);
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
                            let _ = active.push(r#"{"type":"ui","action":"settings_not_saved"}"#);
                        }
                    }
                    // Also echo refused edits, so even a stale page shows the actual bindings.
                    let mut wire = current.to_json();
                    wire["type"] = "settings".into();
                    let _ = active.push(&wire.to_string());
                }
            }
            HudMessage::Narrow(anchor) => {
                if let Some(input) = field.input.as_deref_mut() {
                    input.narrow_selection(anchor);
                }
            }
            HudMessage::PickCrisis(regiment) => {
                if let Some(input) = field.input.as_deref_mut() {
                    input.pick_crisis(regiment);
                }
            }
            HudMessage::Jump(x, y, pan) => {
                if let Some(input) = field.input.as_deref_mut() {
                    input.focus_on(Vec3::new(x, 0.0, y));
                    if let Some(locator) = field.locator.as_deref_mut() {
                        locator.0 = (!pan).then_some(Vec2::new(x, y));
                    }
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
            HudMessage::Review(action) => {
                if let Some(host) = field.host.as_deref() {
                    let _ = host.review_action(action);
                }
            }
            HudMessage::TeamSignal(signal) => {
                if let Some(host) = field.host.as_deref() {
                    let selected = field.presentation.as_deref().map_or(&[][..], |p| p.selected_ids());
                    let signal = signal.for_selection(&host.sample_view().current, selected);
                    let _ = host.send_team_signal(signal);
                }
            }
            HudMessage::EndCoRule => {
                if let Some(host) = field.host.as_deref() {
                    let _ = host.end_co_rule();
                }
            }
            HudMessage::NetworkPaint(confirmed) => {
                if let Some(host) = field.host.as_deref() {
                    host.lan_hud_painted(confirmed);
                }
            }
            HudMessage::Command(command) => {
                if let Some(host) = field.host.as_deref()
                    && let Some(state) = HudState::current(host)
                    && state.permits(&command)
                    && host.submit(command).is_ok()
                {
                    outbox.command(state.tick);
                    telemetry.command_count += 1;
                    info!(target: "empire_client::hud::webview", "WebView2 HUD submitted the town-center rally point to the local seat");
                }
            }
        }
    }
    if deploying {
        let _ = active.push(r#"{"type":"deploying"}"#);
    }
    if want_lobby
        && *lobby_ready
        && let Some(mut messages) = mailbox
    {
        messages.flush(|wire| active.push(wire).is_ok());
    }
    // After this frame's messages, so a text field the page just focused is already marked as editing.
    if active.pointer.reclaim_focus() {
        telemetry.focus_battlefield += 1;
        let _ = active.push(r#"{"type":"blur"}"#);
    }
    let field_gesture = active.pointer.take_field_gesture();
    if let Some(focus) = field.focus.as_deref_mut() && focus.keyboard {
        focus.pointer = true;
        return;
    }
    if let Some(focus) = field.focus.as_deref_mut()
        && let Some(point) = field_gesture.or_else(|| active.pointer.cursor_in_client())
    {
        focus.cursor_pixels = Some(Vec2::new(point.x as f32, point.y as f32));
        focus.pointer = field_gesture.is_none()
            && telemetry.regions.iter().any(|&[left, top, right, bottom]| {
                left <= point.x && point.x < right && top <= point.y && point.y < bottom
            });
    }
}

fn disable(overlay: &mut Overlay, error: &windows::core::Error) {
    warn!(target: "empire_client::hud::webview", "WebView2 HUD unavailable: {error}");
    support::unavailable();
    *overlay = Overlay::Disabled;
}
