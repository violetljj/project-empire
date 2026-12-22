use std::collections::{BTreeMap, BTreeSet};
use std::sync::Arc;

use empire_contracts::generated::{
    ReplayDocument, ResidentCounts, WorkplaceOutput, WorkplaceStopReason,
};
use empire_sim::engine::{Engine, open_replay, play_replay};

use super::*;
use crate::{
    blackwood,
    runner::{SimRunner, WorldView},
    scenarios::create_runner,
};

mod birth_pacing;
mod settlement;

fn scene() -> EngineRunner {
    let (registry, config) = blackwood::opening(blackwood::TEST_REGISTRY).unwrap();
    create_runner("city_life", registry, config).unwrap()
}

#[test]
#[ignore = "city life through the scripted raid, 1200 continued ticks and native replay"]
fn city_life_save_restores_during_a_raid() -> Result<(), Box<dyn std::error::Error>> {
    crate::saves::tests::verify_continuation(scene(), RAID_START + 10, |_| Vec::new())
}

#[test]
fn saved_city_replaces_both_published_frames_and_lists_once() -> Result<(), Box<dyn std::error::Error>>
{
    use crate::{
        SimSpeed,
        hud::{HudState, apply_match_action, decode_action},
    };
    use empire_contracts::generated::DesktopHudNoticeKind;
    use std::{
        thread,
        time::{Duration, Instant},
    };

    fn wait<T>(mut probe: impl FnMut() -> Option<T>) -> T {
        let deadline = Instant::now() + Duration::from_millis(1400);
        loop {
            if let Some(value) = probe() {
                return value;
            }
            assert!(Instant::now() < deadline, "save service did not publish its result");
            thread::sleep(Duration::from_millis(2));
        }
    }

    let directory = crate::saves::tests::TempDirectory::new()?;
    let (host, _) = crate::match_files::spawn_runner(scene(), SimSpeed::Normal, true)?;
    host.set_save_directory(directory.path().to_owned())?;
    host.step()?;
    let initial = wait(|| {
        let frame = host.sample_view().current;
        (frame.tick == 1).then_some(frame)
    });
    let action = |message: &str| {
        let request = decode_action(message).expect("save action envelope");
        assert_eq!(apply_match_action(&request, &host), Some(true));
    };
    let payload = || {
        HudState::for_frame(&host.sample_view().current, &[], None)
            .and_then(|view| serde_json::from_str::<serde_json::Value>(&view.wire()).ok())
    };
    action(r#"{"type":"action","actionId":"save_game","slot":"quick","name":"快速存档"}"#);
    let replay = host
        .request_saved_replay("quick".into())?
        .recv_timeout(Duration::from_millis(1400))??;
    assert_eq!(replay.document.final_tick, Some(1));
    assert_eq!(replay.document.checksums[0].state_hash, initial.state_hash);
    assert_eq!(Some(&replay.map), initial.native_map.as_deref());
    let saved_notice = wait(|| {
        host.sample_view()
            .current
            .notices
            .last()
            .filter(|notice| notice.kind == DesktopHudNoticeKind::SaveDone)
            .map(|notice| notice.id)
    });

    action(r#"{"type":"action","actionId":"list_saves"}"#);
    let data = wait(|| payload().filter(|data| data["saves"].is_array()));
    let list = data["saves"].as_array().expect("save list");
    assert_eq!(list[0]["slot"], "quick");
    // The list carries the civilizations' names for its rows.
    let civ = list[0]["civs"][0].as_str().expect("civ id");
    assert!(data["civNames"][civ].as_str().is_some_and(|name| !name.is_empty()));
    assert_eq!(list[0]["tick"], 1);
    assert!(payload().is_some_and(|data| data.get("saves").is_none()));

    host.step()?;
    wait(|| (host.sample_view().current.tick == 2).then_some(()));
    action(r#"{"type":"action","actionId":"load_game","slot":"quick"}"#);
    let map = wait(|| host.take_loaded_map());
    let sample = host.sample_view();
    assert_eq!(sample.previous.tick, 1);
    assert_eq!(sample.current.tick, 1);
    assert_eq!(sample.current.state_hash, initial.state_hash);
    assert_eq!(sample.alpha, 1.0);
    let notice = sample.current.notices.last().expect("load notice");
    assert_eq!(notice.kind, DesktopHudNoticeKind::SaveDone);
    assert!(notice.id > saved_notice);
    assert!(Arc::ptr_eq(
        &map.document,
        sample.current.native_map.as_ref().expect("loaded map")
    ));

    action(r#"{"type":"action","actionId":"delete_save","slot":"quick"}"#);
    let error = host
        .request_saved_replay("quick".into())?
        .recv_timeout(Duration::from_millis(1400))?
        .expect_err("deleted slot");
    assert_eq!(error.kind(), std::io::ErrorKind::NotFound);
    Ok(())
}

#[test]
fn unselected_house_plan_is_built_by_residents_in_city_life() {
    use empire_contracts::generated::{DesktopHudActionKind, DesktopHudActionRequest};
    use glam::Vec3;

    use crate::{
        hud::{CancelGate, HudAction, HudState},
        input::{
            BuildRequest, Placement,
            frame::{BattlefieldContext, Frame},
        },
    };

    let mut runner = scene();
    runner.tick(&[]);
    let world = runner.engine().world();
    let start = &world.map.player_starts[0];
    let home = (start.tile_x, start.tile_y);
    let mut view = WorldView {
        tick: world.tick,
        ..WorldView::default()
    };
    runner.write_view(&mut view);
    let seat = view.player_view.as_ref().unwrap();
    let find = |def: &str| {
        seat.own_entities
            .iter()
            .find(|e| e.def_id == def)
            .unwrap()
            .id
    };
    let card = |ids: &[u32]| HudState::for_frame(&view, ids, None).unwrap();
    let catalogue = |hud: &HudState| {
        hud.payload()
            .actions
            .iter()
            .filter(|a| a.kind == DesktopHudActionKind::Build)
            .map(|a| (a.id.clone(), a.enabled, a.cost.clone()))
            .collect::<Vec<_>>()
    };
    let empty = card(&[]);
    assert_eq!(catalogue(&empty), catalogue(&card(&[find("villager")])));
    assert_eq!(catalogue(&empty), catalogue(&card(&[find("town_center")])));

    // An empty selection, a worker and the town centre all show the same city strip.
    for selection in [vec![], vec![find("town_center")], vec![find("villager")]] {
        let hud = card(&selection);
        for (key, id) in [("Z", "house"), ("X", "farm"), ("C", "granary")] {
            let available = hud.payload().actions.iter().any(|a| a.id == format!("build/{id}") && a.enabled);
            match hud.resolve_hotkey(key) {
                Some(HudAction::Build(actual)) if available => assert_eq!(actual, id),
                None if !available => {}
                _ => panic!("city key {key} must not change with selection {selection:?}"),
            }
        }
    }

    let request = DesktopHudActionRequest {
        action_id: "build/house".into(),
        slot: None,
        name: None,
    };
    let mut poor_view = view.clone();
    Arc::make_mut(poor_view.player_view.as_mut().unwrap()).resources.wood = 0;
    let poor = HudState::for_frame(&poor_view, &[], None).unwrap();
    assert!(poor.payload().actions.iter().any(|a| a.id == "build/house" && !a.enabled));
    assert!(matches!(empty.resolve_hotkey("Z"), Some(HudAction::Build(id)) if id == "house"));
    assert!(poor.resolve_hotkey("Z").is_none());
    let Some(HudAction::Build(def)) = empty.resolve(&request, &mut CancelGate::default()) else {
        panic!("unselected house action must be affordable");
    };
    let mut placement = Placement::default();
    placement.start(BuildRequest::Construct(def.clone()));
    let ctx = BattlefieldContext::default();
    let frame = Frame::new(&view, &ctx);
    placement.update(
        &frame,
        Some(Vec3::new((home.0 + 8) as f32, 0.0, (home.1 + 3) as f32)),
        false,
    );
    let commands = placement.commit(&frame, &[], false);
    assert!(
        matches!(&commands[..], [SimCommand::Build { builder_ids, building_def_id, .. }]
        if builder_ids.is_empty() && building_def_id == "house")
    );

    let before = runner
        .engine()
        .world()
        .entities
        .iter()
        .map(|e| e.id)
        .max()
        .unwrap();
    runner.tick(&commands);
    let house = runner
        .engine()
        .world()
        .entities
        .iter()
        .find(|e| e.id > before && e.owner_id == 0 && e.def_id == "house")
        .expect("the plan must create a foundation");
    assert!(!house.is_complete);
    let id = house.id;
    // The city opens with six named construction orders. Their crews have to free up first.
    for _ in 0..700 {
        runner.tick(&[]);
        if runner
            .engine()
            .world()
            .entities
            .get(id)
            .unwrap()
            .is_complete
        {
            return;
        }
    }
    let site = runner.engine().world().entities.get(id).unwrap();
    panic!("the foundation must complete without a manual assignment; work {}/{}",
        site.construction_work_done, site.construction_work_total);
}

fn population(counts: &ResidentCounts) -> i32 {
    counts.idle + counts.working + counts.hauling + counts.drafted + counts.sheltered
}

fn reopen(original: &Engine, replay: &ReplayDocument) -> Engine {
    let world = original.world();
    let mut engine =
        open_replay(Arc::clone(&world.registry), (*world.map).clone(), replay).unwrap();
    engine.install_gameplay_systems();
    engine
}

fn recovery_ticks(view: &WorldView, homes_before: &BTreeMap<u32, i32>) -> u32 {
    // Households regrow concurrently. Each missing resident costs at most one birth interval.
    let pack: serde_json::Value = serde_json::from_slice(include_bytes!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../../packages/data/src/packs/desktop/content.json"
    )))
    .unwrap();
    let rules = &pack["triggers"][0]["actions"][0]["params"];
    let birth_ticks = homes_before
        .iter()
        .map(|(id, before)| {
            let home = &view.city_entities[id];
            let tier_index = home.house_tier.unwrap() as usize - 1;
            let missing = (*before - home.residents.unwrap()).max(0) as u32;
            missing
                * rules["tiers"][tier_index]["birthIntervalTicks"]
                    .as_u64()
                    .unwrap() as u32
        })
        .max()
        .unwrap_or(0);
    birth_ticks
        + rules["settlementScanTicks"].as_u64().unwrap() as u32
        + rules["shelterCalmTicks"].as_u64().unwrap() as u32
}

#[test]
fn sole_worker_fills_the_higher_priority_post_even_when_it_is_farther_away() {
    let (registry, mut config) = blackwood::opening(blackwood::TEST_REGISTRY).unwrap();
    let start = &config.map.player_starts[0];
    let home = Home {
        x: start.tile_x,
        y: start.tile_y,
    };
    prepare(&mut config, home);
    let sites = [("farm", 7, 0), ("lumber_camp", 5, 5), ("mining_camp", 1, 7)];
    for (kind, x, y) in sites {
        home.place(&mut config.map, kind, 0, x, y);
    }
    let mut engine = Engine::new_live(Arc::new(registry), config).unwrap();
    let world = engine.world();
    let miner = builder(world, home, 0, 7).unwrap();
    let other_workers = world
        .entities
        .iter()
        .filter(|e| e.id != miner && e.owner_id == 0 && e.def_id == "villager")
        .map(|e| e.id)
        .collect();
    let ids = sites.map(|(kind, _, _)| {
        world
            .entities
            .iter()
            .find(|e| e.owner_id == 0 && e.def_id == kind)
            .unwrap()
            .id
    });
    let mut seats = |order| {
        engine.step(&[order]);
        for _ in 0..10 {
            engine.step(&[]);
        }
        let city = engine.world().residents.as_ref().unwrap();
        assert_eq!(population(&city.player_view(0).resident_counts), 1);
        ids.map(|id| city.entity_view(id).workers.unwrap().assigned)
    };
    assert_eq!(
        seats(SimCommand::DeleteEntity {
            player_id: 0,
            queued: None,
            entity_ids: other_workers
        }),
        [1, 0, 0]
    );
    assert_eq!(
        seats(SimCommand::SetWorkerSlots {
            player_id: 0,
            queued: None,
            building_id: ids[0],
            slots: 0
        }),
        [0, 1, 0]
    );
    assert_eq!(
        seats(SimCommand::SetWorkPriority {
            player_id: 0,
            queued: None,
            building_id: ids[2],
            priority: empire_contracts::generated::WorkPriority::High
        }),
        [0, 0, 1]
    );
}

#[test]
fn opening_tape_places_six_paid_building_sites() {
    let mut runner = scene();
    runner.tick(&[]);
    let world = runner.engine().world();
    assert_eq!(world.config.ruleset, Some(RulesetId::DesktopV1));
    let home = &world.map.player_starts[0];
    for (id, x, y) in SITES {
        assert!(
            world.entities.iter().any(|e| e.def_id == id
                && e.owner_id == 0
                && e.tile_x == Some(home.tile_x + x)
                && e.tile_y == Some(home.tile_y + y)
                && !e.is_complete
                && e.paid_build_cost.is_some()),
            "missing foundation for {id} ({x},{y})"
        );
    }
}

#[test]
#[ignore = "TASK-244 ten-minute city acceptance and two recorded replays"]
fn city_life_ten_minutes() {
    let mut runner = scene();
    let mut view = WorldView::default();
    let mut before = 0;
    let mut minimum_population = i32::MAX;
    let mut stopped_wood = None;
    let mut wood_pause_ticks = 0;
    let mut peak_refugees = 0;
    let mut paused = BTreeSet::new();
    let mut resumed = BTreeSet::new();
    let mut filled_at = BTreeMap::new();
    let mut built_at = None;
    let mut recovered_at = None;
    let mut population_restored_at = None;
    let mut recovery_deadline = None;
    let mut homes_before = BTreeMap::new();
    let mut delivered_wood_after_retreat = None;
    let mut tier_three = Vec::new();
    let idle_ticks = 10 * 60 * SIM_TPS;

    // The acceptance clock starts once every planned site has genuinely finished construction.
    loop {
        runner.tick(&[]);
        let world = runner.engine().world();
        let tick = world.tick;
        if !tick.is_multiple_of(10) {
            continue;
        }
        runner.write_view(&mut view);
        let city = view.city_player.as_ref().unwrap();
        let count = population(&city.resident_counts);
        let start = &world.map.player_starts[0];
        let mut completed = 0;
        tier_three.clear();
        for (kind, x, y) in SITES {
            let site = world.entities.iter().find(|e| {
                e.owner_id == 0
                    && e.def_id == kind
                    && e.tile_x == Some(start.tile_x + x)
                    && e.tile_y == Some(start.tile_y + y)
            });
            let Some(site) = site.filter(|s| s.is_complete) else {
                continue;
            };
            completed += 1;
            let Some(detail) = view.city_entities.get(&site.id) else {
                continue;
            };
            if detail.house_tier == Some(3) {
                tier_three.push(site.id);
            }
            let Some(workers) = &detail.workers else {
                continue;
            };
            if workers.slots > 0 && workers.assigned == workers.slots && tick <= RAID_START {
                filled_at.entry(kind).or_insert(tick);
            }
            if tick > RAID_START
                && detail.output == Some(WorkplaceOutput::Stopped)
                && detail.stop_reason == Some(WorkplaceStopReason::Sheltered)
            {
                paused.insert(site.id);
            }
            if kind == "lumber_camp" {
                if detail.stop_reason == Some(WorkplaceStopReason::Sheltered) {
                    let wood = world.players[&0].resources.wood;
                    if let Some(previous) = stopped_wood {
                        assert_eq!(
                            previous, wood,
                            "wood credited while the lumber camp was sheltered"
                        );
                        wood_pause_ticks += 10;
                    }
                    stopped_wood = Some(wood);
                } else {
                    stopped_wood = None;
                }
            }
            if tick > WITHDRAW
                && paused.contains(&site.id)
                && workers.assigned == workers.slots
                && matches!(
                    detail.output,
                    Some(WorkplaceOutput::Normal | WorkplaceOutput::Slowed)
                )
            {
                resumed.insert(site.id);
            }
        }
        if completed == SITES.len() {
            built_at.get_or_insert(tick);
        }
        if tick == RAID_START {
            before = count;
            homes_before = view
                .city_entities
                .iter()
                .filter_map(|(&id, detail)| Some((id, detail.residents?)))
                .collect();
            assert_eq!(city.resident_counts.sheltered, 0);
            assert!(
                built_at.is_some(),
                "town unfinished by raid, completed={completed}/{}",
                SITES.len()
            );
        }
        if tick > RAID_START && tick < WITHDRAW + 60 * SIM_TPS {
            minimum_population = minimum_population.min(count);
            let in_refuge = world
                .entities
                .iter()
                .filter(|e| {
                    e.owner_id == 0
                        && e.garrisoned_in_id.is_some()
                        && view.city_entities.get(&e.id).is_some_and(|d| {
                            d.resident_state
                                == Some(empire_contracts::generated::ResidentState::Sheltered)
                        })
                })
                .count();
            peak_refugees = peak_refugees.max(in_refuge);
        }
        if tick == WITHDRAW {
            delivered_wood_after_retreat = Some(world.players[&0].resources.wood);
        }
        if tick > WITHDRAW && recovery_deadline.is_none() {
            let raiders: Vec<_> = world
                .entities
                .iter()
                .filter(|e| e.owner_id == 1 && e.def_id == "knight")
                .collect();
            if !raiders.is_empty()
                && raiders
                    .iter()
                    .all(|e| e.x / MILLI_TILE >= start.tile_x + RAID_CAMP.0 - 3)
            {
                recovery_deadline = Some(tick + recovery_ticks(&view, &homes_before));
            }
        }
        if recovery_deadline.is_some() && count >= before {
            population_restored_at.get_or_insert(tick);
        }
        if tick > WITHDRAW
            && !paused.is_empty()
            && resumed == paused
            && city.resident_counts.sheltered == 0
            && count >= before
        {
            recovered_at.get_or_insert(tick);
        }
        if built_at.is_some_and(|built| tick >= built + idle_ticks) {
            break;
        }
    }
    let world = runner.engine().world();
    let final_tick = world.tick;
    let raid_hash = runner.engine().state_hash();
    let final_city = view.city_player.as_ref().unwrap();
    eprintln!(
        "city_life built={built_at:?} filled={filled_at:?} pre_raid={before} lowest_raid_population={minimum_population} physically_sheltered={peak_refugees} wood_pause_ticks={wood_pause_ticks} stopped={paused:?} resumed={resumed:?} recovered={recovered_at:?} population_after_withdrawal={population_restored_at:?} deadline={recovery_deadline:?} final={final_tick} population={} tier3={tier_three:?} prosperity={} hash={raid_hash:08x}",
        population(&final_city.resident_counts),
        final_city.prosperity
    );
    assert_eq!(
        filled_at.len(),
        3,
        "each workplace must fill before the raid"
    );
    assert!(
        filled_at["farm"] <= filled_at["lumber_camp"]
            && filled_at["lumber_camp"] <= filled_at["mining_camp"]
    );
    assert!(
        peak_refugees > 0 && !paused.is_empty(),
        "raid must interrupt real work and shelter real residents"
    );
    assert_eq!(paused, resumed);
    assert!(wood_pause_ticks > 0);
    // The raid can end without casualties. The paired birth-pacing test covers actual replacement.
    assert!(
        recovered_at.is_some(),
        "resident population and production must recover"
    );
    assert!(
        !tier_three.is_empty(),
        "a house on the opening command tape must reach tier three"
    );
    assert!(world.players[&0].resources.wood > delivered_wood_after_retreat.unwrap());
    let deadline =
        recovery_deadline.expect("the invading squad must physically withdraw from the town");
    assert!(
        population_restored_at.is_some_and(|tick| tick <= deadline),
        "population recovery exceeds the content pack's birth intervals"
    );

    let replay: ReplayDocument = serde_json::from_slice(
        &serde_json::to_vec(&runner.engine().export_replay().unwrap()).unwrap(),
    )
    .unwrap();
    assert_eq!(
        replay
            .command_log
            .iter()
            .map(|b| b.tick)
            .collect::<Vec<_>>(),
        [0, RAID_START, WITHDRAW]
    );
    for _ in 0..2 {
        let mut playback = reopen(runner.engine(), &replay);
        play_replay(&mut playback, &replay, final_tick).unwrap();
        assert_eq!(playback.state_hash(), raid_hash);
    }

    // The peaceful control uses the identical opening and never receives either enemy order.
    let mut peaceful = replay;
    peaceful.command_log.truncate(1);
    peaceful.checksums.clear();
    let mut control = reopen(runner.engine(), &peaceful);
    let mut populations = Vec::new();
    let first = built_at.unwrap();
    for minute in 0..=10 {
        play_replay(&mut control, &peaceful, first + minute * 60 * SIM_TPS).unwrap();
        let peaceful_city = control.world().residents.as_ref().unwrap().player_view(0);
        populations.push(population(&peaceful_city.resident_counts));
    }
    eprintln!(
        "city_life peaceful population by minute after construction: {populations:?}; two raid replay checks passed at {raid_hash:08x}"
    );
    assert!(populations.windows(2).all(|pair| pair[0] <= pair[1]));
    assert!(populations.last() > populations.first());
}
