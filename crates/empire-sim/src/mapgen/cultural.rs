mod relief;
use super::*;
use relief::{canals, fjords, oasis, rhine, rhine_axis, shrine};
pub(super) fn cultural_tree(b: &Board) -> Option<&'static str> {
    match b.template.biome.as_str() {
        "east_asia_jiangnan" => Some("bamboo_grove"),
        "japanese_sakura" => Some("sakura_tree"),
        "european_valley" => Some("oak_tree"),
        "desert_oasis" => Some("palm_tree"),
        "nordic_fjord" => Some("pine_tree"),
        _ => None,
    }
}
pub(super) fn paint_cultural_landscape(b: &mut Board, rng: &mut SeededRng) -> bool {
    if cultural_tree(b).is_none() {
        return false;
    }
    let (w, h) = (b.w, b.h);
    let phase = rng.next_int(0, 359);
    let noise = noise_field(w, h, 4.max(w.min(h) / 14), rng);
    let biome = b.template.biome.as_str();
    let tight = biome == "nordic_fjord" && w * h < (b.starts.len() as i32) * 512;
    for y in 0..h {
        let v = (2 * y + 1 - h) * 1000 / h;
        for x in 0..w {
            let i = y * w + x;
            let u = (2 * x + 1 - w) * 1000 / w;
            let (g, band, forest) = match biome {
                "east_asia_jiangnan" => canals(u, v, noise[i], phase),
                "japanese_sakura" => shrine(u, v, noise[i], phase, w, h),
                "european_valley" => rhine(u, v, noise[i], phase, w, h),
                "desert_oasis" => oasis(u, v, noise[i], phase),
                _ => fjords(u, v, noise[i], phase, w),
            };
            if b.local[i] > 0 {
                let s = &b.starts[(b.local[i] - 1) as usize];
                let (dx, dy) = (x - s.tile_x, y - s.tile_y);
                let taper = 0.max(dx.abs().max(dy.abs()) - 7);
                let wet = matches!(g, DeepWater | ShallowWater);
                let reclaim = wet && dx * dx + dy * dy <= 49;
                b.elevation[i] = if wet && !reclaim {
                    0
                } else {
                    band.clamp(1 - taper, 1 + taper)
                };
                if tight
                    && !wet
                    && u * v > 0
                    && u * u + v * v > 500 * 500
                    && dx * dx + dy * dy >= 49
                {
                    b.elevation[i] = 2.max(b.elevation[i]);
                }
                b.terrain[i] = if reclaim {
                    if biome == "nordic_fjord" {
                        Snow
                    } else {
                        Meadow
                    }
                } else {
                    g
                };
            } else {
                b.terrain[i] = g;
                b.elevation[i] = band;
            }
            b.woodland[i] = forest;
        }
    }
    if biome == "nordic_fjord" {
        cut_village_bays(b);
        open_island_sound(b);
    }
    if biome == "european_valley" {
        castle_shelves(b, phase);
    }
    true
}
pub(super) fn fjord_harbor(b: &Board, s: &PlayerStartSlot) -> (i32, i32, i32, i32) {
    let edges = [s.tile_x, b.w - 1 - s.tile_x, s.tile_y, b.h - 1 - s.tile_y];
    let (i, &edge) = edges
        .iter()
        .enumerate()
        .min_by_key(|(_, v)| *v)
        .expect("four map edges");
    let (dx, dy) = [(-1, 0), (1, 0), (0, -1), (0, 1)][i];
    let d = (edge - 2).clamp(6, 8);
    (s.tile_x + d * dx, s.tile_y + d * dy, dx, dy)
}
fn cut_village_bays(b: &mut Board) {
    for seat in &b.starts {
        let (ox, oy, dx, dy) = fjord_harbor(b, seat);
        let mut depth = -3;
        loop {
            let (ax, ay) = (ox + depth * dx, oy + depth * dy);
            if ax < 0 || ay < 0 || ax >= b.w || ay >= b.h {
                break;
            }
            let half = 4 + 0.max(depth >> 2);
            for side in -half..=half {
                let (x, y) = (ax - side * dy, ay + side * dx);
                if x < 0 || y < 0 || x >= b.w || y >= b.h {
                    continue;
                }
                let t = y * b.w + x;
                b.terrain[t] = if depth < 0 {
                    Snow
                } else if depth == 0 || side.abs() == half {
                    ShallowWater
                } else {
                    DeepWater
                };
                b.elevation[t] = i32::from(depth < 0);
                b.woodland[t] = 0;
                if (-2..=1).contains(&depth) && side.abs() <= 1 {
                    b.reserved[t] = true;
                }
            }
            depth += 1;
        }
    }
}
fn open_island_sound(b: &mut Board) {
    let (w, h) = (b.w, b.h);
    let (ex, ey) = (w * 43 / 100, h * 56 / 100);
    let radius = 1.max(w.min(h) / 72);
    let rise = (h + w - 1) / w;
    let mut previous = Grid::new((ex + 1) * h, 0);
    let mut cost = Grid::new(h, 0);
    let mut next = cost.clone();
    for x in 1..=ex {
        for y in 0..h {
            let (mut best, mut price) = (y, cost[y]);
            for j in 0.max(y - rise)..=(h - 1).min(y + rise) {
                let travel = cost[j] + (j - y).abs();
                if travel < price {
                    price = travel;
                    best = j;
                }
            }
            let i = y * w + x;
            let village = b.local[i] != 0 && {
                let s = &b.starts[(b.local[i] - 1) as usize];
                (s.tile_x - x).pow(2) + (s.tile_y - y).pow(2) <= (8 + radius).pow(2)
            };
            let bank = (y - ey).abs() + 2 * radius >= h / 3;
            let wet = matches!(b.terrain[i], DeepWater | ShallowWater);
            next[y] = price
                + if village || bank { 10000 } else { 0 }
                + if wet { 0 } else { 18 }
                + (y - ey).abs() / 8;
            previous[x * h + y] = best;
        }
        std::mem::swap(&mut cost, &mut next);
    }
    let ford = w / 4;
    let mut y = ey;
    for x in (0..=ex).rev() {
        let last = if x > 0 { previous[x * h + y] } else { y };
        for row in 0.max(last.min(y) - radius - 2)..=(h - 1).min(last.max(y) + radius + 2) {
            let i = row * w + x;
            let edge = 0.max(row - last.max(y)).max(last.min(y) - row) - radius;
            if edge > 0 {
                b.elevation[i] = b.elevation[i].min(edge);
            } else {
                if (x - ford).abs() <= radius + 1 {
                    b.terrain[i] = ShallowWater;
                } else if !matches!(b.terrain[i], DeepWater | ShallowWater) {
                    b.terrain[i] = if edge == 0 { ShallowWater } else { DeepWater };
                }
                b.elevation[i] = 0;
                b.woodland[i] = 0;
            }
        }
        y = last;
    }
}
fn castle_shelves(b: &mut Board, phase: i32) {
    let (w, h) = (b.w, b.h);
    for bank in [-1, 1] {
        let (mut middle, mut best) = (-1, i32::MIN);
        for y in 6..h - 6 {
            let v = (2 * y + 1 - h) * 1000 / h;
            let x = w * (1000 + rhine_axis(v, phase) + bank * 444) / 2000;
            if x < 6 || x >= w - 6 {
                continue;
            }
            let clear = b
                .starts
                .iter()
                .map(|s| (s.tile_x - x).pow(2) + (s.tile_y - y).pow(2))
                .min()
                .unwrap();
            let score = 425.min(clear) - (y - h * if bank < 0 { 3 } else { 7 } / 10).abs();
            if clear >= 100 && score > best {
                best = score;
                middle = y * w + x;
            }
        }
        if middle < 0 {
            continue;
        }
        for j in -3..=3 {
            for i in -3..=3 {
                let t = middle + j * w + i;
                b.terrain[t] = Rock;
                b.elevation[t] = 3;
                b.woodland[t] = 0;
                b.reserved[t] = true;
            }
        }
    }
}
pub(super) fn plant_home_fringe(b: &mut Board) {
    if !matches!(
        b.template.biome.as_str(),
        "east_asia_jiangnan" | "japanese_sakura" | "nordic_fjord"
    ) {
        return;
    }
    let id = cultural_tree(b).expect("known cultural biome");
    for s in b.starts.clone() {
        for side in [-1, 1] {
            for (d, v) in [(2, 4), (3, 3), (4, 2), (4, 1), (3, 4)] {
                if b.place(id, s.tile_x + side * d, s.tile_y + v, true, false) {
                    break;
                }
            }
        }
    }
}
pub(super) fn plant_oasis_banks(b: &mut Board) {
    if b.template.biome != "desert_oasis" {
        return;
    }
    let (w, h) = (b.w, b.h);
    let spacing = 7.max(w.min(h) / 12);
    let mut groves: Vec<(i32, i32)> = vec![];
    for y in 3..h - 3 {
        for x in 3..w - 3 {
            let i = y * w + x;
            if b.reserved[i] || b.occupied[i] || b.habitat_score("berry_bush", i) < 0 {
                continue;
            }
            if !(-3..=3).any(|dy| {
                (-3..=3).any(|dx| {
                    dx * dx + dy * dy <= 9
                        && matches!(b.terrain[i + dy * w + dx], ShallowWater | DeepWater)
                })
            }) {
                continue;
            }
            if b.starts
                .iter()
                .any(|s| (x - s.tile_x).pow(2) + (y - s.tile_y).pow(2) < 81)
                || groves
                    .iter()
                    .any(|&(gx, gy)| (x - gx).pow(2) + (y - gy).pow(2) < spacing * spacing)
            {
                continue;
            }
            if b.place("berry_bush", x, y, true, false) {
                groves.push((x, y));
                for (dx, dy) in [(1, 1), (-1, 0), (0, -2)] {
                    b.place("palm_tree", x + dx, y + dy, false, false);
                }
            }
        }
    }
}
