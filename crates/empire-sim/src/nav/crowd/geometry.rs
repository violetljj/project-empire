//! Exact integer lengths and radial normals for short crowd vectors.
//! Keep the original wide operations for larger inputs.

pub(super) const Q: i64 = 1024;
const BITS: u32 = 12;
const LIMIT: usize = 1 << BITS;
const FRACTION: u32 = 2 * BITS;

pub(super) use crate::math::length_from_sq as length;
const SCALE_BITS: u32 = FRACTION + Q.ilog2();
const SCALE: u64 = 1 << SCALE_BITS;
const FIRST: usize = (SCALE / u32::MAX as u64) as usize + 1;
static RECIPROCAL: [u32; LIMIT] = {
    let mut entries = [0; LIMIT];
    let mut d = FIRST;
    while d < LIMIT {
        entries[d] = SCALE.div_ceil(d as u64) as u32;
        d += 1;
    }
    entries
};

/// d = floor(sqrt(x² + y²)), hence each integer component has |v| <= d.
/// Rounding the reciprocal up adds less than d / 2^24 < 1 / d to |v|Q/d.
/// It cannot reach the next integer. Reapply the sign for truncation to zero.
#[inline]
pub(super) fn normal(x: i64, y: i64, d: i64) -> (i64, i64) {
    if !(FIRST as i64..LIMIT as i64).contains(&d) {
        return (x * Q / d, y * Q / d);
    }
    debug_assert!(x.abs() <= d && y.abs() <= d);
    let factor = u64::from(RECIPROCAL[d as usize]);
    let project = |v: i64| {
        let magnitude = ((v.unsigned_abs() * factor) >> FRACTION) as i64;
        if v < 0 { -magnitude } else { magnitude }
    };
    (project(x), project(y))
}

/// Exact floor division for a clipped half-plane with a positive divisor.
/// For |n| < 2^23 and d <= 2^11 the upward reciprocal error is < 1/d.
/// For negative n, floor(n/d) = -1 - floor((-1-n)/d).
#[inline]
pub(super) fn floor(n: i64, d: i64) -> i64 {
    debug_assert!(d > 0);
    let sign = n >> 63;
    let magnitude = n ^ sign;
    if (FIRST as i64..=2048).contains(&d) && magnitude < 1 << (SCALE_BITS - 11) {
        let factor = i64::from(RECIPROCAL[d as usize]);
        ((magnitude * factor) >> SCALE_BITS) ^ sign
    } else {
        n.div_euclid(d)
    }
}

#[test]
fn signed_plane_division_matches_euclidean_at_rounding_and_range_boundaries() {
    let limit = 1 << (SCALE_BITS - 11);
    for d in 1..=2049 {
        for x in [0, d, d * 99, limit / d * d, limit, i64::from(i32::MAX)] {
            for n in [x - 1, x, x + 1, -x - 1, -x, -x + 1] {
                assert_eq!(floor(n, d), n.div_euclid(d), "{n}/{d}");
            }
        }
    }
}

#[test]
fn radial_normals_truncate_exactly_for_all_lookup_denominators() {
    for d in 1..=LIMIT as i64 + 1 {
        if (FIRST as i64..LIMIT as i64).contains(&d) {
            let factor = u64::from(RECIPROCAL[d as usize]);
            assert!(factor * d as u64 >= SCALE);
            assert!((factor * d as u64 - SCALE) * (d as u64) < 1 << FRACTION);
        }
        for v in [0, 1, d / 2, d - 1, d, d * 97 % (d + 1)] {
            assert_eq!(normal(v, -v, d), (v * Q / d, -v * Q / d));
        }
    }
}
