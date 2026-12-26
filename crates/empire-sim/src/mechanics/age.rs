use empire_contracts::generated::{
    AdvancingAge, AgeId, AgeProgressMechanicTransitions, AgeProgressSource, DesktopHudAgeProgress,
    DesktopHudAgeProgressSources, DesktopHudMechanicsPendingAgeBranch,
    DesktopHudMechanicsPendingAgeBranchChoices, EntityActionState, ProductionQueueItemView,
    ProductionQueueItemViewKind, ResourceBundle, SimCommand, SimEvent,
};

use crate::engine::World;

use super::{plunder, rules};

fn next_age(age: AgeId) -> Option<AdvancingAge> {
    match age {
        AgeId::Dark => Some(AdvancingAge::Feudal),
        AgeId::Feudal => Some(AdvancingAge::Castle),
        AgeId::Castle => Some(AdvancingAge::Imperial),
        AgeId::Imperial => None,
    }
}

fn as_age(age: AdvancingAge) -> AgeId {
    match age {
        AdvancingAge::Feudal => AgeId::Feudal,
        AdvancingAge::Castle => AgeId::Castle,
        AdvancingAge::Imperial => AgeId::Imperial,
    }
}

fn stage(world: &World, owner: i32, age: AdvancingAge) -> Option<&AgeProgressMechanicTransitions> {
    rules(world, owner)?
        .mechanics
        .age_progress
        .as_ref()?
        .transitions
        .iter()
        .find(|stage| stage.target_age == age)
}

fn score(
    world: &World,
    owner: i32,
    stage: &AgeProgressMechanicTransitions,
) -> DesktopHudAgeProgress {
    let seat = &world.players[&owner];
    let sources: Vec<_> = stage
        .sources
        .iter()
        .map(|source| {
            let raw = match source.kind {
                AgeProgressSource::Prosperity => world
                    .residents
                    .as_ref()
                    .map_or(0, |city| city.player_view(owner).prosperity),
                AgeProgressSource::Plunder => plunder::balance(world, owner),
                AgeProgressSource::Renown => seat.prestige,
                AgeProgressSource::TradeScale => world
                    .entities
                    .owned()
                    .filter(|entity| {
                        entity.owner_id == owner
                            && entity.hp > 0
                            && entity.trade_remote_market_id.is_some()
                    })
                    .count() as i32,
                AgeProgressSource::Food => seat.resources.food,
                AgeProgressSource::Gold => seat.resources.gold,
                AgeProgressSource::Fame => super::fame::earned(world, owner),
                AgeProgressSource::Patent => super::patent::balance(world, owner),
            };
            DesktopHudAgeProgressSources {
                kind: source.kind,
                points: raw.clamp(0, source.max_points),
            }
        })
        .collect();
    DesktopHudAgeProgress {
        target_age: stage.target_age,
        current: sources.iter().map(|source| source.points).sum(),
        threshold: stage.threshold,
        sources,
    }
}

pub(super) fn progress(world: &World, owner: i32) -> Option<DesktopHudAgeProgress> {
    let age = next_age(world.players.get(&owner)?.age)?;
    let stage = stage(world, owner, age)?;
    let in_progress = world
        .entities
        .owned()
        .filter(|entity| entity.owner_id == owner && entity.hp > 0)
        .any(|entity| {
            entity.landmark_age_target.is_some()
                || entity
                    .production_queue
                    .iter()
                    .any(|entry| entry.kind == ProductionQueueItemViewKind::Age)
        });
    (!in_progress).then(|| score(world, owner, stage))
}

pub(super) fn pending_branch(
    world: &World,
    owner: i32,
    age: AdvancingAge,
) -> Option<DesktopHudMechanicsPendingAgeBranch> {
    let branch = rules(world, owner)?
        .mechanics
        .age_branch
        .as_ref()?
        .transitions
        .iter()
        .find(|branch| branch.target_age == age)?;
    Some(DesktopHudMechanicsPendingAgeBranch {
        target_age: age,
        choices: branch
            .choices
            .iter()
            .map(|choice| DesktopHudMechanicsPendingAgeBranchChoices {
                id: choice.id.clone(),
                display_name: choice.display_name.clone(),
            })
            .collect(),
    })
}

pub(crate) struct AgeQuote {
    pub resources: ResourceBundle,
    pub plunder: i32,
    pub purchase: bool,
}

/// `None` selects the unchanged resource-and-landmark path for stages without points.
pub(crate) fn advancement(
    world: &World,
    owner: i32,
    age: AgeId,
    branch: Option<&str>,
) -> Option<Result<AgeQuote, &'static str>> {
    let target =
        next_age(world.players.get(&owner)?.age).filter(|target| as_age(*target) == age)?;
    let stage = stage(world, owner, target)?;
    let score = score(world, owner, stage);
    if score.current < score.threshold {
        return Some(Err("age_progress_required"));
    }
    if let Some(branches) = pending_branch(world, owner, target)
        && !branches
            .choices
            .iter()
            .any(|choice| Some(choice.id.as_str()) == branch)
    {
        return Some(Err("age_branch_required"));
    }
    let cost = rules(world, owner)
        .and_then(|rules| rules.mechanics.plunder.as_ref())
        .and_then(|plunder| {
            plunder
                .age_costs
                .iter()
                .find(|cost| cost.target_age == target)
        });
    let resources = ResourceBundle {
        food: 0,
        wood: 0,
        gold: stage.gold_cost.unwrap_or(0),
        stone: 0,
    };
    Some(Ok(AgeQuote {
        resources: cost.map_or(resources, |cost| cost.resources.clone()),
        plunder: cost.map_or(0, |cost| cost.plunder),
        purchase: stage.gold_cost.is_some(),
    }))
}

pub(crate) fn select_branch(world: &World, command: &SimCommand) -> Option<SimCommand> {
    let SimCommand::SelectAgeBranch {
        player_id,
        target_age,
        branch_id,
        ..
    } = command
    else {
        return None;
    };
    pending_branch(world, *player_id, *target_age)?;
    let producer = world.entities.iter().find(|entity| {
        entity.owner_id == *player_id
            && entity.is_complete
            && entity.hp > 0
            && entity.action != EntityActionState::Dead
            && world
                .get_def_for_entity(entity)
                .production
                .as_ref()
                .is_some_and(|def| def.can_advance_age)
    })?;
    Some(SimCommand::AdvanceAge {
        player_id: *player_id,
        queued: None,
        building_id: producer.id,
        target_age: as_age(*target_age),
        branch_id: Some(branch_id.clone()),
        landmark_tile: None,
        builder_ids: None,
    })
}

pub(crate) fn complete_age(
    world: &mut World,
    owner: i32,
    age: AgeId,
    branch_id: Option<&str>,
) -> bool {
    let Some(target) = next_age(world.players[&owner].age).filter(|target| as_age(*target) == age)
    else {
        return false;
    };
    if stage(world, owner, target).is_none() {
        return false;
    }
    if let Some(id) = branch_id.filter(|id| {
        pending_branch(world, owner, target)
            .is_some_and(|branches| branches.choices.iter().any(|choice| choice.id == *id))
    }) {
        let key = match target {
            AdvancingAge::Feudal => "feudal",
            AdvancingAge::Castle => "castle",
            AdvancingAge::Imperial => "imperial",
        };
        world
            .players
            .get_mut(&owner)
            .expect("age owner")
            .chosen_age_branches
            .insert(key.into(), id.into());
        world.events.push(SimEvent::AgeBranchSelected {
            tick: world.tick,
            player_id: owner,
            target_age: target,
            branch_id: id.into(),
        });
    }
    world.players.get_mut(&owner).expect("age owner").score += 500;
    world.set_age(owner, age).expect("validated seat age");
    true
}

pub(crate) fn refund(world: &mut World, owner: i32, item: &ProductionQueueItemView) {
    if item.kind != ProductionQueueItemViewKind::Age {
        return;
    }
    let Some(cost) = rules(world, owner)
        .and_then(|rules| rules.mechanics.plunder.as_ref())
        .and_then(|plunder| {
            plunder.age_costs.iter().find(|cost| {
                let key = match cost.target_age {
                    AdvancingAge::Feudal => "feudal",
                    AdvancingAge::Castle => "castle",
                    AdvancingAge::Imperial => "imperial",
                };
                item.id == key
            })
        })
        .map(|cost| cost.plunder)
    else {
        return;
    };
    if let Some(state) = &mut world.mechanics {
        let balance = state.plunder.entry(owner).or_default();
        *balance = balance.saturating_add(cost);
    }
}

pub(crate) fn unlocked(world: &World, owner: i32, id: &str, tech: bool) -> bool {
    let Some(branches) = rules(world, owner).and_then(|rules| rules.mechanics.age_branch.as_ref())
    else {
        return true;
    };
    let mut gated = false;
    for choice in branches
        .transitions
        .iter()
        .flat_map(|branch| &branch.choices)
    {
        let unlocks = if tech {
            &choice.unlock_tech_ids
        } else {
            &choice.unlock_entity_def_ids
        };
        if unlocks.iter().any(|unlock| unlock == id) {
            if world.players[&owner]
                .chosen_age_branches
                .values()
                .any(|chosen| chosen == &choice.id)
            {
                return true;
            }
            gated = true;
        }
    }
    !gated
}
