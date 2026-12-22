use super::*;
use crate::blackwood::TEST_REGISTRY;
use empire_contracts::generated::LockstepCommand;
use serde_json::json;

fn fixture() -> NetRoomState {
    serde_json::from_value(json!({
        "roomCode":"ROOM00","hostClientId":"p1","phase":"playing",
        "config":{"seed":1000,"turnTicks":3,"templateId":"blackwood_pass","mapSize":88},
        "seats":[
            {"seatIndex":0,"occupant":"human","clientId":"p1","name":"A","civId":"aurelian_empire","team":0},
            {"seatIndex":1,"occupant":"human","clientId":"p2","name":"B","civId":"aurelian_empire","team":1}
        ]
    })).unwrap()
}

fn tape() -> Vec<LockstepTurnBundle> {
    (0..3)
        .map(|i| LockstepTurnBundle {
            turn: i,
            start_tick: 3 * i,
            ticks: Some(3),
            commands: vec![LockstepCommand {
                command: SimCommand::ToggleAutoShelter {
                    player_id: 1,
                    enabled: i % 2 == 0,
                    queued: None,
                },
                client_id: Some("p2".into()),
            }],
        })
        .collect()
}

fn apply(sim: &mut LanSimulation, history: &[LockstepTurnBundle]) {
    for turn in history {
        sim.step(turn.start_tick, &[turn.commands[0].command.clone()])
            .unwrap();
        for offset in 1..3 {
            sim.step(turn.start_tick + offset, &[]).unwrap();
        }
        sim.committed(turn);
    }
}

#[test]
fn exact_prefix_rejects_another_opening_command_or_partial_world() {
    let room = fixture();
    let history = tape();
    let mut sim = LanSimulation::new(TEST_REGISTRY);
    sim.reset(&room, &room.seats, 1).unwrap();
    let matched = |s: &LanSimulation, tape: &[LockstepTurnBundle]| {
        s.game
            .as_ref()
            .unwrap()
            .matches_history(&room.config, &room.seats, tape)
    };
    assert!(!matched(&sim, &history));
    apply(&mut sim, &history[..2]);
    assert!(matched(&sim, &history));
    assert!(matched(&sim, &history[..2]));
    assert!(!matched(&sim, &history[..1]));
    // The original config, not only the current template or tick count, matters.
    let mut changed = room.clone();
    changed.config.seed += 1;
    changed.seats[0].team += 1;
    let game = sim.game.as_ref().unwrap();
    assert!(!game.matches_history(&changed.config, &room.seats, &history));
    assert!(!game.matches_history(&room.config, &changed.seats, &history));
    let mut edited = history.clone();
    edited[0].commands[0].client_id = Some("p3".into());
    assert!(!matched(&sim, &edited));
    edited[0].clone_from(&history[0]);
    edited[0].commands.clone_from(&history[1].commands);
    assert!(!matched(&sim, &edited));
    edited[0].clone_from(&history[0]);
    edited[1].ticks = None; // same effective length, different original tape
    assert!(!matched(&sim, &edited));
    let game = sim.game.as_mut().unwrap();
    game.turn_hashes[1] ^= 1;
    assert!(!game.matches_history(&room.config, &room.seats, &history));
    game.turn_hashes[1] ^= 1;
    game.tick_hashes = Some(vec![0]);
    assert!(!matched(&sim, &history));
    sim.game.as_mut().unwrap().tick_hashes = None;
    sim.step(6, &[]).unwrap();
    assert!(!matched(&sim, &history));
}

#[test]
fn same_seat_is_not_sufficient_to_reuse_another_controller_or_room() {
    let room = fixture();
    let mut other = room.clone();
    other.room_code = "OTHER0".into();
    let mut previous = LanStatus {
        room: room.clone(),
        you: "p2".into(),
        your_seat: 1,
        connected: false,
        issue: None,
        live: Default::default(),
    };
    assert!(same_session(&previous, &room, 1, "p2"));
    assert!(!same_session(&previous, &other, 1, "p2"));
    assert!(!same_session(&previous, &room, 1, "deputy"));
    assert!(!same_session(&previous, &room, 0, "p2"));
    previous.connected = true;
    assert!(!same_session(&previous, &room, 1, "p2"));
}
