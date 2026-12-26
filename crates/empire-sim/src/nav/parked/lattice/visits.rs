//! Read three neighboring rows to find all unseen directions. The table
//! permutes row-major bits back into STEPS order, not compass order: ties
//! in the frontier are LIFO, so this is part of the route definition.
use super::STEPS;

const UNSEEN: [u8; 512] = {
    let mut lookup = [0; 512];
    let mut seen = 0;
    while seen < lookup.len() {
        let mut dir = 0;
        while dir < STEPS.len() {
            let (dx, dy) = STEPS[dir];
            if seen & (1 << (3 * (dy + 1) + dx + 1)) == 0 {
                lookup[seen] |= 1 << dir;
            }
            dir += 1;
        }
        seen += 1;
    }
    lookup
};

#[derive(Clone, Copy)]
pub(super) struct Layout {
    width: i32,
    height: i32,
    stride: usize,
    shift: u32,
}

impl Layout {
    pub fn new(width: i32, height: i32) -> Self {
        // One unused cell on each side keeps a three-bit read in its row.
        // Whole-word strides also make decoded coordinates division-free.
        let stride = (width as usize + 2).max(64).next_power_of_two();
        Self {
            width,
            height,
            stride,
            shift: stride.trailing_zeros(),
        }
    }

    pub fn cells(self) -> usize {
        (self.height as usize + 2) * self.stride
    }

    pub fn index(self, x: i32, y: i32) -> usize {
        ((y as usize + 1) << self.shift) + x as usize + 1
    }

    pub fn coords(self, id: usize) -> (i32, i32) {
        (
            (id & (self.stride - 1)) as i32 - 1,
            (id >> self.shift) as i32 - 1,
        )
    }
}

#[derive(Default)]
pub(super) struct Visits {
    bits: Vec<u64>,
    touched: Vec<usize>,
}

impl Visits {
    pub fn begin(&mut self, layout: Layout) {
        for i in self.touched.drain(..) {
            self.bits[i] = 0;
        }
        let words = layout.cells() / 64;
        if words > self.bits.len() {
            self.bits.resize(words, 0);
        }
    }

    #[inline]
    pub fn mark(&mut self, id: usize) {
        let index = id / 64;
        let word = &mut self.bits[index];
        if *word == 0 {
            self.touched.push(index);
        }
        *word |= 1 << (id % 64);
    }

    #[inline]
    pub fn pending(&self, layout: Layout, id: usize, x: i32, y: i32) -> u8 {
        let first = (id - 1) / 64;
        let shift = (id - 1) % 64;
        let row = layout.stride / 64;
        let triple = |word: usize| {
            let mut bits = self.bits[word] >> shift;
            if shift > 61 {
                bits |= self.bits[word + 1] << (64 - shift);
            }
            (bits & 7) as usize
        };
        let mut seen = triple(first - row) | (triple(first) << 3) | (triple(first + row) << 6);
        if x == 0 {
            seen |= 0b001_001_001;
        }
        if x + 1 == layout.width {
            seen |= 0b100_100_100;
        }
        if y == 0 {
            seen |= 0b000_000_111;
        }
        if y + 1 == layout.height {
            seen |= 0b111_000_000;
        }
        UNSEEN[seen]
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn ordered_directions_match_a_fresh_scalar_grid_across_words_and_layouts() {
        let mut visited = Visits::default();
        for width in [1, 2, 62, 63, 64, 65, 128, 129, 1050, 7, 64] {
            for height in [1, 2, 9] {
                let layout = Layout::new(width, height);
                visited.begin(layout);
                let mark = |x: i32, y: i32| (x * 31 + y * 7) % 13 < 5;
                for y in 0..height {
                    for x in 0..width {
                        if mark(x, y) {
                            visited.mark(layout.index(x, y));
                        }
                    }
                }
                for y in 0..height {
                    for x in 0..width {
                        let id = layout.index(x, y);
                        assert_eq!(layout.coords(id), (x, y));
                        let mut mask = visited.pending(layout, id, x, y);
                        for (dir, (dx, dy)) in STEPS.into_iter().enumerate() {
                            let (nx, ny) = (x + dx, y + dy);
                            if (0..width).contains(&nx)
                                && (0..height).contains(&ny)
                                && !mark(nx, ny)
                            {
                                assert_eq!(mask.trailing_zeros() as usize, dir);
                                mask &= mask - 1;
                            }
                        }
                        assert_eq!(mask, 0);
                    }
                }
            }
        }
    }
}
