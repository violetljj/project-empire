use super::*;
use crate::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig, World},
    mechanics::{temple, terrace},
};
use empire_contracts::generated::{
    AgeId, MapEntityPlacement, ResourceType, RevealMode, RulesetId, SIM_TPS, SimCommand,
    SimCommandRedeemCaptiveMode as Mode, TerrainType,
};
use serde_json::{Value, json};
use std::sync::Arc;

fn fixture() -> Engine {
    let mut f: Value =
        serde_json::from_str(include_str!("../../economy/fixtures/settlement.json")).unwrap();
    let mut cfg: MatchConfig = serde_json::from_value(f["config"].take()).unwrap();
    cfg.ruleset = Some(RulesetId::DesktopV1);
    cfg.reveal_mode = Some(RevealMode::Visible);
    cfg.map.terrain.fill(TerrainType::Grass);
    cfg.map.elevation.fill(0);
    cfg.map.elevation[13 * cfg.map.width as usize + 14] = 1;
    cfg.map.placements.clear();
    cfg.map.player_starts.clear();
    let mut second = cfg.players[0].clone();
    second.team = 1;
    second.player_id = 1;
    cfg.players.push(second);
    let mut reg: Value = serde_json::from_slice(include_bytes!(
        "../../../../empire-client/src/host/registry.generated.json"
    ))
    .unwrap();
    let mut labor = reg["entities"]
        .as_array()
        .unwrap()
        .iter()
        .find(|v| v["id"] == "villager")
        .unwrap()
        .clone();
    labor["id"] = "fixture_laborer".into();
    labor["populationCost"] = 0.into();
    reg["entities"].as_array_mut().unwrap().push(labor);
    reg["triggers"] = json!([{"actions":[{"type":"civilization_mechanics","params":{"civilizations":{
        (cfg.players[0].civ_id.clone()):{"mechanics":{
            "capture":{"captorDefIds":["militia"],"immuneTags":["cavalry"],"hpThresholdBps":2000,"altarDefIds":["market"],"rescueRadiusMilli":2500,"resourceReward":{"gold":70},"laborerDefId":"fixture_laborer"},
            "stagedBuilding":{"buildingDefId":"market","stages":[{"targetAge":"feudal","resources":{"wood":20},"captives":1,"baseTicks":10,"unlockEntityDefIds":["archer"],"unlockTechIds":[]}]},
            "solarCycle":{"phases":[{"id":"noon","durationTicks":1000,"tributeDurationBps":5000}]},
            "terrace":{"buildingDefIds":["farm"],"slopeBonusBps":5000}
        }}
    }}}]}]);
    let reg = ContentRegistry::from_json(&serde_json::to_vec(&reg).unwrap()).unwrap();
    Engine::new(Arc::new(reg), cfg).unwrap()
}

fn place(world: &mut World, def: &str, owner: i32, x: i32, y: i32) -> u32 {
    world
        .spawn_entity_at_tile(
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

fn delivered(w: &mut World) -> (u32, u32) {
    let altar = place(w, "market", 0, 6, 6);
    let guard = place(w, "militia", 0, 5, 7);
    let id = place(w, "spearman", 1, 5, 8);
    let hp = w.entities.get(id).unwrap().hp;
    assert!(!try_hit(w, guard, id, 1));
    assert!(try_hit(w, guard, id, hp));
    w.tick += (SIM_TPS - (w.tick + id) % SIM_TPS) % SIM_TPS;
    step(w);
    assert_eq!(tribute(w, 0, altar, 1), Some(vec![id]));
    (altar, id)
}

#[test]
fn capture_keeps_identity_and_an_intercepted_escort_releases_a_live_prisoner() {
    let mut e = fixture();
    let w = e.world_mut();
    let escort = place(w, "militia", 0, 6, 6);
    let foe = place(w, "spearman", 1, 7, 6);
    let horse = place(w, "scout_cavalry", 1, 8, 6);
    assert!(!try_hit(w, escort, horse, 999));
    assert!(try_hit(w, escort, foe, 999));
    assert!(held(w, foe));
    assert_eq!(w.entities.get(foe).unwrap().garrisoned_in_id, Some(escort));
    let before = totals(w, 0).unwrap();
    assert_eq!((before.captured, before.delivered), (1, 0));
    w.kill_entity(escort);
    step(w);
    assert!(!held(w, foe));
    let released = w.entities.get(foe).unwrap();
    assert_eq!(released.owner_id, 1);
    assert!(released.hp > 0);
    assert_eq!(released.garrisoned_in_id, None);
    assert_eq!(totals(w, 0).unwrap().rescued, 1);
}

#[test]
fn altar_cannot_spend_the_same_prisoner_twice_and_labour_uses_real_stone() {
    for mode in [Mode::Resources, Mode::Labor] {
        let mut engine = fixture();
        let w = engine.world_mut();
        let (_, id) = delivered(w);
        let stone = place(w, "stone_mine", -1, 10, 8);
        let resources = w.players[&0].resources.clone();
        // A lost house cannot prevent redeeming a zero-population laborer.
        assert!(w.players[&0].population > w.players[&0].population_cap);
        redeem(w, 0, id, mode);
        redeem(w, 0, id, mode);
        let totals = totals(w, 0).unwrap();
        assert_eq!(totals.delivered, 1);
        assert_eq!(totals.redeemed, 1, "{mode:?}: {:?}", w.events);
        assert_eq!(w.players[&0].resources.food, resources.food);
        if mode == Mode::Labor {
            let worker = w
                .entities
                .iter()
                .find(|e| e.def_id == "fixture_laborer")
                .unwrap();
            assert_eq!(worker.gather_target_id, Some(stone));
            assert_eq!(totals.laborers, 1);
            assert!(!can_work(w, 0, &worker.def_id, ResourceType::Food));
        } else {
            assert_eq!(w.players[&0].resources.gold, resources.gold + 70);
        }
    }
}

#[test]
fn paying_local_tribute_unlocks_the_temple_stage_only_when_finished() {
    let mut engine = fixture();
    let w = engine.world_mut();
    let (altar, id) = delivered(w);
    let before = w.players[&0].resources.wood;
    let cmd = SimCommand::AdvanceAge {
        player_id: 0,
        queued: None,
        building_id: altar,
        target_age: AgeId::Feudal,
        branch_id: None,
        landmark_tile: None,
        builder_ids: None,
    };
    assert!(!temple::unlocked(w, 0, "archer", false));
    assert!(temple::order(w, &cmd));
    assert!(temple::order(w, &cmd));
    assert_eq!(w.players[&0].resources.wood, before - 20);
    assert!(!held(w, id));
    assert_eq!(temple::hud(w, 0).unwrap()[0].remaining_ticks, Some(5));
    w.tick += 4;
    temple::step(w);
    assert_eq!(w.players[&0].age, AgeId::Dark);
    w.tick += 1;
    temple::step(w);
    assert_eq!(w.players[&0].age, AgeId::Feudal);
    assert_eq!(temple::hud(w, 0).unwrap()[0].level, 1);
    assert!(temple::unlocked(w, 0, "archer", false));
}

#[test]
fn only_a_food_terrace_on_an_actual_slope_earns_the_extra_yield() {
    let mut engine = fixture();
    let w = engine.world_mut();
    let slope = place(w, "farm", 0, 13, 12);
    let flat = place(w, "farm", 0, 3, 3);
    assert_eq!(
        terrace::yield_on(w, 0, w.entities.get(slope).unwrap(), ResourceType::Food, 12),
        18
    );
    assert_eq!(
        terrace::yield_on(w, 0, w.entities.get(flat).unwrap(), ResourceType::Food, 12),
        12
    );
    assert_eq!(
        terrace::yield_on(
            w,
            0,
            w.entities.get(slope).unwrap(),
            ResourceType::Stone,
            12
        ),
        12
    );
}

#[test]
fn combat_capture_marches_to_the_altar_identically_after_a_save() {
    let mut live = fixture();
    live.install_gameplay_systems();
    let world = live.world_mut();
    place(world, "town_center", 0, 0, 0);
    place(world, "town_center", 1, 19, 19);
    let altar = place(world, "market", 0, 5, 5);
    let guard = place(world, "militia", 0, 12, 7);
    let victim = place(world, "spearman", 1, 13, 7);
    world.entities.get_mut(victim).unwrap().hp = 1;
    world.recompute_populations();
    world.update_fog();
    live.step(&[SimCommand::AttackTarget {
        player_id: 0,
        queued: None,
        entity_ids: vec![guard],
        target_entity_id: victim,
    }]);
    for _ in 0..100 {
        if held(live.world(), victim) {
            break;
        }
        live.step(&[]);
    }
    assert!(
        held(live.world(), victim),
        "real combat hit did not capture the target"
    );
    let mut resumed =
        Engine::from_save(live.world().registry.clone(), live.capture_save().unwrap()).unwrap();
    for _ in 0..600 {
        live.step(&[]);
        resumed.step(&[]);
        if totals(live.world(), 0).unwrap().delivered > 0 {
            break;
        }
    }
    assert_eq!(live.state_hash(), resumed.state_hash());
    assert_eq!(tribute(live.world(), 0, altar, 1), Some(vec![victim]));
}

#[test]
fn rescue_is_a_physical_withdrawal_not_a_teleport_or_a_capture_immunity() {
    let mut engine = fixture();
    let w = engine.world_mut();
    let guard = place(w, "militia", 0, 9, 9);
    let victim = place(w, "spearman", 1, 8, 9);
    place(w, "town_center", 1, 1, 1);
    // An empty military building is not a rescue party.
    place(w, "barracks", 1, 9, 10);
    place(w, "militia", 1, 8, 8);
    assert!(try_hit(w, guard, victim, 999));
    w.tick += (SIM_TPS - (w.tick + victim) % SIM_TPS) % SIM_TPS;
    for _ in 0..3 {
        step(w);
        w.tick += SIM_TPS;
    }
    assert!(held(w, victim));
    place(w, "militia", 1, 8, 10);
    let e = w.entities.get(guard).unwrap();
    let origin = (e.x, e.y);
    for _ in 0..3 {
        step(w);
        w.tick += SIM_TPS;
    }
    assert!(!held(w, victim));
    let free = w.entities.get(victim).unwrap();
    assert_eq!((free.x, free.y), origin);
    assert_eq!(free.action, Action::Moving);
    assert!(!free.waypoints.is_empty());
    // Both units are still physically here; a second successful hit is legal.
    assert!(try_hit(w, guard, victim, 5));
}

#[test]
fn a_stalled_escort_replans_a_clear_path_around_bodies_to_the_altar() {
    use crate::nav::{TravelProfile, clear_sweep};
    use empire_contracts::generated::Vec2i;
    use std::collections::BTreeSet;
    let mut engine = fixture();
    let w = engine.world_mut();
    let altar = place(w, "market", 0, 15, 8);
    let escort = place(w, "militia", 0, 5, 9);
    let target = place(w, "spearman", 1, 4, 9);
    let barrier: BTreeSet<usize> = (7..=11)
        .map(|y| {
            place(w, "villager", 0, 7, y);
            w.nav.index(7, y)
        })
        .collect();
    assert!(try_hit(w, escort, target, 999));
    w.tick += (SIM_TPS - (w.tick + target) % SIM_TPS) % SIM_TPS;
    step(w);
    w.tick += 5 * SIM_TPS;
    step(w);
    let guard = w.entities.get(escort).unwrap();
    assert_eq!(
        w.mechanics.as_ref().unwrap().captives[&target]
            .travel
            .unwrap()
            .retries,
        1
    );
    assert_eq!(
        w.mechanics.as_ref().unwrap().captives[&target].altar,
        Some(altar)
    );
    assert!(guard.waypoints.len() > 1);
    let fp = &w.get_def_for_entity(guard).footprint;
    let profile = TravelProfile {
        mask: fp.passability_mask,
        radius: fp.radius_milli.unwrap(),
        team: Some(0),
        excluded_tiles: Some(&barrier),
    };
    let mut last = Vec2i {
        x: guard.x,
        y: guard.y,
    };
    for point in &guard.waypoints {
        assert!(clear_sweep(&w.nav, &last, point, profile));
        last = point.clone();
    }
}
