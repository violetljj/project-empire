//! A site has the same trade before and after its neighbour is pulled down.
//! Two independent sequences place houses along streets and across alleys.
//! Neither consults the list of visible buildings or advances a game RNG.
use super::house_address;

const SPAN: usize = 521;
// Seeds chosen so the last four slots also fit against the first four.
// The tests cover the join, negative coordinates and long repeated motifs.
const EAST: [u8; SPAN] = street(591);
const SOUTH: [u8; SPAN] = street(1710);

const fn street(mut state: u32) -> [u8; SPAN] {
    // Oldest first. Never repeat a roof from the last four slots. Always
    // picking the oldest would turn the old four-house loop into a six-house
    // loop. Occasionally bring the runner-up forward, without starving a trade.
    let mut age = [0, 1, 2, 3, 4, 5];
    let mut sequence = [0; SPAN];
    let mut i = 0;
    let mut history = 0_u8;
    while i < SPAN {
        state ^= state << 13;
        state ^= state >> 17;
        state ^= state << 5;
        let second = if i >= 2 && history & 3 == 3 {
            false
        } else {
            (i >= 3 && history == 0) || state.is_multiple_of(3)
        };
        history = ((history << 1) | second as u8) & 7;
        let j = second as usize;
        let pick = age[j];
        age = [age[1 - j], age[2], age[3], age[4], age[5], pick];
        sequence[i] = pick;
        i += 1;
    }
    sequence
}

// The western upgrades have four columns. Vary the address stride instead
// of changing columns independently on upgrade. Add one virtual tile every
// 5..10 real tiles: plots 2..5 tiles apart still advance 1..3 columns.
// Prefix sums keep this O(1) and carry the last offset across the join.
const fn frontages(axis: &[u8; SPAN]) -> [i32; SPAN + 1] {
    let mut extra = [0; SPAN + 1];
    let mut next = 0;
    let mut i = 0;
    while i < SPAN {
        extra[i + 1] = extra[i];
        if i == next && i + 5 <= SPAN {
            extra[i + 1] += 1;
            next += 5 + axis[i] as usize;
        }
        i += 1;
    }
    extra
}

fn western_address(tile: i32, extra: &[i32; SPAN + 1]) -> i32 {
    let block = tile.div_euclid(SPAN as i32);
    let index = tile.rem_euclid(SPAN as i32) as usize;
    let shifted = tile + block * extra[SPAN] + extra[index + 1];
    shifted.rem_euclid(8) * 1000
}

pub(crate) fn residential_lot(style: &str, seed: i64, x: i32, z: i32) -> u32 {
    // The same terrain seed reopens the street at the same point. Offset
    // the two axes separately; adding a constant to one regular diagonal
    // pattern would merely slide the whole pattern along the road.
    let phase = (seed as u64).wrapping_mul(0x9e37_79b9_7f4a_7c15);
    let dx = (phase >> 48) as i32;
    let dz = ((phase >> 24) & 0xffff) as i32;
    // Eave variation belongs to the actual site, not its virtual frontage.
    let course = house_address(x, z) / 4;
    if style == "west_europe" {
        const EW: [i32; SPAN + 1] = frontages(&EAST);
        const NS: [i32; SPAN + 1] = frontages(&SOUTH);
        let u = western_address(x.div_euclid(1000) + dx, &EW);
        let v = western_address(z.div_euclid(1000) + dz, &NS);
        return house_address(u, v) % 4 + 4 * course;
    }
    let index = |p: i32, d: i32| (p.div_euclid(2000) + d).rem_euclid(SPAN as i32) as usize;
    let family = (EAST[index(x, dx)] + SOUTH[index(z, dz)]) % 6;
    u32::from(family) + 6 * course
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn long_streets_do_not_trade_one_short_loop_for_another() {
        for seq in [EAST, SOUTH] {
            let at = |i: usize| seq[i % SPAN];
            for start in 0..SPAN {
                for gap in 1..=4 {
                    assert_ne!(at(start), at(start + gap));
                }
                for gap in 5..=20 {
                    assert!((0..6).any(|i| at(start + i) != at(start + i + gap)));
                }
                for trade in 0..6 {
                    assert!((0..8).any(|i| at(start + i) == trade));
                }
            }
        }
    }

    #[test]
    fn western_upgrades_keep_four_columns_but_not_a_four_house_loop() {
        for front in [frontages(&EAST), frontages(&SOUTH)] {
            let bay = |i| western_address(i, &front) / 2000;
            for i in 0..(SPAN as i32 * 2) {
                assert!((0..8).any(|d| bay(i + 2 * d) != bay(i + 2 * d + 8)));
            }
        }
    }

    #[test]
    fn long_rows_and_columns_are_stable_across_seams_and_upgrades() {
        for style in ["west_europe", "nordic_viking"] {
            let count = if style == "west_europe" { 4 } else { 6 };
            for seed in [-31, 0, 2137] {
                let lot = |x, z| residential_lot(style, seed, x, z);
                for i in -15..=1070 {
                    let x = i * 1000;
                    let a = lot(x, x);
                    assert!(a < count * 5);
                    for step in 2..=5 {
                        let d = step * 1000;
                        assert_ne!(a % count, lot(x + d, x) % count);
                        assert_ne!(a % count, lot(x, x + d) % count);
                    }
                }
            }
        }
    }
}
