use std::collections::BTreeSet;

use empire_contracts::generated::{
    DiplomaticStance, EntityActionState as Action, EntityDef, EntityKind, SimEvent,
};

use crate::engine::{Entity, OrderKind, World};
use crate::math::{atan2_milli_deg, milli_to_tile};
use crate::nav::{SpatialHashGrid, TravelProfile, plan_route};

use super::{
    is_entity_visible, point,
    relic::{is_relic, monastery},
    sq_distance, tagged, veteran_hit_points,
};

pub(super) const HEAL_RANGE: i32 = 4000;
const CONVERT_RANGE: i32 = 7000;

pub(super) fn active(entity: &Entity) -> bool {
    entity.action != Action::Dead && entity.garrisoned_in_id.is_none() && entity.is_complete
}

pub(super) fn healer(def: &EntityDef) -> bool {
    tagged(def, "healer") || tagged(def, "monk")
}

pub(super) fn profile(world: &World, entity: &Entity) -> TravelProfile<'static> {
    let fp = &world.get_def_for_entity(entity).footprint;
    TravelProfile {
        mask: fp.passability_mask,
        radius: fp.radius_milli.unwrap_or(300),
        team: world.players.get(&entity.owner_id).map(|p| p.team),
        excluded_tiles: None,
    }
}

pub(super) fn finish(entity: &mut Entity) {
    entity.action = Action::Idle;
    entity.gather_target_id = None;
    entity.drop_off_target_id = None;
    entity.target_entity_id = None;
    entity.convert_target_id = None;
    entity.convert_progress_ticks = 0;
    entity.replace_waypoints(Vec::new());
}

fn patient(world: &World, monk: &Entity, unit: &Entity) -> bool {
    if unit.id == monk.id
        || unit.owner_id != monk.owner_id
        || !active(unit)
        || unit.hp >= unit.max_hp
    {
        return false;
    }
    let def = world.get_def_for_entity(unit);
    def.kind == EntityKind::Unit
        && def.health.is_some()
        && !tagged(def, "siege")
        && !tagged(def, "ship")
        && !crate::mechanics::packable::packed(world, unit.id)
}

fn can_convert(world: &World, monk: &Entity, target: &Entity) -> bool {
    if world.treaty_remaining_ticks > 0
        || !active(target)
        || target.hp <= 0
        || !world.players.contains_key(&target.owner_id)
        || !world
            .players
            .get(&monk.owner_id)
            .is_some_and(|p| p.stance(target.owner_id) == DiplomaticStance::Enemy)
        || !is_entity_visible(world, monk.owner_id, target)
    {
        return false;
    }
    let def = world.get_def_for_entity(target);
    if def.kind != EntityKind::Unit
        || ["king", "siege", "ship", "transport"]
            .iter()
            .any(|tag| tagged(def, tag))
    {
        return false;
    }
    if world.mechanics.is_some()
        && (crate::rules::has_truce(&world.players[&monk.owner_id], target.owner_id, world.tick)
            || crate::mechanics::subvert::pacified(world, target.id)
            || ["hero", "wagon", "ore_cart", "official"]
                .iter()
                .any(|tag| tagged(def, tag)))
    {
        return false;
    }
    let (x, y) = (milli_to_tile(target.x), milli_to_tile(target.y));
    let sight = world.get_def_for_entity(monk).vision_radius_tiles;
    (sight > 0
        && sq_distance(milli_to_tile(monk.x), milli_to_tile(monk.y), x, y)
            <= i64::from(sight).pow(2))
        || world.is_visible(monk.owner_id, x, y)
}

/// Handle a single healer's command before dispatching the ordinary target order.
pub fn order_monk(world: &mut World, monk_id: u32, target_id: u32, kind: OrderKind) -> bool {
    let (Some(monk), Some(target)) = (world.entities.get(monk_id), world.entities.get(target_id))
    else {
        return false;
    };
    if !active(monk) || !active(target) || !matches!(kind, OrderKind::Gather | OrderKind::Attack) {
        return false;
    }
    if kind == OrderKind::Attack && !super::orders::target_allowed(world, monk.owner_id, target) {
        return false;
    }
    let def = world.get_def_for_entity(monk);
    if !healer(def) {
        return false;
    }
    let carrying = monk.carrying_relic_id.is_some();
    if !carrying && patient(world, monk, target) {
        let monk = world.entities.get_mut(monk_id).expect("healer exists");
        finish(monk);
        monk.target_entity_id = Some(target_id);
        return true;
    }
    if !tagged(def, "monk") {
        return false;
    }
    if kind == OrderKind::Attack
        && !carrying
        && monk.convert_cooldown_ticks == 0
        && can_convert(world, monk, target)
    {
        let monk = world.entities.get_mut(monk_id).expect("monk exists");
        if monk.action != Action::Attacking || monk.convert_target_id != Some(target_id) {
            finish(monk);
            monk.action = Action::Attacking;
            monk.convert_target_id = Some(target_id);
        }
        return true;
    }
    if kind != OrderKind::Gather {
        return false;
    }
    let target_def = world.get_def_for_entity(target);
    if !carrying && target.owner_id == -1 && is_relic(target_def) {
        let monk = world.entities.get_mut(monk_id).expect("monk exists");
        finish(monk);
        monk.action = Action::Gathering;
        monk.gather_target_id = Some(target_id);
        return true;
    }
    if carrying && target.owner_id == monk.owner_id && monastery(target_def) {
        let monk = world.entities.get_mut(monk_id).expect("monk exists");
        finish(monk);
        monk.action = Action::Returning;
        monk.drop_off_target_id = Some(target_id);
        return true;
    }
    false
}

pub(super) fn step_healing(world: &mut World, id: u32, injured: &SpatialHashGrid, pulse: bool) {
    let monk = world.entities.get(id).expect("monk exists");
    let target = monk
        .target_entity_id
        .and_then(|id| world.entities.get(id))
        .filter(|target| patient(world, monk, target));
    if monk.target_entity_id.is_some() && target.is_none() {
        finish(world.entities.get_mut(id).expect("monk exists"));
    }
    let monk = world.entities.get(id).expect("monk exists");
    let target = monk.target_entity_id.and_then(|id| world.entities.get(id));
    if let Some(target) = target
        && sq_distance(monk.x, monk.y, target.x, target.y) > i64::from(HEAL_RANGE).pow(2)
    {
        if monk.waypoints.last().is_none_or(|end| {
            pulse && sq_distance(end.x, end.y, target.x, target.y) > 1000_i64.pow(2)
        }) {
            let path = plan_route(
                &world.nav,
                &point(monk),
                &point(target),
                profile(world, monk),
                None,
            );
            world
                .entities
                .get_mut(id)
                .expect("monk exists")
                .replace_waypoints(path);
        }
        return;
    }
    let patient_id = target.map(|target| target.id).or_else(|| {
        if !pulse {
            return None;
        }
        injured
            .query_radius(monk.x, monk.y, HEAL_RANGE)
            .into_iter()
            .filter_map(|id| {
                let target = world.entities.get(id as u32)?;
                let distance = sq_distance(monk.x, monk.y, target.x, target.y);
                (distance <= i64::from(HEAL_RANGE).pow(2) && patient(world, monk, target))
                    .then_some((distance, target.id))
            })
            .min()
            .map(|(_, id)| id)
    });
    if target.is_some() && !monk.waypoints.is_empty() {
        world
            .entities
            .get_mut(id)
            .expect("monk exists")
            .replace_waypoints(Vec::new());
    }
    if let Some(patient_id) = patient_id
        && pulse
    {
        let monk = world.entities.get(id).expect("monk exists");
        let target = world.entities.get(patient_id).expect("patient exists");
        let angle = atan2_milli_deg(target.y - monk.y, target.x - monk.x);
        world
            .entities
            .get_mut(id)
            .expect("monk exists")
            .facing_milli_deg = angle;
        let target = world.entities.get_mut(patient_id).expect("patient exists");
        target.hp = (target.hp + 3).min(target.max_hp);
        if target.hp == target.max_hp {
            let monk = world.entities.get_mut(id).expect("monk exists");
            if monk.target_entity_id == Some(patient_id) {
                finish(monk);
            }
        }
    }
}

pub(super) fn step_conversion(world: &mut World, id: u32, converted: &mut BTreeSet<u32>) {
    let monk = world.entities.get(id).expect("monk exists");
    let target = monk
        .convert_target_id
        .and_then(|id| world.entities.get(id))
        .filter(|target| !converted.contains(&target.id) && can_convert(world, monk, target));
    let Some(target) = target else {
        finish(world.entities.get_mut(id).expect("monk exists"));
        return;
    };
    if sq_distance(monk.x, monk.y, target.x, target.y) > i64::from(CONVERT_RANGE).pow(2) {
        let path = monk
            .waypoints
            .last()
            .is_none_or(|end| sq_distance(end.x, end.y, target.x, target.y) > 1000_i64.pow(2))
            .then(|| {
                plan_route(
                    &world.nav,
                    &point(monk),
                    &point(target),
                    profile(world, monk),
                    None,
                )
            });
        let monk = world.entities.get_mut(id).expect("monk exists");
        monk.convert_progress_ticks = 0;
        if let Some(path) = path {
            monk.replace_waypoints(path);
        }
        return;
    }
    let angle = atan2_milli_deg(target.y - monk.y, target.x - monk.x);
    let (target_id, owner) = (target.id, monk.owner_id);
    let progress = monk.convert_progress_ticks + 1;
    let monk = world.entities.get_mut(id).expect("monk exists");
    if !monk.waypoints.is_empty() {
        monk.replace_waypoints(Vec::new());
    }
    monk.facing_milli_deg = angle;
    monk.convert_progress_ticks = progress;
    if progress < 90 {
        return;
    }
    let target = world.entities.get(target_id).expect("target exists");
    let old_owner = target.owner_id;
    let base_hp = world
        .definition(owner, &target.def_id)
        .and_then(|def| def.health.as_ref())
        .map_or(100, |health| health.max_hp);
    let new_max = veteran_hit_points(base_hp, target.veteran_rank);
    let target = world.change_entity_owner(target_id, owner);
    finish(target);
    target.command_queue.clear();
    target.attack_ground_target = None;
    target.attack_move_target = None;
    target.saved_job = None;
    target.trade_home_market_id = None;
    target.trade_remote_market_id = None;
    target.trade_leg = None;
    target.trade_gold_carried = 0;
    target.motion_hash = None;
    target.hp = (target.hp + new_max - target.max_hp).clamp(1, new_max);
    target.max_hp = new_max;
    let (def_id, x, y) = (target.def_id.clone(), target.x, target.y);
    world.events.push(SimEvent::UnitConverted {
        tick: world.tick,
        entity_id: target_id,
        def_id,
        old_owner_id: old_owner,
        new_owner_id: owner,
        x,
        y,
    });
    converted.insert(target_id);
    world.recompute_populations();
    let monk = world.entities.get_mut(id).expect("monk exists");
    finish(monk);
    monk.convert_cooldown_ticks = 240;
}
