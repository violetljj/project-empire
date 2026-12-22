//! A retreat is not an order to stay disarmed at a blocked town door.
//! A company that has reached a substantial friendly line can turn and help
//! it. The tactical aim is limited to contacts on the town side of the line.
use super::super::Assignment;
use super::{Battle, CombatStance, Mission, RegimentState, RegimentView, Vec2i, distance, point};
use empire_contracts::generated::SIM_TPS;

const PERIMETER: i64 = 8000;
const RANKS: i64 = 6000;

fn formed(group: &RegimentView) -> bool {
    matches!(
        group.state,
        RegimentState::Idle
            | RegimentState::Moving
            | RegimentState::Braced
            | RegimentState::Engaged
            | RegimentState::Charging
    )
}

fn reinforced(battle: &Battle, group: &RegimentView, home: &Vec2i) -> bool {
    let required = 8 + 2 * group.members.len();
    let view = battle.view;
    // Count actual, nearby soldiers. A scattered regiment's centre, routed
    // orders, civilians or passengers aren't cover.
    battle
        .own_regiments
        .iter()
        .filter(|other| {
            other.id != group.id && other.stance != CombatStance::NoAttack && formed(other)
        })
        .flat_map(|other| &other.members)
        .filter_map(|&id| {
            let index = view
                .own_entities
                .binary_search_by_key(&u32::try_from(id).ok()?, |e| e.id)
                .ok()?;
            Some(&view.own_entities[index])
        })
        .filter(|e| {
            e.hp > 0
                && e.is_complete
                && e.garrisoned_in_id.is_none()
                && e.stance != CombatStance::NoAttack
                && distance(&point(e), home) <= RANKS.pow(2)
                && distance(&point(e), &group.center) <= PERIMETER.pow(2)
                && view.resolved_defs.get(&e.def_id).is_some_and(|def| {
                    def.tags.iter().any(|name| name == "military")
                        && !def.tags.iter().any(|name| name == "naval")
                        && def
                            .combat
                            .as_ref()
                            .is_some_and(|combat| !combat.weapons.is_empty())
                })
        })
        .nth(required - 1)
        .is_some()
}

pub(super) fn relief(
    battle: &Battle,
    group: &RegimentView,
    prior: Option<&Assignment>,
    personality: super::Personality,
) -> Option<Mission> {
    let old = prior?;
    let tick = battle.view.tick;
    let town = battle.town?;
    let home = point(town);
    match &old.mission {
        Mission::Retreat(post)
            if group.stance == CombatStance::NoAttack
                && *post == home
                && !super::retreat_arrived(battle, &group.center, post)
                && tick.saturating_sub(old.last_order) >= 30 * SIM_TPS
                && old.regroup.is_none_or(|r| tick >= r.until) => {}
        // Don't send the relieved formation through the same door again
        // on the very next decision beat if its original foe is still here.
        Mission::Relief(id, _) if *id == town.id && group.stance == CombatStance::Defensive => {}
        _ => return None,
    }
    if !formed(group)
        || distance(&group.center, &home) > PERIMETER.pow(2)
        || !reinforced(battle, group, &home)
    {
        return None;
    }
    let contact = battle
        .enemies
        .iter()
        .filter(|e| {
            distance(&home, &e.center) <= PERIMETER.pow(2)
                && distance(&group.center, &e.center) <= PERIMETER.pow(2)
        })
        .min_by_key(|e| (distance(&group.center, &e.center), e.id));
    Some(match contact {
        Some(enemy) => Mission::Relief(town.id, Some(enemy.center.clone())),
        // A contact just beyond the perimeter still threatens us. Remember
        // the relief instead of issuing Guard, then Retreat on the next beat.
        None if super::immediate_enemy(battle, group, personality)
            .is_some_and(|e| distance(&home, &e.center) <= 12_000_i64.pow(2)) =>
        {
            Mission::Relief(town.id, None)
        }
        None => Mission::Guard(town.id),
    })
}
