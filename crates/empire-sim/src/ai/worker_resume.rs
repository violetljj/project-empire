use super::{
    Action, BTreeMap, KnownHarvestJobs, OrderBudget, ResourceType, ShelterParty, SimCommand,
    TacticalFrame, Unit, distance_sq, position,
};
use crate::ai::{WildlifeRoutes, can_harvest_on_land};

pub(super) fn resume(
    frame: &TacticalFrame<'_>,
    budget: &mut OrderBudget<'_>,
    host: &Unit,
    party: &mut ShelterParty,
    enemies: &BTreeMap<u32, i128>,
    jobs: &impl KnownHarvestJobs,
) {
    let present = |id| frame.workers.iter().any(|u| u.id == id);
    let ready: Vec<_> = party
        .jobs
        .iter()
        .copied()
        .filter(|&(id, _)| present(id) && budget.available(id))
        .collect();
    if ready.is_empty() {
        return;
    }
    let mut assignments: BTreeMap<_, _> = frame
        .workers
        .iter()
        .filter(|u| matches!(u.action, Action::Gathering | Action::Returning))
        .filter_map(|u| jobs.node(u.id).map(|node| (u.id, node)))
        .collect();
    for command in budget.commands() {
        if let SimCommand::Gather {
            entity_ids,
            resource_entity_id,
            ..
        } = command
        {
            assignments.extend(entity_ids.iter().map(|&id| (id, *resource_entity_id)));
        }
    }
    let mut occupied: BTreeMap<u32, i32> = BTreeMap::new();
    for &node in assignments.values() {
        *occupied.entry(node).or_default() += 1;
    }
    let here = position(host);
    let wildlife = WildlifeRoutes::observe(frame);
    let nearest = |kind: Option<ResourceType>, occupied: &BTreeMap<u32, i32>| {
        frame
            .resources
            .reports()
            .chain(frame.own.items().iter().copied())
            .filter(|node| {
                let Some(def) = frame.definition(node) else {
                    return false;
                };
                let Some(stock) = &def.resource_node else {
                    return false;
                };
                let point = position(node);
                occupied.get(&node.id).copied().unwrap_or(0) < stock.max_gatherers
                    && kind.is_none_or(|kind| stock.resource_type == kind)
                    && node.resource_remaining.unwrap_or(0) > 0
                    && node.is_complete
                    && can_harvest_on_land(def, node, frame.view.player_id)
                    && frame.safe_leg(&here, &point)
                    && wildlife.lane_open(&here, &point, 600)
                    && !frame
                        .enemies
                        .any(&point, 5000, |e| enemies.contains_key(&e.id))
            })
            .min_by_key(|node| (distance_sq(node, host), node.id))
    };
    let mut grouped: Vec<(u32, Vec<u32>)> = Vec::new();
    let mut idle = Vec::new();
    for (id, before) in ready {
        if let Some(old) = assignments.get(&id) {
            *occupied.entry(*old).or_default() -= 1;
        }
        let Some(node) = nearest(before, &occupied).or_else(|| nearest(None, &occupied)) else {
            idle.push(id);
            continue;
        };
        *occupied.entry(node.id).or_default() += 1;
        if let Some((_, ids)) = grouped.iter_mut().find(|(group, _)| *group == node.id) {
            ids.push(id);
        } else {
            grouped.push((node.id, vec![id]));
        }
    }
    for (node, ids) in grouped {
        if budget.issue(
            SimCommand::Gather {
                player_id: frame.view.player_id,
                queued: None,
                entity_ids: ids.clone(),
                resource_entity_id: node,
            },
            None,
        ) {
            party.jobs.retain(|(id, _)| !ids.contains(id));
        }
    }
    let approaching: Vec<_> = frame
        .workers
        .iter()
        .filter(|u| idle.contains(&u.id) && u.action == Action::Moving)
        .map(|u| u.id)
        .collect();
    if !approaching.is_empty() {
        budget.issue(
            SimCommand::Stop {
                player_id: frame.view.player_id,
                queued: None,
                entity_ids: approaching,
            },
            None,
        );
    }
    party.jobs.retain(|(id, _)| !idle.contains(id));
}
