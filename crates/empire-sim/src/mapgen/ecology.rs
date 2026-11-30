//! Populate island fishing grounds, shore habitats and guarded sites after roads and fords have fixed final passability.
use super::*;
type Tile = (i32, i32);
fn distance(p: Tile, q: Tile) -> i32 {
    (p.0 - q.0).pow(2) + (p.1 - q.1).pow(2)
}
fn home_islands(b: &Board) -> Grid<i32> {
    let mut owners = Grid::new(b.w * b.h, 0);
    let mut q = vec![];
    for s in &b.starts {
        let owner = s.player_index + 1;
        let start = s.tile_y * b.w + s.tile_x;
        owners[start] = owner;
        q.clear();
        q.push(start);
        let mut k = 0;
        while k < q.len() {
            let t = q[k];
            k += 1;
            for n in b.neighbors(t) {
                if owners[n] == 0 && b.terrain[n] != DeepWater {
                    owners[n] = owner;
                    q.push(n);
                }
            }
        }
    }
    owners
}
pub(super) fn place_boars(
    b: &mut Board,
    rng: &mut SeededRng,
    islands: Option<&Grid<i32>>,
) -> Result<(), MapError> {
    let starts = b.starts.clone();
    let bearings: Vec<_> = starts.iter().map(|_| rng.next_int(0, 359)).collect();
    let mut counts = vec![0; starts.len()];
    let cramped = b.template.biome == "nordic_fjord" && b.w * b.h < 512 * starts.len() as i32;
    for pass in ["private", if cramped { "headland" } else { "shared" }] {
        for s in &starts {
            let idx = s.player_index as usize;
            for n in counts[idx]..2 {
                let a = (bearings[idx] + 137 * n) % 360;
                let (tx, ty) = (
                    (13 + 2 * n) * cos_deg_milli(a) / 1000,
                    (13 + 2 * n) * sin_deg_milli(a) / 1000,
                );
                let mut best = None;
                let mut score = i32::MAX;
                for dy in -18..=18 {
                    for dx in -18..=18 {
                        let d = dx * dx + dy * dy;
                        if !(if pass == "headland" {
                            49..=120
                        } else {
                            121..=324
                        })
                        .contains(&d)
                        {
                            continue;
                        }
                        let (x, y) = (s.tile_x + dx, s.tile_y + dy);
                        let t = y * b.w + x;
                        let owner = s.player_index + 1;
                        if x < 0
                            || y < 0
                            || x >= b.w
                            || y >= b.h
                            || pass != "shared" && b.local[t] != owner
                            || islands.is_some_and(|v| v[t] != owner)
                            || b.bridge_deck[t]
                            || b.occupied[t]
                            || b.blocked[t]
                            || !b.can_settle("wild_boar", t)
                        {
                            continue;
                        }
                        if pass == "shared"
                            && starts
                                .iter()
                                .any(|o| distance((x, y), (o.tile_x, o.tile_y)) < 100)
                        {
                            continue;
                        }
                        let value = (dx - tx).pow(2)
                            + (dy - ty).pow(2)
                            + 4096 * i32::from(b.reserved[t])
                            + 8192 * i32::from(b.habitat_score("wild_boar", t) < 0)
                            + 16384 * i32::from(pass == "headland" && d < 64);
                        if value < score {
                            best = Some((x, y));
                            score = value;
                        }
                    }
                }
                if best.is_none() && pass == "private" {
                    break;
                }
                if !best.is_some_and(|(x, y)| b.place("wild_boar", x, y, true, true)) {
                    return Err(MapError::Layout(format!(
                        "no hunting ground for {}",
                        s.player_index
                    )));
                }
                counts[idx] = n + 1;
            }
        }
    }
    Ok(())
}
fn stock(
    b: &mut Board,
    used: &mut Grid<i32>,
    x: i32,
    y: i32,
    kind: i32,
    allow_reserved: bool,
) -> bool {
    if used[y * b.w + x] & kind != 0
        || !b.place(
            if kind == 1 { "shore_fish" } else { "deep_fish" },
            x,
            y,
            true,
            allow_reserved,
        )
    {
        return false;
    }
    for dy in -3..=3 {
        for dx in -3..=3 {
            let (tx, ty) = (x + dx, y + dy);
            if dx * dx + dy * dy < 16 && tx >= 0 && ty >= 0 && tx < b.w && ty < b.h {
                used[ty * b.w + tx] |= kind;
            }
        }
    }
    true
}
fn stock_fjord_harbors(b: &mut Board, used: &mut Grid<i32>) {
    if b.template.biome != "nordic_fjord" {
        return;
    }
    for s in b.starts.clone() {
        let (x, y, dx, dy) = cultural::fjord_harbor(b, &s);
        for kind in [1, 2] {
            let mut candidates = vec![];
            for outward in -4..=10 {
                for across in -10i32..=10 {
                    let (tx, ty) = (
                        x + dx * outward - dy * across,
                        y + dy * outward + dx * across,
                    );
                    if tx < 0 || ty < 0 || tx >= b.w || ty >= b.h {
                        continue;
                    }
                    let t = ty * b.w + tx;
                    if b.terrain[t] != if kind == 1 { ShallowWater } else { DeepWater } {
                        continue;
                    }
                    let near = if kind == 1 {
                        b.neighbors(t)
                            .any(|n| !matches!(b.terrain[n], ShallowWater | DeepWater))
                    } else {
                        b.neighbors(t)
                            .filter(|&n| b.terrain[n] == DeepWater)
                            .count()
                            >= 2
                    };
                    if !near || across.abs() < 2 && outward <= 2 {
                        continue;
                    }
                    candidates.push((distance((s.tile_x, s.tile_y), (tx, ty)), ty, tx));
                }
            }
            candidates.sort_unstable();
            let mut placed = 0;
            for (_, ty, tx) in candidates {
                if stock(b, used, tx, ty, kind, true) {
                    placed += 1;
                    if placed >= if kind == 1 { 2 } else { 1 } {
                        break;
                    }
                }
            }
        }
    }
}
fn place_fish(
    b: &mut Board,
    rng: &mut SeededRng,
    islands: Option<&Grid<i32>>,
) -> Result<(), MapError> {
    let (w, h, n) = (b.w, b.h, b.w * b.h);
    let mut habitat = Grid::new(n, 0);
    let mut wet = false;
    for i in 0..n {
        if b.reserved[i] || b.occupied[i] {
            continue;
        }
        if b.terrain[i] == ShallowWater
            && b.neighbors(i)
                .any(|n| !matches!(b.terrain[n], DeepWater | ShallowWater))
        {
            habitat[i] = 1;
        }
        if b.terrain[i] == DeepWater
            && b.neighbors(i)
                .filter(|&n| b.terrain[n] == DeepWater)
                .count()
                >= 2
        {
            habitat[i] = 2;
        }
        wet |= habitat[i] != 0;
    }
    if !wet {
        return Ok(());
    }
    let mut used = Grid::new(n, 0);
    stock_fjord_harbors(b, &mut used);
    if let Some(islands) = islands {
        for s in b.starts.clone() {
            let mut needed = [0, 3, 4];
            for radius in 1..w.max(h) {
                if needed[1] == 0 && needed[2] == 0 {
                    break;
                }
                let phase = rng.next_int(0, radius * 8 - 1);
                for step in 0..radius * 8 {
                    let side = (step + phase) % (radius * 8);
                    let along = side % (radius * 2) - radius;
                    let edge = (side / (radius * 2)) as usize;
                    let x = s.tile_x + [along, radius, -along, -radius][edge];
                    let y = s.tile_y + [-radius, along, radius, -along][edge];
                    if x < 0 || y < 0 || x >= w || y >= h {
                        continue;
                    }
                    let t = y * w + x;
                    let kind = habitat[t];
                    if needed[kind as usize] == 0
                        || used[t] & kind != 0
                        || kind == 1 && islands[t] != s.player_index + 1
                    {
                        continue;
                    }
                    let ds = distance((s.tile_x, s.tile_y), (x, y));
                    if b.starts.iter().any(|o| {
                        o.player_index != s.player_index
                            && distance((o.tile_x, o.tile_y), (x, y)) <= ds
                    }) {
                        continue;
                    }
                    if stock(b, &mut used, x, y, kind, false) {
                        needed[kind as usize] -= 1;
                    }
                }
            }
            if needed[1] != 0 || needed[2] != 0 {
                return Err(MapError::Layout(format!(
                    "insufficient fishing grounds near {}",
                    s.player_index
                )));
            }
        }
    }
    for y in (0..h).step_by(15) {
        for x in (0..w).step_by(15) {
            let bw = 15.min(w - x);
            let area = bw * 15.min(h - y);
            let phase = rng.next_int(0, area - 1);
            let mut stocked = 0;
            for j in 0..area {
                if stocked == 3 {
                    break;
                }
                let k = (phase + j) % area;
                let (tx, ty) = (x + k % bw, y + k / bw);
                let t = ty * w + tx;
                let kind = habitat[t];
                if kind != 0
                    && kind & (stocked | used[t]) == 0
                    && stock(b, &mut used, tx, ty, kind, false)
                {
                    stocked |= kind;
                }
            }
        }
    }
    Ok(())
}
fn guard(b: &mut Board, site: Tile, id: &str, count: usize, turn: i32) -> bool {
    let mut offsets = vec![];
    for y in -6..=6 {
        for x in -6..=6 {
            let d = x * x + y * y;
            if d <= 36 {
                offsets.push((d, y, x));
            }
        }
    }
    offsets.sort_unstable();
    let culture = cultural::cultural_tree(b).is_some();
    let clearance: i32 = if b.starts.len() >= 6 && b.w.min(b.h) <= 72 {
        11
    } else {
        14
    };
    let mut available = vec![];
    for (_, dy, dx) in offsets {
        let x = site.0 + (if turn & 1 != 0 { dy } else { dx }) * if turn & 2 != 0 { -1 } else { 1 };
        let y = site.1 + (if turn & 1 != 0 { dx } else { dy }) * if turn & 4 != 0 { -1 } else { 1 };
        if x < 0 || y < 0 || x >= b.w || y >= b.h {
            continue;
        }
        let t = y * b.w + x;
        let near = b.local[t] != 0
            && (!culture
                || b.starts
                    .iter()
                    .any(|s| distance((s.tile_x, s.tile_y), (x, y)) < clearance.pow(2)));
        if !near && !b.reserved[t] && !b.occupied[t] && !b.blocked[t] && b.habitat_score(id, t) >= 0
        {
            available.push((x, y));
        }
    }
    for &center in &available {
        let pack: Vec<_> = available
            .iter()
            .copied()
            .filter(|&p| distance(p, center) <= 4)
            .take(count)
            .collect();
        if pack.len() == count {
            for (x, y) in pack {
                b.place(id, x, y, true, false);
            }
            return true;
        }
    }
    false
}
fn predators(b: &mut Board, rng: &mut SeededRng) {
    let bio = b.template.biome.as_str();
    if bio == "east_asia_jiangnan" {
        return;
    }
    let candidates = |b: &Board, id: &str| {
        b.placements
            .iter()
            .filter(|p| p.def_id == id)
            .map(|p| (p.tile_x, p.tile_y))
            .collect::<Vec<_>>()
    };
    let relics = candidates(b, "relic");
    let gold = candidates(b, "rich_gold_mine");
    let center = (b.w / 2, b.h / 2);
    let maze = b.template.id == "black_forest_maze";
    let shrine = bio == "japanese_sakura";
    let clearings: Vec<_> = relics
        .iter()
        .copied()
        .filter(|&p| maze && gold.iter().any(|&g| distance(g, p) <= 25))
        .collect();
    let limit = if maze {
        4.max(clearings.len())
    } else {
        2.max(b.starts.len().div_ceil(2))
    };
    let mut sites = vec![];
    if shrine {
        guard(b, center, "deer", 2, 0);
        sites.extend(gold);
        sites.extend(candidates(b, "rich_stone_mine"));
    } else {
        sites.extend(clearings);
        sites.push(center);
        sites.extend(gold);
        sites.extend(relics);
        sites.extend(candidates(b, "sacred_site"));
    }
    let desert = matches!(bio, "desert" | "desert_oasis");
    let bears = cultural::cultural_tree(b).is_none() || bio == "nordic_fjord";
    let mut guarded = vec![];
    for site in sites {
        if guarded.iter().any(|&p| distance(site, p) < 36) {
            continue;
        }
        let turn = rng.next_int(0, 7);
        let count = if bio == "desert" {
            1
        } else {
            rng.next_int(2, 3) as usize
        };
        if !guard(
            b,
            site,
            if desert { "desert_lion" } else { "gray_wolf" },
            count,
            turn,
        ) {
            continue;
        }
        if !desert && bears && guarded.len() % 3 == 0 {
            guard(b, site, "brown_bear", 1, turn ^ 6);
        }
        guarded.push(site);
        if guarded.len() >= limit {
            break;
        }
    }
}
pub(super) fn place_map_ecology(b: &mut Board, rng: &mut SeededRng) -> Result<(), MapError> {
    let islands = (b.template.biome == "archipelago").then(|| home_islands(b));
    if b.template.id != "black_forest_maze" {
        place_boars(b, &mut rng.fork(1), islands.as_ref())?;
    }
    place_fish(b, &mut rng.fork(2), islands.as_ref())?;
    predators(b, &mut rng.fork(3));
    Ok(())
}
