#[derive(Clone, Debug)]
pub struct StateHasher(u32);
const PRIME: u32 = 0x01000193;
impl Default for StateHasher {
    fn default() -> Self {
        Self(0x811c9dc5)
    }
}
impl StateHasher {
    #[inline]
    pub fn write_byte(&mut self, byte: u8) {
        self.0 = (self.0 ^ u32::from(byte)).wrapping_mul(PRIME);
    }
    #[inline]
    pub fn write_int(&mut self, value: i32) {
        if value == 0 {
            self.0 = self.0.wrapping_mul(PRIME.wrapping_pow(4));
            return;
        }
        for b in value.to_le_bytes() {
            self.write_byte(b);
        }
    }
    /// JS length and charCodeAt count UTF-16 code units, including surrogate pairs.
    pub fn write_string(&mut self, value: &str) {
        if value.is_ascii() {
            self.write_int(value.len() as i32);
            for byte in value.bytes() {
                self.0 = ((self.0 ^ u32::from(byte)).wrapping_mul(PRIME)).wrapping_mul(PRIME);
            }
            return;
        }
        self.write_int(value.encode_utf16().count() as i32);
        for unit in value.encode_utf16() {
            for b in unit.to_le_bytes() {
                self.write_byte(b);
            }
        }
    }
    pub fn digest(&self) -> u32 {
        self.0
    }
}

/// The same FNV-1a byte steps for a fixed run of integers.
/// Each byte XOR changes only the low eight bits. Across the run, the high
/// part of the input is multiplied by PRIME once per byte, while the table
/// gives the complete contribution of the low byte.
pub(crate) struct FixedHashInts {
    low: [u32; 256],
    factor: u32,
}

impl FixedHashInts {
    pub(crate) const fn new(words: &[i32]) -> Self {
        let mut low = [0; 256];
        let mut input = 0;
        while input < low.len() {
            let mut h = input as u32;
            let mut i = 0;
            while i < words.len() {
                let bytes = words[i].to_le_bytes();
                let mut j = 0;
                while j < bytes.len() {
                    h = (h ^ bytes[j] as u32).wrapping_mul(PRIME);
                    j += 1;
                }
                i += 1;
            }
            low[input] = h;
            input += 1;
        }
        Self {
            low,
            factor: PRIME.wrapping_pow((words.len() * 4) as u32),
        }
    }

    #[inline]
    pub(crate) fn write(&self, h: &mut StateHasher) {
        h.0 = (h.0 & !255)
            .wrapping_mul(self.factor)
            .wrapping_add(self.low[(h.0 & 255) as usize]);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn fixed_ints_preserve_every_byte_of_the_hash() {
        const WORDS: [i32; 5] = [-1, i32::MIN, 0, 0x1234abcd, i32::MAX];
        static FIXED: FixedHashInts = FixedHashInts::new(&WORDS);
        for high in [0, 0x811c9d00, 0xffffff00] {
            for low in 0..256 {
                let mut regular = StateHasher(high | low);
                let mut batched = regular.clone();
                for word in WORDS {
                    regular.write_int(word);
                }
                FIXED.write(&mut batched);
                assert_eq!(regular.digest(), batched.digest());
            }
        }
    }
}
