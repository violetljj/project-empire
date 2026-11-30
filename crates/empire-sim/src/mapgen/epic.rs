//! Tile-centred design coordinates run from −128 to +128. Quantised contours and independent noise grids locate the classic template terrain and woodland.
use super::*;
fn wave(position: i32, period: i32, amplitude: i32) -> i32 {
    sin_deg_milli(position * 360 / period) * amplitude / 1000
}
fn twin_rivers(b: &mut Board, rng: &mut SeededRng) {
    let vertical = b.h >= b.w;
    let length = b.w.max(b.h);
    let span = b.w.min(b.h);
    let towns = b
        .starts
        .iter()
        .map(|s| if vertical { s.tile_x } else { s.tile_y });
    let left = towns
        .clone()
        .filter(|v| 2 * v < span)
        .map(|v| v + 7)
        .fold(1, i32::max);
    let right = towns
        .filter(|v| 2 * v >= span)
        .map(|v| v - 7)
        .fold(span - 2, i32::min);
    let available = right - left + 1;
    let channel = 2.max((span / 12).min((available - 5) / 3));
    let amplitude = 0.max((available - 2 * channel - 5) / 6);
    let narrow = 3.max((span / 12).min(available - 2 * channel - 2 * amplitude));
    let broad = narrow.max((span / 5).min(available - 2 * channel - 2 * amplitude));
    let count = if span >= 144 && b.starts.len() >= 5 {
        4
    } else if span >= 96 || b.starts.len() >= 5 {
        3
    } else {
        2
    };
    let mut fords = Grid::new(length, false);
    let radius = (length / 48).clamp(1, 4);
    for f in 0..count {
        let row = (2 * f + 1) * length / (2 * count);
        fords.fill(row - radius, row + radius + 1, true);
    }
    let sign = if rng.next_int(0, 1) != 0 { 1 } else { -1 };
    for y in 0..length {
        let center = ((left + right) >> 1) + sign * wave(y, length, amplitude);
        let bulge = length - (2 * y - length).abs();
        let island = narrow + (broad - narrow) * bulge * bulge / (length * length);
        let start =
            left.max((right + 1 - 2 * channel - island).min(center - channel - (island >> 1)));
        let near = (y - length * 35 / 100)
            .abs()
            .min((y - length * 65 / 100).abs());
        let shoulder = 0.max((channel - 10 - near) >> 1);
        for p in -1..=2 * channel + island {
            let x = start + p;
            let i = if vertical { y * b.w + x } else { x * b.w + y };
            let in_left = (0..channel).contains(&p);
            let in_right = (channel + island..2 * channel + island).contains(&p);
            if in_left || in_right {
                let bank = if in_right { p - channel - island } else { p };
                let depth = bank.min(channel - 1 - bank) - shoulder;
                b.terrain[i] = if depth < 0 {
                    Sand
                } else if fords[y] || channel >= 5 && depth == 0 {
                    ShallowWater
                } else {
                    DeepWater
                };
                b.elevation[i] = i32::from(depth < 0);
                b.woodland[i] = 0;
            } else if p < 0
                || p == channel
                || p == channel + island - 1
                || p == 2 * channel + island
            {
                b.terrain[i] = Sand;
                b.elevation[i] = 1;
                b.woodland[i] = 0;
            } else if (2 * y - length).abs() * 3 < length
                && p > channel + 1
                && p < channel + island - 2
            {
                b.elevation[i] = 2;
                b.terrain[i] = Meadow;
                b.woodland[i] = 0;
            }
        }
    }
}
pub(super) fn paint_landscape(b: &mut Board, rng: &mut SeededRng) {
    let (w, h) = (b.w, b.h);
    let span = w.min(h);
    let id = b.template.id.as_str();
    let canopy = noise_field(w, h, 4.max(span / 14), rng);
    let grain = noise_field(w, h, 3.max(span / 34), rng);
    let phase = rng.next_int(-12, 12);
    let eight = b.starts.len() >= 5 || span >= 144;
    for y in 0..h {
        let ny = (2 * y + 1 - h) * 128 / h;
        let ay = ny.abs();
        let cut = wave(ny - phase, 190, 13);
        for x in 0..w {
            let i = y * w + x;
            let nx = (2 * x + 1 - w) * 128 / w;
            let ax = nx.abs();
            let turn = wave(nx + phase, 210, 15);
            let (long, short) = (ax.max(ay), ax.min(ay));
            let radius = long + (short >> 2);
            let (grove, detail) = (canopy[i], grain[i]);
            let ripple = (grove - 128) >> 5;
            let mut ground = if grove < 113 { Meadow } else { Grass };
            let mut z = 1;
            let mut tree = 0;
            match id {
                "imperial_crown" => {
                    let terrace = long.max((ax + ay) * 7 / 10);
                    let gate = short < 7 || eight && (ax - ay).abs() < 9;
                    let bank = if short < 28 {
                        59.max(51 + (768 + span - 1) / span)
                    } else {
                        59
                    };
                    z = if terrace < 25 {
                        4
                    } else if terrace < 35 {
                        3
                    } else if terrace < 45 {
                        2
                    } else {
                        1
                    };
                    if terrace < 45 {
                        ground = if terrace < 19 || grove > 118 {
                            Rock
                        } else {
                            Meadow
                        };
                    }
                    if (51..=bank).contains(&terrace) {
                        ground = if gate || !(53..=57).contains(&terrace) {
                            ShallowWater
                        } else {
                            DeepWater
                        };
                        z = 0;
                    } else if (49..=bank + 3).contains(&terrace) {
                        ground = Sand;
                    } else if terrace > 76 && grove + ((detail - 128) >> 2) > 146 {
                        tree = if grove > 178 { 1 } else { 2 };
                    }
                }
                "highland_fjords" => {
                    let bend = if nx * ny < 0 { cut } else { -cut };
                    let landfall = 0.max((ay - 56).abs() - 5);
                    let half_width = (5 + (long >> 3) + ripple).min((1000 + w - 1) / w + landfall);
                    let shore = (ax - ay + bend).abs() - half_width;
                    let sill = (long - 49).abs() < 6 || (long - 95).abs() < 8;
                    if long > 29 && shore < 0 {
                        ground = if sill || shore > -4 || long < 35 {
                            ShallowWater
                        } else {
                            DeepWater
                        };
                        z = 0;
                    } else if long > 26 && shore < 4 {
                        ground = Sand;
                    } else {
                        z = if shore > 40 && long < 107 {
                            3
                        } else if shore > 24 && long < 114 {
                            2
                        } else {
                            1
                        };
                        if z == 3 && grove < 118 {
                            ground = Rock;
                        }
                        if long > 18 && shore > 6 && grove + (detail >> 3) > 168 {
                            tree = if z > 1 { 1 } else { 2 };
                        }
                    }
                }
                "frostspine_highlands" => {
                    let crest = long + (short >> 1) + ripple;
                    let saddle = short < 12 || eight && (ax - ay).abs() < 9;
                    z = if crest < 49 {
                        4
                    } else if crest < if saddle { 66 } else { 55 } {
                        3
                    } else if crest < 83 {
                        2
                    } else {
                        1
                    };
                    if z == 4 {
                        ground = Snow;
                    } else if z > 1 {
                        ground = Rock;
                    }
                    if !saddle && (crest > 35 && crest < 79 && grove > 121 || z == 1 && grove > 167)
                    {
                        tree = if z > 1 { 1 } else { 2 };
                    }
                }
                "silk_road_oasis" => {
                    let bowl = 4 * nx * nx + 9 * ny * ny;
                    let tongue = 4 * nx * nx + 9 * (ny + 46).pow(2);
                    let rim = 122 + ripple;
                    if bowl < rim * rim && tongue > 114 * 114 {
                        ground = if bowl < 109 * 109 && tongue > 131 * 131 && ny > 13 && nx < 25 {
                            DeepWater
                        } else {
                            ShallowWater
                        };
                        z = 0;
                    } else {
                        let green = bowl < (rim + 36).pow(2) && tongue > 70 * 70;
                        ground = if green {
                            if grove > 115 { Meadow } else { Grass }
                        } else {
                            Sand
                        };
                        let dune = (ny + (nx >> 2) + turn + 256) % 33;
                        z = if !green && dune > 20 + ripple { 2 } else { 1 };
                        if green && grove + (detail >> 3) > 137 {
                            tree = 3;
                        }
                    }
                }
                "golden_basin" => {
                    let ring = radius + ripple;
                    let gap = short < 11 || (ax - ay).abs() < 11;
                    z = if ring < 24 {
                        3
                    } else if ring < 40 {
                        2
                    } else if ring < 49 {
                        3
                    } else if ring < 61 {
                        4
                    } else if ring < 70 {
                        3
                    } else if ring < 81 {
                        2
                    } else {
                        1
                    };
                    if gap && (36..81).contains(&ring) {
                        z = 2;
                    }
                    if ring < 23 || ring > 43 && ring < 66 && !gap {
                        ground = Rock;
                    }
                    if ring > 72 && grove + ((detail - 128) >> 2) > 147 {
                        tree = if grove > 172 { 1 } else { 2 };
                    }
                }
                "blackwood_pass" => {
                    let valley = (nx - cut).abs().min((ny - turn).abs());
                    let dell = (ax - 52).abs() + (ay - 48).abs() + ripple;
                    z = if valley > 23 && grove > 122 { 2 } else { 1 };
                    if valley > 6 + ripple
                        && dell > 15
                        && grove + 60.min(valley) + (detail >> 3) > 153
                    {
                        tree = if detail > 156 { 2 } else { 1 };
                    } else {
                        ground = Meadow;
                    }
                }
                "twin_rivers" => {
                    z = if long > 72 && grove > 119 { 2 } else { 1 };
                    if grove + ((detail - 128) >> 2) > 152 {
                        tree = if detail > 120 { 2 } else { 1 };
                    }
                }
                _ => {
                    let mesa = (((ax - 47).abs() * 5) >> 2) + (ay - 42).abs() + ripple;
                    z = if mesa < 13 {
                        3
                    } else if mesa < 24 {
                        2
                    } else {
                        1
                    };
                    if mesa < 17 {
                        ground = if grove > 158 { Rock } else { Meadow };
                    }
                    let stream = (ny - turn + nx / 6).abs();
                    let shore = 4.max((280 + h - 1) / h);
                    let ford = (ax - 98).abs() < 8;
                    if stream <= shore {
                        ground = if ford || stream > shore - 2 {
                            ShallowWater
                        } else {
                            DeepWater
                        };
                        z = 0;
                    } else if stream <= shore + 2 {
                        ground = Sand;
                    } else if (radius - 84 - ripple).abs() < 8 && grove + (detail >> 3) > 97
                        || radius > 101 && grove > 180
                    {
                        tree = if detail < 118 { 1 } else { 2 };
                    }
                }
            }
            if b.local[i] > 0 && id == "highland_fjords" {
                let s = &b.starts[(b.local[i] - 1) as usize];
                let d = (x - s.tile_x).pow(2) + (y - s.tile_y).pow(2);
                if d < (12 + ripple).pow(2) {
                    ground = Meadow;
                    z = 1;
                    tree = 0;
                } else if d < (15 + ripple).pow(2) && ground == DeepWater {
                    ground = ShallowWater;
                }
            }
            b.elevation[i] = z;
            b.terrain[i] = ground;
            b.woodland[i] = tree;
        }
    }
    if id == "twin_rivers" {
        twin_rivers(b, rng);
    }
    for i in 0..w * h {
        if i % w != 0 {
            b.elevation[i] = b.elevation[i].min(b.elevation[i - 1] + 1);
        }
        if i >= w {
            b.elevation[i] = b.elevation[i].min(b.elevation[i - w] + 1);
        }
    }
    for i in (0..w * h).rev() {
        if i % w != w - 1 {
            b.elevation[i] = b.elevation[i].min(b.elevation[i + 1] + 1);
        }
        if i + w < w * h {
            b.elevation[i] = b.elevation[i].min(b.elevation[i + w] + 1);
        }
    }
}
