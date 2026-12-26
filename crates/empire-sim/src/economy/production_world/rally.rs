use crate::economy::{
    can_gather_resource,
    gathering::{has_tag, is_farm},
    is_inside_garrison,
    trade::has_trade_route,
    workers::Workers,
    world_helpers::{footprint, tile_center},
};
use crate::{
    combat::is_entity_visible,
    engine::{Entity, World},
    math::milli_to_tile,
};
use empire_contracts::generated::{
    DiplomaticStance, EntityActionState as Action, EntityDef, EntityKind, RevealMode, SimCommand,
    Vec2i,
};

pub(super) fn default_rally(world: &World, building: &Entity, def: &EntityDef) -> Option<Vec2i> {
    // Post guards already spawn on separate, reachable tiles. Sending them
    // to one automatic flag leaves subsequent guards pushing into the first.
    // Explicit rally orders still go through rally_command.
    if has_tag(def, "vanguard_post") {
        return None;
    }
    let first = def
        .production
        .as_ref()
        .and_then(|prod| prod.trainable_ids.first());
    if def.kind != EntityKind::Building || (first.is_none() && !has_tag(def, "castle")) {
        return None;
    }
    let mask = first
        .and_then(|id| world.base_defs.get(id))
        .unwrap_or(def)
        .footprint
        .passability_mask;
    let (w, h) = footprint(building, def);
    let x = building.tile_x.unwrap_or(milli_to_tile(building.x));
    let y = building.tile_y.unwrap_or(milli_to_tile(building.y));
    let team = world
        .players
        .get(&building.owner_id)
        .map(|owner| owner.team);
    if let Some(yard) = crate::engine::muster::Yard::producer(world, building, (x, y), (w, h)) {
        return yard.rally(world, mask, team, false);
    }
    world
        .nav
        .find_nearest_walkable_tile(x + w / 2, y + h + 1, mask, w.max(h) + 2, team)
        .map(|tile| tile_center(tile.x, tile.y))
}

pub(super) fn rally_command(world: &World, building_id: u32, id: u32) -> Option<SimCommand> {
    let building = world.entities.get(building_id)?;
    let unit = world.entities.get(id)?;
    let def = world.get_def_for_entity(unit);
    let owner = world.players.get(&unit.owner_id)?;
    let player_id = owner.player_id;
    let selected = || vec![id];
    let mut point = building.rally_point.clone()?;
    let mut attack_move = false;
    if let Some(target) = building
        .rally_target_entity_id
        .and_then(|id| world.entities.get(id))
    {
        let other = world.players.get(&target.owner_id);
        let friendly = other.is_some_and(|other| world.mutually_allied(player_id, other.player_id));
        let target_def = world.get_def_for_entity(target);
        let enemy = other.is_some()
            && owner.stance(target.owner_id) == DiplomaticStance::Enemy
            && matches!(target_def.kind, EntityKind::Unit | EntityKind::Building);
        let live = target.action != Action::Dead
            && !is_inside_garrison(target.garrisoned_in_id, target.mounted_on_wall_id);
        let visible = friendly
            || ((world.flags.reveal_mode == RevealMode::Visible
                || world.is_visible(player_id, milli_to_tile(target.x), milli_to_tile(target.y)))
                && is_entity_visible(world, player_id, target));
        let target_id = target.id;
        if enemy {
            attack_move = def.combat.is_some();
            if live && visible && (attack_move || has_tag(def, "monk")) {
                return Some(SimCommand::AttackTarget {
                    player_id,
                    queued: None,
                    entity_ids: selected(),
                    target_entity_id: target_id,
                });
            }
        } else if live {
            let villager = has_tag(def, "villager");
            let foundation = villager
                && target.owner_id == player_id
                && !target.is_complete
                && target_def.kind == EntityKind::Building;
            let gather = target.resource_remaining.unwrap_or_default() > 0
                && can_gather_resource(def, target_def)
                && (!is_farm(target_def) || target.owner_id == player_id)
                && (visible || target_def.locomotion.is_none() || target.resource_felled);
            let reachable_resource = gather && {
                let mut workers = Workers::default();
                workers.refresh(world);
                workers
                    .select_target(world, unit, Some(target_id))
                    .is_some()
            };
            if foundation || reachable_resource {
                return Some(SimCommand::Gather {
                    player_id,
                    queued: None,
                    entity_ids: selected(),
                    resource_entity_id: target_id,
                });
            }
            if villager
                && friendly
                && target.is_complete
                && target.hp < target.max_hp
                && (target_def.kind == EntityKind::Building || has_tag(target_def, "siege"))
            {
                return Some(SimCommand::Repair {
                    player_id,
                    queued: None,
                    entity_ids: selected(),
                    target_entity_id: target_id,
                });
            }
            if has_tag(def, "trade")
                && target_def.kind == EntityKind::Building
                && has_trade_route(world, player_id, target)
            {
                return Some(SimCommand::Trade {
                    player_id,
                    queued: None,
                    entity_ids: selected(),
                    target_market_id: target_id as i32,
                });
            }
            if target.owner_id == player_id && target_def.garrison.is_some() {
                return Some(SimCommand::Garrison {
                    player_id,
                    queued: None,
                    entity_ids: selected(),
                    building_id: target_id,
                });
            }
            if target.owner_id == player_id
                && target_def.kind == EntityKind::Unit
                && target.id != unit.id
                && target.hp > 0
                && target.garrisoned_in_id.is_none()
                && def.locomotion.is_some()
                && def
                    .combat
                    .as_ref()
                    .is_some_and(|combat| !combat.weapons.is_empty())
                && has_tag(def, "military")
            {
                return Some(SimCommand::Guard {
                    player_id,
                    queued: None,
                    entity_ids: selected(),
                    target_entity_id: target_id,
                });
            }
            if friendly && target_def.kind == EntityKind::Unit {
                point = crate::economy::world_helpers::point(target);
            }
        }
    }
    if attack_move {
        Some(SimCommand::AttackMove {
            player_id,
            queued: None,
            entity_ids: selected(),
            target: point,
            formation: None,
            line_end: None,
            facing_milli_deg: None,
        })
    } else {
        Some(SimCommand::Move {
            player_id,
            queued: None,
            entity_ids: selected(),
            target: point,
            formation: None,
            line_end: None,
            facing_milli_deg: None,
        })
    }
}
