//! Lifecycle hooks reserved for the combat system.

use crate::engine::{Entity, OrderKind, World};

pub fn stamp_tactics_tree(_world: &mut World, _id: u32, _delta: i32) {}

pub fn initialize_forest_concealment(_world: &mut World) {}

pub fn is_entity_visible(world: &World, viewer: i32, target: &Entity) -> bool {
    !target.stealthed || world.mutually_allied(viewer, target.owner_id)
}

pub fn order_monk(_world: &mut World, _monk: u32, _target: u32, _kind: OrderKind) -> bool {
    false
}

pub fn drop_held_relics(_world: &mut World, _holder: u32) {}

pub fn veteran_hit_points(mut hit_points: i32, ranks: i32) -> i32 {
    for _ in 0..ranks {
        hit_points = (i64::from(hit_points) * 115 / 100) as i32;
    }
    hit_points
}
