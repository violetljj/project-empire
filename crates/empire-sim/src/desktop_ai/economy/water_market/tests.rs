use super::*;
use crate::desktop_ai::economy::signature_tests::{opening_with_rival, place_for};
use crate::engine::PlayerView;
use empire_contracts::generated::EntityActionState;

fn markets() -> (PlayerView, u32, u32) {
    let mut e = opening_with_rival("mercenary", false);
    let a = place_for(&mut e, "market", 0, 4, 4);
    let b = place_for(&mut e, "market", 0, 16, 16);
    e.world_mut().update_fog();
    let mut view = e.world().desktop_player_view(0).unwrap();
    view.age = AgeId::Imperial;
    view.resources.gold = 2000;
    view.population_cap = 60;
    (view, a, b)
}

fn selected(v: &PlayerView) -> Option<u32> {
    let city = v.desktop_city.as_ref().unwrap();
    match hire(&Sites::observe(v, city))? {
        SimCommand::HireMercenaries { building_id, .. } => Some(building_id),
        other => panic!("Expected a mercenary purchase, got {other:?}"),
    }
}

// In the Twin River match civilian foot traffic closed every gap left by
// units outside the first market. A stationary-obstacle check missed it.
#[test]
fn a_busy_frontage_redirects_hires_then_clears_without_a_cooldown() {
    let (mut view, a, b) = markets();
    assert_eq!(selected(&view), Some(a));
    let mut worker = view.own_entities[0].clone();
    worker.def_id = "villager".into();
    worker.action = EntityActionState::Moving;
    worker.id = 7000;
    for (x, y) in (4..7).flat_map(|i| [(i, 3), (i, 7), (3, i), (7, i)]) {
        worker.id += 1;
        worker.x = x * 1000 + 500;
        worker.y = y * 1000 + 500;
        view.own_entities.push(worker.clone());
    }
    assert_eq!(selected(&view), Some(b));
    for actor in view.own_entities.iter_mut().filter(|a| a.id > 7000) {
        actor.garrisoned_in_id = Some(b);
    }
    assert_eq!(selected(&view), Some(a));
}

#[test]
fn a_sealed_market_waits_but_one_visible_lane_can_receive_the_company() {
    let (mut view, a, b) = markets();
    view.own_entities.retain(|e| e.id != b);
    let mut fog = vec![0; (view.map_width * view.map_height) as usize];
    // Diagonal squares and the plot itself are not doors.
    for (x, y) in [(3, 3), (7, 3), (7, 7), (3, 7), (5, 5)] {
        fog[(y * view.map_width + x) as usize] = 2;
    }
    view.fog = fog.clone().into();
    assert_eq!(selected(&view), None);
    for y in 1..=3 {
        fog[(y * view.map_width + 5) as usize] = 2;
    }
    view.fog = fog.into();
    assert_eq!(selected(&view), Some(a));
}

// A grove isolates the wide northern forecourt. The south road is the
// only retained exit. The company must fit there, not across both yards.
#[test]
fn recruits_cannot_count_doors_in_the_discarded_courtyard() {
    let (mut view, a, b) = markets();
    let mut fog = vec![0; (view.map_width * view.map_height) as usize];
    for (x, y) in (4..=6)
        .map(|x| (x, 3))
        .chain((7..=12).map(|y| (5, y)))
        .chain((15..=19).flat_map(|x| (15..=19).map(move |y| (x, y))))
    {
        fog[(y * view.map_width + x) as usize] = 2;
    }
    view.fog = fog.into();
    let mut worker = view.own_entities[0].clone();
    worker.def_id = "villager".into();
    worker.x = 5500;
    for y in 7..=12 {
        worker.id = (7000 + y) as u32;
        worker.y = y * 1000 + 500;
        view.own_entities.push(worker.clone());
    }
    assert_eq!(selected(&view), Some(b));
    view.own_entities.retain(|unit| unit.id != b);
    assert_eq!(selected(&view), None);
    view.own_entities.retain(|unit| unit.id < 7000);
    assert_eq!(selected(&view), Some(a));
}
