use std::{error::Error, path::PathBuf, process::Command, sync::Arc, time::Instant};

use empire_contracts::{
    generated::{
        AgeId, MapSkeletonDef, ReplayPlayer, RevealMode, RulesetId, SIM_TPS, SimEvent,
        TickCommandBundle, VictoryMode,
    },
    map::{MapDocument, MapEntityPlacement, TerrainType},
};
use empire_sim::{
    content::ContentRegistry,
    desktop_ai::economy::Controller,
    engine::{Engine, MatchConfig},
    mapgen::skeleton,
};
use serde::Serialize;

const REGISTRY: &[u8] = include_bytes!("../../empire-client/src/host/registry.generated.json");
const MINUTE: u32 = 60 * SIM_TPS;

#[test]
fn economy_controller_can_restore_its_next_decision_boundary() -> Result<(), Box<dyn Error>> {
    let controller = Controller::default();
    let restored: Controller = serde_json::from_slice(&serde_json::to_vec(&controller)?)?;
    for tick in 0..120 {
        assert_eq!(
            controller.should_decide(tick, 1),
            restored.should_decide(tick, 1)
        );
        assert!(!(controller.should_decide(tick, 0) && controller.should_decide(tick, 1)));
    }
    Ok(())
}

fn authored_map() -> Result<MapSkeletonDef, Box<dyn Error>> {
    let root = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../..");
    let result = Command::new("node")
        .args([
            "--experimental-strip-types",
            "tools/map-preview/skeletons.mjs",
        ])
        .current_dir(root)
        .output()?;
    assert!(
        result.status.success(),
        "{}",
        String::from_utf8_lossy(&result.stderr)
    );
    Ok(
        serde_json::from_slice::<Vec<MapSkeletonDef>>(&result.stdout)?
            .into_iter()
            .find(|def| def.id == "blackwood_pass")
            .expect("authored Blackwood map"),
    )
}

fn neutral_raiding_sites(map: &mut MapDocument) {
    let start = &map.player_starts[1];
    let center = (start.tile_x, start.tile_y);
    let valid = |x: i32, y: i32, map: &MapDocument| {
        (y..y + 3).all(|yy| {
            (x..x + 3).all(|xx| {
                xx >= 1
                    && yy >= 1
                    && xx < map.width - 1
                    && yy < map.height - 1
                    && matches!(
                        map.terrain[(yy * map.width + xx) as usize],
                        TerrainType::Grass | TerrainType::Meadow | TerrainType::Dirt
                    )
                    && !map
                        .placements
                        .iter()
                        .any(|e| (e.tile_x - xx).abs() <= 1 && (e.tile_y - yy).abs() <= 1)
            })
        })
    };
    for id in ["lumber_camp", "farm"] {
        let (x, y) = (5_i32..=7)
            .flat_map(|ring| {
                (-ring..=ring).flat_map(move |dy| {
                    (-ring..=ring).filter_map(move |dx| {
                        (dx.abs().max(dy.abs()) == ring).then_some((center.0 + dx, center.1 + dy))
                    })
                })
            })
            .find(|&(x, y)| valid(x, y, map))
            .expect("Blackwood opening has a neutral camp footprint");
        map.placements.push(MapEntityPlacement {
            def_id: id.into(),
            owner_id: -1,
            tile_x: x,
            tile_y: y,
            facing_milli_deg: 0,
            footprint_tiles_x: None,
            footprint_tiles_y: None,
        });
    }
}

fn match_config(
    registry: &ContentRegistry,
    map: &MapSkeletonDef,
    seed: i64,
) -> Result<MatchConfig, Box<dyn Error>> {
    let mut map = skeleton::generate_desktop(registry, map, seed, 2, false)?.map;
    neutral_raiding_sites(&mut map);
    let players = ["aegis_kingdom", "steppe_khanate"]
        .into_iter()
        .enumerate()
        .map(|(i, id)| ReplayPlayer {
            player_id: i as i32,
            color_index: i as i32,
            team: i as i32,
            civ_id: id.into(),
            name: id.into(),
            is_ai: false,
            ai_difficulty: None,
        })
        .collect();
    Ok(MatchConfig {
        ruleset: Some(RulesetId::DesktopV1),
        seed,
        map,
        players,
        max_population_cap: None,
        victory_mode: Some(VictoryMode::Conquest),
        diplomacy_locked: None,
        starting_age: None,
        starting_resources_mode: None,
        reveal_mode: Some(RevealMode::Normal),
        treaty_minutes: Some(20),
        seasons_enabled: None,
        retain_history: Some(true),
    })
}

#[derive(Debug, Serialize)]
#[serde(rename_all = "camelCase")]
struct ResultRow {
    seed: i64,
    hash: u32,
    castle_at: [Option<u32>; 2],
    idle_at_minute_ten: [i32; 2],
    estate: i32,
    tithe: i32,
    branch: i32,
    slaughter: i32,
    plunder: i32,
    pack: i32,
    unpack: i32,
    trained_mounted: i32,
    resources: [empire_contracts::generated::ResourceBundle; 2],
    rejected: Vec<SimEvent>,
    decide_p50_us: [u128; 2],
    decide_p99_us: [u128; 2],
}

fn percentiles(samples: &mut [u128]) -> (u128, u128) {
    samples.sort_unstable();
    let index = |p: usize| (samples.len() * p).div_ceil(100).saturating_sub(1);
    (samples[index(50)] / 1000, samples[index(99)] / 1000)
}

fn play(
    registry: Arc<ContentRegistry>,
    config: MatchConfig,
    ticks: u32,
) -> Result<(ResultRow, Vec<TickCommandBundle>), Box<dyn Error>> {
    let seed = config.seed;
    let mut engine = Engine::new_live(registry, config)?;
    let mut controllers = [Controller::default(), Controller::default()];
    let mut decisions = [Vec::new(), Vec::new()];
    let mut orders = Vec::new();
    let mut idle = [0; 2];
    for tick in 0..ticks {
        let mut commands = Vec::new();
        for (i, controller) in controllers.iter_mut().enumerate() {
            if controller.should_decide(tick, i as i32) {
                let view = engine
                    .world()
                    .desktop_player_view(i as i32)
                    .expect("desktop seat view");
                let before = Instant::now();
                let chosen = controller.decide(&view);
                decisions[i].push(before.elapsed().as_nanos());
                commands.extend(chosen);
            }
        }
        engine.step(&commands);
        if !commands.is_empty() {
            orders.push(TickCommandBundle { tick, commands });
        }
        if tick + 1 == 10 * MINUTE {
            for (seat, count) in idle.iter_mut().enumerate() {
                *count = engine
                    .world()
                    .residents
                    .as_ref()
                    .expect("desktop residents")
                    .player_view(seat as i32)
                    .resident_counts
                    .idle;
            }
        }
    }
    let [a, b] = &mut decisions;
    let (p50a, p99a) = percentiles(a);
    let (p50b, p99b) = percentiles(b);
    let mut row = ResultRow {
        seed,
        hash: engine.state_hash(),
        castle_at: [None, None],
        idle_at_minute_ten: idle,
        estate: 0,
        tithe: 0,
        branch: 0,
        slaughter: 0,
        plunder: 0,
        pack: 0,
        unpack: 0,
        trained_mounted: 0,
        resources: [0, 1].map(|owner| engine.world().players[&owner].resources.clone()),
        rejected: Vec::new(),
        decide_p50_us: [p50a, p50b],
        decide_p99_us: [p99a, p99b],
    };
    for event in &engine.world().events {
        match event {
            SimEvent::AgeAdvanced {
                tick,
                player_id,
                new_age: AgeId::Castle,
            } => row.castle_at[*player_id as usize] = Some(*tick),
            SimEvent::EstateBonusApplied { .. } => row.estate += 1,
            SimEvent::EstateTithePaid { .. } => row.tithe += 1,
            SimEvent::AgeBranchSelected { .. } => row.branch += 1,
            SimEvent::HerdSlaughtered { .. } => row.slaughter += 1,
            SimEvent::PlunderAwarded { .. } => row.plunder += 1,
            SimEvent::BuildingPacked { .. } => row.pack += 1,
            SimEvent::BuildingUnpacked { .. } => row.unpack += 1,
            SimEvent::EntitySpawned {
                tick,
                owner_id: 1,
                def_id,
                ..
            } if *tick > 0
                && engine
                    .world()
                    .definition(1, def_id)
                    .is_some_and(|def| def.tags.iter().any(|tag| tag == "cavalry")) =>
            {
                row.trained_mounted += 1
            }
            SimEvent::CommandRejected { .. } => row.rejected.push(event.clone()),
            _ => {}
        }
    }
    Ok((row, orders))
}

fn replay_hash(
    registry: Arc<ContentRegistry>,
    config: MatchConfig,
    orders: &[TickCommandBundle],
    ticks: u32,
) -> Result<u32, Box<dyn Error>> {
    let mut engine = Engine::new_live(registry, config)?;
    let mut tape = orders.iter().peekable();
    for tick in 0..ticks {
        let orders = if tape.peek().is_some_and(|bundle| bundle.tick == tick) {
            tape.next().expect("order bundle").commands.as_slice()
        } else {
            &[]
        };
        engine.step(orders);
    }
    Ok(engine.state_hash())
}

#[test]
#[ignore = "five authored Blackwood seeds with two independent command replays"]
fn desktop_economy_blackwood_five_seeds() -> Result<(), Box<dyn Error>> {
    let registry = Arc::new(ContentRegistry::from_json(REGISTRY)?);
    let map = authored_map()?;
    let selected = std::env::var("EMPIRE_P1_SEED")
        .ok()
        .map(|seed| seed.parse::<i64>())
        .transpose()?;
    let ticks = std::env::var("EMPIRE_P1_TICKS")
        .ok()
        .map(|ticks| ticks.parse::<u32>())
        .transpose()?
        .unwrap_or(25 * MINUTE);
    let out = std::env::var_os("EMPIRE_P1_OUT").map(PathBuf::from);
    if let Some(path) = &out {
        std::fs::create_dir_all(path)?;
    }
    let mut passed = true;
    for seed in (1..=5).filter(|&seed| selected.is_none_or(|selected| seed == selected)) {
        let config = match_config(&registry, &map, seed)?;
        let (row, commands) = play(Arc::clone(&registry), config.clone(), ticks)?;
        let summary = serde_json::to_string(&row)?;
        println!("{summary}");
        if let Some(path) = &out {
            std::fs::write(path.join(format!("seed-{seed}.json")), summary)?;
            std::fs::write(
                path.join(format!("seed-{seed}-tape.json")),
                serde_json::to_vec(&serde_json::json!({"config": config, "commands": commands}))?,
            )?;
        }
        if ticks != 25 * MINUTE {
            continue;
        }
        let ok = row.castle_at.iter().all(Option::is_some)
            && row.idle_at_minute_ten.into_iter().all(|idle| idle <= 6)
            && [
                row.estate,
                row.tithe,
                row.branch,
                row.slaughter,
                row.plunder,
                row.pack,
                row.unpack,
            ]
            .into_iter()
            .all(|count| count > 0)
            && row.rejected.is_empty()
            && row.decide_p99_us.into_iter().all(|elapsed| elapsed < 500);
        if !ok {
            eprintln!("seed {seed} did not meet the economy acceptance targets");
        }
        passed &= ok;
        if seed == selected.unwrap_or(1) {
            for _ in 0..2 {
                assert_eq!(
                    row.hash,
                    replay_hash(Arc::clone(&registry), config.clone(), &commands, ticks)?
                );
            }
        }
    }
    assert!(passed, "one or more seeds missed the targets above");
    Ok(())
}
