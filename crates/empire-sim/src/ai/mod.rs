//! Deterministic scoring, budgets and geometry for seat planners.

mod budget;
mod difficulty;
mod doctrine;
mod field_roles;
mod fortifications;
mod military;
mod resource_priorities;
mod scouting_chart;
mod siege_scores;
mod sight_grid;
mod spatial_buckets;

#[cfg(test)]
mod tests;

pub use budget::{BudgetObservation, OrderBudget, OrderHistory};
pub use difficulty::{
    DifficultyRules, accelerated_opening, advance_interval, cadence_phase, combat_interval,
    difficulty_rules,
};
pub use doctrine::{DoctrineCatalog, resolve_civ_doctrine};
pub use fortifications::{Fortification, Fortifications};
pub use military::{
    MilitaryRankInput, MilitaryRanking, Posture, RankedProducer, booming_worker_goal,
    rank_military, trained_units,
};
pub use resource_priorities::{GatherDemand, OreShortfall, SpendingGoal, resource_priorities};
pub use scouting_chart::{ScoutingChart, ScoutingDestination};
pub use siege_scores::{
    ally_cover_bonus, assault_size, breaks_buildings, effective_burst, structure_priority,
};
pub use sight_grid::{SightEye, SightGrid};
pub use spatial_buckets::SpatialBuckets;

use empire_contracts::generated::{AgeId, EntityDef, WeaponDef};

fn age_rank(age: AgeId) -> i32 {
    match age {
        AgeId::Dark => 0,
        AgeId::Feudal => 1,
        AgeId::Castle => 2,
        AgeId::Imperial => 3,
    }
}

fn has_tag(def: &EntityDef, tag: &str) -> bool {
    def.tags.iter().any(|item| item == tag)
}

fn primary_weapon(def: &EntityDef) -> Option<&WeaponDef> {
    def.combat.as_ref()?.weapons.first()
}
