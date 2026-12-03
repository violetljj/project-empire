use std::{
    panic::{AssertUnwindSafe, catch_unwind, resume_unwind},
    sync::{Mutex, mpsc},
    thread,
};

/// Run independent games on a bounded pool. A completed game can enqueue its recorded replay
/// without waiting for that replay or for the rest of the games to finish.
pub fn run_matches<Job: Send, Output: Send>(
    jobs: Vec<Job>,
    play: impl Fn(Job) -> (Output, Option<Job>) + Sync,
) -> Vec<Output> {
    let cores = thread::available_parallelism().map_or(1, |n| n.get());
    let workers = jobs.len().min(cores.saturating_sub(2).max(1));
    let mut pending = jobs.len();
    let (send_job, jobs_rx) = mpsc::channel();
    let jobs_rx = Mutex::new(jobs_rx);
    let (send_result, results) = mpsc::channel();
    thread::scope(|scope| {
        for _ in 0..workers {
            let (receive, play, send) = (&jobs_rx, &play, send_result.clone());
            scope.spawn(move || {
                loop {
                    let job = receive.lock().expect("long-match queue").recv();
                    let Ok(job) = job else { break };
                    let result = catch_unwind(AssertUnwindSafe(|| play(job)));
                    if send.send(result).is_err() {
                        break;
                    }
                }
            });
        }
        drop(send_result);
        for job in jobs {
            send_job.send(job).expect("long-match worker");
        }
        let mut completed = Vec::with_capacity(pending);
        while pending > 0 {
            let result = results.recv().expect("long-match result");
            let (output, next) = match result {
                Ok(done) => done,
                Err(panic) => {
                    drop(send_job);
                    resume_unwind(panic);
                }
            };
            completed.push(output);
            pending -= 1;
            if let Some(job) = next {
                send_job.send(job).expect("replay worker");
                pending += 1;
            }
        }
        drop(send_job);
        completed
    })
}
