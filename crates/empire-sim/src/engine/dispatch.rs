use super::{Engine, OrderKind, commands, formation_queue, orders};
use empire_contracts::generated::*;
impl Engine {
    pub(super) fn direct(&mut self, cmd: &SimCommand) {
        if self
            .world
            .players
            .get(&cmd.player_id())
            .is_none_or(|p| p.defeated && !cmd.wire_type().starts_with("debug_"))
        {
            return;
        }
        crate::regiments::clear_order_contact(&mut self.world, cmd);
        if let SimCommand::SetPlayerAutopilot {
            player_id,
            enabled,
            difficulty,
            ..
        } = cmd
        {
            let requested =
                difficulty.unwrap_or(SimCommandSetPlayerAutopilotDifficulty::Grandmaster);
            if !enabled {
                self.controllers.remove(player_id);
            } else if let Some(make) = &self.factory
                && self.world.players.get(player_id).is_some_and(|p| {
                    !p.autopilot_enabled
                        || p.autopilot_difficulty != Some(requested)
                        || !self.controllers.contains_key(player_id)
                })
            {
                let diff = match requested {
                    SimCommandSetPlayerAutopilotDifficulty::Casual => AIDifficulty::Casual,
                    SimCommandSetPlayerAutopilotDifficulty::Standard => AIDifficulty::Standard,
                    SimCommandSetPlayerAutopilotDifficulty::Hard => AIDifficulty::Hard,
                    SimCommandSetPlayerAutopilotDifficulty::Grandmaster => {
                        AIDifficulty::Grandmaster
                    }
                };
                self.controllers.insert(*player_id, make(diff));
            }
        }
        // Some mixed selections contain both ordinary workers/troops and monks.
        // TS attempts the special interaction at the exact position of each recipient.
        let special = match cmd {
            SimCommand::Gather {
                entity_ids,
                resource_entity_id,
                ..
            } => Some((entity_ids, *resource_entity_id, OrderKind::Gather)),
            SimCommand::AttackTarget {
                entity_ids,
                target_entity_id,
                ..
            } => Some((entity_ids, *target_entity_id, OrderKind::Attack)),
            _ => None,
        };
        if let Some((ids, target, kind)) = special
            && ids.iter().any(|&id| {
                self.world.entities.get(id).is_some_and(|e| {
                    self.world
                        .get_def_for_entity(e)
                        .tags
                        .iter()
                        .any(|t| t == "monk" || t == "healer")
                })
            })
        {
            for &id in ids {
                if self.world.entities.get(id).is_none_or(|e| {
                    e.owner_id != cmd.player_id() || e.action == EntityActionState::Dead
                }) {
                    continue;
                }
                if crate::combat::order_monk(&mut self.world, id, target, kind) {
                    self.world
                        .entities
                        .get_mut(id)
                        .expect("monk command recipient exists")
                        .cancel_march();
                    continue;
                }
                let mut single = cmd.clone();
                match &mut single {
                    SimCommand::AttackTarget { entity_ids, .. }
                    | SimCommand::Gather { entity_ids, .. } => *entity_ids = vec![id],
                    _ => unreachable!(),
                }
                self.direct_domain(&single);
            }
            return;
        }
        self.direct_domain(cmd);
    }
    fn direct_domain(&mut self, cmd: &SimCommand) {
        if self
            .world
            .players
            .get(&cmd.player_id())
            .is_none_or(|p| p.defeated && !cmd.wire_type().starts_with("debug_"))
        {
            return;
        }
        for s in &mut self.systems {
            if s.command(cmd, &mut self.world) {
                return;
            }
        }
        commands::execute(&mut self.world, cmd);
    }
    pub(super) fn dispatch(&mut self, cmd: &SimCommand) {
        if self.world.config.ruleset == Some(RulesetId::DesktopV1) {
            let nav = &self.world.nav;
            let point = |p: &Vec2i| nav.in_bounds(p.x.div_euclid(1000), p.y.div_euclid(1000));
            let valid = match cmd {
                SimCommand::Build { tile_x, tile_y, .. }
                | SimCommand::UnpackBuilding { tile_x, tile_y, .. } => {
                    nav.in_bounds(*tile_x, *tile_y)
                }
                SimCommand::Move {
                    target, line_end, ..
                }
                | SimCommand::AttackMove {
                    target, line_end, ..
                } => point(target) && line_end.as_ref().is_none_or(point),
                SimCommand::AttackGround { target, .. } => point(target),
                _ => true,
            };
            if !valid {
                self.world.events.push(SimEvent::CommandRejected {
                    tick: self.world.tick,
                    player_id: cmd.player_id(),
                    reason: "outside_map".to_owned(),
                });
                return;
            }
        }
        if let Some(orders) = crate::regiments::expand_orders(&self.world, cmd) {
            for order in &orders {
                self.dispatch_order(order);
            }
        } else {
            self.dispatch_order(cmd);
        }
    }

    pub(super) fn dispatch_order(&mut self, cmd: &SimCommand) {
        if let Some(parts) = formation_queue::reserve_formation(&mut self.world, cmd) {
            for (part, facing) in parts {
                self.world.queued_facing = facing;
                self.direct(&part);
                self.world.queued_facing = None;
            }
            return;
        }
        if let Some(cmd) = orders::prepare(&mut self.world, cmd) {
            self.direct(&cmd)
        }
    }
}
