//! One seat per process on a private relay. The guest physically loses its
//! transport midway (a cut on our loopback rig, the operator on other hosts).
//! No test control channel, endpoint, token or player name in the recording.
use super::*;
use crate::runner::MatchResult;
use empire_contracts::generated::NetRoomPhase;

fn open() -> io::Result<(HostRuntime, BattlefieldMap)> {
    let endpoint = env::var("EMPIRE_257_RELAY").map_err(io::Error::other)?;
    let role = env::var("EMPIRE_LAN_PEER").map_err(io::Error::other)?;
    let mut lobby = if let Some(code) = role.strip_prefix("join:") {
        let mut guest = join(&endpoint, code.into())?;
        if let Some(fallback) = local_fallback() {
            guest.prefer_direct(fallback);
        }
        guest
    } else {
        assert_eq!(role, "host");
        let mut lobby = LanLobby::connect(endpoint, TEST_REGISTRY)?;
        let config = serde_json::from_value(json!({
            "templateId":"blackwood_pass","mapSize":88,"seed":1000,
            "adaptiveSync":false,"turnTicks":3,"reconnectGraceSec":60,
        }))?;
        lobby.create("A".into(), 2, 0, config)?;
        lobby_event(&mut lobby, false);
        println!("LAN FIELD RULE {}", crate::network::desktop_rules());
        println!(
            "LAN ROOM {} (private)",
            lobby.status().unwrap().room.room_code
        );
        start(&mut lobby, true)?;
        lobby
    };
    lobby_event(&mut lobby, true);
    let (peer, map) = lobby.launch()?;
    if role.starts_with("join:") {
        check_local_route(&peer, "direct");
    }
    assert!(map.seats.iter().all(|seat| !seat.is_ai));
    Ok((peer, map))
}

fn scout_for(map: &BattlefieldMap, seat: i32) -> &OpeningEntity {
    map.initial_entities
        .iter()
        .find(|e| e.owner_id == seat && e.def_id == "scout_cavalry")
        .unwrap()
}

fn movement(unit: &OpeningEntity, index: usize) -> SimCommand {
    let [x, y, _] = unit.position;
    let offset = if index.is_multiple_of(2) {
        2_500
    } else {
        -2_500
    };
    move_to(unit, Vec2i { x: x + offset, y })
}

fn x_position(peer: &HostRuntime, unit: &OpeningEntity) -> i32 {
    peer.sample_view()
        .current
        .entities
        .iter()
        .find(|a| a.id == unit.id)
        .unwrap()
        .x
}

// Sample new simulation updates on the same 20 ms polling loop used to
// witness reconnects. Includes the induced interruption; not frame latency.
struct Progress {
    tick: u32,
    sampled: Instant,
    gaps: [u64; 4],
}

impl Progress {
    fn until(&mut self, peer: &HostRuntime, seconds: u64, mut ready: impl FnMut() -> bool) {
        wait(Duration::from_secs(seconds), || {
            let tick = peer.sample_view().current.tick;
            if tick > self.tick {
                let ms = self.sampled.elapsed().as_millis() as u64;
                self.gaps[0] += 1;
                self.gaps[1] = self.gaps[1].max(ms);
                self.gaps[2] += u64::from(ms > 500);
                self.gaps[3] += u64::from(ms > 1_000);
                self.tick = tick;
                self.sampled = Instant::now();
            }
            ready()
        });
    }
}

fn outage(peer: &HostRuntime, seat: i32, progress: &mut Progress) -> (Instant, u128) {
    let id = peer.lan_status().unwrap().you;
    println!("LAN FIELD INTERRUPT {seat}");
    progress.until(peer, 70, || {
        let state = peer.lan_status().unwrap();
        if seat == 1 {
            !state.connected && live(peer)["retry"].is_number()
        } else {
            state.room.pause_reason == Some(MatchPauseReason::Reconnect)
        }
    });
    let lost = Instant::now();
    println!("LAN FIELD OFFLINE");
    progress.until(peer, 70, || {
        peer.lan_status().unwrap().connected && !peer.sample_view().current.paused
    });
    assert_eq!(peer.lan_status().unwrap().you, id);
    if seat == 1 {
        check_local_route(peer, "relay");
    }
    println!("LAN FIELD RESTORED");
    (lost, lost.elapsed().as_millis())
}

fn digest(bytes: &[u8]) -> String {
    blake3::hash(bytes).to_hex().to_string()
}

// Validate exact targets, authorship and the only permitted conclusion before
// publishing a compact comparison receipt. Never serialize the replay itself.
fn evidence(recording: &LanReplay, map: &BattlefieldMap, seat: i32) -> serde_json::Value {
    let authors = recording.orders_by_client();
    assert_eq!(authors.len(), 2);
    let mut ids = [None, None];
    let mut moves = [0, 0];
    let mut end = false;
    let mut schedule = Vec::new();
    let mut inputs = Vec::new();
    for bundle in &recording.lockstep_turns {
        for entry in &bundle.commands {
            assert!(!end);
            let player = entry.command.player_id();
            let index = player as usize;
            let author = entry.client_id.as_deref().expect("missing original author");
            assert_eq!(*ids[index].get_or_insert(author), author);
            schedule.push([bundle.start_tick, index as u32]);
            inputs.push(digest(&serde_json::to_vec(&entry.command).unwrap()));
            if matches!(entry.command, SimCommand::Resign { player_id: 0, .. }) {
                end = true;
            } else {
                assert_eq!(
                    entry.command,
                    movement(scout_for(map, player), moves[index])
                );
                moves[index] += 1;
            }
        }
    }
    assert!(end && ids[0] != ids[1]);
    assert_eq!(moves, [40, 40]);
    let worlds = &recording.turn_hashes;
    assert_eq!(worlds.len(), recording.lockstep_turns.len());
    let ticks = &recording.tick_hashes;
    assert_eq!(ticks.len(), 3 * worlds.len());
    assert!(ticks.iter().skip(2).step_by(3).eq(worlds));
    assert!(worlds.windows(2).any(|pair| pair[0] != pair[1]));
    json!({
        "seat":seat, "victory":seat==1, "tick":recording.replay.final_tick,
        "hashKind":"world", "worlds":worlds, "hash":recording.final_world_hash,
        "tag":digest(&serde_json::to_vec(&ids).unwrap()),
        "orders":digest(&serde_json::to_vec(&recording.lockstep_turns).unwrap()),
        "schedule":schedule, "inputs":inputs, "tickHashes":ticks,
    })
}

#[test]
#[ignore = "requires a paired private field kit trial, including a guest disconnect"]
fn interrupted_duel() -> io::Result<()> {
    let stride = match env_value("EMPIRE_FIELD_MINUTES", "").as_str() {
        "1" => 30,
        "20" => 600,
        _ => return Err(io::Error::other("choose 1 or 20 minutes")),
    };
    let (peer, map) = open()?;
    let seat = peer.lan_status().unwrap().your_seat;
    let unit = scout_for(&map, seat);
    let mut receipts = Vec::new();
    let mut restored = None;
    let started = Instant::now();
    let mut progress = Progress {
        tick: 0,
        sampled: started,
        gaps: [0; 4],
    };
    for index in 0..40 {
        let tick = index * stride;
        progress.until(&peer, 95, || {
            peer.sample_view().current.tick >= tick
                || index == 20
                    && peer.lan_status().unwrap().room.pause_reason
                        == Some(MatchPauseReason::Reconnect)
        });
        let interruption = (index == 20).then(|| outage(&peer, seat, &mut progress));
        let before = x_position(&peer, unit);
        peer.submit(movement(unit, index as usize)).unwrap();
        progress.until(&peer, 24, || {
            peer.lan_status().unwrap().live.delivery.confirmed == u64::from(index + 1)
        });
        let reading = live(&peer);
        assert_eq!(reading["delivery"]["expired"], 0);
        assert_eq!(reading["delivery"]["pending"], 0);
        receipts.push(json!([reading["delivery"]["ackMs"], reading["rttMs"]]));
        if let Some((lost, resumed)) = interruption {
            let accepted = lost.elapsed().as_millis();
            // Move 20 was west, 21 is east. A stale westward path continuing
            // after the pause must not count as a newly applied command.
            let mut east = 0;
            progress.until(&peer, 10, || {
                east = x_position(&peer, unit) - before;
                east > 500
            });
            restored = Some(([resumed, accepted, lost.elapsed().as_millis()], east));
        }
        if index % 10 == 9 {
            println!("LAN FIELD SYNC {}", index + 1);
        }
    }
    let target = stride * 40;
    if seat == 0 {
        // No synthetic finish: the primary really resigns only when the
        // host has received both sets of forty commands.
        progress.until(&peer, 95, || peer.sample_view().current.tick >= target);
        progress.until(&peer, 20, || {
            tape(&peer).orders_by_client().values().sum::<usize>() == 80
        });
        peer.submit(SimCommand::Resign {
            player_id: 0,
            queued: None,
        })
        .unwrap();
    }
    progress.until(&peer, 120, || {
        peer.lan_status().unwrap().room.phase == NetRoomPhase::Ended
            && peer.sample_view().current.outcome.is_some()
    });
    let frame = peer.sample_view().current;
    assert!(frame.tick >= target);
    let result = if seat == 0 {
        MatchResult::Defeat
    } else {
        MatchResult::Victory
    };
    assert_eq!(frame.outcome.as_ref().unwrap().result, result);
    let recording = tape(&peer);
    assert_eq!(recording.replay.final_tick, Some(frame.tick));
    let mut report = evidence(&recording, &map, seat);
    report["restoredTurns"] = json!(peer.lan_status().unwrap().live.restored_turns);
    report["target"] = json!(target);
    report["elapsedMs"] = json!(started.elapsed().as_millis());
    let (times, east) = restored.unwrap();
    report["restoredMs"] = json!(times);
    report["eastMilli"] = json!(east);
    report["gaps"] = json!(progress.gaps);
    report["receipts"] = json!(receipts);
    println!("LAN FIELD RECEIPT {report}");
    Ok(())
}
