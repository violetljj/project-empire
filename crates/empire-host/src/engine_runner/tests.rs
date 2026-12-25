use empire_sim::rules::{SightSeat, SightSource};

use crate::{blackwood, runner::RememberedView};

use super::*;

mod mechanic_looks;
mod regiments;

#[test]
fn two_civs_publishes_aegis_estate_mechanics() {
    let (host, _) = crate::scenarios::spawn(
        "two_civs",
        blackwood::TEST_REGISTRY,
        crate::SimSpeed::Normal,
        true,
    )
    .expect("open two_civs as Aegis");
    let view = host.sample_view();
    let estate = view
        .current
        .local_civilization
        .as_deref()
        .and_then(|civilization| civilization.mechanics.as_ref())
        .and_then(|mechanics| mechanics.estate.as_ref())
        .expect("Aegis estate mechanics in the local view");
    assert_eq!(estate.manor_def_id, "estate_manor");
}

#[test]
fn city_hud_only_publishes_the_viewing_seats_economy() {
    use crate::hud::HudState;
    use empire_contracts::{
        generated::{RevealMode, RulesetId, SIM_TPS},
        map::MapEntityPlacement,
    };

    let (registry, mut config) = blackwood::opening(blackwood::TEST_REGISTRY).unwrap();
    config.ruleset = Some(RulesetId::DesktopV1);
    config.reveal_mode = Some(RevealMode::Visible);
    for player in &mut config.players {
        player.is_ai = false;
    }
    let mut engine = Engine::new_live(Arc::new(registry), config).unwrap();
    let houses = [0, 1].map(|owner| {
        engine
            .world_mut()
            .spawn_entity_at_tile(
                &MapEntityPlacement {
                    def_id: "house".into(),
                    owner_id: owner,
                    tile_x: 10 + 6 * owner,
                    tile_y: 10,
                    facing_milli_deg: 0,
                    footprint_tiles_x: None,
                    footprint_tiles_y: None,
                },
                true,
            )
            .unwrap()
    });
    let mut runner = EngineRunner::new(engine, 0);
    for _ in 0..SIM_TPS {
        runner.tick(&[]);
    }
    let mut frame = WorldView {
        tick: runner.engine.world().tick,
        ..WorldView::default()
    };
    runner.write_view(&mut frame);
    assert!(frame.city_entities.contains_key(&houses[0]));
    assert!(!frame.city_entities.contains_key(&houses[1]));
    let hud = HudState::for_frame(&frame, &houses, None).unwrap();
    let seat = frame.city_player.as_ref().unwrap();
    assert_eq!(hud.payload().prosperity, Some(seat.prosperity));
    assert_eq!(
        hud.payload().resident_counts.as_ref(),
        Some(&seat.resident_counts)
    );
    assert_eq!(hud.payload().need_gaps.as_ref(), Some(&seat.need_gaps));
    let selected = &hud.payload().selection;
    let own = selected
        .iter()
        .find(|item| item.entity_id == houses[0])
        .unwrap();
    let enemy = selected
        .iter()
        .find(|item| item.entity_id == houses[1])
        .unwrap();
    assert!(own.house_tier.is_some() && own.unmet_needs.is_some());
    assert!(enemy.residents.is_none() && enemy.unmet_needs.is_none());
}

#[test]
fn real_capitulation_freezes_the_seat_outcome_and_counts_only_completed_production() {
    use crate::{
        hud::HudState,
        runner::{MatchResult, OutcomeReason},
    };
    use empire_contracts::{
        generated::{ResourceType, SimCommandProposeTermsKind},
        map::MapEntityPlacement,
    };

    let (registry, mut config) = blackwood::opening(blackwood::TEST_REGISTRY).unwrap();
    for seat in &mut config.players {
        seat.is_ai = false;
    }
    let mut engine = Engine::new_live(Arc::new(registry), config).unwrap();
    let world = engine.world_mut();
    let center = world
        .entities
        .iter()
        .find(|e| e.owner_id == 0 && e.def_id == "town_center")
        .unwrap()
        .id;
    world.flags.instant_build = true;
    let placement = MapEntityPlacement {
        def_id: "house".into(),
        owner_id: 0,
        tile_x: 10,
        tile_y: 10,
        facing_milli_deg: 0,
        footprint_tiles_x: None,
        footprint_tiles_y: None,
    };
    let house = world.spawn_entity_at_tile(&placement, false).unwrap();
    world
        .entities
        .get_mut(house)
        .unwrap()
        .construction_work_total = 1;
    let worker = world
        .entities
        .iter_mut()
        .find(|e| e.owner_id == 0 && e.def_id == "villager")
        .unwrap();
    worker.x = placement.tile_x * 1000 - 100;
    worker.y = placement.tile_y * 1000 + 500;
    worker.action = empire_contracts::generated::EntityActionState::Building;
    worker.target_entity_id = Some(house);
    worker.waypoints.clear();
    // A free reinforcement, like an age grant, must not count as a trained unit.
    let free = world
        .spawn_entity_at_tile(
            &MapEntityPlacement {
                def_id: "villager".into(),
                ..placement
            },
            true,
        )
        .unwrap();
    world.kill_entity(free);
    world
        .analytics
        .as_mut()
        .unwrap()
        .record_deposit(0, ResourceType::Wood, 7);
    let mut runner = EngineRunner::new(engine, 0);
    runner.tick(&[
        SimCommand::Train {
            player_id: 0,
            queued: None,
            building_id: center,
            unit_def_id: "villager".into(),
            count: 1,
        },
        SimCommand::ProposeTerms {
            player_id: 1,
            queued: None,
            target_player_id: 0,
            subject_id: 1,
            kind: SimCommandProposeTermsKind::Surrender,
        },
    ]);
    assert!(runner.endgame.outcome.is_none());
    assert!(
        runner
            .engine
            .world()
            .entities
            .get(house)
            .unwrap()
            .is_complete
    );
    runner.engine.world_mut().kill_entity(house);
    let offer = *runner.engine.world().terms_offers.keys().next().unwrap();
    runner.take_events(&mut Vec::new());
    runner.tick(&[SimCommand::RespondTerms {
        player_id: 0,
        queued: None,
        offer_id: offer as i32,
        accept: true,
    }]);
    let mut frame = WorldView {
        tick: runner.engine.world().tick,
        ..WorldView::default()
    };
    runner.write_view(&mut frame);
    let outcome = frame.outcome.as_ref().unwrap();
    assert_eq!(
        (outcome.result, outcome.reason, outcome.tick),
        (MatchResult::Victory, OutcomeReason::Surrender, 1)
    );
    let wire: serde_json::Value =
        serde_json::from_str(&HudState::for_frame(&frame, &[], None).unwrap().wire()).unwrap();
    assert_eq!(
        wire["outcome"],
        serde_json::json!({"result":"victory","reason":"surrender","tick":1})
    );
    let entries = wire["journal"].as_array().unwrap();
    assert!(entries.iter().any(|e| e["kind"] == "home" && e["tick"] == 0));
    assert!(entries.iter().any(|e| e["kind"] == "accord" && e["tick"] == 1));
    assert_eq!(wire["diplomacy"]["receipts"][0]["decision"], "accepted");
    assert_eq!(
        wire["summary"],
        serde_json::json!({
            "durationMs":100, "unitsTrained":1, "unitsLost":1, "buildingsBuilt":1, "buildingsLost":1,
            "resourcesCollected":{"food":0,"wood":7,"gold":0,"stone":0}
        })
    );
    runner.take_events(&mut Vec::new());
    runner.tick(&[]);
    assert_eq!(runner.endgame.summary, frame.summary);
    assert_eq!(runner.endgame.journal.entries, frame.journal);
}

#[test]
fn local_elimination_freezes_before_match_end_and_authoritative_causes_stay_distinct() {
    use crate::runner::{MatchResult, OutcomeReason};
    use empire_contracts::generated::SimEventPlayerDefeatedReason as Defeat;
    use std::sync::atomic::AtomicU32;

    let (registry, config) = blackwood::opening(blackwood::TEST_REGISTRY).unwrap();
    let mut engine = Engine::new(Arc::new(registry), config).unwrap();
    let world = engine.world_mut();
    world.tick = 70;
    world.players.get_mut(&0).unwrap().defeated = true;
    let defeat = |cause| SimEvent::PlayerDefeated {
        tick: 69,
        player_id: 0,
        reason: cause,
        by_player_id: Some(1),
    };
    let trained = AtomicU32::new(0);
    let mut early = endgame::SeatEndgame::default();
    early.observe(world, 0, &[defeat(Defeat::Surrender)], &trained);
    let frozen = early.outcome.clone().unwrap();
    assert_eq!(
        (frozen.result, frozen.reason, frozen.tick),
        (MatchResult::Defeat, OutcomeReason::Surrender, 69)
    );
    for (raw, cause, reason) in [
        ("wonder", Defeat::Countdown, OutcomeReason::Wonder),
        ("relics", Defeat::Countdown, OutcomeReason::Relic),
        (
            "sacred_sites",
            Defeat::Countdown,
            OutcomeReason::SacredSites,
        ),
        ("regicide", Defeat::Regicide, OutcomeReason::Regicide),
    ] {
        world.game_over = Some(SimEvent::GameOver {
            tick: 69,
            winner_team: 2,
            reason: raw.into(),
        });
        let mut victory = endgame::SeatEndgame::default();
        victory.observe(world, 1, &[defeat(cause)], &trained);
        assert_eq!(
            victory.outcome.map(|o| (o.result, o.reason)),
            Some((MatchResult::Victory, reason))
        );
        let mut loss = endgame::SeatEndgame::default();
        loss.observe(world, 0, &[defeat(cause)], &trained);
        assert_eq!(
            loss.outcome.map(|o| (o.result, o.reason)),
            Some((MatchResult::Defeat, reason))
        );
        early.observe(world, 0, &[], &trained);
        assert_eq!(early.outcome.as_ref(), Some(&frozen));
    }
    world.game_over = None;
    world.all_players_defeated = true;
    world
        .players
        .values_mut()
        .for_each(|seat| seat.defeated = true);
    let runner = EngineRunner::new(engine, 0);
    assert!(runner.match_ended());
    let mut frame = WorldView::default();
    runner.write_view(&mut frame);
    assert!(frame.player_view.unwrap().match_ended);
}

fn observe(runner: &mut EngineRunner, tiles: &[[i32; 2]]) -> WorldView {
    let seats = [
        SightSeat {
            id: 0,
            team: 1,
            defeated: false,
            mutual_allies: Vec::new(),
        },
        SightSeat {
            id: 1,
            team: 2,
            defeated: false,
            mutual_allies: Vec::new(),
        },
    ];
    let sources: Vec<_> = tiles
        .iter()
        .enumerate()
        .map(|(index, &[x, z])| SightSource {
            id: u32::MAX - index as u32,
            owner_id: 0,
            tile_x: x,
            tile_y: z,
            radius: 0,
        })
        .collect();
    runner.engine.world_mut().fog.update(&seats, &sources);
    runner.observe_world();
    let mut frame = WorldView::default();
    runner.write_view(&mut frame);
    frame
}

fn remembered(frame: &WorldView, id: u32) -> Option<&RememberedView> {
    frame.remembered.iter().find(|entity| entity.id == id)
}

#[test]
fn opening_chart_changes_only_after_scouting_the_tile() {
    let (registry, mut config) = blackwood::opening(blackwood::TEST_REGISTRY).unwrap();
    crate::skeleton_match::chart_opening(&mut config);
    let engine = Engine::new_live(Arc::new(registry), config).unwrap();
    let mut runner = EngineRunner::new(engine, 0);
    let mut start = WorldView::default();
    runner.write_view(&mut start);
    let tree = start.remembered.first().expect("charted deposit");
    let enemy = runner
        .engine
        .world()
        .entities
        .iter()
        .find(|e| e.owner_id == 1 && e.def_id == "town_center")
        .unwrap();
    let (id, tile) = (enemy.id, [enemy.x / 1000, enemy.y / 1000]);
    assert!(remembered(&start, id).is_none());
    assert!(runner.engine.world_mut().entities.remove(tree.id).is_some());
    let hidden = observe(&mut runner, &[]);
    assert_eq!(remembered(&hidden, tree.id), Some(tree));
    assert!(remembered(&hidden, id).is_none());
    let scouted = observe(&mut runner, &[tile, [tree.x as i32, tree.z as i32]]);
    assert!(remembered(&scouted, tree.id).is_none());
    assert!(scouted.entities.iter().any(|actor| actor.id == id));
    let left = observe(&mut runner, &[]);
    assert!(remembered(&left, id).is_some());
    assert!(!left.entities.iter().any(|actor| actor.id == id));
}

#[test]
fn desktop_resources_match_the_previous_post_filter_without_changing_order_targets() {
    use empire_contracts::generated::RevealMode;

    for mode in [RevealMode::Explored, RevealMode::Visible] {
        let (registry, mut config) = blackwood::opening(blackwood::TEST_REGISTRY).unwrap();
        config.reveal_mode = Some(mode);
        let engine = Engine::new_live(Arc::new(registry), config).unwrap();
        let mut runner = EngineRunner::new(engine, 0);
        let world = runner.engine.world();
        let mine = world
            .entities
            .iter()
            .find(|e| e.def_id == "gold_mine")
            .unwrap();
        let tile = [mine.x.div_euclid(1000), mine.y.div_euclid(1000)];
        let frame = observe(&mut runner, &[tile]);
        let actual = frame.player_view.as_ref().unwrap();
        let world = runner.engine.world();
        let mut expected = world.player_view(0).unwrap();
        if mode != RevealMode::Visible {
            let surveyed = expected.discovered_resources.len();
            expected.discovered_resources.retain(|actor| {
                world.is_visible(0, actor.x.div_euclid(1000), actor.y.div_euclid(1000))
            });
            assert!(surveyed > expected.discovered_resources.len());
        }
        assert!(!expected.discovered_resources.is_empty());
        assert_eq!(
            serde_json::to_value(&actual.discovered_resources).unwrap(),
            serde_json::to_value(&expected.discovered_resources).unwrap()
        );
        assert_eq!(actual.regiments, expected.regiments);
    }
}

#[test]
fn last_seen_freezes_hidden_buildings_and_resources_until_the_tile_is_seen_again() {
    let (registry, config) = blackwood::opening(blackwood::TEST_REGISTRY).unwrap();
    let engine = Engine::new_live(Arc::new(registry), config).unwrap();
    let mut runner = EngineRunner::new(engine, 0);
    let find = |definition: &str, owner| {
        let actor = runner
            .engine
            .world()
            .entities
            .iter()
            .find(|actor| actor.owner_id == owner && actor.def_id == definition)
            .unwrap();
        (
            actor.id,
            [actor.x.div_euclid(1_000), actor.y.div_euclid(1_000)],
        )
    };
    let (building, building_tile) = find("town_center", 1);
    let (unit, unit_tile) = find("villager", 1);
    let (resource, resource_tile) = find("gold_mine", -1);

    let entity = runner
        .engine
        .world_mut()
        .entities
        .get_mut(building)
        .unwrap();
    entity.is_complete = false;
    entity.construction_work_total = 100;
    entity.construction_work_done = 25;
    let visible = observe(&mut runner, &[building_tile, unit_tile, resource_tile]);
    assert!(visible.entities.iter().any(|actor| actor.id == building));
    assert!(visible.entities.iter().any(|actor| actor.id == unit));
    assert!(
        visible
            .player_view
            .as_ref()
            .unwrap()
            .discovered_resources
            .iter()
            .any(|actor| actor.id == resource)
    );
    assert!(remembered(&visible, building).is_none());

    let hidden = observe(&mut runner, &[]);
    let building_memory = remembered(&hidden, building).unwrap().clone();
    let resource_memory = remembered(&hidden, resource).unwrap().clone();
    assert_eq!(building_memory.build_permille, Some(250));
    assert!(
        !hidden
            .entities
            .iter()
            .any(|actor| [building, resource].contains(&actor.id))
    );
    assert!(
        !hidden
            .player_view
            .as_ref()
            .unwrap()
            .discovered_resources
            .iter()
            .any(|actor| actor.id == resource)
    );
    assert!(remembered(&hidden, unit).is_none());

    let world = runner.engine.world_mut();
    world
        .entities
        .get_mut(building)
        .unwrap()
        .construction_work_done = 75;
    world.events.push(SimEvent::BuildingCompleted {
        tick: world.tick,
        entity_id: building,
        def_id: "town_center".into(),
        owner_id: 1,
    });
    world.events.push(SimEvent::MercenariesHired {
        tick: world.tick,
        player_id: 1,
        building_id: building,
        offer_id: "hidden-company".into(),
        gold_cost: 100,
    });
    for player_id in [0, 1] {
        world.events.push(SimEvent::CivBonusTriggered {
            tick: world.tick,
            player_id,
            title: "rebate".into(),
            detail: "training".into(),
            x: Some(15000),
            y: Some(15000),
        });
    }
    let still_hidden = observe(&mut runner, &[]);
    assert_eq!(remembered(&still_hidden, building), Some(&building_memory));
    let mut visible_events = Vec::new();
    runner.take_events(&mut visible_events);
    assert!(!visible_events.iter().any(|event| matches!(event,
        SimEvent::BuildingCompleted { entity_id, .. } if *entity_id == building)));
    assert!(
        !visible_events
            .iter()
            .any(|event| matches!(event, SimEvent::MercenariesHired { .. }))
    );
    let rebate_seats: Vec<_> = visible_events
        .iter()
        .filter_map(|event| match event {
            SimEvent::CivBonusTriggered { player_id, .. } => Some(*player_id),
            _ => None,
        })
        .collect();
    assert_eq!(rebate_seats, [0]);

    let seen_again = observe(&mut runner, &[building_tile]);
    let live = seen_again
        .entities
        .iter()
        .find(|actor| actor.id == building)
        .unwrap();
    assert_eq!(live.build_permille, Some(750));
    assert!(remembered(&seen_again, building).is_none());

    let hidden_again = observe(&mut runner, &[]);
    let latest = remembered(&hidden_again, building).unwrap();
    let world = runner.engine.world_mut();
    assert!(world.entities.remove(building).is_some());
    assert!(world.entities.remove(resource).is_some());
    let destroyed = observe(&mut runner, &[]);
    assert_eq!(remembered(&destroyed, building), Some(latest));
    assert_eq!(remembered(&destroyed, resource), Some(&resource_memory));

    let empty_tiles = observe(&mut runner, &[building_tile, resource_tile]);
    for id in [building, resource] {
        assert!(remembered(&empty_tiles, id).is_none());
        assert!(!empty_tiles.entities.iter().any(|actor| actor.id == id));
    }
}
