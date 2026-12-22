use std::{
    io, mem,
    sync::{Arc, PoisonError, atomic::Ordering},
    time::{Instant, SystemTime, UNIX_EPOCH},
};

use empire_contracts::generated::{DesktopHudNoticeKind as Notice, DesktopHudSaveSlot, SimCommand};

use super::{
    BattlefieldMap, HostRuntime, HostStopped, IoRequest, IoResult, LoadedMatch, NEXT_LOAD, Request,
    ReviewAction, SaveRequest, Session, SimRunner, TickClock,
    state::{ArchiveStatus, Mode, Previous, SuspendedControls, UNDO},
};

const BAD_CHECKPOINT: &str = "录像校验未通过，已停止回看";

impl HostRuntime {
    pub fn archive_revision(&self) -> u64 {
        self.archive_ui.revision()
    }

    pub fn archive_status(&self) -> ArchiveStatus {
        self.archive_ui.snapshot()
    }

    pub fn review_action(&self, action: ReviewAction) -> Result<(), HostStopped> {
        if self.lan.is_some() {
            return Err(HostStopped);
        }
        self.send(Request::Save(SaveRequest::Review(action)))
    }
}

impl<R: SimRunner> Session<R> {
    pub(super) fn review_request(&mut self, action: ReviewAction) {
        if matches!(action, ReviewAction::Cancel) {
            self.archive.cancel();
            return;
        }
        if self.archive.loading.is_some() {
            return;
        }
        if self.observing || self.saves.is_none() {
            self.archive_error("当前模式不支持复盘练习");
            return;
        }
        match action {
            // The film bar explicitly promises to return to the source match.
            ReviewAction::Undo => self.restore_previous(true),
            ReviewAction::Practice { slot } => self.read(slot, true),
            ReviewAction::Branch => {
                if self.archive.desync {
                    self.archive_error(BAD_CHECKPOINT);
                    return;
                }
                if !self.archive.mode.review() || self.ended {
                    self.archive_error("请先选取终局前的录像时刻");
                    return;
                }
                self.archive.mode = Mode::Practice;
                self.archive.complete(None);
                self.save_notice(Notice::SaveDone, "已转为练习 · 原对局保留".into());
            }
            ReviewAction::List | ReviewAction::Seek { .. } => {
                let Some(runner) = self.runner.save_engine() else {
                    self.archive_error("当前对局无法读取录像");
                    return;
                };
                let registry = Arc::clone(&runner.engine().world().registry);
                let cancel = self.archive.begin();
                let request = IoRequest::Film {
                    action,
                    registry,
                    cancel,
                    progress: self.archive.ui.clone(),
                };
                self.queue_save(request);
            }
            ReviewAction::Cancel => {}
        }
    }

    pub(super) fn read(&mut self, slot: String, practice: bool) {
        if self.archive.loading.is_some() {
            return;
        }
        if slot == UNDO {
            // The archive row names the exact point before the last load.
            self.restore_previous(false);
            return;
        }
        if self.saves.is_none() || self.observing {
            self.archive_error("当前模式无法读档");
            return;
        }
        let Some(current) = self.runner.save_engine() else {
            self.archive_error("当前对局无法读档");
            return;
        };
        let registry = Arc::clone(&current.engine().world().registry);
        self.archive.begin();
        self.queue_save(IoRequest::Read(slot, registry, practice));
    }

    pub(super) fn archive_error(&mut self, text: &str) {
        self.archive.complete(Some(text.into()));
        self.save_notice(Notice::Rejected, text.into());
    }

    pub(super) fn install(&mut self, loaded: Box<LoadedMatch>, resume: Option<SuspendedControls>) {
        if self
            .archive
            .loading
            .as_ref()
            .is_some_and(|flag| flag.load(Ordering::Acquire))
        {
            self.archive_error("已取消读取，当前对局未改变");
            return;
        }
        let LoadedMatch {
            mut runner,
            migrated,
            receipt,
            map,
            replay,
            name,
            mode,
        } = *loaded;
        let Some(current) = self.runner.save_engine() else {
            self.archive_error("当前对局无法切换进度");
            return;
        };
        let tick = runner.engine().world().tick;
        let checkpoint = runner.state_hash();
        // A live F8 can jump to another battlefield. Hold that clock at the
        // saved tick before publishing anything, not one UI frame later.
        // Compare map data, not the freshly deserialized Arc identity.
        let changed_map = current.engine().world().map != runner.engine().world().map;
        runner.continue_notice_ids_from(current);
        let review = mode.review();
        let practice = mode.practice();
        let undo = resume.is_some();
        let SuspendedControls {
            pending,
            speed,
            desync,
        } = resume.unwrap_or_else(|| SuspendedControls {
            pending: vec![],
            speed: self.clock.speed(),
            desync: false,
        });
        let line = if undo {
            "已返回切换前的进度".into()
        } else if review {
            "只读回看 · 原席视野".into()
        } else if practice {
            "练习分支 · 不改写原记录".into()
        } else if changed_map && !self.clock.is_paused() {
            format!("已读档 · {name} · 已暂停，点时钟左侧继续")
        } else {
            format!("已读档 · {name} · 可在读档中返回")
        };
        let line = if migrated {
            format!("旧档按当前规则续局 · {line}")
        } else {
            line
        };
        if desync {
            runner.push_notice(Notice::Rejected, BAD_CHECKPOINT.into());
        } else {
            runner.push_notice(Notice::SaveDone, line);
        }
        let old_runner = mem::replace(current, runner);
        let old_pending = mem::replace(&mut self.pending, pending);
        let old_mode = mem::replace(&mut self.archive.mode, mode);
        let old_replay = mem::replace(&mut self.replay, replay);
        // Seeking a second time in the same film must not discard the real
        // match behind it. Undo is one-way and never swaps the film back in.
        if !(undo || old_mode.review() && (review || practice)) {
            let world = old_runner.engine().world();
            let summary = DesktopHudSaveSlot {
                slot: UNDO.into(),
                name: if old_mode.practice() {
                    "切换前的练习"
                } else if old_mode.review() {
                    "切换前的回看"
                } else {
                    "切换前的进度"
                }
                .into(),
                saved_at: SystemTime::now()
                    .duration_since(UNIX_EPOCH)
                    .map_or(0, |age| age.as_millis() as u64),
                tick: world.tick,
                map_name: world.map.name.clone(),
                civs: world
                    .config
                    .players
                    .iter()
                    .map(|p| p.civ_id.clone())
                    .collect(),
                autosave: false,
            };
            self.archive.remember(Box::new(Previous {
                runner: old_runner,
                controls: SuspendedControls {
                    pending: old_pending,
                    speed: self.clock.speed(),
                    desync: self.archive.desync,
                },
                replay: old_replay,
                mode: old_mode,
                summary,
            }));
        }
        self.tick = tick;
        self.ended = self.runner.match_ended();
        // Always return at the precise suspended tick, even when leaving
        // accelerated footage or a running practice branch.
        let paused =
            changed_map || undo || self.clock.is_paused() || self.ended || review || practice;
        self.clock = TickClock::new(Instant::now(), speed, paused);
        self.views.set_clock(speed, paused);
        self.view_subscriber = None;
        self.archive.desync = desync;
        let generation = NEXT_LOAD.fetch_add(1, Ordering::Relaxed);
        self.views
            .reset(&self.runner, tick, checkpoint, generation, || {
                let mut map_slot = self
                    .loaded_map
                    .lock()
                    .unwrap_or_else(PoisonError::into_inner);
                *map_slot = Some(map);
                let receipt = if desync { "invalid" } else { receipt };
                self.archive.complete_with_load(
                    desync.then(|| BAD_CHECKPOINT.into()),
                    Some((generation, receipt, &self.event_generation)),
                );
            });
    }

    fn restore_previous(&mut self, return_to_match: bool) {
        let Some(previous) = self.archive.take_previous(return_to_match) else {
            self.archive_error("本局还没有可返回的进度");
            return;
        };
        let Previous {
            runner,
            controls,
            replay,
            mode,
            summary,
        } = *previous;
        let map = BattlefieldMap::from_opening(runner.engine().world());
        self.install(
            Box::new(LoadedMatch {
                runner,
                migrated: false,
                receipt: "return",
                replay,
                map,
                name: summary.name,
                mode,
            }),
            Some(controls),
        );
    }

    pub(in crate::runtime) fn archive_input(&mut self) -> Vec<SimCommand> {
        match &mut self.archive.mode {
            Mode::Review(tape) => return tape.input(self.tick).to_vec(),
            Mode::Playing(recording) => recording.orders(self.tick, &self.pending),
            _ => {}
        }
        mem::take(&mut self.pending)
    }

    pub(in crate::runtime) fn record_boundary(&mut self, tick: u32, hash: u32) -> bool {
        match &mut self.archive.mode {
            Mode::Playing(recording) => {
                recording.check(tick, hash);
                if self.ended
                    && let Some(runner) = self.runner.save_engine()
                {
                    recording.finish(runner);
                    if let Mode::Playing(completed) = mem::take(&mut self.archive.mode) {
                        self.queue_save(IoRequest::CompleteFilm(completed));
                    }
                }
            }
            Mode::Review(film) => {
                let end = self.tick >= film.end_tick;
                let checkpoint_failed = !film.agrees(tick, hash);
                let diverged = checkpoint_failed
                    || end
                        && self
                            .runner
                            .save_engine()
                            .is_none_or(|runner| !film.finished(runner));
                if diverged {
                    let message = film.disagreement(tick, !checkpoint_failed);
                    self.archive.desync = true;
                    self.archive_error(&message);
                }
                return end || diverged;
            }
            _ => {}
        }
        false
    }
}

pub(super) fn reject_restore(action: &str, error: io::Error) -> IoResult {
    let detail = super::failure_reason(error);
    IoResult::RestoreFailed(format!("{action}失败（{detail}）"))
}
