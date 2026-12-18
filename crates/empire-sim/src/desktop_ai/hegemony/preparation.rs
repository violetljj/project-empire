use std::{collections::BTreeSet, ops::RangeInclusive};

use empire_contracts::{
    generated::{
        EntityActionState, EntityDef, EntityDefFootprintShape, EntityKind, SimCommand,
        SimCommandDraftRole, Vec2i,
    },
    map::TerrainType,
};

use crate::{
    desktop_ai::economy::CityView, economy::contains, engine::PlayerView, regiments::regiment_cost,
};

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
    reserve: u8,
    orders: &[SimCommand],
    home_guard: Option<&BTreeSet<u32>>,
) -> Option<SimCommand> {
    let city = view.desktop_city.as_ref()?;
    if city.city.resident_counts.sheltered != 0
        || committing_resources(orders)
        || view
            .own_entities
            .iter()
            .filter(|actor| {
                soldier(view, actor) && home_guard.is_none_or(|guard| !guard.contains(&actor.id))
            })
            .take(usize::from(reserve))
            .count()
            >= usize::from(reserve)
    {
        return None;
    }
    let uses_companies = city
        .rules
        .as_ref()
        .is_some_and(|rules| rules.mercenary.is_some());
    let producers = |def: &EntityDef| {
        def.kind == EntityKind::Building
            && def.production.as_ref().is_some_and(|producer| {
                producer
                    .trainable_ids
                    .iter()
                    .any(|id| !city.blocked.contains(id) && tagged(view, id, "military"))
            })
    };
    // A stranded force can recruit from its existing armory. An unfinished
    // barracks is a future producer, not a reason to ignore the working one.
    let armory = home_guard
        .and_then(|_| city.rules.as_ref()?.chain.as_ref())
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
    if !barracks.is_empty() {
        return barracks
            .into_iter()
            .filter(|actor| actor.is_complete && actor.production_queue.is_empty())
            .find_map(|actor| {
                let options = &view
                    .resolved_defs
                    .get(&actor.def_id)?
                    .production
                    .as_ref()?
                    .trainable_ids;
                let recruit = options
                    .iter()
                    .filter_map(|id| {
                        let unit = view.resolved_defs.get(id)?;
                        let cost = regiment_cost(unit).or_else(|| unit.cost.clone())?;
                        let population = unit.population_cost
                            * unit.regiment.as_ref().map_or(1, |regiment| regiment.size);
                        (unit.kind == EntityKind::Unit
                            && !city.blocked.contains(id)
                            && tagged(view, id, "military")
                            && unit.age as u8 <= view.age as u8
                            && unit.livestock_cost.is_none()
                            && !city.livestock_costs.contains_key(id)
                            && contains(&view.resources, &cost)
                            && view.population + population <= view.population_cap)
                            .then_some((cost.food + cost.wood + cost.stone + cost.gold, id))
                    })
                    .min()?;
                Some(SimCommand::Train {
                    player_id: view.player_id,
                    queued: None,
                    building_id: actor.id,
                    unit_def_id: recruit.1.clone(),
                    count: 1,
                })
            });
    }
    let town = view.own_entities.iter().find(|actor| {
        actor.hp > 0 && actor.is_complete && tagged(view, &actor.def_id, "town_center")
    })?;
    let def = view
        .resolved_defs
        .values()
        .filter(|def| {
            producers(def)
                && (uses_companies || tagged(view, &def.id, "barracks"))
                && city.available.contains(&def.id)
                && def.age as u8 <= view.age as u8
                && def
                    .cost
                    .as_ref()
                    .is_some_and(|cost| contains(&view.resources, cost))
        })
        .min_by_key(|def| {
            let cost = def.cost.as_ref().expect("affordable military producer");
            (cost.food + cost.wood + cost.stone + cost.gold, &def.id)
        })?;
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
    build(view, def, &tile, 3..=8)
}

pub(super) fn emergency_militia(view: &PlayerView, orders: &[SimCommand]) -> Option<SimCommand> {
    let city = view.desktop_city.as_ref()?;
    if city.city.resident_counts.drafted != 0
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
                && actor.garrisoned_in_id.is_none()
                && tagged(view, &actor.def_id, "villager")
        })
        .collect();
    let all_workers = workers.as_slice();
    let (_, center, radius) = workers
        .iter()
        .take(12)
        .flat_map(|worker| {
            let at = point(worker);
            [1_200, 800, 400].into_iter().filter_map(move |radius| {
                let count = all_workers
                    .iter()
                    .filter(|actor| distance(&point(actor), &at) <= i64::from(radius).pow(2))
                    .take(5)
                    .count();
                (count <= 4).then(|| {
                    let rank = (
                        count.abs_diff(3),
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

pub(super) fn muster_siege(view: &PlayerView, orders: &[SimCommand]) -> Option<SimCommand> {
    let city = view.desktop_city.as_ref()?;
    if committing_resources(orders)
        || view.own_entities.iter().any(|actor| {
            actor.hp > 0
                && (soldier(view, actor) && tagged(view, &actor.def_id, "siege")
                    || actor
                        .production_queue
                        .iter()
                        .any(|item| tagged(view, &item.id, "siege")))
        })
    {
        return None;
    }
    let options = |producer: &EntityDef| {
        producer
            .production
            .iter()
            .flat_map(|production| &production.trainable_ids)
            .filter_map(|id| view.resolved_defs.get(id))
            .filter(|unit| {
                tagged(view, &unit.id, "siege")
                    && unit.age as u8 <= view.age as u8
                    && !city.blocked.contains(&unit.id)
            })
            .collect::<Vec<_>>()
    };
    let mut building_started = false;
    for actor in view.own_entities.iter().filter(|actor| actor.hp > 0) {
        let Some(def) = view.resolved_defs.get(&actor.def_id) else {
            continue;
        };
        let options = options(def);
        if options.is_empty() {
            continue;
        }
        building_started = true;
        if actor.is_complete
            && actor.production_queue.is_empty()
            && let Some(unit) = options.into_iter().find(|unit| {
                regiment_cost(unit)
                    .or_else(|| unit.cost.clone())
                    .is_some_and(|cost| contains(&view.resources, &cost))
                    && view.population
                        + unit.population_cost
                            * unit.regiment.as_ref().map_or(1, |regiment| regiment.size)
                        <= view.population_cap
            })
        {
            return Some(SimCommand::Train {
                player_id: view.player_id,
                queued: None,
                building_id: actor.id,
                unit_def_id: unit.id.clone(),
                count: 1,
            });
        }
    }
    if building_started {
        return None;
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
            && !options(def).is_empty()
    })?;
    let at = Vec2i {
        x: town.x.div_euclid(1000),
        y: town.y.div_euclid(1000),
    };
    build(view, producer, &at, 5..=8)
}

fn committing_resources(orders: &[SimCommand]) -> bool {
    orders.iter().any(|order| {
        matches!(
            order,
            SimCommand::AdvanceAge { .. }
                | SimCommand::Build { .. }
                | SimCommand::Train { .. }
                | SimCommand::HireMercenaries { .. }
        )
    })
}

pub(super) fn build(
    view: &PlayerView,
    def: &EntityDef,
    at: &Vec2i,
    radius: RangeInclusive<i32>,
) -> Option<SimCommand> {
    build_matching(view, def, at, radius, |_, _| Some(0))
}

pub(super) fn build_matching(
    view: &PlayerView,
    def: &EntityDef,
    at: &Vec2i,
    radius: RangeInclusive<i32>,
    candidate: impl Fn(i32, i32) -> Option<u32>,
) -> Option<SimCommand> {
    let w = def.footprint.tiles_x.unwrap_or(1);
    let h = def.footprint.tiles_y.unwrap_or(1);
    let max = *radius.end();
    let traffic =
        crate::desktop_ai::site_traffic::Traffic::observe(view, view.desktop_city.as_ref());
    let obstacles: Vec<_> = view
        .visible_entities()
        .filter_map(|actor| {
            if actor.hp <= 0
                || (actor.x.div_euclid(1000) - at.x).abs() > max + 4
                || (actor.y.div_euclid(1000) - at.y).abs() > max + 4
            {
                return None;
            }
            let def = view.resolved_defs.get(&actor.def_id)?;
            if def.kind == EntityKind::Unit {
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
            let (x, y) = if def.footprint.shape == EntityDefFootprintShape::Grid {
                (
                    (actor.x - 500 * w).div_euclid(1000),
                    (actor.y - 500 * h).div_euclid(1000),
                )
            } else {
                (actor.x.div_euclid(1000), actor.y.div_euclid(1000))
            };
            Some((x, y, w, h))
        })
        .collect();
    let inside_influence = |x: i32, y: i32| {
        let Some(rules) = view
            .desktop_city
            .as_ref()
            .and_then(|city| city.rules.as_ref())
            .and_then(|rules| rules.influence.as_ref())
            .filter(|rules| !rules.exempt_building_def_ids.contains(&def.id))
        else {
            return true;
        };
        view.own_entities
            .iter()
            .filter(|anchor| anchor.hp > 0 && anchor.is_complete)
            .any(|anchor| {
                rules
                    .anchors
                    .iter()
                    .find(|entry| entry.building_def_id == anchor.def_id)
                    .is_some_and(|entry| {
                        i64::from(x * 1000 + 500 - anchor.x).pow(2)
                            + i64::from(y * 1000 + 500 - anchor.y).pow(2)
                            <= (i64::from(entry.radius_tiles) * 1000).pow(2)
                    })
            })
            || crate::mechanics::influence::terrain_covers(rules, x, y, |tx, ty| {
                view.tile_terrain(tx, ty)
            })
    };
    let ward = view
        .desktop_city
        .as_ref()
        .and_then(|city| city.rules.as_ref())
        .and_then(|rules| rules.ward.as_ref());
    let fits = |x: i32, y: i32| {
        if ward.is_some_and(|rule| crate::mechanics::ward::snap_tile(rule, def, x, y) != (x, y)) {
            return false;
        }
        if traffic
            .occupied
            .iter()
            .any(|&(a, b)| (x..x + w).contains(&a) && (y..y + h).contains(&b))
            || obstacles
                .iter()
                .any(|&(a, b, aw, bh)| x < a + aw && a < x + w && y < b + bh && b < y + h)
        {
            return false;
        }
        let (mut low, mut high) = (i32::MAX, i32::MIN);
        (y..y + h).all(|ty| {
            (x..x + w).all(|tx| {
                let Some(height) = view.tile_elevation(tx, ty) else {
                    return false;
                };
                low = low.min(height);
                high = high.max(height);
                high - low <= 1
                    && view.is_explored(tx, ty)
                    && !view.is_bridge_tile(tx, ty)
                    && inside_influence(tx, ty)
                    && view.tile_terrain(tx, ty).is_some_and(|t| {
                        !matches!(
                            t,
                            TerrainType::Rock | TerrainType::DeepWater | TerrainType::ShallowWater
                        )
                    })
            })
        })
    };
    let offsets = radius.flat_map(|ring| {
        (-ring..=ring).flat_map(move |dy| {
            (-ring..=ring)
                .filter_map(move |dx| (dx.abs().max(dy.abs()) == ring).then_some((dx, dy)))
        })
    });
    let mut best = None;
    for (dx, dy) in offsets {
        let (x, y) = (at.x + dx, at.y + dy);
        if let Some(cost) =
            candidate(x + w / 2, y + h / 2).map(|cost| (traffic.penalty(x, y, w, h), cost))
            && best.is_none_or(|(old, _, _)| cost < old)
            && fits(x, y)
        {
            best = Some((cost, x, y));
            if cost == (0, 0) {
                break;
            }
        }
    }
    let (_, tile_x, tile_y) = best?;
    Some(SimCommand::Build {
        player_id: view.player_id,
        queued: None,
        builder_ids: Vec::new(),
        building_def_id: def.id.clone(),
        tile_x,
        tile_y,
        footprint_tiles_x: None,
        footprint_tiles_y: None,
    })
}
