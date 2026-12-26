//! A moving/moving pair has opposite normals but the same rounded share
//! of the correction. Hand the second plane to the later actor, within
//! this ordered request slice only. Contacts remain per-actor: unlike
//! the avoidance radius, the bound for reusing them is asymmetric.
use super::{AgentFrame, HalfPlane, OrcaAgent};
use crate::nav::VelocityRequest;

#[derive(Default)]
struct Receiver {
    scheduled: bool,
    incoming: Vec<(usize, HalfPlane)>,
}

#[derive(Default)]
pub(super) struct Pairs(Vec<Receiver>);

pub(super) struct Exchange<'a> {
    row: usize,
    earlier: &'a [(usize, HalfPlane)],
    later: &'a mut [Receiver],
}

impl Pairs {
    pub fn prepare(&mut self, frame: &AgentFrame, requests: &[VelocityRequest]) -> bool {
        if requests.len() < 2 || !frame.bands.ready || !requests.is_sorted_by(|a, b| a.id < b.id) {
            return false;
        }
        if self.0.len() < frame.agents().len() {
            self.0.resize_with(frame.agents().len(), Receiver::default);
        }
        for request in requests {
            if let Some(index) = frame.index(request.id) {
                let a = &frame.agents()[index];
                let entry = &mut self.0[index];
                entry.scheduled = a.moving && a.speed > 0;
                entry.incoming.clear();
            }
        }
        true
    }

    pub fn exchange(&mut self, row: usize) -> Exchange<'_> {
        let (earlier, later) = self.0.split_at_mut(row + 1);
        let entry = &mut earlier[row];
        debug_assert!(entry.scheduled);
        entry.scheduled = false;
        Exchange {
            row,
            earlier: &entry.incoming,
            later,
        }
    }
}

fn mirror(p: HalfPlane, a: &OrcaAgent, b: &OrcaAgent) -> HalfPlane {
    // Negating both relative position and relative velocity preserves
    // the leg choice and the correction, including zero-length ties.
    // Remove n·va from the old offset, then add (-n)·vb.
    HalfPlane {
        nx: -p.nx,
        ny: -p.ny,
        offset: p.offset
            - p.nx * (i64::from(a.vx) + i64::from(b.vx))
            - p.ny * (i64::from(a.vy) + i64::from(b.vy)),
    }
}

impl Exchange<'_> {
    #[inline]
    pub fn plane(
        &mut self,
        other: usize,
        a: &OrcaAgent,
        b: &OrcaAgent,
        calculate: impl FnOnce() -> HalfPlane,
    ) -> HalfPlane {
        if other < self.row {
            if let Some((&(index, plane), tail)) = self.earlier.split_first()
                && other == index
            {
                self.earlier = tail;
                return plane;
            }
            // A mover outside this worker's requests, e.g. an exit step.
            return calculate();
        }
        let plane = calculate();
        let receiver = &mut self.later[other - self.row - 1];
        if receiver.scheduled {
            // Send before the support/violation tests: those depend on the
            // receiving actor's own speed and desired velocity.
            receiver.incoming.push((self.row, mirror(plane, a, b)));
        }
        plane
    }
}

#[test]
fn paired_planes_match_independent_normals_for_legs_overlaps_and_coincident_agents() {
    use super::{pair_plane, squared};
    let actor = |id, vx, vy| OrcaAgent {
        id,
        x: 0,
        y: 0,
        vx,
        vy,
        moving: true,
        speed: 100,
        radius: 280,
        layer: None,
    };
    for (vx, vy) in [(0, 0), (35, -62), (71, 80), (-5, 0)] {
        for (wx, wy) in [(vx, vy), (0, 0), (12, 77), (-50, -40)] {
            let a = actor(7, vx, vy);
            let b = actor(65_537, wx, wy);
            for (x, y) in [
                (0, 0),
                (1, -1),
                (300, -25),
                (562, 0),
                (563, 0),
                (1201, 555),
                (-775, 810),
                (vx - wx, vy - wy),
                (6 * (vx - wx), 6 * (vy - wy)),
            ] {
                let (x, y) = (i64::from(x), i64::from(y));
                let ab = pair_plane(&a, &b, x, y, 562, squared(x, y));
                let ba = pair_plane(&b, &a, -x, -y, 562, squared(x, y));
                assert_eq!(mirror(ab, &a, &b), ba);
            }
        }
    }
}
