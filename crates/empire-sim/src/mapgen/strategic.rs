//! Fit neutral objectives to reflected design anchors while preserving a walkable apron around the actual declared footprint.
use super::*;
type Qualifier<'a> = &'a dyn Fn(&Board, i32, i32) -> bool;

fn clear(b: &Board, x: i32, y: i32, w: i32, h: i32) -> bool {
    if x < 1 || y < 1 || x + w >= b.w || y + h >= b.h {
        return false;
    }
    for dy in -1..=h {
        for dx in -1..=w {
            let i = (y + dy) * b.w + x + dx;
            if b.occupied[i]
                || b.blocked[i]
                || matches!(b.terrain[i], DeepWater | ShallowWater)
                || (0..w).contains(&dx) && (0..h).contains(&dy) && b.reserved[i]
            {
                return false;
            }
        }
    }
    true
}
fn landmark(
    b: &mut Board,
    id: &str,
    size: (i32, i32),
    anchor: (i32, i32),
    pair: bool,
    qualifies: Qualifier,
) -> Result<(), MapError> {
    let (w, h) = size;
    let (ax, ay) = anchor;
    let clear_sq = (b.w.min(b.h) / 9).clamp(7, 23).pow(2);
    let fits = |b: &Board, x, y| {
        clear(b, x, y, w, h)
            && b.starts.iter().all(|s| {
                (x + (w >> 1) - s.tile_x).pow(2) + (y + (h >> 1) - s.tile_y).pow(2) >= clear_sq
            })
            && (!has_habitat(id) || b.can_settle(id, y * b.w + x))
            && qualifies(b, x, y)
    };
    let stamp = |b: &mut Board, x, y| {
        b.place(id, x, y, true, false);
        for row in y - 1..=y + h {
            b.reserved
                .fill(row * b.w + x - 1, row * b.w + x + w + 1, true);
        }
    };
    for ring in 0..b.w + b.h {
        for dx in -ring..=ring {
            let x = ax + dx;
            let dy = ring - dx.abs();
            for y in [ay - dy, ay + dy]
                .into_iter()
                .take(if dy == 0 { 1 } else { 2 })
            {
                if !fits(b, x, y) {
                    continue;
                }
                let (mx, my) = (b.w - w - x, b.h - h - y);
                if pair && ((x - mx).abs() < w + 2 && (y - my).abs() < h + 2 || !fits(b, mx, my)) {
                    continue;
                }
                stamp(b, x, y);
                if pair {
                    stamp(b, mx, my);
                }
                return Ok(());
            }
        }
    }
    Err(MapError::Layout(format!("no neutral ground for {id}")))
}
fn anywhere(_: &Board, _: i32, _: i32) -> bool {
    true
}
fn cultural_sites(b: &mut Board) -> Result<bool, MapError> {
    if cultural::cultural_tree(b).is_none() {
        return Ok(false);
    }
    let biome = b.template.biome.as_str();
    let (cx, cy) = (b.w / 2, b.h / 2);
    let span = b.w.min(b.h);
    let step = 4.max(span / 12);
    let pair =
        |b: &mut Board, id, dx, dy| landmark(b, id, (1, 1), (cx + dx, cy + dy), true, &anywhere);
    if biome == "desert_oasis" {
        landmark(
            b,
            "trade_waystation",
            (2, 2),
            (cx - 1, cy - 1),
            false,
            &anywhere,
        )?;
        pair(b, "rich_gold_mine", step, -2)?;
        pair(b, "rich_gold_mine", -step + 2, -step)?;
        pair(b, "rich_stone_mine", 2 * step, step)?;
        pair(b, "sacred_site", 2 * step, -step)?;
        return Ok(true);
    } else if biome == "european_valley" {
        pair(b, "rich_stone_mine", -step, step * 2)?;
        pair(b, "rich_gold_mine", -2 * step, step)?;
        pair(b, "sacred_site", 2 * step, 0)?;
    } else {
        landmark(b, "sacred_site", (1, 1), (cx, cy), false, &anywhere)?;
        if matches!(biome, "japanese_sakura" | "nordic_fjord")
            && !b.placements.iter().any(|p| {
                p.def_id == "relic" && (p.tile_x - cx).pow(2) + (p.tile_y - cy).pow(2) <= 25
            })
        {
            landmark(b, "relic", (1, 1), (cx - 2, cy + 2), false, &anywhere)?;
        }
        let ridge = |b: &Board, x: i32, y: i32| {
            b.elevation[y * b.w + x] >= 2
                && (x - cx).pow(2) + (y - cy).pow(2) > (span / 4).pow(2)
                && b.starts.iter().all(|s| {
                    (x - s.tile_x).pow(2) + (y - s.tile_y).pow(2) >= 14.min(span / 7).pow(2)
                })
        };
        if biome == "japanese_sakura" {
            for side in [-1, 1] {
                landmark(
                    b,
                    "rich_gold_mine",
                    (1, 1),
                    (cx + side * 5 * step, cy - side * 3 * step),
                    false,
                    &ridge,
                )?;
                landmark(
                    b,
                    "rich_stone_mine",
                    (1, 1),
                    (cx + side * 5 * step, cy - side * (3 * step - 3)),
                    false,
                    &ridge,
                )?;
            }
        } else {
            if biome == "nordic_fjord" {
                let fjord =
                    |b: &Board, x, y| (2 * x + 1 - b.w) * (2 * y + 1 - b.h) > 0 && ridge(b, x, y);
                landmark(
                    b,
                    "rich_gold_mine",
                    (1, 1),
                    (cx - 3 * step, cy - 2 * step),
                    true,
                    &fjord,
                )?;
                landmark(
                    b,
                    "relic",
                    (1, 1),
                    (cx - 3 * step + 3, cy - 2 * step),
                    true,
                    &fjord,
                )?;
            }
            pair(b, "rich_gold_mine", 3, 2)?;
            pair(b, "rich_stone_mine", -step * 2, step)?;
        }
        if b.starts.len() >= 5 {
            pair(b, "sacred_site", 2 * step, -step)?;
        }
    }
    landmark(
        b,
        "trade_waystation",
        (2, 2),
        (cx + step, cy - step),
        true,
        &anywhere,
    )?;
    Ok(true)
}
pub(super) fn place_strategic_sites(b: &mut Board) -> Result<(), MapError> {
    let (w, h) = (b.w, b.h);
    let span = w.min(h);
    let seats = b.starts.len();
    let (cx, cy) = (w / 2, h / 2);
    let desert = b.template_id == "silk_road_oasis";
    let crown = b.template_id == "imperial_crown";
    let river = b.template_id == "twin_rivers";
    let (ex, ey) = (2.max(w / 16), 2.max(h / 16));
    landmark(
        b,
        "neutral_market",
        (2, 2),
        (ex, if desert { cy - 2 } else { ey }),
        true,
        &anywhere,
    )?;
    if extreme::is_compact_black_forest(b) {
        return landmark(b, "sacred_site", (1, 1), (cx, cy), false, &anywhere);
    }
    if seats >= 5 || span >= 144 {
        landmark(
            b,
            "neutral_market",
            (2, 2),
            (if desert { cx - 1 } else { w - ex - 2 }, ey),
            true,
            &anywhere,
        )?;
    }
    if cultural_sites(b)? {
        return Ok(());
    }
    let objectives: Vec<_> = b
        .registry
        .entities()
        .iter()
        .filter(|d| d.is_trade_waystation || d.gather_rate_multiplier_pct > 100)
        .collect();
    for ring in 0..if seats >= 6 || span >= 128 { 2 } else { 1 } {
        for (index, def) in objectives.iter().enumerate() {
            let index = index as i32;
            let radius = if ring != 0 {
                span * 5 / 16
            } else {
                span / if crown { 15 } else { 6 }
            };
            let deg = 180 * index / objectives.len() as i32 + ring * 45;
            let (mut dx, mut dy) = (
                radius * cos_deg_milli(deg) / 1000,
                radius * sin_deg_milli(deg) / 1000,
            );
            if river && ring == 0 {
                let along = 4.max(span * (index + 1) / 18);
                (dx, dy) = if h >= w {
                    (index - 1, along)
                } else {
                    (along, index - 1)
                };
            }
            landmark(
                b,
                &def.id,
                (def.footprint.tiles_x, def.footprint.tiles_y),
                (cx + dx, cy - dy),
                true,
                &anywhere,
            )?;
        }
    }
    if seats >= 5 || river || crown {
        landmark(b, "sacred_site", (1, 1), (cx, cy), false, &anywhere)?;
    }
    landmark(
        b,
        "sacred_site",
        (1, 1),
        (cx - w / 6, cy - h / 8),
        true,
        &anywhere,
    )?;
    if seats >= 5 && span >= 96 {
        landmark(
            b,
            "sacred_site",
            (1, 1),
            (cx + w / 5, cy - h / 5),
            true,
            &anywhere,
        )?;
    }
    Ok(())
}
