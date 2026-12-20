//! Two distinct players, two allied armies and two AI opponents. The same
//! steps work in-process or with one test executable on each of two machines.

use super::*;
use empire_contracts::generated::{DiplomaticStance, MatchPauseReason, ReplayPlayerAiDifficulty};

fn create(endpoint: &str) -> io::Result<LanLobby> {
    let mut room = LanLobby::connect(endpoint.into(), TEST_REGISTRY)?;
    let config = serde_json::from_value(json!({
        "templateId": "blackwood_pass", "mapSize": 112, "seed": 1000,
        "adaptiveSync": false, "turnTicks": 3,
    }))?;
    room.create("A".into(), 4, 0, config)?;
    lobby_event(&mut room, false);
    let status = room.status().unwrap();
    let teams: Vec<_> = status.room.seats.iter().map(|seat| seat.team).collect();
    assert_eq!(teams, [0, 0, 1, 1]);
    assert!(!status.room.config.allow_autopilot);
    room.edit(serde_json::from_value(json!({
        "type": "update_seat", "seatIndex": 2, "civId": "aurelian_empire",
        "aiDifficulty": "hard", "occupant": "ai",
    }))?)?;
    lobby_event(&mut room, false);
    Ok(room)
}

fn join(endpoint: &str, code: String) -> io::Result<LanLobby> {
    let mut room = LanLobby::connect(endpoint.into(), TEST_REGISTRY)?;
    room.join(code, "B".into(), None)?;
    lobby_event(&mut room, false);
    assert_eq!(room.status().unwrap().your_seat, 1);
    room.set_ready(true)?;
    Ok(room)
}

fn start(room: &mut LanLobby, remote: bool) -> io::Result<()> {
    let timeout = Duration::from_secs(if remote { 300 } else { 15 });
    wait(timeout, || {
        if let LobbyUpdate::Rejected(message) = room.poll(Duration::from_millis(100)).unwrap() {
            panic!("room rejected: {message}");
        }
        let state = room.status().unwrap().room;
        state.seats[1].occupant == NetSeatOccupant::Human && state.seats[1].ready
    });
    room.start()
}

struct Commander {
    peer: HostRuntime,
    unit: u32,
    x: i32,
}

fn play(mut room: LanLobby) -> io::Result<Commander> {
    lobby_event(&mut room, true);
    let me = room.status().unwrap().your_seat;
    let (peer, map) = room.launch()?;
    assert_eq!(
        map.seats.iter().map(|s| s.team).collect::<Vec<_>>(),
        [0, 0, 1, 1]
    );
    assert_eq!(
        map.seats.iter().map(|s| s.is_ai).collect::<Vec<_>>(),
        [false, false, true, true]
    );
    assert_eq!(map.seats[2].civilization, "aurelian_empire");
    let frame = peer.sample_view().current;
    let view = frame.player_view.as_ref().unwrap();
    assert_eq!(view.player_id, me);
    assert_eq!(view.diplomacy[&(1 - me)], DiplomaticStance::Ally);
    for enemy in [2, 3] {
        assert_eq!(view.diplomacy[&enemy], DiplomaticStance::Enemy);
    }
    let scout = map
        .initial_entities
        .iter()
        .find(|unit| unit.owner_id == me && unit.def_id == "scout_cavalry")
        .unwrap();
    let [x, y, _] = scout.position;
    peer.submit(move_to(scout, Vec2i { x: x + 2_500, y }))
        .unwrap();
    Ok(Commander {
        peer,
        unit: scout.id,
        x,
    })
}

fn audit(player: &Commander) -> LanReplay {
    // The relay advances only after both participants submit. Leave a buffer
    // beyond tick 90 so the two-machine checkpoint is common to both replays.
    wait(Duration::from_secs(25), || {
        player.peer.sample_view().current.tick >= 102
    });
    let frame = player.peer.sample_view().current;
    let actor = frame.entities.iter().find(|a| a.id == player.unit).unwrap();
    assert!(
        actor.x > player.x + 500,
        "local scout did not move on command"
    );
    let recording = tape(&player.peer);
    assert_eq!(
        live(&player.peer)["orders"],
        json!([]),
        "private orders in team play"
    );
    assert_eq!(
        recording.replay.players[2].ai_difficulty,
        Some(ReplayPlayerAiDifficulty::Hard)
    );
    assert_eq!(recording.orders_by_client().len(), 2);
    assert_eq!(recording.lockstep_turns[29].start_tick, 87);
    println!(
        "LAN 2v2 seed=1000 teams=0,0,1,1 seat={} tick=90 hash={:08x}",
        actor.owner_id, recording.turn_hashes[29]
    );
    recording
}

fn cut_and_reclaim(a: &HostRuntime, b: &Commander, control: &str) -> io::Result<()> {
    let author = b.peer.lan_status().unwrap().you;
    let started = Instant::now();
    TcpStream::connect(control)?;
    wait(Duration::from_secs(10), || {
        let state = a.lan_status().unwrap();
        state.room.pause_reason == Some(MatchPauseReason::Reconnect)
            && a.sample_view().current.paused
            && !b.peer.lan_status().unwrap().connected
            && live(&b.peer)["retry"].is_number()
    });
    wait(Duration::from_secs(30), || {
        b.peer.lan_status().unwrap().connected
            && !b.peer.sample_view().current.paused
            && !a.sample_view().current.paused
    });
    let restored = started.elapsed();
    assert_eq!(b.peer.lan_status().unwrap().you, author);
    // The opening roster authorizes the new socket's first live command.
    // A socket ID accidentally substituted for the player's ID fails here.
    b.peer
        .submit(SimCommand::Stop {
            player_id: 1,
            queued: None,
            entity_ids: vec![b.unit],
        })
        .unwrap();
    let checkpoint = a.sample_view().current.tick + 21;
    wait(Duration::from_secs(10), || {
        a.sample_view()
            .current
            .tick
            .min(b.peer.sample_view().current.tick)
            >= checkpoint
    });
    let (left, right) = (tape(a), tape(&b.peer));
    let turns = compare(&left, &right);
    assert!(left.lockstep_turns[..turns].iter().flat_map(|turn| &turn.commands)
        .any(|entry| entry.client_id.as_ref() == Some(&author)
            && matches!(&entry.command, SimCommand::Stop { entity_ids, .. } if entity_ids.as_slice() == [b.unit])));
    println!(
        "LAN PASS independent seat reclaimed in {restored:.2?}; post-reconnect command accepted, {turns} matching turns"
    );
    Ok(())
}

#[test]
#[ignore = "requires a relay; optionally run the other seat on a second machine"]
fn two_vs_two() -> io::Result<()> {
    let endpoint = env_value("EMPIRE_257_RELAY", "ws://127.0.0.1:8787/");
    let role = env_value("EMPIRE_LAN_PEER", "local");
    if let Some(code) = role.strip_prefix("join:") {
        audit(&play(join(&endpoint, code.to_string())?)?);
        return Ok(());
    }
    let mut host = create(&endpoint)?;
    let code = host.status().unwrap().room.room_code;
    if role == "host" {
        println!("LAN ROOM {code} (waiting up to 5 min for the second peer)");
        start(&mut host, true)?;
        audit(&play(host)?);
    } else {
        assert_eq!(role, "local");
        let proxy = env_value("EMPIRE_257_CUT_PROXY", &endpoint);
        let guest = join(&proxy, code)?;
        start(&mut host, false)?;
        let (a, b) = (play(host)?, play(guest)?);
        let turns = compare(&audit(&a), &audit(&b));
        println!("LAN PASS 2v2 {turns} matching turns");
        if let Ok(control) = env::var("EMPIRE_257_CUT_CONTROL") {
            cut_and_reclaim(&a.peer, &b, &control)?;
        }
    }
    Ok(())
}
