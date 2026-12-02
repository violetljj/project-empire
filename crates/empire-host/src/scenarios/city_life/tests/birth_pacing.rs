use super::*;
use serde_json::Value;

const OPEN_POST: u32 = 4 * 60 * SIM_TPS;
const END: u32 = WITHDRAW + 2 * 60 * SIM_TPS;

#[derive(Debug)]
struct Measurements {
    idle_at_four_minutes: i32,
    new_post_fill_ticks: u32,
    residents_before_raid: i32,
    lowest_raid_population: i32,
    recovery_ticks_after_withdrawal: u32,
}

fn run(pacing: bool) -> (Measurements, EngineRunner) {
    let mut registry: Value = serde_json::from_slice(blackwood::TEST_REGISTRY).unwrap();
    let pack: Value = serde_json::from_slice(include_bytes!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../../packages/data/src/packs/desktop/content.json"
    )))
    .unwrap();
    let mut trigger = pack["triggers"]
        .as_array()
        .unwrap()
        .iter()
        .find(|trigger| trigger["id"] == "desktop_resident_economy")
        .unwrap()
        .clone();
    if !pacing {
        trigger["actions"][0]["params"]
            .as_object_mut()
            .unwrap()
            .remove("birthPacing");
    }
    let mut triggers = registry["triggers"].as_array().cloned().unwrap_or_default();
    triggers.push(trigger);
    registry["triggers"] = Value::Array(triggers);
    let (registry, config) = blackwood::opening(&serde_json::to_vec(&registry).unwrap()).unwrap();
    let start = &config.map.player_starts[0];
    let (_, offset_x, offset_y) = SITES.iter().copied().find(|site| site.0 == "farm").unwrap();
    let farm_tile = (start.tile_x + offset_x, start.tile_y + offset_y);
    let mut runner = create_runner("city_life", registry, config).unwrap();
    while runner.engine().world().tick < OPEN_POST {
        runner.tick(&[]);
    }
    let world = runner.engine().world();
    let city = world.residents.as_ref().unwrap();
    let idle_at_four_minutes = city.player_view(0).resident_counts.idle;
    let farm = world
        .entities
        .iter()
        .find(|e| {
            e.owner_id == 0
                && e.def_id == "farm"
                && (e.tile_x, e.tile_y) == (Some(farm_tile.0), Some(farm_tile.1))
        })
        .unwrap()
        .id;
    let workers = city.entity_view(farm).workers.unwrap();
    assert_eq!(
        workers.assigned, workers.slots,
        "open a new slot at a staffed farm"
    );
    let slots = workers.slots + 1;
    runner.tick(&[SimCommand::SetWorkerSlots {
        player_id: 0,
        building_id: farm,
        slots,
        queued: None,
    }]);

    let mut filled = None;
    let mut before_raid = None;
    let mut lowest = i32::MAX;
    let mut recovered = None;
    loop {
        let world = runner.engine().world();
        let city = world.residents.as_ref().unwrap();
        let tick = world.tick;
        if filled.is_none()
            && city
                .entity_view(farm)
                .workers
                .is_some_and(|w| w.slots == slots && w.assigned == slots)
        {
            filled = Some(tick - OPEN_POST);
        }
        let residents = population(&city.player_view(0).resident_counts);
        if tick == RAID_START {
            before_raid = Some(residents);
        }
        if tick > RAID_START && recovered.is_none() {
            lowest = lowest.min(residents);
            if tick >= WITHDRAW
                && before_raid.is_some_and(|before| lowest < before && residents >= before)
            {
                recovered = Some(tick - WITHDRAW);
            }
        }
        if tick == END {
            break;
        }
        runner.tick(&[]);
    }
    let residents_before_raid = before_raid.unwrap();
    let recovery_ticks_after_withdrawal = if lowest >= residents_before_raid {
        0
    } else {
        recovered.expect("population must recover after a loss")
    };
    (
        Measurements {
            idle_at_four_minutes,
            new_post_fill_ticks: filled.expect("new post must fill"),
            residents_before_raid,
            lowest_raid_population: lowest,
            recovery_ticks_after_withdrawal,
        },
        runner,
    )
}

fn resident_population(engine: &Engine) -> i32 {
    population(
        &engine
            .world()
            .residents
            .as_ref()
            .unwrap()
            .player_view(0)
            .resident_counts,
    )
}

fn controlled_recovery(original: &Engine, paced: &Engine) -> [u32; 2] {
    // Use the same two starting residents and the same post-raid boundary in both runs.
    let loss_tick = WITHDRAW + 20 * SIM_TPS + 1;
    let [mut baseline, mut slowed] = [original, paced].map(|engine| {
        let replay = engine.export_replay().unwrap();
        let mut playback = reopen(engine, &replay);
        play_replay(&mut playback, &replay, loss_tick).unwrap();
        playback
    });
    let eligible = |e: &empire_sim::engine::Entity| {
        e.owner_id == 0 && e.def_id == "villager" && e.hp > 0 && e.garrisoned_in_id.is_none()
    };
    let opening = reopen(original, &original.export_replay().unwrap());
    let mut ids: Vec<_> = opening
        .world()
        .entities
        .iter()
        .filter(|e| eligible(e))
        .map(|e| e.id)
        .filter(|&id| {
            [baseline.world(), slowed.world()]
                .into_iter()
                .all(|world| world.entities.get(id).is_some_and(eligible))
        })
        .collect();
    ids.sort_unstable();
    ids.truncate(2);
    assert_eq!(ids.len(), 2);
    let losses = SimCommand::DeleteEntity {
        player_id: 0,
        entity_ids: ids,
        queued: None,
    };
    [&mut baseline, &mut slowed].map(|engine| {
        let before = resident_population(engine);
        engine.step(std::slice::from_ref(&losses));
        assert_eq!(resident_population(engine), before - 2);
        while engine.world().tick < loss_tick + 2 * 60 * SIM_TPS
            && resident_population(engine) < before
        {
            engine.step(&[]);
        }
        assert_eq!(
            resident_population(engine).min(before),
            before,
            "recover both residents"
        );
        engine.world().tick - loss_tick
    })
}

#[test]
#[ignore = "paired city_life balance acceptance and two full replays"]
fn city_life_birth_pacing() {
    let (baseline, original) = run(false);
    eprintln!("birth pacing off: {baseline:?}");
    eprintln!("baseline hash={:08x}", original.engine().state_hash());
    let (paced, runner) = run(true);
    eprintln!("birth pacing on: {paced:?}");
    let replay = runner.engine().export_replay().unwrap();
    let old_replay = original.engine().export_replay().unwrap();
    assert_eq!(
        serde_json::to_value(&replay.command_log).unwrap(),
        serde_json::to_value(&old_replay.command_log).unwrap()
    );
    let hash = runner.engine().state_hash();
    for repeat in 1..=2 {
        let mut playback = reopen(runner.engine(), &replay);
        play_replay(&mut playback, &replay, END).unwrap();
        assert_eq!(playback.state_hash(), hash);
        eprintln!("birth pacing replay {repeat}: {hash:08x}");
    }
    let [old_loss, paced_loss] = controlled_recovery(original.engine(), runner.engine());
    eprintln!("matched loss of two starting residents: {old_loss} -> {paced_loss} ticks");
    assert!(baseline.residents_before_raid > baseline.lowest_raid_population);
    assert!(paced.new_post_fill_ticks <= 30 * SIM_TPS);
    assert!(paced.recovery_ticks_after_withdrawal <= baseline.recovery_ticks_after_withdrawal);
    assert!(paced_loss <= old_loss, "matched-loss recovery time");
    assert!(paced.idle_at_four_minutes <= 6, "four-minute idle target");
}
