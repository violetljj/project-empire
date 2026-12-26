use empire_contracts::generated::Vec2i;

use super::neighbors::RowContacts;
use super::{AgentFrame, ContactNeighbors, OrcaSolver, Sample, ZERO};

pub struct VelocityRequest {
    pub id: i32,
    pub preferred: Vec2i,
}

pub type VelocityAnswer = SampledVelocity<ContactNeighbors>;
pub(in crate::nav) type MotionAnswer = SampledVelocity<RowContacts>;

pub struct SampledVelocity<C> {
    pub velocity: Vec2i,
    pub contacts: C,
}

impl<C: Default> Default for SampledVelocity<C> {
    fn default() -> Self {
        Self {
            velocity: ZERO,
            contacts: C::default(),
        }
    }
}

/// Work is assigned to fixed ID ranges, written into disjoint slots, and
/// combined in the request order.
#[derive(Default)]
pub struct ParallelOrca {
    solvers: Vec<OrcaSolver>,
}

impl ParallelOrca {
    pub fn solve(
        &mut self,
        frame: &AgentFrame,
        requests: &[VelocityRequest],
        answers: &mut Vec<VelocityAnswer>,
    ) {
        answers.resize_with(requests.len(), VelocityAnswer::default);
        self.solve_motion(frame, requests, &[], answers);
    }

    /// Docking is a property of a sampled row, not a separate crowd. The
    /// same worker can share moving/moving planes across both kinds of order.
    pub(in crate::nav) fn solve_motion(
        &mut self,
        frame: &AgentFrame,
        requests: &[VelocityRequest],
        docking: &[bool],
        answers: &mut [SampledVelocity<impl Sample>],
    ) {
        debug_assert!(docking.is_empty() || docking.len() == frame.agents().len());
        debug_assert_eq!(requests.len(), answers.len());
        if requests.is_empty() {
            return;
        }
        if self.solvers.is_empty() {
            self.solvers.push(OrcaSolver::default());
        }
        #[cfg(not(target_arch = "wasm32"))]
        if requests.len() >= 256 && requests.windows(2).all(|pair| pair[0].id < pair[1].id) {
            self.parallel(frame, requests, docking, answers);
            return;
        }
        solve_range(&mut self.solvers[0], frame, requests, docking, answers);
    }

    #[cfg(not(target_arch = "wasm32"))]
    fn parallel(
        &mut self,
        frame: &AgentFrame,
        requests: &[VelocityRequest],
        docking: &[bool],
        answers: &mut [SampledVelocity<impl Sample>],
    ) {
        const ID_BLOCK: i32 = 128;
        const WORKERS: usize = 4;
        self.solvers.resize_with(WORKERS, OrcaSolver::default);
        let first = i64::from(requests[0].id.div_euclid(ID_BLOCK));
        let last = i64::from(requests[requests.len() - 1].id.div_euclid(ID_BLOCK));
        let blocks = (last - first + 1) as usize;
        // Round worker ranges to whole ID blocks so every output has a fixed slot.
        let per_worker = blocks.div_ceil(WORKERS) as i64;
        let serial = crate::batch::is_single_threaded();
        std::thread::scope(|scope| {
            let (mut requests, mut answers) = (requests, answers);
            for (worker, solver) in self.solvers.iter_mut().enumerate() {
                let before = (first + (worker + 1) as i64 * per_worker) * i64::from(ID_BLOCK);
                let at = requests.partition_point(|r| i64::from(r.id) < before);
                let (job, rest) = requests.split_at(at);
                let (out, remainder) = answers.split_at_mut(at);
                (requests, answers) = (rest, remainder);
                if job.is_empty() {
                    continue;
                }
                if serial || requests.is_empty() {
                    solve_range(solver, frame, job, docking, out);
                } else {
                    scope.spawn(move || solve_range(solver, frame, job, docking, out));
                }
            }
        });
    }
}

fn solve_range(
    solver: &mut OrcaSolver,
    frame: &AgentFrame,
    requests: &[VelocityRequest],
    docking: &[bool],
    answers: &mut [SampledVelocity<impl Sample>],
) {
    let paired = solver.begin_range(frame, requests);
    for (request, answer) in requests.iter().zip(answers) {
        if let Some(row) = frame.index(request.id) {
            let a = &frame.agents()[row];
            if a.moving && a.speed > 0 {
                answer.velocity = solver.solve_for(
                    a,
                    &request.preferred,
                    frame,
                    Some(&mut answer.contacts),
                    paired.then_some(row),
                    docking.get(row).copied().unwrap_or(false),
                );
                continue;
            }
        }
        answer.contacts.reset(frame, -1);
        answer.velocity = ZERO;
    }
}
