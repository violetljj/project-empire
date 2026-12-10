use empire_contracts::generated::{AgeId, RegimentArchetype, ResourceBundle, SimCommand};

use crate::{
    economy::unit_available,
    engine::{PlayerView, World},
    regiments::{RegimentRules, regiment_cost},
};

use crate::desktop_ai::difficulty::Profile;

#[derive(Clone, Debug)]
pub(crate) struct Recruit {
    building: u32,
    unit: String,
    archetype: RegimentArchetype,
    population: i32,
    cost: ResourceBundle,
}

pub(in crate::desktop_ai) fn should_recruit(tick: u32, owner: i32, profile: Profile) -> bool {
    tick / profile.military_ticks % profile.recruit_cycles
        == (owner as u32 % profile.recruit_cycles) * 3 % profile.recruit_cycles
}

fn rank(age: AgeId) -> u8 {
    match age {
        AgeId::Dark => 0,
        AgeId::Feudal => 1,
        AgeId::Castle => 2,
        AgeId::Imperial => 3,
    }
}

/// Filter training options with the same content gates used by the command handler.
pub(crate) fn observe(world: &World, view: &PlayerView) -> Vec<Recruit> {
    let player = &world.players[&view.player_id];
    let mut options = Vec::new();
    for building in view
        .own_entities
        .iter()
        .filter(|actor| actor.is_complete && actor.hp > 0 && actor.production_queue.is_empty())
    {
        let Some(producer) = view.resolved_defs[&building.def_id].production.as_ref() else {
            continue;
        };
        for unit in &producer.trainable_ids {
            let Some(def) = view.resolved_defs.get(unit) else {
                continue;
            };
            let (Some(archetype), Some(regiment), Some(cost)) =
                (def.archetype, def.regiment.as_ref(), regiment_cost(def))
            else {
                continue;
            };
            if def.livestock_cost.is_some()
                || rank(def.age) > rank(view.age)
                || !unit_available(world, player, unit)
            {
                continue;
            }
            options.push(Recruit {
                building: building.id,
                unit: unit.clone(),
                archetype,
                population: def.population_cost * regiment.size,
                cost,
            });
        }
    }
    options
}

pub(in crate::desktop_ai) fn train(
    view: &PlayerView,
    rules: &RegimentRules,
    profile: Profile,
) -> Option<SimCommand> {
    let mut deployed = 0;
    let mut enemy = None;
    for regiment in &view.regiments {
        let Some(id) = regiment
            .members
            .first()
            .and_then(|&id| u32::try_from(id).ok())
        else {
            continue;
        };
        if view
            .own_entities
            .binary_search_by_key(&id, |actor| actor.id)
            .is_ok()
        {
            deployed += regiment.members.len();
        } else if view
            .visible_enemies
            .binary_search_by_key(&id, |actor| actor.id)
            .is_ok()
        {
            enemy.get_or_insert(regiment.archetype);
        }
    }
    if deployed >= profile.recruit_limit {
        return None;
    }
    let stock = &view.resources;
    let reserve = |amount| amount * profile.recruit_reserve_percent / 100;
    let option = view
        .desktop_recruits
        .iter()
        .filter(|quote| {
            view.population + quote.population <= view.population_cap
                && stock.food >= quote.cost.food + reserve(110)
                && stock.wood >= quote.cost.wood + reserve(70)
                && stock.gold >= quote.cost.gold + reserve(60)
                && stock.stone >= quote.cost.stone
        })
        .max_by_key(|quote| {
            (
                enemy.map_or(1000, |enemy| rules.counter_permille(quote.archetype, enemy)),
                std::cmp::Reverse(quote.building),
                std::cmp::Reverse(quote.unit.as_str()),
            )
        })?;
    Some(SimCommand::Train {
        player_id: view.player_id,
        queued: None,
        building_id: option.building,
        unit_def_id: option.unit.clone(),
        count: 1,
    })
}
