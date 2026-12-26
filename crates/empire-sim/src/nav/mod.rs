//! Deterministic ground navigation and movement, in milli-tiles.

mod building;
mod choke;
mod clearance;
pub(crate) use clearance::Sweep;
mod clearance_path;
mod crowd;
mod flow;
mod formation;
pub(crate) mod frontage;
mod frontier;
mod grid;
mod hpa;
mod march;
mod movement;
mod parked;
mod steering;
mod velocities;
mod winter;
mod work;

#[cfg(test)]
mod parity;

pub use crate::math::SpatialHashGrid;
pub use building::{
    SiegeBerthRequest, SiegeBody, building_attack_path, building_strike_reach,
    in_building_strike_range, siege_approach,
};
pub use choke::{Axis, ChokeEntry, ChokePassage, ChokeSchedule, ChokeTraffic};
pub use clearance::{
    TravelProfile, clear_shortcut, clear_sweep, exit_point, hull_separation_radius, standing_point,
};
pub use clearance_path::{find_clearance_path, plan_route, route_around_obstacle};
pub use crowd::{
    AgentFrame, ContactNeighbors, ContactSolver, OrcaAgent, OrcaSolver, ParallelOrca,
    VelocityAnswer, VelocityRequest, resting_push,
};
pub use flow::{FlowField, FlowFieldCache};
pub use formation::{
    FormationMember, line_facing, plan_drawn_line, plan_drawn_line_spaced, plan_formation,
    plan_formation_spaced,
};
pub use grid::{CHUNK_SIZE, NavGrid};
pub use march::{MarchGroup, MarchIssue, MarchOrder, MarchPlanner, MarchRequest, MarchUnit};
pub(crate) use movement::SavedMovement;
pub use movement::{MotionGrid, MovementSystem};
pub use parked::{ParkedPath, ParkedQuery};
pub use steering::{YieldBody, terrain_velocity, toward, yield_to_traffic};
pub use velocities::VelocityMap;
pub use winter::{
    AIR, GROUND, LAND, SHALLOW, WATER, is_bridge_prop, terrain_passability, winter_crossings,
};
pub use work::{DockOccupant, WorkSite, work_approach};
