use std::collections::BTreeMap;

use super::state::Motion;

/// Motion state shares the ordered mover / agent-frame row number. Keep
/// a reverse lookup for the many queries outside a pass (pursuit, queues
/// and yield chains). Only the ID map is saved.
#[derive(Default)]
pub(super) struct Motions {
    ids: Vec<u32>,
    pub rows: Vec<Motion>,
    spare: Vec<Motion>,
    by_id: Vec<usize>,
}

impl Motions {
    pub fn restore(saved: BTreeMap<u32, Motion>) -> Self {
        let (ids, rows) = saved.into_iter().unzip();
        let mut table = Self {
            ids,
            rows,
            ..Self::default()
        };
        table.index();
        table
    }

    fn index(&mut self) {
        // Stale positions never match the current ID; no need to clear all
        // the unused tree/deposit slots on every formation change.
        for (row, &id) in self.ids.iter().enumerate() {
            let i = id as usize;
            if i >= 65_536 {
                break;
            }
            if i >= self.by_id.len() {
                self.by_id.resize(i + 1, usize::MAX);
            }
            self.by_id[i] = row;
        }
    }

    #[inline]
    fn position(&self, id: &u32) -> Option<usize> {
        if *id >= 65_536 {
            return self.ids.binary_search(id).ok();
        }
        let &row = self.by_id.get(*id as usize)?;
        (self.ids.get(row) == Some(id)).then_some(row)
    }

    pub fn save(&self) -> BTreeMap<u32, Motion> {
        self.ids
            .iter()
            .copied()
            .zip(self.rows.iter().cloned())
            .collect()
    }

    pub fn get(&self, id: &u32) -> Option<&Motion> {
        self.rows.get(self.position(id)?)
    }

    pub fn get_mut(&mut self, id: &u32) -> Option<&mut Motion> {
        let row = self.position(id)?;
        self.rows.get_mut(row)
    }

    pub fn iter(&self) -> impl Iterator<Item = (u32, &Motion)> {
        self.ids.iter().copied().zip(&self.rows)
    }

    pub fn iter_mut(&mut self) -> impl Iterator<Item = (u32, &mut Motion)> {
        self.ids.iter().copied().zip(&mut self.rows)
    }

    pub fn align(&mut self, active: &[u32], tick: u32, forgotten: &mut Vec<u32>) {
        if active == self.ids {
            return;
        }
        debug_assert!(active.windows(2).all(|p| p[0] < p[1]));
        if active.starts_with(&self.ids) {
            self.rows.resize_with(active.len(), || Motion::new(tick));
        } else {
            let mut old = self.ids.iter().copied().zip(self.rows.drain(..)).peekable();
            self.spare.reserve(active.len());
            for &id in active {
                while let Some((gone, _)) = old.next_if(|(key, _)| *key < id) {
                    forgotten.push(gone);
                }
                let state = old
                    .next_if(|(key, _)| *key == id)
                    .map_or_else(|| Motion::new(tick), |(_, state)| state);
                self.spare.push(state);
            }
            forgotten.extend(old.map(|(id, _)| id));
            std::mem::swap(&mut self.rows, &mut self.spare);
        }
        self.ids.clear();
        self.ids.extend_from_slice(active);
        self.index();
    }

    /// A definition with locomotion but zero base speed belongs in the
    /// spatial frame, not in the set of remembered motions.
    pub fn discard(&mut self, rejected: &[u32]) {
        if rejected.is_empty() {
            return;
        }
        let mut remove = rejected.iter().copied().peekable();
        let mut ids = self.ids.iter();
        self.rows.retain(|_| {
            remove
                .next_if_eq(ids.next().expect("one id per row"))
                .is_none()
        });
        let mut remove = rejected.iter().copied().peekable();
        self.ids.retain(|id| remove.next_if_eq(id).is_none());
        self.index();
    }

    #[cfg(test)]
    pub fn insert(&mut self, id: u32, motion: Motion) {
        match self.ids.binary_search(&id) {
            Ok(row) => self.rows[row] = motion,
            Err(row) => {
                self.ids.insert(row, id);
                self.rows.insert(row, motion);
                self.index();
            }
        }
    }
}

impl std::ops::Index<&u32> for Motions {
    type Output = Motion;
    fn index(&self, id: &u32) -> &Motion {
        self.get(id).expect("only prepared movers are indexed")
    }
}

#[test]
fn motion_rows_match_map_membership_across_removals_and_reentries() {
    let mut motions = Motions::default();
    let mut old = BTreeMap::new();
    for (tick, active) in [
        vec![1, 3, 4, 6],
        vec![1, 3, 4, 6, 8],
        vec![0, 3, 4, 7, u32::MAX],
        vec![0, 3, 4, 7, u32::MAX],
        vec![3, 6, 400_000],
        vec![],
        vec![1, 8],
    ]
    .into_iter()
    .enumerate()
    {
        let mut forgotten = Vec::new();
        motions.align(&active, tick as u32, &mut forgotten);
        let mut reference = Vec::new();
        old.retain(|id, _| {
            let present = active.contains(id);
            if !present {
                reference.push(*id);
            }
            present
        });
        for &id in &active {
            old.entry(id).or_insert_with(|| Motion::new(tick as u32));
        }
        assert_eq!(forgotten, reference);
        let rejected: Vec<_> = active.iter().copied().filter(|id| id % 4 == 3).collect();
        motions.discard(&rejected);
        for id in rejected {
            old.remove(&id);
        }
        assert_eq!(
            serde_json::to_vec(&motions.save()).unwrap(),
            serde_json::to_vec(&old).unwrap()
        );
        motions = Motions::restore(motions.save());
    }
}
