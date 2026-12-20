use std::collections::{BTreeMap, BTreeSet};

use empire_contracts::generated::{EntityActionState as Action, FormationType, SimCommand, Vec2i};

use super::MovementSystem;
use super::jobs::position;
use crate::combat::move_herdables;
use crate::engine::{Entity, World};
use crate::math::dist_milli;
use crate::nav::{MarchRequest, MarchUnit, line_facing, toward};

fn selected(world: &World, owner: i32, ids: &[u32]) -> Vec<MarchUnit> {
    ids.iter()
        .copied()
        .collect::<BTreeSet<_>>()
        .into_iter()
        .filter_map(|id| {
            let e = world.entities.get(id)?;
            if e.owner_id != owner || e.action == Action::Dead || e.garrisoned_in_id.is_some() {
                return None;
            }
            let def = world.get_def_for_entity(e);
            if def.locomotion.as_ref()?.speed_milli_per_tick <= 0 {
                return None;
            }
            Some(MarchUnit {
                id,
                position: position(e),
                rank: def.formation_rank,
                mask: def.footprint.passability_mask,
                radius: def.footprint.radius_milli.unwrap_or(300),
                on_march: e.action == Action::Moving
                    && !e.waypoints.is_empty()
                    && e.target_entity_id.is_none(),
            })
        })
        .collect()
}

fn clear_garrison_order(e: &mut Entity) {
    e.garrison_order = None;
    e.transport_landing = None;
}

impl MovementSystem {
    pub(super) fn handle_command(&mut self, world: &mut World, cmd: &SimCommand) -> bool {
        match cmd {
            SimCommand::Move {
                player_id,
                entity_ids,
                target,
                formation,
                line_end,
                facing_milli_deg,
                ..
            }
            | SimCommand::AttackMove {
                player_id,
                entity_ids,
                target,
                formation,
                line_end,
                facing_milli_deg,
                ..
            } => {
                let Some(team) = world.players.get(player_id).map(|p| p.team) else {
                    return true;
                };
                let attack_move = matches!(cmd, SimCommand::AttackMove { .. });
                if !attack_move {
                    move_herdables(world, *player_id, entity_ids, target);
                }
                let units = selected(world, *player_id, entity_ids);
                let Some(first) = units.first() else {
                    return true;
                };
                let facing = world
                    .queued_facing
                    .or_else(|| line_facing(target, line_end.as_ref(), *facing_milli_deg));
                let fallback = world
                    .entities
                    .get(first.id)
                    .map_or(FormationType::Box, |e| e.formation);
                let chosen = formation.unwrap_or(if facing.is_some() {
                    FormationType::Line
                } else {
                    fallback
                });
                for u in &units {
                    if let Some(e) = world.entities.get_mut(u.id) {
                        if formation.is_some() || e.tactical_formation.is_some() || facing.is_some()
                        {
                            e.tactical_formation = Some(chosen);
                        }
                        clear_garrison_order(e);
                        e.attack_ground_target = None;
                        e.explicit_attack_target_id = None;
                        e.guard_target_id = None;
                        e.drop_off_target_id = None;
                    }
                }
                self.issue(
                    world,
                    &units,
                    MarchRequest {
                        target: target.clone(),
                        formation: chosen,
                        attack_move,
                        team,
                        facing: None,
                        deployment: facing.map(|angle| (angle, line_end.clone())),
                    },
                    true,
                );
                true
            }
            SimCommand::SetFormation {
                player_id,
                entity_ids,
                formation,
                ..
            } => {
                let Some(team) = world.players.get(player_id).map(|p| p.team) else {
                    return true;
                };
                let units = selected(world, *player_id, entity_ids);
                self.reform(world, units, *formation, team);
                true
            }
            SimCommand::Stop {
                player_id,
                entity_ids,
                ..
            } => {
                for &id in entity_ids {
                    let Some(e) = world.entities.get_mut(id) else {
                        continue;
                    };
                    if e.owner_id != *player_id || e.action == Action::Dead {
                        continue;
                    }
                    self.march.orders.remove(&e.id);
                    e.guard_target_id = None;
                    clear_garrison_order(e);
                    e.attack_move_target = None;
                    e.attack_ground_target = None;
                    e.replace_waypoints(Vec::new());
                    e.target_entity_id = None;
                    e.gather_target_id = None;
                    e.action = Action::Idle;
                    self.refresh_hash(world, id);
                }
                true
            }
            _ => false,
        }
    }

    fn issue(
        &mut self,
        world: &mut World,
        units: &[MarchUnit],
        request: MarchRequest,
        redirect: bool,
    ) {
        let attack = request.attack_move;
        let formation = request.formation;
        let spacing = world
            .regiments
            .as_ref()
            .and_then(|r| r.spacing_for(&units.iter().map(|u| u.id).collect::<Vec<_>>()));
        for update in self.march.issue_spaced(&world.nav, units, request, spacing) {
            let Some(e) = world.entities.get_mut(update.id) else {
                continue;
            };
            e.formation = formation;
            e.gather_target_id = None;
            e.target_entity_id = None;
            e.action = Action::Moving;
            if let Some(route) = update.route {
                // ORCA predicts each neighbour from its previous velocity. On a
                // reversal that would make the whole group brake against itself.
                // Rotate only the prediction, never the actual displacement.
                if redirect
                    && world.nav.street_traffic
                    && units.len() > 1
                    && !route.is_empty()
                    && let Some(m) = self.memory.get_mut(&update.id)
                {
                    let v = &m.velocity;
                    let goal = &update.goal;
                    if i64::from(goal.x - e.x) * i64::from(v.x)
                        + i64::from(goal.y - e.y) * i64::from(v.y)
                        < 0
                    {
                        m.velocity = toward(&position(e), goal, dist_milli(0, 0, v.x, v.y) as i32);
                    }
                }
                e.replace_waypoints(route);
            }
            e.attack_move_target = attack.then_some(update.goal);
            self.refresh_hash(world, update.id);
        }
    }

    fn reform(
        &mut self,
        world: &mut World,
        units: Vec<MarchUnit>,
        formation: FormationType,
        team: i32,
    ) {
        let mut batches: Vec<Vec<MarchUnit>> = Vec::new();
        let mut indices = BTreeMap::new();
        for u in units {
            let Some(e) = world.entities.get_mut(u.id) else {
                continue;
            };
            e.tactical_formation = Some(formation);
            e.formation = formation;
            clear_garrison_order(e);
            if !matches!(e.action, Action::Moving | Action::Idle) {
                continue;
            }
            let order = if e.action == Action::Moving {
                self.march.orders.get(&u.id)
            } else {
                None
            };
            let group = order.map(|o| {
                o.after_passage
                    .as_ref()
                    .map_or(o.group.id, |(_, fut)| fut.group.id)
            });
            let index = *indices.entry(group).or_insert_with(|| {
                batches.push(Vec::new());
                batches.len() - 1
            });
            batches[index].push(u);
        }
        for batch in batches {
            let first = &batch[0];
            let last = self.march.orders.get(&first.id);
            let moving = world
                .entities
                .get(first.id)
                .is_some_and(|e| e.action == Action::Moving);
            let group = last.filter(|_| moving).map(|o| {
                o.after_passage
                    .as_ref()
                    .map_or(&o.group, |(_, fut)| &fut.group)
            });
            let target = group.map_or_else(
                || {
                    let (x, y) = batch.iter().fold((0i64, 0i64), |(x, y), u| {
                        (x + i64::from(u.position.x), y + i64::from(u.position.y))
                    });
                    Vec2i {
                        x: (x / batch.len() as i64) as i32,
                        y: (y / batch.len() as i64) as i32,
                    }
                },
                |g| g.target.clone(),
            );
            let facing = group
                .map(|g| g.facing.clone())
                .or_else(|| last.map(|o| o.group.facing.clone()));
            self.issue(
                world,
                &batch,
                MarchRequest {
                    target,
                    formation,
                    attack_move: group.is_some_and(|g| g.attack_move),
                    team,
                    facing,
                    deployment: None,
                },
                false,
            );
        }
    }
}
