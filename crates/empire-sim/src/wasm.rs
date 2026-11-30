use crate::{
    combat::CombatSystem,
    content::ContentRegistry,
    economy::EconomySystem,
    engine::{Engine, MatchConfig},
    nav::MovementSystem,
    rules::RulesSystem,
};
use empire_contracts::generated::SimCommand;
use std::sync::Arc;
use wasm_bindgen::prelude::*;

/// Headless fixed-command execution for TASK-235's WASM comparison.
/// The host supplies the same compiled content, match configuration and
/// commands used by the desktop engine.
#[wasm_bindgen]
pub struct WasmMatch {
    engine: Engine,
}

#[wasm_bindgen]
impl WasmMatch {
    #[wasm_bindgen(constructor)]
    pub fn new(registry_json: &[u8], config_json: &str) -> Result<WasmMatch, JsError> {
        let registry = Arc::new(ContentRegistry::from_json(registry_json)?);
        let config = serde_json::from_str::<MatchConfig>(config_json)?;
        let mut engine = Engine::new(registry, config)?;
        engine.add_system(EconomySystem::default());
        engine.add_system(RulesSystem);
        engine.add_system(MovementSystem::default());
        engine.add_system(CombatSystem::default());
        Ok(Self { engine })
    }

    pub fn step(&mut self, commands_json: &str) -> Result<(), JsError> {
        let commands = serde_json::from_str::<Vec<SimCommand>>(commands_json)?;
        self.engine.step(&commands);
        Ok(())
    }

    pub fn tick(&self) -> u32 {
        self.engine.world().tick
    }

    pub fn state_hash(&self) -> u32 {
        self.engine.state_hash()
    }

    pub fn checkpoint_hash(&self) -> u32 {
        self.engine.checkpoint_hash()
    }

    pub fn drain_events(&mut self) -> Result<String, JsError> {
        let world = self.engine.world_mut();
        let events = serde_json::to_string(&world.events)?;
        world.events.clear();
        Ok(events)
    }

    pub fn export_replay(&self) -> Result<String, JsError> {
        Ok(serde_json::to_string(&self.engine.export_replay()?)?)
    }
}
