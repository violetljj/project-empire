use std::sync::Arc;

use empire_contracts::{
    generated::{CivilizationDef, SimCommand, SimEvent},
    map::MapDocument,
};

#[allow(
    dead_code,
    reason = "TASK-218 and TASK-224 consume the complete native entity view"
)]
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct EntityView {
    pub id: u32,
    pub owner_id: i32,
    pub model_index: u32,
    pub x: i32,
    pub y: i32,
    pub z: i32,
    pub radius_milli: i32,
    pub facing_milli_deg: i32,
}

/// Session-local world projection. Entity IDs are sorted and coordinates are in milli-tiles.
/// The x/y plane is the battlefield, and z is elevation.
#[derive(Default)]
pub struct WorldView {
    pub tick: u32,
    /// Checksum captured at the last completed replay checkpoint.
    pub state_hash: u32,
    pub map_width_tiles: u32,
    pub map_height_tiles: u32,
    pub model_ids: Arc<[String]>,
    pub native_map: Option<Arc<MapDocument>>,
    pub local_civilization: Option<Arc<CivilizationDef>>,
    pub entities: Vec<EntityView>,
    pub player_view: Option<Arc<empire_sim::engine::PlayerView>>,
}

/// The engine is moved into the host thread. A desktop adapter implements this trait for a
/// pure simulation engine and supplies the appropriate viewer-filtered world projection.
pub trait SimRunner: Send + 'static {
    /// Advance the currently open tick, accepting its complete command batch in delivery order.
    fn tick(&mut self, commands: &[SimCommand]);

    /// Fill the engine-owned fields of the reusable render buffer. The host supplies the tick
    /// boundary and checksum.
    fn write_view(&self, out: &mut WorldView);

    /// Move the events of the last processed tick into the output in emission order.
    fn take_events(&mut self, out: &mut Vec<SimEvent>);

    /// Replay checksum captured at the engine's checkpoint, or the initial hash before the first
    /// tick.
    fn state_hash(&self) -> u32;

    /// The complete replay batch. Engines with ordinary AI seats can supply their recorded orders
    /// together with the external commands.
    fn take_replay_commands(&mut self, external: Vec<SimCommand>) -> Vec<SimCommand> {
        external
    }
}
