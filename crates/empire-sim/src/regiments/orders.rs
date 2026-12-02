use super::living;
use crate::{
    engine::World,
    nav::{FormationMember, plan_formation_spaced},
};
use empire_contracts::generated::{FormationType, SimCommand, Vec2i};
use std::collections::{BTreeMap, BTreeSet};

fn recipients(c: &mut SimCommand) -> Option<&mut Vec<u32>> {
    match c {
        SimCommand::Move { entity_ids, .. }
        | SimCommand::AttackMove { entity_ids, .. }
        | SimCommand::SetStance { entity_ids, .. }
        | SimCommand::AttackTarget { entity_ids, .. }
        | SimCommand::SetFormation { entity_ids, .. }
        | SimCommand::Stop { entity_ids, .. } => Some(entity_ids),
        _ => None,
    }
}

/// Only external orders pass through this expansion. Deferred per-member waypoints
/// still execute once per recipient when the existing queue releases them.
pub fn expand_orders(w: &World, cmd: &SimCommand) -> Option<Vec<SimCommand>> {
    let selection = match cmd {
        SimCommand::Move { entity_ids, .. }
        | SimCommand::AttackMove { entity_ids, .. }
        | SimCommand::SetStance { entity_ids, .. }
        | SimCommand::AttackTarget { entity_ids, .. }
        | SimCommand::SetFormation { entity_ids, .. }
        | SimCommand::Stop { entity_ids, .. } => entity_ids,
        _ => return None,
    };
    let r = w.regiments.as_ref()?;
    let owner = cmd.player_id();
    let mut groups = BTreeSet::new();
    let mut ungrouped = BTreeSet::new();
    for &id in selection.iter() {
        let Some(e) = w
            .entities
            .get(id)
            .filter(|e| living(e) && e.owner_id == owner)
        else {
            continue;
        };
        match r
            .id_for(id)
            .and_then(|key| r.groups.get(&key))
            .filter(|g| g.owner == owner && g.def_id == e.def_id)
        {
            Some(group) => {
                groups.insert(group.id);
            }
            None => {
                ungrouped.insert(id);
            }
        }
    }
    if groups.is_empty() {
        return None;
    }
    let mut batches = Vec::new();
    // Keep ungrouped villagers / special units together and let the legacy planner handle them.
    if !ungrouped.is_empty() {
        batches.push((None, ungrouped.into_iter().collect::<Vec<_>>()));
    }
    for id in groups {
        let group = &r.groups[&id];
        let ids = group
            .living(w)
            .filter(|e| e.garrisoned_in_id.is_none())
            .map(|e| e.id)
            .collect::<Vec<_>>();
        if !ids.is_empty() {
            batches.push((Some(id), ids));
        }
    }
    let mut destinations = BTreeMap::new();
    if batches.len() > 1
        && let SimCommand::Move { target, .. } | SimCommand::AttackMove { target, .. } = cmd
    {
        let mut formations = Vec::new();
        let mut widest = 0;
        for (index, (group, ids)) in batches.iter().enumerate() {
            let Some(at) = super::center(ids.iter().filter_map(|&id| w.entities.get(id))) else {
                continue;
            };
            let spacing = group
                .map(|id| r.rules.profile(r.groups[&id].archetype).spacing_milli)
                .unwrap_or(crate::math::MILLI_TILE);
            let width = (ids.len().saturating_sub(1).isqrt() + 1) as i32 * spacing;
            widest = widest.max(width);
            formations.push(FormationMember {
                id: index as i32,
                x: at.x,
                y: at.y,
                rank: 0,
                radius: width / 2,
            });
        }
        destinations.extend(plan_formation_spaced(
            &formations,
            target,
            FormationType::Line,
            None,
            Some(widest),
        ));
    }
    Some(
        batches
            .into_iter()
            .enumerate()
            .map(|(index, (group, ids))| {
                let group_formation = group.and_then(|_| {
                    ids.first()
                        .and_then(|&id| w.entities.get(id))
                        .map(|e| e.formation)
                });
                let mut order = cmd.clone();
                *recipients(&mut order).expect("group command") = ids;
                if let SimCommand::Move {
                    target,
                    formation,
                    line_end,
                    ..
                }
                | SimCommand::AttackMove {
                    target,
                    formation,
                    line_end,
                    ..
                } = &mut order
                {
                    if formation.is_none()
                        && line_end.is_none()
                        && let Some(current) = group_formation
                    {
                        *formation = Some(current)
                    }
                    if let Some(at) = destinations.get(&(index as i32)) {
                        if let Some(end) = line_end {
                            *end = Vec2i {
                                x: end.x.saturating_add(at.x - target.x),
                                y: end.y.saturating_add(at.y - target.y),
                            };
                        }
                        target.clone_from(at);
                    }
                }
                order
            })
            .collect(),
    )
}
