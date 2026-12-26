use super::*;
use crate::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig},
};
use empire_contracts::generated::{AgeId, RevealMode, RulesetId};
use serde_json::{Value, json};
use std::sync::Arc;

mod shortage;

fn rules() -> crate::regiments::RegimentRules {
    crate::regiments::RegimentRules::from_registry(
        &ContentRegistry::from_json(include_bytes!(
            "../../../../../empire-client/src/host/registry.generated.json"
        ))
        .unwrap(),
    )
    .unwrap()
}

fn muster_engine(civ: &str, placements: Value) -> Engine {
    let mut fixture: Value =
        serde_json::from_str(include_str!("../../../economy/fixtures/settlement.json")).unwrap();
    let mut config: MatchConfig = serde_json::from_value(fixture["config"].take()).unwrap();
    config.players[0].civ_id = civ.into();
    config.ruleset = Some(RulesetId::DesktopV1);
    config.reveal_mode = Some(RevealMode::Visible);
    config.map.player_starts.clear();
    config.map.placements = serde_json::from_value(placements).unwrap();
    let registry = ContentRegistry::from_json(include_bytes!(
        "../../../../../empire-client/src/host/registry.generated.json"
    ))
    .unwrap();
    Engine::new(Arc::new(registry), config).unwrap()
}

fn muster_view(civ: &str, building: &str) -> PlayerView {
    let engine = muster_engine(
        civ,
        json!([
            {"defId":building,"ownerId":0,"tileX":9,"tileY":9}
        ]),
    );
    let mut view = engine.world().desktop_player_view(0).unwrap();
    view.age = AgeId::Imperial;
    view.population_cap = 50;
    view.resources.food = 1_000;
    view.resources.gold = 1_000;
    view.resources.wood = 1_000;
    view
}

#[test]
fn emergency_call_uses_only_available_residents_and_a_permitted_militia() {
    for (civ, can_draft) in [("steppe_khanate", true), ("crescent_sultanate", false)] {
        let mut engine = muster_engine(
            civ,
            json!([
                {"defId":"town_center","ownerId":0,"tileX":9,"tileY":9},
                {"defId":"villager","ownerId":0,"tileX":4,"tileY":3},
                {"defId":"villager","ownerId":0,"tileX":4,"tileY":4},
                {"defId":"villager","ownerId":0,"tileX":18,"tileY":5}
            ]),
        );
        engine.add_system(crate::economy::EconomySystem::default());
        engine.step(&[SimCommand::Garrison {
            player_id: 0,
            queued: None,
            building_id: 1,
            entity_ids: vec![2, 3],
        }]);
        let mut view = engine.world().desktop_player_view(0).unwrap();
        assert_eq!(
            view.desktop_city.as_ref().unwrap().seeking_shelter,
            BTreeSet::from([2, 3])
        );
        let order = emergency_militia(&view, &[]);
        assert_eq!(order.is_some(), can_draft);
        view.own_entities.retain(|e| e.id != 4);
        assert!(emergency_militia(&view, &[]).is_none());
        if let Some(order) = order {
            engine.step(&[order]);
            let residents = engine.world().residents.as_ref().unwrap();
            assert!(residents.entity_view(4).draft_group_id.is_some());
            for id in [2, 3] {
                assert!(residents.entity_view(id).draft_group_id.is_none());
            }
        }
    }
}

#[test]
fn opposite_musters_rotate_the_entire_barracks_on_the_same_seat() {
    let north = muster_view("aegis_kingdom", "town_center");
    let mut south = north.clone();
    for actor in &mut south.own_entities {
        actor.x = south.map_width * 1000 - actor.x;
        actor.y = south.map_height * 1000 - actor.y;
    }
    let muster = |view: &PlayerView| {
        let SimCommand::Build {
            building_def_id,
            tile_x,
            tile_y,
            ..
        } = mobilize(view, Gaps::default, 16, &[], None, false).unwrap()
        else {
            panic!("a bare town must build a producer")
        };
        (building_def_id, tile_x, tile_y)
    };
    let (id, x, y) = muster(&north);
    let (other, u, v) = muster(&south);
    assert_eq!(id, other);
    let size = &north.resolved_defs[&id].footprint;
    assert_eq!(u + x + size.tiles_x.unwrap(), north.map_width);
    assert_eq!(v + y + size.tiles_y.unwrap(), north.map_height);
}

#[test]
fn a_spent_saga_uses_an_affordable_fighter_instead_of_repeating_a_rejected_hero() {
    let mut view = muster_view("frostwolf_jarldom", "mead_hall");
    let city = view.desktop_city.as_mut().unwrap();
    let fame = city.rules.as_ref().unwrap().fame.as_ref().unwrap();
    let hero = fame.hero_def_id.clone();
    let cost = fame.hero_fame_cost;
    let balance = city.mechanics.as_mut().unwrap().fame.as_mut().unwrap();
    balance.earned = 3 * cost;
    balance.balance = cost - 1;
    assert!(matches!(
        mobilize(&view, Gaps::default, 16, &[], None, false),
        Some(SimCommand::Train { unit_def_id, .. }) if unit_def_id != hero
    ));
    let city = view.desktop_city.as_mut().unwrap();
    city.mechanics
        .as_mut()
        .unwrap()
        .fame
        .as_mut()
        .unwrap()
        .balance = cost;
    assert!(matches!(
        mobilize(&view, Gaps::default, 16, &[], None, false),
        Some(SimCommand::Train { unit_def_id, .. }) if unit_def_id == hero
    ));
    let already_spent = SimCommand::Reinforce {
        player_id: 0,
        regiment_id: 1,
        queued: None,
    };
    assert!(mobilize(&view, Gaps::default, 16, &[already_spent], None, false).is_none());
}

#[test]
fn a_funded_siege_prefers_a_ranged_engine_over_a_single_blast() {
    let mut view = muster_view("aegis_kingdom", "castle");
    assert!(matches!(
        muster_siege(&view, &[], None),
        Some(SimCommand::Train { unit_def_id, .. }) if unit_def_id == "trebuchet"
    ));
    view.resources.wood = 0;
    assert!(matches!(
        muster_siege(&view, &[], None),
        Some(SimCommand::Train { unit_def_id, .. }) if unit_def_id == "petard"
    ));
}

#[test]
fn a_second_engine_requires_a_visible_fort_and_an_escort_and_respects_the_queue() {
    use empire_contracts::generated::{ProductionQueueItemView, ProductionQueueItemViewKind};
    let mut view = muster_view("aegis_kingdom", "castle");
    let mut actor = view.own_entities[0].clone();
    actor.owner_id = 1;
    actor.id = 901;
    view.visible_enemies = vec![actor.clone()];
    actor.owner_id = 0;
    actor.id = 902;
    actor.def_id = "trebuchet".into();
    view.own_entities.push(actor.clone());
    assert!(muster_siege(&view, &[], Some(1)).is_none());
    for id in 903..911 {
        let mut escort = actor.clone();
        escort.id = id;
        escort.def_id = "militia".into();
        view.own_entities.push(escort);
    }
    assert!(muster_siege(&view, &[], None).is_none());
    assert!(muster_siege(&view, &[], Some(1)).is_some());
    view.visible_enemies.clear();
    assert!(muster_siege(&view, &[], Some(1)).is_none());
    let mut fort = view.own_entities[0].clone();
    fort.owner_id = 1;
    fort.id = 901;
    view.visible_enemies.push(fort);
    actor.id = 911;
    actor.def_id = "siege_workshop".into();
    actor.production_queue.push(ProductionQueueItemView {
        kind: ProductionQueueItemViewKind::Unit,
        id: "battering_ram".into(),
        branch_id: None,
        progress_ticks: 1,
        total_ticks: 20,
    });
    view.own_entities.push(actor);
    assert!(muster_siege(&view, &[], Some(1)).is_none());
    let last = view.own_entities.last_mut().unwrap();
    last.production_queue.clear();
    last.def_id = "battering_ram".into();
    assert!(muster_siege(&view, &[], Some(1)).is_none());
}

#[test]
fn the_siege_quote_checks_delivered_armaments_not_just_wood_and_gold() {
    let mut view = muster_view("ironforge_guild", "guild_armory");
    assert!(muster_siege(&view, &[], None).is_none());
    let city = view.desktop_city.as_mut().unwrap();
    let chain = city.rules.as_ref().unwrap().chain.as_ref().unwrap();
    let cost = chain
        .unit_costs
        .iter()
        .find(|c| c.id == "organ_gun")
        .unwrap();
    city.mechanics
        .as_mut()
        .unwrap()
        .chain
        .as_mut()
        .unwrap()
        .arms = cost.arms;
    assert!(matches!(
        muster_siege(&view, &[], None),
        Some(SimCommand::Train { unit_def_id, .. }) if unit_def_id == "organ_gun"
    ));
}

#[test]
fn a_visible_lance_changes_the_bill_but_does_not_buy_a_partial_file() {
    let mut view = muster_view("steppe_khanate", "barracks");
    let policy = rules();
    let quote = |view: &PlayerView| {
        let Some(SimCommand::Train { unit_def_id, .. }) =
            mobilize(view, || Gaps::survey(view, &policy), 20, &[], None, false)
        else {
            panic!("expected an affordable fighter")
        };
        unit_def_id
    };
    let ordinary = quote(&view);
    assert_ne!(ordinary, "spearman");
    let mut rider = view.own_entities[0].clone();
    rider.owner_id = 1;
    rider.def_id = "knight".into();
    for id in 80..84 {
        rider.id = id;
        view.visible_enemies.push(rider.clone());
    }
    let cost = crate::regiments::regiment_cost(&view.resolved_defs["spearman"]).unwrap();
    view.resources.food = cost.food;
    view.resources.wood = cost.wood;
    assert_eq!(quote(&view), "spearman");
    view.resources.wood -= 1;
    assert_ne!(quote(&view), "spearman");
    view.resources.wood += 1;
    view.population_cap = view.population + 7;
    assert_ne!(quote(&view), "spearman");
    view.population_cap = 50;
    for id in 84..88 {
        let mut sentry = rider.clone();
        sentry.id = id;
        sentry.owner_id = 0;
        sentry.def_id = "spearman".into();
        view.own_entities.push(sentry);
    }
    assert_eq!(quote(&view), ordinary);
    view.own_entities.truncate(1);
    view.visible_enemies.clear();
    assert_eq!(quote(&view), ordinary);
}

#[test]
fn a_galley_does_not_hold_a_land_post_or_call_for_a_dock_in_a_meadow() {
    let engine = muster_engine(
        "crescent_sultanate",
        json!([
            {"defId":"town_center","ownerId":0,"tileX":10,"tileY":9},
            {"defId":"oasis_well","ownerId":0,"tileX":8,"tileY":9},
            {"defId":"market","ownerId":0,"tileX":4,"tileY":5}
        ]),
    );
    let mut view = engine.world().desktop_player_view(0).unwrap();
    view.age = AgeId::Imperial;
    view.resources.wood = 2500;
    view.resources.stone = 2500;
    view.resources.gold = 2500;
    view.population_cap = 80;
    let ask = |v: &PlayerView| mobilize(v, Gaps::default, 16, &[], None, false);
    let Some(SimCommand::Build {
        building_def_id, ..
    }) = ask(&view)
    else {
        panic!("with a well and an open training ground a land company can be raised");
    };
    assert!(!tagged(&view, &building_def_id, "naval"));
    // Losing every land hall option should yield no land order, not a dry dock.
    let mut city = view.desktop_city.take().unwrap();
    city.available.retain(|id| tagged(&view, id, "naval"));
    view.desktop_city = Some(city);
    assert!(ask(&view).is_none());
}

#[test]
fn timber_and_the_hired_company_cannot_spend_the_same_coin() {
    use crate::desktop_ai::coordinator::receipts;
    use empire_contracts::generated::{ResourceType, SimCommandMarketTradeAction};
    let mut view = muster_view("crescent_sultanate", "market");
    let city = view.desktop_city.as_ref().unwrap();
    let board = city.mechanics.as_ref().unwrap().mercenary.as_ref().unwrap();
    let offer = &board.offers[0];
    let bid = SimCommand::MarketTrade {
        player_id: 0,
        queued: None,
        action: SimCommandMarketTradeAction::Buy,
        amount: 100,
        resource: ResourceType::Wood,
    };
    let hire = SimCommand::HireMercenaries {
        player_id: 0,
        queued: None,
        building_id: 1,
        round: board.round,
        offer_id: offer.id.clone(),
    };
    let both = city.order_cost(&bid).unwrap().gold + offer.gold_cost;
    let mut orders = vec![bid.clone(), hire.clone()];
    let rules = rules();
    let mut military = crate::desktop_ai::military::Controller::default();
    view.resources.gold = both - 1;
    receipts::reconcile(&view, &rules, &mut military, &mut orders);
    assert_eq!(orders, [bid]);
    orders.push(hire);
    view.resources.gold += 1;
    receipts::reconcile(&view, &rules, &mut military, &mut orders);
    assert_eq!(orders.len(), 2);
}

#[test]
fn a_local_watch_needs_two_real_threats_spares_six_workers_and_disbands_on_the_all_clear() {
    use super::super::{levy::Watch, objective_tests::enemy};
    let mut engine = muster_engine(
        "steppe_khanate",
        json!([
            {"defId":"town_center","ownerId":0,"tileX":9,"tileY":9},
            {"defId":"villager","ownerId":0,"tileX":7,"tileY":8},
            {"defId":"villager","ownerId":0,"tileX":7,"tileY":9},
            {"defId":"villager","ownerId":0,"tileX":4,"tileY":4},
            {"defId":"villager","ownerId":0,"tileX":17,"tileY":6},
            {"defId":"villager","ownerId":0,"tileX":17,"tileY":7},
            {"defId":"villager","ownerId":0,"tileX":17,"tileY":8},
            {"defId":"villager","ownerId":0,"tileX":17,"tileY":9},
            {"defId":"villager","ownerId":0,"tileX":17,"tileY":10}
        ]),
    );
    engine.add_system(crate::economy::EconomySystem::default());
    let mut view = engine.world().desktop_player_view(0).unwrap();
    view.treaty_remaining_ticks = 0;
    let mut rival = enemy(1, None);
    rival.team = view.team + 1;
    view.other_players = vec![rival];
    let mut hostile = view.own_entities[1].clone();
    hostile.def_id = "militia".into();
    hostile.owner_id = 1;
    hostile.id = 900;
    let mut watch = Watch::default();
    let mut orders = Vec::new();
    let mut next = 0;
    view.visible_enemies.push(hostile.clone());
    watch.review(&view, &mut orders, &mut next);
    assert!(orders.is_empty());
    hostile.id = 901;
    view.visible_enemies.push(hostile);
    view.other_players[0].has_truce = true;
    watch.review(&view, &mut orders, &mut next);
    assert!(orders.is_empty());
    view.other_players[0].has_truce = false;
    let mut poor = view.clone();
    poor.own_entities.pop();
    watch.review(&poor, &mut orders, &mut next);
    assert!(orders.is_empty());
    // Two en route to safety and four inside are civilians, not recruits.
    let mut sheltered = view.clone();
    sheltered.own_entities.retain(|e| e.id <= 5);
    let city = sheltered.desktop_city.as_mut().unwrap();
    city.seeking_shelter.extend([4, 5]);
    city.city.resident_counts.sheltered = 6;
    let mut guard = Watch::default();
    guard.review(&sheltered, &mut Vec::new(), &mut 0);
    assert_eq!(guard.members(), &BTreeSet::from([2, 3]));
    watch.review(&view, &mut orders, &mut next);
    assert!(matches!(orders.as_slice(), [SimCommand::Draft { .. }]));
    engine.step(&orders);
    orders.clear();
    let mut safe = engine.world().desktop_player_view(0).unwrap();
    assert_eq!(safe.desktop_city.as_ref().unwrap().levies.len(), 2);
    watch.review(&safe, &mut orders, &mut next);
    assert!(orders.is_empty());
    safe.tick += 20 * empire_contracts::generated::SIM_TPS;
    watch.review(&safe, &mut orders, &mut next);
    assert!(matches!(orders.as_slice(), [SimCommand::Disband { .. }]));
    engine.step(&orders);
    let after = engine.world().desktop_player_view(0).unwrap();
    assert!(after.desktop_city.as_ref().unwrap().levies.is_empty());
    assert_eq!(
        after
            .own_entities
            .iter()
            .filter(|e| e.def_id == "villager")
            .count(),
        8
    );
}

#[test]
fn a_chapter_house_can_answer_visible_spears_without_an_extra_range() {
    use crate::desktop_ai::{difficulty::Profile, military::recruitment};
    use empire_contracts::generated::AIDifficulty;
    let mut engine = muster_engine(
        "aegis_kingdom",
        json!([{"defId":"chapter_house","ownerId":0,"tileX":9,"tileY":9}]),
    );
    engine.install_gameplay_systems();
    engine.world_mut().players.get_mut(&0).unwrap().age = AgeId::Castle;
    let mut view = engine.world().desktop_player_view(0).unwrap();
    view.population_cap = 50;
    view.resources.food = 1_000;
    view.resources.wood = 1_000;
    view.resources.gold = 1_000;
    view.desktop_recruits = recruitment::observe(engine.world(), &view);
    let policy = rules();
    let quote = |view: &PlayerView| {
        recruitment::train(view, &policy, Profile::for_level(AIDifficulty::Standard))
    };
    let mut enemy = view.own_entities[0].clone();
    enemy.owner_id = 1;
    enemy.id = 80;
    enemy.def_id = "spearman".into();
    view.visible_enemies.push(enemy);
    assert!(
        matches!(quote(&view), Some(SimCommand::Train { unit_def_id, .. }) if unit_def_id == "archer")
    );
    view.visible_enemies[0].def_id = "scout_cavalry".into();
    assert!(
        matches!(quote(&view), Some(SimCommand::Train { unit_def_id, .. }) if unit_def_id == "knight")
    );
}
