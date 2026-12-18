use super::{Plot, Sites};
use crate::desktop_ai::economy::signature_tests::{opening_with_rival, place_for};

#[test]
fn a_living_herd_blocks_a_foundation_but_only_discourages_a_neighbour() {
    let mut engine = opening_with_rival("herd", false);
    engine.install_gameplay_systems();
    engine.world_mut().update_fog();
    let view = engine.world().desktop_player_view(0).unwrap();
    let sites = Sites::observe(&view, view.desktop_city.as_ref().unwrap());
    let def = &view.resolved_defs["house"];
    let land = sites.find(def, (10, 10), 0, 12, true).unwrap();
    let next = Plot {
        x: land.x + land.width,
        ..land
    };
    let before = sites.access_penalty(def, next);
    place_for(
        &mut engine,
        "steppe_herd_horse",
        0,
        land.x + land.width - 1,
        land.y,
    );
    engine.world_mut().update_fog();
    let view = engine.world().desktop_player_view(0).unwrap();
    let sites = Sites::observe(&view, view.desktop_city.as_ref().unwrap());
    assert!(!sites.fits(def, land));
    assert!(sites.access_penalty(def, next) > before);
}

#[test]
fn a_parked_scout_blocks_the_center_of_a_passable_foundation() {
    let farm = Plot {
        x: 12,
        y: 40,
        width: 3,
        height: 3,
    };
    let scout = [(13_500, 41_500)];
    assert!(farm.center_is_blocked(&scout));
    assert!(!Plot { x: 14, ..farm }.center_is_blocked(&scout));
}
