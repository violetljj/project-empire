use empire_contracts::generated::{
    AgeId, EntityActionState, EntityDef, EntityKind, SimEvent, TurretUpgradeDef, TurretUpgradeId,
};
use serde::Deserialize;

use crate::engine::{Entity, World};
use crate::math::{dist_milli, milli_to_tile};
use crate::nav::LAND;

use super::{sq_distance, tagged};

pub(super) const STAKE_RADIUS: i32 = 900;
pub(super) const STEALTH_REVEAL_RADIUS: i32 = 3500;

pub(super) fn wading(world: &World, entity: &Entity, def: &EntityDef) -> bool {
    if !world.nav.has_shallows
        || def.kind != EntityKind::Unit
        || def.footprint.passability_mask & LAND == 0
    {
        return false;
    }
    let tile = world
        .nav
        .index(milli_to_tile(entity.x), milli_to_tile(entity.y));
    !world.nav.is_bridge_tile(tile) && world.nav.is_unfrozen_shallows(tile)
}

pub(crate) fn can_hide(def: &EntityDef) -> bool {
    def.kind == EntityKind::Unit
        && (tagged(def, "infantry") || tagged(def, "archer"))
        && !["cavalry", "camel", "siege", "ship"]
            .iter()
            .any(|tag| tagged(def, tag))
}

pub(super) fn canopy(world: &World, x: i32, y: i32) -> u8 {
    let index = world.nav.index(milli_to_tile(x), milli_to_tile(y));
    world
        .forest_cover
        .as_ref()
        .and_then(|cover| cover.get(index))
        .copied()
        .unwrap_or_default()
}

pub fn stamp_tactics_tree(world: &mut World, entity_id: u32, delta: i8) {
    let Some(tree) = world.entities.get(entity_id) else {
        return;
    };
    if !tagged(world.base_def_for_entity(tree), "tree") {
        return;
    }
    let (tx, ty) = (milli_to_tile(tree.x), milli_to_tile(tree.y));
    let (width, height) = (world.map.width, world.map.height);
    let cover = world
        .forest_cover
        .get_or_insert_with(|| vec![0; (width * height) as usize]);
    for dy in -2..=2 {
        for dx in -2..=2 {
            let (x, y) = (tx + dx, ty + dy);
            if dx * dx + dy * dy <= 4 && (0..width).contains(&x) && (0..height).contains(&y) {
                let cell = &mut cover[(y * width + x) as usize];
                *cell = cell.saturating_add_signed(delta);
            }
        }
    }
}

fn set_concealment(entity: &mut Entity, count: u8, tick: u32) {
    let hidden = entity.garrisoned_in_id.is_none()
        && count >= 2
        && tick as i32 - entity.last_tactical_attack_tick.unwrap_or(-50) >= 50;
    if hidden != entity.stealthed {
        entity.stealthed = hidden;
        entity.ambush_ready = hidden;
    }
}

pub fn initialize_forest_concealment(world: &mut World) {
    if world.forest_cover.is_none() {
        return;
    }
    let hidden: Vec<_> = world
        .entities
        .iter()
        .filter(|entity| can_hide(world.get_def_for_entity(entity)))
        .map(|entity| (entity.id, canopy(world, entity.x, entity.y)))
        .collect();
    apply_forest_concealment(world, hidden);
}

pub(super) fn apply_forest_concealment(
    world: &mut World,
    hidden: impl IntoIterator<Item = (u32, u8)>,
) {
    let tick = world.tick;
    for (id, count) in hidden {
        set_concealment(
            world
                .entities
                .get_mut(id)
                .expect("cover roster retains IDs"),
            count,
            tick,
        );
    }
}

pub fn update_after_movement(world: &mut World, id: u32, old_tile: usize) {
    let Some(entity) = world.entities.get(id) else {
        return;
    };
    if world.forest_cover.is_none()
        || world
            .nav
            .index(milli_to_tile(entity.x), milli_to_tile(entity.y))
            == old_tile
        || !world.actor_profile(entity).concealable
    {
        return;
    }
    let count = canopy(world, entity.x, entity.y);
    let tick = world.tick;
    set_concealment(
        world.entities.get_mut(id).expect("moving entity exists"),
        count,
        tick,
    );
}

pub(super) fn reveal_on_attack(entity: &mut Entity, concealment_enabled: bool, tick: i32) -> bool {
    if concealment_enabled {
        entity.last_tactical_attack_tick = Some(tick);
    }
    let ambush = entity.ambush_ready;
    if ambush {
        entity.stealthed = false;
        entity.ambush_ready = false;
    }
    ambush
}

pub(super) fn immediate_visibility(world: &World, viewer: i32, target: &Entity) -> bool {
    !target.stealthed
        || target.owner_id == viewer
        || canopy(world, target.x, target.y) < 2
        || world.mutually_allied(viewer, target.owner_id)
}

pub(super) fn is_reveal_source(world: &World, entity: &Entity) -> bool {
    let owner = entity.waystation_owner_id.unwrap_or(entity.owner_id);
    world.players.contains_key(&owner)
        && !super::inside_garrison(entity)
        && world.sight_radius(owner, entity) > 0
}

pub fn is_entity_visible(world: &World, viewer: i32, target: &Entity) -> bool {
    immediate_visibility(world, viewer, target)
        || world
            .entities
            .roster(crate::engine::Roster::Sight)
            .any(|eye| {
                sq_distance(eye.x, eye.y, target.x, target.y)
                    <= i64::from(STEALTH_REVEAL_RADIUS).pow(2)
                    && is_reveal_source(world, eye)
                    && world
                        .mutually_allied(viewer, eye.waystation_owner_id.unwrap_or(eye.owner_id))
            })
}

pub(super) fn high_ground_sight(elevation: i32) -> i32 {
    i32::from(elevation >= 2) + i32::from(elevation >= 3)
}

pub(crate) fn default_momentum(def: &EntityDef) -> (bool, bool) {
    let Some(combat) = &def.combat else {
        return (false, false);
    };
    let pike = tagged(def, "anti_cavalry")
        || (tagged(def, "infantry")
            && combat.weapons.iter().any(|weapon| {
                weapon
                    .damage_by_class
                    .get("cavalry")
                    .is_some_and(|&damage| damage > 0)
            }));
    (tagged(def, "cavalry") && !tagged(def, "no_charge"), pike)
}

pub(super) fn track_momentum(world: &mut World, id: u32, over_gate: bool) {
    let entity = world
        .entities
        .get(id)
        .expect("combat actors retain their IDs");
    let profile = world.actor_profile(entity);
    if !profile.combat {
        return;
    }
    let (cavalry, pike) =
        crate::regiments::battle::charge_and_brace(world, id).unwrap_or(profile.momentum);
    if !cavalry && !pike {
        return;
    }
    let obstructed = cavalry
        && (over_gate
            || wading(world, entity, world.get_def_for_entity(entity))
            || canopy(world, entity.x, entity.y) >= 2);
    let entity = world.entities.get_mut(id).expect("combat actor exists");
    let distance = entity
        .momentum
        .map_or(0, |(x, y, _)| dist_milli(x, y, entity.x, entity.y) as i32);
    let instant = cavalry && entity.charge_ready && entity.charge_dist_milli == 0;
    let still = if distance != 0 || instant {
        0
    } else {
        (entity.momentum.map_or(0, |(_, _, n)| n) + 1).min(11)
    };
    entity.momentum = Some((entity.x, entity.y, still));
    if pike {
        entity.bracing = distance == 0
            && entity.garrisoned_in_id.is_none()
            && matches!(
                entity.action,
                EntityActionState::Idle | EntityActionState::Attacking
            );
    }
    if cavalry {
        let accumulated = if instant {
            2500
        } else {
            entity.charge_dist_milli + distance
        };
        entity.charge_dist_milli = if still > 10 || entity.garrisoned_in_id.is_some() || obstructed
        {
            0
        } else {
            accumulated.min(2500)
        };
        entity.charge_ready = entity.charge_dist_milli >= 2500;
    }
}

pub(super) fn turret_def(world: &World, id: TurretUpgradeId) -> Option<TurretUpgradeDef> {
    let key = match id {
        TurretUpgradeId::Springald => "springald",
        TurretUpgradeId::BoilingOil => "boiling_oil",
        TurretUpgradeId::Cannon => "cannon",
    };
    TurretUpgradeDef::deserialize(world.table_row("turretUpgrades", key)?).ok()
}

pub(super) fn age_index(age: AgeId) -> u8 {
    match age {
        AgeId::Dark => 0,
        AgeId::Feudal => 1,
        AgeId::Castle => 2,
        AgeId::Imperial => 3,
    }
}

pub(super) fn order_upgrade(
    world: &mut World,
    owner: i32,
    id: u32,
    turret: TurretUpgradeId,
) -> bool {
    let Some(building) = world.entities.get(id) else {
        return false;
    };
    if building.owner_id != owner
        || building.action == EntityActionState::Dead
        || !building.is_complete
        || building.turret_upgrade.is_some()
        || building.pending_turret_upgrade.is_some()
    {
        return false;
    }
    let (Some(upgrade), Some(seat)) = (turret_def(world, turret), world.players.get(&owner)) else {
        return false;
    };
    let def = world.get_def_for_entity(building);
    if def.kind != EntityKind::Building
        || age_index(seat.age) < age_index(upgrade.min_age)
        || !upgrade.applicable_tags.iter().any(|tag| tagged(def, tag))
    {
        return false;
    }
    let resources = &mut world
        .players
        .get_mut(&owner)
        .expect("upgrade owner has a seat")
        .resources;
    let cost = upgrade.cost;
    if resources.food < cost.food
        || resources.wood < cost.wood
        || resources.gold < cost.gold
        || resources.stone < cost.stone
    {
        return false;
    }
    resources.food -= cost.food;
    resources.wood -= cost.wood;
    resources.gold -= cost.gold;
    resources.stone -= cost.stone;
    let building = world
        .entities
        .get_mut(id)
        .expect("building remains present");
    building.pending_turret_upgrade = Some(turret);
    building.turret_upgrade_ticks = 0;
    building.turret_upgrade_total_ticks = upgrade.research_ticks;
    true
}

pub(super) fn step_upgrades(world: &mut World, active: &mut Vec<u32>) {
    active.retain(|&id| {
        let Some(building) = world.entities.get_mut(id) else {
            return false;
        };
        let Some(turret_id) = building.pending_turret_upgrade else {
            return false;
        };
        if building.action == EntityActionState::Dead {
            return false;
        }
        if !world.flags.instant_build {
            building.turret_upgrade_ticks += 1;
            if building.turret_upgrade_ticks < building.turret_upgrade_total_ticks {
                return true;
            }
        }
        building.turret_upgrade = Some(turret_id);
        building.pending_turret_upgrade = None;
        building.turret_upgrade_ticks = 0;
        building.turret_upgrade_total_ticks = 0;
        world.events.push(SimEvent::TurretUpgraded {
            tick: world.tick,
            owner_id: building.owner_id,
            entity_id: id,
            turret_id,
        });
        false
    });
}
