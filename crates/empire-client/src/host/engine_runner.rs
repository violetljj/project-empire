use super::runner::{EntityView, SimRunner, WorldView};
use empire_contracts::{
    generated::{CivilizationDef, SimCommand, SimEvent},
    map::MapDocument,
};
use empire_sim::engine::Engine;
use std::{collections::BTreeMap, sync::Arc};

/// Owns one real headless engine on the host thread. A negative viewer selects the observer.
pub struct EngineRunner {
    engine: Engine,
    viewer: i32,
    models: Arc<[String]>,
    model_index: BTreeMap<String, u32>,
    map: Arc<MapDocument>,
    local_civilization: Option<Arc<CivilizationDef>>,
}
impl EngineRunner {
    pub fn new(engine: Engine, viewer_player_id: i32) -> Self {
        let models: Arc<[String]> = engine
            .world()
            .registry
            .entities()
            .iter()
            .map(|d| engine.world().base_defs[&d.id].visual_asset_key.clone())
            .collect();
        let model_index = engine
            .world()
            .registry
            .entities()
            .iter()
            .enumerate()
            .map(|(i, d)| (d.id.clone(), i as u32))
            .collect();
        let world = engine.world();
        let map = Arc::clone(&world.map);
        let local_civilization = world
            .players
            .get(&viewer_player_id)
            .and_then(|seat| world.table_row("civilizations", &seat.civ_id))
            .and_then(|row| serde_json::from_value(row.clone()).ok())
            .map(Arc::new);
        Self {
            engine,
            viewer: viewer_player_id,
            models,
            model_index,
            map,
            local_civilization,
        }
    }
}
impl SimRunner for EngineRunner {
    fn tick(&mut self, commands: &[SimCommand]) {
        self.engine.step(commands);
    }
    fn write_view(&self, out: &mut WorldView) {
        let w = self.engine.world();
        out.map_width_tiles = w.map.width as u32;
        out.map_height_tiles = w.map.height as u32;
        out.model_ids = Arc::clone(&self.models);
        out.native_map = Some(Arc::clone(&self.map));
        out.local_civilization.clone_from(&self.local_civilization);
        out.entities.clear();
        out.player_view = self.engine.player_view(self.viewer).map(Arc::new);
        for e in w
            .entities
            .iter()
            .filter(|e| w.render_visible(self.viewer, e))
        {
            let d = w.get_def_for_entity(e);
            out.entities.push(EntityView {
                id: e.id,
                owner_id: e.owner_id,
                model_index: self.model_index[&e.def_id],
                x: e.x,
                y: e.y,
                z: e.z,
                radius_milli: d.footprint.radius_milli.unwrap_or(
                    d.footprint
                        .tiles_x
                        .unwrap_or(1)
                        .max(d.footprint.tiles_y.unwrap_or(1))
                        * 500,
                ),
                facing_milli_deg: e.facing_milli_deg,
            });
        }
    }
    fn take_events(&mut self, out: &mut Vec<SimEvent>) {
        let events = std::mem::take(&mut self.engine.world_mut().events);
        let w = self.engine.world();
        out.extend(events.into_iter().filter(|event| {
            if self.viewer < 0 {
                return true;
            }
            match event {
                SimEvent::EntitySpawned { owner_id, x, y, .. }
                | SimEvent::EntityDied { owner_id, x, y, .. } => {
                    *owner_id == self.viewer || w.is_visible(self.viewer, x / 1000, y / 1000)
                }
                SimEvent::ResourceDepleted { tile_x, tile_y, .. } => {
                    w.is_visible(self.viewer, *tile_x, *tile_y)
                }
                SimEvent::TacticalCallout { x, y, .. } => {
                    w.is_visible(self.viewer, x / 1000, y / 1000)
                }
                SimEvent::UnderAttack { player_id, .. }
                | SimEvent::CommandRejected { player_id, .. } => *player_id == self.viewer,
                SimEvent::MapFlare { player_id, .. } => w.mutually_allied(self.viewer, *player_id),
                SimEvent::TermsOffered { offer, .. } => {
                    offer.to_player_id == self.viewer || offer.from_player_id == self.viewer
                }
                _ => true,
            }
        }));
    }
    fn state_hash(&self) -> u32 {
        self.engine.checkpoint_hash()
    }
    fn take_replay_commands(&mut self, _external: Vec<SimCommand>) -> Vec<SimCommand> {
        self.engine.take_replay_commands()
    }
}
