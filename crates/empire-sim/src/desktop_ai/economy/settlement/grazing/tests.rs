use super::*;
use crate::{
    desktop_ai::economy::{
        signature_tests::{opening_with_rival, place_for},
        town,
    },
    engine::{Engine, PlayerView},
};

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
