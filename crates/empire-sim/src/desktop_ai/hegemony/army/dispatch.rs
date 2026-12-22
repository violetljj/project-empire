use super::super::objectives::{capture, point};
use super::{
    BTreeMap, CombatStance, EntityActionState, Group, Issued, Orders, PlayerView, RETRY,
    SimCommand, Tactical, Task, distance,
};

pub(super) fn field_order(task: &Task) -> Option<&super::Vec2i> {
    match task {
        Task::Advance(at) | Task::Take { at, .. } => Some(at),
        _ => None,
    }
}

impl Issued {
    // A rolling field estimate isn't a recall. A lost objective, actual alarm,
    // guard, siege, scouting, home or convoy order can still interrupt now.
    fn hold_course(&self, view: &PlayerView, group: &Group, next: &Task) -> bool {
        let (Some(from), Some(to)) = (field_order(&self.task), field_order(next)) else {
            return false;
        };
        if view.tick.saturating_sub(self.start) >= 8 * super::SIM_TPS
            || distance(&group.at, from) < 6_000_i64.pow(2)
            || distance(&group.at, to) < 6_000_i64.pow(2)
            // Live progress refreshes 'at'. Comparing only the last
            // four ticks would classify a healthy long detour as stalled.
            || ((self.tick == self.start || self.retries > 0)
                && self.at.as_ref().is_none_or(|at| distance(at, &group.at) < 500_i64.pow(2)))
        {
            return false;
        }
        if let Task::Take { region, .. } = &self.task
            && !view.regions.iter().flatten().any(|r| {
                r.id == *region
                    && !super::realm_holds(view, r)
                    && r.controller_player_id
                        .is_none_or(|p| !view.mutually_allied(p))
            })
        {
            return false;
        }
        let dx = |p: &super::Vec2i| i64::from(p.x - group.at.x);
        let dy = |p: &super::Vec2i| i64::from(p.y - group.at.y);
        // visible_attackers is a three-minute history for the entire
        // realm. A border skirmish there must not licence a new recall
        // every second. A bell or troops at this destination still do.
        dx(from) * dx(to) + dy(from) * dy(to) < 0
            && super::threatened_town(view).is_none()
            && !view.visible_enemies.iter().any(|enemy| {
                distance(&point(enemy), to) <= 11_000_i64.pow(2)
                    && super::super::soldier(view, enemy)
            })
    }
}

impl Orders {
    pub(super) fn issue(
        &mut self,
        view: &PlayerView,
        group: &Group,
        task: Task,
        result: &mut Tactical,
        previous: &mut BTreeMap<u32, Issued>,
    ) {
        let leader = group.members[0];
        result.claimed.extend(&group.members);
        let actors = group.members.iter().filter_map(|id| {
            let i = view
                .own_entities
                .binary_search_by_key(id, |actor| actor.id)
                .ok()?;
            Some(&view.own_entities[i])
        });
        let stance = match task {
            Task::Guard(_) | Task::Muster(_) => CombatStance::StandGround,
            Task::Scout(_) | Task::Escort(_) => CombatStance::Defensive,
            _ => CombatStance::Aggressive,
        };
        let player_id = view.player_id;
        if group.regiment.map_or_else(
            || actors.clone().any(|actor| actor.stance != stance),
            |group| group.stance != stance,
        ) {
            result.commands.push(SimCommand::SetStance {
                player_id,
                queued: None,
                entity_ids: group.members.clone(),
                stance,
            });
        }
        let moving = actors
            .clone()
            .any(|e| e.action == EntityActionState::Moving);
        let arrived = matches!(&task, Task::Guard(at) | Task::Muster(at) if distance(&group.at, at) < 1900_i64.pow(2));
        // The walkable approach can be several tiles away from the flag, or
        // across the boundary. Stop only inside the actual district.
        let mut stationary = false;
        let mut in_capture = false;
        if let Task::Take { region, .. } = &task
            && let Some(marker) = view.regions.iter().flatten().find(|r| r.id == *region)
            && !marker.capture.as_ref().is_some_and(|c| c.contested)
        {
            let at = capture(marker);
            for actor in actors.clone().filter(|e| {
                distance(&point(e), &at) < 2900_i64.pow(2)
                    && view.known_region_id_at(e.x.div_euclid(1000), e.y.div_euclid(1000))
                        == Some(region.as_str())
            }) {
                in_capture = true;
                stationary |= actor.action != EntityActionState::Moving;
            }
        }
        // Preserve the survivors' path when a casualty changes the roster
        // (or even the leader). New recruits still need an actual order.
        let prior = previous.remove(&leader).or_else(|| {
            let old = previous
                .iter()
                .find(|(_, p)| p.members.contains(&leader))?
                .0;
            let old = *old;
            previous.remove(&old)
        });
        let prior = prior.filter(|prior| group.members.iter().all(|id| prior.members.contains(id)));
        // Only a continuing field mission can join the common departure.
        // A new escort, home defense, engagement or occupation goes first.
        let lane = self.column.lane(leader).filter(|_| {
            !in_capture
                && prior
                    .as_ref()
                    .is_some_and(|p| field_order(&p.task).is_some())
                && field_order(&task).is_some_and(|p| distance(p, &group.at) > 10_000_i64.pow(2))
                && !group.siege(view)
                && !actors
                    .clone()
                    .any(|e| e.action == EntityActionState::Attacking)
        });
        if let Some((sent, _)) = lane
            && sent < view.tick
            && moving
            && let Some(old) = &prior
            && old.start == sent
        {
            self.issued.insert(leader, old.clone());
            return;
        }
        let departure = lane
            .filter(|(sent, _)| *sent == view.tick)
            .map(|(_, p)| p.clone());
        let prior = prior.filter(|_| departure.is_none());
        if let Some(old) = &prior
            && old.task != task
            && result.coordinated
            && moving
            && !in_capture
            && !arrived
            && self.last_intent.is_some_and(|intent| {
                (!intent.intercept || result.steady_intercept) && !intent.stalled
            })
            && old.hold_course(view, group, &task)
        {
            self.issued.insert(leader, old.clone());
            return;
        }
        let mut start = view.tick;
        let mut retries = 0;
        if let Some(mut prior) = prior.filter(|prior| prior.task == task) {
            start = prior.start;
            prior.members.clone_from(&group.members);
            let settled = arrived || in_capture;
            let engaged = actors.clone().any(|e| {
                e.action == EntityActionState::Attacking
                    && !matches!(task, Task::Raid(id) if e.target_entity_id != Some(id))
            });
            // A repeated attack-move throws away the live detour. Check actual
            // displacement, not just Moving: jammed units also look busy.
            let advanced = moving
                && prior
                    .at
                    .as_ref()
                    .is_some_and(|at| distance(&group.at, at) >= 500_i64.pow(2));
            // A stuck formation can make several tiny moves without getting
            // clear. Avoid wiping its detour every four seconds and bid for
            // the same flag with a fresh company before trying again.
            let jam = result.coordinated
                && field_order(&task).is_some_and(|p| distance(p, &group.at) > 8_000_i64.pow(2));
            let delay = if jam {
                RETRY * (1 + u32::from(prior.retries.min(2)))
            } else {
                RETRY
            };
            if settled && (!moving || stationary)
                || !settled && (view.tick.saturating_sub(prior.tick) < delay || advanced || engaged)
            {
                if advanced || engaged {
                    prior.retries = 0;
                    prior.tick = view.tick;
                    prior.at = Some(group.at.clone());
                }
                self.issued.insert(leader, prior);
                return;
            }
            if jam {
                retries = prior.retries.saturating_add(1);
                if retries >= 2 {
                    self.relieve_until
                        .insert(leader, view.tick.saturating_add(24 * super::SIM_TPS));
                }
            }
        }
        let entity_ids = group.members.clone();
        // Several full lines cannot pass one another at a dock, gate or
        // crowded refuge. Close ranks for the long march, not in contact
        // and never for a guard already on its pennant.
        let formation = if departure.is_some()
            || retries >= 2
                && result.coordinated
                && group.formation == Some(super::FormationType::Line)
                && group.members.len() >= 4
                && field_order(&task).is_some_and(|p| distance(p, &group.at) > 12_000_i64.pow(2))
                && super::super::egress::crowded_column(view, &group.at)
        {
            Some(super::FormationType::Box)
        } else {
            group.formation
        };
        let mut command = match &task {
            // A group still executing AttackMove near a flag need not stop by
            // itself. Give the capture rule a stationary unit on the objective.
            Task::Take { .. } if in_capture && moving && !stationary => Some(SimCommand::Stop {
                player_id,
                queued: None,
                entity_ids,
            }),
            Task::Take { .. } if in_capture => None,
            Task::Take { at: target, .. } | Task::Advance(target) => Some(SimCommand::AttackMove {
                player_id,
                queued: None,
                entity_ids,
                target: target.clone(),
                formation,
                line_end: None,
                facing_milli_deg: None,
            }),
            Task::Scout(target) => Some(SimCommand::Move {
                player_id,
                queued: None,
                entity_ids,
                target: target.clone(),
                formation,
                line_end: None,
                facing_milli_deg: None,
            }),
            Task::Guard(target) | Task::Muster(target) if !arrived => Some(SimCommand::Move {
                player_id,
                queued: None,
                entity_ids,
                target: target.clone(),
                formation,
                line_end: None,
                facing_milli_deg: None,
            }),
            Task::Guard(_) | Task::Muster(_) if !moving => None,
            Task::Guard(_) | Task::Muster(_) => Some(SimCommand::Stop {
                player_id,
                queued: None,
                entity_ids,
            }),
            Task::Escort(id) if actors.clone().all(|e| e.guard_target_id == Some(*id)) => None,
            Task::Escort(id) => Some(SimCommand::Guard {
                player_id,
                queued: None,
                entity_ids,
                target_entity_id: *id,
            }),
            Task::Raid(target) => Some(SimCommand::AttackTarget {
                player_id,
                queued: None,
                entity_ids,
                target_entity_id: *target,
            }),
        };
        // Two failed advances, not a brief yield at a crossing. A single
        // company can try a detour even without a town-wide blockage.
        let retry = retries == 2
            && !group.siege(view)
            && !view.hegemony_countdowns.iter().any(|c| {
                c.player_id != player_id
                    && [c.economy, c.diplomacy]
                        .into_iter()
                        .flatten()
                        .any(|left| left <= (45 * super::SIM_TPS) as i32)
            })
            && !result.commands.iter().any(|c| {
                matches!(
                    c,
                    SimCommand::AttackMove {
                        queued: Some(true),
                        ..
                    }
                )
            });
        if (departure.is_some() || retry)
            && let Some(SimCommand::AttackMove {
                target,
                queued,
                entity_ids,
                ..
            }) = &mut command
            && let Some(stop) = departure.or_else(|| {
                super::super::egress::waypoint(view, entity_ids, &group.at, target, None)
            })
        {
            result.commands.push(SimCommand::Move {
                player_id,
                queued: None,
                entity_ids: entity_ids.clone(),
                target: stop,
                formation,
                line_end: None,
                facing_milli_deg: None,
            });
            *queued = Some(true);
        }
        result.commands.extend(command);
        self.issued.insert(
            leader,
            Issued {
                task,
                tick: view.tick,
                start,
                retries,
                at: Some(group.at.clone()),
                members: group.members.clone(),
            },
        );
    }
}
