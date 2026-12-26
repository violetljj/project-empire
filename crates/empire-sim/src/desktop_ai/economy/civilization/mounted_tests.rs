use super::*;
use crate::{
    desktop_ai::economy::{
        settlement,
        signature_tests::{opening_with_rival, place_for},
        town,
    },
    engine::{Engine, PlayerView},
};
use empire_contracts::generated::{WorkPriority, WorkersView, WorkplaceOutput};

fn herd() -> Engine {
    let mut engine = opening_with_rival("herd", false);
    engine.install_gameplay_systems();
    place_for(&mut engine, "house", 0, 4, 9);
    place_for(&mut engine, "lumber_camp", 0, 6, 9);
    place_for(&mut engine, "steppe_pasture", 0, 8, 15);
    place_for(&mut engine, "steppe_slaughter_site", 0, 10, 15);
    for x in 6..12 {
        place_for(&mut engine, "steppe_herd_horse", 0, x, 14);
    }
    engine.world_mut().players.get_mut(&0).unwrap().age = AgeId::Feudal;
    engine.world_mut().update_fog();
    engine
}

fn preview(engine: &Engine) -> PlayerView {
    let mut view = engine.world().desktop_player_view(0).unwrap();
    view.tick = 2400;
    view.military_delegated = true;
    view.population_cap = view.population + 6;
    view.resources.food = 450;
    view.resources.wood = 175;
    let city = view.desktop_city.as_mut().unwrap();
    for e in &view.own_entities {
        if matches!(e.def_id.as_str(), "lumber_camp" | "steppe_slaughter_site") {
            let place = city.places.entry(e.id).or_default();
            place.output = Some(WorkplaceOutput::Normal);
            place.workers = Some(WorkersView {
                assigned: 1,
                slots: 1,
                priority: WorkPriority::Normal,
            });
        }
    }
    view
}

fn sites(view: &PlayerView) -> Sites<'_> {
    Sites::observe(view, view.desktop_city.as_ref().unwrap())
}

#[test]
fn a_viable_first_company_gets_a_producer_before_optional_pastures_and_markets() {
    let engine = herd();
    let mut view = preview(&engine);
    let project = |view: &PlayerView| mounted_project(&sites(view), town(view).unwrap());
    // The cheaper native producer doubles as housing and can field the same
    // company. A stone shortfall must make the ordinary stable win instead.
    view.resources.stone = 50;
    view.population_cap = view.population;
    assert!(matches!(
        settlement::build(&sites(&view), town(&view).unwrap()),
        Some(SimCommand::Build { building_def_id, .. }) if building_def_id == "ovoo_pasture"
    ));
    view.resources.stone = 0;
    view.population_cap = view.population + 6;
    assert!(matches!(
        settlement::build(&sites(&view), town(&view).unwrap()),
        Some(SimCommand::Build { building_def_id, .. }) if building_def_id == "stable"
    ));
    view.resources.wood = 150;
    assert!(matches!(project(&view), Some(None)));
    // A stalled delivery route cannot suppress ordinary construction forever.
    view.tick = 180 * SIM_TPS;
    assert!(project(&view).is_none());
    view.tick = 2400;
    view.desktop_city
        .as_mut()
        .unwrap()
        .places
        .values_mut()
        .for_each(|place| place.output = Some(WorkplaceOutput::Stopped));
    assert!(project(&view).is_none());
    view.resources.wood = 175;
    view.population_cap -= 1;
    assert!(
        matches!(project(&view), Some(Some(SimCommand::Build { building_def_id, .. })) if building_def_id == "house")
    );
    view.military_delegated = false;
    assert!(project(&view).is_none());
}

#[test]
fn a_feudal_herd_uses_meat_for_the_food_gap_and_pays_for_every_rider() {
    let mut engine = herd();
    let stable = place_for(&mut engine, "stable", 0, 16, 8);
    let mut view = preview(&engine);
    assert!(
        slaughter(&sites(&view)).is_none(),
        "all six mounts are needed"
    );
    assert!(
        mounted_training(&sites(&view)).is_none(),
        "450 food is short"
    );
    let sheep = place_for(&mut engine, "steppe_herd_sheep", 0, 12, 14);
    place_for(&mut engine, "steppe_herd_sheep", 0, 13, 14);
    view = preview(&engine);
    assert!(matches!(
        slaughter(&sites(&view)),
        Some(SimCommand::SlaughterHerd { livestock_ids, .. }) if livestock_ids == [sheep as i32]
    ));
    view.resources.food = 480;
    assert!(slaughter(&sites(&view)).is_none());
    view.population_cap -= 1;
    assert!(mounted_training(&sites(&view)).is_none());
    view.population_cap += 1;
    let order = mounted_training(&sites(&view)).unwrap();
    assert!(
        matches!(&order, SimCommand::Train { building_id, unit_def_id, count: 1, .. }
        if *building_id == stable && unit_def_id == "scout_cavalry")
    );
    let player = engine.world_mut().players.get_mut(&0).unwrap();
    player.resources.food = 480;
    player.population_cap = view.population_cap;
    engine.step(&[order]);
    let queued = engine.world().entities.get(stable).unwrap();
    assert_eq!(queued.production_queue[0].id, "scout_cavalry");
    let mut view = preview(&engine);
    assert_eq!(
        view.desktop_city.as_ref().unwrap().reservable_livestock["steppe_herd_horse"],
        0
    );
    view.resources.food = 1000;
    assert!(mounted_training(&sites(&view)).is_none());
}

#[test]
fn a_second_company_needs_a_mature_town_spare_horses_rations_and_muster_room() {
    let mut engine = herd();
    place_for(&mut engine, "stable", 0, 16, 8);
    for x in 6..12 {
        place_for(&mut engine, "scout_cavalry", 0, x, 18);
    }
    place_for(&mut engine, "steppe_herd_horse", 0, 13, 14);
    let mut view = preview(&engine);
    view.resources.food = 800;
    view.resources.gold = 500;
    view.desktop_city
        .as_mut()
        .unwrap()
        .blocked
        .insert("knight".into());
    let order = |v: &PlayerView| mounted_training(&sites(v));
    assert!(order(&view).is_none());
    view.age = AgeId::Castle;
    assert!(
        matches!(order(&view), Some(SimCommand::Train { unit_def_id, .. })
        if unit_def_id == "scout_cavalry")
    );
    view.resources.food = 480;
    assert!(order(&view).is_none());
    view.resources.food = 800;
    view.desktop_city
        .as_mut()
        .unwrap()
        .reservable_livestock
        .insert("steppe_herd_horse".into(), 6);
    assert!(order(&view).is_none());
    let city = view.desktop_city.as_mut().unwrap();
    city.reservable_livestock
        .insert("steppe_herd_horse".into(), 7);
    city.recruit_limit = 0;
    assert!(order(&view).is_none());
}

#[test]
fn a_flock_is_a_food_reserve_but_committed_mounts_are_not() {
    let mut engine = herd();
    let mut view = preview(&engine);
    view.resources.food = 0;
    assert!(needs_pasture(&sites(&view), "steppe_pasture", 2));
    assert!(!needs_pasture(&sites(&view), "steppe_pasture", 3));
    for x in 5..13 {
        place_for(&mut engine, "steppe_herd_sheep", 0, x, 17);
    }
    let mut view = preview(&engine);
    view.resources.food = 0;
    assert!(!needs_pasture(&sites(&view), "steppe_pasture", 2));
}

#[test]
fn reserved_or_missing_mounts_cannot_trigger_a_phantom_project_or_sale() {
    let engine = herd();
    let mut view = preview(&engine);
    view.desktop_city
        .as_mut()
        .unwrap()
        .reservable_livestock
        .insert("steppe_herd_horse".into(), 5);
    assert!(mounted_project(&sites(&view), town(&view).unwrap()).is_none());
    view.resources.food = 50;
    assert!(slaughter(&sites(&view)).is_none());
}

#[test]
fn stopped_or_busy_butchers_do_not_receive_duplicate_orders() {
    let mut engine = herd();
    place_for(&mut engine, "steppe_herd_sheep", 0, 12, 14);
    place_for(&mut engine, "steppe_herd_sheep", 0, 13, 14);
    let mut view = preview(&engine);
    let order = slaughter(&sites(&view)).unwrap();
    let SimCommand::SlaughterHerd { building_id, .. } = order else {
        unreachable!()
    };
    let place = view
        .desktop_city
        .as_mut()
        .unwrap()
        .places
        .get_mut(&building_id)
        .unwrap();
    // The worker still owns this post but is tied up constructing a building.
    place.output = Some(WorkplaceOutput::Stopped);
    assert!(slaughter(&sites(&view)).is_none());
    engine.step(&[order]);
    assert!(engine.world().slaughter_choices(0)[&building_id].is_empty());
    // An assigned worker can return while the waiting batch is still busy.
    assert!(slaughter(&sites(&preview(&engine))).is_none());
}

#[test]
fn hungry_town_can_field_single_riders_but_never_spend_the_company_remount() {
    let mut engine = herd();
    let paddock = place_for(&mut engine, "ovoo_pasture", 0, 16, 8);
    let ready = |world: &Engine| {
        let mut v = preview(world);
        v.resources.food = 0;
        v.resources.wood = 35;
        v.resources.gold = 45;
        v.population_cap = v.population + 1;
        v
    };
    assert!(mounted_training(&sites(&ready(&engine))).is_none());
    place_for(&mut engine, "steppe_herd_horse", 0, 13, 14);
    let mut view = ready(&engine);
    let order = mounted_training(&sites(&view)).unwrap();
    assert!(
        matches!(&order, SimCommand::Train { building_id, unit_def_id, count: 1, .. }
        if *building_id == paddock && unit_def_id == "nomad_horse_archer")
    );
    view.resources.wood -= 1;
    assert!(mounted_training(&sites(&view)).is_none());
    view.resources.wood += 1;
    view.military_delegated = false;
    assert!(mounted_training(&sites(&view)).is_none());
    let player = engine.world_mut().players.get_mut(&0).unwrap();
    player.resources = view.resources;
    player.population_cap = view.population_cap;
    engine.step(&[order]);
    let queue = &engine
        .world()
        .entities
        .get(paddock)
        .unwrap()
        .production_queue;
    assert_eq!(queue[0].id, "nomad_horse_archer");
    let next = ready(&engine);
    assert_eq!(
        next.desktop_city.as_ref().unwrap().reservable_livestock["steppe_herd_horse"],
        6
    );
    assert!(mounted_training(&sites(&next)).is_none());
}

#[test]
fn mounted_archers_share_counters_but_only_the_castle_muster_reserves_four_mounts() {
    use empire_contracts::generated::RegimentArchetype;
    let mut engine = herd();
    let fort = place_for(&mut engine, "khan_ger_fort", 0, 16, 8);
    engine.world_mut().players.get_mut(&0).unwrap().age = AgeId::Castle;
    let mut view = preview(&engine);
    let rider = &view.resolved_defs["nomad_horse_archer"];
    let company = &view.resolved_defs["steppe_mangudai"];
    assert_eq!(rider.archetype, Some(RegimentArchetype::Archer));
    assert!(rider.regiment.is_none());
    assert_eq!(company.archetype, rider.archetype);
    assert_eq!(company.regiment.as_ref().unwrap().size, 4);
    view.resources = crate::regiments::regiment_cost(company).unwrap();
    view.population_cap = view.population + 4;
    let order = mounted_training(&sites(&view)).unwrap();
    assert!(
        matches!(&order, SimCommand::Train { building_id, unit_def_id, count: 1, .. }
        if *building_id == fort && unit_def_id == "steppe_mangudai")
    );
    view.population_cap -= 1;
    assert!(mounted_training(&sites(&view)).is_none());
    let player = engine.world_mut().players.get_mut(&0).unwrap();
    player.resources = view.resources;
    player.population_cap = view.population_cap + 1;
    engine.step(&[order]);
    assert_eq!(
        engine.world().entities.get(fort).unwrap().production_queue[0].id,
        "steppe_mangudai"
    );
    assert_eq!(
        preview(&engine)
            .desktop_city
            .as_ref()
            .unwrap()
            .reservable_livestock["steppe_herd_horse"],
        2
    );
}
