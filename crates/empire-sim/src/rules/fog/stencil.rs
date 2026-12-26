//! Moving one tile replaces two discs by their non-overlapping rims.
//! Interior cells have positive coverage before and after the adjacent
//! remove/add pair. They can neither gain nor lose exploration here.
use super::{Bounds, SightSource, disc_widths};

#[derive(Clone, Copy)]
pub(super) struct Stamp {
    pub source: SightSource,
    pub add: bool,
    cut: (i32, i32),
}

#[derive(Clone)]
pub(super) struct Stencil(Vec<(i32, i32, i32)>);

impl Stamp {
    pub fn full(source: SightSource, add: bool) -> Self {
        Self {
            source,
            add,
            cut: (0, 0),
        }
    }

    pub fn replace(old: SightSource, new: SightSource) -> [Self; 2] {
        let mut remove = Self::full(old, false);
        let mut add = Self::full(new, true);
        if old.owner_id == new.owner_id
            && old.radius == new.radius
            && old.tile_x.abs_diff(new.tile_x) <= 1
            && old.tile_y.abs_diff(new.tile_y) <= 1
        {
            let (x, y) = (new.tile_x - old.tile_x, new.tile_y - old.tile_y);
            remove.cut = (x, y);
            add.cut = (-x, -y);
        }
        [remove, add]
    }

    pub fn key(self) -> (i32, i32, i32) {
        (self.source.radius, self.cut.0, self.cut.1)
    }

    pub fn build(self) -> Stencil {
        let (r, dx, dy) = self.key();
        let widths = disc_widths(r);
        let mut spans = Vec::new();
        for y in -r..=r {
            let half = widths[y.unsigned_abs() as usize];
            let mut emit = |left, right| {
                if left <= right {
                    spans.push((y, left, right));
                }
            };
            // Keep top-to-bottom, then left-to-right order of additions:
            // the exploration log and save payload are ordered.
            if (dx, dy) != (0, 0)
                && let Some(&exclude) = widths.get((y - dy).unsigned_abs() as usize)
            {
                emit(-half, half.min(dx - exclude - 1));
                emit((-half).max(dx + exclude + 1), half);
            } else {
                emit(-half, half);
            }
        }
        Stencil(spans)
    }
}

impl Stencil {
    pub fn paint(&self, bounds: Bounds, source: SightSource, mut visit: impl FnMut(usize, usize)) {
        for &(dy, lo, hi) in &self.0 {
            let y = source.tile_y + dy;
            let left = (source.tile_x + lo).max(0);
            let right = (source.tile_x + hi).min(bounds.width - 1);
            if left <= right && (0..bounds.height).contains(&y) {
                let row = y * bounds.width;
                visit((row + left) as usize, (row + right) as usize);
            }
        }
    }
}

#[test]
fn clipped_rims_match_ordered_disc_differences_at_corners_and_interior() {
    let bounds = Bounds {
        width: 19,
        height: 13,
    };
    let disc = |source: SightSource| {
        let mut tiles = Vec::new();
        bounds.spans(source, &disc_widths(source.radius), |a, b| {
            tiles.extend(a..=b)
        });
        tiles
    };
    for radius in [0, 1, 2, 4, 9, 20] {
        for (tile_x, tile_y) in [(-1, 0), (0, 0), (8, 6), (18, 12), (18, 3), (4, 13)] {
            let a = SightSource {
                id: 8,
                owner_id: 1,
                tile_x,
                tile_y,
                radius,
            };
            for (dx, dy) in [
                (-1, -1),
                (0, -1),
                (1, -1),
                (-1, 0),
                (1, 0),
                (-1, 1),
                (0, 1),
                (1, 1),
            ] {
                let b = SightSource {
                    tile_x: tile_x + dx,
                    tile_y: tile_y + dy,
                    ..a
                };
                for (edge, other) in Stamp::replace(a, b).into_iter().zip([b, a]) {
                    let mut tiles = Vec::new();
                    edge.build()
                        .paint(bounds, edge.source, |a, b| tiles.extend(a..=b));
                    let mut expected = disc(edge.source);
                    let cut = disc(other);
                    expected.retain(|i| cut.binary_search(i).is_err());
                    assert_eq!(tiles, expected);
                }
            }
        }
    }
}
