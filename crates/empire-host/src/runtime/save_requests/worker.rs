use super::{
    BattlefieldMap, ContentRegistry, DesktopHudNoticeKind as Notice, EngineRunner, IoRequest,
    IoResult, LoadedMatch, ReplayRecorder, ReviewAction, SaveStore, SavedReplay, failed,
    review::reject_restore,
    state::{Mode, PRACTICE, SaveTimings, micros},
};
use crate::replay::review::Recording;
use std::{
    io,
    sync::{
        Arc,
        atomic::{AtomicBool, Ordering},
    },
    time::Instant,
};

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

pub(super) fn perform(storage: &SaveStore, job: IoRequest) -> Option<IoResult> {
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
