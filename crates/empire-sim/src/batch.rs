//! Execution policy for callers that already distribute independent matches across workers.
use std::cell::Cell;

thread_local! {
    static SINGLE_THREADED: Cell<bool> = const { Cell::new(false) };
}

/// Run this closure's simulation work on its calling thread. Nested calls preserve
/// the outer policy; other threads keep their own setting.
pub fn single_threaded<T>(run: impl FnOnce() -> T) -> T {
    struct Restore<'a>(&'a Cell<bool>, bool);
    impl Drop for Restore<'_> {
        fn drop(&mut self) {
            self.0.set(self.1);
        }
    }
    SINGLE_THREADED.with(|policy| {
        let _restore = Restore(policy, policy.replace(true));
        run()
    })
}

pub(crate) fn is_single_threaded() -> bool {
    SINGLE_THREADED.get()
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::nav::{AgentFrame, OrcaAgent, ParallelOrca, VelocityRequest};
    use empire_contracts::generated::Vec2i;

    #[test]
    fn scoped_arena_work_preserves_orca_results_and_restores_thread_policy() {
        let mut frame = AgentFrame::default();
        frame.rebuild((0..512).map(|id| OrcaAgent {
            id,
            x: id % 32 * 360,
            y: id / 32 * 360,
            vx: 0,
            vy: 0,
            radius: 190,
            speed: 70,
            moving: true,
            layer: None,
        }));
        let requests: Vec<_> = frame
            .agents()
            .iter()
            .map(|agent| VelocityRequest {
                id: agent.id,
                preferred: Vec2i { x: 70, y: 0 },
            })
            .collect();
        let solve = || {
            let mut answers = Vec::new();
            ParallelOrca::default().solve(&frame, &requests, &mut answers);
            answers
                .into_iter()
                .map(|a| (a.velocity, a.contacts.radius, a.contacts.ids))
                .collect::<Vec<_>>()
        };
        assert!(!is_single_threaded());
        let parallel = solve();
        let serial = single_threaded(|| {
            assert!(is_single_threaded());
            assert!(!std::thread::spawn(is_single_threaded).join().unwrap());
            assert!(
                std::panic::catch_unwind(|| single_threaded(|| panic!("nested scope"))).is_err()
            );
            assert!(is_single_threaded());
            solve()
        });
        assert!(!is_single_threaded());
        assert_eq!(serial, parallel);
    }
}
