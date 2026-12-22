use super::{AdvancingAge, PlayerView, SimCommand, Sites, train};
use crate::desktop_ai::economy::signature_tests::{opening_with_rival, place_for};
use empire_contracts::generated::DesktopHudTemple;

fn producer(view: &PlayerView) -> Option<u32> {
    let sites = Sites::observe(view, view.desktop_city.as_ref().unwrap());
    match train(&sites) {
        Some(SimCommand::Train { building_id, .. }) => Some(building_id),
        _ => None,
    }
}

#[test]
fn an_upgrade_reserves_only_its_own_training_site_until_it_finishes() {
    let mut engine = opening_with_rival("stagedBuilding", false);
    let start = engine.world().desktop_player_view(0).unwrap();
    let rules = start.desktop_city.as_ref().unwrap().rules.as_ref().unwrap();
    let temple = &rules.staged_building.as_ref().unwrap().building_def_id;
    let first = place_for(&mut engine, temple, 0, 15, 7);
    let spare = place_for(&mut engine, "barracks", 0, 4, 3);
    let mut view = engine.world().desktop_player_view(0).unwrap();
    view.population_cap = 30;
    view.resources.food = 500;
    view.resources.gold = 500;
    assert_eq!(producer(&view), Some(first));
    let city = view.desktop_city.as_mut().unwrap();
    city.mechanics.as_mut().unwrap().temples = Some(vec![DesktopHudTemple {
        entity_id: first,
        level: 0,
        target_age: Some(AdvancingAge::Feudal),
        remaining_ticks: Some(1),
    }]);
    assert_eq!(producer(&view), Some(spare));
    view.own_entities.retain(|e| e.id != spare);
    assert_eq!(producer(&view), None);
    let city = view.desktop_city.as_mut().unwrap();
    let stage = &mut city.mechanics.as_mut().unwrap().temples.as_mut().unwrap()[0];
    stage.target_age = None;
    stage.remaining_ticks = None;
    stage.level = 1;
    view.age = super::AgeId::Feudal;
    assert_eq!(producer(&view), Some(first));
}
