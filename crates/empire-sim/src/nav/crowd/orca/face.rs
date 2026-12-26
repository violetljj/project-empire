//! Closest integer velocity for just one violated half-plane. This is a
//! relaxation: the caller must check every constraint and the speed disc
//! before accepting the answer. A miss always falls back to the full search.
use super::super::geometry::floor;
use super::HalfPlane;

/// Work in displacements from the preferred integer velocity. After sign
/// changes and an optional axis swap, the constraint is a*u + b*v >= gap,
/// a >= b >= 0. An optimum has u,v >= 0: replacing a negative component
/// by zero improves both distance and feasibility.
#[inline]
pub(super) fn nearest(
    plane: &HalfPlane,
    gap: i64,
    (gx, gy): (i64, i64),
    speed: i64,
) -> Option<(i64, i64)> {
    let (x, y) = (plane.nx.abs(), plane.ny.abs());
    debug_assert!(gap > 0 && gap < 1 << 25 && speed <= 2048 && x.max(y) <= 2048);
    let (sx, sy) = (plane.nx.signum(), plane.ny.signum());
    // At unit distance prefer the vertical displacement (least |dx|).
    if gap <= y {
        return Some((gx, gy + sy));
    }
    if gap <= x {
        return Some((gx + sx, gy));
    }
    let (a, b) = (x.max(y), x.min(y));
    if a == 0 {
        return None;
    }
    let (dx, dy) = if 2 * b >= a {
        scan::<true>(a, b, x >= y, gap, speed)?
    } else {
        scan::<false>(a, b, x >= y, gap, speed)?
    };
    Some((gx + sx * dx, gy + sy * dy))
}

/// Use the axis closest to the normal, so only a few columns can compete.
/// Axial: (t,z) = (u,v). Diagonal: (t,z) = (u+v,u-v), of equal parity.
/// In both frames p*t + q*z >= R, and t² + z² is the objective times
/// scale. The minimum relaxed cost at fixed t (q > 0) is
/// t² + max(0, R - p*t)² / q².
/// This is convex about t0 = p*gap/(a²+b²). Scan either side until even
/// that lower bound loses. Keep equality for the original horizontal tie.
fn scan<const DIAGONAL: bool>(
    a: i64,
    b: i64,
    major_x: bool,
    gap: i64,
    speed: i64,
) -> Option<(i64, i64)> {
    let (p, q, scale) = if DIAGONAL {
        (a + b, a - b, 2)
    } else {
        (a, b, 1)
    };
    let center = p * gap / (a * a + b * b);
    // Both the goal and the result must be in the speed disc. In the
    // small search R < 2^26 and q <= 2048; all bound products fit i64.
    let mut best = (scale * 4 * speed * speed, i64::MAX);
    let mut answer = None;
    for sign in [1, -1] {
        let mut t = center + i64::from(sign > 0);
        while t >= 0 {
            let rest = scale * gap - p * t;
            let room = best.0 - t * t;
            if room < 0 || rest > 0 && rest * rest > room * (q * q) {
                break;
            }
            let z = if rest > 0 {
                // q=0 with positive rest was rejected by the bound above.
                let z = floor(rest + q - 1, q);
                if DIAGONAL { z + ((t ^ z) & 1) } else { z }
            } else if DIAGONAL && t & 1 != 0 {
                // Both +/-1 have minimum magnitude; choose the one with
                // smaller |dx| if the negative choice is also feasible.
                if major_x && rest <= -q { -1 } else { 1 }
            } else {
                0
            };
            let (u, v) = if DIAGONAL {
                ((t + z) / 2, (t - z) / 2)
            } else {
                (t, z)
            };
            let (dx, dy) = if major_x { (u, v) } else { (v, u) };
            let key = (t * t + z * z, dx.abs());
            if key < best {
                best = key;
                answer = Some((dx, dy));
            }
            // All larger t already cost more, even before rounding z.
            if sign > 0 && rest <= 0 {
                break;
            }
            t += sign;
        }
    }
    answer
}

#[cfg(test)]
mod tests {
    use super::*;

    // Independent oracle in the original integer coordinates: for every
    // possible x take the nearest feasible y, with ordinary signed division.
    fn compare(nx: i64, ny: i64, gap: i64, speed: i64) {
        let goal = (-speed / 3, speed / 2);
        let plane = HalfPlane {
            nx,
            ny,
            offset: gap + nx * goal.0 + ny * goal.1,
        };
        let mut best = None;
        for dx in -2 * speed..=2 * speed {
            let need = gap - nx * dx;
            let dy = if need <= 0 {
                0
            } else if ny == 0 {
                continue;
            } else {
                ny.signum() * ((need + ny.abs() - 1) / ny.abs())
            };
            let norm = dx * dx + dy * dy;
            let key = (norm, dx.abs(), goal.0 + dx, goal.1 + dy);
            if norm <= 4 * speed * speed && best.is_none_or(|old| key < old) {
                best = Some(key);
            }
        }
        assert_eq!(
            nearest(&plane, gap, goal, speed),
            best.map(|(_, _, x, y)| (x, y)),
            "n=({nx},{ny}) gap={gap} speed={speed}"
        );
    }

    #[test]
    fn signed_face_minima_match_all_columns_including_axes_and_odd_diagonals() {
        for nx in -9..=9 {
            for ny in -9..=9 {
                for gap in 1..=37 {
                    compare(nx, ny, gap, 6);
                }
            }
        }
        for (x, y) in [
            (2048, 1),
            (2047, 1024),
            (2048, 1023),
            (2048, 2047),
            (2048, 2048),
        ] {
            for gap in [2049, 99_893, 1 << 22, (1 << 23) - 1, (1 << 25) - 1] {
                compare(-x, y, gap, 2048);
                compare(y, -x, gap, 2048);
            }
        }
    }
}
