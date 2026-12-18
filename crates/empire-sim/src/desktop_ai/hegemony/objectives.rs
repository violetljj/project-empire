use std::collections::BTreeMap;

use empire_contracts::{
    generated::{EngagementVerdict, RegionView, Vec2i, WildlifeBehaviorDefTemperament},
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
) -> Option<(Task, Vec2i)> {
    let nearest = |at: &Vec2i| {
        groups
            .iter()
            .map(|group| distance(&group.at, at))
            .min()
            .unwrap_or(0)
    };
    if let Some(rival) = intent.rival
        && intent.intercept
        && intent.route == Some(Route::Economy)
        && let Some(actor) = view
            .visible_enemies
            .iter()
            .filter(|actor| {
                belongs_to(view, actor.owner_id, rival)
                    && actor.hp > 0
                    && actor.garrisoned_in_id.is_none()
                    && tagged(view, &actor.def_id, "trade")
                    && view
                        .resolved_defs
                        .get(&actor.def_id)
                        .is_some_and(|d| d.locomotion.is_some())
            })
            .min_by_key(|actor| (nearest(&point(actor)), actor.id))
    {
        return Some((Task::Raid(actor.id), point(actor)));
    }
    let contested = |region: &&RegionView| {
        region
            .controller_player_id
            .or(region.owner_player_id)
            .is_some_and(|id| {
                intent
                    .rival
                    .is_some_and(|rival| belongs_to(view, id, rival))
            })
    };
    let regions = view.regions.as_deref().unwrap_or_default();
    let region = regions
        .iter()
        .filter(|region| !realm_holds(view, region))
        .filter(|region| !delayed.contains_key(&region.id))
        .filter(|region| {
            contested(region)
                || !intent.intercept
                    && region.controller_player_id.is_none()
                    && region.owner_player_id.is_none()
        })
        .min_by_key(|region| {
            (
                if intent.is_stockpiling() || intent.settle_frontier && !intent.intercept {
                    contested(region)
                } else {
                    !contested(region)
                },
                !region.capture.as_ref().is_some_and(|c| {
                    c.player_id == Some(view.player_id) && c.progress_permille > 0
                }),
                !trade_interest(view, region, intent),
                region.capture.as_ref().is_some_and(|c| c.contested),
                // Cost in millitiles. Prefer a lightly held outlying flag
                // over a shorter route into a visible fortified town.
                nearest(&capture(region)).isqrt()
                    + i64::from(pressure(view, &capture(region))) * 4_000
                    - if ongoing.is_some_and(|(id, _)| id == region.id) {
                        6_000
                    } else {
                        0
                    },
                region.id.as_str(),
            )
        });
    if let Some(region) = region {
        let at = capture(region);
        if let Some(blockers) = visible_blockers
            && !blockers.is_empty()
            && let Some(blocker) = view
                .visible_entities()
                .filter(|actor| {
                    blockers.contains(&actor.id)
                        && view
                            .known_region_id_at(actor.x.div_euclid(1000), actor.y.div_euclid(1000))
                            == Some(region.id.as_str())
                })
                .min_by_key(|actor| (nearest(&point(actor)), actor.id))
        {
            // A living blocker prevents capture anywhere in its district, even far from the marker.
            return Some((Task::Raid(blocker.id), point(blocker)));
        }
        if !intent.intercept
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
            return Some((Task::Raid(camp.id), point(camp)));
        }
        let at = ongoing
            .filter(|(id, _)| *id == region.id.as_str())
            .map_or_else(
                || land_near(view, &at, intent.stalled),
                |(_, at)| at.clone(),
            );
        return Some((
            Task::Take {
                region: region.id.clone(),
                at: at.clone(),
            },
            at,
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
                        && belongs_to(view, e.owner_id, rival)
                        && tagged(view, &e.def_id, "market")
                })
                .min_by_key(|e| (nearest(&point(e)), e.id))
        {
            return Some((Task::Raid(actor.id), point(actor)));
        }
        let (x, y) = (view.map_width / 2, view.map_height / 2);
        let centre = Vec2i {
            x: x * 1000 + 500,
            y: y * 1000 + 500,
        };
        let friendly = view.is_visible(x, y)
            && view.known_region_id_at(x, y).is_some_and(|id| {
                regions.iter().any(|region| {
                    region.id == id
                        && region.controller_player_id.is_some_and(|owner| {
                            owner == view.player_id || view.mutually_allied(owner)
                        })
                })
            });
        if !friendly && nearest(&centre) > 2_500_i64.pow(2) {
            // Advance through the central approach while locating the rival's holdings.
            let at = land_near(view, &centre, false);
            return Some((Task::Advance(at.clone()), at));
        }
        return None;
    }
    if let Some(rival) = intent.rival
        && let Some(actor) = view
            .visible_enemies
            .iter()
            .filter(|actor| {
                actor.hp > 0
                    && actor.garrisoned_in_id.is_none()
                    && belongs_to(view, actor.owner_id, rival)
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

fn trade_interest(view: &PlayerView, region: &RegionView, intent: Intent) -> bool {
    if intent.intercept && intent.route != Some(Route::Economy) {
        return false;
    }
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

pub(super) fn land_near(view: &PlayerView, at: &Vec2i, guard: bool) -> Vec2i {
    let x = at.x.div_euclid(1000);
    let y = at.y.div_euclid(1000);
    let region = guard.then(|| view.known_region_id_at(x, y)).flatten();
    let obstacles: Vec<_> = view
        .visible_entities()
        .filter_map(|actor| {
            if actor.hp <= 0
                || (actor.x.div_euclid(1000) - x).abs() > 6
                || (actor.y.div_euclid(1000) - y).abs() > 6
            {
                return None;
            }
            let def = view.resolved_defs.get(&actor.def_id)?;
            if !def.footprint.blocks_movement {
                return None;
            }
            let w = actor
                .footprint_tiles_x
                .or(def.footprint.tiles_x)
                .unwrap_or(1);
            let h = actor
                .footprint_tiles_y
                .or(def.footprint.tiles_y)
                .unwrap_or(1);
            Some((
                (actor.x - 500 * w).div_euclid(1000),
                (actor.y - 500 * h).div_euclid(1000),
                w,
                h,
            ))
        })
        .collect();
    let open = |tx, ty| {
        region.is_none_or(|id| view.known_region_id_at(tx, ty) == Some(id))
            && !obstacles
                .iter()
                .any(|&(a, b, w, h)| a <= tx && tx < a + w && b <= ty && ty < b + h)
            && view.tile_terrain(tx, ty).is_some_and(|terrain| {
                !matches!(
                    terrain,
                    TerrainType::DeepWater | TerrainType::ShallowWater | TerrainType::Rock
                )
            })
    };
    (-3..=3)
        .flat_map(|dy| (-3..=3).map(move |dx| (dx, dy)))
        .filter(|&(dx, dy)| open(x + dx, y + dy))
        .min_by_key(|&(dx, dy)| {
            let surrounded = guard
                && ![(1, 0), (-1, 0), (0, 1), (0, -1)]
                    .into_iter()
                    .all(|(u, v)| open(x + dx + u, y + dy + v));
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

fn belongs_to(view: &PlayerView, seat: i32, realm: i32) -> bool {
    seat == realm
        || view
            .other_players
            .iter()
            .any(|seat_info| seat_info.player_id == seat && seat_info.overlord_id == Some(realm))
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
