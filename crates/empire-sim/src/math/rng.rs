/// Xoshiro128** with the same SplitMix32 seed expansion as @empire/math.
#[derive(Clone, Debug, serde::Deserialize, serde::Serialize)]
pub struct SeededRng {
    words: [u32; 4],
    stepped: bool,
}

impl SeededRng {
    pub fn new(seed: u32) -> Self {
        let mut acc = seed;
        let mut words = std::array::from_fn(|_| {
            acc = acc.wrapping_add(0x9e3779b9);
            let t = (acc ^ (acc >> 16)).wrapping_mul(0x21f0aaad);
            let t = (t ^ (t >> 15)).wrapping_mul(0x735a2d97);
            t ^ (t >> 15)
        });
        if words == [0; 4] {
            words[0] = 0x6d2b79f5;
        }
        Self {
            words,
            stepped: false,
        }
    }
    pub fn next_uint32(&mut self) -> u32 {
        let [mut a, mut b, mut c, mut d] = self.words;
        let result = b.wrapping_mul(5).rotate_left(7).wrapping_mul(9);
        let t = b << 9;
        c ^= a;
        d ^= b;
        b ^= c;
        a ^= d;
        c ^= t;
        d = d.rotate_left(11);
        self.words = [a, b, c, d];
        self.stepped = true;
        result
    }
    pub fn next_int(&mut self, min: i32, max: i32) -> i32 {
        self.try_next_int(min, max)
            .expect("next_int range must fit an unsigned 32-bit span")
    }
    /// TS returns NaN for the single range whose inclusive span wraps to zero.
    /// Preserve both the missing integer and the draw consumed in that case.
    pub fn try_next_int(&mut self, min: i32, max: i32) -> Option<i32> {
        if max <= min {
            return Some(min);
        }
        let span = (i64::from(max) - i64::from(min) + 1) as u64;
        let draw = u64::from(self.next_uint32());
        if span > u64::from(u32::MAX) {
            return None;
        }
        Some((i64::from(min) + (draw % span) as i64) as i32)
    }
    pub fn next_percent(&mut self) -> u32 {
        self.next_uint32() % 100
    }
    pub fn fork(&mut self, salt: i32) -> Self {
        Self::new(self.next_uint32() ^ (salt as u32).wrapping_mul(0x9e3779b1))
    }
    /// JS exposes the first three XOR results as signed until the next setState.
    pub fn get_state(&self) -> [i64; 4] {
        std::array::from_fn(|i| {
            if self.stepped && i < 3 {
                i64::from(self.words[i] as i32)
            } else {
                i64::from(self.words[i])
            }
        })
    }
    pub fn set_state(&mut self, words: [i64; 4]) {
        self.words = words.map(|v| v as u32);
        self.stepped = false;
    }
}
