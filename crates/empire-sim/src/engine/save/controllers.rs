use std::{collections::BTreeMap, sync::Arc};

use empire_contracts::generated::SimCommand;
use serde::{Deserialize, Serialize};

use crate::{
    ai::{AiCatalog, OpeningSave},
    engine::{Engine, EngineError, PlayerView, SeatController},
};

#[doc(hidden)]
#[derive(Deserialize, Serialize)]
pub enum ControllerSave {
    Opening(Box<OpeningSave>),
    Inactive,
}

#[derive(Deserialize, Serialize)]
pub(super) struct SavedControllers {
    opening_factory: bool,
    seats: BTreeMap<i32, ControllerSave>,
}

struct InactiveSeat;

impl SeatController for InactiveSeat {
    fn should_decide(&self, _: u32, _: i32) -> bool {
        false
    }

    fn decide(&mut self, _: &PlayerView) -> Vec<SimCommand> {
        Vec::new()
    }

    fn save_state(&self) -> Option<ControllerSave> {
        Some(ControllerSave::Inactive)
    }
}

impl Engine {
    /// Keep the configured seat in the match with its decisions disabled.
    pub fn disable_controller(&mut self, seat: i32) {
        self.set_controller(seat, InactiveSeat);
    }

    pub(super) fn capture_controllers(&self) -> Result<SavedControllers, EngineError> {
        let unsupported = || EngineError("当前 AI 控制器不支持存档".into());
        if self.factory.is_some() && !self.uses_opening_factory {
            return Err(unsupported());
        }
        let seats = self
            .controllers
            .iter()
            .map(|(&id, controller)| controller.save_state().map(|saved| (id, saved)))
            .collect::<Option<_>>()
            .ok_or_else(unsupported)?;
        Ok(SavedControllers {
            opening_factory: self.uses_opening_factory,
            seats,
        })
    }

    pub(super) fn restore_controllers(
        &mut self,
        saved: SavedControllers,
    ) -> Result<(), EngineError> {
        let needs_catalog = saved.opening_factory
            || saved
                .seats
                .values()
                .any(|state| matches!(state, ControllerSave::Opening(_)));
        let catalog = needs_catalog
            .then(|| AiCatalog::from_registry(&self.world.registry).map(Arc::new))
            .transpose()?;
        if saved.opening_factory
            && let Some(catalog) = &catalog
        {
            self.install_opening_factory(Arc::clone(catalog));
        }
        let (width, height) = (self.world.map.width, self.world.map.height);
        for (id, controller) in saved.seats {
            match controller {
                ControllerSave::Opening(saved) => {
                    let catalog = catalog
                        .as_ref()
                        .expect("saved opening controllers need a catalog");
                    self.set_controller(id, saved.restore(Arc::clone(catalog), width, height));
                }
                ControllerSave::Inactive => self.disable_controller(id),
            }
        }
        Ok(())
    }
}
