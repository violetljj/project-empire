use super::{desktop, place};
use crate::{engine::World, mechanics, regiments};
use empire_contracts::generated::{SimCommand, SimCommandDraftRole as Role, Vec2i};

#[test]
fn audit_i_p0_2_signal_network_caps_running_lookout_bonus() {
    let mut e = desktop(&["xuanyao_dynasty"]);
    let w = e.world_mut();
    let first = place(w, "outpost", 0, 2, 2);
    for n in 3..=18 {
        place(w, "outpost", 0, n, 2);
    }
    mechanics::network::refresh(w);
    assert_eq!(mechanics::network::sight(w, first), Some(16));
}

#[test]
fn audit_i_p0_2_walls_do_not_relay_signal_vision() {
    let mut e = desktop(&["xuanyao_dynasty"]);
    let w = e.world_mut();
    let wall = place(w, "palisade_wall", 0, 1, 2);
    let post = place(w, "outpost", 0, 2, 2);
    place(w, "outpost", 0, 3, 2);
    mechanics::network::refresh(w);
    assert_eq!(mechanics::network::sight(w, wall), None);
    assert_eq!(mechanics::network::sight(w, post), Some(11));
}

#[test]
fn audit_i_p0_2_ward_tax_ignores_wall_gate_farm_and_caps_qualifying_sites() {
    let mut e = desktop(&["xuanyao_dynasty"]);
    let w = e.world_mut();
    let official = place(w, "ward_official", 0, 1, 2);
    let actor = w.entities.get_mut(official).unwrap();
    (actor.x, actor.y) = (1_900, 3_000);
    place(w, "house", 0, 2, 2);
    place(w, "palisade_wall", 0, 5, 2);
    place(w, "palisade_gate", 0, 5, 6);
    place(w, "farm", 0, 8, 3);
    w.tick = 400;
    let start = w.players[&0].resources.gold;
    mechanics::step(w, &mut Vec::new());
    assert_eq!(e.world().players[&0].resources.gold - start, 4);
    let w = e.world_mut();
    for (x, y) in [
        (1, 5),
        (1, 8),
        (3, 5),
        (3, 8),
        (6, 7),
        (6, 9),
        (8, 7),
        (8, 9),
        (10, 9),
    ] {
        place(w, "house", 0, x, y);
    }
    assert!(w.entities.get(official).is_some_and(|e| e.hp > 0));
    let start = w.players[&0].resources.gold;
    w.tick = 800;
    mechanics::step(w, &mut Vec::new());
    assert_eq!(e.world().players[&0].resources.gold - start, 32);
}

#[test]
fn audit_i_p0_5_civilian_special_units_are_not_captives() {
    let mut e = desktop(&[
        "solaris_dominion",
        "ironforge_guild",
        "steppe_khanate",
        "xuanyao_dynasty",
    ]);
    let w = e.world_mut();
    let mut capturable = Vec::new();
    for (n, (owner, def)) in [
        (1, "horse_ore_cart"),
        (2, "steppe_camp_wagon"),
        (2, "trade_cart"),
        (3, "ward_official"),
    ]
    .into_iter()
    .enumerate()
    {
        let y = n as i32 * 3 + 3;
        let captor = place(w, "eagle_scout", 0, 4, y);
        let unit = place(w, def, owner, 5, y);
        if mechanics::capture::try_hit(w, captor, unit, w.entities.get(unit).unwrap().hp) {
            capturable.push(def);
        }
    }
    assert!(capturable.is_empty(), "{capturable:?}");
}

#[test]
fn audit_i_p1_13_market_chain_cannot_multiply_yield_without_limit() {
    let mut e = desktop(&["crescent_sultanate"]);
    let w = e.world_mut();
    let first = place(w, "market", 0, 1, 1);
    let second = place(w, "market", 0, 4, 1);
    assert_eq!(mechanics::network::trade_yield(w, 0, first, 100), 108);
    for (x, y) in [
        (7, 1),
        (10, 1),
        (13, 1),
        (16, 1),
        (1, 4),
        (4, 4),
        (7, 4),
        (10, 4),
        (13, 4),
        (16, 4),
    ] {
        place(w, "market", 0, x, y);
    }
    assert!(mechanics::network::domestic_route(
        w,
        0,
        first,
        Some(second)
    ));
    assert_eq!(mechanics::network::trade_yield(w, 0, first, 100), 140);
}

#[test]
fn avoid_an_enemy_on_the_doorstep_but_keep_the_normal_exit_during_a_truce() {
    let mut engine = desktop(&["steppe_khanate", "aegis_kingdom"]);
    let w = engine.world_mut();
    let camp = place(w, "barracks", 0, 10, 8);
    let exit = |w: &World| {
        regiments::spawn_tiles(w, camp, 0, w.definition(0, "militia").unwrap(), 1, 6, &[])[0]
            .clone()
    };
    let front = exit(w);
    place(w, "scout_cavalry", 1, front.x, front.y + 1);
    w.update_fog();
    let safe = exit(w);
    assert!((safe.x - front.x).pow(2) + (safe.y - front.y - 1).pow(2) > 4);
    w.players.get_mut(&0).unwrap().truces.insert(1, 1_000);
    assert_eq!(exit(w), front);
}

fn regiment(w: &mut World, camp: u32, def: &str) -> u32 {
    let seat = w.players.get_mut(&0).unwrap();
    seat.population_cap = 200;
    seat.resources.food = 1_000;
    seat.resources.gold = 1_000;
    seat.resources.wood = 1_000;
    assert_eq!(regiments::spawn_trained(w, camp, 0, def), Some(true));
    *w.regiments.as_ref().unwrap().groups.keys().next().unwrap()
}

fn kill_member(w: &mut World, regiment: u32) {
    let member = w.regiments.as_ref().unwrap().groups[&regiment].members[1];
    w.kill_entity(member);
    w.players.get_mut(&0).unwrap().population_cap = 200;
}

fn reinforce(w: &mut World, regiment: u32) {
    assert!(regiments::command(
        w,
        &SimCommand::Reinforce {
            player_id: 0,
            queued: None,
            regiment_id: regiment as i32,
        }
    ));
}

#[test]
fn audit_i_p1_14_stables_reinforce_cavalry() {
    let mut e = desktop(&["aegis_kingdom"]);
    let w = e.world_mut();
    let stable = place(w, "stable", 0, 8, 8);
    let id = regiment(w, stable, "scout_cavalry");
    kill_member(w, id);
    reinforce(w, id);
    let troop = &w.regiments.as_ref().unwrap().groups[&id];
    assert_eq!(troop.living(w).count(), troop.size as usize);
}

#[test]
fn audit_i_p1_14_steppe_reinforcement_requires_a_horse_per_recruit() {
    let mut e = desktop(&["steppe_khanate"]);
    let w = e.world_mut();
    let camp = place(w, "barracks", 0, 8, 8);
    let id = regiment(w, camp, "scout_cavalry");
    kill_member(w, id);
    let unavailable = |w: &World| {
        w.player_view(0)
            .unwrap()
            .refill_holds
            .contains(&(id as i32))
    };
    assert!(unavailable(w));
    let before = w.players[&0].resources.food;
    reinforce(w, id);
    assert_eq!(w.players[&0].resources.food, before);
    place(w, "steppe_pasture", 0, 14, 8);
    let horse = place(w, "steppe_herd_horse", 0, 15, 10);
    mechanics::step(w, &mut Vec::new());
    w.players.get_mut(&0).unwrap().population_cap = 200;
    assert!(!unavailable(w));
    let mut single = w.definition(0, "scout_cavalry").unwrap().clone();
    single.regiment = None;
    assert!(mechanics::herd::reserve(w, 0, camp, 0, &single));
    assert!(unavailable(w), "a mount already promised to a recruit");
    mechanics::herd::remove_order(w, camp, 0, false);
    assert!(!unavailable(w));
    reinforce(w, id);
    assert_eq!(w.players[&0].resources.food, before - 80);
    assert!(w.entities.get(horse).is_none_or(|e| e.hp <= 0));
}

#[test]
fn audit_i_p1_14_reinforcement_uses_resolved_unit_discount() {
    let mut e = desktop(&["aegis_kingdom"]);
    let w = e.world_mut();
    let camp = place(w, "barracks", 0, 8, 8);
    let id = regiment(w, camp, "spearman");
    kill_member(w, id);
    let defs = std::sync::Arc::make_mut(&mut w.players.get_mut(&0).unwrap().resolved_defs);
    defs.get_mut("spearman")
        .unwrap()
        .cost
        .as_mut()
        .unwrap()
        .food = 28;
    let before = w.players[&0].resources.food;
    reinforce(w, id);
    assert_eq!(before - w.players[&0].resources.food, 28);
}

#[test]
fn audit_i_p1_14_refit_cannot_create_an_immediately_replaceable_vacancy() {
    let mut e = desktop(&["ironforge_guild"]);
    let w = e.world_mut();
    let camp = place(w, "barracks", 0, 8, 8);
    let id = regiment(w, camp, "archer");
    let armory = place(w, "guild_armory", 0, 8, 12);
    let member = w.regiments.as_ref().unwrap().groups[&id].members[0];
    let at = w.entities.get(armory).unwrap();
    let position = (at.x, at.tile_y.unwrap() * 1000 - 500);
    let unit = w.entities.get_mut(member).unwrap();
    (unit.x, unit.y) = position;
    mechanics::chain::seed_test_arms(w, 0, 30);
    mechanics::refit::order(w, 0, member, armory, "hand_cannoneer_guard");
    assert_eq!(
        w.entities.get(member).unwrap().def_id,
        "hand_cannoneer_guard"
    );
    w.players.get_mut(&0).unwrap().population_cap = 200;
    let before = w.players[&0].resources.wood;
    reinforce(w, id);
    assert_eq!(w.players[&0].resources.wood, before);
    let duration = w.definition(0, "archer").unwrap().train_ticks as u32;
    w.tick += duration;
    reinforce(w, id);
    assert!(w.players[&0].resources.wood < before);
}

fn draft_militia(e: &mut crate::engine::Engine, resident: u32) {
    let actor = e.world().entities.get(resident).unwrap();
    let center = Vec2i {
        x: actor.x,
        y: actor.y,
    };
    e.step(&[SimCommand::Draft {
        player_id: 0,
        queued: None,
        center,
        radius: 1500,
        role: Role::Militia,
    }]);
}

#[test]
fn audit_i_p1_15_disabled_militia_cannot_be_drafted() {
    let mut e = desktop(&["crescent_sultanate"]);
    let resident = place(e.world_mut(), "villager", 0, 9, 9);
    draft_militia(&mut e, resident);
    assert_eq!(e.world().entities.get(resident).unwrap().def_id, "villager");
}

#[test]
fn audit_i_p1_15_disband_preserves_an_already_refitted_soldier() {
    let mut e = desktop(&["ironforge_guild"]);
    let resident = place(e.world_mut(), "villager", 0, 9, 9);
    draft_militia(&mut e, resident);
    let w = e.world_mut();
    let group = w
        .residents
        .as_ref()
        .unwrap()
        .entity_view(resident)
        .draft_group_id
        .unwrap();
    // Old saves may still contain a refitted draft member.
    assert!(w.change_resident_definition(resident, "shield_swordsman"));
    e.step(&[SimCommand::Disband {
        player_id: 0,
        queued: None,
        draft_group_id: group,
    }]);
    assert_eq!(
        e.world().entities.get(resident).unwrap().def_id,
        "shield_swordsman"
    );
    assert_eq!(
        e.world()
            .residents
            .as_ref()
            .unwrap()
            .entity_view(resident)
            .draft_group_id,
        None
    );
}

#[test]
fn audit_i_p1_18_relanding_does_not_extend_the_buff_and_requires_recovery() {
    let mut e = desktop(&["frostwolf_jarldom"]);
    let w = e.world_mut();
    let ship = place(w, "viking_longboat", 0, 8, 8);
    let unit = place(w, "militia", 0, 9, 8);
    mechanics::landing::landed(w, ship, unit);
    w.tick = 199;
    mechanics::landing::landed(w, ship, unit);
    w.tick = 200;
    assert_eq!(mechanics::landing::speeds(w, 0, unit), (0, 0));
    mechanics::landing::landed(w, ship, unit);
    assert_eq!(mechanics::landing::speeds(w, 0, unit), (0, 0));
    w.tick = 400;
    mechanics::landing::landed(w, ship, unit);
    assert_eq!(mechanics::landing::speeds(w, 0, unit), (25, 20));
}

#[test]
fn audit_i_p0_1_desktop_lantern_rebate_never_exceeds_paid_wood() {
    let mut e = desktop(&["xuanyao_dynasty"]);
    let w = e.world_mut();
    let beacon = place(w, "pagoda_beacon", 0, 10, 10);
    let seat = w.players.get_mut(&0).unwrap();
    seat.chosen_age_branches
        .insert("castle".into(), "lantern_court".into());
    seat.resources.wood = 1_000;
    seat.resources.stone = 1_000;
    w.flags.instant_build = true;
    e.step(&[SimCommand::Research {
        player_id: 0,
        queued: None,
        building_id: beacon,
        tech_id: "signal_lantern_network".into(),
    }]);
    let w = e.world_mut();
    assert!(
        w.players[&0]
            .researched_tech_ids
            .contains("signal_lantern_network")
    );
    let wall = place(w, "palisade_wall", 0, 5, 5);
    let cost = w
        .definition(0, "palisade_wall")
        .unwrap()
        .cost
        .clone()
        .unwrap();
    w.entities.get_mut(wall).unwrap().paid_build_cost = Some(cost.clone());
    let wood = w.players[&0].resources.wood;
    crate::rules::on_civ_building_complete(w, 0, wall);
    assert_eq!(w.players[&0].resources.wood - wood, cost.wood);
}
