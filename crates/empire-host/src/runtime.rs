use std::{
    fmt, io,
    sync::{
        Arc, Mutex, PoisonError,
        atomic::{AtomicU64, Ordering},
        mpsc::{self, Receiver, RecvTimeoutError, Sender, SyncSender},
    },
    thread::{self, JoinHandle},
    time::Instant,
};

mod save_requests;
pub use save_requests::{ArchiveStatus, ReviewAction};
use save_requests::{Archive, SaveRequest, SaveWorker, SharedArchive};

const HUD_VIEW_BACKLOG: usize = 16;
const EVENT_BACKLOG: usize = 256;

#[derive(serde::Serialize, serde::Deserialize)]
pub enum NextSession {
    Lobby,
    Rematch(crate::skeleton_match::Rematch),
    Chapter(String),
}

use empire_contracts::generated::{NetHudFields, ReplayDocument, SimCommand, SimEvent};

use super::{
    battlefield::BattlefieldMap,
    clock::{SimSpeed, TickClock},
    network::{LanReplay, LanStatus, SharedLanStatus},
    replay::ReplayRecorder,
    runner::{SimRunner, WorldView},
    view::{ViewExchange, ViewSample, ViewWriter},
};

pub struct TickEvents {
    pub tick: u32,
    pub events: Vec<SimEvent>,
}

/// Presentation must not block the authoritative tick loop if the consumer stalls.
pub(super) struct EventWriter {
    sender: SyncSender<(u64, TickEvents)>,
    reported_full: bool,
}

impl EventWriter {
    pub(super) fn send(&mut self, generation: u64, events: TickEvents) {
        match self.sender.try_send((generation, events)) {
            Ok(()) => self.reported_full = false,
            Err(mpsc::TrySendError::Full(_)) if !self.reported_full => {
                self.reported_full = true;
                eprintln!(
                    "[empire-host] presentation event backlog full; dropping new events until the reader catches up"
                );
            }
            Err(mpsc::TrySendError::Full(_) | mpsc::TrySendError::Disconnected(_)) => {}
        }
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct HostStopped;

impl fmt::Display for HostStopped {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("simulation thread has stopped")
    }
}

impl std::error::Error for HostStopped {}

pub(super) enum Request {
    Command(SimCommand, Option<Instant>),
    TeamSignal(super::network::TeamSignal),
    EndCoRule,
    Speed(SimSpeed),
    Pause(bool),
    TogglePause,
    AdjustSpeed(bool),
    Step,
    Replay(Sender<ReplayDocument>),
    LanReplay(Sender<Option<LanReplay>>),
    SubscribeViews(SyncSender<Arc<WorldView>>),
    #[allow(
        private_interfaces,
        reason = "Only the local runtime owns save requests"
    )]
    Save(SaveRequest),
    Shutdown,
}

pub(super) trait SessionDriver: Send + 'static {
    fn run(self, inbox: Receiver<Request>);
}

pub(super) struct SessionChannels {
    archive_ui: SharedArchive,
    pub(super) views: ViewWriter,
    pub(super) emit: EventWriter,
    event_generation: Arc<AtomicU64>,
    loaded_map: Arc<Mutex<Option<BattlefieldMap>>>,
    requests: Sender<Request>,
}

/// Session service shared by the rendering, input, and HUD systems.
pub struct HostRuntime {
    archive_ui: SharedArchive,
    lobby_requested: Mutex<Option<NextSession>>,
    requests: Sender<Request>,
    events: Mutex<Receiver<(u64, TickEvents)>>,
    views: Arc<ViewExchange>,
    lan: Option<SharedLanStatus>,
    worker: Option<JoinHandle<()>>,
    event_generation: Arc<AtomicU64>,
    loaded_map: Arc<Mutex<Option<BattlefieldMap>>>,
}

impl HostRuntime {
    pub fn spawn(
        runner: impl SimRunner,
        replay_header: ReplayDocument,
        speed: SimSpeed,
        paused: bool,
    ) -> io::Result<Self> {
        Self::spawn_engine(runner, replay_header, speed, paused, false)
    }

    pub(super) fn spawn_engine(
        runner: impl SimRunner,
        replay_header: ReplayDocument,
        speed: SimSpeed,
        paused: bool,
        observing: bool,
    ) -> io::Result<Self> {
        let freeze_at = std::env::var_os("EMPIRE_FREEZE_AT")
            .map(|value| {
                value
                    .to_str()
                    .and_then(|text| text.parse::<u32>().ok())
                    .ok_or_else(|| {
                        io::Error::new(
                            io::ErrorKind::InvalidInput,
                            "EMPIRE_FREEZE_AT must be a non-negative 32-bit integer",
                        )
                    })
            })
            .transpose()?;
        Self::spawn_until(runner, replay_header, speed, paused, freeze_at, observing)
    }

    fn spawn_until(
        runner: impl SimRunner,
        replay_header: ReplayDocument,
        speed: SimSpeed,
        paused: bool,
        freeze_at: Option<u32>,
        observing: bool,
    ) -> io::Result<Self> {
        Self::spawn_at(
            runner,
            replay_header,
            speed,
            paused,
            freeze_at,
            observing,
            0,
        )
    }

    pub(super) fn spawn_at(
        runner: impl SimRunner,
        replay_header: ReplayDocument,
        speed: SimSpeed,
        paused: bool,
        freeze_at: Option<u32>,
        observing: bool,
        tick: u32,
    ) -> io::Result<Self> {
        let ended = tick > 0 && runner.match_ended();
        let mut initial = WorldView {
            tick,
            state_hash: runner.state_hash(),
            speed,
            paused: paused || freeze_at == Some(0),
            observing,
            ..WorldView::default()
        };
        runner.write_view(&mut initial);
        Self::spawn_session("empire-simulation", initial, None, move |channels| {
            let worker = Session {
                runner,
                clock: TickClock::new(Instant::now(), speed, paused || freeze_at == Some(0)),
                views: channels.views,
                replay: if tick == 0 {
                    ReplayRecorder::new(replay_header)
                } else {
                    ReplayRecorder::resume(replay_header)
                },
                emit: channels.emit,
                view_subscriber: None,
                pending: Vec::new(),
                tick,
                freeze_at,
                observing,
                ended,
                event_generation: channels.event_generation,
                loaded_map: channels.loaded_map,
                requests: channels.requests,
                saves: None,
                archive: Archive::new(channels.archive_ui),
            };
            if freeze_at == Some(0) {
                // ViewWriter::new has already published the opening boundary.
                println!(
                    "EMPIRE_FROZEN tick=0 checkpoint_hash={}",
                    worker.views.current().state_hash
                );
            }
            worker
        })
    }

    pub(super) fn spawn_session<D: SessionDriver>(
        name: &str,
        initial: WorldView,
        lan: Option<SharedLanStatus>,
        build: impl FnOnce(SessionChannels) -> D + Send + 'static,
    ) -> io::Result<Self> {
        let (writer, views) = ViewWriter::new(initial);
        let (requests, inbox) = mpsc::channel();
        let (sender, events) = mpsc::sync_channel(EVENT_BACKLOG);
        let emit = EventWriter {
            sender,
            reported_full: false,
        };
        let event_generation = Arc::new(AtomicU64::new(0));
        let loaded_map = Arc::new(Mutex::new(None));
        let archive_ui = SharedArchive::default();
        let channels = SessionChannels {
            archive_ui: archive_ui.clone(),
            views: writer,
            emit,
            event_generation: Arc::clone(&event_generation),
            loaded_map: Arc::clone(&loaded_map),
            requests: requests.clone(),
        };
        let worker = thread::Builder::new()
            .name(name.into())
            .spawn(move || build(channels).run(inbox))?;
        Ok(Self {
            archive_ui,
            lobby_requested: Mutex::default(),
            requests,
            events: Mutex::new(events),
            views,
            lan,
            worker: Some(worker),
            event_generation,
            loaded_map,
        })
    }

    pub fn submit(&self, command: SimCommand) -> Result<(), HostStopped> {
        if let SimCommand::Resign { player_id, .. } = &command
            && self.lan.as_ref().is_some_and(|lan| !lan.can_resign(*player_id))
        {
            return Err(HostStopped);
        }
        if self.archive_ui.reviewing() {
            return Err(HostStopped);
        }
        self.send(Request::Command(
            command,
            self.lan.as_ref().map(|_| Instant::now()),
        ))
    }

    pub fn send_team_signal(&self, signal: super::network::TeamSignal) -> Result<(), HostStopped> {
        self.lan.as_ref().ok_or(HostStopped)?;
        self.send(Request::TeamSignal(signal))
    }

    pub fn end_co_rule(&self) -> Result<(), HostStopped> {
        self.lan.as_ref().ok_or(HostStopped)?;
        self.send(Request::EndCoRule)
    }

    pub fn lan_hud_painted(&self, confirmed: u64) {
        if let Some(status) = &self.lan {
            status.painted(confirmed);
        }
    }

    pub fn set_speed(&self, speed: SimSpeed) -> Result<(), HostStopped> {
        self.send(Request::Speed(speed))
    }

    pub fn set_paused(&self, paused: bool) -> Result<(), HostStopped> {
        self.send(Request::Pause(paused))
    }

    pub fn toggle_pause(&self) -> Result<(), HostStopped> {
        self.send(Request::TogglePause)
    }

    pub(crate) fn request_lobby(&self) -> bool {
        if self.sample_view().current.outcome.is_none() {
            return false;
        }
        self.leave_for_lobby();
        true
    }

    pub(crate) fn leave_for_lobby(&self) {
        self.lobby_requested.lock().unwrap_or_else(PoisonError::into_inner)
            .get_or_insert(NextSession::Lobby);
    }

    pub(crate) fn request_rematch(&self, mode: &str) -> bool {
        let frame = self.sample_view().current;
        if self.lan.is_some() || frame.observing || frame.outcome.is_none() {
            return false;
        }
        let Some(next) = (match mode {
            "chapter" => frame.trial.as_ref().map(|t| NextSession::Chapter(t.id.clone())),
            _ => frame.rematch.as_ref()
                .and_then(|s| s.choose(mode, &frame.civilization_defs))
                .map(NextSession::Rematch),
        }) else {
            return false;
        };
        self.lobby_requested.lock().unwrap_or_else(PoisonError::into_inner)
            .get_or_insert(next);
        true
    }

    pub fn take_next_session(&self) -> Option<NextSession> {
        self.lobby_requested.lock().unwrap_or_else(PoisonError::into_inner).take()
    }

    pub fn take_lobby_request(&self) -> bool {
        self.take_next_session().is_some()
    }

    pub fn adjust_speed(&self, faster: bool) -> Result<(), HostStopped> {
        self.send(Request::AdjustSpeed(faster))
    }

    /// Step a paused simulation. A running simulation already advances on its clock.
    pub fn step(&self) -> Result<(), HostStopped> {
        self.send(Request::Step)
    }

    pub fn sample_view(&self) -> ViewSample {
        self.views.sample(Instant::now())
    }

    /// Read the load boundary and both views from the same publication.
    /// A background load must never pair a prior frame with a new generation.
    pub fn sample_with_generation(&self) -> (u64, ViewSample) {
        self.views.sample_with_generation(Instant::now())
    }

    /// Process-local successful load boundary. Neither simulation time nor a
    /// saved value: even reloading the exact same tick invalidates UI state.
    pub fn load_generation(&self) -> u64 {
        self.event_generation.load(Ordering::Acquire)
    }

    /// Subscribe the HUD to one publication per tick, with the current boundary first.
    /// A window stall that fills the queue disconnects it. The HUD can drain the
    /// retained ticks and subscribe again to receive the current boundary.
    pub fn subscribe_views(&self) -> Result<Receiver<Arc<WorldView>>, HostStopped> {
        let (send, receive) = mpsc::sync_channel(HUD_VIEW_BACKLOG);
        self.send(Request::SubscribeViews(send))?;
        Ok(receive)
    }

    pub fn drain_events(&self, out: &mut Vec<TickEvents>) {
        let generation = self.event_generation.load(Ordering::Acquire);
        out.extend(
            self.events
                .lock()
                .unwrap_or_else(PoisonError::into_inner)
                .try_iter()
                .filter_map(|(epoch, tick)| (epoch == generation).then_some(tick)),
        );
    }

    /// Receive the replay through a one-shot reply without blocking a render system.
    pub fn request_replay(&self) -> Result<Receiver<ReplayDocument>, HostStopped> {
        let (reply, replay) = mpsc::channel();
        self.send(Request::Replay(reply))?;
        Ok(replay)
    }

    pub fn lan_status(&self) -> Option<LanStatus> {
        self.lan.as_ref().map(SharedLanStatus::snapshot)
    }

    /// Fast change check for the HUD. Never clone a whole room per rendered frame.
    pub fn lan_revision(&self) -> Option<u64> {
        self.lan.as_ref().map(SharedLanStatus::revision)
    }

    pub fn network_hud(&self) -> NetHudFields {
        NetHudFields {
            co_rule: self.lan_status().and_then(|status| status.co_rule()),
        }
    }

    /// The desktop replay plus the relay's original bundles and their author IDs.
    pub fn request_lan_replay(&self) -> Result<Receiver<Option<LanReplay>>, HostStopped> {
        let (reply, replay) = mpsc::channel();
        self.send(Request::LanReplay(reply))?;
        Ok(replay)
    }

    fn send(&self, request: Request) -> Result<(), HostStopped> {
        // A reconnect may spend seconds replaying history inside a single pump.
        // Do not enqueue input against the stale view for execution after recovery.
        if let Some(status) = &self.lan
            && matches!(
                request,
                Request::Command(..)
                    | Request::TeamSignal(_)
                    | Request::EndCoRule
                    | Request::Pause(_)
                    | Request::TogglePause
                    | Request::Speed(_)
                    | Request::AdjustSpeed(_)
            )
            && !status.online()
        {
            return Err(HostStopped);
        }
        self.requests.send(request).map_err(|_| HostStopped)
    }
}

impl Drop for HostRuntime {
    fn drop(&mut self) {
        let _ = self.requests.send(Request::Shutdown);
        if let Some(worker) = self.worker.take() {
            let _ = worker.join();
        }
    }
}

struct Session<R> {
    runner: R,
    clock: TickClock,
    views: ViewWriter,
    replay: ReplayRecorder,
    emit: EventWriter,
    view_subscriber: Option<SyncSender<Arc<WorldView>>>,
    pending: Vec<SimCommand>,
    tick: u32,
    freeze_at: Option<u32>,
    observing: bool,
    ended: bool,
    event_generation: Arc<AtomicU64>,
    loaded_map: Arc<Mutex<Option<BattlefieldMap>>>,
    requests: Sender<Request>,
    saves: Option<SaveWorker>,
    archive: Archive,
}

impl<R: SimRunner> SessionDriver for Session<R> {
    fn run(mut self, inbox: Receiver<Request>) {
        let mut ticks_in_burst = 0_u8;
        loop {
            // Drain between ticks too, so commands published while catching up go into the
            // next not-yet-started tick.
            while let Ok(request) = inbox.try_recv() {
                if !self.handle(request) {
                    return;
                }
            }
            let now = Instant::now();
            if self.clock.claim_tick(now, ticks_in_burst) {
                self.advance();
                ticks_in_burst += 1;
                continue;
            }

            ticks_in_burst = 0;
            let request = match self.clock.wait(now) {
                Some(wait) => match inbox.recv_timeout(wait) {
                    Ok(request) => request,
                    Err(RecvTimeoutError::Timeout) => continue,
                    Err(RecvTimeoutError::Disconnected) => return,
                },
                None => match inbox.recv() {
                    Ok(request) => request,
                    Err(_) => return,
                },
            };
            if !self.handle(request) {
                return;
            }
        }
    }
}

impl<R: SimRunner> Session<R> {
    fn handle(&mut self, request: Request) -> bool {
        match request {
            Request::Command(command, _) if !self.observing && !self.ended && !self.archive.mode.review() => {
                self.pending.push(command)
            }
            Request::Command(..) | Request::TeamSignal(_) | Request::EndCoRule => {}
            Request::TogglePause => return self.handle(Request::Pause(!self.clock.is_paused())),
            Request::AdjustSpeed(faster) => {
                let current = self.clock.speed();
                return self.handle(Request::Speed(if faster {
                    current.faster()
                } else {
                    current.slower()
                }));
            }
            Request::Speed(speed) => {
                if self.clock.set_speed(Instant::now(), speed) {
                    self.publish_clock_change();
                }
            }
            Request::Pause(paused) => {
                if !self.ended && !self.archive.blocked(self.tick) && self.clock.set_paused(Instant::now(), paused) {
                    self.publish_clock_change();
                }
            }
            Request::Step if self.clock.is_paused() && !self.ended && !self.archive.blocked(self.tick) => self.advance(),
            Request::Step => {}
            Request::Replay(reply) => {
                let _ = reply.send(self.replay.snapshot());
            }
            Request::LanReplay(reply) => {
                let _ = reply.send(None);
            }
            Request::SubscribeViews(sender) => {
                let current = self.ensure_current_view();
                self.view_subscriber = sender.try_send(current).ok().map(|_| sender);
            }
            Request::Save(request) => self.save_request(request),
            Request::Shutdown => {
                self.archive.cancel();
                return false;
            }
        }
        true
    }

    fn publish_clock_change(&mut self) {
        self.views
            .set_clock(self.clock.speed(), self.clock.is_paused());
        let view = if self.views.is_current_at(self.tick) {
            self.views.publish_clock_change()
        } else {
            self.views
                .publish(&self.runner, self.tick, self.runner.state_hash(), None)
        };
        self.notify_view(view);
    }

    fn ensure_current_view(&mut self) -> Arc<WorldView> {
        if self.views.is_current_at(self.tick) {
            self.views.current()
        } else {
            self.views.publish(
                &self.runner,
                self.tick,
                self.runner.state_hash(),
                self.clock.interpolation_period(),
            )
        }
    }

    fn notify_view(&mut self, view: Arc<WorldView>) {
        if let Some(subscriber) = &self.view_subscriber
            && subscriber.try_send(view).is_err()
        {
            self.view_subscriber = None;
        }
    }

    fn advance(&mut self) {
        let commands = self.archive_input();
        self.runner.tick(&commands);
        let hash = self.runner.state_hash();
        let commands = self.runner.take_replay_commands(commands);
        let processed_tick = self.tick;
        self.replay.record(processed_tick, commands, hash);
        self.tick += 1;

        let freeze = self.freeze_at == Some(self.tick);
        self.ended = self.runner.match_ended();
        let clip_end = self.record_boundary(processed_tick, hash);
        if freeze || self.ended || clip_end {
            // Even in a catch-up burst, publish the exact boundary with interpolation held.
            self.clock.set_paused(Instant::now(), true);
            self.views.set_clock(self.clock.speed(), true);
        }
        if self
            .views
            .needs_tick(freeze || self.ended || clip_end || self.view_subscriber.is_some())
        {
            let view = self.views.publish(
                &self.runner,
                self.tick,
                hash,
                self.clock.interpolation_period(),
            );
            self.notify_view(view);
        }
        if freeze {
            println!("EMPIRE_FROZEN tick={} checkpoint_hash={hash}", self.tick);
        }
        let mut events = Vec::new();
        self.runner.take_events(&mut events);
        if !events.is_empty() {
            let generation = self.event_generation.load(Ordering::Relaxed);
            self.emit.send(
                generation,
                TickEvents {
                    tick: processed_tick,
                    events,
                },
            );
        }
        self.autosave();
    }
}

#[cfg(test)]
mod tests {
    use std::time::Duration;

    use super::*;
    use crate::fake::FakeSim;

    // Make the first tick take five clock periods so that tick 2 falls inside a catch-up burst.
    struct SlowOpening(bool);
    impl SimRunner for SlowOpening {
        fn tick(&mut self, _: &[SimCommand]) {
            if !self.0 {
                self.0 = true;
                thread::sleep(SimSpeed::Octuple.period() * 5);
            }
        }
        fn write_view(&self, _: &mut WorldView) {}
        fn take_events(&mut self, _: &mut Vec<SimEvent>) {}
        fn state_hash(&self) -> u32 {
            0
        }
    }

    #[test]
    fn freeze_publishes_zero_or_the_exact_catch_up_boundary_and_allows_manual_step() {
        for boundary in [0, 2] {
            let replay = FakeSim::new(10).replay_header();
            let host = HostRuntime::spawn_until(
                SlowOpening(false),
                replay,
                SimSpeed::Octuple,
                false,
                Some(boundary),
                false,
            )
            .expect("start review session");
            let views = host.subscribe_views().unwrap();
            loop {
                let tick = views.recv_timeout(Duration::from_secs(2)).unwrap().tick;
                assert!(tick <= boundary);
                if tick == boundary {
                    break;
                }
            }
            assert!(matches!(
                views.recv_timeout(SimSpeed::Octuple.period() * 4),
                Err(RecvTimeoutError::Timeout)
            ));
            assert_eq!(host.sample_view().alpha, 1.0);
            host.step().unwrap();
            assert_eq!(
                views.recv_timeout(Duration::from_secs(2)).unwrap().tick,
                boundary + 1
            );
        }
    }
    #[test]
    fn audit_ii_p2_presentation_backlog_is_bounded_and_resumes_after_draining() {
        let (sender, receiver) = mpsc::sync_channel(1);
        let mut writer = EventWriter {
            sender,
            reported_full: false,
        };
        let batch = |tick| TickEvents {
            tick,
            events: vec![SimEvent::TreatyEnded { tick }],
        };
        writer.send(0, batch(1));
        writer.send(0, batch(2));
        assert!(writer.reported_full);
        assert_eq!(receiver.try_recv().unwrap().1.tick, 1);
        assert!(receiver.try_recv().is_err());
        writer.send(0, batch(3));
        assert!(!writer.reported_full);
        assert_eq!(receiver.try_recv().unwrap().1.tick, 3);
    }
}
