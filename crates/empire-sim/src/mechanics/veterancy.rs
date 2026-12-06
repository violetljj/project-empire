use crate::{
    combat::veteran_hit_points,
    engine::{Entity, World},
    math::StateHasher,
};
use empire_contracts::generated::{
    DesktopHudVeteran, DiplomaticStance, EntityKind, VeterancyMechanic,
};
use std::collections::BTreeMap;

#[derive(Clone, Default, serde::Deserialize, serde::Serialize)]
pub(super) struct State {
    // Target -> actual damage contributors (owner at the time of the hit, last eligible tick).
    assists: BTreeMap<u32, BTreeMap<u32, (i32, u32)>>,
    service: BTreeMap<u32, (i32, i32, Option<String>)>,
}

fn rule<'a>(world: &'a World, actor: &Entity) -> Option<&'a VeterancyMechanic> {
    let rule = super::rules(world, actor.owner_id)?
        .mechanics
        .veterancy
        .as_ref()?;
    let def = world.get_def_for_entity(actor);
    (def.kind == EntityKind::Unit && rule.unit_tags.iter().any(|tag| def.tags.contains(tag)))
        .then_some(rule)
}

pub(crate) fn participates(world: &World, actor: &Entity) -> bool {
    rule(world, actor).is_some()
}

pub(crate) fn hit(world: &mut World, owner: i32, source: Option<u32>, target: u32) {
    let Some(actor) = source.and_then(|id| world.entities.get(id)) else {
        return;
    };
    let Some(rule) = rule(world, actor) else {
        return;
    };
    let victim = world.entities.get(target).expect("impact target");
    if actor.owner_id != owner
        || actor.hp <= 0
        || !world.players.contains_key(&victim.owner_id)
        || world.players[&owner].stance(victim.owner_id) != DiplomaticStance::Enemy
        || world.get_def_for_entity(victim).kind != EntityKind::Unit
    {
        return;
    }
    let expires = world.tick.saturating_add(rule.assist_window_ticks as u32);
    let actor = actor.id;
    world
        .mechanics
        .as_mut()
        .expect("veterancy enabled")
        .veterans
        .assists
        .entry(target)
        .or_default()
        .insert(actor, (owner, expires));
}

pub(crate) fn clear_assists(world: &mut World, target: u32) {
    if let Some(state) = &mut world.mechanics {
        state.veterans.assists.remove(&target);
    }
}

/// Credits each live participant once, irrespective of who landed the last hit.
pub(crate) fn award(world: &mut World, target: u32, defeated_owner: i32) -> Vec<u32> {
    let Some(hits) = world
        .mechanics
        .as_mut()
        .and_then(|m| m.veterans.assists.remove(&target))
    else {
        return Vec::new();
    };
    let mut promoted = Vec::new();
    for (id, (owner, expires)) in hits {
        if world.tick > expires
            || world.players[&owner].stance(defeated_owner) != DiplomaticStance::Enemy
        {
            continue;
        }
        let Some(actor) = world
            .entities
            .get(id)
            .filter(|e| e.hp > 0 && e.owner_id == owner)
        else {
            continue;
        };
        let Some(rule) = rule(world, actor) else {
            continue;
        };
        let prior = world
            .mechanics
            .as_ref()
            .expect("veterancy enabled")
            .veterans
            .service
            .get(&id)
            .filter(|(seat, _, _)| *seat == owner)
            .map_or(0, |(_, n, _)| *n);
        let count = prior.saturating_add(1);
        let rank = rule
            .thresholds
            .iter()
            .filter(|&&threshold| count >= threshold)
            .count() as i32;
        let gained = rank - actor.veteran_rank;
        let name = (rank == 3).then(|| {
            format!(
                "{}·{}",
                rule.rank_names[(id as usize - 1) % rule.rank_names.len()],
                id
            )
        });
        let actor = world.entities.get_mut(id).expect("contributor exists");
        if gained > 0 {
            actor.veteran_rank = rank;
            actor.max_hp = veteran_hit_points(actor.max_hp, gained);
            actor.hp = veteran_hit_points(actor.hp, gained);
            if let Some(name) = &name {
                promoted.push(id);
                if let Some(log) = &mut world.analytics {
                    log.record_veteran(world.tick, owner, name, actor.x, actor.y, false);
                }
            }
        }
        world
            .mechanics
            .as_mut()
            .expect("veterancy enabled")
            .veterans
            .service
            .insert(id, (owner, count, name));
    }
    promoted
}

pub(crate) fn removed(world: &mut World, actor: &Entity) {
    let Some(state) = &mut world.mechanics else {
        return;
    };
    state.veterans.assists.remove(&actor.id);
    if let Some((owner, _, Some(name))) = state.veterans.service.remove(&actor.id)
        && owner == actor.owner_id
        && let Some(log) = &mut world.analytics
    {
        log.record_veteran(world.tick, owner, &name, actor.x, actor.y, true);
    }
}

pub(super) fn prune(world: &mut World) {
    if !world
        .tick
        .is_multiple_of(empire_contracts::generated::SIM_TPS)
    {
        return;
    }
    let Some(state) = &mut world.mechanics else {
        return;
    };
    state.veterans.assists.retain(|_, hits| {
        hits.retain(|&id, &mut (owner, until)| {
            until >= world.tick
                && world
                    .entities
                    .get(id)
                    .is_some_and(|e| e.hp > 0 && e.owner_id == owner)
        });
        !hits.is_empty()
    });
}

pub(super) fn hud(world: &World, owner: i32) -> Option<Vec<DesktopHudVeteran>> {
    super::rules(world, owner)?.mechanics.veterancy.as_ref()?;
    let state = &world.mechanics.as_ref()?.veterans;
    Some(
        state
            .service
            .iter()
            .filter_map(|(&id, (seat, count, name))| {
                let actor = world.entities.get(id)?;
                (*seat == owner && actor.owner_id == owner && actor.hp > 0).then(|| {
                    DesktopHudVeteran {
                        entity_id: id,
                        participations: *count,
                        rank: actor.veteran_rank,
                        name: name.clone(),
                    }
                })
            })
            .collect(),
    )
}

impl State {
    pub(super) fn write_hash(&self, hash: &mut StateHasher) {
        if self.assists.is_empty() && self.service.is_empty() {
            return;
        }
        hash.write_string("veterancy-v1");
        hash.write_int(self.assists.len() as i32);
        for (&target, hits) in &self.assists {
            hash.write_int(target as i32);
            hash.write_int(hits.len() as i32);
            for (&id, &(owner, until)) in hits {
                hash.write_int(id as i32);
                hash.write_int(owner);
                hash.write_int(until as i32);
            }
        }
        hash.write_int(self.service.len() as i32);
        for (&id, (owner, count, name)) in &self.service {
            hash.write_int(id as i32);
            hash.write_int(*owner);
            hash.write_int(*count);
            hash.write_string(name.as_deref().unwrap_or_default());
        }
    }
}
