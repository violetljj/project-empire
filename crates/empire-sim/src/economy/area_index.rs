use crate::math::SpatialHashGrid;

/// Key the grid by roster slot to preserve the source's candidate order.
#[derive(Default)]
pub struct EntityAreaIndex {
    grid: SpatialHashGrid,
    members: Vec<u32>,
    slots: Vec<i32>,
    candidates: Vec<u32>,
}

impl EntityAreaIndex {
    pub fn sync(&mut self, members: impl IntoIterator<Item = (u32, i32, i32)>) {
        let old_len = self.members.len();
        self.members.clear();
        for (slot, (id, x, y)) in members.into_iter().enumerate() {
            self.grid.insert_or_update(slot as i32, x, y);
            self.members.push(id);
        }
        for slot in self.members.len()..old_len {
            self.grid.remove(slot as i32);
        }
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
