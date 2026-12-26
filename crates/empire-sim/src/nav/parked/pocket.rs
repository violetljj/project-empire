use super::{Extent, ParkedArea};
use crate::math::{MILLI_TILE, milli_to_tile};
use empire_contracts::generated::Vec2i;

/// All lattice resolutions in an area ask exactly the same tile-level
/// enclosure question. Keep the proof only for the current recovery.
#[derive(Default)]
pub(super) struct Pocket {
    result: Option<bool>,
    generation: u16,
    seen: Vec<u16>,
    queue: Vec<(i32, i32)>,
}

impl Pocket {
    pub(super) fn reset(&mut self) {
        self.result = None;
    }

    pub(super) fn sealed(
        &mut self,
        area: &ParkedArea<'_>,
        start: &Vec2i,
        goal: &Vec2i,
        tested: &mut Extent,
    ) -> bool {
        if let Some(answer) = self.result {
            return answer;
        }
        let answer = self.search(area, start, goal, tested);
        self.result = Some(answer);
        answer
    }

    fn search(
        &mut self,
        area: &ParkedArea<'_>,
        start: &Vec2i,
        goal: &Vec2i,
        tested: &mut Extent,
    ) -> bool {
        let p = area.profile;
        if p.radius == 0 {
            return false;
        }
        let (x0, y0, x1, y1) = area.bounds;
        let (left, top, right, bottom) = (
            milli_to_tile(x0),
            milli_to_tile(y0),
            milli_to_tile(x1),
            milli_to_tile(y1),
        );
        let nav = area.nav;
        self.generation = self.generation.wrapping_add(1);
        if self.generation == 0 {
            self.seen.fill(0);
            self.generation = 1;
        }
        self.seen.resize((nav.width * nav.height) as usize, 0);
        let first = (milli_to_tile(start.x), milli_to_tile(start.y));
        let target = (milli_to_tile(goal.x), milli_to_tile(goal.y));
        self.queue.clear();
        self.queue.push(first);
        if nav.in_bounds(first.0, first.1) {
            self.seen[nav.index(first.0, first.1)] = self.generation;
        }
        let mut head = 0;
        while let Some(&(x, y)) = self.queue.get(head) {
            head += 1;
            if (x, y) == target {
                return false;
            }
            tested.include(
                x * MILLI_TILE + MILLI_TILE / 2,
                y * MILLI_TILE + MILLI_TILE / 2,
            );
            let discs = area.bucket(nav.index(x, y));
            for (nx, ny) in [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)] {
                if !(left..=right).contains(&nx) || !(top..=bottom).contains(&ny) {
                    continue;
                }
                let index = nav.index(nx, ny);
                if self.seen[index] == self.generation {
                    continue;
                }
                if !nav.is_walkable(nx, ny, p.mask, p.team, p.excluded_tiles) {
                    self.seen[index] = self.generation;
                    continue;
                }
                // A closed entrance does not close this tile from other sides.
                if discs.is_some_and(|d| area.sealed_face(x, y, nx, ny, d)) {
                    continue;
                }
                if self.queue.len() == 96 {
                    return false;
                }
                self.seen[index] = self.generation;
                self.queue.push((nx, ny));
            }
        }
        true
    }
}
