//! Choose well-separated contested sites, then reserve their original approaches before forests and mineral claims can close them.
use super::*;
fn approach_tree(b: &Board) -> Grid<i32> {
    let n = b.w * b.h;
    let mut parent = Grid::new(n, -1);
    let mut costs = Grid::new(n, 0x3fffffff);
    let mut buckets: [Vec<i32>; 6] = Default::default();
    for s in &b.starts {
        let root = (s.tile_y + 3) * b.w + s.tile_x;
        parent[root] = root;
        costs[root] = 0;
        buckets[0].push(root);
    }
    let mut pending = b.starts.len();
    let mut cost = 0;
    while pending > 0 {
        while let Some(tile) = buckets[(cost % 6) as usize].pop() {
            pending -= 1;
            if costs[tile] != cost {
                continue;
            }
            for i in b.neighbors(tile) {
                if b.blocked[i]
                    || b.terrain[i] == DeepWater
                    || (b.elevation[i] - b.elevation[tile]).abs() > 1
                {
                    continue;
                }
                let next = cost + if b.woodland[i] != 0 { 5 } else { 1 };
                if next < costs[i] {
                    costs[i] = next;
                    parent[i] = tile;
                    buckets[(next % 6) as usize].push(i);
                    pending += 1;
                }
            }
        }
        cost += 1;
    }
    parent
}
struct Site {
    x: i32,
    y: i32,
    home_sq: i32,
    gap: i32,
    separation: i32,
    tie: u32,
}
pub(super) fn place_relics(b: &mut Board, rng: &mut SeededRng) -> Result<(), MapError> {
    let (w, h) = (b.w, b.h);
    let short = w.min(h);
    let clear = (short / 6).clamp(9, 20);
    let margin = 3.max(short / 16);
    let step = if short >= 96 { 3.max(short / 32) } else { 1 };
    let parent = approach_tree(b);
    let mut sites = vec![];
    let mut chosen = vec![];
    for y in ((margin + rng.next_int(0, step - 1))..h - margin).step_by(step as usize) {
        for x in ((margin + rng.next_int(0, step - 1))..w - margin).step_by(step as usize) {
            let i = y * w + x;
            if parent[i] == -1
                || b.occupied[i]
                || b.reserved[i]
                || matches!(b.terrain[i], DeepWater | ShallowWater)
            {
                continue;
            }
            let (mut a, mut z) = (i32::MAX, i32::MAX);
            for s in &b.starts {
                let d = (x - s.tile_x).pow(2) + (y - s.tile_y).pow(2);
                if d < a {
                    z = a;
                    a = d;
                } else {
                    z = z.min(d);
                }
            }
            if a >= clear * clear {
                sites.push(Site {
                    x,
                    y,
                    home_sq: a,
                    gap: z - a,
                    separation: w * w + h * h,
                    tie: rng.next_uint32(),
                });
            }
        }
    }
    for n in 0..b.starts.len() + 3 {
        let mut best = None;
        let mut best_rank = (i32::MIN, 0);
        for s in &sites {
            if s.separation == 0 {
                continue;
            }
            let score = if n == 0 {
                -(2 * s.x - w + 1).pow(2) - (2 * s.y - h + 1).pow(2)
            } else {
                4 * s.separation + s.home_sq.min(4 * clear * clear)
            } - s.gap / 4;
            let rank = (score, u32::MAX - s.tie);
            if rank > best_rank {
                best_rank = rank;
                best = Some((s.x, s.y));
            }
        }
        let (x, y) = best.ok_or_else(|| MapError::Layout("no neutral relic site".into()))?;
        if !b.place("relic", x, y, true, false) {
            return Err(MapError::Invariant(
                "relic candidate lost its reservation".into(),
            ));
        }
        chosen.push(y * w + x);
        for s in &mut sites {
            s.separation = s.separation.min((s.x - x).pow(2) + (s.y - y).pow(2));
        }
    }
    for mut t in chosen {
        while parent[t] != t {
            b.reserved[t] = true;
            t = parent[t];
        }
    }
    Ok(())
}
