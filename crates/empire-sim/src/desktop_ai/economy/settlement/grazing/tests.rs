use super::*;
use crate::{
    desktop_ai::economy::{
        civilization, settlement,
        signature_tests::{opening_with_rival, place_for},
        town,
    },
    engine::{Engine, PlayerView},
};
use empire_contracts::generated::{AgeId, WorkplaceOutput};

fn village() -> Engine {
    let mut engine = opening_with_rival("herd", false);
    engine.install_gameplay_systems();
    engine
}

fn observe(engine: &mut Engine) -> PlayerView {
    engine.world_mut().update_fog();
    let mut view = engine.world().desktop_player_view(0).unwrap();
    view.resources.wood = 500;
    view
}

fn project(view: &PlayerView, id: &str, rings: RangeInclusive<i32>) -> Option<Plot> {
    let sites = Sites::observe(view, view.desktop_city.as_ref().unwrap());
    let def = &view.resolved_defs[id];
    let SimCommand::Build { tile_x, tile_y, .. } = build(&sites, town(view)?, def, rings)? else {
        panic!("expected a build order")
    };
    let plot = Plot::new(tile_x, tile_y, def);
    assert!(sites.fits(def, plot));
    Some(plot)
}

#[test]
fn pasture_keeps_the_verge_and_both_haul_lanes_open() {
    let mut engine = village();
    let wood = place_for(&mut engine, "lumber_camp", 0, 18, 14);
    let mine = place_for(&mut engine, "mining_camp", 0, 14, 18);
    let view = observe(&mut engine);
    let center = town(&view).unwrap();
    let def = &view.resolved_defs["steppe_pasture"];
    let sites = Sites::observe(&view, view.desktop_city.as_ref().unwrap());
    let old = sites.find(def, tile(center), 3, 6, true).unwrap();
    let chosen = project(&view, &def.id, 3..=6).unwrap();
    assert!(old.within(center, 5));
    assert!(!chosen.within(center, 5));
    let choke = Plot::new(14, 14, def);
    assert!(sites.fits(def, choke));
    for id in [wood, mine] {
        let work = view.own_entities.iter().find(|e| e.id == id).unwrap();
        assert!(near_lane(choke, center, work));
        assert!(!near_lane(chosen, center, work));
    }
    assert!(approach(
        &sites,
        def,
        chosen,
        Plot::new(9, 9, &view.resolved_defs["town_center"])
    ));
}

#[test]
fn the_butcher_and_next_pasture_remain_in_the_same_capture_area() {
    let mut engine = village();
    let first = project(&observe(&mut engine), "steppe_pasture", 3..=6).unwrap();
    place_for(&mut engine, "steppe_pasture", 0, first.x, first.y);
    let shop = project(&observe(&mut engine), "steppe_slaughter_site", 2..=4).unwrap();
    let id = place_for(&mut engine, "steppe_slaughter_site", 0, shop.x, shop.y);
    let view = observe(&mut engine);
    let second = project(&view, "steppe_pasture", 3..=8).unwrap();
    let site = view.own_entities.iter().find(|e| e.id == id).unwrap();
    for plot in [first, second] {
        assert!(plot.within(site, 6));
        assert!(!plot.within(town(&view).unwrap(), 5));
    }
}

#[test]
fn a_cramped_start_keeps_its_only_legal_site_but_never_builds_in_fog() {
    let mut engine = village();
    let mut view = observe(&mut engine);
    let mut fog = vec![0; view.fog.len()];
    for y in 9..11 {
        for x in 14..16 {
            fog[(y * view.map_width + x) as usize] = 2;
        }
    }
    view.fog = fog.into();
    let only = project(&view, "steppe_pasture", 3..=6).unwrap();
    assert_eq!((only.x, only.y), (14, 9));
    view.fog = vec![0; view.fog.len()].into();
    assert!(project(&view, "steppe_pasture", 3..=6).is_none());
}

#[test]
fn a_narrow_lane_beside_the_shop_beats_a_remote_clearing() {
    let mut engine = village();
    place_for(&mut engine, "steppe_pasture", 0, 2, 2);
    place_for(&mut engine, "steppe_slaughter_site", 0, 4, 2);
    let mut view = observe(&mut engine);
    let mut fog = vec![0; view.fog.len()];
    let at = |x: i32, y: i32| (y * view.map_width + x) as usize;
    for y in 10..19 {
        for x in 10..19 {
            fog[at(x, y)] = 2;
        }
    }
    for y in 2..4 {
        for x in 7..9 {
            fog[at(x, y)] = 2;
        }
    }
    view.fog = fog.clone().into();
    let sealed = project(&view, "steppe_pasture", 3..=8).unwrap();
    assert!(sealed.x >= 10 && sealed.y >= 10);
    fog[at(9, 2)] = 2;
    view.fog = fog.into();
    let connected = project(&view, "steppe_pasture", 3..=8).unwrap();
    assert_eq!((connected.x, connected.y), (7, 2));
}

#[test]
fn a_shortage_connects_the_unserved_yard_once() {
    let mut engine = village();
    place_for(&mut engine, "house", 0, 4, 9);
    place_for(&mut engine, "lumber_camp", 0, 6, 9);
    place_for(&mut engine, "steppe_pasture", 0, 3, 3);
    place_for(&mut engine, "steppe_slaughter_site", 0, 6, 3);
    let far = place_for(&mut engine, "steppe_pasture", 0, 17, 17);
    let mut view = observe(&mut engine);
    view.resources.food = 0;
    view.population_cap = view.desktop_city.as_ref().unwrap().population_limit;
    let sites = Sites::observe(&view, view.desktop_city.as_ref().unwrap());
    let Some(SimCommand::Build {
        building_def_id,
        tile_x,
        tile_y,
        ..
    }) = settlement::build(&sites, town(&view).unwrap())
    else {
        panic!("expected another butcher")
    };
    assert_eq!(building_def_id, "steppe_slaughter_site");
    let plot = Plot::new(tile_x, tile_y, &view.resolved_defs[&building_def_id]);
    assert!(plot.within(view.own_entities.iter().find(|e| e.id == far).unwrap(), 4));
    let shop = place_for(&mut engine, &building_def_id, 0, tile_x, tile_y);
    engine
        .world_mut()
        .entities
        .get_mut(shop)
        .unwrap()
        .is_complete = false;
    assert!(project(&observe(&mut engine), &building_def_id, 2..=4).is_none());
}

fn staffed(engine: &mut Engine) -> PlayerView {
    engine.world_mut().players.get_mut(&0).unwrap().age = AgeId::Feudal;
    let mut view = observe(engine);
    view.resources.food = 0;
    let city = view.desktop_city.as_mut().unwrap();
    for e in &view.own_entities {
        if e.def_id == "steppe_slaughter_site" {
            city.places.entry(e.id).or_default().output = Some(WorkplaceOutput::Normal);
        }
    }
    view
}

fn order(view: &PlayerView) -> Option<SimCommand> {
    civilization::slaughter(&Sites::observe(view, view.desktop_city.as_ref().unwrap()))
}

#[test]
fn the_second_shop_can_use_meat_when_the_first_only_has_a_mount() {
    let mut engine = village();
    let first = place_for(&mut engine, "steppe_slaughter_site", 0, 3, 3);
    let second = place_for(&mut engine, "steppe_slaughter_site", 0, 17, 17);
    place_for(&mut engine, "steppe_herd_horse", 0, 5, 3);
    let sheep = place_for(&mut engine, "steppe_herd_sheep", 0, 16, 16);
    place_for(&mut engine, "steppe_herd_sheep", 0, 16, 17);
    let view = staffed(&mut engine);
    assert!(
        view.desktop_city
            .as_ref()
            .unwrap()
            .open_slaughter_sites
            .contains(&first)
    );
    assert!(
        matches!(order(&view), Some(SimCommand::SlaughterHerd { building_id, livestock_ids, .. })
        if building_id == second && livestock_ids == [sheep as i32])
    );
}

#[test]
fn overlapping_shops_share_one_flock_and_never_reuse_pending_animals() {
    let mut engine = village();
    place_for(&mut engine, "steppe_slaughter_site", 0, 7, 16);
    place_for(&mut engine, "steppe_slaughter_site", 0, 11, 16);
    for x in 7..12 {
        place_for(&mut engine, "steppe_herd_sheep", 0, x, 14);
        place_for(&mut engine, "steppe_herd_sheep", 0, x, 2);
    }
    let view = staffed(&mut engine);
    let sites = Sites::observe(&view, view.desktop_city.as_ref().unwrap());
    // Five reachable sheep yield 300, not 600 from counting either the
    // second shop or the five animals grazing far from both.
    assert!(civilization::needs_pasture(&sites, "steppe_pasture", 2));
    let first = order(&view).unwrap();
    let SimCommand::SlaughterHerd {
        livestock_ids: ref batch,
        ..
    } = first
    else {
        unreachable!()
    };
    assert_eq!(batch.len(), 3);
    engine.step(std::slice::from_ref(&first));
    let Some(SimCommand::SlaughterHerd { livestock_ids, .. }) = order(&staffed(&mut engine)) else {
        panic!("the second shop can still process the remaining pair")
    };
    assert_eq!(livestock_ids.len(), 2);
    assert!(livestock_ids.iter().all(|id| !batch.contains(id)));
}
