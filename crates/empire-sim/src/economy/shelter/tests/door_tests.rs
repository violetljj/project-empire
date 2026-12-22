use super::*;

fn quiet() -> (Engine, u32, u32) {
    let mut engine = facing(Some("frostwolf_jarldom"));
    let w = engine.world_mut();
    let town = place(w, "town_center", 0, 8, 8);
    place(w, "farm", 0, 3, 9);
    let people: Vec<_> = (8..14).map(|y| place(w, "villager", 0, 6, y)).collect();
    residents::step(w);
    let sentry = place(w, "militia", 1, 16, 10);
    shelter(w, town, &people);
    let center = point(w.entities.get(town).unwrap());
    for (n, &id) in people.iter().enumerate() {
        let person = w.entities.get_mut(id).unwrap();
        person.x = center.x;
        person.y = center.y + if n.is_multiple_of(2) { 2500 } else { -2500 };
    }
    (engine, town, sentry)
}
fn inside(w: &World, id: u32) -> usize {
    w.entities.get(id).unwrap().garrisoned_ids.len()
}
fn calm(w: &World) -> u32 {
    w.residents.as_ref().unwrap().shelter_settings().calm
}
#[test]
fn only_a_small_crew_leaves_by_the_other_legal_gate_after_a_quiet_watch() {
    let (mut engine, town, sentry) = quiet();
    let w = engine.world_mut();
    let wait = calm(w);
    review(w, 20);
    assert!(w.shelter_watches[&0].refuges[0].1.gate.is_some());
    review(w, 20 + wait - 1);
    assert_eq!(inside(w, town), 6);
    review(w, 20 + wait);
    assert!((3..6).contains(&inside(w, town)));
    for person in w
        .entities
        .iter()
        .filter(|e| e.def_id == "villager" && e.garrisoned_in_id.is_none())
    {
        assert!(
            distance_sq(&point(person), &point(w.entities.get(sentry).unwrap())) > 9_000u128.pow(2)
        );
        assert!(can_interact(w, person, w.entities.get(town).unwrap()));
    }
    let left = inside(w, town);
    review(w, 20 + wait * 2);
    assert_eq!(inside(w, town), left);
    let guard = w.entities.get_mut(sentry).unwrap();
    guard.x -= 3_000;
    guard.action = Action::Moving;
    review(w, 30 + wait * 2);
    assert!(
        w.entities
            .iter()
            .filter(|e| e.def_id == "villager")
            .all(|e| e.garrisoned_in_id == Some(town) || e.garrison_order.is_some())
    );
}
#[test]
fn a_moving_sentry_another_raider_a_manual_bell_or_exposed_job_blocks_the_exit() {
    let (mut engine, town, sentry) = quiet();
    let w = engine.world_mut();
    let wait = calm(w);
    review(w, 20);
    w.entities.get_mut(sentry).unwrap().x += 300;
    review(w, 20 + wait);
    assert_eq!(inside(w, town), 6);
    w.entities.get_mut(sentry).unwrap().action = Action::Moving;
    review(w, 20 + wait * 2);
    assert_eq!(inside(w, town), 6);
    w.entities.get_mut(sentry).unwrap().action = Action::Idle;
    let rider = place(w, "knight", 1, 16, 9);
    w.update_fog();
    review(w, 20 + wait * 3);
    review(w, 20 + wait * 4);
    assert_eq!(inside(w, town), 6);
    w.kill_entity(rider);
    let exposed = place(w, "farm", 0, 13, 9);
    review(w, 20 + wait * 5);
    review(w, 20 + wait * 6);
    assert_eq!(inside(w, town), 6);
    w.kill_entity(exposed);
    town_bell(w, &mut Workers::default(), 0, town, true);
    review(w, 20 + wait * 7);
    review(w, 20 + wait * 8);
    assert_eq!(inside(w, town), 6);
}
