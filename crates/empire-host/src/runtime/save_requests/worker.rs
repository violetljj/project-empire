use super::{
    BattlefieldMap, ContentRegistry, DesktopHudNoticeKind as Notice, EngineRunner, IoRequest,
    IoResult, LoadedMatch, ReplayRecorder, Request, ReviewAction, SaveRequest, SaveStore,
    SavedReplay, failed,
    review::reject_restore,
    state::{Mode, PRACTICE, SaveTimings, micros},
};
use crate::replay::review::{OpeningJob, Recording};
use std::{
    collections::VecDeque,
    io,
    sync::{
        Arc,
        atomic::{AtomicBool, Ordering},
        mpsc::{Receiver, Sender, TryRecvError},
    },
    time::Instant,
};

pub(super) enum SaveWork {
    Request(IoRequest),
    Prepare(OpeningJob),
}

fn next_work(receive: &Receiver<SaveWork>, pending: &mut VecDeque<OpeningJob>) -> Option<SaveWork> {
    while let Some(opening) = pending.front() {
        // Check the FIFO at each archive block. Keep the first arrival even
        // if a buffered writer retries its final block while unwinding.
        let mut next = Err(TryRecvError::Empty);
        let mut busy = || {
            if matches!(next, Err(TryRecvError::Empty)) {
                next = receive.try_recv();
            }
            !matches!(next, Err(TryRecvError::Empty))
        };
        if !busy() {
            opening.run(busy);
        }
        match next {
            Ok(work) => return Some(work), // Retry this opening when idle again.
            Err(TryRecvError::Disconnected) => return None,
            Err(TryRecvError::Empty) => pending.pop_front(),
        };
    }
    receive.recv().ok()
}

pub(super) fn run(storage: SaveStore, receive: Receiver<SaveWork>, reply: Sender<Request>) {
    // A quick exit must drain real saves and films, not speculative work.
    let mut pending = VecDeque::new();
    while let Some(work) = next_work(&receive, &mut pending) {
        match work {
            SaveWork::Prepare(opening) => pending.push_back(opening),
            SaveWork::Request(request) => {
                if let Some(result) = perform(&storage, request) {
                    let _ = reply.send(Request::Save(SaveRequest::Completed(result)));
                }
            }
        }
    }
}

fn load(
    storage: &SaveStore,
    slot: &str,
    registry: Arc<ContentRegistry>,
    practice: bool,
) -> io::Result<LoadedMatch> {
    let (header, image) = storage.read(slot)?;
    let migrated = !image.same_rules();
    let replay = ReplayRecorder::resume(image.engine.replay().clone());
    let runner = EngineRunner::from_save(registry, image).map_err(io::Error::other)?;
    let map = BattlefieldMap::from_opening(runner.engine().world());
    let mode = if practice || slot.starts_with(PRACTICE) {
        Mode::Practice
    } else {
        Mode::playing(&runner)
    };
    Ok(LoadedMatch {
        runner,
        migrated,
        receipt: if migrated {
            "migrate"
        } else if practice {
            "practice"
        } else {
            "read"
        },
        map,
        replay,
        mode,
        name: header.summary.name,
    })
}

fn film(
    storage: &SaveStore,
    action: ReviewAction,
    registry: Arc<ContentRegistry>,
    cancel: &AtomicBool,
    progress: &super::state::SharedArchive,
) -> io::Result<IoResult> {
    let (recording, info) = Recording::read(&storage.film_path(), &registry)?;
    if cancel.load(Ordering::Acquire) {
        return Err(io::Error::other("已取消回看"));
    }
    let ReviewAction::Seek { id, tick, practice } = action else {
        return Ok(IoResult::Film(info));
    };
    if id != info.id {
        return Err(io::Error::other("最近一战已更新，请重新选择时刻"));
    }
    if practice && tick >= info.end_tick {
        return Err(io::Error::other("终局不能继续，请选择更早的时刻"));
    }
    let (runner, tape) = recording.seek(registry, tick, cancel, |percent| {
        progress.update(|s| s.seek_percent = Some(percent));
    })?;
    let replay = ReplayRecorder::resume(runner.engine().export_replay().map_err(io::Error::other)?);
    let map = BattlefieldMap::from_opening(runner.engine().world());
    let mode = if practice {
        Mode::Practice
    } else {
        Mode::Review(tape)
    };
    Ok(IoResult::Loaded(Box::new(LoadedMatch {
        runner,
        migrated: false,
        receipt: if practice { "practice" } else { "review" },
        map,
        replay,
        mode,
        name: info.map_name,
    })))
}

fn perform(storage: &SaveStore, job: IoRequest) -> Option<IoResult> {
    let result = match job {
        IoRequest::Write {
            slot,
            name,
            autosave,
            image,
            captured_at,
            queued,
        } => {
            let started = Instant::now();
            let queued_us = micros(queued);
            match storage.write(slot, name, autosave, &image) {
                Ok(header) => {
                    let action = if autosave {
                        "已自动存档"
                    } else {
                        "已存档"
                    };
                    let stats = SaveTimings {
                        tick: header.tick,
                        autosave,
                        capture_us: queued.duration_since(captured_at).as_micros() as u64,
                        queued_us,
                        write_us: micros(started),
                        captured_at,
                        completed_at: Instant::now(),
                    };
                    IoResult::Written(format!("{action} · {}", header.name), stats)
                }
                Err(error) => failed("存档", error),
            }
        }
        IoRequest::Read(slot, registry, practice) => match load(storage, &slot, registry, practice)
        {
            Ok(loaded) => IoResult::Loaded(Box::new(loaded)),
            Err(error) if error.kind() == io::ErrorKind::NotFound => match slot.as_str() {
                "quick" => IoResult::RestoreFailed("暂无快速存档，可从读档菜单选择其他进度".into()),
                "practice-quick" => {
                    IoResult::RestoreFailed("练习暂无快速存档，原局不受影响".into())
                }
                _ => reject_restore("读档", error),
            },
            Err(error) => reject_restore("读档", error),
        },
        IoRequest::CompleteFilm(recording) => match recording.write(&storage.film_path()) {
            Ok(()) => return None,
            Err(error) => failed("保存复盘", error),
        },
        IoRequest::Film {
            action,
            registry,
            cancel,
            progress,
        } => film(storage, action, registry, &cancel, &progress)
            .unwrap_or_else(|error| reject_restore("回看", error)),
        IoRequest::Delete(slot) => match storage.delete(&slot) {
            Ok(()) => IoResult::Notice(Notice::SaveDone, "已删除存档".into()),
            Err(error) => failed("删除存档", error),
        },
        IoRequest::List => match storage.list() {
            Ok(slots) => IoResult::List(slots),
            Err(error) => failed("读取存档列表", error),
        },
        IoRequest::Export(slot, reply) => {
            let _ = reply.send(storage.read(&slot).map(|(_, match_save)| {
                let (document, map) = match_save.engine.into_replay();
                SavedReplay { document, map }
            }));
            return None;
        }
    };
    Some(result)
}

#[test]
fn shutdown_drains_saves_after_a_failed_film_but_skips_preparations() -> io::Result<()> {
    use crate::{
        runner::SimRunner,
        saves::tests::{TempDirectory, recovery::game},
    };
    use std::{fs, sync::mpsc};

    let directory = TempDirectory::new()?;
    let storage = SaveStore::new(directory.path().to_owned());
    fs::create_dir(storage.film_path())?; // Reject the final atomic replacement.
    let mut live = game();
    let active = Recording::start(&live).unwrap();
    let mut completed = Recording::start(&live).unwrap();
    assert!(completed.preparation().run(|| false));
    live.tick(&[]);
    completed.check(0, live.state_hash());
    completed.finish(&live);
    let (send, receive) = mpsc::channel();
    let (reply, results) = mpsc::channel();
    send.send(SaveWork::Prepare(active.preparation())).unwrap();
    for request in [
        IoRequest::CompleteFilm(Box::new(completed)),
        IoRequest::Write {
            slot: "quick".into(),
            name: None,
            autosave: false,
            image: Box::new(live.capture_save().unwrap()),
            captured_at: Instant::now(),
            queued: Instant::now(),
        },
        IoRequest::Read(
            "quick".into(),
            live.engine().world().registry.clone(),
            false,
        ),
    ] {
        send.send(SaveWork::Request(request)).unwrap();
    }
    drop(send);
    run(storage, receive, reply);
    assert!(
        active.preparation().run(|| false),
        "must still hold the unprepared image"
    );
    let next = || match results.recv().unwrap() {
        Request::Save(SaveRequest::Completed(result)) => result,
        _ => panic!("unexpected worker reply"),
    };
    assert!(matches!(next(), IoResult::Notice(Notice::Rejected, _)));
    assert!(matches!(next(), IoResult::Written(_, _)));
    let IoResult::Loaded(loaded) = next() else {
        panic!("quick save was not restored")
    };
    assert!(matches!(loaded.mode, Mode::Playing(_)));
    assert_eq!(
        live.engine().state_hash(),
        loaded.runner.engine().state_hash()
    );
    assert!(results.recv().is_err());
    assert_eq!(
        fs::read_dir(directory.path())?.count(),
        2,
        "leaked temporary film"
    );
    Ok(())
}

#[test]
#[ignore = "real quick saves at opening, during compression, and after the worker settles"]
fn opening_quicksave_budget() -> Result<(), Box<dyn std::error::Error>> {
    use super::SaveWorker;
    use crate::saves::tests::{TempDirectory, recovery::game};
    use std::{sync::mpsc, thread, time::Duration};
    let directory = TempDirectory::new()?;
    let live = game();
    for round in 0..8 {
        for gap in [0, 5, 100] {
            for prepare in [round % 2 == 0, round % 2 != 0] {
                let (reply, results) = mpsc::channel();
                let worker = SaveWorker::start(directory.path().to_owned(), reply)?;
                let mode = Mode::playing(&live);
                assert!(matches!(mode, Mode::Playing(_)));
                if prepare {
                    worker.prepare(&mode);
                }
                thread::sleep(Duration::from_millis(gap));
                let captured_at = Instant::now();
                let image = Box::new(live.capture_save()?);
                assert!(worker.queue(IoRequest::Write {
                    slot: "quick".into(),
                    name: None,
                    autosave: false,
                    image,
                    captured_at,
                    queued: Instant::now(),
                }));
                let Request::Save(SaveRequest::Completed(IoResult::Written(_, times))) =
                    results.recv_timeout(Duration::from_secs(8))?
                else {
                    panic!("quick save failed");
                };
                let at = Instant::now();
                drop(worker);
                drop(mode);
                eprintln!(
                    "film_io round={round} gap_ms={gap} prepare={prepare} capture_us={} queued_us={} write_us={} close_us={}",
                    times.capture_us,
                    times.queued_us,
                    times.write_us,
                    at.elapsed().as_micros()
                );
            }
        }
    }
    Ok(())
}
