use std::{
    collections::BTreeMap,
    error::Error,
    fs,
    io::{self, Read, Write},
    num::NonZeroUsize,
    sync::{
        Arc,
        atomic::{AtomicU64, Ordering},
    },
    time::Instant,
};

use empire_contracts::generated::{
    EntityActionState, EntityKind, ResourceBundle, SimCommand, SimEvent, TickCommandBundle, Vec2i,
};
use empire_sim::{
    combat::CombatSystem,
    content::ContentRegistry,
    economy::EconomySystem,
    engine::{
        Engine, MatchConfig, Phase, TickSystem, World, entity_state_hash, write_movement_hash,
    },
    math::{StateHasher, milli_to_tile},
    nav::{LAND, MovementSystem, TravelProfile, clear_sweep},
    rules::RulesSystem,
};
use serde::Deserialize;

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct Trace {
    config: MatchConfig,
    hashes: Vec<u32>,
    command_log: Vec<TickCommandBundle>,
    sample_start: Option<u32>,
    #[serde(default)]
    diagnostics: BTreeMap<usize, Vec<EntityTraceRow>>,
    #[serde(default)]
    authoritative_entities: BTreeMap<usize, Vec<(u32, u32)>>,
    #[serde(default)]
    player_resources: BTreeMap<usize, Vec<(i32, ResourceBundle)>>,
    #[serde(default)]
    probe_ids: Vec<u32>,
    #[serde(default)]
    audit_endgame: bool,
    game_over: Option<SimEvent>,
}

type EntityTraceRow = (
    u32,
    String,
    i32,
    i32,
    i32,
    EntityActionState,
    Option<u32>,
    Option<u32>,
    i32,
    Vec<(i32, i32)>,
    u32,
);

fn compare_entities(
    world: &World,
    boundary: usize,
    expected: &[EntityTraceRow],
    previous: Option<&[EntityTraceRow]>,
) {
    let rows: Vec<EntityTraceRow> = world
        .entities
        .iter()
        .filter(|e| e.action != EntityActionState::Dead)
        .map(|e| {
            let mut hash = StateHasher::default();
            write_movement_hash(&mut hash, e);
            (
                e.id,
                e.def_id.clone(),
                e.x,
                e.y,
                e.hp,
                e.action,
                e.target_entity_id,
                e.gather_target_id,
                e.construction_work_done,
                e.waypoints.iter().map(|pt| (pt.x, pt.y)).collect(),
                hash.digest(),
            )
        })
        .collect();
    let first = expected.iter().zip(&rows).position(|(ts, rust)| ts != rust);
    if let Some(i) =
        first.or_else(|| (expected.len() != rows.len()).then_some(expected.len().min(rows.len())))
    {
        eprintln!(
            "boundary {boundary} first entity difference @ {i}\nTS   {:?}\nRust {:?}",
            expected.get(i),
            rows.get(i)
        );
        if let (Some(ts), Some(rust)) = (expected.get(i), rows.get(i))
            && ts.0 == rust.0
            && (ts.2, ts.3) != (rust.2, rust.3)
        {
            let (x, y) = (milli_to_tile(ts.2), milli_to_tile(ts.3));
            let land: Vec<_> = (y - 1..=y + 1)
                .flat_map(|ty| {
                    (x - 1..=x + 1)
                        .map(move |tx| (tx, ty, world.nav.is_walkable(tx, ty, LAND, None, None)))
                })
                .collect();
            eprintln!("Rust land passability near entity {}: {land:?}", ts.0);
            if let Some(prior) = previous.and_then(|rows| rows.iter().find(|e| e.0 == ts.0)) {
                inspect_wildlife_sweep(world, prior, ts, rust);
            }
        }
    } else {
        println!(
            "boundary {boundary} matched {} entity diagnostic rows",
            rows.len()
        );
    }
}

fn inspect_wildlife_sweep(
    world: &World,
    from: &EntityTraceRow,
    ts: &EntityTraceRow,
    rust: &EntityTraceRow,
) {
    let Some(entity) = world.entities.get(ts.0) else {
        return;
    };
    let definition = world.get_def_for_entity(entity);
    if definition.wildlife_behavior.is_none() {
        return;
    }
    let from = Vec2i {
        x: from.2,
        y: from.3,
    };
    let targets = [
        Vec2i { x: ts.2, y: ts.3 },
        Vec2i {
            x: rust.2,
            y: rust.3,
        },
    ];
    let mut excluded = std::collections::BTreeSet::new();
    for e in world.entities.iter() {
        let def = world.get_def_for_entity(e);
        if def.kind == EntityKind::Building
            && !def.footprint.blocks_movement
            && let (Some(x), Some(y)) = (e.tile_x, e.tile_y)
        {
            let w = e.footprint_tiles_x.or(def.footprint.tiles_x).unwrap_or(1);
            let h = e.footprint_tiles_y.or(def.footprint.tiles_y).unwrap_or(1);
            excluded.extend(
                (y..y + h).flat_map(|ty| (x..x + w).map(move |tx| world.nav.index(tx, ty))),
            );
        }
    }
    let profile = TravelProfile {
        mask: LAND,
        team: world.players.get(&entity.owner_id).map(|p| p.team),
        radius: definition.footprint.radius_milli.unwrap_or(300).max(380),
        excluded_tiles: Some(&excluded),
    };
    let samples = targets.map(|to| {
        (
            clear_sweep(&world.nav, &from, &to, profile),
            clear_sweep(
                &world.nav,
                &from,
                &to,
                TravelProfile {
                    excluded_tiles: None,
                    ..profile
                },
            ),
        )
    });
    eprintln!(
        "Wildlife sweep from {from:?} to TS and Rust endpoints, with and without protected footprints: {samples:?}"
    );
}

struct TimedEconomy {
    system: EconomySystem,
    elapsed_ns: Arc<AtomicU64>,
}

impl TickSystem for TimedEconomy {
    fn run(&mut self, phase: Phase, world: &mut World) {
        match phase {
            Phase::BuildingAuras
            | Phase::Influence
            | Phase::Economy
            | Phase::TradeAndGates
            | Phase::Production
            | Phase::AutoShelter
            | Phase::Seasons => {
                let start = Instant::now();
                self.system.run(phase, world);
                self.elapsed_ns
                    .fetch_add(start.elapsed().as_nanos() as u64, Ordering::Relaxed);
            }
            _ => self.system.run(phase, world),
        }
    }

    fn command(&mut self, command: &SimCommand, world: &mut World) -> bool {
        self.system.command(command, world)
    }
}

struct MovementProbe {
    tick: u32,
    stage: &'static str,
    ids: Vec<u32>,
}

impl TickSystem for MovementProbe {
    fn run(&mut self, phase: Phase, world: &mut World) {
        if phase != Phase::Movement || world.tick != self.tick {
            return;
        }
        for &id in &self.ids {
            if let Some(entity) = world.entities.get(id) {
                eprintln!(
                    "{} id={id} x={} y={} action={:?} frozen={} waypoints={:?} previous_velocity={:?}",
                    self.stage,
                    entity.x,
                    entity.y,
                    entity.action,
                    entity.frozen_locked,
                    entity.waypoints,
                    entity.previous_velocity,
                );
            }
        }
    }
}

fn print_timing(label: &str, samples: &mut [u64]) {
    if samples.is_empty() {
        return;
    }
    samples.sort_unstable();
    let count = samples.len();
    let mean = samples.iter().sum::<u64>() as f64 / count as f64;
    let p99 = samples[(count * 99).div_ceil(100) - 1] as f64 / 1e6;
    let max = samples[count - 1] as f64 / 1e6;
    let over_budget = count - samples.partition_point(|&ns| ns <= 12_500_000);
    println!(
        "{label} ticks={count} mean_ms={:.4} p99_ms={p99:.4} max_ms={max:.4} work_tps={:.1} over_12.5_ms={over_budget}",
        mean / 1e6,
        1e9 / mean,
    );
}

const CHECKPOINT_INTERVAL: usize = 100;

fn commands_at<'a>(remaining: &mut &'a [TickCommandBundle], tick: u32) -> &'a [SimCommand] {
    if let Some((batch, rest)) = remaining.split_first()
        && batch.tick == tick
    {
        *remaining = rest;
        return &batch.commands;
    }
    &[]
}

fn diagnose_checkpoint(
    registry: &Arc<ContentRegistry>,
    config: MatchConfig,
    command_log: &[TickCommandBundle],
    hashes: &[u32],
    previous: usize,
    failed: usize,
) -> Result<(usize, u32, u32), Box<dyn Error>> {
    let mut engine = Engine::new(Arc::clone(registry), config)?;
    engine.add_system(EconomySystem::default());
    engine.add_system(RulesSystem);
    engine.add_system(MovementSystem::default());
    engine.add_system(CombatSystem::default());
    let mut orders = command_log;
    // Seek using the original orders so diagnosis retains navigation and system state.
    for (boundary, &expected) in hashes.iter().take(failed + 1).enumerate() {
        if boundary != 0 {
            engine.step(commands_at(&mut orders, (boundary - 1) as u32));
            engine.world_mut().events.clear();
        }
        if boundary == previous && engine.state_hash() != expected {
            return Err(
                format!("diagnostic replay did not reproduce checkpoint {previous}").into(),
            );
        }
        if boundary > previous {
            let actual = engine.state_hash();
            if actual != expected {
                return Ok((boundary, expected, actual));
            }
        }
    }
    Err(format!("diagnostic replay did not reproduce the mismatch at checkpoint {failed}").into())
}

fn run(
    registry: &Arc<ContentRegistry>,
    path: &str,
    fail_fast: bool,
    progress_every: Option<NonZeroUsize>,
    checkpoints: bool,
) -> Result<bool, Box<dyn Error>> {
    let replay_started = Instant::now();
    let data = if path == "-" {
        let mut buffer = Vec::new();
        io::stdin().lock().read_to_end(&mut buffer)?;
        buffer
    } else {
        fs::read(path)?
    };
    let Trace {
        config,
        hashes,
        command_log,
        sample_start,
        diagnostics,
        authoritative_entities,
        player_resources,
        probe_ids,
        audit_endgame,
        game_over,
    } = serde_json::from_slice(&data)?;
    drop(data);
    let sample_start = sample_start.unwrap_or(0);
    if hashes.len() < sample_start as usize + 2 {
        return Err("the trace needs an initial hash and a nonempty sample window".into());
    }
    let total_ticks = hashes.len() - 1;
    let mut engine = Engine::new(Arc::clone(registry), config.clone())?;
    let elapsed_ns = Arc::new(AtomicU64::new(0));
    engine.add_system(TimedEconomy {
        system: EconomySystem::default(),
        elapsed_ns: Arc::clone(&elapsed_ns),
    });
    engine.add_system(RulesSystem);
    let probe_tick = (hashes.len() - 2) as u32;
    if !probe_ids.is_empty() {
        engine.add_system(MovementProbe {
            tick: probe_tick,
            stage: "beforeMove",
            ids: probe_ids.clone(),
        });
    }
    engine.add_system(MovementSystem::default());
    if !probe_ids.is_empty() {
        engine.add_system(MovementProbe {
            tick: probe_tick,
            stage: "afterMove",
            ids: probe_ids,
        });
    }
    engine.add_system(CombatSystem::default());

    let mut orders = command_log.as_slice();
    let mut first_mismatch = None;
    let mut previous_checkpoint = 0;
    let mut checked_boundaries = 0;
    let mut samples = Vec::with_capacity(hashes.len() - 1 - sample_start as usize);
    let mut ticks = Vec::with_capacity(samples.capacity());
    let mut large_ticks = Vec::new();
    let mut population = (usize::MAX, 0);
    for (boundary, &expected) in hashes.iter().enumerate() {
        if boundary != 0 {
            let at = (boundary - 1) as u32;
            let sampled_population = (at >= sample_start).then(|| {
                let world = engine.world();
                let units = world
                    .entities
                    .iter()
                    .filter(|entity| world.get_def_for_entity(entity).kind == EntityKind::Unit)
                    .count();
                population = (population.0.min(units), population.1.max(units));
                units
            });
            let commands = commands_at(&mut orders, at);
            let started = sampled_population.map(|_| Instant::now());
            engine.step(commands);
            if let (Some(started), Some(units)) = (started, sampled_population) {
                let elapsed = started.elapsed().as_nanos() as u64;
                ticks.push(elapsed);
                if units > 1000 {
                    large_ticks.push(elapsed);
                }
            }
            let elapsed = elapsed_ns.swap(0, Ordering::Relaxed);
            if at >= sample_start {
                samples.push(elapsed);
            }
            engine.world_mut().events.clear();
        }
        if let Some(expected_entities) = diagnostics.get(&boundary) {
            compare_entities(
                engine.world(),
                boundary,
                expected_entities,
                boundary
                    .checked_sub(1)
                    .and_then(|previous| diagnostics.get(&previous))
                    .map(Vec::as_slice),
            );
        }
        if let Some(expected) = authoritative_entities.get(&boundary) {
            let world = engine.world();
            let rust: Vec<_> = world
                .entities
                .iter()
                .filter(|e| e.action != EntityActionState::Dead)
                .map(|e| (e.id, entity_state_hash(e, world)))
                .collect();
            if let Some(i) = rust.iter().zip(expected).position(|(a, b)| a != b) {
                eprintln!(
                    "boundary {boundary} authoritative entity hash differed: TS {:?}, Rust {:?}",
                    expected[i], rust[i]
                );
            }
        }
        if let Some(expected) = player_resources.get(&boundary) {
            let rust: Vec<_> = engine
                .world()
                .players
                .values()
                .map(|p| (p.player_id, p.resources.clone()))
                .collect();
            if &rust != expected {
                eprintln!(
                    "boundary {boundary} resource balance differed: TS {expected:?}, Rust {rust:?}"
                );
            }
        }
        if first_mismatch.is_none()
            && (!checkpoints
                || boundary.is_multiple_of(CHECKPOINT_INTERVAL)
                || boundary == total_ticks)
        {
            checked_boundaries += 1;
            let actual = engine.state_hash();
            if actual != expected {
                let mismatch = if checkpoints && boundary != 0 {
                    eprintln!(
                        "{path} checkpoint {boundary} differed; diagnosing after checkpoint {previous_checkpoint}"
                    );
                    diagnose_checkpoint(
                        registry,
                        config.clone(),
                        &command_log,
                        &hashes,
                        previous_checkpoint,
                        boundary,
                    )?
                } else {
                    (boundary, expected, actual)
                };
                if fail_fast {
                    let (boundary, expected, actual) = mismatch;
                    eprintln!(
                        "{path} first mismatch at boundary {boundary}, TS={expected}, Rust={actual}"
                    );
                    return Ok(false);
                }
                first_mismatch = Some(mismatch);
            } else {
                previous_checkpoint = boundary;
            }
        }
        if let Some(interval) = progress_every
            && boundary != 0
            && (boundary.is_multiple_of(interval.get()) || boundary == total_ticks)
        {
            let mut output = io::stdout().lock();
            writeln!(
                output,
                "FIXED_RULES_PROGRESS {boundary} {total_ticks} {}",
                replay_started.elapsed().as_millis()
            )?;
            output.flush()?;
        }
    }

    let count = samples.len();
    println!("FIXED_RULES_HASH_CHECKS {checked_boundaries}");
    println!(
        "{path} window=[{sample_start},{}) ticks={count} units={}..{} first_mismatch={first_mismatch:?} target_tps=80",
        sample_start as usize + count,
        population.0,
        population.1,
    );
    print_timing("  Economy phases", &mut samples);
    print_timing("  Engine::step with recorded orders", &mut ticks);
    print_timing("  Engine::step over 1000 units", &mut large_ticks);
    let result_matches = !audit_endgame || engine.world().game_over == game_over;
    if audit_endgame {
        let actual = &engine.world().game_over;
        println!(
            "{path} official result matches={result_matches}: TS {game_over:?}, Rust {actual:?}"
        );
    }
    Ok(first_mismatch.is_none() && result_matches)
}

fn main() -> Result<(), Box<dyn Error>> {
    let mut args = std::env::args().skip(1).peekable();
    let mut fail_fast = false;
    let mut checkpoints = false;
    let mut single_threaded = false;
    while let Some(flag) = args.next_if(|arg| arg.starts_with("--")) {
        match flag.as_str() {
            "--fail-fast" => fail_fast = true,
            "--checkpoints" => checkpoints = true,
            "--single-threaded" => single_threaded = true,
            _ => return Err(format!("unknown replay option {flag}").into()),
        }
    }
    let registry_path = args
        .next()
        .ok_or("usage: economy-profile [--fail-fast] [--checkpoints] [--single-threaded] <registry.json> <trace.json>...")?;
    let registry = Arc::new(ContentRegistry::from_json(&fs::read(registry_path)?)?);
    let progress_every = std::env::var("EMPIRE_FIXED_RULES_PROGRESS_EVERY")
        .ok()
        .map(|value| value.parse::<NonZeroUsize>())
        .transpose()?;
    let mut count = 0;
    let mut passed = true;
    for path in args {
        count += 1;
        let replay = || run(&registry, &path, fail_fast, progress_every, checkpoints);
        passed &= if single_threaded {
            empire_sim::batch::single_threaded(replay)?
        } else {
            replay()?
        };
    }
    if count == 0 {
        return Err("provide at least one economy trace".into());
    }
    if !passed {
        return Err("TypeScript and Rust disagree at the indicated boundary".into());
    }
    Ok(())
}
