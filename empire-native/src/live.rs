use crate::{renderer::Renderer, scene::LiveSnapshot};
#[path = "live_clock.rs"]
mod live_clock;
use anyhow::{bail, ensure, Context, Result};
use live_clock::TickClock;
use serde::Deserialize;
use serde_json::{json, Value};
use std::{
    io::{BufRead, BufReader},
    path::Path,
    process::{Child, Command, Stdio},
    sync::mpsc::{self, Receiver},
    thread::{self, JoinHandle},
    time::{Duration, Instant},
};

pub const TPS: u32 = 20;

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct Packet {
    #[serde(rename = "type")]
    kind: String,
    tick: u32,
    state_hash: u32,
    world_entities: usize,
    ai_decisions: Vec<u64>,
    ai_commands: Vec<u64>,
    step_ms: f64,
    sim_ms: f64,
    snapshot: LiveSnapshot,
    finished: bool,
    result: Option<Value>,
    seats: Option<Value>,
    revision: Option<String>,
    replay_sha256: Option<String>,
}

struct Host {
    process: Child,
    clock: TickClock,
    packets: Receiver<Result<Packet>>,
    reader: Option<JoinHandle<()>>,
}

impl Host {
    fn launch(dir: &Path, start_tick: u32) -> Result<Self> {
        let dir = dir
            .canonicalize()
            .with_context(|| format!("locate runtime {}", dir.display()))?;
        let mut command = Command::new(dir.join("node.exe"));
        command
            .arg("host.mjs")
            .args(["--start-tick", &start_tick.to_string()])
            .current_dir(&dir)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::inherit());
        #[cfg(windows)]
        {
            use std::os::windows::process::CommandExt;
            command.creation_flags(0x08000000); // CREATE_NO_WINDOW for the simulation worker.
        }
        let mut process = command.spawn().context("start bundled simulation host")?;
        let stdin = process.stdin.take().unwrap();
        let output = process.stdout.take().unwrap();
        let (tx, packets) = mpsc::channel();
        let reader = thread::spawn(move || {
            for line in BufReader::new(output).lines() {
                let packet = line.map_err(anyhow::Error::from).and_then(|line| {
                    serde_json::from_str(&line).with_context(|| {
                        format!(
                            "invalid simulation message: {}",
                            line.chars().take(150).collect::<String>()
                        )
                    })
                });
                let failed = packet.is_err();
                if tx.send(packet).is_err() || failed {
                    break;
                }
            }
        });
        Ok(Self {
            process,
            clock: TickClock::new(stdin, start_tick),
            packets,
            reader: Some(reader),
        })
    }

    fn wait(&self) -> Result<Packet> {
        self.packets
            .recv_timeout(Duration::from_secs(180))
            .context("simulation host exited or stopped responding")?
    }
}

impl Drop for Host {
    fn drop(&mut self) {
        let _ = self.process.kill();
        let _ = self.process.wait();
        if let Some(reader) = self.reader.take() {
            let _ = reader.join();
        }
    }
}

pub struct LiveGame {
    host: Host,
    ready: Packet,
    pub tick: u32,
    paced: bool,
    latest_hash: u32,
    finished: bool,
    result: Option<Value>,
    // Only benchmarks retain the deltas needed to reconstruct the two screenshot poses.
    capture: bool,
    turn_tick: u32,
    turn_history: Vec<LiveSnapshot>,
    epoch: Option<Instant>,
    ticks: Vec<Value>,
    max_lag: u32,
    tick_at_deadline: Option<u32>,
}

impl LiveGame {
    pub fn open(dir: &Path, start: u32, capture: bool, camera_duration: f32) -> Result<Self> {
        let host = Host::launch(dir, start)?;
        let ready = host.wait()?;
        ensure!(
            ready.kind == "ready" && ready.tick == start,
            "incorrect initial simulation tick {}",
            ready.tick
        );
        ensure!(
            ready.seats.as_ref().and_then(Value::as_array).map(Vec::len) == Some(6),
            "expected six historical seats"
        );
        Ok(Self {
            host,
            tick: start,
            paced: false,
            latest_hash: ready.state_hash,
            finished: ready.finished,
            result: ready.result.clone(),
            ready,
            capture,
            turn_tick: start + (camera_duration * 0.5 * TPS as f32).round() as u32,
            turn_history: Vec::new(),
            epoch: None,
            ticks: Vec::new(),
            max_lag: 0,
            tick_at_deadline: None,
        })
    }

    pub fn start_tick(&self) -> u32 {
        self.ready.tick
    }
    pub fn state_hash(&self) -> u32 {
        self.latest_hash
    }

    pub fn origin(&self) -> Value {
        json!({"startTick":self.ready.tick,"startHash":self.ready.state_hash,
            "revision":self.ready.revision,"replaySha256":self.ready.replay_sha256,"seats":self.ready.seats,
            "worldEntitiesAtStart":self.ready.world_entities,"aiDecisionsAtStart":self.ready.ai_decisions,
            "aiCommandsAtStart":self.ready.ai_commands,"targetTps":TPS})
    }

    pub fn show_origin(&self, renderer: &mut Renderer) -> Result<()> {
        renderer.apply_live(&self.ready.snapshot, true)
    }

    pub fn run_clock(&mut self, now: Instant, since_start: Duration, limit: u32) -> Result<()> {
        if !self.paced && !self.finished {
            let epoch = now - since_start;
            self.host.clock.run(epoch, self.start_tick(), limit)?;
            self.epoch.get_or_insert(epoch);
            self.paced = true;
        }
        Ok(())
    }

    pub fn pause_clock(&mut self) {
        self.host.clock.pause();
        self.paced = false;
    }

    pub fn step_to(&mut self, renderer: &mut Renderer, target: u32, wait: bool) -> Result<()> {
        let epoch = *self.epoch.get_or_insert_with(Instant::now);
        loop {
            // Bound queued work while retaining every tick and every render delta under load.
            let next = target.min(self.tick.saturating_add(4));
            if self.tick >= target || self.finished {
                return Ok(());
            }
            if wait {
                self.host.clock.request(next)?;
            }
            let packet = if wait {
                self.host.wait()?
            } else {
                match self.host.packets.try_recv() {
                    Ok(packet) => packet?,
                    Err(mpsc::TryRecvError::Empty) => {
                        self.max_lag = self.max_lag.max(target - self.tick);
                        return Ok(());
                    }
                    Err(mpsc::TryRecvError::Disconnected) => {
                        bail!("simulation host stopped at tick {}", self.tick)
                    }
                }
            };
            ensure!(
                packet.kind == "frame" && packet.tick == self.tick + 1,
                "out-of-sequence simulation tick {} after {}",
                packet.tick,
                self.tick
            );
            renderer.apply_live(&packet.snapshot, false)?;
            self.tick = packet.tick;
            self.latest_hash = packet.state_hash;
            self.finished = packet.finished;
            if self.finished {
                self.pause_clock();
            }
            self.result = packet.result;
            if self.capture {
                let (visible, missing_models) = renderer.live_counts();
                self.ticks.push(json!({"tick":packet.tick,"stateHash":packet.state_hash,
                    "appliedMs":epoch.elapsed().as_secs_f64()*1000.,"stepMs":packet.step_ms,"simMs":packet.sim_ms,
                    "worldEntities":packet.world_entities,"visibleEntities":visible,"missingModels":missing_models,
                    "aiDecisions":packet.ai_decisions,"aiCommands":packet.ai_commands}));
                if packet.tick <= self.turn_tick {
                    self.turn_history.push(packet.snapshot);
                }
            }
        }
    }

    pub fn tick_for(&self, elapsed: Duration) -> u32 {
        self.ready.tick + (elapsed.as_nanos() / 50_000_000) as u32
    }

    pub fn finish_interval(&mut self, renderer: &mut Renderer, elapsed: Duration) -> Result<()> {
        if self.tick_at_deadline.is_none() {
            self.tick_at_deadline = Some(self.tick);
            self.step_to(renderer, self.tick_for(elapsed), true)?;
        }
        Ok(())
    }

    pub fn picture(&self, renderer: &mut Renderer, far: bool) -> Result<()> {
        self.show_origin(renderer)?;
        if far {
            for update in &self.turn_history {
                renderer.apply_live(update, false)?;
            }
        }
        Ok(())
    }

    pub fn report(&mut self) -> Value {
        let mut result = self.origin();
        result["lastRenderedTickAtDeadline"] = json!(self.tick_at_deadline);
        result["finalTick"] = json!(self.tick);
        result["finalHash"] = json!(self.latest_hash);
        result["finished"] = json!(self.finished);
        result["result"] = json!(self.result);
        result["maxTickLag"] = json!(self.max_lag);
        result["ticks"] = json!(std::mem::take(&mut self.ticks));
        result
    }
}
