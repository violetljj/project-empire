pub const MILLI_TILE: i32 = 1000;

pub fn clamp_int(value: i32, min: i32, max: i32) -> i32 {
    if value < min {
        min
    } else if value > max {
        max
    } else {
        value
    }
}
fn nearest_even(n: u128, d: u128) -> u128 {
    let q = n / d;
    let r = n % d;
    q + u128::from(2 * r > d || 2 * r == d && !q.is_multiple_of(2))
}
/// The TS multiplication, division and addition round to a 53-bit significand
/// before ToInt32. Use integer arithmetic even when callers supply the full
/// signed-coordinate range, where simply widening to i64 gives different bits.
fn js_integer_quotient(num: i128, den: i128) -> i128 {
    let (n, d) = (num.unsigned_abs(), den.unsigned_abs());
    if n < d {
        return 0;
    }
    let exponent = (n / d).ilog2() as i32 - 52;
    let unsigned = if exponent >= 0 {
        nearest_even(n, d << exponent) << exponent
    } else {
        nearest_even(n << -exponent, d) >> -exponent
    };
    if (num < 0) != (den < 0) {
        -(unsigned as i128)
    } else {
        unsigned as i128
    }
}
pub fn lerp_int(a: i32, b: i32, num: i32, den: i32) -> i32 {
    if den == 0 {
        return a;
    }
    let product = (i128::from(b) - i128::from(a)) * i128::from(num);
    if product.unsigned_abs() < (1 << 52) {
        return (i128::from(a) + product / i128::from(den)) as i32;
    }
    let q = js_integer_quotient(js_integer_quotient(product, 1), i128::from(den));
    js_integer_quotient(i128::from(a) + q, 1) as i32
}
pub fn isqrt_big_int(value: i128) -> i128 {
    value.max(0).isqrt()
}
pub fn isqrt(value: i64) -> i64 {
    value.max(0).isqrt()
}
pub fn dist_sq_big_int(ax: i32, ay: i32, bx: i32, by: i32) -> i128 {
    let dx = i128::from(bx) - i128::from(ax);
    let dy = i128::from(by) - i128::from(ay);
    dx * dx + dy * dy
}
pub fn dist_milli(ax: i32, ay: i32, bx: i32, by: i32) -> i64 {
    dist_sq_big_int(ax, ay, bx, by).isqrt() as i64
}
pub fn normalize_milli(dx: i32, dy: i32) -> (i32, i32) {
    let len = dist_milli(0, 0, dx, dy);
    if len == 0 {
        return (0, 0);
    }
    (
        (i64::from(dx) * 1000 / len) as i32,
        (i64::from(dy) * 1000 / len) as i32,
    )
}
pub fn atan2_milli_deg(dy: i32, dx: i32) -> i32 {
    if dx == 0 && dy == 0 {
        return 0;
    }
    let ax = i64::from(dx).abs();
    let ay = i64::from(dy).abs();
    let r = ax.min(ay) * 1000 / ax.max(ay);
    let mut angle = (45 * r + 15700 * r * (1000 - r) / 1_000_000) as i32;
    if ax < ay {
        angle = 90_000 - angle;
    }
    match (dx < 0, dy < 0) {
        (false, false) => angle,
        (true, false) => 180_000 - angle,
        (true, true) => 180_000 + angle,
        (false, true) => (360_000 - angle) % 360_000,
    }
}
pub fn tile_to_milli_center(tile: i32) -> i64 {
    i64::from(tile) * 1000 + 500
}
pub fn milli_to_tile(milli: i32) -> i32 {
    milli.div_euclid(1000)
}
