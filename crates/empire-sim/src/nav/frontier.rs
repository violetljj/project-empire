//! Nonnegative, integer priority with LIFO ties. Used by both half-tile
//! A* and the parked lattice. A newly admitted key can be smaller than
//! the last one popped, so don't assume a FIFO or monotone wavefront.
#[derive(Default)]
pub(super) struct Frontier {
    buckets: Vec<Vec<usize>>,
    first: usize,
    len: usize,
}

impl Frontier {
    pub(super) fn clear(&mut self) {
        while self.len != 0 {
            let bucket = &mut self.buckets[self.first];
            self.len -= bucket.len();
            bucket.clear();
            self.first += 1;
        }
    }

    pub(super) fn is_empty(&self) -> bool {
        self.len == 0
    }

    pub(super) fn push(&mut self, rank: usize, id: usize) {
        if rank >= self.buckets.len() {
            self.buckets.resize_with(rank + 1, Vec::new);
        }
        self.first = if self.len == 0 {
            rank
        } else {
            self.first.min(rank)
        };
        self.buckets[rank].push(id);
        self.len += 1;
    }

    pub(super) fn pop(&mut self) -> Option<usize> {
        if self.len == 0 {
            return None;
        }
        while self.buckets[self.first].is_empty() {
            self.first += 1;
        }
        self.len -= 1;
        self.buckets[self.first].pop()
    }
}

#[test]
fn frontier_preserves_minimum_then_lifo_including_interrupted_searches() {
    use std::collections::BTreeMap;

    let mut queue = Frontier::default();
    for budget in [0, 1, 256, 512, 8192, 16_384] {
        let mut oracle = BTreeMap::from([(0, vec![budget])]);
        queue.clear();
        queue.push(0, budget);
        for i in 0..budget {
            let mut first = oracle.first_entry().expect("nonempty reference");
            assert_eq!(queue.pop(), first.get_mut().pop());
            if first.get().is_empty() {
                first.remove();
            }
            // Equal scores, gaps, returning to an emptied lower bucket.
            for id in [2 * i, 2 * i + 1] {
                let rank = (i * 37) % 113;
                queue.push(rank, id);
                oracle.entry(rank).or_default().push(id);
            }
        }
        assert!(!queue.is_empty());
    }
    queue.clear();
    queue.push(4128, 7);
    queue.push(12, 9);
    assert_eq!(queue.pop(), Some(9));
    assert_eq!(queue.pop(), Some(7));
    assert_eq!(queue.pop(), None);
    assert!(queue.is_empty());
}
