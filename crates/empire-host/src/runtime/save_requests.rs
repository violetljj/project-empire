use std::{
    io,
    path::PathBuf,
    sync::{
        Arc, PoisonError,
        atomic::Ordering,
        mpsc::{self, Receiver, Sender},
    },
    thread::{self, JoinHandle},
    time::Instant,
};

use empire_contracts::generated::{
    DesktopHudNoticeKind, DesktopHudSaveSlot, ReplayDocument, SIM_TPS,
};
use empire_sim::content::ContentRegistry;

use crate::{
    EngineRunner,
    battlefield::BattlefieldMap,
    clock::TickClock,
    engine_runner::SavedMatch,
    replay::{ReplayRecorder, SavedReplay},
    runner::SimRunner,
    saves::SaveStore,
};

use super::{HostRuntime, HostStopped, Request, Session};

const AUTOSAVE_INTERVAL: u32 = 5 * 60 * SIM_TPS;
const AUTOSAVE_SLOTS: [&str; 3] = ["auto-1", "auto-2", "auto-3"];

pub(super) enum SaveRequest {
    Configure(PathBuf),
    Write(String, Option<String>),
    Read(String),
    Delete(String),
    List,
    Export(String, Sender<io::Result<SavedReplay>>),
    Completed(IoResult),
}

enum IoRequest {
    Write {
        slot: String,
        name: Option<String>,
        autosave: bool,
        image: Box<SavedMatch>,
    },
    Read(String, Arc<ContentRegistry>),
    Delete(String),
    List,
    Export(String, Sender<io::Result<SavedReplay>>),
}

pub(super) enum IoResult {
    Notice(DesktopHudNoticeKind, String),
    List(Vec<DesktopHudSaveSlot>),
    Loaded(Box<LoadedMatch>),
}

pub(super) struct LoadedMatch {
    runner: EngineRunner,
    map: BattlefieldMap,
    replay: ReplayDocument,
    name: String,
}

pub(super) struct SaveWorker {
    send: Option<Sender<IoRequest>>,
    thread: Option<JoinHandle<()>>,
}

impl SaveWorker {
    fn start(directory: PathBuf, reply: Sender<Request>) -> io::Result<Self> {
        let (send, receive) = mpsc::channel();
        let thread = thread::Builder::new()
            .name("empire-save-io".into())
            .spawn(move || {
                let storage = SaveStore::new(directory);
                for job in receive {
                    if let Some(result) = perform(&storage, job) {
                        let _ = reply.send(Request::Save(SaveRequest::Completed(result)));
                    }
                }
            })?;
        Ok(Self {
            send: Some(send),
            thread: Some(thread),
        })
    }

    fn queue(&self, request: IoRequest) -> bool {
        self.send
            .as_ref()
            .is_some_and(|send| send.send(request).is_ok())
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

fn failed(action: &str, error: io::Error) -> IoResult {
    let detail = if error.kind() == io::ErrorKind::NotFound {
        "该槽位没有存档".into()
    } else {
        error.to_string()
    };
    IoResult::Notice(
        DesktopHudNoticeKind::Rejected,
        format!("{action}失败（{detail}）"),
    )
}

fn perform(storage: &SaveStore, job: IoRequest) -> Option<IoResult> {
    let result = match job {
        IoRequest::Write {
            slot,
            name,
            autosave,
            image,
        } => match storage.write(slot, name, autosave, &image) {
            Ok(header) => {
                let action = if autosave {
                    "已自动存档"
                } else {
                    "已存档"
                };
                IoResult::Notice(
                    DesktopHudNoticeKind::SaveDone,
                    format!("{action} · {}", header.name),
                )
            }
            Err(error) => failed("存档", error),
        },
        IoRequest::Read(slot, registry) => {
            let restore = || {
                let (header, image) = storage.read(&slot)?;
                let replay = image.engine.replay().clone();
                let runner = EngineRunner::from_save(registry, image).map_err(io::Error::other)?;
                let map = BattlefieldMap::from_opening(runner.engine().world());
                Ok(LoadedMatch {
                    runner,
                    map,
                    replay,
                    name: header.summary.name,
                })
            };
            match restore() {
                Ok(loaded) => IoResult::Loaded(Box::new(loaded)),
                Err(error) => failed("读档", error),
            }
        }
        IoRequest::Delete(slot) => match storage.delete(&slot) {
            Ok(()) => IoResult::Notice(DesktopHudNoticeKind::SaveDone, "已删除存档".into()),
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
                    Ok(worker) => self.saves = Some(worker),
                    Err(error) => self.save_result(failed("初始化存档目录", error)),
                }
            }
            SaveRequest::Write(slot, name) => self.capture(slot, name, false),
            SaveRequest::Read(slot) => {
                if let Some(runner) = self.runner.save_engine() {
                    let registry = Arc::clone(&runner.engine().world().registry);
                    self.queue_save(IoRequest::Read(slot, registry));
                } else {
                    self.save_notice(DesktopHudNoticeKind::Rejected, "当前对局无法读档".into());
                }
            }
            SaveRequest::Delete(slot) => self.queue_save(IoRequest::Delete(slot)),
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
        match runner.capture_save() {
            Ok(image) => self.queue_save(IoRequest::Write {
                slot,
                name,
                autosave,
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
            self.save_notice(DesktopHudNoticeKind::Rejected, "存档服务尚未就绪".into());
        }
    }

    fn save_result(&mut self, result: IoResult) {
        match result {
            IoResult::Notice(kind, text) => self.save_notice(kind, text),
            IoResult::List(slots) => {
                self.views.publish_saves(slots);
                let view = self.ensure_current_view();
                self.notify_view(view);
            }
            IoResult::Loaded(loaded) => {
                let LoadedMatch {
                    mut runner,
                    map,
                    replay,
                    name,
                } = *loaded;
                let Some(current) = self.runner.save_engine() else {
                    return;
                };
                let tick = runner.engine().world().tick;
                let checkpoint = runner.state_hash();
                runner.continue_notice_ids_from(current);
                runner.push_notice(DesktopHudNoticeKind::SaveDone, format!("已读档 · {name}"));
                *current = runner;
                self.tick = tick;
                self.ended = self.runner.match_ended();
                let (speed, paused) = (self.clock.speed(), self.clock.is_paused() || self.ended);
                self.clock = TickClock::new(Instant::now(), speed, paused);
                self.pending.clear();
                self.replay = ReplayRecorder::resume(replay);
                self.event_generation.fetch_add(1, Ordering::AcqRel);
                self.views.set_clock(speed, paused);
                self.views.reset(&self.runner, tick, checkpoint);
                self.view_subscriber = None;
                *self
                    .loaded_map
                    .lock()
                    .unwrap_or_else(PoisonError::into_inner) = Some(map);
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
