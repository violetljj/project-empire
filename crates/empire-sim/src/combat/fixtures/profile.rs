use std::{env, fs, path::Path, sync::Arc, time::Instant};

use empire_contracts::generated::{EntityActionState, SimCommand};
use empire_sim::{
    combat::{CombatSystem, step_relics},
    content::ContentRegistry,
    economy::EconomySystem,
    engine::{Engine, MatchConfig, Phase, TickSystem, World},
    math::StateHasher,
    nav::MovementSystem,
    rules::RulesSystem,
};
use serde::Deserialize;
use serde_json::{Value, json};

#[derive(Deserialize)]
struct Trace {
    config: MatchConfig,
    commands: Vec<Vec<SimCommand>>,
    hashes: Vec<u32>,
    preview: Vec<Vec<Value>>,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct Matchups {
    registry: Value,
    fixtures: Vec<Matchup>,
    tick_limit: u32,
}

#[derive(Deserialize)]
struct Matchup {
    config: MatchConfig,
    orders: Vec<SimCommand>,
    units: [String; 2],
    outcome: Value,
}

fn add_full_systems(engine: &mut Engine) {
    engine.add_system(EconomySystem::default());
    engine.add_system(CombatSystem::default());
    engine.add_system(MovementSystem::default());
    engine.add_system(RulesSystem);
}

fn health(world: &World) -> ([i32; 2], [usize; 2]) {
    let (mut hp, mut remaining) = ([0, 0], [0, 0]);
    for entity in world.entities.history() {
        let side = entity.owner_id as usize;
        hp[side] += entity.hp;
        remaining[side] += usize::from(entity.hp > 0);
    }
    (hp, remaining)
}

fn matchups(path: &Path) -> Result<(), Box<dyn std::error::Error>> {
    let matrix: Matchups = serde_json::from_slice(&fs::read(path.join("combat-matchups.json"))?)?;
    let registry = Arc::new(ContentRegistry::from_json(&serde_json::to_vec(
        &matrix.registry,
    )?)?);
    let mut matched_rounds = 0;
    let mut matched_winners = 0;
    let mut first = None;
    let rounds = matrix.fixtures.len();
    for fixture in matrix.fixtures {
        let mut engine = Engine::new(registry.clone(), fixture.config)?;
        add_full_systems(&mut engine);
        let (maximum, _) = health(engine.world());
        let mut orders = fixture.orders.as_slice();
        let (mut hp, mut remaining) = health(engine.world());
        while engine.world().tick < matrix.tick_limit {
            engine.step(orders);
            orders = &[];
            (hp, remaining) = health(engine.world());
            if hp.contains(&0) && engine.world().projectiles.is_empty() {
                break;
            }
        }
        let west = i64::from(hp[0]) * i64::from(maximum[1]);
        let east = i64::from(hp[1]) * i64::from(maximum[0]);
        let winner = match west.cmp(&east) {
            std::cmp::Ordering::Greater => Some(&fixture.units[0]),
            std::cmp::Ordering::Less => Some(&fixture.units[1]),
            std::cmp::Ordering::Equal => None,
        };
        let observed = json!({
            "ticks": engine.world().tick, "hp": hp, "remaining": remaining, "winner": winner,
        });
        matched_winners += usize::from(observed["winner"] == fixture.outcome["winner"]);
        if observed == fixture.outcome {
            matched_rounds += 1;
        } else if first.is_none() {
            first = Some(json!({"units": fixture.units, "rust": observed, "ts": fixture.outcome}));
        }
    }
    println!(
        "{}",
        json!({"mode": "matchups", "rounds": rounds, "matchedRounds": matched_rounds,
            "matchedWinners": matched_winners, "firstMismatch": first})
    );
    if first.is_some() {
        return Err("combat matchup outcomes differ".into());
    }
    Ok(())
}

struct RelicPhase;

impl TickSystem for RelicPhase {
    fn run(&mut self, phase: Phase, world: &mut World) {
        if phase == Phase::Relics {
            step_relics(world);
        }
    }
}

fn text_action(action: EntityActionState) -> String {
    serde_json::to_string(&action)
        .expect("action is a scalar")
        .trim_matches('"')
        .to_owned()
}

fn digest(world: &World) -> u32 {
    let mut h = StateHasher::default();
    for e in world.entities.history() {
        for value in [
            e.id as i32,
            e.owner_id,
            e.x,
            e.y,
            e.z,
            e.hp,
            e.max_hp,
            e.facing_milli_deg,
            e.attack_cooldown_ticks,
            e.target_entity_id.unwrap_or(0) as i32,
            e.kill_count,
            e.veteran_rank,
            e.charge_dist_milli,
            i32::from(e.charge_ready),
            i32::from(e.bracing),
            i32::from(e.resource_felled),
            e.gather_target_id.unwrap_or(0) as i32,
            e.carrying_relic_id.unwrap_or(0) as i32,
            e.relic_count,
            e.garrisoned_in_id.unwrap_or(0) as i32,
            i32::from(e.wildlife_enraged),
        ] {
            h.write_int(value);
        }
        h.write_string(&text_action(e.action));
        h.write_string(e.siege_deployment.as_deref().unwrap_or(""));
        h.write_int(e.waypoints.len() as i32);
        for p in &e.waypoints {
            h.write_int(p.x);
            h.write_int(p.y);
        }
    }
    for p in &world.projectiles {
        for value in [
            p.id as i32,
            p.source_entity_id as i32,
            p.target_entity_id.unwrap_or(0) as i32,
            p.x,
            p.y,
            p.z,
            p.target_x,
            p.target_y,
            p.target_z,
            p.elapsed_ticks,
            p.total_ticks,
            p.charge_bonus,
        ] {
            h.write_int(value);
        }
        h.write_string(&p.kind);
    }
    for p in world.players.values() {
        for value in [
            p.resources.food,
            p.resources.wood,
            p.resources.gold,
            p.resources.stone,
            p.prestige,
            p.war_weariness,
            p.population,
        ] {
            h.write_int(value);
        }
    }
    h.digest()
}

fn first_row_difference(world: &World, expected: &[Value]) -> Option<Value> {
    world
        .entities
        .history()
        .zip(expected)
        .find_map(|(row, expected)| {
            let observed = json!([
                row.id,
                row.owner_id,
                row.hp,
                row.action,
                row.x,
                row.y,
                row.facing_milli_deg,
                row.target_entity_id,
                row.attack_cooldown_ticks,
                row.waypoints.iter().map(|p| [p.x, p.y]).collect::<Vec<_>>()
            ]);
            (observed != *expected).then(|| json!({"rust": observed, "ts": expected}))
        })
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mode = env::args().nth(1).unwrap_or_else(|| "duel".into());
    let path = env::args()
        .nth(2)
        .unwrap_or_else(|| "tools/sim-parity/out".into());
    let path = Path::new(&path);
    if mode == "matchups" {
        return matchups(path);
    }
    let registry = Arc::new(ContentRegistry::from_json(&fs::read(
        path.join("registry.json"),
    )?)?);
    let trace: Trace =
        serde_json::from_slice(&fs::read(path.join(format!("combat-{mode}.json")))?)?;
    let mut engine = Engine::new(registry, trace.config)?;
    let mut combat = CombatSystem::default();
    let with_commands = matches!(mode.as_str(), "siege" | "monks" | "orders");
    if matches!(mode.as_str(), "siege" | "orders") {
        add_full_systems(&mut engine);
    } else if mode == "monks" {
        engine.add_system(RelicPhase);
    }
    let mut samples = Vec::new();
    let start_population = engine.world().entities.len();
    let mut mismatch = None;
    let initial = digest(engine.world());
    if initial != trace.hashes[0] {
        mismatch = Some(json!({"tick": 0, "rust": initial, "ts": trace.hashes[0]}));
    }
    let mut final_hash = initial;
    for (index, commands) in trace.commands.iter().enumerate() {
        let started = Instant::now();
        if with_commands {
            engine.step(commands);
        } else if mode == "wildlife" {
            combat.run(Phase::Wildlife, engine.world_mut());
        } else {
            combat.step(engine.world_mut());
        }
        samples.push(started.elapsed().as_secs_f64() * 1000.0);
        if !with_commands {
            engine.world_mut().tick += 1;
        }
        engine.world_mut().events.clear();
        final_hash = digest(engine.world());
        let expected = trace.hashes[index + 1];
        if mismatch.is_none() && final_hash != expected {
            mismatch = Some(json!({"tick": index+1, "rust": final_hash, "ts": expected,
                "firstEntity": trace.preview.get(index).and_then(|records| first_row_difference(engine.world(), records))}));
        }
    }
    let mean = samples.iter().sum::<f64>() / samples.len() as f64;
    let over_budget = samples.iter().filter(|&&t| t > 12.5).count();
    samples.sort_by(f64::total_cmp);
    println!(
        "{}",
        json!({"mode": mode, "hash": final_hash, "startPopulation": start_population,
        "endPopulation": engine.world().entities.len(), "ticks": samples.len(), "tps": 1000.0 / mean,
        "mean": mean, "p99": samples[(99 * samples.len()).div_ceil(100) - 1], "max": samples.last(),
        "overBudget": over_budget, "firstMismatch": mismatch})
    );
    if mismatch.is_some() {
        return Err("combat trace diverged".into());
    }
    Ok(())
}
