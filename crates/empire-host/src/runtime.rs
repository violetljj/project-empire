use std::{
    fmt, io, mem,
    sync::{
        Arc, Mutex, PoisonError,
        mpsc::{self, Receiver, RecvTimeoutError, Sender, SyncSender},
    },
    thread::{self, JoinHandle},
    time::Instant,
};

const HUD_VIEW_BACKLOG: usize = 16;

use empire_contracts::generated::{ReplayDocument, SimCommand, SimEvent};

use super::{
    clock::{SimSpeed, TickClock},
    replay::ReplayRecorder,
    runner::{SimRunner, WorldView},
    view::{ViewExchange, ViewSample, ViewWriter},
};

pub struct TickEvents {
    pub tick: u32,
    pub events: Vec<SimEvent>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct HostStopped;

impl fmt::Display for HostStopped {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("simulation thread has stopped")
    }
}

impl std::error::Error for HostStopped {}

enum Request {
    Command(SimCommand),
    Speed(SimSpeed),
    Pause(bool),
    Step,
    Replay(Sender<ReplayDocument>),
    SubscribeViews(SyncSender<Arc<WorldView>>),
    Shutdown,
}

/// Session service shared by the rendering, input, and HUD systems.
pub struct HostRuntime {
    requests: Sender<Request>,
    events: Mutex<Receiver<TickEvents>>,
    views: Arc<ViewExchange>,
    worker: Option<JoinHandle<()>>,
}

impl HostRuntime {
    pub fn spawn(
        runner: impl SimRunner,
        replay_header: ReplayDocument,
        speed: SimSpeed,
        paused: bool,
    ) -> io::Result<Self> {
        let mut initial = WorldView {
            state_hash: runner.state_hash(),
            ..WorldView::default()
        };
        runner.write_view(&mut initial);
        let (writer, views) = ViewWriter::new(initial);
        let (requests, inbox) = mpsc::channel();
        let (emit, events) = mpsc::channel();
        let worker = thread::Builder::new()
            .name("empire-simulation".into())
            .spawn(move || {
                let mut worker = Session {
                    runner,
                    clock: TickClock::new(Instant::now(), speed, paused),
                    views: writer,
                    replay: ReplayRecorder::new(replay_header),
                    emit,
                    view_subscriber: None,
                    pending: Vec::new(),
                    tick: 0,
                };
                worker.run(&inbox);
            })?;
        Ok(Self {
            requests,
            events: Mutex::new(events),
            views,
            worker: Some(worker),
        })
    }

    pub fn submit(&self, command: SimCommand) -> Result<(), HostStopped> {
        self.send(Request::Command(command))
    }

    pub fn set_speed(&self, speed: SimSpeed) -> Result<(), HostStopped> {
        self.send(Request::Speed(speed))
    }

    pub fn set_paused(&self, paused: bool) -> Result<(), HostStopped> {
        self.send(Request::Pause(paused))
    }

    /// Step a paused simulation. A running simulation already advances on its clock.
    pub fn step(&self) -> Result<(), HostStopped> {
        self.send(Request::Step)
    }

    pub fn sample_view(&self) -> ViewSample {
        self.views.sample(Instant::now())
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
        out.extend(
            self.events
                .lock()
                .unwrap_or_else(PoisonError::into_inner)
                .try_iter(),
        );
    }

    /// Receive the replay through a one-shot reply without blocking a render system.
    pub fn request_replay(&self) -> Result<Receiver<ReplayDocument>, HostStopped> {
        let (reply, replay) = mpsc::channel();
        self.send(Request::Replay(reply))?;
        Ok(replay)
    }

    fn send(&self, request: Request) -> Result<(), HostStopped> {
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
    emit: Sender<TickEvents>,
    view_subscriber: Option<SyncSender<Arc<WorldView>>>,
    pending: Vec<SimCommand>,
    tick: u32,
}

impl<R: SimRunner> Session<R> {
    fn run(&mut self, inbox: &Receiver<Request>) {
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

    fn handle(&mut self, request: Request) -> bool {
        match request {
            Request::Command(command) => self.pending.push(command),
            Request::Speed(speed) => {
                if self.clock.set_speed(Instant::now(), speed) {
                    self.views.hold();
                }
            }
            Request::Pause(paused) => {
                if self.clock.set_paused(Instant::now(), paused) {
                    self.views.hold();
                }
            }
            Request::Step if self.clock.is_paused() => self.advance(),
            Request::Step => {}
            Request::Replay(reply) => {
                let _ = reply.send(self.replay.snapshot());
            }
            Request::SubscribeViews(sender) => {
                self.view_subscriber = sender.try_send(self.views.current()).ok().map(|_| sender);
            }
            Request::Shutdown => return false,
        }
        true
    }

    fn advance(&mut self) {
        let commands = mem::take(&mut self.pending);
        self.runner.tick(&commands);
        let hash = self.runner.state_hash();
        let commands = self.runner.take_replay_commands(commands);
        let processed_tick = self.tick;
        self.replay.record(processed_tick, commands, hash);
        self.tick += 1;

        let view = self.views.publish(
            &self.runner,
            self.tick,
            hash,
            self.clock.interpolation_period(),
        );
        if let Some(subscriber) = &self.view_subscriber
            && subscriber.try_send(view).is_err()
        {
            self.view_subscriber = None;
        }
        let mut events = Vec::new();
        self.runner.take_events(&mut events);
        if !events.is_empty() {
            let _ = self.emit.send(TickEvents {
                tick: processed_tick,
                events,
            });
        }
    }
}
