use std::collections::{BTreeMap, BTreeSet, btree_map::Entry};

/// Sorted broad-phase results from every intersected cell. Cell coordinates
/// wrap to 16 bits, including the negative side of the map in the TS grid.
pub struct SpatialHashGrid {
    cell_size: i32,
    buckets: BTreeMap<(u16, u16), BTreeSet<i32>>,
    cells: BTreeMap<i32, ((u16, u16), u64)>,
    generation: u64,
}
impl Default for SpatialHashGrid {
    fn default() -> Self {
        Self::new(4000)
    }
}
impl SpatialHashGrid {
    pub fn new(cell_size: i32) -> Self {
        assert!(cell_size > 0, "cell size must be positive");
        Self {
            cell_size,
            buckets: BTreeMap::new(),
            cells: BTreeMap::new(),
            generation: 0,
        }
    }
    pub fn clear(&mut self) {
        self.cells.clear();
        self.buckets.clear();
    }

    /// Refresh every member in the caller's order and reuse unchanged buckets.
    pub(crate) fn begin_frame(&mut self) {
        self.generation += 1;
    }

    pub(crate) fn end_frame(&mut self) {
        self.cells.retain(|&id, &mut (key, seen)| {
            if seen == self.generation {
                return true;
            }
            Self::remove_from_bucket(&mut self.buckets, id, key);
            false
        });
    }

    pub fn insert_or_update(&mut self, id: i32, x: i32, y: i32) {
        let key = (
            x.div_euclid(self.cell_size) as u16,
            y.div_euclid(self.cell_size) as u16,
        );
        match self.cells.entry(id) {
            Entry::Occupied(mut entry) => {
                let previous = entry.get_mut();
                if previous.0 == key {
                    previous.1 = self.generation;
                    return;
                }
                Self::remove_from_bucket(&mut self.buckets, id, previous.0);
                *previous = (key, self.generation);
            }
            Entry::Vacant(entry) => {
                entry.insert((key, self.generation));
            }
        }
        self.buckets.entry(key).or_default().insert(id);
    }
    pub fn remove(&mut self, id: i32) {
        if let Some((key, _)) = self.cells.remove(&id) {
            Self::remove_from_bucket(&mut self.buckets, id, key);
        }
    }

    fn remove_from_bucket(
        buckets: &mut BTreeMap<(u16, u16), BTreeSet<i32>>,
        id: i32,
        key: (u16, u16),
    ) {
        if let Some(bucket) = buckets.get_mut(&key) {
            bucket.remove(&id);
            if bucket.is_empty() {
                buckets.remove(&key);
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
        let coord = |v: i32, d: i64| (i64::from(v) + d).div_euclid(i64::from(self.cell_size));
        let r = i64::from(r);
        for cy in coord(y, -r)..=coord(y, r) {
            for cx in coord(x, -r)..=coord(x, r) {
                if let Some(ids) = self.buckets.get(&(cx as u16, cy as u16)) {
                    out.extend(ids);
                }
            }
        }
        out.sort_unstable();
    }
}
