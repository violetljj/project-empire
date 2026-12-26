use super::{Checkpoint, ContentRegistry, Job, MapDocument, Path, game};
use std::sync::{
    Arc, Mutex, OnceLock,
    atomic::{AtomicBool, AtomicUsize, Ordering},
    mpsc,
};
use std::{
    thread,
    time::{Duration, Instant},
};

type SharedBoard = Arc<OnceLock<Result<MapDocument, String>>>;

// In a round robin all eight seats and their reverse legs use one seed.
// Keep only the current group, not a map-sized cache for the entire season.
// Each engine still owns a deep copy and generates its own initial world.
#[derive(Default)]
struct Boards<'a>(Mutex<Option<(&'a Job, SharedBoard)>>);

fn same_board(a: &Job, b: &Job) -> bool {
    a.seed == b.seed
        && a.map == b.map
        && a.desktop == b.desktop
        && a.ladder == b.ladder
        && a.size == b.size
}

impl<'a> Boards<'a> {
    fn group(&self, jobs: &'a [Job], i: usize) -> Option<SharedBoard> {
        let job = &jobs[i];
        if !(i > 0 && same_board(&jobs[i - 1], job)
            || jobs.get(i + 1).is_some_and(|next| same_board(job, next)))
        {
            return None;
        }
        let mut slot = self.0.lock().expect("map cache lock poisoned");
        if let Some((prior, board)) = slot.as_ref()
            && same_board(prior, job)
        {
            return Some(Arc::clone(board));
        }
        let board = Arc::new(OnceLock::new());
        *slot = Some((job, Arc::clone(&board)));
        Some(board)
    }
}

#[derive(Default)]
pub(super) struct Times {
    pub ticks: u64,
    pub games_verified: usize,
    pub replay_ticks: u64,
    pub replay: Duration,
    pub live: Duration,
}

pub(super) fn play_batch(
    jobs: &[Job],
    registry: &Arc<ContentRegistry>,
    fixed_map: Option<&MapDocument>,
    workers: usize,
    checkpoint: &mut Checkpoint,
    results: &mut [Option<crate::checkpoint::Span>],
    profile: Option<&Path>,
) -> Result<Times, String> {
    let pending: Vec<usize> = results
        .iter()
        .enumerate()
        .filter_map(|(i, r)| r.is_none().then_some(i))
        .collect();
    let next = AtomicUsize::new(0);
    let boards = Boards::default();
    let stop = AtomicBool::new(false);
    let workers = workers.min(pending.len());
    let mut totals = Times::default();
    thread::scope(|scope| {
        let (tx, rx) = mpsc::sync_channel(workers.max(1));
        let mut handles = Vec::new();
        for _ in 0..workers {
            let sender = tx.clone();
            let (next, pending, stop, boards) = (&next, &pending, &stop, &boards);
            handles.push(scope.spawn(move || {
                while !stop.load(Ordering::Relaxed) {
                    let Some(&index) = pending.get(next.fetch_add(1, Ordering::Relaxed)) else {
                        break;
                    };
                    let start = Instant::now();
                    let job = &jobs[index];
                    let board = if fixed_map.is_none() {
                        boards.group(jobs, index)
                    } else {
                        None
                    };
                    let map = board
                        .as_ref()
                        .map(|value| {
                            value
                                .get_or_init(|| {
                                    empire_sim::batch::single_threaded(|| {
                                        game::match_map(job, registry, None)
                                    })
                                })
                                .as_ref()
                                .map_err(Clone::clone)
                        })
                        .transpose();
                    let row = map.and_then(|generated| {
                        game::run(job, Arc::clone(registry), fixed_map.or(generated), profile)
                    });
                    if sender.send((index, row, start.elapsed())).is_err() {
                        break;
                    }
                }
            }));
        }
        drop(tx);
        let mut first_error = None;
        let mut completed = jobs.len() - pending.len();
        let start = Instant::now();
        let mut last_progress = start;
        for (index, outcome, elapsed) in rx {
            let write = outcome.and_then(|(row, replay)| {
                let position = checkpoint.record(&row)?;
                totals.ticks += u64::from(row.ticks);
                totals.live += elapsed.saturating_sub(replay);
                if row.replay_check.is_some() {
                    totals.games_verified += 1;
                    totals.replay_ticks += u64::from(row.ticks);
                    totals.replay += replay;
                }
                results[index] = Some(position);
                completed += 1;
                if completed.is_multiple_of(1000) {
                    checkpoint.sync()?;
                }
                if completed == jobs.len() || last_progress.elapsed().as_secs() >= 10 {
                    let elapsed = start.elapsed().as_secs_f64();
                    let done = completed - (jobs.len() - pending.len());
                    let eta = elapsed * (jobs.len() - completed) as f64 / done as f64;
                    eprintln!(
                        "completed {completed}/{} · {:.0} ticks/s · ETA ~{eta:.0}s",
                        jobs.len(),
                        totals.ticks as f64 / elapsed.max(1e-6)
                    );
                    last_progress = Instant::now();
                }
                Ok(())
            });
            if let Err(err) = write {
                first_error.get_or_insert_with(|| format!("fixture {}: {err}", jobs[index].index));
                stop.store(true, Ordering::Relaxed);
                // On a partial write no later record may follow the torn tail.
                break;
            }
        }
        // Dropping the receiver releases any workers blocked on its bounded queue.
        for handle in handles {
            if handle.join().is_err() {
                first_error.get_or_insert_with(|| {
                    "simulation worker panicked; completed fixtures remain in the checkpoint".into()
                });
            }
        }
        checkpoint.sync()?;
        first_error.map_or(Ok(totals), Err)
    })
}

#[test]
fn one_immutable_board_per_seed_not_per_civilization_or_seat() {
    use super::{parse, schedule, settings};
    let roster = (0..8).map(|i| format!("civ-{i}")).collect::<Vec<_>>();
    let args =
        "--desktop --round-robin --matches 2 --cycle-maps blackwood_pass,twin_river_crossings";
    let flags = parse(args.split_whitespace().map(String::from)).unwrap();
    let mut jobs = schedule::fixtures(&settings(&flags, None).unwrap(), &roster).unwrap();
    // Same seed, different skeleton. Materializing a second map must not
    // invalidate a slow worker still using the first one.
    jobs[56].seed = jobs[0].seed;
    jobs[57].seed = jobs[0].seed;
    let boards = Boards::default();
    let first = boards.group(&jobs, 0).unwrap();
    for i in 1..8 {
        assert!(Arc::ptr_eq(&first, &boards.group(&jobs, i).unwrap()));
    }
    for i in [8, 56] {
        assert!(!Arc::ptr_eq(&first, &boards.group(&jobs, i).unwrap()));
    }
    assert!(boards.group(&jobs[..1], 0).is_none());
}
