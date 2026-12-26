//! Wall-clock frame timing and authoritative observer state for desktop match QA.
use std::time::{Duration, Instant};

use bevy::prelude::*;
use empire_client_core::{BattlefieldMap, HostRuntime};
use serde_json::json;

pub(super) fn install(app: &mut App) {
    if std::env::var("EMPIRE_MATCH_PROBE").as_deref() == Ok("1") {
        app.add_systems(First, sample);
        #[cfg(debug_assertions)]
        if std::env::var_os("EMPIRE_LAN_PICKER_FIXTURE").is_some() {
            app.add_systems(First, drive_lan_fixture);
        }
    }
}

#[cfg(debug_assertions)]
struct LanFixture {
    config: serde_json::Value,
    scout_samples: Vec<(u32, u32, i32, i32)>,
    accelerated: bool,
    moved: bool,
    requested_pause: bool,
    held: bool,
    replay: Option<std::sync::mpsc::Receiver<Option<empire_host::network::LanReplay>>>,
}

#[cfg(debug_assertions)]
impl Default for LanFixture {
    fn default() -> Self {
        Self {
            config: std::env::var("EMPIRE_LAN_PICKER_FIXTURE")
                .ok()
                .and_then(|value| serde_json::from_str(&value).ok())
                .unwrap_or_default(),
            scout_samples: Vec::new(),
            accelerated: false,
            moved: false,
            requested_pause: false,
            held: false,
            replay: None,
        }
    }
}

#[cfg(debug_assertions)]
fn drive_lan_fixture(
    runtime: Option<Res<HostRuntime>>,
    map: Option<Res<BattlefieldMap>>,
    mut fixture: Local<LanFixture>,
) {
    let (Some(runtime), Some(map)) = (runtime, map) else {
        return;
    };
    let Some(status) = runtime.lan_status() else {
        return;
    };
    let view = runtime.sample_view().current;
    let audit_all = fixture.config["auditAll"] == true;
    // The paired long trial sends opposite moves around ticks 480 and 675.
    // Observe the local player's actual scout, independently of lockstep ACKs.
    if audit_all
        && (400..=1050).contains(&view.tick)
        && fixture.scout_samples.len() < 256
        && let Some(id) = map
            .initial_entities
            .iter()
            .find(|e| e.owner_id == status.your_seat && e.def_id == "scout_cavalry")
            .map(|e| e.id)
        && let Some(unit) = view
            .entities
            .iter()
            .find(|e| e.id == id && e.owner_id == status.your_seat)
        && fixture
            .scout_samples
            .last()
            .is_none_or(|&(tick, _, x, y)| tick < view.tick && (x != unit.x || y != unit.y))
    {
        fixture.scout_samples.push((view.tick, id, unit.x, unit.y));
    }
    if !fixture.accelerated
        && fixture.config["doubleSpeed"] == true
        && view.tick > 0
        && status.room.host_client_id == status.you
    {
        fixture.accelerated = runtime.set_speed(empire_host::SimSpeed::Double).is_ok();
    }
    if !fixture.moved
        && let Some(dx) = fixture.config["moveBy"].as_i64()
        && fixture.config["moveAt"]
            .as_u64()
            .is_some_and(|tick| u64::from(view.tick) >= tick)
        && let Some(scout) = map
            .initial_entities
            .iter()
            .find(|entity| entity.owner_id == status.your_seat && entity.def_id == "scout_cavalry")
    {
        let [x, y, _] = scout.position;
        let order = json!({ "type": "move", "playerId": status.your_seat, "entityIds": [scout.id],
            "target": { "x": i64::from(x) + dx, "y": y } });
        if let Ok(command) = serde_json::from_value(order)
            && runtime.submit(command).is_ok()
        {
            println!(
                "EMPIRE_LAN_PROBE_ORDER tick={} entity={} dx={dx}",
                view.tick, scout.id
            );
            fixture.moved = true;
        }
    }
    if !fixture.held
        && fixture.config["pauseAt"]
            .as_u64()
            .is_some_and(|tick| u64::from(view.tick) >= tick)
    {
        // Export from both peers only after the room has acknowledged
        // the pause, not from the host while its pause is still in flight.
        if status.room.paused == Some(true) {
            fixture.replay = runtime.request_lan_replay().ok();
            fixture.held = fixture.replay.is_some();
        } else if !fixture.requested_pause && status.room.host_client_id == status.you {
            fixture.requested_pause = runtime.set_paused(true).is_ok();
        }
    }
    if let Some(receiver) = &fixture.replay
        && let Ok(Some(replay)) = receiver.try_recv()
    {
        let mut authors: Vec<_> = replay.orders_by_client().into_values().collect();
        authors.sort_unstable();
        let count = replay.turn_hashes.len();
        let limit = if audit_all { 8192 } else { 512 };
        let mut receipt = json!({
            "orders":authors, "tick":replay.replay.final_tick,
            "turns":count, "hashKind":replay.hash_kind, "world":replay.final_world_hash,
            "tail":&replay.turn_hashes[count.saturating_sub(limit)..],
        });
        if audit_all && count <= limit && replay.lockstep_turns.len() == count {
            // Include variable-length boundaries. Never serialize the bundle
            // itself: it contains client identities, not just game commands.
            let mut edges = Vec::with_capacity(count);
            let mut moves = Vec::new();
            for turn in &replay.lockstep_turns {
                let ticks = turn.ticks.unwrap_or(status.room.config.turn_ticks);
                edges.push((turn.turn, turn.start_tick, ticks, turn.commands.len()));
                for entry in &turn.commands {
                    if moves.len() < 16 && entry.command.wire_type() == "move" {
                        moves.push((turn.turn, &entry.command));
                    }
                }
            }
            receipt["edges"] = json!(edges);
            receipt["moves"] = json!(moves);
            // Frame observations can differ between windows. Do not mix
            // these into the authoritative receipt being compared.
            println!("EMPIRE_LAN_PROBE_SCOUTS {}", json!(fixture.scout_samples));
        }
        println!("EMPIRE_LAN_PROBE_AUTHORS {receipt}");
        fixture.replay = None;
    }
}

#[derive(Default)]
struct Probe {
    previous_frame: Option<Instant>,
    window_start: Option<(Instant, u32)>,
    intervals_ms: Vec<f64>,
    last_state: Option<(Instant, bool, bool, bool)>,
}

impl Probe {
    fn frame(&mut self, now: Instant, tick: u32) {
        let (start, begin_tick) = *self.window_start.get_or_insert((now, tick));
        if let Some(previous) = self.previous_frame.replace(now) {
            self.intervals_ms
                .push(now.duration_since(previous).as_secs_f64() * 1_000.0);
        }
        let elapsed = now.duration_since(start);
        if elapsed < Duration::from_secs(5) || self.intervals_ms.is_empty() {
            return;
        }
        self.intervals_ms.sort_unstable_by(f64::total_cmp);
        let frames = self.intervals_ms.len();
        let rank = (99 * frames).div_ceil(100);
        let window = json!({
            "beginTick": begin_tick,
            "endTick": tick,
            "frames": frames,
            "elapsedMs": elapsed.as_secs_f64() * 1_000.0,
            "meanFps": frames as f64 / elapsed.as_secs_f64(),
            "frameMsP99": self.intervals_ms[rank - 1],
            "fpsP99": 1_000.0 / self.intervals_ms[frames - rank],
        });
        println!("EMPIRE_MATCH_FRAMES {window}");
        self.window_start = Some((now, tick));
        self.intervals_ms.clear();
    }
}

fn sample(
    runtime: Option<Res<HostRuntime>>,
    map: Option<Res<BattlefieldMap>>,
    mut probe: Local<Probe>,
) {
    let (Some(runtime), Some(map)) = (runtime, map) else {
        return;
    };
    let view = runtime.sample_view().current;
    let Some(player) = view.player_view.as_ref() else {
        return;
    };
    let now = Instant::now();
    probe.frame(now, view.tick);
    let ended = player.match_ended;
    let has_outcome = view.outcome.is_some();
    if probe
        .last_state
        .is_some_and(|(last, last_paused, last_outcome, last_ended)| {
            now.duration_since(last) < Duration::from_secs(1)
                && (last_paused, last_outcome, last_ended) == (view.paused, has_outcome, ended)
        })
    {
        return;
    }
    // First can observe the simulation's new tick before PreUpdate installs
    // the corresponding Bevy map. Keep the frame interval above but don't
    // attribute a restored army to yesterday's battlefield (or throttle the
    // first coherent sample for a whole second).
    if view.native_map.as_ref().is_some_and(|doc| {
        !std::sync::Arc::ptr_eq(doc, &map.document) && *doc != map.document
    }) {
        return;
    }
    probe.last_state = Some((now, view.paused, has_outcome, ended));
    let teams: Vec<_> = map.seats.iter().map(|seat| seat.team).collect();
    let co_rulers = runtime.network_hud().co_rule.map(|hud| hud.members.len());
    let state = json!({
        "tick": view.tick,
        "stateHash": view.state_hash,
        "entities": view.total_entities,
        "speed": view.speed.multiplier(),
        "paused": view.paused,
        "observing": view.observing,
        "map": map.document.template_id,
        "mapId": map.document.id,
        "seed": map.document.seed,
        "seats": map.seats.len(),
        "aiSeats": map.seats.iter().filter(|seat| seat.is_ai).count(),
        "teams": teams,
        "viewPlayerId": player.player_id,
        "coRulers": co_rulers,
        "matchEnded": ended,
        "outcome": view.outcome,
    });
    println!("EMPIRE_MATCH_SAMPLE {state}");
}
