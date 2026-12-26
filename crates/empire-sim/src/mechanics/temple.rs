mod validation;
pub(super) use validation::{validate, validate_references};

use empire_contracts::generated::{AdvancingAge, AgeId, DesktopHudTemple, SimCommand, SimEvent};
use serde::{Deserialize, Serialize};

use super::{Mechanics, capture, civilization_rules, rules, solar};
use crate::{
    economy::{contains, spend},
    engine::{Entity, World},
    math::StateHasher,
};

#[derive(Clone, Serialize, Deserialize)]
pub(super) struct Project {
    owner: i32,
    target: AdvancingAge,
    level: u32,
    complete_at: u32,
}

fn age(target: AdvancingAge) -> AgeId {
    match target {
        AdvancingAge::Feudal => AgeId::Feudal,
        AdvancingAge::Castle => AgeId::Castle,
        AdvancingAge::Imperial => AgeId::Imperial,
    }
}

pub(crate) fn busy(world: &World, building: u32) -> bool {
    world
        .mechanics
        .as_ref()
        .is_some_and(|m| m.temple_projects.contains_key(&building))
}

impl World {
    /// Only completed upgrades change the model; a newly built temple starts at stage one.
    pub fn temple_appearance_stage(&self, entity: &Entity) -> Option<u8> {
        let state = self.mechanics.as_ref()?;
        let rule = state
            .seats
            .get(&entity.owner_id)?
            .mechanics
            .staged_building
            .as_ref()?;
        if entity.hp <= 0 || !entity.is_complete || entity.def_id != rule.building_def_id {
            return None;
        }
        // The validated rules contain at most one upgrade per advancing age.
        let level = state.temple_levels.get(&entity.id).copied().unwrap_or(0);
        Some(level as u8 + 1)
    }
}

pub(crate) fn order(world: &mut World, cmd: &SimCommand) -> bool {
    let SimCommand::AdvanceAge {
        player_id,
        building_id,
        target_age,
        branch_id,
        landmark_tile,
        ..
    } = cmd
    else {
        return false;
    };
    let owner = *player_id;
    let Some(rules) = civilization_rules(world, owner) else {
        return false;
    };
    let Some(rule) = &rules.mechanics.staged_building else {
        return false;
    };
    if !rule
        .stages
        .iter()
        .any(|stage| age(stage.target_age) == *target_age)
    {
        return false;
    }
    let state = world.mechanics.as_ref().expect("staged rules enabled");
    let level = state.temple_levels.get(building_id).copied().unwrap_or(0);
    let stage = rule.stages.get(level as usize);
    let building = world.entities.get(*building_id);
    let reason = if building.is_none_or(|e| {
        e.hp <= 0 || !e.is_complete || e.owner_id != owner || e.def_id != rule.building_def_id
    }) {
        Some("tribute_requires_temple")
    } else if stage.is_none_or(|s| age(s.target_age) != *target_age)
        || (*target_age as u8) > (world.players[&owner].age as u8) + 1
        || branch_id.is_some()
        || landmark_tile.is_some()
    {
        Some("invalid_temple_stage")
    } else if !building.expect("checked").production_queue.is_empty()
        || state.temple_projects.values().any(|p| p.owner == owner)
    {
        Some("temple_busy")
    } else {
        None
    };
    let reject = |world: &mut World, reason: &str| {
        world.events.push(SimEvent::CommandRejected {
            tick: world.tick,
            player_id: owner,
            reason: reason.into(),
        });
    };
    if let Some(reason) = reason {
        reject(world, reason);
        return true;
    }
    let stage = stage.expect("validated next stage");
    if !contains(&world.players[&owner].resources, &stage.resources) {
        reject(world, "insufficient_resources");
        return true;
    }
    let Some(captives) = capture::tribute(world, owner, *building_id, stage.captives as usize)
    else {
        reject(world, "tribute_requires_captives");
        return true;
    };
    let project = Project {
        owner,
        target: stage.target_age,
        level: level + 1,
        complete_at: world
            .tick
            .saturating_add(solar::duration(world, owner, stage.base_ticks)),
    };
    spend(
        &mut world
            .players
            .get_mut(&owner)
            .expect("temple owner")
            .resources,
        &stage.resources,
    );
    for id in captives {
        capture::consume(world, id);
    }
    world
        .mechanics
        .as_mut()
        .expect("staged rules enabled")
        .temple_projects
        .insert(*building_id, project);
    true
}

pub(super) fn step(world: &mut World) {
    let Some(state) = world.mechanics.as_mut() else {
        return;
    };
    state
        .temple_levels
        .retain(|id, _| world.entities.get(*id).is_some_and(|e| e.hp > 0));
    let mut finished = Vec::new();
    state.temple_projects.retain(|&id, project| {
        if world
            .entities
            .get(id)
            .is_none_or(|e| e.hp <= 0 || e.owner_id != project.owner)
        {
            return false;
        }
        if world.tick >= project.complete_at {
            finished.push((id, project.clone()));
            return false;
        }
        true
    });
    for (id, project) in finished {
        world
            .mechanics
            .as_mut()
            .expect("staged rules enabled")
            .temple_levels
            .insert(id, project.level);
        let next = age(project.target);
        if (world.players[&project.owner].age as u8) < next as u8 {
            world
                .players
                .get_mut(&project.owner)
                .expect("temple owner")
                .score += 500;
            world
                .set_age(project.owner, next)
                .expect("validated temple owner");
        }
    }
}

pub(crate) fn unlocked(world: &World, owner: i32, id: &str, tech: bool) -> bool {
    let Some(rule) = rules(world, owner).and_then(|r| r.mechanics.staged_building.as_ref()) else {
        return true;
    };
    let gate = rule.stages.iter().position(|stage| {
        (if tech {
            &stage.unlock_tech_ids
        } else {
            &stage.unlock_entity_def_ids
        })
        .iter()
        .any(|x| x == id)
    });
    gate.is_none_or(|index| {
        world.mechanics.as_ref().is_some_and(|m| {
            m.temple_levels.iter().any(|(building, level)| {
                *level as usize > index
                    && world
                        .entities
                        .get(*building)
                        .is_some_and(|b| b.hp > 0 && b.owner_id == owner)
            })
        })
    })
}

pub(super) fn hud(world: &World, owner: i32) -> Option<Vec<DesktopHudTemple>> {
    let rule = rules(world, owner)?.mechanics.staged_building.as_ref()?;
    let state = world.mechanics.as_ref()?;
    Some(
        world
            .entities
            .owned()
            .filter(|b| {
                b.owner_id == owner && b.hp > 0 && b.is_complete && b.def_id == rule.building_def_id
            })
            .map(|b| {
                let p = state.temple_projects.get(&b.id);
                DesktopHudTemple {
                    entity_id: b.id,
                    level: state.temple_levels.get(&b.id).copied().unwrap_or(0) as i32,
                    target_age: p.map(|p| p.target),
                    remaining_ticks: p.map(|p| {
                        p.complete_at
                            .saturating_sub(world.tick)
                            .min(i32::MAX as u32) as i32
                    }),
                }
            })
            .collect(),
    )
}

pub(super) fn write_hash(state: &Mechanics, hash: &mut StateHasher) {
    if state.temple_projects.is_empty() && state.temple_levels.is_empty() {
        return;
    }
    hash.write_string("temple_projects");
    hash.write_int(state.temple_projects.len() as i32);
    for (&id, p) in &state.temple_projects {
        for n in [
            id as i32,
            p.owner,
            p.target as i32,
            p.level as i32,
            p.complete_at as i32,
        ] {
            hash.write_int(n);
        }
    }
    hash.write_int(state.temple_levels.len() as i32);
    for (&id, &level) in &state.temple_levels {
        hash.write_int(id as i32);
        hash.write_int(level as i32);
    }
}
