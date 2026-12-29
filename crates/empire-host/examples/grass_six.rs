//! Six autonomous empires, normal desktop opening. No camera, GPU, network or frame pacing.
//! EMPIRE_OBSERVE=1; grass_six <new-output-directory> [seed=1000] [minutes=30]
//! Feed the last live .empire-lab to desktop-review/field_trial.py match --checkpoint.
use std::{
    collections::BTreeSet, env, error::Error, fs, io::Write, path::Path, sync::Arc, time::Instant,
};

use empire_contracts::generated::{EntityActionState, EntityKind, SIM_TPS, SimEvent};
use empire_host::{
    EngineRunner,
    profile::desktop_observer,
    runner::{SimRunner, WorldView},
    skeleton_match::SkeletonMatch,
};
use empire_sim::{
    content::ContentRegistry,
    engine::{Engine, World},
};
use serde_json::{Value, json};

const REGISTRY: &[u8] = include_bytes!("../../empire-client/src/host/registry.generated.json");
const MINUTE: u32 = SIM_TPS * 60;

fn times(mut ns: Vec<u64>) -> Value {
    ns.sort_unstable();
    let n = ns.len();
    let percentile = |p: usize| ns[(n * p).div_ceil(100) - 1] as f64 / 1_000_000.;
    let total = ns.iter().sum::<u64>() as f64;
    json!({
        "samples": n, "meanMs": total / n as f64 / 1_000_000.,
        "p95Ms": percentile(95), "p99Ms": percentile(99), "maxMs": percentile(100),
        "overBudget": ns.iter().filter(|&&v| v > 1_000_000_000 / u64::from(SIM_TPS)).count(),
        "unpacedRatio": n as f64 / f64::from(SIM_TPS) * 1_000_000_000. / total,
    })
}

// Suggest an observer's camera centre for the separate, live frame trial. Never feeds AI.
fn focus(world: &World) -> Value {
    let actors: Vec<_> = world
        .entities
        .iter()
        .filter(|e| {
            e.owner_id >= 0
                && e.action != EntityActionState::Dead
                && e.garrisoned_in_id.is_none()
                && world.get_def_for_entity(e).kind == EntityKind::Unit
        })
        .collect();
    actors
        .iter()
        .map(|unit| {
            let nearby = actors.iter().filter(|other| {
                (unit.x - other.x).abs() <= 18_000 && (unit.y - other.y).abs() <= 10_000
            });
            let owned = nearby
                .clone()
                .filter(|e| e.owner_id == unit.owner_id)
                .count();
            let fighting = nearby
                .clone()
                .filter(|e| e.action == EntityActionState::Attacking)
                .count();
            let total = nearby.count();
            (
                owned + 3 * fighting,
                json!({
                    "seat": unit.owner_id, "focus": [unit.x / 1000, unit.y / 1000],
                    "unitsInBox": total, "owned": owned, "attacking": fighting,
                }),
            )
        })
        .max_by_key(|(score, _)| *score)
        .map_or(Value::Null, |(_, v)| v)
}

fn checkpoint(runner: &EngineRunner, path: &Path) -> Result<(), Box<dyn Error>> {
    let engine = runner.engine();
    let image = engine.capture_save()?;
    let bytes = rmp_serde::to_vec_named(&image)?;
    let copy = Engine::from_save(
        Arc::new(ContentRegistry::from_json(REGISTRY)?),
        rmp_serde::from_slice(&bytes)?,
    )?;
    if copy.state_hash() != engine.state_hash() || copy.world().tick != engine.world().tick {
        return Err("snapshot did not restore the live engine".into());
    }
    fs::File::create_new(path)?.write_all(&bytes)?;
    Ok(())
}

fn main() -> Result<(), Box<dyn Error>> {
    let mut args = env::args().skip(1);
    let directory = args.next().ok_or("missing output directory")?;
    let dir = Path::new(&directory);
    let settings = SkeletonMatch {
        skeleton: "grass_sea".into(),
        seats: 6,
        seed: args.next().as_deref().unwrap_or("1000").parse()?,
        ..SkeletonMatch::default()
    };
    let minutes: u32 = args.next().as_deref().unwrap_or("30").parse()?;
    if args.next().is_some() || !(1..=180).contains(&minutes) {
        return Err("usage: grass_six <output-directory> [seed] [minutes:1..180]".into());
    }
    let mut runner = desktop_observer(REGISTRY, &settings)?;
    let w = runner.engine().world();
    let roster = &w.config.players;
    if roster.len() != 6
        || roster.iter().map(|s| s.team).collect::<BTreeSet<_>>().len() != 6
        || w.config.diplomacy_locked.unwrap_or(false)
    {
        return Err("expected six independent AI empires with free diplomacy".into());
    }
    fs::create_dir_all(dir)?;
    let mut log = fs::File::create_new(dir.join("timing.jsonl"))?;
    let mut emit = |row: Value| -> std::io::Result<()> {
        writeln!(log, "{row}")?;
        println!("{row}");
        Ok(())
    };
    emit(json!({
        "seed": w.config.seed, "map": w.map.id, "width": w.map.width, "roster": roster,
        "initialHash": format!("{:08x}", runner.engine().state_hash()),
        "ruleset": w.config.ruleset, "diplomacyLocked": w.config.diplomacy_locked.unwrap_or(false),
        "ticksPerSecond": SIM_TPS, "revealMode": w.config.reveal_mode,
    }))?;
    let mut events = Vec::new();
    let mut view = WorldView {
        observing: true,
        ..WorldView::default()
    };
    for minute in 1..=minutes {
        let mut sim = Vec::new();
        let mut host = Vec::new();
        let mut diplomatic_events = Vec::new();
        let mut population = [i32::MAX, 0];
        let start = runner.engine().world().tick;
        let clock = Instant::now();
        while !runner.match_ended() && runner.engine().world().tick < minute * MINUTE {
            let before = Instant::now();
            let projected = runner.tick_with_sim_boundary(&[], Instant::now);
            diplomatic_events.extend(
                runner
                    .engine()
                    .world()
                    .events
                    .iter()
                    .filter(|event| {
                        matches!(
                            event,
                            SimEvent::DiplomacyChanged { .. }
                                | SimEvent::TermsResolved { .. }
                                | SimEvent::VassalRebelled { .. }
                                | SimEvent::PlayerDefeated { .. }
                        )
                    })
                    .cloned(),
            );
            runner.write_view(&mut view);
            runner.take_events(&mut events);
            events.clear();
            drop(runner.take_replay_commands(Vec::new()));
            host.push(before.elapsed().as_nanos() as u64);
            sim.push(projected.duration_since(before).as_nanos() as u64);
            let pop = runner
                .engine()
                .world()
                .players
                .values()
                .map(|p| p.population)
                .sum();
            population = [population[0].min(pop), population[1].max(pop)];
        }
        let elapsed = clock.elapsed().as_secs_f64();
        let world = runner.engine().world();
        let seats: Vec<_> = world.players.values().map(|p| json!({
            "seat": p.player_id, "population": p.population, "age": p.age, "defeated": p.defeated,
        })).collect();
        let mut image = None;
        if !runner.match_ended() && (matches!(minute, 12 | 20 | 25) || minute == minutes) {
            let name = format!("grass-{minute}.empire-lab");
            checkpoint(&runner, &dir.join(&name))?;
            image = Some(name);
        }
        emit(json!({
            "ticks": [start, world.tick], "hash": format!("{:08x}", runner.engine().state_hash()),
            "elapsedSec": elapsed, "unpacedRatio": f64::from(world.tick-start)/f64::from(SIM_TPS)/elapsed,
            "sim": times(sim), "hostIncludingView": times(host), "population": population,
            "players": seats, "gameOver": world.game_over, "ended": runner.match_ended(),
            "diplomaticEvents": diplomatic_events,
            "image": image, "camera": image.as_ref().map(|_| focus(world)),
        }))?;
        if runner.match_ended() {
            break;
        }
    }
    Ok(())
}
