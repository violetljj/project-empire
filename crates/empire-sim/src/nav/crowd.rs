mod contact;
mod orca;
mod parallel;

use std::collections::BTreeMap;

use empire_contracts::generated::Vec2i;

use super::SpatialHashGrid;

pub use contact::{ContactSolver, resting_push};
pub use orca::OrcaSolver;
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

#[derive(Default)]
#[cfg_attr(test, derive(serde::Deserialize))]
pub struct ContactNeighbors {
    pub radius: i32,
    pub ids: Vec<i32>,
}

/// Positions and velocities sampled before movement. Workers share these data
/// and accumulate movement intents before the sequential contact phase.
#[derive(Default)]
pub struct AgentFrame {
    agents: Vec<OrcaAgent>,
    indices: Vec<Option<usize>>,
    sparse: BTreeMap<i32, usize>,
    pub spatial: SpatialHashGrid,
    pub max_radius: i32,
    pub max_speed: i32,
}

impl AgentFrame {
    pub fn rebuild(&mut self, agents: impl IntoIterator<Item = OrcaAgent>) {
        self.agents.clear();
        self.indices.fill(None);
        self.sparse.clear();
        self.spatial.begin_frame();
        self.max_radius = 0;
        self.max_speed = 0;
        for a in agents {
            let entry = self.agents.len();
            if (0..65_536).contains(&a.id) {
                let index = a.id as usize;
                if index >= self.indices.len() {
                    self.indices.resize((index + 1).next_power_of_two(), None);
                }
                self.indices[index] = Some(entry);
            } else {
                self.sparse.insert(a.id, entry);
            }
            self.spatial.insert_or_update(a.id, a.x, a.y);
            self.max_radius = self.max_radius.max(a.radius);
            self.max_speed = self.max_speed.max(a.speed);
            self.agents.push(a);
        }
        self.spatial.end_frame();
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
            return;
        }
        // Indices and membership are unchanged. Update only centers that moved.
        self.max_radius = 0;
        self.max_speed = 0;
        for (old, new) in self.agents.iter_mut().zip(agents) {
            if old.x != new.x || old.y != new.y {
                self.spatial.insert_or_update(new.id, new.x, new.y);
            }
            *old = new;
            self.max_radius = self.max_radius.max(new.radius);
            self.max_speed = self.max_speed.max(new.speed);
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
            return self.indices.get(id as usize).copied().flatten();
        }
        self.sparse.get(&id).copied()
    }
}

pub(super) const ZERO: Vec2i = Vec2i { x: 0, y: 0 };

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
