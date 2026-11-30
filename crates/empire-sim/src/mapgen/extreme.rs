//! Black forest and mineral crater relief, compact village kits and hidden forest glades. Canopy quotas preserve the guaranteed harvesting lanes.
mod crater;
use super::*;
pub(super) use crater::place_crater_veins;
pub(super) fn is_compact_black_forest(b: &Board) -> bool {
    b.template.id == "black_forest_maze" && b.w * b.h <= 96 * 96
}
pub(super) fn equip_forest_banks(b: &mut Board) -> Result<(), MapError> {
    let kit = [
        "sheep",
        "sheep",
        "sheep",
        "sheep",
        "berry_bush",
        "berry_bush",
        "berry_bush",
        "berry_bush",
        "berry_bush",
        "oak_tree",
        "pine_tree",
        "deer",
        "deer",
        "rich_gold_mine",
        "rich_gold_mine",
        "rich_stone_mine",
    ];
    for s in b.starts.clone() {
        let inward = if 2 * s.tile_x < b.w { 1 } else { -1 };
        let spine = s.tile_x + 5 * inward;
        let mut placed = 0;
        for dy in [0, 1, -1, 2, -2, 3, -3, 4, -4, 5, -5, 6, -6] {
            let y = s.tile_y + dy;
            if y < 0 || y >= b.h {
                continue;
            }
            for side in [inward, -inward] {
                let x = spine + side;
                if placed >= kit.len() || x < 0 || x >= b.w || spine < 0 || spine >= b.w {
                    continue;
                }
                let t = y * b.w + x;
                let original = b.elevation[t];
                b.elevation[t] = original.min(b.elevation[y * b.w + spine] + 1);
                if b.place(kit[placed], x, y, true, false) {
                    placed += 1;
                } else {
                    b.elevation[t] = original;
                }
            }
        }
        if placed != kit.len() {
            return Err(MapError::Layout(format!(
                "insufficient forest village plots at TC {}",
                s.player_index
            )));
        }
    }
    Ok(())
}
pub(super) fn place_compact_glades(b: &mut Board, rng: &mut SeededRng) -> Result<(), MapError> {
    let (w, h) = (b.w, b.h);
    if starts::needs_forest_banks(w, h, b.starts.len() as i32) {
        for s in &b.starts {
            let inward = if 2 * s.tile_x < w { 1 } else { -1 };
            let mut candidates = vec![];
            for dy in -6..=6 {
                for dx in 10..=17 {
                    let (x, y) = (s.tile_x + inward * dx, s.tile_y + dy);
                    let d = dx * dx + dy * dy;
                    if x < 0 || x >= w || y < 0 || y >= h || !(121..=324).contains(&d) {
                        continue;
                    }
                    let t = y * w + x;
                    if b.occupied[t]
                        || b.reserved[t]
                        || !b.can_settle("wild_boar", t)
                        || b.starts.iter().any(|o| {
                            o.player_index != s.player_index
                                && (o.tile_x - x).pow(2) + (o.tile_y - y).pow(2) <= d
                        })
                    {
                        continue;
                    }
                    candidates.push(((dx - 13).pow(2) + dy * dy, t));
                }
            }
            candidates.sort_unstable();
            for &(_, t) in candidates.iter().take(2) {
                b.reserved[t] = true;
            }
        }
    }
    let mut cells = vec![];
    for y in (3 + rng.next_int(0, 1)..h - 3).step_by(2) {
        for x in (3 + rng.next_int(0, 1)..w - 3).step_by(2) {
            let t = y * w + x;
            if (-1..=1).any(|dy| {
                (-2..=2).any(|dx| {
                    let i = t + dy * w + dx;
                    b.occupied[i]
                        || b.reserved[i]
                        || matches!(b.terrain[i], DeepWater | ShallowWater)
                })
            }) {
                continue;
            }
            if !b.can_settle("rich_gold_mine", t - 1) && !b.can_settle("rich_gold_mine", t + 1) {
                continue;
            }
            let clear = b
                .starts
                .iter()
                .map(|s| (s.tile_x - x).pow(2) + (s.tile_y - y).pow(2))
                .min()
                .unwrap();
            cells.push((x, y, clear, w * w + h * h, rng.next_uint32()));
        }
    }
    for _ in 0..4 {
        let mut best = None;
        let mut rank = (i32::MIN, 0);
        for &(x, y, clear, spread, tie) in &cells {
            if spread < 49 {
                continue;
            }
            let level = if clear >= 22 * 22 {
                3
            } else if clear >= 400 {
                2
            } else if clear >= 17 * 17 {
                1
            } else {
                0
            };
            let score = (
                2000 * level + 529.min(clear) + 900.min(spread),
                u32::MAX - tie,
            );
            if score > rank {
                rank = score;
                best = Some((x, y));
            }
        }
        let (x, y) = best.ok_or_else(|| MapError::Layout("no hidden forest clearing".into()))?;
        let mut side = if rng.next_int(0, 1) != 0 { 1 } else { -1 };
        if !b.can_settle("rich_gold_mine", y * w + x + side) {
            side = -side;
        }
        if !b.place("relic", x - side, y, true, false)
            || !b.place("rich_gold_mine", x + side, y, true, false)
        {
            return Err(MapError::Layout("incomplete forest clearing".into()));
        }
        for (cx, cy, _, spread, _) in &mut cells {
            *spread = (*spread).min((*cx - x).pow(2) + (*cy - y).pow(2));
        }
    }
    Ok(())
}
pub(super) fn paint_extreme_land(b: &mut Board, rng: &mut SeededRng) {
    let (w, h) = (b.w, b.h);
    let crater = b.template.biome == "mineral_crater";
    let grove = noise_field(w, h, 4.max(w.min(h) / 15), rng);
    let phase = rng.next_int(0, 89);
    let radius = if crater { 43 } else { 56 };
    let pools: Vec<_> = (0..4)
        .map(|j| {
            let deg = phase + j * 90;
            (
                radius * cos_deg_milli(deg) / 1000,
                radius * sin_deg_milli(deg) / 1000,
            )
        })
        .collect();
    for y in 0..h {
        let ny = (2 * y + 1 - h) * 128 / h;
        for x in 0..w {
            let nx = (2 * x + 1 - w) * 128 / w;
            let t = y * w + x;
            let grain = grove[t];
            let ripple = (grain - 128) >> 5;
            let r = nx * nx + ny * ny + 40 * ripple;
            let mut z = if crater {
                if r < 28 * 28 {
                    0
                } else if r < 49 * 49 {
                    1
                } else if r < 71 * 71 {
                    2
                } else if r < 87 * 87 {
                    3
                } else if r < 116 * 116 {
                    4
                } else if r < 134 * 134 {
                    3
                } else {
                    2
                }
            } else if grain > 127 {
                2
            } else {
                1
            };
            if b.local[t] > 0 {
                let s = &b.starts[(b.local[t] - 1) as usize];
                let apron = if crater { 8 } else { 5 };
                z = z.min(1.max((s.tile_x - x).abs().max((s.tile_y - y).abs()) - apron));
            }
            b.elevation[t] = z;
            b.terrain[t] = if crater && (z == 0 || z >= 3 && grain > 95) {
                Rock
            } else if grain > 148 {
                Grass
            } else {
                Meadow
            };
            b.woodland[t] = if crater {
                if r > 55 * 55 && grain > 181 {
                    if grain > 199 { 1 } else { 2 }
                } else {
                    0
                }
            } else if grain > 152 {
                2
            } else {
                1
            };
            for &(cx, cy) in &pools {
                let d = (nx - cx).pow(2) + 2 * (ny - cy).pow(2);
                let bank = if crater { 20 } else { 17 } + ripple;
                if d <= (bank + 2).pow(2) {
                    b.terrain[t] = if d > bank * bank {
                        Sand
                    } else if d > (bank - 4).pow(2) {
                        ShallowWater
                    } else {
                        DeepWater
                    };
                    b.woodland[t] = 0;
                    break;
                }
            }
        }
    }
}
fn glades(b: &mut Board, buffer: &mut Grid<bool>, rng: &mut SeededRng) {
    let (w, h) = (b.w, b.h);
    let relics: Vec<_> = b
        .placements
        .iter()
        .filter(|p| p.def_id == "relic")
        .map(|p| (p.tile_x, p.tile_y))
        .collect();
    let count = (2 + w * h / (512 * b.starts.len() as i32)).clamp(4, 8);
    let mut made = 0;
    for j in 0..relics.len() {
        if made >= count {
            break;
        }
        let (px, py) = relics[(j + 1) % relics.len()];
        let phase = rng.next_int(0, 359);
        for k in 0..24 {
            let a = phase + k % 12 * 30;
            let r = if k < 12 { 3 } else { 5 };
            let (x, y) = (
                px + r * cos_deg_milli(a) / 1000,
                py + r * sin_deg_milli(a) / 1000,
            );
            if x < 1
                || y < 1
                || x + 1 >= w
                || y + 1 >= h
                || buffer[y * w + x]
                || b.starts
                    .iter()
                    .any(|s| (x - s.tile_x).pow(2) + (y - s.tile_y).pow(2) < 400)
                || !b.place("rich_gold_mine", x, y, true, false)
            {
                continue;
            }
            for dy in -3..=3 {
                let row = py + dy;
                if row < 0 || row >= h {
                    continue;
                }
                let r = 4 - dy.abs();
                buffer.fill(row * w + 0.max(px - r), row * w + w.min(px + r + 1), true);
            }
            for row in y - 1..=y + 1 {
                buffer.fill(row * w + x - 1, row * w + x + 2, true);
            }
            made += 1;
            break;
        }
    }
}
pub(super) fn plant_black_forest(b: &mut Board, rng: &mut SeededRng, buffer: &mut Grid<bool>) {
    let (w, h, n) = (b.w, b.h, b.w * b.h);
    let compact = is_compact_black_forest(b);
    if starts::needs_forest_banks(w, h, b.starts.len() as i32) {
        return;
    }
    if compact {
        buffer.0.fill(false);
        for p in &b.placements {
            if p.def_id == "relic" {
                for dy in -3i32..=3 {
                    let r = 4 - dy.abs();
                    let y = p.tile_y + dy;
                    if y >= 0 && y < h {
                        buffer.fill(
                            y * w + 0.max(p.tile_x - r),
                            y * w + w.min(p.tile_x + r + 1),
                            true,
                        );
                    }
                }
            }
        }
    } else {
        glades(b, buffer, rng);
    }
    let mut trees = b
        .placements
        .iter()
        .filter(|p| matches!(p.def_id.as_str(), "oak_tree" | "pine_tree"))
        .count() as i32;
    for i in 0..n {
        if compact && b.local[i] > 0 && b.terrain[i] == Grass && b.woodland[i] == 0 {
            b.woodland[i] = 1;
        }
        if buffer[i]
            || b.reserved[i]
            || b.occupied[i]
            || b.woodland[i] != 0
                && b.habitat_score(
                    if b.woodland[i] == 1 {
                        "pine_tree"
                    } else {
                        "oak_tree"
                    },
                    i,
                ) < 0
        {
            b.woodland[i] = 0;
        }
        if b.woodland[i] != 0 {
            trees += 1;
        }
    }
    let target = (n * b.template.forest_density_percent + 50) / 100;
    if !compact {
        for i in 0..n {
            if trees >= target {
                break;
            }
            if !b.reserved[i]
                || b.occupied[i]
                || buffer[i]
                || !matches!(b.terrain[i], Grass | Meadow)
                || b.habitat_score(
                    if b.terrain[i] == Grass {
                        "oak_tree"
                    } else {
                        "pine_tree"
                    },
                    i,
                ) < 0
            {
                continue;
            }
            if b.local[i] > 0 {
                let s = &b.starts[(b.local[i] - 1) as usize];
                if (i % w - s.tile_x).pow(2) + (i / w - s.tile_y).pow(2) <= 36 {
                    continue;
                }
            }
            b.reserved[i] = false;
            b.woodland[i] = if b.terrain[i] == Grass { 2 } else { 1 };
            trees += 1;
        }
    }
    let mut to_open = trees - target;
    let mut seen = Grid::new(n, false);
    let mut q = vec![];
    let mut offer = |b: &mut Board, i: i32, to_open: &mut i32, q: &mut Vec<i32>| {
        if !(0..n).contains(&i) || seen[i] || b.terrain[i] == DeepWater || b.blocked[i] {
            return;
        }
        seen[i] = true;
        q.push(i);
        if b.woodland[i] != 0 && *to_open > 0 {
            b.woodland[i] = 0;
            *to_open -= 1;
        }
    };
    let roots: Vec<_> = b
        .starts
        .iter()
        .map(|s| (s.tile_y + 3) * w + s.tile_x)
        .chain(
            b.placements
                .iter()
                .filter(|p| {
                    p.tile_x > 0
                        && matches!(p.def_id.as_str(), "neutral_market" | "trade_waystation")
                })
                .map(|p| p.tile_y * w + p.tile_x - 1),
        )
        .collect();
    for t in roots {
        offer(b, t, &mut to_open, &mut q);
    }
    let mut k = 0;
    while k < q.len() && to_open > 0 {
        let i = q[k];
        k += 1;
        for n in b.neighbors(i) {
            offer(b, n, &mut to_open, &mut q);
        }
    }
    for t in 0..n {
        let kind = b.woodland[t];
        if kind != 0 {
            b.place(
                if kind == 1 { "pine_tree" } else { "oak_tree" },
                t % w,
                t / w,
                false,
                false,
            );
        }
    }
}
