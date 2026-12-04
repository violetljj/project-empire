use empire_contracts::generated::Vec2i;

use super::{AgentFrame, ContactNeighbors, OrcaSolver, ZERO};

pub struct VelocityRequest {
    pub id: i32,
    pub preferred: Vec2i,
}

pub struct VelocityAnswer {
    pub velocity: Vec2i,
    pub contacts: ContactNeighbors,
}

impl Default for VelocityAnswer {
    fn default() -> Self {
        Self {
            velocity: ZERO,
            contacts: ContactNeighbors::default(),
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
        if requests.is_empty() {
            return;
        }
        if self.solvers.is_empty() {
            self.solvers.push(OrcaSolver::default());
        }
        #[cfg(not(target_arch = "wasm32"))]
        if requests.len() >= 256 && requests.windows(2).all(|pair| pair[0].id < pair[1].id) {
            self.parallel(frame, requests, answers);
            return;
        }
        solve_range(&mut self.solvers[0], frame, requests, answers);
    }

    #[cfg(not(target_arch = "wasm32"))]
    fn parallel(
        &mut self,
        frame: &AgentFrame,
        requests: &[VelocityRequest],
        answers: &mut [VelocityAnswer],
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
                    solve_range(solver, frame, job, out);
                } else {
                    scope.spawn(move || solve_range(solver, frame, job, out));
                }
            }
        });
    }
}

fn solve_range(
    solver: &mut OrcaSolver,
    frame: &AgentFrame,
    requests: &[VelocityRequest],
    answers: &mut [VelocityAnswer],
) {
    solver.begin_frame(frame);
    for (request, answer) in requests.iter().zip(answers) {
        answer.velocity = if let Some(a) = frame.get(request.id).filter(|a| a.moving && a.speed > 0)
        {
            solver.solve(a, &request.preferred, frame, Some(&mut answer.contacts))
        } else {
            answer.contacts.radius = -1;
            answer.contacts.ids.clear();
            ZERO
        };
    }
}
