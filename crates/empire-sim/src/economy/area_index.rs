use crate::math::FrameGrid;

/// Key the grid by roster slot to preserve the source's candidate order.
#[derive(Default)]
pub struct EntityAreaIndex {
    grid: FrameGrid<4_000>,
    members: Vec<u32>,
    slots: Vec<i32>,
    candidates: Vec<u32>,
}

impl EntityAreaIndex {
    pub fn sync(&mut self, members: impl IntoIterator<Item = (u32, i32, i32)>) {
        self.begin();
        for (id, x, y) in members {
            self.record(id, x, y);
        }
        self.finish();
    }

    pub(super) fn begin(&mut self) {
        self.grid.begin();
        self.members.clear();
    }

    pub(super) fn record(&mut self, id: u32, x: i32, y: i32) {
        self.grid.record(self.members.len() as i32, x, y);
        self.members.push(id);
    }

    pub(super) fn finish(&mut self) {
        self.grid.finish();
    }

    pub fn append(&mut self, id: u32, x: i32, y: i32) {
        self.grid.insert_or_update(self.members.len() as i32, x, y);
        self.members.push(id);
    }

    pub fn around(&mut self, x: i32, y: i32, radius: i32) -> &[u32] {
        self.grid.query_radius_into(x, y, radius, &mut self.slots);
        self.candidates.clear();
        self.candidates
            .extend(self.slots.iter().map(|&slot| self.members[slot as usize]));
        &self.candidates
    }
}
