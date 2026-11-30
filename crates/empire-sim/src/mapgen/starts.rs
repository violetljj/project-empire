use super::*;

pub(super) fn needs_forest_banks(w: i32, h: i32, seats: i32) -> bool {
    seats >= 5 && w * h < seats * 512
}
fn opposing_banks(
    c: &MapGeneratorConfig,
    rng: &mut SeededRng,
    forest: bool,
) -> Vec<PlayerStartSlot> {
    let (w, h, n) = (c.width, c.height, c.player_count);
    let rhine = c.template_id == "rhine_castles";
    let vertical = forest || rhine || h >= w;
    let (across, along) = if vertical { (w, h) } else { (h, w) };
    let bank = if forest {
        3
    } else {
        across / 5 + rng.next_int(-1, 1)
    };
    let flipped = rng.next_int(0, 1);
    let first = (n + 1) / 2;
    let margin = if forest { 4 } else { 6 };
    let drift = rng.next_int(-along / (n * 12), along / (n * 12));
    (0..n)
        .map(|i| {
            let half = i >= first;
            let rank = if half { i - first } else { i };
            let side = i32::from(half) ^ flipped;
            let count = if half { n - first } else { first };
            let room = along - 1 - 2 * margin;
            let gap = if count > 1 {
                13.min(room / (count - 1))
            } else {
                0
            };
            let middle = if forest && count > 1 {
                margin + (2 * rank * room + count - 1) / (2 * (count - 1))
            } else {
                (2 * rank + 1) * along / (2 * count) + drift
            };
            let mut v = (margin + rank * gap)
                .max((along - 1 - margin - (count - 1 - rank) * gap).min(middle));
            if half {
                v = along - 1 - v;
            }
            let base = if side != 0 { across - 1 - bank } else { bank };
            let u = if rhine {
                (base + 31 * (2 * v + 1 - along) * across / (100 * along)).clamp(7, across - 8)
            } else {
                base
            };
            PlayerStartSlot {
                player_index: i,
                tile_x: if vertical { u } else { v },
                tile_y: if vertical { v } else { u },
            }
        })
        .collect()
}
fn valley_ring(c: &MapGeneratorConfig, rng: &mut SeededRng) -> Vec<PlayerStartSlot> {
    let (w, h, n) = (c.width, c.height, c.player_count);
    let ix = 7.max(w / 9);
    let iy = 7.max(h / 9);
    let a = if c.template_id == "highland_fjords" {
        20
    } else {
        43
    } + rng.next_int(-5, 5)
        + 90 * rng.next_int(0, 3);
    let mut slots: Vec<PlayerStartSlot> = vec![];
    for i in 0..n {
        let deg = (a + i * 360 / n) % 360;
        let (x, y) = if n % 2 == 0 && i >= n / 2 {
            let o = &slots[(i - n / 2) as usize];
            (w - 1 - o.tile_x, h - 1 - o.tile_y)
        } else {
            (
                ((w - 1) * 1000 + (w - 1 - 2 * ix) * cos_deg_milli(deg)) / 2000,
                ((h - 1) * 1000 + (h - 1 - 2 * iy) * sin_deg_milli(deg)) / 2000,
            )
        };
        slots.push(PlayerStartSlot {
            player_index: i,
            tile_x: x,
            tile_y: y,
        });
    }
    slots
}
pub(super) fn starting_slots(c: &MapGeneratorConfig, rng: &mut SeededRng) -> Vec<PlayerStartSlot> {
    let (width, height, n) = (c.width, c.height, c.player_count);
    match c.template_id.as_str() {
        "twin_rivers" | "rhine_castles" => return opposing_banks(c, rng, false),
        "black_forest_maze" if needs_forest_banks(width, height, n) => {
            return opposing_banks(c, rng, true);
        }
        "silk_road_oasis" | "frostspine_highlands" | "imperial_crown" | "highland_fjords" => {
            return valley_ring(c, rng);
        }
        _ => {}
    }
    let inset = if c.template_id == "black_forest_maze" && width * height <= 96 * 96 {
        10
    } else {
        6
    };
    let margin = if c.template_id == "valhalla_fjord" {
        12
    } else {
        6
    };
    let mx = (width / inset).clamp(margin, 24);
    let my = (height / inset).clamp(margin, 24);
    let (w, h) = (width - 1 - 2 * mx, height - 1 - 2 * my);
    let perimeter = 2 * (w + h);
    let seats = if c.template_id == "valhalla_fjord" && width * height < n * 384 {
        n + n % 2
    } else {
        n
    };
    let start = rng.next_int(0, perimeter - 1);
    let dir = if rng.next_int(0, 1) == 1 { 1 } else { -1 };
    let mut best = Vec::new();
    let mut best_spacing = -1;
    for phase in 0..12 {
        let mut slots: Vec<PlayerStartSlot> = vec![];
        let mut spacing = i32::MAX;
        for i in 0..seats {
            let t = (start
                + phase * perimeter / (12 * seats)
                + dir * (i * perimeter / seats)
                + perimeter)
                % perimeter;
            let (x, y) = if t < w {
                (t, 0)
            } else if t < w + h {
                (w, t - w)
            } else if t < 2 * w + h {
                (2 * w + h - t, h)
            } else {
                (0, perimeter - t)
            };
            let slot = PlayerStartSlot {
                player_index: i,
                tile_x: x + mx,
                tile_y: y + my,
            };
            for o in &slots {
                spacing =
                    spacing.min((slot.tile_x - o.tile_x).pow(2) + (slot.tile_y - o.tile_y).pow(2));
            }
            slots.push(slot);
        }
        if spacing > best_spacing {
            best_spacing = spacing;
            slots.truncate(n as usize);
            best = slots;
        }
    }
    best
}
