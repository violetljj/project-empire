use super::*;
use crate::{
    SimSpeed,
    blackwood::TEST_REGISTRY,
    runtime::{HostRuntime, ReviewAction},
    skeleton_match::{self, PACKAGED_CATALOG, SkeletonMatch},
};
use std::{fs, time::Duration};

#[test]
fn running_quickload_stops_before_a_change_of_map_but_not_a_new_arc() -> Result<(), Box<dyn Error>>
{
    use recovery::wait;
    let dir = TempDirectory::new()?;
    let origin_tick = {
        let (origin, _) =
            crate::scenarios::spawn("market_street", TEST_REGISTRY, SimSpeed::Normal, true)?;
        origin.set_save_directory(dir.path().to_owned()).unwrap();
        origin.save_game("quick".into(), None).unwrap();
        wait(|| origin.archive_status().write.is_some());
        origin.sample_view().current.tick
    };
    let (host, _) = crate::scenarios::spawn("oath_street", TEST_REGISTRY, SimSpeed::Normal, false)?;
    host.set_save_directory(dir.path().to_owned()).unwrap();
    wait(|| host.sample_view().current.tick > 0);
    host.load_game("quick".into()).unwrap();
    wait(|| host.load_generation() != 0);
    let (loaded, snapshot) = host.sample_with_generation();
    assert!(snapshot.current.paused);
    assert_eq!(snapshot.current.tick, origin_tick);
    assert_eq!(
        snapshot.current.native_map.as_ref().unwrap().id,
        "market_street"
    );
    host.set_paused(false).unwrap();
    wait(|| host.sample_view().current.tick > origin_tick);
    host.load_game("quick".into()).unwrap();
    wait(|| host.load_generation() > loaded);
    assert!(!host.sample_view().current.paused);
    wait(|| host.sample_view().current.tick > origin_tick);
    Ok(())
}

#[test]
fn a_prior_revision_can_resume_but_unknown_revisions_are_not_assumed_safe() {
    use super::super::identity::{RULE_REVISION, resumable};
    assert!((1..=6).all(resumable) && resumable(RULE_REVISION));
    assert!(!resumable(0) && !resumable(RULE_REVISION + 1));
}

#[test]
fn a_failed_film_stays_blocked_across_load_and_undo() -> Result<(), Box<dyn Error>> {
    use crate::replay::review::Recording;
    use recovery::wait;
    let dir = TempDirectory::new()?;
    let store = SaveStore::new(dir.path().to_owned());
    let mut original = recovery::game();
    let mut record = Recording::start(&original).unwrap();
    store.write("quick".into(), None, false, &original.capture_save()?)?;
    original.tick(&[]);
    record.check(0, original.state_hash() ^ 1);
    original.tick(&[]);
    record.finish(&original);
    record.write(&store.film_path())?;
    let game = recovery::game();
    let tape = game.engine().export_replay()?;
    let host = HostRuntime::spawn(game, tape, SimSpeed::Normal, true)?;
    host.set_save_directory(dir.path().to_owned()).unwrap();
    host.review_action(ReviewAction::List).unwrap();
    wait(|| host.archive_status().recent.is_some());
    host.review_action(ReviewAction::Seek {
        id: host.archive_status().recent.unwrap().id,
        tick: 0,
        practice: false,
    })
    .unwrap();
    wait(|| host.archive_status().review);
    host.step().unwrap();
    wait(|| host.archive_status().invalid_film);
    host.load_game("quick".into()).unwrap();
    wait(|| !host.archive_status().review);
    assert!(!host.archive_status().invalid_film);
    host.load_game("before-load".into()).unwrap();
    wait(|| host.archive_status().review);
    assert!(host.archive_status().invalid_film);
    host.review_action(ReviewAction::Branch).unwrap();
    host.step().unwrap();
    let replay = host
        .request_replay()
        .unwrap()
        .recv_timeout(Duration::from_secs(3))?;
    assert_eq!(replay.final_tick, Some(1));
    assert!(host.archive_status().review);
    assert!(host.archive_status().issue.unwrap().contains("校验"));
    Ok(())
}

#[test]
#[ignore = "requires a prior desktop build's quicksave and last-battle recording"]
fn previous_desktop_save_migrates_but_its_film_cannot_pose_as_current() -> Result<(), Box<dyn Error>>
{
    let dir = PathBuf::from(std::env::var_os("EMPIRE_ARCHIVE_PREVIOUS").ok_or("missing fixture")?);
    let store = SaveStore::new(dir);
    let originals = (
        fs::read(store.path("quick")?)?,
        fs::read(store.film_path())?,
    );
    let (header, snapshot) = store.read("quick")?;
    assert!(!snapshot.same_rules());
    let prior = snapshot.rule_revision();
    let registry = recovery::game().engine().world().registry.clone();
    let failed = crate::replay::review::Recording::read(&store.film_path(), &registry)
        .err()
        .ok_or("an earlier recording was accepted")?;
    assert!(failed.to_string().contains("模拟版本"), "{failed}");
    if let Some(rev) = prior {
        assert!(failed.to_string().contains(&format!("r{rev}")), "{failed}");
    }
    let mut original = EngineRunner::from_save(registry.clone(), snapshot)?;
    assert_eq!(original.engine().world().tick, header.summary.tick);
    let upgraded = original.capture_save()?;
    assert!(upgraded.same_rules());
    let mut round_trip = EngineRunner::from_save(registry, upgraded)?;
    for _ in 0..120 {
        original.tick(&[]);
        round_trip.tick(&[]);
        assert_eq!(
            original.engine().state_hash(),
            round_trip.engine().state_hash()
        );
    }
    assert_eq!(fs::read(store.path("quick")?)?, originals.0);
    assert_eq!(fs::read(store.film_path())?, originals.1);
    println!(
        "Migration PASS tick {} -> {} world {:08x}, previous film rejected ({failed}), both originals unchanged",
        header.summary.tick,
        original.engine().world().tick,
        original.engine().state_hash()
    );
    Ok(())
}

#[test]
fn new_capture_checks_the_active_pack_even_if_the_tape_begins_on_old_rules()
-> Result<(), Box<dyn Error>> {
    use crate::saves::{MAX_INFLATED_SAVE_BYTES, compressed_image, read_save_payload};
    use crate::{engine_runner::SavedMatch, replay::review::Recording};
    use empire_contracts::generated::DESKTOP_REPLAY_SIMULATION_VERSION;
    use empire_sim::content::ContentRegistry;
    // Synthetic tape prefix only. Actual earlier files use the ignored
    // earlier_desktop_file_round_trips test, with no byte modifications.
    let source = recovery::game();
    let current = rmp_serde::to_vec_named(DESKTOP_REPLAY_SIMULATION_VERSION)?;
    // Reuse the file reader/writer types. Direct to_vec/from_slice on
    // EngineSave would instantiate a second codec for the entire world.
    let image = SavedMatch::lab_image(source.capture_save()?.engine, 0);
    let compressed = compressed_image(Vec::new(), &image)?.finish()?;
    let mut body = read_save_payload(&compressed, MAX_INFLATED_SAVE_BYTES)?;
    let positions: Vec<_> = body
        .windows(current.len())
        .enumerate()
        .filter_map(|(i, field)| (field == current.as_slice()).then_some(i))
        .collect();
    assert_eq!(positions.len(), 1);
    let at = positions[0];
    body.splice(
        at..at + current.len(),
        rmp_serde::to_vec_named("desktop-25")?,
    );
    let old: SavedMatch = rmp_serde::from_read(&mut io::Cursor::new(body.as_slice()))?;
    assert!(!old.same_rules());
    let registry = Arc::new(ContentRegistry::from_json(TEST_REGISTRY)?);
    let mut active = EngineRunner::from_save(registry.clone(), old)?;
    for _ in 0..2 {
        let upgraded = active.capture_save()?;
        assert!(upgraded.same_rules());
        assert_eq!(
            upgraded.capture_version(),
            Some(DESKTOP_REPLAY_SIMULATION_VERSION)
        );
        assert_eq!(
            upgraded.engine.replay().simulation_version.as_deref(),
            Some("desktop-25")
        );
        active = EngineRunner::from_save(registry.clone(), upgraded)?;
        active.tick(&[]);
    }
    assert!(Recording::start(&active).is_some());
    let mut data: serde_json::Value = serde_json::from_slice(TEST_REGISTRY)?;
    let timer = data["abilities"][0]["cooldownTicks"].as_i64().unwrap();
    data["abilities"][0]["cooldownTicks"] = serde_json::json!(timer + 1);
    let changed = Arc::new(ContentRegistry::from_json(&serde_json::to_vec(&data)?)?);
    let error = EngineRunner::from_save(changed, active.capture_save()?)
        .err()
        .unwrap();
    assert!(error.to_string().contains("玩法数据"));

    // The in-game review starts at the restored snapshot, not tick zero.
    let dir = TempDirectory::new()?;
    let store = SaveStore::new(dir.path().to_owned());
    store.write("quick".into(), None, false, &active.capture_save()?)?;
    let tape = source.engine().export_replay()?;
    let host = HostRuntime::spawn(source, tape, SimSpeed::Normal, true)?;
    host.set_save_directory(dir.path().to_owned()).unwrap();
    host.load_game("quick".into()).unwrap();
    recovery::wait(|| host.load_generation() != 0);
    host.submit(SimCommand::Resign {
        player_id: 0,
        queued: None,
    })
    .unwrap();
    host.step().unwrap();
    host.review_action(ReviewAction::List).unwrap();
    recovery::wait(|| host.archive_status().recent.is_some());
    let (film, info) = Recording::read(&store.film_path(), &registry)?;
    assert_eq!((info.start_tick, info.end_tick), (2, 3));
    let (review, playback) = film.seek(
        registry,
        info.end_tick,
        &std::sync::atomic::AtomicBool::new(false),
        |_| {},
    )?;
    assert!(host.sample_view().current.outcome.is_some());
    assert!(playback.finished(&review));
    Ok(())
}

#[test]
#[ignore = "EMPIRE_ARCHIVE_FILE: an original archive from an earlier desktop client"]
fn earlier_desktop_file_round_trips_without_touching_the_source() -> Result<(), Box<dyn Error>> {
    use crate::replay::review::Recording;
    use std::sync::atomic::AtomicBool;
    let path = PathBuf::from(std::env::var_os("EMPIRE_ARCHIVE_FILE").ok_or("missing fixture")?);
    let bytes = super::super::read_bounded(&path)?;
    let header = read_header(bytes.as_slice())?;
    let slot = header.summary.slot.as_str();
    let dir = TempDirectory::new()?;
    let store = SaveStore::new(dir.path().to_owned());
    let copy = store.path(slot)?;
    fs::write(&copy, &bytes)?;
    assert_eq!(store.list()?, vec![header.summary.clone()]);
    let (_, saved) = store.read(slot)?;
    let desktop = saved.engine.config().ruleset == Some(RulesetId::DesktopV1);
    let expected = saved.engine.state_hash();
    let registry = recovery::game().engine().world().registry.clone();
    let mut live = EngineRunner::from_save(registry.clone(), saved)?;
    assert_eq!(live.engine().world().tick, header.summary.tick);
    assert_eq!(live.engine().state_hash(), expected);
    let upgraded = format!("migration/{slot}");
    store.write(upgraded.clone(), None, false, &live.capture_save()?)?;
    let (copy_header, current) = store.read(&upgraded)?;
    assert_eq!(copy_header.simulation_version, header.simulation_version);
    assert!(current.same_rules());
    if desktop && current.capture_version() != Some(&header.simulation_version) {
        assert!(
            open_replay(
                registry.clone(),
                current.engine.config().map.clone(),
                current.engine.replay()
            )
            .is_err()
        );
    }
    let mut resumed = EngineRunner::from_save(registry.clone(), current)?;
    let mut segment = Recording::start(&resumed);
    assert_eq!(segment.is_some(), desktop);
    for _ in 0..120 {
        let tick = resumed.engine().world().tick;
        live.tick(&[]);
        resumed.tick(&[]);
        assert_eq!(live.engine().state_hash(), resumed.engine().state_hash());
        if let Some(film) = &mut segment {
            resumed.take_replay_commands(Vec::new());
            film.check(tick, resumed.state_hash());
            resumed.discard_events();
        }
    }
    assert_eq!(live.engine().world().tick, header.summary.tick + 120);
    store.write(upgraded.clone(), None, false, &resumed.capture_save()?)?;
    let (latest, saved) = store.read(&upgraded)?;
    assert_eq!(latest.simulation_version, header.simulation_version);
    assert!(saved.same_rules());
    let again = EngineRunner::from_save(registry.clone(), saved)?;
    assert_eq!(live.engine().state_hash(), again.engine().state_hash());
    if let Some(mut film) = segment {
        film.finish(&resumed);
        film.write(&store.film_path())?;
        let (film, info) = Recording::read(&store.film_path(), &registry)?;
        assert_eq!(info.start_tick, header.summary.tick);
        assert_eq!(info.end_tick, header.summary.tick + 120);
        let (review, _) = film.seek(registry, info.end_tick, &AtomicBool::new(false), |_| {})?;
        assert_eq!(review.engine().state_hash(), live.engine().state_hash());
        println!(
            "Continuation film PASS {}..{} ({})",
            info.start_tick, info.end_tick, info.version
        );
    }
    assert_eq!(fs::read(&path)?, bytes);
    assert_eq!(fs::read(copy)?, bytes);
    println!(
        "Archive PASS {}: {} -> {} world {expected:08x} -> {:08x}",
        header.simulation_version,
        header.summary.tick,
        live.engine().world().tick,
        live.engine().state_hash()
    );
    Ok(())
}

#[test]
fn a_late_partial_write_during_the_last_block_is_not_silently_dropped() {
    // The whole image fits inside one block, so serialization succeeds.
    // Only draining the block to the deliberately short sink will fail.
    let mut sink = [0; 3];
    let error = super::super::write_named(&mut sink[..], &"checkpoint").unwrap_err();
    assert_eq!(error.kind(), io::ErrorKind::WriteZero);
    assert_eq!(&sink[1..], b"ch");
}

// Reproduce the original v1 file layout: named header without a 'sealed'
// flag, zlib body, no digest. Use the live saved state to avoid committing
// a binary fixture or conflating this file-layout test with an older game.
#[test]
fn before_seals_v1_resumes_and_corrupt_trailers_are_not_ignored() -> Result<(), Box<dyn Error>> {
    let dir = TempDirectory::new()?;
    let store = SaveStore::new(dir.path().to_owned());
    let mut source = recovery::game();
    for _ in 0..5 {
        source.tick(&[]);
    }
    let snapshot = crate::engine_runner::SavedMatch::lab_image(source.engine().capture_save()?, 0);
    store.write("old".into(), None, false, &snapshot)?;
    let path = store.path("old")?;
    let intact = fs::read(&path)?;
    let mut body = super::super::checked_body(&intact)?;
    let mut header = serde_json::to_value(read_header(&mut body)?)?;
    header.as_object_mut().unwrap().remove("sealed");
    let encoded = rmp_serde::to_vec_named(&header)?;
    let mut old = MAGIC.to_vec();
    old.extend_from_slice(&1_u16.to_le_bytes());
    old.extend_from_slice(&(encoded.len() as u32).to_le_bytes());
    old.extend_from_slice(&encoded);
    old.extend_from_slice(body);
    fs::write(&path, &old)?;
    let (header, saved) = store.read("old")?;
    assert!(!header.sealed);
    assert!(!saved.same_rules());
    let mut restored = EngineRunner::from_save(source.engine().world().registry.clone(), saved)?;
    assert!(restored.capture_save()?.same_rules());
    for _ in 0..20 {
        source.tick(&[]);
        restored.tick(&[]);
        assert_eq!(restored.engine().state_hash(), source.engine().state_hash());
    }
    assert_eq!(fs::read(&path)?, old);
    old.pop();
    fs::write(&path, &old)?;
    let failure = store.read("old").err().unwrap();
    assert!(failure.to_string().contains("不完整"));
    assert_eq!(fs::read(&path)?, old);
    Ok(())
}

#[test]
fn same_pack_id_with_different_rule_data_is_distinguished_from_relabeling()
-> Result<(), Box<dyn Error>> {
    use empire_sim::content::ContentRegistry;
    let source = recovery::game();
    let load = |data: &serde_json::Value| {
        let registry = ContentRegistry::from_json(&serde_json::to_vec(data).unwrap()).unwrap();
        EngineRunner::from_save(Arc::new(registry), source.capture_save().unwrap())
    };
    let mut data: serde_json::Value = serde_json::from_slice(TEST_REGISTRY)?;
    data["abilities"][0]["displayName"] = serde_json::json!("美术命名调整");
    assert_eq!(
        load(&data)?.engine().state_hash(),
        source.engine().state_hash()
    );
    let timer = data["abilities"][0]["cooldownTicks"].as_i64().unwrap();
    data["abilities"][0]["cooldownTicks"] = serde_json::json!(timer + 1);
    assert!(load(&data).err().unwrap().to_string().contains("玩法数据"));
    Ok(())
}

#[test]
fn mismatched_pack_keeps_current_match_old_slots_and_film() -> Result<(), Box<dyn Error>> {
    let dir = TempDirectory::new()?;
    let store = SaveStore::new(dir.path().to_owned());
    let source = recovery::game();
    store.write("manual".into(), None, false, &source.capture_save()?)?;
    let path = store.path("manual")?;
    let before = fs::read(&path)?;
    let mut registry: serde_json::Value = serde_json::from_slice(TEST_REGISTRY)?;
    registry["packIds"] = serde_json::json!(["different-test-pack"]);
    let (registry, config) = skeleton_match::opening_with_ruleset(
        &serde_json::to_vec(&registry)?,
        PACKAGED_CATALOG,
        &SkeletonMatch::default(),
        Some(RulesetId::DesktopV1),
    )?;
    let game = EngineRunner::new(Engine::new_live(Arc::new(registry), config)?, 0);
    let tape = game.engine().export_replay()?;
    let host = HostRuntime::spawn(game, tape, SimSpeed::Normal, true)?;
    host.set_save_directory(dir.path().to_owned()).unwrap();
    host.load_game("manual".into()).unwrap();
    recovery::wait(|| host.archive_status().issue.is_some());
    assert!(host.archive_status().issue.unwrap().contains("内容包"));
    assert_eq!(host.load_generation(), 0);
    assert_eq!(fs::read(&path)?, before);
    assert!(!host.archive_status().can_undo);
    assert!(!store.film_path().exists());
    host.review_action(ReviewAction::List).unwrap();
    recovery::wait(|| {
        host.archive_status()
            .issue
            .is_some_and(|s| s.contains("尚无完整战局"))
    });
    host.step().unwrap();
    assert_eq!(
        host.request_replay()
            .unwrap()
            .recv_timeout(Duration::from_secs(3))?
            .final_tick,
        Some(1)
    );
    Ok(())
}
