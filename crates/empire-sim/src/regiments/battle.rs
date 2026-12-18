use empire_contracts::generated::{
    CombatStance, DiplomaticStance, EntityActionState, RegimentArchetype, SimEvent, Vec2i,
};

use super::config::RegimentRules;
use crate::{
    engine::{Entity, World},
    math::atan2_milli_deg,
    rules::has_truce,
};

fn archetype(world: &World, member: u32) -> Option<RegimentArchetype> {
    let army = world.regiments.as_ref()?;
    army.groups
        .get(army.membership.get(&member)?)
        .map(|r| r.archetype)
}

/// Melee and projectile impacts both pass through this multiplier after ordinary armor.
pub(crate) fn scale_damage(world: &World, source: Option<u32>, target: u32, damage: i32) -> i32 {
    let Some(army) = &world.regiments else {
        return damage;
    };
    // A launched arrow retains its source entity ID after the archer dies and leaves its group.
    let actor_type = |id| {
        world
            .entities
            .get(id)
            .and_then(|e| world.get_def_for_entity(e).archetype)
    };
    let (Some(source), Some(target)) = (source.and_then(actor_type), actor_type(target)) else {
        return damage;
    };
    let scaled = i64::from(damage) * i64::from(army.rules.counter_permille(source, target)) / 1000;
    scaled.clamp(1, i64::from(i32::MAX)) as i32
}

pub(crate) fn charge_and_brace(world: &World, id: u32) -> Option<(bool, bool)> {
    archetype(world, id).map(|kind| {
        (
            matches!(
                kind,
                RegimentArchetype::LightCavalry | RegimentArchetype::HeavyCavalry
            ),
            kind == RegimentArchetype::Spear,
        )
    })
}

pub(crate) fn interrupt(world: &mut World, id: u32) -> bool {
    let Some(group) = world.regiments.as_ref().and_then(|army| {
        army.membership
            .get(&id)
            .and_then(|key| army.groups.get(key))
    }) else {
        return false;
    };
    if group.blocked_until > world.tick {
        halt(world.entities.get_mut(id).expect("combat actor"));
        return true;
    }
    if !group.cohesion.disengaging() {
        return false;
    }
    // Broken ranks cannot attack, charge or brace. Keep the movement plan
    // (including fresh player orders) and the ordinary weapon cooldown.
    let e = world.entities.get_mut(id).expect("combat actor");
    e.attack_cooldown_ticks = (e.attack_cooldown_ticks - 1).max(0);
    e.bracing = false;
    e.charge_ready = false;
    e.charge_dist_milli = 0;
    true
}

/// Run before any actor can resolve a strike. The first contact freezes one whole mounted
/// formation once. Regiment and entity IDs give simultaneous contacts a stable ordering.
pub(crate) fn intercept_charges(world: &mut World, nearby: impl Fn(i32, i32, i32) -> Vec<i32>) {
    let Some(army) = &world.regiments else { return };
    if world.treaty_remaining_ticks > 0 || army.groups.is_empty() {
        return;
    }
    let mut contacts = Vec::new();
    for group in army.groups.values() {
        if group.blocked_until > world.tick
            || group.cohesion.disengaging()
            || !matches!(
                group.archetype,
                RegimentArchetype::LightCavalry | RegimentArchetype::HeavyCavalry
            )
        {
            continue;
        }
        let side = &world.players[&group.owner];
        let mut nearest = None;
        for rider in group
            .members
            .iter()
            .filter_map(|&id| world.entities.get(id))
        {
            if !rider.charge_ready || rider.hp <= 0 || rider.garrisoned_in_id.is_some() {
                continue;
            }
            for candidate in nearby(rider.x, rider.y, army.rules.brace_reach_milli) {
                let candidate = candidate as u32;
                let Some(defender) = army
                    .membership
                    .get(&candidate)
                    .and_then(|id| army.groups.get(id))
                else {
                    continue;
                };
                if defender.archetype != RegimentArchetype::Spear
                    || defender.cohesion.disengaging()
                    || defender.stance == CombatStance::NoAttack
                    || side.stance(defender.owner) != DiplomaticStance::Enemy
                    || has_truce(side, defender.owner, world.tick)
                {
                    continue;
                }
                let spear = world
                    .entities
                    .get(candidate)
                    .expect("spatial candidate exists");
                if !spear.bracing || spear.hp <= 0 || spear.garrisoned_in_id.is_some() {
                    continue;
                }
                if let Some(distance) = frontal_contact(rider, spear, &army.rules) {
                    let key = (distance, defender.id, spear.id, rider.id, rider.x, rider.y);
                    if nearest.is_none_or(|best| key < best) {
                        nearest = Some(key);
                    }
                }
            }
        }
        if let Some((_, defender, _, _, x, y)) = nearest {
            contacts.push((group.id, defender, Vec2i { x, y }));
        }
    }
    for (riders, pikes, at) in contacts {
        let army = world.regiments.as_mut().expect("regiments inspected above");
        let regiment = army.groups.get_mut(&riders).expect("intercepted regiment");
        regiment.blocked_until = world.tick.saturating_add(army.rules.charge_block_ticks);
        world.events.push(SimEvent::ChargeBlocked {
            tick: world.tick,
            regiment_id: riders as i32,
            by_regiment_id: pikes as i32,
            at,
        });
    }
}

fn frontal_contact(rider: &Entity, spear: &Entity, rules: &RegimentRules) -> Option<i64> {
    let dx = rider.x - spear.x;
    let dy = rider.y - spear.y;
    let squared = i64::from(dx).pow(2) + i64::from(dy).pow(2);
    let velocity = rider.previous_velocity.as_ref()?;
    if squared > i64::from(rules.brace_reach_milli).pow(2)
        || i64::from(velocity.x) * i64::from(dx) + i64::from(velocity.y) * i64::from(dy) >= 0
    {
        return None;
    }
    let delta =
        (atan2_milli_deg(dy, dx) - spear.facing_milli_deg + 180_000).rem_euclid(360_000) - 180_000;
    (delta.abs() <= rules.brace_angle_milli_deg).then_some(squared)
}

pub(crate) fn halt(actor: &mut Entity) {
    actor.charge_ready = false;
    actor.charge_dist_milli = 0;
    actor.cancel_march();
    actor.target_entity_id = None;
    actor.explicit_attack_target_id = None;
    if !actor.waypoints.is_empty() {
        actor.replace_waypoints(Vec::new());
    }
    actor.action = EntityActionState::Idle;
}
