use super::super::{ceil_ratio, squared};
use super::HalfPlane;

pub(super) struct Projection {
    pub x: i64,
    pub y: i64,
    denominator: i64,
}

impl Projection {
    /// Recover floor(P) from the same quotient/remainder as the distance
    /// bound, including for negative fractional offsets from the origin.
    pub fn bounds(&self, (x, y): (i64, i64), speed: i64) -> Option<((i64, i64), i64)> {
        let d = self.denominator;
        let component = |value: i64, origin: i64| {
            let delta = value - origin * d;
            let whole = delta.abs() / d;
            let rest = delta.abs() - whole * d;
            let anchor = if delta < 0 {
                origin - whole - i64::from(rest != 0)
            } else {
                origin + whole
            };
            (anchor, whole, rest)
        };
        let (cx, qx, rx) = component(self.x, x);
        let (cy, qy, ry) = component(self.y, y);
        if qx > 2 * speed || qy > 2 * speed {
            return None;
        }
        let lower = squared(qx, qy) + 2 * (qx * rx + qy * ry) / d;
        Some(((cx, cy), lower))
    }
}

fn cross(a: HalfPlane, b: HalfPlane) -> i64 {
    a.nx * b.ny - a.ny * b.nx
}

fn misses(a: HalfPlane, p: &Projection, slack: i64) -> bool {
    a.nx * p.x + a.ny * p.y < (a.offset - slack) * p.denominator
}

/// Clip the tangent line when a new half-plane excludes the previous closest
/// point. A positive combination of opposing normals can prove a slack bound.
pub(super) fn project(
    goal: (i64, i64),
    planes: &[HalfPlane],
    slack: i64,
) -> Result<Projection, i64> {
    let (gx, gy) = goal;
    let mut p = Projection {
        x: gx,
        y: gy,
        denominator: 1,
    };
    for (i, &a) in planes.iter().enumerate() {
        if !misses(a, &p, slack) {
            continue;
        }
        let den = squared(a.nx, a.ny);
        if den == 0 {
            return Err(a.offset);
        }
        let limit = a.offset - slack;
        let gap = limit - a.nx * gx - a.ny * gy;
        p = Projection {
            x: gx * den + a.nx * gap,
            y: gy * den + a.ny * gap,
            denominator: den,
        };
        let mut last: Option<(usize, i64)> = None;
        for (j, &b) in planes[..i].iter().enumerate() {
            if !misses(b, &p, slack) {
                continue;
            }
            let cross = cross(a, b);
            if cross == 0 {
                return Err(conflict(a, b, None, slack));
            }
            let sign = cross.signum();
            if let Some((prev, side)) = last
                && sign != side
            {
                return Err(conflict(a, b, Some(planes[prev]), slack));
            }
            let bound = b.offset - slack;
            p = Projection {
                x: sign * (limit * b.ny - bound * a.ny),
                y: sign * (a.nx * bound - b.nx * limit),
                denominator: cross.abs(),
            };
            last = Some((j, sign));
        }
        if let Some((last, _)) = last
            && let Some(&b) = planes[..last]
                .iter()
                .find(|&&p_earlier| misses(p_earlier, &p, slack))
        {
            return Err(conflict(a, b, Some(planes[last]), slack));
        }
    }
    Ok(p)
}

fn conflict(a: HalfPlane, b: HalfPlane, c: Option<HalfPlane>, slack: i64) -> i64 {
    let (wa, wb, wc) = if let Some(c) = c {
        let (wa, wb, wc) = (cross(b, c), cross(c, a), cross(a, b));
        if wa.min(wb).min(wc) < 0 && wa.max(wb).max(wc) > 0 {
            return 0;
        }
        (wa, wb, wc)
    } else {
        if a.nx * b.nx + a.ny * b.ny >= 0 {
            return 0;
        }
        (first_nonzero(b).abs(), first_nonzero(a).abs(), 0)
    };
    let sum = wa + wb + wc;
    if sum == 0 {
        return 0;
    }
    let deficit =
        wa * (a.offset - slack) + wb * (b.offset - slack) + wc * c.map_or(0, |p| p.offset - slack);
    slack + ceil_ratio(deficit, sum)
}

fn first_nonzero(a: HalfPlane) -> i64 {
    if a.nx != 0 { a.nx } else { a.ny }
}
