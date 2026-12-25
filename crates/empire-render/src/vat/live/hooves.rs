//! The high and low saddles have different stance windows. Follow four
//! material patches in the original position atlas, not the hoof nearest
//! the ground in a particular frame. Positions and intervals are local.
use super::PoseClock;
use bevy::prelude::*;

pub(super) fn read(clock: &PoseClock, clip: u32, key: f32) -> Option<[Vec3; 4]> {
    let keys = clock.score.marks?.1.get(clip as usize)?;
    let last = keys.len().checked_sub(1)?;
    let t = key.clamp(0., 1.) * last as f32;
    let a = t as usize;
    let b = (a + 1).min(last);
    let at = |index: usize, i: usize| {
        let row = &keys[index];
        Vec3::new(
            row[3 * i] as f32,
            row[3 * i + 1] as f32,
            row[3 * i + 2] as f32,
        )
    };
    Some(std::array::from_fn(|i| {
        at(a, i).lerp(at(b, i), t.fract()) * 0.001
    }))
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::vat::score;
    use bevy::mesh::MeshTag;

    #[test]
    fn pacing_and_four_beat_walks_keep_different_supports() {
        let mut clock = PoseClock::new(MeshTag::new(0));
        for (name, planted) in [
            ("v2_knight_west_europe", true),
            ("v2_camel_rider_desert_oasis", false),
        ] {
            clock.score.marks = score::guide(name);
            let at = read(&clock, 1, 0.18).expect("four feet");
            assert_eq!(at[0].y < 0.024, planted);
            assert!(at[2].z < 0. && at[0].x > 0.);
            for gait in [1, 2, 5] {
                assert_eq!(read(&clock, gait, 0.), read(&clock, gait, 1.));
            }
            assert!(read(&clock, 4, 0.5).is_none());
        }
    }
}
