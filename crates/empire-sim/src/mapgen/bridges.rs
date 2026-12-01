//! Survey wet transects across every lane, then stamp abutments and reserve both approaches. Failed crossings discard the candidate board.
use super::*;
use MapBridgeStyle::{EastAsia, Stone, Wood};
fn style_for(id: &str) -> Option<MapBridgeStyle> {
    match id {
        "open_plains" => Some(Wood),
        "jiangnan_mist" | "sakura_shrine" => Some(EastAsia),
        "twin_rivers" | "rhine_castles" | "valhalla_fjord" | "highland_fjords"
        | "imperial_crown" => Some(Stone),
        _ => None,
    }
}
struct Survey {
    lanes: i32,
    allow_ford: bool,
    whole_river: bool,
}
fn crossing(
    b: &mut Board,
    horizontal: bool,
    along_pct: i32,
    across_pct: i32,
    style: MapBridgeStyle,
    s: &Survey,
) {
    let (along, across) = if horizontal { (b.w, b.h) } else { (b.h, b.w) };
    let w = b.w;
    let target = along * along_pct / 100;
    let line = across * across_pct / 100;
    let index = |u, v| if horizontal { v * w + u } else { u * w + v };
    let wet = |b: &Board, u, v| matches!(b.terrain[index(u, v)], ShallowWater | DeepWater);
    let radius = if s.whole_river {
        across
    } else {
        (across / 12).clamp(4, 12)
    };
    let first = if s.lanes == 3 { -1 } else { 0 };
    let shrine = b.template.biome == "japanese_sakura";
    let min_span = if shrine { 9 } else { 7 };
    let max_span = if shrine || b.template.biome == "european_valley" {
        14
    } else {
        16
    };
    let mut best = None;
    let mut cost = i32::MAX;
    for v in (line - radius).max(2)..=(line + radius).min(across - 3) {
        let mut u = 2;
        while u < along - 2 {
            if !wet(b, u, v) || wet(b, u - 1, v) {
                u += 1;
                continue;
            }
            let begin = u;
            while u < along - 1 && wet(b, u, v) {
                u += 1;
            }
            let end = u;
            u += 1;
            let mid = (begin + end - 1) >> 1;
            if end - begin + 2 > max_span
                || !s.whole_river && (mid - target).abs() * 7 > 35.max(along)
            {
                continue;
            }
            let (mut a, mut z) = (begin - 1, end);
            let (mut inner_left, mut inner_right) = (a, z);
            for lane in v + first..=v + 1 {
                if !wet(b, mid, lane) {
                    inner_right = -1;
                    break;
                }
                let (mut left, mut right) = (mid, mid);
                while left > 0 && wet(b, left, lane) {
                    left -= 1;
                }
                while right < along - 1 && wet(b, right, lane) {
                    right += 1;
                }
                a = a.min(left);
                z = z.max(right);
                inner_left = inner_left.max(left);
                inner_right = inner_right.min(right);
            }
            let extra = 0.max(min_span - (z - a + 1));
            a -= extra >> 1;
            z += extra - (extra >> 1);
            if a < 2
                || z > along - 3
                || z - a + 1 > max_span
                || inner_left - a > 2
                || z - inner_right > 2
            {
                continue;
            }
            let mut clear = true;
            let mut deep = false;
            'lanes: for lane in v + first..=v + 1 {
                for p in a - 1..=z + 1 {
                    let i = index(p, lane);
                    let inside = p > a && p < z;
                    let water = wet(b, p, lane);
                    if b.occupied[i]
                        || b.reserved[i]
                        || b.blocked[i]
                        || !water && b.elevation[i] > 2
                        || !inside && water
                    {
                        clear = false;
                        break 'lanes;
                    }
                    if inside && !water && b.local[i] > 0 {
                        let home = &b.starts[(b.local[i] - 1) as usize];
                        if (i % w - home.tile_x).pow(2) + (i / w - home.tile_y).pow(2) <= 36 {
                            clear = false;
                            break 'lanes;
                        }
                    }
                    deep |= b.terrain[i] == DeepWater;
                }
            }
            if !clear || !deep && !s.allow_ford {
                continue;
            }
            let score = 4 * (v - line).abs() + 3 * (mid - target).abs() + z - a;
            if score < cost {
                cost = score;
                best = Some((a, z, v));
            }
        }
    }
    let Some((a, z, v)) = best else {
        return;
    };
    let axis = if horizontal { 'x' } else { 'y' };
    stamp_deck(
        b,
        MapBridge {
            id: format!("bridge_{axis}_{a}_{v}"),
            style,
            start_tile_x: if horizontal { a } else { v },
            start_tile_y: if horizontal { v } else { a },
            end_tile_x: if horizontal { z } else { v },
            end_tile_y: if horizontal { v } else { z },
            width_tiles: s.lanes,
            deck_height_offset: match style {
                Stone => 0.4,
                EastAsia => 0.32,
                Wood => 0.2,
            },
        },
    );
}

/// Deck and approaches share the MapDocument footprint, including the positive extra even lane.
pub(super) fn stamp_deck(b: &mut Board, bridge: MapBridge) {
    let horizontal = bridge.start_tile_y == bridge.end_tile_y;
    let (a, z, v) = if horizontal {
        (bridge.start_tile_x, bridge.end_tile_x, bridge.start_tile_y)
    } else {
        (bridge.start_tile_y, bridge.end_tile_y, bridge.start_tile_x)
    };
    let (a, z) = (a.min(z), a.max(z));
    let first = v - (bridge.width_tiles - 1) / 2;
    for lane in first..first + bridge.width_tiles {
        for p in a - 1..=z + 1 {
            let i = if horizontal {
                lane * b.w + p
            } else {
                p * b.w + lane
            };
            b.reserved[i] = true;
            b.woodland[i] = 0;
            if (a..=z).contains(&p) {
                b.bridge_deck[i] = true;
            }
            if p <= a || p >= z {
                b.terrain[i] = Dirt;
                b.elevation[i] = 1;
            } else if !matches!(b.terrain[i], ShallowWater | DeepWater) {
                b.terrain[i] = ShallowWater;
                b.elevation[i] = 0;
            }
        }
    }
    b.bridges.push(bridge);
}
pub(super) fn place_bridges(b: &mut Board) -> Result<(), MapError> {
    let id = b.template.id.as_str();
    let bio = b.template.biome.as_str();
    let horizontal = b.h >= b.w;
    let survey = Survey {
        lanes: 3,
        allow_ford: false,
        whole_river: false,
    };
    let mut cross = |h, a, v, s| crossing(b, h, a, v, s, &survey);
    match (id, bio) {
        ("open_plains", _) => {
            for x in [23, 50, 77] {
                cross(false, 50, x, Wood);
            }
        }
        ("twin_rivers", _) => {
            for v in [35, 65] {
                for u in [42, 58] {
                    cross(horizontal, u, v, Stone);
                }
            }
        }
        (_, "european_valley") => {
            for v in [17, 49, 82] {
                cross(true, 50 + (v - 50) * 59 / 100, v, Stone);
            }
        }
        (_, "east_asia_jiangnan") => {
            for v in [29, 50, 71] {
                for h in [true, false] {
                    for u in [18, 39, 61, 82] {
                        cross(h, u, v, EastAsia);
                    }
                }
            }
        }
        (_, "japanese_sakura") | ("imperial_crown", _) => {
            for h in [true, false] {
                for u in [25, 75] {
                    cross(
                        h,
                        u,
                        50,
                        if bio == "japanese_sakura" {
                            EastAsia
                        } else {
                            Stone
                        },
                    );
                }
            }
        }
        ("highland_fjords", _) => {
            for u in [28, 72] {
                for v in [28, 72] {
                    cross(true, u, v, Stone);
                }
            }
        }
        (_, "nordic_fjord") => {
            cross(true, 41, 47, Stone);
            cross(true, 59, 53, Stone);
        }
        _ => {}
    }
    let Some(style) = style_for(id) else {
        return Ok(());
    };
    if !b.bridges.is_empty() {
        return Ok(());
    }
    for ford in [false, true] {
        for h in [true, false] {
            crossing(
                b,
                h,
                50,
                50,
                style,
                &Survey {
                    lanes: 2,
                    allow_ford: ford,
                    whole_river: true,
                },
            );
            if !b.bridges.is_empty() {
                return Ok(());
            }
        }
    }
    Err(MapError::Layout(format!(
        "no unobstructed river crossing on {id}"
    )))
}
pub(super) fn certify_bridges(b: &Board, reached: &Grid<bool>) -> Result<(), MapError> {
    if b.bridges.is_empty() && style_for(&b.template.id).is_some() {
        return Err(MapError::Layout("missing river crossing".into()));
    }
    for bridge in &b.bridges {
        let horizontal = bridge.start_tile_y == bridge.end_tile_y;
        let w = b.w;
        let (a, z, mid, along, across) = if horizontal {
            (
                bridge.start_tile_x,
                bridge.end_tile_x,
                bridge.start_tile_y,
                w,
                b.h,
            )
        } else {
            (
                bridge.start_tile_y,
                bridge.end_tile_y,
                bridge.start_tile_x,
                b.h,
                w,
            )
        };
        let (start, end) = (a.min(z), a.max(z));
        let left = (bridge.width_tiles - 1) / 2;
        let right = bridge.width_tiles - 1 - left;
        if start < 1 || end >= along - 1 || mid - left < 0 || mid + right >= across {
            return Err(MapError::Layout(format!("missing bank for {}", bridge.id)));
        }
        for lane in mid - left..=mid + right {
            for pos in start - 1..=end + 1 {
                let i = if horizontal {
                    lane * w + pos
                } else {
                    pos * w + lane
                };
                let wet = matches!(b.terrain[i], DeepWater | ShallowWater);
                if !reached[i]
                    || b.blocked[i]
                    || (start..=end).contains(&pos) && !b.bridge_deck[i]
                    || wet != (pos > start && pos < end)
                    || pos > start - 1
                        && (b.elevation[i] - b.elevation[i - if horizontal { 1 } else { w }]).abs()
                            > 1
                {
                    return Err(MapError::Layout(format!(
                        "broken crossing {} at {i}",
                        bridge.id
                    )));
                }
            }
        }
    }
    Ok(())
}
