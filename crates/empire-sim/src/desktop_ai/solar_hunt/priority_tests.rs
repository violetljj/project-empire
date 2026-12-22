//! Arbitration at the real field/campaign boundary; no world ticks needed.
#[path = "landing_tests.rs"]
mod landing_tests;
use super::super::hegemony::Controller;
use super::{BOARDING_RETRY, Campaign, PlayerView, SimCommand, Vec2i};
use crate::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig},
};
use empire_contracts::generated::{
    CombatStance, DesktopHudCaptive, DesktopHudCaptiveStatus, EntityActionState, RevealMode,
    RulesetId,
};
use serde_json::{Value, json};
use std::{collections::BTreeSet, sync::Arc};

fn scene(mechanic: &str, troop: &str, facility: &str) -> (PlayerView, [u32; 3], u32) {
    let pack: Value = serde_json::from_slice(include_bytes!(
        "../../../../../packages/data/src/packs/desktop/content.json"
    ))
    .unwrap();
    let rules = pack["triggers"]
        .as_array()
        .unwrap()
        .iter()
        .flat_map(|t| t["actions"].as_array().unwrap())
        .find(|a| a["type"] == "civilization_mechanics")
        .unwrap();
    let (civ, _) = rules["params"]["civilizations"]
        .as_object()
        .unwrap()
        .iter()
        .find(|(_, d)| !d["mechanics"][mechanic].is_null())
        .unwrap();
    let mut f: Value =
        serde_json::from_str(include_str!("../../economy/fixtures/settlement.json")).unwrap();
    let mut config: MatchConfig = serde_json::from_value(f["config"].take()).unwrap();
    config.ruleset = Some(RulesetId::DesktopV1);
    config.reveal_mode = Some(RevealMode::Visible);
    config.players[0].civ_id.clone_from(civ);
    config.map.placements = serde_json::from_value(json!([
        {"defId":"town_center","ownerId":0,"tileX":4,"tileY":5},
        {"defId":facility,"ownerId":0,"tileX":14,"tileY":5},
        {"defId":troop,"ownerId":0,"tileX":10,"tileY":11},
        {"defId":troop,"ownerId":0,"tileX":11,"tileY":11},
        {"defId":troop,"ownerId":0,"tileX":12,"tileY":11}
    ]))
    .unwrap();
    let registry = ContentRegistry::from_json(include_bytes!(
        "../../../../empire-client/src/host/registry.generated.json"
    ))
    .unwrap();
    let engine = Engine::new(Arc::new(registry), config).unwrap();
    let mut view = engine.world().desktop_player_view(0).unwrap();
    view.military_delegated = true;
    view.tick = 1200;
    let ids: Vec<_> = view
        .own_entities
        .iter()
        .filter(|e| e.def_id == troop)
        .map(|e| e.id)
        .collect();
    let facility = view
        .own_entities
        .iter()
        .find(|e| e.def_id == facility)
        .unwrap()
        .id;
    (view, ids.try_into().unwrap(), facility)
}

fn field(ids: &[u32]) -> Controller {
    serde_json::from_value(json!({"army":{"claimed":ids}})).unwrap()
}

#[path = "truce_tests.rs"]
mod truce_tests;

fn stop(ids: &[u32]) -> SimCommand {
    SimCommand::Stop {
        player_id: 0,
        queued: None,
        entity_ids: ids.to_vec(),
    }
}

#[test]
fn a_hidden_camp_expires_and_observing_the_vacant_tile_clears_it_sooner() {
    let (mut view, _, _) = scene("capture", "eagle_scout", "sun_pyramid");
    let mut enemy = view
        .own_entities
        .iter()
        .find(|e| e.def_id == "sun_pyramid")
        .unwrap()
        .clone();
    enemy.owner_id = 1;
    let cell = (enemy.y.div_euclid(1000) * view.map_width + enemy.x.div_euclid(1000)) as usize;
    view.visible_enemies = vec![enemy];
    let mut raid = Campaign::default();
    view.tick = 1234;
    raid.refresh_position(&view);
    assert!(raid.enemy_position.is_some());
    view.visible_enemies.clear();
    let mut empty = raid.clone();
    empty.refresh_position(&view);
    assert!(empty.enemy_position.is_none());
    let mut fog = view.fog.to_vec();
    fog[cell] = 1;
    view.fog = fog.into();
    view.tick += 89 * empire_contracts::generated::SIM_TPS;
    raid.refresh_position(&view);
    assert!(raid.enemy_position.is_some());
    view.tick += empire_contracts::generated::SIM_TPS;
    raid.refresh_position(&view);
    assert!(raid.enemy_position.is_none());
}

#[test]
fn a_cart_intercept_and_quiet_post_survive_hunting_then_release_the_hunters() {
    let (mut view, [a, b, c], _) = scene("capture", "eagle_scout", "sun_pyramid");
    let mut prey = view
        .own_entities
        .iter()
        .find(|e| e.id == c)
        .unwrap()
        .clone();
    prey.id = 901;
    prey.owner_id = 1;
    let mut cart = prey.clone();
    cart.id = 902;
    cart.def_id = "trade_cart".into();
    cart.action = EntityActionState::Trading;
    view.visible_enemies = vec![prey, cart];

    let intercept = SimCommand::AttackTarget {
        player_id: 0,
        queued: None,
        entity_ids: vec![a],
        target_entity_id: 902,
    };
    let mut orders = vec![intercept.clone(), stop(&[b, c])];
    let mut campaign = Campaign::default();
    let mut issued = BTreeSet::from([a, b, c]); // the hand-back ledger is not a campaign
    let protected = field(&[a]).field_claims(&view, &orders);
    campaign.orders(&view, &mut orders, &mut issued, false, &protected);
    assert_eq!(orders[0], intercept);
    assert!(
        matches!(&orders[1], SimCommand::AttackTarget { entity_ids, target_entity_id: 901, .. }
        if entity_ids == &[b, c])
    );
    assert_eq!(campaign.claimed, BTreeSet::from([b, c]));

    // No fresh command from the post, and no hunt review. A new field claim
    // still invalidates the old hunt before the latter filters a stop.
    view.tick += 12;
    let city = view.desktop_city.take();
    let mut orders = vec![stop(&[b, c])];
    let protected = field(&[b]).field_claims(&view, &orders);
    campaign.orders(&view, &mut orders, &mut issued, false, &protected);
    assert_eq!(orders, vec![stop(&[b])]);
    assert!(!campaign.claimed.contains(&b));

    view.desktop_city = city;
    view.tick += 96;
    let mut orders = Vec::new();
    campaign.orders(&view, &mut orders, &mut issued, false, &BTreeSet::new());
    assert_eq!(campaign.claimed, BTreeSet::from([a, b, c]));
    assert!(
        matches!(orders.as_slice(), [SimCommand::AttackTarget { entity_ids, .. }]
        if entity_ids == &[a, b, c])
    );
}

#[test]
fn the_first_hunt_finishes_a_close_capture_before_chasing_a_distant_worker() {
    let (mut view, [a, _, _], _) = scene("capture", "eagle_scout", "sun_pyramid");
    let mut prey = view
        .own_entities
        .iter()
        .find(|e| e.id == a)
        .unwrap()
        .clone();
    prey.id = 901;
    prey.owner_id = 1;
    let mut worker = prey.clone();
    worker.id = 902;
    worker.def_id = "villager".into();
    worker.x += 10_000;
    view.visible_enemies = vec![worker, prey];
    let mut orders = Vec::new();
    let mut raid = Campaign::default();
    raid.orders(
        &view,
        &mut orders,
        &mut BTreeSet::new(),
        false,
        &BTreeSet::new(),
    );
    assert!(matches!(
        orders.as_slice(),
        [SimCommand::AttackTarget {
            target_entity_id: 901,
            ..
        }]
    ));
    assert_eq!(raid.next_review, view.tick + 48);
}

#[test]
fn the_first_hunt_can_reach_beyond_the_local_patrol_only_with_a_free_party() {
    let (mut view, [a, b, c], altar) = scene("capture", "eagle_scout", "sun_pyramid");
    let shrine = view
        .own_entities
        .iter_mut()
        .find(|e| e.id == altar)
        .unwrap();
    shrine.x = 2_500;
    shrine.y = 2_500;
    let mut prey = view
        .own_entities
        .iter()
        .find(|e| e.id == a)
        .unwrap()
        .clone();
    prey.id = 901;
    prey.owner_id = 1;
    prey.x = 21_500;
    prey.y = 21_500;
    view.visible_enemies = vec![prey];
    let raid = |view: &PlayerView, reserved: BTreeSet<u32>| {
        let mut commands = vec![];
        Campaign::default().orders(view, &mut commands, &mut BTreeSet::new(), false, &reserved);
        commands.into_iter().find_map(|order| match order {
            SimCommand::AttackTarget {
                entity_ids,
                target_entity_id: 901,
                ..
            } => Some(entity_ids),
            _ => None,
        })
    };
    assert_eq!(raid(&view, BTreeSet::from([b])), None);
    assert_eq!(raid(&view, BTreeSet::new()), Some(vec![a, b, c]));

    let hud = view
        .desktop_city
        .as_mut()
        .unwrap()
        .mechanics
        .as_mut()
        .unwrap();
    hud.captives = Some(vec![DesktopHudCaptive {
        entity_id: 900,
        former_owner_id: 1,
        target_entity_id: None,
        building_id: Some(altar),
        status: DesktopHudCaptiveStatus::Held,
    }]);
    assert_eq!(raid(&view, BTreeSet::new()), None);
}

#[test]
fn an_actual_captive_travels_but_its_screen_cannot_strip_the_flag() {
    let (mut view, [escort, flag, free], _) = scene("capture", "eagle_scout", "sun_pyramid");
    let hud = view
        .desktop_city
        .as_mut()
        .unwrap()
        .mechanics
        .as_mut()
        .unwrap();
    hud.captives = Some(vec![DesktopHudCaptive {
        entity_id: 900,
        former_owner_id: 1,
        target_entity_id: Some(escort),
        building_id: None,
        status: DesktopHudCaptiveStatus::Escorting,
    }]);
    let mut campaign = Campaign::default();
    let mut transport = BTreeSet::new();
    campaign.reserve_transit(&view, &mut transport);
    assert_eq!(transport, BTreeSet::from([escort]));
    let mut orders = vec![stop(&[flag, free])];
    let field = field(&[flag]).field_claims(&view, &orders);
    campaign.orders(&view, &mut orders, &mut BTreeSet::new(), false, &field);
    assert_eq!(orders[0], stop(&[flag]));
    assert!(
        matches!(&orders[1], SimCommand::Guard { entity_ids, target_entity_id, .. }
        if entity_ids == &[free] && *target_entity_id == escort)
    );
}

#[test]
fn ferry_keeps_a_live_crossing_but_not_the_sentinels_or_a_stale_rendezvous() {
    let (mut view, [sentinel, left, right], ship) =
        scene("landingBuff", "militia", "viking_longboat");
    let mut campaign = Campaign::default();
    let mut issued = BTreeSet::new();
    let mut orders = vec![stop(&[sentinel, left, right])];
    let protected = field(&[sentinel]).field_claims(&view, &orders);
    campaign.orders(&view, &mut orders, &mut issued, false, &protected);
    assert_eq!(orders[0], stop(&[sentinel]));
    assert!(
        matches!(&orders[1], SimCommand::Garrison { entity_ids, building_id, .. }
        if *building_id == ship && entity_ids.len() == 2 && !entity_ids.contains(&sentinel))
    );
    let reserved = |campaign: &Campaign, view: &PlayerView| {
        let mut ids = BTreeSet::new();
        campaign.reserve_transit(view, &mut ids);
        ids
    };
    assert_eq!(
        reserved(&Campaign::default(), &view),
        BTreeSet::from([ship])
    );
    assert_eq!(
        reserved(&campaign, &view),
        BTreeSet::from([left, right, ship])
    );
    view.tick += BOARDING_RETRY + 1;
    assert_eq!(reserved(&campaign, &view), BTreeSet::from([ship]));
    view.own_entities
        .iter_mut()
        .find(|a| a.id == ship)
        .unwrap()
        .garrisoned_ids = vec![left];
    let mut orders = vec![stop(&[right])];
    campaign.orders(
        &view,
        &mut orders,
        &mut issued,
        false,
        &BTreeSet::from([sentinel, right]),
    );
    assert!(
        orders.iter().any(
            |o| matches!(o, SimCommand::Ungarrison { building_id, .. } if *building_id == ship)
        )
    );
    assert!(orders.contains(&stop(&[right])));
    assert_eq!(reserved(&campaign, &view), BTreeSet::from([left, ship]));
    view.own_entities
        .iter_mut()
        .find(|a| a.id == ship)
        .unwrap()
        .garrisoned_ids
        .clear();
    assert_eq!(reserved(&campaign, &view), BTreeSet::from([ship]));
}

#[test]
fn a_retired_flag_post_can_rejoin_the_shore_patrol_without_its_ship() {
    let (mut view, [flag, a, b], ship) = scene("landingBuff", "militia", "viking_longboat");
    view.own_entities.retain(|actor| actor.id != ship);
    let mut enemy = view
        .own_entities
        .iter()
        .find(|e| e.id == a)
        .unwrap()
        .clone();
    enemy.id = 901;
    enemy.owner_id = 1;
    view.visible_enemies = vec![enemy];
    let mut campaign = Campaign::default();
    let mut issued = BTreeSet::from([flag, a, b]);
    let mut orders = vec![stop(&[flag, a, b])];
    let active = field(&[flag]).field_claims(&view, &orders);
    campaign.orders(&view, &mut orders, &mut issued, false, &active);
    assert_eq!(orders[0], stop(&[flag]));
    assert_eq!(campaign.claimed, BTreeSet::from([a, b]));

    // The hand-back ledger still remembers the old post. With the post gone,
    // yesterday's sentry must be available for a genuine threat near the town.
    view.tick += 96;
    orders.clear();
    let released = Controller::default().field_claims(&view, &orders);
    campaign.orders(&view, &mut orders, &mut issued, false, &released);
    assert!(orders.iter().any(|order| matches!(order,
        SimCommand::AttackTarget { entity_ids, target_entity_id: 901, .. }
        if entity_ids.contains(&flag)
    )));
    view.military_delegated = false;
    let mut orders = vec![stop(&[flag, a, b])];
    campaign.orders(&view, &mut orders, &mut issued, false, &released);
    assert_eq!(orders, vec![stop(&[flag, a, b])]);
    assert!(campaign.claimed.is_empty());
}

#[test]
fn one_withdrawal_order_reserves_all_regiment_mates_not_nearby_free_hunters() {
    let (mut view, [a, b, c], _) = scene("capture", "eagle_scout", "sun_pyramid");
    view.regiments = vec![
        serde_json::from_value(json!({
            "id": 7, "defId": "militia", "archetype": "spear", "members": [a, b],
            "size": 2, "formation": "line", "stance": "aggressive", "state": "engaged",
            "center": {"x":10500, "y":11500}, "facing":0
        }))
        .unwrap(),
    ];
    let mut orders = vec![
        SimCommand::SetStance {
            player_id: 0,
            queued: None,
            entity_ids: vec![a],
            stance: CombatStance::NoAttack,
        },
        SimCommand::Move {
            player_id: 0,
            queued: None,
            entity_ids: vec![a, b, c],
            target: Vec2i { x: 5000, y: 6000 },
            formation: None,
            line_end: None,
            facing_milli_deg: None,
        },
    ];
    let field = Controller::default().field_claims(&view, &orders);
    assert_eq!(field, BTreeSet::from([a, b]));
    let mut campaign = Campaign::default();
    campaign.orders(&view, &mut orders, &mut BTreeSet::new(), false, &field);
    assert!(matches!(&orders[1], SimCommand::Move { entity_ids, .. } if entity_ids == &[a, b]));
    assert_eq!(campaign.claimed, BTreeSet::from([c]));
}
