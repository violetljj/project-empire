use std::{collections::BTreeMap, error::Error, path::PathBuf};

use empire_contracts::generated::{AgeProgressSource, SIM_TPS, SimEvent};
use serde_json::{Value, json};

use crate::{
    blackwood,
    hud::HudState,
    runner::{SimRunner, WorldView},
};

use super::*;

fn payload(runner: &EngineRunner) -> empire_contracts::generated::DesktopHudMechanics {
    let mut frame = WorldView {
        tick: runner.engine().world().tick,
        ..WorldView::default()
    };
    runner.write_view(&mut frame);
    HudState::for_frame(&frame, &[], None)
        .expect("local HUD")
        .payload()
        .mechanics
        .clone()
        .expect("local mechanics")
}

fn assert_sources(
    mechanics: &empire_contracts::generated::DesktopHudMechanics,
    expected: &[AgeProgressSource],
) {
    let progress = mechanics.age_progress.as_ref().expect("displayed progress");
    assert_eq!(
        progress
            .sources
            .iter()
            .map(|source| source.kind)
            .collect::<Vec<_>>(),
        expected
    );
    assert_eq!(
        progress.current,
        progress
            .sources
            .iter()
            .map(|source| source.points)
            .sum::<i32>()
    );
}

#[test]
fn hud_keeps_zero_sources_and_hides_progress_after_confirmation() -> Result<(), Box<dyn Error>> {
    let (registry, config) = blackwood::opening(blackwood::TEST_REGISTRY)?;
    let steppe = showcase(registry, config.clone(), 1)?;
    let mechanics = payload(&steppe);
    assert_sources(
        &mechanics,
        &[AgeProgressSource::Plunder, AgeProgressSource::Food],
    );
    assert_eq!(
        mechanics
            .age_progress
            .expect("Steppe advances with points")
            .sources[0]
            .points,
        0
    );

    let mut config = prepare(config);
    config.starting_age = Some(AgeId::Feudal);
    for y in -3..=-2 {
        for x in -9..=-4 {
            AEGIS.place(&mut config.map, "villager", 0, x, y);
        }
    }
    let registry = Arc::new(ContentRegistry::from_json(blackwood::TEST_REGISTRY)?);
    let mut runner = EngineRunner::new(Engine::new_live(Arc::clone(&registry), config.clone())?, 0);
    for _ in 0..120 {
        runner.tick(&[]);
    }
    let mechanics = payload(&runner);
    assert_sources(&mechanics, &[AgeProgressSource::Prosperity]);
    let progress = mechanics.age_progress.expect("Aegis advances with points");
    assert!(
        progress.current >= progress.threshold,
        "prosperity is {}",
        progress.current
    );
    assert_eq!(
        mechanics
            .pending_age_branch
            .expect("ready branch choice")
            .target_age,
        progress.target_age
    );
    runner.tick(&[SimCommand::SelectAgeBranch {
        player_id: 0,
        queued: None,
        target_age: AdvancingAge::Castle,
        branch_id: "knightly_order".into(),
    }]);
    let mechanics = payload(&runner);
    assert!(mechanics.age_progress.is_none());
    assert!(mechanics.pending_age_branch.is_none());

    config.ruleset = Some(RulesetId::Legacy);
    config.map.placements.clear();
    let mut frame = WorldView::default();
    EngineRunner::new(Engine::new_live(registry, config)?, 0).write_view(&mut frame);
    assert!(
        HudState::for_frame(&frame, &[], None)
            .expect("legacy HUD")
            .payload()
            .mechanics
            .is_none()
    );
    Ok(())
}

fn snapshot(world: &World, owner: i32, hash: u32) -> Value {
    let seat = &world.players[&owner];
    let residents = world.residents.as_ref().expect("scenario uses residents");
    let entities: Vec<_> = world
        .entities
        .iter()
        .filter(|entity| entity.owner_id == owner && entity.hp > 0)
        .map(|entity| {
            let def = world.get_def_for_entity(entity);
            let city = residents.entity_view(entity.id);
            json!({
                "entityId": entity.id, "defId": entity.def_id, "displayName": def.display_name,
                "kind": def.kind, "visualAssetKey": def.visual_asset_key,
                "xMilli": entity.x, "yMilli": entity.y, "zMilli": entity.z,
                "facingMilliDeg": entity.facing_milli_deg, "hp": entity.hp, "maxHp": entity.max_hp,
                "tilesX": entity.footprint_tiles_x.or(def.footprint.tiles_x),
                "tilesY": entity.footprint_tiles_y.or(def.footprint.tiles_y),
                "complete": entity.is_complete, "action": entity.action, "workers": city.workers,
                "houseTier": city.house_tier, "residentState": city.resident_state,
            })
        })
        .collect();
    json!({
        "mapId": world.map.id, "tick": world.tick, "stateHash": format!("{hash:08x}"),
        "playerId": owner, "civId": seat.civ_id, "age": seat.age, "resources": seat.resources,
        "population": seat.population, "chosenAgeBranches": seat.chosen_age_branches,
        "mechanics": empire_sim::mechanics::hud(world, owner), "entities": entities,
    })
}

fn execute(engine: &mut Engine, commands: &[TickCommandBundle], ticks: u32) {
    let mut tape = commands.iter().peekable();
    for tick in 0..ticks {
        let orders = if tape.peek().is_some_and(|bundle| bundle.tick == tick) {
            &tape.next().expect("command at this tick").commands
        } else {
            &[][..]
        };
        engine.step(orders);
    }
    assert!(
        tape.next().is_none(),
        "fixture included a command after the evaluation boundary"
    );
}

#[test]
#[ignore = "two ten-minute scenario runs with optional snapshot export"]
fn two_civs_fixed_tape_replays_to_minute_ten() -> Result<(), Box<dyn Error>> {
    let (registry, config) = blackwood::opening(blackwood::TEST_REGISTRY)?;
    let registry = Arc::new(registry);
    let config = prepare(config);
    let mut first = Engine::new_live(Arc::clone(&registry), config.clone())?;
    let commands = tape(first.world())?;
    let ticks = 10 * 60 * SIM_TPS;
    execute(&mut first, &commands, ticks);
    let hash = first.state_hash();
    let world = first.world();
    let mut totals = BTreeMap::new();
    let events: Vec<_> = world
        .events
        .iter()
        .filter(|event| {
            let name = match event {
                SimEvent::EstateBonusApplied { .. } => "estate_bonus_applied",
                SimEvent::EstateTithePaid { .. } => "estate_tithe_paid",
                SimEvent::AgeBranchSelected { .. } => "age_branch_selected",
                SimEvent::HerdSlaughtered { .. } => "herd_slaughtered",
                SimEvent::HerdBorn { .. } => "herd_born",
                SimEvent::PlunderAwarded { .. } => "plunder_awarded",
                SimEvent::BuildingPacked { .. } => "building_packed",
                SimEvent::BuildingUnpacked { .. } => "building_unpacked",
                SimEvent::AgeAdvanced { .. } => "age_advanced",
                SimEvent::CommandRejected { .. } => "command_rejected",
                _ => return false,
            };
            *totals.entry(name).or_insert(0) += 1;
            true
        })
        .collect();
    println!(
        "two_civs tick={} hash={hash:08x} counts={totals:?}",
        world.tick
    );
    for event in &events {
        if matches!(
            event,
            SimEvent::CommandRejected { .. } | SimEvent::AgeAdvanced { .. }
        ) {
            println!("{}", serde_json::to_string(event)?);
        }
    }
    if let Some(out) = std::env::var_os("EMPIRE_TASK_247_OUT").map(PathBuf::from) {
        std::fs::create_dir_all(&out)?;
        for (name, bytes) in [
            (
                "two-civs-tape.json",
                serde_json::to_vec_pretty(&json!({"config": config, "commands": commands}))?,
            ),
            (
                "two-civs-events.json",
                serde_json::to_vec_pretty(
                    &json!({"tick": ticks, "stateHash": format!("{hash:08x}"), "counts": totals, "events": events}),
                )?,
            ),
            (
                "aegis-minute-10.json",
                serde_json::to_vec_pretty(&snapshot(world, 0, hash))?,
            ),
            (
                "steppe-minute-10.json",
                serde_json::to_vec_pretty(&snapshot(world, 1, hash))?,
            ),
        ] {
            std::fs::write(out.join(name), bytes)?;
        }
    }
    assert_eq!(
        (world.players[&0].age, world.players[&1].age),
        (AgeId::Castle, AgeId::Castle)
    );
    for name in [
        "estate_bonus_applied",
        "age_branch_selected",
        "herd_slaughtered",
        "plunder_awarded",
        "building_packed",
        "building_unpacked",
    ] {
        assert!(
            totals.get(name).is_some_and(|&count| count > 0),
            "missing evidence {name}"
        );
    }
    assert!(
        !totals.contains_key("command_rejected"),
        "fixed tape includes rejected orders"
    );

    let mut second = Engine::new_live(registry, config)?;
    execute(&mut second, &commands, ticks);
    assert_eq!(hash, second.state_hash());
    println!("two_civs repeat hash={:08x}", second.state_hash());
    Ok(())
}
