use super::*;

fn ready(now: Instant) -> (TurnWindow, Clock) {
    let mut window = start(now);
    let mut sink = Clock::default();
    for turn in 0..2 {
        window
            .apply(&bundle(turn, turn * 3, 3), 0, &mut sink, true)
            .expect("opening");
    }
    (window, sink)
}

fn send_at(window: &mut TurnWindow, now: Instant, expected: u32) {
    let Some(ClientNetMessage::TurnCommands { turn, commands }) = window.take_submission(now)
    else {
        panic!("submission {expected} missed its turn");
    };
    assert_eq!(turn, expected);
    assert_eq!(commands.len(), usize::from(expected % 200 == 2));
}

#[test]
fn unequal_wakeups_keep_both_seats_on_the_same_8000_turn_clock() {
    // The test drives the network timers, not the simulation or graphics clock.
    // One process wakes at a stable 1 ms offset; the other wakes on the next
    // frame. None of those sub-turn delays may accumulate over 20 minutes.
    let t0 = Instant::now();
    for hz in [15_u64, 30, 60, 144] {
        let mut seats = [ready(t0), ready(t0)];
        for turn in 2..8_002 {
            let us = (u64::from(turn) - 1) * 150_000;
            let frame_us = (us * hz).div_ceil(1_000_000) * 1_000_000 / hz;
            for ((window, sink), wake) in seats.iter_mut().zip([us + 1000, frame_us]) {
                if turn % 200 == 2 {
                    window.queue(marker(0)).expect("player input");
                }
                let early = t0 + Duration::from_micros(us - 1);
                assert!(window.take_submission(early).is_none());
                send_at(window, t0 + Duration::from_micros(wake), turn);
                window
                    .apply(&bundle(turn, turn * 3, 3), 0, sink, true)
                    .expect("ordered reply");
            }
        }
        for (window, sink) in seats {
            assert_eq!(window.next_submission(), 8_002);
            assert_eq!(sink.steps.len(), 24_006);
            assert_eq!(
                window.submission_due(),
                Some(t0 + Duration::from_millis(1_200_150))
            );
        }
    }
}

#[test]
fn short_link_recovers_its_phase_after_the_other_side_stalls() {
    let t0 = Instant::now();
    let at = |ms| t0 + Duration::from_millis(ms);
    let mut fast = ready(t0);
    let mut stalled = ready(t0);
    for (window, _) in [&mut fast, &mut stalled] {
        window.queue(marker(0)).expect("one input");
    }
    send_at(&mut fast.0, at(150), 2);
    send_at(&mut fast.0, at(300), 3);
    // Both slots occupied. A late peer finally wakes; neither endpoint can
    // manufacture a third turn or duplicate the first queued input.
    assert!(fast.0.take_submission(at(480)).is_none());
    send_at(&mut stalled.0, at(480), 2);
    for (window, world) in [&mut fast, &mut stalled] {
        window
            .apply(&bundle(2, 6, 3), 0, world, true)
            .expect("first delayed reply");
        window.observe_release(at(481), Some(1));
    }
    send_at(&mut stalled.0, at(481), 3);
    for (window, world) in [&mut fast, &mut stalled] {
        window
            .apply(&bundle(3, 9, 3), 0, world, true)
            .expect("second delayed reply");
        window.observe_release(at(482), Some(1));
        assert_eq!(world.steps.len(), 12);
        assert!(window.take_submission(at(629)).is_none());
        send_at(window, at(631), 4);
        assert!(window.take_submission(at(631)).is_none());
    }
}

#[test]
fn a_full_window_on_a_long_link_is_not_a_stalled_peer() {
    let t0 = Instant::now();
    let at = |ms| t0 + Duration::from_millis(ms);
    let (mut window, mut world) = ready(t0);
    window.queue(marker(0)).expect("one input");
    send_at(&mut window, at(150), 2);
    send_at(&mut window, at(300), 3);
    window
        .apply(&bundle(2, 6, 3), 0, &mut world, true)
        .expect("slow reply");
    window.observe_release(at(440), Some(290));
    assert_eq!(window.submission_due(), Some(at(450)));
    send_at(&mut window, at(450), 4);
    assert_eq!(world.steps.len(), 9);
}

#[test]
fn a_pause_cancels_chase_without_changing_the_next_turn_or_its_input() {
    let t0 = Instant::now();
    let at = |ms| t0 + Duration::from_millis(ms);
    let (mut window, _) = ready(t0);
    window.queue(marker(0)).expect("one input");
    send_at(&mut window, at(272), 2);
    window.control(true, 1.0, at(273)).expect("pause");
    assert!(window.take_submission(at(5_000)).is_none());
    window.queue(marker(0)).expect("new input");
    window.control(false, 2.0, at(5_000)).expect("resume");
    assert_eq!(window.submission_due(), Some(at(5_075)));
    assert!(matches!(
        window.take_submission(at(5_075)),
        Some(ClientNetMessage::TurnCommands { turn: 3, commands }) if commands == [marker(0)]
    ));
}

#[test]
fn reconnect_with_an_already_sent_turn_does_not_lock_every_later_turn_early() {
    let start = Instant::now();
    let at = |ms| start + Duration::from_millis(ms);
    for outstanding in 1..=2 {
        let (mut host, mut host_clock) = ready(start);
        let (mut guest, mut guest_clock) = ready(start);
        // The host submitted an empty batch just before the room stopped.
        // The guest resumes from the same committed turn, without that batch.
        for i in 0..outstanding {
            assert!(matches!(
                host.take_submission(at(150 * (i + 1))),
                Some(ClientNetMessage::TurnCommands { commands, .. }) if commands.is_empty()
            ));
        }
        host.control(true, 1.0, at(310)).unwrap();
        host.control(false, 1.0, at(1_000)).unwrap();
        guest.reset_pacing(at(1_000));
        for peer in [&mut host, &mut guest] {
            peer.queue(marker(0)).unwrap();
        }
        // One host input may necessarily fall in a later slot: its first
        // batch can't be changed. No future empty batch should get ahead.
        for (turn, ms, delay) in [(2, 1_150, 1), (3, 1_300, 4)] {
            if let Some(ClientNetMessage::TurnCommands { turn: id, commands }) =
                host.take_submission(at(ms))
            {
                assert_eq!(id, 3);
                assert_eq!(commands, vec![marker(0)]);
            }
            send_at(&mut guest, at(ms), turn);
            // The local link takes 1 ms, then 4 ms. Even if the scheduler
            // wakes in that gap the host must not close slot 4.
            let _ = host.take_submission(at(ms + delay - 1));
            for (window, clock) in [(&mut host, &mut host_clock), (&mut guest, &mut guest_clock)] {
                window
                    .apply(&bundle(turn, turn * 3, 3), 0, clock, true)
                    .unwrap();
                window.observe_release(at(ms + delay), Some(3));
            }
        }
        assert_eq!(guest.next_submission(), 4);
        assert_eq!(host.next_submission(), 4);
        for (peer, count) in [(&mut host, outstanding as usize), (&mut guest, 1)] {
            peer.queue(marker(0)).unwrap();
            let Some(ClientNetMessage::TurnCommands { turn, commands }) =
                peer.take_submission(at(1_460))
            else {
                panic!("both seats should be ready");
            };
            assert_eq!(turn, 4);
            assert_eq!(commands, vec![marker(0); count]);
        }
    }
}

#[test]
fn pre_pause_batch_can_be_confirmed_before_the_first_resumed_send() {
    let start = Instant::now();
    let at = |ms| start + Duration::from_millis(ms);
    let (mut host, mut clock) = ready(start);
    let (mut guest, _) = ready(start);
    host.queue(marker(0)).unwrap();
    send_at(&mut host, at(150), 2);
    host.control(true, 1.0, at(152)).unwrap();
    guest.reset_pacing(at(990));
    host.control(false, 1.0, at(1_000)).unwrap();
    guest.queue(marker(0)).unwrap();
    send_at(&mut guest, at(1_140), 2);
    host.apply(&bundle(2, 6, 3), 0, &mut clock, true).unwrap();
    host.observe_release(at(1_142), Some(2));
    // The reply arrived 8 ms before our timer. The next slot must be
    // available when the UI reacts to the newly committed turn, too.
    assert!(host.take_submission(at(1_150)).is_none());
    host.queue(marker(0)).unwrap();
    assert_eq!(host.next_submission(), guest.next_submission());
    assert!(matches!(
        host.take_submission(at(1_295)),
        Some(ClientNetMessage::TurnCommands { turn: 3, commands }) if commands == [marker(0)]
    ));
}

#[test]
fn stale_fast_rtt_holds_only_one_period_and_does_not_create_extra_send_credit() {
    let start = Instant::now();
    let at = |ms| start + Duration::from_millis(ms);
    let (mut window, mut clock) = ready(start);
    window.queue(marker(0)).unwrap();
    send_at(&mut window, at(150), 2);
    send_at(&mut window, at(300), 3);
    window.apply(&bundle(2, 6, 3), 0, &mut clock, true).unwrap();
    window.observe_release(at(401), Some(1));
    assert!(window.take_submission(at(700)).is_none());
    send_at(&mut window, at(701), 4);
    assert!(window.take_submission(at(701)).is_none());
    window.apply(&bundle(3, 9, 3), 0, &mut clock, true).unwrap();
    window.observe_release(at(705), Some(290));
    assert_eq!(window.submission_due(), Some(at(851)));
}

#[test]
fn long_links_and_wide_windows_keep_their_regular_submission_rate() {
    // Every release is observed, including when all slots have been used.
    for (depth, delay) in [(2_u32, 290_u64), (4, 590)] {
        let start = Instant::now();
        let (mut window, mut clock) = ready(start);
        if depth == 4 {
            for turn in 2..4 {
                window
                    .apply(&bundle(turn, turn * 3, 3), 0, &mut clock, true)
                    .unwrap();
            }
            window.widen(depth).unwrap();
        }
        let mut in_flight = VecDeque::new();
        for ms in 0..=15_000 {
            let now = start + Duration::from_millis(ms);
            if in_flight.front().is_some_and(|&(arrives, _)| arrives <= ms) {
                let (_, turn) = in_flight.pop_front().unwrap();
                window
                    .apply(&bundle(turn, turn * 3, 3), 0, &mut clock, true)
                    .unwrap();
                // Also cover a wide pipeline with an out-of-date short RTT.
                window.observe_release(now, Some(if depth == 4 { 1 } else { 290 }));
            }
            if let Some(ClientNetMessage::TurnCommands { turn, .. }) = window.take_submission(now) {
                in_flight.push_back((ms + delay, turn));
            }
        }
        assert_eq!(window.next_submission() - depth, 100);
        assert_eq!(window.next_turn(), 100);
        assert_eq!(clock.steps.len(), 300);
    }
}
