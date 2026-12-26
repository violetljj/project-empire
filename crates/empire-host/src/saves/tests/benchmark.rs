use std::{error::Error, io, sync::Arc, thread, time::Instant};

use empire_contracts::generated::{AgeId, RulesetId, SIM_TPS, SimCommand, Vec2i};
use empire_sim::engine::Engine;
use flate2::{Compression, write::ZlibEncoder};
use serde::Serialize;

use crate::{
    EngineRunner,
    battlefield::BattlefieldMap,
    blackwood::TEST_REGISTRY,
    runner::SimRunner,
    skeleton_match::{self, PACKAGED_CATALOG, SkeletonMatch},
};

use super::{SaveStore, TempDirectory};

// Compare in separate release processes with and without EMPIRE_PACK_FILM=1.
// Keeping several identical openings alive amplifies their resident cost for
// an external memory sampler. Only the temporary latest-film path is written.
#[test]
#[ignore = "capture / hold / publish / replay on the desktop opening or EMPIRE_FILM_LAB image"]
fn recording_budget() -> Result<(), Box<dyn Error>> {
    use crate::{engine_runner::SavedMatch, replay::review::Recording};
    use empire_sim::content::ContentRegistry;
    use std::{fs, sync::atomic::AtomicBool};

    let packed = std::env::var("EMPIRE_PACK_FILM").as_deref() == Ok("1");
    let lab = std::env::var_os("EMPIRE_FILM_LAB");
    let mut live = if let Some(path) = &lab {
        let bytes = fs::read(path)?;
        let mut input = io::Cursor::new(bytes.as_slice());
        let snapshot = rmp_serde::from_read(&mut input)?;
        assert_eq!(input.position(), bytes.len() as u64);
        let registry = Arc::new(ContentRegistry::from_json(TEST_REGISTRY)?);
        EngineRunner::from_save(registry, SavedMatch::lab_image(snapshot, 0))?
    } else {
        super::recovery::game()
    };
    let registry = live.engine().world().registry.clone();
    let start = live.engine().world().tick;
    let directory = TempDirectory::new()?;
    let path = SaveStore::new(directory.path().to_owned()).film_path();
    const RUNS: usize = 11;
    let mut records = Vec::with_capacity(RUNS + 1);
    eprintln!("film_start tick={start} packed={packed}");
    for index in 1..=RUNS + 1 {
        let at = Instant::now();
        let film = Recording::start(&live).ok_or("expected desktop recording")?;
        let capture = at.elapsed().as_micros();
        let at = Instant::now();
        if packed {
            assert!(film.preparation().run(|| false));
        }
        let prepare = at.elapsed().as_micros();
        records.push(film);
        eprintln!("film_held n={index} capture_us={capture} prepare_us={prepare}");
    }
    let at = Instant::now();
    drop(records.pop());
    eprintln!("film_drop us={}", at.elapsed().as_micros());
    assert!(!path.exists());
    for tick in start..start + 120 {
        // Issue actual scout moves in the bundled duel. Keep the lab's AI
        // seats untouched rather than injecting player commands into them.
        let order =
            (lab.is_none() && tick.is_multiple_of(30)).then(|| super::recovery::order(&live));
        live.tick(order.as_slice());
        live.take_replay_commands(Vec::new());
        live.discard_events();
        for film in &mut records {
            film.orders(tick, order.as_slice());
            film.check(tick, live.state_hash());
        }
    }
    let hash = live.engine().state_hash();
    eprintln!("film_publish hash={hash}");
    for mut film in records {
        let at = Instant::now();
        film.finish(&live);
        let finish = at.elapsed().as_micros();
        let at = Instant::now();
        film.write(&path)?;
        eprintln!(
            "film_written finish_us={finish} write_us={}",
            at.elapsed().as_micros()
        );
    }
    eprintln!("film_size bytes={}", fs::metadata(&path)?.len());
    for index in 1..=RUNS {
        let at = Instant::now();
        let (film, info) = Recording::read(&path, &registry)?;
        eprintln!("film_read read_us={}", at.elapsed().as_micros());
        assert_eq!((info.start_tick, info.end_tick), (start, start + 120));
        if index == RUNS {
            let (runner, _) = film.seek(
                registry.clone(),
                info.end_tick,
                &AtomicBool::new(false),
                |_| {},
            )?;
            assert_eq!(runner.engine().state_hash(), hash);
        }
    }
    Ok(())
}

// Separate a complete world scan from reading the cached checkpoint. This
// is the extra per-turn cost of the optional LAN evidence mode, not save I/O.
fn measure_world_scan(game: &EngineRunner) {
    use std::hint::black_box;
    let samples = 101;
    let expected = game.engine().state_hash();
    let mut times = Vec::with_capacity(samples);
    for _ in 0..samples {
        let start = Instant::now();
        let hash = black_box(game.engine()).state_hash();
        times.push(start.elapsed().as_secs_f64() * 1_000_000.0);
        assert_eq!(hash, expected);
    }
    times.sort_by(f64::total_cmp);
    eprintln!(
        "lan_world_scan tick={} entities={} samples={samples} median_us={:.1} p95_us={:.1} max_us={:.1}",
        game.engine().world().tick,
        game.engine().world().entities.iter().count(),
        times[50],
        times[95],
        times[100]
    );
}

// Keep this after *all* budget timings. An uncached rulebook rebuilds the
// digest but not the process-wide trigger cache. The same runner then mimics
// subsequent saves once the recording has taken its opening snapshot.
fn measure_capture_parts(game: &EngineRunner) -> Result<(), Box<dyn Error>> {
    use crate::saves::identity::Rulebook;
    use std::hint::black_box;

    let engine = game.engine();
    let expected = Rulebook::default().stamp(engine);
    let mut rules = [0.0; 21];
    let mut warm = [0.0; 21];
    for (rebuild, capture) in rules.iter_mut().zip(&mut warm) {
        let book = Rulebook::default();
        let start = Instant::now();
        let stamp = book.stamp(black_box(engine));
        *rebuild = start.elapsed().as_secs_f64() * 1000.0;
        assert_eq!(stamp, expected);
        let start = Instant::now();
        let image = black_box(game.capture_save()?);
        *capture = start.elapsed().as_secs_f64() * 1000.0;
        assert!(image.same_rules());
    }
    for (part, mut values) in [("rebuild_rulebook", rules), ("cached_capture", warm)] {
        values.sort_by(f64::total_cmp);
        eprintln!(
            "capture_parts part={part} samples={} median_ms={:.3} p95_ms={:.3} max_ms={:.3}",
            values.len(),
            values[10],
            values[19],
            values[20],
        );
    }
    Ok(())
}

#[test]
#[ignore = "30-minute 2v2 with more than 700 late-game population and real archive I/O"]
fn late_2v2_save_budget() -> Result<(), Box<dyn Error>> {
    const BENCHMARK_TICK: u32 = 30 * 60 * SIM_TPS;
    let (registry, mut config) = skeleton_match::opening_with_ruleset(
        TEST_REGISTRY,
        PACKAGED_CATALOG,
        &SkeletonMatch {
            skeleton: "twin_river_crossings".into(),
            seed: 1388,
            seats: 4,
            competitive: false,
            ..SkeletonMatch::default()
        },
        Some(RulesetId::DesktopV1),
    )?;
    for player in &mut config.players {
        player.is_ai = false;
        player.ai_difficulty = None;
    }
    config.starting_age = Some(AgeId::Imperial);
    config.max_population_cap = Some(200);
    let starts = config.map.player_starts.clone();
    assert_eq!(starts.len(), 4);
    assert_eq!(
        config.players.iter().map(|p| p.team).collect::<Vec<_>>(),
        [1, 1, 2, 2],
    );

    let registry = Arc::new(registry);
    let mut live = EngineRunner::new(Engine::new_live(Arc::clone(&registry), config)?, 0);
    measure_world_scan(&live);
    let muster_at = BENCHMARK_TICK - 40 * SIM_TPS;
    while live.engine().world().tick < muster_at {
        live.tick(&[]);
    }
    // Seed reserves late in the match through recorded commands. Use the generated battlefield,
    // its seasons, units and projectiles, while keeping the size benchmark repeatable.
    let mut reserves = Vec::new();
    for (seat, start) in starts.iter().enumerate() {
        for index in 0..188 {
            reserves.push(SimCommand::DebugSpawnEntity {
                player_id: seat as i32,
                queued: None,
                owner_id: seat as i32,
                def_id: match index % 6 {
                    0 => "villager",
                    1 | 2 => "spearman",
                    3 | 4 => "archer",
                    _ => "knight",
                }
                .into(),
                tile_x: start.tile_x + index % 15 - 7,
                tile_y: start.tile_y + index / 15 - 6,
                complete: Some(true),
            });
        }
    }
    live.tick(&reserves);
    let mut march = Vec::new();
    for seat in 0..starts.len() {
        let target = &starts[(seat + 2) % starts.len()];
        let seat = seat as i32;
        let ids = live
            .engine()
            .world()
            .entities
            .iter()
            .filter(|unit| unit.owner_id == seat && unit.def_id == "archer")
            .take(8)
            .map(|unit| unit.id)
            .collect();
        march.push(SimCommand::AttackMove {
            player_id: seat,
            entity_ids: ids,
            queued: None,
            target: Vec2i {
                x: target.tile_x * 1000 + 500,
                y: target.tile_y * 1000 + 500,
            },
            formation: None,
            line_end: None,
            facing_milli_deg: None,
        });
    }
    live.tick(&march);
    while live.engine().world().tick < BENCHMARK_TICK {
        live.tick(&[]);
    }
    let world = live.engine().world();
    let population: Vec<_> = world.players.values().map(|p| p.population).collect();
    assert!(
        population.iter().all(|&value| value >= 175),
        "{population:?}"
    );
    let entities = world.entities.iter().count();
    let hash = live.engine().state_hash();
    measure_world_scan(&live);
    let directory = TempDirectory::new()?;
    let copy_started = Instant::now();
    let image = live.capture_save()?;
    let copy_ms = copy_started.elapsed().as_secs_f64() * 1000.0;
    let (size, write_ms, read_ms, load_hash) = thread::spawn(move || -> io::Result<_> {
        let storage = SaveStore::new(directory.path().to_owned());
        let slot = "late-2v2";
        let started = Instant::now();
        storage.write(slot.into(), None, false, &image)?;
        let write_ms = started.elapsed().as_secs_f64() * 1000.0;
        let size = storage.size(slot)?;
        let started = Instant::now();
        let (_, restored) = storage.read(slot)?;
        let _replay = restored.engine.replay().clone();
        let runner = EngineRunner::from_save(registry, restored).map_err(io::Error::other)?;
        let _map = BattlefieldMap::from_opening(runner.engine().world());
        let read_ms = started.elapsed().as_secs_f64() * 1000.0;
        // Compare both write paths on one immutable checkpoint in this
        // process. A zlib stream need not be byte-identical; its *payload* must.
        let started = Instant::now();
        let mut previous = ZlibEncoder::new(Vec::new(), Compression::fast());
        image
            .serialize(&mut rmp_serde::Serializer::new(&mut previous).with_struct_map())
            .map_err(io::Error::other)?;
        let previous = previous.finish()?;
        let direct_ms = started.elapsed().as_secs_f64() * 1000.0;
        let started = Instant::now();
        let current = super::super::compressed_image(Vec::new(), &image)?.finish()?;
        let buffered_ms = started.elapsed().as_secs_f64() * 1000.0;
        let inflate = |bytes: &[u8]| {
            super::super::read_save_payload(bytes, super::super::MAX_INFLATED_SAVE_BYTES)
        };
        assert!(inflate(&previous)? == inflate(&current)?);
        eprintln!(
            "late_2v2 payload_equal=true direct_ms={direct_ms:.3} buffered_ms={buffered_ms:.3} compressed_bytes={} -> {}",
            previous.len(), current.len()
        );
        Ok((size, write_ms, read_ms, runner.engine().state_hash()))
    })
    .join()
    .expect("archive I/O benchmark thread")?;
    eprintln!(
        "late_2v2 tick={BENCHMARK_TICK} population={population:?} entities={entities} hash={hash:08x} bytes={size} copy_ms={copy_ms:.3} write_ms={write_ms:.3} read_ms={read_ms:.3}"
    );
    assert_eq!(load_hash, hash);
    measure_capture_parts(&live)?;
    assert!(size <= 20_000_000, "archive exceeds 20 MB");
    assert!(copy_ms <= 20.0, "capture exceeds 20 ms");
    assert!(read_ms <= 3000.0, "load exceeds 3 s");
    Ok(())
}
