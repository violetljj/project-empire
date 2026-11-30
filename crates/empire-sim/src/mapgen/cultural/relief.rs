use super::*;
type Surface = (TerrainType, i32, i32);
fn wave(coord: i32, phase: i32) -> i32 {
    sin_deg_milli(coord * 180 / 1000 + phase)
}
fn octagon(u: i32, v: i32) -> i32 {
    u.abs().max(v.abs()) + u.abs().min(v.abs()) * 3 / 8
}
fn tree(grain: i32, threshold: i32, species: i32) -> i32 {
    if grain > threshold { species } else { 0 }
}
pub(super) fn rhine_axis(v: i32, phase: i32) -> i32 {
    v * 59 / 100 + wave(v * 2, phase) / 25
}
pub(super) fn canals(u: i32, v: i32, grain: i32, phase: i32) -> Surface {
    let (bx, by) = (wave(v * 2, phase) / 32, wave(u * 2, phase + 70) / 30);
    let (mut vertical, mut horizontal) = (2000, 2000);
    for lane in [-630, -218, 226, 648] {
        vertical = vertical.min((u - lane - bx).abs());
        horizontal = horizontal.min((v - lane - by).abs());
    }
    let bank = vertical.min(horizontal);
    if bank < 38 {
        let along = (if vertical < horizontal { v } else { u }).abs();
        let ford = along.min((along - 428).abs()).min((along - 825).abs()) < 48;
        return (
            if bank < 24 && !ford {
                DeepWater
            } else {
                ShallowWater
            },
            0,
            0,
        );
    }
    let inner = octagon(u, v);
    (
        if inner < 106 {
            Rock
        } else if bank < 66 || grain < 120 {
            Meadow
        } else {
            Grass
        },
        if inner < 108 { 2 } else { 1 },
        if inner < 125 { 0 } else { tree(grain, 119, 2) },
    )
}
pub(super) fn shrine(u: i32, v: i32, grain: i32, phase: i32, w: i32, h: i32) -> Surface {
    let r = octagon(u, v);
    let moat = (r - 520 - wave(u * 3 + v, phase) / 25).abs();
    let diagonal = (u.abs() - v.abs()).abs() < 19;
    let along = u.abs().min(v.abs());
    let path = along < 19 || diagonal;
    let cross = if u.abs() > v.abs() { w } else { h };
    let half = 95.min(9000 / cross + 0.max(along - 55));
    if moat < half && !diagonal {
        return (
            if 2 * moat < half {
                DeepWater
            } else {
                ShallowWater
            },
            0,
            0,
        );
    }
    let z = if r < 135 {
        3
    } else if r < 298 {
        2
    } else if r < 463 {
        1
    } else if r < 622 {
        0
    } else if r > 870 && grain > 105 {
        2
    } else {
        1
    };
    (
        if path {
            Dirt
        } else if r < 146 {
            Rock
        } else if grain < 118 {
            Meadow
        } else {
            Grass
        },
        z,
        if path || r < 138 {
            0
        } else {
            tree(grain, 122, 2)
        },
    )
}
pub(super) fn rhine(u: i32, v: i32, grain: i32, phase: i32, w: i32, h: i32) -> Surface {
    let band = 22.max((3900 + h - 1) / h);
    let bank = (u - rhine_axis(v, phase)).abs();
    let reach = (v + 660).abs().min((v + 20).abs()).min((v - 640).abs());
    let half = 198.min(10000 / w + 0.max(reach - 42));
    if bank < half {
        let ford = (v + 632).abs().min(v.abs()).min((v - 618).abs()) < band;
        return (
            if ford || 5 * bank > 4 * half {
                ShallowWater
            } else {
                DeepWater
            },
            0,
            0,
        );
    }
    let z = if bank < 254 {
        1
    } else if bank < 331 {
        2
    } else if bank < 490 {
        3
    } else {
        4
    };
    (
        if z == 2 || z >= 3 && grain < 108 {
            Rock
        } else if grain > 135 {
            Grass
        } else {
            Meadow
        },
        z,
        tree(grain, if z == 2 { 159 } else { 119 }, 2),
    )
}
pub(super) fn oasis(u: i32, v: i32, grain: i32, phase: i32) -> Surface {
    let shift = wave(100, phase) / 17;
    let mut margin = 1000;
    for (x, y, a, b) in [
        (-485, -124 + shift, 330, 244),
        (449, 135 - shift, 331, 250),
        (-10, -650, 255, 166),
    ] {
        let (dx, dy) = (u - x, v - y);
        let ellipse = 100 * dx * dx / (a * a) + 100 * dy * dy / (b * b);
        let notch =
            100 * (dx - a * 3 / 5).pow(2) / (a * a) + 100 * (dy + b * 3 / 5).pow(2) / (b * b);
        margin = margin.min((ellipse - 100).max(50 - notch));
    }
    if margin < 0 {
        return (
            if margin < -17 {
                DeepWater
            } else {
                ShallowWater
            },
            0,
            0,
        );
    }
    if margin < 38 {
        return (
            if margin < 10 { Sand } else { Meadow },
            1,
            tree(grain, 69, 3),
        );
    }
    let dune = wave(u * 3 + v * 5, phase) + 3 * (grain - 128);
    let basin = octagon(u, v) < 196;
    (
        if !basin && dune > 703 { Rock } else { Sand },
        if basin {
            0
        } else if dune > 180 {
            2
        } else {
            1
        },
        if margin < 114 { tree(grain, 125, 3) } else { 0 },
    )
}
pub(super) fn fjords(u: i32, v: i32, grain: i32, phase: i32, w: i32) -> Surface {
    let rim = u.abs().max(v.abs());
    let bend = wave(u * 3, phase) / 14;
    let arm = (v - if u < 0 { 225 } else { -240 } - bend).abs() - 0.max((u.abs() - 250) / 9);
    let bay = u.abs() > 270 && arm < 50;
    let r = octagon(u, v);
    let ring = r > 112 && r < 224;
    let outside = rim > 838 + wave(u - v, phase) / 35;
    if outside || bay || ring {
        return (
            if !outside && bay && arm > 32 || ring && (r < 140 || v.abs() < 38) {
                ShallowWater
            } else {
                DeepWater
            },
            0,
            0,
        );
    }
    let landing = r < 224 + (6000 + w - 1) / w;
    let z = if rim > 765 || r < 248 {
        1
    } else if !landing && grain > 148 {
        3
    } else {
        2
    };
    (
        if z == 3 && grain > 170 { Rock } else { Snow },
        z,
        tree(grain, 125, 1),
    )
}
