use super::*;

fn squad() -> (PlayerView, [u32; 3], u32) {
    let (mut view, ids, boat) = scene("landingBuff", "militia", "viking_longboat");
    // These tests explicitly assign the in-view regiment membership below.
    for e in &mut view.own_entities {
        if ids.contains(&e.id) {
            e.regiment_id = None;
            e.stance = CombatStance::Aggressive;
        }
    }
    (view, ids, boat)
}
fn run(c: &mut Campaign, v: &PlayerView, orders: &mut Vec<SimCommand>) {
    c.orders(v, orders, &mut BTreeSet::new(), false, &BTreeSet::new());
}

#[test]
fn an_idle_empty_rendezvous_expires_but_a_real_approach_survives_save_and_review() {
    let (mut v, ids, boat) = squad();
    let mut c = Campaign::default();
    run(&mut c, &v, &mut Vec::new());
    assert_eq!(c.boarding.len(), ids.len());
    let saved = serde_json::to_value(&c).unwrap();
    let mut active: Campaign = serde_json::from_value(saved.clone()).unwrap();
    let mut legacy = saved;
    legacy.as_object_mut().unwrap().remove("ferry_gap");
    let restored: Campaign = serde_json::from_value(legacy).unwrap();
    assert_eq!(restored.ferry_gap, None);
    v.tick += BOARDING_RETRY + 1;
    let mut orders = vec![stop(&ids)];
    run(&mut c, &v, &mut orders);
    assert_eq!(orders, [stop(&ids)]);
    assert_eq!(c.claimed, BTreeSet::from([boat]));
    assert!(c.boarding.is_empty());
    let ship = v
        .own_entities
        .iter()
        .find(|a| a.id == boat)
        .unwrap()
        .clone();
    let actor = v.own_entities.iter_mut().find(|e| e.id == ids[0]).unwrap();
    actor.action = EntityActionState::Moving;
    actor.x = ship.x - 600;
    actor.y = ship.y;
    let mut reserved = BTreeSet::new();
    active.reserve_transit(&v, &mut reserved);
    assert!(ids.iter().all(|i| reserved.contains(i)));
    let mut orders = vec![stop(&ids)];
    run(&mut active, &v, &mut orders);
    assert!(
        orders
            .iter()
            .any(|o| matches!(o,SimCommand::Garrison{entity_ids,..}if entity_ids.len()==ids.len()))
    );
    assert!(!orders.iter().any(|o| matches!(o, SimCommand::Stop { .. })));
}

#[test]
fn a_boat_intercept_does_not_take_a_retreat_or_keep_the_previous_order_hostage() {
    let (mut v, [a, b, c], ship) = squad();
    let mut river = Campaign::default();
    v.own_entities
        .iter_mut()
        .find(|e| e.id == a)
        .unwrap()
        .stance = CombatStance::NoAttack;
    let mut orders = vec![stop(&[a, b, c])];
    run(&mut river, &v, &mut orders);
    assert_eq!(orders[0], stop(&[a]));
    assert_eq!(river.boarding.len(), 2);
    let mut foe = v.own_entities.iter().find(|e| e.id == b).unwrap().clone();
    foe.owner_id = 1;
    foe.id = 991;
    v.visible_enemies.push(foe);
    v.tick += 32;
    let mut claimed = BTreeSet::new();
    river.reserve_transit(&v, &mut claimed);
    assert_eq!(claimed, BTreeSet::from([ship]));
    let mut orders = vec![stop(&[a, b, c])];
    run(&mut river, &v, &mut orders);
    assert_eq!(orders, [stop(&[a, b, c])]);
    assert!(river.boarding.is_empty());
}

#[test]
fn a_shore_raid_and_ferry_cannot_split_a_full_eight_or_inherit_a_fresh_recruit() {
    let (mut v, ids, ship) = squad();
    let mut company = Vec::from(ids);
    let mut soldier = v
        .own_entities
        .iter()
        .find(|e| e.id == ids[0])
        .unwrap()
        .clone();
    for id in 1000..1005 {
        soldier.id = id;
        v.own_entities.push(soldier.clone());
        company.push(id);
    }
    for e in &mut v.own_entities {
        if company.contains(&e.id) {
            e.regiment_id = Some(42);
        }
    }
    let mut river = Campaign::default();
    let mut orders = vec![stop(&company)];
    run(&mut river, &v, &mut orders);
    assert_eq!(orders, [stop(&company)]);
    assert_eq!(river.claimed, BTreeSet::from([ship]));
    assert!(river.boarding.is_empty());
    v.own_entities.retain(|e| e.id != ship);
    let mut foe = soldier.clone();
    foe.id = 2000;
    foe.owner_id = 1;
    v.visible_enemies.push(foe);
    v.tick += 96;
    run(&mut river, &v, &mut orders);
    assert_eq!(orders, [stop(&company)]);
    assert!(river.claimed.is_empty());
}

#[test]
fn no_idle_patrol_claim_without_a_real_order_and_a_departed_ship_loses_its_reservation() {
    let (mut v, ids, ship) = squad();
    let mut river = Campaign::default();
    run(&mut river, &v, &mut Vec::new());
    assert_eq!(river.boarding.len(), 3);
    v.own_entities.retain(|e| e.id != ship);
    v.tick += 1;
    let mut orders = vec![stop(&ids)];
    run(&mut river, &v, &mut orders);
    assert_eq!(orders, [stop(&ids)]);
    assert_eq!(river.ship, None);
    assert!(river.boarding.is_empty() && river.claimed.is_empty());
}
