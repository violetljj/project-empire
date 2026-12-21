use super::super::objectives::{capture, point};
use super::{
    BTreeMap, CombatStance, EntityActionState, Group, Issued, Orders, PlayerView, RETRY,
    SimCommand, Tactical, Task, distance,
};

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
            Task::Scout(_) => CombatStance::Defensive,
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
        if let Some(mut prior) = prior.filter(|prior| {
            prior.task == task && group.members.iter().all(|id| prior.members.contains(id))
        }) {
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
            if settled && (!moving || stationary)
                || !settled && (view.tick.saturating_sub(prior.tick) < RETRY || advanced || engaged)
            {
                if advanced || engaged {
                    prior.tick = view.tick;
                    prior.at = Some(group.at.clone());
                }
                self.issued.insert(leader, prior);
                return;
            }
        }
        let entity_ids = group.members.clone();
        let formation = group.formation;
        let command = match &task {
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
            Task::Raid(target) => Some(SimCommand::AttackTarget {
                player_id,
                queued: None,
                entity_ids,
                target_entity_id: *target,
            }),
        };
        result.commands.extend(command);
        self.issued.insert(
            leader,
            Issued {
                task,
                tick: view.tick,
                at: Some(group.at.clone()),
                members: group.members.clone(),
            },
        );
    }
}
