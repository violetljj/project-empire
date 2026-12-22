use super::*;

fn trial() -> Trial {
    let goal = |route| Goal {
        flags: vec!["ford".into()],
        seconds: 2,
        route,
        instruction: "守旗".into(),
        title: "守渡".into(),
    };
    Trial {
        script: Script {
            chapter: "渡口".into(),
            seat: 0,
            limit_seconds: 8,
            opening: goal(false),
            second: goal(true),
            road_first: None,
            market: None,
        },
        digest: 0,
        progress: Progress::default(),
    }
}

#[test]
fn continuous_watch_resets_but_paid_guarded_time_only_pauses() {
    let mut trial = trial();
    for tick in 1..2 * SIM_TPS {
        assert_eq!(trial.observe(tick, true, true), None);
    }
    assert_eq!(trial.progress.held, 2 * SIM_TPS - 1);
    assert_eq!(trial.observe(2 * SIM_TPS, false, true), None);
    assert_eq!(trial.progress, Progress::default());
    for tick in 2 * SIM_TPS + 1..=4 * SIM_TPS {
        assert_eq!(trial.observe(tick, true, false), None);
    }
    assert_eq!(
        trial.progress,
        Progress {
            path: Path::Banner,
            changed: 4 * SIM_TPS,
            held: 0
        }
    );
    assert_eq!(trial.observe(4 * SIM_TPS + 1, true, true), None);
    assert_eq!(trial.observe(4 * SIM_TPS + 2, true, false), None);
    assert_eq!(trial.observe(4 * SIM_TPS + 3, false, true), None);
    assert_eq!(trial.progress.held, 1);
    assert_eq!(trial.observe(4 * SIM_TPS + 4, true, true), None);
    assert_eq!(trial.progress.held, 2);
}

#[test]
fn final_credited_tick_beats_timeout_but_a_missed_second_does_not() {
    for guarded in [true, false] {
        let mut trial = trial();
        let deadline = trial.script.limit_seconds * SIM_TPS;
        trial
            .restore(
                Progress {
                    path: Path::Banner,
                    changed: 2 * SIM_TPS,
                    held: 2 * SIM_TPS - 2,
                },
                deadline - 2,
            )
            .unwrap();
        assert_eq!(trial.observe(deadline - 1, true, true), None);
        assert_eq!(trial.observe(deadline, true, guarded), Some(guarded));
    }
}

#[test]
fn forged_resume_cannot_create_a_branch_or_move_time() {
    let mut trial = trial();
    let saved = Progress {
        path: Path::Banner,
        changed: 2 * SIM_TPS,
        held: 17,
    };
    trial.restore(saved, 6 * SIM_TPS).unwrap();
    for tick in [saved.changed - 1, saved.changed + saved.held - 1] {
        assert!(trial.restore(saved, tick).is_err());
        assert_eq!(trial.progress(), saved);
    }
    for forged in [
        Progress {
            changed: saved.changed - 2,
            ..saved
        },
        Progress {
            path: Path::Road,
            ..saved
        },
        Progress {
            path: Path::Opening,
            ..saved
        },
        Progress {
            changed: 0,
            ..saved
        },
        Progress {
            held: 2 * SIM_TPS + 1,
            ..saved
        },
        Progress {
            changed: trial.script.limit_seconds * SIM_TPS + 1,
            ..saved
        },
    ] {
        assert!(trial.restore(forged, 10 * SIM_TPS).is_err());
        assert_eq!(trial.progress(), saved);
    }
}
