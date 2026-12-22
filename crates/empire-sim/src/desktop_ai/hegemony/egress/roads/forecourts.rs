//! A two-file hall can acquire a blind end even while both tiles at the
//! door are free: the only way out is now *back through* the hall.
//! Keep one short witness per working file, never per candidate foundation.
use super::{Footprint, Roads, Tile, route};

pub(in super::super) struct Forecourts<'a> {
    roads: &'a Roads,
    ways: Vec<Way>,
}

struct Way {
    hall: Footprint,
    door: Tile,
    path: Vec<Tile>,
}

impl Roads {
    // The corridor itself is deliberately excluded. Allow a turn and
    // shared side streets. No two-tile apron or straight avenue required.
    fn approach(
        &self,
        hall: Footprint,
        door: Tile,
        closed: Option<Footprint>,
    ) -> Option<Vec<Tile>> {
        let apron = hall.padded(3);
        // A sideways step into the other file is not an independent
        // approach. Once clear of the doors, a shared bend is fine.
        route(
            apron.padded(1),
            [door],
            |p| {
                !hall.covers(p)
                    && closed.is_none_or(|lot| !lot.covers(p))
                    && self.open(p)
                    && (p == door || !hall.mouths().any(|(a, b)| p == a || p == b))
            },
            |p| !apron.covers(p),
        )
    }

    pub(in super::super) fn forecourts(&self, lot: Footprint) -> Forecourts<'_> {
        let mut ways = Vec::new();
        for &hall in &self.arcades {
            // A wider housing search supplies its extra margin in `lot`.
            if !hall.padded(4).overlaps(lot.padded(12)) {
                continue;
            }
            for door in hall.mouths().flat_map(|(a, b)| [a, b]) {
                if let Some(path) = self.approach(hall, door, None) {
                    ways.push(Way { hall, door, path });
                }
            }
        }
        Forecourts { roads: self, ways }
    }
}

impl Forecourts<'_> {
    pub(in super::super) fn seals(&self, lot: Footprint) -> bool {
        self.ways.iter().any(|way| {
            way.path.iter().any(|&p| lot.covers(p))
                && self.roads.approach(way.hall, way.door, Some(lot)).is_none()
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn lot(x: i32, y: i32, width: i32, height: i32) -> Footprint {
        Footprint {
            x,
            y,
            width,
            height,
        }
    }

    #[test]
    fn a_bend_must_reach_the_street_without_backtracking_through_the_hall() {
        // Both orientations. Trees above a two-file passage; a workshop
        // closes the left bend. The right bend is the only approach left.
        for rotate in [false, true] {
            let plot = |x, y, w, h| {
                if rotate {
                    lot(y, x, h, w)
                } else {
                    lot(x, y, w, h)
                }
            };
            let hall = plot(9, 9, 4, 3);
            let mine = plot(13, 8, 2, 2);
            let trees = plot(10, 6, 4, 2);
            let workshop = plot(7, 6, 3, 3);
            let mut map = Roads {
                width: 23,
                height: 23,
                free: vec![true; 23 * 23],
                exits: vec![false; 23 * 23],
                markets: Vec::new(),
                arcades: Vec::new(),
            };
            map.occupy(hall, true);
            map.mark(trees, false);
            assert!(
                map.forecourts(mine).seals(mine),
                "both turns now carry traffic"
            );
            assert!(map.forecourts(workshop).seals(workshop));
            map.mark(workshop, false);
            assert!(hall.mouths().all(|(a, b)| map.open(a) && map.open(b)));
            assert!(!map.blocks_loading_area(mine), "the mine misses the doors");
            let ways = map.forecourts(mine);
            assert!(ways.seals(mine));
            assert!(!ways.seals(plot(15, 11, 2, 2)));
            map.mark(mine, false);
            assert!(
                !map.forecourts(mine).seals(plot(10, 8, 1, 1)),
                "do not add a second penalty for an existing blind end"
            );
            map.mark(mine, true);
            map.mark(trees, true);
            assert!(!map.forecourts(mine).seals(mine), "clearing an exit counts");
        }
    }
}
