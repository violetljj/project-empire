//! Certify town exits, harvest faces and walkable components. An isolated district first tries a single tree opening, then a three-tile-wide least-cost corridor.
mod grading;
use super::*;
use grading::grade;
use std::{cmp::Reverse, collections::BinaryHeap};

#[derive(Clone)]
struct Destination {
    name: String,
    access: Vec<i32>,
    pocket: bool,
}
impl Destination {
    fn new(name: impl Into<String>, access: Vec<i32>) -> Self {
        Self {
            name: name.into(),
            access,
            pocket: false,
        }
    }
}
fn pockets(b: &Board, seen: &Grid<bool>) -> Vec<Destination> {
    let mut visited = seen.clone();
    let mut out = vec![];
    for i in 0..seen.len() {
        if visited[i] || !b.walkable(i) {
            continue;
        }
        let mut access = vec![i];
        visited[i] = true;
        let mut k = 0;
        while k < access.len() {
            let t = access[k];
            k += 1;
            for n in b.neighbors(t) {
                if !visited[n] && b.walkable(n) && (b.elevation[n] - b.elevation[t]).abs() <= 1 {
                    visited[n] = true;
                    access.push(n);
                }
            }
        }
        out.push(Destination {
            name: "isolated ground".into(),
            access,
            pocket: true,
        });
    }
    out
}
fn open_glades(b: &mut Board, missing: &[Destination], reached: &Grid<bool>) -> bool {
    let mut openings = vec![];
    for p in missing {
        if !p.pocket {
            return false;
        }
        let tree = p.access.iter().find_map(|&t| {
            b.neighbors(t).find(|&n| {
                b.woodland[n] != 0
                    && b.blocked[n]
                    && !b.protected[n]
                    && (b.elevation[n] - b.elevation[t]).abs() <= 1
                    && b.neighbors(n)
                        .any(|j| reached[j] && (b.elevation[j] - b.elevation[n]).abs() <= 1)
            })
        });
        if let Some(i) = tree {
            openings.push(i);
        } else {
            return false;
        }
    }
    for i in openings {
        b.clear(i % b.w, i / b.w);
    }
    true
}
fn destinations(b: &Board) -> Result<Vec<Destination>, MapError> {
    let w = b.w;
    let mut out = vec![];
    for s in &b.starts {
        let t = s.tile_y * w + s.tile_x;
        out.push(Destination::new(
            format!("TC {}", s.player_index),
            vec![t + 3 * w],
        ));
        let mut exits = vec![];
        for d in -2..2 {
            exits.extend([t - 3 * w + d, t + 2 * w + d, t + d * w - 3, t + d * w + 2]);
        }
        out.push(Destination::new(
            format!("TC perimeter {}", s.player_index),
            exits,
        ));
    }
    let mut resource = Grid::new(w * b.h, None);
    for p in &b.placements {
        let i = p.tile_y * w + p.tile_x;
        if !b.protected[i] || !b.occupied[i] {
            continue;
        }
        if !b.blocked[i] {
            out.push(Destination::new(&p.def_id, vec![i]));
            continue;
        }
        let def = b.registry.placed_entity(&p.def_id);
        if let Some(node) = &def.resource_node
            && def.gather_rate_multiplier_pct == 100
        {
            resource[i] = Some(node.resource_type.as_str());
            continue;
        }
        let (fw, fh) = (def.footprint.tiles_x, def.footprint.tiles_y);
        let mut access = vec![];
        for dx in 0..fw {
            if p.tile_y > 0 {
                access.push(i + dx - w);
            }
            if p.tile_y + fh < b.h {
                access.push(i + dx + fh * w);
            }
        }
        for dy in 0..fh {
            if p.tile_x > 0 {
                access.push(i + dy * w - 1);
            }
            if p.tile_x + fw < w {
                access.push(i + dy * w + fw);
            }
        }
        access.retain(|&n| !b.protected[n] || !b.blocked[n]);
        out.push(Destination::new(&p.def_id, access));
    }
    for p in &b.placements {
        let first = p.tile_y * w + p.tile_x;
        let Some(kind) = resource[first].take() else {
            continue;
        };
        let mut cluster = vec![first];
        let mut access = vec![];
        let mut k = 0;
        while k < cluster.len() {
            let i = cluster[k];
            k += 1;
            for n in b.neighbors(i) {
                if !b.protected[n] || !b.blocked[n] {
                    access.push(n);
                }
                if resource[n] == Some(kind) {
                    resource[n] = None;
                    cluster.push(n);
                }
            }
        }
        if access.is_empty() {
            return Err(MapError::Layout(format!(
                "no harvest face for {kind} at {first}"
            )));
        }
        out.push(Destination::new(kind, access));
    }
    Ok(out)
}
fn brush(i: i32, w: i32) -> impl Iterator<Item = i32> {
    (-1..=1).flat_map(move |y| (-1..=1).map(move |x| i + y * w + x))
}
struct Paths {
    original: Grid<i32>,
    dig: Grid<i32>,
    roughness: Grid<i32>,
    distance: Grid<i32>,
    parents: Grid<i32>,
}
type Frontier = BinaryHeap<Reverse<(i32, i32)>>;
impl Paths {
    fn survey(b: &Board, seen: &Grid<bool>) -> Self {
        let (w, h, n) = (b.w, b.h, b.w * b.h);
        let original = b.elevation.clone();
        let mut dig = Grid::new(n, -1);
        let mut roughness = Grid::new(n, 0);
        for y in 1..h - 1 {
            for x in 1..w - 1 {
                let i = y * w + x;
                roughness[i] = ((((x >> 2) * 73) ^ ((y >> 2) * 219) ^ b.seed as i32) >> 1) & 3;
                let mut hard = false;
                let mut cost = 0;
                for t in brush(i, w) {
                    if b.protected[t] && b.blocked[t] {
                        hard = true;
                    } else if b.terrain[t] == DeepWater && !b.bridge_deck[t] {
                        if b.template.biome == "riverlands" {
                            hard = true;
                        } else {
                            cost += 32768;
                        }
                    } else if b.blocked[t] {
                        cost += 90;
                    }
                }
                if !hard {
                    dig[i] = cost;
                }
            }
        }
        let mut distance = Grid::new(n, i32::MAX);
        let mut parents = Grid::new(n, -1);
        let mut q = Frontier::new();
        for i in 0..n {
            if seen[i] {
                distance[i] = 0;
                if b.neighbors(i).any(|j| !seen[j]) {
                    q.push(Reverse((0, i)));
                }
            }
        }
        while let Some(Reverse((cost, i))) = q.pop() {
            if cost != distance[i] {
                continue;
            }
            for t in b.neighbors(i) {
                if seen[t] || b.protected[t] && b.blocked[t] {
                    continue;
                }
                let slope = (original[i] - original[t]).abs();
                let cutting = !b.walkable(t) || slope > 1;
                if cutting && (dig[t] < 0 || slope > 1 && dig[i] < 0) {
                    continue;
                }
                let next = cost
                    + 5
                    + roughness[t]
                    + if cutting {
                        25 + dig[t] + 0.max(slope - 1) * 32
                    } else {
                        0
                    };
                if next < distance[t] {
                    distance[t] = next;
                    parents[t] = i;
                    q.push(Reverse((next, t)));
                }
            }
        }
        Self {
            original,
            dig,
            roughness,
            distance,
            parents,
        }
    }
    fn apron(&self, b: &Board) -> (Grid<i32>, Grid<i32>) {
        let dist = &self.distance;
        let mut costs = dist.clone();
        let mut parents = Grid::new(dist.len(), -1);
        let mut q = Frontier::new();
        let usable = |i| (!b.protected[i] || !b.blocked[i]) && b.terrain[i] != DeepWater;
        for i in 0..dist.len() {
            if dist[i] != i32::MAX && b.neighbors(i).any(|n| dist[n] == i32::MAX && usable(n)) {
                q.push(Reverse((dist[i], i)));
            }
        }
        while let Some(Reverse((cost, i))) = q.pop() {
            if cost != costs[i] {
                continue;
            }
            for n in b.neighbors(i) {
                if dist[n] != i32::MAX || !usable(n) {
                    continue;
                }
                let climb = 0.max((self.original[n] - self.original[i]).abs() - 1);
                let next = cost + 5 + self.roughness[n] + 90 * i32::from(b.blocked[n]) + 32 * climb;
                if next < costs[n] {
                    costs[n] = next;
                    parents[n] = i;
                    q.push(Reverse((next, n)));
                }
            }
        }
        (costs, parents)
    }
    fn trace(&self, b: &Board, missing: &[Destination]) -> Result<Grid<bool>, MapError> {
        let w = b.w;
        let mut roads = Grid::new(w * b.h, false);
        let mut apron = None;
        let paint = |r: &mut Grid<bool>, i| {
            for t in brush(i, w) {
                r[t] = true;
            }
        };
        let approach = |r: &mut Grid<bool>, i| {
            r[i] = true;
            for n in b.neighbors(i) {
                if !b.protected[n] && b.terrain[n] != DeepWater {
                    r[n] = true;
                }
            }
        };
        for target in missing {
            let (mut last, mut face, mut best) = (-1, -1, i32::MAX);
            for &i in &target.access {
                if !(0..self.distance.len()).contains(&i) {
                    continue;
                }
                if self.distance[i] < best {
                    best = self.distance[i];
                    last = i;
                    face = -1;
                }
                let (x, y) = (i % w, i / w);
                for by in 1.max(y - 1)..=(b.h - 2).min(y + 1) {
                    for bx in 1.max(x - 1)..=(w - 2).min(x + 1) {
                        let n = by * w + bx;
                        if self.dig[n] < 0 || self.distance[n] == i32::MAX {
                            continue;
                        }
                        let cost = self.distance[n] + 25 + self.dig[n];
                        if cost < best {
                            best = cost;
                            last = n;
                            face = n;
                        }
                    }
                }
            }
            if last < 0 && target.pocket {
                let (costs, parents) = apron.get_or_insert_with(|| self.apron(b));
                for &n in &target.access {
                    if costs[n] < best {
                        best = costs[n];
                        last = n;
                    }
                }
                while last >= 0 && parents[last] >= 0 {
                    let from = parents[last];
                    if !b.walkable(last) {
                        approach(&mut roads, last);
                    }
                    if (self.original[last] - self.original[from]).abs() > 1 {
                        approach(&mut roads, last);
                        approach(&mut roads, from);
                    }
                    last = from;
                }
            }
            if last < 0 {
                return Err(MapError::Layout(format!("cannot connect {}", target.name)));
            }
            if face >= 0 {
                paint(&mut roads, face);
            }
            while self.parents[last] >= 0 {
                let from = self.parents[last];
                if !b.walkable(last) {
                    paint(&mut roads, last);
                }
                if (self.original[last] - self.original[from]).abs() > 1 {
                    paint(&mut roads, last);
                    paint(&mut roads, from);
                }
                last = from;
            }
        }
        Ok(roads)
    }
}
pub(super) fn ensure_connectivity(b: &mut Board) -> Result<(), MapError> {
    if b.template.biome == "archipelago" {
        return archipelago::certify_archipelago(b);
    }
    let targets = destinations(b)?;
    let root = targets[0].access[0];
    let seen = b.reachable(root);
    if !seen[root] {
        return Err(MapError::Layout("blocked starting spawn".into()));
    }
    let mut missing: Vec<_> = targets
        .iter()
        .filter(|t| {
            !t.access
                .iter()
                .any(|&i| (0..seen.len()).contains(&i) && seen[i])
        })
        .cloned()
        .collect();
    missing.extend(pockets(b, &seen));
    if missing.is_empty() {
        return bridges::certify_bridges(b, &seen);
    }
    if open_glades(b, &missing, &seen) {
        return if b.bridges.is_empty() {
            bridges::certify_bridges(b, &seen)
        } else {
            bridges::certify_bridges(b, &b.reachable(root))
        };
    }
    let paths = Paths::survey(b, &seen);
    let roads = paths.trace(b, &missing)?;
    let (w, n) = (b.w, roads.len());
    for i in 0..n {
        if !roads[i] || b.protected[i] {
            continue;
        }
        if b.blocked[i] {
            if b.woodland[i] != 0 {
                b.terrain[i] = Dirt;
            }
            b.clear(i % w, i / w);
        }
        b.woodland[i] = 0;
        if b.terrain[i] == DeepWater && !b.bridge_deck[i] {
            b.terrain[i] = ShallowWater;
        }
    }
    let steep =
        |i, j| roads[j] && b.walkable(j) && (paths.original[i] - paths.original[j]).abs() > 1;
    if (0..n).any(|i| {
        roads[i] && b.walkable(i) && (i % w > 0 && steep(i, i - 1) || i >= w && steep(i, i - w))
    }) {
        grade(b, &roads, &paths.original);
    }
    let checked = b.reachable(root);
    bridges::certify_bridges(b, &checked)?;
    if let Some(t) = targets
        .iter()
        .find(|t| !t.access.iter().any(|&i| (0..n).contains(&i) && checked[i]))
    {
        return Err(MapError::Invariant(format!(
            "road verification failed for {}",
            t.name
        )));
    }
    if let Some(i) = (0..n).find(|&i| !checked[i] && b.walkable(i)) {
        return Err(MapError::Invariant(format!(
            "road left isolated ground at {i}"
        )));
    }
    Ok(())
}
