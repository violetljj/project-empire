use empire_contracts::generated::{RulesetId, SimCommand};

use crate::desktop_ai::{Persona, coordinator::Coordinator};

use super::{AiStage, Engine, EngineError};

impl Engine {
    /// Replace the startup AI overrides, resetting omitted AI seats to Native.
    /// Saves retain the coordinator; fixed-command replay never runs one.
    pub fn set_desktop_ai_personas(
        &mut self,
        choices: &[(i32, Persona)],
    ) -> Result<(), EngineError> {
        if self.world.tick != 0 || self.desktop_ai.is_none() {
            return Err(EngineError(
                "AI personas require a live desktop game before the first tick".into(),
            ));
        }
        self.desktop_ai = Some(Coordinator::with_personas(&self.world, choices)?);
        Ok(())
    }

    /// Non-native startup choices in player ID order.
    pub fn desktop_ai_personas(&self) -> Vec<(i32, Persona)> {
        self.desktop_ai
            .as_ref()
            .map_or_else(Vec::new, Coordinator::personas)
    }

    pub(super) fn desktop_commands(
        &mut self,
        external: &[SimCommand],
        observe: Option<&(dyn Fn(i32, AiStage, bool) + Sync)>,
    ) -> Vec<SimCommand> {
        let world = &mut self.world;
        if world.config.ruleset != Some(RulesetId::DesktopV1) || world.game_over.is_some() {
            return Vec::new();
        }
        let active_player = |id| world.players.get(&id).filter(|player| !player.defeated);
        let returned = world
            .delegation
            .apply(world.tick, |id| active_player(id).map(|p| p.is_ai));
        for command in external {
            if let SimCommand::SetDelegation {
                player_id,
                module,
                delegated,
                ..
            } = command
                && active_player(*player_id).is_some()
            {
                world
                    .delegation
                    .request(world.tick, *player_id, *module, *delegated);
            }
        }
        self.desktop_ai.as_mut().map_or_else(Vec::new, |ai| {
            ai.decide(world, external, &returned, observe, |seat| {
                self.controllers.contains_key(&seat)
            })
        })
    }
}
