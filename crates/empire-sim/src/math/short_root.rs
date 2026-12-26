//! Integer lengths of movement vectors. One small table is enough for all
//! squared distances up to u32::MAX (a little over 65 tiles).
const BITS: u32 = 9;
const TAIL: u32 = 32 - BITS;
const SCALE: u32 = 44;

// For a normalized bucket starting at A = i * 2^23, round the tangent
// slope 1 / (2 sqrt(A)) UP, in Q44. Its square in Q88 is 2^63 / i.
static SLOPE: [u32; 1 << BITS] = {
    let mut slopes = [0; 1 << BITS];
    let mut i = 1 << (BITS - 2);
    while i < slopes.len() {
        slopes[i] = ((1_u64 << 63) / i as u64).isqrt() as u32 + 1;
        i += 1;
    }
    slopes
};

#[inline]
pub(super) fn short_root(n: u32) -> u32 {
    // Shift by an even count: X in [2^30, 2^32), or 0 (zero slope).
    let shift = (n | 1).leading_zeros() & !1;
    let x = n << shift;
    let i = x >> TAIL;
    let sum = u64::from(x) + u64::from(i << TAIL);
    // The tangent (X+A)/(2 sqrt(A)) overshoots sqrt(X) by
    // (sqrt(X)-sqrt(A))²/(2 sqrt(A)) < 2^46 / (8 * 2^45) = 1/4.
    // Rounding the slope adds < 2^33 / 2^44. Even after scaling back
    // the floored result can only be exact or one too high.
    let r = (sum * u64::from(SLOPE[i as usize])) >> (SCALE + shift / 2);
    r as u32 - u32::from(r * r > u64::from(n))
}

#[inline]
pub(crate) fn length_from_sq(square: i64) -> i64 {
    match u32::try_from(square) {
        Ok(n) => i64::from(short_root(n)),
        Err(_) => square.isqrt(),
    }
}

#[test]
fn short_lengths_agree_at_each_square_and_normalized_bucket_cut() {
    let check = |n: u64| {
        for v in n.saturating_sub(1)..=n + 1 {
            assert_eq!(length_from_sq(v as i64), v.isqrt() as i64, "{v}");
        }
    };
    for i in 0..=65536_u64 {
        check(i * i);
    }
    for bucket in 128..=512_u64 {
        for shift in (0..32).step_by(2) {
            check((bucket << TAIL) >> shift);
        }
    }
    for n in [1_i64 << 40, i64::MAX - 1, i64::MAX] {
        assert_eq!(length_from_sq(n), n.isqrt());
    }
}
