use crate::math::{cos_deg_milli, sin_deg_milli};
use empire_contracts::generated::{MapSkeletonDefSymmetryKind as Kind, SkeletonPoint};

pub(super) type Point = (i32, i32);
const FRACTION_BITS: i32 = 16;
pub(super) const ONE: i32 = 1 << FRACTION_BITS;

// Decode the nonnegative authored JSON number at the input boundary. All geometry after
// this conversion, including rounding and the trigonometric lookup, uses integers.
pub(super) fn fixed(value: f64) -> i32 {
    let bits = value.to_bits();
    let exponent = ((bits >> 52) & 0x7ff) as i32 - 1023 - 52 + FRACTION_BITS;
    if exponent < -53 || bits >> 63 != 0 {
        return 0;
    }
    if exponent >= 0 {
        return i32::MAX;
    }
    let mantissa = (bits & ((1 << 52) - 1)) | (1 << 52);
    ((mantissa + (1 << (-exponent - 1))) >> -exponent).min(i32::MAX as u64) as i32
}

pub(super) fn tiles(width: f64) -> i32 {
    nearest(i64::from(fixed(width)), i64::from(ONE))
}

pub(super) fn max_shift(tiles: f64) -> i32 {
    fixed(tiles) / ONE
}

pub(super) fn nearest(value: i64, scale: i64) -> i32 {
    ((value + scale / 2).div_euclid(scale)) as i32
}

pub(super) fn authored(point: &SkeletonPoint) -> Point {
    (fixed(point.x), fixed(point.y))
}

#[derive(Clone, Copy)]
pub(super) struct Symmetry {
    pub kind: Kind,
    pub cells: i32,
    pub size: i32,
}

impl Symmetry {
    pub fn snap(self, (x, y): Point) -> Point {
        let last = i64::from(self.size - 1);
        (
            nearest(i64::from(x) * last, i64::from(ONE)),
            nearest(i64::from(y) * last, i64::from(ONE)),
        )
    }

    // Test stabilizers in authored space: on an even board the exact centre lies
    // between four tiles, so reflecting a rounded tile would create a second feature.
    pub fn key(self, cell: i32, point: Point) -> Point {
        transform(self.kind, self.cells, cell, ONE, point)
    }
    pub fn tile(self, cell: i32, point: Point) -> Point {
        transform(self.kind, self.cells, cell, self.size - 1, point)
    }
    pub fn feature_tile(self, cell: i32, authored: Point, tile: Point) -> Point {
        let key = self.key(cell, authored);
        let first = (0..cell)
            .find(|&c| self.key(c, authored) == key)
            .unwrap_or(cell);
        self.tile(first, tile)
    }
    pub fn bounds(self, (x, y): Point) -> Point {
        (x.clamp(0, self.size - 1), y.clamp(0, self.size - 1))
    }
}

pub(super) fn transform(kind: Kind, cells: i32, cell: i32, last: i32, (x, y): Point) -> Point {
    if cell == 0 || cells == 1 || kind == Kind::Free {
        return (x, y);
    }
    match kind {
        Kind::MirrorX => (last - x, y),
        Kind::MirrorY => (x, last - y),
        Kind::MirrorDiagonal => (y, x),
        Kind::Free => (x, y),
        Kind::Rotate => {
            let angle = (360 * cell + cells / 2) / cells;
            let cos = i64::from(cos_deg_milli(angle));
            let sin = i64::from(sin_deg_milli(angle));
            let dx = i64::from(2 * x - last);
            let dy = i64::from(2 * y - last);
            let centre = i64::from(last) * 1000;
            (
                nearest(centre + dx * cos - dy * sin, 2000),
                nearest(centre + dx * sin + dy * cos, 2000),
            )
        }
    }
}

pub(super) fn length((dx, dy): Point) -> i32 {
    (dx * dx + dy * dy).isqrt()
}

// Round along the requested direction. If nearest-grid rounding would exceed the
// authored displacement budget, round both components toward the starting point.
pub(super) fn shift((dx, dy): Point, distance: i32) -> Point {
    if distance == 0 || (dx, dy) == (0, 0) {
        return (0, 0);
    }
    let len_sq = i64::from(dx * dx + dy * dy) * 1_000_000;
    let floor = len_sq.isqrt();
    let norm = floor + i64::from(floor * floor != len_sq);
    let scale = |v: i32| i64::from(v.abs()) * i64::from(distance.abs()) * 1000;
    let (ax, ay) = (scale(dx), scale(dy));
    let (mut x, mut y) = (nearest(ax, norm), nearest(ay, norm));
    if x * x + y * y > distance * distance {
        x = (ax / norm) as i32;
        y = (ay / norm) as i32;
    }
    (
        x * dx.signum() * distance.signum(),
        y * dy.signum() * distance.signum(),
    )
}

// Gaps are measured along the polyline, not along its chord or by vertex count.
pub(super) fn along(points: &[Point], fraction: f64, slide: i32) -> Point {
    let segment_lengths: Vec<_> = points
        .windows(2)
        .map(|p| {
            let dx = i64::from(p[1].0 - p[0].0);
            let dy = i64::from(p[1].1 - p[0].1);
            ((dx * dx + dy * dy) * 1_000_000).isqrt()
        })
        .collect();
    let total: i64 = segment_lengths.iter().sum();
    let mut offset = ((total * i64::from(fixed(fraction)) + i64::from(ONE) / 2) / i64::from(ONE)
        + i64::from(slide) * 1000)
        .clamp(0, total);
    for (vertices, len) in points.windows(2).zip(segment_lengths) {
        if len != 0 && offset <= len {
            let (a, b) = (vertices[0], vertices[1]);
            return (
                a.0 + nearest(i64::from(b.0 - a.0) * offset, len),
                a.1 + nearest(i64::from(b.1 - a.1) * offset, len),
            );
        }
        offset -= len;
    }
    points[points.len() - 1]
}

pub(super) fn canonical_vertices(points: Vec<Point>, closed: bool) -> Vec<Point> {
    if points.len() <= 1 {
        return points;
    }
    let reverse: Vec<_> = points.iter().copied().rev().collect();
    if !closed {
        return points.min(reverse);
    }
    // An outline has no distinguished first corner or traversal direction.
    let rotate_to_min = |vertices: Vec<Point>| {
        let min = *vertices.iter().min().expect("nonempty polygon");
        (0..vertices.len())
            .filter(|&i| vertices[i] == min)
            .map(|i| {
                vertices[i..]
                    .iter()
                    .chain(&vertices[..i])
                    .copied()
                    .collect::<Vec<_>>()
            })
            .min()
            .expect("polygon has a minimum vertex")
    };
    rotate_to_min(points).min(rotate_to_min(reverse))
}
