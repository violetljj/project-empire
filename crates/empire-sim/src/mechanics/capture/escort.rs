use empire_contracts::generated::{CombatStance, EntityActionState as Action, SIM_TPS};

use super::{Captive, idle, route};
use crate::{
    engine::{Entity, World, can_interact, interaction_path},
    mechanics::rules,
};

fn distance(a: &Entity, b: &Entity) -> i64 {
    i64::from(a.x - b.x).pow(2) + i64::from(a.y - b.y).pow(2)
}

pub(super) fn advance(world: &mut World, id: u32) {
    let captive = world.mechanics.as_ref().expect("captive state").captives[&id];
    if world.entities.get(id).is_none_or(|e| e.hp <= 0) {
        world
            .mechanics
            .as_mut()
            .expect("captive state")
            .captives
            .remove(&id);
        restore_escort(world, captive);
        return;
    }
    let Some(escort_id) = captive.escort else {
        if captive
            .altar
            .and_then(|a| world.entities.get(a))
            .is_none_or(|altar| altar.hp <= 0 || altar.owner_id != captive.owner)
        {
            release(world, id, captive);
        }
        return;
    };
    let Some(escort) = world
        .entities
        .get(escort_id)
        .filter(|e| e.hp > 0 && e.owner_id == captive.owner)
    else {
        release(world, id, captive);
        return;
    };
    let (x, y, z) = (escort.x, escort.y, escort.z);
    let unit = world.entities.get_mut(id).expect("living captive");
    unit.x = x;
    unit.y = y;
    unit.z = z;
    // Tactical interceptions and route planning need not rescan a district each tick.
    if !(world.tick.wrapping_add(id)).is_multiple_of(SIM_TPS) {
        return;
    }
    let escort = world.entities.get(escort_id).expect("living escort");
    if escort.garrisoned_in_id.is_some() {
        return;
    }
    let rule = rules(world, captive.owner)
        .expect("capturing seat")
        .mechanics
        .capture
        .as_ref()
        .expect("capturing rules");
    let radius = i64::from(rule.rescue_radius_milli).pow(2);
    let mut guards = 0;
    let mut rescuers = 0;
    for e in world.entities.iter().filter(|e| {
        e.hp > 0
            && e.garrisoned_in_id.is_none()
            && (e.owner_id == captive.former || e.owner_id == captive.owner)
            && distance(e, escort) <= radius
            && {
                let def = world.get_def_for_entity(e);
                def.locomotion.is_some() && def.tags.iter().any(|tag| tag == "military")
            }
    }) {
        if e.owner_id == captive.former {
            rescuers += 1;
        } else {
            guards += 1;
        }
    }
    let pressure = if rescuers > guards {
        captive.rescue_ticks + SIM_TPS
    } else {
        0
    };
    if pressure >= 3 * SIM_TPS {
        release(world, id, captive);
        return;
    }
    let altar = world
        .entities
        .iter()
        .filter(|e| {
            e.owner_id == captive.owner
                && e.hp > 0
                && e.is_complete
                && rule.altar_def_ids.contains(&e.def_id)
        })
        .min_by_key(|e| (distance(e, escort), e.id));
    let altar_id = altar.map(|a| a.id);
    let (travel, reroute) = route::observe(escort, world.tick, captive.travel);
    let entry = world
        .mechanics
        .as_mut()
        .expect("captive state")
        .captives
        .get_mut(&id)
        .expect("registered captive");
    entry.rescue_ticks = pressure;
    entry.altar = altar_id;
    entry.travel = Some(travel);
    let Some(altar_id) = altar_id else {
        return;
    };
    let escort = world.entities.get(escort_id).expect("living escort");
    let altar = world.entities.get(altar_id).expect("living altar");
    if can_interact(world, escort, altar) {
        world
            .entities
            .get_mut(id)
            .expect("living captive")
            .garrisoned_in_id = Some(altar_id);
        let state = world.mechanics.as_mut().expect("capture rules enabled");
        state
            .captives
            .get_mut(&id)
            .expect("registered captive")
            .escort = None;
        state
            .capture_totals
            .entry(captive.owner)
            .or_default()
            .delivered += 1;
        restore_escort(world, captive);
        return;
    }
    if !reroute
        && escort.action == Action::Moving
        && !escort.waypoints.is_empty()
        && captive.altar == Some(altar_id)
        && escort.march_goal.is_none()
        && escort.attack_move_target.is_none()
    {
        return;
    }
    let route = if reroute {
        route::detour(world, escort, altar, travel.retries)
    } else {
        interaction_path(world, escort, altar)
    };
    if !route.is_empty() {
        let e = world.entities.get_mut(escort_id).expect("living escort");
        idle(e);
        e.replace_waypoints(route);
        e.action = Action::Moving;
        e.stance = CombatStance::NoAttack;
    }
}

fn restore_escort(world: &mut World, captive: Captive) {
    if let Some(e) = captive
        .escort
        .and_then(|id| world.entities.get_mut(id))
        .filter(|e| e.hp > 0 && e.owner_id == captive.owner)
    {
        idle(e);
        e.stance = captive.stance;
    }
}

fn release(world: &mut World, id: u32, captive: Captive) {
    restore_escort(world, captive);
    let e = world.change_entity_owner(id, captive.former);
    e.garrisoned_in_id = None;
    idle(e);
    // Walk the injured unit out of the captor's reach; release itself grants no
    // displacement, healing or protection against a genuine second interception.
    route::withdraw(world, id);
    let m = world.mechanics.as_mut().expect("captive state");
    m.captives.remove(&id);
    m.capture_totals.entry(captive.owner).or_default().rescued += 1;
    world.recompute_populations();
}
