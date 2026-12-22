//! `node tools/lan-check/cli.mjs` runs real clients against a disposable loopback relay.

mod delegation;
mod delivery;
mod economy_delivery;
mod escort;
mod teams;

use std::{
    env, fs, io,
    net::TcpStream,
    path::PathBuf,
    thread,
    time::{Duration, Instant},
};

use empire_contracts::generated::{NetSeatOccupant, SIM_TPS, SimCommand, Vec2i};
use serde_json::json;

use super::{LanHashKind, LanLobby, LanReplay, LobbyUpdate};
use crate::{
    battlefield::{BattlefieldMap, OpeningEntity},
    blackwood::TEST_REGISTRY,
    runtime::HostRuntime,
};

fn env_value(name: &str, default: &str) -> String {
    env::var(name).unwrap_or_else(|_| default.into())
}

// The portable smoke harness alone supplies a local direct guest bridge
// and the loopback URL of the matching relay, both owned by this trial.
fn local_fallback() -> Option<String> {
    env::var("EMPIRE_257_LOCAL_FALLBACK").ok().inspect(|url| {
        assert!(url.starts_with("ws://127.0.0.1:"));
    })
}

fn check_local_route(peer: &HostRuntime, expected: &str) {
    if local_fallback().is_some() {
        wait(Duration::from_secs(3), || live(peer)["route"] == expected);
    }
}

#[track_caller]
fn wait(timeout: Duration, mut sample: impl FnMut() -> bool) {
    let deadline = Instant::now() + timeout;
    while !sample() {
        assert!(
            Instant::now() < deadline,
            "LAN checkpoint timed out after {timeout:?}"
        );
        thread::sleep(Duration::from_millis(20));
    }
}

fn lobby_event(lobby: &mut LanLobby, started: bool) {
    let deadline = Instant::now() + Duration::from_secs(12);
    loop {
        match lobby.poll(Duration::from_millis(20)).unwrap() {
            LobbyUpdate::Started if started => return,
            LobbyUpdate::Changed if !started => return,
            LobbyUpdate::Rejected(error) => panic!("relay rejected test room: {error}"),
            _ => assert!(Instant::now() < deadline, "relay lobby timed out"),
        }
    }
}

#[derive(PartialEq)]
enum Shared {
    Default,
    Deputy,
    Conflict,
    Recovery,
}

fn co_rule(a: &str, b: &str, mode: Shared) -> (HostRuntime, HostRuntime, BattlefieldMap) {
    let mut a = LanLobby::connect(a.into(), TEST_REGISTRY).unwrap();
    let mut b = LanLobby::connect(b.into(), TEST_REGISTRY).unwrap();
    if mode == Shared::Recovery
        && let Some(fallback) = local_fallback()
    {
        b.prefer_direct(fallback);
    }
    let config = serde_json::from_value(json!({
        "templateId": "blackwood_pass", "mapSize": 88, "seed": 1000, "allowCoRule": true,
        "allowAutopilot": mode == Shared::Deputy,
        "startingAge": if mode == Shared::Recovery { "castle" } else { "dark" },
        "startingResourcesMode": if mode == Shared::Recovery { "high" } else { "standard" },
        "turnTicks": if mode == Shared::Conflict { 10 } else { 3 },
        "adaptiveSync": mode != Shared::Conflict,
    }))
    .unwrap();
    a.create("A".into(), 2, 0, config).unwrap();
    lobby_event(&mut a, false);
    b.join(a.status().unwrap().room.room_code, "B".into(), 0)
        .unwrap();
    lobby_event(&mut b, false);
    b.set_ready(true).unwrap();
    wait(Duration::from_secs(10), || {
        lobby_event(&mut a, false);
        a.status().unwrap().room.seats[0].ready
            && a.status().unwrap().room.seats[0]
                .co_rulers
                .as_ref()
                .unwrap()
                .len()
                == 2
    });
    a.start().unwrap();
    lobby_event(&mut a, true);
    lobby_event(&mut b, true);
    assert_eq!(
        a.status().unwrap().room.config.allow_autopilot,
        mode == Shared::Deputy
    );
    if mode == Shared::Conflict {
        // Both peers have processed match_started, neither has yet pumped the
        // bootstrap turns. A pause round-trip can instead race a first submission.
        let (_, map) = a.simulation.opening().unwrap();
        let unit = scout(&map);
        let [x, y, _] = unit.position;
        for (lobby, dx) in [(&mut a, -2_200), (&mut b, 2_200)] {
            lobby
                .client
                .queue_command(move_to(unit, Vec2i { x: x + dx, y }))
                .unwrap();
        }
    }
    let (a, map) = a.launch().unwrap();
    let (b, _) = b.launch().unwrap();
    assert_eq!(a.lan_status().unwrap().your_seat, 0);
    assert_eq!(b.lan_status().unwrap().your_seat, 0);
    assert!(map.seats[1].is_ai);
    (a, b, map)
}

fn tape(host: &HostRuntime) -> LanReplay {
    let tape = host
        .request_lan_replay()
        .unwrap()
        .recv_timeout(Duration::from_secs(60))
        .unwrap()
        .unwrap();
    assert_eq!(tape.hash_kind, LanHashKind::World);
    if let Some(&last) = tape.turn_hashes.last() {
        assert_eq!(tape.final_world_hash, Some(last));
    }
    tape
}

fn live(host: &HostRuntime) -> serde_json::Value {
    serde_json::to_value(host.lan_status().unwrap().live).unwrap()
}

fn compare(a: &LanReplay, b: &LanReplay) -> usize {
    assert_eq!(a.hash_kind, LanHashKind::World);
    assert_eq!(b.hash_kind, LanHashKind::World);
    let len = a.lockstep_turns.len().min(b.lockstep_turns.len());
    assert_ne!(
        len, 0,
        "neither an empty replay nor an absent peer proves lockstep"
    );
    assert_eq!(a.lockstep_turns.len(), a.turn_hashes.len());
    assert_eq!(b.lockstep_turns.len(), b.turn_hashes.len());
    for turn in 0..len {
        assert_eq!(
            a.lockstep_turns[turn], b.lockstep_turns[turn],
            "wire turn {turn}"
        );
        assert_eq!(
            a.turn_hashes[turn], b.turn_hashes[turn],
            "hash at turn {turn}"
        );
    }
    len
}

fn save(name: &str, tape: &LanReplay) -> io::Result<()> {
    if let Some(directory) = env::var_os("EMPIRE_257_OUTPUT") {
        let path = PathBuf::from(directory).join(name);
        fs::write(path, serde_json::to_vec(tape)?)?;
    }
    Ok(())
}

fn scout(map: &BattlefieldMap) -> &OpeningEntity {
    map.initial_entities
        .iter()
        .find(|unit| unit.owner_id == 0 && unit.def_id == "scout_cavalry")
        .unwrap()
}

fn move_to(unit: &OpeningEntity, target: Vec2i) -> SimCommand {
    SimCommand::Move {
        player_id: unit.owner_id,
        queued: None,
        entity_ids: vec![unit.id],
        target,
        formation: None,
        line_end: None,
        facing_milli_deg: None,
    }
}

#[test]
#[ignore = "two real LAN host sessions for twenty simulated minutes"]
fn blackwood_20_minutes() -> io::Result<()> {
    let endpoint = env_value("EMPIRE_257_RELAY", "ws://127.0.0.1:8787/");
    let (a, b, map) = co_rule(&endpoint, &endpoint, Shared::Default);
    let unit = scout(&map);
    let [x, y, _] = unit.position;
    let target_tick = SIM_TPS * 60 * 20;
    let started = Instant::now();
    let mut next_order = 0_u32;
    let mut reported = 0;
    wait(Duration::from_secs(27 * 60), || {
        let left = a.sample_view().current.tick;
        let right = b.sample_view().current.tick;
        let tick = left.min(right);
        if tick >= next_order * 300 {
            let (host, dx) = if next_order.is_multiple_of(2) {
                (&a, -1_500)
            } else {
                (&b, 1_500)
            };
            host.submit(move_to(unit, Vec2i { x: x + dx, y })).unwrap();
            next_order += 1;
        }
        if tick >= reported + 2_000 {
            reported = tick;
            println!(
                "TASK257 long tick={tick} elapsed={:.1}s",
                started.elapsed().as_secs_f32()
            );
        }
        assert!(a.lan_status().unwrap().issue.is_none() && b.lan_status().unwrap().issue.is_none());
        assert!(
            !a.sample_view()
                .current
                .player_view
                .as_ref()
                .unwrap()
                .match_ended,
            "match ended at tick {tick}"
        );
        tick >= target_tick
    });
    let (left, right) = (tape(&a), tape(&b));
    let turns = compare(&left, &right);
    assert!(turns > 0);
    let counts = left.orders_by_client();
    assert_eq!(counts.len(), 2);
    assert!(counts.values().all(|&count| count >= 30));
    assert!(
        left.lockstep_turns
            .iter()
            .flat_map(|turn| &turn.commands)
            .all(|order| order.client_id.is_some())
    );
    println!(
        "TASK257 PASS long turns={turns} ticks={target_tick} hash={} orders={} elapsed={:.1}s",
        left.turn_hashes[turns - 1],
        counts
            .values()
            .map(usize::to_string)
            .collect::<Vec<_>>()
            .join(","),
        started.elapsed().as_secs_f32()
    );
    save("blackwood-A.replay.json", &left)?;
    save("blackwood-B.replay.json", &right)
}

#[test]
#[ignore = "requires a TCP proxy with a local cut-control socket"]
fn reconnect_one_co_ruler() -> io::Result<()> {
    let endpoint = env_value("EMPIRE_257_RELAY", "ws://127.0.0.1:8787/");
    let proxy = env_value("EMPIRE_257_CUT_PROXY", "ws://127.0.0.1:8788/");
    let (a, b, map) = co_rule(&endpoint, &proxy, Shared::Default);
    let member = b.lan_status().unwrap().you;
    wait(Duration::from_secs(15), || {
        b.sample_view().current.tick >= 90
    });
    let drop_tick = a.sample_view().current.tick;
    TcpStream::connect(env_value("EMPIRE_257_CUT_CONTROL", "127.0.0.1:8790"))?;
    let started = Instant::now();
    wait(Duration::from_secs(10), || {
        a.network_hud()
            .co_rule
            .unwrap()
            .members
            .iter()
            .any(|peer| peer.client_id == member && !peer.online)
            && live(&b)["retry"].is_number()
    });
    let unit = scout(&map);
    a.submit(move_to(
        unit,
        Vec2i {
            x: unit.position[0] + 2500,
            y: unit.position[1],
        },
    ))
    .unwrap();
    wait(Duration::from_secs(10), || {
        a.sample_view().current.tick >= drop_tick + 18
    });
    assert!(b.sample_view().current.tick < a.sample_view().current.tick);
    assert_eq!(
        a.lan_status().unwrap().room.seats[0].occupant,
        NetSeatOccupant::Human
    );
    wait(Duration::from_secs(30), || {
        let a_tick = a.sample_view().current.tick;
        b.lan_status().unwrap().connected
            && b.sample_view().current.tick >= a_tick.saturating_sub(5)
    });
    assert!(started.elapsed() < Duration::from_secs(30));
    assert_eq!(b.lan_status().unwrap().you, member);
    assert!(live(&b)["retry"].is_null());
    assert_eq!(
        live(&b)["orders"],
        json!([]),
        "do not re-announce historical orders"
    );
    let (left, right) = (tape(&a), tape(&b));
    let turns = compare(&left, &right);
    assert!(
        right
            .orders_by_client()
            .contains_key(a.lan_status().unwrap().you.as_str())
    );
    assert!(
        right
            .lockstep_turns
            .iter()
            .flat_map(|turn| &turn.commands)
            .all(|order| !matches!(
                order.command.wire_type(),
                "set_player_autopilot" | "set_delegation"
            ))
    );
    println!(
        "TASK257 PASS reconnect dropTick={drop_tick} restoredTick={} compareTurns={turns} seconds={:.2}",
        b.sample_view().current.tick,
        started.elapsed().as_secs_f32()
    );
    save("reconnect-B.replay.json", &right)
}

#[test]
#[ignore = "requires a bidirectional 200ms +/-100ms jitter proxy"]
fn conflicting_orders_under_jitter() -> io::Result<()> {
    let proxy = env_value("EMPIRE_257_JITTER_PROXY", "ws://127.0.0.1:8789/");
    let (a, b, map) = co_rule(&proxy, &proxy, Shared::Conflict);
    let unit = scout(&map);
    let x = unit.position[0];
    wait(Duration::from_secs(25), || {
        a.sample_view().current.tick >= 80 && b.sample_view().current.tick >= 80
    });
    a.set_paused(true).unwrap();
    wait(Duration::from_secs(10), || {
        a.sample_view().current.paused && b.sample_view().current.paused
    });
    let (left, right) = (tape(&a), tape(&b));
    let turns = compare(&left, &right);
    let bundle = left.lockstep_turns[..turns]
        .iter()
        .find(|bundle| bundle.commands.len() == 2)
        .expect("both orders must be included in the same authoritative turn");
    let commands = &bundle.commands;
    assert_ne!(commands[0].client_id, commands[1].client_id);
    for peer in [&a, &b] {
        let status = live(peer);
        assert!(status["rttMs"].is_number());
        assert_eq!(status["orders"].as_array().unwrap().len(), 2);
        for (i, command) in commands.iter().enumerate() {
            assert_eq!(status["orders"][i]["by"], json!(command.client_id));
            assert_eq!(status["orders"][i]["kind"], "move");
        }
    }
    let SimCommand::Move { target, .. } = &commands[1].command else {
        panic!("expected move order");
    };
    let positions = [&a, &b].map(|host| {
        let view = host.sample_view().current;
        view.entities
            .iter()
            .find(|entity| entity.id == unit.id)
            .unwrap()
            .x
    });
    assert_eq!(positions[0], positions[1]);
    assert_eq!(
        (positions[0] - x).signum(),
        (target.x - x).signum(),
        "last command should win"
    );
    println!(
        "TASK257 PASS jitter turn={} tick={} position={} finalTarget={} compareTurns={turns}",
        bundle.turn, bundle.start_tick, positions[0], target.x
    );
    save("jitter-A.replay.json", &left)
}
