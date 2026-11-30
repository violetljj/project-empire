use std::collections::{BTreeMap, BTreeSet};

#[derive(Default)]
pub struct GatherAssignments {
    groups: BTreeMap<u32, BTreeSet<u32>>,
    targets: BTreeMap<u32, u32>,
}

impl GatherAssignments {
    pub(super) fn retain_workers(&mut self, ordered_workers: &[u32]) {
        let departed: Vec<_> = self
            .targets
            .keys()
            .filter(|id| ordered_workers.binary_search(id).is_err())
            .copied()
            .collect();
        for id in departed {
            self.track(id, None);
        }
    }

    pub fn track(&mut self, worker: u32, target: Option<u32>) {
        if self.targets.get(&worker).copied() == target {
            return;
        }
        if let Some(previous) = self.targets.remove(&worker) {
            let workers = self.groups.get_mut(&previous).expect("tracked target");
            workers.remove(&worker);
            if workers.is_empty() {
                self.groups.remove(&previous);
            }
        }
        if let Some(target) = target {
            self.targets.insert(worker, target);
            self.groups.entry(target).or_default().insert(worker);
        }
    }

    pub fn workers_at(&self, target: u32) -> impl Iterator<Item = u32> + '_ {
        self.groups.get(&target).into_iter().flatten().copied()
    }

    pub fn count_at(
        &self,
        target: u32,
        exclude: Option<u32>,
        mut is_active: impl FnMut(u32) -> bool,
    ) -> usize {
        self.workers_at(target)
            .filter(|&worker| exclude != Some(worker) && is_active(worker))
            .count()
    }
}
