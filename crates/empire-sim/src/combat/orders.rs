use empire_contracts::generated::{
    DiplomaticStance, EntityActionState as Action, SimCommand, Vec2i,
};

use super::{inside_garrison, is_entity_visible, point, tagged, treaty_protects};
use crate::{
    engine::{Entity, World},
    math::milli_to_tile,
    rules::has_truce,
};

pub(super) fn handle(world: &mut World, command: &SimCommand) -> bool {
    match command {
        SimCommand::AttackTarget {
            player_id,
            entity_ids,
            target_entity_id,
            ..
        } => attack_target(world, *player_id, entity_ids, *target_entity_id),
        SimCommand::AttackGround {
            player_id,
            entity_ids,
            target,
            ..
        } => attack_ground(world, *player_id, entity_ids, target),
        _ => return false,
    }
    true
}

pub(super) fn target_allowed(world: &World, owner: i32, target: &Entity) -> bool {
    target.action != Action::Dead
        && !inside_garrison(target)
        && world.players.get(&owner).is_some_and(|player| {
            !has_truce(player, target.owner_id, world.tick)
                && !treaty_protects(world, owner, target.owner_id)
        })
        && (!target.stealthed || is_entity_visible(world, owner, target))
}

fn attack_target(world: &mut World, owner: i32, ids: &[u32], target_id: u32) {
    let Some(target) = world
        .entities
        .get(target_id)
        .filter(|target| target_allowed(world, owner, target))
    else {
        return;
    };
    let def = world.get_def_for_entity(target);
    let prey = def.wildlife_behavior.is_some();
    if prey && (target.resource_felled || target.hp <= 0) {
        return;
    }
    let player = &world.players[&owner];
    let stance = player.stance(target.owner_id);
    if stance == DiplomaticStance::Ally {
        return;
    }
    let team = player.team;
    let aim = point(target);
    let explicit =
        (stance == DiplomaticStance::Neutral || prey || super::targeting::herd_stock(world, def))
            .then_some(target_id);
    for &id in ids {
        let Some(unit) = world.entities.get(id).filter(|unit| eligible(unit, owner)) else {
            continue;
        };
        let def = world.get_def_for_entity(unit);
        if def.combat.is_none() {
            continue;
        }
        let path = (def.locomotion.is_some() && unit.mounted_on_wall_id.is_none()).then(|| {
            world.nav.find_path(
                &point(unit),
                &aim,
                def.footprint.passability_mask,
                None,
                Some(team),
                true,
            )
        });
        let unit = world
            .entities
            .get_mut(id)
            .expect("command recipient exists");
        unit.cancel_march();
        unit.attack_ground_target = None;
        unit.explicit_attack_target_id = explicit;
        unit.target_entity_id = Some(target_id);
        unit.gather_target_id = None;
        unit.action = Action::Attacking;
        if let Some(path) = path {
            unit.replace_waypoints(path);
        }
    }
}

fn attack_ground(world: &mut World, owner: i32, ids: &[u32], aim: &Vec2i) {
    if !world
        .nav
        .in_bounds(milli_to_tile(aim.x), milli_to_tile(aim.y))
    {
        return;
    }
    for &id in ids {
        let Some(unit) = world.entities.get(id).filter(|unit| {
            eligible(unit, owner) && unit.is_complete && unit.garrisoned_in_id.is_none()
        }) else {
            continue;
        };
        let def = world.get_def_for_entity(unit);
        if !tagged(def, "siege")
            || !def.combat.as_ref().is_some_and(|combat| {
                combat.weapons.iter().any(|weapon| {
                    weapon.splash_radius_milli > 0 && weapon.projectile_speed_milli_per_tick > 0
                })
            })
        {
            continue;
        }
        let unit = world
            .entities
            .get_mut(id)
            .expect("command recipient exists");
        unit.cancel_march();
        unit.action = Action::Attacking;
        unit.attack_ground_target = Some(aim.clone());
        unit.target_entity_id = None;
        unit.gather_target_id = None;
        unit.replace_waypoints(Vec::new());
    }
}

fn eligible(unit: &Entity, owner: i32) -> bool {
    unit.owner_id == owner && unit.action != Action::Dead && !inside_garrison(unit)
}
