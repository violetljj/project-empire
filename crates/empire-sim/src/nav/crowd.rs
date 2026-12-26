mod bands;
mod contact;
mod geometry;
mod neighbors;
mod orca;
mod parallel;

use std::collections::BTreeMap;

use empire_contracts::generated::Vec2i;

use super::MotionGrid;

pub(super) use bands::AgentSubset;
pub use contact::{ContactSolver, resting_push};
pub use neighbors::ContactNeighbors;
pub(super) use neighbors::Sample;
pub use orca::OrcaSolver;
pub(super) use parallel::MotionAnswer;
pub use parallel::{ParallelOrca, VelocityAnswer, VelocityRequest};

#[derive(Clone, Copy, Debug)]
#[cfg_attr(test, derive(serde::Deserialize))]
pub struct OrcaAgent {
    pub id: i32,
    pub x: i32,
    pub y: i32,
    pub vx: i32,
    pub vy: i32,
    pub radius: i32,
    pub speed: i32,
    pub moving: bool,
    pub layer: Option<i32>,
}

impl OrcaAgent {
    pub fn position(self) -> Vec2i {
        Vec2i {
            x: self.x,
            y: self.y,
        }
    }
}

/// Positions and velocities sampled before movement. Workers share these data
/// and accumulate movement intents before the sequential contact phase.
#[derive(Default)]
pub struct AgentFrame {
    agents: Vec<OrcaAgent>,
    bands: bands::Bands,
    indices: Vec<usize>,
    sparse: BTreeMap<i32, usize>,
    pub spatial: MotionGrid,
    pub max_radius: i32,
    pub max_speed: i32,
}

impl AgentFrame {
    pub fn rebuild(&mut self, agents: impl IntoIterator<Item = OrcaAgent>) {
        // General callers may provide arbitrary ID order or duplicate IDs.
        self.bands.ready = false;
        for old in &self.agents {
            if let Some(slot) = self.indices.get_mut(old.id as usize) {
                *slot = usize::MAX;
            }
        }
        self.agents.clear();
        self.sparse.clear();
        self.spatial.begin();
        self.max_radius = 0;
        self.max_speed = 0;
        for a in agents {
            let entry = self.agents.len();
            if (0..65_536).contains(&a.id) {
                let index = a.id as usize;
                if index >= self.indices.len() {
                    self.indices
                        .resize((index + 1).next_power_of_two(), usize::MAX);
                }
                self.indices[index] = entry;
            } else {
                self.sparse.insert(a.id, entry);
            }
            self.spatial.record(a.id, a.x, a.y);
            self.max_radius = self.max_radius.max(a.radius);
            self.max_speed = self.max_speed.max(a.speed);
            self.agents.push(a);
        }
        self.spatial.finish();
    }

    pub(super) fn rebuild_ordered(
        &mut self,
        agents: impl ExactSizeIterator<Item = OrcaAgent> + Clone,
    ) {
        if self.agents.len() != agents.len()
            || !self
                .agents
                .iter()
                .zip(agents.clone())
                .all(|(old, new)| old.id == new.id)
        {
            self.rebuild(agents);
            self.bands.rebuild(&self.agents);
            return;
        }
        // Indices are unchanged. Rebuild the cell runs only if a center crossed a cell.
        self.spatial.begin();
        for a in agents.clone() {
            self.spatial.record(a.id, a.x, a.y);
        }
        self.spatial.finish();
        self.refresh_ordered(agents);
    }

    /// The caller has both checked the IDs against this frame and built
    /// the public spatial grid from these positions during route sampling.
    pub(super) fn refresh_ordered(&mut self, agents: impl ExactSizeIterator<Item = OrcaAgent>) {
        debug_assert_eq!(self.agents.len(), agents.len());
        self.max_radius = 0;
        self.max_speed = 0;
        for (i, (old, new)) in self.agents.iter_mut().zip(agents).enumerate() {
            debug_assert_eq!(old.id, new.id);
            self.bands.moved(i, old, &new);
            *old = new;
            self.max_radius = self.max_radius.max(new.radius);
            self.max_speed = self.max_speed.max(new.speed);
        }
        if !self.bands.ready {
            self.bands.rebuild(&self.agents);
        }
    }

    /// Stable ID candidates for an exact distance test, not for callers
    /// relying on every actor in an intersected four-tile cell.
    pub(super) fn nearby<const EXTRA: i32>(&self, x: i32, y: i32, radius: i32, out: &mut Vec<i32>) {
        out.clear();
        if !self
            .bands
            .visit::<EXTRA>(&self.agents, x, y, radius, |_, a| out.push(a.id))
        {
            self.spatial.query_radius_into(x, y, radius, out);
        }
    }

    /// Single-pass predicates use the row directly. Do not materialize IDs
    /// and then look up those same rows again on the common ordered frame.
    pub(super) fn visit_nearby<const EXTRA: i32>(
        &self,
        x: i32,
        y: i32,
        radius: i32,
        scratch: &mut Vec<i32>,
        mut visit: impl FnMut(usize, &OrcaAgent),
    ) {
        if !self
            .bands
            .visit::<EXTRA>(&self.agents, x, y, radius, &mut visit)
        {
            self.spatial.query_radius_into(x, y, radius, scratch);
            for &id in scratch.iter() {
                if let Some(i) = self.index(id) {
                    visit(i, &self.agents[i]);
                }
            }
        }
    }

    pub fn get(&self, id: i32) -> Option<&OrcaAgent> {
        self.index(id).map(|i| &self.agents[i])
    }

    pub fn agents(&self) -> &[OrcaAgent] {
        &self.agents
    }

    pub(super) fn index(&self, id: i32) -> Option<usize> {
        if (0..65_536).contains(&id) {
            let &row = self.indices.get(id as usize)?;
            return (row != usize::MAX).then_some(row);
        }
        self.sparse.get(&id).copied()
    }
}

pub(super) const ZERO: Vec2i = Vec2i { x: 0, y: 0 };

#[test]
fn rebuilt_docking_indices_match_a_fresh_last_writer_map() {
    let mut frame = AgentFrame::default();
    let ids = [-3, 0, 9, 65_535, 65_536, i32::MAX];
    for roster in [
        &ids[..],
        &[9, 9, 65_536, 65_536][..],
        &[][..],
        &[65_535, -3][..],
    ] {
        frame.rebuild(roster.iter().enumerate().map(|(i, &id)| OrcaAgent {
            id,
            x: i as i32 * 1000,
            y: 0,
            vx: 0,
            vy: 0,
            radius: 300,
            speed: 60,
            moving: true,
            layer: None,
        }));
        let old: BTreeMap<_, _> = roster.iter().copied().zip(0..).collect();
        for id in ids {
            assert_eq!(frame.index(id), old.get(&id).copied());
        }
    }
}

pub(super) fn squared(x: i64, y: i64) -> i64 {
    x * x + y * y
}

pub(super) fn ceil_ratio(n: i64, d: i64) -> i64 {
    -floor_ratio(-n, d)
}

fn floor_ratio(n: i64, d: i64) -> i64 {
    if d < 0 {
        (-n).div_euclid(-d)
    } else {
        n.div_euclid(d)
    }
}
