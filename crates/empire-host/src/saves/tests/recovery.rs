use super::*;
use crate::{
    SimSpeed,
    blackwood::TEST_REGISTRY,
    replay::review::Recording,
    runtime::{HostRuntime, ReviewAction},
    skeleton_match::{self, PACKAGED_CATALOG, SkeletonMatch},
};
use std::{fs, sync::atomic::AtomicBool, thread, time::Duration};

pub(crate) fn game() -> EngineRunner {
    let (registry, config) = skeleton_match::opening_with_ruleset(
        TEST_REGISTRY,
        PACKAGED_CATALOG,
        &SkeletonMatch::default(),
        Some(RulesetId::DesktopV1),
    )
    .unwrap();
    EngineRunner::new(Engine::new_live(Arc::new(registry), config).unwrap(), 0)
}

pub(super) fn order(runner: &EngineRunner) -> SimCommand {
    let unit = runner
        .engine()
        .world()
        .entities
        .iter()
        .find(|u| u.owner_id == 0 && u.def_id == "scout_cavalry")
        .unwrap();
    SimCommand::Move {
        player_id: 0,
        queued: None,
        entity_ids: vec![unit.id],
        target: empire_contracts::generated::Vec2i {
            x: unit.x + 1000,
            y: unit.y,
        },
        formation: None,
        line_end: None,
        facing_milli_deg: None,
    }
}

pub(super) fn wait(mut ready: impl FnMut() -> bool) {
    let until = Instant::now() + Duration::from_secs(8);
    while !ready() {
        assert!(
            Instant::now() < until,
            "archive never reached the expected boundary"
        );
        thread::sleep(Duration::from_millis(5));
    }
}

#[test]
fn truncation_corruption_and_bad_headers_leave_the_original_intact() -> io::Result<()> {
    let dir = TempDirectory::new()?;
    let store = SaveStore::new(dir.path().to_owned());
    let runner = game();
    let image = runner.capture_save().unwrap();
    store.write("quick".into(), None, false, &image)?;
    let path = store.path("quick")?;
    let intact = fs::read(&path)?;
    let mut altered = intact.clone();
    altered[intact.len() - 37] ^= 1;
    for bytes in [
        &intact[..3],
        &intact[..intact.len() - 1],
        altered.as_slice(),
    ] {
        fs::write(&path, bytes)?;
        let error = store.read("quick").err().unwrap().to_string();
        assert!(
            error.contains("不完整") || error.contains("损坏"),
            "{error}"
        );
        assert_eq!(fs::read(&path)?, bytes);
    }
    let mut version = intact.clone();
    version[8] = 0;
    fs::write(&path, &version)?;
    let slots = store.list()?;
    assert_eq!(slots.len(), 1);
    assert!(slots[0].name.contains("不兼容"));
    assert!(slots[0].slot.starts_with("unavailable:"));
    assert_eq!(fs::read(&path)?, version);
    fs::write(&path, &intact)?;
    assert_eq!(
        store.read("quick")?.1.engine.state_hash(),
        image.engine.state_hash()
    );
    assert_eq!(
        store.read("missing").err().unwrap().kind(),
        io::ErrorKind::NotFound
    );
    Ok(())
}

#[test]
fn original_orders_and_controllers_reach_the_same_checkpoint_and_film_is_immutable()
-> io::Result<()> {
    let dir = TempDirectory::new()?;
    let path = dir.path().join("test.empirereview");
    let mut live = game();
    let registry = live.engine().world().registry.clone();
    let mut film = Recording::start(&live).unwrap();
    let abandoned = Recording::start(&live).unwrap().preparation();
    assert!(!abandoned.run(|| false));
    let mut polls = 0;
    assert!(!film.preparation().run(|| {
        polls += 1;
        polls >= 5 // A quick save arrived mid-stream.
    }));
    assert!(polls >= 5);
    assert!(film.preparation().run(|| false));
    assert!(!film.preparation().run(|| false));
    assert!(!path.exists());
    let mut middle = 0;
    for tick in 0..125 {
        let commands = if tick == 10 {
            vec![order(&live)]
        } else {
            vec![]
        };
        film.orders(tick, &commands);
        live.tick(&commands);
        let _ = live.take_replay_commands(Vec::new());
        film.check(tick, live.state_hash());
        live.discard_events();
        if tick == 64 {
            middle = live.engine().state_hash();
        }
    }
    film.finish(&live);
    film.write(&path)?;
    let original = fs::read(&path)?;
    let (film, info) = Recording::read(&path, &registry)?;
    // The old one-shot writer and the paused stream must yield exactly the
    // same named MessagePack bytes, not just the same final engine hash.
    {
        use crate::saves::{
            MAX_INFLATED_SAVE_BYTES, checked_body, compressed_image, read_save_payload,
        };
        let data = checked_body(&original)?.strip_prefix(b"EMPFILM1").unwrap();
        let single = compressed_image(Vec::new(), &film)?.finish()?;
        assert!(
            read_save_payload(data, MAX_INFLATED_SAVE_BYTES)?
                == read_save_payload(&single, MAX_INFLATED_SAVE_BYTES)?
        );
    }
    assert_eq!((info.start_tick, info.end_tick, info.viewer), (0, 125, 0));
    assert_eq!(info.version, crate::saves::identity::desktop_rules());
    let (mut active, playback) =
        film.seek(registry.clone(), 65, &AtomicBool::new(false), |_| {})?;
    assert_eq!(active.engine().state_hash(), middle);
    for tick in 65..125 {
        active.tick(playback.input(tick));
        assert!(playback.agrees(tick, active.state_hash()));
    }
    assert!(playback.finished(&active));
    let (film, _) = Recording::read(&path, &registry)?;
    let cancel = AtomicBool::new(false);
    let mut progress = Vec::new();
    let cancelled = film.seek(registry, 125, &cancel, |percent| {
        progress.push(percent);
        if percent > 0 {
            cancel.store(true, std::sync::atomic::Ordering::Release);
        }
    });
    assert_eq!(progress, [0, 80]);
    assert!(cancelled.is_err());
    assert_eq!(fs::read(&path)?, original);
    Ok(())
}

#[test]
fn quickload_can_reverse_the_same_tick_and_practice_never_overwrites_the_original() {
    let dir = TempDirectory::new().unwrap();
    let store = SaveStore::new(dir.path().to_owned());
    let runner = game();
    let command = order(&runner);
    let replay = runner.engine().export_replay().unwrap();
    let host = HostRuntime::spawn(runner, replay, SimSpeed::Normal, true).unwrap();
    host.set_save_directory(dir.path().to_owned()).unwrap();
    host.load_game("quick".into()).unwrap();
    wait(|| host.archive_status().issue.is_some());
    let issue = host.archive_status().issue.unwrap();
    assert!(issue.contains("暂无快速存档") && issue.contains("读档菜单"));
    assert_eq!(host.load_generation(), 0);
    host.save_game("quick".into(), Some("原局".into())).unwrap();
    wait(|| host.archive_status().write.is_some());
    let path = store.path("quick").unwrap();
    let original = fs::read(&path).unwrap();
    host.submit(command.clone()).unwrap();
    host.load_game("quick".into()).unwrap();
    wait(|| host.load_generation() != 0);
    let (loaded, snapshot) = host.sample_with_generation();
    assert_eq!(loaded, host.load_generation());
    assert_eq!(host.archive_status().load_receipt(loaded), Some("read"));
    assert_eq!(snapshot.current.state_hash, snapshot.previous.state_hash);
    assert!(host.archive_status().can_undo);
    assert_eq!(host.sample_view().current.tick, 0);
    host.review_action(ReviewAction::Undo).unwrap();
    wait(|| host.load_generation() > loaded);
    let (undone, next) = host.sample_with_generation();
    assert_eq!(undone, host.load_generation());
    assert_eq!(host.archive_status().load_receipt(loaded), None);
    assert_eq!(host.archive_status().load_receipt(undone), Some("return"));
    assert!(undone > loaded);
    assert_eq!(next.current.tick, 0);
    assert!(!Arc::ptr_eq(&snapshot.current, &next.current));
    assert!(!host.archive_status().can_undo);
    host.step().unwrap();
    let tape = host
        .request_replay()
        .unwrap()
        .recv_timeout(Duration::from_secs(5))
        .unwrap();
    assert_eq!(
        tape.command_log
            .iter()
            .flat_map(|row| &row.commands)
            .filter(|entry| **entry == command)
            .count(),
        1,
        "pending order lost on undo"
    );
    host.review_action(ReviewAction::Practice {
        slot: "quick".into(),
    })
    .unwrap();
    wait(|| host.archive_status().practice);
    let entered = host.load_generation();
    host.load_game("practice-quick".into()).unwrap();
    wait(|| host.archive_status().issue.is_some());
    assert!(
        host.archive_status()
            .issue
            .unwrap()
            .contains("练习暂无快速存档")
    );
    assert!(host.archive_status().practice);
    assert_eq!(host.load_generation(), entered);
    host.save_game("quick".into(), None).unwrap();
    wait(|| store.path("practice-quick").unwrap().is_file());
    assert_eq!(fs::read(path).unwrap(), original);
    // Explicit archive loads must honor exactly the selected row, even
    // when a same-named practice quicksave is also present.
    let practice = host.load_generation();
    assert_eq!(
        host.archive_status().load_receipt(practice),
        Some("practice")
    );
    for _ in 0..2 {
        let old = host.load_generation();
        host.load_game("practice-quick".into()).unwrap();
        wait(|| host.load_generation() != old);
        let status = host.archive_status();
        assert!(status.practice);
        assert_eq!(status.load_receipt(old), None);
        assert_eq!(status.load_receipt(host.load_generation()), Some("read"));
    }
    let practice = host.load_generation();
    host.load_game("quick".into()).unwrap();
    wait(|| host.load_generation() != practice);
    assert!(!host.archive_status().practice);
    let before = host.load_generation();
    host.load_game("missing".into()).unwrap();
    wait(|| host.archive_status().issue.is_some());
    assert_eq!(host.load_generation(), before);
    assert!(host.archive_status().issue.unwrap().contains("没有存档"));
}

#[test]
fn actual_controls_seek_play_fork_and_return_without_modifying_the_recording() {
    let dir = TempDirectory::new().unwrap();
    let path = SaveStore::new(dir.path().to_owned()).film_path();
    let mut original = game();
    let mut record = Recording::start(&original).unwrap();
    let command = order(&original);
    for tick in 0..42 {
        let commands = if tick == 15 {
            std::slice::from_ref(&command)
        } else {
            &[]
        };
        record.orders(tick, commands);
        original.tick(commands);
        original.discard_events();
        record.check(tick, original.state_hash());
    }
    record.finish(&original);
    let deferred = record.preparation(); // Completion won the queue race.
    record.write(&path).unwrap();
    assert!(!deferred.run(|| false));
    let contents = fs::read(&path).unwrap();
    let current = game();
    let header = current.engine().export_replay().unwrap();
    let host = HostRuntime::spawn(current, header, SimSpeed::Normal, true).unwrap();
    host.set_save_directory(dir.path().to_owned()).unwrap();
    host.review_action(ReviewAction::List).unwrap();
    wait(|| host.archive_status().recent.is_some());
    let info = host.archive_status().recent.unwrap();
    host.review_action(ReviewAction::Seek {
        id: info.id,
        tick: 14,
        practice: false,
    })
    .unwrap();
    wait(|| host.load_generation() > 0);
    assert!(host.archive_status().review);
    assert!(host.submit(command.clone()).is_err());
    for _ in 0..4 {
        host.step().unwrap();
    }
    let replay = host
        .request_replay()
        .unwrap()
        .recv_timeout(Duration::from_secs(5))
        .unwrap();
    assert_eq!(replay.final_tick, Some(18));
    assert_eq!(
        replay
            .command_log
            .iter()
            .flat_map(|bundle| &bundle.commands)
            .filter(|entry| **entry == command)
            .count(),
        1
    );
    host.review_action(ReviewAction::Branch).unwrap();
    wait(|| host.archive_status().practice);
    host.submit(command).unwrap();
    host.step().unwrap();
    host.review_action(ReviewAction::Undo).unwrap();
    wait(|| !host.archive_status().practice);
    assert_eq!(host.sample_view().current.tick, 0);
    assert_eq!(contents, fs::read(path).unwrap());
}

#[test]
fn completed_surrender_can_be_replayed_and_refused_in_practice() {
    use empire_contracts::generated::SimCommandProposeTermsKind;
    let dir = TempDirectory::new().unwrap();
    let path = SaveStore::new(dir.path().to_owned()).film_path();
    let (registry, mut config) = skeleton_match::opening_with_ruleset(
        TEST_REGISTRY,
        PACKAGED_CATALOG,
        &SkeletonMatch::default(),
        Some(RulesetId::DesktopV1),
    )
    .unwrap();
    for seat in &mut config.players {
        seat.is_ai = false;
    }
    let current = EngineRunner::new(Engine::new_live(Arc::new(registry), config).unwrap(), 0);
    let header = current.engine().export_replay().unwrap();
    let host = HostRuntime::spawn(current, header, SimSpeed::Normal, true).unwrap();
    host.set_save_directory(dir.path().to_owned()).unwrap();
    let views = host.subscribe_views().unwrap();
    host.submit(SimCommand::ProposeTerms {
        player_id: 1,
        queued: None,
        target_player_id: 0,
        subject_id: 1,
        kind: SimCommandProposeTermsKind::Surrender,
    })
    .unwrap();
    host.step().unwrap();
    let frame = loop {
        let view = views.recv_timeout(Duration::from_secs(3)).unwrap();
        if view.tick == 1 {
            break view;
        }
    };
    let offer = frame.player_view.as_ref().unwrap().incoming_offers[0].id;
    let response = |accept| SimCommand::RespondTerms {
        player_id: 0,
        queued: None,
        offer_id: offer,
        accept,
    };
    host.submit(response(true)).unwrap();
    host.step().unwrap();
    // List must follow the queued terminal film on the same worker.
    host.review_action(ReviewAction::List).unwrap();
    wait(|| host.archive_status().recent.is_some());
    let info = host.archive_status().recent.unwrap();
    let film = fs::read(&path).unwrap();
    let original = host.sample_view().current;
    assert!(original.outcome.is_some());
    assert_eq!(info.end_tick, 2);
    let seek = |tick, practice| {
        let before = host.load_generation();
        host.review_action(ReviewAction::Seek {
            id: info.id.clone(),
            tick,
            practice,
        })
        .unwrap();
        wait(|| host.load_generation() != before);
    };
    seek(2, false);
    assert_eq!(host.sample_view().current.state_hash, original.state_hash);
    assert!(host.sample_view().current.outcome.is_some());
    seek(1, true);
    assert!(host.sample_view().current.outcome.is_none());
    let branch = host.subscribe_views().unwrap();
    host.submit(response(false)).unwrap();
    host.step().unwrap();
    let changed = loop {
        let view = branch.recv_timeout(Duration::from_secs(3)).unwrap();
        if view.tick == 2 {
            break view;
        }
    };
    assert!(changed.outcome.is_none());
    assert!(
        changed
            .player_view
            .as_ref()
            .unwrap()
            .incoming_offers
            .is_empty()
    );
    host.review_action(ReviewAction::Undo).unwrap();
    wait(|| !host.archive_status().practice);
    assert_eq!(host.sample_view().current.state_hash, original.state_hash);
    assert_eq!(fs::read(path).unwrap(), film);
}

#[test]
#[ignore = "five-minute desktop battle crossing an automatic save boundary"]
fn autosave_captures_the_order_on_the_boundary_and_does_not_touch_manual_progress() {
    let dir = TempDirectory::new().unwrap();
    let store = SaveStore::new(dir.path().to_owned());
    let mut live = game();
    let edge = empire_contracts::generated::SIM_TPS * 300;
    for _ in 1..edge {
        live.tick(&[]);
        live.discard_events();
    }
    let command = order(&live);
    let replay = live.engine().export_replay().unwrap();
    let host =
        HostRuntime::spawn_at(live, replay, SimSpeed::Normal, true, None, false, edge - 1).unwrap();
    host.set_save_directory(dir.path().to_owned()).unwrap();
    host.save_game("manual-1".into(), Some("开战前".into()))
        .unwrap();
    wait(|| host.archive_status().write.is_some());
    let manual = store.path("manual-1").unwrap();
    let before = fs::read(&manual).unwrap();
    let started = Instant::now();
    host.submit(command.clone()).unwrap();
    host.step().unwrap();
    let submit_us = started.elapsed().as_micros();
    wait(|| {
        host.archive_status()
            .write
            .is_some_and(|stats| stats.autosave)
    });
    let timing = host.archive_status().write.unwrap();
    assert_eq!(timing.tick, edge);
    let (header, image) = store.read("auto-1").unwrap();
    assert!(header.summary.autosave);
    assert_eq!(header.summary.tick, edge);
    assert_eq!(
        image
            .engine
            .replay()
            .command_log
            .iter()
            .filter(|row| row.tick == edge - 1)
            .flat_map(|row| &row.commands)
            .filter(|entry| **entry == command)
            .count(),
        1
    );
    assert_eq!(before, fs::read(manual).unwrap());
    println!(
        "archive timings {} callerSubmitUs={submit_us}",
        serde_json::to_string(&timing).unwrap()
    );
}
