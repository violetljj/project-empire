mod review;
mod state;
mod worker;

pub(super) use state::{Archive, SharedArchive};
pub use state::{ArchiveStatus, ReviewAction};
use state::{Mode, PRACTICE, SaveTimings, UNDO};
use std::{
    io,
    path::PathBuf,
    sync::{
        Arc, PoisonError,
        atomic::{AtomicBool, AtomicU64},
        mpsc::{self, Receiver, Sender},
    },
    thread::{self, JoinHandle},
    time::Instant,
};

use empire_contracts::generated::{DesktopHudNoticeKind, DesktopHudSaveSlot, SIM_TPS};
use empire_sim::content::ContentRegistry;

use crate::{
    EngineRunner,
    battlefield::BattlefieldMap,
    clock::TickClock,
    engine_runner::SavedMatch,
    replay::{
        ReplayRecorder, SavedReplay,
        review::{Recording, ReviewInfo},
    },
    runner::SimRunner,
    saves::{SaveStore, UNAVAILABLE},
};

use super::{HostRuntime, HostStopped, Request, Session};
use worker::SaveWork;

const AUTOSAVE_INTERVAL: u32 = 5 * 60 * SIM_TPS;
const AUTOSAVE_SLOTS: [&str; 3] = ["auto-1", "auto-2", "auto-3"];
static NEXT_LOAD: AtomicU64 = AtomicU64::new(1);

pub(super) enum SaveRequest {
    Configure(PathBuf),
    Write(String, Option<String>),
    Read(String),
    Delete(String),
    List,
    Review(ReviewAction),
    Export(String, Sender<io::Result<SavedReplay>>),
    Completed(IoResult),
}

enum IoRequest {
    Write {
        slot: String,
        name: Option<String>,
        autosave: bool,
        image: Box<SavedMatch>,
        captured_at: Instant,
        queued: Instant,
    },
    Read(String, Arc<ContentRegistry>, bool),
    CompleteFilm(Box<Recording>),
    Film {
        action: ReviewAction,
        registry: Arc<ContentRegistry>,
        cancel: Arc<AtomicBool>,
        progress: state::SharedArchive,
    },
    Delete(String),
    List,
    Export(String, Sender<io::Result<SavedReplay>>),
}

pub(super) enum IoResult {
    Notice(DesktopHudNoticeKind, String),
    Written(String, SaveTimings),
    RestoreFailed(String),
    Film(ReviewInfo),
    List(Vec<DesktopHudSaveSlot>),
    Loaded(Box<LoadedMatch>),
}

pub(super) struct LoadedMatch {
    runner: EngineRunner,
    migrated: bool,
    // The first frame suppresses historical HUD notices. Identify this
    // particular hand-off separately, without echoing a player-supplied name.
    receipt: &'static str,
    map: BattlefieldMap,
    replay: ReplayRecorder,
    mode: Mode,
    name: String,
}

pub(super) struct SaveWorker {
    send: Option<Sender<SaveWork>>,
    thread: Option<JoinHandle<()>>,
}

impl SaveWorker {
    fn start(directory: PathBuf, reply: Sender<Request>) -> io::Result<Self> {
        let (send, receive) = mpsc::channel();
        let thread = thread::Builder::new()
            .name("empire-save-io".into())
            .spawn(move || worker::run(SaveStore::new(directory), receive, reply))?;
        Ok(Self {
            send: Some(send),
            thread: Some(thread),
        })
    }

    fn queue(&self, request: IoRequest) -> bool {
        self.send
            .as_ref()
            .is_some_and(|send| send.send(SaveWork::Request(request)).is_ok())
    }

    fn prepare(&self, mode: &Mode) {
        if let (Some(send), Mode::Playing(recording)) = (&self.send, mode) {
            let _ = send.send(SaveWork::Prepare(recording.preparation()));
        }
    }
}

impl Drop for SaveWorker {
    fn drop(&mut self) {
        self.send.take();
        if let Some(thread) = self.thread.take() {
            let _ = thread.join();
        }
    }
}

fn failure_reason(error: io::Error) -> String {
    match error.kind() {
        io::ErrorKind::NotFound => "该槽位没有存档，原文件可能已移动".into(),
        io::ErrorKind::PermissionDenied => "无法访问存档，请检查文件权限".into(),
        io::ErrorKind::ReadOnlyFilesystem => "存档位置只读，请恢复写入权限后重试".into(),
        io::ErrorKind::AlreadyExists
        | io::ErrorKind::NotADirectory
        | io::ErrorKind::IsADirectory => "存档路径有同名文件或目录，请先备份再改名".into(),
        io::ErrorKind::StorageFull | io::ErrorKind::QuotaExceeded => {
            "空间不足，原档已保留；腾出空间后重试".into()
        }
        io::ErrorKind::WriteZero | io::ErrorKind::FileTooLarge => {
            "写入不完整，原档已保留；请检查可用空间和文件大小限制".into()
        }
        io::ErrorKind::UnexpectedEof => "存档不完整，原件已保留".into(),
        _ if error.raw_os_error().is_some() => "文件暂时不可用，请检查占用和读写权限".into(),
        _ => {
            let text = error.to_string();
            if text.chars().any(|c| ('\u{4e00}'..='\u{9fff}').contains(&c))
                && !text.contains(['\\', '/'])
            {
                text
            } else {
                "文件损坏或暂时不可用，请换一份存档".into()
            }
        }
    }
}

fn failed(action: &str, error: io::Error) -> IoResult {
    let detail = if action == "存档" && error.kind() == io::ErrorKind::PermissionDenied {
        "文件只读或无写入权限，可尝试新建存档".into()
    } else {
        failure_reason(error)
    };
    IoResult::Notice(
        DesktopHudNoticeKind::Rejected,
        format!("{action}失败（{detail}）"),
    )
}

impl HostRuntime {
    pub fn set_save_directory(&self, directory: PathBuf) -> Result<(), HostStopped> {
        self.send(Request::Save(SaveRequest::Configure(directory)))
    }

    pub fn save_game(&self, slot: String, name: Option<String>) -> Result<(), HostStopped> {
        self.send(Request::Save(SaveRequest::Write(slot, name)))
    }

    pub fn load_game(&self, slot: String) -> Result<(), HostStopped> {
        self.send(Request::Save(SaveRequest::Read(slot)))
    }

    pub fn delete_save(&self, slot: String) -> Result<(), HostStopped> {
        self.send(Request::Save(SaveRequest::Delete(slot)))
    }

    pub fn list_saves(&self) -> Result<(), HostStopped> {
        self.send(Request::Save(SaveRequest::List))
    }

    pub fn request_saved_replay(
        &self,
        slot: String,
    ) -> Result<Receiver<io::Result<SavedReplay>>, HostStopped> {
        let (send, receive) = mpsc::channel();
        self.send(Request::Save(SaveRequest::Export(slot, send)))?;
        Ok(receive)
    }

    pub fn take_loaded_map(&self) -> Option<BattlefieldMap> {
        self.loaded_map
            .lock()
            .unwrap_or_else(PoisonError::into_inner)
            .take()
    }
}

impl<R: SimRunner> Session<R> {
    pub(super) fn save_request(&mut self, request: SaveRequest) {
        match request {
            SaveRequest::Configure(path) => {
                if self.observing || self.saves.is_some() {
                    return;
                }
                match SaveWorker::start(path, self.requests.clone()) {
                    Ok(worker) => {
                        if !self.ended
                            && let Some(runner) = self.runner.save_engine()
                        {
                            self.archive.mode = Mode::playing(runner);
                            worker.prepare(&self.archive.mode);
                        }
                        self.saves = Some(worker);
                    }
                    Err(error) => self.save_result(failed("初始化存档目录", error)),
                }
            }
            SaveRequest::Review(action) => self.review_request(action),
            SaveRequest::Write(slot, name) => {
                let key = slot.strip_prefix(PRACTICE).unwrap_or(&slot);
                if self.archive.mode.review()
                    || slot == UNDO
                    || AUTOSAVE_SLOTS.contains(&key)
                    || slot.starts_with(UNAVAILABLE)
                {
                    self.save_notice(DesktopHudNoticeKind::Rejected, "此处不能覆盖原记录".into());
                } else {
                    self.capture(slot, name, false);
                }
            }
            SaveRequest::Read(slot) => self.read(slot, false),
            SaveRequest::Delete(slot) => {
                if slot == UNDO
                    || self.archive.mode.review()
                    || slot.starts_with(UNAVAILABLE)
                    || self.archive.mode.practice() && !slot.starts_with(PRACTICE)
                {
                    self.save_notice(DesktopHudNoticeKind::Rejected, "此处不能删除原记录".into());
                } else {
                    self.queue_save(IoRequest::Delete(slot));
                }
            }
            SaveRequest::List => self.queue_save(IoRequest::List),
            SaveRequest::Export(slot, send) => {
                if let Some(worker) = &self.saves {
                    worker.queue(IoRequest::Export(slot, send));
                } else {
                    let _ = send.send(Err(io::Error::other("存档目录尚未初始化")));
                }
            }
            SaveRequest::Completed(result) => self.save_result(result),
        }
    }

    pub(super) fn autosave(&mut self) {
        if !self.ended
            && !self.archive.mode.review()
            && self.saves.is_some()
            && let Some(slot) = autosave_slot(self.tick)
        {
            self.capture(slot.into(), Some("自动存档".into()), true);
        }
    }

    fn capture(&mut self, slot: String, name: Option<String>, autosave: bool) {
        if self.saves.is_none() {
            self.save_notice(DesktopHudNoticeKind::Rejected, "存档目录尚未初始化".into());
            return;
        }
        let Some(runner) = self.runner.save_engine() else {
            self.save_notice(DesktopHudNoticeKind::Rejected, "当前对局无法存档".into());
            return;
        };
        let started = Instant::now();
        match runner.capture_save() {
            Ok(image) => self.queue_save(IoRequest::Write {
                slot: self.archive.mode.slot(slot),
                name,
                autosave,
                captured_at: started,
                queued: Instant::now(),
                image: Box::new(image),
            }),
            Err(error) => self.save_result(failed("存档", io::Error::other(error))),
        }
    }

    fn queue_save(&mut self, request: IoRequest) {
        if !self
            .saves
            .as_ref()
            .is_some_and(|worker| worker.queue(request))
        {
            self.archive_error("存档服务尚未就绪");
        }
    }

    fn save_result(&mut self, result: IoResult) {
        match result {
            IoResult::Notice(kind, text) => self.save_notice(kind, text),
            IoResult::Written(text, stats) => {
                self.archive.ui.update(|s| s.write = Some(stats));
                self.save_notice(DesktopHudNoticeKind::SaveDone, text);
            }
            IoResult::RestoreFailed(text) => self.archive_error(&text),
            IoResult::Film(info) => {
                self.archive.ui.update(|s| s.recent = Some(info));
                self.archive.complete(None);
            }
            IoResult::List(mut slots) => {
                if let Some(previous) = &self.archive.previous {
                    slots.insert(0, previous.summary.clone());
                }
                self.views.publish_saves(slots);
                let view = self.ensure_current_view();
                self.notify_view(view);
            }
            IoResult::Loaded(loaded) => {
                self.install(loaded, None);
                if let Some(worker) = &self.saves {
                    worker.prepare(&self.archive.mode);
                }
            }
        }
    }

    fn save_notice(&mut self, kind: DesktopHudNoticeKind, text: String) {
        if let Some(runner) = self.runner.save_engine() {
            let notices = runner.push_notice(kind, text);
            let view = if self.views.is_current_at(self.tick) {
                self.views.publish_notices(notices)
            } else {
                self.ensure_current_view()
            };
            self.notify_view(view);
        }
    }
}

fn autosave_slot(tick: u32) -> Option<&'static str> {
    (tick != 0 && tick.is_multiple_of(AUTOSAVE_INTERVAL)).then(|| {
        AUTOSAVE_SLOTS[(tick as usize / AUTOSAVE_INTERVAL as usize - 1) % AUTOSAVE_SLOTS.len()]
    })
}

#[cfg(test)]
#[test]
fn automatic_saves_use_three_slots_on_exact_boundaries() {
    assert_eq!(autosave_slot(0), None);
    assert_eq!(autosave_slot(AUTOSAVE_INTERVAL - 1), None);
    assert_eq!(autosave_slot(AUTOSAVE_INTERVAL), Some("auto-1"));
    assert_eq!(autosave_slot(AUTOSAVE_INTERVAL * 2), Some("auto-2"));
    assert_eq!(autosave_slot(AUTOSAVE_INTERVAL * 3), Some("auto-3"));
    assert_eq!(autosave_slot(AUTOSAVE_INTERVAL * 4), Some("auto-1"));
}

#[test]
fn save_errors_explain_recovery_without_system_paths_or_os_codes() {
    use io::ErrorKind;
    for (kind, advice) in [
        (ErrorKind::AlreadyExists, "同名文件"),
        (ErrorKind::NotADirectory, "同名文件"),
        (ErrorKind::StorageFull, "原档已保留"),
        (ErrorKind::QuotaExceeded, "原档已保留"),
        (ErrorKind::WriteZero, "写入不完整"),
        (ErrorKind::PermissionDenied, "新建存档"),
    ] {
        let error = io::Error::new(kind, "个人路径/不可外显 (os error 183)");
        let IoResult::Notice(DesktopHudNoticeKind::Rejected, line) = failed("存档", error) else {
            panic!("save failure was not reported");
        };
        assert!(line.contains(advice) && !line.contains("不可外显") && !line.contains("os error"));
    }
}
