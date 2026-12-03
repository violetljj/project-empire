//! Deterministic planners that consume only their own seat's observations.

mod abilities;
mod age_advancement;
mod allied_reports;
mod base_planner;
mod battlefield;
mod budget;
mod campaign_commander;
mod catalog;
mod civic_herding;
mod combined_arms;
mod construction_relief;
mod countdown;
mod decision_cadence;
mod difficulty;
mod diplomacy;
mod doctrine;
mod economic_policy;
mod economy_manager;
mod edicts;
mod field_roles;
mod fieldworks;
mod fortifications;
mod harbor_survey;
mod harvest_assignments;
mod harvest_routes;
mod harvest_safety;
mod harvest_scores;
mod harvest_sources;
mod imperial_governance;
mod march_discipline;
mod market_exchange;
mod military;
mod opening_controller;
mod opening_economy;
mod opening_infrastructure;
mod opening_plan;
mod resource_memory;
mod resource_priorities;
mod scout_memory;
mod scouting_chart;
mod siege_safety;
mod siege_scores;
mod sight_grid;
mod site_map;
mod spatial_buckets;
mod strategic_intent;
mod strategic_posture;
mod targeting;
mod trade_governance;
mod treaty;
mod unit_micro;
mod wildlife_orders;
mod wildlife_routes;
mod worker_shelter;

#[cfg(test)]
mod tests;

pub use age_advancement::{AdvanceMode, AdvanceRequest, AgeAdvancement, LandmarkSite};
pub use allied_reports::{
    AlliedReport, allied_reports, ally_arms, field_report, requested_resource,
};
pub use base_planner::{BasePlanner, BuildRequest};
pub use battlefield::TacticalFrame;
pub use budget::{BudgetObservation, OrderBudget, OrderHistory};
pub use campaign_commander::{CampaignCommandInput, CampaignCommander, FieldDirective, WinterRaid};
pub use catalog::{AiCatalog, NationRules, naval_building};
pub use civic_herding::CivicHerding;
pub use combined_arms::CombinedArms;
pub use countdown::{
    CountdownMode, CountdownPlan, CountdownStrategy, countdown_mode, next_countdown_decision,
};
pub use decision_cadence::SeatCadence;
pub use difficulty::{
    DifficultyRules, accelerated_opening, advance_interval, cadence_phase, combat_interval,
    difficulty_rules,
};
pub use diplomacy::DiplomacyAgent;
pub use doctrine::{DoctrineCatalog, resolve_civ_doctrine};
pub use economic_policy::choose_economic_policy;
pub use economy_manager::EconomyManager;
pub use edicts::{EdictSituation, choose_edict};
pub use fortifications::{Fortification, Fortifications};
pub use harvest_assignments::{HarvestAssignmentInput, HarvestAssignments};
use harvest_routes::HarvestRoutes;
pub use harvest_safety::HarvestSafety;
pub use harvest_scores::{
    HarvestSource, approach_distance, at_work_face, harvest_cycle, harvest_trip, lumber_crew,
    worker_quotas,
};
pub use military::{
    MilitaryRankInput, MilitaryRanking, Posture, RankedProducer, booming_worker_goal,
    rank_military, trained_units,
};
pub use opening_controller::{OpeningController, OpeningSave};
pub use resource_memory::{ResourceMemory, ResourceObservations};
pub use resource_priorities::{GatherDemand, OreShortfall, SpendingGoal, resource_priorities};
pub use scout_memory::{Definitions, ScoutMemory, Sighting, observe_sight};
pub use scouting_chart::{ScoutingChart, ScoutingDestination};
pub use siege_safety::{can_storm, clear_siege_shot, escorted, exposed_at_fort, march_columns};
pub use siege_scores::{
    ally_cover_bonus, assault_size, breaks_buildings, effective_burst, structure_priority,
};
pub use sight_grid::{SightEye, SightGrid};
use site_map::{SiteMap, SiteRect};
pub use spatial_buckets::SpatialBuckets;
pub use strategic_intent::{StrategicIntentPlanner, StrategicOperation};
pub use strategic_posture::{Opening, PostureDirector, choose_branch, home_incursion};
pub use targeting::{
    CampaignFront, hostile_countdown, sacred_interception, select_front, victory_building,
};
pub use treaty::{TreatyMuster, next_treaty_decision, treaty_active};
pub use unit_micro::{MarchOrder, UnitMicro};
use wildlife_orders::WildlifeOrders;
pub use wildlife_routes::{WildlifeRoutes, can_harvest_on_land, carcass};
pub use worker_shelter::{KnownHarvestJobs, WorkerShelter};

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
