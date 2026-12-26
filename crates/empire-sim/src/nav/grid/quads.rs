//! Each entry packs this tile (low four bits), east, south and southeast.
//! Per tile: three ground-domain bits and one obstacle bit. A gate counts
//! as an obstacle here: only the normal team-aware test can admit it.
use super::{AIR, GROUND, NavGrid};

pub(super) const OCCUPIED: u16 = 8;

impl NavGrid {
    // Domain and zero/nonzero occupancy are the only inputs. Map boundaries
    // keep the initial occupied sentinel in all missing neighbors.
    pub(super) fn refresh_quads(&mut self, x: i32, y: i32) {
        let tile = self.index(x, y);
        self.rows.update(
            x,
            y,
            if self.obstacles[tile] != 0 {
                0
            } else {
                self.masks[tile]
            },
        );
        let value = self.masks[tile] as u16
            | if self.obstacles[tile] != 0 {
                OCCUPIED
            } else {
                0
            };
        let width = self.width as usize;
        let mut set = |index: usize, shift: u32| {
            let q = &mut self.quads[index];
            *q = (*q & !(0xf << shift)) | (value << shift);
        };
        set(tile, 0);
        if x > 0 {
            set(tile - 1, 4);
        }
        if y > 0 {
            set(tile - width, 8);
            if x > 0 {
                set(tile - width - 1, 12);
            }
        }
    }

    /// A positive answer proves every tile in a 1x1..2x2 rectangle
    /// walkable without testing any gates. Callers check exclusions first.
    #[inline]
    pub(in crate::nav) fn plain_quad(
        &self,
        x: i32,
        y: i32,
        right: i32,
        bottom: i32,
        mask: i32,
    ) -> bool {
        debug_assert!(matches!(right - x, 0 | 1) && matches!(bottom - y, 0 | 1));
        if !self.in_bounds(x, y) {
            return false;
        }
        if mask & AIR != 0 {
            return self.in_bounds(right, bottom);
        }
        let columns = if x == right { 0x0f0f } else { 0xffff };
        let rows = if y == bottom { 0x00ff } else { 0xffff };
        let allowed = (mask & GROUND) as u16 * 0x1111;
        self.quads[self.index(x, y)] & rows & columns & !allowed == 0
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::nav::{LAND, SHALLOW, WATER};
    use empire_contracts::map::{MapDocument, TerrainType};

    fn compare(nav: &NavGrid) {
        // Read the source arrays, never the derived low lane under test.
        for mask in 0..=AIR {
            for x in [-1, 0, 1, 2, 3, 4, nav.width - 1] {
                for y in [-1, 0, 1, 2, 3, 4, nav.height - 1] {
                    let open = |u, v| {
                        if !nav.in_bounds(u, v) {
                            return false;
                        }
                        let i = nav.index(u, v);
                        mask & AIR != 0 || (nav.masks[i] & mask != 0 && nav.obstacles[i] == 0)
                    };
                    assert_eq!(nav.is_walkable(x, y, mask, None, None), open(x, y));
                    for right in x..=x + 1 {
                        for bottom in y..=y + 1 {
                            let expected = (y..=bottom).all(|v| (x..=right).all(|u| open(u, v)));
                            assert_eq!(nav.plain_quad(x, y, right, bottom, mask), expected);
                        }
                    }
                }
            }
        }
    }

    #[test]
    fn quads_follow_overlapping_blockers_gates_bridges_and_thaws() {
        let fixture: serde_json::Value =
            serde_json::from_str(include_str!("../../economy/fixtures/settlement.json")).unwrap();
        let mut map: MapDocument =
            serde_json::from_value(fixture["config"]["map"].clone()).unwrap();
        map.terrain.fill(TerrainType::Grass);
        map.elevation.fill(0);
        map.bridges = None;
        map.territory = None;
        map.terrain[1] = TerrainType::ShallowWater;
        map.terrain[2] = TerrainType::DeepWater;
        let mut nav = NavGrid::new(&map);
        compare(&nav);
        nav.stamp_obstacle(0, 0, 2, 2, 1, None);
        nav.stamp_obstacle(1, 1, 2, 2, 1, Some(5));
        compare(&nav);
        nav.set_winter_freeze(true);
        compare(&nav);
        nav.stamp_obstacle(0, 0, 2, 2, -1, None);
        compare(&nav);
        assert!(nav.is_walkable(1, 1, LAND, Some(5), None));
        assert!(!nav.plain_quad(1, 1, 1, 1, LAND));
        // Even a zero-crossing dock approach still observes gate access,
        // and crossing just one face must respect exclusions on either end.
        let from = empire_contracts::generated::Vec2i { x: 1000, y: 1999 };
        let exclusion = std::collections::BTreeSet::from([nav.index(1, 1)]);
        for x in [1999, 2000] {
            let to = empire_contracts::generated::Vec2i { x, y: 1000 };
            assert!(nav.can_travel(&from, &to, LAND, Some(5), None));
            assert!(!nav.can_travel(&from, &to, LAND, Some(6), None));
            assert!(!nav.can_travel(&from, &to, LAND, Some(5), Some(&exclusion)));
            assert!(!nav.can_travel(&to, &from, LAND, Some(5), Some(&exclusion)));
        }
        nav.stamp_bridge(2, 0, 1, 1, 1);
        nav.set_winter_freeze(false);
        compare(&nav);
        assert!(nav.is_walkable(2, 0, LAND, None, None));
        nav.stamp_bridge(2, 0, 1, 1, -1);
        nav.stamp_obstacle(1, 1, 2, 2, -1, Some(5));
        compare(&nav);
        assert!(nav.plain_quad(1, 0, 2, 0, WATER | SHALLOW));
    }
}
