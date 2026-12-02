use std::sync::Arc;

use crate::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig},
};
use empire_contracts::generated::{AgeId, CombatStance, RegimentView, RulesetId, SimCommand};
use serde_json::{Value, json};

pub(super) fn barracks_fixture_for(configure: impl FnOnce(&mut MatchConfig)) -> (Engine, u32) {
    let mut fixture: Value =
        serde_json::from_str(include_str!("../economy/fixtures/settlement.json")).unwrap();
    let catalogue: Value = serde_json::from_str(include_str!("../ai/fixtures/pure.json")).unwrap();
    let entities = fixture["registry"]["entities"].as_array_mut().unwrap();
    entities.extend(
        catalogue["definitions"]
            .as_array()
            .unwrap()
            .iter()
            .filter(|d| {
                matches!(
                    d["id"].as_str(),
                    Some("barracks" | "spearman" | "lumber_camp" | "mining_camp" | "militia")
                )
            })
            .cloned(),
    );
    // The AI fixture omits population costs. A spearman in the playable pack uses one slot.
    let spearman = entities
        .iter_mut()
        .find(|def| def["id"] == "spearman")
        .unwrap();
    spearman["populationCost"] = 1.into();
    let registry =
        ContentRegistry::from_json(&serde_json::to_vec(&fixture["registry"]).unwrap()).unwrap();
    let mut config: MatchConfig = serde_json::from_value(fixture["config"].take()).unwrap();
    config.ruleset = Some(RulesetId::DesktopV1);
    config.starting_age = Some(AgeId::Feudal);
    config.map.placements.retain(|p| p.def_id == "town_center");
    config.map.placements.push(
        serde_json::from_value(json!({
            "defId": "barracks", "ownerId": 0, "tileX": 10, "tileY": 8
        }))
        .unwrap(),
    );
    configure(&mut config);
    let mut engine = Engine::new(Arc::new(registry), config).unwrap();
    engine.install_gameplay_systems();
    let barracks = engine
        .world()
        .entities
        .iter()
        .find(|e| e.def_id == "barracks")
        .unwrap()
        .id;
    let stock = &mut engine.world_mut().players.get_mut(&0).unwrap().resources;
    stock.food = 1000;
    stock.wood = 1000;
    (engine, barracks)
}

fn supplies(engine: &Engine) -> (i32, i32) {
    let stock = &engine.world().players[&0].resources;
    (stock.food, stock.wood)
}

fn roster(engine: &Engine) -> RegimentView {
    let [regiment]: [RegimentView; 1] =
        engine.player_view(0).unwrap().regiments.try_into().unwrap();
    regiment
}

#[test]
fn training_refunds_the_whole_regiment_and_reinforcement_buys_only_missing_members() {
    let (mut engine, camp) = barracks_fixture_for(|_| {});
    let starting_population = engine.world().players[&0].population;
    let train = SimCommand::Train {
        player_id: 0,
        queued: None,
        building_id: camp,
        unit_def_id: "spearman".into(),
        count: 1,
    };
    engine.step(std::slice::from_ref(&train));
    assert_eq!(supplies(&engine), (720, 800)); // eight spears, each 35 food and 25 wood
    engine.step(&[SimCommand::CancelTrain {
        player_id: 0,
        queued: None,
        building_id: camp,
        queue_index: 0,
    }]);
    assert_eq!(supplies(&engine), (1000, 1000));
    assert!(
        engine
            .world()
            .entities
            .get(camp)
            .unwrap()
            .production_queue
            .is_empty()
    );

    engine.world_mut().flags.instant_build = true;
    engine.step(&[train]);
    let group = roster(&engine);
    assert_eq!(
        (group.def_id.as_str(), group.size, group.members.len()),
        ("spearman", 8, 8)
    );
    assert_eq!(supplies(&engine), (720, 800));
    assert_eq!(
        engine.world().players[&0].population,
        starting_population + 8
    );
    engine.step(&[SimCommand::SetStance {
        player_id: 0,
        queued: None,
        entity_ids: vec![group.members[2] as u32],
        stance: CombatStance::StandGround,
    }]);
    assert!(
        group
            .members
            .iter()
            .all(|&id| engine.world().entities.get(id as u32).unwrap().stance
                == CombatStance::StandGround)
    );

    let lost = &group.members[..2];
    engine.step(&[SimCommand::DebugKillEntities {
        player_id: 0,
        queued: None,
        entity_ids: lost.iter().map(|&id| id as u32).collect(),
    }]);
    assert_eq!(roster(&engine).members, group.members[2..]);
    assert_eq!(
        engine.world().players[&0].population,
        starting_population + 6
    );
    let reinforce = SimCommand::Reinforce {
        player_id: 0,
        queued: None,
        regiment_id: group.id,
    };
    engine.step(std::slice::from_ref(&reinforce));
    let restored = roster(&engine);
    assert_eq!((restored.id, restored.members.len()), (group.id, 8));
    assert_eq!(
        engine.world().players[&0].population,
        starting_population + 8
    );
    assert!(
        group.members[2..]
            .iter()
            .all(|id| restored.members.contains(id))
    );
    assert!(lost.iter().all(|id| !restored.members.contains(id)));
    assert_eq!(supplies(&engine), (650, 750)); // just the two replacements
    engine.step(&[reinforce]);
    assert_eq!(supplies(&engine), (650, 750));
    assert_eq!(roster(&engine).members, restored.members);
}
