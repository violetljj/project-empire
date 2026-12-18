use super::{PlayerView, SimCommand, Sites, redeem};
use crate::desktop_ai::economy::signature_tests::{opening_with_rival, place_for};
use empire_contracts::generated::{
    DesktopHudCaptive, DesktopHudCaptiveStatus, DesktopHudTemple,
    SimCommandRedeemCaptiveMode as Mode,
};

fn exchange(view: &PlayerView) -> Mode {
    let sites = Sites::observe(view, view.desktop_city.as_ref().unwrap());
    let Some(SimCommand::RedeemCaptive {
        entity_id: 100,
        mode,
        ..
    }) = redeem(&sites)
    else {
        panic!("the final temple tier has one spare captive");
    };
    mode
}

#[test]
fn surplus_captives_supply_resources_when_a_quarry_worker_cannot_be_used() {
    let mut engine = opening_with_rival("stagedBuilding", false);
    let initial = engine.world().desktop_player_view(0).unwrap();
    let rules = initial
        .desktop_city
        .as_ref()
        .unwrap()
        .rules
        .as_ref()
        .unwrap();
    let stages = rules.staged_building.as_ref().unwrap();
    let laborer = &rules.capture.as_ref().unwrap().laborer_def_id;
    let altar = place_for(&mut engine, &stages.building_def_id, 0, 15, 7);
    place_for(&mut engine, "stone_mine", -1, 5, 7);
    engine.world_mut().update_fog();
    let mut view = engine.world().desktop_player_view(0).unwrap();
    let hud = view
        .desktop_city
        .as_mut()
        .unwrap()
        .mechanics
        .as_mut()
        .unwrap();
    hud.temples = Some(vec![DesktopHudTemple {
        entity_id: altar,
        level: stages.stages.len() as i32,
        target_age: None,
        remaining_ticks: None,
    }]);
    hud.captives = Some(vec![DesktopHudCaptive {
        entity_id: 100,
        former_owner_id: 1,
        target_entity_id: None,
        building_id: Some(altar),
        status: DesktopHudCaptiveStatus::Held,
    }]);

    view.population = view.population_cap;
    assert_eq!(exchange(&view), Mode::Resources);

    // A free bed is not necessarily enough for the configured laborer.
    std::sync::Arc::make_mut(&mut view.resolved_defs)
        .get_mut(laborer)
        .unwrap()
        .population_cost = 2;
    view.population_cap += 1;
    assert_eq!(exchange(&view), Mode::Resources);
    view.population_cap += 1;
    assert_eq!(exchange(&view), Mode::Labor);

    // A discovered quarry outside current sight cannot receive the automatic job.
    view.fog = vec![1; view.fog.len()].into();
    assert_eq!(exchange(&view), Mode::Resources);
}
