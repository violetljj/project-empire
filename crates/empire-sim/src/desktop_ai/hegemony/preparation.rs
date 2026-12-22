mod budget;
mod sites;
pub(super) use sites::build_matching;
#[cfg(test)]
mod tests;

use std::{collections::BTreeSet, ops::RangeInclusive};

use empire_contracts::generated::{
    EntityActionState, EntityDef, EntityKind, SimCommand, SimCommandDraftRole, Vec2i,
};

use crate::{
    desktop_ai::{economy::CityView, military::recruitment::Gaps},
    economy::contains,
    engine::PlayerView,
};

use self::budget::{committing_resources, enlistment_price};
use super::{
    objectives::{distance, point},
    soldier, tagged,
};

pub(super) fn within_herd_budget(view: &PlayerView, city: &CityView, order: &SimCommand) -> bool {
    let SimCommand::Train {
        unit_def_id, count, ..
    } = order
    else {
        return true;
    };
    let Some(cost) = city.livestock_costs.get(unit_def_id) else {
        return true;
    };
    let size = view
        .resolved_defs
        .get(unit_def_id)
        .and_then(|def| def.regiment.as_ref())
        .map_or(1, |regiment| regiment.size);
    let required = cost.count.saturating_mul(size).saturating_mul(*count) as usize;
    required
        <= city
            .reservable_livestock
            .get(&cost.livestock_def_id)
            .copied()
            .unwrap_or_default()
}

pub(super) fn mobilize(
    view: &PlayerView,
    gaps: impl FnOnce() -> Gaps,
    reserve: u8,
    orders: &[SimCommand],
    home_guard: Option<&BTreeSet<u32>>,
    intercept: bool,
) -> Option<SimCommand> {
    let city = view.desktop_city.as_ref()?;
    if committing_resources(orders) {
        return None;
    }
    let field_strength = view
        .own_entities
        .iter()
        .filter(|actor| {
            soldier(view, actor) && home_guard.is_none_or(|guard| !guard.contains(&actor.id))
        })
        .take(usize::from(reserve))
        .count();
    if field_strength >= usize::from(reserve) {
        return None;
    }
    let uses_companies = city
        .rules
        .as_ref()
        .is_some_and(|rules| rules.mercenary.is_some());
    // Relief of an inland post needs a field company. A cheap shipyard
    // (or a galley already at sea) is not a substitute for a land muster.
    let field_unit = |id: &str| {
        !city.blocked.contains(id) && tagged(view, id, "military") && !tagged(view, id, "naval")
    };
    let producers = |def: &EntityDef| {
        def.kind == EntityKind::Building
            && !def.tags.iter().any(|tag| tag == "naval")
            && def
                .production
                .as_ref()
                .is_some_and(|producer| producer.trainable_ids.iter().any(|id| field_unit(id)))
    };
    // A stranded force can recruit from its existing armory. An unfinished
    // barracks is a future producer, not a reason to ignore the working one.
    // A flag race is a bad time to leave the last militia waiting
    // outside an idle arsenal for enough timber to build another hall.
    let short_handed =
        intercept && view.age == empire_contracts::generated::AgeId::Imperial && field_strength < 4;
    let armory = city
        .rules
        .as_ref()
        .filter(|_| home_guard.is_some() || short_handed)
        .and_then(|r| r.chain.as_ref())
        .map(|chain| chain.armory_def_id.as_str());
    let barracks = view
        .own_entities
        .iter()
        .filter(|actor| {
            actor.hp > 0
                && view.resolved_defs.get(&actor.def_id).is_some_and(|def| {
                    producers(def)
                        && (uses_companies
                            || tagged(view, &actor.def_id, "barracks")
                            || actor.is_complete
                                && armory == Some(actor.def_id.as_str())
                                && crate::desktop_ai::economy::arsenal::can_muster_at(view, actor))
                })
        })
        .collect::<Vec<_>>();
    // The bell keeps builders under cover. It should not also silence an
    // existing training yard while the last defenders are outnumbered.
    if city.city.resident_counts.sheltered != 0 && (!short_handed || barracks.is_empty()) {
        return None;
    }
    if !barracks.is_empty() {
        // Construction, completed reserves and deferred orders need no
        // assessment of the opponent's entire military composition.
        let gaps = gaps();
        return barracks
            .into_iter()
            .filter(|actor| actor.is_complete && actor.production_queue.is_empty())
            .filter_map(|actor| {
                let options = &view
                    .resolved_defs
                    .get(&actor.def_id)?
                    .production
                    .as_ref()?
                    .trainable_ids;
                let recruit = options
                    .iter()
                    .filter(|id| field_unit(id))
                    .filter_map(|id| {
                        let unit = view.resolved_defs.get(id)?;
                        let price = enlistment_price(view, city, unit)?;
                        // A company price buys a formation. Under pressure
                        // compare uncovered roles, then cost per soldier.
                        let urgency = gaps.priority(unit.archetype);
                        let members = unit.regiment.as_ref().map_or(1, |r| r.size);
                        let quote = if urgency > 0 { price / members } else { price };
                        Some((-urgency, quote, id))
                    })
                    .min()?;
                Some((recruit.0, recruit.1, actor.id, recruit.2))
            })
            .min()
            .map(|(_, _, building_id, id)| SimCommand::Train {
                player_id: view.player_id,
                queued: None,
                building_id,
                unit_def_id: id.clone(),
                count: 1,
            });
    }
    let town = view.own_entities.iter().find(|actor| {
        actor.hp > 0 && actor.is_complete && tagged(view, &actor.def_id, "town_center")
    })?;
    let plans = view
        .resolved_defs
        .values()
        .filter(|def| {
            producers(def)
                && (uses_companies || tagged(view, &def.id, "barracks"))
                && city.available.contains(&def.id)
                && def.age as u8 <= view.age as u8
        })
        .filter_map(|def| Some((def, def.cost.as_ref()?)));
    let Some((def, _)) = plans
        .clone()
        .filter(|(_, cost)| contains(&view.resources, cost))
        .min_by_key(|(def, cost)| (cost.food + cost.wood + cost.stone + cost.gold, &def.id))
    else {
        if !short_handed || view.population >= view.population_cap {
            return None;
        }
        let (_, bill) = plans.min_by_key(|(def, cost)| (cost.wood, &def.id))?;
        return city.timber_for_muster(view, bill);
    };
    let tile = Vec2i {
        x: town.x.div_euclid(1000),
        y: town.y.div_euclid(1000),
    };
    // Once a mature town still knows only its homeland, a new field barracks
    // must open onto a street. Preserve ordinary settlement plans while growing.
    if view.age == empire_contracts::generated::AgeId::Imperial
        && view.regions.as_ref().is_some_and(|known| known.len() == 1)
        && city
            .rules
            .as_ref()
            .is_some_and(|r| r.district.is_some() || r.rail.is_some())
    {
        return build_matching(view, def, &tile, 3..=8, |cx, cy| {
            crate::desktop_ai::economy::arsenal::can_muster_from_plan(view, def, cx, cy)
                .then_some(0)
        });
    }
    if short_handed {
        // On an exposed foundation a second levy will never finish.
        // Let the town stand between its last training hall and the raid.
        // No contact? Prefer the rear facing away from the middle, without
        // using the other player's start or assuming the road is clear.
        let home = point(town);
        let mut known = crate::desktop_ai::observed_def(view);
        let front = view
            .visible_enemies
            .iter()
            .filter(|e| {
                e.hp > 0
                    && e.garrisoned_in_id.is_none()
                    && known(&e.def_id).is_some_and(super::field_soldier)
            })
            .map(point)
            .min_by_key(|p| distance(&home, p))
            .filter(|p| distance(&home, p) <= 24_000_i64.pow(2))
            .unwrap_or(Vec2i {
                x: view.map_width * 500,
                y: view.map_height * 500,
            });
        let risk = |cx: i32, cy: i32| {
            let dx = cx - tile.x;
            let dy = cy - tile.y;
            let ahead = i64::from(dx) * i64::from(front.x - home.x)
                + i64::from(dy) * i64::from(front.y - home.y);
            let offset = dx.abs().max(dy.abs()).abs_diff(5);
            Some(8 * u32::from(ahead >= 0) + offset)
        };
        return build_matching(view, def, &tile, 3..=8, risk);
    }
    build(view, def, &tile, 3..=8)
}

pub(super) fn emergency_militia(view: &PlayerView, orders: &[SimCommand]) -> Option<SimCommand> {
    let city = view.desktop_city.as_ref()?;
    if !city.can_call_militia
        || city.city.resident_counts.drafted != 0
        || committing_resources(orders)
        || view.own_entities.iter().any(|actor| soldier(view, actor))
    {
        return None;
    }
    let workers: Vec<_> = view
        .own_entities
        .iter()
        .filter(|actor| {
            actor.hp > 0
                && actor.is_complete
                && actor.garrisoned_in_id.is_none()
                && !city.seeking_shelter.contains(&actor.id)
                && tagged(view, &actor.def_id, "villager")
        })
        .collect();
    if workers.is_empty() {
        return None;
    }
    let ground = super::egress::Rally::new(view);
    let all_workers = workers.as_slice();
    let (_, center, radius) = workers
        .iter()
        .take(12)
        .flat_map(|worker| {
            let at = point(worker);
            let (pinched, crowd) = ground.rank(&at);
            [1_200, 800, 400].into_iter().filter_map(move |radius| {
                let count = all_workers
                    .iter()
                    .filter(|actor| distance(&point(actor), &at) <= i64::from(radius).pow(2))
                    .take(5)
                    .count();
                (count <= 4).then(|| {
                    let rank = (
                        count < 2,
                        pinched,
                        count.abs_diff(3),
                        crowd,
                        worker.action != EntityActionState::Idle,
                        worker.id,
                    );
                    (rank, at.clone(), radius)
                })
            })
        })
        .min_by_key(|(rank, _, _)| *rank)?;
    Some(SimCommand::Draft {
        player_id: view.player_id,
        queued: None,
        center,
        radius,
        role: SimCommandDraftRole::Militia,
    })
}

// A workshop is not a shopping list: a short fuse can be the first
// affordable item but is rarely the right tool for a fortified gate.
// Prefer repeatable building damage from outside the melee. A demolition
// charge or an anti-personnel engine remains a valid last resort.
fn wall_effect(unit: &EntityDef) -> (bool, i64) {
    let sustained = !unit.tags.iter().any(|t| t == "demolisher");
    let effect = unit
        .combat
        .iter()
        .flat_map(|c| &c.weapons)
        .map(|w| {
            let hit = w
                .damage_by_class
                .get("building")
                .copied()
                .unwrap_or_default();
            i64::from(hit) * (2000 + i64::from(w.max_range_milli))
                / i64::from(w.reload_ticks.max(1))
        })
        .max()
        .unwrap_or_default();
    (sustained && effect > 0, effect)
}

pub(super) fn muster_siege(
    view: &PlayerView,
    orders: &[SimCommand],
    siege_rival: Option<i32>,
) -> Option<SimCommand> {
    let city = view.desktop_city.as_ref()?;
    if committing_resources(orders) {
        return None;
    }
    // Fund a second engine only for an actual fortification and a field
    // force ready to escort it. Never double-book a queued machine.
    let mut deployed = 0;
    let mut escort = 0;
    let mut resolve = crate::desktop_ai::observed_def(view);
    for actor in view.own_entities.iter().filter(|a| a.hp > 0) {
        if actor
            .production_queue
            .iter()
            .any(|item| tagged(view, &item.id, "siege"))
        {
            return None;
        }
        if actor.is_complete
            && actor.garrisoned_in_id.is_none()
            && let Some(def) = resolve(&actor.def_id)
            && super::field_soldier(def)
        {
            if def.tags.iter().any(|t| t == "siege") {
                deployed += 1;
            } else {
                escort += 1;
            }
        }
    }
    if deployed >= 2
        || deployed == 1
            && (escort < 8
                || !siege_rival.is_some_and(|rival| {
                    view.visible_enemies
                        .iter()
                        .any(|e| e.owner_id == rival && super::objectives::stronghold(view, e))
                }))
    {
        return None;
    }
    let eligible = |id: &String| {
        let unit = view.resolved_defs.get(id)?;
        (unit.age as u8 <= view.age as u8
            && unit.tags.iter().any(|tag| tag == "siege")
            && !city.blocked.contains(id))
        .then_some(unit)
    };
    let mut building_started = false;
    let mut purchase = None;
    for actor in view.own_entities.iter().filter(|actor| actor.hp > 0) {
        let Some(line) = resolve(&actor.def_id).and_then(|d| d.production.as_ref()) else {
            continue;
        };
        for unit in line.trainable_ids.iter().filter_map(eligible) {
            building_started = true;
            if !actor.is_complete || !actor.production_queue.is_empty() {
                break;
            }
            let Some(price) = enlistment_price(view, city, unit) else {
                continue;
            };
            let key = (wall_effect(unit), std::cmp::Reverse(price));
            if purchase.is_none_or(|(best, _, _)| key > best) {
                purchase = Some((key, actor.id, unit.id.as_str()));
            }
        }
    }
    if building_started || deployed > 0 {
        return purchase.map(|(_, building_id, unit)| SimCommand::Train {
            player_id: view.player_id,
            queued: None,
            building_id,
            unit_def_id: unit.to_owned(),
            count: 1,
        });
    }
    let town = view.own_entities.iter().find(|actor| {
        actor.hp > 0 && actor.is_complete && tagged(view, &actor.def_id, "town_center")
    })?;
    let producer = view.resolved_defs.values().find(|def| {
        def.kind == EntityKind::Building
            && def.age as u8 <= view.age as u8
            && city.available.contains(&def.id)
            && def
                .cost
                .as_ref()
                .is_some_and(|cost| contains(&view.resources, cost))
            && def
                .production
                .as_ref()
                .is_some_and(|line| line.trainable_ids.iter().any(|id| eligible(id).is_some()))
    })?;
    let at = Vec2i {
        x: town.x.div_euclid(1000),
        y: town.y.div_euclid(1000),
    };
    build(view, producer, &at, 5..=11)
}

pub(super) fn build(
    view: &PlayerView,
    def: &EntityDef,
    at: &Vec2i,
    radius: RangeInclusive<i32>,
) -> Option<SimCommand> {
    build_matching(view, def, at, radius, |_, _| Some(0))
}
