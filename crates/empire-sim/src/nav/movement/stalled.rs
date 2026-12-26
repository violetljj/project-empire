//! Sparse ascending list for the turn order, plus constant-time tests
//! while a resident negotiates a path through a long queue.
const LIMIT: usize = 65_536;

#[derive(Default)]
pub(super) struct Stalled {
    ids: Vec<i32>,
    bits: Vec<u64>,
}

impl Stalled {
    pub fn clear(&mut self) {
        self.ids.clear();
        self.bits.fill(0);
    }

    pub fn insert(&mut self, id: i32) {
        if self.ids.last().is_none_or(|&last| last < id) {
            self.ids.push(id);
        } else if let Err(position) = self.ids.binary_search(&id) {
            self.ids.insert(position, id);
        }
        let i = id as usize;
        if i < LIMIT {
            if i / 64 >= self.bits.len() {
                self.bits.resize(i / 64 + 1, 0);
            }
            self.bits[i / 64] |= 1 << (i % 64);
        }
    }

    pub fn contains(&self, id: &i32) -> bool {
        let i = *id as usize;
        if i >= LIMIT {
            return self.ids.binary_search(id).is_ok();
        }
        self.bits
            .get(i / 64)
            .is_some_and(|word| word & (1 << (i % 64)) != 0)
    }

    pub fn iter(&self) -> std::slice::Iter<'_, i32> {
        self.ids.iter()
    }
    pub fn len(&self) -> usize {
        self.ids.len()
    }
    pub fn is_empty(&self) -> bool {
        self.ids.is_empty()
    }
}

impl<'a> IntoIterator for &'a Stalled {
    type Item = &'a i32;
    type IntoIter = std::slice::Iter<'a, i32>;
    fn into_iter(self) -> Self::IntoIter {
        self.iter()
    }
}

#[cfg(test)]
impl Extend<i32> for Stalled {
    fn extend<I: IntoIterator<Item = i32>>(&mut self, it: I) {
        for id in it {
            self.insert(id);
        }
    }
}

#[test]
fn clearing_one_frame_does_not_keep_a_bit_or_a_sparse_id() {
    let mut wait = Stalled::default();
    wait.extend([65_535, 3, 65_536, 3, -1, 1, 64]);
    let ids = [-1, 1, 3, 64, 65_535, 65_536];
    assert!(wait.iter().copied().eq(ids));
    assert!(ids.iter().all(|id| wait.contains(id)));
    wait.clear();
    assert!(!ids.iter().any(|id| wait.contains(id)));
}
