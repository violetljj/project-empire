use super::*;
use crate::{
    content::ContentRegistry,
    economy::EconomySystem,
    engine::{Engine, MatchConfig, TickSystem},
    mechanics::{self, landing},
};
use empire_contracts::{
    generated::{AgeId, SimCommand, TerrainType},
    map::MapEntityPlacement,
};
use serde_json::{Value, json};
use std::sync::Arc;

fn fixture() -> Engine {
    let mut f: Value =
        serde_json::from_str(include_str!("../../economy/fixtures/settlement.json")).unwrap();
    let mut cfg: MatchConfig = serde_json::from_value(f["config"].take()).unwrap();
    cfg.map.placements.clear();
    cfg.map.player_starts.clear();
    cfg.map.elevation.fill(0);
    for row in cfg.map.terrain.chunks_exact_mut(cfg.map.width as usize) {
        row[..5].fill(TerrainType::DeepWater);
        row[5..].fill(TerrainType::Grass);
    }
    let mut foe = cfg.players[0].clone();
    foe.player_id = 1;
    foe.team = 1;
    cfg.players.push(foe);
    let reg = &mut f["registry"];
    let catalog: Value = serde_json::from_str(include_str!("../../ai/fixtures/pure.json")).unwrap();
    for id in ["transport_ship", "militia"] {
        let d = catalog["definitions"]
            .as_array()
            .unwrap()
            .iter()
            .find(|d| d["id"] == id)
            .unwrap()
            .clone();
        reg["entities"].as_array_mut().unwrap().push(d);
    }
    reg["ages"] = json!([{"id":"feudal","advanceTicks":5}]);
    reg["triggers"] = json!([{"actions":[{"type":"civilization_mechanics","params":{"civilizations":{
        (cfg.players[0].civ_id.clone()):{"mechanics":{
            "fame":{"unitKillPoints":4,"buildingKillPoints":6,"raidPoints":2,"raidTargetTags":["house"],
                "raidCooldownTicks":50,"heroDeedPoints":3,"heroDefId":"villager","heroFameCost":10},
            "veterancy":{"unitTags":["military"],"thresholds":[1,2,3],"assistWindowTicks":20,"rankNames":["苍狼"]},
            "landingBuff":{"unitTags":["military"],"transportTags":["transport"],"durationTicks":200,
                "moveSpeedPct":15,"attackSpeedPct":25},
            "ageProgress":{"transitions":[{"targetAge":"feudal","threshold":10,"sources":[{"kind":"fame","maxPoints":10}]}]}
        }}
    }}}]}]);
    let registry = Arc::new(ContentRegistry::from_json(&serde_json::to_vec(reg).unwrap()).unwrap());
    let (_, mechanics) = mechanics::load(registry.clone(), &cfg.players).unwrap();
    let mut engine = Engine::new(registry, cfg).unwrap();
    engine.world_mut().mechanics = mechanics;
    engine
}

fn spawn(world: &mut World, def: &str, owner: i32, x: i32, y: i32) -> u32 {
    world
        .spawn_entity_at_tile(
            &MapEntityPlacement {
                def_id: def.into(),
                owner_id: owner,
                tile_x: x,
                tile_y: y,
                facing_milli_deg: 0,
                footprint_tiles_x: None,
                footprint_tiles_y: None,
            },
            true,
        )
        .unwrap()
}

fn impact(world: &mut World, source: u32, target: u32, damage: i32) {
    let mut frame = CombatFrame::default();
    frame.begin(world);
    let owner = world.entities.get(source).unwrap().owner_id;
    apply_impact(
        world,
        &mut frame,
        &mut Feedback::default(),
        ResolvedHit {
            target_id: target,
            source_id: Some(source),
            owner_id: owner,
            damage,
            bonus: 0,
            callout: None,
            projectile_source: None,
            shelter: false,
        },
    );
}

#[test]
fn real_impacts_credit_assists_and_raids_once_then_name_and_record_the_veteran() {
    let run = || {
        let mut engine = fixture();
        let world = engine.world_mut();
        let a = spawn(world, "militia", 0, 10, 8);
        let b = spawn(world, "militia", 0, 10, 9);
        let hero = spawn(world, "villager", 0, 10, 7);
        let house = spawn(world, "house", 1, 14, 5);
        impact(world, a, house, 1);
        impact(world, b, house, 1);
        let fame = mechanics::hud(world, 0).unwrap().fame.unwrap();
        assert_eq!((fame.earned, fame.raid_count), (2, 1));
        for _ in 0..3 {
            let target = spawn(world, "militia", 1, 14, 9);
            impact(world, a, target, 1);
            impact(world, a, target, 1);
            impact(world, b, target, 1);
            impact(world, hero, target, 1000);
        }
        let hud = mechanics::hud(world, 0).unwrap();
        assert_eq!(
            (
                hud.fame.as_ref().unwrap().earned,
                hud.fame.as_ref().unwrap().hero_deeds
            ),
            (23, 3)
        );
        let veterans = hud.veterans.unwrap();
        assert_eq!(veterans.len(), 2);
        assert!(
            veterans
                .iter()
                .all(|v| v.rank == 3 && v.participations == 3)
        );
        assert_ne!(veterans[0].name, veterans[1].name);
        let name = veterans[0].name.as_ref().unwrap();
        assert_eq!(world.entities.get(a).unwrap().kill_count, 0);
        world.kill_entity(a);
        let entries = engine.match_analytics().chronicle.unwrap();
        assert!(
            entries
                .iter()
                .any(|e| e.title.contains(name) && e.title.contains("受勋"))
        );
        assert!(
            entries
                .iter()
                .any(|e| e.title.contains(name) && e.title.contains("阵亡"))
        );
        engine.state_hash()
    };
    assert_eq!(run(), run());
}

#[test]
fn hero_queue_spends_and_refunds_balance_without_erasing_age_progress() {
    let mut engine = fixture();
    let world = engine.world_mut();
    let hall = spawn(world, "town_center", 0, 7, 3);
    let soldier = spawn(world, "militia", 0, 12, 9);
    let train = SimCommand::Train {
        player_id: 0,
        queued: None,
        building_id: hall,
        unit_def_id: "villager".into(),
        count: 2,
    };
    let mut economy = EconomySystem::default();
    economy.command(&train, world);
    assert!(
        world
            .entities
            .get(hall)
            .unwrap()
            .production_queue
            .is_empty()
    );
    for _ in 0..3 {
        let foe = spawn(world, "militia", 1, 14, 7);
        impact(world, soldier, foe, 1000);
    }
    economy.command(&train, world);
    assert_eq!(world.entities.get(hall).unwrap().production_queue.len(), 1);
    let hud = mechanics::hud(world, 0).unwrap();
    let fame = hud.fame.unwrap();
    assert_eq!((fame.earned, fame.balance), (12, 2));
    assert_eq!(hud.age_progress.unwrap().current, 10);
    economy.command(
        &SimCommand::CancelTrain {
            player_id: 0,
            queued: None,
            building_id: hall,
            queue_index: 0,
        },
        world,
    );
    assert_eq!(mechanics::hud(world, 0).unwrap().fame.unwrap().balance, 12);
    economy.command(
        &SimCommand::AdvanceAge {
            player_id: 0,
            queued: None,
            building_id: hall,
            target_age: AgeId::Feudal,
            branch_id: None,
            builder_ids: None,
            landmark_tile: None,
        },
        world,
    );
    assert_eq!(
        world.entities.get(hall).unwrap().production_queue[0].id,
        "feudal"
    );
}

#[test]
fn unloading_from_a_live_ship_boosts_only_passengers_for_exactly_the_declared_ticks() {
    let mut engine = fixture();
    let world = engine.world_mut();
    let ship = spawn(world, "transport_ship", 0, 4, 8);
    let soldier = spawn(world, "militia", 0, 4, 8);
    let bystander = spawn(world, "militia", 0, 8, 8);
    world
        .entities
        .get_mut(ship)
        .unwrap()
        .garrisoned_ids
        .push(soldier);
    world.entities.get_mut(soldier).unwrap().garrisoned_in_id = Some(ship);
    world.release_garrison(ship, None);
    assert!(
        world
            .entities
            .get(soldier)
            .unwrap()
            .garrisoned_in_id
            .is_none()
    );
    assert_eq!(landing::speeds(world, 0, soldier), (15, 25));
    assert_eq!(landing::speeds(world, 0, bystander), (0, 0));
    assert_eq!(mechanics::hud(world, 0).unwrap().landing_count, Some(1));
    world.tick += 199;
    assert_eq!(
        mechanics::hud(world, 0).unwrap().landing_buffs.unwrap()[0].remaining_ticks,
        1
    );
    world.tick += 1;
    assert_eq!(landing::speeds(world, 0, soldier), (0, 0));
    assert!(
        mechanics::hud(world, 0)
            .unwrap()
            .landing_buffs
            .unwrap()
            .is_empty()
    );
}
