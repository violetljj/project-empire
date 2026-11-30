use super::*;
pub(in crate::mapgen) fn place_crater_veins(
    b: &mut Board,
    rng: &mut SeededRng,
    buffer: &Grid<bool>,
) -> Result<(), MapError> {
    let (w, h) = (b.w, b.h);
    let phase = rng.next_int(0, 359);
    let offset = rng.next_int(0, 2);
    for (k, (ordinary, rich)) in [
        ("gold_mine", "rich_gold_mine"),
        ("stone_mine", "rich_stone_mine"),
    ]
    .into_iter()
    .enumerate()
    {
        let yield_of = |id: &str| {
            b.registry
                .find_entity(id)
                .and_then(|def| def.resource_node.as_ref())
                .map(|node| node.initial_amount)
                .filter(|&n| n > 0)
                .ok_or_else(|| {
                    MapError::Invalid(format!(
                        "crater mineral {id} needs a positive resource yield"
                    ))
                })
        };
        let unit = yield_of(ordinary)?;
        let high = yield_of(rich)?;
        let baseline: i32 = b
            .placements
            .iter()
            .map(|p| {
                if p.def_id == ordinary {
                    unit
                } else if p.def_id == rich {
                    high
                } else {
                    0
                }
            })
            .sum();
        let extra = (18 * baseline + 5) / 10;
        let rich_count =
            2.max((72 * i64::from(extra) + 100 * i64::from(high)) / (200 * i64::from(high))) as i32;
        let normal_count = 0.max((extra - rich_count * high + unit - 1) / unit);
        let wanted = rich_count + normal_count;
        let seams: Vec<_> = (0..8)
            .map(|j| {
                let outer = j >= 4;
                let a = phase + j % 4 * 90 + k as i32 * 45 + if outer { 19 } else { 0 };
                let r = if outer { 31 } else { 9 };
                (
                    (w * 50000 + w * r * cos_deg_milli(a)) / 100000,
                    (h * 50000 + h * r * sin_deg_milli(a)) / 100000,
                )
            })
            .collect();
        let mut placed = 0;
        for r in 0..w.max(h) {
            if placed >= wanted {
                break;
            }
            for &(cx, cy) in &seams {
                for dy in -r..=r {
                    if placed >= wanted {
                        break;
                    }
                    let y = cy + dy;
                    if y < 2 || y + 2 >= h || (y + offset) % 3 == 0 {
                        continue;
                    }
                    let step = if dy.abs() == r { 1 } else { 1.max(2 * r) };
                    for dx in (-r..=r).step_by(step as usize) {
                        if placed >= wanted {
                            break;
                        }
                        let x = cx + dx;
                        if x < 2 || x + 2 >= w || (x + offset) % 5 == 0 {
                            continue;
                        }
                        let i = y * w + x;
                        let face = if (y + offset) % 3 == 1 { i - w } else { i + w };
                        if buffer[i]
                            || buffer[face]
                            || [face, face - 1, face + 1]
                                .into_iter()
                                .any(|t| b.terrain[t] == DeepWater)
                            || b.starts
                                .iter()
                                .any(|s| (s.tile_x - x).pow(2) + (s.tile_y - y).pow(2) < 81)
                        {
                            continue;
                        }
                        if b.place(
                            if placed < rich_count { rich } else { ordinary },
                            x,
                            y,
                            true,
                            false,
                        ) {
                            b.woodland[i] = 0;
                            b.woodland[face] = 0;
                            placed += 1;
                        }
                    }
                }
            }
        }
        let mut short = extra - placed.min(rich_count) * high - 0.max(placed - rich_count) * unit;
        for r in 1..w.max(h) {
            if short <= 0 {
                break;
            }
            for dy in -r..=r {
                if short <= 0 {
                    break;
                }
                let y = h / 2 + dy;
                if y < 2 || y + 2 >= h {
                    continue;
                }
                let step = if dy.abs() == r { 1 } else { 2 * r };
                for dx in (-r..=r).step_by(step as usize) {
                    if short <= 0 {
                        break;
                    }
                    let x = w / 2 + dx;
                    if x < 2 || x + 2 >= w || (x + y) % 2 != k as i32 {
                        continue;
                    }
                    let i = y * w + x;
                    if b.starts
                        .iter()
                        .any(|s| (s.tile_x - x).pow(2) + (s.tile_y - y).pow(2) <= 36)
                        || !b.neighbors(i).any(|t| {
                            b.reserved[t]
                                && !b.blocked[t]
                                && b.terrain[t] != DeepWater
                                && (b.elevation[t] - b.elevation[i]).abs() <= 1
                        })
                    {
                        continue;
                    }
                    if b.place(rich, x, y, true, false) {
                        b.woodland[i] = 0;
                        short -= high;
                    }
                }
            }
        }
    }
    Ok(())
}
