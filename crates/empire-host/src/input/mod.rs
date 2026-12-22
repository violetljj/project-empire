//! Selection, hit testing, placement and command rules over a published host view.

mod actor;
mod context_target;
pub mod frame;
mod ground;
pub mod orders;
pub mod picking;
pub mod placement;
mod placement_grid;
mod placement_shapes;
pub mod routes;
pub mod selection;
pub mod selection_orders;
pub mod targeting;
mod wall_crews;

#[cfg(test)]
mod tests;

pub use frame::BattlefieldContext;
pub use ground::graded_elevation;
pub use orders::{BattlefieldCursor, TargetOrder};
pub use placement::{BuildPreview, BuildRequest, Placement};
pub use selection::{Modifiers, Selection};
pub use wall_crews::WallCrews;
