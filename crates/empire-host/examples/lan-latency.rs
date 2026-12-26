//! Measure host publications, not rendered frames. A = the local client
//! observed its own order in a synchronized turn, not successful movement.
//! The final comparison also checks the common turn tape on the other client.

use std::{
    env, io, thread,
    time::{Duration, Instant},
};

use empire_contracts::generated::{FormationType, SimCommand, Vec2i};
use empire_host::{
    battlefield::OpeningEntity,
    network::{LanLobby, LanReplay, LobbyUpdate},
    runtime::HostRuntime,
};
use serde_json::json;

const REGISTRY: &[u8] = include_bytes!("../../empire-client/src/host/registry.generated.json");

fn poll(room: &mut LanLobby, start: bool) -> io::Result<()> {
    let deadline = Instant::now() + Duration::from_secs(18);
    while Instant::now() < deadline {
        match room.poll(Duration::from_millis(30))? {
            LobbyUpdate::Rejected(_) => {
                return Err(io::Error::other("relay rejected lobby request"));
            }
            LobbyUpdate::Changed if !start => return Ok(()),
            LobbyUpdate::Started if start => return Ok(()),
            _ => {}
        }
    }
    Err(io::Error::other("lobby timeout"))
}

fn connect(key: &str) -> io::Result<LanLobby> {
    let endpoint = env::var(key).map_err(|_| io::Error::other(format!("missing {key}")))?;
    LanLobby::connect(endpoint, REGISTRY)
        .map_err(|_| io::Error::other(format!("cannot connect {key}")))
}

fn millis(key: &str, default: u64) -> io::Result<u64> {
    match env::var(key) {
        Ok(raw) => raw
            .parse()
            .map_err(|_| io::Error::other(format!("invalid {key}"))),
        Err(_) => Ok(default),
    }
}

fn tape(peer: &HostRuntime) -> io::Result<LanReplay> {
    peer.request_lan_replay()
        .map_err(|_| io::Error::other("session stopped"))?
        .recv_timeout(Duration::from_secs(5))
        .map_err(io::Error::other)?
        .ok_or_else(|| io::Error::other("missing replay"))
}

#[derive(Default)]
struct Samples {
    tick: u32,
    rtt: Option<u64>,
    measuring: bool,
    pending: Option<u64>,
    last_order: Option<u64>,
    sent: Vec<i32>,
    acks: Vec<u64>,
    next: u64,
    offline: bool,
    disconnects: u32,
    route: Option<String>,
    route_changes: Vec<(u64, String)>,
    needs_order: bool,
    author: String,
    selected: Vec<u32>,
    origins: Vec<(u32, i32, i32)>,
    moved: Vec<u32>,
}

struct Window {
    warm: u64,
    end: u64,
    cutoff: u64,
}

impl Samples {
    fn sample(
        &mut self,
        peer: &HostRuntime,
        scout: &OpeningEntity,
        window: &Window,
        ms: u64,
    ) -> io::Result<()> {
        let seat = scout.owner_id;
        let formation = self.selected.len() > 1;
        let frame = peer.sample_view().current;
        let tick = frame.tick;
        if tick != self.tick {
            // Receipt is not progress. For a group, also observe members
            // moving at least a quarter tile after the first confirmed order.
            if formation && !self.acks.is_empty() && self.moved.len() < self.selected.len() {
                for &id in &self.selected {
                    let Some(unit) = frame.entities.iter().find(|unit| unit.id == id) else {
                        continue;
                    };
                    if let Some(&(_, x, y)) = self.origins.iter().find(|v| v.0 == id) {
                        if !self.moved.contains(&id)
                            && (unit.x.abs_diff(x) >= 250 || unit.y.abs_diff(y) >= 250)
                        {
                            self.moved.push(id);
                        }
                    } else {
                        self.origins.push((id, unit.x, unit.y));
                    }
                }
            }
            let pos = frame
                .entities
                .iter()
                .find(|a| a.id == scout.id)
                .map_or(-1, |a| a.x);
            println!("T {ms} {seat} {tick} {pos}");
            self.tick = tick;
        }
        let status = peer
            .lan_status()
            .ok_or_else(|| io::Error::other("missing session"))?;
        let live = serde_json::to_value(status.live)?;
        if !live["desyncTick"].is_null() || !live["failure"].is_null() {
            return Err(io::Error::other("desync or terminal connection error"));
        }
        if !status.connected {
            if !self.offline {
                self.disconnects += 1;
                self.offline = true;
                // Restored history is not a live acknowledgement. Do not
                // resubmit an order which may already be in that history.
                self.pending = None;
                self.needs_order = true;
                self.rtt = None;
            }
            return Ok(());
        }
        if status.you != self.author || status.your_seat != seat {
            return Err(io::Error::other("seat or author changed"));
        }
        self.offline = false;
        if let Some(route) = live["route"].as_str()
            && self.route.as_deref() != Some(route)
        {
            if self.route.is_some() {
                self.needs_order = true;
                self.pending = None;
            }
            self.route = Some(route.to_owned());
            self.route_changes.push((ms, route.to_owned()));
        }
        let rtt = live["rttMs"].as_u64();
        // Retain one initial estimate even on a LAN where identical
        // consecutive heartbeat readings otherwise produce no samples.
        if rtt != self.rtt || (!self.measuring && ms >= window.warm) {
            self.measuring = ms >= window.warm;
            self.rtt = rtt;
            if let Some(r) = rtt {
                println!("R {ms} {seat} {r}");
            }
        }
        let order_tick = live["orders"].as_array().and_then(|list| {
            list.iter()
                .rev()
                .find(|order| {
                    order["by"].as_str() == Some(self.author.as_str()) && order["kind"] == "move"
                })
                .and_then(|order| order["tick"].as_u64())
        });
        if let Some(order) = order_tick
            && self.last_order.is_none_or(|old| order > old)
        {
            self.last_order = Some(order);
            if let Some(sent) = self.pending.take() {
                self.acks.push(order);
                self.needs_order = false;
                println!("A {ms} {seat} {} {tick}", ms - sent);
            }
        }
        if ms >= window.warm
            && ms < window.end
            && !frame.paused
            && self.pending.is_none()
            && (self.needs_order || (ms >= self.next && ms < window.cutoff))
        {
            let [x, y, _] = scout.position;
            let x = x + if self.sent.len().is_multiple_of(2) {
                2400
            } else {
                -2400
            };
            let command = SimCommand::Move {
                player_id: seat,
                queued: None,
                entity_ids: self.selected.clone(),
                target: Vec2i { x, y },
                formation: formation.then_some(FormationType::Line),
                line_end: None,
                facing_milli_deg: None,
            };
            if peer.submit(command).is_ok() {
                self.sent.push(x);
                self.pending = Some(ms);
                let phase = self.sent.len() as u64 * 379 + seat as u64 * 283;
                self.next = ms
                    + if formation {
                        360 + phase % 181
                    } else {
                        1430 + phase % 931
                    };
                println!("S {ms} {seat} {tick} {x}");
            }
        }
        Ok(())
    }

    fn verify(&self, tape: &LanReplay, turns: usize, scout: &OpeningEntity) -> io::Result<usize> {
        let mut committed = Vec::new();
        let mut ticks = Vec::new();
        for turn in &tape.lockstep_turns[..turns] {
            for order in &turn.commands {
                if order.client_id.as_deref() != Some(&self.author) {
                    continue;
                }
                if let SimCommand::Move {
                    player_id,
                    entity_ids,
                    target,
                    formation,
                    ..
                } = &order.command
                    && *player_id == scout.owner_id
                    && entity_ids == &self.selected
                    && *formation == (self.selected.len() > 1).then_some(FormationType::Line)
                    && target.y == scout.position[1]
                {
                    committed.push(target.x);
                    ticks.push(u64::from(turn.start_tick));
                }
            }
        }
        if self.offline
            || self.needs_order
            || self.pending.is_some()
            || self.acks.is_empty()
            || (self.selected.len() > 1 && self.moved.len() < 2)
            || self.acks.iter().any(|tick| !ticks.contains(tick))
            || (self.disconnects == 0 && (committed != self.sent || ticks != self.acks))
        {
            return Err(io::Error::other(format!(
                "seat {}: {} sent, {} acknowledged, {} on both peers; incomplete measurement",
                scout.owner_id,
                self.sent.len(),
                self.acks.len(),
                committed.len()
            )));
        }
        Ok(committed.len())
    }
}

fn main() -> io::Result<()> {
    let mode = env::var("TIMING_MODE").unwrap_or_else(|_| "local".into());
    let remote = match mode.as_str() {
        "public" | "relay" => true,
        "direct" | "local" | "jitter" => false,
        _ => return Err(io::Error::other("invalid TIMING_MODE")),
    };
    let warm = millis("TIMING_WARM_MS", if remote { 7500 } else { 2500 })?;
    let duration = millis("TIMING_DURATION_MS", if remote { 42000 } else { 11500 })?;
    let end = warm
        .checked_add(duration)
        .filter(|&ms| ms < u64::MAX - 3000)
        .ok_or_else(|| io::Error::other("timing window overflow"))?;
    let window = Window {
        warm,
        end,
        cutoff: end - (duration / 3).min(3000),
    };
    let mut a = connect("TIMING_A")?;
    a.create(
        "A".into(),
        4,
        0,
        serde_json::from_value(json!({
            "templateId":"blackwood_pass", "mapSize":112, "seed":1000, "allowCoRule":true,
            "adaptiveSync":true, "turnTicks":3
        }))?,
    )?;
    poll(&mut a, false)?;
    let mut b = connect("TIMING_B")?;
    if let Ok(fallback) = env::var("TIMING_FALLBACK")
        && !fallback.is_empty()
    {
        b.prefer_direct(fallback);
    } else if remote {
        b.mark_relay();
    }
    let room = a.status().ok_or_else(|| io::Error::other("room missing"))?;
    b.join(room.room.room_code, "B".into(), 1)?;
    poll(&mut b, false)?;
    b.set_ready(true)?;
    let deadline = Instant::now() + Duration::from_secs(20);
    while !a
        .status()
        .is_some_and(|st| st.room.seats.get(1).is_some_and(|seat| seat.ready))
    {
        if Instant::now() >= deadline {
            return Err(io::Error::other("ready timeout"));
        }
        poll(&mut a, false)?;
    }
    a.start()?;
    poll(&mut a, true)?;
    poll(&mut b, true)?;
    let (host, map) = a.launch()?;
    let (guest, _) = b.launch()?;
    let peers = [host, guest];
    if map
        .seats
        .iter()
        .map(|s| (s.team, s.is_ai))
        .collect::<Vec<_>>()
        != [(0, false), (0, false), (1, true), (1, true)]
    {
        return Err(io::Error::other("unexpected 2v2 roster"));
    }
    let scout = |owner| {
        map.initial_entities
            .iter()
            .find(|unit| unit.owner_id == owner && unit.def_id == "scout_cavalry")
            .ok_or_else(|| io::Error::other("missing opening scout"))
    };
    let scouts = [scout(0)?, scout(1)?];
    let mut stats = [312, 671].map(|delta| Samples {
        next: warm + delta,
        ..Samples::default()
    });
    let pattern = env::var("TIMING_ORDERS").unwrap_or_else(|_| "scout".into());
    for ((s, peer), leader) in stats.iter_mut().zip(&peers).zip(scouts) {
        s.selected = match pattern.as_str() {
            "scout" => vec![leader.id],
            "formation" => map
                .initial_entities
                .iter()
                .filter(|unit| {
                    unit.owner_id == leader.owner_id
                        && matches!(unit.def_id.as_str(), "scout_cavalry" | "villager")
                })
                .map(|unit| unit.id)
                .collect(),
            _ => return Err(io::Error::other("invalid TIMING_ORDERS")),
        };
        if pattern == "formation" && s.selected.len() < 2 {
            return Err(io::Error::other("missing opening squad"));
        }
        s.author = peer
            .lan_status()
            .ok_or_else(|| io::Error::other("session missing"))?
            .you;
    }
    let start = Instant::now();
    println!(
        "BEGIN {}",
        json!({
            "warmMs":warm, "intervalMs":duration, "mode":mode,
            "orderPattern":pattern, "selected":stats.each_ref().map(|s|s.selected.len()),
            "rttSampling":"initial-and-changes", "ackMeaning":"order-in-turn"
        })
    );
    loop {
        let ms = start.elapsed().as_millis() as u64;
        for i in 0..2 {
            stats[i].sample(&peers[i], scouts[i], &window, ms)?;
        }
        if ms >= end {
            break;
        }
        thread::sleep(Duration::from_millis(4));
    }
    let (left, right) = (tape(&peers[0])?, tape(&peers[1])?);
    let turns = left.turn_hashes.len().min(right.turn_hashes.len());
    let final_ticks = [left.replay.final_tick, right.replay.final_tick];
    let worlds = [left.final_world_hash, right.final_world_hash];
    if turns == 0
        || left.hash_kind != right.hash_kind
        || final_ticks.contains(&None)
        || worlds.contains(&None)
        || (final_ticks[0] == final_ticks[1] && worlds[0] != worlds[1])
        || left.turn_hashes[..turns] != right.turn_hashes[..turns]
        || left.lockstep_turns[..turns] != right.lockstep_turns[..turns]
    {
        return Err(io::Error::other("empty or divergent turn tape"));
    }
    let committed = [
        stats[0].verify(&left, turns, scouts[0])?,
        stats[1].verify(&left, turns, scouts[1])?,
    ];
    println!(
        "END {}",
        json!({
            "turns":turns, "sent":stats.each_ref().map(|s|s.sent.len()),
            "inFlight":stats.each_ref().map(|s|s.pending), "hash":left.turn_hashes[turns-1],
            "hashKind":left.hash_kind, "finalTicks":final_ticks, "finalWorldHashes":worlds,
            "endTicks":stats.each_ref().map(|s|s.tick), "committed":committed,
            "acknowledged":stats.each_ref().map(|s|s.acks.len()),
            "movedAfterAck":(pattern == "formation").then(|| stats.each_ref().map(|s|s.moved.len())),
            "disconnects":stats.each_ref().map(|s|s.disconnects),
            "guestRoute":stats[1].route, "routeChanges":stats[1].route_changes,
        })
    );
    Ok(())
}
