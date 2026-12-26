//! Deliver after native input and camera propagation, not while polling last frame's messages.
use std::{
    sync::{Arc, Weak},
    time::{Duration, Instant},
};

use bevy::{prelude::*, window::PrimaryWindow};
use empire_host::{SimSpeed, network::LanStatus, runner::WorldView};
use empire_input::{BattlefieldInput, BattlefieldUiShortcut};

use super::{Battlefield, HudTelemetry, Overlay, chart};
mod field;
mod status;

const STATUS_INTERVAL: Duration = Duration::from_millis(100);
const HOVER_INTERVAL: Duration = Duration::from_millis(50);

#[derive(Default, Resource)]
pub(super) struct Outbox {
    chart: chart::Chart,
    stream: status::Stream,
    marquee: Option<[i32; 4]>,
    field: field::Field,
    cadence: Cadence,
    echo: Option<u32>,
    room_check: Option<Instant>,
    room_revision: Option<u64>,
    load_generation: u64,
    archive_revision: u64,
    review_only: bool,
    room: Option<(LanStatus, Option<u64>)>,
}

impl Outbox {
    pub(super) fn listen(&mut self, enabled: bool) {
        self.stream.reset();
        self.stream.enabled = enabled;
        self.cadence.sent = None;
    }

    pub(super) fn reset(&mut self) {
        self.chart.reset();
        self.stream.reset();
        self.marquee = None;
        self.field = field::Field::default();
        self.cadence = Cadence::default();
        self.echo = None;
        self.room_check = None;
        self.room_revision = None;
        self.archive_revision = 0;
        self.review_only = false;
        self.room = None;
    }

    pub(super) fn command(&mut self, tick: u32) {
        self.cadence.pending = Some(tick);
    }
}

#[derive(Default)]
struct Cadence {
    sent: Option<Instant>,
    frame: Weak<WorldView>,
    tick: u32,
    paused: bool,
    speed: SimSpeed,
    selected: Vec<u32>,
    forecast: Option<field::ForecastKey>,
    pending: Option<u32>,
}

impl Cadence {
    fn due(
        &self,
        frame: &Arc<WorldView>,
        selected: &[u32],
        forecast: Option<field::ForecastKey>,
        now: Instant,
    ) -> bool {
        let Some(sent) = self.sent else { return true };
        if self.selected.as_slice() != selected
            || self.speed != frame.speed
            || self.paused != frame.paused
            || frame.tick < self.tick
            || (frame.tick == self.tick && self.frame.as_ptr() != Arc::as_ptr(frame))
            || self.pending.is_some_and(|tick| tick != frame.tick)
        {
            return true;
        }
        let elapsed = now.duration_since(sent);
        if self.forecast != forecast && elapsed >= HOVER_INTERVAL {
            return true;
        }
        // A save list is published through the same view, even during pause.
        elapsed >= STATUS_INTERVAL
            && (frame.tick != self.tick
                || frame
                    .pending_saves
                    .as_ref()
                    .is_some_and(|list| list.try_lock().is_ok_and(|entries| entries.is_some())))
    }

    fn delivered(
        &mut self,
        frame: &Arc<WorldView>,
        selected: &[u32],
        forecast: Option<field::ForecastKey>,
        now: Instant,
    ) {
        self.sent = Some(now);
        self.frame = Arc::downgrade(frame);
        self.tick = frame.tick;
        self.paused = frame.paused;
        self.speed = frame.speed;
        selected.clone_into(&mut self.selected);
        self.forecast = forecast;
        // A selection or clock push on the submission tick is not confirmation.
        self.pending = self.pending.filter(|&tick| tick == frame.tick);
    }
}

pub(super) fn send(
    overlay: NonSend<Overlay>,
    field: Battlefield,
    window: Query<&Window, With<PrimaryWindow>>,
    camera: Query<(&Camera, &GlobalTransform)>,
    mut shortcuts: MessageReader<BattlefieldUiShortcut>,
    mut telemetry: ResMut<HudTelemetry>,
    mut outbox: ResMut<Outbox>,
) {
    let Overlay::Active(active) = &*overlay else {
        return;
    };
    let Ok(window) = window.single() else { return };
    let Some(host) = field.host.as_deref() else { return };
    if telemetry.regions.is_empty() || active.lobby() {
        return;
    }
    let (generation, sample) = host.sample_with_generation();
    let frame = sample.current;
    // Cover before publishing the first state of a *different* map, not
    // one pump later. A host load can finish between the PreUpdate map
    // pull and this PostUpdate; same-map F8 recreates an equal Arc.
    if generation != 0 && generation != outbox.load_generation {
        telemetry.pending_field = field
            .displayed_map
            .as_ref()
            .zip(frame.native_map.as_ref())
            .is_some_and(|(map, next)| map.document != *next);
    }
    if (field.reloading.is_some() || telemetry.pending_field)
        && !telemetry.cover_for_restore(active)
    {
        return;
    }
    if generation != outbox.load_generation {
        // A new battle starts at zero. Loading the *same* tick after a
        // pause must still reset transient UI, but not on ordinary resets.
        if generation != 0 {
            let archive = host.archive_status();
            let boundary = serde_json::json!({
                "type":"archive_loaded", "loadGeneration":generation, "tick":frame.tick,
                "review":archive.review, "practice":archive.practice,
                "receipt":archive.load_receipt(generation),
            });
            if active.push(&boundary.to_string()).is_err() { return; }
            shortcuts.clear();
        }
        outbox.reset();
        outbox.load_generation = generation;
    }
    let revision = host.archive_revision();
    if revision != outbox.archive_revision {
        let status = host.archive_status();
        let review = status.review;
        let wire = serde_json::json!({"type":"archive_state", "state":status});
        if active.push(&wire.to_string()).is_ok() {
            outbox.archive_revision = revision;
            if outbox.review_only != review {
                outbox.review_only = review;
                outbox.cadence.sent = None;
            }
        }
    }
    // The page divides physical pixels by its own scale.
    let scale = window.scale_factor();
    let drawn = field
        .input
        .as_deref()
        .and_then(|input| input.marquee)
        .map(|rect| {
            [rect.min.x, rect.min.y, rect.max.x, rect.max.y].map(|v| (v * scale).round() as i32)
        });
    if drawn != outbox.marquee {
        let wire = serde_json::json!({"type": "marquee", "rect": drawn});
        if active.push(&wire.to_string()).is_ok() {
            outbox.marquee = drawn;
        }
    }
    for &shortcut in shortcuts.read() {
        let wire = serde_json::json!({"type": "ui", "action": shortcut.action()});
        if active.push(&wire.to_string()).is_ok()
            && shortcut == BattlefieldUiShortcut::Menu
            && let Some(host) = field.host.as_deref()
        {
            let _ = host.set_paused(true);
        }
    }
    let now = Instant::now();
    // A keyboard tool, rotation and cancellation still move while paused.
    let placing = field.input.as_deref().and_then(BattlefieldInput::pending_build);
    let sites = field.presentation.as_deref()
        .filter(|p| placing.is_some() && placing == p.placement_def_id())
        .map_or(&[][..], |p|p.placement_sites());
    outbox.field.placement(&frame,placing,sites,now,|wire|active.push(wire).is_ok());
    // Publish pending input, acknowledgements, markers and recovery on the
    // next frame. Only the displayed countdown needs periodic polling.
    if let Some(revision) = host.lan_revision()
        && (outbox.room_revision != Some(revision)
            || outbox.room_check.is_none_or(|at| now.duration_since(at) >= Duration::from_millis(200)))
    {
        outbox.room_check = Some(now);
        outbox.room_revision = Some(revision);
        if let Some(status) = host.lan_status() {
            let seconds = status.live.remaining_seconds();
            if outbox
                .room
                .as_ref()
                .is_none_or(|(last, countdown)| last != &status || seconds != *countdown)
                && active.push(&network_wire(&status, seconds)).is_ok()
            {
                outbox.room = Some((status, seconds));
            }
        }
    }
    let presentation = field.presentation.as_deref();
    let selected = presentation.map_or(&[][..], |p| p.selected_ids());
    let encounter = field::encounter(&frame, selected, presentation.and_then(|p| p.hovered_id()));
    let forecast = encounter.map(|f| f.key);
    let echo = presentation
        .and_then(|p| p.order_echoes().last())
        .map(|e| e.seq);
    if echo != outbox.echo {
        outbox.echo = echo;
        if echo.is_some() && outbox.cadence.sent.is_some() && outbox.cadence.pending.is_none() {
            outbox.command(frame.tick);
        }
    }
    let due = outbox.cadence.due(&frame, selected, forecast, now);
    if let Some(input) = field.input.as_deref() {
        let hints = input.field_context();
        let app_active = field.focus.as_deref().and_then(|f| f.application_active).unwrap_or(true);
        let line = presentation.and_then(|p| p.formation_line());
        // Never delay the first or final frame; sample continuous dragging
        // at hover cadence, including when the simulation is paused.
        let changed = outbox.field.line != line
            && (line.is_none() || outbox.field.line_checked.is_none_or(|at| now.duration_since(at) >= HOVER_INTERVAL));
        if due || outbox.field.input != Some(hints) || outbox.field.active != Some(app_active) || changed {
            let projection = input.camera().and_then(|entity|camera.get(entity).ok());
            let tactical = field::wire(&frame, selected, encounter, hints, projection, line, app_active);
            if tactical == outbox.field.last || active.push(&tactical).is_ok() {
                outbox.field.last = tactical;
                outbox.field.input = Some(hints);
                outbox.field.active = Some(app_active);
                outbox.field.line = line;
                outbox.field.line_checked = line.map(|_| now);
            }
        }
    }
    if due && let Some(state) = field.state(&frame)
    {
        // A spectator can have a city and all its controls, just like a player
        // with insufficient funds. Do not infer order rights from disabled tiles.
        if outbox.cadence.sent.is_none() {
            let read_only =
                frame.observing || outbox.review_only || field.context.as_deref().is_some_and(|c| c.read_only);
            let _ = active
                .push(&serde_json::json!({"type": "seat", "observing": read_only}).to_string());
        }
        // This optional companion is sampled with the card, before the page renders it.
        if field.guided.is_some()
            && let Some(data) = super::lesson::snapshot(&frame, presentation)
        {
            let _ = active.push(&data.to_string());
        }
        let wire = state.wire();
        let full = wire.len();
        if outbox.cadence.sent.is_none() || state.tick < outbox.cadence.tick {
            outbox.stream.reset();
        }
        if let Some(sent) = outbox.stream.post(wire, |json| active.push(json).is_ok()) {
            outbox.chart.status(sent, full);
            telemetry.hud_pushes += 1;
            telemetry.rally_applied = telemetry.command_count > 0 && state.rally_applied;
            outbox.cadence.delivered(&frame, selected, forecast, now);
        }
    }
    // Chart retains its independent marks / terrain update rates.
    if !outbox.chart.due(now) {
        return;
    }
    let view = field
        .input
        .as_deref()
        .and_then(BattlefieldInput::camera)
        .and_then(|entity| camera.get(entity).ok())
        .and_then(|(camera, pose)| chart::footprint(camera, pose));
    outbox
        .chart
        .send(&frame, view, now, |message| active.push(message).is_ok());
}

fn network_wire(status: &LanStatus, seconds: Option<u64>) -> String {
    let room = &status.room;
    // 'issue' can contain a private URL. Send only typed presentation data.
    serde_json::json!({
        "type": "network", "host": status.you == room.host_client_id,
        "you": status.you, "yourSeat": status.your_seat, "connected": status.connected,
        "leader": room.host_client_id, "seats": room.seats, "phase": room.phase,
        "allowAutopilot": room.config.allow_autopilot, "pauseReason": room.pause_reason,
        "diplomacyLocked": room.config.diplomacy_locked, "mapSize": room.config.map_size,
        "ticksPerSecond": empire_contracts::generated::SIM_TPS,
        "seconds": seconds, "live": status.live,
    })
    .to_string()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn room_control_is_live_but_diagnostics_and_secrets_stay_native() {
        let mut status = LanStatus {
            room: serde_json::from_value(serde_json::json!({
                "roomCode":"SECRET", "hostClientId":"b", "phase":"playing",
                "config": {"seed":42, "allowAutopilot":true}, "seats":[]
            }))
            .unwrap(),
            you: "a".into(),
            your_seat: 0,
            connected: true,
            issue: Some("ws://server/?token=private".into()),
            live: Default::default(),
        };
        let wire = network_wire(&status, None);
        assert!(!wire.contains("SECRET") && !wire.contains("private"));
        let first: serde_json::Value = serde_json::from_str(&wire).unwrap();
        assert_eq!(first["host"], false);
        assert_eq!(first["allowAutopilot"], true);
        status.room.host_client_id = "a".into();
        let next: serde_json::Value =
            serde_json::from_str(&network_wire(&status, Some(3))).unwrap();
        assert_eq!(next["host"], true);
        assert_eq!(next["seconds"], 3);
    }

    fn frame(tick: u32) -> Arc<WorldView> {
        Arc::new(WorldView {
            tick,
            ..Default::default()
        })
    }

    #[test]
    fn unchanged_view_sleeps_but_select_and_clear_never_wait_for_a_tick() {
        let now = Instant::now();
        let frame = frame(50);
        let mut c = Cadence::default();
        assert!(c.due(&frame, &[], None, now));
        c.delivered(&frame, &[], None, now);
        assert!(!c.due(&frame, &[], None, now + STATUS_INTERVAL * 10));
        assert!(c.due(&frame, &[2], None, now));
        c.delivered(&frame, &[2], None, now);
        assert!(c.due(&frame, &[], None, now));
        assert!(c.due(&frame, &[3], None, now));
    }

    #[test]
    fn rapid_hover_only_delivers_the_latest_forecast() {
        use field::ForecastKey::{Company, Loose};
        let now = Instant::now();
        let frame = frame(12);
        let mut c = Cadence::default();
        c.delivered(&frame, &[7], None, now);
        for id in 1..50 {
            assert!(!c.due(
                &frame,
                &[7],
                Some(Loose(id)),
                now + Duration::from_millis(id as u64)
            ));
        }
        let due = now + HOVER_INTERVAL;
        assert!(c.due(&frame, &[7], Some(Loose(50)), due));
        c.delivered(&frame, &[7], Some(Loose(50)), due);
        assert!(!c.due(&frame, &[7], Some(Loose(50)), due + HOVER_INTERVAL));
        assert!(c.due(&frame, &[7], Some(Loose(51)), due + HOVER_INTERVAL));
        assert!(c.due(&frame, &[7], Some(Company(50)), due + HOVER_INTERVAL));
        assert!(c.due(&frame, &[7], None, due + HOVER_INTERVAL));
    }

    #[test]
    fn command_waits_for_new_boundary_even_across_same_tick_selection() {
        let now = Instant::now();
        let (before, after) = (frame(11), frame(12));
        let mut c = Cadence::default();
        c.delivered(&before, &[3], None, now);
        assert!(!c.due(&after, &[3], None, now + HOVER_INTERVAL));
        assert!(c.due(&after, &[3], None, now + STATUS_INTERVAL));
        c.pending = Some(11);
        assert!(!c.due(&before, &[3], None, now));
        c.delivered(&before, &[4], None, now);
        assert!(c.due(&after, &[4], None, now));
        c.delivered(&after, &[4], None, now);
        assert!(!c.due(&frame(13), &[4], None, now));
    }

    #[test]
    fn pause_speed_saves_and_reload_are_not_hidden_by_a_stable_tick() {
        let now = Instant::now();
        let mut c = Cadence::default();
        c.delivered(&frame(42), &[], None, now);
        let paused = Arc::new(WorldView {
            tick: 43,
            paused: true,
            pending_saves: Some(Default::default()),
            ..Default::default()
        });
        assert!(c.due(&paused, &[], None, now));
        c.delivered(&paused, &[], None, now);
        assert!(!c.due(&paused, &[], None, now + STATUS_INTERVAL));
        *paused.pending_saves.as_ref().unwrap().lock().unwrap() = Some(vec![]);
        assert!(c.due(&paused, &[], None, now + STATUS_INTERVAL));
        let restored = Arc::new((*paused).clone());
        assert!(c.due(&restored, &[], None, now));
        let faster = Arc::new(WorldView {
            tick: 44,
            paused: true,
            speed: SimSpeed::Double,
            ..Default::default()
        });
        assert!(c.due(&faster, &[], None, now));
    }
}
