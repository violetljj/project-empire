use std::{collections::BTreeMap, ops::Index};

use empire_contracts::generated::Vec2i;

/// Lookups only: contact order always comes from the sampled agents, never
/// from this table. A zero velocity is an explicit assignment, not absence.
pub trait VelocityMap {
    fn velocity(&self, id: i32) -> Option<&Vec2i>;
    fn set_velocity(&mut self, id: i32, value: Vec2i);
}

// Keep the standalone crowd solver and parity tools usable with ordered maps.
impl VelocityMap for BTreeMap<i32, Vec2i> {
    fn velocity(&self, id: i32) -> Option<&Vec2i> {
        self.get(&id)
    }

    fn set_velocity(&mut self, id: i32, value: Vec2i) {
        self.insert(id, value);
    }
}

/// Same bounded direct index as AgentFrame. Only clear the IDs actually
/// assigned in the previous frame, not all allocated or historical IDs.
#[derive(Debug, Default)]
pub(super) struct FrameVelocities {
    slots: Vec<Option<Vec2i>>,
    touched: Vec<usize>,
    sparse: BTreeMap<i32, Vec2i>,
}

impl FrameVelocities {
    pub fn clear(&mut self) {
        for index in self.touched.drain(..) {
            self.slots[index] = None;
        }
        self.sparse.clear();
    }

    pub fn is_empty(&self) -> bool {
        self.touched.is_empty() && self.sparse.is_empty()
    }

    pub fn contains_key(&self, id: &i32) -> bool {
        self.get(id).is_some()
    }

    pub fn get(&self, id: &i32) -> Option<&Vec2i> {
        if (0..65_536).contains(id) {
            self.slots.get(*id as usize)?.as_ref()
        } else {
            self.sparse.get(id)
        }
    }

    pub fn insert(&mut self, id: i32, value: Vec2i) {
        if !(0..65_536).contains(&id) {
            self.sparse.insert(id, value);
            return;
        }
        let index = id as usize;
        if index >= self.slots.len() {
            self.slots.resize((index + 1).next_power_of_two(), None);
        }
        if self.slots[index].replace(value).is_none() {
            self.touched.push(index);
        }
    }

    #[cfg(test)]
    pub fn len(&self) -> usize {
        self.touched.len() + self.sparse.len()
    }

    #[cfg(test)]
    pub fn remove(&mut self, id: &i32) -> Option<Vec2i> {
        if !(0..65_536).contains(id) {
            return self.sparse.remove(id);
        }
        let index = *id as usize;
        let value = self.slots.get_mut(index)?.take()?;
        self.touched.retain(|&other| other != index);
        Some(value)
    }
}

impl VelocityMap for FrameVelocities {
    fn velocity(&self, id: i32) -> Option<&Vec2i> {
        self.get(&id)
    }

    fn set_velocity(&mut self, id: i32, value: Vec2i) {
        self.insert(id, value);
    }
}

impl Index<&i32> for FrameVelocities {
    type Output = Vec2i;

    fn index(&self, id: &i32) -> &Self::Output {
        self.get(id).expect("assigned velocity")
    }
}

#[test]
fn velocity_assignments_preserve_zeroes_and_do_not_leak_between_frames() {
    let mut table = FrameVelocities::default();
    let ids = [i32::MIN, -1, 0, 13, 65_535, 65_536, i32::MAX];
    for id in ids {
        assert_eq!(table.velocity(id), None);
        table.set_velocity(id, Vec2i { x: 4, y: -3 });
        table.set_velocity(id, Vec2i { x: 0, y: 0 });
        assert!(table.contains_key(&id));
        assert_eq!(table[&id], Vec2i { x: 0, y: 0 });
    }
    assert_eq!(table.len(), ids.len());
    table.clear();
    assert!(table.is_empty());
    assert!(ids.iter().all(|id| !table.contains_key(id)));
}
