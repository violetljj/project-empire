use std::{error::Error, io, sync::Arc, thread, time::Instant};

use empire_contracts::generated::{AgeId, RulesetId, SIM_TPS, SimCommand, Vec2i};
use empire_sim::engine::Engine;

use crate::{
    EngineRunner,
    battlefield::BattlefieldMap,
    blackwood::TEST_REGISTRY,
    runner::SimRunner,
    skeleton_match::{self, PACKAGED_CATALOG, SkeletonMatch},
};

use super::{SaveStore, TempDirectory};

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
        Ok((size, write_ms, read_ms, runner.engine().state_hash()))
    })
    .join()
    .expect("archive I/O benchmark thread")?;
    eprintln!(
        "late_2v2 tick={BENCHMARK_TICK} population={population:?} entities={entities} hash={hash:08x} bytes={size} copy_ms={copy_ms:.3} write_ms={write_ms:.3} read_ms={read_ms:.3}"
    );
    assert_eq!(load_hash, hash);
    assert!(size <= 20_000_000, "archive exceeds 20 MB");
    assert!(copy_ms <= 20.0, "capture exceeds 20 ms");
    assert!(read_ms <= 3000.0, "load exceeds 3 s");
    Ok(())
}
