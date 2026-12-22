use super::*;
use empire_contracts::generated::LockstepCommand;

fn tape() -> [LockstepTurnBundle; 5] {
    let mut tape = [
        bundle(0, 0, 3),
        bundle(1, 3, 6),
        bundle(2, 9, 1),
        bundle(3, 10, 4),
        bundle(4, 14, 5),
    ];
    tape[0].commands.push(LockstepCommand {
        command: marker(1),
        client_id: None,
    });
    for turn in &mut tape[2..] {
        turn.commands.push(LockstepCommand {
            command: marker(0),
            client_id: Some("deputy".into()),
        });
    }
    tape
}

#[test]
fn default_reset_and_exact_suffix_rebuild_the_same_adaptive_send_window() {
    let now = Instant::now();
    let mut room = fixture();
    room.pipeline_depth = Some(4);
    let fresh = || TurnWindow::new(&room, &room.seats, 0, true, true, now).unwrap();
    let tape = tape();
    let metadata = [1, 0, 0, 0, 0];
    let mut expected = Clock::default();
    // Implementations that did not explicitly opt in always reset.
    assert_eq!(
        expected.reusable_prefix(&room, &room.seats, 0, "peer-a", &tape),
        0
    );
    let mut full = fresh();
    full.history(&tape, &metadata)
        .unwrap()
        .replay(0, &mut expected)
        .unwrap();
    assert_eq!((expected.steps.len(), expected.commits.len()), (19, 5));
    for retained in 0..=tape.len() {
        let mut actual = Clock::default();
        let mut old = start(now);
        for (turn, &prefix) in tape[..retained].iter().zip(&metadata) {
            old.apply(turn, prefix, &mut actual, true).unwrap();
        }
        old.queue(marker(0)).unwrap();
        let mut restored = fresh();
        let checked = restored.history(&tape, &metadata).unwrap();
        checked.replay(retained, &mut actual).unwrap();
        assert_eq!(actual.target, Some(5));
        assert_eq!(actual.steps, expected.steps);
        assert_eq!(actual.commits, expected.commits);
        assert_eq!(restored.next_turn, full.next_turn);
        assert_eq!(restored.next_tick, full.next_tick);
        assert_eq!(restored.next_submission, full.next_submission);
        assert_eq!(restored.slots, full.slots);
        assert_eq!(restored.submission_due(), full.submission_due());
        // No unsent input or previously consumed slot survives a reconnect.
        let next = restored.take_submission(now + Duration::from_secs(1));
        assert!(
            matches!(next, Some(ClientNetMessage::TurnCommands { turn: 5, commands }) if commands.is_empty())
        );
        assert_eq!(old.pending, [marker(0)]);
    }
}

#[test]
fn retained_and_unseen_turns_must_both_pass_complete_authority_checks() {
    let now = Instant::now();
    let room = fixture();
    let fresh = || TurnWindow::new(&room, &room.seats, 0, true, true, now).unwrap();
    let metadata = [1, 0, 0, 0, 0];
    let fixture = tape();
    assert!(fresh().history(&fixture, &[0; 5]).is_err()); // unauthenticated shelter
    assert!(fresh().history(&fixture, &[1]).is_err());
    assert!(fresh().history(&fixture, &[1, 1, 0, 0, 0]).is_err());
    for i in [2, 4] {
        let mut tape = fixture.clone();
        tape[i].commands[0].client_id = Some("peer-b".into());
        assert!(fresh().history(&tape, &metadata).is_err());
        tape[i] = fixture[i].clone();
        tape[i].commands[0].command = SimCommand::Resign {
            player_id: 0,
            queued: None,
        };
        assert!(fresh().history(&tape, &metadata).is_err());
        tape[i] = fixture[i].clone();
        tape[i].ticks = Some(11);
        assert!(fresh().history(&tape, &metadata).is_err());
        tape[i] = fixture[i].clone();
        tape[i].start_tick += 1;
        assert!(fresh().history(&tape, &metadata).is_err());
        tape[i] = fixture[i - 1].clone();
        assert!(fresh().history(&tape, &metadata).is_err());
    }
    let mut untouched = Clock::default();
    let checked = fresh().history(&fixture, &metadata).unwrap();
    assert!(checked.replay(6, &mut untouched).is_err());
    assert!(
        untouched.target.is_none() && untouched.steps.is_empty() && untouched.commits.is_empty()
    );
}
