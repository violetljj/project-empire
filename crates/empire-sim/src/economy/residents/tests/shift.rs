use super::{place, town};
use empire_contracts::generated::{WorkPriority, WorkplaceStopReason};

#[test]
fn seat_projection_matches_individual_hud_rows_even_with_absent_workers_and_reordered_ids() {
    use crate::engine::PlayerView;
    use empire_contracts::generated::{ResidentState, SimCommandDraftRole};

    let mut engine = town();
    let house = place(&mut engine, "house", 5, 8);
    let farm = place(&mut engine, "farm", 9, 8);
    let [absent, active] = [5, 7].map(|x| place(&mut engine, "villager", x, 6));
    let other = place(&mut engine, "house", 14, 8);
    place(&mut engine, "market", 17, 8);
    let world = engine.world_mut();
    let mut seat = world.player_view(0).unwrap();
    let mut city = world.residents.take().unwrap();
    city.discover(world);
    city.people.get_mut(&absent).unwrap().home = Some(house);
    let worker = city.people.get_mut(&active).unwrap();
    worker.home = Some(house);
    worker.job = Some(farm);
    worker.draft = Some((11, SimCommandDraftRole::Repair));
    worker.state = ResidentState::Drafted;
    let compare = |view: &PlayerView| {
        let mut visited = Vec::new();
        let places = city.observe_owned(view, |actor, person| {
            let row = city.entity_view(actor.id);
            visited.push(actor.id);
            assert_eq!(
                person.map(|p| (p.state, p.draft_group_id, p.job)),
                row.resident_state.map(|s| (s, row.draft_group_id, row.job))
            );
        });
        assert!(
            visited
                .iter()
                .copied()
                .eq(view.own_entities.iter().map(|e| e.id))
        );
        let expected = view
            .own_entities
            .iter()
            .filter_map(|e| {
                let row = city.entity_view(e.id);
                (row.workers.is_some() || row.house_tier.is_some()).then_some((e.id, row))
            })
            .collect::<std::collections::BTreeMap<_, _>>();
        assert_eq!(places, expected);
        assert_eq!(places[&house].residents, Some(2));
    };
    compare(&seat);
    seat.own_entities
        .retain(|e| e.id != absent && e.id != other);
    compare(&seat);
    seat.own_entities.reverse();
    compare(&seat);
}

#[test]
fn a_promotion_reopens_the_old_post_and_equal_distances_still_use_ordered_ids() {
    let mut engine = town();
    let [low, left, right] = [5, 10, 14].map(|x| place(&mut engine, "farm", x, 8));
    let people = [0; 4].map(|_| place(&mut engine, "villager", 13, 6));
    let world = engine.world_mut();
    let mut city = world.residents.take().unwrap();
    city.discover(world);
    for (&id, job) in &mut city.jobs {
        job.slots = 1;
        job.priority = if id == low {
            WorkPriority::Low
        } else {
            WorkPriority::High
        };
    }
    let middle = (world.entities.get(left).unwrap().x + world.entities.get(right).unwrap().x) / 2;
    for id in people {
        world.entities.get_mut(id).unwrap().x = middle;
    }
    city.people.get_mut(&people[0]).unwrap().job = Some(low);
    for _ in 0..2 {
        city.assign(world);
        city.refresh_outputs();
        assert_eq!(
            people.map(|id| city.reserved_workplace(id)),
            [Some(left), Some(right), Some(low), None]
        );
        assert!(city.jobs.values().all(|job| job.assigned == 1));
    }
}

#[test]
fn an_intervening_death_and_owner_change_remove_both_reservations_before_attendance() {
    let mut engine = town();
    let post = place(&mut engine, "farm", 8, 8);
    let [dead, transferred] = [6, 7].map(|x| place(&mut engine, "villager", x, 8));
    let world = engine.world_mut();
    let mut city = world.residents.take().unwrap();
    city.rules.settlement_scan_ticks = 10;
    city.advance(world);
    assert_eq!(city.jobs[&post].assigned, 2);
    for id in [dead, transferred] {
        let view = city.entity_view(id);
        assert_eq!(
            city.resident_status(id),
            Some((view.resident_state.unwrap(), view.job))
        );
    }
    world.entities.get_mut(dead).unwrap().hp = 0;
    world.change_entity_owner(transferred, -1);
    world.tick = 1;
    assert_eq!(city.topology, Some(world.building_topology_version));
    city.advance(world);
    assert!(city.people.is_empty());
    assert_eq!(city.jobs[&post].assigned, 0);
    assert_eq!(
        city.jobs[&post].stop_reason,
        Some(WorkplaceStopReason::NoWorkers)
    );
}
