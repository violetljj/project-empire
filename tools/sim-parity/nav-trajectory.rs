use std::{error::Error, fs, sync::Arc};

use empire_contracts::generated::{EntityActionState, TickCommandBundle};
use empire_sim::{
    combat::CombatSystem,
    content::ContentRegistry,
    economy::EconomySystem,
    engine::{Engine, MatchConfig, write_movement_hash},
    math::StateHasher,
    nav::MovementSystem,
    rules::RulesSystem,
};
use serde::Deserialize;

type Row = (
    u32,
    i32,
    i32,
    i32,
    i32,
    EntityActionState,
    usize,
    Option<i32>,
    Option<i32>,
);

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct Fixture {
    scenario_id: String,
    mode: String,
    config: MatchConfig,
    command_log: Vec<TickCommandBundle>,
    rows: Vec<Vec<Row>>,
    #[serde(default)]
    motion_digests: Vec<Vec<(u32, u32)>>,
}

fn check(registry: &Arc<ContentRegistry>, fixture: Fixture) -> Result<bool, Box<dyn Error>> {
    let Fixture {
        config,
        scenario_id,
        mode,
        command_log,
        rows,
        motion_digests,
    } = fixture;
    let mut engine = Engine::new(Arc::clone(registry), config)?;
    match mode.as_str() {
        "movement" => {}
        "full" => {
            engine.add_system(EconomySystem::default());
            engine.add_system(RulesSystem);
            engine.add_system(CombatSystem::default());
        }
        _ => return Err("nav-trajectory expects a movement or full fixture".into()),
    }
    engine.add_system(MovementSystem::default());
    let mut commands = command_log.iter().peekable();
    for (tick, expected) in rows.iter().enumerate() {
        if tick > 0 {
            let input = if commands
                .peek()
                .is_some_and(|bundle| bundle.tick as usize == tick - 1)
            {
                commands
                    .next()
                    .expect("tick bundle was checked")
                    .commands
                    .as_slice()
            } else {
                &[]
            };
            engine.step(input);
            engine.world_mut().events.clear();
        }
        let world = engine.world();
        let actual: Vec<Row> = world
            .entities
            .iter()
            .filter(|entity| world.get_def_for_entity(entity).locomotion.is_some())
            .map(|entity| {
                (
                    entity.id,
                    entity.x,
                    entity.y,
                    entity.z,
                    entity.facing_milli_deg,
                    entity.action,
                    entity.waypoints.len(),
                    entity.waypoints.first().map(|point| point.x),
                    entity.waypoints.first().map(|point| point.y),
                )
            })
            .collect();
        if actual != *expected {
            let first = actual
                .iter()
                .zip(expected)
                .position(|(a, b)| a != b)
                .unwrap_or(actual.len().min(expected.len()));
            eprintln!(
                "{scenario_id} first mismatch tick={tick} row={first} ts={:?} rust={:?} ts_count={} rust_count={}",
                expected.get(first),
                actual.get(first),
                expected.len(),
                actual.len()
            );
            return Ok(false);
        }
        if let Some(expected) = motion_digests.get(tick) {
            let actual: Vec<_> = actual
                .iter()
                .map(|row| {
                    let id = row.0;
                    let entity = world
                        .entities
                        .get(id)
                        .expect("entity came from the mobile roster");
                    let mut hash = StateHasher::default();
                    write_movement_hash(&mut hash, entity);
                    (id, hash.digest())
                })
                .collect();
            if actual != *expected {
                let first = actual
                    .iter()
                    .zip(expected)
                    .position(|(a, b)| a != b)
                    .unwrap_or(actual.len().min(expected.len()));
                eprintln!(
                    "{scenario_id} first motion hash mismatch tick={tick} row={first} ts={:?} rust={:?}",
                    expected.get(first),
                    actual.get(first)
                );
                return Ok(false);
            }
        }
    }
    println!(
        "{scenario_id} {mode} matched {} tick boundaries",
        rows.len()
    );
    Ok(true)
}

fn main() -> Result<(), Box<dyn Error>> {
    let args: Vec<_> = std::env::args().skip(1).collect();
    let [registry, first, rest @ ..] = args.as_slice() else {
        return Err("usage: nav-trajectory <registry.json> <fixture.json>...".into());
    };
    let registry = Arc::new(ContentRegistry::from_json(&fs::read(registry)?)?);
    let mut passed = true;
    for file in std::iter::once(first).chain(rest.iter()) {
        let fixture = serde_json::from_slice(&fs::read(file)?)?;
        passed &= check(&registry, fixture)?;
    }
    if !passed {
        return Err("navigation trajectory mismatch".into());
    }
    Ok(())
}
