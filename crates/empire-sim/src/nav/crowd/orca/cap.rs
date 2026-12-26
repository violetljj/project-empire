//! Overlapping agents can require a large common slack, leaving only a
//! thin cap of the speed disc on the most displaced plane. This path runs
//! after the normal zero-slack solution has failed, never on free motion.
use super::super::geometry::{Q, floor};
use super::super::{ceil_ratio, squared};
use super::HalfPlane;
use super::search::VelocitySearch;
use empire_contracts::generated::Vec2i;

/// `low` and `high` count whole Q steps. Every legal velocity satisfies
/// n·v <= floor(speed * |n|), even before considering the other planes.
pub(super) fn tighten(
    search: &VelocitySearch<'_>,
    anchor: HalfPlane,
    low: &mut i64,
    high: &mut i64,
) -> Option<Vec2i> {
    let spans = search.spans?;
    if anchor.offset <= *low * Q || anchor.nx.abs().max(anchor.ny.abs()) > 2048 {
        return None;
    }
    let norm = squared(anchor.nx, anchor.ny);
    if norm == 0 {
        return None;
    }
    let speed = search.speed;
    let support_sq = speed * speed * norm;
    *low = (*low).max(ceil_ratio(anchor.offset - support_sq.isqrt(), Q));
    // A real tangency need not contain any integer point. Try the next
    // slack once, then leave wider slices to the usual ordered search.
    for _ in 0..2 {
        let limit = anchor.offset - *low * Q;
        if limit <= 0 || support_sq - limit * limit > 32 * 32 * norm {
            return None;
        }
        let Some(v) = nearest(anchor, limit, search.goal, speed, spans) else {
            // No velocity satisfies even this relaxed problem.
            debug_assert!(*low < *high);
            *low += 1;
            continue;
        };
        let (x, y) = (i64::from(v.x), i64::from(v.y));
        let needed = search
            .planes
            .iter()
            .fold(0, |worst, p| worst.max(p.offset - p.nx * x - p.ny * y));
        if needed <= *low * Q {
            // Optimal for a superset, feasible for every plane at the
            // proven minimum slack: both optimization levels are settled.
            return Some(v);
        }
        // Otherwise this legal speed still witnesses an upper bound.
        *high = (*high).min(ceil_ratio(needed, Q));
        return None;
    }
    None
}

/// Orient the dominant coefficient along positive t, so p >= q >= 0.
/// For fixed t the feasible transverse interval is the disc span clipped
/// by q*z >= limit-p*t. Its real existence test is convex about the
/// projection of zero onto the plane. A missing *integer* z alone cannot
/// terminate either run. Restore x/y before applying the original tie rule.
fn nearest(
    plane: HalfPlane,
    limit: i64,
    (gx, gy): (i64, i64),
    speed: i64,
    spans: &[i64],
) -> Option<Vec2i> {
    let (a, b) = (plane.nx.abs(), plane.ny.abs());
    let (p, q) = (a.max(b), a.min(b));
    let sx = if plane.nx < 0 { -1 } else { 1 };
    let sy = if plane.ny < 0 { -1 } else { 1 };
    let transverse = if a >= b { sy * gy } else { sx * gx };
    let center = p * limit / (p * p + q * q);
    let mut best = None;
    for sign in [-1, 1] {
        let mut t = center + i64::from(sign > 0);
        while t.abs() <= speed {
            let h = spans[t.unsigned_abs() as usize];
            let rest = limit - p * t;
            if rest <= q * h {
                let mut z = transverse.clamp(-h, h);
                if q * z < rest {
                    z = -floor(-rest, q);
                }
                let (x, y) = if a >= b {
                    (sx * t, sy * z)
                } else {
                    (sx * z, sy * t)
                };
                let key = (squared(x - gx, y - gy), (x - gx).abs(), x, y);
                if best.is_none_or(|old| key < old) {
                    best = Some(key);
                }
            } else if rest * rest > q * q * (speed * speed - t * t) {
                break;
            }
            t += sign;
        }
    }
    best.map(|(_, _, x, y)| Vec2i {
        x: x as i32,
        y: y as i32,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    fn exhaustive(n: HalfPlane, limit: i64, (gx, gy): (i64, i64), speed: i64) -> Option<Vec2i> {
        let mut best = None;
        for x in -speed..=speed {
            for y in -speed..=speed {
                if squared(x, y) <= speed * speed && n.nx * x + n.ny * y >= limit {
                    let key = (squared(x - gx, y - gy), (x - gx).abs(), x, y);
                    if best.is_none_or(|old| key < old) {
                        best = Some(key);
                    }
                }
            }
        }
        best.map(|(_, _, x, y)| Vec2i {
            x: x as i32,
            y: y as i32,
        })
    }

    #[test]
    fn narrow_caps_and_integer_holes_match_full_disc_ties() {
        for speed in [7_i64, 12, 36] {
            let spans: Vec<_> = (0..=speed)
                .map(|x| (speed * speed - x * x).isqrt())
                .collect();
            for (nx, ny) in [
                (1024, 0),
                (0, -1024),
                (7, 6),
                (724, 724),
                (-97, 1024),
                (901, -485),
            ] {
                let plane = HalfPlane { nx, ny, offset: 0 };
                let max = (speed * speed * squared(nx, ny)).isqrt();
                // With s=7, 7x+6y>=60, x=4 and x=5 both miss the
                // lattice even though the following x=6 admits y=3.
                for limit in [max, max - 1, max - 4, max * 2 / 3, 1] {
                    for goal in [(0, 0), (-speed, 0), (0, speed), (speed / 2, -speed / 2)] {
                        assert_eq!(
                            nearest(plane, limit, goal, speed, &spans),
                            exhaustive(plane, limit, goal, speed),
                            "plane={plane:?} limit={limit} speed={speed} goal={goal:?}"
                        );
                    }
                }
            }
        }
    }
}
