use std::collections::BTreeSet;

use empire_contracts::{
    generated::{
        CombatStance, DiplomaticStance, EngagementVerdict, EntityKind, RegimentState, RegimentView,
        SimCommand, Vec2i,
    },
    map::TerrainType,
};
use serde::{Deserialize, Serialize};

use crate::regiments::{config::RegimentRules, forecast::forecast};

use super::{
    Personality,
    intel::{Battle, distance, point},
};

#[derive(Clone, Debug, PartialEq, Deserialize, Serialize)]
pub(super) enum Mission {
    Retreat(Vec2i),
    Engage(Vec2i),
    Capture(String, Vec2i),
    Hold(String, Vec2i),
    Clear(u32),
    Guard(u32),
    Scout(Vec2i),
}

pub(super) fn choose(
    battle: &Battle,
    group: &RegimentView,
    rules: &RegimentRules,
    personality: Personality,
    previous: Option<&Mission>,
    home_guard: bool,
    claimed: &BTreeSet<String>,
) -> Option<Mission> {
    let view = battle.view;
    if let Some(Mission::Retreat(target)) = previous
        && !retreat_arrived(battle, &group.center, target)
    {
        return Some(Mission::Retreat(target.clone()));
    }
    let aggression = i64::from(personality.aggression_permille.min(1000));
    let enemy = battle
        .enemies
        .iter()
        .copied()
        .filter(|enemy| distance(&group.center, &enemy.center) <= (7000 + 5 * aggression).pow(2))
        .min_by_key(|enemy| (distance(&group.center, &enemy.center), enemy.id));
    if let Some(enemy) = enemy {
        let mut ready = group.clone();
        if ready.stance == CombatStance::NoAttack {
            ready.stance = CombatStance::Aggressive;
        }
        let assessment = forecast(rules, &ready, enemy);
        let intact = group.members.len() as u32 * 1000 / group.size.max(1) as u32;
        if assessment.verdict == EngagementVerdict::Disadvantage
            && intact <= u32::from(personality.retreat_threshold_permille)
        {
            if let Some(position) = battle.safe_position(&group.center)
                && !retreat_arrived(battle, &group.center, &position)
            {
                return Some(Mission::Retreat(position));
            }
            if let Some(town) = battle.town {
                return Some(Mission::Guard(town.id));
            }
        }
        if !home_guard
            || battle
                .town
                .is_some_and(|town| distance(&point(town), &enemy.center) <= 10_000_i64.pow(2))
        {
            return Some(Mission::Engage(enemy.center.clone()));
        }
    }
    if home_guard && let Some(town) = battle.town {
        return Some(Mission::Guard(town.id));
    }
    if let Some(Mission::Capture(id, target) | Mission::Hold(id, target)) = previous
        && battle
            .districts
            .iter()
            .any(|district| district.region.id == *id && battle.friendly(district.region))
        && distance(&group.center, target) <= 5500_i64.pow(2)
    {
        return Some(Mission::Hold(id.clone(), target.clone()));
    }
    if let Some(camp) = battle
        .camps
        .iter()
        .copied()
        .filter(|camp| distance(&group.center, &point(camp)) <= 16_000_i64.pow(2))
        .min_by_key(|camp| (distance(&group.center, &point(camp)), camp.id))
    {
        return Some(Mission::Clear(camp.id));
    }
    if let Some(district) = battle
        .districts
        .iter()
        .filter(|d| {
            let holder = d.region.controller_player_id.or(d.region.owner_player_id);
            holder.is_none_or(|id| {
                view.other_players.iter().any(|rival| {
                    rival.player_id == id
                        && (rival.our_stance == DiplomaticStance::Enemy
                            || rival.their_stance == DiplomaticStance::Enemy)
                })
            }) && !claimed.contains(&d.region.id)
        })
        .min_by_key(|d| {
            let pressure = i64::from((d.enemies - d.ours).max(0)) * (1200 - aggression) * 1000;
            let bonus = d.importance as i64 * 6_000_000;
            (
                distance(&group.center, &d.center) + pressure - bonus,
                d.region.id.as_str(),
            )
        })
    {
        return Some(Mission::Capture(
            district.region.id.clone(),
            district.center.clone(),
        ));
    }
    let from = (group.center.x / 1000, group.center.y / 1000);
    for ring in [8, 12, 16, 20] {
        let offsets = [
            (ring, 0),
            (0, ring),
            (-ring, 0),
            (0, -ring),
            (ring, ring),
            (-ring, ring),
            (ring, -ring),
            (-ring, -ring),
        ];
        for offset in offsets
            .into_iter()
            .cycle()
            .skip(group.id.unsigned_abs() as usize % 8)
            .take(8)
        {
            let (x, y) = (from.0 + offset.0, from.1 + offset.1);
            if x >= 1
                && y >= 1
                && x < view.map_width - 1
                && y < view.map_height - 1
                && !view.is_explored(x, y)
            {
                return Some(Mission::Scout(Vec2i {
                    x: x * 1000 + 500,
                    y: y * 1000 + 500,
                }));
            }
        }
    }
    battle.town.map(|town| Mission::Guard(town.id))
}

fn retreat_arrived(battle: &Battle, center: &Vec2i, target: &Vec2i) -> bool {
    const ARRIVAL: i64 = 1800;
    if let Some(town) = battle.town {
        let footprint = &battle.view.resolved_defs[&town.def_id].footprint;
        let half_width = i64::from(town.footprint_tiles_x.or(footprint.tiles_x).unwrap_or(1)) * 500;
        let half_height =
            i64::from(town.footprint_tiles_y.or(footprint.tiles_y).unwrap_or(1)) * 500;
        let dx = |x| (i64::from(x) - i64::from(town.x)).abs();
        let dy = |y| (i64::from(y) - i64::from(town.y)).abs();
        if dx(target.x) <= half_width && dy(target.y) <= half_height {
            // The path ends outside the occupied footprint, not at its center.
            return (dx(center.x) - half_width).max(0).pow(2)
                + (dy(center.y) - half_height).max(0).pow(2)
                <= ARRIVAL.pow(2);
        }
    }
    distance(center, target) <= ARRIVAL.pow(2)
}

pub(super) fn reinforce(battle: &Battle, rules: &RegimentRules) -> Option<SimCommand> {
    let view = battle.view;
    let radius_sq = i64::from(rules.reinforce_radius_milli).pow(2);
    let host = |group: &RegimentView| {
        view.own_entities.iter().any(|actor| {
            actor.is_complete
                && actor.hp > 0
                && distance(&group.center, &point(actor)) <= radius_sq
                && view.resolved_defs.get(&actor.def_id).is_some_and(|def| {
                    def.kind == EntityKind::Building
                        && def
                            .tags
                            .iter()
                            .any(|tag| rules.reinforce_tags.contains(tag))
                })
                && group.members.iter().all(|&id| {
                    view.own_entities
                        .binary_search_by_key(&(id as u32), |member| member.id)
                        .ok()
                        .map(|index| &view.own_entities[index])
                        .is_some_and(|member| {
                            member.garrisoned_in_id.is_none()
                                && distance(&point(member), &point(actor)) <= radius_sq
                        })
                })
        })
    };
    let target = battle.enemies.first().map(|enemy| enemy.archetype);
    let regiment = battle
        .own_regiments
        .iter()
        .filter(|group| {
            let missing = group.size - group.members.len() as i32;
            let Some(def) = view.resolved_defs.get(&group.def_id) else {
                return false;
            };
            if group.id < 0
                || missing <= 0
                || def.livestock_cost.is_some()
                || group.state != RegimentState::Idle
                || !host(group)
            {
                return false;
            }
            let price = &rules.profile(group.archetype).reinforce_cost;
            view.population + missing * def.population_cost <= view.population_cap
                && view.resources.food >= price.food * missing
                && view.resources.wood >= price.wood * missing
                && view.resources.gold >= price.gold * missing
                && view.resources.stone >= price.stone * missing
        })
        .max_by_key(|group| {
            (
                target.map_or(1000, |arch| rules.counter_permille(group.archetype, arch)),
                std::cmp::Reverse(group.id),
            )
        })?;
    Some(SimCommand::Reinforce {
        player_id: view.player_id,
        queued: None,
        regiment_id: regiment.id,
    })
}

pub(super) fn movement_target(battle: &Battle, mission: &Mission, group: &RegimentView) -> bool {
    let target = match mission {
        Mission::Capture(_, target)
        | Mission::Hold(_, target)
        | Mission::Retreat(target)
        | Mission::Engage(target)
        | Mission::Scout(target) => target,
        Mission::Guard(_) | Mission::Clear(_) => return false,
    };
    let (x, y) = (target.x / 1000, target.y / 1000);
    distance(&group.center, target) <= 2200_i64.pow(2)
        && battle
            .view
            .tile_terrain(x, y)
            .is_none_or(|tile| !matches!(tile, TerrainType::DeepWater | TerrainType::Rock))
}

pub(super) fn stationed(battle: &Battle, mission: &Mission, group: &RegimentView) -> bool {
    match mission {
        Mission::Guard(target) => battle
            .town
            .filter(|town| town.id == *target)
            .is_some_and(|town| distance(&group.center, &point(town)) <= 5500_i64.pow(2)),
        Mission::Hold(_, target) | Mission::Capture(_, target) => {
            distance(&group.center, target) <= 4000_i64.pow(2)
        }
        _ => false,
    }
}
