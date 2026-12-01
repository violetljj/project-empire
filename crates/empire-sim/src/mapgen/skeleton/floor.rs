use super::economy::Allocation;
use super::layout::{Layout, Region};
use crate::content::ContentRegistry;
use crate::nav::{LAND, NavGrid, SHALLOW};
use empire_contracts::generated::{
    MapDocument, MapEntityPlacement, MapSkeletonDef, SkeletonRegionKind, SkeletonSiteKind,
};
use serde::Serialize;
use std::cmp::Reverse;
use std::collections::{BTreeMap, BTreeSet, BinaryHeap, VecDeque};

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
struct WalkMap {
    nav: NavGrid,
    open: Vec<bool>,
}
impl WalkMap {
    fn new(map: &MapDocument, registry: &ContentRegistry) -> Self {
        let mut nav = NavGrid::new(map);
        for p in &map.placements {
            let f = &registry.placed_entity(&p.def_id).footprint;
            if f.blocks_movement && f.fields.get("shape").and_then(|s| s.as_str()) == Some("grid") {
                nav.stamp_obstacle(
                    p.tile_x,
                    p.tile_y,
                    p.footprint_tiles_x.unwrap_or(f.tiles_x),
                    p.footprint_tiles_y.unwrap_or(f.tiles_y),
                    1,
                    None,
                );
            }
        }
        let tc = registry.find_entity("town_center").map(|d| &d.footprint);
        for start in &map.player_starts {
            nav.stamp_obstacle(
                (start.tile_x - 2).max(1),
                (start.tile_y - 2).max(1),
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
        Self { nav, open }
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
    fn step(&self, p: Point, d: Point) -> Option<Point> {
        let q = (p.0 + d.0, p.1 + d.1);
        (self.open_at(q)
            && !self.nav.is_step_blocked_by_railing(p.0, p.1, q.0, q.1)
            && (d.0 == 0 || d.1 == 0 || self.open_at((q.0, p.1)) && self.open_at((p.0, q.1))))
        .then_some(q)
    }
    fn distances(&self, root: Point) -> Vec<i32> {
        let mut dist = vec![i32::MAX; self.open.len()];
        if !self.open_at(root) {
            return dist;
        }
        let source = self.index(root);
        dist[source] = 0;
        let mut pending = BinaryHeap::from([Reverse((0, source))]);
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
    fn flood(&self, roots: &[Point], admit: impl Fn(Point) -> bool) -> Vec<bool> {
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
        let mut mouths = BTreeSet::new();
        for (i, _) in inside.iter().enumerate().filter(|(_, seen)| **seen) {
            let p = self.point(i);
            if CARDINAL
                .iter()
                .filter_map(|&d| self.step(p, d))
                .any(|q| outside[self.index(q)])
            {
                mouths.insert(p);
            }
        }
        let mut exits = 0;
        while let Some(p) = mouths.pop_first() {
            let mut pending = vec![p];
            let (mut min, mut max) = (p, p);
            while let Some((x, y)) = pending.pop() {
                min = (min.0.min(x), min.1.min(y));
                max = (max.0.max(x), max.1.max(y));
                for (dx, dy) in NEIGHBORS {
                    let q = (x + dx, y + dy);
                    if mouths.remove(&q) {
                        pending.push(q);
                    }
                }
            }
            // In open country, exits on opposite sides of the same clearing
            // join along its perimeter. Treat a whole open face as a way out.
            let span = (max.0 - min.0).max(max.1 - min.1);
            exits += 1 + span / home.radius.max(5);
        }
        exits
    }
}

fn access(w: &WalkMap, dist: &[i32], p: &MapEntityPlacement, registry: &ContentRegistry) -> bool {
    let f = &registry.placed_entity(&p.def_id).footprint;
    let (width, height) = (
        p.footprint_tiles_x.unwrap_or(f.tiles_x),
        p.footprint_tiles_y.unwrap_or(f.tiles_y),
    );
    let reached = |q: Point| w.open_at(q) && dist[w.index(q)] != i32::MAX;
    if !f.blocks_movement {
        return reached((p.tile_x, p.tile_y));
    }
    (0..width).any(|dx| {
        reached((p.tile_x + dx, p.tile_y - 1)) || reached((p.tile_x + dx, p.tile_y + height))
    }) || (0..height).any(|dy| {
        reached((p.tile_x - 1, p.tile_y + dy)) || reached((p.tile_x + width, p.tile_y + dy))
    })
}

fn resource_kind<'a>(p: &'a MapEntityPlacement, registry: &ContentRegistry) -> &'a str {
    if registry
        .placed_entity(&p.def_id)
        .resource_node
        .as_ref()
        .is_some_and(|r| r.resource_type == "wood")
    {
        "wood"
    } else {
        &p.def_id
    }
}

/// Interior tiles of a contiguous gold/wood patch can be gathered after its
/// exposed face is depleted. Separate patches must each have a reachable face.
fn groups_accessible(
    w: &WalkMap,
    dist: &[i32],
    nodes: &[MapEntityPlacement],
    registry: &ContentRegistry,
) -> bool {
    let mut rest: BTreeMap<_, _> = nodes.iter().map(|p| ((p.tile_x, p.tile_y), p)).collect();
    while let Some((point, first)) = rest.pop_first() {
        let kind = resource_kind(first, registry);
        let mut reachable = access(w, dist, first, registry);
        if registry
            .placed_entity(&first.def_id)
            .footprint
            .blocks_movement
        {
            let mut pending = vec![point];
            while let Some((x, y)) = pending.pop() {
                for (dx, dy) in CARDINAL {
                    let q = (x + dx, y + dy);
                    if let Some(&p) = rest.get(&q)
                        && resource_kind(p, registry) == kind
                    {
                        reachable |= access(w, dist, p, registry);
                        rest.remove(&q);
                        pending.push(q);
                    }
                }
            }
        }
        if !reachable {
            return false;
        }
    }
    true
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
        actual[w.index((p.tile_x, p.tile_y))] = Some(p.def_id.as_str());
    }
    let present =
        |p: &MapEntityPlacement| actual[w.index((p.tile_x, p.tile_y))] == Some(p.def_id.as_str());
    let per_cell = spawns.len() / layout.cells as usize;
    for (seat, &root) in spawns.iter().enumerate() {
        let dist = w.distances(root);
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
                .filter(|(s, _)| s.kind != SkeletonSiteKind::Start)
            {
                let reached = if nodes.is_empty() {
                    let (x, y) = site.point;
                    // The target itself, or an adjacent interaction tile.
                    std::iter::once((0, 0)).chain(CARDINAL).any(|(dx, dy)| {
                        let q = (x + dx, y + dy);
                        w.open_at(q) && dist[w.index(q)] != i32::MAX
                    })
                } else {
                    nodes.iter().all(&present) && groups_accessible(&w, &dist, nodes, registry)
                };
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
        let mut counts = BTreeMap::new();
        for p in nodes.iter().filter(|p| present(p)) {
            *counts.entry(resource_kind(p, registry)).or_insert(0) += 1;
        }
        let mut required = BTreeMap::new();
        for p in super::super::resources::STANDARD {
            *required.entry(p.id).or_insert(0) += p.count;
        }
        report.starting_resources &=
            counts == required && groups_accessible(&w, &dist, nodes, registry);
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
