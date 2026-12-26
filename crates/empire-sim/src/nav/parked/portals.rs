use empire_contracts::generated::Vec2i;

use super::{Bounds, ParkedArea, sq};
use crate::math::{MILLI_TILE, milli_to_tile};

const MAX_GAP: i32 = 350;

pub(super) fn street_window(start: &Vec2i, goal: &Vec2i) -> Bounds {
    let pad = 2 * MILLI_TILE;
    (
        start.x.min(goal.x) - pad,
        start.y.min(goal.y) - pad,
        start.x.max(goal.x) + pad,
        start.y.max(goal.y) + pad,
    )
}

impl ParkedArea<'_> {
    fn portals(&self, window: Option<Bounds>) -> Vec<Vec2i> {
        let mut portals = Vec::new();
        let mut candidates = Vec::new();
        for a in self.discs {
            // The portal lies at most radius + half the allowed gap from
            // the first disc on either axis. Keep distant discs for all
            // collision tests, but never enumerate their impossible pairs.
            let extent = a.radius + MAX_GAP / 2;
            if window.is_some_and(|(left, top, right, bottom)| {
                a.x + extent < left
                    || a.x - extent > right
                    || a.y + extent < top
                    || a.y - extent > bottom
            }) {
                continue;
            }
            let reach = a.radius + MAX_GAP;
            // A disc may cover four or more tiles. Emit each neighbour
            // just once, in exactly the original sorted index order.
            let mut nearby = 0_u128;
            candidates.clear();
            for y in milli_to_tile(a.y - reach)..=milli_to_tile(a.y + reach) {
                for x in milli_to_tile(a.x - reach)..=milli_to_tile(a.x + reach) {
                    if let Some(bucket) = self.bucket(self.nav.index(x, y)) {
                        for &index in bucket {
                            if index < 128 {
                                nearby |= 1 << index;
                            } else {
                                candidates.push(index);
                            }
                        }
                    }
                }
            }
            candidates.sort_unstable();
            candidates.dedup();
            let low = std::iter::from_fn(|| {
                if nearby == 0 {
                    return None;
                }
                let index = nearby.trailing_zeros() as usize;
                nearby &= nearby - 1;
                Some(index)
            });
            for index in low.chain(candidates.iter().copied()) {
                let b = self.discs[index];
                if b.id <= a.id {
                    continue;
                }
                let (dx, dy) = (b.x - a.x, b.y - a.y);
                let d2 = sq(dx, dy);
                let inner = a.radius + b.radius;
                // Coincident points have no direction, even for zero-size hulls.
                if d2 == 0
                    || d2 < i64::from(inner).pow(2)
                    || d2 >= i64::from(inner + MAX_GAP + 1).pow(2)
                {
                    continue;
                }
                let len = d2.isqrt();
                let offset = i64::from(a.radius) + (len - i64::from(inner)) / 2;
                let point = Vec2i {
                    x: a.x + (i64::from(dx) * offset / len) as i32,
                    y: a.y + (i64::from(dy) * offset / len) as i32,
                };
                if window.is_none_or(|(left, top, right, bottom)| {
                    (left..=right).contains(&point.x) && (top..=bottom).contains(&point.y)
                }) {
                    portals.push(point);
                }
            }
        }
        portals
    }

    pub(super) fn portal_path(&self, start: &Vec2i, goal: &Vec2i) -> Option<Vec<Vec2i>> {
        // The broad search spans twelve tiles to find obstructions, not
        // shortcuts via a distant crowd. Fall back to the local lattice.
        let window = self.nav.street_traffic.then(|| street_window(start, goal));
        let mut portals = self.portals(window);
        let mut nearest = |origin: &Vec2i| {
            // Ties include both coordinates and are indistinguishable.
            portals.sort_unstable_by_key(|p| (sq(p.x - origin.x, p.y - origin.y), p.y, p.x));
            let mut clear = portals.iter().filter(|p| self.clear(origin, p)).cloned();
            std::array::from_fn::<_, 8, _>(|_| clear.next())
        };
        let entrances = nearest(start);
        let mut exits = None;
        for entry in entrances.into_iter().flatten() {
            if self.clear(&entry, goal) {
                return Some(vec![entry, goal.clone()]);
            }
            for exit in exits.get_or_insert_with(|| nearest(goal)).iter().flatten() {
                if self.clear(&entry, exit) {
                    return Some(vec![entry, exit.clone(), goal.clone()]);
                }
            }
        }
        None
    }
}

#[test]
fn street_portals_match_post_filtering_in_pair_order_including_the_largest_gap() {
    use super::{Disc, ParkedPath};
    use crate::nav::{LAND, NavGrid, TravelProfile};

    let fixture: serde_json::Value =
        serde_json::from_str(include_str!("../../economy/fixtures/settlement.json")).unwrap();
    let nav = NavGrid::new(&serde_json::from_value(fixture["config"]["map"].clone()).unwrap());
    let mut work = ParkedPath::default();
    for row in 0..5 {
        for col in 0..8 {
            work.discs.push(Disc {
                id: row * 8 + col,
                x: 4000 + col * 1000,
                y: 7500 + row * 850,
                radius: 325,
                radius_sq: 325 * 325,
                reachable_sq: 325 * 325,
            });
        }
    }
    for id in 40..42 {
        work.discs.push(Disc {
            id,
            x: 3200,
            y: 3200,
            radius: 0,
            radius_sq: 0,
            reachable_sq: 0,
        });
    }
    work.index_discs(&nav);
    let area = ParkedArea {
        nav: &nav,
        profile: TravelProfile {
            mask: LAND,
            team: Some(1),
            radius: 280,
            excluded_tiles: None,
        },
        discs: &work.discs,
        buckets: &work.buckets,
        lattice_tile_masks: &work.lattice_tile_masks,
        bounds: (0, 0, 12000, 12000),
    };
    let broad = area.portals(None);
    assert!(!broad.contains(&Vec2i { x: 3200, y: 3200 }));
    assert!(broad.contains(&Vec2i { x: 4500, y: 7500 }));
    for left in [3000, 4500, 4501, 5750, 8200] {
        let window = (left, 7500, left + 2750, 9200);
        let old = broad
            .iter()
            .filter(|p| (left..=left + 2750).contains(&p.x) && (7500..=9200).contains(&p.y));
        assert!(area.portals(Some(window)).iter().eq(old));
    }
}
