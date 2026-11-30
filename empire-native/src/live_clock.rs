use anyhow::{bail, Result};
use std::io::Write;
use std::process::ChildStdin;
use std::sync::{mpsc, Arc, Mutex};
use std::thread::{self, JoinHandle};
use std::time::{Duration, Instant};

const PERIOD: Duration = Duration::from_millis(50);

struct Writer {
    pipe: ChildStdin,
    requested: u32,
}

impl Writer {
    fn request(&mut self, target: u32) -> Result<()> {
        while target > self.requested {
            let count = (target - self.requested).min(512);
            writeln!(self.pipe, "{{\"op\":\"step\",\"count\":{count}}}")?;
            self.pipe.flush()?;
            self.requested += count;
        }
        Ok(())
    }
}

#[derive(Clone, Copy)]
struct Schedule {
    epoch: Instant,
    origin: u32,
    limit: u32,
}

enum Control {
    Run(Schedule),
    Pause,
    Stop,
}

pub struct TickClock {
    writer: Arc<Mutex<Writer>>,
    control: mpsc::Sender<Control>,
    worker: Option<JoinHandle<()>>,
}

impl TickClock {
    pub fn new(pipe: ChildStdin, initial: u32) -> Self {
        let writer = Arc::new(Mutex::new(Writer {
            pipe,
            requested: initial,
        }));
        let (control, rx) = mpsc::channel();
        let output = Arc::clone(&writer);
        let worker = thread::spawn(move || {
            let mut schedule: Option<Schedule> = None;
            loop {
                let message = if let Some(s) = schedule {
                    let elapsed = s.epoch.elapsed();
                    let due = s
                        .origin
                        .saturating_add((elapsed.as_nanos() / PERIOD.as_nanos()) as u32)
                        .min(s.limit);
                    if output.lock().unwrap().request(due).is_err() {
                        break;
                    }
                    if due == s.limit {
                        schedule = None;
                        continue;
                    }
                    let next = s.epoch + PERIOD * (due - s.origin + 1);
                    match rx.recv_timeout(next.saturating_duration_since(Instant::now())) {
                        Ok(message) => message,
                        Err(mpsc::RecvTimeoutError::Timeout) => continue,
                        Err(mpsc::RecvTimeoutError::Disconnected) => break,
                    }
                } else if let Ok(message) = rx.recv() {
                    message
                } else {
                    break;
                };
                match message {
                    Control::Run(s) => schedule = Some(s),
                    Control::Pause => schedule = None,
                    Control::Stop => break,
                }
            }
        });
        Self {
            writer,
            control,
            worker: Some(worker),
        }
    }

    pub fn run(&self, epoch: Instant, origin: u32, limit: u32) -> Result<()> {
        if self
            .control
            .send(Control::Run(Schedule {
                epoch,
                origin,
                limit,
            }))
            .is_err()
        {
            bail!("simulation clock stopped")
        }
        Ok(())
    }

    pub fn pause(&self) {
        let _ = self.control.send(Control::Pause);
    }
    pub fn request(&self, target: u32) -> Result<()> {
        self.writer.lock().unwrap().request(target)
    }
}

impl Drop for TickClock {
    fn drop(&mut self) {
        let _ = self.control.send(Control::Stop);
        if let Some(worker) = self.worker.take() {
            let _ = worker.join();
        }
    }
}
