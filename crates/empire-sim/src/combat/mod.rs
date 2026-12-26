//! Ordered combat, siege, relics, and wildlife phases.

mod actor;
mod casualty;
mod damage;
mod defenses;
mod depth;
mod frame;
mod hit;
mod monk;
mod orders;
mod projectile;
mod relic;
mod siege;
mod strike;
mod tactics;
mod targeting;
mod territory;
mod wildlife;
mod wildlife_neighbors;

#[cfg(test)]
mod tests;

pub use actor::CombatSystem;
pub(crate) use actor::SavedCombat;
pub use damage::{compute_armor_class_damage, veteran_hit_points};
pub(crate) use hit::{approach_angle, flanking_percent};
pub use monk::order_monk;
pub use relic::{drop_held_relics, step_relics};
pub use siege::{hold_siege_position, ready_to_fire};
pub(crate) use tactics::{can_hide, default_momentum};
pub use tactics::{
    initialize_forest_concealment, is_entity_visible, stamp_tactics_tree, update_after_movement,
};
pub use wildlife::move_herdables;

use crate::engine::{Entity, World};
use empire_contracts::generated::{DiplomaticStance, EntityDef, Vec2i};

fn tagged(def: &EntityDef, tag: &str) -> bool {
    def.tags.iter().any(|value| value == tag)
}

fn point(entity: &Entity) -> Vec2i {
    Vec2i {
        x: entity.x,
        y: entity.y,
    }
}

fn inside_garrison(entity: &Entity) -> bool {
    entity.garrisoned_in_id.is_some() && entity.mounted_on_wall_id.is_none()
}

fn sq_distance(ax: i32, ay: i32, bx: i32, by: i32) -> i64 {
    (i64::from(ax) - i64::from(bx)).pow(2) + (i64::from(ay) - i64::from(by)).pow(2)
}

fn treaty_protects(world: &World, source: i32, target: i32) -> bool {
    world.treaty_remaining_ticks > 0
        && source != target
        && world.players.contains_key(&target)
        && world
            .players
            .get(&source)
            .is_some_and(|p| p.stance(target) != DiplomaticStance::Ally)
}
