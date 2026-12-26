//! Rectangle queries over up to 64 consecutive rows of an ordered frame.
//! Rows need not have adjacent IDs. Visiting the low bits first preserves
//! the global tie order without collecting and sorting per-cell runs.

pub(crate) const ROWS: usize = u64::BITS as usize;

pub(crate) struct Band<const EDGES: usize> {
    x: [u64; EDGES],
    y: [u64; EDGES],
}

impl<const EDGES: usize> Default for Band<EDGES> {
    fn default() -> Self {
        Self {
            x: [0; EDGES],
            y: [0; EDGES],
        }
    }
}

impl<const EDGES: usize> Band<EDGES> {
    pub(crate) fn rebuild(&mut self, cells: impl Iterator<Item = (usize, usize)>) {
        self.x.fill(0);
        self.y.fill(0);
        for (i, (x, y)) in cells.enumerate() {
            self.x[x + 1] |= 1 << i;
            self.y[y + 1] |= 1 << i;
        }
        for i in 1..EDGES {
            self.x[i] |= self.x[i - 1];
            self.y[i] |= self.y[i - 1];
        }
    }

    /// A crossing only changes the prefixes between the old and new cell.
    pub(crate) fn relocate(&mut self, at: usize, from: (usize, usize), to: (usize, usize)) {
        let flip = |axis: &mut [u64; EDGES], a: usize, b: usize| {
            if a != b {
                for entry in &mut axis[a.min(b) + 1..=a.max(b)] {
                    *entry ^= 1_u64 << at;
                }
            }
        };
        flip(&mut self.x, from.0, to.0);
        flip(&mut self.y, from.1, to.1);
    }

    #[inline]
    pub(crate) fn hits(&self, (x0, x1): (usize, usize), (y0, y1): (usize, usize)) -> u64 {
        (self.x[x1] ^ self.x[x0]) & (self.y[y1] ^ self.y[y0])
    }

    #[inline]
    pub(crate) fn visit(
        &self,
        columns: (usize, usize),
        rows: (usize, usize),
        mut f: impl FnMut(usize),
    ) {
        let mut hits = self.hits(columns, rows);
        while hits != 0 {
            f(hits.trailing_zeros() as usize);
            hits &= hits - 1;
        }
    }
}
