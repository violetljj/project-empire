use crate::nav::SpatialHashGrid;

#[derive(Default)]
pub(super) struct MovementSpace {
    pub grid: SpatialHashGrid,
    previous: Vec<(i32, i32, i32)>,
    current: Vec<(i32, i32, i32)>,
}

impl MovementSpace {
    pub fn begin(&mut self) {
        self.current.clear();
    }

    pub fn record(&mut self, id: i32, x: i32, y: i32) {
        self.current.push((id, x, y));
    }

    pub fn finish(&mut self) {
        if self.previous.len() == self.current.len()
            && self
                .previous
                .iter()
                .zip(&self.current)
                .all(|(a, b)| a.0 == b.0)
        {
            for (previous, &(id, x, y)) in self.previous.iter().zip(&self.current) {
                if (previous.1, previous.2) != (x, y) {
                    self.grid.insert_or_update(id, x, y);
                }
            }
        } else {
            self.grid.begin_frame();
            for &(id, x, y) in &self.current {
                self.grid.insert_or_update(id, x, y);
            }
            self.grid.end_frame();
        }
        std::mem::swap(&mut self.previous, &mut self.current);
    }
}
