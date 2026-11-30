use super::*;
pub(super) fn grade(b: &mut Board, roads: &Grid<bool>, original: &Grid<i32>) {
    let n = original.len();
    let mut lower = Grid::new(n, 0);
    let mut roots = Grid::new(n, 0);
    for p in &b.placements {
        let i = p.tile_y * b.w + p.tile_x;
        if !b.occupied[i] {
            continue;
        }
        if p.def_id == "berry_bush" {
            roots[i] = 2;
        } else if p.def_id.ends_with("_tree") || p.def_id == "bamboo_grove" {
            roots[i] = 1;
        }
    }
    let mut high: [Vec<i32>; 6] = Default::default();
    let mut low: [Vec<i32>; 6] = Default::default();
    let mut pin = |i| {
        if (0..n).contains(&i) && b.walkable(i) && original[i] > lower[i] {
            lower[i] = original[i];
            high[original[i] as usize].push(i);
        }
    };
    for s in &b.starts {
        for dy in -6..=6 {
            for dx in -6..=6 {
                if dx * dx + dy * dy <= 36 {
                    pin((s.tile_y + dy) * b.w + s.tile_x + dx);
                }
            }
        }
    }
    for p in &b.placements {
        let i = p.tile_y * b.w + p.tile_x;
        if b.protected[i] && b.occupied[i] {
            pin(i);
        }
    }
    let edge = |b: &Board, a, c| {
        let delta = (original[a] - original[c]).abs();
        if (roots[a] == 2 || roots[c] == 2) && delta == 0 {
            0
        } else if (roots[a] != 0 || roots[c] != 0) && delta <= 1
            || b.walkable(a) && b.walkable(c) && (delta <= 1 || roads[a] && roads[c])
        {
            1
        } else {
            6
        }
    };
    for z in (1..=5).rev() {
        let mut k = 0;
        while k < high[z].len() {
            let i = high[z][k];
            k += 1;
            if lower[i] != z as i32 {
                continue;
            }
            for n in b.neighbors(i) {
                let floor = z as i32 - edge(b, i, n);
                if lower[n] < floor {
                    lower[n] = floor;
                    high[floor as usize].push(n);
                }
            }
        }
    }
    for i in 0..n {
        b.elevation[i] = original[i].max(lower[i]);
        low[b.elevation[i] as usize].push(i);
    }
    for z in 0..=5 {
        let mut k = 0;
        while k < low[z].len() {
            let i = low[z][k];
            k += 1;
            if b.elevation[i] != z as i32 {
                continue;
            }
            for n in b.neighbors(i) {
                let ceiling = z as i32 + edge(b, i, n);
                if b.elevation[n] > ceiling {
                    b.elevation[n] = ceiling;
                    low[ceiling as usize].push(n);
                }
            }
        }
    }
    for i in 0..n {
        if !b.protected[i] && b.terrain[i] == Rock && original[i] - b.elevation[i] >= 2 {
            b.terrain[i] = Dirt;
        }
    }
}
