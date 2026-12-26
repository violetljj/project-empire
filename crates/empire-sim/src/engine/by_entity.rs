//! Tick-local access pattern for people, workplaces, herds, etc.: most
//! frames visit every row in ID order, then look up one related row per
//! actor. Keep values contiguous; only insertions/removals move other rows.
//! A sparse or untrusted save must not force an allocation up to its last ID.
use std::collections::BTreeMap;
use std::iter::Zip;
use std::slice::{Iter, IterMut};

const DIRECT: usize = 65_536;
const NONE: usize = usize::MAX;

pub(crate) type ByEntity<T> = IdRows<u32, T>;

/// A sparse ID table with the same ascending iteration and save order as a
/// BTreeMap. Values stay packed even when most entities have no such row.
/// Inserting or deleting an ID moves the suffix; designed for long-lived
/// rows, not for a queue that is replaced on every tick.
#[derive(Clone, Debug)]
pub struct IdRows<K, T> {
    ids: Vec<K>,
    rows: Vec<T>,
    positions: Vec<usize>,
}

impl<K, T> Default for IdRows<K, T> {
    fn default() -> Self {
        Self {
            ids: Vec::new(),
            rows: Vec::new(),
            positions: Vec::new(),
        }
    }
}

impl<K: Copy + Ord + TryInto<usize>, T> IdRows<K, T> {
    pub fn from_map(map: BTreeMap<K, T>) -> Self {
        let (ids, rows) = map.into_iter().unzip();
        let mut table = Self {
            ids,
            rows,
            positions: Vec::new(),
        };
        table.index_from(0);
        table
    }

    pub fn save(&self) -> BTreeMap<K, T>
    where
        T: Clone,
    {
        self.ids
            .iter()
            .copied()
            .zip(self.rows.iter().cloned())
            .collect()
    }

    fn index_from(&mut self, first: usize) {
        for (row, &id) in self.ids.iter().enumerate().skip(first) {
            let Ok(i) = id.try_into() else { continue };
            if i >= DIRECT {
                continue;
            }
            if i >= self.positions.len() {
                self.positions.resize(i + 1, NONE);
            }
            self.positions[i] = row;
        }
    }

    #[inline]
    fn position(&self, id: K) -> Option<usize> {
        let i = id.try_into().unwrap_or(DIRECT);
        if i < DIRECT {
            let &row = self.positions.get(i)?;
            (row != NONE).then_some(row)
        } else {
            self.ids.binary_search(&id).ok()
        }
    }

    pub fn len(&self) -> usize {
        self.ids.len()
    }
    pub fn is_empty(&self) -> bool {
        self.ids.is_empty()
    }
    pub fn contains_key(&self, id: &K) -> bool {
        self.position(*id).is_some()
    }
    pub fn get(&self, id: &K) -> Option<&T> {
        self.rows.get(self.position(*id)?)
    }
    pub fn get_mut(&mut self, id: &K) -> Option<&mut T> {
        let row = self.position(*id)?;
        self.rows.get_mut(row)
    }

    fn insert_new(&mut self, id: K, value: T) -> &mut T {
        let row = self.ids.partition_point(|&key| key < id);
        self.rows.insert(row, value);
        self.ids.insert(row, id);
        self.index_from(row);
        &mut self.rows[row]
    }

    pub fn insert(&mut self, id: K, value: T) -> Option<T> {
        if let Some(previous) = self.get_mut(&id) {
            return Some(std::mem::replace(previous, value));
        }
        self.insert_new(id, value);
        None
    }

    pub fn get_or_insert_with(&mut self, id: K, new: impl FnOnce() -> T) -> &mut T {
        if let Some(row) = self.position(id) {
            return &mut self.rows[row];
        }
        self.insert_new(id, new())
    }

    pub fn remove(&mut self, id: &K) -> Option<T> {
        let row = self.position(*id)?;
        self.ids.remove(row);
        let value = self.rows.remove(row);
        if let Some(slot) = self.positions.get_mut((*id).try_into().unwrap_or(DIRECT)) {
            *slot = NONE;
        }
        self.index_from(row);
        Some(value)
    }

    pub fn retain(&mut self, mut keep: impl FnMut(&K, &mut T) -> bool) {
        let mut read = 0;
        let mut write = 0;
        self.rows.retain_mut(|value| {
            let id = self.ids[read];
            let alive = keep(&id, value);
            if !alive || read != write {
                if let Some(slot) = self.positions.get_mut(id.try_into().unwrap_or(DIRECT)) {
                    *slot = if alive { write } else { NONE };
                }
                if alive {
                    self.ids[write] = id;
                }
            }
            write += usize::from(alive);
            read += 1;
            alive
        });
        self.ids.truncate(write);
    }

    pub fn iter(&self) -> Zip<Iter<'_, K>, Iter<'_, T>> {
        self.ids.iter().zip(&self.rows)
    }
    pub fn iter_mut(&mut self) -> Zip<Iter<'_, K>, IterMut<'_, T>> {
        self.ids.iter().zip(&mut self.rows)
    }
    pub fn keys(&self) -> Iter<'_, K> {
        self.ids.iter()
    }
    pub fn values(&self) -> Iter<'_, T> {
        self.rows.iter()
    }
    pub fn values_mut(&mut self) -> IterMut<'_, T> {
        self.rows.iter_mut()
    }
}

impl<'a, K: Copy + Ord + TryInto<usize>, T> IntoIterator for &'a IdRows<K, T> {
    type Item = (&'a K, &'a T);
    type IntoIter = Zip<Iter<'a, K>, Iter<'a, T>>;
    fn into_iter(self) -> Self::IntoIter {
        self.iter()
    }
}

impl<'a, K: Copy + Ord + TryInto<usize>, T> IntoIterator for &'a mut IdRows<K, T> {
    type Item = (&'a K, &'a mut T);
    type IntoIter = Zip<Iter<'a, K>, IterMut<'a, T>>;
    fn into_iter(self) -> Self::IntoIter {
        self.iter_mut()
    }
}

impl<K: Copy + Ord + TryInto<usize>, T> std::ops::Index<&K> for IdRows<K, T> {
    type Output = T;
    fn index(&self, id: &K) -> &T {
        self.get(id).expect("missing ID row")
    }
}

impl<K: Copy + Ord + TryInto<usize> + serde::Serialize, T: serde::Serialize> serde::Serialize
    for IdRows<K, T>
{
    fn serialize<S: serde::Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        serializer.collect_map(self)
    }
}

impl<'de, K: Copy + Ord + TryInto<usize> + serde::Deserialize<'de>, T: serde::Deserialize<'de>>
    serde::Deserialize<'de> for IdRows<K, T>
{
    fn deserialize<D: serde::Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        BTreeMap::deserialize(deserializer).map(Self::from_map)
    }
}
#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn signed_keys_and_march_saves_preserve_sorted_map_encoding() {
        let map = BTreeMap::from([
            (13, "d"),
            (0, "c"),
            (-1, "b"),
            (i32::MIN, "a"),
            (i32::MAX, "e"),
        ]);
        let bytes = serde_json::to_vec(&map).unwrap();
        let mut rows: IdRows<i32, String> = serde_json::from_slice(&bytes).unwrap();
        assert_eq!(serde_json::to_vec(&rows).unwrap(), bytes);
        assert_eq!(rows.remove(&-1).as_deref(), Some("b"));
        rows.retain(|id, _| *id >= 0);
        assert_eq!(rows.insert(13, "f".to_owned()).as_deref(), Some("d"));
        assert_eq!(rows[&0], "c");
        assert_eq!(rows[&13], "f");
        assert_eq!(rows[&i32::MAX], "e");
        assert!(!rows.contains_key(&i32::MIN));
    }

    #[test]
    fn ordered_mutations_and_save_roundtrip_match_tree_including_sparse_ids() {
        let mut rows = ByEntity::default();
        let mut tree = BTreeMap::new();
        let keys = [
            9,
            0,
            1,
            5,
            2,
            6,
            3,
            9,
            u32::MAX,
            DIRECT as u32 - 1,
            DIRECT as u32,
        ];
        for pass in 0..5 {
            for (i, &id) in keys.iter().enumerate() {
                rows.insert(id, i + pass);
                tree.insert(id, i + pass);
            }
            let edit = |id: &u32, value: &mut usize| {
                *value += 13;
                (*id as usize + pass) % 3 == 1
            };
            rows.retain(edit);
            tree.retain(edit);
            rows.remove(&6);
            tree.remove(&6);
            *rows.get_or_insert_with(2, || 8) += 1;
            *tree.entry(2).or_insert(8) += 1;
            assert_eq!(rows.save(), tree);
            for &id in &keys {
                assert_eq!(rows.get(&id), tree.get(&id));
            }
            rows = ByEntity::from_map(rows.save());
            assert!(rows.positions.len() <= DIRECT);
            for &id in &keys {
                assert_eq!(rows.get(&id), tree.get(&id));
            }
        }
    }
}
