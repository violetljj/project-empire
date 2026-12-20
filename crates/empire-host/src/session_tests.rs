use std::{
    error::Error,
    hint::black_box,
    path::PathBuf,
    sync::{Arc, Barrier},
    thread,
    time::{Duration, Instant},
};

use empire_contracts::generated::{
    DesktopEntityActivity, ReplayDocument, SIM_TPS, SimCommand, SimEvent, Vec2i,
};

use super::{
    blackwood::{self, TEST_REGISTRY},
    clock::{MAX_CATCH_UP_TICKS, SimSpeed, TickClock},
    fake::FakeSim,
    replay::FileSaves,
    runner::{SimRunner, WorldView},
    runtime::HostRuntime,
    view::ViewWriter,
};

type TestResult = Result<(), Box<dyn Error>>;

#[test]
fn clock_runs_all_five_speeds() {
    let now = Instant::now();
    for (speed, period_micros) in [
        (SimSpeed::Half, 100_000),
        (SimSpeed::Normal, 50_000),
        (SimSpeed::Double, 25_000),
        (SimSpeed::Quadruple, 12_500),
        (SimSpeed::Octuple, 6_250),
    ] {
        let mut clock = TickClock::new(now, speed, false);
        let period = Duration::from_micros(period_micros);
        assert_eq!(clock.wait(now), Some(period));
        assert!(!clock.claim_tick(now + period - Duration::from_nanos(1), 0));
        assert!(clock.claim_tick(now + period, 0));
        assert!(!clock.claim_tick(now + period, 1));
        assert_eq!(clock.wait(now + period), Some(period));
    }
}

#[test]
fn clock_caps_catch_up_and_rebases_wall_time() {
    let now = Instant::now();
    let mut clock = TickClock::new(now, SimSpeed::Normal, false);
    let late = now + Duration::from_secs(2);
    for ticks_in_burst in 0..MAX_CATCH_UP_TICKS {
        assert!(clock.claim_tick(late, ticks_in_burst));
    }
    assert!(!clock.claim_tick(late, MAX_CATCH_UP_TICKS));
    assert_eq!(clock.wait(late), Some(Duration::from_millis(50)));
    assert!(clock.claim_tick(late + Duration::from_millis(50), 0));
}

#[test]
fn octuple_yields_after_four_ticks_and_bounds_the_next_burst() {
    let start = Instant::now();
    let period = SimSpeed::Octuple.period();
    let burst = period * u32::from(MAX_CATCH_UP_TICKS);
    for (late_by, due, remaining) in [
        (Duration::ZERO, 1, period),
        (period / 2, 1, period / 2),
        (burst, 2, period),
        (burst + Duration::from_nanos(1), 0, period),
    ] {
        let mut clock = TickClock::new(start, SimSpeed::Octuple, false);
        let now = start + burst + period + late_by;
        for tick in 0..MAX_CATCH_UP_TICKS {
            assert!(clock.claim_tick(now, tick));
        }
        assert!(!clock.claim_tick(now, MAX_CATCH_UP_TICKS));
        for tick in 0..due {
            assert!(clock.claim_tick(now, tick));
        }
        assert!(!clock.claim_tick(now, due));
        assert_eq!(clock.wait(now), Some(remaining));
    }
}

#[test]
fn pause_discards_debt_and_speed_changes_reset_the_deadline() {
    let now = Instant::now();
    let mut clock = TickClock::new(now, SimSpeed::Normal, false);
    assert!(clock.set_paused(now, true));
    let later = now + Duration::from_secs(5);
    assert!(!clock.claim_tick(later, 0));
    assert_eq!(clock.wait(later), None);
    assert_eq!(clock.interpolation_period(), None);
    assert!(clock.set_speed(later, SimSpeed::Octuple));
    assert!(clock.set_paused(later, false));
    assert!(!clock.claim_tick(later, 0));
    assert!(clock.claim_tick(later + Duration::from_micros(6_250), 0));
}

#[test]
fn published_views_remain_immutable_while_the_next_tick_is_written() {
    let mut fake = FakeSim::new(10);
    let mut initial = WorldView::default();
    fake.write_view(&mut initial);
    let (mut writer, reader) = ViewWriter::new(initial);
    let before = Instant::now();
    let held = reader.sample(before);
    let first_entities = held.current.entities.clone();
    assert_eq!(held.alpha, 1.0);
    assert!(Arc::ptr_eq(&held.previous, &held.current));

    fake.tick(&[]);
    writer.publish(&fake, 1, fake.state_hash(), Some(Duration::from_secs(10)));
    let at_start = reader.sample(before);
    let between = reader.sample(before + Duration::from_secs(5));
    let after = reader.sample(before + Duration::from_secs(20));
    assert_eq!((at_start.previous.tick, at_start.current.tick), (0, 1));
    assert_eq!(at_start.alpha, 0.0);
    assert!((0.0..1.0).contains(&between.alpha));
    assert_ne!(between.alpha, 0.0);
    assert_eq!(after.alpha, 1.0);

    for tick in 2..5 {
        fake.tick(&[]);
        writer.publish(&fake, tick, fake.state_hash(), None);
    }
    let newest = reader.sample(Instant::now());
    assert_eq!((newest.previous.tick, newest.current.tick), (3, 4));
    assert_eq!(newest.alpha, 1.0);
    assert_eq!(held.current.tick, 0);
    assert_eq!(held.current.entities, first_entities);
    assert_ne!(newest.current.entities, first_entities);
}

#[test]
fn blackwood_death_is_visible_for_forty_ticks_but_never_commandable() {
    let (host, _) = blackwood::spawn(TEST_REGISTRY, SimSpeed::Normal, true)
        .expect("the built-in Blackwood host starts");
    let initial = host.sample_view().current;
    let player = initial.player_view.as_ref().expect("local player");
    let villager = player
        .own_entities
        .iter()
        .find(|actor| actor.def_id == "villager")
        .expect("the local player starts with villagers");
    let id = villager.id;
    assert_eq!(initial.age_defs.len(), 4);
    assert!(!initial.tech_defs.is_empty());
    assert_eq!(initial.civilization_defs.len(), 8);
    assert_eq!(
        initial
            .entities
            .iter()
            .find(|actor| actor.id == id)
            .unwrap()
            .hp_permille,
        1_000
    );
    host.submit(SimCommand::DeleteEntity {
        player_id: player.player_id,
        queued: None,
        entity_ids: vec![id],
    })
    .expect("submit the local deletion order");

    let advance_to = |tick| {
        let until = Instant::now() + Duration::from_secs(3);
        loop {
            let view = host.sample_view().current;
            if view.tick == tick {
                break view;
            }
            assert!(Instant::now() < until, "did not publish boundary {tick}");
            thread::yield_now();
        }
    };
    host.step().expect("advance the death tick");
    let first = advance_to(1);
    let actor = first
        .entities
        .iter()
        .find(|actor| actor.id == id)
        .expect("death stays in the render view");
    assert_eq!(
        (
            actor.activity,
            actor.hp_permille,
            actor.death_tick,
            actor.carrying
        ),
        (DesktopEntityActivity::Death, 0, Some(0), None)
    );
    assert!(
        first
            .entities
            .windows(2)
            .all(|pair| pair[0].id < pair[1].id)
    );
    assert!(
        !first
            .player_view
            .as_ref()
            .unwrap()
            .own_entities
            .iter()
            .any(|actor| actor.id == id)
    );

    let last = 2 * SIM_TPS;
    for _ in 1..last {
        host.step().expect("advance the animation");
    }
    assert!(advance_to(last).entities.iter().any(|actor| actor.id == id));
    host.step().expect("advance after the animation");
    assert!(
        !advance_to(last + 1)
            .entities
            .iter()
            .any(|actor| actor.id == id)
    );
}

#[test]
fn hud_receives_consecutive_published_ticks_without_waiting_for_render_frames() {
    let fake = FakeSim::new(10);
    let replay = fake.replay_header();
    let host = HostRuntime::spawn(fake, replay, SimSpeed::Normal, true).expect("start paused host");
    let views = host.subscribe_views().expect("subscribe from the HUD");
    for _ in 0..4 {
        host.step().expect("advance the host");
    }
    for expected in 0..=4 {
        let received = views
            .recv_timeout(Duration::from_secs(1))
            .expect("receive each boundary");
        assert_eq!(received.tick, expected);
    }
}

fn snapshot_replay(host: &HostRuntime) -> Result<ReplayDocument, Box<dyn Error>> {
    Ok(host
        .request_replay()?
        .recv_timeout(Duration::from_secs(3))?)
}

#[test]
fn clock_controls_publish_while_paused_without_advancing_or_mutating_held_views() -> TestResult {
    let fake = FakeSim::new(1);
    let replay = fake.replay_header();
    let host = HostRuntime::spawn(fake, replay, SimSpeed::Normal, true)?;
    let feed = host.subscribe_views()?;
    let opening = feed.recv_timeout(Duration::from_secs(1))?;
    for expected in [SimSpeed::Double, SimSpeed::Quadruple, SimSpeed::Octuple] {
        host.adjust_speed(true)?;
        let state = feed.recv_timeout(Duration::from_secs(1))?;
        assert_eq!((state.tick, state.paused, state.speed), (0, true, expected));
    }
    host.adjust_speed(true)?;
    host.adjust_speed(false)?;
    let slower = feed.recv_timeout(Duration::from_secs(1))?;
    assert_eq!(slower.speed, SimSpeed::Quadruple);
    host.toggle_pause()?;
    assert!(!feed.recv_timeout(Duration::from_secs(1))?.paused);
    assert_eq!((opening.tick, opening.paused, opening.speed), (0, true, SimSpeed::Normal));
    Ok(())
}

#[test]
fn paused_step_applies_commands_to_the_next_tick_and_records_wire_order() -> TestResult {
    let fake = FakeSim::new(10);
    let replay = fake.replay_header();
    let host = HostRuntime::spawn(fake, replay, SimSpeed::Normal, true)?;
    let first = host.sample_view().current.entities[0];
    assert_eq!(snapshot_replay(&host)?.final_tick, Some(0));
    host.set_speed(SimSpeed::Double)?;
    host.set_paused(true)?;
    host.submit(SimCommand::Move {
        player_id: first.owner_id,
        queued: None,
        entity_ids: vec![first.id],
        target: Vec2i {
            x: first.x + 2_000,
            y: first.y,
        },
        formation: None,
        line_end: None,
        facing_milli_deg: None,
    })?;
    host.step()?;
    host.submit(SimCommand::Stop {
        player_id: first.owner_id,
        queued: None,
        entity_ids: vec![first.id],
    })?;
    host.step()?;
    let replay = snapshot_replay(&host)?;
    let sampled = host.sample_view();

    assert_eq!(sampled.alpha, 1.0);
    assert_eq!((sampled.previous.tick, sampled.current.tick), (1, 2));
    assert_eq!(sampled.previous.entities[0].x, first.x + 50);
    assert_eq!(
        sampled.current.entities[0].x,
        sampled.previous.entities[0].x
    );
    assert_eq!(replay.final_tick, Some(2));
    assert_eq!(replay.command_log.len(), 2);
    assert_eq!(replay.command_log[0].tick, 0);
    assert_eq!(replay.command_log[1].tick, 1);
    assert_eq!(replay.checksums[0].tick, 0);
    assert_eq!(replay.checksums[0].state_hash, sampled.previous.state_hash);

    let json = serde_json::to_value(replay)?;
    assert_eq!(json["formatVersion"], 1);
    assert_eq!(json["commandLog"][0]["commands"][0]["type"], "move");
    assert_eq!(json["commandLog"][1]["commands"][0]["type"], "stop");
    assert_eq!(json["finalTick"], 2);
    Ok(())
}

#[test]
fn events_are_delivered_in_tick_and_emission_order() -> TestResult {
    let fake = FakeSim::new(10);
    let replay = fake.replay_header();
    let host = HostRuntime::spawn(fake, replay, SimSpeed::Normal, true)?;
    for _ in 0..160 {
        host.step()?;
    }
    assert_eq!(snapshot_replay(&host)?.final_tick, Some(160));
    let mut events = Vec::new();
    host.drain_events(&mut events);
    assert_eq!(events.len(), 2);
    for (batch, tick) in events.iter().zip([79, 159]) {
        assert_eq!(batch.tick, tick);
        assert!(matches!(batch.events.as_slice(), [
                SimEvent::EntityDied { tick: death, .. },
                SimEvent::EntitySpawned { tick: birth, .. },
            ] if *death == tick && *birth == tick));
    }
    assert_eq!(host.sample_view().current.entities.len(), 10);
    Ok(())
}

#[test]
fn file_saves_can_replace_payloads_and_round_trip_replays() -> TestResult {
    struct TemporarySave(PathBuf);

    impl Drop for TemporarySave {
        fn drop(&mut self) {
            let _ = std::fs::remove_file(&self.0);
        }
    }

    let path = TemporarySave(
        std::env::temp_dir().join(format!("empire-host-save-{}.json", std::process::id())),
    );
    FileSaves::write(&path.0, b"opaque engine data")?;
    assert_eq!(FileSaves::read(&path.0)?, b"opaque engine data");
    let replay = FakeSim::new(10).replay_header();
    FileSaves::write_replay(&path.0, &replay)?;
    assert_eq!(
        serde_json::to_value(FileSaves::read_replay(&path.0)?)?,
        serde_json::to_value(replay)?
    );
    Ok(())
}

fn report(label: &str, mut durations: Vec<Duration>) {
    durations.sort_unstable();
    let count = durations.len();
    let ms = |duration: Duration| duration.as_secs_f64() * 1_000.0;
    let mean = durations.iter().copied().sum::<Duration>() / count as u32;
    println!(
        "{label} ({count} samples), mean {:.4} ms, p50 {:.4} ms, p99 {:.4} ms, max {:.4} ms",
        ms(mean),
        ms(durations[count.div_ceil(2) - 1]),
        ms(durations[(count * 99).div_ceil(100) - 1]),
        ms(durations[count - 1])
    );
}

#[test]
#[ignore = "Manual 10,000-unit publication benchmark, use --ignored --nocapture"]
fn benchmark_fake_view_exchange() {
    const SAMPLES: u32 = 512;
    let mut fake = FakeSim::new(10_000);
    let mut initial = WorldView::default();
    fake.write_view(&mut initial);
    let (mut writer, exchange) = ViewWriter::new(initial);

    // At 4× speed, release the reader and publisher together for each tick to exercise overlap.
    // Pacing, synchronization and simulation are outside the measured intervals.
    let barrier = Arc::new(Barrier::new(2));
    let reader_barrier = Arc::clone(&barrier);
    let reader = thread::spawn(move || {
        let mut acquisition = Vec::with_capacity(SAMPLES as usize);
        let mut transform_scan = Vec::with_capacity(SAMPLES as usize);
        for _ in 0..SAMPLES {
            reader_barrier.wait();
            let start = Instant::now();
            let frames = exchange.sample(start);
            let acquired = Instant::now();
            acquisition.push(acquired - start);
            let coordinate_sum = frames
                .previous
                .entities
                .iter()
                .chain(&frames.current.entities)
                .map(|entity| i64::from(entity.x) + i64::from(entity.y) + i64::from(entity.z))
                .sum::<i64>();
            black_box((coordinate_sum, frames.alpha));
            transform_scan.push(acquired.elapsed());
        }
        (acquisition, transform_scan)
    });

    let mut publication = Vec::with_capacity(SAMPLES as usize);
    let period = SimSpeed::Quadruple.period();
    let mut deadline = Instant::now();
    for tick in 1..=SAMPLES {
        deadline += period;
        thread::sleep(deadline.saturating_duration_since(Instant::now()));
        fake.tick(&[]);
        let hash = fake.state_hash();
        barrier.wait();
        let start = Instant::now();
        writer.publish(&fake, tick, hash, Some(period));
        publication.push(start.elapsed());
    }
    let (acquisition, transform_scan) = reader.join().expect("benchmark reader should finish");
    report("write and publish", publication);
    report("acquire two complete views and alpha", acquisition);
    report(
        "scan positions of all entities in both views",
        transform_scan,
    );
}
