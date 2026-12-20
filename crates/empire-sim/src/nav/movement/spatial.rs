//! Read-only broad phase for a complete movement sample. Unlike the general
//! spatial hash, no queries or incremental edits occur while it is collected.
use std::collections::BTreeMap;

const CELL: i32 = 4_000;
const SIDE: usize = 64;
type Cell = (u16, u16);

#[derive(Clone, Copy, PartialEq, Eq)]
struct Member {
    id: i32,
    cell: Cell,
}

#[derive(Clone, Copy, Default)]
struct Span {
    start: usize,
    end: usize,
}

/// A direct table covers the first 256 tiles along each axis. Other cells
/// (including wrapped negatives) use the same exact keys in a sparse overflow.
#[derive(Default)]
pub struct MotionGrid {
    members: Vec<Member>,
    used: usize,
    changed: bool,
    spans: Vec<Span>,
    occupied: Vec<usize>,
    ids: Vec<i32>,
    overflow: BTreeMap<Cell, Vec<i32>>,
}

fn direct((x, y): Cell) -> Option<usize> {
    let (x, y) = (usize::from(x), usize::from(y));
    (x < SIDE && y < SIDE).then_some(y * SIDE + x)
}

impl MotionGrid {
    pub(in crate::nav) fn begin(&mut self) {
        self.used = 0;
        self.changed = false;
    }

    pub(in crate::nav) fn record(&mut self, id: i32, x: i32, y: i32) {
        let member = Member {
            id,
            cell: (x.div_euclid(CELL) as u16, y.div_euclid(CELL) as u16),
        };
        if let Some(old) = self.members.get_mut(self.used) {
            if *old != member {
                *old = member;
                self.changed = true;
            }
        } else {
            self.members.push(member);
            self.changed = true;
        }
        self.used += 1;
    }

    pub(in crate::nav) fn finish(&mut self) {
        if !self.changed && self.used == self.members.len() {
            return;
        }
        self.members.truncate(self.used);
        // The simulation visits unique IDs in order. For arbitrary AgentFrame
        // input retain the last position of each ID, just like insert_or_update.
        if !self.members.is_sorted_by(|a, b| a.id < b.id) {
            self.members.reverse();
            self.members.sort_by_key(|m| m.id);
            self.members.dedup_by_key(|m| m.id);
        }
        self.spans.resize(SIDE * SIDE, Span::default());
        for i in self.occupied.drain(..) {
            self.spans[i] = Span::default();
        }
        self.overflow.clear();
        // Count only occupied cells, then lay their ID runs out consecutively.
        for m in &self.members {
            if let Some(i) = direct(m.cell) {
                let span = &mut self.spans[i];
                if span.end == 0 {
                    self.occupied.push(i);
                }
                span.end += 1;
            } else {
                self.overflow.entry(m.cell).or_default().push(m.id);
            }
        }
        let mut len = 0;
        for &i in &self.occupied {
            let span = &mut self.spans[i];
            let count = span.end;
            span.start = len;
            span.end = len;
            len += count;
        }
        self.ids.resize(len, 0);
        for m in &self.members {
            if let Some(i) = direct(m.cell) {
                let span = &mut self.spans[i];
                self.ids[span.end] = m.id;
                span.end += 1;
            }
        }
    }

    pub fn query_radius(&self, x: i32, y: i32, r: i32) -> Vec<i32> {
        let mut result = Vec::new();
        self.query_radius_into(x, y, r, &mut result);
        result
    }

    pub fn query_radius_into(&self, x: i32, y: i32, r: i32, out: &mut Vec<i32>) {
        out.clear();
        if self.members.is_empty() {
            return;
        }
        let coord = |v: i32, d: i64| (i64::from(v) + d).div_euclid(i64::from(CELL));
        let r = i64::from(r);
        let mut merge = false;
        for cy in coord(y, -r)..=coord(y, r) {
            for cx in coord(x, -r)..=coord(x, r) {
                let cell = (cx as u16, cy as u16);
                let ids = if let Some(i) = direct(cell) {
                    let span = self.spans[i];
                    &self.ids[span.start..span.end]
                } else if let Some(ids) = self.overflow.get(&cell) {
                    ids.as_slice()
                } else {
                    continue;
                };
                if !ids.is_empty() {
                    merge |= !out.is_empty();
                    out.extend_from_slice(ids);
                }
            }
        }
        // A single run is already in global ID order. Never expose cell order.
        if merge {
            out.sort_unstable();
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::math::SpatialHashGrid;

    type Sample = (i32, i32, i32);

    fn check(grid: &mut MotionGrid, roster: &[Sample], queries: &[Sample]) {
        let mut reference = SpatialHashGrid::default();
        grid.begin();
        for &(id, x, y) in roster {
            reference.insert_or_update(id, x, y);
            grid.record(id, x, y);
        }
        grid.finish();
        let mut scratch = vec![12345];
        for &(x, y, r) in queries {
            let expected = reference.query_radius(x, y, r);
            grid.query_radius_into(x, y, r, &mut scratch);
            assert_eq!(scratch, expected, "{x},{y} r={r}");
            assert_eq!(grid.query_radius(x, y, r), expected);
        }
    }

    #[test]
    fn births_deaths_cell_changes_sparse_and_unordered_ids() {
        let mut grid = MotionGrid::default();
        let queries = [
            (0, 0, 0),
            (4_000, 0, 0),
            (4_000, 4_000, 4_000),
            (0, 0, 9_000),
        ];
        let mut roster = [(-5, 4_000, 5), (13, 4_001, 6), (i32::MAX, 3_999, 9)];
        check(&mut grid, &[], &queries);
        check(&mut grid, &roster, &queries);
        roster[1].1 += 20; // Same cell.
        check(&mut grid, &roster, &queries);
        roster[2].1 += 1; // Crossing into an occupied cell.
        check(&mut grid, &roster, &queries);
        check(&mut grid, &roster[..2], &queries);
        check(
            &mut grid,
            &[(99, 1, 2), (1, 4_500, 7), (-3, 0, 0), (99, 4_001, 0)],
            &queries,
        );
        check(&mut grid, &[], &queries);
    }

    #[test]
    fn wrapped_16_bit_cells_and_wide_query_arithmetic() {
        let wrap = 65_536 * CELL;
        let edge = SIDE as i32 * CELL;
        let roster = [
            (90, -1, -CELL),
            (41, wrap - 1, wrap - CELL),
            (3, -wrap, 1),
            (1, 0, 0),
            (4, edge - 1, edge),
            (5, edge, edge - 1),
            (11, edge - 1, edge - 1),
            (6, i32::MAX, i32::MIN),
            (2, i32::MIN, i32::MAX),
        ];
        let queries = [
            (-1, -1, 0),
            (0, 0, 1),
            (wrap, wrap, CELL),
            (-wrap, 0, CELL + 1),
            (edge, edge, 1),
            (i32::MAX, i32::MIN, CELL),
            (i32::MIN, i32::MAX, CELL),
        ];
        let mut grid = MotionGrid::default();
        check(&mut grid, &roster, &queries);
        check(&mut grid, &roster[2..], &queries);
    }
}
