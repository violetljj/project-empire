#[cfg(test)]
mod land_tests;
mod territorial;

use std::collections::BTreeMap;

use empire_contracts::{
    generated::{
        EngagementVerdict, EntityActionState, EntityKind, RegionView, Vec2i,
        WildlifeBehaviorDefTemperament,
    },
    map::TerrainType,
};

use crate::{
    engine::{PlayerView, VisibleEntityView},
    regiments::{config::RegimentRules, forecast::forecast},
};

use super::{
    Route,
    army::{Group, Task},
    strategy::Intent,
    tagged,
};

pub(super) fn target(
    view: &PlayerView,
    groups: &[Group],
    intent: Intent,
    delayed: &BTreeMap<String, u32>,
    ongoing: Option<(&str, &Vec2i)>,
    visible_blockers: Option<&[u32]>,
    active_road: &[&str],
) -> Option<(Task, Vec2i)> {
    let nearest = |at: &Vec2i| {
        groups
            .iter()
            .map(|group| distance(&group.at, at))
            .min()
            .unwrap_or(0)
    };
    let disruption = intent.intercept && intent.route == Some(Route::Economy);
    if let Some(rival) = intent.rival
        && disruption
        && let Some(actor) = view
            .visible_enemies
            .iter()
            .filter(|actor| {
                opposition(view, actor.owner_id, rival)
                    && actor.hp > 0
                    && actor.action == EntityActionState::Trading
                    && actor.garrisoned_in_id.is_none()
                    && tagged(view, &actor.def_id, "trade")
                    && view
                        .resolved_defs
                        .get(&actor.def_id)
                        .is_some_and(|d| d.locomotion.is_some())
            })
            .min_by_key(|actor| {
                let pursued = view
                    .own_entities
                    .iter()
                    .any(|unit| unit.target_entity_id == Some(actor.id));
                (
                    nearest(&point(actor)).isqrt() - if pursued { 8_000 } else { 0 },
                    actor.id,
                )
            })
    {
        return Some((Task::Raid(actor.id), point(actor)));
    }
    let region = territorial::select(view, intent, delayed, ongoing.map(|(id, _)| id), nearest);
    if let Some(region) = region {
        return Some(district_order(
            view,
            region,
            ongoing,
            visible_blockers,
            intent.intercept,
            nearest,
        ));
    }
    if intent.intercept {
        // A market is a fallback when neither the convoy nor a relevant
        // district can be reached. A visible market alone need not be in use.
        if intent.route == Some(Route::Economy)
            && let Some(rival) = intent.rival
            && let Some(actor) = view
                .visible_enemies
                .iter()
                .filter(|e| {
                    e.hp > 0
                        && e.is_complete
                        && opposition(view, e.owner_id, rival)
                        && tagged(view, &e.def_id, "market")
                })
                .min_by_key(|e| (nearest(&point(e)), e.id))
        {
            return Some((Task::Raid(actor.id), point(actor)));
        }
        if disruption
            && let Some(post) = view
                .visible_objectives
                .iter()
                .filter(|e| {
                    e.hp > 0
                        && e.owner_id < 0
                        && tagged(view, &e.def_id, "neutral_market")
                        && !view.is_visible(e.x.div_euclid(1000), e.y.div_euclid(1000))
                        && !view
                            .known_region_id_at(e.x.div_euclid(1000), e.y.div_euclid(1000))
                            .is_some_and(|id| {
                                // Losing sight of our own working stop is not
                                // evidence of an enemy road. A real hostile
                                // cart (even at this same stop) wins above.
                                delayed.contains_key(id) || active_road.contains(&id)
                            })
                })
                .min_by_key(|e| (nearest(&point(e)), e.id))
        {
            // A previously scouted market may be outside current sight. Probe
            // the approach; neither its present controller nor a cart is known.
            let at = land_near(view, &point(post), true);
            return Some((Task::Advance(at.clone()), at));
        }
        // Let the scout probe the edge of explored land. Marching everyone
        // to map centre can revisit the same empty friendly district forever.
        return None;
    }
    if let Some(rival) = intent.rival
        && let Some(actor) = view
            .visible_enemies
            .iter()
            .filter(|actor| {
                actor.hp > 0
                    && actor.garrisoned_in_id.is_none()
                    && opposition(view, actor.owner_id, rival)
            })
            .min_by_key(|actor| {
                (
                    !tagged(view, &actor.def_id, "military"),
                    nearest(&point(actor)),
                    actor.id,
                )
            })
    {
        return Some((Task::Raid(actor.id), point(actor)));
    }
    None
}

pub(super) fn district_order(
    view: &PlayerView,
    region: &RegionView,
    ongoing: Option<(&str, &Vec2i)>,
    visible_blockers: Option<&[u32]>,
    intercept: bool,
    nearest: impl Fn(&Vec2i) -> i64,
) -> (Task, Vec2i) {
    let at = capture(region);
    if let Some(blockers) = visible_blockers
        && !blockers.is_empty()
        && let Some(blocker) = blockers
            .iter()
            .filter_map(|&id| view.observed_actor(id))
            .filter(|actor| {
                view.known_region_id_at(actor.x.div_euclid(1000), actor.y.div_euclid(1000))
                    == Some(region.id.as_str())
            })
            .min_by_key(|actor| (nearest(&point(actor)), actor.id))
    {
        // Only visible guards still protecting this district matter.
        return (Task::Raid(blocker.id), point(blocker));
    }
    if !intercept
        && visible_blockers.is_none()
        && let Some(camp) = view
            .neutral_entities
            .iter()
            .chain(&view.visible_enemies)
            .filter(|actor| {
                actor.owner_id < 0
                    && actor.hp > 0
                    && distance(&point(actor), &at) <= 6500_i64.pow(2)
                    && (tagged(view, &actor.def_id, "neutral_camp")
                        || tagged(view, &actor.def_id, "outpost")
                        || view
                            .resolved_defs
                            .get(&actor.def_id)
                            .and_then(|def| def.wildlife_behavior.as_ref())
                            .is_some_and(|wildlife| {
                                matches!(
                                    wildlife.temperament,
                                    WildlifeBehaviorDefTemperament::Aggressive
                                        | WildlifeBehaviorDefTemperament::Retaliatory
                                )
                            }))
            })
            .min_by_key(|actor| (distance(&point(actor), &at), actor.id))
    {
        return (Task::Raid(camp.id), point(camp));
    }
    let at = ongoing
        .filter(|(id, _)| *id == region.id.as_str())
        .map_or_else(|| land_near(view, &at, true), |(_, at)| at.clone());
    (
        Task::Take {
            region: region.id.clone(),
            at: at.clone(),
        },
        at,
    )
}

// Only contacts supplied to this seat count. Empty fog is unknown, not a
// license to look up the enemy's fortifications in World or on the map.
pub(super) fn pressure(view: &PlayerView, at: &Vec2i) -> i32 {
    view.visible_enemies
        .iter()
        .filter(|e| {
            e.hp > 0 && e.garrisoned_in_id.is_none() && distance(&point(e), at) <= 7_500_i64.pow(2)
        })
        .filter_map(|e| {
            let def = view.resolved_defs.get(&e.def_id)?;
            if !def.combat.as_ref().is_some_and(|c| !c.weapons.is_empty()) {
                return None;
            }
            Some(
                if def.kind == empire_contracts::generated::EntityKind::Building {
                    4
                } else {
                    1
                },
            )
        })
        .sum::<i32>()
        .min(12)
}

pub(super) fn trade_interest(view: &PlayerView, region: &RegionView) -> bool {
    // Prioritise a discovered partner. Do not mistake a generic trade
    // chokepoint for an actual station or infer an unseen cart's location.
    view.visible_objectives.iter().any(|actor| {
        actor.hp > 0
            && actor.owner_id < 0
            && (tagged(view, &actor.def_id, "neutral_market")
                || view
                    .resolved_defs
                    .get(&actor.def_id)
                    .is_some_and(|d| d.is_trade_waystation == Some(true)))
            && view.known_region_id_at(actor.x.div_euclid(1000), actor.y.div_euclid(1000))
                == Some(region.id.as_str())
    })
}

pub(super) fn favorable(
    view: &PlayerView,
    rules: &RegimentRules,
    group: &Group,
    at: &Vec2i,
) -> bool {
    let Some(group) = group.regiment else {
        return true;
    };
    view.regiments
        .iter()
        .filter(|enemy| enemy.id != group.id && distance(&enemy.center, at) <= 7000_i64.pow(2))
        .find(|enemy| {
            view.visible_enemies
                .iter()
                .any(|actor| actor.regiment_id == Some(enemy.id))
        })
        .is_none_or(|enemy| {
            forecast(rules, group, enemy).verdict != EngagementVerdict::Disadvantage
        })
}

// Three tiles of search plus one neighbour for the room check. Every
// single-cell deposit queried here is inside the six-tile centre cull.
// Larger plots keep both that cull and the full reservation, even on a street.
fn nearby_blockers(view: &PlayerView, x: i32, y: i32) -> impl Fn(i32, i32) -> bool + '_ {
    let cells = view.surveyed_cells();
    let mut blocked = [false; 9 * 9];
    let (x0, y0) = (x - 4, y - 4);
    let index = move |tx, ty| ((ty - y0) * 9 + (tx - x0)) as usize;
    let mut resolve = crate::desktop_ai::observed_def(view);
    for actor in view.survey_actors() {
        if actor.hp <= 0
            || (actor.x.div_euclid(1000) - x).abs() > 6
            || (actor.y.div_euclid(1000) - y).abs() > 6
        {
            continue;
        }
        let Some(def) = resolve(&actor.def_id) else {
            continue;
        };
        if !def.footprint.blocks_movement {
            continue;
        }
        let w = actor
            .footprint_tiles_x
            .or(def.footprint.tiles_x)
            .unwrap_or(1);
        let h = actor
            .footprint_tiles_y
            .or(def.footprint.tiles_y)
            .unwrap_or(1);
        let left = (actor.x - 500 * w).div_euclid(1000);
        let top = (actor.y - 500 * h).div_euclid(1000);
        for ty in top.max(y0)..(top + h).min(y0 + 9) {
            for tx in left.max(x0)..(left + w).min(x0 + 9) {
                blocked[index(tx, ty)] = true;
            }
        }
    }
    move |tx, ty| blocked[index(tx, ty)] || cells(tx, ty)
}

pub(super) fn land_near(view: &PlayerView, at: &Vec2i, guard: bool) -> Vec2i {
    let x = at.x.div_euclid(1000);
    let y = at.y.div_euclid(1000);
    let region = guard.then(|| view.known_region_id_at(x, y)).flatten();
    let blocked = nearby_blockers(view, x, y);
    let open = |tx, ty| {
        view.tile_terrain(tx, ty).is_some_and(|terrain| {
            !matches!(
                terrain,
                TerrainType::DeepWater | TerrainType::ShallowWater | TerrainType::Rock
            )
        }) && !blocked(tx, ty)
            && region.is_none_or(|id| view.known_region_id_at(tx, ty) == Some(id))
    };
    // Zero distance with four open neighbours already wins every tie.
    let roomy = |tx, ty| {
        [(1, 0), (-1, 0), (0, 1), (0, -1)]
            .into_iter()
            .all(|(u, v)| open(tx + u, ty + v))
    };
    if open(x, y) && (!guard || roomy(x, y)) {
        return at.clone();
    }
    (-3..=3)
        .flat_map(|dy| (-3..=3).map(move |dx| (dx, dy)))
        .filter(|&(dx, dy)| open(x + dx, y + dy))
        .min_by_key(|&(dx, dy)| {
            let surrounded = guard && !roomy(x + dx, y + dy);
            (surrounded, dx * dx + dy * dy)
        })
        .map_or_else(
            || at.clone(),
            |(dx, dy)| Vec2i {
                x: at.x + 1000 * dx,
                y: at.y + 1000 * dy,
            },
        )
}

pub(super) fn realm_holds(view: &PlayerView, region: &RegionView) -> bool {
    region
        .controller_player_id
        .is_some_and(|id| belongs_to(view, id, view.player_id))
}

pub(super) fn stronghold(view: &PlayerView, actor: &VisibleEntityView) -> bool {
    actor.hp > 0
        && actor.is_complete
        && view.resolved_defs.get(&actor.def_id).is_some_and(|def| {
            def.kind == EntityKind::Building
                && (def.combat.as_ref().is_some_and(|c| !c.weapons.is_empty())
                    || def.tags.iter().any(|t| t == "town_center"))
        })
}

pub(super) fn opposition(view: &PlayerView, seat: i32, rival: i32) -> bool {
    belongs_to(view, seat, rival)
        && !view.mutually_allied(seat)
        && !view
            .other_players
            .iter()
            .any(|s| (s.player_id == seat || s.player_id == rival) && (s.has_truce || s.defeated))
}

fn belongs_to(view: &PlayerView, seat: i32, realm: i32) -> bool {
    let mut current = seat;
    for _ in 0..=view.other_players.len() {
        if current == realm {
            return true;
        }
        let Some(lord) = view
            .other_players
            .iter()
            .find(|s| s.player_id == current && !s.defeated)
            .and_then(|s| s.overlord_id)
        else {
            return false;
        };
        current = lord;
    }
    false
}

pub(super) fn capture(region: &RegionView) -> Vec2i {
    Vec2i {
        x: region.capture_tile.x * 1000 + 500,
        y: region.capture_tile.y * 1000 + 500,
    }
}

pub(super) fn point(actor: &VisibleEntityView) -> Vec2i {
    Vec2i {
        x: actor.x,
        y: actor.y,
    }
}

pub(super) fn distance(a: &Vec2i, b: &Vec2i) -> i64 {
    (i64::from(a.x) - i64::from(b.x)).pow(2) + (i64::from(a.y) - i64::from(b.y)).pow(2)
}
