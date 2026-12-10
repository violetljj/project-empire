use empire_contracts::generated::{RulesetId, SimCommand};

use super::{AiStage, Engine};

impl Engine {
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
