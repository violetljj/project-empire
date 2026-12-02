use super::{Entity, QueuedOrder, World};
use crate::nav::{FormationMember, line_facing, plan_drawn_line_spaced, plan_formation_spaced};
use empire_contracts::generated::{EntityActionState, FormationType, SimCommand, Vec2i};
use std::collections::{BTreeMap, BTreeSet};
pub(super) fn deferred_facing(c: &SimCommand) -> Option<i32> {
    match c {
        SimCommand::Move {
            facing_milli_deg, ..
        }
        | SimCommand::AttackMove {
            facing_milli_deg, ..
        } => *facing_milli_deg,
        _ => None,
    }
}
pub(super) fn reserve_formation(
    w: &mut World,
    cmd: &SimCommand,
) -> Option<Vec<(SimCommand, Option<i32>)>> {
    let (ids, target, formation, line_end, requested) = match cmd {
        SimCommand::Move {
            entity_ids,
            target,
            formation,
            line_end,
            facing_milli_deg,
            queued: Some(true),
            ..
        }
        | SimCommand::AttackMove {
            entity_ids,
            target,
            formation,
            line_end,
            facing_milli_deg,
            queued: Some(true),
            ..
        } => (entity_ids, target, *formation, line_end, *facing_milli_deg),
        _ => return None,
    };
    let pid = cmd.player_id();
    if w.players.get(&pid).is_none_or(|p| p.defeated) {
        return Some(Vec::new());
    }
    let clamp = |p: &Vec2i| Vec2i {
        x: p.x.clamp(0, w.map.width * 1000 - 1),
        y: p.y.clamp(0, w.map.height * 1000 - 1),
    };
    let target = clamp(target);
    let end = line_end.as_ref().map(&clamp);
    let facing = line_facing(&target, end.as_ref(), requested);
    let selected: Vec<&Entity> = ids
        .iter()
        .copied()
        .collect::<BTreeSet<_>>()
        .into_iter()
        .filter_map(|id| w.entities.get(id))
        .filter(|e| {
            e.owner_id == pid && e.action != EntityActionState::Dead && e.garrisoned_in_id.is_none()
        })
        .collect();
    if selected.is_empty()
        || selected.len() == 1 && facing.is_none()
        || !selected
            .iter()
            .any(|e| !e.command_queue.is_empty() || super::orders::active(w, e))
    {
        return None;
    }
    let formation = formation.unwrap_or(if facing.is_some() {
        FormationType::Line
    } else {
        selected[0].formation
    });
    let members: Vec<_> = selected
        .iter()
        .filter_map(|e| {
            let d = w.get_def_for_entity(e);
            d.locomotion.as_ref()?;
            let origin = match e.command_queue.last() {
                Some(QueuedOrder::Move { target, slot, .. }) => slot.as_ref().or(Some(target)),
                _ => e.march_goal.as_ref(),
            };
            Some(FormationMember {
                id: e.id as i32,
                x: origin.map_or(e.x, |p| p.x),
                y: origin.map_or(e.y, |p| p.y),
                rank: d.formation_rank,
                radius: d.footprint.radius_milli.unwrap_or(300),
            })
        })
        .collect();
    let spacing = w.regiments.as_ref().and_then(|r| r.spacing_for(ids));
    let slots: BTreeMap<_, _> = if let (Some(deg), Some(end)) = (facing, end.as_ref()) {
        plan_drawn_line_spaced(&members, &target, end, deg, spacing)
    } else {
        plan_formation_spaced(&members, &target, formation, None, spacing)
    }
    .into_iter()
    .map(|(id, p)| (id as u32, clamp(&p)))
    .collect();
    let now: Vec<_> = selected
        .iter()
        .map(|e| {
            (
                e.id,
                e.command_queue.is_empty()
                    && e.action == EntityActionState::Idle
                    && !super::orders::active(w, e),
            )
        })
        .collect();
    let mut dispatch = Vec::new();
    for (id, idle) in now {
        let slot = slots.get(&id).cloned();
        if idle {
            let mut c = cmd.clone();
            match &mut c {
                SimCommand::Move {
                    entity_ids,
                    target: goal,
                    formation: f,
                    line_end,
                    ..
                }
                | SimCommand::AttackMove {
                    entity_ids,
                    target: goal,
                    formation: f,
                    line_end,
                    ..
                } => {
                    *entity_ids = vec![id];
                    *goal = slot.unwrap_or_else(|| target.clone());
                    *f = Some(formation);
                    *line_end = None;
                }
                _ => unreachable!(),
            }
            dispatch.push((c, facing));
        } else {
            let q = &mut w.entities.get_mut(id).expect("selected").command_queue;
            if q.len() < 16 {
                q.push(QueuedOrder::Move {
                    attack: matches!(cmd, SimCommand::AttackMove { .. }),
                    target: target.clone(),
                    formation: Some(formation),
                    slot,
                    facing_milli_deg: facing,
                });
            }
        }
    }
    Some(dispatch)
}
