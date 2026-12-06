use std::sync::Arc;

use empire_contracts::generated::{AgeId, RulesetId, SimCommand, TerrainType};
use serde_json::{Value, json};

use crate::{
    content::ContentRegistry,
    economy::{EconomySystem, TileRect},
    engine::{Engine, MatchConfig, TickSystem},
    mechanics::influence,
};

fn fixture() -> Engine {
    let mut f: Value =
        serde_json::from_str(include_str!("../../economy/fixtures/settlement.json")).unwrap();
    let mut cfg: MatchConfig = serde_json::from_value(f["config"].take()).unwrap();
    cfg.ruleset = Some(RulesetId::DesktopV1);
    cfg.map
        .placements
        .retain(|p| matches!(p.def_id.as_str(), "town_center" | "market"));
    cfg.map.terrain.fill(TerrainType::Grass);
    cfg.map.terrain[(18 * cfg.map.width + 18) as usize] = TerrainType::ShallowWater;
    let reg = &mut f["registry"];
    let catalogue: Value =
        serde_json::from_str(include_str!("../../ai/fixtures/pure.json")).unwrap();
    let entities = reg["entities"].as_array_mut().unwrap();
    for id in ["lumber_camp", "mining_camp", "militia"] {
        let mut def = catalogue["definitions"]
            .as_array()
            .unwrap()
            .iter()
            .find(|def| def["id"] == id)
            .unwrap()
            .clone();
        if id == "militia" {
            def["populationCost"] = 1.into();
        }
        entities.push(def);
    }
    reg["civilizations"][0]["startingResources"]["gold"] = 1000.into();
    reg["civilizations"][0]["startingResources"]["food"] = 0.into();
    reg["ages"] = json!([{"id":"feudal","advanceTicks":50}]);
    let pool: Vec<_> = ["first", "second", "third", "fourth"]
        .iter()
        .map(|id| json!({"id":id, "goldCost":90, "units":[{"unitDefId":"militia","count":2}]}))
        .collect();
    reg["triggers"] = json!([{"actions":[{"type":"civilization_mechanics","params":{
        "civilizations":{(cfg.players[0].civ_id.clone()):{"mechanics":{
            "mercenary":{"marketDefId":"market","refreshTicks":4,"offerCount":3,"pool":pool},
            "ageProgress":{"transitions":[{"targetAge":"feudal","goldCost":500,
                "threshold":500,"sources":[{"kind":"gold","maxPoints":500}]}]},
            "influence":{"anchors":[{"buildingDefId":"mill","radiusTiles":4}],
                "terrainAnchors":[{"terrain":"shallow_water","radiusTiles":2}],
                "exemptBuildingDefIds":["mill"]}
        }}}
    }}]}]);
    let registry = ContentRegistry::from_json(&serde_json::to_vec(reg).unwrap()).unwrap();
    let mut e = Engine::new(Arc::new(registry), cfg).unwrap();
    e.add_system(EconomySystem::default());
    e
}

fn building(e: &Engine, def: &str) -> u32 {
    e.world()
        .entities
        .iter()
        .find(|e| e.def_id == def)
        .unwrap()
        .id
}

#[test]
fn rotation_purchase_is_atomic_not_queued_and_replays() {
    let mut a = fixture();
    let mut b = fixture();
    let market = building(&a, "market");
    let initial = super::hud(a.world(), 0).unwrap();
    assert_eq!(initial.offers.len(), 3);
    assert_eq!(initial.ticks_until_refresh, 4);
    let buy = SimCommand::HireMercenaries {
        player_id: 0,
        building_id: market,
        queued: None,
        round: initial.round,
        offer_id: initial.offers[0].id.clone(),
    };
    for e in [&mut a, &mut b] {
        let population = e.world().players[&0].population;
        let gold = e.world().players[&0].resources.gold;
        e.step(std::slice::from_ref(&buy));
        assert_eq!(e.world().players[&0].population, population + 2);
        assert_eq!(e.world().players[&0].resources.gold, gold - 90);
        assert!(
            e.world()
                .entities
                .get(market)
                .unwrap()
                .production_queue
                .is_empty()
        );
        assert_eq!(super::hud(e.world(), 0).unwrap().offers.len(), 2);
        e.step(std::slice::from_ref(&buy));
        e.step(&[]);
        e.step(&[]);
        let refreshed = super::hud(e.world(), 0).unwrap();
        assert_eq!((refreshed.round, refreshed.ticks_until_refresh), (1, 4));
        assert_eq!(refreshed.offers.len(), 3);
        assert_ne!(refreshed.offers, initial.offers);
        e.step(std::slice::from_ref(&buy)); // expired order cannot buy a new rotation
        assert_eq!(e.world().players[&0].resources.gold, gold - 90);
    }
    assert_eq!(a.state_hash(), b.state_hash());
}

#[test]
fn lack_of_space_or_gold_leaves_the_offer_and_troops_untouched() {
    let mut e = fixture();
    let market = building(&e, "market");
    let quote = super::hud(e.world(), 0).unwrap();
    let id = &quote.offers[0].id;
    let troops = e.world().entities.iter().count();
    e.world_mut().players.get_mut(&0).unwrap().resources.gold = 89;
    assert_eq!(
        super::purchase(e.world_mut(), 0, market, id, 0),
        Err("insufficient_resources")
    );
    e.world_mut().players.get_mut(&0).unwrap().resources.gold = 90;
    let (width, height) = (e.world().map.width, e.world().map.height);
    e.world_mut()
        .nav
        .stamp_obstacle(0, 0, width, height, 1, None);
    assert_eq!(
        super::purchase(e.world_mut(), 0, market, id, 0),
        Err("no_spawn_space")
    );
    assert_eq!(super::hud(e.world(), 0).unwrap(), quote);
    assert_eq!(e.world().entities.iter().count(), troops);
    assert_eq!(e.world().players[&0].resources.gold, 90);
}

#[test]
fn water_must_reach_the_whole_footprint_and_wells_extend_the_boundary() {
    let mut e = fixture();
    let rect = |x, y, width| TileRect {
        x,
        y,
        width,
        height: 1,
    };
    assert!(influence::can_build(e.world(), 0, "house", rect(19, 18, 2)));
    assert!(!influence::can_build(
        e.world(),
        0,
        "house",
        rect(20, 18, 2)
    ));
    assert!(!influence::can_build(
        e.world(),
        0,
        "house",
        rect(20, 19, 1)
    ));
    assert!(influence::can_build(e.world(), 0, "mill", rect(10, 11, 2)));
    assert!(!influence::can_build(
        e.world(),
        0,
        "house",
        rect(10, 13, 1)
    ));
    let well =
        serde_json::from_value(json!({"defId":"mill","ownerId":0,"tileX":10,"tileY":11})).unwrap();
    let id = e.world_mut().spawn_entity_at_tile(&well, true).unwrap();
    assert!(influence::can_build(e.world(), 0, "house", rect(10, 13, 1)));
    e.world_mut().entities.get_mut(id).unwrap().hp = 0;
    assert!(!influence::can_build(
        e.world(),
        0,
        "house",
        rect(10, 13, 1)
    ));
}

#[test]
fn gold_purchase_completes_age_without_food_building_or_queue_prerequisites() {
    let mut e = fixture();
    let tc = building(&e, "town_center");
    let buy = SimCommand::AdvanceAge {
        player_id: 0,
        queued: None,
        building_id: tc,
        target_age: AgeId::Feudal,
        branch_id: None,
        landmark_tile: None,
        builder_ids: None,
    };
    let mut economy = EconomySystem::default();
    e.world_mut().players.get_mut(&0).unwrap().resources.gold = 499;
    economy.command(&buy, e.world_mut());
    assert_eq!(e.world().players[&0].age, AgeId::Dark);
    e.world_mut().players.get_mut(&0).unwrap().resources.gold = 520;
    economy.command(&buy, e.world_mut());
    economy.command(&buy, e.world_mut());
    let seat = &e.world().players[&0];
    assert_eq!(
        (seat.age, seat.resources.gold, seat.resources.food),
        (AgeId::Feudal, 20, 0)
    );
    assert!(
        e.world()
            .entities
            .get(tc)
            .unwrap()
            .production_queue
            .is_empty()
    );
}
