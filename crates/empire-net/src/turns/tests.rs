use super::*;
use std::convert::Infallible;

mod cadence;
mod reconnect;

#[derive(Default)]
struct Clock {
    steps: Vec<(u32, usize)>,
    commits: Vec<u32>,
    target: Option<u32>,
}

impl TurnSink for Clock {
    type Error = Infallible;

    fn reset(&mut self, _: &NetRoomState, _: &[NetSeatState], _: i32) -> Result<(), Self::Error> {
        Ok(())
    }

    fn step(&mut self, tick: u32, commands: &[SimCommand]) -> Result<u32, Self::Error> {
        self.steps.push((tick, commands.len()));
        Ok(tick + 100)
    }

    fn committed(&mut self, bundle: &LockstepTurnBundle) {
        self.commits.push(bundle.turn);
    }

    fn restoring(&mut self, total: u32) {
        self.target = Some(total);
    }
}

fn start(now: Instant) -> TurnWindow {
    opening(now, false)
}

fn opening(now: Instant, allow_resignation: bool) -> TurnWindow {
    let room = fixture();
    TurnWindow::new(&room, &room.seats, 0, false, allow_resignation, now).expect("turn window")
}

fn fixture() -> NetRoomState {
    serde_json::from_value(serde_json::json!({
        "roomCode": "TEST22", "hostClientId": "host", "phase": "playing",
        "config": { "seed": 225 },
        "seats": [
            { "seatIndex": 0, "occupant": "human", "clientId": "peer-a", "coRulers": ["peer-a","deputy"], "name": "Host", "civId": "aegis_kingdom", "team": 0 },
            { "seatIndex": 1, "occupant": "human", "clientId": "peer-b", "name": "Peer", "civId": "aurelian_empire", "team": 1 },
        ]
    })).expect("room wire fixture")
}

#[test]
fn resignation_requires_the_original_primary_in_live_and_restored_turns() {
    let now = Instant::now();
    for live in [true, false] {
        for (enabled, author, prefix, valid) in [
            (true, Some("peer-a"), 0, true),
            (true, Some("deputy"), 0, false),
            (true, Some("peer-b"), 0, false),
            (true, None, 0, false),
            (true, None, 1, false),
            (false, Some("peer-a"), 0, false),
        ] {
            let mut window = opening(now, enabled);
            assert_eq!(window.primary("peer-a"), enabled);
            assert!(!window.primary("deputy"));
            let mut turn = bundle(0, 0, 3);
            turn.commands
                .push(empire_contracts::generated::LockstepCommand {
                    client_id: author.map(str::to_string),
                    command: SimCommand::Resign {
                        player_id: 0,
                        queued: None,
                    },
                });
            let mut world = Clock::default();
            assert_eq!(window.apply(&turn, prefix, &mut world, live).is_ok(), valid);
            assert_eq!(!world.steps.is_empty(), valid);
        }
    }
}

fn bundle(turn: u32, start_tick: u32, ticks: u32) -> LockstepTurnBundle {
    LockstepTurnBundle {
        turn,
        start_tick,
        ticks: Some(ticks),
        commands: Vec::new(),
    }
}

fn marker(player_id: i32) -> SimCommand {
    SimCommand::ToggleAutoShelter {
        player_id,
        queued: None,
        enabled: true,
    }
}

#[test]
fn bootstrap_buffer_uses_three_ticks_and_preserves_input_until_the_next_slot() {
    let now = Instant::now();
    let mut window = start(now);
    let mut world = Clock::default();
    assert!(window.queue(marker(1)).is_err());
    window.queue(marker(0)).expect("local input");
    assert!(window.take_submission(now).is_none());
    window
        .apply(&bundle(0, 0, 3), 0, &mut world, true)
        .expect("bootstrap turn");
    assert!(
        window
            .take_submission(now + Duration::from_millis(149))
            .is_none()
    );
    assert!(
        matches!(window.take_submission(now + Duration::from_millis(150)), Some(ClientNetMessage::TurnCommands { turn: 2, commands }) if commands == [marker(0)])
    );
    assert_eq!(world.steps, [(0, 0), (1, 0), (2, 0)]);
}

#[test]
fn adaptive_turns_check_order_and_report_inside_browser_checkpoints() {
    let mut window = start(Instant::now());
    let mut world = Clock::default();
    for turn in 0..7 {
        // A reconnect replays history locally and does not send old hashes.
        let reports = window
            .apply(&bundle(turn, 4 * turn, 4), 0, &mut world, false)
            .expect("replay");
        assert!(matches!(reports, Some(reports) if reports.is_empty()));
    }
    assert!(matches!(
        window.apply(&bundle(8, 28, 5), 0, &mut world, true),
        Err(NetError::TurnGap { .. })
    ));
    assert!(
        window
            .apply(&bundle(6, 24, 4), 0, &mut world, true)
            .expect("past turn")
            .is_none()
    );
    let mut current = bundle(7, 28, 5);
    current
        .commands
        .push(empire_contracts::generated::LockstepCommand {
            command: marker(0),
            client_id: Some("peer-a".into()),
        });
    let reports = window
        .apply(&current, 0, &mut world, true)
        .expect("next turn")
        .expect("committed");
    assert_eq!(
        reports,
        [
            ClientNetMessage::HashReport {
                tick: 30,
                state_hash: 129
            },
            ClientNetMessage::HashReport {
                tick: 33,
                state_hash: 132
            }
        ]
    );
    assert_eq!(
        &world.steps[28..],
        &[(28, 1), (29, 0), (30, 0), (31, 0), (32, 0)]
    );
    assert_eq!(window.next_submission, 8);
    assert_eq!(window.slots, [4, 5]);
}

#[test]
fn pause_and_speed_changes_preserve_pending_commands() {
    let now = Instant::now();
    let mut window = start(now);
    window
        .apply(&bundle(0, 0, 3), 0, &mut Clock::default(), true)
        .expect("bootstrap turn");
    window
        .control(true, 1.0, now + Duration::from_millis(30))
        .expect("pause");
    window.queue(marker(0)).expect("local input");
    let resumed = now + Duration::from_secs(1);
    assert!(window.take_submission(resumed).is_none());
    window.control(false, 2.0, resumed).expect("resume");
    assert!(
        window
            .take_submission(resumed + Duration::from_millis(74))
            .is_none()
    );
    assert!(
        matches!(window.take_submission(resumed + Duration::from_millis(75)), Some(ClientNetMessage::TurnCommands { turn: 2, commands }) if commands == [marker(0)])
    );
}
#[test]
fn audit_ii_p1_4_competitive_turn_does_not_queue_local_delegation() {
    let mut window = start(Instant::now());
    window.queue(marker(0)).expect("ordinary local order");
    let order = SimCommand::SetDelegation {
        player_id: 0,
        queued: None,
        module: empire_contracts::generated::SimCommandSetDelegationModule::Military,
        delegated: true,
    };
    assert!(window.queue(order).is_err());
    assert_eq!(window.pending.len(), 1);
}

#[test]
fn widening_only_grants_send_capacity_and_replay_rebuilds_the_same_horizon() {
    let now = Instant::now();
    let mut live = start(now);
    let mut world = Clock::default();
    assert!(live.widen(4).is_err());
    for turn in 0..4 {
        live.apply(&bundle(turn, turn, 1), 0, &mut world, false)
            .expect("history");
    }
    live.queue(marker(0)).expect("input");
    live.widen(4).expect("live admission");
    live.widen(4).expect("idempotent room refresh");
    assert!(live.widen(5).is_err());
    assert!(live.widen(2).is_err());
    assert_eq!(live.slots.len(), 4);
    assert_eq!(world.steps.len(), 4);
    let resumed = now + Duration::from_secs(2);
    for expected in 4..8 {
        let Some(ClientNetMessage::TurnCommands { turn, commands }) = live.take_submission(resumed)
        else {
            panic!("expected a paced send");
        };
        assert_eq!(turn, expected);
        assert_eq!(commands.len(), usize::from(expected == 4));
    }
    assert!(live.take_submission(resumed).is_none());
    assert_eq!(world.steps.len(), 4);
    live.apply(&bundle(4, 4, 1), 0, &mut world, true)
        .expect("confirmed turn");
    assert!(live.take_submission(resumed).is_none());
    assert_eq!(
        live.submission_due(),
        Some(resumed + Duration::from_millis(50))
    );
    assert_eq!(world.steps.len(), 5);
}

#[test]
fn paced_window_hides_delay_without_advancing_past_the_latest_received_turn() {
    for (rtt_ms, ticks, minimum_ticks) in [
        (1, 1, 394),
        (150, 2, 390),
        (300, 2, 390),
        (1_600, 10, 350),
        (2_700, 10, 250),
    ] {
        let start_time = Instant::now();
        let mut window = start(start_time);
        let mut world = Clock::default();
        let row = |turn| bundle(turn, turn * ticks, ticks);
        for turn in 0..4 {
            window
                .apply(&row(turn), 0, &mut world, false)
                .expect("history");
        }
        window.widen(4).expect("admission");
        let mut flying = VecDeque::new();
        for ms in 0..=20_000 {
            let now = start_time + Duration::from_millis(ms);
            while flying.front().is_some_and(|&(arrival, _)| arrival <= ms) {
                let (_, turn) = flying.pop_front().expect("scheduled reply");
                window
                    .apply(&row(turn), 0, &mut world, true)
                    .expect("ordered reply");
            }
            while let Some(ClientNetMessage::TurnCommands { turn, .. }) =
                window.take_submission(now)
            {
                flying.push_back((ms + rtt_ms, turn));
            }
            assert!(flying.len() <= 4);
            assert_eq!(
                window.next_turn() + flying.len() as u32,
                window.next_submission
            );
            assert_eq!(world.steps.len() as u32, window.next_turn() * ticks);
        }
        let advanced = (window.next_turn() - 4) * ticks;
        assert!(
            (minimum_ticks..=400).contains(&advanced),
            "RTT {rtt_ms}: {advanced}"
        );
    }
}
