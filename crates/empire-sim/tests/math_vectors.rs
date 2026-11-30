use empire_sim::math::*;

/// Fixed TS outputs, one signed varint per integer. Compare at the first
/// mismatching call, including full 65-bit squared distances and sorted IDs.
struct Oracle<'a> {
    bytes: &'a [u8],
    seed: u32,
    row: usize,
}
impl Oracle<'_> {
    fn read(&mut self) -> i128 {
        let mut code = 0u128;
        let mut shift = 0;
        loop {
            let (&byte, remaining) = self.bytes.split_first().expect("complete TS vector");
            self.bytes = remaining;
            code |= u128::from(byte & 127) << shift;
            if byte < 128 {
                break;
            }
            shift += 7;
        }
        let n = (code >> 1) as i128;
        if code & 1 == 0 { n } else { -n - 1 }
    }
    fn check(&mut self, name: &str, v: impl Into<i128>) {
        let wanted = self.read();
        assert_eq!(
            v.into(),
            wanted,
            "{name}, seed {}, row {}",
            self.seed,
            self.row
        );
    }
    fn list<T: Copy + Into<i128>>(&mut self, name: &str, values: &[T]) {
        self.check(name, values.len() as i64);
        for &v in values {
            self.check(name, v);
        }
    }
}
#[test]
fn every_math_operation_matches_typescript_vectors() {
    let mut o = Oracle {
        bytes: include_bytes!("fixtures/math-vectors.bin"),
        seed: 0,
        row: 0,
    };
    let count = o.read() as usize;
    let length = o.read() as usize;
    assert!(count >= 3 && length >= 1000);
    for _ in 0..count {
        o.seed = o.read() as u32;
        let mut state = o.seed;
        let mut input = || {
            state = state.wrapping_mul(1664525).wrapping_add(1013904223);
            state as i32
        };
        let mut rng = SeededRng::new(o.seed);
        let mut hasher = StateHasher::default();
        let mut grid = SpatialHashGrid::new(4000);
        for i in 0..length {
            o.row = i;
            let (a, b, c, d) = (input(), input(), input(), input());
            o.list("getState", &rng.get_state());
            o.check("nextUint32", rng.next_uint32());
            o.check("nextInt", rng.next_int(-117, 208));
            o.check("nextInt reversed", rng.next_int(17, 3));
            o.check("nextPercent", rng.next_percent());
            let mut fork = rng.fork(c);
            o.list("fork initial", &fork.get_state());
            o.check("fork draw", fork.next_uint32());
            o.list("fork stepped", &fork.get_state());
            fork.set_state(rng.get_state());
            o.list("setState", &fork.get_state());
            o.check("restored draw", fork.next_uint32());
            assert_eq!(fork.try_next_int(i32::MIN, i32::MAX), None);
            o.list("full-span RNG state", &fork.get_state());
            o.check("clampInt", clamp_int(a, -135000, 103344));
            let small_den = c % 131;
            o.check(
                "lerpInt",
                lerp_int(
                    a,
                    b,
                    c,
                    [d, if small_den == 0 { 1 } else { small_den }, 1, -1, 0][i % 5],
                ),
            );
            let small = i64::from(a % 260000);
            o.check("isqrt", isqrt(small * small + i64::from(b % 100)));
            o.check(
                "isqrtBigInt",
                isqrt_big_int((i128::from(a) << 64) + i128::from(b) * i128::from(c)),
            );
            o.check("distSqBigInt", dist_sq_big_int(a, b, c, d));
            o.check("distMilli", dist_milli(a, b, c, d));
            let (x, y) = normalize_milli(a, b);
            o.check("normalizeMilli x", x);
            o.check("normalizeMilli y", y);
            o.check("cosDegMilli", cos_deg_milli(c));
            o.check("sinDegMilli", sin_deg_milli(c));
            o.check("atan2MilliDeg", atan2_milli_deg(b, a));
            o.check("tileToMilliCenter", tile_to_milli_center(c));
            o.check("milliToTile", milli_to_tile(d));
            hasher.write_int(a);
            o.check("writeInt", hasher.digest());
            hasher.write_int(if i % 3 == 0 { -1 } else { (i % 255) as i32 });
            o.check("writeInt short", hasher.digest());
            hasher.write_byte(b as u8);
            o.check("writeByte", hasher.digest());
            hasher.write_string(["", "road", "黑林隘道", "𠮷🏯"][i % 4]);
            o.check("writeString", hasher.digest());
            let id = if i % 11 == 0 {
                1200000 + a % 128
            } else {
                a % 128
            };
            let x = if i % 23 == 0 {
                65536 * 4000 + b % 16000
            } else {
                b % 24000
            };
            let y = c % 24000;
            grid.insert_or_update(id, x, y);
            grid.insert_or_update(id, x, y);
            grid.remove(d % 128);
            let radius = 3000 + (d % 2300).abs();
            o.list("queryRadius", &grid.query_radius(x, y, radius));
            let mut out = vec![99999, 99999];
            grid.query_radius_into(x, y, radius, &mut out);
            o.list("queryRadiusInto", &out);
            if i % 47 == 0 {
                grid.clear();
            }
            o.list("clear/single-cell", &grid.query_radius(x, y, 0));
        }
    }
    assert!(o.bytes.is_empty());
}
