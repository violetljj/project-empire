//! Economy, production, settlement and seasonal simulation.

mod area_index;
mod building_auras;
mod building_tiles;
mod city;
mod gather_assignments;
mod gathering;
mod influence;
mod market;
mod production;
mod production_world;
mod release_garrison;
pub mod residents;
mod resources;
mod season_world;
mod seasons;
mod shelter;
mod system;
mod trade;
mod walls;
mod workers;
mod world_helpers;

pub use area_index::EntityAreaIndex;
pub use building_auras::{AuraEffect, AuraFrame};
pub use building_tiles::{BuildingTiles, TileRect};
pub(crate) use city::blocked_by_treaty;
pub use city::sync_wall_orientations;
pub use gather_assignments::GatherAssignments;
pub use gathering::{
    can_deliver_resource, can_gather_resource, compute_interact_reach, is_within_interact_reach,
};
pub use influence::InfluenceFrame;
pub use market::{BASE_MARKET_PRICES, MarketFee, MarketFill, effective_market_prices, exchange_market};
pub use production::{ProductionPayment, advance_production, hash_production_payment};
pub(crate) use production_world::unit_available;
pub use release_garrison::release_selected_garrison;
pub use resources::resource_name;
pub(crate) use resources::{contains, credit, spend};
pub use season_world::seasonal_movement_pct;
pub use seasons::{SeasonClock, SeasonTransition};
pub use shelter::{ShelterWatch, hash_auto_shelter, note_shelter_hit};
pub use system::EconomySystem;
pub use trade::{MIN_ROUTE_SQUARED, PaidTrip, is_trade_origin, is_trade_post, market_quotes};
pub use walls::{
    Battlement, BattlementUnit, assign_battlements, has_battlements, is_inside_garrison,
};

#[cfg(test)]
mod settlement_tests;
#[cfg(test)]
mod tests;
