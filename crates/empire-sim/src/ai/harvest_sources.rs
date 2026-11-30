use super::battlefield::{distance_sq, square};
use super::harvest_scores::{HarvestSource, resource_index};
use super::scout_memory::position;
use super::{
    HarvestRoutes, HarvestSafety, SpatialBuckets, TacticalFrame, WildlifeRoutes,
    can_harvest_on_land, has_tag, primary_weapon,
};
use crate::engine::VisibleEntityView as Unit;
use empire_contracts::generated::{
    EntityActionState, EntityDef, EntityDefFootprintShape, EntityKind, ResourceType,
};
use std::collections::BTreeMap;

struct Drop<'a> {
    point: &'a Unit,
    definition: &'a EntityDef,
    guard_range: i32,
}

struct HarvestInfluence<'a> {
    point: &'a Unit,
    radius: i128,
    farm: i32,
    mining: i32,
}

#[derive(Default)]
struct Inspection<'a> {
    sources: Vec<HarvestSource<'a>>,
    distant_owned: Vec<&'a Unit>,
    local_wood: i64,
}

pub fn inspect_sources<'a>(
    frame: &'a TacticalFrame<'_>,
    safety: &HarvestSafety,
    routes: &mut HarvestRoutes,
) -> Vec<HarvestSource<'a>> {
    let resources: Vec<_> = frame.resources.reports().collect();
    routes.observe(frame, &resources);
    let mut depots: [Vec<Drop<'a>>; 4] = Default::default();
    for &point in frame.own.items() {
        let Some(definition) = frame.definition(point).filter(|_| point.is_complete) else {
            continue;
        };
        let guard_range = primary_weapon(definition).map_or(0, |w| w.max_range_milli);
        for &kind in definition.drop_off_resources.iter().flatten() {
            depots[resource_index(kind)].push(Drop {
                point,
                definition,
                guard_range,
            });
        }
    }
    let large_forest = frame.rules.micro_depth > 0 && resources.len() > 256;
    if large_forest {
        for depot in &depots[resource_index(ResourceType::Wood)] {
            routes.mark_work_area(depot.point, 16);
        }
        for worker in &frame.workers {
            routes.mark_work_area(worker, 8);
        }
    }
    let depots =
        depots.map(|sites| SpatialBuckets::new(sites, |site| (site.point.x, site.point.y)));
    let mut inspection = Inspection::default();
    let predators = WildlifeRoutes::observe(frame);
    let influences = influences(frame);
    let basket = frame
        .workers
        .first()
        .and_then(|w| frame.definition(w)?.gatherer.as_ref())
        .map_or(10, |gatherer| gatherer.carry_capacity);
    let inspect = |state: &mut Inspection<'a>,
                   node: &'a Unit,
                   defer_wood: bool,
                   routes: &mut HarvestRoutes| {
        let amount = node.resource_remaining.unwrap_or(0);
        if amount <= 0 || !node.is_complete {
            return;
        }
        let Some(def) = frame.definition(node) else {
            return;
        };
        let Some(resource) = &def.resource_node else {
            return;
        };
        let kind = resource.resource_type;
        let yards = &depots[resource_index(kind)];
        if yards.items().is_empty() {
            return;
        }
        let footprint = &def.footprint;
        let wood_path = kind == ResourceType::Wood
            && footprint.blocks_movement
            && footprint.shape == EntityDefFootprintShape::Grid;
        if defer_wood && wood_path && !routes.in_work_area(node) {
            state.distant_owned.push(node);
            return;
        }
        if !can_harvest_on_land(def, node, frame.view.player_id) {
            return;
        }
        let depth = frame.rules.micro_depth;
        if depth > 0
            && node.owner_id == frame.view.player_id
            && has_tag(def, "herdable")
            && (node.action == EntityActionState::Moving
                || amount == resource.initial_amount
                    && frame
                        .home
                        .is_some_and(|home| distance_sq(node, home) > square(4500)))
        {
            return;
        }
        let mut capacity = if resource.is_farm {
            1
        } else {
            resource.max_gatherers
        };
        let circular = footprint.shape == EntityDefFootprintShape::Circle;
        if depth > 0 && circular {
            capacity = capacity.min(2);
        }
        let at = position(node);
        if footprint.blocks_movement {
            capacity = capacity.min(routes.open_faces(&at));
        }
        if capacity <= 0 {
            return;
        }
        let rate_pct = def.gather_rate_multiplier_pct.unwrap_or(100);
        let radius = (kind == ResourceType::Food).then_some(14_000);
        let depot = yards.nearest(
            &at,
            radius,
            |candidate| {
                let point = candidate.point;
                if rate_pct > 100
                    && distance_sq(point, node) > square(16_000)
                    && !frame
                        .army
                        .iter()
                        .any(|u| distance_sq(u, node) <= square(7000))
                {
                    return false;
                }
                let from = position(point);
                frame.safe_leg(&from, &at)
                    && predators.lane_open(&from, &at, 600)
                    && !safety.exposed(node, point, candidate.guard_range)
            },
            |a, b| a.point.id < b.point.id,
        );
        let Some(drop) = depot else { return };
        let haul_squared = distance_sq(node, drop.point);
        let depot = &drop.definition.footprint;
        let half_x = footprint
            .radius_milli
            .unwrap_or_else(|| footprint.tiles_x.unwrap_or(1) * 500);
        let half_y = footprint
            .radius_milli
            .unwrap_or_else(|| footprint.tiles_y.unwrap_or(1) * 500);
        let dx = (i64::from(node.x.abs_diff(drop.point.x))
            - i64::from(depot.tiles_x.unwrap_or(1)) * 500
            - i64::from(half_x))
        .max(0);
        let dy = (i64::from(node.y.abs_diff(drop.point.y))
            - i64::from(depot.tiles_y.unwrap_or(1)) * 500
            - i64::from(half_y))
        .max(0);
        let raw_haul = (dx.max(dy) + dx.min(dy) * 2 / 5 - 1000).max(0);
        let haul = if depth > 0 && wood_path {
            let Some(around) = routes.distance(drop.point, drop.definition, node, def) else {
                return;
            };
            raw_haul.max(around)
        } else {
            raw_haul
        };
        let productivity = if has_tag(def, "huntable") {
            125
        } else if has_tag(def, "herdable") {
            105
        } else if resource.is_farm {
            90
        } else if has_tag(def, "berries") {
            95
        } else {
            100
        };
        let yield_bonus = influences
            .iter()
            .filter_map(|aura| {
                if distance_sq(aura.point, node) > aura.radius {
                    return None;
                }
                if resource.is_farm {
                    Some(aura.farm)
                } else if matches!(kind, ResourceType::Stone | ResourceType::Gold) {
                    Some(aura.mining)
                } else {
                    None
                }
            })
            .max()
            .unwrap_or(0)
            .max(0);
        state.sources.push(HarvestSource {
            node,
            kind,
            depot_id: drop.point.id,
            capacity,
            circular,
            face_radius: 1100.max(half_x + half_y + 380),
            farm: resource.is_farm,
            haul,
            haul_squared,
            productivity,
            yield_bonus,
            rate_pct,
        });
        if kind == ResourceType::Wood && haul <= 16_000 {
            state.local_wood +=
                i64::from(capacity).min(i64::from(amount) / (4 * i64::from(basket)));
        }
    };
    if large_forest {
        let local: Vec<_> = routes.resource_order(false).collect();
        for i in local {
            inspect(&mut inspection, resources[i], false, routes);
        }
    } else {
        for &node in &resources {
            inspect(&mut inspection, node, false, routes);
        }
    }
    for &node in frame.own.items() {
        inspect(&mut inspection, node, large_forest, routes);
    }
    if large_forest && inspection.local_wood < (frame.workers.len() as i64).max(12) {
        let remote: Vec<_> = routes.resource_order(true).collect();
        for i in remote {
            inspect(&mut inspection, resources[i], false, routes);
        }
        for node in std::mem::take(&mut inspection.distant_owned) {
            inspect(&mut inspection, node, false, routes);
        }
    }
    inspection.sources.sort_by_key(|source| source.node.id);
    inspection.sources
}

fn influences<'a>(frame: &'a TacticalFrame<'_>) -> Vec<HarvestInfluence<'a>> {
    let mut copies = BTreeMap::new();
    for &unit in frame.own.items() {
        if unit.is_complete
            && frame
                .definition(unit)
                .and_then(|d| d.building_aura.as_ref())
                .and_then(|a| a.network_scale_per_copy_pct)
                .is_some_and(|p| p != 0)
        {
            let count = copies.entry(unit.def_id.as_str()).or_insert(0);
            *count = 5.min(*count + 1);
        }
    }
    frame
        .own
        .items()
        .iter()
        .copied()
        .filter_map(|point| {
            let def = frame
                .definition(point)
                .filter(|d| d.kind == EntityKind::Building && point.is_complete)?;
            if let Some(aura) = &def.building_aura {
                let copies = copies.get(def.id.as_str()).copied().unwrap_or(1) - 1;
                let scale = 100 + copies * aura.network_scale_per_copy_pct.unwrap_or(0);
                let radius = square(aura.radius_tiles * 1000);
                let farm = aura.farm_bonus_pct.unwrap_or(0) * scale / 100;
                let mining = aura.mining_gather_pct.unwrap_or(0) * scale / 100;
                (farm != 0 || mining != 0).then_some(HarvestInfluence {
                    point,
                    radius,
                    farm,
                    mining,
                })
            } else if def
                .drop_off_resources
                .as_ref()
                .is_some_and(|types| types.contains(&ResourceType::Food))
            {
                Some(HarvestInfluence {
                    point,
                    radius: square(4500),
                    farm: 15,
                    mining: 0,
                })
            } else {
                None
            }
        })
        .collect()
}
