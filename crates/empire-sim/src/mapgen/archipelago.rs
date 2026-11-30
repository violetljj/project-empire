//! Generate isolated outer harbours around a central treasure island. Farm, hunting and landing reservations survive scenery placement.
use super::*;
use std::collections::BTreeSet;
mod certification;
pub(super) use certification::certify_archipelago;
const RING: [(i32, i32); 8] = [
    (0, 0),
    (1, 0),
    (2, 0),
    (2, 1),
    (2, 2),
    (1, 2),
    (0, 2),
    (0, 1),
];
#[derive(Clone, Copy)]
struct Island {
    x0: i32,
    x1: i32,
    y0: i32,
    y1: i32,
    x: i32,
    y: i32,
}
fn island(w: i32, h: i32, col: i32, row: i32) -> Island {
    let (x0, x1, y0, y1) = (
        col * w / 3,
        (col + 1) * w / 3,
        row * h / 3,
        (row + 1) * h / 3,
    );
    Island {
        x0,
        x1,
        y0,
        y1,
        x: (x0 + x1 - 1) >> 1,
        y: (y0 + y1 - 1) >> 1,
    }
}
pub(super) fn archipelago_starts(
    c: &MapGeneratorConfig,
    rng: &mut SeededRng,
) -> Vec<PlayerStartSlot> {
    let phase = rng.next_int(0, 7);
    let dir = if rng.next_int(0, 1) != 0 { 1 } else { -1 };
    (0..c.player_count)
        .map(|i| {
            let (col, row) = RING[((8 + phase + dir * (8 * i / c.player_count)) % 8) as usize];
            let home = island(c.width, c.height, col, row);
            let (w, h) = (home.x1 - home.x0, home.y1 - home.y0);
            let (dx, dy) = (3.max(w / 10), 3.max(h / 10));
            let compact = w.min(h) <= 22;
            let xs = if compact && col == 1 {
                row - 1
            } else {
                col - 1
            };
            let ys = if compact && row == 1 {
                1 - col
            } else {
                row - 1
            };
            let (mut x, mut y) = (home.x + dx * xs, home.y + dy * ys);
            if c.width <= 54 && row == 1 {
                x = if col == 0 { 2 } else { c.width - 4 };
                y = home.y + 5 * ys;
            }
            if c.height <= 54 && col == 1 {
                y = if row == 0 { 2 } else { c.height - 5 };
                x = home.x + 5 * xs;
            }
            PlayerStartSlot {
                player_index: i,
                tile_x: x,
                tile_y: y,
            }
        })
        .collect()
}
fn coast(b: &mut Board, s: Island, central: bool, grain: &Grid<i32>) {
    let (w, h) = (s.x1 - s.x0, s.y1 - s.y0);
    let radius = |v: i32| ((v - 2) * 500).min(if central { v * 320 } else { 7000.max(v * 371) });
    let (rx, ry) = (radius(w), radius(h));
    let col = if s.x0 == 0 {
        -1
    } else if s.x1 == b.w {
        1
    } else {
        0
    };
    let row = if s.y0 == 0 {
        -1
    } else if s.y1 == b.h {
        1
    } else {
        0
    };
    let compact = !central && w.min(h) <= 22;
    let slant = (if col != 0 { col } else { row }) * if row != 0 { row } else { -col };
    for y in s.y0 + 1..s.y1 - 1 {
        for x in s.x0 + 1..s.x1 - 1 {
            let i = y * b.w + x;
            let (u, v) = ((x - s.x) * 1_000_000 / rx, (y - s.y) * 1_000_000 / ry);
            let (dx, dy) = (u.abs(), v.abs());
            let shore = 1000 + (grain[i] - 128) * 1000 / 1350;
            let d = if compact {
                (u + slant * v).pow(2) + 6 * (u - slant * v).pow(2)
            } else {
                (2 * (dx.max(dy) + 33 * dx.min(dy) / 100)).pow(2)
            };
            if d > (2 * shore).pow(2) {
                continue;
            }
            b.terrain[i] = if d > (2 * (shore - 180)).pow(2) {
                Sand
            } else if grain[i] < 100 {
                Meadow
            } else {
                Grass
            };
            b.elevation[i] = if central && d < 980 * 980 { 2 } else { 1 };
        }
    }
}
fn shallows(b: &mut Board, grain: &Grid<i32>) {
    let (w, h) = (b.w, b.h);
    for y in 1..h - 1 {
        for x in 1..w - 1 {
            let i = y * w + x;
            if b.terrain[i] != DeepWater
                || [w / 3 - 1, w / 3, 2 * w / 3 - 1, 2 * w / 3].contains(&x)
                || [h / 3 - 1, h / 3, 2 * h / 3 - 1, 2 * h / 3].contains(&y)
            {
                continue;
            }
            if (x + 2 * y + (grain[i] >> 5)) % 13 < 7
                && b.neighbors(i)
                    .any(|t| !matches!(b.terrain[t], DeepWater | ShallowWater))
            {
                b.terrain[i] = ShallowWater;
            }
        }
    }
}
const KIT: [(&str, i32, i32); 8] = [
    ("sheep", 4, 5),
    ("berry_bush", 5, 8),
    ("gold_mine", 7, 10),
    ("palm_tree", 8, 9),
    ("stone_mine", 5, 13),
    ("deer", 2, 12),
    ("oak_tree", 8, 10),
    ("gold_mine", 4, 18),
];
fn equip_home(
    b: &mut Board,
    site: Island,
    s: &PlayerStartSlot,
    phase: i32,
    clearings: &mut Grid<bool>,
) -> Result<(), MapError> {
    let w = b.w;
    let mut boar_ground = vec![];
    for y in site.y0 + 1..site.y1 - 1 {
        for x in site.x0 + 1..site.x1 - 1 {
            let i = y * w + x;
            if matches!(b.terrain[i], ShallowWater | DeepWater) {
                continue;
            }
            let d = (x - s.tile_x).pow(2) + (y - s.tile_y).pow(2);
            if (121..=324).contains(&d)
                && !b.reserved[i]
                && b.starts.iter().all(|p| {
                    p.player_index == s.player_index
                        || (x - p.tile_x).pow(2) + (y - p.tile_y).pow(2) > d
                })
            {
                boar_ground.push(i);
            }
            if x == s.tile_x || y == s.tile_y + 3 {
                b.reserved[i] = true;
            }
        }
    }
    let hunt: BTreeSet<_> = boar_ground
        .into_iter()
        .filter(|&t| !b.reserved[t])
        .take(4)
        .collect();
    let mut farm = false;
    'search: for r in 2i32..=6 {
        for dy in -r..=r {
            for dx in -r..=r {
                if dx.abs().max(dy.abs()) != r {
                    continue;
                }
                let (x, y) = (s.tile_x + dx, s.tile_y + dy);
                if x <= site.x0 + 1 || x >= site.x1 - 2 || y <= site.y0 + 1 || y >= site.y1 - 2 {
                    continue;
                }
                let cells = || (-1..=1).flat_map(|j| (-1..=1).map(move |k| (y + j) * w + x + k));
                if cells().any(|i| b.blocked[i] || b.elevation[i] != 1 || hunt.contains(&i)) {
                    continue;
                }
                for i in cells() {
                    b.reserved[i] = true;
                }
                farm = true;
                break 'search;
            }
        }
    }
    if !farm {
        return Err(MapError::Layout(format!(
            "no level farm on island {}",
            s.player_index
        )));
    }
    for &i in &hunt {
        clearings[i] = true;
    }
    let span = (site.x1 - site.x0).min(site.y1 - site.y0);
    for (k, &(id, count, ideal)) in KIT.iter().enumerate() {
        let r = ideal.min(span / 3);
        let a = (phase + k as i32 * 137) % 360;
        let (x, y) = (
            s.tile_x + r * cos_deg_milli(a) / 1000,
            s.tile_y + r * sin_deg_milli(a) / 1000,
        );
        let mut targets = vec![];
        for py in site.y0 + 1..site.y1 - 1 {
            for px in site.x0 + 1..site.x1 - 1 {
                let t = py * w + px;
                if hunt.contains(&t) || b.occupied[t] || b.reserved[t] || !b.can_settle(id, t) {
                    continue;
                }
                let from = (px - s.tile_x).pow(2) + (py - s.tile_y).pow(2);
                let outside = 0.max((r - 1).pow(2) - from).max(from - (r + 1).pow(2));
                targets.push((
                    outside * 64 + ((px - x).pow(2) + (py - y).pow(2)) * 4 - b.habitat_score(id, t),
                    t,
                ));
            }
        }
        targets.sort_unstable();
        let mut added = 0;
        for (_, t) in targets {
            if b.place(id, t % w, t / w, true, false) {
                for face in [t - 1, t + 1, t - w, t + w] {
                    clearings[face] = true;
                }
                added += 1;
                if added == count {
                    break;
                }
            }
        }
        if added != count {
            return Err(MapError::Layout(format!(
                "no room for island starting {id}"
            )));
        }
    }
    Ok(())
}
fn groves(
    b: &mut Board,
    site: Island,
    grain: &Grid<i32>,
    clearings: &Grid<bool>,
    home: Option<&PlayerStartSlot>,
) {
    let mut patches: [Vec<i32>; 32] = Default::default();
    let mut dry = 0;
    for y in site.y0 + 1..site.y1 - 1 {
        for x in site.x0 + 1..site.x1 - 1 {
            let i = y * b.w + x;
            if matches!(b.terrain[i], ShallowWater | DeepWater) {
                continue;
            }
            dry += 1;
            if b.terrain[i] == Sand
                || b.occupied[i]
                || b.reserved[i]
                || clearings[i]
                || home.is_some_and(|s| (x - s.tile_x).pow(2) + (y - s.tile_y).pow(2) <= 36)
                || (x - site.x0) % 6 == 2
                || (y - site.y0) % 6 == 2
            {
                continue;
            }
            patches[(grain[i] >> 3) as usize].push(i);
        }
    }
    let mut remaining =
        (dry * b.template.forest_density_percent + 50) / 100 - if home.is_some() { 16 } else { 0 };
    for patch in patches.iter().rev() {
        for &t in patch {
            if remaining <= 0 {
                return;
            }
            if b.place(
                if remaining % 4 == 0 {
                    "oak_tree"
                } else {
                    "palm_tree"
                },
                t % b.w,
                t / b.w,
                false,
                false,
            ) {
                b.woodland[t] = 1;
                remaining -= 1;
            }
        }
    }
}
fn relic_count(n: usize) -> usize {
    (n + 1).clamp(3, 7)
}
fn treasure(b: &mut Board, heart: Island, clear: &mut Grid<bool>) -> Result<(), MapError> {
    let w = b.w;
    let count = relic_count(b.starts.len());
    let r = 3.max((heart.x1 - heart.x0).min(heart.y1 - heart.y0) / 6);
    let mut stamp = |id, dx, dy| {
        let (x, y) = (heart.x + dx, heart.y + dy);
        if !b.place(id, x, y, true, false) {
            return Err(MapError::Layout(format!(
                "no space for treasure island {id}"
            )));
        }
        for yy in y - 2..=y + 2 {
            clear.fill(yy * w + x - 2, yy * w + x + 3, true);
        }
        Ok(())
    };
    stamp("sacred_site", 0, 0)?;
    for x in [-2, 2] {
        stamp("rich_gold_mine", x, -2)?;
        stamp("rich_stone_mine", x, 2)?;
    }
    if !count.is_multiple_of(2) {
        stamp("relic", 0, 1)?;
    }
    for (dx, dy) in [(r, 0), (0, r), (r, -r / 2)].into_iter().take(count / 2) {
        stamp("relic", dx, dy)?;
        stamp("relic", -dx, -dy)?;
    }
    clear.fill(heart.y * w + heart.x0, heart.y * w + heart.x1, true);
    Ok(())
}
pub(super) fn build_archipelago(b: &mut Board, rng: &mut SeededRng) -> Result<(), MapError> {
    let (w, h) = (b.w, b.h);
    b.terrain.0.fill(DeepWater);
    b.elevation.0.fill(0);
    let grain = noise_field(w, h, 8, rng);
    let sites = RING.map(|(col, row)| island(w, h, col, row));
    let heart = island(w, h, 1, 1);
    let mut clear = Grid::new(w * h, false);
    for site in sites {
        coast(b, site, false, &grain);
    }
    coast(b, heart, true, &grain);
    for s in &b.starts {
        for dy in -3..=4 {
            for dx in -3i32..=2 {
                if dy == 4 && dx.abs() > 1 {
                    continue;
                }
                let (x, y) = (s.tile_x + dx, s.tile_y + dy);
                if x < 0 || x >= w || y < 0 || y >= h {
                    continue;
                }
                b.terrain[y * w + x] = Grass;
                b.elevation[y * w + x] = 1;
            }
        }
    }
    shallows(b, &grain);
    let phase = rng.next_int(0, 359);
    for site in sites {
        let home = b
            .starts
            .iter()
            .find(|s| {
                (site.x0..site.x1).contains(&s.tile_x) && (site.y0..site.y1).contains(&s.tile_y)
            })
            .cloned();
        if let Some(s) = &home {
            equip_home(b, site, s, phase, &mut clear)?;
        }
        groves(b, site, &grain, &clear, home.as_ref());
    }
    treasure(b, heart, &mut clear)?;
    groves(b, heart, &grain, &clear, None);
    Ok(())
}
