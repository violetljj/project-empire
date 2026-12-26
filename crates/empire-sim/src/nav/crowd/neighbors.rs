//! Reuse the ORCA sample until swept contacts have been resolved. Public
//! standalone calls expose ordered IDs; the private movement pipeline never
//! leaves its frame so it can retain the actual rows without a second lookup.
use super::{AgentFrame, AgentSubset, OrcaAgent};

#[derive(Default)]
#[cfg_attr(test, derive(serde::Deserialize))]
pub struct ContactNeighbors {
    pub radius: i32,
    pub ids: Vec<i32>,
}

pub(in crate::nav) trait Sample: Default + Send {
    fn reset(&mut self, frame: &AgentFrame, radius: i32) -> bool;
    fn add(&mut self, row: usize, id: i32);
    fn visit(
        &self,
        frame: &AgentFrame,
        radius: i32,
        visitor: impl FnMut(usize, &OrcaAgent),
    ) -> bool;
}

impl Sample for ContactNeighbors {
    fn reset(&mut self, _: &AgentFrame, radius: i32) -> bool {
        self.radius = radius;
        self.ids.clear();
        true
    }

    fn add(&mut self, _: usize, id: i32) {
        self.ids.push(id);
    }

    fn visit(
        &self,
        frame: &AgentFrame,
        radius: i32,
        mut visitor: impl FnMut(usize, &OrcaAgent),
    ) -> bool {
        if self.radius < radius {
            return false;
        }
        for &id in &self.ids {
            if let Some(row) = frame.index(id) {
                visitor(row, &frame.agents[row]);
            }
        }
        true
    }
}

#[derive(Default)]
pub(in crate::nav) struct RowContacts {
    radius: i32,
    rows: AgentSubset,
}

impl Sample for RowContacts {
    fn reset(&mut self, frame: &AgentFrame, radius: i32) -> bool {
        let Some(rows) = AgentSubset::empty(frame) else {
            self.radius = -1;
            return false;
        };
        self.radius = radius;
        self.rows = rows;
        true
    }

    fn add(&mut self, row: usize, _: i32) {
        self.rows.add(row);
    }

    fn visit(
        &self,
        frame: &AgentFrame,
        radius: i32,
        visitor: impl FnMut(usize, &OrcaAgent),
    ) -> bool {
        if self.radius < 0 || self.radius < radius {
            return false;
        }
        self.rows.visit(frame, visitor);
        true
    }
}
