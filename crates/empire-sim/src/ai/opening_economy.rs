use super::battlefield::{distance_sq, square};
use super::scout_memory::position;
use super::{
    HarvestAssignments, HarvestSource, OrderBudget, TacticalFrame, WildlifeRoutes, harvest_trip,
    has_tag, lumber_crew,
};
use crate::engine::VisibleEntityView as Unit;
use empire_contracts::generated::{AgeId, EntityActionState, EntityDef, ResourceType, SimCommand};

pub fn housing<'a>(
    frame: &TacticalFrame<'_>,
    buildings: &[&'a EntityDef],
) -> Option<&'a EntityDef> {
    let mut completed = 0;
    let mut pending = 0;
    let mut producers = 0;
    for &entity in frame.own.items() {
        let Some(definition) = frame.definition(entity) else {
            continue;
        };
        if entity.is_complete {
            completed += definition.population_provided;
        } else {
            pending += definition.population_provided;
        }
        if definition
            .production
            .as_ref()
            .is_some_and(|p| !p.trainable_ids.is_empty())
        {
            producers += 1;
        }
    }
    if completed > frame.view.population_cap {
        return None;
    }
    let mature = matches!(frame.view.age, AgeId::Castle | AgeId::Imperial);
    let margin = (producers + 1i32).clamp(2, if mature { 16 } else { 6 });
    (frame.view.population_cap + pending - frame.view.population <= margin)
        .then(|| {
            buildings
                .iter()
                .copied()
                .find(|d| has_tag(d, "house") && d.population_provided > 0)
        })
        .flatten()
}

pub fn start_crew(
    frame: &TacticalFrame<'_>,
    budget: &mut OrderBudget<'_>,
    buildable: &[&EntityDef],
    sources: &[HarvestSource<'_>],
    assignments: &mut HarvestAssignments,
) {
    let crew = &frame.workers;
    if crew.is_empty() || crew.iter().any(|w| w.action != EntityActionState::Idle) {
        return;
    }
    let mut patches: Vec<_> = sources
        .iter()
        .filter(|s| matches!(s.kind, ResourceType::Food | ResourceType::Wood))
        .collect();
    let mut remaining = crew.clone();
    let wildlife = WildlifeRoutes::observe(frame);
    let reachable = |w: &Unit, s: &HarvestSource<'_>| {
        let from = position(w);
        let to = position(s.node);
        frame.safe_leg(&from, &to) && wildlife.lane_open(&from, &to, 600)
    };
    let recruit = crew
        .first()
        .and_then(|w| frame.definition(w)?.cost.as_ref())
        .map_or(0, |cost| cost.food);
    let wood_bill = |predicate: fn(&EntityDef) -> bool| {
        buildable
            .iter()
            .find(|d| predicate(d))
            .and_then(|d| d.cost.as_ref())
            .map_or(0, |cost| cost.wood)
    };
    let wood_goal = wood_bill(|d| {
        has_tag(d, "drop_off")
            && d.drop_off_resources
                .as_ref()
                .is_some_and(|r| r.contains(&ResourceType::Wood))
    }) + wood_bill(|d| has_tag(d, "house"))
        + wood_bill(|d| {
            has_tag(d, "military")
                && d.production
                    .as_ref()
                    .is_some_and(|p| !p.trainable_ids.is_empty())
        });
    let depth = frame.rules.micro_depth;
    if depth > 0
        && crew.len() == 3
        && recruit > 0
        && budget.funds().food >= 2 * recruit
        && budget.funds().wood < wood_goal
    {
        let mut best = None;
        for (index, &source) in patches.iter().enumerate() {
            if source.kind != ResourceType::Wood || source.haul > 2000 {
                continue;
            }
            for &worker in crew {
                if distance_sq(worker, source.node) > square(2300) || !reachable(worker, source) {
                    continue;
                }
                let Some(trip) = frame
                    .definition(worker)
                    .and_then(|d| harvest_trip(worker, d, source, 0, 1))
                else {
                    continue;
                };
                if best.is_none_or(|(_, _, current)| trip < current) {
                    best = Some((index, worker, trip));
                }
            }
        }
        if let Some((index, worker, _)) = best {
            let source = patches[index];
            if gather(frame, budget, source.node.id, vec![worker.id]) {
                assignments.remember(worker, source, frame.view.tick);
                remaining.retain(|w| w.id != worker.id);
                patches.remove(index);
            }
        }
    }
    let split = depth > 0
        && crew.len() >= 4
        && patches.iter().any(|p| p.kind == ResourceType::Food)
        && patches.iter().any(|p| p.kind == ResourceType::Wood);
    let mut wood_seats = if split {
        1.max(lumber_crew(
            frame.rules,
            frame.view.age,
            crew.len(),
            budget.funds(),
            Some(recruit),
        ))
    } else {
        crew.len()
    };
    let mut food_seats = if split {
        crew.len() - wood_seats
    } else {
        crew.len()
    };
    while !remaining.is_empty() {
        let mut best: Option<(usize, Vec<&Unit>, i64)> = None;
        for (index, &patch) in patches.iter().enumerate() {
            let seats = if patch.kind == ResourceType::Food {
                food_seats
            } else {
                wood_seats
            };
            if seats == 0 {
                continue;
            }
            let mut group: Vec<_> = remaining
                .iter()
                .copied()
                .filter(|w| reachable(w, patch))
                .collect();
            group.sort_by_key(|w| (distance_sq(w, patch.node), w.id));
            group.truncate(seats.min(patch.capacity as usize));
            let Some(trip) = group.first().and_then(|w| {
                frame
                    .definition(w)
                    .and_then(|d| harvest_trip(w, d, patch, 0, 1))
            }) else {
                continue;
            };
            let better = best.as_ref().is_none_or(|(current, crew, travel)| {
                if !split && group.len() != crew.len() {
                    group.len() > crew.len()
                } else if patch.kind != patches[*current].kind {
                    patch.kind
                        == if split {
                            ResourceType::Wood
                        } else {
                            ResourceType::Food
                        }
                } else {
                    trip < *travel
                }
            });
            if better {
                best = Some((index, group, trip));
            }
        }
        let Some((index, group, _)) = best else { break };
        let selected = patches[index];
        let ids = group.iter().map(|w| w.id).collect();
        if !gather(frame, budget, selected.node.id, ids) {
            break;
        }
        if selected.kind == ResourceType::Food {
            food_seats -= group.len();
        } else {
            wood_seats -= group.len();
        }
        patches.remove(index);
        for worker in group {
            assignments.remember(worker, selected, frame.view.tick);
            remaining.retain(|w| w.id != worker.id);
        }
    }
}

fn gather(
    frame: &TacticalFrame<'_>,
    budget: &mut OrderBudget<'_>,
    target: u32,
    ids: Vec<u32>,
) -> bool {
    budget.issue(
        SimCommand::Gather {
            player_id: frame.view.player_id,
            queued: None,
            entity_ids: ids,
            resource_entity_id: target,
        },
        None,
    )
}
