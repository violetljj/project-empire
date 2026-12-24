use std::{collections::BTreeMap, sync::Arc};

use empire_contracts::generated::{RevealMode, RulesetId, SIM_TPS};
use serde_json::{Value, json};

use super::{Route, army::Task, objectives, strategy::Intent};
use crate::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig},
};

pub(super) fn district_scene() -> Engine {
    district_terrain(|_| {})
}

fn district_terrain(edit: impl FnOnce(&mut empire_contracts::generated::MapDocument)) -> Engine {
    let mut fixture: Value =
        serde_json::from_str(include_str!("../../economy/fixtures/settlement.json")).unwrap();
    let mut config: MatchConfig = serde_json::from_value(fixture["config"].take()).unwrap();
    config.ruleset = Some(RulesetId::DesktopV1);
    config.reveal_mode = Some(RevealMode::Visible);
    let map = &mut config.map;
    edit(map);
    map.placements = serde_json::from_value(json!([
        {"defId":"wild_boar","ownerId":-1,"tileX":18,"tileY":20},
        {"defId":"wild_boar","ownerId":-1,"tileX":16,"tileY":5},
        {"defId":"militia","ownerId":0,"tileX":16,"tileY":4}
    ]))
    .unwrap();
    map.player_starts = serde_json::from_value(json!([
        {"playerIndex":0,"tileX":3,"tileY":4}
    ]))
    .unwrap();
    let indices: Vec<_> = (0..map.height * map.width)
        .map(|i| i32::from(i % map.width >= 12))
        .collect();
    map.territory = Some(serde_json::from_value(json!({
        "tileRegionIndices":indices,
        "regions":[
            {"id":"home","name":"Home","captureTile":{"x":3,"y":4},"values":[{"kind":"core_resource","tile":{"x":3,"y":4}}]},
            {"id":"frontier","name":"Frontier","captureTile":{"x":16,"y":4},"values":[{"kind":"core_resource","tile":{"x":16,"y":4}}],
             "blockers":[{"kind":"wild_beasts","placementIndices":[0]}]}
        ]
    })).unwrap());
    let registry = ContentRegistry::from_json(include_bytes!(
        "../../../../empire-client/src/host/registry.generated.json"
    ))
    .unwrap();
    let mut engine = Engine::new(Arc::new(registry), config).unwrap();
    engine.world_mut().update_fog();
    engine
}

#[test]
fn clearing_a_district_targets_its_visible_blocker_not_other_hunt_or_the_marker() {
    let engine = district_scene();
    let world = engine.world();
    let view = world.player_view(0).unwrap();
    let blockers: Vec<_> = world.visible_region_blockers(0).collect();
    assert_eq!(blockers.len(), 1);
    assert!(
        view.discovered_resources
            .iter()
            .any(|hunter| hunter.id == blockers[0])
    );
    let target = |known: Option<&[u32]>| {
        objectives::target(
            &view,
            &[],
            Intent {
                route: Some(Route::Diplomacy),
                ..Intent::default()
            },
            &BTreeMap::new(),
            None,
            known,
            &[],
        )
        .map(|(task, _)| task)
    };
    assert_eq!(target(Some(&blockers)), Some(Task::Raid(blockers[0])));
    assert!(matches!(target(Some(&[])), Some(Task::Take { .. })));
    assert!(matches!(target(None), Some(Task::Take { .. })));
}

#[test]
fn diplomatic_seat_trades_only_across_two_secure_discovered_districts() {
    use empire_contracts::{
        generated::SimCommand,
        map::{MapEntityPlacement, TerrainType},
    };
    let mut engine = district_terrain(|map| {
        for y in 0..map.height {
            map.terrain[(y * map.width + 12) as usize] = if (8..=10).contains(&y) {
                TerrainType::ShallowWater
            } else {
                TerrainType::DeepWater
            };
        }
        map.bridges = Some(
            serde_json::from_value(json!([{
                 "id":"crossing", "style":"stone", "startTileX":11, "startTileY":15,
                 "endTileX":13, "endTileY":15, "widthTiles":1, "deckHeightOffset":0
            }]))
            .unwrap(),
        );
    });
    let mut add = |def: &str, owner, x| {
        engine
            .world_mut()
            .spawn_entity_at_tile(
                &MapEntityPlacement {
                    def_id: def.into(),
                    owner_id: owner,
                    tile_x: x,
                    tile_y: 8,
                    facing_milli_deg: 0,
                    footprint_tiles_x: None,
                    footprint_tiles_y: None,
                },
                true,
            )
            .unwrap()
    };
    let source = add("market", 0, 3);
    let cart = add("trade_cart", 0, 7);
    let partner = add("neutral_market", -1, 17);
    let builder = add("villager", 0, 8);
    let mut view = engine.world().desktop_player_view(0).unwrap();
    view.age = empire_contracts::generated::AgeId::Feudal;
    view.resources.wood = 1000;
    assert!(super::road::traversable(&view, 12, 8));
    assert!(super::road::traversable(&view, 12, 15));
    assert!(!super::road::traversable(&view, 12, 12));
    for region in view.regions.as_mut().unwrap() {
        region.controller_player_id = Some(0);
        region.owner_player_id = Some(0);
        region.occupied_value_permille = None;
    }
    let policy = super::Profiles::default().for_civilization(&view.civ_id);
    assert_eq!(policy.route, Route::Diplomacy);
    let mut orders = Vec::new();
    let mut routes = super::trade::Routes::default();
    let known = std::mem::take(&mut view.visible_objectives);
    routes.plan(&view, policy, None, &mut orders);
    assert!(orders.is_empty() && !routes.has_lane());
    view.visible_objectives = known;
    view.regions.as_mut().unwrap()[1].occupied_value_permille = Some(500);
    view.tick += 600;
    routes.plan(&view, policy, None, &mut orders);
    assert!(orders.is_empty() && !routes.has_lane());
    view.regions.as_mut().unwrap()[1].occupied_value_permille = None;
    view.tick += 600;
    let mut missing = view.clone();
    // The starting town supplies additional residents. Keep just one available
    // builder in the outpost case, so the order cannot name a phantom worker.
    missing
        .own_entities
        .retain(|e| e.id != source && (e.def_id != "villager" || e.id == builder));
    let mut outpost = super::trade::Routes::default();
    outpost.plan(&missing, policy, None, &mut orders);
    assert!(
        matches!(&orders[..],
            [SimCommand::Build { building_def_id, builder_ids, tile_x, .. }]
                if building_def_id == "market" && builder_ids == &[builder] && *tile_x + 3 <= 12
        ),
        "expected a home market, got {orders:?}"
    );
    orders.clear();
    routes.plan(&view, policy, None, &mut orders);
    assert!(matches!(&orders[..],
        [SimCommand::Trade { entity_ids, target_market_id, .. }]
            if entity_ids == &[cart] && *target_market_id == partner as i32
    ));
    assert!(
        !routes.in_service(&view),
        "a declined order must not claim guards"
    );
    engine.install_gameplay_systems();
    engine.step(&orders);
    view.own_entities = engine.world().player_view(0).unwrap().own_entities;
    assert!(routes.in_service(&view));
    // The opponent now starts a faster economic clock. The commercial
    // planner is no longer prioritised; a working road still has sentries.
    {
        use super::army::{Field, Orders};
        use empire_contracts::generated::EntityActionState;
        let mut alarm = view.clone();
        let mut soldier = alarm
            .own_entities
            .iter()
            .find(|e| e.def_id == "militia")
            .unwrap()
            .clone();
        // The opening scout is already beside the home flag and has a lower
        // ID. Isolate the two sentries and the spare, not just the militia.
        alarm.own_entities.retain(|e| !super::soldier(&view, e));
        alarm.regiments.clear();
        soldier.regiment_id = None;
        soldier.action = EntityActionState::Idle;
        for (id, x, y) in [
            (70001, 3500, 4500),
            (70002, 16500, 4500),
            (70003, 16500, 18500),
        ] {
            soldier.id = id;
            soldier.x = x;
            soldier.y = y;
            alarm.own_entities.push(soldier.clone());
        }
        assert!(routes.in_service(&alarm));
        let mut commander = Orders::default();
        commander.decide(
            &alarm,
            &engine.world().regiments.as_ref().unwrap().rules,
            Intent {
                route: Some(Route::Economy),
                rival: Some(1),
                intercept: true,
                ..Intent::default()
            },
            true,
            &routes,
            Field {
                blockers: None,
                reserved: &Default::default(),
                reserve_columns: 1,
                coordinated: false,
                trade_priority: false,
            },
        );
        assert!(commander.claimed().contains(&70001));
        assert!(commander.claimed().contains(&70002));
    }
    view.regions.as_mut().unwrap()[1].controller_player_id = None;
    assert!(!routes.in_service(&view));
}

pub(super) fn enemy(id: i32, overlord_id: Option<i32>) -> crate::engine::PublicSeat {
    use empire_contracts::generated::{AgeId, DiplomaticStance};
    crate::engine::PublicSeat {
        player_id: id,
        team: id,
        civ_id: String::new(),
        age: AgeId::Castle,
        defeated: false,
        score: 0,
        war_weariness: 0,
        overlord_id,
        our_stance: DiplomaticStance::Enemy,
        their_stance: DiplomaticStance::Enemy,
        has_truce: false,
        power: 100,
    }
}

#[test]
fn commercial_alarm_only_chases_live_trade_not_idle_carts_or_arbitrary_flags() {
    use empire_contracts::generated::EntityActionState;
    let engine = district_scene();
    let mut view = engine.world().player_view(0).unwrap();
    view.other_players = vec![enemy(1, None), enemy(2, Some(1)), enemy(3, Some(2))];
    let frontier = &mut view.regions.as_mut().unwrap()[1];
    frontier.controller_player_id = Some(3);
    frontier.owner_player_id = Some(3);
    if let Some(capture) = &mut frontier.capture {
        capture.trade_guarded = Some(true); // Own route information, not the rival's.
    }
    let mut cart = view.own_entities[0].clone();
    cart.id = 80000;
    cart.def_id = "trade_cart".into();
    cart.owner_id = 3;
    cart.action = EntityActionState::Idle;
    cart.is_complete = true;
    let mut market = cart.clone();
    market.id += 1;
    market.def_id = "market".into();
    view.visible_enemies = vec![cart.clone()];
    let objective = |view: &crate::engine::PlayerView, route| {
        objectives::target(
            view,
            &[],
            Intent {
                route: Some(route),
                rival: Some(1),
                intercept: true,
                ..Intent::default()
            },
            &BTreeMap::new(),
            None,
            Some(&[]),
            &[],
        )
        .map(|(task, _)| task)
    };
    assert_eq!(objective(&view, Route::Economy), None);
    assert!(matches!(objective(&view, Route::Diplomacy),
        Some(Task::Take { region, .. }) if region == "frontier"));
    view.visible_enemies.push(market.clone());
    assert_eq!(
        objective(&view, Route::Economy),
        Some(Task::Raid(market.id))
    );
    view.visible_enemies[0].action = EntityActionState::Trading;
    assert_eq!(objective(&view, Route::Economy), Some(Task::Raid(cart.id)));
    view.other_players[0].has_truce = true;
    assert_eq!(objective(&view, Route::Economy), None);
    assert_eq!(objective(&view, Route::Diplomacy), None);
}

#[test]
fn a_recaptured_half_district_is_not_new_progress_or_a_reason_to_defer_siege() {
    use empire_contracts::generated::{AgeId, SIM_TPS};
    let engine = district_scene();
    let mut view = engine.world().player_view(0).unwrap();
    view.other_players = vec![enemy(1, None)];
    view.age = AgeId::Castle;
    view.diplomacy_locked = true;
    let policy = super::Profiles::default().for_civilization(&view.civ_id);
    view.tick = policy.mobilize_ticks;
    let troop = view
        .own_entities
        .iter()
        .find(|e| e.def_id == "militia")
        .unwrap()
        .clone();
    for id in 70000..70000 + u32::from(policy.campaign_units) {
        let mut e = troop.clone();
        e.id = id;
        view.own_entities.push(e);
    }
    let outpost = &mut view.regions.as_mut().unwrap()[1];
    outpost.controller_player_id = Some(1);
    outpost.owner_player_id = Some(view.player_id);
    let mut strategy = super::strategy::Strategy::default();
    let plan = |view: &mut crate::engine::PlayerView,
                strategy: &mut super::strategy::Strategy,
                control| {
        view.hegemony_progress
            .as_mut()
            .unwrap()
            .diplomacy
            .controlled_region_milli = Some(control);
        strategy.intent(view, policy, false, true)
    };
    let first = plan(&mut view, &mut strategy, 1500);
    assert_eq!(
        first.rival,
        Some(1),
        "a locked existing war can still be fought"
    );
    assert!(!strategy.breach_due(&view, first, policy));
    view.tick += policy.stalemate_ticks / 2;
    plan(&mut view, &mut strategy, 1000);
    view.tick = policy.mobilize_ticks + policy.stalemate_ticks;
    let repeated = plan(&mut view, &mut strategy, 1500);
    assert!(strategy.breach_due(&view, repeated, policy));
    view.tick = policy.mobilize_ticks + 20 * 60 * SIM_TPS;
    assert!(plan(&mut view, &mut strategy, 1500).stalled);
    assert!(!plan(&mut view, &mut strategy, 2000).stalled);
    view.other_players[0].has_truce = true;
    assert_eq!(plan(&mut view, &mut strategy, 2000).rival, None);
    assert!(!strategy.breach_due(&view, repeated, policy));
}

#[test]
fn unilateral_hostility_needs_an_answer_but_an_active_truce_is_binding() {
    use empire_contracts::generated::{DiplomaticStance, SIM_TPS, SimCommand};
    let engine = district_scene();
    let mut view = engine.world().player_view(0).unwrap();
    view.military_delegated = true;
    view.diplomacy_locked = false;
    view.other_players = vec![enemy(1, None)];
    view.other_players[0].our_stance = DiplomaticStance::Neutral;
    let mut plan = super::strategy::Strategy::default();
    view.other_players[0].has_truce = true;
    assert!(plan.declare(&view, 1, true, 1).is_none());
    view.other_players[0].has_truce = false;
    assert!(matches!(
        plan.declare(&view, 1, true, 1),
        Some(SimCommand::SetDiplomacy {
            target_player_id: 1,
            stance: DiplomaticStance::Enemy,
            ..
        })
    ));
    assert!(plan.declare(&view, 1, true, 1).is_none());
    view.other_players[0].our_stance = DiplomaticStance::Enemy;
    view.tick += 46 * SIM_TPS;
    assert!(plan.declare(&view, 1, true, 1).is_none());
}

#[test]
fn a_real_change_of_terms_or_a_new_war_reopens_talks_and_an_alarm_gets_a_reply() {
    use empire_contracts::generated::{
        DiplomaticOffer, SimCommand, SimCommandProposeTermsKind, TermsKind,
    };
    let engine = district_scene();
    let mut view = engine.world().player_view(0).unwrap();
    view.other_players = vec![enemy(1, None)];
    let policy = super::Profiles::default().for_civilization(&view.civ_id);
    let mut plan = super::strategy::Strategy::default();
    let demand = SimCommand::ProposeTerms {
        player_id: 0,
        target_player_id: 1,
        subject_id: 1,
        kind: SimCommandProposeTermsKind::Peace,
        queued: None,
    };
    assert!(plan.worth_retrying(&view, &demand));
    view.tick += 832;
    assert!(!plan.worth_retrying(&view, &demand));
    // Crossing a band can reopen talks eventually, not on the 40s retry.
    view.war_weariness = 60;
    assert!(!plan.worth_retrying(&view, &demand));
    view.tick += 120 * SIM_TPS;
    assert!(plan.worth_retrying(&view, &demand));
    view.tick += 100 * SIM_TPS;
    view.other_players[0].war_weariness = 100;
    assert!(!plan.worth_retrying(&view, &demand));
    let region = &mut view.regions.as_mut().unwrap()[1];
    region.owner_player_id = Some(0);
    region.controller_player_id = Some(1);
    assert!(
        plan.worth_retrying(&view, &demand),
        "peace can cede land in both directions"
    );
    view.other_players[0].has_truce = true;
    plan.intent(&view, policy, false, true);
    assert!(!plan.worth_retrying(&view, &demand));
    view.other_players[0].has_truce = false;
    assert!(plan.worth_retrying(&view, &demand));
    view.incoming_offers = vec![DiplomaticOffer {
        id: 7,
        from_player_id: 1,
        to_player_id: 0,
        subject_id: 1,
        kind: TermsKind::Peace,
        tribute: None,
        tribute_rate_pct: None,
        regional_terms: None,
        expires_tick: 2500,
    }];
    let reply = |view: &crate::engine::PlayerView| {
        let mut answer = SimCommand::RespondTerms {
            player_id: 0,
            queued: None,
            offer_id: 7,
            accept: true,
        };
        assert!(super::strategy::intercept_terms(view, 1, &mut answer));
        matches!(answer, SimCommand::RespondTerms { accept: true, .. })
    };
    assert!(!reply(&view));
    view.incoming_offers[0].kind = TermsKind::Vassalage;
    assert!(reply(&view));
}
