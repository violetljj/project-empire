use empire_contracts::generated::{
    EntityActionState, EntityDef, EntityDefFootprintShape, EntityKind, ResourceType, Vec2i,
    VillagerRole,
};

use crate::math::{MILLI_TILE, dist_sq_big_int};

pub(super) fn has_tag(def: &EntityDef, needle: &str) -> bool {
    def.tags.iter().any(|tag| tag == needle)
}

pub(super) fn distance_sq(a: &Vec2i, b: &Vec2i) -> u128 {
    dist_sq_big_int(a.x, a.y, b.x, b.y) as u128
}

pub fn can_gather_resource(worker: &EntityDef, node: &EntityDef) -> bool {
    worker.gatherer.is_some()
        && node.resource_node.is_some()
        && if has_tag(worker, "fishing_boat") {
            has_tag(node, "fish")
        } else {
            !has_tag(node, "fish") || has_tag(node, "shore_fish")
        }
}

pub fn can_deliver_resource(worker: &EntityDef, drop: &EntityDef, resource: ResourceType) -> bool {
    drop.drop_off_resources
        .as_ref()
        .is_some_and(|list| list.contains(&resource))
        && (!has_tag(worker, "fishing_boat") || has_tag(drop, "dock"))
}

pub fn compute_interact_reach(target: &EntityDef, actor_radius: i32) -> i32 {
    if target.footprint.shape == EntityDefFootprintShape::Grid {
        target
            .footprint
            .tiles_x
            .unwrap_or(1)
            .max(target.footprint.tiles_y.unwrap_or(1))
            * MILLI_TILE
            / 2
            + 1250
    } else {
        target.footprint.radius_milli.unwrap_or(300) + actor_radius + 240
    }
}

pub fn is_within_interact_reach(
    actor: &Vec2i,
    action: EntityActionState,
    actor_def: &EntityDef,
    target: &Vec2i,
    target_def: &EntityDef,
    instance_size: (Option<i32>, Option<i32>),
) -> bool {
    let mut dx = (i64::from(actor.x) - i64::from(target.x)).abs();
    let mut dy = (i64::from(actor.y) - i64::from(target.y)).abs();
    let radius = actor_def.footprint.radius_milli.unwrap_or(300);
    let reach = if is_farm(target_def) && action != EntityActionState::Repairing {
        1100
    } else if target_def.footprint.shape == EntityDefFootprintShape::Circle {
        compute_interact_reach(target_def, radius)
    } else {
        let width = instance_size
            .0
            .or(target_def.footprint.tiles_x)
            .unwrap_or(1);
        let height = instance_size
            .1
            .or(target_def.footprint.tiles_y)
            .unwrap_or(1);
        if let Some(face) =
            crate::nav::frontage::contact(actor, target, (width, height), &target_def.footprint)
        {
            dx = (i64::from(actor.x) - i64::from(face.x)).abs();
            dy = (i64::from(actor.y) - i64::from(face.y)).abs();
        } else {
            dx = (dx - i64::from(width) * i64::from(MILLI_TILE) / 2).max(0);
            dy = (dy - i64::from(height) * i64::from(MILLI_TILE) / 2).max(0);
        }
        if action == EntityActionState::Repairing {
            (radius + 420).max(708) + 24
        } else {
            radius
                + if target_def.kind == EntityKind::Building {
                    420
                } else {
                    380
                }
        }
    };
    // Cull before squaring. This also avoids overflow at extreme signed coordinates.
    let reach = i64::from(reach);
    dx <= reach && dy <= reach && dx * dx + dy * dy <= reach * reach
}

pub(super) fn carry_role(resource: ResourceType) -> VillagerRole {
    match resource {
        ResourceType::Food => VillagerRole::Forager,
        ResourceType::Wood => VillagerRole::Lumberjack,
        ResourceType::Gold => VillagerRole::GoldMiner,
        ResourceType::Stone => VillagerRole::StoneMiner,
    }
}

pub(super) fn gather_role(def: &EntityDef) -> VillagerRole {
    if is_farm(def) {
        VillagerRole::Farmer
    } else if has_tag(def, "tree") {
        VillagerRole::Lumberjack
    } else if has_tag(def, "herdable") {
        VillagerRole::Shepherd
    } else if has_tag(def, "huntable") {
        VillagerRole::Hunter
    } else if has_tag(def, "berries") {
        VillagerRole::Forager
    } else {
        def.resource_node
            .as_ref()
            .map_or(VillagerRole::Idle, |node| carry_role(node.resource_type))
    }
}

pub(super) fn is_farm(def: &EntityDef) -> bool {
    def.resource_node.as_ref().is_some_and(|node| node.is_farm)
}

fn food_source_pct(def: &EntityDef) -> i64 {
    if is_farm(def) {
        90
    } else if has_tag(def, "huntable") {
        125
    } else if has_tag(def, "herdable") {
        105
    } else if has_tag(def, "berries") {
        95
    } else {
        100
    }
}

#[derive(Clone, Copy, Default)]
pub(super) struct GatherModifiers {
    pub edict_pct: i32,
    pub farm_pct: i32,
    pub mining_pct: i32,
    pub weary: bool,
}

pub(super) fn gather_work(
    base: i32,
    node: &EntityDef,
    resource: ResourceType,
    modifiers: GatherModifiers,
    tick: u32,
) -> i32 {
    let edict = i64::from((100 + modifiers.edict_pct).max(0));
    let source = i64::from(node.gather_rate_multiplier_pct.unwrap_or(100));
    let local = match resource {
        ResourceType::Food => {
            let farm = if is_farm(node) {
                100 + modifiers.farm_pct
            } else {
                100
            };
            food_source_pct(node) * i64::from(farm)
        }
        ResourceType::Gold | ResourceType::Stone => i64::from(100 + modifiers.mining_pct) * 100,
        ResourceType::Wood => 10_000,
    };
    let rate = i64::from(base) * source * local * edict;
    if modifiers.weary {
        work_this_tick(rate * 90, 10_000_000_000, tick)
    } else {
        work_this_tick(rate, 100_000_000, tick)
    }
}

/// Difference between cumulative integer quotients gives exact fractional-rate rollover.
pub(super) fn work_this_tick(numerator: i64, denominator: i64, tick: u32) -> i32 {
    let n = i128::from(numerator);
    let d = i128::from(denominator);
    let tick = i128::from(tick);
    (((tick + 1) * n).div_euclid(d) - (tick * n).div_euclid(d)) as i32
}

pub(super) fn construction_work(credit: i32, total: i32, lead: i32, bonus: i32) -> (i32, i32) {
    let scaled = i64::from(credit)
        + (i64::from(total) + 2 * i64::from(lead)) * i64::from((100 + bonus).max(0));
    ((scaled / 300_000) as i32, (scaled % 300_000) as i32)
}

pub(super) fn repair_work(
    damage: i32,
    power_milli: i32,
    timber_limit: Option<i32>,
    masonry_limit: Option<i32>,
) -> (i32, i32, i32) {
    let wood = (damage + 24) / 25;
    let stone = (damage + 99) / 100;
    let effective = (i64::from(power_milli) * 3).div_euclid(2_000) as i32;
    let remaining = 0
        .max(damage - effective)
        .max(timber_limit.map_or(0, |limit| (wood - limit) * 25))
        .max(masonry_limit.map_or(0, |limit| (stone - limit) * 100));
    let paid_wood = if timber_limit.is_some() {
        wood - (remaining + 24) / 25
    } else {
        0
    };
    let paid_stone = if masonry_limit.is_some() {
        stone - (remaining + 99) / 100
    } else {
        0
    };
    (remaining, paid_wood, paid_stone)
}
