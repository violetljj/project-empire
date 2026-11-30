use super::prepare::AgentSetup;
use crate::math::milli_to_tile;
use crate::nav::{AgentFrame, NavGrid, OrcaAgent};

/// An idle disc with no overlap can reuse that result outside the old and new
/// footprints of every changed neighbor. Radius or roster edits invalidate all.
#[derive(Default)]
pub(super) struct ContactActivity {
    touched: Vec<bool>,
    all: bool,
}

impl ContactActivity {
    pub fn prepare(&mut self, nav: &NavGrid, previous: &AgentFrame, next: &[AgentSetup]) {
        self.all = previous.agents().len() != next.len();
        if self.all {
            return;
        }
        let cells = (nav.width * nav.height) as usize;
        self.touched.resize(cells, false);
        self.touched.fill(false);
        for (old, current) in previous.agents().iter().zip(next) {
            let a = &current.a;
            if a.id != old.id || a.radius != old.radius || a.layer != old.layer {
                self.all = true;
                return;
            }
            if a.x == old.x && a.y == old.y {
                continue;
            }
            let reach = a.radius + previous.max_radius;
            let (x0, y0) = (
                milli_to_tile(a.x.min(old.x) - reach).max(0),
                milli_to_tile(a.y.min(old.y) - reach).max(0),
            );
            let (x1, y1) = (
                milli_to_tile(a.x.max(old.x) + reach).min(nav.width - 1),
                milli_to_tile(a.y.max(old.y) + reach).min(nav.height - 1),
            );
            if x1 >= x0 {
                for y in y0..=y1 {
                    self.touched[nav.index(x0, y)..=nav.index(x1, y)].fill(true);
                }
            }
        }
    }

    pub fn unchanged_at(&self, nav: &NavGrid, a: &OrcaAgent) -> bool {
        let (x, y) = (milli_to_tile(a.x), milli_to_tile(a.y));
        !self.all && nav.in_bounds(x, y) && !self.touched[nav.index(x, y)]
    }
}
