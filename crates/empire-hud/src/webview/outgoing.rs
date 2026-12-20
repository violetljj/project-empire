//! Deliver after native input and camera propagation, not while polling last frame's messages.
use std::{
    sync::{Arc, Weak},
    time::{Duration, Instant},
};

use bevy::{prelude::*, window::PrimaryWindow};
use empire_host::{SimSpeed, input::placement::BuildIssue, network::LanStatus, runner::WorldView};
use empire_input::{BattlefieldInput, BattlefieldUiShortcut};

use super::{Battlefield, HudTelemetry, Overlay, chart};

const STATUS_INTERVAL: Duration = Duration::from_millis(100);
const HOVER_INTERVAL: Duration = Duration::from_millis(50);

#[derive(Default, Resource)]
pub(super) struct Outbox {
    chart: chart::Chart,
    marquee: Option<[i32; 4]>,
    placing: Option<String>,
    issue: Option<BuildIssue>,
    cadence: Cadence,
    echo: Option<u32>,
    room_check: Option<Instant>,
    room: Option<(LanStatus, Option<u64>)>,
}

impl Outbox {
    pub(super) fn reset(&mut self) {
        self.chart.reset();
        self.marquee = None;
        self.placing = None;
        self.issue = None;
        self.cadence = Cadence::default();
        self.echo = None;
        self.room_check = None;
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
    forecast: Option<i32>,
    pending: Option<u32>,
}

impl Cadence {
    fn due(
        &self,
        frame: &Arc<WorldView>,
        selected: &[u32],
        forecast: Option<i32>,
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
        forecast: Option<i32>,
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

// Hover only changes the card for a regiment forecast. Moving between riders
// in one enemy regiment should not rebuild the entire settlement ledger.
fn forecast_target(frame: &WorldView, selected: &[u32], hovered: Option<u32>) -> Option<i32> {
    let target = hovered?;
    let own = *selected.first()?;
    let regiment = |id| {
        let index = frame.entities.binary_search_by_key(&id, |e| e.id).ok()?;
        let actor = &frame.entities[index];
        Some((actor.owner_id, actor.regiment_id?))
    };
    let (a, _) = regiment(own)?;
    let (b, enemy) = regiment(target)?;
    (a != b).then_some(enemy)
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
    // A build tool can also be selected by hotkey and cancelled in the field,
    // even while paused. Report the native tool, not the last WebView click.
    let placing = field
        .input
        .as_deref()
        .and_then(BattlefieldInput::pending_build);
    let issue = field
        .presentation
        .as_deref()
        .filter(|p| placing.is_some() && placing == p.placement_def_id())
        .and_then(|p| p.placement_sites().first()?.issue);
    if placing != outbox.placing.as_deref() || issue != outbox.issue {
        let wire = serde_json::json!({"type": "placement", "building": placing,
        "issue": issue.map(|why| match why {
            BuildIssue::Blocked => "blocked",
            BuildIssue::Cliff => "cliff",
            BuildIssue::OutsideInfluence => "outside",
            BuildIssue::Funds => "funds",
        })});
        if active.push(&wire.to_string()).is_ok() {
            outbox.placing = placing.map(str::to_owned);
            outbox.issue = issue;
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
    let Some(host) = field.host.as_deref() else {
        return;
    };
    if telemetry.regions.is_empty() || active.lobby() {
        return;
    }
    let frame = host.sample_view().current;
    let now = Instant::now();
    // Relay controls and recovery may change without a single simulation tick.
    if outbox
        .room_check
        .is_none_or(|at| now.duration_since(at) >= Duration::from_millis(200))
    {
        outbox.room_check = Some(now);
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
    let forecast = forecast_target(&frame, selected, presentation.and_then(|p| p.hovered_id()));
    let echo = presentation
        .and_then(|p| p.order_echoes().last())
        .map(|e| e.seq);
    if echo != outbox.echo {
        outbox.echo = echo;
        if echo.is_some() && outbox.cadence.sent.is_some() && outbox.cadence.pending.is_none() {
            outbox.command(frame.tick);
        }
    }
    if outbox.cadence.due(&frame, selected, forecast, now)
        && let Some(state) = field.state(&frame)
    {
        // A spectator can have a city and all its controls, just like a player
        // with insufficient funds. Do not infer order rights from disabled tiles.
        if outbox.cadence.sent.is_none() {
            let read_only =
                frame.observing || field.context.as_deref().is_some_and(|c| c.read_only);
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
        if active.push(&wire).is_ok() {
            outbox.chart.status(wire.len());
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
        let now = Instant::now();
        let frame = frame(12);
        let mut c = Cadence::default();
        c.delivered(&frame, &[7], None, now);
        for id in 1..50 {
            assert!(!c.due(
                &frame,
                &[7],
                Some(id),
                now + Duration::from_millis(id as u64)
            ));
        }
        let due = now + HOVER_INTERVAL;
        assert!(c.due(&frame, &[7], Some(50), due));
        c.delivered(&frame, &[7], Some(50), due);
        assert!(!c.due(&frame, &[7], Some(50), due + HOVER_INTERVAL));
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
