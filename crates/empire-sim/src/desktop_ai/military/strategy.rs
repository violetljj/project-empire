use std::collections::BTreeSet;

use empire_contracts::{
    generated::{
        CombatStance, DiplomaticStance, EngagementVerdict, RegimentState, RegimentView, Vec2i,
    },
    map::TerrainType,
};
use serde::{Deserialize, Serialize};

use crate::regiments::{config::RegimentRules, forecast::forecast};

use super::{
    Personality,
    intel::{Battle, distance, point},
};

mod rally;
#[cfg(test)]
mod tests;

const POST_RADIUS: i64 = 4_000;

#[derive(Clone, Debug, PartialEq, Deserialize, Serialize)]
pub(super) enum Mission {
    Retreat(Vec2i),
    Relief(u32, Option<Vec2i>),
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
    prior: Option<&super::Assignment>,
    home_guard: bool,
    claimed: &BTreeSet<String>,
) -> Option<Mission> {
    let view = battle.view;
    let previous = prior.map(|entry| &entry.mission);
    if let Some(mission) = rally::relief(battle, group, prior, personality) {
        return Some(mission);
    }
    if let Some(assignment) = prior
        && let Mission::Retreat(target) = &assignment.mission
        && !retreat_arrived(battle, &group.center, target)
        && battle.still_safe(&group.center, target)
    {
        // A spread company can already guard the pennant while its centre
        // never reaches the 1.8-tile point. Do not keep NoAttack forever
        // after regrouping in a safe post with no pursuer in contact.
        let reformed = matches!(group.state, RegimentState::Moving | RegimentState::Idle)
            && assignment.regroup.is_none_or(|r| view.tick >= r.until)
            && regrouped_at_post(battle, group, target, assignment.last_order)
            && immediate_enemy(battle, group, personality).is_none();
        if !reformed {
            return Some(Mission::Retreat(target.clone()));
        }
    }
    let aggression = i64::from(personality.aggression_permille.min(1000));
    if let Some(enemy) = immediate_enemy(battle, group, personality) {
        if outmatched(rules, group, enemy, personality) {
            return Some(withdraw(battle, group, &enemy.center, previous));
        }
        if !home_guard
            || battle
                .town
                .is_some_and(|town| distance(&point(town), &enemy.center) <= 10_000_i64.pow(2))
        {
            return Some(Mission::Engage(enemy.center.clone()));
        }
    }
    // The extended contact range also belongs to field companies. If
    // they clear immediate danger just as they reach a friendly post,
    // a new scouting order would erase the very threat they fled.
    let regroup = prior.and_then(|a| a.regroup);
    if let Some(r) = regroup
        && view.tick < r.until
        && let Some(Mission::Retreat(at) | Mission::Hold(_, at)) = previous
        && distance(&group.center, at) <= POST_RADIUS.pow(2)
        && battle.still_safe(&group.center, at)
        && let Some(post) = battle.districts.iter().find(|d| d.center == *at)
        && (home_guard || r.threatened(view, rules, group, personality))
    {
        return Some(Mission::Hold(post.region.id.clone(), at.clone()));
    }
    if home_guard && let Some(town) = battle.town {
        return Some(Mission::Guard(town.id));
    }
    if let Some(Mission::Capture(id, target) | Mission::Hold(id, target)) = previous
        && regroup.is_none()
        && battle
            .districts
            .iter()
            .any(|district| district.region.id == *id && battle.friendly(district.region))
        && distance(&group.center, target) <= 5500_i64.pow(2)
    {
        return Some(Mission::Hold(id.clone(), target.clone()));
    }
    if let Some(camp) = battle
        .camps()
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
    // A timed-out patrol may see only the same unreachable tile.
    // Let its recall change the search centre before looking again.
    // Contacts, camps and a real capture opportunity still come first.
    if let Some(order) = prior
        && let Mission::Guard(id) = order.mission
        && group.stance == CombatStance::Defensive
        && view.tick.saturating_sub(order.last_order) < 6 * empire_contracts::generated::SIM_TPS
        && battle.town.is_some_and(|town| town.id == id)
        && !stationed(battle, &order.mission, group)
    {
        return Some(Mission::Guard(id));
    }
    let prior_scout = prior.and_then(|entry| match &entry.mission {
        Mission::Scout(at) => Some((at, view.tick.saturating_sub(entry.last_order))),
        _ => None,
    });
    let from = (group.center.x / 1000, group.center.y / 1000);
    let unknown = |x, y| {
        x >= 1
            && y >= 1
            && x < view.map_width - 1
            && y < view.map_height - 1
            && !view.is_explored(x, y)
    };
    if let Some(target) = scouting_goal(group.id, from, prior_scout, unknown) {
        return Some(Mission::Scout(target));
    }
    battle.town.map(|town| Mission::Guard(town.id))
}

// The first company may occupy the pennant while a subsequent line of
// infantry physically cannot stack on the same square. After the peel-off
// window, use nearby, visible friendly companies as cover. A remote roster,
// an unsettled flag or an enemy at the post must not end the withdrawal.
fn regrouped_at_post(battle: &Battle, group: &RegimentView, target: &Vec2i, issued: u32) -> bool {
    let Some(d) = battle.districts.iter().find(|d| d.center == *target) else {
        return false;
    };
    let gap = distance(&group.center, target);
    gap <= POST_RADIUS.pow(2)
        || gap <= 8000_i64.pow(2)
            && battle.view.tick.saturating_sub(issued) >= 30 * empire_contracts::generated::SIM_TPS
            && d.region.controller_player_id == Some(battle.view.player_id)
            && !d.region.capture.as_ref().is_some_and(|c| c.contested)
            && battle
                .own_regiments
                .iter()
                .filter(|other| {
                    other.id != group.id
                        && !matches!(
                            other.state,
                            RegimentState::Routing | RegimentState::Withdrawing
                        )
                        && distance(&other.center, target) <= 6000_i64.pow(2)
                })
                .map(|other| other.members.len())
                .sum::<usize>()
                >= 8
}

pub(super) fn immediate_enemy<'a>(
    battle: &Battle<'a>,
    group: &RegimentView,
    personality: Personality,
) -> Option<&'a RegimentView> {
    let aggression = i64::from(personality.aggression_permille.min(1000));
    battle
        .enemies
        .iter()
        .copied()
        .filter(|enemy| distance(&group.center, &enemy.center) <= (7000 + 5 * aggression).pow(2))
        .min_by_key(|enemy| (distance(&group.center, &enemy.center), enemy.id))
}

pub(super) fn outmatched(
    rules: &RegimentRules,
    group: &RegimentView,
    enemy: &RegimentView,
    personality: Personality,
) -> bool {
    let mut ready = group.clone();
    if ready.stance == CombatStance::NoAttack {
        ready.stance = CombatStance::Aggressive;
    }
    let intact = group.members.len() as u32 * 1000 / group.size.max(1) as u32;
    intact <= u32::from(personality.retreat_threshold_permille)
        && forecast(rules, &ready, enemy).verdict == EngagementVerdict::Disadvantage
}

// Separation can push a braced guard just beyond its station, at
// which point a fresh Retreat would disarm it for one beat, put it
// straight back on station and alternate indefinitely. Only a posted
// company defending this same town gets a little space to fight.
fn holds_gate(group: &RegimentView, at: &Vec2i, town: u32, previous: Option<&Mission>) -> bool {
    matches!(previous, Some(Mission::Guard(id)) if *id==town)
        && group.stance == CombatStance::Defensive
        && matches!(
            group.state,
            RegimentState::Engaged | RegimentState::Braced | RegimentState::Idle
        )
        && distance(&group.center, at) <= 7000_i64.pow(2)
}

fn withdraw(
    battle: &Battle,
    group: &RegimentView,
    threat: &Vec2i,
    previous: Option<&Mission>,
) -> Mission {
    let from = &group.center;
    if let Some(town) = battle.town
        && (stationed(battle, &Mission::Guard(town.id), group)
            || holds_gate(group, &point(town), town.id, previous))
    {
        return Mission::Guard(town.id);
    }
    if let Some(post) = battle.safe_post(from, threat) {
        let at = &post.center;
        // Do not turn straight back towards town on reaching a safe outer
        // pennant. The wider holding radius absorbs movement inside the ranks.
        if retreat_arrived(battle, from, at)
            || matches!(previous, Some(mission @ Mission::Hold(id, _))
                if id == &post.region.id && stationed(battle, mission, group))
        {
            return Mission::Hold(post.region.id.clone(), at.clone());
        }
        return Mission::Retreat(at.clone());
    }
    if let Some(town) = battle.town {
        let home = point(town);
        if battle.clear_retreat(from, &home) {
            return Mission::Retreat(home);
        }
    }
    // Surrounded: don't order an unarmed march through the contact.
    Mission::Engage(threat.clone())
}

// The search rings move with the company. Re-centring them every beat
// can bounce a patrol between opposite banks just because its centre
// crossed a tile edge. Finish the probe unless better intelligence arrived.
fn scouting_goal(
    id: i32,
    from: (i32, i32),
    previous: Option<(&Vec2i, u32)>,
    unknown: impl Fn(i32, i32) -> bool,
) -> Option<Vec2i> {
    if let Some((goal, age)) = previous
        && age < 15 * empire_contracts::generated::SIM_TPS
        && unknown(goal.x / 1000, goal.y / 1000)
    {
        return Some(goal.clone());
    }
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
            .skip(id.unsigned_abs() as usize % 8)
            .take(8)
        {
            let (x, y) = (from.0 + offset.0, from.1 + offset.1);
            if unknown(x, y) {
                let goal = Vec2i {
                    x: x * 1000 + 500,
                    y: y * 1000 + 500,
                };
                if previous.is_none_or(|(old, _)| *old != goal) {
                    return Some(goal);
                }
            }
        }
    }
    None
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

pub(super) fn movement_target(battle: &Battle, mission: &Mission, group: &RegimentView) -> bool {
    let target = match mission {
        Mission::Capture(_, target)
        | Mission::Hold(_, target)
        | Mission::Retreat(target)
        | Mission::Relief(_, Some(target))
        | Mission::Engage(target)
        | Mission::Scout(target) => target,
        Mission::Guard(_) | Mission::Relief(_, None) | Mission::Clear(_) => return false,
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
        Mission::Guard(target) => {
            battle
                .town
                .filter(|town| town.id == *target)
                .is_some_and(|town| {
                    distance(&group.center, &point(town))
                        <= super::guard_post::STATION_RADIUS.pow(2)
                })
        }
        Mission::Hold(_, target) | Mission::Capture(_, target) => {
            distance(&group.center, target) <= POST_RADIUS.pow(2)
        }
        _ => false,
    }
}

#[test]
fn a_patrol_keeps_the_unknown_bank_across_a_tile_boundary_but_can_abandon_it() {
    let west = Vec2i { x: 21500, y: 42500 };
    let east = Vec2i { x: 57500, y: 23500 };
    let unsurveyed = |x, y| matches!((x, y), (21, 42) | (57, 23));
    assert_eq!(
        scouting_goal(0, (37, 26), None, unsurveyed),
        Some(west.clone())
    );
    assert_eq!(
        scouting_goal(0, (37, 23), Some((&west, 8)), unsurveyed),
        Some(west.clone())
    );
    assert_eq!(
        scouting_goal(0, (37, 23), Some((&west, 8)), |x, y| x == 57 && y == 23),
        Some(east.clone())
    );
    assert_eq!(
        scouting_goal(0, (37, 23), Some((&west, 320)), unsurveyed),
        Some(east)
    );
}
