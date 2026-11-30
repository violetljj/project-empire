#[derive(Clone, Debug)]
pub struct StateHasher(u32);
impl Default for StateHasher {
    fn default() -> Self {
        Self(0x811c9dc5)
    }
}
impl StateHasher {
    pub fn write_byte(&mut self, byte: u8) {
        self.0 = (self.0 ^ u32::from(byte)).wrapping_mul(0x01000193);
    }
    pub fn write_int(&mut self, value: i32) {
        for b in value.to_le_bytes() {
            self.write_byte(b);
        }
    }
    /// JS length and charCodeAt count UTF-16 code units, including surrogate pairs.
    pub fn write_string(&mut self, value: &str) {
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
