use super::super::layout::{Layout, Region};
use super::raster::{Point, near_segment, ribbon, squared};
use super::{Board, Grid, Landscape, MapError};
use empire_contracts::generated::{
    SkeletonGapKind, SkeletonLineKind as LineKind, SkeletonRegionKind as RegionKind,
    SkeletonSiteKind as SiteKind, TerrainType::DeepWater,
};
use std::{cmp::Reverse, collections::BinaryHeap};

fn route(kind: LineKind) -> bool {
    matches!(kind, LineKind::Road | LineKind::Trail)
}

fn nearest(p: Point, points: &[Point]) -> Point {
    points
        .windows(2)
        .map(|edge| near_segment(p, edge[0], edge[1]))
        .min_by_key(|&q| squared(p, q))
        .unwrap_or(p)
}

impl Landscape {
    fn travel(&self, b: &Board, i: i32) -> bool {
        !self.wall[i] && !self.ridge[i] && (b.terrain[i] != DeepWater || b.bridge_deck[i])
    }

    fn mark(&mut self, b: &Board, a: Point, z: Point, width: i32) {
        ribbon(b.w, a, z, width, |i| {
            if self.travel(b, i) {
                self.roads[i] = true;
                self.claimed[i] = true;
            }
        });
    }

    fn road_anchor(&self, b: &Board, proposed: Point) -> Point {
        let tile = proposed.1 * b.w + proposed.0;
        if self.roads[tile] {
            return proposed;
        }
        // A crest can force the surveyed route away from its drawn centreline.
        // Access paths must meet that real route, including on the far bank.
        (0..b.w * b.h)
            .filter(|&i| self.roads[i])
            .map(|i| (i % b.w, i / b.w))
            .min_by_key(|&p| (squared(proposed, p), self.orbit[p.1 * b.w + p.0]))
            .unwrap_or(proposed)
    }

    fn connect(&mut self, b: &Board, a: Point, z: Point, width: i32) -> Result<(), MapError> {
        let (start, goal) = (a.1 * b.w + a.0, z.1 * b.w + z.0);
        let mut clear = true;
        ribbon(b.w, a, z, 2, |i| {
            clear &= self.travel(b, i)
                && b.neighbors(i)
                    .all(|n| !self.travel(b, n) || (b.elevation[n] - b.elevation[i]).abs() <= 1);
        });
        if clear {
            self.mark(b, a, z, width);
            return Ok(());
        }
        // Keep to the authored stroke as closely as the cliffs and crossings allow.
        let mut best = Grid::new(b.w * b.h, i32::MAX);
        let mut parent = Grid::new(b.w * b.h, -1);
        let mut queue = BinaryHeap::from([Reverse((0, 0, start))]);
        best[start] = 0;
        while let Some(Reverse((_, cost, i))) = queue.pop() {
            if i == goal {
                let mut tile = goal;
                while tile != start {
                    let next = parent[tile];
                    self.mark(b, (tile % b.w, tile / b.w), (next % b.w, next / b.w), width);
                    tile = next;
                }
                return Ok(());
            }
            if cost != best[i] {
                continue;
            }
            for n in b.neighbors(i) {
                let slope = (b.elevation[i] - b.elevation[n]).abs();
                if slope > 1 || !self.travel(b, n) {
                    continue;
                }
                let p = (n % b.w, n / b.w);
                let deviation = squared(near_segment(p, a, z), p).isqrt();
                let next = cost + 8 + slope * 2 + deviation.min(20);
                if next < best[n] {
                    best[n] = next;
                    parent[n] = i;
                    let estimate = 8 * ((p.0 - z.0).abs() + (p.1 - z.1).abs());
                    queue.push(Reverse((next + estimate, next, n)));
                }
            }
        }
        Err(MapError::Layout(format!(
            "no authored ground route from {a:?} to {z:?}"
        )))
    }

    pub(super) fn reserve_routes(
        &mut self,
        b: &mut Board,
        layout: &Layout,
    ) -> Result<(), MapError> {
        let mut trails = vec![];
        for line in layout.lines.iter().filter(|l| route(l.kind)) {
            let mut points = line.points.clone();
            for opening in line
                .gaps
                .iter()
                .filter(|g| g.kind == SkeletonGapKind::Opening)
            {
                let last = points.len() - 1;
                let end = if squared(opening.centre, points[0])
                    <= squared(opening.centre, points[last])
                {
                    0
                } else {
                    last
                };
                points[end] = opening.centre;
            }
            for edge in points.windows(2) {
                self.connect(b, edge[0], edge[1], line.width)?;
            }
            trails.push((line.cell, points));
        }
        for home in layout.regions.iter().filter(|r| r.kind == RegionKind::Home) {
            self.connect_home(b, home, &trails)?;
        }
        // Endpoint pockets on opposite surfaces must actually meet the central meadow.
        // Only extend into the nearest region when it is within walking distance of that end.
        for (_, points) in &trails {
            let end = *points.last().expect("at least two points");
            if let Some(hub) = layout
                .regions
                .iter()
                .filter(|r| r.kind == RegionKind::Midfield)
                .min_by_key(|r| squared(r.centre, end))
                && !hub.contains(end)
                && squared(hub.centre, end) <= (hub.radius + b.w / 5).pow(2)
            {
                let edge = disk_edge(hub.centre, end, hub.radius.saturating_sub(2));
                self.connect(b, end, edge, 2)?;
            }
        }
        // One access spur for each dealt pocket. It stops inside the clearing but
        // outside its centre, leaving room for the mine footprint and harvesting faces.
        for (point, radius, cell) in layout
            .sites
            .iter()
            .filter(|s| {
                !matches!(
                    s.kind,
                    SiteKind::Start | SiteKind::Pass | SiteKind::Ford | SiteKind::Harbour
                )
            })
            .map(|s| (s.point, s.radius, s.cell))
            .chain(
                layout
                    .regions
                    .iter()
                    .filter(|r| r.kind == RegionKind::Clearing)
                    .map(|r| (r.centre, r.radius, r.cell)),
            )
        {
            if layout.regions.iter().any(|r| {
                matches!(r.kind, RegionKind::Home | RegionKind::Midfield) && r.contains(point)
            }) {
                continue;
            }
            let Some(anchor) = trails
                .iter()
                .filter(|(c, _)| *c == cell)
                .map(|(_, p)| nearest(point, p))
                .min_by_key(|&p| squared(point, p))
            else {
                continue;
            };
            let anchor = self.road_anchor(b, anchor);
            let access = disk_edge(point, anchor, radius.saturating_sub(1));
            self.connect(b, access, anchor, 2)?;
        }
        for i in 0..b.w * b.h {
            if self.roads[i] {
                b.reserved[i] = true;
            }
        }
        Ok(())
    }

    fn connect_home(
        &mut self,
        b: &Board,
        home: &Region,
        trails: &[(i32, Vec<Point>)],
    ) -> Result<(), MapError> {
        let mut anchors = vec![];
        for (_, points) in trails.iter().filter(|(cell, _)| *cell == home.cell) {
            let mut best: Option<(i32, Point)> = None;
            for pair in points.windows(2) {
                // Consider tile centres beyond the home, not just the path's vertices.
                let steps = (pair[0].0 - pair[1].0)
                    .abs()
                    .max((pair[0].1 - pair[1].1).abs())
                    .max(1);
                for step in 0..=steps {
                    let component = |a: i32, z: i32| {
                        a + (z - a).signum() * (((z - a).abs() * step + steps / 2) / steps)
                    };
                    let p = (
                        component(pair[0].0, pair[1].0),
                        component(pair[0].1, pair[1].1),
                    );
                    let d = squared(p, home.centre);
                    if !home.contains(p)
                        && d >= (home.radius + 4).pow(2)
                        && best.is_none_or(|(score, _)| d < score)
                    {
                        best = Some((d, p));
                    }
                }
            }
            if let Some(a) = best {
                anchors.push(a);
            }
        }
        anchors.sort_by_key(|(d, _)| *d);
        for (_, anchor) in anchors.into_iter().take(home.exits as usize) {
            // The whole home is clear. Reserve an approach from its core to the chosen line.
            let anchor = self.road_anchor(b, anchor);
            self.connect(b, disk_edge(home.centre, anchor, 4), anchor, 2)?;
        }
        Ok(())
    }
}

fn disk_edge(centre: Point, towards: Point, radius: i32) -> Point {
    let radius = radius.max(0);
    let distance = squared(centre, towards).isqrt();
    if distance <= radius {
        return towards;
    }
    let component =
        |delta: i32| delta.signum() * ((delta.abs() * radius + distance / 2) / distance);
    (
        centre.0 + component(towards.0 - centre.0),
        centre.1 + component(towards.1 - centre.1),
    )
}
