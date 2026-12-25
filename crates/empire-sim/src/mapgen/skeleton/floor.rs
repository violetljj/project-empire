mod pass;
#[cfg(test)]
mod regressions;
mod resources;
#[cfg(test)]
pub(super) use regressions::assert_floor_regressions;

use super::economy::Allocation;
use super::layout::{Layout, Region};
use crate::content::ContentRegistry;
use crate::engine::muster::Yard;
use crate::nav::{LAND, NavGrid, SHALLOW, is_bridge_prop};
use empire_contracts::generated::{
    EntityDefFootprint, EntityDefFootprintPlacementRule, MapDocument, MapEntityPlacement,
    MapSkeletonDef, SkeletonRegionKind, SkeletonSiteKind, TerrainType,
};
use serde::Serialize;
use std::cmp::Reverse;
use std::collections::{BTreeMap, BinaryHeap, VecDeque};

type Point = (i32, i32);
const CARDINAL: [Point; 4] = [(0, -1), (-1, 0), (1, 0), (0, 1)];
const NEIGHBORS: [Point; 8] = [
    (0, -1),
    (-1, 0),
    (1, 0),
    (0, 1),
    (-1, -1),
    (1, -1),
    (-1, 1),
    (1, 1),
];

#[derive(Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct FloorReport {
    pub connected: bool,
    pub starting_resources: bool,
    pub home_exits: bool,
    pub spawn_distance: bool,
    pub exit_counts: Vec<i32>,
    pub required_exits: Vec<i32>,
    pub home_regions: Vec<Option<String>>,
    pub nearest_enemy_path_tiles: Vec<Option<i32>>,
    pub unreachable: Vec<String>,
    pub symmetry_error: Option<String>,
}

pub(super) struct PlacedResources {
    homes: Vec<Vec<MapEntityPlacement>>,
    sites: Vec<Vec<MapEntityPlacement>>,
}
impl PlacedResources {
    pub(super) fn from_log(log: &[MapEntityPlacement], a: &Allocation) -> Self {
        let collect = |groups: &[Vec<usize>]| {
            groups
                .iter()
                .map(|g| g.iter().map(|&i| log[i].clone()).collect())
                .collect()
        };
        Self {
            homes: collect(&a.homes),
            sites: collect(&a.sites),
        }
    }
}

/// Walk the final wire document with the same obstacle footprints and bridge
/// railing rules as the live simulation. Count diagonal travel as 1.414 tiles
/// and never allow a diagonal shortcut through the corner of two obstacles.
pub(super) struct WalkMap {
    nav: NavGrid,
    open: Vec<bool>,
}
impl WalkMap {
    pub(super) fn new(map: &MapDocument, registry: &ContentRegistry) -> Self {
        Self::with_homes(map, registry, None).0
    }

    pub(super) fn with_homes(
        map: &MapDocument,
        registry: &ContentRegistry,
        inward: Option<&EntityDefFootprint>,
    ) -> (Self, Vec<Yard>) {
        let mut nav = NavGrid::new(map);
        for p in &map.placements {
            if is_bridge_prop(&p.def_id) && registry.find_entity(&p.def_id).is_none() {
                nav.stamp_bridge(p.tile_x, p.tile_y, 1, 1, 1);
                continue;
            }
            let f = &registry.placed_entity(&p.def_id).footprint;
            let (width, height) = (
                p.footprint_tiles_x.unwrap_or(f.tiles_x),
                p.footprint_tiles_y.unwrap_or(f.tiles_y),
            );
            if f.blocks_movement && f.fields.get("shape").and_then(|s| s.as_str()) == Some("grid") {
                nav.stamp_obstacle(p.tile_x, p.tile_y, width, height, 1, None);
            }
            if is_bridge_prop(&p.def_id) {
                nav.stamp_bridge(p.tile_x, p.tile_y, width, height, 1);
            }
        }
        let tc = registry.find_entity("town_center").map(|d| &d.footprint);
        let mut yards = Vec::new();
        for start in &map.player_starts {
            let (x, y) = (start.tile_x, start.tile_y);
            let (left, top) = if let Some(fp) = inward {
                let yard = Yard::project_opening(&nav, fp, (x, y));
                yards.push(yard);
                yard.corner()
            } else {
                // Keep the original floor certification and fixed-command maps.
                ((x - 2).max(1), (y - 2).max(1))
            };
            nav.stamp_obstacle(
                left,
                top,
                tc.map_or(4, |f| f.tiles_x),
                tc.map_or(4, |f| f.tiles_y),
                1,
                None,
            );
        }
        let open = (0..map.height)
            .flat_map(|y| (0..map.width).map(move |x| (x, y)))
            .map(|(x, y)| nav.is_walkable(x, y, LAND | SHALLOW, None, None))
            .collect();
        (Self { nav, open }, yards)
    }
    fn index(&self, p: Point) -> usize {
        self.nav.index(p.0, p.1)
    }
    fn point(&self, i: usize) -> Point {
        (i as i32 % self.nav.width, i as i32 / self.nav.width)
    }
    fn open_at(&self, p: Point) -> bool {
        self.nav.in_bounds(p.0, p.1) && self.open[self.index(p)]
    }
    fn harbour(
        &self,
        (cx, cy): Point,
        radius: i32,
        registry: &ContentRegistry,
        reached: impl Fn(Point) -> bool,
    ) -> bool {
        let Some(dock) = registry.find_entity("dock") else {
            return false;
        };
        let fp = &dock.footprint;
        for y in cy - radius..=cy + radius {
            for x in cx - radius..=cx + radius {
                if (x - cx).pow(2) + (y - cy).pow(2) > radius.pow(2) {
                    continue;
                }
                let (left, top) = (x - fp.tiles_x / 2, y - fp.tiles_y / 2);
                let (right, bottom) = (left + fp.tiles_x, top + fp.tiles_y);
                let reachable_bank =
                    |x, y| reached((x, y)) && self.nav.is_walkable(x, y, LAND, None, None);
                let worker_access = (left..right)
                    .any(|x| reachable_bank(x, top - 1) || reachable_bank(x, bottom))
                    || (top..bottom)
                        .any(|y| reachable_bank(left - 1, y) || reachable_bank(right, y));
                if worker_access
                    && self.nav.can_place_building(
                        left,
                        top,
                        fp.tiles_x,
                        fp.tiles_y,
                        Some(EntityDefFootprintPlacementRule::Coastal),
                    )
                {
                    return true;
                }
            }
        }
        false
    }
    fn step(&self, p: Point, d: Point) -> Option<Point> {
        let q = (p.0 + d.0, p.1 + d.1);
        (self.open_at(q)
            && !self.nav.is_step_blocked_by_railing(p.0, p.1, q.0, q.1)
            && (d.0 == 0 || d.1 == 0 || self.open_at((q.0, p.1)) && self.open_at((p.0, q.1))))
        .then_some(q)
    }
    fn distances(&self, roots: &[Point]) -> Vec<i32> {
        let mut dist = vec![i32::MAX; self.open.len()];
        let mut pending = BinaryHeap::new();
        for &p in roots {
            if self.open_at(p) {
                let source = self.index(p);
                dist[source] = 0;
                pending.push(Reverse((0, source)));
            }
        }
        while let Some(Reverse((cost, i))) = pending.pop() {
            if dist[i] != cost {
                continue;
            }
            let p = self.point(i);
            for d in NEIGHBORS {
                let Some(q) = self.step(p, d) else { continue };
                let j = self.index(q);
                let next = cost + if d.0 == 0 || d.1 == 0 { 1000 } else { 1414 };
                if next < dist[j] {
                    dist[j] = next;
                    pending.push(Reverse((next, j)));
                }
            }
        }
        dist
    }

    /// Only for paired shores, after ordinary reachability has been certified.
    /// A ford or a bridge is a crossing, not part of either home bank. Measure
    /// from all exits rather than giving both teams a south-facing head start.
    pub(super) fn bank_distances(mut self, map: &MapDocument) -> [Vec<i32>; 2] {
        for (i, tile) in map.terrain.iter().enumerate() {
            self.open[i] &= !matches!(tile, TerrainType::DeepWater | TerrainType::ShallowWater)
                && !self.nav.is_bridge_tile(i);
        }
        let half = map.player_starts.len() / 2;
        std::array::from_fn(|cell| {
            let roots: Vec<_> = map.player_starts[cell * half..(cell + 1) * half]
                .iter()
                .flat_map(|s| CARDINAL.map(|(dx, dy)| (s.tile_x + 3 * dx, s.tile_y + 3 * dy)))
                .collect();
            self.distances(&roots)
        })
    }
    pub(super) fn flood(&self, roots: &[Point], admit: impl Fn(Point) -> bool) -> Vec<bool> {
        let mut seen = vec![false; self.open.len()];
        let mut pending = VecDeque::new();
        for &p in roots {
            if self.open_at(p) && admit(p) && !seen[self.index(p)] {
                seen[self.index(p)] = true;
                pending.push_back(p);
            }
        }
        while let Some(p) = pending.pop_front() {
            for d in CARDINAL {
                let Some(q) = self.step(p, d) else { continue };
                let i = self.index(q);
                if !seen[i] && admit(q) {
                    seen[i] = true;
                    pending.push_back(q);
                }
            }
        }
        seen
    }
    fn exits(&self, home: &Region, root: Point, destinations: &[Point]) -> i32 {
        let inside = self.flood(&[root], |p| home.contains(p));
        let outside = self.flood(destinations, |p| !home.contains(p));
        // Adjacent boundary tiles are a single mouth. A spur going into a
        // closed pocket cannot reach a destination without re-entering home.
        let mut mouths = BTreeMap::new();
        for (i, _) in inside.iter().enumerate().filter(|(_, seen)| **seen) {
            let p = self.point(i);
            for (direction, d) in CARDINAL.into_iter().enumerate() {
                if let Some(q) = self.step(p, d)
                    && outside[self.index(q)]
                {
                    let sides = mouths.entry(p).or_insert(0_u8);
                    let (dx, dy) = (p.0 - home.centre.0, p.1 - home.centre.1);
                    let outward = dx * d.0 + dy * d.1;
                    let sideways = (dx * d.1 - dy * d.0).abs();
                    if outward > 0 && outward >= sideways {
                        *sides |= 1 << direction;
                    }
                }
            }
        }
        let mut exits = 0;
        while let Some((p, mut faces)) = mouths.pop_first() {
            let mut pending = vec![p];
            while let Some((x, y)) = pending.pop() {
                for (dx, dy) in NEIGHBORS {
                    let q = (x + dx, y + dy);
                    if let Some(sides) = mouths.remove(&q) {
                        faces |= sides;
                        pending.push(q);
                    }
                }
            }
            // One wide opening on a single side is still just one way out.
            // In open country the rim can stay connected around opposite sides.
            // CARDINAL is north, west, east, south. A long northern face has
            // only northward crossings even if it spans the whole home width.
            let opposite = faces & 0b1001 == 0b1001 || faces & 0b0110 == 0b0110;
            exits += if opposite {
                faces.count_ones() as i32
            } else {
                1
            };
        }
        exits
    }
}

pub(super) fn certify(
    registry: &ContentRegistry,
    def: &MapSkeletonDef,
    map: &MapDocument,
    layout: &Layout,
    a: &PlacedResources,
    competitive: bool,
) -> FloorReport {
    let w = WalkMap::new(map, registry);
    let spawns: Vec<_> = map
        .player_starts
        .iter()
        .map(|s| (s.tile_x, s.tile_y + 3))
        .collect();
    let mut report = FloorReport {
        connected: true,
        starting_resources: true,
        home_exits: true,
        spawn_distance: true,
        exit_counts: vec![],
        required_exits: vec![],
        home_regions: vec![],
        nearest_enemy_path_tiles: vec![],
        unreachable: vec![],
        symmetry_error: if competitive {
            super::symmetry::mismatch(registry, def, map, layout, &a.homes, &a.sites)
        } else {
            None
        },
    };
    let mut actual = vec![None; w.open.len()];
    for p in &map.placements {
        actual[w.index((p.tile_x, p.tile_y))] = Some(p);
    }
    let present = |p: &MapEntityPlacement| actual[w.index((p.tile_x, p.tile_y))] == Some(p);
    let per_cell = spawns.len() / layout.cells as usize;
    if def.id == "blackwood_pass" {
        pass::check(&w, layout, &spawns, &mut report.unreachable);
    }
    for (seat, &root) in spawns.iter().enumerate() {
        let dist = w.distances(&[root]);
        let rivals: Vec<_> = spawns
            .iter()
            .enumerate()
            .filter(|(i, _)| *i != seat && (layout.cells == 1 || i / per_cell != seat / per_cell))
            .map(|(_, p)| *p)
            .collect();
        let nearest = rivals
            .iter()
            .filter_map(|&p| {
                w.open_at(p)
                    .then(|| dist[w.index(p)])
                    .filter(|&d| d != i32::MAX)
            })
            .min()
            .map(|d| d / 1000);
        report.spawn_distance &= nearest.is_some_and(|d| d >= def.min_spawn_path_tiles);
        report.nearest_enemy_path_tiles.push(nearest);
        if seat == 0 {
            for (i, &p) in spawns.iter().enumerate() {
                if !w.open_at(p) || dist[w.index(p)] == i32::MAX {
                    report.unreachable.push(format!("start {i}"));
                }
            }
            for (site, nodes) in layout
                .sites
                .iter()
                .zip(&a.sites)
                .filter(|(s, _)| s.kind != SkeletonSiteKind::Start || !s.contents.is_empty())
            {
                let reachable = |p: Point| w.open_at(p) && dist[w.index(p)] != i32::MAX;
                let mut reached = nodes.iter().all(&present)
                    && resources::site(&site.contents, nodes, registry, reachable);
                if site.kind == SkeletonSiteKind::Harbour {
                    reached &= w.harbour(site.point, site.radius, registry, reachable);
                } else if nodes.is_empty() {
                    let (x, y) = site.point;
                    // The target itself, or an adjacent interaction tile.
                    reached &= std::iter::once((0, 0))
                        .chain(CARDINAL)
                        .any(|(dx, dy)| reachable((x + dx, y + dy)));
                }
                if !reached {
                    report.unreachable.push(format!(
                        "{} cell {} candidate {}",
                        site.id, site.cell, site.candidate
                    ));
                }
            }
            report.connected = report.unreachable.is_empty();
        }
        let nodes = &a.homes[seat];
        report.starting_resources &= nodes.iter().all(&present)
            && resources::standard(&w, &map.player_starts[seat], nodes, registry);
        let home = layout
            .regions
            .iter()
            .find(|r| r.kind == SkeletonRegionKind::Home && r.seat == Some(seat as i32));
        let need = home.map_or(2, |r| r.exits.max(2));
        let exits = home.map_or(0, |r| w.exits(r, root, &rivals));
        report.home_regions.push(home.map(|r| r.id.clone()));
        report.exit_counts.push(exits);
        report.required_exits.push(need);
        report.home_exits &= exits >= need;
    }
    report
}
