use super::districts::{CivicDistrict, District, accepts_food};
use super::geography::{self, MARKET_SPACING, length_squared};
use crate::ai::battlefield::{distance_sq, distance_to_point, square};
use crate::ai::scout_memory::position;
use crate::ai::site_map::{MARKET_CORNER_UNCERTAINTY, SiteMap, SiteRect, SiteUse};
use crate::ai::{KnownHarvestJobs, SpatialBuckets, TacticalFrame, has_tag};
use crate::engine::VisibleEntityView as Unit;
use crate::math::{MILLI_TILE, isqrt_big_int, milli_to_tile};
use empire_contracts::generated::{
    AgeId, EntityActionState as Action, EntityDef, ResourceType, Vec2i,
};
use std::collections::BTreeMap;

#[derive(Clone, Copy, Eq, PartialEq)]
pub(super) enum SitePurpose {
    Ordinary,
    Civic,
    Landmark,
    Field,
}

pub(super) struct Search<'a, 'view> {
    pub def: &'a EntityDef,
    pub workers: &'a [&'view Unit],
    pub anchor: Option<&'view Unit>,
    pub purpose: SitePurpose,
    pub landmark_radius: i32,
    pub group_work: bool,
    pub probe: usize,
    pub scouted_shore: Option<&'a Vec2i>,
    pub jobs: Option<&'a dyn KnownHarvestJobs>,
}

pub(super) struct WorkLot<'view> {
    pub rect: SiteRect,
    pub worker: &'view Unit,
    pub crew: Vec<&'view Unit>,
    pub key: i64,
}

pub(super) fn lot_key(rect: SiteRect) -> i64 {
    (((i64::from(rect.width) * 257 + i64::from(rect.height)) * 257 + i64::from(rect.y)) * 257)
        + i64::from(rect.x)
}

pub(super) fn center(rect: SiteRect) -> Vec2i {
    Vec2i {
        x: rect.x * MILLI_TILE + rect.width * 500,
        y: rect.y * MILLI_TILE + rect.height * 500,
    }
}

pub(super) fn fresh_sight(def: &EntityDef, tick: u32) -> bool {
    (large(def) || geography::is_shore(def)) && (tick == 0 || tick % 2 == 1)
}

fn large(def: &EntityDef) -> bool {
    def.footprint
        .tiles_x
        .unwrap_or(2)
        .max(def.footprint.tiles_y.unwrap_or(2))
        >= 5
}

fn projected_distance(point: &Vec2i, origin: &Vec2i, direction: &Vec2i) -> i128 {
    let (dx, dy) = (direction.x - origin.x, direction.y - origin.y);
    (i128::from(point.x - origin.x) * i128::from(dx)
        + i128::from(point.y - origin.y) * i128::from(dy))
        / i128::from(dx.abs().max(dy.abs()).max(1))
}

fn approach_side(worker: &Unit, point: &Vec2i) -> u8 {
    let (dx, dy) = (worker.x - point.x, worker.y - point.y);
    if dx.abs() > dy.abs() {
        if dx < 0 { 1 } else { 2 }
    } else if dy < 0 {
        4
    } else {
        8
    }
}

fn work_radius(gap: i128) -> i32 {
    let squared = (gap + 1) / 2;
    let root = isqrt_big_int(squared);
    i32::try_from(root + i128::from(root * root < squared)).unwrap_or(i32::MAX)
}

fn search_bounds(focus: i32, extent: i32, map: i32, radius: Option<i32>) -> (i32, i32) {
    let tile = milli_to_tile(focus);
    let mut start = (tile - 12).max(0);
    let mut end = (tile + 12).min(map - extent);
    if let Some(radius) = radius {
        let origin = focus - extent * 500;
        start = start.max(-((radius - origin).div_euclid(MILLI_TILE)));
        end = end.min((origin + radius).div_euclid(MILLI_TILE));
    }
    (start, end)
}

pub(super) fn select<'view>(
    frame: &TacticalFrame<'view>,
    sites: &mut SiteMap,
    attempted: &BTreeMap<i64, u32>,
    search: Search<'_, 'view>,
) -> Option<WorkLot<'view>> {
    let home = frame.home.filter(|_| !search.workers.is_empty())?;
    let home_point = position(home);
    let def = search.def;
    let (w, h) = (
        def.footprint.tiles_x.unwrap_or(2),
        def.footprint.tiles_y.unwrap_or(2),
    );
    let defense = has_tag(def, "defense");
    let farm = def
        .resource_node
        .as_ref()
        .is_some_and(|r| r.is_farm);
    let producer = def
        .production
        .as_ref()
        .is_some_and(|line| !line.trainable_ids.is_empty());
    let accepts = def.drop_off_resources.as_deref().unwrap_or_default();
    let shore = if geography::is_shore(def) {
        Some(geography::shoreline(
            frame,
            def,
            search.anchor,
            search.scouted_shore,
            search.probe,
        )?)
    } else {
        None
    };
    let food_drops: Vec<_> = frame
        .own
        .items()
        .iter()
        .copied()
        .filter(|unit| farm && unit.is_complete && frame.definition(unit).is_some_and(accepts_food))
        .collect();
    let district = District::new(frame, def);
    let civic = CivicDistrict::new(frame, def);
    let landmark = search.purpose == SitePurpose::Landmark;
    let field = search
        .anchor
        .filter(|_| search.purpose == SitePurpose::Field);
    let expansion = geography::capital(def)
        .then(|| geography::expansion_district(frame, home))
        .flatten();
    let market = geography::domestic_market(frame, def, home);
    let market_hub = market.as_ref().map(|market| position(market.hub));
    let mut foci = if let Some(shore) = &shore {
        vec![(shore.aim.clone(), None)]
    } else if let Some(field) = field {
        vec![(position(field), Some(field.id))]
    } else if let Some(market) = &market {
        vec![
            (market.target.clone(), None),
            (home_point.clone(), Some(home.id)),
        ]
    } else if !food_drops.is_empty() {
        food_drops
            .iter()
            .map(|drop| (position(drop), Some(drop.id)))
            .collect()
    } else if let Some(expansion) = expansion {
        vec![
            (position(expansion), Some(expansion.id)),
            (home_point.clone(), Some(home.id)),
        ]
    } else {
        let focus = search.anchor.filter(|_| !defense).unwrap_or(home);
        vec![(position(focus), Some(focus.id))]
    };
    if !landmark && field.is_none() && shore.is_none() {
        for anchor in district
            .anchors
            .iter()
            .chain(civic.iter().flat_map(|c| c.centers.iter()))
        {
            if foci
                .iter()
                .all(|(point, _)| distance_to_point(anchor, point) >= square(6500))
            {
                foci.push((position(anchor), Some(anchor.id)));
            }
        }
        if large(def) || market.is_some() {
            geography::open_districts(frame, home, &mut foci);
        }
    }
    let resource = search
        .anchor
        .and_then(|unit| frame.definition(unit))
        .and_then(|def| def.resource_node.as_ref());
    let logging = search
        .anchor
        .zip(resource)
        .filter(|(_, node)| {
            node.resource_type == ResourceType::Wood
                && accepts.contains(&ResourceType::Wood)
                && has_tag(def, "drop_off")
        })
        .map(|(wood, _)| wood);
    let is_cutter = |worker: &Unit| {
        search
            .jobs
            .is_some_and(|jobs| jobs.job(worker.id) == Some(ResourceType::Wood))
    };
    let cutters: Vec<_> = frame
        .workers
        .iter()
        .copied()
        .filter(|worker| {
            logging
                .is_some_and(|node| distance_sq(worker, node) <= square(8000) && is_cutter(worker))
        })
        .collect();
    let ring = if field.is_some() {
        3
    } else if geography::capital(def) {
        9
    } else if search.anchor.is_some() && !defense {
        3
    } else if defense || producer {
        7
    } else {
        5
    };
    let aura = search
        .anchor
        .and_then(|unit| frame.definition(unit))
        .and_then(|def| def.building_aura.as_ref());
    let cluster = aura.filter(|aura| {
        frame.profile.is_some()
            && ((farm && aura.farm_gold_per_deposit.unwrap_or(0) != 0)
                || aura.gold_per_nearby_distinct_building.unwrap_or(0) != 0)
    });
    let threats: Vec<_> = frame
        .enemies
        .items()
        .iter()
        .copied()
        .filter_map(|enemy| {
            let def = frame.enemy_definition(enemy)?;
            Some((enemy, def, def.combat.as_ref()?))
        })
        .collect();
    let sole_cutter = (frame.rules.micro_depth > 0
        && search.purpose == SitePurpose::Ordinary
        && !defense
        && threats.is_empty()
        && frame.view.age == AgeId::Dark
        && search.workers.len() >= 2)
        .then(|| {
            let mut founding = search
                .workers
                .iter()
                .copied()
                .filter(|worker| is_cutter(worker));
            let first = founding.next()?;
            founding.next().is_none().then_some(first.id)
        })
        .flatten();
    let mut danger = BTreeMap::new();
    let mut max_danger = 0;
    for &(enemy, def, combat) in &threats {
        if field.is_some() && def.gatherer.is_some() {
            continue;
        }
        let reach = combat
            .weapons
            .iter()
            .map(|weapon| weapon.max_range_milli)
            .max()
            .unwrap_or(0)
            .max(0);
        let range = if field.is_some() {
            5000.max(reach + 1500)
        } else if defense {
            4500
        } else {
            7000
        };
        let landmark_range = if landmark { reach + 1000 } else { 0 };
        max_danger = max_danger.max(range).max(landmark_range);
        danger.insert(
            enemy.id,
            if landmark_range > 7000 {
                square(landmark_range)
            } else {
                square(range) - 1
            },
        );
    }
    let nearest_threat = threats
        .iter()
        .map(|&(e, _, _)| e)
        .min_by_key(|enemy| distance_sq(home, enemy));
    let hostile = search.anchor.or(nearest_threat).map(position);
    let approach = nearest_threat.map_or(
        Vec2i {
            x: frame.view.map_width * 500,
            y: frame.view.map_height * 500,
        },
        position,
    );
    let hands = SpatialBuckets::new(search.workers.to_vec(), |worker| (worker.x, worker.y));
    let drops = SpatialBuckets::new(food_drops, |drop| (drop.x, drop.y));
    let drop_margin = drops
        .items()
        .iter()
        .filter_map(|drop| frame.definition(drop))
        .map(|def| (def.footprint.tiles_x.unwrap_or(1) + def.footprint.tiles_y.unwrap_or(1)) * 500)
        .max()
        .unwrap_or(0);
    let usual = SiteUse {
        producer: producer && !geography::coastal(def),
        farm,
        market: market.is_some(),
    };
    let can_approach = |sites: &SiteMap,
                        worker: &Unit,
                        point: &Vec2i,
                        rect: SiteRect,
                        approaches: u8,
                        edge: bool| {
        if approaches != 0 && approaches & approach_side(worker, point) == 0 {
            return false;
        }
        let dx = ((point.x - worker.x).abs() - w * 500).max(0);
        let dy = ((point.y - worker.y).abs() - h * 500).max(0);
        let radius = frame
            .definition(worker)
            .and_then(|def| def.footprint.radius_milli)
            .unwrap_or(300);
        let start = position(worker);
        (!def.footprint.blocks_movement || square(dx) + square(dy) >= square(radius))
            && (!edge
                || sites.observed_line(
                    &start,
                    milli_to_tile(point.x),
                    milli_to_tile(point.y),
                    false,
                ))
            && (!landmark || sites.clear_work_approach(&start, rect))
            && frame.safe_leg(&start, point)
    };
    let mut best = None;
    let mut best_score = i128::MAX;
    let mut best_influence = false;
    let mut best_access = (0, false);
    for (focus, focus_id) in foci {
        let radius = if field.is_some() || logging.is_some_and(|log| Some(log.id) == focus_id) {
            Some(4000)
        } else {
            landmark.then_some(search.landmark_radius)
        };
        let (left, right) = search_bounds(focus.x, w, frame.view.map_width, radius);
        let (top, bottom) = search_bounds(focus.y, h, frame.view.map_height, radius);
        for y in top..=bottom {
            let mut starts = sites.legal_starts(y, left..=right, w, h, usual);
            while starts != 0 {
                let x = left + starts.trailing_zeros() as i32;
                starts &= starts - 1;
                let rect = SiteRect {
                    x,
                    y,
                    width: w,
                    height: h,
                };
                let Some(penalty) = sites.footprint_penalty(rect, usual) else {
                    continue;
                };
                let key = lot_key(rect);
                if attempted.contains_key(&key) {
                    continue;
                }
                let point = center(rect);
                let home_radius = length_squared(&point, &home_point);
                if market_hub
                    .as_ref()
                    .is_some_and(|hub| length_squared(hub, &point) < square(MARKET_SPACING))
                    || logging
                        .is_some_and(|anchor| distance_to_point(anchor, &point) > square(4000))
                    || shore
                        .as_ref()
                        .is_some_and(|s| length_squared(&s.origin, &point) > square(10_000))
                    || field.is_some_and(|field| {
                        home_radius < square(7000)
                            || distance_to_point(field, &point) > square(4000)
                    })
                    || cluster.zip(search.anchor).is_some_and(|(aura, anchor)| {
                        distance_to_point(anchor, &point) > square(aura.radius_tiles * MILLI_TILE)
                    })
                    || landmark
                        && !(square(4000)..=square(search.landmark_radius)).contains(&home_radius)
                    || max_danger > 0
                        && frame.enemies.any(&point, max_danger, |enemy| {
                            danger
                                .get(&enemy.id)
                                .is_some_and(|&limit| distance_to_point(enemy, &point) <= limit)
                        })
                {
                    continue;
                }
                let city = civic.as_ref().filter(|district| district.contains(&point));
                if search.purpose == SitePurpose::Civic && city.is_none() {
                    continue;
                }
                let influence = district.value(frame, &point);
                let influenced =
                    farm && drops.any(&point, if influence > 15 { 6500 } else { 4500 }, |_| true);
                if best_influence && !influenced {
                    continue;
                }
                let mut score = i128::from(penalty) * 20
                    + (length_squared(&point, &focus) - square(ring * MILLI_TILE)).abs()
                    - i128::from(influence) * 5_000_000;
                if let Some(expansion) = expansion {
                    score += 4 * distance_to_point(expansion, &point);
                }
                if let Some(shore) = &shore {
                    score += length_squared(&point, &shore.aim) * 18;
                }
                if let Some(city) = city {
                    score -= i128::from(city.weight) * 3_000_000;
                }
                if landmark {
                    score += projected_distance(&point, &home_point, &approach)
                        * if nearest_threat.is_some() {
                            24_000
                        } else {
                            4000
                        };
                }
                score -= 100_000_000 * i128::from(sites.camp_faces(rect, accepts));
                if let Some(node) = logging {
                    score += 5 * distance_to_point(node, &point);
                    if !cutters.is_empty() {
                        score += 4
                            * (cutters
                                .iter()
                                .map(|worker| distance_to_point(worker, &point))
                                .sum::<i128>()
                                / cutters.len() as i128);
                    }
                }
                if farm {
                    score += 10 * depot_distance(frame, &drops, drop_margin, &point);
                }
                if shore.is_none()
                    && has_tag(def, "drop_off")
                    && resource.is_some_and(|node| !node.is_farm)
                    && search
                        .anchor
                        .is_some_and(|anchor| distance_to_point(anchor, &point) > square(4500))
                {
                    continue;
                }
                if defense && let Some(hostile) = &hostile {
                    score -=
                        projected_distance(&point, &home_point, hostile) * i128::from(MILLI_TILE);
                }
                if influenced == best_influence && score >= best_score
                    || market_hub
                        .as_ref()
                        .is_some_and(|hub| !geography::clear_road(frame, hub, &point))
                {
                    continue;
                }
                let edge = penalty >= MARKET_CORNER_UNCERTAINTY;
                let approaches = if landmark || large(def) || edge {
                    let directions = sites.building_approaches(rect);
                    if directions == 0 {
                        continue;
                    }
                    directions
                } else {
                    0
                };
                let mut site_score = if influenced == best_influence {
                    best_score
                } else {
                    i128::MAX
                };
                let mut builder: Option<&Unit> = None;
                let mut eligible = 0;
                let radius = if landmark {
                    Some(10_000)
                } else if site_score != i128::MAX {
                    Some(work_radius(site_score - score))
                } else {
                    None
                };
                let mut consider = |worker: &'view Unit| {
                    let work_score = score
                        + distance_to_point(worker, &point) * 2
                        + i128::from(worker.action != Action::Idle) * 4_000_000
                        + i128::from(Some(worker.id) == sole_cutter) * 2 * square(8000);
                    let better = work_score < site_score
                        || work_score == site_score && builder.is_some_and(|b| worker.id < b.id);
                    if !(better || landmark && eligible < 2)
                        || !can_approach(sites, worker, &point, rect, approaches, edge)
                    {
                        return;
                    }
                    eligible += 1;
                    if better {
                        site_score = work_score;
                        builder = Some(worker);
                    }
                };
                if let Some(radius) = radius {
                    hands.any(&point, radius, |worker| {
                        consider(worker);
                        false
                    });
                } else {
                    search.workers.iter().copied().for_each(consider);
                }
                if let Some(worker) = builder.filter(|_| !landmark || eligible >= 2) {
                    best_score = site_score;
                    best_influence = influenced;
                    best_access = (approaches, edge);
                    best = Some(WorkLot {
                        rect,
                        worker,
                        crew: Vec::new(),
                        key,
                    });
                }
            }
        }
    }
    let mut best = best?;
    if landmark || large(def) || search.group_work {
        let point = center(best.rect);
        let (approaches, edge) = best_access;
        let radius = if landmark { 10_000 } else { 11_000 };
        best.crew = hands
            .near(&point, radius)
            .into_iter()
            .copied()
            .filter(|worker| {
                Some(worker.id) != sole_cutter
                    && can_approach(sites, worker, &point, best.rect, approaches, edge)
            })
            .collect();
    }
    Some(best)
}

fn depot_distance(
    frame: &TacticalFrame<'_>,
    drops: &SpatialBuckets<&Unit>,
    margin: i32,
    point: &Vec2i,
) -> i128 {
    let close = drops.near(point, 6500 + margin);
    let measure = |drop: &&Unit| {
        let def = frame.definition(drop)?;
        let dx = ((point.x - drop.x).abs() - def.footprint.tiles_x.unwrap_or(1) * 500).max(0);
        let dy = ((point.y - drop.y).abs() - def.footprint.tiles_y.unwrap_or(1) * 500).max(0);
        Some(square(dx) + square(dy))
    };
    if close
        .iter()
        .any(|drop| distance_to_point(drop, point) <= square(6500))
    {
        close.into_iter().filter_map(measure).min().unwrap_or(0)
    } else {
        drops.items().iter().filter_map(measure).min().unwrap_or(0)
    }
}
