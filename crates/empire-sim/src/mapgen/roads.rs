//! Route the imperial carriageway through passable two-tile approaches. The survey preserves TS A* priority and last-in ties, including its cross-track penalty.
use super::*;
use std::collections::BTreeMap;

pub(super) fn paint_road_tile(b: &mut Board, i: i32) {
    b.reserved[i] = true;
    b.woodland[i] = 0;
    if !matches!(b.terrain[i], DeepWater | ShallowWater) {
        b.terrain[i] = Dirt;
    }
}
pub(super) fn prepare_tiny_forest_roads(b: &mut Board) -> bool {
    if b.template.id != "black_forest_maze"
        || !starts::needs_forest_banks(b.w, b.h, b.starts.len() as i32)
    {
        return false;
    }
    let (w, h) = (b.w, b.h);
    let west = b
        .starts
        .iter()
        .map(|s| s.tile_x)
        .min()
        .expect("at least two starts")
        + 5;
    let east = b
        .starts
        .iter()
        .map(|s| s.tile_x)
        .max()
        .expect("at least two starts")
        - 5;
    let lay = |b: &mut Board, x, y| {
        let i = y * w + x;
        let ford = matches!(b.terrain[i], DeepWater | ShallowWater);
        b.reserved[i] = true;
        b.woodland[i] = 0;
        b.terrain[i] = if ford { ShallowWater } else { Dirt };
        b.elevation[i] = i32::from(!ford);
    };
    for y in 0..h {
        lay(b, west, y);
        lay(b, east, y);
    }
    for s in b.starts.clone() {
        let lane = if s.tile_x < west { west } else { east };
        for x in lane.min(s.tile_x)..=lane.max(s.tile_x) {
            lay(b, x, s.tile_y + 3);
        }
    }
    let mid = h >> 1;
    let mut best = mid;
    let mut best_cost = i32::MAX;
    for center in mid - 2..=mid + 2 {
        let mut cost = (center - mid).abs();
        for y in center - 1..=center + 1 {
            for x in west + 1..east {
                if matches!(b.terrain[y * w + x], DeepWater | ShallowWater) {
                    cost += 4;
                }
            }
        }
        if cost < best_cost {
            best_cost = cost;
            best = center;
        }
    }
    for y in best - 1..=best + 1 {
        for x in west + 1..east {
            lay(b, x, y);
        }
    }
    true
}
struct Survey {
    cost: Grid<i32>,
    wide: Grid<bool>,
    built: Grid<bool>,
    visits: Grid<i32>,
    distance: Grid<i32>,
    previous: Grid<i32>,
    run: i32,
}
impl Survey {
    fn new(b: &Board) -> Self {
        let n = b.w * b.h;
        let mut s = Self {
            cost: Grid::new(n, 0),
            wide: Grid::new(n, false),
            built: Grid::new(n, false),
            visits: Grid::new(n, 0),
            distance: Grid::new(n, 0),
            previous: Grid::new(n, 0),
            run: 0,
        };
        for i in (0..n).rev() {
            if !b.walkable(i) || b.occupied[i] {
                continue;
            }
            s.cost[i] = if b.bridge_deck[i] {
                3
            } else {
                4 + 3 * i32::from(b.woodland[i] != 0)
                    + if b.terrain[i] == ShallowWater {
                        if b.template.biome == "desert" { 24 } else { 5 }
                    } else {
                        0
                    }
            };
            let (r, d, k) = (i + 1, i + b.w, i + b.w + 1);
            if k >= n || i % b.w == b.w - 1 {
                continue;
            }
            s.wide[i] = s.cost[r] > 0
                && s.cost[d] > 0
                && s.cost[k] > 0
                && (b.elevation[r] - b.elevation[i]).abs() <= 1
                && (b.elevation[d] - b.elevation[i]).abs() <= 1
                && (b.elevation[k] - b.elevation[r]).abs() <= 1
                && (b.elevation[k] - b.elevation[d]).abs() <= 1;
        }
        s
    }
    fn dry_anchor(&self, b: &Board, x: i32, y: i32) -> Result<i32, MapError> {
        for radius in 0..b.w.max(b.h) {
            let mut best = None;
            let mut score = i32::MAX;
            for dy in -radius..=radius {
                let ty = y + dy;
                if ty < 0 || ty >= b.h {
                    continue;
                }
                let step = if dy.abs() == radius {
                    1
                } else {
                    1.max(2 * radius)
                };
                for dx in (-radius..=radius).step_by(step as usize) {
                    let tx = x + dx;
                    if tx < 0 || tx >= b.w {
                        continue;
                    }
                    let i = ty * b.w + tx;
                    let d = dx * dx + dy * dy;
                    if d < score
                        && self.wide[i]
                        && !matches!(b.terrain[i], DeepWater | ShallowWater)
                    {
                        best = Some(i);
                        score = d;
                    }
                }
            }
            if let Some(i) = best {
                return Ok(i);
            }
        }
        Err(MapError::Layout("no dry road approach".into()))
    }
    fn paint(&mut self, b: &mut Board, i: i32) {
        if self.built[i] {
            return;
        }
        self.built[i] = true;
        paint_road_tile(b, i);
    }
    fn connect(&mut self, b: &mut Board, from: i32, to: i32, third: bool) -> Result<(), MapError> {
        let w = b.w;
        let n = w * b.h;
        let (tx, ty) = (to % w, to / w);
        let (dx, dy) = (tx - from % w, ty - from / w);
        let span = 1.max(dx.abs()).max(dy.abs());
        self.run += 1;
        self.visits[from] = self.run;
        self.distance[from] = 0;
        // The oracle pops the last inserted tile at equal A* priority.
        let mut buckets = BTreeMap::from([(6 * (dx.abs() + dy.abs()), vec![from])]);
        while let Some(mut entry) = buckets.first_entry() {
            let rank = *entry.key();
            let i = entry.get_mut().pop().expect("non-empty bucket");
            if entry.get().is_empty() {
                entry.remove();
            }
            if i == to {
                let mut t = to;
                loop {
                    self.paint(b, t);
                    if self.wide[t] {
                        for n in [t + 1, t + w, t + w + 1] {
                            self.paint(b, n);
                        }
                        if third {
                            for side in [if t % w + 2 < w { t + 2 } else { -1 }, t + 2 * w] {
                                if (0..n).contains(&side)
                                    && self.cost[side] != 0
                                    && !b.occupied[side]
                                {
                                    self.paint(b, side);
                                }
                            }
                        }
                    }
                    if t == from {
                        return Ok(());
                    }
                    t = self.previous[t];
                }
            }
            let (x, y) = (i % w, i / w);
            let g = self.distance[i];
            if g + 6 * ((tx - x).abs() + (ty - y).abs()) != rank {
                continue;
            }
            for next in b.neighbors(i) {
                let (nx, ny) = (next % w, next / w);
                let slope = (b.elevation[next] - b.elevation[i]).abs();
                if self.cost[next] == 0 || slope > 1 {
                    continue;
                }
                let offline = ((nx - tx) * dy - (ny - ty) * dx).abs();
                let movement = if self.built[next] {
                    3
                } else {
                    self.cost[next] + if self.wide[next] { 0 } else { 12 }
                };
                let distance = g + movement + 2 * slope + 4.min(offline / span);
                if self.visits[next] == self.run && self.distance[next] <= distance {
                    continue;
                }
                self.visits[next] = self.run;
                self.distance[next] = distance;
                self.previous[next] = i;
                buckets
                    .entry(distance + 6 * ((tx - nx).abs() + (ty - ny).abs()))
                    .or_default()
                    .push(next);
            }
        }
        Err(MapError::Layout("isolated road stop".into()))
    }
    fn attach(&mut self, b: &mut Board, entrances: &[i32]) -> Result<(), MapError> {
        let doors: Vec<i32> = entrances
            .iter()
            .copied()
            .filter(|&i| (0..self.cost.len()).contains(&i) && self.cost[i] > 0 && !b.occupied[i])
            .collect();
        if doors.is_empty() {
            return Err(MapError::Layout("no entrance to the imperial road".into()));
        }
        let w = b.w;
        let x0 = doors.iter().map(|i| i % w).min().unwrap();
        let x1 = doors.iter().map(|i| i % w).max().unwrap();
        let y0 = doors.iter().map(|i| i / w).min().unwrap();
        let y1 = doors.iter().map(|i| i / w).max().unwrap();
        let mut score = i32::MAX;
        let (mut best, mut trunk) = (-1, -1);
        let mut r = 0;
        while r * r <= score {
            for y in (y0 - r).max(0)..=(y1 + r).min(b.h - 1) {
                let step = if r == 0 || y == y0 - r || y == y1 + r {
                    1
                } else {
                    x1 - x0 + 2 * r
                };
                for x in ((x0 - r)..=x1 + r).step_by(step as usize) {
                    if x < 0 || x >= w || !self.built[y * w + x] {
                        continue;
                    }
                    for &door in &doors {
                        let d = (door % w - x).pow(2) + (door / w - y).pow(2);
                        if d < score {
                            score = d;
                            best = door;
                            trunk = y * w + x;
                        }
                    }
                }
            }
            r += 1;
        }
        self.connect(
            b,
            best,
            trunk,
            b.template.id == "black_forest_maze" && !extreme::is_compact_black_forest(b),
        )
    }
}
pub(super) fn lay_imperial_roads(b: &mut Board) -> Result<(), MapError> {
    let (w, h) = (b.w, b.h);
    let (cx, cy) = (w / 2, h / 2);
    let mut s = Survey::new(b);
    let point = |s: &Survey, b: &Board, deg, r| {
        s.dry_anchor(
            b,
            cx + w * r * cos_deg_milli(deg) / 100000,
            cy + h * r * sin_deg_milli(deg) / 100000,
        )
    };
    let crown = b.template.id == "imperial_crown";
    let alpine = b.template.id == "frostspine_highlands";
    let forest = b.template.id == "black_forest_maze";
    let phase = ((b.seed as u32) % 360) as i32;
    let hub = s.dry_anchor(b, cx, cy)?;
    if cultural::cultural_tree(b).is_some() {
        s.connect(b, hub, hub, forest)?;
    } else if forest {
        let a = point(&s, b, phase, 20)?;
        let z = point(&s, b, (phase + 135) % 360, 20)?;
        s.connect(b, a, hub, forest)?;
        s.connect(b, hub, z, forest)?;
    } else {
        let mut ring = vec![];
        for i in 0..16 {
            let angle = (i * 360 + 8) / 16;
            let r = 32
                + if crown {
                    0
                } else {
                    2 * sin_deg_milli((3 * angle + phase) % 360) / 1000
                };
            ring.push(point(&s, b, angle, r)?);
        }
        for i in 0..16 {
            s.connect(b, ring[i], ring[(i + 1) % 16], forest)?;
        }
        let spokes = if b.template.biome == "desert" {
            2
        } else if crown && b.starts.len() >= 5 {
            8
        } else {
            4
        };
        for i in 0..spokes {
            let angle = i * 360 / spokes;
            let saddle = point(
                &s,
                b,
                (360 + angle
                    + if alpine {
                        27
                    } else if crown {
                        0
                    } else {
                        8
                    })
                    % 360,
                15,
            )?;
            s.connect(b, ring[(i * 16 / spokes) as usize], saddle, forest)?;
            s.connect(b, saddle, hub, forest)?;
        }
    }
    for (a, z) in b
        .bridges
        .iter()
        .map(|d| {
            (
                d.start_tile_y * w + d.start_tile_x,
                d.end_tile_y * w + d.end_tile_x,
            )
        })
        .collect::<Vec<_>>()
    {
        s.attach(b, &[a])?;
        s.connect(b, a, z, forest)?;
    }
    for seat in b.starts.clone() {
        s.attach(b, &[(seat.tile_y + 4) * w + seat.tile_x])?;
    }
    for i in 0..b.placements.len() {
        let p = &b.placements[i];
        if !matches!(
            p.def_id.as_str(),
            "neutral_market" | "trade_waystation" | "sacred_site"
        ) {
            continue;
        }
        let f = &b.registry.placed_entity(&p.def_id).footprint;
        let (fw, fh) = (f.tiles_x, f.tiles_y);
        let mut doors = vec![];
        for x in p.tile_x..p.tile_x + fw {
            if p.tile_y > 0 {
                doors.push((p.tile_y - 1) * w + x);
            }
            if p.tile_y + fh < h {
                doors.push((p.tile_y + fh) * w + x);
            }
        }
        for y in p.tile_y..p.tile_y + fh {
            if p.tile_x > 0 {
                doors.push(y * w + p.tile_x - 1);
            }
            if p.tile_x + fw < w {
                doors.push(y * w + p.tile_x + fw);
            }
        }
        s.attach(b, &doors)?;
    }
    Ok(())
}
