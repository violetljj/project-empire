use super::*;
use crate::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig},
    mechanics::{district, fortification, network},
    regiments,
};
use empire_contracts::{
    generated::{AgeId, EntityKind, ResourceBundle, RevealMode, RulesetId, SimCommand},
    map::MapEntityPlacement,
};
use serde_json::{Value, json};
use std::sync::Arc;

fn fixture() -> Engine {
    let mut base: Value =
        serde_json::from_str(include_str!("../../economy/fixtures/settlement.json")).unwrap();
    let mut cfg: MatchConfig = serde_json::from_value(base["config"].take()).unwrap();
    cfg.ruleset = Some(RulesetId::DesktopV1);
    cfg.reveal_mode = Some(RevealMode::Visible);
    cfg.map.placements.clear();
    let seat = cfg.players[0].clone();
    for id in 1..3 {
        let mut other = seat.clone();
        other.player_id = id;
        other.team = id;
        other.is_ai = true;
        cfg.players.push(other);
    }
    // Real housing remains valid when the levy recomputes population and after restoring a save.
    for (owner, x, y) in [(0, 17, 3), (1, 2, 18), (2, 18, 18)] {
        cfg.map.placements.push(MapEntityPlacement {
            def_id: "town_center".into(),
            owner_id: owner,
            tile_x: x,
            tile_y: y,
            footprint_tiles_x: None,
            footprint_tiles_y: None,
            facing_milli_deg: 0,
        });
    }
    let reg = &mut base["registry"];
    let catalogue: Value =
        serde_json::from_str(include_str!("../../ai/fixtures/pure.json")).unwrap();
    let defs = reg["entities"].as_array_mut().unwrap();
    for id in [
        "barracks",
        "militia",
        "spearman",
        "stone_wall",
        "lumber_camp",
        "mining_camp",
    ] {
        let mut d = catalogue["definitions"]
            .as_array()
            .unwrap()
            .iter()
            .find(|d| d["id"] == id)
            .unwrap()
            .clone();
        if d["kind"] == "unit" {
            d["populationCost"] = json!(1);
        }
        defs.push(d);
    }
    reg["triggers"] = json!([{"actions":[{"type":"civilization_mechanics","params":{"civilizations":{(seat.civ_id):{"mechanics":{
        "subvert":{"baseGold":10,"goldPerUnit":2,"valueBps":1000,"diplomaticGold":100,"truceTicks":600,"neutralBuildingTags":["market"],"mercenaryTags":["mercenary"]},
        "district":{"buildingDefIds":["barracks"],"unitDefId":"militia","unitCount":4,"radiusTiles":4,"costBps":5000,"outsideAttackBps":5000},
        "fortification":{"buildingTags":["wall"],"hpPctPerAge":30,"armorPerAge":2},
        "network":{"buildingTags":["house"],"linkRadiusTiles":6,"sharedVision":false,"visionPerNodeTiles":0,"tradeBonusPerNodeBps":0,"serviceRadiusTiles":4,"repairHpPerSecond":3,"trainingRefundBps":1000}
    }}}}}]}]);
    let registry = ContentRegistry::from_json(&serde_json::to_vec(reg).unwrap()).unwrap();
    let mut engine = Engine::new(Arc::new(registry), cfg).unwrap();
    // Subvert and LevyDistrict are dispatched by EconomySystem, not by the bare engine.
    engine.add_system(crate::economy::EconomySystem::default());
    for p in engine.world_mut().players.values_mut() {
        p.resources = ResourceBundle {
            food: 1000,
            wood: 1000,
            gold: 1000,
            stone: 1000,
        };
    }
    engine
}

fn spawn(w: &mut World, def: &str, owner: i32, x: i32, y: i32) -> u32 {
    w.spawn_entity_at_tile(
        &MapEntityPlacement {
            def_id: def.into(),
            owner_id: owner,
            tile_x: x,
            tile_y: y,
            footprint_tiles_x: None,
            footprint_tiles_y: None,
            facing_milli_deg: 0,
        },
        true,
    )
    .unwrap()
}

#[test]
fn cash_cannot_buy_a_wounded_solo_or_a_decorated_company() {
    let mut e = fixture();
    let w = e.world_mut();
    let a = spawn(w, "militia", 1, 8, 8);
    w.entities.get_mut(a).unwrap().hp = 1;
    assert_eq!(
        execute(w, 0, SubvertMode::Defect, Some(a), None, None),
        Err("invalid_subvert_target")
    );
    record_hires(w, &[a]);
    w.entities.get_mut(a).unwrap().veteran_rank = 1;
    assert_eq!(
        execute(w, 0, SubvertMode::Defect, Some(a), None, None),
        Err("invalid_subvert_target")
    );
    let post = spawn(w, "barracks", 1, 10, 10);
    assert_eq!(regiments::spawn_trained(w, post, 1, "spearman"), Some(true));
    let group = w
        .regiments
        .as_ref()
        .unwrap()
        .groups
        .values()
        .next()
        .unwrap()
        .clone();
    let unit = group.members[0];
    for &id in group.members.iter().skip(group.members.len().div_ceil(2)) {
        w.entities.get_mut(id).unwrap().hp = 0;
    }
    assert_eq!(
        execute(w, 0, SubvertMode::Defect, Some(unit), None, None),
        Err("invalid_subvert_target")
    );
    let hero = group.members[1];
    w.entities.get_mut(hero).unwrap().kill_count = 4;
    remember_honors(w);
    w.entities.get_mut(hero).unwrap().hp = 0;
    assert_eq!(
        execute(w, 0, SubvertMode::Defect, Some(unit), None, None),
        Err("invalid_subvert_target")
    );
    assert_eq!(w.players[&0].resources.gold, 1000);
    // This second, unadorned company really did lose over half its members.
    assert_eq!(regiments::spawn_trained(w, post, 1, "spearman"), Some(true));
    let second = w
        .regiments
        .as_ref()
        .unwrap()
        .groups
        .values()
        .last()
        .unwrap()
        .clone();
    for &id in second.members.iter().skip(1) {
        w.entities.get_mut(id).unwrap().hp = 0;
    }
    execute(
        w,
        0,
        SubvertMode::Defect,
        Some(second.members[0]),
        None,
        None,
    )
    .unwrap();
    assert_eq!(w.entities.get(second.members[0]).unwrap().owner_id, 0);
    assert_eq!(w.regiments.as_ref().unwrap().groups[&second.id].owner, 0);
}

#[test]
fn truce_blocks_both_directions_for_exactly_thirty_seconds_and_quotes_are_visible() {
    let mut engine = fixture();
    let w = engine.world_mut();
    let unit = spawn(w, "militia", 1, 11, 7);
    let own = spawn(w, "militia", 0, 9, 7);
    let market = spawn(w, "market", -1, 7, 17);
    assert!(
        hud(w, 0)
            .unwrap()
            .quotes
            .iter()
            .any(|q| q.mode == SubvertMode::RecruitBuilding && q.target_entity_id == Some(market))
    );
    let cost = hud(w, 0)
        .unwrap()
        .quotes
        .iter()
        .find(|q| q.mode == SubvertMode::Truce && q.target_entity_id == Some(unit))
        .unwrap()
        .gold_cost;
    w.players.get_mut(&0).unwrap().resources.gold = cost - 1;
    assert_eq!(
        execute(w, 0, SubvertMode::Truce, Some(unit), None, None),
        Err("insufficient_resources")
    );
    w.players.get_mut(&0).unwrap().resources.gold = 500;
    execute(w, 0, SubvertMode::Truce, Some(unit), None, None).unwrap();
    assert_eq!(w.players[&0].resources.gold, 500 - cost);
    w.tick += 599;
    assert!(prevents_hit(w, Some(unit), 1, own) && prevents_hit(w, Some(own), 0, unit));
    w.tick += 1;
    assert!(!prevents_hit(w, Some(unit), 1, own));
    let before = w.players[&0].resources.gold;
    w.fog = crate::rules::FogOfWar::new(w.map.width, w.map.height, RevealMode::Normal);
    assert!(
        hud(w, 0)
            .unwrap()
            .quotes
            .iter()
            .all(|q| q.target_entity_id.is_none())
    );
    assert!(execute(w, 0, SubvertMode::RecruitBuilding, Some(market), None, None).is_err());
    assert_eq!(w.players[&0].resources.gold, before);
}

#[test]
fn political_quotes_only_buy_ai_relationships_and_real_commands_change_them() {
    let mut e = fixture();
    let w = e.world_mut();
    crate::rules::set_realm_stance(w, 1, 2, DiplomaticStance::Ally, true, 0);
    w.players.get_mut(&1).unwrap().is_ai = false;
    assert!(execute(w, 0, SubvertMode::BuyAlly, None, Some(1), Some(2)).is_err());
    w.players.get_mut(&1).unwrap().is_ai = true;
    execute(w, 0, SubvertMode::BuyAlly, None, Some(1), Some(2)).unwrap();
    assert!(w.mutually_allied(0, 1));
    assert!(!w.mutually_allied(1, 2));
    w.players.get_mut(&1).unwrap().overlord_id = Some(2);
    execute(w, 0, SubvertMode::FreeVassal, None, Some(1), Some(2)).unwrap();
    assert_eq!(w.players[&1].overlord_id, None);
    assert_eq!(w.players[&1].stance(2), DiplomaticStance::Enemy);
}

#[test]
fn local_levy_pays_half_once_and_loses_field_strength_beyond_the_exact_radius() {
    let mut e = fixture();
    let post = spawn(e.world_mut(), "barracks", 0, 5, 4);
    let order = SimCommand::LevyDistrict {
        player_id: 0,
        queued: None,
        building_id: post,
    };
    let cost = district::hud(e.world(), 0).unwrap()[0].cost.clone();
    assert_eq!((cost.food, cost.gold), (120, 40));
    e.step(std::slice::from_ref(&order));
    let group = district::hud(e.world(), 0).unwrap()[0].clone();
    assert_eq!(group.entity_ids.len(), 4);
    let w = e.world_mut();
    let id = group.entity_ids[0];
    let site = w.entities.get(post).unwrap();
    let (x, y) = (site.x, site.y);
    let soldier = w.entities.get_mut(id).unwrap();
    soldier.x = x + 4000;
    soldier.y = y;
    assert_eq!(district::scale_damage(w, Some(id), 20), 20);
    w.entities.get_mut(id).unwrap().x += 1;
    assert_eq!(district::scale_damage(w, Some(id), 20), 10);
    e.step(&[order]);
    assert_eq!(district::count(e.world(), 0), Some(1));
    assert_eq!(
        (
            e.world().players[&0].resources.food,
            e.world().players[&0].resources.gold
        ),
        (880, 960)
    );
}

#[test]
fn existing_and_future_walls_share_free_tiers_and_connected_cisterns_repair_and_refund() {
    let mut e = fixture();
    let w = e.world_mut();
    let wall = spawn(w, "stone_wall", 0, 8, 8);
    let before = w.entities.get(wall).unwrap().max_hp;
    w.set_age(0, AgeId::Feudal).unwrap();
    let next = w.entities.get(wall).unwrap().max_hp;
    assert!(next > before);
    assert_eq!(fortification::tier(w, 0), Some(1));
    let later = spawn(w, "stone_wall", 0, 9, 8);
    assert_eq!(w.entities.get(later).unwrap().max_hp, next);
    w.rebuild_resolved_defs(0).unwrap();
    assert_eq!(w.entities.get(later).unwrap().max_hp, next);
    let def = w.definition(0, "stone_wall").unwrap();
    assert_eq!(def.kind, EntityKind::Building);
    let home = spawn(w, "house", 0, 6, 4);
    let partner = spawn(w, "house", 0, 10, 4);
    let hp = w.entities.get(home).unwrap().hp;
    w.entities.get_mut(home).unwrap().hp -= 15;
    w.tick = 20;
    network::service(w);
    assert_eq!(w.entities.get(home).unwrap().hp, hp - 12);
    let price = ResourceBundle {
        food: 80,
        wood: 0,
        gold: 20,
        stone: 0,
    };
    network::training_refund(w, 0, home, &price);
    assert_eq!(w.players[&0].resources.food, 1008);
    w.entities.remove(partner);
    w.building_topology_version += 1;
    w.tick = 40;
    network::service(w);
    network::training_refund(w, 0, home, &price);
    assert_eq!(w.entities.get(home).unwrap().hp, hp - 12);
    assert_eq!(w.players[&0].resources.food, 1008);
}

#[test]
fn saved_levies_and_bribed_units_replay_each_standard_command_once() {
    let mut live = fixture();
    let district = spawn(live.world_mut(), "barracks", 0, 3, 4);
    let soldier = spawn(live.world_mut(), "militia", 1, 13, 12);
    let market = spawn(live.world_mut(), "market", -1, 16, 15);
    let levy = SimCommand::LevyDistrict {
        player_id: 0,
        queued: None,
        building_id: district,
    };
    let pay = |mode, target| SimCommand::Subvert {
        player_id: 0,
        queued: None,
        mode,
        target_entity_id: Some(target),
        target_player_id: None,
        patron_player_id: None,
    };
    live.step(&[levy, pay(SubvertMode::Truce, soldier)]);
    assert_eq!(hud(live.world(), 0).unwrap().uses, 1);
    let mut restored =
        Engine::from_save(live.world().registry.clone(), live.capture_save().unwrap()).unwrap();
    for game in [&mut live, &mut restored] {
        game.step(&[
            pay(SubvertMode::RecruitBuilding, market),
            pay(SubvertMode::RecruitBuilding, market),
        ]);
        assert_eq!(hud(game.world(), 0).unwrap().uses, 2);
        assert_eq!(game.world().entities.get(market).unwrap().owner_id, 0);
        assert!(pacified(game.world(), soldier));
        assert_eq!(super::super::district::count(game.world(), 0), Some(1));
    }
    assert_eq!(live.state_hash(), restored.state_hash());
}

#[test]
fn audit_i_p1_17_defection_cannot_overfill_population() {
    let mut engine = fixture();
    let w = engine.world_mut();
    let camp = spawn(w, "barracks", 1, 10, 10);
    assert_eq!(regiments::spawn_trained(w, camp, 1, "spearman"), Some(true));
    let group = w
        .regiments
        .as_ref()
        .unwrap()
        .groups
        .values()
        .next()
        .unwrap()
        .clone();
    for &id in group.members.iter().skip(1) {
        w.entities.get_mut(id).unwrap().hp = 0;
    }
    let id = group.members[0];
    let seat = w.players.get_mut(&0).unwrap();
    let cap = seat.population_cap;
    seat.population_cap = seat.population;
    assert!(execute(w, 0, SubvertMode::Defect, Some(id), None, None).is_err());
    assert_eq!(w.entities.get(id).unwrap().owner_id, 1);
    w.players.get_mut(&0).unwrap().population_cap = cap;
    execute(w, 0, SubvertMode::Defect, Some(id), None, None).unwrap();
    assert_eq!(w.entities.get(id).unwrap().owner_id, 0);
}
