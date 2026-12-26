//! Short range queries on a frame in increasing ID order. Each bit represents
//! one row, not an entity ID. Prefix masks on the two axes turn a rectangle
//! into four reads per 64 actors; set-bit order is the solver's tie order.
use super::{AgentFrame, OrcaAgent};
use crate::math::{
    MILLI_TILE,
    bands::{Band, ROWS},
    milli_to_tile,
};

// A half tile is comparable to a hull. Keep the full 256-tile map
// coverage; a contact query then rejects the next rank before visiting
// its actors. Each original grid cell consists of eight whole lanes.
const LANES: i32 = 2;
const CELL: i32 = MILLI_TILE / LANES;
const SIDE: usize = 256 * LANES as usize;
const LIMIT: i32 = SIDE as i32 * CELL;
fn cell(a: &OrcaAgent) -> (usize, usize) {
    ((a.x / CELL) as usize, (a.y / CELL) as usize)
}

#[derive(Default)]
pub(super) struct Bands {
    chunks: Vec<Band<{ SIDE + 1 }>>,
    moving: Vec<u64>,
    pub(super) ready: bool,
}

fn inside(a: &OrcaAgent) -> bool {
    (0..LIMIT).contains(&a.x) && (0..LIMIT).contains(&a.y)
}

#[inline]
fn interval<const EXTRA: i32>(center: i32, radius: i32) -> (usize, usize) {
    let (lo, hi) = (center - radius, center + radius);
    let mut start = milli_to_tile((lo - EXTRA) * LANES);
    let mut end = milli_to_tile((hi + EXTRA) * LANES) + 1;
    if EXTRA != 0 {
        start = start.max(milli_to_tile(lo >> 2) * 4 * LANES);
        end = end.min((milli_to_tile(hi >> 2) + 1) * 4 * LANES);
    }
    (start.max(0) as usize, end.min(SIDE as i32) as usize)
}

/// A selection over the usual small ordered frame. The direct visit remains
/// available for larger, out-of-bounds and arbitrarily ordered inputs.
const MAX_BANDS: usize = 8;
#[derive(Default)]
pub(in crate::nav) struct AgentSubset([u64; MAX_BANDS]);

impl AgentSubset {
    pub fn empty(frame: &AgentFrame) -> Option<Self> {
        (frame.bands.ready && frame.bands.chunks.len() <= MAX_BANDS).then(Self::default)
    }

    pub fn add(&mut self, row: usize) {
        self.0[row / ROWS] |= 1 << (row % ROWS);
    }

    /// Filter parked candidates as bits, before loading the corresponding
    /// agents. The ordered movement frame stays immutable during the pass.
    pub fn visit_nearby<const EXTRA: i32>(
        &self,
        frame: &AgentFrame,
        a: &OrcaAgent,
        radius: i32,
        mut visit: impl FnMut(&OrcaAgent),
    ) -> bool {
        if !(0..LIMIT).contains(&radius) {
            return false;
        }
        let columns = interval::<EXTRA>(a.x, radius);
        let rows = interval::<EXTRA>(a.y, radius);
        for (i, (band, &selected)) in frame.bands.chunks.iter().zip(&self.0).enumerate() {
            if selected == 0 {
                continue;
            }
            let mut hits = selected & band.hits(columns, rows);
            while hits != 0 {
                visit(&frame.agents[i * ROWS + hits.trailing_zeros() as usize]);
                hits &= hits - 1;
            }
        }
        true
    }

    #[inline]
    pub(super) fn visit(&self, frame: &AgentFrame, mut visit: impl FnMut(usize, &OrcaAgent)) {
        for (band, &bits) in self.0[..frame.bands.chunks.len()].iter().enumerate() {
            let mut hits = bits;
            while hits != 0 {
                let row = band * ROWS + hits.trailing_zeros() as usize;
                visit(row, &frame.agents[row]);
                hits &= hits - 1;
            }
        }
    }

    /// A conservative rectangle. The caller still checks its usual exact
    /// query bounds for every candidate if this finds a possible match.
    pub fn nearby(&self, frame: &AgentFrame, a: &OrcaAgent, radius: i32) -> bool {
        if !(0..LIMIT).contains(&radius) {
            return true;
        }
        let interval = |n: i32| {
            (
                ((n - radius).max(0) / CELL) as usize,
                ((n + radius).min(LIMIT - 1) / CELL + 1) as usize,
            )
        };
        let (columns, rows) = (interval(a.x), interval(a.y));
        frame
            .bands
            .chunks
            .iter()
            .zip(&self.0)
            .any(|(band, &selected)| selected != 0 && band.hits(columns, rows) & selected != 0)
    }
}

impl Bands {
    pub(super) fn rebuild(&mut self, agents: &[OrcaAgent]) {
        self.ready = agents.is_sorted_by(|a, b| a.id < b.id) && agents.iter().all(inside);
        if !self.ready {
            return;
        }
        self.chunks
            .resize_with(agents.len().div_ceil(ROWS), Band::default);
        self.moving.clear();
        for (band, group) in self.chunks.iter_mut().zip(agents.chunks(ROWS)) {
            band.rebuild(group.iter().map(cell));
            self.moving.push(
                group
                    .iter()
                    .enumerate()
                    .fold(0, |bits, (i, a)| bits | (u64::from(a.moving) << i)),
            );
        }
    }

    pub(super) fn moved(&mut self, index: usize, old: &OrcaAgent, new: &OrcaAgent) {
        if !self.ready {
            return;
        }
        if old.moving != new.moving {
            self.moving[index / ROWS] ^= 1 << (index % ROWS);
        }
        if (old.x, old.y) == (new.x, new.y) {
            return;
        }
        if !inside(new) {
            self.ready = false;
            return;
        }
        self.chunks[index / ROWS].relocate(index % ROWS, cell(old), cell(new));
    }

    // A moving neighbour can close the gap over the horizon. A resting
    // one cannot. Intersect both windows before visiting any rows: two
    // separate visits could reorder planes, tie breaks and contacts.
    #[inline]
    pub(super) fn avoidance(
        &self,
        frame: &AgentFrame,
        actor: &OrcaAgent,
        wide: i32,
        close: i32,
        mut visit: impl FnMut(usize, &OrcaAgent),
    ) -> bool {
        if !self.ready || !inside(actor) || !(0..wide).contains(&close) || wide >= LIMIT {
            return false;
        }
        let window = |r| (interval::<0>(actor.x, r), interval::<0>(actor.y, r));
        let (x, y) = window(wide);
        let (sx, sy) = window(close);
        for (i, (band, &moving)) in self.chunks.iter().zip(&self.moving).enumerate() {
            let broad = band.hits(x, y);
            if broad == 0 {
                continue;
            }
            let mut hits = broad & (moving | band.hits(sx, sy));
            while hits != 0 {
                let row = i * ROWS + hits.trailing_zeros() as usize;
                visit(row, &frame.agents[row]);
                hits &= hits - 1;
            }
        }
        true
    }

    /// Only for predicates which reject everything farther than radius + EXTRA.
    /// Sidesteps have a small tolerance but may not see through the boundary
    /// of the original four-tile broad phase. Negative/wrapped queries outside
    /// normal map space retain the general grid's exact 16-bit semantics.
    pub(super) fn visit<const EXTRA: i32>(
        &self,
        agents: &[OrcaAgent],
        x: i32,
        y: i32,
        radius: i32,
        mut visit: impl FnMut(usize, &OrcaAgent),
    ) -> bool {
        if !self.ready
            || !(0..LIMIT).contains(&x)
            || !(0..LIMIT).contains(&y)
            || !(0..LIMIT).contains(&radius)
        {
            return false;
        }
        let columns = interval::<EXTRA>(x, radius);
        let rows = interval::<EXTRA>(y, radius);
        for (i, band) in self.chunks.iter().enumerate() {
            band.visit(columns, rows, |j| {
                let row = i * ROWS + j;
                visit(row, &agents[row]);
            });
        }
        true
    }
}

#[cfg(test)]
mod tests {
    use super::super::{MotionAnswer, Sample};
    use super::*;
    use crate::nav::{ContactSolver, ParallelOrca, VelocityRequest, resting_push};
    use empire_contracts::generated::Vec2i;
    use std::collections::BTreeMap;

    fn actors(count: i32) -> Vec<OrcaAgent> {
        (0..count)
            .map(|i| OrcaAgent {
                id: 3 + i * 521,
                x: 3900 + (i * 137 % 14) * 582,
                y: 3900 + (i / 14) * 680,
                radius: 280 + i % 5 * 24,
                speed: 65 + i % 7 * 8,
                moving: i % 3 != 0,
                vx: i % 7 * 10 - 30,
                vy: i % 5 * 12 - 20,
                layer: Some(i32::from(i % 11 == 0)),
            })
            .collect()
    }

    fn compare<const EXTRA: i32>(frame: &AgentFrame, x: i32, y: i32, radius: i32) {
        let within = |&id: &i32| {
            let a = frame.get(id).unwrap();
            (a.x - x).abs().max((a.y - y).abs()) <= radius + EXTRA
        };
        let mut ids = vec![i32::MAX];
        frame.nearby::<EXTRA>(x, y, radius, &mut ids);
        let mut visited = Vec::new();
        frame.visit_nearby::<EXTRA>(x, y, radius, &mut Vec::new(), |i, a| {
            assert_eq!(frame.agents()[i].id, a.id);
            visited.push(a.id);
        });
        assert_eq!(visited, ids);
        let broad = frame.spatial.query_radius(x, y, radius);
        assert!(
            ids.into_iter()
                .filter(within)
                .eq(broad.into_iter().filter(within))
        );
    }

    #[test]
    fn prefix_crossings_keep_sorted_hits_and_original_sidestepping_bounds() {
        let mut group = actors(139);
        let mut frame = AgentFrame::default();
        for (index, x, y) in [
            (0, 4_000, 4_000),
            (63, 3_999, 4_000),
            (64, 4_000, 3_999),
            (65, 0, 0),
            (138, LIMIT - 1, LIMIT - 1),
            (0, 38_777, 21_000),
            (12, -1, 180),
            (12, 499, 500),
            (12, 500, 499),
            (32, LIMIT, 1),
            (32, 1, 999),
        ] {
            group[index].x = x;
            group[index].y = y;
            frame.rebuild_ordered(group.iter().copied());
            assert_eq!(frame.bands.ready, group.iter().all(inside));
            for (u, v) in [(x, y), (4_600, 4_599), (3_400, 3_399), (9_000, 10_100)] {
                for reach in [0, 599, 600, 601, 1_120, 1_950, 9_000] {
                    compare::<0>(&frame, u, v, reach);
                    compare::<30>(&frame, u, v, reach);
                    compare::<64>(&frame, u, v, reach);
                }
            }
        }
        group.remove(45);
        frame.rebuild_ordered(group.iter().copied());
        compare::<30>(&frame, 4_000, 4_000, 14_000);
        group.reverse();
        frame.rebuild_ordered(group.iter().copied());
        assert!(!frame.bands.ready);
        compare::<0>(&frame, 4_000, 4_000, 14_000);
    }

    #[test]
    fn changed_intent_at_the_same_position_updates_both_avoidance_windows() {
        let mut group = actors(137);
        let mut frame = AgentFrame::default();
        for (i, a) in group.iter_mut().enumerate() {
            a.x = if i % 4 == 0 { 5250 } else { 6500 };
            a.y = 5000;
        }
        for phase in 0..4 {
            for (i, a) in group.iter_mut().enumerate() {
                a.moving = (i + phase) % 3 == 0;
            }
            frame.rebuild_ordered(group.iter().copied());
            let mut me = group[0];
            me.x = 5000;
            let mut got = Vec::new();
            assert!(
                frame
                    .bands
                    .avoidance(&frame, &me, 1600, 700, |i, a| got.push((i, a.id)))
            );
            let expected: Vec<_> = group
                .iter()
                .enumerate()
                .filter(|(_, a)| a.moving || a.x < 6000)
                .map(|(i, a)| (i, a.id))
                .collect();
            assert_eq!(got, expected);
        }
    }

    #[test]
    fn ordered_crowd_and_filtered_docking_match_separately_built_frames() {
        let mut group = actors(139);
        let (mut ordered, mut reference, mut mobile) = (
            AgentFrame::default(),
            AgentFrame::default(),
            AgentFrame::default(),
        );
        let mut solver = ParallelOrca::default();
        let mut answers = Vec::new();
        for tick in 0..6 {
            // Cross the fixed-worker threshold with mixed docking orders,
            // then reuse the same first solver on a much shorter roster.
            if tick == 3 {
                group = actors(490);
            } else if tick == 4 {
                group = actors(530);
            } else if tick == 5 {
                group.truncate(67);
            }
            for a in &mut group {
                a.moving = (a.id + tick) % 3 != 0;
                a.x += a.vx;
                a.y += a.vy;
            }
            ordered.rebuild_ordered(group.iter().copied());
            reference.rebuild(group.iter().copied());
            mobile.rebuild(group.iter().copied().filter(|a| a.moving));
            mobile.max_radius = reference.max_radius;
            mobile.max_speed = reference.max_speed;
            // Not every mover takes an ORCA step. Reuse a solver across
            // changing subsets and a frame whose order disables sharing.
            let mut requests: Vec<_> = group
                .iter()
                .filter(|a| a.moving && (tick == 0 || a.id % 7 != tick))
                .map(|a| VelocityRequest {
                    id: a.id,
                    preferred: Vec2i { x: 54, y: 37 },
                })
                .collect();
            if tick == 2 {
                requests.reverse();
            } else if tick == 3 {
                assert!(requests.len() >= 256);
            }
            let (mut full, mut moving_only) = (Vec::new(), Vec::new());
            ParallelOrca::default().solve(&reference, &requests, &mut full);
            ParallelOrca::default().solve(&mobile, &requests, &mut moving_only);
            if requests.len() > answers.len() {
                answers.resize_with(requests.len(), MotionAnswer::default);
            }
            let actual = &mut answers[..requests.len()];
            for mode in 0..3 {
                let flags: Vec<_> = group
                    .iter()
                    .map(|a| mode == 1 || (mode == 2 && a.id % 2 == 0))
                    .collect();
                solver.solve_motion(&ordered, &requests, &flags, actual);
                let mut velocities = BTreeMap::new();
                for (i, (req, a)) in requests.iter().zip(actual.iter()).enumerate() {
                    let docking = flags[ordered.index(req.id).unwrap()];
                    let b = if docking { &moving_only[i] } else { &full[i] };
                    assert_eq!(a.velocity, b.velocity);
                    let radius = full[i].contacts.radius;
                    let mut ids = Vec::new();
                    let sampled = a.contacts.visit(&ordered, radius, |_, b| ids.push(b.id));
                    assert_eq!(sampled, group.len() <= MAX_BANDS * ROWS);
                    if sampled {
                        assert_eq!(ids, full[i].contacts.ids);
                    }
                    assert!(
                        !a.contacts
                            .visit(&ordered, radius + 1, |_, _| unreachable!())
                    );
                    velocities.insert(req.id, b.velocity.clone());
                }
                let mut cold = velocities.clone();
                ContactSolver::default().resolve(&reference, &mut cold, |_| None);
                let mut prior = requests.iter().zip(actual.iter()).peekable();
                ContactSolver::default().resolve_cached(&ordered, &mut velocities, |id| {
                    while prior.next_if(|(req, _)| req.id < id).is_some() {}
                    prior
                        .next_if(|(req, _)| req.id == id)
                        .map(|(_, a)| &a.contacts)
                });
                assert_eq!(velocities, cold);
            }
            for a in group.iter().filter(|a| !a.moving) {
                let push =
                    |frame: &AgentFrame| resting_push(a, frame, frame.max_radius, &mut Vec::new());
                assert_eq!(push(&ordered), push(&reference));
            }
        }
    }
}
