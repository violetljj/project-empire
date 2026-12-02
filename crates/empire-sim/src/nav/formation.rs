use empire_contracts::generated::{FormationType, Vec2i};

use crate::math::{
    MILLI_TILE, atan2_milli_deg, cos_deg_milli, dist_milli, normalize_milli, sin_deg_milli,
};

#[cfg_attr(test, derive(serde::Deserialize))]
pub struct FormationMember {
    pub id: i32,
    pub x: i32,
    pub y: i32,
    pub rank: i32,
    pub radius: i32,
}

struct Projected {
    id: i32,
    rank: i32,
    side: i64,
    depth: i64,
}

/// Keep TS Map insertion order. Later berth reservations consume these rows in sequence.
pub fn plan_formation(
    members: &[FormationMember],
    target: &Vec2i,
    formation: FormationType,
    facing: Option<&Vec2i>,
) -> Vec<(i32, Vec2i)> {
    plan_formation_spaced(members, target, formation, facing, None)
}

pub fn plan_formation_spaced(
    members: &[FormationMember],
    target: &Vec2i,
    formation: FormationType,
    facing: Option<&Vec2i>,
    spacing: Option<i32>,
) -> Vec<(i32, Vec2i)> {
    use FormationType::{Flank, Line, Staggered};
    if members.is_empty() {
        return Vec::new();
    }
    let count = members.len() as i64;
    let center_x = members.iter().map(|m| i64::from(m.x)).sum::<i64>() / count;
    let center_y = members.iter().map(|m| i64::from(m.y)).sum::<i64>() / count;
    let (mut dx, mut dy) = facing.map_or(
        (target.x - center_x as i32, target.y - center_y as i32),
        |p| (p.x, p.y),
    );
    if dx == 0 && dy == 0 {
        dy = MILLI_TILE;
    }
    if dx.abs().max(dy.abs()) < MILLI_TILE {
        dx *= MILLI_TILE;
        dy *= MILLI_TILE;
    }
    let (fx, fy) = normalize_milli(dx, dy);
    let (fx, fy) = (i64::from(fx), i64::from(fy));
    let mut ordered: Vec<_> = members
        .iter()
        .map(|m| {
            let (x, y) = (i64::from(m.x) - center_x, i64::from(m.y) - center_y);
            Projected {
                id: m.id,
                rank: m.rank,
                side: y * fx - x * fy,
                depth: x * fx + y * fy,
            }
        })
        .collect();
    ordered.sort_by_key(|m| (m.rank, -m.depth, m.side, m.id));
    let square = (members.len() - 1).isqrt() + 1;
    let columns = if formation == Line {
        2 * square
    } else {
        square
    };
    let radius = members
        .iter()
        .map(|m| i64::from(m.radius))
        .max()
        .unwrap_or(0)
        .max(0);
    let compact = spacing.map_or_else(
        || (2 * radius + 300).max(900),
        |pitch| i64::from(pitch).max(2 * radius),
    );
    let lane = if spacing.is_some() {
        compact
    } else {
        compact.max(4 * radius + 120)
    };
    let side_pitch = if formation == Staggered {
        lane * 7 / 4
    } else {
        lane
    };
    let stagger = if formation == Staggered {
        side_pitch / 8
    } else {
        0
    };
    let loose = compact * 7 / 4;
    let depth_pitch = if formation == Staggered {
        (loose * loose - 4 * stagger * stagger).max(0).isqrt()
    } else {
        compact
    };
    let mut slots = Vec::with_capacity(members.len());
    let (mut row, mut side_sum, mut depth_sum) = (0i64, 0i64, 0i64);
    for rank in ordered.chunk_by_mut(|a, b| a.rank == b.rank) {
        let rows = rank.len().div_ceil(columns);
        let count = rank.len();
        for r in 0..rows {
            let line = &mut rank[r * count / rows..(r + 1) * count / rows];
            line.sort_by_key(|m| (m.side, -m.depth, m.id));
            let left_wing = (line.len() as i64 + row % 2) / 2;
            let first_column = (columns - line.len()) / 2;
            for (column, member) in line.iter().enumerate() {
                let mut side = (first_column + column) as i64 * side_pitch;
                if formation == Staggered {
                    side += if row % 2 == 0 { -stagger } else { stagger };
                } else if formation == Flank {
                    let wing = column as i64 - left_wing;
                    side = if wing < 0 {
                        wing * side_pitch - side_pitch / 2
                    } else {
                        (wing + 1) * side_pitch + side_pitch / 2
                    };
                }
                let depth = -row * depth_pitch;
                slots.push((member.id, side, depth));
                side_sum += side;
                depth_sum += depth;
            }
            row += 1;
        }
    }
    slots
        .into_iter()
        .map(|(id, side, depth)| {
            let (side, depth) = (side - side_sum / count, depth - depth_sum / count);
            let point = Vec2i {
                x: target.x + ((fx * depth - fy * side) / i64::from(MILLI_TILE)) as i32,
                y: target.y + ((fy * depth + fx * side) / i64::from(MILLI_TILE)) as i32,
            };
            (id, point)
        })
        .collect()
}

pub fn line_facing(
    start: &Vec2i,
    end: Option<&Vec2i>,
    facing_milli_deg: Option<i32>,
) -> Option<i32> {
    let end = end?;
    if dist_milli(start.x, start.y, end.x, end.y) < i64::from(MILLI_TILE) {
        return None;
    }
    Some(
        facing_milli_deg
            .unwrap_or_else(|| atan2_milli_deg(end.x - start.x, start.y - end.y))
            .rem_euclid(360_000),
    )
}

pub fn plan_drawn_line(
    members: &[FormationMember],
    start: &Vec2i,
    end: &Vec2i,
    facing_milli_deg: i32,
) -> Vec<(i32, Vec2i)> {
    plan_drawn_line_spaced(members, start, end, facing_milli_deg, None)
}

pub fn plan_drawn_line_spaced(
    members: &[FormationMember],
    start: &Vec2i,
    end: &Vec2i,
    facing_milli_deg: i32,
    spacing: Option<i32>,
) -> Vec<(i32, Vec2i)> {
    let (dx, dy) = (end.x - start.x, end.y - start.y);
    let (nx, ny) = normalize_milli(-dy, dx);
    let facing = facing_milli_deg / 1000;
    let side = if nx * cos_deg_milli(facing) + ny * sin_deg_milli(facing) >= 0 {
        1
    } else {
        -1
    };
    let radius = members.iter().map(|m| m.radius).max().unwrap_or(0).max(0);
    let pitch = spacing.map_or_else(
        || MILLI_TILE.max(2 * radius + 300),
        |pitch| pitch.max(2 * radius),
    );
    let columns = 1 + (dist_milli(start.x, start.y, end.x, end.y) / i64::from(pitch)) as usize;
    let mut ordered: Vec<_> = members.iter().collect();
    ordered.sort_by_key(|m| {
        (
            m.rank,
            i64::from(m.x) * i64::from(dx) + i64::from(m.y) * i64::from(dy),
            m.id,
        )
    });
    let mut slots = Vec::with_capacity(members.len());
    let mut depth = 0i64;
    for rank in ordered.chunk_by(|a, b| a.rank == b.rank) {
        let rows = rank.len().div_ceil(columns);
        for row in 0..rows {
            let line = &rank[row * rank.len() / rows..(row + 1) * rank.len() / rows];
            let denom = if line.len() == 1 {
                2
            } else {
                (line.len() - 1) as i64
            };
            for (i, member) in line.iter().enumerate() {
                let num = if line.len() == 1 { 1 } else { i as i64 };
                slots.push((
                    member.id,
                    Vec2i {
                        x: start.x
                            + (i64::from(dx) * num / denom - i64::from(nx * side) * depth / 1000)
                                as i32,
                        y: start.y
                            + (i64::from(dy) * num / denom - i64::from(ny * side) * depth / 1000)
                                as i32,
                    },
                ));
            }
            depth += i64::from(pitch);
        }
    }
    slots
}
