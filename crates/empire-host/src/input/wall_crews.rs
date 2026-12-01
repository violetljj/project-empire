use empire_contracts::generated::SimCommand;
use glam::IVec2;

use super::frame::{Actor, Frame};

struct Crew {
    def_id: String,
    builders: Vec<u32>,
    tiles: Vec<IVec2>,
    assigned_tick: u32,
}

#[derive(Default)]
pub struct WallCrews(Vec<Crew>);

impl WallCrews {
    pub fn clear(&mut self) {
        self.0.clear();
    }

    pub fn cancel_for_command(&mut self, order: &SimCommand) {
        let ids = match order {
            SimCommand::Build {
                queued,
                builder_ids,
                ..
            } if *queued != Some(true) => builder_ids,
            SimCommand::Move {
                queued, entity_ids, ..
            }
            | SimCommand::AttackTarget {
                queued, entity_ids, ..
            }
            | SimCommand::AttackMove {
                queued, entity_ids, ..
            }
            | SimCommand::AttackGround {
                queued, entity_ids, ..
            }
            | SimCommand::Gather {
                queued, entity_ids, ..
            }
            | SimCommand::Repair {
                queued, entity_ids, ..
            } if *queued != Some(true) => entity_ids,
            SimCommand::Garrison { entity_ids, .. }
            | SimCommand::Guard { entity_ids, .. }
            | SimCommand::Stop { entity_ids, .. }
            | SimCommand::DeleteEntity { entity_ids, .. } => entity_ids,
            _ => return,
        };
        self.0.retain_mut(|crew| {
            crew.builders.retain(|builder| !ids.contains(builder));
            !crew.builders.is_empty()
        });
    }

    pub fn replace_from(&mut self, orders: &[SimCommand], tick: u32, shift: bool) {
        let Some(
            first @ SimCommand::Build {
                building_def_id,
                builder_ids,
                ..
            },
        ) = orders.first()
        else {
            return;
        };
        if !shift {
            self.cancel_for_command(first);
        }
        // The original order queue allows 16 pending orders in addition to the active one.
        if !shift && orders.len() <= 17 {
            return;
        }
        let tiles = orders
            .iter()
            .filter_map(|command| match command {
                SimCommand::Build { tile_x, tile_y, .. } => Some(IVec2::new(*tile_x, *tile_y)),
                _ => None,
            })
            .collect();
        self.0.push(Crew {
            def_id: building_def_id.clone(),
            builders: builder_ids.clone(),
            tiles,
            assigned_tick: tick,
        });
    }

    pub fn advance(&mut self, frame: &Frame<'_>) -> Vec<SimCommand> {
        let mut orders = Vec::new();
        let tick = frame.view.tick;
        self.0.retain_mut(|crew| {
            if tick <= crew.assigned_tick {
                return true;
            }
            let local = frame.local_id();
            crew.builders.retain(|id| {
                frame
                    .by_id(*id)
                    .is_some_and(|actor| actor.live() && actor.view.owner_id == local)
            });
            if crew.builders.is_empty() || crew.tiles.is_empty() {
                return false;
            }
            let foundations: Vec<_> = frame
                .actors()
                .filter(|actor| {
                    actor.view.owner_id == local
                        && actor.def_id == crew.def_id
                        && actor.live()
                        && !actor.complete()
                })
                .collect();
            let next = crew.tiles.iter().enumerate().find_map(|(index, point)| {
                foundations
                    .iter()
                    .find(|actor| {
                        *point
                            == IVec2::new(
                                actor.view.x.div_euclid(1_000),
                                actor.view.y.div_euclid(1_000),
                            )
                    })
                    .map(|actor| (index, actor.view.id))
            });
            let Some((index, resource_entity_id)) = next else {
                return tick - crew.assigned_tick <= 8;
            };
            let entity_ids: Vec<_> = crew
                .builders
                .iter()
                .copied()
                .filter(|id| frame.by_id(*id).is_some_and(Actor::idle))
                .collect();
            if !entity_ids.is_empty() {
                orders.push(SimCommand::Gather {
                    player_id: local,
                    queued: Some(true),
                    entity_ids,
                    resource_entity_id,
                });
                crew.tiles.drain(..=index);
                crew.assigned_tick = tick;
            }
            true
        });
        orders
    }
}
