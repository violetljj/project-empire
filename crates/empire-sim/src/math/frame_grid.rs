//! Broad phase for a complete, ordered actor sample. Compare the flat list of
//! occupied cells with the last tick, rebuilding runs only when membership
//! changes. Queries and exceptional combat edits occur only after finish().
use std::collections::BTreeMap;

use super::bands::{Band, ROWS};

const SIDE: usize = 64;
// Two-tile wildlife cells need twice the prefix range. The fallback
// table of cell spans remains 64x64, with overflow keyed identically.
const BAND_SIDE: usize = 128;
const DENSE_LIMIT: usize = 8 * ROWS;
type Cell = (u16, u16);

/// A filter over the *ordered samples*, not IDs or tiles. Valid from finish()
/// until the first insertion, removal or reposition. For an oversized frame
/// the normal unfiltered query remains available.
#[derive(Default)]
pub(crate) struct FrameSelection([u64; DENSE_LIMIT / ROWS]);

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

/// A direct table covers the first 64 cells along each axis. Other cells
/// (including wrapped negatives) use the same exact keys in a sparse overflow.
#[derive(Default)]
pub struct FrameGrid<const CELL: i32> {
    members: Vec<Member>,
    used: usize,
    needs_rebuild: bool,
    selection_valid: bool,
    bands: Vec<Band<{ BAND_SIDE + 1 }>>,
    spans: Vec<Span>,
    occupied: Vec<usize>,
    ids: Vec<i32>,
    overflow: BTreeMap<Cell, Vec<i32>>,
}

fn direct((x, y): Cell) -> Option<usize> {
    let (x, y) = (usize::from(x), usize::from(y));
    (x < SIDE && y < SIDE).then_some(y * SIDE + x)
}

fn banded((x, y): Cell) -> bool {
    usize::from(x.max(y)) < BAND_SIDE
}

fn relocate(bands: &mut [Band<{ BAND_SIDE + 1 }>], row: usize, old: Member, new: Member) -> bool {
    if bands.is_empty() || old.id != new.id || !banded(new.cell) {
        return false;
    }
    let xy = |m: Member| (usize::from(m.cell.0), usize::from(m.cell.1));
    bands[row / ROWS].relocate(row % ROWS, xy(old), xy(new));
    true
}

impl<const CELL: i32> FrameGrid<CELL> {
    // Both a position and the sum/difference of two i32 coordinates
    // fit in 31 signed bits after the first floor division by four.
    #[inline]
    fn coordinate(v: i64) -> i64 {
        if CELL == 4 * super::MILLI_TILE {
            i64::from(super::milli_to_tile((v >> 2) as i32))
        } else {
            v.div_euclid(i64::from(CELL))
        }
    }

    pub(crate) fn begin(&mut self) {
        self.used = 0;
        self.needs_rebuild = false;
        self.selection_valid = true;
    }

    pub(crate) fn select_last(&self, selection: &mut FrameSelection) {
        let row = self.used - 1;
        if let Some(mask) = selection.0.get_mut(row / ROWS) {
            *mask |= 1 << (row % ROWS);
        }
    }

    pub(crate) fn record(&mut self, id: i32, x: i32, y: i32) {
        let member = Member {
            id,
            cell: (
                Self::coordinate(i64::from(x)) as u16,
                Self::coordinate(i64::from(y)) as u16,
            ),
        };
        if let Some(old) = self.members.get_mut(self.used) {
            if *old != member {
                // A cell crossing in a stable frame touches only the prefixes
                // between the two cells. A later insertion, removal or overflow
                // still causes finish() to replace all partially updated bands.
                let before = std::mem::replace(old, member);
                if !self.needs_rebuild {
                    self.needs_rebuild = !relocate(&mut self.bands, self.used, before, member);
                }
            }
        } else {
            self.members.push(member);
            self.needs_rebuild = true;
        }
        self.used += 1;
    }

    pub(crate) fn finish(&mut self) {
        if !self.needs_rebuild && self.used == self.members.len() {
            return;
        }
        self.members.truncate(self.used);
        // The simulation visits unique IDs in order. For arbitrary AgentFrame
        // input retain the last position of each ID, just like insert_or_update.
        if !self.members.is_sorted_by(|a, b| a.id < b.id) {
            self.selection_valid = false;
            self.members.reverse();
            self.members.sort_by_key(|m| m.id);
            self.members.dedup_by_key(|m| m.id);
        }
        // Small ordered frames: most rectangles touch several cells. Four
        // prefix reads per 64 actors avoid sorting the same IDs for each one.
        if self.members.len() <= DENSE_LIMIT && self.members.iter().all(|m| banded(m.cell)) {
            self.bands
                .resize_with(self.members.len().div_ceil(ROWS), Band::default);
            for (chunk, band) in self.members.chunks(ROWS).zip(&mut self.bands) {
                band.rebuild(
                    chunk
                        .iter()
                        .map(|m| (usize::from(m.cell.0), usize::from(m.cell.1))),
                );
            }
            return;
        }
        self.bands.clear();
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

    // Most ticks have no deaths exposing occupants. Re-index immediately on
    // those rare edits so subsequent shots use the *new* positions this tick.
    pub(crate) fn insert_or_update(&mut self, id: i32, x: i32, y: i32) {
        self.selection_valid = false;
        let member = Member {
            id,
            cell: (
                Self::coordinate(i64::from(x)) as u16,
                Self::coordinate(i64::from(y)) as u16,
            ),
        };
        match self.members.binary_search_by_key(&id, |m| m.id) {
            Ok(i) if self.members[i] == member => return,
            Ok(i) => {
                let old = std::mem::replace(&mut self.members[i], member);
                if relocate(&mut self.bands, i, old, member) {
                    return;
                }
            }
            Err(i) => self.members.insert(i, member),
        }
        self.refresh();
    }

    pub(crate) fn remove(&mut self, id: i32) {
        self.selection_valid = false;
        if let Ok(i) = self.members.binary_search_by_key(&id, |m| m.id) {
            self.members.remove(i);
            self.refresh();
        }
    }

    fn refresh(&mut self) {
        self.used = self.members.len();
        self.needs_rebuild = true;
        self.finish();
    }

    pub fn query_radius(&self, x: i32, y: i32, r: i32) -> Vec<i32> {
        let mut result = Vec::new();
        self.query_radius_into(x, y, r, &mut result);
        result
    }

    pub fn query_radius_into(&self, x: i32, y: i32, r: i32, out: &mut Vec<i32>) {
        out.clear();
        if !self.visit_ordered(x, y, r, |id| out.push(id)) {
            self.collect_runs(x, y, r, out);
        }
    }

    /// The prefix grid already visits rows in ID order. Only the general
    /// path needs temporary storage to merge multiple runs in that order.
    pub(crate) fn visit_radius(
        &self,
        x: i32,
        y: i32,
        r: i32,
        scratch: &mut Vec<i32>,
        mut visit: impl FnMut(i32),
    ) {
        if !self.visit_ordered(x, y, r, &mut visit) {
            scratch.clear();
            self.collect_runs(x, y, r, scratch);
            scratch.iter().copied().for_each(visit);
        }
    }

    #[inline]
    fn visit_ordered(&self, x: i32, y: i32, r: i32, visit: impl FnMut(i32)) -> bool {
        self.visit_selection(x, y, r, None, visit)
    }

    #[inline]
    pub(crate) fn visit_selection(
        &self,
        x: i32,
        y: i32,
        r: i32,
        selection: Option<&FrameSelection>,
        mut visit: impl FnMut(i32),
    ) -> bool {
        if selection.is_some() && !self.selection_valid {
            return false;
        }
        if self.members.is_empty() {
            return true;
        }
        if self.bands.is_empty() {
            return false;
        }
        let coord = |v: i32, d: i64| Self::coordinate(i64::from(v) + d);
        let r = i64::from(r);
        let columns = (coord(x, -r), coord(x, r));
        let rows = (coord(y, -r), coord(y, r));
        if columns.0 > columns.1 || rows.0 > rows.1 {
            return true;
        }
        let normal = |(lo, hi): (i64, i64)| lo >= BAND_SIDE as i64 - 65536 && hi < 65536;
        if !normal(columns) || !normal(rows) {
            return false;
        }
        let clip = |(lo, hi): (i64, i64)| {
            (
                lo.clamp(0, BAND_SIDE as i64) as usize,
                (hi + 1).clamp(0, BAND_SIDE as i64) as usize,
            )
        };
        let (columns, rows) = (clip(columns), clip(rows));
        for (i, band) in self.bands.iter().enumerate() {
            let mut hits = band.hits(columns, rows);
            if let Some(set) = selection {
                hits &= set.0[i];
            }
            while hits != 0 {
                visit(self.members[i * ROWS + hits.trailing_zeros() as usize].id);
                hits &= hits - 1;
            }
        }
        true
    }

    fn collect_runs(&self, x: i32, y: i32, r: i32, out: &mut Vec<i32>) {
        let coord = |v: i32, d: i64| Self::coordinate(i64::from(v) + d);
        let r = i64::from(r);
        if !self.bands.is_empty() {
            self.wrapped(
                (coord(x, -r), coord(x, r)),
                (coord(y, -r), coord(y, r)),
                out,
            );
            return;
        }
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

    // Match the old u16 cell keys even for a rectangle several whole
    // periods away. Count aliases rather than walking all the empty cells.
    fn wrapped(&self, columns: (i64, i64), rows: (i64, i64), out: &mut Vec<i32>) {
        let copies = |(lo, hi): (i64, i64), c: u16| {
            let c = i64::from(c);
            ((hi - c).div_euclid(65536) - (lo - 1 - c).div_euclid(65536)) as usize
        };
        for m in &self.members {
            let n = copies(columns, m.cell.0) * copies(rows, m.cell.1);
            out.extend(std::iter::repeat_n(m.id, n));
        }
    }
}

#[cfg(test)]
mod tests;
