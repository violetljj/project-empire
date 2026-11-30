//! Seat sight and reserved civilization callbacks for the empty engine.

#[path = "fog.rs"]
mod fog;

pub use fog::{EXPLORED, FogOfWar, SightSeat, SightSource, UNEXPLORED, VISIBLE};

use crate::engine::World;
use empire_contracts::generated::{AgeId, ResourceBundle};

pub fn on_civ_age_up(_world: &mut World, _owner: i32) {}

pub fn on_civ_building_complete(_world: &mut World, _owner: i32, _id: u32) {}

pub fn apply_age_branch(
    _world: &mut World,
    _owner: i32,
    _age: AgeId,
    _branch: Option<&str>,
    _site: Option<u32>,
) {
}

pub fn research_cost(_world: &World, _owner: i32, base: &ResourceBundle) -> ResourceBundle {
    base.clone()
}
