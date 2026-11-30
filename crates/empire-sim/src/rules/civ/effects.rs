use empire_contracts::generated::{EntityDef, EntityKind, ResourceBundle, SimEvent};
use serde_json::Value;

use crate::{engine::World, math::dist_sq_big_int};

use super::{RESOURCES, amount};
use crate::rules::diplomacy::{stock, stock_mut};

pub(super) fn award(
    world: &mut World,
    owner: i32,
    title: &str,
    reward: &ResourceBundle,
    point: Option<(i32, i32)>,
    effect: &str,
) {
    let mut details = Vec::new();
    let player = world
        .players
        .get_mut(&owner)
        .expect("hook owner owns a seat");
    for (resource, _, name) in RESOURCES {
        let value = stock(reward, resource);
        if value != 0 {
            *stock_mut(&mut player.resources, resource) += value;
            details.push(format!("{name} +{value}"));
        }
    }
    if !effect.is_empty() {
        details.push(effect.into())
    }
    if !details.is_empty() {
        world.events.push(SimEvent::CivBonusTriggered {
            tick: world.tick,
            player_id: owner,
            title: title.into(),
            detail: details.join("，"),
            x: point.map(|p| p.0),
            y: point.map(|p| p.1),
        });
    }
}

pub(super) fn heal_nearby(
    world: &mut World,
    owner: i32,
    params: &Value,
    point: (i32, i32),
) -> String {
    let (heal, radius) = (
        amount(params, "healNearby"),
        amount(params, "healRadiusTiles") * 1_000,
    );
    let Some(tag) = params["healAllyTag"]
        .as_str()
        .filter(|_| heal > 0 && radius > 0)
    else {
        return String::new();
    };
    let wounded: Vec<_> = world
        .entities
        .iter()
        .filter(|ally| {
            if ally.owner_id != owner
                || !ally.is_complete
                || ally.garrisoned_in_id.is_some()
                || ally.hp <= 0
                || ally.hp >= ally.max_hp
                || dist_sq_big_int(ally.x, ally.y, point.0, point.1) > i128::from(radius).pow(2)
            {
                return false;
            }
            let def = world.get_def_for_entity(ally);
            def.kind == EntityKind::Unit && def.tags.iter().any(|value| value == tag)
        })
        .map(|e| e.id)
        .collect();
    for &id in &wounded {
        let ally = world.entities.get_mut(id).expect("wounded ally is alive");
        ally.hp = (ally.hp + heal).min(ally.max_hp);
    }
    if wounded.is_empty() {
        String::new()
    } else {
        format!("{} 名友军恢复生命", wounded.len())
    }
}

pub(super) fn kind(def: &EntityDef) -> &'static str {
    match def.kind {
        EntityKind::Building => "building",
        EntityKind::Unit => "unit",
        EntityKind::Resource => "resource",
        _ => "prop",
    }
}
