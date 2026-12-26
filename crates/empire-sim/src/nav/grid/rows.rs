//! Long sweeps and obstacle certificates inspect horizontal strips, not
//! arbitrary tile sets. One bit per tile and domain rules out a whole row
//! at once. Occupied gates still go through the team-aware check.
use super::{AIR, NavGrid};
use crate::nav::{LAND, SHALLOW, WATER};

#[derive(Default, Clone, Copy)]
struct Plane {
    land: u64,
    shallow: u64,
    water: u64,
}

impl Plane {
    #[inline]
    fn allowed(&self, mask: i32) -> u64 {
        let mut bits = 0;
        if mask & LAND != 0 {
            bits |= self.land;
        }
        if mask & SHALLOW != 0 {
            bits |= self.shallow;
        }
        if mask & WATER != 0 {
            bits |= self.water;
        }
        bits
    }
}

pub(super) struct Rows {
    columns: usize,
    words: Vec<Plane>,
}

impl Rows {
    pub(super) fn new(width: i32, height: i32) -> Self {
        let columns = (width as usize).div_ceil(64);
        Self {
            columns,
            words: vec![Plane::default(); columns * height as usize],
        }
    }

    pub(super) fn update(&mut self, x: i32, y: i32, mask: i32) {
        let word = &mut self.words[(y as usize) * self.columns + x as usize / 64];
        let bit = 1u64 << (x % 64);
        for (allowed, domain) in [
            (&mut word.land, LAND),
            (&mut word.shallow, SHALLOW),
            (&mut word.water, WATER),
        ] {
            if mask & domain != 0 {
                *allowed |= bit;
            } else {
                *allowed &= !bit;
            }
        }
    }
}

impl NavGrid {
    /// Potential blockers, low bit = left. Must be in bounds, 1..=64 tiles
    /// inclusive. Excluded tiles are query-local; the caller handles them.
    #[inline]
    pub(in crate::nav) fn obstacles_in_row(&self, left: i32, right: i32, y: i32, mask: i32) -> u64 {
        debug_assert!(
            self.in_bounds(left, y)
                && self.in_bounds(right, y)
                && (left..left + 64).contains(&right)
        );
        if mask & AIR != 0 {
            return 0;
        }
        let index = y as usize * self.rows.columns + left as usize / 64;
        let shift = left % 64;
        let mut bits = self.rows.words[index].allowed(mask) >> shift;
        if left / 64 != right / 64 {
            bits |= self.rows.words[index + 1].allowed(mask) << (64 - shift);
        }
        !bits & (u64::MAX >> (63 - (right - left)))
    }
}

#[test]
fn strips_match_point_tests_across_words_gates_ice_and_rebuilds() {
    use empire_contracts::map::{MapDocument, TerrainType};
    let fixture: serde_json::Value =
        serde_json::from_str(include_str!("../../economy/fixtures/settlement.json")).unwrap();
    let mut map: MapDocument = serde_json::from_value(fixture["config"]["map"].clone()).unwrap();
    map.width = 131;
    map.height = 9;
    map.elevation = vec![0; 1179];
    map.terrain = (0..1179)
        .map(|i| match i % 5 {
            0 => TerrainType::ShallowWater,
            1 => TerrainType::DeepWater,
            _ => TerrainType::Grass,
        })
        .collect();
    map.bridges = None;
    map.territory = None;
    let mut nav = NavGrid::new(&map);
    let check = |grid: &NavGrid| {
        for y in [0, 1, 3, 4, 5, 8] {
            for left in [0, 1, 9, 60, 63, 64, 65, 67, 101, 127, 128, 130] {
                for right in [left, (left + 1).min(130), (left + 63).min(130)] {
                    for mask in 0..=AIR {
                        let mut expected = 0;
                        for x in left..=right {
                            if !grid.is_walkable(x, y, mask, None, None) {
                                expected |= 1u64 << (x - left);
                            }
                        }
                        assert_eq!(grid.obstacles_in_row(left, right, y, mask), expected);
                    }
                }
            }
        }
    };
    check(&nav);
    nav.stamp_obstacle(62, 3, 5, 2, 1, None);
    nav.stamp_obstacle(63, 4, 3, 2, 1, Some(3));
    check(&nav);
    nav.stamp_bridge(127, 3, 3, 1, 1);
    nav.set_winter_freeze(true);
    check(&nav);
    nav.stamp_obstacle(62, 3, 5, 2, -1, None);
    nav.set_winter_freeze(false);
    check(&nav);
    nav.stamp_bridge(127, 3, 3, 1, -1);
    nav.stamp_obstacle(63, 4, 3, 2, -1, Some(3));
    check(&nav);
}
