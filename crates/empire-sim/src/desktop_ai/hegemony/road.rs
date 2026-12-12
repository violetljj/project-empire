use empire_contracts::{
    generated::{RegionView, Vec2i},
    map::TerrainType,
};
use serde::{Deserialize, Serialize};

use crate::engine::PlayerView;

use super::objectives::{capture, distance, realm_holds};

const SURVEY_RADIUS: i32 = 13;

#[derive(Clone, Debug, Deserialize, Serialize)]
pub(super) struct Lane {
    pub regions: [String; 2],
    pub markets: [Vec2i; 2],
}

impl Lane {
    pub fn active(&self, view: &PlayerView, regions: &[RegionView]) -> bool {
        self.regions.iter().all(|id| {
            regions
                .iter()
                .any(|region| region.id == *id && guardable(view, region))
        })
    }

    pub fn side(&self, view: &PlayerView, at: &Vec2i) -> Option<usize> {
        let region = view.known_region_id_at(at.x.div_euclid(1000), at.y.div_euclid(1000))?;
        self.regions.iter().position(|name| region == name.as_str())
    }

    pub fn near_border(&self, view: &PlayerView, at: &Vec2i) -> Option<usize> {
        self.side(view, at).filter(|&side| {
            let anchor = &self.markets[side];
            distance(at, &milli(anchor.x, anchor.y)) <= 12_000_i64.pow(2)
        })
    }

    pub fn route_cost(
        &self,
        view: &PlayerView,
        from: &Vec2i,
        to: &Vec2i,
    ) -> Option<(u32, u32, i64)> {
        let mut edges = 0;
        let mut unseen = 0;
        // Market doors sit off the centre line. Leave clearance on either side
        // so ordinary pathfinding can't cut an unguarded region at a corner.
        for (x, y, offset) in corridor(from, to) {
            match view.known_region_id_at(x, y) {
                Some(id) if !self.regions.iter().any(|region| region.as_str() == id) => {
                    return None;
                }
                None => unseen += 1,
                _ => {}
            }
            if view.is_explored(x, y) && !traversable(view, x, y) {
                if offset == 0 {
                    return None;
                }
                edges += 1;
            }
        }
        Some((edges, unseen, distance(from, to)))
    }

    pub fn market_clearance_cost(&self, view: &PlayerView, x: i32, y: i32) -> u32 {
        let mut cost = 0;
        for (dx, dy) in [(2, 0), (-2, 0), (0, 2), (0, -2)] {
            let (x, y) = (x + dx, y + dy);
            match view.known_region_id_at(x, y) {
                Some(id) if self.regions.iter().any(|region| region.as_str() == id) => {
                    if !traversable(view, x, y) {
                        cost += 1;
                    }
                }
                _ => cost += 2,
            }
        }
        cost
    }
}

pub(super) fn blocks_road(from: &Vec2i, to: &Vec2i, site: &Vec2i, w: i32, h: i32) -> bool {
    let (left, top) = (
        (site.x - 500 * w).div_euclid(1000),
        (site.y - 500 * h).div_euclid(1000),
    );
    let separated = |a: i32, b: i32, origin: i32, span: i32| {
        a.max(b).div_euclid(1000) + 1 < origin || a.min(b).div_euclid(1000) > origin + span
    };
    if separated(from.x, to.x, left, w) || separated(from.y, to.y, top, h) {
        return false;
    }
    corridor(from, to).any(|(x, y, _)| left <= x && x < left + w && top <= y && y < top + h)
}

fn corridor(from: &Vec2i, to: &Vec2i) -> impl Iterator<Item = (i32, i32, i32)> {
    let origin = (from.x, from.y);
    let (dx, dy) = (to.x - origin.0, to.y - origin.1);
    let across = if dx.abs() > dy.abs() { (0, 1) } else { (1, 0) };
    let steps = ((dx.abs().max(dy.abs()) + 999) / 1000).max(1);
    (0..=steps).flat_map(move |step| {
        let x = (origin.0 + dx * step / steps).div_euclid(1000);
        let y = (origin.1 + dy * step / steps).div_euclid(1000);
        (-1..=1).map(move |offset| (x + across.0 * offset, y + across.1 * offset, offset))
    })
}

pub(super) fn find(
    view: &PlayerView,
    regions: &[RegionView],
    exclude: Option<&[String; 2]>,
) -> Option<Lane> {
    held_pairs(view, regions)
        .into_iter()
        .filter(|(a, b)| exclude.is_none_or(|old| !old.contains(&a.id) || !old.contains(&b.id)))
        .find_map(|(a, b)| survey(view, a, b))
}

pub(super) fn lookout(
    view: &PlayerView,
    regions: &[RegionView],
    failed: &[(Vec2i, u32)],
) -> Option<Vec2i> {
    held_pairs(view, regions)
        .into_iter()
        .find_map(|(a, b)| frontier(view, middle(a, b), failed))
}

fn frontier(view: &PlayerView, center: Vec2i, failed: &[(Vec2i, u32)]) -> Option<Vec2i> {
    (-(SURVEY_RADIUS)..=SURVEY_RADIUS)
        .flat_map(|dy| (-(SURVEY_RADIUS)..=SURVEY_RADIUS).map(move |dx| (dx, dy)))
        .filter_map(|(dx, dy)| {
            let (x, y) = (center.x + dx, center.y + dy);
            (!view.is_visible(x, y)
                && traversable(view, x, y)
                && !failed
                    .iter()
                    .any(|(at, _)| distance(at, &milli(x, y)) <= 4_000_i64.pow(2))
                && adj(x, y).into_iter().any(|(u, v)| {
                    (0..view.map_width).contains(&u)
                        && (0..view.map_height).contains(&v)
                        && !view.is_explored(u, v)
                }))
            .then_some((dx * dx + dy * dy, y, x))
        })
        .min()
        .map(|(_, y, x)| milli(x, y))
}

fn held_pairs<'a>(
    view: &PlayerView,
    regions: &'a [RegionView],
) -> Vec<(&'a RegionView, &'a RegionView)> {
    let held: Vec<_> = regions
        .iter()
        .filter(|region| guardable(view, region))
        .collect();
    let mut pairs: Vec<_> = held
        .iter()
        .enumerate()
        .flat_map(|(i, &a)| held[i + 1..].iter().map(move |&b| (a, b)))
        .collect();
    pairs.sort_by_key(|(a, b)| (distance(&capture(a), &capture(b)), &a.id, &b.id));
    pairs
}

pub(super) fn guardable(view: &PlayerView, region: &RegionView) -> bool {
    // An occupation worth half a province cannot give one whole route.
    realm_holds(view, region) && region.occupied_value_permille.unwrap_or(1000) >= 1000
}

pub(super) fn survey(view: &PlayerView, a: &RegionView, b: &RegionView) -> Option<Lane> {
    let midpoint = middle(a, b);
    let max = SURVEY_RADIUS + 3;
    let obstacles: Vec<_> = view
        .visible_entities()
        .filter_map(|entity| {
            if entity.hp <= 0
                || entity.garrisoned_in_id.is_some()
                || (entity.x.div_euclid(1000) - midpoint.x).abs() > max
                || (entity.y.div_euclid(1000) - midpoint.y).abs() > max
            {
                return None;
            }
            let def = view.resolved_defs.get(&entity.def_id)?;
            if !def.footprint.blocks_movement {
                return None;
            }
            let w = entity
                .footprint_tiles_x
                .or(def.footprint.tiles_x)
                .unwrap_or(1);
            let h = entity
                .footprint_tiles_y
                .or(def.footprint.tiles_y)
                .unwrap_or(1);
            Some((
                (entity.x - 500 * w).div_euclid(1000),
                (entity.y - 500 * h).div_euclid(1000),
                w,
                h,
            ))
        })
        .collect();
    let open = |x, y| {
        traversable(view, x, y)
            && !obstacles
                .iter()
                .any(|&(l, t, w, h)| l <= x && x < l + w && t <= y && y < t + h)
    };
    let side =
        |x, y, region: &RegionView| view.known_region_id_at(x, y) == Some(region.id.as_str());
    let mut crossing = None;
    for y in midpoint.y - SURVEY_RADIUS..=midpoint.y + SURVEY_RADIUS {
        for x in midpoint.x - SURVEY_RADIUS..=midpoint.x + SURVEY_RADIUS {
            if !open(x, y) || !side(x, y, a) {
                continue;
            }
            for (u, v) in adj(x, y) {
                if !open(u, v) || !side(u, v, b) {
                    continue;
                }
                let width = adj(x, y)
                    .into_iter()
                    .chain(adj(u, v))
                    .filter(|&(x, y)| open(x, y))
                    .count();
                let near = (x - midpoint.x).pow(2) + (y - midpoint.y).pow(2);
                let key = (std::cmp::Reverse(width), near, y, x, v, u);
                if crossing.is_none_or(|old| key < old) {
                    crossing = Some(key);
                }
            }
        }
    }
    let (_, _, y, x, v, u) = crossing?;
    let anchor = |x, y, into: &Vec2i| {
        let dx: i32 = into.x - x;
        let dy: i32 = into.y - y;
        let length = dx.abs().max(dy.abs()).max(1);
        Vec2i {
            x: x + dx * 6 / length,
            y: y + dy * 6 / length,
        }
    };
    Some(Lane {
        regions: [a.id.clone(), b.id.clone()],
        markets: [anchor(x, y, &a.capture_tile), anchor(u, v, &b.capture_tile)],
    })
}

fn adj(x: i32, y: i32) -> [(i32, i32); 4] {
    [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
}

fn middle(a: &RegionView, b: &RegionView) -> Vec2i {
    Vec2i {
        x: (a.capture_tile.x + b.capture_tile.x) / 2,
        y: (a.capture_tile.y + b.capture_tile.y) / 2,
    }
}

/// Trade carts and their land escorts can use fords and bridge decks. Keep
/// footprint placement on dry land; buildability is checked separately.
pub(super) fn traversable(view: &PlayerView, x: i32, y: i32) -> bool {
    view.tile_terrain(x, y)
        .is_some_and(|terrain| match terrain {
            TerrainType::DeepWater => view.is_bridge_tile(x, y),
            TerrainType::Rock => false,
            _ => true,
        })
}

fn milli(x: i32, y: i32) -> Vec2i {
    Vec2i {
        x: 1000 * x + 500,
        y: 1000 * y + 500,
    }
}
