use super::prepare::AgentSetup;
use crate::math::milli_to_tile;
use crate::nav::{AgentFrame, NavGrid, OrcaAgent};

/// An idle disc with no overlap can reuse that result outside the old and new
/// footprints of every changed neighbor. Radius or roster edits invalidate all.
#[derive(Default)]
pub(super) struct ContactActivity {
    touched: Vec<u8>,
    epoch: u8,
    all: bool,
}

impl ContactActivity {
    fn begin(&mut self, cells: usize) {
        self.touched.resize(cells, 0);
        self.epoch = self.epoch.wrapping_add(1);
        if self.epoch == 0 {
            self.touched.fill(0);
            self.epoch = 1;
        }
    }

    /// Returns true only when all row IDs and hulls have been checked.
    pub fn prepare(&mut self, nav: &NavGrid, previous: &AgentFrame, next: &[AgentSetup]) -> bool {
        self.all = previous.agents().len() != next.len();
        if self.all {
            return false;
        }
        self.begin((nav.width * nav.height) as usize);
        for (old, current) in previous.agents().iter().zip(next) {
            let a = &current.a;
            if a.id != old.id || a.radius != old.radius || a.layer != old.layer {
                self.all = true;
                return false;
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
                    self.touched[nav.index(x0, y)..=nav.index(x1, y)].fill(self.epoch);
                }
            }
        }
        true
    }

    pub fn unchanged_at(&self, nav: &NavGrid, a: &OrcaAgent) -> bool {
        let (x, y) = (milli_to_tile(a.x), milli_to_tile(a.y));
        !self.all && nav.in_bounds(x, y) && self.touched[nav.index(x, y)] != self.epoch
    }
}

#[test]
fn touched_tiles_match_a_fresh_bitmap_across_frame_counter_wraps() {
    let mut activity = ContactActivity::default();
    for tick in 0..520 {
        let mut fresh = [false; 100];
        activity.begin(fresh.len());
        let start = tick * 7 % 95;
        activity.touched[start..start + 5].fill(activity.epoch);
        fresh[start..start + 5].fill(true);
        for (index, touched) in fresh.into_iter().enumerate() {
            assert_eq!(activity.touched[index] == activity.epoch, touched);
        }
    }
}
