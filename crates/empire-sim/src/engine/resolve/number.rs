use serde_json::Value;

/// Values used by the TS content resolver are rounded to binary64 after each
/// operation. Decode the JSON modifier once, then reproduce its arithmetic with
/// integer significands so the resolved, authoritative stats stay fixed-point.
#[derive(Clone, Copy)]
struct BinaryNumber {
    significand: i128,
    exponent: i32,
}

impl BinaryNumber {
    const ZERO: Self = Self {
        significand: 0,
        exponent: 0,
    };
    const FRACTION_BITS: i32 = 52;
    const MIN_EXPONENT: i32 = -1074;

    fn from_bits(bits: u64) -> Self {
        let fraction = 1 << Self::FRACTION_BITS;
        let exponent = ((bits >> Self::FRACTION_BITS) & 2047) as i32;
        let magnitude = (bits & (fraction - 1)) + if exponent == 0 { 0 } else { fraction };
        let sign = if bits >> 63 == 0 { 1 } else { -1 };
        Self {
            significand: sign * i128::from(magnitude),
            exponent: exponent.max(1) - 1023 - Self::FRACTION_BITS,
        }
    }

    fn from_fixed(value: i32, scale: i32) -> Self {
        // Whole stats and thousandths of construction work both leave at least
        // 53 significant bits in the quotient. Keep the remainder for ties.
        let expanded = i128::from(value) << 64;
        let scale = i128::from(scale);
        Self::nearest(expanded / scale, -64, expanded % scale != 0)
    }

    fn nearest(significand: i128, exponent: i32, has_remainder: bool) -> Self {
        if significand == 0 {
            return Self::ZERO;
        }
        let absolute = significand.unsigned_abs();
        let mut result_exponent =
            (exponent + absolute.ilog2() as i32 - Self::FRACTION_BITS).max(Self::MIN_EXPONENT);
        let shift = result_exponent - exponent;
        let mut magnitude = if shift <= 0 {
            absolute << shift.unsigned_abs()
        } else if shift < u128::BITS as i32 {
            let half = 1_u128 << (shift - 1);
            let lower = absolute & ((half << 1) - 1);
            let upper = absolute >> shift;
            upper + u128::from(lower > half || lower == half && (has_remainder || upper & 1 != 0))
        } else {
            0
        };
        if magnitude == 1 << (Self::FRACTION_BITS + 1) {
            magnitude >>= 1;
            result_exponent += 1;
        }
        Self {
            significand: significand.signum() * magnitude as i128,
            exponent: result_exponent,
        }
    }

    fn add(self, rhs: Self) -> Self {
        if self.significand == 0 {
            return rhs;
        }
        if rhs.significand == 0 {
            return self;
        }
        let (larger, smaller) = if self.exponent >= rhs.exponent {
            (self, rhs)
        } else {
            (rhs, self)
        };
        let gap = larger.exponent - smaller.exponent;
        if gap > Self::FRACTION_BITS + 2 {
            return larger;
        }
        Self::nearest(
            (larger.significand << gap) + smaller.significand,
            smaller.exponent,
            false,
        )
    }

    fn mul(self, rhs: Self) -> Self {
        Self::nearest(
            self.significand * rhs.significand,
            self.exponent + rhs.exponent,
            false,
        )
    }

    fn round_to_int(self) -> Option<i32> {
        if self.exponent >= 0 {
            return (self.exponent < i32::BITS as i32)
                .then(|| i32::try_from(self.significand << self.exponent).ok())
                .flatten();
        }
        if self.exponent < -Self::FRACTION_BITS - 1 {
            return Some(0);
        }
        let divisor = 1_i128 << -self.exponent;
        // Math.round chooses the integer toward positive infinity at a tie.
        i32::try_from((self.significand + divisor / 2).div_euclid(divisor)).ok()
    }
}

pub(super) fn numeric_scaled(current: i32, modifier: &Value, scale: i32) -> Option<i32> {
    let value = BinaryNumber::from_bits(modifier["value"].as_f64()?.to_bits());
    let current = BinaryNumber::from_fixed(current, scale);
    let changed = match modifier["op"].as_str()? {
        "mul" => current.mul(value),
        "set" => value,
        "add" => current.add(value),
        _ => return None,
    };
    changed.mul(BinaryNumber::from_fixed(scale, 1)).round_to_int()
}

pub(crate) fn round_content_value(bits: u64, scale: i32) -> Option<i32> {
    BinaryNumber::from_bits(bits)
        .mul(BinaryNumber::from_fixed(scale, 1))
        .round_to_int()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn resolved_stats_use_typescript_number_rounding() {
        // Maritime ship cost at Six Kingdoms boundary 1212; decimal-rational
        // rounding would charge 62 wood instead of the TS price of 61.
        for (current, op, value, scale, expected) in [
            (75, "mul", "0.82", 1, 61),
            (175, "mul", "0.82", 1, 144),
            (1550, "mul", "0.965", 1000, 1496),
            (2500, "add", "-0.0005", 1000, 2500),
            (-1, "set", "-1.5", 1, -1),
        ] {
            let modifier = serde_json::from_str(&format!(
                "{{\"op\":\"{op}\",\"value\":{value}}}"
            ))
            .unwrap();
            assert_eq!(numeric_scaled(current, &modifier, scale), Some(expected));
        }
    }
}
