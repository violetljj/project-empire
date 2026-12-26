use super::*;
use crate::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig},
    mechanics::{patent, rail, refit},
};
use empire_contracts::generated::{
    AgeId, DesktopHudRailStatus as Status, MapEntityPlacement, RevealMode, RulesetId, SimCommand,
    TerrainType,
};
use serde_json::{Value, json};
use std::sync::Arc;

fn fixture() -> Engine {
    let f: Value =
        serde_json::from_str(include_str!("../../economy/fixtures/settlement.json")).unwrap();
    let mut cfg: MatchConfig = serde_json::from_value(f["config"].clone()).unwrap();
    cfg.ruleset = Some(RulesetId::DesktopV1);
    cfg.reveal_mode = Some(RevealMode::Visible);
    cfg.map.terrain.fill(TerrainType::Grass);
    cfg.map.elevation.fill(0);
    cfg.map.placements.clear();
    cfg.map.player_starts.clear();
    let mut opponent = cfg.players[0].clone();
    opponent.player_id = 1;
    opponent.team = 1;
    cfg.players.push(opponent);
    let mut r: Value = serde_json::from_slice(include_bytes!(
        "../../../../empire-client/src/host/registry.generated.json"
    ))
    .unwrap();
    let entities = r["entities"].as_array_mut().unwrap();
    let mut track = entities
        .iter()
        .find(|e| e["id"] == "house")
        .unwrap()
        .clone();
    track["id"] = json!("fixture_track");
    track["footprint"]["tilesX"] = 1.into();
    track["footprint"]["tilesY"] = 1.into();
    track["footprint"]["blocksMovement"] = false.into();
    entities.push(track);
    let mut cart = entities
        .iter()
        .find(|e| e["id"] == "militia")
        .unwrap()
        .clone();
    cart["id"] = json!("fixture_cart");
    cart["populationCost"] = 0.into();
    cart["footprint"]["radiusMilli"] = 440.into();
    cart.as_object_mut().unwrap().remove("combat");
    cart["tags"] = json!(["unit"]);
    entities.push(cart);
    let tech = r["techs"]
        .as_array()
        .unwrap()
        .iter()
        .find(|t| t["age"] == "dark")
        .unwrap()["id"]
        .clone();
    r["triggers"] = json!([{"actions":[{"type":"civilization_mechanics","params":{"civilizations":{
        (cfg.players[0].civ_id.clone()):{"mechanics":{
            "chain":{"foundryDefId":"market","armoryDefId":"barracks","orePerBatch":2,"woodPerBatch":3,"armsPerBatch":3,"batchTicks":10,"adjacencyBonusBps":2500,"unitCosts":[{"id":"militia","arms":2}],"techCosts":[{"id":tech,"arms":3}]},
            "rail":{"trackDefId":"fixture_track","cartDefId":"fixture_cart","mineDefIds":["stone_mine"],"cargoCapacity":6,"linkRadiusTiles":1},
            "patent":{"pointsPerTech":4,"bonusPerPriorTech":2},"ageProgress":{"transitions":[{"targetAge":"feudal","threshold":4,"sources":[{"kind":"patent","maxPoints":4}]}]},
            "refit":{"armoryDefId":"barracks","recipes":[{"fromDefId":"militia","toDefId":"spearman","arms":2,"resources":{"wood":1}}]}
        }}
    }}}]}]);
    let reg = ContentRegistry::from_json(&serde_json::to_vec(&r).unwrap()).unwrap();
    let mut e = Engine::new(Arc::new(reg), cfg).unwrap();
    place(e.world_mut(), "town_center", 0, 2, 15);
    place(e.world_mut(), "town_center", 1, 19, 18);
    e.world_mut().recompute_populations();
    e
}
fn place(w: &mut World, id: &str, owner: i32, x: i32, y: i32) -> u32 {
    w.spawn_entity_at_tile(
        &MapEntityPlacement {
            def_id: id.into(),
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
fn final_batches_and_delivered_stock_survive_their_local_link_being_cut() {
    let mut e = fixture();
    e.install_gameplay_systems();
    let w = e.world_mut();
    let f = place(w, "market", 0, 4, 6);
    // Market is 3 by 3, and the barracks shares its west edge.
    place(w, "barracks", 0, 1, 6);
    let first = place(w, "fixture_track", 0, 7, 7);
    let middle = place(w, "fixture_track", 0, 8, 7);
    let last = place(w, "fixture_track", 0, 9, 7);
    let mine = place(w, "stone_mine", -1, 10, 7);
    let start = w.entities.get(mine).unwrap().resource_remaining.unwrap();
    let taken = w.players[&0].population;
    for _ in 0..650 {
        e.step(&[]);
        if hud(e.world(), 0).unwrap().delivered >= 3 {
            break;
        }
    }
    let w = e.world_mut();
    let observed = hud(w, 0).unwrap();
    assert!(
        observed.delivered >= 3,
        "{observed:?} {:?}",
        rail::hud(w, 0)
    );
    assert!(w.entities.get(mine).unwrap().resource_remaining.unwrap() < start);
    let line = &rail::hud(w, 0).unwrap()[0];
    assert_eq!(line.building_id, f);
    assert_eq!(line.entity_ids, vec![first, middle, last]);
    assert_eq!(w.players[&0].population, taken);
    let before = w.entities.get(mine).unwrap().resource_remaining;
    w.kill_entity(middle);
    for _ in 0..140 {
        e.step(&[]);
    }
    assert!(balance(e.world(), 0) >= observed.delivered);
    assert_eq!(rail::hud(e.world(), 0).unwrap()[0].status, Status::NoTrack);
    assert_eq!(
        e.world().entities.get(mine).unwrap().resource_remaining,
        before
    );
    let w = e.world_mut();
    place(w, "fixture_track", 0, 8, 7);
    let mut restored =
        Engine::from_save(e.world().registry.clone(), e.capture_save().unwrap()).unwrap();
    for _ in 0..140 {
        e.step(&[]);
        restored.step(&[]);
    }
    assert_eq!(e.state_hash(), restored.state_hash());
    assert!(e.world().entities.get(mine).unwrap().resource_remaining < before);
}

#[test]
fn unlocks_patents_once_per_research_and_pays_once_per_queued_age() {
    let mut e = fixture();
    e.install_gameplay_systems();
    let w = e.world_mut();
    let tc = place(w, "town_center", 0, 2, 2);
    // On a map without regions, a desktop TC cannot train residents and isn't an
    // army: both seats need live forces to remain eligible to issue later commands.
    place(w, "militia", 0, 3, 13);
    place(w, "militia", 1, 20, 17);
    patent::complete(w, 0, "technology_a");
    patent::complete(w, 0, "technology_a");
    patent::complete(w, 0, "technology_b");
    assert_eq!(
        (patent::balance(w, 0), patent::hud(w, 0).unwrap().researched),
        (10, 2)
    );
    let advance = SimCommand::AdvanceAge {
        player_id: 0,
        queued: None,
        building_id: tc,
        target_age: AgeId::Feudal,
        branch_id: None,
        landmark_tile: None,
        builder_ids: None,
    };
    e.step(&[advance.clone(), advance]);
    assert_eq!(patent::balance(e.world(), 0), 6);
    assert!(!e.world().players[&0].defeated);
    let producer = e.world().entities.get(tc).unwrap();
    assert_eq!(producer.production_queue.len(), 1);
    assert_eq!(producer.production_queue[0].kind, Kind::Age);
    assert_eq!(producer.production_payments[0].as_ref().unwrap().0, 0);
    let cancel = SimCommand::CancelTrain {
        player_id: 0,
        queued: None,
        building_id: tc,
        queue_index: 0,
    };
    e.step(&[cancel.clone(), cancel]);
    assert_eq!(patent::balance(e.world(), 0), 10);
    assert!(
        e.world()
            .entities
            .get(tc)
            .unwrap()
            .production_queue
            .is_empty()
    );
}

#[test]
fn support_hammers_speed_only_an_adjacent_furnace_and_never_receive_arms() {
    let mut e = fixture();
    let w = e.world_mut();
    let forge = place(w, "market", 0, 6, 6);
    let near = place(w, "rail_hammer", 0, 9, 6);
    place(w, "rail_hammer", 0, 4, 4); // Corner contact only.
    place(w, "rail_hammer", 1, 4, 7);
    let frame = |w: &World| {
        let shops = workshops(w, 0, rule(w, 0).unwrap());
        neighbors(shops.iter().find(|s| s.id == forge).unwrap(), &shops)
    };
    assert_eq!(frame(w), (1, false));
    w.entities.get_mut(near).unwrap().is_complete = false;
    assert_eq!(frame(w), (0, false));
    w.entities.get_mut(near).unwrap().is_complete = true;
    place(w, "barracks", 0, 6, 9);
    assert_eq!(frame(w), (2, true));
}

#[test]
fn foundry_hud_projects_its_live_inputs_and_only_actual_delivery_neighbors() {
    use empire_contracts::generated::DesktopHudFoundryStatus as FurnaceStatus;
    let mut e = fixture();
    let w = e.world_mut();
    let site = place(w, "market", 0, 6, 6);
    let armory = place(w, "barracks", 0, 3, 6);
    w.entities.get_mut(armory).unwrap().is_complete = false;
    let view = |w: &World| hud(w, 0).unwrap().foundries.remove(0);
    w.players.get_mut(&0).unwrap().resources.wood = 0;
    assert_eq!(view(w).status, FurnaceStatus::WaitingOre);
    assert!(!view(w).connected_armory);
    ore(w, site, 0, 2);
    assert_eq!(view(w).status, FurnaceStatus::WaitingCharcoal);
    w.players.get_mut(&0).unwrap().resources.wood = 3;
    assert_eq!(view(w).status, FurnaceStatus::Ready);
    w.tick = 5;
    step(w);
    assert_eq!(view(w).status, FurnaceStatus::Smelting);
    for tick in [10, 15] {
        w.tick = tick;
        step(w);
    }
    assert_eq!(view(w).arms, 3);
    assert!(!view(w).connected_armory);
    assert_eq!(balance(w, 0), 0);
    w.entities.get_mut(armory).unwrap().is_complete = true;
    assert!(view(w).connected_armory);
    w.tick = 20;
    step(w);
    assert_eq!(balance(w, 0), 3);
    assert_eq!(view(w).arms, 0);
    w.kill_entity(armory);
    assert!(!view(w).connected_armory);
}

#[test]
fn cutting_an_independent_siding_does_not_stop_the_other_horse_and_furnace() {
    let mut e = fixture();
    e.install_gameplay_systems();
    let w = e.world_mut();
    let mut mines = Vec::new();
    let mut tracks = Vec::new();
    for y in [3, 10] {
        place(w, "market", 0, 6, y);
        place(w, "barracks", 0, 3, y);
        tracks.push(place(w, "fixture_track", 0, 9, y + 1));
        mines.push(place(w, "stone_mine", -1, 10, y + 1));
    }
    let mut positions = std::collections::BTreeSet::new();
    for _ in 0..240 {
        e.step(&[]);
        if let Some(id) = rail::hud(e.world(), 0)
            .unwrap()
            .first()
            .and_then(|l| l.entity_id)
        {
            let cart = e.world().entities.get(id).unwrap();
            positions.insert((cart.x, cart.y));
        }
    }
    assert!(
        positions.len() > 1,
        "a one-segment siding still hauls physically"
    );
    let w = e.world_mut();
    let remaining = |w: &World, id: u32| w.entities.get(id).unwrap().resource_remaining.unwrap();
    let first = remaining(w, mines[0]);
    let second = remaining(w, mines[1]);
    assert!(hud(w, 0).unwrap().delivered > 0);
    w.kill_entity(tracks[0]);
    for _ in 0..150 {
        e.step(&[]);
    }
    assert_eq!(remaining(e.world(), mines[0]), first);
    assert!(remaining(e.world(), mines[1]) < second);
}

#[test]
fn refit_is_local_paid_and_keeps_the_individual_wounds_and_experience() {
    let mut e = fixture();
    let w = e.world_mut();
    w.set_age(0, AgeId::Castle).unwrap();
    let b = place(w, "barracks", 0, 6, 6);
    let id = place(w, "militia", 0, 5, 7);
    w.recompute_populations();
    let u = w.entities.get_mut(id).unwrap();
    u.hp = u.max_hp / 2;
    u.kill_count = 1;
    let original = (u.x, u.y);
    assert_eq!(refit::offers(w, 0).unwrap().len(), 1);
    refit::order(w, 0, id, b, "spearman");
    assert_eq!(w.entities.get(id).unwrap().def_id, "militia");
    w.mechanics
        .as_mut()
        .unwrap()
        .chain
        .stock
        .entry(0)
        .or_default()
        .arms = 3;
    refit::order(w, 0, id, b, "spearman");
    refit::order(w, 0, id, b, "spearman");
    let u = w.entities.get(id).unwrap();
    assert_eq!((u.x, u.y), original);
    assert_eq!(u.def_id, "spearman");
    assert_eq!(u.hp, u.max_hp / 2);
    assert_eq!(u.kill_count, 1);
    assert_eq!(balance(w, 0), 1);
    assert_eq!(hud(w, 0).unwrap().refitted, 1);
}

#[test]
fn actual_training_and_research_pay_only_for_accepted_queue_entries() {
    let mut e = fixture();
    e.install_gameplay_systems();
    let w = e.world_mut();
    let b = place(w, "barracks", 0, 5, 5);
    let t = place(w, "town_center", 0, 12, 3);
    w.players.get_mut(&0).unwrap().resources.food = 5000;
    w.players.get_mut(&0).unwrap().resources.gold = 5000;
    let train = SimCommand::Train {
        player_id: 0,
        queued: None,
        building_id: b,
        unit_def_id: "militia".into(),
        count: 4,
    };
    let research = SimCommand::Research {
        player_id: 0,
        queued: None,
        building_id: t,
        tech_id: "loom".into(),
    };
    e.step(std::slice::from_ref(&research));
    assert!(
        e.world()
            .entities
            .get(t)
            .unwrap()
            .production_queue
            .is_empty()
    );
    let price = cost(e.world(), 0, "militia", false);
    assert!(price > 0);
    e.world_mut()
        .mechanics
        .as_mut()
        .unwrap()
        .chain
        .stock
        .entry(0)
        .or_default()
        .arms = 2 * price;
    e.step(&[train]);
    assert_eq!(balance(e.world(), 0), 0);
    assert_eq!(e.world().entities.get(b).unwrap().production_queue.len(), 2);
    let cancel = SimCommand::CancelTrain {
        player_id: 0,
        queued: None,
        building_id: b,
        queue_index: 0,
    };
    e.step(&[cancel.clone(), cancel.clone(), cancel]);
    assert_eq!(balance(e.world(), 0), 2 * price);
    e.step(std::slice::from_ref(&research));
    let paid = balance(e.world(), 0);
    assert_eq!(paid, 2 * price - 3);
    assert_eq!(patent::balance(e.world(), 0), 0);
    e.step(&[SimCommand::CancelTrain {
        player_id: 0,
        queued: None,
        building_id: t,
        queue_index: 0,
    }]);
    assert_eq!(balance(e.world(), 0), 2 * price);
    e.world_mut().flags.instant_build = true;
    e.step(&[research.clone(), research]);
    assert_eq!(balance(e.world(), 0), paid);
    assert!(e.world().players[&0].researched_tech_ids.contains("loom"));
    assert_eq!(patent::balance(e.world(), 0), 4);
}

#[test]
fn audit_i_p1_10_laden_cart_restarts_when_its_line_is_repaired_from_off_track() {
    let mut e = fixture();
    e.install_gameplay_systems();
    let w = e.world_mut();
    place(w, "market", 0, 4, 6);
    place(w, "barracks", 0, 1, 6);
    place(w, "fixture_track", 0, 7, 7);
    let middle = place(w, "fixture_track", 0, 8, 7);
    place(w, "fixture_track", 0, 9, 7);
    let mine = place(w, "stone_mine", -1, 10, 7);
    let mut loaded = None;
    for _ in 0..500 {
        e.step(&[]);
        if let Some(line) = rail::hud(e.world(), 0)
            .unwrap()
            .first()
            .filter(|l| l.cargo > 0)
        {
            loaded = line.entity_id;
            break;
        }
    }
    let cart = loaded.expect("loaded cart at the mine");
    let w = e.world_mut();
    w.kill_entity(middle);
    let cart = w.entities.get_mut(cart).unwrap();
    cart.y += 1_000;
    cart.replace_waypoints(Vec::new());
    cart.action = empire_contracts::generated::EntityActionState::Idle;
    for _ in 0..25 {
        e.step(&[]);
    }
    place(e.world_mut(), "fixture_track", 0, 8, 7);
    let mine_before = e.world().entities.get(mine).unwrap().resource_remaining;
    for _ in 0..450 {
        e.step(&[]);
        if e.world().entities.get(mine).unwrap().resource_remaining < mine_before {
            break;
        }
    }
    assert!(e.world().entities.get(mine).unwrap().resource_remaining < mine_before);
}
