//! A packed column in pursuit can contain three different motion states.
use super::*;
use empire_contracts::generated::CombatStance;

#[test]
fn an_automatic_rear_rank_can_step_as_a_file_but_never_pushes_a_guard_or_an_explicit_attack() {
    let mut engine = arena();
    let world = engine.world_mut();
    for y in [7, 9] {
        world.nav.stamp_obstacle(6, y, 9, 1, 1, None);
    }
    let mut ids = Vec::new();
    for x in [7500, 8100, 8700] {
        ids.push(put(world, "spearman", x, 8500, Some((12500, 8500))));
    }
    let foe = put(world, "knight", 12500, 8500, None);
    world.entities.get_mut(foe).unwrap().owner_id = 1;
    let mut m = MovementSystem::default();
    m.collect(world, &mut |_| {});
    m.frame.rebuild(m.movers.iter().map(|b| b.a));
    for (&id, action) in ids
        .iter()
        .zip([Action::Moving, Action::Idle, Action::Attacking])
    {
        let e = world.entities.get_mut(id).unwrap();
        e.stance = CombatStance::Defensive;
        e.action = action;
        e.target_entity_id = Some(foe);
        let job = m.memory.get_mut(&id).unwrap();
        job.job_id = Some(foe);
        job.job = Some(Vec2i { x: 12500, y: 8500 });
        if action == Action::Moving {
            e.attack_move_target = job.job.clone();
            job.engaged = true;
        }
        m.stalled.insert(id as i32);
    }
    // Test the file pass separately: a second person can always ask to
    // move too, but neither may displace the front in these four cases.
    world.tick = 120;
    let front = ids[2];
    for mask in 0..4 {
        let e = world.entities.get_mut(front).unwrap();
        e.explicit_attack_target_id = (mask == 0).then_some(foe);
        e.guard_target_id = (mask == 1).then_some(ids[1]);
        e.attack_cooldown_ticks = i32::from(mask == 2);
        e.last_combat_tick = (mask == 3).then_some(115);
        m.velocities.clear();
        m.clear_files(world);
        assert!(!m.velocities.contains_key(&(front as i32)));
    }
    world.entities.get_mut(front).unwrap().last_combat_tick = None;
    m.velocities.clear();
    m.clear_files(world);
    m.contact.resolve(&m.frame, &mut m.velocities, |_| None);
    for id in ids {
        let velocity = &m.velocities[&(id as i32)];
        assert!(velocity.x > 0 && velocity.y == 0);
        assert_eq!(world.entities.get(id).unwrap().target_entity_id, Some(foe));
    }
}
