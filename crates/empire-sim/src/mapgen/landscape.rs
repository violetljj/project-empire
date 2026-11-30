//! Resolve neutral mineral deposits and woodland after starting claims. Mines preserve incident land connectivity; compact forest regrowth retains a track to each essential face.
use super::*;

struct MineAccess {
    seen: Grid<u32>,
    q: Vec<i32>,
    revision: u32,
}
impl MineAccess {
    fn preserves(&mut self, b: &Board, t: i32) -> bool {
        let pass = |a, c| {
            !b.blocked[c]
                && b.terrain[c] != DeepWater
                && (b.elevation[a] - b.elevation[c]).abs() <= 1
        };
        let sides: Vec<_> = [t - b.w, t + 1, t + b.w, t - 1]
            .into_iter()
            .filter(|&i| pass(t, i))
            .collect();
        if sides.len() < 2 {
            return true;
        }
        self.revision += 1;
        self.seen[t] = self.revision;
        self.seen[sides[0]] = self.revision;
        self.q.clear();
        self.q.push(sides[0]);
        let mut needed = sides.len() - 1;
        let mut k = 0;
        while k < self.q.len() {
            let i = self.q[k];
            k += 1;
            for n in b.neighbors(i) {
                if self.seen[n] == self.revision || !pass(i, n) {
                    continue;
                }
                self.seen[n] = self.revision;
                if sides.contains(&n) {
                    needed -= 1;
                    if needed == 0 {
                        return true;
                    }
                }
                self.q.push(n);
            }
        }
        false
    }
}
struct Deposit {
    id: &'static str,
    candidates: Vec<(i32, i32, i32)>,
    next: usize,
    count: i32,
    placed: i32,
}
fn mine_basin(b: &mut Board, rng: &mut SeededRng, buffer: &Grid<bool>) -> Result<(), MapError> {
    let (w, h) = (b.w, b.h);
    let seats = b.starts.len() as i32;
    let (cx, cy) = (w / 2, h / 2);
    let radius = 7.max(w.min(h) / 9);
    let delta = 2.max(radius / 2);
    let flip = if rng.next_int(0, 1) != 0 { 1 } else { -1 };
    let crowded = w * h < seats * 420;
    let limit = if crowded { radius + 5 } else { radius };
    let mut deposits = vec![];
    for (id, vx, vy, count) in [
        ("gold_mine", cx - delta, cy - flip * delta, 7 + seats),
        ("gold_mine", cx + delta, cy + flip * delta, 7 + seats),
        ("stone_mine", cx + flip * delta, cy - delta, 6 + seats),
    ] {
        let mut candidates = vec![];
        for y in cy - limit..=cy + limit {
            for x in cx - limit..=cx + limit {
                let r = (x - cx).pow(2) + (y - cy).pow(2);
                let i = y * w + x;
                if r > limit * limit
                    || buffer[i]
                    || b.reserved[i]
                    || b.occupied[i]
                    || b.local[i] != 0
                        && b.starts
                            .iter()
                            .any(|s| (x - s.tile_x).pow(2) + (y - s.tile_y).pow(2) <= 36)
                {
                    continue;
                }
                let geology = b.habitat_score(id, i);
                if geology < 0 {
                    continue;
                }
                let margin = if r > radius * radius { 8192 } else { 0 };
                candidates.push((
                    margin + ((x - vx).pow(2) + 2 * (y - vy).pow(2)) * 4 - geology * 4
                        + rng.next_int(0, 7),
                    y,
                    x,
                ));
            }
        }
        candidates.sort_unstable();
        deposits.push(Deposit {
            id,
            count,
            candidates,
            next: 0,
            placed: 0,
        });
    }
    let mut access = MineAccess {
        seen: Grid::new(w * h, 0),
        q: vec![],
        revision: 0,
    };
    let mut ore = Grid::new(w * h, 0);
    for _ in 0..7 + seats {
        for d in &mut deposits {
            if d.placed >= d.count {
                continue;
            }
            while d.next < d.candidates.len() {
                let (_, y, x) = d.candidates[d.next];
                d.next += 1;
                let t = y * w + x;
                let mineral = if d.id == "gold_mine" { 1 } else { 2 };
                if b.neighbors(t).any(|n| ore[n] != 0 && ore[n] != mineral)
                    || b.occupied[t]
                    || !access.preserves(b, t)
                {
                    continue;
                }
                if b.place(d.id, x, y, true, false) {
                    ore[t] = mineral;
                    d.placed += 1;
                    break;
                }
            }
        }
    }
    for d in deposits {
        if d.placed
            < if crowded {
                if d.id == "gold_mine" { 7 } else { 5 }
            } else {
                d.count
            }
        {
            return Err(MapError::Layout(format!(
                "insufficient connected ground for central {}",
                d.id
            )));
        }
    }
    Ok(())
}
pub(super) fn place_neutral_landscape(b: &mut Board, rng: &mut SeededRng) -> Result<(), MapError> {
    let (w, h, n) = (b.w, b.h, b.w * b.h);
    let mut buffer = Grid::new(n, false);
    for i in 0..n {
        if b.protected[i] {
            let (x, y) = (i % w, i / w);
            for row in 0.max(y - 1)..=(h - 1).min(y + 1) {
                buffer.fill(row * w + 0.max(x - 1), row * w + w.min(x + 2), true);
            }
        }
    }
    if b.template.id == "black_forest_maze" {
        ecology::place_boars(b, &mut rng.fork(1), None)?;
        extreme::plant_black_forest(b, rng, &mut buffer);
        return Ok(());
    }
    if b.template.biome == "mineral_crater" {
        extreme::place_crater_veins(b, rng, &buffer)?;
    }
    if b.template.id == "silk_road_oasis" {
        resources::place_oasis_resources(b);
    } else if matches!(
        b.template.id.as_str(),
        "golden_basin" | "frostspine_highlands"
    ) {
        mine_basin(b, rng, &buffer)?;
    }
    let clearing = if b.template.id == "blackwood_pass" {
        4
    } else {
        2
    };
    for p in &b.placements {
        if !matches!(p.def_id.as_str(), "relic" | "sacred_site") && !p.def_id.starts_with("rich_") {
            continue;
        }
        for dy in -clearing..=clearing {
            let y = p.tile_y + dy;
            if y < 0 || y >= h {
                continue;
            }
            let radius = clearing - (dy.abs() >> 1);
            buffer.fill(
                y * w + 0.max(p.tile_x - radius),
                y * w + w.min(p.tile_x + radius + 1),
                true,
            );
        }
    }
    let native = cultural::cultural_tree(b);
    let trees = ["", "pine_tree", "oak_tree", "palm_tree"];
    for i in 0..n {
        let kind = b.woodland[i];
        if kind != 0 && !buffer[i] && !b.occupied[i] && !b.reserved[i] {
            b.place(
                native.unwrap_or(trees[kind as usize]),
                i % w,
                i / w,
                false,
                false,
            );
        }
    }
    Ok(())
}
fn keep_faces(b: &Board, keep: &mut Grid<bool>) {
    for p in &b.placements {
        let (x, y) = (p.tile_x, p.tile_y);
        let t = y * b.w + x;
        if !b.protected[t] || !b.blocked[t] || p.def_id.ends_with("_tree") {
            continue;
        }
        let f = &b.registry.placed_entity(&p.def_id).footprint;
        let (mut best, mut score) = (-1, -1);
        let mut consider = |tx, ty| {
            if tx < 0 || tx >= b.w || ty < 0 || ty >= b.h {
                return;
            }
            let i = ty * b.w + tx;
            if b.blocked[i] || b.terrain[i] == DeepWater {
                return;
            }
            let s = 4 * i32::from(b.terrain[i] == Dirt)
                + 2 * i32::from(keep[i])
                + i32::from(b.occupied[i]);
            if s > score {
                score = s;
                best = i;
            }
        };
        for dx in 0..f.tiles_x {
            consider(x + dx, y - 1);
            consider(x + dx, y + f.tiles_y);
        }
        for dy in 0..f.tiles_y {
            consider(x - 1, y + dy);
            consider(x + f.tiles_x, y + dy);
        }
        if best >= 0 {
            keep[best] = true;
        }
    }
    for s in &b.starts {
        for dy in 2..=4 {
            let exit = (s.tile_y + dy) * b.w + s.tile_x;
            keep.fill(exit - 1, exit + 2, true);
        }
        let (mut best, mut best_score) = (-1, i32::MIN);
        for dy in -6..=6 {
            for dx in -6..=6 {
                let (x, y) = (s.tile_x + dx, s.tile_y + dy);
                if x < 0 || x + 3 > b.w || y < 0 || y + 3 > b.h {
                    continue;
                }
                let t = y * b.w + x;
                let mut score = -(dy - 2).abs() - (dx + 1).abs();
                let clear = (0..3).all(|j| {
                    (0..3).all(|k| {
                        let n = t + j * b.w + k;
                        if keep[n] || b.terrain[n] == Dirt {
                            score += 12;
                        }
                        !b.blocked[n]
                            && !b.occupied[n]
                            && b.elevation[n] == b.elevation[t]
                            && !matches!(b.terrain[n], DeepWater | ShallowWater)
                    })
                });
                if clear && score > best_score {
                    best = t;
                    best_score = score;
                }
            }
        }
        if best >= 0 {
            for j in 0..3 {
                keep.fill(best + j * b.w, best + j * b.w + 3, true);
            }
        }
    }
}
pub(super) fn fill_compact_forest_edges(b: &mut Board, rng: &mut SeededRng) {
    let (w, n) = (b.w, b.w * b.h);
    let target = (n * b.template.forest_density_percent + 50) / 100;
    let mut trees = b
        .placements
        .iter()
        .filter(|p| p.def_id.ends_with("_tree") && b.blocked[p.tile_y * w + p.tile_x])
        .count() as i32;
    if trees >= target {
        return;
    }
    let mut keep = Grid::new(n, false);
    keep_faces(b, &mut keep);
    let Some(road) = (0..n).find(|&i| b.terrain[i] == Dirt && b.reserved[i] && !b.blocked[i])
    else {
        return;
    };
    let tree = |b: &Board, i| {
        if b.terrain[i] == Meadow {
            "pine_tree"
        } else {
            "oak_tree"
        }
    };
    let can_plant = |b: &Board, keep: &Grid<bool>, i| {
        !keep[i] && !b.occupied[i] && b.habitat_score(tree(b, i), i) >= 0
    };
    let step = [-w, 1, w, -1];
    let turn = rng.next_int(0, 3) as usize;
    let mut parent = Grid::new(n, -1);
    parent[road] = road;
    let mut order = vec![];
    let mut current = vec![road];
    let mut next = vec![];
    while let Some(t) = current.pop() {
        order.push(t);
        let x = t % w;
        for d in 0..4 {
            let delta = step[(d + turn) % 4];
            let i = t + delta;
            if i < 0
                || i >= n
                || delta == 1 && x == w - 1
                || delta == -1 && x == 0
                || parent[i] != -1
                || b.blocked[i]
                || b.terrain[i] == DeepWater
                || (b.elevation[t] - b.elevation[i]).abs() > 1
            {
                continue;
            }
            if can_plant(b, &keep, i) {
                next.push(i);
            } else {
                current.push(i);
            }
            parent[i] = t;
        }
        if current.is_empty() {
            std::mem::swap(&mut current, &mut next);
        }
    }
    for &i in order.iter().skip(1).rev() {
        if trees >= target {
            break;
        }
        if can_plant(b, &keep, i) {
            b.reserved[i] = false;
            if b.place(tree(b, i), i % w, i / w, false, false) {
                trees += 1;
                continue;
            }
        }
        keep[parent[i]] = true;
    }
}
