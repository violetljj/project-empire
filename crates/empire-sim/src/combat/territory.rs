use super::{frame::footprint, point, sq_distance, wildlife::step_toward};
use crate::engine::World;
use crate::math::{atan2_milli_deg, cos_deg_milli, sin_deg_milli};
use crate::nav::{
    TravelProfile, building_strike_reach, clear_sweep, in_building_strike_range, plan_route,
};
use empire_contracts::generated::{
    EntityActionState as Action, EntityDefFootprintShape, Vec2i, WildlifeBehaviorDef,
    WildlifeBehaviorDefTemperament as Temperament,
};

fn pursue(world: &mut World, id: u32, goal: &Vec2i, speed: i32, profile: TravelProfile<'_>) {
    let animal = world.entities.get(id).expect("animal exists");
    if clear_sweep(&world.nav, &point(animal), goal, profile) {
        world
            .entities
            .get_mut(id)
            .expect("animal exists")
            .waypoints
            .clear();
        step_toward(world, id, goal, speed, profile, None);
        return;
    }
    if animal.waypoints.is_empty() || world.tick % 24 == id % 24 {
        let waypoints = plan_route(&world.nav, &point(animal), goal, profile, None);
        world
            .entities
            .get_mut(id)
            .expect("animal exists")
            .replace_waypoints(waypoints);
    }
    let next = world
        .entities
        .get(id)
        .expect("animal exists")
        .waypoints
        .first()
        .cloned();
    let advanced = next
        .as_ref()
        .is_some_and(|next| step_toward(world, id, next, speed, profile, None));
    let animal = world.entities.get_mut(id).expect("animal exists");
    if !advanced {
        animal.waypoints.clear();
        animal.action = Action::Idle;
    } else if next.as_ref() == Some(&point(animal)) {
        animal.waypoints.remove(0);
    }
}

pub(super) fn territory(
    world: &mut World,
    id: u32,
    behavior: &WildlifeBehaviorDef,
    nearest: Option<u32>,
    profile: TravelProfile<'_>,
) {
    // A resting animal with a home cannot change state without a target.
    // Do not invalidate the neutral map projection for this no-op.
    let resting = world.entities.get(id).expect("animal exists");
    if resting.wildlife_home.is_some()
        && !resting.wildlife_enraged
        && !resting.wildlife_returning
        && resting.target_entity_id.is_none()
        && (behavior.temperament != Temperament::Aggressive || nearest.is_none())
    {
        return;
    }
    let animal = world.entities.get_mut(id).expect("animal exists");
    let coordinate = point(animal);
    let home = animal.wildlife_home.get_or_insert(coordinate).clone();
    let animal = world.entities.get(id).expect("animal exists");
    let leash = i64::from(behavior.leash_radius_milli).pow(2);
    let disengaged = animal.wildlife_enraged
        && (animal
            .target_entity_id
            .and_then(|id| world.entities.get(id))
            .is_none_or(|target| {
                target.action == Action::Dead
                    || target.garrisoned_in_id.is_some()
                    || world
                        .players
                        .get(&target.owner_id)
                        .is_some_and(|p| p.defeated)
                    || sq_distance(target.x, target.y, home.x, home.y) > leash
            })
            || sq_distance(animal.x, animal.y, home.x, home.y) > leash);
    let animal = world.entities.get_mut(id).expect("animal exists");
    if disengaged {
        animal.wildlife_enraged = false;
        animal.target_entity_id = None;
        animal.waypoints.clear();
        animal.wildlife_returning = true;
    }
    if animal.wildlife_returning {
        pursue(
            world,
            id,
            &home,
            behavior.chase_speed_milli_per_tick,
            profile,
        );
        let animal = world.entities.get_mut(id).expect("animal exists");
        if point(animal) == home {
            animal.wildlife_returning = false;
            animal.action = Action::Idle;
        }
        return;
    }
    if animal.target_entity_id.is_none()
        && behavior.temperament == Temperament::Aggressive
        && let Some(nearest) = nearest
    {
        animal.target_entity_id = Some(nearest);
        animal.wildlife_enraged = true;
    }
    let animal = world.entities.get(id).expect("animal exists");
    let Some(target) = animal
        .target_entity_id
        .and_then(|id| world.entities.get(id))
    else {
        return;
    };
    let Some(weapon) = world
        .get_def_for_entity(animal)
        .combat
        .as_ref()
        .and_then(|combat| combat.weapons.first())
    else {
        return;
    };
    let def = world.get_def_for_entity(target);
    let goal = point(target);
    let in_range = if def.footprint.shape == EntityDefFootprintShape::Grid {
        let reach = building_strike_reach(
            weapon.max_range_milli,
            weapon.projectile_speed_milli_per_tick,
            profile.radius,
            0,
        );
        in_building_strike_range(&point(animal), &goal, footprint(target, def), reach)
    } else {
        sq_distance(animal.x, animal.y, target.x, target.y)
            <= i64::from(weapon.max_range_milli + def.footprint.radius_milli.unwrap_or(300)).pow(2)
    };
    if in_range {
        let animal = world.entities.get_mut(id).expect("animal exists");
        animal.waypoints.clear();
        animal.action = Action::Attacking;
        animal.facing_milli_deg = atan2_milli_deg(goal.y - animal.y, goal.x - animal.x);
    } else {
        pursue(
            world,
            id,
            &goal,
            behavior.chase_speed_milli_per_tick,
            profile,
        );
    }
}

pub(super) fn flee(world: &mut World, id: u32, threat: u32, speed: i32, ground: TravelProfile<'_>) {
    let animal = world.entities.get(id).expect("animal exists");
    let threat = world
        .entities
        .get(threat)
        .expect("fleeing animal has a detected threat");
    let (x, y) = (animal.x, animal.y);
    let direction = if (x, y) == (threat.x, threat.y) {
        (id % 360) as i32
    } else {
        atan2_milli_deg(y - threat.y, x - threat.x) / 1000
    };
    let animal = world.entities.get_mut(id).expect("animal exists");
    animal.waypoints.clear();
    animal.action = Action::Idle;
    for offset in [0, 45, -45, 90, -90] {
        let angle = direction + offset;
        let goal = Vec2i {
            x: x + cos_deg_milli(angle),
            y: y + sin_deg_milli(angle),
        };
        if step_toward(world, id, &goal, speed, ground, None) {
            break;
        }
    }
}
