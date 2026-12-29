//! Six independent native sessions over real loopback sockets, not six UI windows.
//! Run from the workspace root: node crates/empire-host/examples/grass_link/run.mjs

use std::{
    env, io,
    net::TcpStream,
    thread,
    time::{Duration, Instant},
};

use empire_contracts::generated::{
    DiplomaticStance as Stance, MatchPauseReason, NetSeatOccupant, SimCommand, Vec2i,
};
use empire_host::{
    network::{LanHashKind, LanLobby, LanReplay, LanStatus, LobbyUpdate},
    runtime::HostRuntime,
};
use serde_json::json;

const REGISTRY: &[u8] = include_bytes!("../../empire-client/src/host/registry.generated.json");
const COUNT: usize = 6;
const LAST: usize = COUNT - 1;
const SEED: u32 = 1000;

fn poll(room: &mut LanLobby, started: bool) -> io::Result<LanStatus> {
    let deadline = Instant::now() + Duration::from_secs(15);
    while Instant::now() < deadline {
        match (room.poll(Duration::from_millis(50))?, started) {
            (LobbyUpdate::Rejected(reason), _) => return Err(io::Error::other(reason)),
            (LobbyUpdate::Changed, false) | (LobbyUpdate::Started, true) => {
                return room
                    .status()
                    .ok_or_else(|| io::Error::other("room missing"));
            }
            _ => {}
        }
    }
    Err(io::Error::other("lobby timeout"))
}

fn open(relay: &str, proxy: &str) -> io::Result<Vec<HostRuntime>> {
    let mut host = LanLobby::connect(relay.to_owned(), REGISTRY)?;
    // Do not inject map size, diplomacy or team overrides: check the real defaults.
    host.create(
        "Host".into(),
        COUNT as i32,
        0,
        serde_json::from_value(json!({"templateId":"grass_sea","seed":SEED}))?,
    )?;
    let code = poll(&mut host, false)?.room.room_code;
    let mut rooms = vec![host];
    for i in 1..COUNT {
        let endpoint = if i == LAST { proxy } else { relay };
        let mut guest = LanLobby::connect(endpoint.to_owned(), REGISTRY)?;
        guest.join(code.clone(), format!("Guest{i}"), i as i32)?;
        poll(&mut guest, false)?;
        rooms.push(guest);
    }
    // Joining invalidates previous guest readiness.
    for guest in &mut rooms[1..] {
        guest.set_ready(true)?;
    }
    let deadline = Instant::now() + Duration::from_secs(15);
    loop {
        let state = poll(&mut rooms[0], false)?;
        if state.room.seats.len() == COUNT
            && state.room.seats[1..]
                .iter()
                .all(|s| s.occupant == NetSeatOccupant::Human && s.ready)
        {
            break;
        }
        if Instant::now() >= deadline {
            return Err(io::Error::other("guests not ready"));
        }
    }
    rooms[0].start()?;
    let mut peers = Vec::new();
    for (i, mut room) in rooms.into_iter().enumerate() {
        let status = poll(&mut room, true)?;
        let config = status.room.config;
        let (peer, map) = room.launch()?;
        if status.your_seat != i as i32
            || config.allow_co_rule
            || config.diplomacy_locked
            || config.template_id != "grass_sea"
            || config.seed != i64::from(SEED)
            || config.map_size != map.document.width
            || map.seats.len() != COUNT
            || map
                .seats
                .iter()
                .enumerate()
                .any(|(n, s)| s.player_id != n as i32 || s.is_ai || s.team != n as i32)
        {
            return Err(io::Error::other(format!("bad opening on seat {i}")));
        }
        peers.push(peer);
    }
    Ok(peers)
}

fn wait(label: &str, check: impl Fn() -> bool) -> io::Result<()> {
    let deadline = Instant::now() + Duration::from_secs(20);
    while !check() {
        if Instant::now() >= deadline {
            return Err(io::Error::other(format!("timed out: {label}")));
        }
        thread::sleep(Duration::from_millis(15));
    }
    Ok(())
}

// Check both directions in the filtered view of every seat; all twelve
// non-partner pairs must stay hostile throughout.
fn relations(peers: &[HostRuntime], stance: Stance) -> bool {
    peers.iter().enumerate().all(|(i, peer)| {
        let frame = peer.sample_view().current;
        let Some(view) = &frame.player_view else {
            return false;
        };
        let partner = (LAST - i) as i32;
        view.player_id == i as i32
            && !view.diplomacy_locked
            && !view.match_ended
            && view.other_players.len() == LAST
            && view.other_players.iter().all(|other| {
                let expected = if other.player_id == partner {
                    stance
                } else {
                    Stance::Enemy
                };
                other.our_stance == expected
                    && other.their_stance == expected
                    && view.allied_player_ids.contains(&other.player_id)
                        == (expected == Stance::Ally)
            })
    })
}

fn declare(peers: &[HostRuntime], stance: Stance) -> io::Result<()> {
    for (i, peer) in peers.iter().enumerate() {
        peer.submit(SimCommand::SetDiplomacy {
            player_id: i as i32,
            queued: None,
            target_player_id: (LAST - i) as i32,
            stance,
        })
        .map_err(io::Error::other)?;
    }
    wait(&format!("diplomacy {stance:?}"), || {
        relations(peers, stance)
    })
}

fn cut_and_restore(peers: &[HostRuntime], control: &str) -> io::Result<u128> {
    let start = Instant::now();
    drop(TcpStream::connect(control)?);
    wait("sixth seat offline", || {
        peers[LAST].lan_status().is_some_and(|s| !s.connected)
            && peers[0]
                .lan_status()
                .is_some_and(|s| s.room.pause_reason == Some(MatchPauseReason::Reconnect))
    })?;
    let tick = peers[0].sample_view().current.tick;
    wait("resume after reconnect", || {
        peers.iter().all(|peer| {
            let frame = peer.sample_view().current;
            !frame.paused && frame.tick > tick && peer.lan_status().is_some_and(|s| s.connected)
        }) && relations(peers, Stance::Ally)
    })?;
    Ok(start.elapsed().as_millis())
}

fn signal(peers: &[HostRuntime]) -> io::Result<()> {
    // A practical consequence of the alliance: only seat 1 gets seat 6's ping.
    peers[LAST]
        .submit(SimCommand::MapFlare {
            player_id: LAST as i32,
            queued: None,
            target: Vec2i { x: 80000, y: 80000 },
            intent: None,
            note: None,
        })
        .map_err(io::Error::other)?;
    wait("ally ping", || {
        peers[0]
            .sample_view()
            .current
            .player_view
            .as_ref()
            .is_some_and(|v| v.allied_flares.iter().any(|f| f.player_id == LAST as i32))
    })?;
    let tick = peers[0].sample_view().current.tick;
    wait("all peers reached ping tick", || {
        peers.iter().all(|p| p.sample_view().current.tick >= tick)
    })?;
    for peer in &peers[1..LAST] {
        let frame = peer.sample_view().current;
        if !frame
            .player_view
            .as_ref()
            .is_some_and(|v| v.allied_flares.is_empty())
        {
            return Err(io::Error::other("private flare visible outside alliance"));
        }
    }
    Ok(())
}

fn tape(peer: &HostRuntime) -> io::Result<LanReplay> {
    peer.request_lan_replay()
        .map_err(io::Error::other)?
        .recv_timeout(Duration::from_secs(5))
        .map_err(io::Error::other)?
        .ok_or_else(|| io::Error::other("no replay"))
}

fn verify(peers: &[HostRuntime], authors: &[String]) -> io::Result<(usize, u32, u32)> {
    let reference = tape(&peers[0])?;
    let turns = reference.turn_hashes.len();
    let hash = reference
        .final_world_hash
        .ok_or_else(|| io::Error::other("no world hash"))?;
    let tick = reference
        .replay
        .final_tick
        .ok_or_else(|| io::Error::other("no final tick"))?;
    if turns == 0
        || tick < 120
        || reference.replay.command_log.is_empty()
        || reference.orders_by_client().len() != COUNT
        || reference.turn_hashes.last() != Some(&hash)
        || reference.lockstep_turns.len() != turns
    {
        return Err(io::Error::other("incomplete turn history"));
    }
    for (i, peer) in peers.iter().enumerate() {
        let record = tape(peer)?;
        if record.hash_kind != LanHashKind::World
            || record.turn_hashes != reference.turn_hashes
            || record.lockstep_turns != reference.lockstep_turns
            || record.replay.command_log != reference.replay.command_log
            || record.replay.checksums != reference.replay.checksums
            || record.final_world_hash != Some(hash)
            || record.replay.final_tick != Some(tick)
            || !peer
                .lan_status()
                .is_some_and(|s| s.connected && s.you == authors[i] && s.your_seat == i as i32)
        {
            return Err(io::Error::other(format!("divergence on seat {i}")));
        }
        let mut stances = Vec::new();
        for order in reference.lockstep_turns.iter().flat_map(|t| &t.commands) {
            if let SimCommand::SetDiplomacy {
                player_id,
                target_player_id,
                stance,
                ..
            } = &order.command
                && *player_id == i as i32
            {
                if *target_player_id != (LAST - i) as i32
                    || order.client_id.as_ref() != Some(&authors[i])
                {
                    return Err(io::Error::other("wrong diplomacy target or author"));
                }
                stances.push(*stance);
            }
        }
        if stances != [Stance::Ally, Stance::Neutral, Stance::Enemy] {
            return Err(io::Error::other(format!(
                "missing or repeated orders on seat {i}"
            )));
        }
    }
    Ok((turns, tick, hash))
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    if env::var("EMPIRE_LAN_AUDIT")? != "1" {
        return Err("enable per-turn world hashes with EMPIRE_LAN_AUDIT=1".into());
    }
    let peers = open(
        &env::var("EMPIRE_257_RELAY")?,
        &env::var("EMPIRE_257_CUT_PROXY")?,
    )?;
    let authors = peers
        .iter()
        .map(|p| p.lan_status().map(|s| s.you))
        .collect::<Option<Vec<_>>>()
        .ok_or("missing client identity")?;
    wait("independent opening", || {
        peers.iter().all(|p| p.sample_view().current.tick >= 12) && relations(&peers, Stance::Enemy)
    })?;
    declare(&peers, Stance::Ally)?;
    let resume_ms = cut_and_restore(&peers, &env::var("EMPIRE_257_CUT_CONTROL")?)?;
    signal(&peers)?;
    declare(&peers, Stance::Neutral)?;
    declare(&peers, Stance::Enemy)?;
    wait("continuous play", || {
        peers.iter().all(|p| p.sample_view().current.tick >= 120)
    })?;
    peers[0].set_paused(true)?;
    wait("common pause", || {
        peers.iter().all(|p| p.sample_view().current.paused)
    })?;
    let (turns, tick, hash) = verify(&peers, &authors)?;
    println!(
        "{}",
        json!({
            "map":"grass_sea", "seed":SEED, "clients":COUNT, "alliedPairs":3, "diplomacyCommands":COUNT * 3,
            "sixthSeatResumedMs":resume_ms, "alliedFlare":true, "turns":turns, "tick":tick,
            "worldHash":format!("{hash:08x}"), "version":LanLobby::compatibility(REGISTRY),
        })
    );
    Ok(())
}
