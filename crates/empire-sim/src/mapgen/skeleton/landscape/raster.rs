//! Integer rasterisation. Testing tile centres against the whole segment gives the
//! same strokes when an authored line is reversed or rotated by half a turn.
pub(super) type Point = (i32, i32);

pub(super) fn squared(a: Point, b: Point) -> i32 {
    (a.0 - b.0).pow(2) + (a.1 - b.1).pow(2)
}

pub(super) fn ribbon(size: i32, a: Point, z: Point, width: i32, mut visit: impl FnMut(i32)) {
    let radius = (width + 1) / 2;
    let length = i64::from(squared(a, z));
    let dx = i64::from(z.0 - a.0);
    let dy = i64::from(z.1 - a.1);
    let diameter = i64::from(width.max(1));
    for y in (a.1.min(z.1) - radius).max(0)..=(a.1.max(z.1) + radius).min(size - 1) {
        for x in (a.0.min(z.0) - radius).max(0)..=(a.0.max(z.0) + radius).min(size - 1) {
            let px = i64::from(x - a.0);
            let py = i64::from(y - a.1);
            let dot = px * dx + py * dy;
            let inside = if dot <= 0 || dot >= length {
                let end = if dot <= 0 { a } else { z };
                4 * i64::from(squared((x, y), end)) <= diameter * diameter
            } else {
                let cross = px * dy - py * dx;
                4 * cross * cross <= diameter * diameter * length
            };
            if inside {
                visit(y * size + x);
            }
        }
    }
}

pub(super) fn near_segment(p: Point, a: Point, z: Point) -> Point {
    let dx = z.0 - a.0;
    let dy = z.1 - a.1;
    let length = (dx * dx + dy * dy).max(1);
    let along = ((p.0 - a.0) * dx + (p.1 - a.1) * dy).clamp(0, length);
    let round = |n: i32| n.signum() * ((n.abs() + length / 2) / length);
    (a.0 + round(along * dx), a.1 + round(along * dy))
}
