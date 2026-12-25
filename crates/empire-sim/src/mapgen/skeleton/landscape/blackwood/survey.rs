//! Survey the valley floor before the final slopes and trees are written.
//! Only the mouth, saddle and destination are fixed. The two bypasses must
//! turn beyond the headlands, not double back through the main gate.
use super::{Board, Grid, Layout, Line, MapError, Point, SeededRng, ribbon, squared};
use std::{cmp::Reverse, collections::BinaryHeap};

struct Survey {
    size: i32,
    cost: Grid<i32>,
}

impl Survey {
    fn index(&self, p: Point) -> i32 {
        p.1 * self.size + p.0
    }

    fn leg(&self, a: Point, z: Point, path: &mut Vec<Point>) -> Result<(), MapError> {
        let n = self.size;
        let mut dist = Grid::new(n * n, i32::MAX);
        let mut via = Grid::new(n * n, -1);
        let start = self.index(a);
        let goal = self.index(z);
        dist[start] = 0;
        let mut queue = BinaryHeap::from([Reverse((0, 0, start))]);
        while let Some(Reverse((_, cost, i))) = queue.pop() {
            if cost != dist[i] {
                continue;
            }
            if i == goal {
                let cut = path.len();
                let mut j = goal;
                while j != start {
                    path.push((j % n, j / n));
                    j = via[j];
                }
                path[cut..].reverse();
                return Ok(());
            }
            for dy in -1..=1 {
                for dx in -1..=1 {
                    let (x, y) = (i % n + dx, i / n + dy);
                    if !(0..n).contains(&x) || !(0..n).contains(&y) {
                        continue;
                    }
                    let j = y * n + x;
                    if self.cost[j] < 0 || self.cost[i + dx] < 0 || self.cost[i + dy * n] < 0 {
                        continue;
                    }
                    let step = if dx * dy == 0 { 10 } else { 14 };
                    // A slightly higher bench beats a hairpin that doubles
                    // back along the same ravine.
                    let q = super::super::raster::near_segment((x, y), a, z);
                    let deviation = squared((x, y), q) / 4;
                    let next = cost + step + self.cost[j] + deviation;
                    if next < dist[j] {
                        dist[j] = next;
                        via[j] = i;
                        let estimate = 10 * (x - z.0).abs().max((y - z.1).abs());
                        queue.push(Reverse((next + estimate, next, j)));
                    }
                }
            }
        }
        Err(MapError::Layout(format!(
            "no valley between {a:?} and {z:?}"
        )))
    }

    // A saddle is an area, not a prescribed point to force through a crag.
    fn saddle(&self, centre: Point, reach: i32) -> Result<Point, MapError> {
        let mut best = None;
        ribbon(self.size, centre, centre, reach * 2, |i| {
            if self.cost[i] >= 0 {
                let p = (i % self.size, i / self.size);
                let score = self.cost[i] * 2 + squared(centre, p);
                if best.is_none_or(|(s, _)| score < s) {
                    best = Some((score, p));
                }
            }
        });
        best.map(|(_, p)| p)
            .ok_or_else(|| MapError::Layout(format!("no saddle at {centre:?}")))
    }
}

pub(super) fn chart(
    b: &Board,
    layout: &mut Layout,
    gate: Point,
    depth: &Grid<i32>,
    heights: &Grid<i32>,
    rng: &mut SeededRng,
) -> Result<(), MapError> {
    let n = b.w;
    let mut survey = Survey {
        size: n,
        cost: Grid::new(n * n, 0),
    };
    for i in 0..n * n {
        survey.cost[i] = if b.terrain[i] == empire_contracts::generated::TerrainType::Rock {
            -1
        } else {
            (heights[i] - 1) * 3 + ((depth[i] + 42).max(0) / 6).min(20)
        };
    }
    // Give the formation its full turning radius wherever possible.
    for i in 0..n * n {
        if survey.cost[i] < 0 {
            for j in b.neighbors(i) {
                if survey.cost[j] >= 0 {
                    survey.cost[j] += 60;
                }
            }
        }
    }
    let scale = |u: i32| u * n / 1000;
    let bend = rng.next_int(35, 62) * if rng.next_int(0, 1) == 1 { 1 } else { -1 };
    for line in layout
        .lines
        .iter_mut()
        .filter(|l| l.cell == 0 && matches!(l.kind, Line::Road | Line::Trail))
    {
        let start = line.gaps.first().map_or(line.points[0], |g| g.centre);
        let end = *line.points.last().expect("resolved line");
        let mut path = vec![start];
        let stops = if line.kind == Line::Road {
            let bend = survey.saddle((scale(273 + bend), scale(273 - bend)), scale(32))?;
            vec![bend, gate, end]
        } else {
            let west = start.0 < start.1;
            let flank = |u, v| {
                if west {
                    (scale(v), scale(u))
                } else {
                    (scale(u), scale(v))
                }
            };
            let turn = survey.saddle(flank(597, 212), scale(62))?;
            vec![turn, end]
        };
        for z in stops {
            let a = *path.last().expect("non-empty survey");
            survey.leg(a, z, &mut path)?;
        }
        // Collapse straight runs so the common access/road rasteriser sees
        // only genuine changes of bearing.
        let mut course = Vec::<Point>::new();
        for p in path {
            if let [.., a, z] = course.as_slice()
                && (p.0 - z.0, p.1 - z.1) == (z.0 - a.0, z.1 - a.1)
            {
                course.pop();
            }
            course.push(p);
        }
        line.points = course;
    }
    for i in 0..layout.lines.len() {
        let line = &layout.lines[i];
        if line.cell == 1
            && matches!(line.kind, Line::Road | Line::Trail)
            && let Some(base) = layout.lines.iter().find(|l| l.id == line.id && l.cell == 0)
        {
            layout.lines[i].points = base
                .points
                .iter()
                .map(|&(x, y)| (n - 1 - x, n - 1 - y))
                .collect();
        }
    }
    Ok(())
}
